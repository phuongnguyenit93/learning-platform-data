# TCP User Timeout and Unacknowledged Data

In TCP, an application can write data to a socket without receiving acknowledgment from the other side. Causes can include packet loss, broken links, intermediate devices filtering packets, or an unresponsive receiver. TCP will attempt retransmissions according to its mechanisms, but the application also needs a time limit to know when to give up on the connection. That limit is called the **TCP User Timeout**.

This lesson explains how unacknowledged data is retained and retransmitted, distinguishes User Timeout from other TCP timers, and shows how to configure and diagnose it using packet capture tools.

## Objectives

After this lesson, you can:

- Explain why **send()** succeeding does not mean data has reached the receiving application.
- Distinguish retransmission timeout (RTO), TCP User Timeout, keepalive, and persist timers.
- Describe how TCP handles unacknowledged data and zero receive window scenarios.
- Configure the wait limit for unacknowledged data on Linux using **TCP_USER_TIMEOUT**.
- Read signs of retransmission, duplicate ACK, zero window, and window update in packet captures.

## 1. Unacknowledged data in TCP

TCP provides a connection-oriented byte stream. Both ends use sequence numbers to identify byte positions in the stream and ACKs to confirm received data. Normal ACKs are cumulative: an ACK carrying value N indicates that the receiver is expecting byte N next, meaning bytes prior to N have been received contiguously. If both sides negotiate Selective Acknowledgment (SACK), the receiver can also report byte blocks received beyond that contiguous portion.

When an application calls **send()**, the operating system typically only confirms that data has been accepted into the local send buffer. TCP may segment and transmit the data later. The application cannot yet deduce that:

- Segments have left the sending host.
- The receiving host has received all bytes.
- The receiving application has read or processed the data.
- An application-layer transaction has been durably persisted.

A TCP ACK confirms byte receipt at the peer's TCP layer. It is not a business-level confirmation from the remote application. If the receiving host has ACKed the data but the server process crashes before handling the request, TCP still treats the data as acknowledged.

TCP retains information about sent but unacknowledged data so it can retransmit when necessary. If an ACK is lost, a segment may be retransmitted even though the receiver already received the original copy. TCP uses sequence numbers to detect duplicate bytes and avoid delivering duplicates to the application stream.

## 2. RTO and TCP User Timeout solve two different problems

**Retransmission Timeout (RTO)** is the time TCP waits for an ACK before retransmitting unacknowledged data. TCP estimates round-trip time (RTT) from prior exchanges. Under the RFC 6298 algorithm, RTO is calculated from smoothed RTT and RTT variation; when RTO expires, TCP retransmits data and typically increases the wait time exponentially to avoid sending aggressively over a troubled path. Fast retransmit can also be triggered by duplicate ACKs without waiting for RTO to expire.

**TCP User Timeout (UTO)** sets the time limit a TCP endpoint tolerates waiting for sent data to be acknowledged. If data remains unacknowledged when this limit expires, TCP can abort the connection and report an error to the application. UTO decides when continuing to hold the connection is no longer useful; it does not determine when individual retransmissions are sent.

| Mechanism | Question it answers | Typical action |
|---|---|---|
| RTO | Have we waited long enough for an ACK on the current transmission? | Retransmit unacknowledged segments. |
| User Timeout | Is the application still willing to wait for this data to be acknowledged? | Abort the connection when the wait limit expires. |
| Keepalive | Is an idle connection still reachable at the other end? | Send probes after an idle period. |
| Persist timer | Receiver is advertising a zero window; has the window reopened? | Periodically send window probes to check. |

For example, an application sets a 30-second wait limit. While data remains unacknowledged, TCP still executes retransmissions on the RTO schedule. If after 30 seconds the data is still unacknowledged, the User Timeout limit can cause the connection to be closed. The spacing between retransmissions is not necessarily 30 seconds and is not altered simply because the application sets User Timeout.

Do not treat an individual RTO value as the final lifetime of a connection. RTO varies with RTT and backoff; User Timeout is a connection/application-level wait limit.

## 3. TCP User Timeout Option and OS socket options

There are two related concepts that must be distinguished:

**TCP User Timeout Option** is described in RFC 5482. It is an on-the-wire TCP option that allows a TCP endpoint to advertise its desired User Timeout value for the peer to consider when deciding how long to wait for ACKs. Using the option depends on support and policy of the participating TCP stacks. This option does not replace sequence numbers, ACKs, or retransmission mechanisms.

**TCP_USER_TIMEOUT** on Linux is a local socket option. The application sets the maximum number of milliseconds that transmitted data may remain unacknowledged before TCP forcefully closes the connection. On Linux, this option also applies when data is held in the send buffer because the receiver advertises a zero receive window. A value of 0 restores the OS default behavior; it does not mean disabling all time limits.

Do not assume that setting a local socket option means that value is automatically advertised to the peer via an on-the-wire TCP option. These are two mechanisms in two different places. Support and configuration methods also differ across Linux, BSD, Windows, and other platforms.

## 4. When the receiver advertises a zero window

TCP uses the receive window to communicate how much data the receiver can still accept. If the receive buffer becomes nearly full, the receiver may advertise a window of 0. The sender then pauses sending new normal data until it receives a window update indicating the window has reopened.

To prevent both sides from waiting forever if a window update is lost, TCP uses a **persist timer**. The sender periodically transmits window probes to check whether the receive window has changed. Once the window reopens, the sender can resume transmitting queued data.

On Linux, **TCP_USER_TIMEOUT** also bounds how long data remains stalled due to a zero window. This is useful when an application cannot tolerate a peer holding a connection open for a long time without reading data. This detail is OS-dependent; when porting applications to other platforms, check the corresponding socket documentation.

A zero window does not automatically mean the network is dropping packets. It can indicate that the receiving application reads the socket too slowly, the receive buffer is full, or the receiving host is under heavy load. Inspect window updates and application state before concluding the network path is faulty.

## 5. Distinguishing User Timeout from keepalive and application-layer timeouts

Keepalive is useful for idle connections: no application data is in flight, so there are no new data ACKs to track. After a configured interval, TCP sends probes to check the peer. Keepalive and User Timeout therefore handle different situations:

- Idle connection with no data awaiting ACK: keepalive or application-layer heartbeats can help detect an unresponsive peer.
- Data waiting to be ACKed: User Timeout limits how long TCP continues holding the connection waiting for acknowledgment.
- TCP has received ACKs but the remote application does not reply to the request: a protocol or application-level timeout is needed. User Timeout does not measure business processing time.

For example, an HTTP client sends a request and receives ACKs for all request bytes. If the server hangs and sends no HTTP response, TCP User Timeout may never trigger because the data has already been acknowledged at the TCP layer. The client needs a deadline for the full request to avoid waiting indefinitely for a response.

For UDP, the protocol does not provide built-in ACKs, retransmission, or flow control like TCP. If an application using UDP needs reliability, the application or upper protocol must define its own ACKs, retries, and deadlines. TCP User Timeout does not apply to UDP sockets.

## 6. Configuring TCP_USER_TIMEOUT on Linux

A Linux application can set **TCP_USER_TIMEOUT** via **setsockopt()** on a TCP socket. The following example sets a 30-second limit:

~~~c
#include <stdio.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <netinet/tcp.h>

int timeout_ms = 30000;

if (setsockopt(fd, IPPROTO_TCP, TCP_USER_TIMEOUT,
               &timeout_ms, sizeof(timeout_ms)) == -1) {
    perror("setsockopt TCP_USER_TIMEOUT");
}
~~~

In this example:

- **fd** is the file descriptor of the TCP socket.
- The value is specified in milliseconds; **30000** corresponds to 30 seconds.
- The application must check the return value. If **setsockopt()** fails, handle the error instead of assuming the limit took effect.
- This option is specific to supporting operating systems such as Linux; cross-platform code must check for the availability of the constant and corresponding API.

Choose the timeout based on application requirements and network characteristics. Too short a limit can close connections during temporary network congestion or RTT spikes. Too long a limit forces the application to wait a long time before discovering a connection cannot make progress. Coordinate TCP limits with request deadlines, retry policies, and caller wait budgets.

## 7. Reading indicators with tcpdump and Wireshark

You can capture packets on the sending or receiving host using **tcpdump**. For example, capturing TCP traffic to a test server on port 443:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 \
  -w tcp-timeout.pcap \
  'host 192.0.2.10 and tcp port 443'
~~~

Open **tcp-timeout.pcap** in Wireshark and use the following display filters to narrow down the data:

| Display filter | Indicator to inspect |
|---|---|
| **tcp.analysis.retransmission** | Segments identified by Wireshark as retransmissions. |
| **tcp.analysis.fast_retransmission** | Fast retransmissions identified. |
| **tcp.analysis.duplicate_ack** | Duplicate ACKs; may relate to lost or out-of-order segments. |
| **tcp.analysis.zero_window** | Receiver advertising a receive window of 0. |
| **tcp.analysis.window_update** | Receiver signaling that the window has changed. |
| **tcp.flags.reset == 1** | Segments with the RST flag; check the sender and closure context. |

The **tcp.analysis.*** labels are Wireshark's analysis based on captured packets, not absolute conclusions about root cause. For instance, a segment may be flagged as a retransmission because the earlier packet did not appear in the capture, even if it actually traversed the network.

When investigating:

1. Locate the TCP flow using IP addresses and ports at both ends.
2. Follow sequence numbers and ACK numbers to identify which bytes remain unacknowledged.
3. Inspect time intervals between retransmissions and verify whether ACKs advance.
4. Check the receive window. If zero window appears, look for window updates and subsequent probes.
5. Expand TCP Options on SYN/SYN-ACK packets to see which options were actually exchanged, if verifying TCP User Timeout Option.
6. If possible, capture simultaneously at both ends. Comparing both captures helps determine whether packets are dropped before reaching the receiver or ACKs are dropped on the return path.
7. Correlate capture timestamps with application logs, socket errors, and timeout configurations.

Seeing retransmissions solely on the sending host does not prove the server is down. Segments might reach the server while ACKs are blocked on the return path; firewalls, NAT, network routes, or the receiver itself could also be at fault.

## 8. Diagnostic example

Suppose a client sends a request over TCP, but the return path fails to deliver ACKs:

- The application writes bytes to the socket; TCP places bytes in the send buffer and transmits segments.
- The client receives no ACK. When RTO expires, TCP retransmits unacknowledged data.
- Retransmissions continue according to TCP's timer and backoff policy.
- If data remains unacknowledged when User Timeout expires, TCP closes the connection and reports an error to the application.
- The application must log the error, decide whether to retry the request, and avoid assuming the server definitely did not process the request.

That last point is critical: a lost ACK does not prove the server failed to process the request. The server may have received and executed the operation, while the response or ACK was lost on the network. For side-effecting operations such as creating an order or changing payment state, the application should use a request ID/idempotency key and a result-lookup mechanism to retry safely.

Another scenario is a server advertising zero window because the server application reads data too slowly. The client may observe window probes without seeing the window reopen. When the local User Timeout limit expires, Linux can close the connection. In this case, investigate socket read speed and buffers on the server rather than simply increasing wait times on the client.

## 9. Common misconceptions

- **send() returning successfully means the server processed the data.** False; it usually only confirms the data was accepted into the local send buffer.
- **RTO and User Timeout are the same timer.** False; RTO triggers retransmissions, whereas User Timeout limits how long data may wait to be acknowledged.
- **Keepalive replaces User Timeout.** False; keepalive mainly checks idle connections, whereas User Timeout handles unacknowledged data.
- **Zero window means packets are being dropped.** Not necessarily; the receiver may be out of buffer space or reading data too slowly.
- **A TCP ACK means the remote application finished the transaction.** False; ACK only confirms bytes at the TCP layer.
- **TCP_USER_TIMEOUT behaves identically on every operating system.** False; APIs and implementation behavior depend on the platform.

## Conclusion

TCP needs retransmissions to handle packet loss, but retrying cannot continue indefinitely for every application. RTO controls when to retransmit; User Timeout limits how long to wait for data to be acknowledged; keepalive checks idle connections; the persist timer handles zero receive window situations. When diagnosing, combine sequence/ACK numbers, retransmissions, receive windows, dual-sided captures, and application logs to pinpoint where progress stalled.
