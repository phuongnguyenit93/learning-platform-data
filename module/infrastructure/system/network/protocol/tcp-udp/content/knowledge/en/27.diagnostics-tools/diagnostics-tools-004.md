# curl and the Limits of Inferring TCP Behavior from Application-Layer Tools

In the `NETWORK_PROTOCOL_TCP_UDP` module, we distinguish connection-oriented TCP byte streams from independent UDP datagrams, along with their trade-offs in ordering, reliability, and latency. When diagnosing a network service, `curl` is a useful tool for sending HTTP/HTTPS requests and observing results at the application layer. It shows how far DNS, connection establishment, TLS, and the HTTP response progressed from the perspective of the curl library.

However, a successful HTTP request does not prove that TCP never retransmitted, experienced no packet loss, or always had low latency. Likewise, a failed request does not by itself pinpoint whether a SYN was lost, a firewall blocked traffic, or the server was not listening. `curl` tests an end-to-end application path across multiple layers; drawing conclusions about TCP requires combining socket- and packet-level inspection tools such as `ss`, `tcpdump`, or Wireshark. This lesson guides you through controlled use of `curl`, reading timing and verbose output, separating HTTP errors from transport errors, and identifying the limits of inferring from application-layer data.

## 1. What does curl observe?

`curl` is a command-line tool that sends and receives data over many application protocols. In TCP/UDP diagnostics, common cases are:

- HTTP and HTTPS: sending requests, receiving status codes, headers, and response bodies.
- HTTP/1.1 and HTTP/2: typically run over TCP.
- HTTP/3: runs over QUIC, and QUIC uses UDP.
- Other protocols supported by curl depending on build, such as FTP, SMTP, or MQTT.

When running an HTTPS command, `curl` may perform multiple steps: name resolution, address selection, connecting to the server or proxy, TLS negotiation, sending the request, waiting for the response, and reading the body. The final outcome is an application-layer result. Underlying steps such as the TCP handshake, ACKs, retransmissions, flow control, and congestion control are handled by the operating system and protocol libraries; `curl` does not expose all of their packet-level details.

```text
curl
  |
  +-- DNS lookup
  |
  +-- TCP connect (HTTP/1.1 or HTTP/2)
  |       |
  |       +-- TLS handshake (HTTPS)
  |
  +-- HTTP request / response
  |
  +-- read response body
          |
          v
      application result

HTTP/3 runs over QUIC on UDP instead of TCP.
```

The diagram shows the common path; not every request executes every step again. DNS may be cached, connections may be reused, and a proxy may change which endpoint `curl` connects to directly.

## 2. Basic HTTP/HTTPS checks

Simple command:

```bash
curl https://example.com/
```

This command sends an HTTP request and prints the response body to the terminal. To view response headers only:

```bash
curl -I https://example.com/
```

`-I` sends an HTTP HEAD request. HEAD is not equivalent to GET: servers may handle the two methods differently, and middleware or caches may take separate branches. Use `-I` to inspect headers when appropriate, but if an error only occurs on GET or POST, test with the application's actual method and payload.

To view status code and headers together with the body:

```bash
curl -i https://example.com/
```

To print only the status code:

```bash
curl -sS -o /dev/null -w 'HTTP status: %{http_code}\n' https://example.com/
```

On Windows PowerShell, invoke `curl.exe` explicitly to avoid confusion with the `curl` alias in some PowerShell versions:

```powershell
curl.exe -i https://example.com/
curl.exe -sS -o NUL -w "HTTP status: %{http_code}`n" https://example.com/
```

HTTP status is an application-layer result. For example, `404 Not Found` typically proves a valid HTTP response came back from an HTTP endpoint, though not that the resource exists. `500 Internal Server Error` indicates the endpoint returned an application error; TCP may still be working normally.

## 3. Using `-v` to inspect connection progress

The `-v` (verbose) option prints extra details about how `curl` executes the request:

```bash
curl -v https://example.com/
```

Output may contain lines similar to:

```text
* Host example.com:443 was resolved.
* IPv4: 203.0.113.20
*   Trying 203.0.113.20:443...
* Connected to example.com (203.0.113.20) port 443
* ALPN: curl offers h2,http/1.1
* SSL connection using TLSv1.3
> GET / HTTP/2
> Host: example.com
< HTTP/2 200
< content-type: text/html
```

Key details to read:

- **Host resolved:** `curl` received one or more addresses from name resolution.
- **Trying:** `curl` is attempting to connect to the shown endpoint.
- **Connected to:** the transport connection operation used by `curl` succeeded at the API level; for typical HTTP/1.1 or HTTP/2, that is TCP connect.
- **ALPN:** application protocols negotiated over TLS, such as HTTP/2 or HTTP/1.1.
- **SSL/TLS connection:** TLS setup completed under the current verification configuration.
- **Request/response lines:** method, path, HTTP version, and status/headers sent/received by `curl`.

Verbose output helps isolate the failing stage. However, it does not display full SYN, SYN-ACK, ACK, sequence numbers, TCP window, duplicate ACKs, or retransmissions. The `Connected to` line only indicates the connect API succeeded; it does not tell you whether the handshake retransmitted or how long individual packets took.

### Do not confuse HTTP keep-alive with TCP keepalive

HTTP persistent connections / keep-alive allow reusing a single TCP connection across multiple requests. TCP keepalive is a TCP-layer mechanism that sends probes when a connection is idle to check whether the peer is still responsive. These are two different concepts.

A reused HTTP connection avoids creating a new TCP connection for each request. That eliminates handshake overhead and can improve latency. The curl `--no-keepalive` option disables socket-level TCP keepalive probes when supported; it does not force closing the HTTP connection after every request.

## 4. Measuring phases with `--write-out`

`--write-out` (or `-w`) prints statistical variables after a transfer completes. Example:

```bash
curl -sS -o /dev/null \
  -w 'remote_ip=%{remote_ip}\nhttp_code=%{http_code}\nhttp_version=%{http_version}\nnamelookup=%{time_namelookup}s\nconnect=%{time_connect}s\nappconnect=%{time_appconnect}s\npretransfer=%{time_pretransfer}s\nstarttransfer=%{time_starttransfer}s\ntotal=%{time_total}s\n' \
  https://example.com/
```

Timing variables are cumulative timestamps measured from the start of the transfer; they are not independent durations to be summed. You can subtract consecutive timestamps to estimate each phase in a simple request:

| Variable | General meaning |
|---|---|
| `time_namelookup` | Time from start until name resolution completes. |
| `time_connect` | Time from start until connection to the server or proxy along the used path completes. |
| `time_appconnect` | Time from start until the security handshake (typically TLS, if present) completes. |
| `time_pretransfer` | Time from start until ready to begin the application transfer. |
| `time_starttransfer` | Time to first byte of the response (TTFB), including prior phases and wait for processing/response. |
| `time_total` | Total transfer duration for the curl operation. |
| `remote_ip` | Remote IP address that curl connected to for the transfer. |
| `http_code` | HTTP status code received; `000` typically indicates no valid HTTP response was received. |
| `http_version` | HTTP version used, if applicable. |

For HTTPS over TCP, you can estimate:

```text
DNS phase              ~= time_namelookup
connect phase          ~= time_connect - time_namelookup
TLS phase              ~= time_appconnect - time_connect
pre-transfer overhead  ~= time_pretransfer - time_appconnect
wait to first byte     ~= time_starttransfer - time_pretransfer
receive phase          ~= time_total - time_starttransfer
```

This is a heuristic for reading timestamps, not an exact physical breakdown in every setup. Proxies, redirects, connection reuse, DNS caching, HTTP/3, and curl version behavior can alter the actual meaning. With reused connections, some setup phases may read 0 or not reflect a new handshake in that request.

### 4.1. Printing connection count and redirects

Other useful variables:

```bash
curl -sS -L -o /dev/null \
  -w 'code=%{http_code}\nredirects=%{num_redirects}\nconnections=%{num_connects}\nsize=%{size_download}\nspeed=%{speed_download}\ntotal=%{time_total}s\n' \
  https://example.com/
```

- `num_redirects` reports the number of redirects followed during the transfer.
- `num_connects` reports how many new connections were made during the transfer; useful when checking connection reuse and redirects.
- `size_download` and `speed_download` describe downloaded bytes and average speed as calculated by curl.

When using `-L`, curl follows redirects. Time and connection counts may span multiple requests/endpoints; inspect the full redirect chain to pinpoint which stage introduces delay.

## 5. Interpreting timing without over-inferring

Suppose `--write-out` returns:

```text
namelookup=0.012s
connect=0.045s
appconnect=0.110s
pretransfer=0.111s
starttransfer=0.290s
total=0.340s
```

We can approximate:

- Name resolution took roughly 12 ms.
- Time from start to connection completion was 45 ms; if there was no proxy/redirect and this was a new TCP connection, the post-DNS connect portion was roughly 33 ms.
- TLS completed at 110 ms, so the interval from connect to appconnect was roughly 65 ms.
- From ready-to-transfer to first byte was roughly 179 ms.
- After the first byte, curl took roughly another 50 ms to finish receiving the response.

Do not conclude that "the TCP handshake took exactly 33 ms" from that subtraction alone. The connect interval is also affected by resolver scheduling, address selection, proxies, socket APIs, and how curl records timestamps. To measure packet-level handshake timing, capture SYN/SYN-ACK/ACK and timestamps at an appropriate observation point.

Similarly, `time_starttransfer - time_pretransfer` is not solely server CPU processing time. It can include the outbound request transit, queuing, application processing, downstream dependencies, server send initiation, and the return path of the response.

## 6. Forcing HTTP versions to isolate the transport path

Different HTTP versions can use different transports:

| Mode | Typical transport | Notes |
|---|---|---|
| HTTP/1.1 | TCP | Can reuse persistent connections. |
| HTTP/2 | TCP + TLS in common Internet deployments | Multiplexes multiple HTTP streams on one TCP connection; TCP byte loss can affect all streams sharing that connection. |
| HTTP/3 | QUIC over UDP | QUIC provides reliability, congestion control, and TLS 1.3 at the QUIC protocol layer. |

Force HTTP/1.1:

```bash
curl --http1.1 -v https://example.com/
```

Request HTTP/2:

```bash
curl --http2 -v https://example.com/
```

Use HTTP/3 only if curl was built with support and the server supports it:

```bash
curl --http3-only -v https://example.com/
```

`--http3-only` enforces HTTP/3 without falling back to other versions. `--http3` may attempt HTTP/3 and fall back depending on the curl version's behavior. Check build support with:

```bash
curl -V
```

`curl -V` lists version, TLS library, and compiled features/protocols. If HTTP/3 support is missing from the build features, HTTP/3 commands will fail even if the server supports it.

When comparing HTTP/2 and HTTP/3, do not describe it as comparing TCP against raw UDP. HTTP/3 uses QUIC running over UDP, and QUIC implements its own reliability, security, and congestion control. UDP is only the datagram transport underneath QUIC.

## 7. Pinning an exact endpoint with `--resolve`

DNS may return multiple addresses or a different resolver result than expected. `--resolve` maps a hostname and port to a specific IP address for a single run while keeping the URL hostname for the HTTP Host header and TLS verification:

```bash
curl -v \
  --resolve example.com:443:203.0.113.20 \
  https://example.com/
```

This command is useful when you want to test a specific backend IP while preserving the hostname in the URL. It helps separate DNS/load-balancing issues from an issue on a single endpoint. `203.0.113.20` is an example documentation IP; replace it with an actual IP you are authorized to test.

`--connect-to` can redirect the connection target for a specific host/port without changing the application-layer URL hostname:

```bash
curl -v \
  --connect-to example.com:443:backend.internal:8443 \
  https://example.com/
```

This is useful for testing a backend or alternate port in an authorized environment. Understand DNS, TLS SNI, certificate hostnames, and HTTP Host clearly: keeping the application hostname does not mean every backend certificate is valid. TLS must still verify the identity expected by the client.

Do not use `-k`/`--insecure` as a workaround for certificate errors in real environments. That option disables certificate verification and can hide misconfigurations or expose traffic to MITM attacks. If an internal CA is needed, configure the trusted CA with `--cacert` per organizational procedure.

## 8. Proxies change what curl is measuring

Environment variables such as `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, or proxy configuration can cause curl to connect to a proxy instead of the target server. When that happens:

- `time_connect` may measure the connection to the proxy.
- TLS may terminate at the proxy or be tunneled through the proxy depending on configuration.
- `remote_ip` may be the proxy's address rather than the origin server's IP.
- An error may originate from the proxy, the proxy's DNS, the tunnel, or the origin.

Inspect the environment proxy settings and verbose output. You can bypass the proxy for a single test using `--noproxy` if network policy permits:

```bash
curl --noproxy '*' -v https://example.com/
```

Not every environment allows direct connections. If a corporate network mandates going through a proxy, bypassing may fail or violate policy. During investigations, explicitly record whether the request went through a proxy.

## 9. Timeouts, retries, and HTTP errors

`--connect-timeout` bounds how long curl waits for connection establishment steps; `--max-time` bounds the total duration of the transfer:

```bash
curl --connect-timeout 5 --max-time 20 -v https://example.com/
```

A curl timeout is a client-side observed timeout. It does not prove exactly which packet was lost or which component failed to respond. A timeout can happen during DNS, TCP connect, TLS, waiting for response, or reading the body; verbose output and timings help identify the stage.

### 9.1. curl retries are not TCP retransmissions

The `--retry` option instructs curl to retry the transfer upon certain retryable errors:

```bash
curl --retry 3 --retry-delay 1 --max-time 30 https://example.com/
```

This is an application/transfer-level retry orchestrated by curl. TCP retransmission is the TCP stack resending segments/bytes when it detects loss or timeout, usually occurring beneath the application without re-invoking the request. The two mechanisms differ:

| Mechanism | Layer | Unit retried | Managed by |
|---|---|---|---|
| TCP retransmission | Transport | Bytes/segments in the TCP stream | Operating system TCP stack |
| curl `--retry` | Application/HTTP tool | Request/transfer per curl policy | curl |
| Application retry | Business layer | An operation or transaction | Application code |

Not every request is safe to retry. GET is typically designed to be idempotent under HTTP semantics, though actual application behavior should still be verified. POST may create an order, charge an account, or trigger a job; if the server processed the request but the response was lost, retrying could execute the action a second time. For non-idempotent operations, use an idempotency key or status lookup before retrying.

### 9.2. HTTP errors differ from transport errors

Examples:

- HTTP `404`, `500`, or `503`: curl received an HTTP response with that status. This is an application-layer outcome, even if the underlying cause relates to configuration or server load.
- `Could not resolve host`: failed at name resolution before any endpoint connection occurred.
- `Connection refused`: connect was rejected; typically an RST or equivalent rejection, though packet capture is needed to confirm the path.
- `Connection timed out`: connect or network operation did not finish within the timeout; does not uniquely identify one root cause.
- TLS certificate error: the connection reached TLS verification, but the certificate or identity was rejected.
- `Empty reply from server`: curl did not receive a valid expected HTTP response; the connection may have closed or the peer sent no HTTP data.

Depending on options, `curl -f`/`--fail` makes curl return an error exit code for certain error HTTP statuses. That does not turn an HTTP 500 into a TCP error. Read the status code, exit code, and verbose output together.

## 10. What curl cannot prove about TCP

`curl` is an application-layer tool. It is useful for verifying request/response behavior and measuring end-to-end timing, but it is not a packet analyzer or TCP state inspector.

| curl result | What you can conclude | What you cannot conclude from that result alone |
|---|---|---|
| Request succeeds | The endpoint returned a response in the protocol curl used. | There was no packet loss, retransmission, duplicate ACK, or congestion. |
| `Connected to ...` | The transport connection curl needed succeeded at the API level. | The TCP handshake had exactly three packets, zero retransmissions, or no middlebox interference. |
| Low `time_connect` | The connection phase measured by curl's milestone was fast in that run. | Network RTT is always low or the TCP congestion window is large. |
| High `time_starttransfer` | The client waited a long time for the first byte. | Server CPU is slow; delay could also be network, queuing, proxy, or backend. |
| HTTP 200 | The server/proxy returned status 200. | Payload is business-valid, data is complete, or the server durably persisted state. |
| Timeout | The transfer did not complete within the time limit. | SYN was dropped by a firewall, server is down, or which specific packet was lost. |
| Retry succeeds | A subsequent attempt completed per curl. | TCP retransmission happened or the first attempt was never processed by the server. |

To confirm TCP retransmissions, inspect sequence numbers and ACKs in a packet capture or TCP analysis tool. To view socket state, estimated RTT, retransmission counters, and congestion-related info on a Linux endpoint, use `ss -ti` where appropriate. To see what actually appears on the interface, use `tcpdump` or Wireshark.

## 11. Combining curl with lower-layer tools

A good diagnostic workflow moves from the application down to sockets and packets:

| Question | Appropriate tool | Evidence to look for |
|---|---|---|
| What does the HTTP endpoint return? | `curl -i`, `curl -v` | Status code, headers, body, and application errors. |
| How long did DNS/connect/TLS/TTFB take? | `curl -w` | Transfer timing milestones. |
| Does the TCP port accept connections? | `nc -vz host port` or `Test-NetConnection` | Ability to open a TCP connection from the test point. |
| What state are listening/established sockets in? | `ss -lntp`, `ss -ti`, `Get-NetTCPConnection` | Local endpoints, states, and host-level TCP info. |
| Are there SYNs, RSTs, retransmissions, or duplicate ACKs? | Wireshark or `tcpdump` | Flags, sequence/ACK numbers, timestamps, and packet analysis. |
| Does DNS return multiple addresses? | `dig`, `nslookup`, `getent hosts` | Resolver results and resolution time per tool. |
| Are the TLS certificate and handshake valid? | `curl -v`, `openssl s_client` | Certificate, hostname, TLS version, and verification errors. |

Example TCP port check on Windows:

```powershell
Test-NetConnection example.com -Port 443
```

Example on Linux:

```bash
nc -vz example.com 443
```

These commands test the ability to establish a TCP connection to the endpoint. They do not verify that the HTTP handler works or that the TLS certificate is valid. Follow up with `curl` to test the application protocol.

### 11.1. Inspecting TCP on Linux with `ss`

```bash
# Listening TCP sockets
ss -lntp

# Established TCP connections
ss -nt state established

# Detailed TCP info for sockets
ss -ti
```

`ss -ti` can show details such as RTT, retransmission/RTO, congestion window, or other TCP metrics depending on the kernel and socket. This is information at the endpoint running the command, not a complete view of every router along the path.

### 11.2. Capturing packets with tcpdump

```bash
sudo tcpdump -ni any -nn -tttt 'host 203.0.113.20 and tcp port 443'
```

To save a capture:

```bash
sudo tcpdump -ni any -s 0 -w curl-test.pcap 'host 203.0.113.20 and tcp port 443'
```

Then open `curl-test.pcap` in Wireshark and filter:

```text
tcp.port == 443
tcp.flags.syn == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
```

When capturing directly on an endpoint, checksum offload or segmentation offload can make captured packets look different from frames on the wire. If you need to pinpoint the exact drop location, capturing at both ends or on an intermediate device can be more informative than a single capture.

## 12. Controlled experiments to separate DNS, TCP, TLS, and HTTP

A structured series of experiments helps pinpoint which stage introduces an issue. Change one variable at a time and record the timestamp, remote IP, HTTP version, proxy, and outcome.

### Step 1: Check DNS and the selected endpoint

```bash
curl -v -o /dev/null https://example.com/
```

Record the chosen IP in verbose output. If DNS returns multiple addresses, run multiple times or use `--resolve` to test each IP individually.

### Step 2: Force HTTP/1.1 to test the TCP path

```bash
curl --http1.1 -v -o /dev/null https://example.com/
```

HTTP/1.1 over HTTPS uses TCP. If the error appears only on one HTTP version, compare ALPN, proxies, server configuration, and the corresponding transport path.

### Step 3: Measure timing milestones

```bash
curl --http1.1 -sS -o /dev/null \
  -w 'ip=%{remote_ip} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s code=%{http_code}\n' \
  https://example.com/
```

Repeat enough times to observe the distribution rather than a single sample. Keep cache and connection reuse conditions consistent; if you intend to measure new connections, ensure every run actually opens a fresh connection.

### Step 4: Test HTTP/3 separately if supported

```bash
curl --http3-only -v -o /dev/null https://example.com/
```

If HTTP/3 fails while HTTP/1.1 succeeds, UDP may be blocked, QUIC may not be supported, or server/client configuration may mismatch. Do not jump immediately to "firewall blocks UDP"; check UDP captures, server support, and curl features.

### Step 5: Correlate with packet capture

Capture traffic on the right interface while running a timed curl command. Match curl's timestamps against SYN/SYN-ACK/ACK, TLS handshake, data packets, and response. If curl reports a timeout while the capture shows the handshake completed, investigate TLS, HTTP, proxies, or server processing instead of focusing solely on TCP connect.

## 13. Security when using curl for diagnostics

Verbose and trace output can contain sensitive data. `-v`, `--trace`, and `--trace-ascii` may expose URLs, headers, cookies, tokens, request bodies, or response payloads.

Example trace:

```bash
curl --trace-time --trace-ascii curl-trace.txt https://example.com/
```

Tracing is useful for viewing curl-layer activity over time, but trace files can contain secrets. Do not attach traces to public tickets or share them with others before inspecting and redacting sensitive information per policy.

Other principles:

- Never send real passwords or tokens just to test connectivity; use test endpoints and test data.
- Never use `--insecure` to bypass certificate validation in real environments.
- When passing an Authorization header with `-H`, avoid leaving tokens in shell history or logs.
- Check redirects before sending credentials; do not assume every redirect target has the same trust level.
- Bound timeouts, output sizes, and retry counts to avoid generating unnecessary load.
- Use authorized addresses and endpoints; never run stress tests against unmanaged services.

## 14. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| `curl` succeeds means TCP did not retransmit. | TCP can retransmit underneath and still deliver the response successfully to curl. |
| `Connected to` proves the TCP handshake took one RTT with zero packet loss. | It only reports the connect API succeeded; packet capture is required to inspect the handshake and retransmissions. |
| `time_connect` is the exact RTT. | It is a cumulative connect timestamp from transfer start, which may include DNS and proxy/path effects. |
| TTFB is purely server CPU processing time. | TTFB also includes outbound transit, queuing, backend processing, and return transit to the first byte. |
| HTTP 500 is a TCP error. | HTTP 500 is an application-layer response; TCP may be working normally. |
| curl `--retry` is TCP retransmission. | `--retry` resends the transfer at the application layer; the TCP stack manages segment/byte retransmissions. |
| `curl -I` tests the exact same path as GET. | `-I` sends HEAD; servers may handle HEAD and GET differently. |
| Port 443 proves TLS is in use. | Port numbers do not dictate protocol; check the actual handshake and configuration. |
| HTTP/3 is plain UDP. | HTTP/3 uses QUIC over UDP; QUIC itself provides security and reliability. |
| HTTP keep-alive and TCP keepalive are the same feature. | One reuses HTTP connections; the other sends TCP-layer probes. |
| One slow curl run proves the server is always slow. | A single sample is affected by caching, routing, background load, DNS, connection reuse, and many other factors. |

## 15. Key takeaways

- `curl` tests transactions at the application layer; verbose and write-out options help observe progress and timing milestones.
- `-v` shows name resolution, connection, TLS/ALPN, and HTTP request/response details, but does not display full TCP flags, sequence/ACK numbers, or retransmissions.
- `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are cumulative milestones; subtract consecutive values to estimate each phase while noting their limitations.
- HTTP/1.1 and HTTP/2 typically run over TCP; HTTP/3 uses QUIC over UDP.
- `--resolve` tests a specific IP while keeping the URL hostname; `--connect-to` overrides the connection endpoint per a specified rule.
- Proxies can cause curl to connect to the proxy instead of the origin; explicitly note the path when interpreting timing.
- An error HTTP status does not mean a TCP error; a timeout does not by itself identify the packet or device causing the failure.
- curl `--retry` is an application-layer retry, distinct from transport-layer TCP retransmission.
- `ss`, `nc`, `Test-NetConnection`, `tcpdump`, and Wireshark supply socket/packet evidence that curl cannot provide.
- Traces and packet captures may contain sensitive data; limit scope, protect files, and scrub secrets before sharing.

Use `curl` to verify whether an application can resolve names, connect, negotiate security, and receive responses. When you need conclusions about TCP handshakes, retransmissions, ACKs, windows, or socket state, switch to lower-layer tools and correlate them with timings, logs, and packet captures. This combination pinpoints whether an issue lies in the application, TLS, sockets, or the network path without over-inferring from a single HTTP request.
