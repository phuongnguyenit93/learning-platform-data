# Exponential Backoff on Consecutive Timeouts

TCP uses a retransmission timeout (RTO) to handle data that is not acknowledged within the expected time. When RTO expires, the sender retransmits unacknowledged data and extends the wait time for the next attempt. If timeouts continue to occur, TCP typically doubles RTO after each expiration. This mechanism is called **exponential backoff**.

Backoff reduces the retransmission rate when the path is experiencing trouble, preventing the sender from continuously injecting more packets into a network that may be congested or unresponsive. In exchange, wait times can grow rapidly, causing the application to wait a long time before TCP recovers or reports an error. Therefore, TCP's RTO must be distinguished from application timeouts and business-layer retry policies.

After this lesson, you can:

- Explain the role of RTO and why TCP uses exponential backoff.
- Describe how RTO is estimated from SRTT and RTTVAR.
- Calculate the sequence of wait intervals when consecutive retransmission timeouts occur.
- Distinguish timeout-based retransmission from fast retransmit triggered by duplicate ACKs.
- Explain Karn's algorithm and how timestamps assist RTT measurement during retransmissions.
- Distinguish TCP RTO from application timeouts, keepalive, and persist timers.
- Investigate repeated timeouts using Wireshark, tcpdump, `ss`, `nstat`, and OS tools.

## 1. What situation does RTO address?

TCP numbers bytes and uses ACKs to confirm data has arrived contiguously at the receiver. When the sender transmits data and has not yet received an ACK, it needs a timer to avoid waiting indefinitely. RTO is the duration the sender waits before considering unacknowledged data potentially lost and performing a retransmission.

RTO needs to balance two goals:

- If RTO is too short, the sender may retransmit when the packet or ACK is merely delayed. This creates unnecessary retransmissions and can cause congestion control to reduce the sending rate.
- If RTO is too long, the sender recovers slowly when a segment is genuinely lost.

TCP estimates RTT from previous transmissions and ACKs to choose an appropriate RTO. Because network delay changes, RTO is not a fixed constant for every connection or every moment.

## 2. RTO is calculated from SRTT and RTTVAR

Two key quantities in RTO estimation:

- **SRTT (Smoothed Round-Trip Time):** an RTT estimate smoothed across multiple samples.
- **RTTVAR (RTT Variation):** an estimate of RTT variation.

According to the classic RTO algorithm in RFC 6298, after obtaining the first RTT sample `R`:

\[
SRTT = R
\]

\[
RTTVAR = R/2
\]

\[
RTO = SRTT + \max(G, 4 \times RTTVAR)
\]

Where `G` is the clock/timer granularity. For subsequent samples, the algorithm updates RTTVAR using the difference between the new RTT sample and the old SRTT, then updates SRTT:

\[
RTTVAR = (1-\beta)RTTVAR + \beta |SRTT - R|
\]

\[
SRTT = (1-\alpha)SRTT + \alpha R
\]

Commonly used values in the algorithm are \(\alpha=1/8\) and \(\beta=1/4\). RTO is then recalculated from SRTT and RTTVAR, applying minimum/maximum bounds according to the specification and implementation.

RTTVAR gives RTO an extra buffer when RTT fluctuates. If RTT rises abruptly, SRTT cannot immediately reflect the full increase; the variation component helps reduce the chance of premature timeouts.

## 3. Exponential backoff on consecutive RTO expirations

When RTO expires, TCP retransmits the earliest unacknowledged segment and doubles RTO for the next wait interval. If timeouts continue, RTO is doubled again, usually up to an upper limit defined by the TCP stack.

Illustrative example if initial RTO is 1 second:

| Wait step | Wait interval before next retransmission | Approximate cumulative wait time |
|---|---:|---:|
| Initial | 1 second | 1 second |
| First timeout | 2 seconds | 3 seconds |
| Second timeout | 4 seconds | 7 seconds |
| Third timeout | 8 seconds | 15 seconds |
| Fourth timeout | 16 seconds | 31 seconds |

```text
RTO:       1s      2s          4s                  8s
           |-------|-----------|-------------------|
Event:    send   timeout     timeout             timeout
                 retransmit  retransmit          retransmit
```

These numbers only illustrate the doubling rule. Starting RTO, minimum value, maximum limit, number of retransmissions, and when the application receives an error depend on the operating system, connection type, and configuration. Do not assume every system always starts at exactly 1 second or always stops after the same number of attempts.

### 3.1. Why double instead of waiting the same interval?

If a sender keeps retransmitting every 1 second while the peer or network path is unresponsive, it can continue generating load during an already abnormal situation. Exponential backoff spaces out retries:

- Reduces retransmission volume when the path cannot respond.
- Gives routers, peers, and the network path more time to recover.
- Limits multiple senders from retransmitting aggressively at the same time during a widespread outage.
- Reduces the risk of worsening congestion.

Backoff does not fix the underlying cause of connection loss. It only adjusts the retry cadence so TCP does not keep transmitting too frequently without receiving a response.

## 4. How does a timeout sequence unfold?

Suppose a client sends a segment to a server but does not receive an ACK. The segment may have been lost, the ACK may have been lost, or the network path may be interrupted.

```mermaid
sequenceDiagram
    participant C as TCP sender
    participant N as Network
    participant S as TCP receiver
    C->>N: Data segment
    Note over N: Segment or ACK may be lost
    N--xS: Segment does not reach receiver
    Note over C: RTO expires
    C->>N: Retransmit segment (RTO x 2 for next wait)
    N--xS: Still no response
    Note over C: RTO continues to expire and back off
    C->>N: Retransmit again
    S-->>C: ACK when path recovers
    Note over C,S: Sender continues transmitting under new TCP state
```

When the ACK finally arrives, the sender updates acknowledgment state and resumes data transmission. If attempts exceed TCP's retry policy or the application's wait deadline, the connection may fail with an error. The stop-retry policy differs across operating systems.

TCP typically retransmits unacknowledged data by sequence number. If a large segment was split into parts or SACK is active, the sender may choose what to retransmit based on reception state; do not assume every stack always resends the exact original packet verbatim.

## 5. Karn's algorithm and RTT sampling after retransmission

When a segment is retransmitted, the sender may receive an ACK without knowing whether it acknowledges the initial transmission or the retransmission. Thus, without a way to distinguish them, the measured RTT sample is ambiguous.

**Karn's algorithm** avoids taking RTT samples from retransmitted segments. The sender only updates the RTT estimator from transmissions where it can clearly identify which transmission the ACK corresponds to. This prevents feeding an unreliable timing sample into SRTT and RTTVAR.

The TCP Timestamp option can help distinguish transmissions in some cases by echoing the timestamp of received data. When an appropriate timestamp mechanism is used, the sender has additional information to measure RTT even after retransmission. Detailed handling depends on the TCP stack and RTT algorithm.

Karn's algorithm concerns the accuracy of RTT estimation; it does not replace exponential backoff. The two mechanisms work together: backoff adjusts wait times after timeouts, while Karn avoids updating RTT with ambiguous samples.

## 6. RTO timeout vs. fast retransmit

TCP can detect data loss before RTO expires if the receiver sends duplicate ACKs or SACKs indicating that later data arrived while leaving a gap.

| Mechanism | Signal | Typical behavior |
|---|---|---|
| Fast retransmit | Enough duplicate ACKs or loss evidence via SACK/modern algorithms | Retransmit early without waiting for RTO |
| RTO retransmission | No suitable ACK within RTO period | Retransmit unacknowledged data and back off RTO |

Fast retransmit typically recovers faster when enough subsequent data arrives to trigger duplicate ACKs. If the last segment of a burst is lost and no new segments arrive to generate duplicate ACKs, the sender may have to wait for RTO or use another probe/loss-detection mechanism.

When RTO expires, TCP usually treats it as a strong signal that the path has trouble and may reduce the congestion window more sharply than in fast recovery. Consequently, prolonged RTOs can noticeably impact throughput.

## 7. Distinguishing RTO from other TCP timers

TCP has multiple timers serving different purposes. Not every wait uses exponential RTO backoff.

| Timer/mechanism | Purpose | Is it RTO backoff for unacknowledged data? |
|---|---|---|
| Retransmission timer (RTO) | Detect whether unacknowledged data may be lost | Yes |
| Persist timer | Check whether a zero receive window has reopened | No; uses zero-window probes under a separate persist mechanism |
| Keepalive timer | Check whether the peer on an idle connection is still responsive | No; separate configuration and probe cadence |
| Delayed ACK timer | Give the receiver a short window to coalesce ACKs | No |
| TIME-WAIT timer | Hold state after closing a connection to handle old segments and final FIN retransmissions | Not normal data RTO |

For example, if the receiver advertises a zero window, the sender may pause new data and use persist probes. This is not a scenario where the sender is waiting for an ACK to a lost normal data segment. Do not interpret every periodic probe as a retransmission timeout.

## 8. TCP RTO and application timeouts

Applications often set timeouts for connect, read, write, or entire request operations. These timeouts operate at the application or socket API layer, whereas RTO is managed inside the TCP stack.

Examples:

- TCP may be backing off and continuing to retransmit in the background.
- An application's read timeout may expire before TCP finishes retransmitting.
- The application may cancel the socket when a deadline expires, closing the connection while TCP still has unacknowledged data.
- An HTTP library may retry the request on a new connection even though the old connection's TCP is still handling timeouts.

Therefore, timeouts should be designed by layer:

1. **Connect timeout:** limits the time to establish a TCP or higher-layer connection.
2. **Read/write timeout:** limits the time a single I/O operation waits for data or writability.
3. **Request deadline:** limits total processing time for a business request, including retries and internal steps.
4. **TCP retry policy:** controlled by the operating system, deciding how long to keep retransmitting before reporting an error.

Do not set application timeouts to infinity just because TCP is still trying. Nor should you set timeouts so short that the application constantly tears down connections during temporary high RTT.

## 9. Application-layer retries can amplify backoff

If an application retries a request on every timeout while the old connection's TCP is also retransmitting, the system can generate duplicated activity. When many clients time out and retry simultaneously, load can spike just as the server or network is degraded.

For example, an API client sets a 2-second deadline and retries immediately three times. If the server is overloaded, new requests arrive in bursts while old connections still hold state and unacknowledged data.

Principles to reduce retry storms:

- Use an overall deadline instead of unbounded retries.
- Use application-layer exponential backoff if the protocol permits, typically combined with random jitter so clients do not retry simultaneously.
- Cap the number of retries and total retry duration.
- Only retry errors that are likely transient; do not retry authentication or malformed-request errors.
- Use idempotency keys or request IDs for side-effecting operations to avoid duplicate processing.
- Limit concurrency and apply circuit breakers when a target service repeatedly fails to respond.

Application backoff and TCP backoff are two independent layers. If both operate simultaneously, total wait time can be longer than expected. Log the timing and reason for each retry attempt to avoid confusing an application retry with a TCP retransmission.

## 10. Example: calculating total wait time

Suppose a TCP sender starts with a 1-second RTO and times out four times in a row. Ignoring any upper cap, the wait intervals are 1, 2, 4, and 8 seconds. Total time from the initial send through four wait intervals is:

\[
T = 1 + 2 + 4 + 8 = 15\text{ seconds}
\]

If there is a maximum RTO cap, wait intervals after hitting the cap will stop doubling. Additionally, TCP may stop retransmitting earlier or later than this mark depending on OS policy and connection type.

If the application deadline is only 5 seconds, the application may time out and close the socket before TCP completes four wait cycles. This does not mean TCP attempted all four times; inspect application logs and kernel state to see which operation ended first.

## 11. Observing retransmission timeouts in Wireshark

Useful display filters:

```text
tcp.analysis.retransmission
tcp.analysis.rto
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.flags.syn == 1
tcp.flags.reset == 1
```

When analyzing:

1. Select the right TCP stream and transfer direction.
2. Find a segment with an unacknowledged sequence range.
3. Measure the elapsed time from the transmission to the next retransmission.
4. Compare consecutive wait intervals to see if they tend to grow exponentially.
5. Check duplicate ACK/SACK to see if fast retransmit occurred before RTO.
6. Check if an ACK arrives right after the retransmission; the original may have simply been delayed or its ACK lost.
7. Check FIN/RST or application socket closure to determine why the connection ended.

Wireshark infers RTO from the capture and may not know the kernel's exact internal timer. Missing packets in the capture, offloading, unsuitable capture points, or asymmetric ACKs can make analysis labels incomplete. Cross-check captures at both sender and receiver when possible.

## 12. Capturing packets with tcpdump

On Linux, save a connection's traffic to analyze retransmission timing:

```bash
# Replace address and port with the connection under investigation
sudo tcpdump -nn -i any 'host 198.51.100.60 and tcp port 443' -s 0 -w tcp-rto-backoff.pcap

# Quick view of sequence numbers, ACKs, flags, and timestamps
sudo tcpdump -nn -S -tttt -vvv 'host 198.51.100.60 and tcp port 443'
```

`-tttt` displays human-readable timestamps for comparing packets; `-S` displays absolute sequence numbers. Open the pcap in Wireshark to compare sequence ranges and retransmission timings.

If possible, capture simultaneously on client and server. If the sender retransmits while the receiver already received the original packet earlier, the receive-side capture confirms a spurious retransmission or an ACK lost on the return path.

## 13. Inspecting TCP metrics on Linux and Windows

### 13.1. Linux

`ss -ti` displays extended TCP socket information:

```bash
# View TCP state and retransmission/RTT info
ss -ti

# Filter connections to or from port 443
ss -ti '( sport = :443 or dport = :443 )'
```

Depending on kernel and iproute2, output may include `rto`, `rtt`, `rttvar`, `retrans`, `cwnd`, and other counters. This is useful for seeing current RTO and connection state; not all versions display the same fields.

You can check aggregate TCP counters:

```bash
nstat -az | grep -E 'TcpRetransSegs|TcpExtTCPTimeouts|TcpActiveOpens|TcpAttemptFails'
```

These counters are typically totals for the network namespace or system, not scoped to a single connection. Record values before and after a measurement window to compare the delta.

### 13.2. Windows

```powershell
# Aggregate TCP statistics
netstat -s -p tcp

# View TCP connections and PIDs
Get-NetTCPConnection |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
```

`netstat -s` provides aggregate statistics, while `Get-NetTCPConnection` shows socket states. To analyze exact retransmission times and gaps between transmissions, use Wireshark or an equivalent packet capture tool.

## 14. Easily confused scenarios

| Observation | Could be | What to check |
|---|---|---|
| Retransmissions spaced further and further apart | Exponential RTO backoff | Timestamps, sequence ranges, and socket RTO |
| Retransmission after a group of duplicate ACKs | Fast retransmit, not RTO | ACK/SACK and retransmission timing |
| SYN resent at increasing intervals | Connection establishment timeout | SYN/SYN-ACK, listener, firewall, and connect timeout |
| Periodic probes when Window is 0 | Persist timer | Advertised window and window updates |
| Application reports timeout while TCP remains connected | Application deadline shorter than TCP retry policy | Application logs, socket state, and capture |
| Many new requests appear after a timeout burst | Application-layer retry | Request IDs, idempotency, and retry schedule |

An incident can involve multiple mechanisms at once. For example, RTO backoff makes an old connection wait a long time while an application library opens a new connection and retries. In that case, looking only at retransmission counts is not enough to explain the load increase; correlate request logs with their corresponding TCP streams.

## 15. Isolation workflow for consecutive RTO expirations

1. **Identify the connection:** obtain the 4-tuple of IPs/ports, PID, and affected transfer direction.
2. **Check socket state:** view `rto`, `rtt`, `rttvar`, retransmissions, and TCP state if tools support it.
3. **Capture on both sides:** determine whether segments or ACKs are being lost, delayed, or blocked.
4. **Measure wait intervals:** compare retransmission timestamps to confirm backoff and RTO bounds.
5. **Distinguish fast retransmit:** check whether duplicate ACKs/SACKs triggered retransmissions before RTO expired.
6. **Check the network path:** routes, firewall, NAT, packet loss, queueing, MTU, and peer responsiveness.
7. **Cross-check the application layer:** connect/read/write timeouts, deadlines, retries, request IDs, and server logs.
8. **Assess impact:** observe whether congestion window, throughput, and new connection counts change abnormally.
9. **Remediate root cause:** fix the path, listener, or overload; adjust timeouts only when data proves the configuration is inappropriate.

## 16. Common misconceptions

- **"TCP always retransmits every second."** RTO is estimated from RTT/RTTVAR and backed off on consecutive timeouts.
- **"Exponential backoff grows indefinitely."** TCP stacks typically enforce an RTO cap and a retransmission stop policy; values depend on the implementation.
- **"Every retransmission is caused by RTO."** Fast retransmit or other loss-detection algorithms can retransmit before the timer expires.
- **"RTO and application timeout are the same thing."** RTO belongs to the TCP stack; application timeouts are set by the application or library.
- **"Karn's algorithm is how RTO is doubled."** Karn avoids taking ambiguous RTT samples from retransmitted segments; backoff is a separate timer adjustment mechanism.
- **"A zero-window probe is a retransmission of lost data."** Persist probes check a zero receive window, not a normal RTO.
- **"Increasing timeouts always fixes connections."** It may just prolong wait times and mask causes such as firewall blocks or a non-listening server.
- **"Application request retries are equivalent to TCP retransmissions."** Application retries are usually new requests that can create duplicate business side effects without idempotency.

## 17. Key takeaways

RTO tells TCP when unacknowledged data needs to be retransmitted. On consecutive timeouts, the sender typically doubles RTO after each retransmission, capped according to the TCP stack. This mechanism lowers the sending cadence when the network does not respond, at the cost of longer recovery times. RTO is estimated from SRTT and RTTVAR; Karn's algorithm avoids taking ambiguous RTT samples after retransmissions.

Distinguish RTO from fast retransmit, persist timer, keepalive, and application timeouts. When investigating, measure intervals between retransmissions, inspect ACKs/SACKs, capture at both ends, and correlate socket state with retry logs. Exponential backoff protects the network from overly dense retransmissions; it does not replace deadlines, idempotency, or fixing the root cause of connection loss.
