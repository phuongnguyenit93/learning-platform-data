# Keepalive: Idle Time, Probe Interval, and Probe Count

A TCP connection may transmit no data for a long period while the application still wants to keep the socket open for reuse. Meanwhile, the remote host may crash unexpectedly, lose power, lose network connectivity, or have its NAT/firewall state evicted by an intermediate device. When no data is flowing, one side may not yet know the connection is dead. **TCP keepalive** partially addresses this problem by sending small probes after an idle period and waiting for a response.

Keepalive has three timing parameters you typically need to understand:

- **Idle time:** the period of inactivity before sending the first probe.
- **Probe interval:** the wait time between probes when no suitable response has been received.
- **Probe count:** the number of unacknowledged probes the operating system allows before considering the connection failed.

These three parameters determine how quickly an unresponsive peer is detected and how much background traffic keepalive generates. They do not directly verify whether the remote application is healthy: if the remote host still has a running TCP stack while the application process is hung, the TCP stack can still answer probes.

After this lesson, you can explain the keepalive probe lifecycle, estimate failure detection time, enable and configure keepalive on a socket, distinguish keepalive from the retransmission timer and application-layer heartbeats, and read keepalive traces in Wireshark.

## 1. Why does an idle connection need keepalive?

TCP is a connection-oriented protocol. After the handshake completes, both sides can keep the socket in the ESTABLISHED state even when no data is being transferred. That state alone does not prove the network path is still working.

For example, an application maintains a long-lived connection to a server:

1. The client opens a TCP connection and exchanges data normally.
2. The application temporarily has no new requests; the socket remains in a pool.
3. A NAT router or firewall deletes the flow state after seeing no packets for a while.
4. The peer may have shut down or the link may have broken.
5. Only when the client sends data much later does it discover the connection is unusable via retransmissions or send/receive errors.

Keepalive sends periodic probes to check whether the TCP peer still responds on that connection. Probes can also help some intermediate devices refresh flow state, though you should not rely on this without knowing the device's timeout policy.

Keepalive is usually an opt-in per-socket option. If an application does not enable it, TCP does not automatically send keepalive probes for every idle connection. The operating system may provide global defaults, but usage still depends on socket options and platform configuration.

## 2. The three main parameters

### Idle time

Idle time is the duration a connection has no qualifying activity before the operating system starts probing. Once this period elapses, TCP sends the first probe.

A long idle time reduces the number of probes on quiet connections, but slows down detecting a vanished peer. A short idle time detects failures sooner, at the cost of extra background packets and potentially waking devices or applications more frequently.

Normal data activity on the connection typically refreshes the idle timer. Exact details on which packets reset the timer depend on the TCP stack and operating system; consult platform documentation when exact deadlines are needed.

### Probe interval

Probe interval is the wait between probes when the previous probe did not receive a valid response. A short interval detects failures faster after the first probe, but increases probe packet rate per unit time.

A long interval reduces background traffic but extends the time needed to determine that the peer is unresponsive. On networks with high latency or occasional packet loss, an interval that is too short can cause a healthy connection to be judged unresponsive.

### Probe count

Probe count is the number of unanswered probes the operating system permits before marking the connection as dead. Once the limit is reached, subsequent I/O operations may return an error; the socket and connection state are handled according to OS policy.

A low count detects failures faster but is more sensitive to transient packet loss. A high count tolerates packet loss better but holds broken connections longer.

| Parameter | Effect when increased | Effect when decreased |
|---|---|---|
| Idle time | Fewer probes; slower detection of dead peer | Probing starts earlier; more background traffic |
| Probe interval | Sparser probes; slower failure detection | Denser probes; faster failure detection but sensitive to packet loss |
| Probe count | Tolerates more unanswered probes; keeps broken socket longer | Abandons connection sooner; more vulnerable to transient packet loss |

## 3. Timeline of a probing sequence

Suppose a socket has keepalive enabled with these illustrative values:

- Idle time: 60 seconds.
- Probe interval: 10 seconds.
- Probe count: 5.

If the connection has no activity during this period and no probes are answered:

~~~text
Approximate time
0s       Connection becomes idle
60s      Probe 1
70s      Probe 2
80s      Probe 3
90s      Probe 4
100s     Probe 5
~110s    Peer may be declared unresponsive
~~~

Approximate detection time is commonly estimated as:

~~~text
Detection time ≈ Idle time + Probe interval × Probe count
~~~

For the example above:

~~~text
60 + 10 × 5 ≈ 110 seconds
~~~

This is an estimate for planning, not an exact guarantee for every operating system. When the first probe is sent, how long the final response is waited for, timer scheduling, and how probes are counted can vary across implementations. If you need a failure-detection SLA, measure on the exact target OS and version.

If the peer responds to a probe, the connection is still considered alive at the TCP level and the keepalive timer resumes the idle cycle. If application data is transmitted in the meantime, normal activity may reset the cycle without needing the next probe.

## 4. How do keepalive probes and responses work?

A keepalive probe is a special TCP segment used to check the peer. It is not an application business message and does not carry a custom application heartbeat.

At a high level:

1. The connection is ESTABLISHED and has been idle for the idle time.
2. TCP sends a probe to the peer on the same connection.
3. If the peer still holds valid TCP state, the peer's TCP stack typically replies with an ACK.
4. If no response is received, the sender waits one probe interval and tries again.
5. When unanswered probes reach the probe count, the operating system considers the peer unresponsive and reports an error to the application via the platform's API.

Some implementations construct a probe using a sequence number outside the current data window so the peer responds with an ACK. The exact representation in a packet capture depends on the implementation; do not confuse a probe with a normal byte of application data.

Possible outcomes:

- **Appropriate ACK:** the TCP peer is still responsive along the connection path.
- **RST:** the peer or an intermediate device indicates the connection is no longer valid; the socket may be reset.
- **No response:** the probe may have been lost, the peer may be down, the link may be broken, or a firewall/NAT may be dropping packets.

Keepalive cannot by itself distinguish with certainty among the causes of non-response. It only signals that the connection received no response within the configured limits.

## 5. Keepalive does not check application health

This is the most important limitation of TCP keepalive. Probes are handled at the operating system's TCP layer. A remote application may be down or deadlocked while the host still has an active TCP stack returning ACKs.

Examples:

- Server process hangs while the OS is still running: keepalive can still receive ACKs.
- Application worker is stuck in a database query: the TCP stack still answers probes.
- Service stopped accepting requests while the socket still exists: keepalive can still succeed.
- Host loses power or loses network connectivity completely: probes generally receive no ACKs.

If you need to verify that the application is still processing work, use an **application heartbeat** or application-protocol health check. For instance, the client sends a PING message and requires the server to return PONG within a time window. That reply is produced after the application processes logic, so it checks more layers than TCP keepalive.

| Mechanism | What does it check? | What can it detect? |
|---|---|---|
| TCP keepalive | Does the TCP peer still respond on the connection? | Peer/host unreachable, lost TCP state |
| Application heartbeat | Does the application receive and process check messages? | Hung workers, unresponsive service, certain app dependency failures |
| Health endpoint | Does the service pass defined health checks? | Status based on health check logic and dependencies |

These mechanisms complement each other. A system can use TCP keepalive to clean up abandoned sockets and application heartbeats to decide whether a session remains usable.

## 6. Distinguishing keepalive from other TCP timers

TCP has several timers serving different purposes. Do not use one timer as a substitute for another's role.

| Timer/mechanism | When is it active? | Purpose |
|---|---|---|
| Keepalive timer | Connection is idle and socket has keepalive enabled | Probe the peer after inactivity |
| Retransmission timer (RTO) | Data has been sent but not yet ACKed | Retransmit data when ACK does not arrive in time |
| Persist timer | Peer advertises a zero receive window | Send zero-window probes to detect when window reopens |
| Delayed ACK timer | Receiver has data to ACK and can delay ACK within limits | Reduce standalone ACKs |
| TIME-WAIT timer | Connection has reached the corresponding closing stage | Hold state to handle late segments and avoid confusion with new connections |

Keepalive is primarily for idle connections. If there is data waiting to be acknowledged, the retransmission timer and data recovery mechanisms are what matter. A connection experiencing continuous RTOs does not need keepalive to detect a problem.

The persist timer is also not keepalive. When rwnd is 0, the sender needs to check when the peer reopens its receive window. Zero-window probes serve flow control, not checking whether an idle connection is alive.

## 7. Enabling keepalive on Linux

Applications typically enable keepalive per socket using the `SO_KEEPALIVE` option. On Linux, timing and retry counts can be configured per socket using `TCP_KEEPIDLE`, `TCP_KEEPINTVL`, and `TCP_KEEPCNT` if supported by the kernel.

C example on Linux:

~~~c
#include <sys/types.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <unistd.h>
#include <stdio.h>

int enable_keepalive(int fd) {
    int enabled = 1;
    int idle_seconds = 60;
    int interval_seconds = 10;
    int probe_count = 5;

    if (setsockopt(fd, SOL_SOCKET, SO_KEEPALIVE,
                   &enabled, sizeof(enabled)) < 0) {
        perror("SO_KEEPALIVE");
        return -1;
    }

    if (setsockopt(fd, IPPROTO_TCP, TCP_KEEPIDLE,
                   &idle_seconds, sizeof(idle_seconds)) < 0) {
        perror("TCP_KEEPIDLE");
        return -1;
    }

    if (setsockopt(fd, IPPROTO_TCP, TCP_KEEPINTVL,
                   &interval_seconds, sizeof(interval_seconds)) < 0) {
        perror("TCP_KEEPINTVL");
        return -1;
    }

    if (setsockopt(fd, IPPROTO_TCP, TCP_KEEPCNT,
                   &probe_count, sizeof(probe_count)) < 0) {
        perror("TCP_KEEPCNT");
        return -1;
    }

    return 0;
}
~~~

The constants `TCP_KEEPIDLE`, `TCP_KEEPINTVL`, and `TCP_KEEPCNT` are common interfaces on Linux; other operating systems may use different names or APIs. Applications should check `setsockopt` return errors rather than assuming every option is supported.

### Viewing default values on Linux

~~~bash
# Idle time before first probe (seconds)
sysctl net.ipv4.tcp_keepalive_time

# Interval between probes (seconds)
sysctl net.ipv4.tcp_keepalive_intvl

# Unanswered probes before declaring failure
sysctl net.ipv4.tcp_keepalive_probes
~~~

On many Linux kernels, common defaults are 7200 seconds idle, 75 seconds interval, and 9 probes. Actual values may be altered by system configuration, containers, or applications; read them directly on the machine being diagnosed.

These sysctl settings are system defaults for sockets that do not set explicit values. Changing sysctl affects a broader scope than per-socket configuration, so understand which applications rely on defaults before adjusting them.

### Viewing socket timers

~~~bash
# View TCP sockets along with timers
ss -to state established

# View TCP details, timers, and connection info
ss -tin
~~~

Output depends on iproute2 and kernel versions. If you do not see a keepalive timer on a socket, verify whether `SO_KEEPALIVE` is enabled on the socket and whether the OS displays that timer type.

## 8. Configuring keepalive on Windows

Winsock supports `SO_KEEPALIVE` to enable keepalive on a socket. Windows provides the `SIO_KEEPALIVE_VALS` ioctl to configure idle time and probe interval in milliseconds for a socket.

Illustrative C/C++ example with Winsock:

~~~c
#include <winsock2.h>
#include <mstcpip.h>

int configure_keepalive(SOCKET s) {
    BOOL enabled = TRUE;
    tcp_keepalive settings = {0};
    DWORD bytes_returned = 0;

    settings.onoff = 1;
    settings.keepalivetime = 60000;      /* 60 seconds */
    settings.keepaliveinterval = 10000;  /* 10 seconds */

    if (setsockopt(s, SOL_SOCKET, SO_KEEPALIVE,
                   (const char *)&enabled, sizeof(enabled)) == SOCKET_ERROR) {
        return WSAGetLastError();
    }

    if (WSAIoctl(s, SIO_KEEPALIVE_VALS,
                 &settings, sizeof(settings),
                 NULL, 0, &bytes_returned,
                 NULL, NULL) == SOCKET_ERROR) {
        return WSAGetLastError();
    }

    return 0;
}
~~~

This example must be compiled in a Winsock application and linked against the appropriate library. `SIO_KEEPALIVE_VALS` configures idle time and interval; how probe count is configured can depend on Windows version and system TCP policies. Do not assume this API provides the same trio of per-socket options as Linux.

On Windows, check documentation for the OS version and active TCP configuration. Default keepalive policies may differ across versions and may be affected by system or application settings.

## 9. Keepalive and NAT/firewall timeouts

Stateful NAT and firewalls typically store state for a TCP flow. If no packets are seen for a long time, the device may delete the entry to free resources. When the application sends data later, packets may no longer be forwarded properly.

Keepalive probes generate traffic on idle connections and in some networks can refresh NAT/firewall state. However, there is no guarantee that every intermediate device treats a probe as sufficient traffic to keep a session alive. Timeout policies and packet handling depend on vendor, configuration, and network type.

When designing keepalive timings for a connection traversing NAT:

1. Determine the idle timeout of intermediate devices if possible.
2. Choose an idle time shorter than the timeout you want to avoid, accounting for timer drift and latency.
3. Choose interval/count appropriate for network latency and desired failure detection time.
4. Test on the real path, as mobile networks, VPNs, and enterprise networks can have different policies.
5. Do not use keepalive as a replacement for connection lifecycle management or application heartbeats.

If the idle time is longer than the NAT timeout, the NAT state may already be deleted before the first probe is sent. Conversely, an overly short idle time across millions of sockets can generate significant background traffic.

## 10. Estimating traffic and choosing parameters

Suppose a server maintains N idle connections and each connection sends one probe every T seconds when the peer does not respond. When all connections are in the probing state, the average probe rate is approximately:

~~~text
Probe rate ≈ N / T probes per second
~~~

For example, 20,000 connections with a 30-second interval:

~~~text
20,000 / 30 ≈ 667 probes/second
~~~

This is a simple estimate for the repeated probing state; actual traffic also depends on idle time, peer responses, retry counts, packet sizes, and whether timers are synchronized. If many sockets are created at the same time with the same parameters, probes can bunch into bursts; systems can stagger connection creation times or apply application-layer jitter where appropriate.

When choosing parameters:

- Prioritize the application's failure detection requirements rather than picking values just because an OS uses them by default.
- Ensure the interval is long enough relative to normal RTT and latency fluctuations.
- Choose a probe count that tolerates brief packet loss while still meeting detection deadlines.
- Account for concurrent connection count and total probe traffic.
- Evaluate NAT/firewall idle times along the path.
- Check battery and network impact on mobile devices.

There is no single optimal set of values for every application. A long-lived database connection, an SSH connection, and a device control session may have different failure-detection requirements.

## 11. Reading keepalive in Wireshark

In Wireshark, select the TCP stream and observe packets after an idle period. Keepalive is often identified by the tool from its sequence number and characteristic segment content.

Useful display filters:

~~~text
# TCP keepalive identified by Wireshark
tcp.analysis.keep_alive

# Keepalive ACK reply identified by Wireshark
tcp.analysis.keep_alive_ack

# View only one TCP stream
tcp.stream eq N

# TCP reset
tcp.flags.reset == 1
~~~

Analysis field names may vary by Wireshark version. If a filter is not recognized, expand TCP details and check the Analysis section or use autocomplete to find available fields.

When reading a trace:

1. Determine how long the connection was idle before the first probe.
2. Record the timestamp of each probe and the intervals between them.
3. Look for corresponding ACK replies.
4. If there is no ACK, check whether the next probe is sent according to the interval.
5. Look for RST or other packets that might terminate the connection.
6. Correlate the same timestamps with application logs and socket state on both ends.

A capture only on the sending side cannot prove packets reached the peer. If probes leave the client without ACKs, capture at the server or on the far side of the firewall to find where packets are dropped.

## 12. Workflow for diagnosing a closed idle connection

Suppose an application reports that a pooled socket fails after several minutes of inactivity:

1. **Verify whether the socket has keepalive enabled:** check application configuration or socket options.
2. **Read the three parameters:** actual idle time, interval, and probe count on the socket/OS.
3. **Check connection state:** see if the socket is still ESTABLISHED and whether any timer is running.
4. **Capture packets:** verify whether the first probe is sent after idle time and whether the peer ACKs it.
5. **Check NAT/firewall:** look for idle timeouts and session eviction logs.
6. **Compare with application heartbeat:** does TCP ACK success mean the application responds to requests?
7. **Measure failure time:** compare timestamps of the first probe, last probe, and when the application receives the error.
8. **Tune in a controlled way:** test idle/interval/count on a subset of connections, measuring background traffic and detection time before rolling out widely.

### Example: peer loses network connectivity

A socket is configured with 60-second idle, 10-second interval, count 5. After the peer loses network connectivity, the client receives no ACKs for probes. The client continues probing on schedule, then marks the connection failed after exceeding the retry limit. Detection time is roughly 110 seconds in the simple model; actual timing should be measured on the platform.

### Example: peer application hangs while host keeps running

The client sends keepalive probes and receives ACKs. This shows the TCP stack on the peer host is still responsive. If the application process is deadlocked, it may fail to process requests even though keepalive succeeds. An application-layer heartbeat or health check testing required functionality is needed.

## 13. Common misconceptions

- **Keepalive is not enabled automatically on every socket.** Applications generally must enable `SO_KEEPALIVE` or an equivalent option.
- **Idle time is not the maximum lifetime of every connection.** It is the idle period before probing begins.
- **Probe interval is not probe count.** Interval is the time between probes; count is the allowed number of unanswered probes.
- **A TCP ACK to keepalive does not prove the application is healthy.** The TCP stack can respond while the application process is hung.
- **Keepalive differs from the retransmission timer.** RTO recovers unacknowledged data; keepalive probes idle connections.
- **Keepalive does not guarantee preserving every NAT mapping.** Intermediate devices may have their own timeout policies.
- **Detection time does not always equal an exact formula.** Timer scheduling and implementation details change when failure is declared.
- **Reducing idle/interval/count too aggressively can create background traffic and false positives.** Balance detection speed against packet-loss tolerance.

## Self-check

1. A socket has an idle time of 90 seconds, probe interval of 15 seconds, and probe count of 4. Under the simple estimate, roughly how long does it take to detect an unresponsive peer?
2. Why can a hung server process still return ACKs to TCP keepalive?
3. A NAT deletes mappings after 5 minutes of inactivity. Why might a 10-minute idle time fail to preserve the mapping?
4. How do RTO and keepalive differ in trigger conditions and purpose?
5. There are 12,000 idle sockets and the probe interval is 20 seconds. Roughly what is the average probe rate while probing?

**Answer hints:** (1) About 90 + 15 × 4 = 150 seconds; actual time depends on how the OS handles the final attempt. (2) Keepalive is handled by the OS TCP stack without needing the application process to respond. (3) The NAT may delete state before the first probe is sent, leaving subsequent packets without a forwarding mapping. (4) RTO applies when sent data is unacknowledged and is used to retransmit; keepalive applies to idle sockets with the option enabled to probe the peer. (5) 12,000 / 20 = about 600 probes per second when all sockets are in their probing cycle.
