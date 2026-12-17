# Lost Final ACK and How the Connection Continues to Be Confirmed

TCP establishes a connection using the three-way handshake: SYN, SYN-ACK, and ACK. The third ACK packet confirms that the client received the server's SYN-ACK. If this ACK packet is lost in transit, both ends can temporarily be in different states: the client has already transitioned to ESTABLISHED, while the server remains in SYN-RECEIVED. TCP has a recovery mechanism for this scenario: the server resends SYN-ACK, the client recognizes the duplicate packet, and resends ACK. Once ACK is received, the server also transitions to ESTABLISHED.

This lesson belongs to the **NETWORK_PROTOCOL_TCP_UDP** module, focusing on the handshake, ACK, retransmission, and packet-capture diagnostics. Understanding lost final ACK helps explain why a dropped control packet does not necessarily cause the connection to fail immediately.

## Objectives

After this lesson, you will be able to:

- Explain the role of the third ACK in the TCP handshake.
- Trace sequence numbers and acknowledgment numbers across the three packets SYN, SYN-ACK, and ACK.
- Explain the state of the client and server when the final ACK is lost.
- Describe how SYN-ACK is retransmitted and how the client re-acknowledges it.
- Distinguish the final handshake ACK from normal data-acknowledgment ACKs.
- Use Wireshark or tcpdump to spot signs of repeated handshakes and identify the limits of capture evidence.

## 1. Reviewing the TCP Three-Way Handshake

TCP is a connection-oriented protocol. Before exchanging normal data, both ends synchronize state and initial sequence numbers through the three-way handshake.

Suppose the client's Initial Sequence Number (ISN) is 1000, and the server's ISN is 5000. These numbers are examples only; on real systems, ISNs are chosen according to the TCP stack's mechanism.

| Step | Direction | Flags | Sequence number | Acknowledgment number | Meaning |
|---|---|---|---:|---:|---|
| 1 | Client → Server | SYN | 1000 | — | Client requests to open a connection and sends ISN |
| 2 | Server → Client | SYN, ACK | 5000 | 1001 | Server accepts, sends its own ISN, and confirms client's SYN |
| 3 | Client → Server | ACK | 1001 | 5001 | Client confirms server's SYN |

SYN consumes one sequence number even though it carries no application data bytes. Therefore:

- After sending SYN with sequence number 1000, the client uses 1001 as its next sequence number.
- The server receives SYN 1000 and sends ACK number 1001, meaning the SYN control byte has been acknowledged.
- The server sends SYN with sequence number 5000; the client acknowledges it with ACK number 5001.

After sending the third ACK, the client transitions to the ESTABLISHED state. The server transitions to ESTABLISHED only when it receives a valid segment acknowledging its own SYN. This creates the scenario where both ends are temporarily in different states if the final ACK is lost.

## 2. What Happens When the Third ACK Is Lost?

Consider the case where the client sends the final ACK, but the packet is lost before reaching the server.

State after the initial transmission:

| Device | Actions Taken | TCP State |
|---|---|---|
| Client | Sent SYN, received SYN-ACK, sent third ACK | ESTABLISHED |
| Server | Received SYN, sent SYN-ACK, has not received final ACK | SYN-RECEIVED |

The client has sent all the information needed to complete its side. However, the server has no proof that the client received the SYN-ACK. The server therefore keeps the connection request waiting for confirmation.

This is not an abnormal protocol error. TCP is designed to handle packet loss on the network, including control packets during connection establishment.

## 3. Server Retransmits SYN-ACK

The server remains in SYN-RECEIVED and waits for the confirming ACK. If the final ACK does not arrive before the wait deadline, the server's retransmission timer expires. The server resends SYN-ACK, typically with the same sequence and acknowledgment numbers from that handshake:

~~~text
Server -> Client
Flags: SYN, ACK
Seq:   5000
Ack:   1001
~~~

This is a duplicate SYN-ACK for the same connection establishment attempt, not a new TCP connection. The server wants the client to re-confirm that it received the SYN-ACK.

Wait durations and retry counts depend on the TCP stack, operating system configuration, and network conditions. The retransmission timer typically applies backoff, meaning wait intervals may grow after consecutive retries. Therefore, one should not assign a fixed number of seconds or retry count to every system.

## 4. Client Receives Duplicate SYN-ACK and Resends ACK

The client is already in the ESTABLISHED state, yet receives another SYN-ACK with sequence and acknowledgment numbers matching the handshake it just completed. The client recognizes this as a duplicate SYN-ACK because the previous ACK may have been lost.

The client resends an ACK confirming the server's SYN:

~~~text
Client -> Server
Flags: ACK
Seq:   1001
Ack:   5001
~~~

When the server receives this ACK, it confirms that its SYN was received by the client. The server transitions from SYN-RECEIVED to ESTABLISHED. Both ends now have synchronized state and can continue exchanging TCP data.

The sequence of events can be represented as follows:

~~~text
Client                                      Server
  |                                           |
  |---- SYN, Seq=1000 ----------------------->|
  |                                           |
  |<--- SYN-ACK, Seq=5000, Ack=1001 ----------|
  |                                           |
  |---- ACK, Seq=1001, Ack=5001 ----X          |
  |                 ACK lost                  |
  |                                           |
  |        Client: ESTABLISHED                |
  |        Server: SYN-RECEIVED               |
  |                                           |
  |<--- Dup SYN-ACK, Seq=5000, Ack=1001 ------|
  |                                           |
  |---- ACK, Seq=1001, Ack=5001 ------------->|
  |                                           |
  |        Server: ESTABLISHED                |
  |                                           |
  |<=========== Data exchange ===============>|
~~~

The diagram assumes the retransmitted SYN-ACK reaches the client and the resent ACK reaches the server. Real networks may drop additional packets, causing retransmissions to continue.

## 5. The First Data Segment Can Also Confirm SYN

In TCP, an ACK can accompany data. If the client sent the third ACK and the pure ACK was lost, the client-side application can still start sending data. The first data segment from the client can carry the ACK bit and an acknowledgment number confirming the server's SYN:

~~~text
Client -> Server
Flags: ACK, PSH
Seq:   1001
Ack:   5001
Payload: application data
~~~

When the server receives a valid segment carrying an ACK that confirms its SYN, the server can complete the transition to ESTABLISHED and process the data according to TCP rules. This is another reason why losing a pure ACK packet does not necessarily fail the connection.

This example only illustrates the principle that ACK can be piggybacked with data. Applications should not rely on the first data segment always arriving before the SYN-ACK retransmission; data sending times and timers depend on the system.

## 6. What If the Retransmitted SYN-ACK Also Fails to Arrive?

TCP can retry sending SYN-ACK multiple times. If all retransmissions fail or the wait limit expires, the server will abandon the pending connection state and free the corresponding resources. Exact timing and retry count details are controlled by the implementation.

In this situation, the client may have transitioned to ESTABLISHED after sending the third ACK, yet the server ultimately does not retain connection state. When the client sends data, it may receive no response; data retransmissions may continue until the connection errors out or is closed. If the server has already discarded connection state, subsequent incoming packets may receive an RST response depending on the stack's state and policy.

This demonstrates that the ESTABLISHED state on one end does not prove the other end has definitely completed the handshake. The client knows it sent ACK; only when a subsequent response arrives from the server does the client have further evidence that the server is participating in the connection.

## 7. Distinguishing Final Handshake ACK from Data ACK

Both use the acknowledgment number field in the TCP header, but their contexts differ.

| Characteristic | Third Handshake ACK | Data ACK |
|---|---|---|
| Purpose | Confirm the server's SYN | Confirm received data bytes |
| Timing | Connection establishment phase | After connection is synchronized |
| Sequence number confirmed | SYN consumes one sequence number | Next expected byte in the stream |
| When ACK is lost | Server can resend SYN-ACK | Sender can retransmit data when needed ACK does not arrive |
| Common response | Client resends ACK upon receiving duplicate SYN-ACK | Receiver may re-ACK upon receiving duplicate or subsequent data |

### A Lost Data ACK Does Not Mean the Receiver Must Immediately Retransmit That ACK

TCP ACKs are typically cumulative ACKs. If one ACK is lost but a later ACK confirms a larger byte range, the sender still knows the earlier data was received. If the sender does not receive progressing ACKs, it can use a retransmission timeout or other packet-loss detection mechanism to resend data.

When the receiver gets duplicate data due to sender retransmission, the receiver typically sends an ACK reflecting the next expected byte. Thus, lost data ACKs are usually recovered through data retransmission and cumulative ACKs, unlike the handshake case where the server resends SYN-ACK to trigger the client to re-acknowledge.

## 8. Impact on Connection Queues and Applications

While the server is in SYN-RECEIVED, the connection request has not completed the handshake. Operating systems typically manage pending connections in a dedicated structure/queue with finite resources.

If final ACKs are frequently lost or the server does not receive ACKs due to firewalls or intermediary devices, the number of requests in pending state can grow. This can contribute to resource exhaustion or affect the ability to accept new connections, especially during high volumes of incomplete SYNs.

Some systems use SYN cookies or other protective techniques to reduce the cost of holding state for incomplete requests. These mechanisms change how the server manages requests during the handshake phase, but do not change the protocol principle: the server must receive valid evidence that the client received SYN-ACK before treating the connection as complete.

On the application side:

- The client may see the connect operation succeed after sending the third ACK, depending on the API and operating system.
- The server typically places the connection into the completed accept queue only after the handshake is confirmed.
- A connection can temporarily be viewed as ESTABLISHED by only one side.
- If confirmation never completes, the application may encounter timeouts, data send failures, or resets when continuing communication.

## 9. Diagnostics with Wireshark and tcpdump

### Signs in Wireshark

Capture packets on the client or server side and filter TCP packets for the IP address and port under investigation. Useful display filters include:

- tcp.flags.syn == 1 && tcp.flags.ack == 0 — Connection-opening SYN.
- tcp.flags.syn == 1 && tcp.flags.ack == 1 — SYN-ACK.
- tcp.flags.ack == 1 — Segments with the ACK bit set.
- tcp.analysis.retransmission — Segments Wireshark analyzes as retransmissions.
- tcp.stream == 0 — Limits view to a specific TCP stream after identifying the right stream.

When the third ACK is lost, a server-side capture may show:

1. SYN from client.
2. SYN-ACK from server.
3. No third ACK arriving at server.
4. One or more SYN-ACKs retransmitted by the server.

A client-side capture may show the first SYN-ACK, the outgoing ACK, then the duplicate SYN-ACK and the resent ACK. Capturing on only one side cannot always definitively establish where the ACK was lost; the packet might not have been captured, might have been filtered, or might have been dropped elsewhere along the path.

### Saving a Capture with tcpdump

On Linux, you can save TCP traffic for a host/port to open in Wireshark:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w handshake.pcap 'host 192.0.2.10 and tcp port 443'
~~~

Address 192.0.2.10 belongs to a range reserved for documentation; replace it with the actual address in an authorized test environment. Select the correct interface and service port.

When reading the capture, inspect:

- Source/destination addresses and ports to identify the right connection.
- Sequence numbers and acknowledgment numbers of SYN, SYN-ACK, and ACK.
- Timing between the first SYN-ACK and its retransmissions.
- Whether the third ACK appears at the server capture point.
- Whether the client sent the first data segment carrying ACK before receiving the duplicate SYN-ACK.
- Whether RST, ICMP, or other errors appear after the retransmissions.

A duplicate SYN-ACK is evidence that the server had not observed the confirming ACK at its TCP endpoint before the retransmission time. It does not by itself prove the ACK was lost in transit: the packet might not have been captured, might have been dropped by an intermediary device, or the return path might be disrupted. Comparing captures from both ends and system logs provides better isolation.

## 10. Causes to Investigate

If captures show the server continuously resending SYN-ACK, consider the following possibilities:

- **Packet loss on client → server path:** the third ACK or data segment carrying ACK is lost.
- **Firewall or intermediary device:** stateful filtering policies, NAT, or load balancers mishandle ACK packets or alter the path.
- **Asymmetric routing:** SYN-ACK travels back on one path, while ACK travels on another path and gets filtered by a device lacking matching state.
- **Incomplete capture:** the capture point fails to see the ACK even though the server may have received it on another interface, or offloading changes how packets appear.
- **Overloaded server:** packet processing, queues, or network resources are delayed, slowing reception/processing of the acknowledgment.
- **Routing or NAT changes:** inconsistent address/port mappings across packets of the same session.

Do not merely increase timeouts or retransmission limits to mask the symptoms. First determine whether the ACK leaves the client, reaches the server interface, and is processed by the server for the right socket.

## 11. Common Misconceptions

- **“If the third ACK is lost, the client immediately reverts to the SYN-SENT state.”** Incorrect. The client has already sent ACK and transitioned to ESTABLISHED; the server may still be in SYN-RECEIVED.
- **“The server resending SYN-ACK means it is creating a new connection.”** Incorrect. This is normally a retransmission of the response for the same handshake.
- **“If the final ACK is lost, that exact initial ACK packet must be resent by an ACK timer.”** In the handshake scenario, the server resends SYN-ACK to trigger re-acknowledgment; the client replies with a new ACK. TCP does not need a separate retransmission timer for pure ACKs on the client.
- **“Client connect succeeding proves the server received the ACK.”** Not necessarily. The client-side API may report the connection as established after sending ACK, while the ACK has not yet reached the server.
- **“Any lost ACK causes the connection to close.”** Incorrect. Cumulative ACKs, data retransmission, and ACKs piggybacked with data help TCP recover from many scenarios.
- **“Seeing duplicate SYN-ACKs proves a firewall is blocking ACK.”** Insufficient evidence. Captures at both ends and checks of routing, socket states, NAT, and logs are needed.

## 12. Self-Check

**Question 1:** After the third ACK is sent and lost, what are the typical states of the client and server?

**Answer:** The client has transitioned to ESTABLISHED; the server remains in SYN-RECEIVED because it has not received the ACK confirming its SYN.

**Question 2:** What does the server do when the timer waiting for the final ACK expires?

**Answer:** The server retransmits the SYN-ACK for the same handshake. When the client receives the duplicate SYN-ACK, the client sends the confirming ACK again.

**Question 3:** Can the client send data before receiving the duplicate SYN-ACK?

**Answer:** Yes. The first data segment can carry the ACK bit and an acknowledgment number confirming the server's SYN. If the server receives that valid segment, it can complete the handshake and process the data.

**Question 4:** What happens if the server continues not receiving the ACK or data carrying ACK?

**Answer:** The server can retransmit SYN-ACK according to its timer and eventually abandon the pending request when implementation limits are reached. The client may then encounter a timeout, data send error, or RST if the server has discarded the state.

**Question 5:** Why should packets be captured on both client and server when investigating duplicate SYN-ACKs?

**Answer:** A client-side capture shows whether ACK was sent out; a server-side capture shows whether ACK reached the receiving point. Comparing both sides helps distinguish packet loss in transit from capture omissions or host-level handling issues.

## Key Points to Remember

The third ACK confirms the server's SYN-ACK. If the ACK is lost, the client may already be in ESTABLISHED while the server remains in SYN-RECEIVED. The server will retransmit SYN-ACK; the client recognizes the duplicate packet and resends ACK. Initial data from the client can also carry the ACK confirming the server's SYN. If confirmation does not arrive after retransmissions, the server eventually abandons the pending request. When diagnosing, compare sequence/ACK numbers, states at both ends, retransmission timing, and captures at both client and server.
