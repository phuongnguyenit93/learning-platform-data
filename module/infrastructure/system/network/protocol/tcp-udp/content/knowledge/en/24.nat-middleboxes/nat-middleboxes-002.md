# How Conntrack Tracks TCP and UDP Differently

In module `NETWORK_PROTOCOL_TCP_UDP`, we learned that TCP transfers a connection-oriented byte stream while UDP transmits independent datagrams, along with the trade-offs in ordering, reliability, and latency. When packets pass through a stateful firewall or NAT device, the intermediary device typically needs to remember observed flows to decide which packets belong to an existing session, which open a new flow, and which are valid replies.

On Linux, **connection tracking (conntrack)** is the network flow-tracking mechanism commonly used by Netfilter, nftables, iptables, and NAT. The word "connection" can mislead people into thinking all protocols have true connections. TCP has a handshake and connection-teardown states at the transport layer; UDP has no such states. Conntrack can still create a tracking entry for UDP by remembering datagrams that passed through and checking whether reply traffic appears. This lesson explains how conntrack identifies flows, the differences between TCP and UDP tracking, timeouts, NAT, and how to diagnose the conntrack table.

## 1. What is conntrack used for?

Conntrack remembers information about packet flows observed by the kernel. A conntrack entry is typically based on source/destination IP addresses, source/destination ports, and transport protocol. You can think of this as a 5-tuple:

```text
source IP
destination IP
source port
destination port
transport protocol (TCP or UDP)
```

In complex environments, network namespaces and conntrack zones can also separate tracking spaces. Therefore, the same 5-tuple in two different zones does not necessarily share the same conntrack entry.

Conntrack helps the firewall understand the relationship between the first packet and subsequent packets, and it provides information for NAT. For example, when a host on the LAN sends UDP out to the Internet through NAT, the device needs to remember the address/port mapping so reply datagrams can be forwarded back to the right internal host.

Conntrack is not the application and does not guarantee that data has been received or processed by the application. It only tracks traffic at the network/transport layers based on what the kernel observes. The existence of a conntrack entry does not prove that the service at the other end is running.

## 2. Original direction and reply direction

A conntrack entry stores two directions of a flow:

- **Original direction:** the direction of the first packet that created the tracking entry.
- **Reply direction:** the opposite direction expected to be the reply for that flow.

For example, client `192.168.1.20:53000` sends UDP to server `203.0.113.20:9000`:

```text
Original direction:
192.168.1.20:53000  --->  203.0.113.20:9000

Reply direction:
203.0.113.20:9000   --->  192.168.1.20:53000
```

For TCP, these two directions typically correspond to data from client to server and from server back to client within the same connection. For UDP, they are simply two directions of a flow identified by conntrack; UDP has no transport connection established by a handshake.

If NAT changes addresses or ports, conntrack retains information about the original tuple and the post-mapping reply tuple to apply consistent transformations to subsequent packets. This is why NAT typically relies on conntrack to manage state.

## 3. Conntrack states in the firewall

In firewall rules, Linux typically provides the following general conntrack states:

| State | General Meaning |
|---|---|
| `NEW` | Packet belongs to a new flow or a flow not yet confirmed to have reply traffic according to conntrack classification. |
| `ESTABLISHED` | Conntrack has observed traffic in the reply direction of the flow; subsequent packets are recognized as belonging to a flow with bidirectional activity. |
| `RELATED` | Packet belongs to a flow related to an already tracked flow, such as certain related ICMP error messages or secondary flows expected by a helper. |
| `INVALID` | Packet cannot be matched to a valid tracking state, for example not matching protocol state or packet structure. |
| `UNTRACKED` | Packet is configured to pass through without creating conntrack state, for example using the NOTRACK mechanism where appropriate. |

These states are classification labels used by the firewall in rules. They are not TCP's entire internal state machine. In particular, `ESTABLISHED` in a conntrack rule does not mean the application has completed login, authentication, or request processing.

A common rule in a stateful firewall is to allow `ESTABLISHED,RELATED` traffic, and then allow `NEW` flows permitted by service policy. For UDP, replies are normally recognized by the reverse tuple already in conntrack, even though UDP has no SYN/ACK.

## 4. TCP: conntrack observes the handshake and teardown

TCP has real transport state. Conntrack tracks TCP flags and connection progress to classify packets, update timeouts, and recognize establishment, data transfer, and connection closure phases.

### 4.1. Starting a TCP flow

When a client sends the first SYN to a server, conntrack creates a tracking entry for the new flow. The initial SYN packet is usually classified as `NEW` in the firewall. Then, subsequent SYN-ACK and ACK packets advance the TCP tracking state.

```text
Client                                      Server
  |                                            |
  |---------- SYN ---------------------------->|
  |             conntrack creates NEW entry    |
  |<--------- SYN, ACK ------------------------|
  |             reply direction seen           |
  |---------- ACK ---------------------------->|
  |             TCP advances to open state     |
  |                                            |
  |<========== bidirectional data ============>|
```

Conntrack has an internal TCP state machine to track phases such as outbound SYN sent, SYN received, established connection, and closing states. State names shown in tools can include `SYN_SENT`, `SYN_RECV`, `ESTABLISHED`, `FIN_WAIT`, `CLOSE_WAIT`, `LAST_ACK`, `TIME_WAIT`, or `CLOSE`, depending on kernel version and tool presentation.

These names must be distinguished from the firewall labels `NEW`, `ESTABLISHED`, `RELATED`, `INVALID`. For example, `ct state established` in nftables is a conntrack classification for rules; it is not a full expression of every TCP state such as `FIN_WAIT` or `TIME_WAIT`.

### 4.2. Tracking data packets and ACKs

Once a TCP connection is active, conntrack continues checking packets against direction and protocol state. TCP has sequence numbers, acknowledgment numbers, control flags, and state transition rules. This information helps conntrack recognize packets belonging to a tracked connection and handle scenarios such as retransmissions or half-close.

Conntrack does not replace the TCP stack at the endpoints. Retransmitting bytes, ordering data, and delivering the byte stream to the application are still performed by the TCP stacks at both ends. Conntrack is a tracking mechanism in an intermediary device or the kernel to serve firewall/NAT.

### 4.3. Tracking TCP closure

TCP closes a connection using FIN/ACK in each direction or may terminate abnormally with RST. Conntrack keeps the tracking entry for an appropriate duration to handle final packets, late-arriving packets, and closing states. The entry does not necessarily vanish the moment the application calls `close()` or when a FIN appears.

Timeouts for individual TCP states are configurable and differ across kernels, distributions, and environments. An established connection usually has a different timeout from a closing connection or a connection that has not completed the handshake. You should not assume a fixed TCP timeout value across all Linux machines.

## 5. UDP: tracking flows without a handshake

UDP has no SYN, SYN-ACK, FIN, or connection state machine like TCP. However, when the first UDP datagram passes through a hook with conntrack enabled, the kernel can create a tracking entry based on the IP/port/protocol tuple.

Suppose a client sends a datagram:

```text
192.168.1.20:53000  --->  203.0.113.20:9000
```

Conntrack records the original direction and expected reply tuple. If no datagram has been seen going in the reverse direction yet, the entry is usually marked `UNREPLIED` in conntrack output. This state indicates that no reply has been observed yet; it does not prove the request datagram was lost or that the server is down.

When the server sends a reply datagram:

```text
203.0.113.20:9000  --->  192.168.1.20:53000
```

Conntrack recognizes the reversed tuple as the reply direction. From then on, subsequent packets can be classified as `ESTABLISHED` in firewall rules. The UDP entry may also carry the `ASSURED` flag in conntrack output once a reply has been seen, depending on state and implementation version.

Important point: UDP `ESTABLISHED` in the firewall only means conntrack has seen traffic in the reply direction. It does not mean UDP performed a handshake, has a reliable connection, or has per-datagram ACKs. Individual datagrams can still be lost, duplicated, or arrive out of order.

## 6. `UNREPLIED` and `ASSURED` in UDP entries

Output from the `conntrack` tool may display states/flags such as `UNREPLIED` or `ASSURED`:

| Displayed Flag | Practical Meaning |
|---|---|
| `UNREPLIED` | Conntrack has seen packets in the original direction but has not yet observed a packet matching the reply direction. |
| `ASSURED` | The flow has had bidirectional exchange and is marked eligible to keep state per conntrack policy; this is not a UDP delivery guarantee. |

Illustrative example output may look like:

```text
udp  17  25 src=192.168.1.20 dst=203.0.113.20 sport=53000 dport=9000 [UNREPLIED] \
     src=203.0.113.20 dst=192.168.1.20 sport=9000 dport=53000
```

Actual output varies by tool version, kernel, NAT, and display options. Numbers such as remaining timeout are not fixed constants; they reflect the entry's current state and the machine's configuration.

A one-way UDP flow may remain in the unreplied state until the timeout expires. If the application is one-way telemetry, this can be normal behavior. Do not treat every `UNREPLIED` entry as an error.

## 7. Timeouts: how long are TCP and UDP kept in the table?

Conntrack needs timeouts to free tracking entries when flows are no longer active. If all entries were kept indefinitely, the conntrack table would grow without bound. But a timeout that is too short can delete state while the application is still exchanging data.

### TCP timeouts

Because TCP has multiple states, timeouts are usually configured separately for different phases, such as established connections, incomplete handshakes, or closing connections. An idle yet valid connection can expire if there is no traffic or keepalive within the configured duration.

### UDP timeouts

UDP has no FIN to signal flow termination. Conntrack usually retains entries based on inactivity time since the most recent datagram. One timeout may apply to flows with no reply seen yet; another timeout may apply to flows with bidirectional exchange or marked assured.

Consequently, a UDP NAT mapping can expire when there are no datagrams for a period of time. Periodic application sends or a keepalive mechanism can sustain the mapping, though traffic cost, battery power, and NAT/firewall policy must be considered. Keepalives do not guarantee the remote endpoint is still ready to process requests.

### Do not hard-code timeout values from examples

On Linux, some common parameters include:

```text
net.netfilter.nf_conntrack_tcp_timeout_established
net.netfilter.nf_conntrack_udp_timeout
net.netfilter.nf_conntrack_udp_timeout_stream
```

Defaults can vary by kernel, distribution, administrative configuration, or appliance system. Read the values on the machine being diagnosed instead of relying on numbers from another document or machine.

## 8. How does conntrack work with NAT?

NAT changes IP addresses, ports, or both. Conntrack remembers the mapping so subsequent packets belonging to the same flow are transformed consistently in both directions.

For example, an internal host sends UDP outbound:

```text
Before NAT (LAN):
192.168.1.20:53000  --->  203.0.113.20:9000

After source NAT (WAN):
198.51.100.25:62001  --->  203.0.113.20:9000

Reply from Internet:
203.0.113.20:9000  --->  198.51.100.25:62001

After reverse NAT:
203.0.113.20:9000  --->  192.168.1.20:53000
```

Conntrack stores the original and reply tuples to recognize replies arriving at the NAT-mapped address/port and translate them back to the internal endpoint. This mechanism applies to both TCP and UDP, though mapping lifetime is influenced by the respective protocol state and timeouts.

With TCP, the handshake and FIN/RST provide transport state signals. With UDP, NAT usually relies on observed datagrams, the reply direction, and inactivity timeouts. Therefore, a UDP mapping can vanish after an idle period even if the application still thinks its logical session is open.

## 9. `ct state` in nftables

In nftables, conntrack state can be used to build a stateful firewall. The following example illustrates a policy that allows loopback, drops invalid packets, permits already-tracked traffic, and allows new connections to a specific UDP service:

```nft
table inet filter {
    chain input {
        type filter hook input priority filter;
        policy drop;

        iifname "lo" accept
        ct state invalid drop
        ct state established,related accept
        udp dport 9000 ct state new accept
    }
}
```

This is an illustrative example of rules in an `input` chain; adjust for actual policy, interfaces, services, and necessary administrative traffic before applying. Do not load a sample verbatim onto a remotely managed machine without ensuring a way to preserve access.

The rule `ct state established,related accept` is not just for TCP. A reply UDP datagram can be classified as `ESTABLISHED` once conntrack has recognized the reply direction of the entry. The rule `udp dport 9000 ct state new accept` permits datagrams opening a new flow to port 9000; the firewall still needs policies for sources, interfaces, rate limits, and application-layer authentication if the service requires them.

If using iptables, common syntax is:

```bash
sudo iptables -A INPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
sudo iptables -A INPUT -p udp --dport 9000 -m conntrack --ctstate NEW -j ACCEPT
```

Rule order, chains, policies, and existing rules determine actual behavior. Do not add rules to a running firewall without understanding evaluation order and the overall policy.

## 10. Observing conntrack on Linux

The `conntrack` utility (typically from `conntrack-tools`) lets you view the tracking table and subscribe to conntrack events. The commands below only read or monitor state:

```bash
# List TCP entries
sudo conntrack -L -p tcp

# List UDP entries
sudo conntrack -L -p udp

# Show extended entry information
sudo conntrack -L -o extended

# Watch new, updated, or expired UDP events
sudo conntrack -E -p udp

# Watch TCP events
sudo conntrack -E -p tcp
```

`conntrack -L` shows the tuples and states currently tracked by the kernel. `conntrack -E` subscribes to the event stream to observe entries being created, updated, or destroyed. Output depends on tool version and privileges.

You can check the current entry count and table limit on Linux:

```bash
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
```

The first value is the current number of entries; the second is the configured limit. If the count approaches the limit, the kernel may fail to create new entries and firewall/NAT may drop new traffic. Find the root cause of entry growth and evaluate sizing; do not simply raise the limit while ignoring memory usage.

To view related sysctl configuration:

```bash
sysctl net.netfilter.nf_conntrack_tcp_timeout_established
sysctl net.netfilter.nf_conntrack_udp_timeout
sysctl net.netfilter.nf_conntrack_udp_timeout_stream
```

Some systems do not have the corresponding module or parameters loaded; in that case, the paths may not exist. Inspect the actual kernel, modules, and configuration of the device.

## 11. Distinguishing conntrack from `ss` and packet captures

These tools observe different layers:

| Tool | Primary Observation | Limitations |
|---|---|---|
| `conntrack` | Flow-tracking entries, original/reply tuples, states, and timeouts | Does not tell you whether the application has processed the payload. |
| `ss` | Socket endpoints and socket state in the kernel, especially useful for TCP | Does not replace the conntrack table; UDP sockets have no TCP state machine. |
| `tcpdump` / Wireshark | Packets actually appearing at the capture point, TCP flags, UDP/TCP tuples, and timestamps | Does not directly show which firewall rule allowed/blocked a packet without combining with logs/tracing. |
| nftables counters/logs | Which rules matched and packet/byte counts passing through rules | Requires appropriate counters/logging enabled; logs may be rate-limited. |

For example, `ss -tn` may show a TCP socket in `ESTAB`, but that does not by itself prove the NAT mapping still exists on an intermediate router. Conversely, `conntrack -L` may show an `ASSURED` UDP entry, which does not mean the UDP application is maintaining a logical connection or has acknowledged every datagram.

## 12. Diagnosing common scenarios

### 12.1. UDP request gets out, but response does not come back

Check in order:

1. Capture packets on the sending side to confirm the datagram left the host and the source/destination tuple is correct.
2. Capture packets on the receiving side to confirm the request reached the service.
3. Check conntrack on the intermediary device: was an entry created, does it have the `UNREPLIED` flag, and is the reply tuple right?
4. Confirm the server actually sent a response and used the exact peer address/port it received from.
5. Capture packets on the return path and check NAT mappings, firewall rules, asymmetric routing, or timeouts.

If the entry remains `UNREPLIED`, a reply may not have been observed through that conntrack point yet. This does not uniquely identify the cause: the server may not have replied, the reply may have taken another path, been blocked by a firewall, or been lost before reaching the tracking device.

### 12.2. UDP works initially then stops after an idle period

One possible cause is that the UDP conntrack/NAT entry timed out. When the client sends the next datagram, the mapping may be recreated, yet the first response after the idle gap might not pass through as the application expects if intermediate state was lost.

To investigate, record the time of the last datagram, read configured timeouts, and monitor conntrack events. If the protocol needs to keep the mapping alive, consider a heartbeat with an appropriate interval and resource limits; do not send keepalives too frequently or assume identical timeout values across all NATs.

### 12.3. TCP handshake fails or connection resets

Check SYN, SYN-ACK, ACK, and RST in packet captures. Then cross-reference the conntrack entry to see whether the handshake progressed or the entry expired. Inspect `ct state new` rules, conntrack table limits, timeouts, and kernel messages. If packet capture shows SYN reaching the server without a SYN-ACK, check the listener, local firewall, and return path.

### 12.4. Conntrack table nearly full

When `nf_conntrack_count` approaches `nf_conntrack_max`, the device may run out of space for new entries. Common causes include rising client counts, many short-lived flows, overly long timeouts, UDP traffic generating many distinct tuples, or applications opening many connections without reuse.

Examine protocol distribution, addresses/ports, entry ages, and kernel logs. Reduce unnecessary entries by fixing application behavior or adjusting timeouts as required; only raise the limit after evaluating memory and device capacity.

## 13. Common misconceptions

| Misconception | Accurate Understanding |
|---|---|
| UDP is connectionless so conntrack does not track UDP. | Conntrack can create a pseudo-flow for UDP based on the tuple and reply direction. |
| UDP `ESTABLISHED` means there is a UDP handshake. | It only indicates conntrack has seen reply traffic for the entry; UDP still has no handshake. |
| `UNREPLIED` definitely means the server is not running. | It only indicates no reply-direction packet has been observed at the tracking point. |
| `ASSURED` guarantees the application received the data. | It is a conntrack state flag, not an ACK or business-level guarantee. |
| `ct state established` is the exact same as TCP state `ESTABLISHED`. | One is a conntrack classification for the firewall; the other is a state in the TCP state machine. |
| NAT only rewrites IP addresses and does not need to remember flows. | Stateful NAT typically relies on conntrack to maintain mappings and handle return-direction packets. |
| Conntrack entries disappear immediately when the application calls `close()`. | Entries can persist according to state and timeouts to handle final or late-arriving packets. |
| Increasing `nf_conntrack_max` always solves the problem. | You must identify why entries are growing and check memory; raising the limit increases resource consumption. |

## 14. Key takeaways

- Conntrack tracks flows based on IP/port/protocol tuples and original/reply direction information.
- TCP has a handshake and state machine; conntrack observes TCP flags and states to manage entries.
- UDP has no handshake or FIN, yet conntrack still creates a pseudo-flow when it sees datagrams.
- A UDP entry with no reply seen yet usually carries the `UNREPLIED` flag; after seeing the reply direction, it can be marked `ASSURED`.
- `ct state established` is a firewall classification, not proof that UDP has a reliable connection or that the application processed the request.
- TCP timeouts depend on state; UDP timeouts are usually based on inactivity time and can affect NAT mappings.
- NAT uses conntrack information to map return packets back to the internal endpoint.
- `conntrack`, `ss`, nftables counters, and Wireshark observe different layers; combine them to find the root cause.
- Monitor `nf_conntrack_count` and `nf_conntrack_max` to detect a table nearing capacity.

When diagnosing firewalls or NAT, distinguish actual TCP state from conntrack state and remember that UDP also has tracking entries despite having no transport connection. Checking bidirectional tuples, `UNREPLIED`/`ASSURED` flags, timeouts, and packet captures helps pinpoint whether the issue lies in the application, network path, NAT, or the kernel's tracking table.
