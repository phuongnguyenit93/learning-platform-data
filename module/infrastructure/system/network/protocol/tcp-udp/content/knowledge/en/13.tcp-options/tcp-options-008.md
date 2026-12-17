# Observing Supported Options vs. Actually Negotiated Options

TCP can extend its transport capabilities through **TCP options** in the header. An operating system may support many options, yet that does not mean every connection uses all of them. For each connection, an endpoint advertises the options it wants to use in `SYN`; the peer responds in `SYN-ACK`; and some options are enabled only when both sides participate in negotiation. After the handshake, you must continue inspecting data segments to verify which options are actually used.

When analyzing packet captures, distinguish four levels of information: **what the stack supports**, **what options are advertised**, **what options are negotiated for the connection**, and **what options are used in actual traffic**. Confusing these levels easily leads to wrong conclusions—such as seeing one endpoint send SACK Permitted and assuming SACK is active in both directions, or seeing Window Scale in SYN and applying the shift factor to the SYN's own Window field.

## 1. Four levels to distinguish

### TCP stack capability

An OS or networking library may implement an option, yet the application, system configuration, or security policy may disable it. An intermediate device can also strip or alter an option before the packet reaches the other side. Thus, knowing that an OS supports a feature does not prove it is advertised on a specific connection.

### Option advertised in SYN

When opening a connection, each side sends a `SYN` that may contain the options it wants to announce to its peer. This is direct evidence in a packet capture of what the endpoint advertised at that capture point. The absence of an option may stem from lack of stack support, disabled configuration, a proxy in the path, or packet modification by an intermediate device; absence alone cannot prove the OS lacks support.

### Option negotiated for the connection

Some options require both sides to advertise or accept them in the handshake. If that condition is not met, TCP can still establish the connection using baseline functionality, but that option is not enabled for the connection. Other options, such as MSS, are advertised independently by each side to limit the data it is willing to receive in the corresponding direction.

### Option actually used

After the handshake, inspect subsequent segments to confirm behavior. For example, the Timestamp option appears in post-handshake segments once negotiated; SACK blocks appear only when the receiver needs to report data received beyond the contiguous region; Window Scale alters how the Window field is interpreted. A negotiated option does not necessarily produce a special value or packet at every instant.

| Level | Question to answer | Appropriate evidence |
|---|---|---|
| Supported | Does the TCP stack implement the feature? | OS documentation, configuration, or stack API |
| Advertised | Did the endpoint propose the option in the handshake? | Option in SYN or SYN-ACK |
| Negotiated | Were the conditions to enable the option for the connection met? | Comparing options in both handshake directions per the option's rules |
| Used | Does post-handshake traffic use the option? | Data segments, ACKs, Window field, and relevant options |

## 2. Inspect the handshake first

To know which options were proposed and negotiated, capture packets from before the connection starts. The three-way handshake typically proceeds as:

1. The client sends `SYN` and advertises the client's options.
2. The server sends `SYN-ACK` and advertises the server's options while indicating the compatible features the server accepts for the connection.
3. The client sends `ACK` to complete the handshake. Both sides then begin exchanging data according to the established state and options.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN + options advertised by client
    S->>C: SYN-ACK + options advertised/accepted by server
    C->>S: ACK completes handshake
    Note over C,S: Inspect subsequent data segments to confirm how options are used
```

TCP options reside in the TCP header. The base header is 20 bytes; the `Data Offset` field reports header length in 4-byte units. The maximum header length is 60 bytes, leaving at most 40 bytes for options and padding. Options use a Kind/Length/Data format; `NOP` is commonly used for alignment and `EOL` marks the end of the option list.

Do not assume a fixed option order. When reading raw bytes, parse by Kind and Length; when using Wireshark, expand `Transmission Control Protocol` → `Options` to view decoded names and values.

## 3. MSS: each side advertises its own receive limit

The **Maximum Segment Size (MSS)** option has Kind 2 and Length 4. Each side sends MSS in SYN to announce the maximum TCP payload it is willing to receive in a single segment. MSS is not the size of the entire IP packet, nor is it a single shared value chosen by taking the smaller number during the handshake.

Example:

| Packet | Advertised MSS | Meaning for the send direction |
|---|---:|---|
| Client SYN | 1460 bytes | Server uses this as its TCP payload limit when sending to client |
| Server SYN-ACK | 1360 bytes | Client uses this as its TCP payload limit when sending to server |

Thus, per the advertised MSS in the example, the client generally caps segment payloads sent to the server at 1360 bytes; the server generally caps payloads sent to the client at 1460 bytes. Actual segment sizes can be smaller due to Path MTU, IP/TCP headers, tunnels, congestion window, receive window, or available application data.

With a 1500-byte MTU, basic 20 + 20-byte IPv4/TCP headers typically yield an MSS of 1460; basic 40 + 20-byte IPv6/TCP headers typically yield an MSS of 1440. TCP options lengthen the header, so the sender must factor in that overhead during encapsulation to avoid exceeding Path MTU.

MSS is advertised in SYN and is not repeated as a separate field in every data segment. Therefore, to identify the advertised value, you must inspect the handshake. Payload sizes observed afterward only show how many bytes the sender placed in specific segments; a segment smaller than MSS does not prove MSS is low.

## 4. Window Scale: check both SYNs and the right direction

The **Window Scale** option has Kind 3 and Length 3. It allows extending the 16-bit Window field to advertise receive windows larger than 65,535 bytes. Each side advertises its own shift factor in SYN.

Important condition: both SYN and SYN-ACK must include the Window Scale option for scaling to be enabled for the connection. The shift factor advertised by an endpoint is used by its peer to interpret the Window field sent by that same endpoint in post-handshake segments.

Example:

```text
Client SYN:     Window Scale = 7
Server SYN-ACK: Window Scale = 8

Window advertised by client after handshake: raw_window × 2^7
Window advertised by server after handshake: raw_window × 2^8
```

If only SYN contains Window Scale and SYN-ACK does not, do not treat scaling as negotiated. Nor is the Window field inside SYN and SYN-ACK itself scaled; the shift factor applies only to segments after the handshake completes.

When inspecting traffic, do not confuse the raw Window field with the scaled window. A tool may display both; state clearly which value you are reading. A negotiated Window Scale also does not mean the window is always large: the receiver can still advertise Window = 0 when its buffer is full, or a small value reflecting buffer state.

## 5. SACK Permitted and SACK blocks: permitted does not mean always present

**SACK Permitted** has Kind 4, Length 2, and is advertised in SYN. It indicates the endpoint is willing to receive SACK options from its peer. For SACK to be usable in both directions, both endpoints must advertise SACK Permitted in their SYNs.

Once SACK is permitted, the receiver can send **SACK blocks** (Kind 5) in ACKs to report byte ranges received outside the contiguous span confirmed by cumulative ACK. SACK is especially useful when data arrives out of order or multiple gaps result from lost segments.

Two points to distinguish:

- SACK Permitted appearing in the handshake indicates that the ability to receive SACK was advertised.
- SACK blocks appearing in subsequent ACKs indicate that the receiver is actively reporting received data ranges.

If SACK Permitted was negotiated but there is no packet loss, no out-of-order data, or no extra byte ranges to report, the capture may contain no SACK blocks at all. That does not prove SACK is disabled.

If only one endpoint advertises SACK Permitted, interpret it directionally: the advertising endpoint permits its peer to send SACK blocks to it. Do not conclude that both directions can use SACK.

## 6. Timestamp: confirm negotiation before interpreting TSval/TSecr

The TCP Timestamp option has Kind 8, Length 10, and holds two 32-bit values: `TSval` (Timestamp Value) generated by the sender, and `TSecr` (Timestamp Echo Reply) used to echo a timestamp received from the peer.

Timestamp is negotiated when both SYN and SYN-ACK contain this option. If only one direction sends Timestamp in the handshake, do not assume Timestamp is enabled for the connection. Once negotiated, timestamps typically appear in subsequent TCP segments (excluding RST per protocol rules).

Timestamps support RTT measurement and PAWS (Protection Against Wrapped Sequences). `TSval` is a TCP timestamp counter, not UTC or wall-clock time. When reading a capture, compare SYN/SYN-ACK first before interpreting `TSval` and `TSecr` in later segments.

## 7. Other options with distinct mechanisms

Not every TCP option is negotiated by the same rule. Several other features can appear depending on OS and configuration:

- **TCP Fast Open (TFO):** uses an option in SYN to exchange cookies and can allow application data in SYN under specific conditions. Distinguish between the client proposing TFO, the server accepting/issuing the cookie, and data in SYN actually being accepted/processed.
- **MPTCP:** uses dedicated options in the handshake to establish Multipath TCP capability. Seeing the option in one SYN is not enough to prove an MPTCP connection was established; check the reply and subsequent MPTCP signaling.
- **SACK block:** not a standalone negotiation option in SYN; it is information sent after SACK has been permitted.
- **TCP-AO or TCP MD5:** serve TCP authentication in supported environments. Their presence and usability depend on configuration at both endpoints and network policy.

For options with specialized workflows, consult that option's specific specification instead of mechanically applying the "must appear in both SYN and SYN-ACK" rule.

## 8. Example of reading a complete handshake

Suppose a packet capture shows:

```text
Client -> Server: SYN
  MSS = 1460
  Window Scale = 7
  SACK Permitted
  Timestamp

Server -> Client: SYN-ACK
  MSS = 1360
  Window Scale = 8
  SACK Permitted
  Timestamp

Client -> Server: ACK
```

We can conclude:

| Option | Result | Interpretation |
|---|---|---|
| MSS | Each side advertised its own value | Client sends to server using the MSS server advertised; server sends to client using the MSS client advertised |
| Window Scale | Present in both SYNs | Scaling is enabled; shift 7 applies to Window advertised by client, shift 8 applies to Window advertised by server |
| SACK Permitted | Present in both SYNs | SACK can be used in both directions |
| Timestamp | Present in both SYNs | Timestamp is negotiated; inspect post-handshake segments to confirm usage |

If the later capture contains no SACK blocks, you can only state that no SACK blocks were observed during that capture window. Do not conclude SACK was not negotiated. If subsequent segments carry Timestamps and Window fields are interpreted using the corresponding shifts, that is evidence the negotiated features are being used.

## 9. How to read when an option appears on only one side

### Window Scale present in SYN but absent in SYN-ACK

Window Scale is not enabled for the connection. Do not apply the client's shift to the Window field after the handshake. One endpoint may lack support, have it disabled, or the option may have been stripped along the path; captures closer to the endpoints are needed to determine the cause.

### SACK Permitted present only in SYN-ACK

The server advertised that it can receive SACK blocks from the client; the client did not advertise SACK receive capability in SYN. Therefore, do not infer bidirectional SACK operation. Check the direction in which SACK blocks are sent and each endpoint's conditions.

### Timestamp present only in SYN

There is no bidirectional Timestamp negotiation under standard handshake rules. Do not interpret later Timestamp values as an enabled feature if SYN-ACK did not accept the option.

### Different MSS values between the two SYNs

This is normal. MSS is the receive limit advertised by each endpoint, so the two values do not need to match. Interpret each according to the direction of data received by that endpoint.

## 10. Tools for observing TCP options

### Wireshark

Start capturing before the connection begins, then use these display filters to locate the handshake and options:

| Display filter | Purpose |
|---|---|
| `tcp.flags.syn == 1` | Find SYN and SYN-ACK |
| `tcp.flags.syn == 1 && tcp.flags.ack == 0` | Find only the initial SYN |
| `tcp.options.mss_val` | Find packets containing the MSS option |
| `tcp.options.wscale.shift` | Find packets containing the Window Scale option |
| `tcp.options.sack_perm` | Find packets containing SACK Permitted |
| `tcp.options.timestamp.tsval` | Find packets containing the Timestamp option |
| `tcp.options.sack_le` | Find packets containing a SACK block |
| `tcp.stream eq 0` | Restrict to a specific TCP stream |

Field names may change across Wireshark versions. Use filter suggestions or Packet Details to verify field names. When comparing, note clearly whether the packet is SYN or SYN-ACK and its transmission direction.

### tcpdump on Linux

You can ask `tcpdump` to decode TCP options in SYN packets in detail:

```bash
sudo tcpdump -nn -vvv -i any 'tcp[tcpflags] & tcp-syn != 0'
```

To save an entire connection for Wireshark analysis:

```bash
sudo tcpdump -nn -i any -s 0 -w tcp-options.pcap 'host 198.51.100.20 and tcp port 443'
```

Replace the example address and port with actual endpoints. Start capturing before SYN so negotiation is not missed. `-s 0` requests full packet capture; `-w` writes the capture to a file.

### Checking socket state

On Linux, `ss -tin` can display internal TCP information such as RTT, retransmissions, congestion window, and socket state depending on the kernel. It does not replace packet captures when exact handshake options must be confirmed. On Windows, `Get-NetTCPConnection` shows endpoints and states; to read TCP options, use a packet capture tool such as Wireshark/Npcap.

## 11. Factors that can make captures differ from endpoint configuration

A packet capture does not always faithfully reflect what the application or TCP stack at the other end produced:

- **Middlebox altering options:** firewalls, NATs, load balancers, or WAN optimizers can strip, alter MSS, or process options.
- **SYN proxy:** an intermediate device may terminate the handshake from the client and open a separate TCP connection to the server. There are then two connections and two independently negotiated option sets.
- **Wrong capture point:** a mid-path capture shows only packets at that point; to determine what endpoints advertised, compare captures near both ends.
- **Late capture start:** if SYN/SYN-ACK are missing from the capture, options advertised only during the handshake cannot be fully deduced.
- **Dropped or truncated packets in capture:** missing packets or too small a snap length can prevent the parser from seeing full headers/options.
- **Offloading in NIC or OS:** TSO/GSO/GRO can make packet sizes or presentation on the capturing host differ from actual frames on the wire.

If the client's SYN carries Timestamp but the SYN arriving at the server does not, capture on both sides to identify which segment of the path stripped the option. If a SYN proxy is involved, analyze the client–proxy and proxy–server handshakes separately; do not merge them into a single end-to-end connection.

## 12. Misconceptions to avoid

**"The OS supports an option, so every connection enables it."** Incorrect. Configuration, applications, peers, and middleboxes can affect advertisement and negotiation.

**"An option appearing in SYN is definitely used."** Incorrect. You must check the SYN-ACK response and each option's negotiation rules.

**"Every option must appear in both SYN and SYN-ACK."** Incorrect. Some options require both sides to advertise; others, like MSS, are sent independently by each side; still others follow unique workflows.

**"SACK Permitted means the packet capture must contain SACK blocks."** Incorrect. SACK blocks are needed only when the receiver has out-of-order data beyond the contiguous span to report.

**"Not seeing an option in a capture proves the stack doesn't support it."** Incorrect. The option may be disabled, stripped by a middlebox, or outside the capture point.

**"MSS in SYN is the size of every data segment."** Incorrect. MSS is the maximum TCP payload the advertising side is willing to receive; actual segments are often smaller.

## 13. Procedure for concluding whether an option was actually negotiated

When evaluating a TCP option, follow this order:

1. Confirm the capture contains the SYN and SYN-ACK of a single TCP connection.
2. Record options and values in each direction without merging the two endpoints.
3. Check the negotiation requirement of the specific option: one-sided advertisement, mutual advertisement, or a specialized workflow.
4. Conclude whether the option was negotiated, stating the applicable direction if the option is directional.
5. Inspect post-handshake segments to see whether the option is actually used.
6. If results are inconsistent, check middleboxes, SYN proxies, capture placement, packet loss, and offloading before drawing conclusions about OS capabilities.

In reports, use wording with clear evidence levels, for example: "Client advertised Window Scale shift 7 in SYN; server advertised shift 8 in SYN-ACK; because both sides included the option, Window Scale is negotiated for the connection." Or: "SACK Permitted was advertised bidirectionally, yet no SACK blocks appeared in the capture; there is no evidence SACK blocks were used during the observed interval."

TCP options are not an identical feature checklist enabled on every connection. Each connection has its own outcome based on what both endpoints advertise, each option's negotiation rules, and post-handshake behavior. Distinguishing support, advertisement, negotiation, and usage helps read packet captures accurately, detect middlebox impacts, and explain TCP performance properly.
