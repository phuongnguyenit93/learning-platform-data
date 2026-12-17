# Network Error Counters, Dropped Packets, and Operating System Buffers

When an application reports data loss, timeouts, or low throughput, the first question should not solely be "is the network dropping packets?". Packets can be dropped at many places: the NIC has no free receive descriptors, the driver cannot keep up, the kernel backlog fills up, IP/TCP/UDP discards packets, the socket receive buffer runs out of room, or the application's internal queue overflows. Each location has its own counters and remedies.

Network error counters are usually cumulative counts since boot, interface reset, or driver reset. A large absolute number does not prove an active incident; you must measure the increase over a time window and correlate it with real traffic. Similarly, increasing buffer sizes can absorb short bursts, but it cannot give a slow-processing system higher sustained throughput. Oversized buffers can also stretch wait times and increase memory pressure.

After this lesson, you will be able to:

- Trace the packet path from the NIC to the socket and application.
- Distinguish NIC/driver drops, kernel backlog drops, protocol errors, socket buffer drops, and application queue drops.
- Read Linux counters with `ip -s link`, `ethtool -S`, `nstat`, `/proc/net/snmp`, `ss -m`, and `netstat -s`.
- Read Windows counters with `Get-NetAdapterStatistics`, `Get-NetTCPStatistics`, `Get-NetUDPStatistics`, and Performance Monitor.
- Understand NIC RX/TX rings, NAPI/softnet backlog, listen backlog, and socket receive/send buffers.
- Distinguish TCP flow control from UDP datagram drops when receive buffers fill up.
- Measure counter deltas over time instead of concluding from a single snapshot.
- Choose appropriate buffers and evaluate their impact on latency, memory, and packet loss.
- Build a workflow to identify the first layer whose drop/error counter begins climbing.

## 1. Where can packets be dropped?

A packet passes through multiple queues and processing layers before reaching the application. Each layer has its own resource limits.

```text
                         RECEIVE PATH (RX)

 Network / wire
     |
     v
 NIC RX ring / DMA descriptors
     |
     v
 Driver + interrupt moderation + NAPI
     |
     v
 Kernel receive backlog (softnet)
     |
     v
 Ethernet / IP processing
     |
     v
 TCP or UDP processing
     |
     v
 Socket receive buffer
     |
     v
 Application recv()/recvfrom()
     |
     v
 Application work queue / worker


                         TRANSMIT PATH (TX)

 Application send()/sendto()
     |
     v
 Socket send buffer
     |
     v
 TCP/UDP + IP output processing
     |
     v
 Kernel qdisc / device transmit queue
     |
     v
 Driver + NIC TX ring
     |
     v
 Network / wire
```

Exact names and ordering can vary across OSes, drivers, offloads, virtual switches, containers, and NIC architectures. This diagram helps identify the main layers to inspect.

Common drop points:

1. **NIC RX ring:** the NIC receives a packet but has no free descriptor/buffer to DMA data into.
2. **Driver/NAPI/softnet:** CPU or receive processing cannot keep up with incoming packet rate.
3. **Kernel network backlog:** queued packets are dropped when the backlog fills or CPU time runs out.
4. **Protocol layer:** packets with header errors, checksum errors, bad fragments, or invalid state are dropped.
5. **Socket receive buffer:** the application does not read fast enough; UDP datagrams may be dropped when the buffer fills.
6. **Application queue:** the application reads packets, but internal queues/workers reject or drop new work items.
7. **Network path or middleboxes:** switches, routers, firewalls, NAT, or load balancers drop packets before they reach the host.

Host counters do not observe drops along the external network path. If a switch drops packets before the NIC, the host may show no corresponding counter increase.

## 2. How do errors, drops, discards, and packet loss differ?

Tools use different terminology. Typically:

- **Error:** a fault in the packet or during transmission/reception, such as CRC/FCS errors, framing errors, malformed packets, or driver errors.
- **Drop:** a packet discarded, usually due to buffer exhaustion, full queues, policy, or resource pressure.
- **Discard:** a packet dropped by policy or processing conditions; does not necessarily imply a physical error.
- **Packet loss:** sent packets failing to reach the destination expected by the application. This is an end-to-end observation and does not identify where the loss occurred.
- **Retransmission:** TCP resending data because an ACK did not arrive in time or loss was detected. Retransmissions are a clue that may indicate loss/congestion, not a direct drop counter.

An interface with `RX errors = 0` can still lose packets in socket buffers or routers. Conversely, increasing `RX dropped` on an interface does not prove packets were lost on the wire; the drop may have occurred after the NIC received the packet.

### Cumulative counters and rates

Suppose `rx_dropped` reads 1,000,000. If that counter accumulated months ago and did not increase during the incident, it is not evidence of current packet loss.

Measure the delta:

\[
\text{drop rate} = \frac{C(t_2)-C(t_1)}{t_2-t_1}
\]

where `C(t)` is the counter at time `t`. You can also compute the drop ratio relative to received packets:

\[
\text{drop ratio} = \frac{\Delta drops}{\Delta packets + \Delta drops}
\]

Apply this formula only when both counters share matching scope and semantics. Never sum counters across different layers as though they were disjoint, because the same packet can be counted at multiple points or counters may use different units.

## 3. NIC rings and descriptors

NICs normally use ring buffers containing descriptors to coordinate DMA with the driver. On RX, descriptors tell the NIC which memory regions can receive incoming packets. The driver replenishes new descriptors after processing old packets.

If packets arrive faster than the driver/CPU can replenish descriptors, the RX ring runs out of entries. Depending on hardware, the NIC or driver records missed packets, no-buffer errors, or ring overflows.

On TX, the driver places descriptors pointing to outbound buffers into the TX ring. If the device or queue cannot drain them fast enough, the transmit queue backs up; exact behavior depends on the driver and qdisc.

### Checking rings on Linux

```bash
sudo ethtool -g eth0
```

Output usually displays `Pre-set maximums` and `Current hardware settings` for RX/TX rings. Not every NIC allows changing ring size; queue counts and hardware limits vary.

In a lab, you can test raising the RX ring if supported by the driver:

```bash
sudo ethtool -G eth0 rx 2048
```

`2048` is only an example. Use only values allowed by the driver/NIC, record initial settings, and re-measure drops, latency, and memory. Larger rings absorb bursts better, but also hold packets longer and consume resources; they do not fix sustained CPU processing bottlenecks.

### NIC/driver counters

```bash
sudo ethtool -S eth0
```

Drivers may expose counters such as:

- `rx_missed_errors`, `rx_no_buffer`, `rx_discards`.
- `rx_crc_errors`, `rx_length_errors`, `rx_frame_errors`.
- `tx_dropped`, `tx_errors`, `tx_timeout`.
- Per-queue RX/TX counters.

Field names are not fully standardized; each NIC/driver uses its own names and semantics. Read driver documentation or counter descriptions rather than guessing purely from similar names.

## 4. Drivers, interrupt moderation, and NAPI

NICs can signal incoming packets via interrupts. Raising an interrupt for every single packet at high rates would spend excessive CPU time servicing interrupts. Interrupt moderation allows the NIC to coalesce notifications by time or packet count. Linux NAPI combines interrupts with polling to process batches of packets more efficiently.

Under heavy load, receive processing can fall behind:

- CPUs spend substantial time in softirq/network processing.
- One RX queue or CPU saturates while other CPUs sit idle.
- NAPI polling hits its budget and must defer remaining work to the next cycle.
- Packets build up in the backlog or get dropped.

Do not disable interrupt moderation arbitrarily. Reducing coalescing may trim latency at low load, but spikes interrupt rates and overloads CPUs at high load.

### Checking CPU and interrupts on Linux

```bash
cat /proc/interrupts
cat /proc/softirqs
top
mpstat -P ALL 1
```

`mpstat` belongs to the `sysstat` package and may not be preinstalled. Watch `NET_RX`/`NET_TX` in `/proc/softirqs` and NIC IRQs in `/proc/interrupts`. Rapid growth on a single CPU can suggest queue/IRQ affinity imbalance; cross-check RSS and driver configuration.

## 5. Kernel receive backlog and `softnet_stat`

After the driver receives a packet, the kernel processes it in the receive path. Linux uses per-CPU backlogs and scheduling/polling mechanisms. If packets arrive faster than the kernel can process them, the backlog may drop packets or processing may be deferred.

Linux exposes related counters in `/proc/net/softnet_stat`. This file typically contains one line per CPU. Fields are formatted in hexadecimal, and exact column ordering/meanings depend on kernel version.

Commonly watched fields on Linux:

- `processed`: packets processed on the softnet path.
- `dropped`: packets dropped because the backlog/processing resources could not keep up.
- `time_squeeze`: times processing stopped/deferred due to exhausting budget or time slice in a poll cycle.

Do not hardcode a fixed script assuming every kernel has the exact same number of columns. Check kernel documentation or monitoring tools compatible with your running version. Values in the file are cumulative per-CPU counters.

### Quick inspection with `nstat` and `/proc`

```bash
nstat -az
cat /proc/net/softnet_stat
```

`nstat` reads SNMP/IP/TCP counters exported by the kernel; `softnet_stat` adds receive-path processing info. Take two snapshots and compare per CPU to see which counters rose during the incident.

### `net.core.netdev_max_backlog`

Linux provides the sysctl `net.core.netdev_max_backlog`, controlling packet backlog limits in part of the receive path when arrivals outpace processing. Inspect with:

```bash
sysctl net.core.netdev_max_backlog
```

Increasing this value can absorb larger bursts, but also increases queuing delay and memory usage. If CPU processing falls behind over sustained periods, a larger backlog merely delays when drops begin.

## 6. IP layer: header errors, fragments, and discards

Packets can be discarded before reaching TCP/UDP due to IP errors or routing/filter policies.

Situations:

- Invalid IPv4/IPv6 headers.
- Bad IPv4 header checksum (IPv4; IPv6 has no header checksum).
- Fragments failing reassembly due to missing fragments or timeout.
- Packets dropped by route/policy, firewall, or resource limits.
- Expired TTL/Hop Limit or packets dropped by network rules.

IP counters appear in `nstat`, `/proc/net/snmp`, `/proc/net/netstat`, or OS tools. Example Linux names:

| Counter | General meaning |
|---|---|
| `IpInReceives` | IP datagrams received at the IP layer |
| `IpInHdrErrors` | IP header errors upon reception |
| `IpInAddrErrors` | Destination address/routing errors as counted by the kernel |
| `IpInDiscards` | IP datagrams discarded without necessarily having header errors |
| `IpReasmFails` | IPv4 fragment reassembly failures |
| `IpOutDiscards` | Outbound IP datagrams discarded |

Names and availability depend on kernel/OS. IP counters do not fully capture drops from netfilter firewalls, XDP, or external network devices; inspect counters at those layers as well.

## 7. TCP counters: retransmissions and connection errors

TCP implements ACKs, retransmissions, flow control, and congestion control. When packets are lost or ACKs fail to return, TCP retransmits data. Thus, TCP retransmissions are a useful signal, though they do not pinpoint where a drop occurred.

Common Linux counters in `nstat` or `netstat -s`:

| Counter | General meaning |
|---|---|
| `TcpActiveOpens` | TCP active opens, typically client `connect()` calls |
| `TcpPassiveOpens` | TCP passive opens, typically server accepting connections |
| `TcpAttemptFails` | Failed connection attempts as counted by the kernel |
| `TcpEstabResets` | Established connections reset |
| `TcpRetransSegs` | TCP segments retransmitted |
| `TcpInErrs` | Received TCP segments with errors per kernel accounting |
| `TcpOutRsts` | TCP RST segments sent |

Increasing `TcpRetransSegs` can stem from loss, congestion, reordering, an unresponsive peer, or capture/stack issues. To determine the cause, check RTT, RTO, duplicate ACKs, SACKs, congestion window, captures on both ends, and socket states.

### Retransmission ratio

You can track delta `TcpRetransSegs` against delta sent segments, provided both counters share scope and you understand how the kernel counts them. A persistently high ratio warrants investigation; occasional retransmissions on lossy paths do not automatically indicate an application outage.

## 8. UDP counters: receive errors and buffer errors

UDP does not automatically retransmit datagrams. If datagrams arrive at a socket whose receive buffer is full, the kernel may drop them and increment relevant counters.

Common Linux counters:

| Counter | General meaning |
|---|---|
| `UdpInDatagrams` | UDP datagrams delivered to sockets/processed per kernel accounting |
| `UdpNoPorts` | Datagrams arriving at ports with no matching listener |
| `UdpInErrors` | Aggregate UDP receive errors, potentially including buffer/error conditions |
| `UdpRcvbufErrors` | Datagrams dropped due to insufficient receive buffer/socket queue space |
| `UdpSndbufErrors` | Send errors related to send buffer/resource limits |
| `UdpOutDatagrams` | UDP datagrams transmitted per kernel accounting |

Counters can vary across kernel versions and OSes. On Linux, `UdpRcvbufErrors` rising while traffic arrives at a socket is an important clue for receive buffer pressure, though it must be correlated with the specific socket, namespace, and application.

Check with:

```bash
nstat -az | grep -E 'Udp|IpInDiscards|IpInErrors'
netstat -su
cat /proc/net/snmp
```

`UdpNoPorts` usually indicates packets arriving at a port with no bound receiving socket; it is not the same as receive buffer drops. If a sender gets no reply, do not assume the buffer is full: the receiver may not be bound, a firewall may be dropping traffic, or datagrams may never have reached the host.

## 9. Socket receive and send buffers

Socket buffers are kernel memory holding data waiting to be read by the application or sent by the OS. This is a different layer from NIC rings and the kernel network backlog.

- **Receive buffer (`SO_RCVBUF`):** holds received data until the application reads it.
- **Send buffer (`SO_SNDBUF`):** holds data written by the application before/during transport processing and transmission.

If an application reads slowly, the receive buffer fills. With TCP, the receive window can shrink as the buffer fills, creating flow control and slowing or pausing the sender. With UDP, datagrams are not buffered indefinitely; once the receive queue fills, newly arriving datagrams can be dropped.

### Inspecting socket memory on Linux

```bash
ss -u -a -m -n
ss -t -a -m -n
```

Combine with `ss -p` to tie sockets to processes if permissions allow:

```bash
sudo ss -uanmp
sudo ss -tanmp
```

`Recv-Q` on established TCP sockets usually shows bytes waiting for the application to read. `ss -m` shows memory accounting and buffer limits. Do not treat all `skmem` values as pure payload bytes; they are kernel memory accounting numbers.

### Setting buffers in Python

```python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

requested = 1 * 1024 * 1024  # 1 MiB, test value only
sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, requested)

effective = sock.getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF)
print("requested receive buffer:", requested)
print("reported receive buffer:", effective)

sock.bind(("127.0.0.1", 50000))
```

Returned values and how the kernel applies them depend on the OS. On Linux, the kernel often accounts for overhead and may report a value larger than requested; maximum sizes are also capped by sysctls and permissions. Do not assume `getsockopt()` always returns the exact byte count passed to `setsockopt()`.

## 10. Buffer-related Linux sysctls

Common parameters inspected:

```bash
sysctl net.core.rmem_default
sysctl net.core.rmem_max
sysctl net.core.wmem_default
sysctl net.core.wmem_max
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_wmem
sysctl net.ipv4.udp_mem
sysctl net.core.netdev_max_backlog
```

General meanings:

| Parameter | Scope |
|---|---|
| `net.core.rmem_default` | Default core/socket receive buffer per Linux semantics |
| `net.core.rmem_max` | Cap on application-requested `SO_RCVBUF` per Linux semantics |
| `net.core.wmem_default` | Default send buffer |
| `net.core.wmem_max` | Cap on application-requested `SO_SNDBUF` |
| `net.ipv4.tcp_rmem` | Min/default/max for TCP receive autotuning |
| `net.ipv4.tcp_wmem` | Min/default/max for TCP send buffer autotuning |
| `net.ipv4.udp_mem` | System-wide UDP memory thresholds, typically measured in memory pages |
| `net.core.netdev_max_backlog` | Packet backlog limit in part of the receive path when processing falls behind |

TCP autotuning and socket options interact specifically. Raising `rmem_max` does not mean every TCP socket immediately receives a larger buffer; the application, autotuning, memory pressure, and other limits jointly determine effective sizing.

### Checks before tuning

- Record current values.
- Identify which counter is rising and at which layer.
- Estimate concurrent socket counts and per-socket memory consumption.
- Test on a lab host or canary service first.
- Monitor throughput, latency, memory, drops, and queue depth afterward.
- Prepare a rollback plan if results degrade.

Never crank every buffer to maximum just to silence one counter. A service holding tens of thousands of sockets with oversized buffers can consume massive amounts of RAM.

## 11. NIC rings, kernel backlogs, and socket buffers do not replace one another

Three buffer types are often conflated:

| Buffer / queue | What does it hold? | Common signs when full | How to inspect |
|---|---|---|---|
| NIC RX ring | Descriptors/buffers for NIC to receive frames | Missed/no-buffer/driver drops | `ethtool -g`, `ethtool -S` |
| Kernel receive backlog | Packets awaiting kernel processing | softnet drops / time squeeze | `/proc/net/softnet_stat`, `nstat`, backlog sysctl |
| Socket receive buffer | Data delivered to socket awaiting app read | UDP `RcvbufErrors`; TCP receive window shrinking / flow control | `ss -m`, `nstat`, socket metrics |
| Application work queue | Work items/payloads awaiting workers | Drops/rejections per app policy | App queue depth/drop metrics |
| TCP listen accept queue | Completed connections awaiting `accept()` | Listen overflows/drops, client delays/failures | `ss -ltn`, `nstat`, application accept rate |

Enlarging socket buffers will not fix NIC RX ring overflows. Enlarging NIC rings will not fix an application that stops reading sockets. Raising listen backlog will not fix a wedged worker pool. Before tuning, verify which queue is actually filling up.

## 12. TCP flow control when receive buffers fill

TCP uses a receive window so the receiver can advertise how much additional data it can accept. If an application reads slowly, the receive buffer fills and the advertised window shrinks. The sender throttles unacknowledged data in flight to fit the window; if the window hits 0, the sender pauses and uses persist probes to check when the receiver opens up again.

This is TCP-supported backpressure between two endpoints. It is not packet loss in the usual sense, though the application observes lower throughput or higher latency.

When diagnosing:

- Check `Recv-Q` and socket memory on the receiver.
- Check whether the application reads the socket continuously or blocks on other work.
- Inspect advertised windows and zero-window events in Wireshark.
- Check whether the sender is window-limited or congestion-limited.

Do not simply raise the receive buffer while ignoring a slow consumer. If the application cannot keep up with incoming data, a larger buffer only makes data wait longer.

## 13. Full UDP receive buffers and datagram drops

UDP has no receive window or automatic retransmissions. If datagrams arrive at a socket whose receive queue is full, the kernel may discard them. The sender may have no indication unless the application protocol implements ACKs or feedback.

To reduce drops:

- Ensure the receive loop drains the socket promptly and does not perform heavy work inline inside the read loop.
- Decouple datagram reception from processing with bounded queues and explicit drop/reject policies.
- Size `SO_RCVBUF` based on burst size and memory budget.
- Rate-limit datagrams at the sender and use appropriate congestion control.
- Monitor `UdpRcvbufErrors`, socket drop counters, and application queue drops.
- If reliable delivery is required, add ACKs/retries/deduplication or choose a suitable transport.

Raising `SO_RCVBUF` helps absorb short bursts. If the average arrival rate exceeds the application's processing rate, the buffer will still fill up over time.

## 14. Send buffers and transmit congestion

If an application writes faster than the kernel/NIC/peer can drain, the send buffer grows. With TCP, `send()` may block or return `EAGAIN` on non-blocking sockets when space runs out; data accepted by the stack still awaits ACKs. With UDP, send buffer/resource pressure can cause send calls to fail; UDP has no mechanism that automatically waits for a peer to read.

Check:

- `Send-Q` on TCP sockets.
- Socket memory with `ss -m`.
- `TcpRetransSegs`, RTT, and congestion window.
- TX queue/driver counters and qdisc drops.
- CPU, NIC link speed, and peer read speed.

Do not assume a high `Send-Q` always means the NIC TX ring is full. Data may simply be awaiting ACKs due to peer/path delay or constrained by congestion/receive windows.

## 15. Queuing delay and bufferbloat

Buffers absorb bursts, but overly large buffers can force packets to sit in queues for long periods before processing or transmission. This phenomenon is commonly called bufferbloat when deep queues introduce high latency under load.

For example, a queue holding several megabytes of packets on a slow link can make new packets wait noticeably even with zero packet loss. Ping latency climbing whenever uploads/downloads saturate the link is a classic sign to examine queuing and `qdisc`.

What to balance:

- Buffers large enough to absorb reasonable bursts.
- Bounded queues to avoid runaway latency.
- Appropriate AQM/`qdisc` to manage queues and congestion.
- Application deadlines to discard stale data.
- Measuring latency percentiles under load, not throughput alone.

For real-time UDP traffic, stale packets often lose all value. Dropping stale packets or retaining only the latest state can be far better than accumulating a deep queue.

## 16. Linux: layer-by-layer inspection commands

### 16.1. Interface counters

```bash
ip -s link show dev eth0
cat /proc/net/dev
```

`ip -s link` normally displays RX/TX bytes, packets, errors, and dropped counts. `/proc/net/dev` provides text-based interface counters. This is the starting point to see whether errors or drops are climbing on an interface.

### 16.2. NIC/driver counters

```bash
sudo ethtool -S eth0
sudo ethtool -g eth0
sudo ethtool -l eth0
```

`-S` displays driver-specific statistics; `-g` displays ring parameters; `-l` displays channel/queue counts if supported.

### 16.3. Kernel/protocol counters

```bash
nstat -az
netstat -s
cat /proc/net/snmp
cat /proc/net/netstat
cat /proc/net/softnet_stat
```

`nstat -az` prints absolute values of SNMP counters including zero counters; `-a` ignores `nstat`'s delta history. `netstat -s` prints a snapshot of protocol statistics. To measure deltas, take two timestamped snapshots and subtract, watching for interface/host counter resets. `/proc` files are helpful when higher-level tools are unavailable.

### 16.4. Socket buffers and queues

```bash
sudo ss -tuanmp
sudo ss -ti
```

Inspect `Recv-Q`, `Send-Q`, socket memory, RTT, retransmissions, and state by PID/port.

### 16.5. Qdisc and TX queues

```bash
tc -s qdisc show dev eth0
```

`qdisc` counters reveal backlog, drops, overlimits, and requeues. Drops at `qdisc` occur in the TX software queue; they are separate from RX rings or socket receive buffers.

## 17. Windows: interface and protocol counters

Windows provides numerous counters via PowerShell and Performance Monitor.

### Adapter statistics

```powershell
Get-NetAdapter
Get-NetAdapterStatistics -Name "Ethernet"
```

Common properties include:

- `ReceivedBytes`, `ReceivedUnicastPackets`, and other packet counts.
- `ReceivedDiscarded` and `ReceivedErrors`.
- `OutboundBytes`, `OutboundUnicastPackets`.
- `OutboundDiscarded` and `OutboundErrors`.

Property names can differ by Windows build and driver. `Discarded` usually indicates discarded packets; `Errors` indicates errors as reported by the driver. Inspect live output and adapter documentation for exact semantics.

### TCP and UDP statistics

```powershell
Get-NetTCPStatistics
Get-NetUDPStatistics
netstat -s
```

These objects expose connection failures/resets, segments received/sent/retransmitted, datagrams received/sent, and receive errors. Property names may change across Windows versions; run `Get-NetTCPStatistics | Format-List *` or `Get-NetUDPStatistics | Format-List *` to list available fields.

### Performance Monitor

Useful Performance Monitor counters:

- `Network Interface`: packets/bytes sent/received, packets received discarded/errors, output queue length if exposed by driver.
- `TCPv4`/`TCPv6`: connection failures, segments retransmitted, and segment rate.
- `UDPv4`/`UDPv6`: datagrams received, received errors, and datagrams sent.
- Process: thread count, CPU, working set, and handle count.

Counter objects/instances vary with OS language, adapters, and builds. Pick the exact NIC instance; `_Total` can mask a single faulty adapter.

### Packet Monitor (PktMon)

On Windows versions supporting PktMon, it tracks packets across network stack components and records drop reasons. View help for your running version:

```powershell
pktmon help
pktmon counters
```

Capture syntax, filtering, and ETL-to-PCAPNG conversion depend on Windows version. Before running captures, check `pktmon help start`, `pktmon help filter`, and `pktmon help etl2pcap`. PktMon shows which host component dropped a packet; it does not directly show external network drops.

## 18. Measuring counters over time

Never take just one snapshot. Capture two or more snapshots over a known time interval and workload.

Linux example:

```bash
ip -s link show dev eth0
nstat -az | grep -E 'TcpRetransSegs|UdpRcvbufErrors|UdpInErrors|IpInDiscards'
sleep 10
ip -s link show dev eth0
nstat -az | grep -E 'TcpRetransSegs|UdpRcvbufErrors|UdpInErrors|IpInDiscards'
```

`sleep 10` illustrates a measurement window. In real environments, use a metrics system for steady sampling and accurate timestamps. Avoid tight shell polling loops on an overloaded host.

PowerShell example:

```powershell
$before = Get-NetAdapterStatistics -Name "Ethernet"
Start-Sleep -Seconds 10
$after = Get-NetAdapterStatistics -Name "Ethernet"

[pscustomobject]@{
    RxErrorsDelta = $after.ReceivedErrors - $before.ReceivedErrors
    RxDiscardedDelta = $after.ReceivedDiscarded - $before.ReceivedDiscarded
    TxErrorsDelta = $after.OutboundErrors - $before.OutboundErrors
    TxDiscardedDelta = $after.OutboundDiscarded - $before.OutboundDiscarded
}
```

Verify property names on your actual adapter/Windows version. If a property is missing, run `Get-NetAdapterStatistics | Format-List *` to find the matching name. When an adapter resets or a counter wraps, simple subtraction can go negative; detect resets and re-baseline.

## 19. Mapping symptoms to likely drop layers

| Symptom | Counter/layer to check first | Next check |
|---|---|---|
| Rising RX errors | NIC/driver | CRC/FCS, cables/optics, switch port, driver, and link negotiation |
| Rising RX dropped or missed | NIC ring/driver | Ring size, queue distribution, CPU/NAPI, RX queue drops |
| Rising softnet drops | Kernel receive processing | CPU, per-CPU backlog, IRQ/RSS, `netdev_max_backlog` |
| Rising `IpInHdrErrors` | IP layer | Headers/fragments, offloads/driver, packet capture |
| Rising `UdpRcvbufErrors` | UDP socket receive buffer | `SO_RCVBUF`, receive loop, app queue, and datagram rate |
| Rising `TcpRetransSegs` | TCP / network path | RTT, congestion, ACKs, receiver window, and dual-end capture |
| Rising `Recv-Q` | Socket / application consumer | Workers, event loop, blocking I/O, internal queues |
| Rising `Send-Q` | TCP send path / peer / path | Slow peer reading, zero window, loss, congestion, `qdisc` |
| Rising qdisc drops | TX software queue | Egress rate, shaping, `qdisc`/AQM, and NIC queues |
| Packets reach NIC, app misses them | Kernel / socket / app | Firewall, protocol counters, socket buffers, bind/port, and app queues |

This is an investigative guide, not a rigid 1:1 mapping. Some drivers combine multiple drop reasons into a single counter; some OSes do not expose counters at every layer.

## 20. Workflow to find the first drop point

Proceed from outside in, taking counters before and after the same load window:

1. **Verify the sender:** did the sending application actually call `send`/`sendto` successfully and log byte/datagram counts?
2. **Verify the path:** do captures at the sender or a switch mirror show packets leaving the host?
3. **Check NIC RX/TX:** are interface/driver errors, drops, missed/no-buffer, or per-queue stats climbing?
4. **Check kernel backlog:** are softnet `dropped`/`time_squeeze` or receive-processing CPU climbing?
5. **Check protocol counters:** are IP/UDP errors, TCP retransmissions, resets, or fragment counters rising?
6. **Check sockets:** `Recv-Q`, `Send-Q`, `ss -m`, `SO_RCVBUF`/`SO_SNDBUF`, and socket drop counters.
7. **Check the application:** receive loop, worker pools, bounded queues, drop/reject counters, and handler latency.
8. **Compare both ends:** if the sender sees packets leave but the receiver NIC sees nothing, inspect switches/routers/firewalls/NAT/LBs in between.
9. **Change one variable:** tune rings, backlogs, or socket buffers only when counters prove that exact layer is constrained.
10. **Re-measure:** compare drop rate, throughput, P95/P99 latency, CPU, and memory under the same workload.

If multiple counters climb together, look for the counter at the earliest layer in the packet path and when it started rising. Packets dropped at an early layer may never show up in downstream counters.

## 21. Common misconceptions

- **"RX dropped equals packets lost on the wire."** No. Packets may have reached the NIC and then dropped in the driver, backlog, or host processing.
- **"Zero RX errors means zero packet loss."** No. Socket buffers, kernel queues, or middleboxes can still drop packets.
- **"A large counter proves an ongoing incident."** No. Counters are usually cumulative; check deltas during the incident window.
- **"Increasing every buffer eliminates packet loss."** No. Buffers only absorb bursts; sustained overload still fills queues and inflates latency.
- **"NIC rings, netdev backlog, and socket receive buffers are the same queue."** No. They sit at distinct layers with separate counters and settings.
- **"TCP retransmission count is the exact number of dropped packets."** No. It counts retransmitted segments per kernel semantics and does not identify where loss happened.
- **"UDP sendto() returning success means the receiver got it."** No. UDP has no automatic transport-layer ACK.
- **"A full TCP receive buffer drops bytes just like UDP."** Not normally. TCP flow control shrinks the receive window and exerts backpressure.
- **"Raising `net.core.netdev_max_backlog` fixes overloaded receive CPUs."** No. It delays drops and adds queuing delay if CPU still cannot keep up.
- **"A huge `SO_RCVBUF` guarantees the app loses no UDP packets."** No. The app may still read slower than arrival rate or overflow its internal queues.
- **"Driver counters have identical semantics across all NICs."** No. Names and counting behavior vary by driver and hardware.
- **"Counters from `ss`, `/proc`, and NICs can be summed into total packet loss."** No. They measure different layers and scopes, may overlap, or use different units.
- **"A capture missing packets proves packets never reached the host."** Not necessarily. Captures can drop packets, filter wrongly, sit at the wrong point, or be affected by offloads.

## 22. Lab exercises

1. **Interface baseline:** on a Linux lab host, record `ip -s link`, `ethtool -S`, and `ethtool -g`. Run normal traffic for a fixed window and compute deltas.
2. **Observe protocol counters:** take `nstat -az`, `netstat -su`, and `/proc/net/snmp` before and after sending UDP datagrams to a listening port and to an unbound port. Distinguish `UdpNoPorts` from receive buffer errors.
3. **Test a slow UDP receiver:** in the lab, make a receiver intentionally slow in a controlled way and send datagrams at a gradually rising low rate. Watch `UdpRcvbufErrors`, `Recv-Q`, and application queue drops; stop before exhausting resources.
4. **Test receive buffers:** record current `SO_RCVBUF`, change it on a lab socket, and repeat the same traffic. Compare drops, memory, and latency; restore original settings.
5. **Observe TCP flow control:** build a slow-reading TCP receiver in the lab; inspect `Recv-Q`, `ss -ti`, and Wireshark zero-window/advertised-window behavior. Explain why throughput drops without UDP-style socket drops.
6. **Check softnet:** record per-CPU `/proc/net/softnet_stat` before and after controlled load. Inspect `dropped` and `time_squeeze` according to your running kernel's format.
7. **Windows counters:** read `Get-NetAdapterStatistics`, `Get-NetTCPStatistics`, and `Get-NetUDPStatistics`, and compare deltas after a small loopback/LAN test.
8. **Isolate the drop layer:** use dual-end captures along with NIC, protocol, socket, and application counters to pinpoint at which layer packets disappear.
9. **Evaluate bufferbloat:** measure RTT when idle and during a bandwidth-capped lab upload/download. Compare queue depth and latency before changing buffers/`qdisc`.

Test only on hosts and networks you control. Do not intentionally fill rings, backlogs, or socket buffers in production; use small traffic volumes with timeouts and watch memory/CPU.

## 23. Mastery check

Before moving on to the next diagnostic topic, answer these yourself:

- [ ] At which layers from the NIC to the application queue can packets be dropped?
- [ ] How do errors, drops, discards, and TCP retransmissions differ?
- [ ] Why must you measure counter deltas instead of reading raw absolute values?
- [ ] What role do RX rings and descriptors play?
- [ ] How can driver/NAPI/softnet backlog cause drops?
- [ ] Which part of the receive path does `net.core.netdev_max_backlog` govern?
- [ ] What does `UdpRcvbufErrors` suggest, and how does it differ from `UdpNoPorts`?
- [ ] Does `TcpRetransSegs` prove packets were dropped at the NIC?
- [ ] How do socket receive buffers differ from kernel backlogs and NIC rings?
- [ ] How does TCP flow control react when a receiver reads slowly?
- [ ] Why can UDP drop datagrams when the receive buffer fills up?
- [ ] How do `SO_RCVBUF`, `tcp_rmem`, and `udp_mem` differ in scope?
- [ ] How can oversized buffers cause latency/bufferbloat?
- [ ] Which tools on Linux and Windows locate the first layer showing rising drops?
- [ ] How do you correlate counters with captures and application metrics?

You have mastered this topic when you can trace the packet path, select the right counter for each layer, measure increases across an incident window, and explain why tuning a buffer can absorb burst drops but cannot cure sustained overload.

## Key glossary

| Term | Meaning |
|---|---|
| RX/TX | Receive (inbound) and transmit (outbound) directions on an interface/host |
| NIC ring | Ring of descriptors/buffers used by NIC and driver to receive or send packets |
| RX descriptor | Entry describing a memory region the NIC can use to receive a packet |
| NAPI | Linux mechanism combining interrupts and polling to process packets in batches |
| Softnet backlog | Receive-processing queue inside the Linux kernel |
| `softnet_stat` | Linux per-CPU counters for receive-path processing |
| `netdev_max_backlog` | Packet backlog limit in part of the Linux receive path |
| Socket receive buffer | Kernel memory holding received data waiting for the application to read |
| Socket send buffer | Kernel memory holding outbound data waiting to be processed/transmitted |
| `SO_RCVBUF` | Socket option adjusting the receive buffer |
| `SO_SNDBUF` | Socket option adjusting the send buffer |
| `UdpRcvbufErrors` | Linux counter for UDP datagrams dropped due to insufficient receive buffer space |
| `UdpNoPorts` | Linux counter for datagrams arriving at ports with no matching listener |
| `TcpRetransSegs` | Counter of retransmitted TCP segments as tracked by the kernel |
| `ethtool -S` | Inspect NIC/driver statistics on Linux |
| `ethtool -g` | Inspect RX/TX ring parameters on Linux |
| `nstat` | Tool for reading and monitoring IP/TCP/UDP SNMP counters |
| Bufferbloat | Latency inflation caused by queues/buffers accumulating excessive data |
| Delta counter | Change in a counter between two points in time |
