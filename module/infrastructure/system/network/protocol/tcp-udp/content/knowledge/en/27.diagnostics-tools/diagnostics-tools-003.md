# nc and socat: Minimal Connection Testing and Data Transfer

`nc` (netcat) and `socat` are handy command-line utilities for testing TCP/UDP sockets, verifying whether a service is reachable, sending test payloads, and observing responses. They help separate network connectivity issues from bugs in an application's client or server: you can spin up a temporary listener, send a few bytes, and check what actually crosses the socket.

Both tools have multiple variants and differing options across Linux, BSD, macOS, Windows, OpenBSD netcat, traditional netcat, and Ncat. Therefore, before using a command from a runbook, check `nc -h` or `ncat --help` on the machine you are working on. `socat` has a more flexible address syntax and explicitly describes the two endpoints it connects together.

After this lesson, you will be able to:

- Test a TCP port with `nc` and understand the limits of the result.
- Create a temporary TCP listener/client for bidirectional data transfer.
- Send UDP datagrams with `nc` or `socat` and understand why delivery cannot be confirmed from the send command alone.
- Use timeouts, verbose output, and exit codes to classify errors.
- Use `socat` to connect a socket to STDIO or a simple program.
- Inspect bytes, newlines, EOF, and datagram boundaries during testing.
- Combine `ss`, `tcpdump`, and Wireshark to determine how far packets traveled.
- Run scoped tests and avoid leaving test listeners exposed to external networks.

## 1. What are nc and socat used for?

`nc` is commonly called netcat. It reads data from stdin, sends it over a TCP or UDP socket, and prints received data to stdout. Depending on the version, it can also listen on a port, probe connectivity, set timeouts, or display diagnostic information.

`socat` (SOcket CAT) connects two data addresses. An address can be a TCP/UDP socket, a UNIX domain socket, a file, STDIN/STDOUT, or a process. Because its model is "read from one endpoint and transfer to the other", `socat` is useful when you need a listener, relay, or simple bridge.

| Tool | Strengths | Notes |
|---|---|---|
| `nc` / `netcat` | Short commands to test ports and send raw data | Syntax differs across implementations |
| `ncat` | Variant from Nmap, adds TLS, proxy, and logging options | Not preinstalled everywhere; has its own syntax |
| `socat` | Connects many endpoint types, controls fork, timeouts, and socket options | Rich address syntax; read the man page to avoid misconfiguration |
| `ss` | Inspect local sockets and states on Linux | Does not replace packet capture or testing from another host |
| `tcpdump` / Wireshark | Observe packets on an interface | Capture point and offloading affect interpretation |

These tools transfer raw data. They do not inherently understand application protocols like HTTP, DNS, or custom binary formats unless you explicitly send the exact bytes required by that protocol.

## 2. Testing a TCP port with nc

To check whether a TCP port accepts connections from the current machine, many netcat versions support `-z` (zero-I/O scan) and `-v` (verbose):

```bash
nc -vz -w 3 example.net 443
```

Common meanings:

- `-v`: display detailed result output.
- `-z`: check connection only without sending payload.
- `-w 3`: set a timeout of roughly 3 seconds for connect/read operations as supported by the implementation.
- `example.net 443`: target host and TCP port to test.

If the connection succeeds, you can conclude that the TCP handshake completed from the test machine to the observed endpoint. This does not prove the backend application is healthy, TLS is valid, or business requests are processed.

If it fails, distinguish the cases:

- **Connection refused:** usually an RST or active rejection by the endpoint; there may be no listener on that port.
- **Timed out:** no result received within the wait window; could be firewall drop, bad route, unresponsive host, or packet loss.
- **Name resolution error:** the hostname could not be resolved or DNS failed.
- **No route / network unreachable:** the local host lacks a matching route or received a network error.

Some versions specify timeouts or argument order differently. If `nc -vz -w` is unsupported, check `nc -h`; Ncat typically supports `-vz -w 3`, though you should still verify the installed version.

## 3. Testing a TCP port with socat

With `socat`, you can attempt to open a TCP connection and connect the socket to `/dev/null` so no input is needed:

```bash
socat -T3 - TCP:example.net:443
```

The `-` address represents STDIO; `TCP:example.net:443` is the TCP client endpoint. This command attempts to connect and shuttle bytes between the terminal and socket. Because port 443 usually expects TLS, typing plain text does not form a valid HTTPS request. To test TLS, use `openssl s_client` or a tool's dedicated TLS mode.

Example testing TCP connect without sending content:

```bash
socat -T3 -u /dev/null TCP:example.net:443
```

Depending on the OS, `/dev/null` does not exist on Windows; `socat` is also not installed by default on many machines. If you need to verify a TLS service, the dedicated command below is more informative:

```bash
openssl s_client -connect example.net:443 -servername example.net
```

The OpenSSL command tests the TLS handshake and certificate against configuration, whereas a TCP port check only proves TCP connectivity.

## 4. Creating a temporary TCP listener with nc

One terminal can open a listener waiting for a connection:

```bash
nc -l 9000
```

In another terminal, connect to the listener:

```bash
nc 127.0.0.1 9000
```

Type a line on one side and press Enter; the data appears on the other side. Both processes can send data in both directions because a TCP socket is full-duplex.

**Note on listener syntax:** some traditional netcat builds use `nc -l -p 9000`; some OpenBSD netcat builds use `nc -l 9000`. Ncat also has its own syntax and may support `--listen`. Use the exact syntax shown by `nc -h` on your machine.

By default, a listener may bind to all interfaces or only loopback depending on implementation and configuration. If testing only on the same machine, bind strictly to loopback when supported to avoid exposing the port to the LAN or Internet. Do not leave test listeners running after finishing.

## 5. Sending a short message over TCP

You can send a payload from stdin using `printf` piped into netcat:

```bash
printf 'hello over tcp\n' | nc 127.0.0.1 9000
```

`printf` produces the exact bytes specified by the format string, including a trailing newline in the example. `echo` behaves differently across shells and OSes regarding escape sequences, so `printf` is generally preferable when a deterministic payload is needed.

TCP is a byte stream. The trailing newline is just byte `0x0a`; it does not create a message boundary at the TCP layer. If the server uses newlines as delimiters, the server application must parse them. If the server uses a length prefix, the payload must include a properly formatted length header.

When stdin closes, netcat may shut down the write half or exit the entire process depending on implementation and options. On some OpenBSD netcat versions, `-N` shuts down the socket after EOF on stdin; other builds have `-q` or different behavior. Check `nc -h` before relying on such flags in scripts.

## 6. Creating a TCP listener and echo server with socat

Use `socat` to connect a TCP listener to the `cat` program, which writes received bytes back to the process's stdout, and `socat` relays them back over the socket:

```bash
socat TCP-LISTEN:9000,bind=127.0.0.1,reuseaddr,fork EXEC:/bin/cat
```

Explanation:

- `TCP-LISTEN:9000`: listen on TCP port 9000.
- `bind=127.0.0.1`: bind to loopback only for local lab testing.
- `reuseaddr`: allow rebinding according to OS socket semantics.
- `fork`: spawn a handler process for each incoming connection.
- `EXEC:/bin/cat`: run `cat` and wire its stdin/stdout to the socket.

On Windows, `/bin/cat` does not exist by default; a Unix-like environment or an equivalent program is required. `fork` also applies on platforms that support `fork`; check `socat` documentation for your OS.

Client:

```bash
printf 'echo test\n' | nc 127.0.0.1 9000
```

To stay interactive, run `nc 127.0.0.1 9000` directly and enter multiple lines. The echo server returns the exact bytes received; it does not parse HTTP or application protocols.

## 7. Using socat to connect STDIO to a TCP client

Usage:

```bash
socat - TCP:127.0.0.1:9000
```

This command connects the terminal to the TCP socket. Data typed in the terminal is sent to the server; data returned by the server is printed to the terminal. `-` represents STDIO.

You can enable byte-level verbose output:

```bash
socat -v - TCP:127.0.0.1:9000
```

`-v` prints data passing between endpoints to stderr. Do not use verbose logging in production when payloads may contain passwords, tokens, personal data, or business secrets. If logs must be saved, enforce access control and retention limits.

## 8. Testing UDP with nc

UDP has no handshake. You can send a datagram with netcat in UDP mode:

```bash
printf 'udp probe\n' | nc -u -w 2 127.0.0.1 9001
```

Depending on the implementation, `-u` enables UDP and `-w` limits wait/idle time. Some netcat builds exit immediately once stdin closes; others wait differently. Check `nc -h` and use packet capture to verify packets were actually sent.

UDP does not guarantee delivery. The send command can exit with success even if the server is not running or the datagram is lost, because the sender typically only knows the OS accepted the datagram for transmission. Some errors like ICMP Port Unreachable may be reported back to the socket afterward, but you should not rely on every error being detected immediately.

Therefore, a UDP probe requires a server responding at the application protocol level to confirm a round trip. If you simply send one datagram and exit, the result does not prove the receiver received it.

## 9. Creating a UDP listener with nc

Many netcat versions support UDP listening:

```bash
nc -u -l 9001
```

Some builds use:

```bash
nc -u -l -p 9001
```

Client sends a datagram:

```bash
printf 'hello udp\n' | nc -u -w 1 127.0.0.1 9001
```

If the listener prints the content, you have evidence the datagram reached the socket/listener on the test host. If nothing appears, check netcat syntax, bind address, firewall, and packet captures. Do not conclude a UDP port is "closed" simply because the client gets no reply; UDP has no handshake to report port status like TCP.

## 10. UDP listener and sender with socat

A simple UDP receiver can connect a socket to STDOUT:

```bash
socat -u UDP-RECV:9001,bind=127.0.0.1 STDOUT
```

`-u` selects unidirectional flow from the first address to the second. `UDP-RECV` receives datagrams; exact syntax and handling of multiple datagrams depend on the `socat` address type and version.

To receive datagrams from multiple senders and fork a process per sender, you can use `UDP-RECVFROM` with `fork`:

```bash
socat UDP-RECVFROM:9001,bind=127.0.0.1,fork STDOUT
```

A sender transmits a datagram:

```bash
printf 'udp message\n' | socat -u - UDP:127.0.0.1:9001
```

For UDP, `UDP-RECV`, `UDP-RECVFROM`, and `UDP-LISTEN` have different semantics regarding peers and process lifecycle. Read `man socat` to choose the right address type depending on whether you need a fixed peer or multiple senders.

## 11. Differences between TCP and UDP when testing with nc/socat

| Scenario | TCP | UDP |
|---|---|---|
| Port probe | TCP connect performs a handshake; can receive refused/timeout | No handshake; sending a datagram does not prove the port is open |
| Sending data | Byte stream; write boundaries are not preserved | Each send produces a separate datagram |
| Receiving data | May receive partial writes or multiple writes coalesced | One receive reads at most one datagram |
| Ending stdin | May send EOF/half-close depending on tool | No FIN; closing sender does not signal EOF to receiver |
| Delivery confirmation | TCP ACK at transport; does not prove app processed it | No built-in ACK |
| Checking response | Client can read response on the stream | Needs an application-layer response datagram to confirm round trip |

When using CLI tools, do not infer transport semantics from how the terminal displays text. Keep in mind that the underlying transport retains its TCP/UDP rules.

## 12. Testing raw HTTP over TCP

If a server supports unencrypted HTTP in a lab, you can send a minimal request:

```bash
printf 'GET / HTTP/1.1\r\nHost: example.net\r\nConnection: close\r\n\r\n' \
  | nc -N example.net 80
```

`-N` is an option in some netcat implementations to shut down the socket after stdin EOF; if unsupported, use the equivalent mechanism for your installed version. HTTP/1.1 requires CRLF (`\r\n`) line endings and a blank line terminating the headers.

For HTTPS, do not send plain HTTP directly to TCP/443. The TLS handshake must occur before sending the HTTP request. Use:

```bash
printf 'GET / HTTP/1.1\r\nHost: example.net\r\nConnection: close\r\n\r\n' \
  | openssl s_client -quiet -connect example.net:443 -servername example.net
```

This is a manual test, not a substitute for a full HTTP client. It is helpful for checking what status/headers the server returns and inspecting the TLS handshake/certificate.

## 13. Setting timeouts and reading exit codes

Timeouts prevent test commands from hanging indefinitely. Example:

```bash
nc -vz -w 3 127.0.0.1 9000
echo $?
```

Exit code `0` generally indicates success as defined by the implementation; non-zero indicates failure. Specific exit codes and stderr messages are not uniform across netcat builds.

In shell scripts, check the exit code immediately after the command and log the host, port, transport, timeout, and timestamp. Do not rely on a generic exit code alone to infer exact firewall, routing, or listener causes if the tool does not provide that detail.

With `socat`, `-T` sets a timeout for certain I/O operations according to the tool's semantics; it does not necessarily equal an overall application request deadline. Read `man socat` to understand which endpoints and data directions the timeout applies to.

## 14. Verifying listeners on the target host with ss

If you have access to the server host, `ss` shows locally listening sockets:

```bash
# TCP listeners
ss -ltnp

# UDP sockets
ss -lunp

# TCP connection details
ss -tin
```

Common flags:

- `-l`: listening sockets only.
- `-t`: TCP.
- `-u`: UDP.
- `-n`: numeric ports/IPs.
- `-p`: show process if permissions allow.
- `-i`: internal TCP information.

`ss` only reflects sockets on the host where the command runs. It does not prove a port is reachable from another host across firewalls, NAT, or routes. Combine with tests from a client machine to verify the actual path.

## 15. Using tcpdump to confirm packets

If netcat sends data but the receiver sees nothing, capturing at both sender and receiver helps isolate the issue:

```bash
# Capture TCP port 9000
sudo tcpdump -nn -i any 'tcp port 9000' -s 0 -w nc-tcp.pcap

# Capture UDP port 9001
sudo tcpdump -nn -i any 'udp port 9001' -s 0 -w nc-udp.pcap
```

For TCP, look for SYN, SYN-ACK, ACK, and payload. For UDP, verify datagrams have the expected source/destination tuple and payload length. Capturing at the sender shows packets leaving the host at the observation point; capturing at the receiver shows packets arriving at the interface; the application may still fail to read them if bound incorrectly or if the socket queue is full.

Wireshark display filters:

```text
tcp.port == 9000
udp.port == 9001
tcp.flags.syn == 1
tcp.flags.reset == 1
```

Do not enable broad payload capture in production unnecessarily. PCAP files can contain tokens, cookies, personal data, or internal content; protect the files and delete them according to retention policies.

## 16. Checking UDP with no response

If sending UDP with `nc -u` produces no output, follow this order:

1. Verify the listener is running and bound to the right address/port.
2. Verify the sender uses UDP mode and the right destination.
3. Capture at the sender to confirm the datagram was generated.
4. Capture at the receiver to see whether the datagram reached the host.
5. Check host firewall, network ACLs, and NAT.
6. Check whether the receiver is reading the socket and has an adequately sized buffer.
7. If a response is expected, verify the server actually sends a reply datagram back to the source address.
8. Check timeouts and terminal/tool output buffering.

A UDP service may receive a request and intentionally send no response by design. Some services only reply when the payload matches the expected protocol. Thus, sending an arbitrary string does not always generate a reply.

## 17. Limitations of nc and socat

These tools are convenient for testing transport, but have limitations:

- Do not automatically verify server identity unless using TLS mode or an appropriate security tool.
- Do not understand application framing unless payloads are formatted properly.
- Do not prove data was committed or processed at the business layer.
- Do not replace load testing, benchmarking, or concurrency testing.
- A successful UDP send does not confirm the datagram arrived.
- A successful TCP connect does not prove TLS, HTTP, or an API works properly.
- Syntax and options vary across implementations and OSes.
- Temporary listeners can unintentionally expose ports if bound to all interfaces.

For application-level functional testing, use dedicated clients like `curl`, `openssl s_client`, `dig`, `iperf3`, or protocol-specific test suites where appropriate.

## 18. Safety when creating listeners or probing ports

Only test hosts and ports belonging to systems you manage or are authorized to test. Port probing and listeners may be flagged as unauthorized scanning or unapproved service exposure if run out of scope.

When creating temporary listeners:

- Prefer binding to `127.0.0.1` or a specific lab interface address.
- Open firewall rules only for the duration needed and for exact sources/destinations.
- Never wire a public socket directly to a shell or command interpreter.
- Never use `EXEC`/`SYSTEM` with untrusted input.
- Stop the listener and verify the port is closed after testing.
- Do not transmit real secrets in test payloads or store uncontrolled captures.

`socat` can connect a socket to a process. That capability is powerful, but can also create remote command execution if misconfigured with a shell or dangerous binary. Use `cat` or an echo handler in labs; never turn data-transfer examples into shell listeners.

## 19. Command reference table

| Goal | Example | Notes |
|---|---|---|
| Probe TCP port | `nc -vz -w 3 host 443` | Tests TCP handshake; options depend on `nc` build |
| TCP listener | `nc -l 9000` | Some builds require `-l -p 9000` |
| TCP client | `nc 127.0.0.1 9000` | Connects to local listener |
| Send TCP text | `printf 'hello\n' \| nc host 9000` | TCP stream; newline is a payload byte |
| TCP echo with socat | `socat TCP-LISTEN:9000,bind=127.0.0.1,reuseaddr,fork EXEC:/bin/cat` | Requires an environment with `/bin/cat` |
| UDP listener | `nc -u -l 9001` | Syntax depends on implementation |
| Send UDP | `printf 'probe\n' \| nc -u -w 1 host 9001` | Does not prove the receiver received it |
| UDP receive with socat | `socat -u UDP-RECV:9001 STDOUT` | Check address semantics in the man page |
| View TCP listeners | `ss -ltnp` | Run on the server host |
| View UDP sockets | `ss -lunp` | Run on the server host |
| Capture TCP/UDP | `tcpdump -nn -i any 'port 9000'` | Choose filter matching transport/port |

## 20. Minimal connectivity testing workflow

A repeatable practical workflow:

1. Select a host/port in a lab or system authorized for testing.
2. On the server, verify the listener with `ss` or start a temporary listener bound to loopback only.
3. From the client, test TCP using `nc -vz` with an explicit timeout.
4. If sending data, send a payload with a known marker and newline/framing.
5. For UDP, start the receiver first, send a datagram, and verify at the receiver or via capture.
6. If no data arrives, capture on both ends and check firewalls, routes, bind addresses, and socket queues.
7. If the port serves TLS, use `openssl s_client` to inspect the handshake and certificate.
8. Record the commands, tool versions, exit codes, timestamps, and results.
9. Stop the listener, close sockets, and verify the port is no longer open.

## 21. Common misconceptions

- **"TCP port connect succeeds means the application works."** It only proves the TCP handshake completed; the application protocol may still fail.
- **"UDP send succeeds means the server received it."** UDP has no default ACK; receiver response or capture is needed to verify.
- **"No UDP response means the port is closed."** The server may receive without replying; UDP has no handshake reporting port state.
- **"One nc command works identically everywhere."** OpenBSD netcat, traditional netcat, and Ncat have different options.
- **"One recv corresponds to one sent line."** TCP is a byte stream; message boundaries belong to the application protocol.
- **"Closing stdin always closes the entire TCP connection the same way."** Tools may half-close or exit differently depending on options/implementation.
- **"Port 443 accepting TCP means HTTPS is valid."** TLS handshake and certificates must be verified separately.
- **"socat only forwards harmless bytes."** When wiring a socket to a process, misconfiguration can expose commands or sensitive data.
- **"ss showing a listener means external clients can reach it."** Firewalls, NAT, and routing may still block the path.
- **"Not seeing packets in the app means packets never reached the host."** Packets can arrive at the interface but be dropped before the socket or read too slowly by the app.

## 22. Key takeaways

`nc` is well suited for quick TCP port checks, creating listeners, and sending raw data; `socat` is more flexible when bridging sockets to STDIO or processes. For TCP, a successful connect confirms the handshake but not the application protocol. For UDP, a successful datagram send does not prove the peer received it because UDP has no default ACK. Listener, timeout, and EOF syntax differ across netcat builds, so always check the help/man page of the installed implementation.

Combine `nc`/`socat` with `ss`, `tcpdump`, and Wireshark to isolate listener, routing, firewall, socket queue, and application issues. During testing, restrict host/port scope, bind listeners to loopback or only the required interface, never attach sockets to shells, and shut down listeners when finished. For TLS or specialized protocols, use protocol-aware tools such as `openssl s_client`, `curl`, `dig`, or `iperf3` rather than inferring from raw TCP/UDP tests.
