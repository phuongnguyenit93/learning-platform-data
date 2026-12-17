# FIN-WAIT-1 and FIN-WAIT-2

TCP closes a connection direction by direction. When an application actively finishes sending data, TCP sends a segment with the FIN flag to signal that its sending direction is complete. The side sending FIN can still continue receiving data from the peer while waiting for the peer to close the reverse direction. Two states, **FIN-WAIT-1** and **FIN-WAIT-2**, describe the first part of this active-close process.

FIN-WAIT-1 begins after TCP sends FIN and is waiting for acknowledgment of that FIN. Once the FIN is acknowledged by the peer, the connection transitions to FIN-WAIT-2: the local sending direction has been acknowledged as finished, yet TCP is still waiting for the peer to send FIN to end the remaining direction. Therefore, FIN-WAIT-2 is a valid half-close state and does not automatically mean the connection has failed.

After this lesson, you will be able to:

- Explain the conditions for entering FIN-WAIT-1 and FIN-WAIT-2.
- Distinguish FIN being sent, FIN being ACKed, and the peer's FIN being received.
- Track sequence numbers and acknowledgment numbers during TCP closing.
- Explain why FIN-WAIT-2 can still receive data from the peer.
- Distinguish sequential close from simultaneous close and the CLOSING state.
- Use `ss`, `netstat`, PowerShell, or Wireshark to observe and diagnose these states.

## 1. TCP Closing Is a Two-Direction Termination Process

TCP is a full-duplex connection. A connection has two independent byte streams:

- Direction A → B: A sends data and B receives data.
- Direction B → A: B sends data and A receives data.

FIN only ends the sending direction of the side that emits FIN. When A sends FIN, A commits to sending no further bytes after FIN in direction A → B. A can still receive data from B in direction B → A until B also ends its sending direction.

For example, a client sends a request and then calls `shutdown(SHUT_WR)`. The server reads the entire request and receives EOF on the client's stream. The server can still send a response. The client must continue reading the response despite having sent FIN. Only when the server sends FIN is the remaining direction terminated.

```text
Client                                           Server
  |                                                |
  |  Request bytes                                 |
  |----------------------------------------------->|
  |                                                |
  |  FIN                                           |
  |----------------------------------------------->|
  |                                                |  reads full request
  |                                                |  receives EOF from client
  |                                                |
  |  ACK for FIN                                   |
  |<-----------------------------------------------|
  |                                                |
  |  Response bytes                                |
  |<-----------------------------------------------|
  |                                                |
  |  FIN                                           |
  |<-----------------------------------------------|
  |                                                |
  |  ACK                                           |
  |----------------------------------------------->|
```

The diagram shows a sequential close: the client actively closes first, and the server acknowledges the FIN and continues sending the response before closing its own sending direction.

## 2. FIN Consumes One Position in Sequence Space

FIN is a TCP flag in the header. FIN is not payload and carries no text message like "closed." However, FIN consumes one position in the sequence space, just like SYN. Therefore, the peer acknowledges FIN with an ACK whose value is the sequence number right after the FIN position.

Suppose a client has sent 500 bytes of data, with the last byte at sequence number 1500. The next FIN can use `SEQ=1501`. The server acknowledges FIN with `ACK=1502`:

```text
Client -> Server: FIN, SEQ=1501
Server -> Client: ACK, ACK=1502
```

An ACK of 1502 indicates the server received FIN at position 1501 and is expecting the next position. If the ACK for FIN is combined with data or another flag in one segment, the acknowledgment meaning remains the same.

When reading captures, do not confuse three events:

1. **FIN sent:** the sender has requested to end its sending direction.
2. **FIN ACKed:** the peer confirms receipt of FIN; the FIN sender can transition from FIN-WAIT-1 to FIN-WAIT-2.
3. **Peer's FIN received:** the reverse sending direction also ends; after handling the corresponding ACK, the active-closing side can proceed to TIME-WAIT.

A FIN being ACKed does not mean the entire connection is closed. It only confirms that one sending direction has ended.

## 3. FIN-WAIT-1: FIN Sent, Waiting for Acknowledgment

A TCP endpoint enters **FIN-WAIT-1** when the application actively closes its sending direction while the connection is in ESTABLISHED, typically via `close()` or `shutdown(SHUT_WR)` depending on implementation and socket lifecycle. TCP queues previously sent data in order and then sends FIN at the end of the send stream.

In FIN-WAIT-1, the endpoint waits for the peer to acknowledge its FIN. During this time, the following can happen:

- Peer sends ACK acknowledging the FIN: the endpoint transitions to FIN-WAIT-2.
- Peer sends FIN before the local FIN is acknowledged: this can be a simultaneous close; the endpoint transitions to CLOSING and continues waiting for the ACK to its own FIN.
- Peer sends a single segment containing both FIN and an ACK acknowledging the local FIN: both directions have ended; the endpoint can transition directly to TIME-WAIT.
- FIN or ACK is lost: TCP may retransmit control segments per retransmission mechanisms and timers.

FIN-WAIT-1 is normally brief in a healthy connection. If a connection remains in this state for a long time, check whether FIN actually left the host, whether the peer received FIN, whether ACK returned, and whether there are retransmissions or packet filtering along the path.

### Normal Closing Flow Example

Suppose the client is in ESTABLISHED and decides to close its sending direction:

| Step | Direction | Segment | Result on Client Side |
|---|---|---|---|
| 1 | Client → Server | FIN | Enters FIN-WAIT-1 |
| 2 | Server → Client | ACK for FIN | FIN acknowledged; transitions to FIN-WAIT-2 |
| 3 | Server → Client | May continue sending data | Client still receives data normally |
| 4 | Server → Client | FIN | Peer ends the remaining sending direction |
| 5 | Client → Server | ACK for FIN | Client enters TIME-WAIT after acknowledging peer's FIN |

Server data segments can appear between step 2 and step 4. This is valid half-close behavior.

## 4. FIN-WAIT-2: Local FIN Has Been Acknowledged

An endpoint enters **FIN-WAIT-2** after receiving an ACK acknowledging the FIN it sent. From this point, TCP knows the peer received the request to end the local sending direction. However, the peer may still need time to finish work and send final data.

In FIN-WAIT-2:

- The endpoint sends no more application data on the closed direction.
- The endpoint still receives valid TCP data from the peer.
- The peer may send multiple data segments before sending FIN.
- When the peer's FIN arrives in order, the endpoint acknowledges FIN and typically transitions to TIME-WAIT.

This explains why FIN-WAIT-2 does not mean "the socket is dead." One direction has ended, while the other direction can still transfer data.

### Half-Close Example in an Application

The client sends a complete request and calls:

```python
sock.sendall(b"request body")
sock.shutdown(socket.SHUT_WR)

# Still read response from server after sending FIN.
response = bytearray()
while True:
    chunk = sock.recv(4096)
    if chunk == b"":
        break
    response.extend(chunk)
```

After `shutdown(socket.SHUT_WR)`, the client sends no further bytes on the sending direction. Once the server acknowledges FIN, client-side TCP may sit in FIN-WAIT-2 while waiting for the response. The server can process the request, send response data, and only then emit its FIN.

This is one reason applications sometimes actively half-close instead of closing the socket completely right after sending a request: the peer needs to know the request is complete while the client still needs to read the result.

## 5. FIN-WAIT-1, FIN-WAIT-2, and CLOSING in Simultaneous Close

Not every connection closes in the order "one side sends FIN, the other ACKs, then the other sends FIN." Both applications may decide to terminate almost simultaneously. This is **simultaneous close**.

If an endpoint in FIN-WAIT-1 receives the peer's FIN before the ACK acknowledging the local FIN arrives, the endpoint transitions to **CLOSING**. It knows the peer has also ended its sending direction, yet it is still waiting for the ACK to its own FIN. When that ACK arrives, the endpoint transitions to TIME-WAIT.

```text
Endpoint A                                      Endpoint B
    |                                                |
    |  FIN                                           |
    |----------------------------------------------->|
    |                                                |
    |  FIN                                           |
    |<-----------------------------------------------|
    |                                                |
    |  A receives FIN while local FIN is unACKed     |
    |  FIN-WAIT-1 -> CLOSING                         |
    |                                                |
    |  ACK acknowledging A's FIN                     |
    |<-----------------------------------------------|
    |                                                |
    |  CLOSING -> TIME-WAIT                          |
    |                                                |
```

In practice, ACK and FIN can be combined or arrive in different orders. If an endpoint in FIN-WAIT-1 receives a FIN segment that simultaneously ACKs its own FIN, it can go straight to TIME-WAIT rather than staying in CLOSING. The transition condition depends on whether the local FIN has been acknowledged.

Do not confuse CLOSING with FIN-WAIT-2:

- FIN-WAIT-2: local FIN has been ACKed; the endpoint is only waiting for the peer's FIN.
- CLOSING: the endpoint has received the peer's FIN, but the local FIN has not yet been ACKed.

## 6. Simplified State Transition Diagram

The following diagram focuses on the side actively closing a connection from ESTABLISHED:

```text
                    app closes send direction
              ESTABLISHED -------------------->
                                                   FIN-WAIT-1
                                                      |
                         ACK for local FIN            |
                         <----------------------------+
                                                      v
                                                  FIN-WAIT-2
                                                      |
                         receive peer FIN             |
                         + send ACK                   |
                         ---------------------------->
                                                   TIME-WAIT

FIN-WAIT-1 -- receive FIN before local FIN ACK --> CLOSING
     |                                                |
     | receive FIN with local FIN ACK                 | ACK for local FIN
     +---------------------> TIME-WAIT <--------------+
```

This is a simplified learning diagram. TCP has many other handling branches depending on state, incoming segments, and how ACK/FIN are combined. When diagnosing, identify the current state together with the specific segment that triggered a transition.

| State | Local FIN | Peer FIN | What Is Being Awaited |
|---|---|---|---|
| FIN-WAIT-1 | Sent | Not yet received or not yet processed | ACK acknowledging local FIN; may receive peer FIN before ACK |
| FIN-WAIT-2 | Sent and ACKed | Not yet received | Peer's FIN |
| CLOSING | Sent but not yet ACKed | Received | ACK acknowledging local FIN |
| TIME-WAIT | Sent and acknowledged | Received | Expiration of TCP TIME-WAIT duration |

## 7. Why Can FIN-WAIT-2 Persist for a Long Time?

FIN-WAIT-2 can be normal if the peer needs to do work before closing its sending direction. For instance, a client sends a request and half-closes; the server reads EOF, executes a database query or generates a report, and then sends the response and FIN. While the server processes, the client is in FIN-WAIT-2.

However, prolonged FIN-WAIT-2 can indicate the peer never sends FIN. Common causes include:

- The peer application leaves its sending direction open because it forgot to call `shutdown()` or `close()`.
- The application protocol waits for a termination condition while the two sides disagree on framing.
- The peer hung or no process is handling the socket anymore.
- The peer's FIN was filtered or lost in transit and was not successfully retransmitted.
- The application intentionally half-closed to receive data indefinitely without setting a timeout or abort policy.

Operating systems may apply a timer or FIN-WAIT-2 management policy for sockets already closed on the application side. Exact management behavior and durations vary by OS, configuration, and socket state. You should not assume every FIN-WAIT-2 expires after the same interval across all platforms.

Prolonged FIN-WAIT-1 usually points to an issue acknowledging the local FIN; prolonged FIN-WAIT-2 usually points to the peer not ending the remaining sending direction. This is an initial investigative direction, not a definitive conclusion based solely on the state name.

## 8. Observing States with OS Tools

### Linux: `ss`

List TCP sockets and states:

```bash
ss -tan
```

Filter sockets in FIN-WAIT-1 or FIN-WAIT-2:

```bash
ss -tan state fin-wait-1
ss -tan state fin-wait-2
```

Also display the process owning the socket (may require appropriate privileges):

```bash
sudo ss -tanp
```

Local/peer address columns help identify which connections are in the state under investigation. PID/process info helps locate the application owning the socket.

### Windows: PowerShell

List connections in FIN-WAIT-1 and FIN-WAIT-2:

```powershell
Get-NetTCPConnection -State FinWait1
Get-NetTCPConnection -State FinWait2
```

To inspect the owning process, read the `OwningProcess` field and look it up:

```powershell
Get-NetTCPConnection -State FinWait2 |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess

Get-Process -Id <PID>
```

State names may appear differently in `netstat -ano`, depending on the tool and OS. On Windows, `netstat -ano` also helps view endpoints and PIDs for further investigation.

### Wireshark

The following display filters help locate control segments:

| Display Filter | Purpose |
|---|---|
| `tcp.flags.fin == 1` | Find segments with FIN |
| `tcp.flags.ack == 1` | Find segments with ACK |
| `tcp.flags.reset == 1` | Find segments with RST to distinguish resets from orderly closes |
| `tcp.stream == 0` | Restrict to a specific TCP stream; adjust stream number per capture |
| `tcp.analysis.retransmission` | Find retransmissions identified by Wireshark |
| `tcp.analysis.lost_segment` | Find signs of missing segments in the observed capture/stream |

When analyzing a stream:

1. Identify which endpoint sends FIN first.
2. Note the FIN's Sequence Number and expected ACK (FIN SEQ + 1, modulo \(2^{32}\)).
3. Determine whether the ACK acknowledging FIN returns to the FIN-sending endpoint.
4. After the ACK, check whether the endpoint still receives payload from the peer in FIN-WAIT-2.
5. Look for the peer's FIN and corresponding ACK; check the transition to TIME-WAIT.
6. If ACK or FIN is missing, check retransmissions, packet loss, firewalls, and capture location.

Wireshark does not directly see the internal socket state on every host. It infers behavior from observed packets. To confirm kernel state, cross-check captures with `ss`, `netstat`, or `Get-NetTCPConnection` on the endpoint.

## 9. Diagnostic Examples

### Case A: Prolonged FIN-WAIT-1

A client actively closes a connection. Socket inspection shows FIN-WAIT-1 lasting a long time. In the capture, the client sends FIN multiple times without seeing an ACK from the server.

Direction to investigate:

- Check a capture on the server side to see if FIN arrives.
- If FIN reaches the server but no ACK leaves the server, check the server-side TCP stack and socket state.
- If ACK leaves the server but does not reach the client, check the return path, firewall, NAT, and capture point.
- Check retransmission timers and whether the peer sent an RST.

Do not conclude the server intentionally ignored the connection solely from FIN-WAIT-1; packets may be lost or filtered.

### Case B: Prolonged FIN-WAIT-2

The client sends FIN, receives ACK, and transitions to FIN-WAIT-2. Afterward, no FIN is seen from the server. The server keeps the connection open or the application is waiting for another event.

Direction to investigate:

- Determine whether the server continues sending payload.
- Check whether server logic has a clear termination condition for its sending direction.
- Verify whether the server application calls `shutdown(SHUT_WR)` or closes the socket when done.
- Set a timeout or deadline in the application protocol if waiting indefinitely is unacceptable.
- If the server sent FIN but the client does not see it, check packet captures at both ends and the network path.

### Case C: Observing CLOSING

Two endpoints send FIN nearly simultaneously. One side receives the peer's FIN before the ACK for its own FIN is recorded, so it enters CLOSING. When the ACK for the local FIN arrives, it transitions to TIME-WAIT.

This is a valid branch of the TCP state machine. Do not assume an error just because the capture shows two FINs close together or a socket temporarily in CLOSING.

## 10. Hands-On Labs

1. **Sequential close:** create a local TCP client and server. The client sends a request and calls `shutdown(SHUT_WR)`; the server reads until EOF, sends a response, and then closes its sending direction. Observe FIN, ACK, and socket states on both sides.
2. **Receiving data in FIN-WAIT-2:** modify the server to pause briefly after reading EOF before sending the response. During the wait, observe the client in FIN-WAIT-2 and verify that the client still receives data when the server sends it.
3. **Simultaneous close:** in a lab program, have both client and server actively call `shutdown(SHUT_WR)` nearly simultaneously. Use Wireshark to locate FINs in both directions and check if CLOSING appears. Depending on timing and implementation, CLOSING may not be observed on every run.
4. **Correlating states and packets:** run `ss -tan` on Linux or `Get-NetTCPConnection` on Windows while closing a connection. Compare socket states with FIN/ACKs in the capture.
5. **Finding causes of prolonged FIN-WAIT-2:** create a lab server that intentionally leaves its sending direction open after reading the request. Observe FIN-WAIT-2 on the client, then have the server close its sending direction and record the state transitions.

Only perform labs on machines and networks you control. Do not generate traffic against or interfere with external systems.

## 11. Common Misconceptions

- **"FIN-WAIT-1 means waiting for the peer's FIN."** Inaccurate. The focus of FIN-WAIT-1 is waiting for the ACK to the local FIN; the peer's FIN can arrive during this time and lead to CLOSING or TIME-WAIT.
- **"FIN-WAIT-2 means the entire connection is closed."** Incorrect. The local sending direction has been acknowledged as finished, but the receiving direction can still accept data.
- **"ACKing FIN means the peer closed both directions."** Incorrect. The ACK only confirms the FIN for the corresponding direction.
- **"FIN is a payload byte."** Incorrect. FIN is a control flag and consumes one position in sequence space, but it is not an application data byte.
- **"FIN-WAIT-2 is always an error."** Incorrect. It can be a valid half-close state while the peer finishes its work.
- **"CLOSING and FIN-WAIT-2 are the same."** Incorrect. CLOSING waits for the ACK to the local FIN after already receiving the peer's FIN; FIN-WAIT-2 has received the local FIN ACK and is waiting for the peer's FIN.
- **"Every connection closes with four fixed FIN/ACK segments."** Incorrect. ACKs can be piggybacked with data or FIN; simultaneous close can also produce a different state branch.
- **"Just looking at the state name tells you the exact bug."** Incorrect. You must combine socket state, packet captures, owning process, and application logic.

## 12. Checking Mastery

Before moving on to the next TCP state topic, test yourself:

- [ ] What causes an endpoint to enter FIN-WAIT-1?
- [ ] Which ACK causes FIN-WAIT-1 to transition to FIN-WAIT-2?
- [ ] Why can FIN-WAIT-2 still receive payload from the peer?
- [ ] Which state does the peer's FIN transition FIN-WAIT-2 into?
- [ ] When does an endpoint enter CLOSING during simultaneous close?
- [ ] How do you distinguish CLOSING from FIN-WAIT-2 by which FIN/ACK is still pending?
- [ ] Why is the ACK for FIN equal to the FIN's SEQ plus one?
- [ ] What causes can make FIN-WAIT-1 or FIN-WAIT-2 persist for a long time?
- [ ] How do you correlate kernel state with a packet capture?
- [ ] Why can you not conclude a connection is faulty based solely on FIN-WAIT-2?

You have mastered this topic when you can read a FIN/ACK sequence, pinpoint the transition from FIN-WAIT-1 to FIN-WAIT-2, explain why data can still arrive in FIN-WAIT-2, and identify the CLOSING branch when both sides close simultaneously.

## Key Terms

| Term | Meaning |
|---|---|
| FIN-WAIT-1 | State of the active-closing side after sending FIN, waiting for FIN to be acknowledged or handling a simultaneous close branch |
| FIN-WAIT-2 | State after local FIN is ACKed; continues waiting for FIN from the peer |
| CLOSING | Simultaneous close state where peer's FIN was received but local FIN is not yet ACKed |
| TIME-WAIT | Post-close wait state to handle delayed segments and retransmissions of the final FIN |
| FIN | TCP flag ending the sending direction of the endpoint that sends FIN |
| Half-close | Condition where one TCP direction has ended while the remaining direction can still operate |
| Simultaneous close | Both endpoints initiate closing the connection nearly simultaneously |
| Sequence space | Numbering space used to number bytes and SYN/FIN flags |
| ACK | Segment acknowledging received data or FIN by sequence number |
