# Graceful Close with FIN and ACK

## Lesson Objectives

After this lesson, you can:

- Explain how FIN indicates the end of one direction of a TCP stream.
- Describe the normal connection closing procedure using FIN and ACK.
- Calculate the Sequence Number and Acknowledgment Number when closing one direction of a connection.
- Distinguish between active close, passive close, and half-close.
- Recognize the `FIN_WAIT_1`, `FIN_WAIT_2`, `CLOSE_WAIT`, `LAST_ACK`, and `TIME_WAIT` states.
- Use Wireshark and OS tools to inspect the TCP closing process.

## 1. TCP Closes Both Directions Independently

TCP is a full-duplex protocol: both ends can send data independently in both directions. Therefore, ending a connection does not necessarily mean both sides stop sending at the same time.

TCP uses the **FIN (Finish)** flag to signal that the sender has finished sending data on its direction of the stream. FIN is part of the sequence number space, just like SYN: it consumes one sequence number even though it carries no application data bytes. The receiver acknowledges the FIN with an ACK. After receiving FIN, the receiver knows that the other end will not send any more new bytes in that direction, but can still send data in the opposite direction.

A graceful close typically consists of four segments: FIN, ACK, FIN, ACK. In some situations, the ACK can be combined with data or the subsequent FIN, so the number of observed packets may be fewer than four.

~~~mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A->>B: FIN, Seq = x
    B-->>A: ACK, Ack = x + 1
    Note over B: B can still send data to A
    B->>A: FIN, Seq = y
    A-->>B: ACK, Ack = y + 1
    Note over A,B: Both stream directions have ended
~~~

FIN only closes the sending direction of the FIN sender. It does not force the other side to stop sending immediately. This is an important point when an application needs to finish sending a request but still wants to receive a response.

## 2. Normal FIN and ACK Sequence

Suppose client A actively finishes sending data, while server B still needs to complete its response before closing its sending direction.

1. A sends the final data, then sends FIN. FIN has the next Sequence Number after the last data byte.
2. B receives FIN and sends an ACK to confirm. The ACK advances by one unit after FIN's Sequence Number.
3. B can continue sending remaining data to A. When B finishes, B sends the FIN for the opposite direction.
4. A receives B's FIN and sends the final ACK. After both directions are closed, A enters TIME_WAIT in a normal active close.

Sequence number example:

- A has sent 500 bytes starting at `Seq = 1001`. The last byte has sequence number 1500; the next byte is 1501.
- A sends FIN with `Seq = 1501`.
- B acknowledges FIN with `Ack = 1502`.
- If B has its own ISN and data, the Sequence Number of the FIN sent by B is calculated in B's sequence number space, completely independent of A.

The general rule is:

`ACK for FIN = Sequence Number of FIN + 1`

If FIN is sent after a chunk of data, all data bytes before FIN must be counted. FIN can be piggybacked in a segment that carries both data and the ACK flag; when reading a capture, inspect the Sequence Number, payload length, and flags together.

## 3. TCP States During Closing

TCP tracks connection closing with an independent state at each end. The two sides are not necessarily in the same state at the same time.

| State | Meaning |
|---|---|
| ESTABLISHED | Connection is established; both directions can transmit data. |
| FIN_WAIT_1 | The active closer has sent FIN and is waiting for an ACK for its FIN or a FIN from the other end. |
| FIN_WAIT_2 | The active closer's FIN has been ACKed; this end is waiting for the other end to send FIN. |
| CLOSE_WAIT | Received FIN from the other end and sent ACK; the local application has not closed its sending direction yet. |
| LAST_ACK | The end that was in CLOSE_WAIT sent its own FIN and is waiting for the final ACK. |
| CLOSING | Both sides closed almost simultaneously; this end received FIN before receiving the ACK for its own FIN. |
| TIME_WAIT | The active closer waits for a period of time to handle retransmitted FINs and allow old segments to expire. |
| CLOSED | No active TCP connection state remains. |

~~~mermaid
flowchart TD
    E[ESTABLISHED] -->|Send FIN| F[FIN_WAIT_1]
    F -->|Receive ACK for FIN| G[FIN_WAIT_2]
    G -->|Receive FIN, send ACK| T[TIME_WAIT]
    F -->|Receive FIN with ACK for own FIN| T
    T -->|After 2 MSL| X[CLOSED]
    E -->|Receive FIN, send ACK| C[CLOSE_WAIT]
    C -->|Application closes, send FIN| L[LAST_ACK]
    L -->|Receive ACK for FIN| X
    F -->|Receive FIN before ACK of own FIN| Q[CLOSING]
    Q -->|Receive ACK for own FIN| T
~~~

In the normal procedure, the side that sends FIN first is the **active closer**. It typically transitions through FIN_WAIT_1, FIN_WAIT_2, and TIME_WAIT. The side that receives FIN first is the **passive closer**, typically transitioning through CLOSE_WAIT and then LAST_ACK.

If many sockets are observed in CLOSE_WAIT, it usually means the application received FIN from the peer but has not closed the socket or has not finished its logic for sending remaining data. If many sockets stay in FIN_WAIT_2 for a long time, the local end sent FIN and got it acknowledged, but the peer has not ended its sending direction yet. You should check their lifetime, the application, and OS timeout policies before concluding there is a bug.

## 4. Active Close, Passive Close, and Half-Close

### Active Close and Passive Close

**Active close** is the side that initiates ending its sending direction by emitting FIN. **Passive close** is the side that receives FIN first, acknowledges it, and then decides when to end the remaining sending direction.

The passive close side may need extra time to process received data, send final results, or complete a transaction. Therefore, receiving FIN does not force the application to close the socket immediately.

### Half-Close

**Half-close** is a state in which one sending direction has ended, while the opposite direction remains open. For example, a client finishes sending a request, calls `shutdown()` on the sending direction, and waits for the server to return results. The server receives EOF on the request direction but still sends the response over the remaining direction.

In BSD/POSIX-style socket APIs, `shutdown(sock, SHUT_WR)` instructs TCP to terminate the socket's sending direction. Once queued data has been sent, TCP sends FIN. The application can still read data from the peer. On other platforms, constant names and API details may differ, but the half-close semantics are similar.

When a process receives FIN and has read all remaining data in the receive buffer, `recv()` typically returns 0 to report EOF on that direction. EOF means the peer will not send any more bytes; it does not mean the socket is completely closed or that the application cannot send data in the reverse direction.

## 5. TIME_WAIT and Why Waiting Is Necessary

In a normal active close, the end that sends the final ACK for the peer's FIN enters **TIME_WAIT**. The wait duration in the classic TCP model is 2 × MSL (Maximum Segment Lifetime), commonly referred to as **2 MSL**. MSL is the maximum time a segment can exist in the network before being considered expired; actual values and timeout implementations vary across operating systems.

TIME_WAIT serves two primary purposes:

1. **Allowing the final ACK to be resent:** if the final ACK is lost, the peer may retransmit FIN. The end in TIME_WAIT still retains enough state to receive the duplicate FIN and resend the ACK.
2. **Preventing old segments from interfering with a new connection:** waiting long enough for old segments from the previous connection to expire before a new connection reuses the same address and port tuple.

TIME_WAIT is a valid TCP state and normally appears on the active closer side. A certain number of TIME_WAIT sockets is normal for a server or client with many short-lived connections. A high count of TIME_WAIT alone does not prove a resource leak; you must examine the connection creation rate, lifetime, ephemeral ports, and connection reuse possibilities.

## 6. Lost FIN, Lost ACK, and Retransmission

FIN and ACK are transmitted over an IP network and can therefore be lost as well. TCP uses retransmission to recover.

- **Lost FIN:** the sender does not receive an ACK for FIN and can resend FIN after the retransmission timeout expires.
- **Lost ACK acknowledging FIN:** the FIN sender can retransmit FIN; the receiver, in the appropriate state, will acknowledge it again.
- **Lost final ACK:** the peer can resend FIN; the end in TIME_WAIT receives the duplicate FIN and resends the final ACK.

~~~mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A->>B: FIN
    Note over B: FIN arrives
    B--xA: ACK is lost
    Note over A: Wait for retransmission timeout to expire
    A->>B: FIN retransmission
    B-->>A: ACK resent
~~~

FIN retransmission is not the same as the application resending new data. It is TCP retransmitting a control segment to complete the closing process. When analyzing, compare Sequence Numbers and ACKs to recognize duplicate FINs belonging to the same close.

## 7. How Does FIN Differ from RST?

FIN and RST can both terminate a connection, but their meanings differ:

| Characteristic | FIN | RST |
|---|---|---|
| Meaning | Orderly termination of one sending stream direction | Immediate reset or abort of connection state |
| Handling of pending data | TCP can transmit queued data before FIN; peer can continue sending in the opposite direction | Undelivered data may be discarded; application may receive an error |
| ACK and state | FIN is acknowledged and transitions through TCP close states | Does not go through the normal FIN_WAIT/LAST_ACK/TIME_WAIT cycle |
| Common cases | Application completes normal exchange | Port not listening, application aborts connection, or protocol/socket error |

RST should not be treated as a faster normal close. If the application needs to preserve sent data and give the peer a chance to read it, use a graceful close. An abortive close configuration, such as `SO_LINGER` with a timeout of 0 on some operating systems, may cause the socket to close with RST; exact behavior depends on the platform.

## 8. Reading the Closing Process in Wireshark

In Wireshark, filter by TCP stream to view the entire closing sequence. Useful display filters:

| Filter | Purpose |
|---|---|
| `tcp.flags.fin == 1` | Find segments with FIN. |
| `tcp.flags.ack == 1` | Find segments with ACK. |
| `tcp.flags.reset == 1` | Find segments with RST. |
| `tcp.stream == 0` | View only a specific TCP stream. |
| `tcp.analysis.retransmission` | Find segments identified by Wireshark as retransmissions. |
| `tcp.completeness` | Helps filter by completeness of handshake/close in Wireshark versions that support this field. |

Reading workflow:

1. Identify both endpoints and packet directions.
2. Find the first FIN to determine which side performed the active close.
3. Verify whether the ACK properly acknowledges `Seq(FIN) + 1`.
4. Check if the peer continues sending data after ACKing the FIN; this can be valid during half-close.
5. Find the FIN in the opposite direction and the final ACK.
6. Check for retransmissions if FIN or ACK does not appear as expected.
7. Correlate timestamps with application logs and socket states on the machine.

On Linux, you can inspect TCP socket states with:

    ss -tan

On Windows PowerShell, you can inspect TCP connections and states:

    Get-NetTCPConnection | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State

Tools may display states using names such as `TIME_WAIT`, `CLOSE_WAIT`, or `FIN_WAIT_2`. Compare by endpoint and PID (if available) to identify the associated process.

A capture started mid-connection may not contain the handshake or the final ACK. Therefore, missing a segment in a capture file does not automatically prove that the segment was not transmitted on the network; the capture tool may have started or stopped too late, or dropped packets.

## 9. Common Misconceptions

- **"FIN closes both directions immediately."** FIN only ends the sender's transmission direction; the peer can still send data in the opposite direction.
- **"Receiving FIN means the receiving socket is already closed."** TCP signals EOF for the receiving direction after remaining data is read; the application can still send data.
- **"The ACK for FIN equals FIN's Sequence Number."** FIN consumes one sequence number, so the normal ACK is FIN's Sequence Number plus 1.
- **"TIME_WAIT is an error or socket leak."** TIME_WAIT is a necessary TCP protective state after an active close; it should be evaluated based on load and lifetime.
- **"Four segments always appear separately."** ACK can be combined with data or FIN; the number of observed packets may differ.
- **"FIN and RST are interchangeable."** FIN performs an orderly close; RST aborts/resets the connection and can cause undelivered data loss.

## Takeaways

TCP closes each stream direction using FIN and acknowledges FIN with ACK. The typical sequence is FIN, ACK, FIN, ACK; the active closer goes through FIN_WAIT_1, FIN_WAIT_2, and TIME_WAIT, while the side receiving FIN goes through CLOSE_WAIT and LAST_ACK. Half-close allows one direction to end while the other continues transmitting data. TIME_WAIT helps handle retransmitted FINs and allows old segments to expire. When diagnosing, inspect FIN, ACK, RST, retransmissions, and socket states in the context of the entire TCP stream.