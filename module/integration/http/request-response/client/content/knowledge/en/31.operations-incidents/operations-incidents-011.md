# Using curl, Controlled Logs, and Network Metrics to Isolate Failure Phases

When an HTTP client returns a timeout, asking `Is the upstream slow?` is too broad for effective incident handling. A request might fail to resolve DNS, connect to a proxy without establishing a TLS tunnel, wait inside a connection pool, wait for the server to send the first byte, or receive HTTP 200 while the body is still streaming. Each phase requires different evidence and different remediation.

A single `curl -v` command can help orient an investigation, but it **cannot replace structured logs, metrics from the Java client itself, network telemetry, and correlation across the same timestamp and path**. The goal of this article is to build an evidence-based diagnostic workflow, rather than relying on a single latency number to conclude that DNS, TLS, or the upstream is at fault.

This article belongs to the **Operations and Incidents** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The content applies to service integration applications using JDK HttpClient, Spring RestClient/WebClient, Apache HttpClient 5, or Reactor Netty, combining URIs, headers, authentication, timeouts, retries, and connection management. Examples primarily use Bash on Linux/macOS; on Windows PowerShell 5.1, invoke `curl.exe` instead of relying on the `curl` alias, replace `/dev/null` with `NUL` or an appropriate temporary file path, and verify how the shell handles quotes.

## 1. Learning Objectives

After this article, you will be able to:

1. Construct a timeline of an HTTP call from DNS resolution through releasing the response body.
2. Use `curl --write-out` to capture DNS, TCP connect, TLS handshake, TTFB, and total transfer times.
3. Understand that timing values are **cumulative milestones**, not independent durations.
4. Distinguish an HTTP error status from a failure where no HTTP response was received.
5. Verify protocol, proxy, DNS, IP family, TLS/SNI, redirects, and connection reuse.
6. Design structured, correlated logs without exposing credentials or personal data.
7. Cross-check curl against Java client metrics, pool wait, retry attempts, body decoding, and cancellation.
8. Read socket/TCP/DNS metrics in a controlled manner on Linux/Windows and avoid drawing false conclusions from a single snapshot.
9. Handle timeouts, resets, premature EOF, HTTP/2 stream errors, and TLS trust failures.
10. Complete an incident runbook with hypotheses, evidence, scope limitations, mitigation, and recovery verification.

## 2. Failure Phase Model: Do Not Lump Everything Under "Timeout"

~~~text
T0 caller starts operation
 |
 +-- DNS resolve ----------------- NXDOMAIN / slow resolver
 |
 +-- Pool acquire ---------------- pending queue / acquire timeout
 |
 +-- TCP connect ----------------- refused / unreachable / SYN timeout
 |
 +-- Proxy CONNECT (if HTTPS via proxy)
 |                                407 / tunnel timeout
 |
 +-- TLS + ALPN ------------------- CA / SAN / client cert / handshake
 |
 +-- HTTP request send ----------- write stall / broken pipe
 |
 +-- HTTP response headers ------- slow TTFB / HTTP 429 / 503
 |
 +-- Response body --------------- slow stream / truncated body / reset
 |
 +-- Decode + validate ----------- JSON/schema/size/checksum
 |
 +-- Release resources ----------- InputStream / DataBuffer / pool
 |
 +-- Retry/backoff/fallback ------ overall operation deadline
 |
 T_end domain result
~~~

**Two different clocks:** curl timings typically measure **a single transfer**, whereas an application operation can spend additional time in queues, request encoding, waiting for a pool, retries, backoff, body processing, or calling other dependencies. Do not directly compare a `curl time_total` value against `end_to_end_operation_ms` and conclude there is an inconsistency.

### Initial Diagnostic Table

| First Observation | Suspected Phase | Verifying Evidence |
| --- | --- | --- |
| Host resolution error | DNS | Resolver, DNS records, `curl` exit 6, app resolver |
| Very fast "Connection refused" | TCP | Host/port/listener, reset, curl exit 7 |
| Connect hangs then times out | TCP/connect path | curl connect timeout, SYN retransmits, firewall |
| TLS validation failure | TLS | CA/truststore, hostname SAN, chain, mTLS |
| Proxy demands 407 | Proxy | Proxy routing, CONNECT, proxy auth |
| Fast connect but slow first byte | Server/gateway | TTFB, server request queue, and trace |
| Fast TTFB but very long total | Body/network | Body bytes, bandwidth, stalls, flow control |
| HTTP 429/503 | Response received from server/proxy | Status, `Retry-After`, access logs |
| 200 headers but body fails | Receive/framing/integrity | Partial file, Content-Length, checksum |
| Only Java app is slow, curl is fast | App/client-specific | Pool wait, DNS cache, TLS, retry, decoder |
| 1% of requests are extremely slow | Tail latency | p95/p99, queue, GC, retransmissions, retry |

## 3. Safety Rules Before Running Commands During an Incident

**Only probe authorized endpoints.** Use a read-only health/status route or a safe GET; do not test payment POSTs, delete data, send production tokens, or intentionally generate heavy load just to measure timeouts. If the system enforces data residency or PII policies, prefer staging or a synthetic identity.

Preparations before measuring:

- Choose a **specific operation**, URI template, method, and dependency; do not paste raw production URLs containing IDs/tokens into tickets.
- Identify the incident time window in UTC and check clock synchronization across hosts.
- Run from the **same network namespace/Pod/VM/proxy route** as the application when authorized; curl from a laptop over a different VPN can produce different results.
- Record the Java, curl, and TLS backend versions, protocol, proxy presence, and target region; avoid printing secrets.
- Bound every transfer with `--connect-timeout` and `--max-time` so the command never hangs indefinitely.
- By default, do not follow redirects, do not retry, do not print response bodies to the terminal, and do not enable verbose traces.
- Only enable detailed captures with approval, protected storage, an expiration/auto-delete window, and a redaction step.

**Do not use `-k/--insecure` as a fix for TLS errors.** Bypassing certificate verification can mask the real fault and expose traffic to a man-in-the-middle attacker. When needed for lab testing, keep it strictly isolated from real traffic/credentials and never promote this flag into application configuration.

## 4. Baseline curl Command: Measure Milestones Without Exposing the Body

The commands below use the example URL `https://api.example.test/health` as a **placeholder**; replace it with an endpoint you are authorized to access. The domain `example.test` is reserved for documentation examples, not a live server.

~~~bash
curl --silent --show-error \
  --output /dev/null \
  --connect-timeout 3 \
  --max-time 10 \
  --write-out 'code=%{response_code} ver=%{http_version} ip=%{remote_ip} port=%{remote_port} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ready=%{time_pretransfer} first=%{time_starttransfer} total=%{time_total} bytes=%{size_download} new_conn=%{num_connects}\n' \
  'https://api.example.test/health'
~~~

Important notes:

- `--silent --show-error` hides the progress meter while still reporting curl errors; HTTP status still comes from `response_code`.
- `--output /dev/null` suppresses printing the response body, **it does not skip downloading**; curl still performs the transfer, so `time_total` includes body download time.
- `--connect-timeout 3` bounds the **connection phase**; in curl, this phase typically covers DNS, TCP, and TLS/QUIC handshake depending on the protocol.
- `--max-time 10` bounds **a single transfer**; if `--retry` is enabled, the timer can reset per attempt, so do not treat it as an overall retry budget.
- `response_code` can be `000` when no complete HTTP response was received; **000 is not an HTTP status code**.
- `remote_ip` can be a proxy, load balancer, or final destination depending on topology.
- `new_conn` is the number of new connections opened for the transfer according to libcurl, not the Java client's socket count.
- Do not include `url_effective`, `url`, query strings, or request headers in shared output if the URL contains secrets or PII.

### Capturing the curl Process Exit Code as Well

Bash:

~~~bash
curl --silent --show-error \
  --output /dev/null \
  --connect-timeout 3 --max-time 10 \
  --write-out 'http=%{response_code} total=%{time_total}\n' \
  'https://api.example.test/health'
rc=$?
printf 'curl_exit=%s\n' "$rc"
~~~

An HTTP 404/500 **does not automatically make curl return a non-zero exit code** unless `--fail` or `--fail-with-body` is enabled. Separate two dimensions: **transport outcome** (curl exit) and **HTTP outcome** (status). When a pipeline must fail on 4xx/5xx, use `--fail` knowing the response body will not be emitted; `--fail-with-body` can expose error bodies if output is not bounded.

## 5. Exact Meaning of `--write-out` Variables

| Variable | Milestone Measured From Transfer Start | Usage |
| --- | --- | --- |
| `time_namelookup` | Name lookup completed | Detect slow DNS in the transfer |
| `time_connect` | TCP connection to server/proxy completed | Analyze connect latency |
| `time_appconnect` | SSL/TLS or equivalent handshake completed | Analyze TLS setup |
| `time_pretransfer` | Ready to begin protocol-level transfer | Includes pre-HTTP-transfer setup steps |
| `time_starttransfer` | First response byte received / TTFB | Combines server processing + request send + network |
| `time_total` | Transfer finished or failed | Total transfer time |
| `time_redirect` | Time spent on redirects before the final transaction | Isolate when analyzing a redirect chain |
| `num_redirects` | Number of redirects followed | Check for abnormal redirects |
| `num_connects` | Number of new connections made for the transfer | Signal of connection reuse |
| `http_version` | HTTP version negotiated/used | Confirm H1/H2 fallback |
| `remote_ip`, `remote_port` | Peer endpoint of the connection | Cross-check proxy/LB/network |
| `size_download` | Body bytes downloaded per libcurl semantics | Compare transfer size |
| `speed_download` | Average download speed | Slow body / bandwidth |
| `ssl_verify_result` | Peer certificate verification result | TLS diagnosis; 0 usually indicates valid verification |

Timing milestones are generally **cumulative from the start of the transfer**, not 6 separate durations to sum together. If all milestones are nearly equal, the request may simply be very fast or the connection was reused.

### How to Approximate Interval Durations

Suppose a **fresh HTTPS request with no redirects and no proxy** outputs:

~~~text
dns=0.020
tcp=0.065
tls=0.125
ready=0.130
first=0.410
total=0.570
~~~

Estimates:

| Interval | Subtraction | Duration |
| --- | --- | ---: |
| Lookup | `time_namelookup` | 20 ms |
| TCP after lookup | `time_connect - time_namelookup` | 45 ms |
| TLS after TCP | `time_appconnect - time_connect` | 60 ms |
| Additional protocol setup | `time_pretransfer - time_appconnect` | 5 ms |
| Before first response byte | `time_starttransfer - time_pretransfer` | 280 ms |
| Body transfer after first byte | `time_total - time_starttransfer` | 160 ms |

These are **approximations**, not an exact decomposition into DNS/TCP/TLS/server CPU. TTFB also includes upload, proxy hops, request travel time, server queue, and response network transit. TCP/TLS timings also vary with proxies, DNS caching, HTTP/2 reuse, redirects, connection coalescing, and happy-eyeballs.

### Do Not Subtract Milestones Unconditionally

- If a connection was reused, `time_connect`/`time_appconnect` may be `0` or not reflect a new handshake.
- For plain HTTP without TLS, `time_appconnect=0` is normal and not a TLS error.
- For redirect chains, each milestone may describe the final transfer while `time_redirect` holds earlier steps; consult the curl manual.
- With an HTTP CONNECT proxy, tunnel setup and proxy auth can fall into different intervals than a direct TLS request.
- If a transfer fails before reaching a milestone, a value of `0` does not mean that phase was infinitely fast; it may **never have been reached**.
- `time_total` measures until the transfer terminates, even when it ends in timeout; it does not prove a complete response.

## 6. Hypothesis-Driven Timing Interpretation Examples

| Timing Pattern | Primary Hypothesis | Further Checks |
| --- | --- | --- |
| High `dns`, subsequent milestones absent | Resolver / DNS path | Resolver logs, cache, NXDOMAIN, DNS query |
| High `tcp - dns` | Network to peer, SYN retries, firewall | SYN retransmits, route, LB, remote port |
| High `tls - tcp` | TLS handshake, proxy tunnel, or certificate | TLS backend, SNI, ALPN, proxy, server TLS CPU |
| High `first - ready` | Server queue/processing, request upload, or gateway | Server trace, queue, DB, upload bytes |
| High `total - first` | Large/slow body, network, streaming consumer | Download bytes, throughput, TCP loss |
| Fast milestones but curl exit != 0 | Protocol/framing/certificate/transport error | Error code, filtered stderr, peer logs |
| Curl fast, app slow | Pool wait, retry, body decode, or different path | Java metrics, pod namespace, timeouts |
| Fast HTTP 429/503 | Upstream/gateway processed and rejected | Status, Retry-After, rate limiter |
| HTTP 200, truncated body | Transfer integrity | Exit 18/56, expected bytes, hash |

**Rule:** each pattern forms a **hypothesis**, not a conclusion. To isolate the cause, obtain at least one independent piece of evidence: server/proxy logs, pool metrics, TCP retransmits, a trace span, or same-time comparison results.

## 7. Reading HTTP Status and curl Exit Code Together

| Common curl Exit Code | Preliminary Interpretation | What Not to Conclude Immediately |
| --- | --- | --- |
| 0 | Transfer succeeded according to curl | Business result definitely succeeded |
| 5 | Could not resolve proxy | Origin DNS is definitely broken |
| 6 | Could not resolve host | DNS record deleted; could be resolver/network/cache |
| 7 | Failed to connect to peer | Not synonymous with connect timeout |
| 18 | Transferred fewer bytes than expected per framing | Not necessarily intentional upstream disconnect |
| 22 | HTTP status treated as error when fail flag is set | Not a TCP error |
| 28 | Operation/connection timeout | Unknown which phase without timings |
| 35 | SSL/TLS connection problem | Unknown whether cert vs protocol vs peer |
| 47 | Too many redirects | DNS or TCP is not the primary issue |
| 52 | Server returned no valid reply | Could be app/proxy/premature close |
| 56 | Failure receiving network data | Could be reset, EOF, or transport |
| 60 | Peer certificate cannot be verified | Check CA, chain, hostname |
| 92 | HTTP/2 stream/framing layer error | Not HTTP status 92 |

**Exit codes are not Java exception taxonomy.** The same underlying error may be wrapped into different exceptions by JDK HttpClient, RestClient, WebClient, or Apache HttpClient 5. Map them into controlled internal error categories: `DNS_FAILURE`, `CONNECT_REFUSED`, `CONNECT_TIMEOUT`, `TLS_VALIDATION`, `RESPONSE_TIMEOUT`, `INCOMPLETE_BODY`, `HTTP_5XX`, `CANCELLED`.

## 8. DNS: Determining Whether Resolution Is Actually Slow

First, inspect what addresses the hostname resolves to and via which resolver; keep in mind a hostname may have multiple A/AAAA records, a CNAME chain, or split-horizon DNS.

~~~bash
# Replace with a hostname you are authorized to test.
dig api.example.test A
dig api.example.test AAAA
dig api.example.test CNAME

# These tools may not be installed on every image.
getent ahosts api.example.test
nslookup api.example.test
~~~

Data to cross-check:

- DNS record/TTL, authoritative DNS vs caching resolver.
- Which resolver the Pod/container uses, and whether DNS search suffixes or `ndots` trigger extra queries.
- A/AAAA records and IPv4/IPv6 ordering; happy-eyeballs may pick one over the other.
- The JVM DNS cache and libcurl differ; fast curl resolution does not prove the Java DNS cache is healthy.
- A service may route through a proxy; in that case origin DNS may be performed by the proxy rather than the curl client.
- Existing pooled connections skip DNS lookups, so benchmarking one request may not exercise DNS at all.

### Distinguishing IPv4 vs IPv6 (Strictly to Test a Hypothesis)

~~~bash
curl --ipv4 --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 8 \
  --write-out 'v4 code=%{response_code} ip=%{remote_ip} total=%{time_total}\n' \
  'https://api.example.test/health'

curl --ipv6 --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 8 \
  --write-out 'v6 code=%{response_code} ip=%{remote_ip} total=%{time_total}\n' \
  'https://api.example.test/health'
~~~

If IPv6 fails while IPv4 succeeds, inspect AAAA routing/firewalls and network policies before deleting AAAA records or forcing IPv4 application-wide. Forcing an IP family is an experiment, not a default permanent fix.

## 9. TCP Connect: Refused, Timeout, Unreachable, and Reuse

~~~text
Refused:
Client ------ SYN ------> Peer :443 (no listener)
Client <----- RST -------- Peer
Result: fast failure

Timeout:
Client ------ SYN ------> [packet drop]
Client ------ SYN ------> [retry]
            ...
Result: connect deadline

Unreachable:
Client ------ route lookup --> no route / network unreachable
Result: routing error, can fail very fast
~~~

On Linux, you can inspect socket counts and TCP retransmissions **when authorized**:

~~~bash
ss -s
ss -tan state established
ss -tan state syn-sent
ss -tan state time-wait

# Global TCP counters, depends on distro/package:
nstat -az | grep -E 'TcpRetransSegs|TcpExtTCPSynRetrans|TcpExtTCPTimeouts'
~~~

How to interpret:

- Rising `SYN-SENT` can indicate unestablished TCP connections; inspect target IP, network path, and duration.
- Rising `TIME-WAIT` can reflect many short-lived connections; **it does not by itself prove an error**.
- High `ESTABLISHED` can result from legitimate keep-alive connections or pool sizing.
- Node retransmission counters are **node-wide** data and cannot by default be attributed to a single request or Pod.
- A single `ss` snapshot can miss brief faults; measure time series and correlate with traffic volume.

On Windows, `Get-NetTCPConnection` and `Test-NetConnection` can show connection states and TCP reachability; however, `Test-NetConnection` reporting TCP connectivity **does not confirm** valid HTTP, TLS certificates, or response bodies.

## 10. TLS: Isolating Handshake, Trust Chain, Hostname, and mTLS

When `curl` reports a TLS error, record:

1. Hostname used in the URL, SNI sent, and certificate Subject Alternative Names.
2. curl's trust roots/CA bundle vs the JVM truststore (which can differ).
3. Whether proxy TLS interception or CONNECT is in effect.
4. TLS version/ciphers/ALPN on both client and server.
5. Whether the server requires an mTLS client certificate.
6. Certificate rotation timing, certificate expiry, and clock skew.

Example TLS metadata check for an **authorized** endpoint:

~~~bash
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -alpn h2,http/1.1 \
  -verify_return_error \
  -verify_hostname api.example.test \
  </dev/null
~~~

Do not paste the entire output into tickets if it exposes sensitive infrastructure details; record only necessary evidence such as protocol, trust verification result, approved issuer fingerprint, and error category. `openssl s_client` may not use the same CA/truststore as Java; a clean OpenSSL run **does not prove** the Java truststore is correct.

### Why Not Use `--insecure` as a "Fix"?

`curl --insecure` may make a request "succeed" when verification is broken, which only forms a hypothesis that the issue lies in trust/hostname/chain. In production, never disable TLS validation to preserve availability. Inspect the truststore, SAN, SNI, mTLS, and potential proxy interception, and fix the root cause.

## 11. Proxy, Gateway, and Redirects: The Path Is Not Always Direct

~~~text
Java app / curl
      |
      v
Corporate HTTP proxy
      |
  CONNECT tunnel
      |
      v
TLS gateway / ingress
      |
      v
Upstream service
~~~

An HTTP proxy can return `407 Proxy Authentication Required` before reaching the origin. A gateway can return `502/503/504` even when the upstream application never received the request. Origin DNS resolution may be performed by the proxy. When using an HTTPS proxy tunnel, `time_connect` measures TCP to the proxy; `time_appconnect` may include tunnel/TLS negotiation depending on libcurl and topology.

### Checking Proxy Presence Without Printing Passwords

- Identify whether the app/client uses a system proxy, JVM proxy selector, or explicit proxy.
- Check whether `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, or `ALL_PROXY` **are set**; do not print their raw values because they may contain credentials.
- In curl, `-v` can expose proxy auth and request headers; enable it only when redaction is prepared.
- If comparing "via proxy" vs "direct", obtain approval because bypassing a proxy can violate egress policy.
- Compare remote IP/port and proxy access logs at the same timestamp/trace ID.

### Redirects Alter Measurements

A default command may **not automatically follow redirects**; `--location`/`-L` can issue extra requests to different hosts. For authorization flows or signed URLs, do not blindly enable redirects while diagnosing without understanding credential forwarding and egress policy.

~~~bash
# Check 3xx status first without following automatically:
curl --silent --show-error --output /dev/null \
  --max-time 10 \
  --write-out 'code=%{response_code} redirects=%{num_redirects} redirect_time=%{time_redirect} total=%{time_total}\n' \
  'https://api.example.test/health'
~~~

If you need to inspect `Location`, do so in a protected environment and redact query strings/tokens before sharing. A `Location` header can contain signed URLs, session IDs, or internal addresses.

## 12. Comparing HTTP/1.1 and HTTP/2 During Isolation

If the upstream, proxy, and client support both, the same endpoint can be probed with both protocols to test hypotheses about multiplexing, stream resets, or gateway protocol handling.

~~~bash
curl --version  # Check Features: whether HTTP2 and the TLS backend support it.

curl --http1.1 --silent --show-error \
  --output /dev/null --connect-timeout 3 --max-time 10 \
  --write-out 'h1 negotiated=%{http_version} code=%{response_code} total=%{time_total}\n' \
  'https://api.example.test/health'

curl --http2 --silent --show-error \
  --output /dev/null --connect-timeout 3 --max-time 10 \
  --write-out 'h2 negotiated=%{http_version} code=%{response_code} total=%{time_total}\n' \
  'https://api.example.test/health'
~~~

**Read `http_version` from the actual output**, rather than assuming `--http2` always means HTTP/2 was used. With TLS, ALPN and proxies determine negotiation; HTTP/2 can fall back to HTTP/1.1 when the server or path does not support it. Use the same target, method, headers, body, and network path when comparing.

HTTP/2-specific hypotheses:

- Server advertises a low `SETTINGS_MAX_CONCURRENT_STREAMS`, causing the client to queue streams.
- Individual streams reset while other connections stay alive; log RST_STREAM/GOAWAY per observability policy.
- Connection-level or stream-level flow control throttles downloads.
- Packet loss on a single TCP connection stalls multiple shared streams.
- A proxy terminates HTTP/2 from the client and connects over HTTP/1.1 to the origin.
- A client pool holds one HTTP/2 connection with many streams; a low socket count **does not prove** requests are not backlogged.

A single curl command cannot easily prove stream concurrency issues. You need Java client metrics (active/pending streams if the transport exposes them), server HTTP/2 settings, request queues, and controlled concurrent load. **Do not enable system-wide HTTP/2 debug logs** just to inspect stream IDs, as this can spike log volume and expose headers.

## 13. Comparing Target IPs with `--resolve` While Preserving TLS Hostname

When suspecting DNS returns the wrong endpoint or a single backend/IP is unhealthy, curl's `--resolve` option pins a `hostname:port` to a verified IP. This isolates DNS resolution for that name from the test while keeping the URL hostname for Host/SNI/certificate verification.

~~~bash
# 203.0.113.50 is a documentation example IP; replace with an authorized IP.
curl --resolve 'api.example.test:443:203.0.113.50' \
  --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 10 \
  --write-out 'code=%{response_code} ip=%{remote_ip} connect=%{time_connect} total=%{time_total}\n' \
  'https://api.example.test/health'
~~~

**Interpretation caveat:** `--resolve` injects a DNS entry for curl, but **does not guarantee** bypassing a proxy if requests route through an HTTP proxy; nor does it necessarily exercise the same load balancer or service mesh path. An arbitrary origin IP may reject direct access or present a different certificate; never disable TLS verification to force it to pass.

Comparison:

| Result | Hypothesis |
| --- | --- |
| Normal DNS fails, `--resolve` succeeds | Issue with resolver/DNS record or DNS-based routing |
| Both fail with identical TLS validation error | Chain/SAN/truststore, mTLS, SNI, or interception |
| IP A healthy, IP B slow | Backend/zone/LB path requiring log correlation |
| Only curl outside Pod succeeds | Different network namespace/proxy/egress/app policy |

This is a diagnostic tool, not an excuse to hard-code IPs in the application. If backends use autoscaling, service discovery, and IP rotation, pinning IPs long-term will cause the next outage.

## 14. Body and Framing: Receiving HTTP 200 Does Not Mean Done

Measurements stopping at response headers easily miss failures such as:

- Body streaming very slowly after a short TTFB.
- HTTP/1.1 `Content-Length` exceeding bytes actually received.
- Chunked body missing a valid terminator.
- Truncated or corrupted gzip stream.
- JSON violating the contract, or a file failing checksum validation.
- Caller cancelling before consuming the entire body.
- HTTP/2 stream reset mid-body.

With `curl --output /dev/null`, curl still reads the body and can detect missing bytes per HTTP framing. However, if the server sends the expected byte count with corrupt content, **curl has no knowledge** of application checksums or schema contracts unless verified at the application layer.

### Separating TTFB From Body Transfer Time

~~~bash
curl --silent --show-error \
  --output /dev/null \
  --connect-timeout 3 --max-time 30 \
  --write-out 'first=%{time_starttransfer} total=%{time_total} downloaded=%{size_download} speed=%{speed_download} exit_http=%{response_code}\n' \
  'https://api.example.test/authorized-small-download'
~~~

If `time_starttransfer=0.12s` while `time_total=18s`, suspect the body download, network, or consumer path. Note that `--output /dev/null` excludes real disk write speed and Java application decoding from the benchmark; if the app streams to disk, measure disk writes and completed bytes as well.

### Detecting Stalled Links

~~~bash
curl --silent --show-error \
  --output /dev/null \
  --connect-timeout 3 --max-time 20 \
  --speed-limit 1024 --speed-time 5 \
  --write-out 'code=%{response_code} bytes=%{size_download} total=%{time_total}\n' \
  'https://api.example.test/authorized-small-download'
~~~

`--speed-limit`/`--speed-time` aborts the transfer when throughput stays below a threshold for a duration; this is not identical to a Java client's server read timeout or overall deadline. **Use an appropriate payload:** a 100-byte body makes speed-limit checks meaningless compared to larger files. Always include `--max-time` to prevent indefinite hangs.

### File Integrity

When verifying a file, download to a secure temporary path owned by the incident responder, bound the maximum size, and verify SHA-256 against a **trusted manifest**. Do not log signed download URLs, do not publish files before hashes match, and delete temporary artifacts per policy. Without an expected hash or size, a clean EOF only confirms that the HTTP transfer completed per framing—**it does not prove the business data is valid**.

## 15. Connection Reuse: curl and Java Do Not Share a Pool

Each invocation of `curl` as a new process normally has a connection cache **scoped to that process**. A Java application may reuse JDK HttpClient, an Apache connection manager, or Reactor Netty's `ConnectionProvider` over a long lifetime. Consequently:

- Curl returning in 120 ms while Java takes 900 ms can happen because Java is waiting for a pool slot or retrying.
- A curl process opens a fresh connection, whereas Java may hit a stale pooled connection or saturated HTTP/2 stream slots.
- A curl invocation may use different shell proxy settings than the Java app.
- The JVM DNS cache, `SSLContext`, and connection TTL differ from libcurl.
- Java's `BodyHandler`/codec/data decoding adds latency after HTTP headers arrive.

### Comparing Cold vs Warm Connections

In curl, passing multiple URLs within the **same process invocation** can reuse connections according to host/protocol/policy, whereas separate shell invocations normally cannot. In Java, test cold/warm paths using the real client/transport lifecycle and corresponding logs/metrics; never instantiate `new HttpClient()` per request to mimic production.

The `num_connects` metric for a single transfer shows connections created for that transfer, not "how many active connections exist in the Java pool." You must read metrics from the application's own connector or connection manager.

## 16. Controlled Logging: Sufficient for Diagnosis Without Data Leaks

A good log record should answer: **Who called? Which dependency? Which operation? Which phase? What outcome? How long? Were there retries?**

Recommended structured log example:

~~~json
{
  "timestamp": "2026-12-11T03:00:00Z",
  "severity": "WARN",
  "event": "outbound_http_attempt_failed",
  "service": "checkout-service",
  "dependency": "catalog-partner",
  "operation": "catalog.product.lookup",
  "uriTemplate": "/v1/products/{productId}",
  "method": "GET",
  "attempt": 2,
  "httpStatus": null,
  "errorCategory": "RESPONSE_TIMEOUT",
  "elapsedMs": 812,
  "retryable": true,
  "traceId": "trace-synthetic-example",
  "spanId": "span-synthetic-example"
}
~~~

Example IDs are synthetic. In real tracing systems, format trace/span IDs per platform standards. **Never** attach `traceId` or `spanId` as metric labels.

### Which Fields Should Appear?

| Field | Safe Example | Purpose |
| --- | --- | --- |
| `service`, `environment` | checkout, prod | Incident scope |
| `dependency`, `operation` | catalog, product.lookup | Call grouping |
| `uriTemplate` | `/v1/products/{id}` | Bounded route analysis |
| `method` | GET | Idempotency/timeout policy |
| `httpStatus` | 429, 503, or null | Whether an HTTP response arrived |
| `errorCategory` | DNS_FAILURE, TLS_VALIDATION | Failure phase |
| `attempt`, `maxAttempts` | 1/3 | Retry amplification |
| `elapsedMs` | 812 | Attempt timing |
| `overallElapsedMs` | 1240 | Timing including retry/backoff |
| `poolAcquireMs` | 480 | Distinguish queueing from network |
| `protocol` | HTTP_1_1, HTTP_2 | H1/H2 |
| `bytesReceived` | 1024 | Body completion/truncation |
| `traceId`, `spanId` | Trace identifiers | Correlation, logs/traces only |
| `peerGroup` | gateway-eu | Grouped network route |

**Never log by default**: full URLs/queries, `Authorization`/`Proxy-Authorization`, `Cookie`/`Set-Cookie`, JWTs, API keys, signed queries, request/response bodies, verbatim exception messages, emails, tenant IDs, user IDs, payment payloads, or client certificate private keys. Even tenant-specific hostnames may be sensitive data unsuitable for tickets.

### Use Error Categories Instead of Raw Messages

~~~text
Do:
dependency=catalog operation=product.lookup
errorCategory=CONNECT_TIMEOUT attempt=1 elapsedMs=1001

Avoid:
GET https://user:pass@host/private/2734?token=secret failed;
Authorization: Bearer eyJhbG...;
responseBody={"email":"..."}
~~~

When exception details are needed, log the **class name and a safe error code**; a network library's `exception.getMessage()` may embed hostnames, URLs, or sensitive payloads. If full stack traces are approved for an investigation, store them in a controlled channel and scrub tokens/PII before sharing.

## 17. Correlating curl, Logs, Metrics, and Traces

For valid comparisons, align **time windows, dependency, and request path**. Do not inject random request IDs into metrics to "link" events; use trace/span IDs in logs and tracing instead.

~~~text
Synthetic caller
   |
   | X-Correlation-ID (approved test token)
   v
Gateway / ingress
   |
   | traceparent / trace context
   v
Java HTTP client
   |
   +--- HTTP attempt spans
   |
   +--- Local pool metrics
   |
   +--- Structured logs
   |
   v
Upstream access log / service trace
~~~

**Do not blindly trust correlation headers from the Internet:** validate format and length, prevent newline injection, and never use them for authorization. When investigating a specific request, use a synthetic correlation ID containing no PII. A request ID can be passed in an HTTP header if permitted by the API and consistent with tracing policy.

### What Questions Should Logs Answer?

1. When did the app start the request, and did it wait in a queue?
2. Was the request sent onto the network?
3. When did retry attempts #2/#3 occur, and why?
4. Did response headers contain a status code?
5. Was the body fully read or cancelled/reset?
6. What was the cause chain of a DNS/connection/TLS exception?
7. Did the application fall back or time out **before** the upstream responded?
8. Does the gateway trace match the upstream access log?

**Beware of sampling:** a request missing from traces does not prove it never executed; trace sampling, load balancer log drops, clock skew, or telemetry loss can hide evidence. Prefer additional independent evidence before concluding.

## 18. Distinguishing Failures Before vs After Upstream Processing

For read-only requests, retrying after a transport error can be reasonable if the operation is safe and deadline remains. For mutations like `POST /payments`, losing the connection after sending the request **does not prove the upstream failed to commit**.

~~~text
Caller                  Payment server
  |-- POST /payments ------>|
  |                         | commit transaction
  |<----- TCP reset --------|
  |
  +-- Caller only knows "response unknown"
~~~

Operations must:

- Separate `NETWORK_FAILED_BEFORE_SEND` when supported by strong evidence from `OUTCOME_UNKNOWN_AFTER_SEND` when uncertain.
- Never instruct operators to "replay the POST with curl" merely because of a timeout.
- Use idempotency keys and reconciliation endpoints if supported by the contract.
- Check upstream trace/access logs and transaction IDs via authorized channels.
- Keep all retries within a single deadline and avoid cascading multi-layer retries.
- Respect `Retry-After` on 429/503 without waiting past the caller's deadline.

For GET downloads, a mid-body disconnect requires verifying size/digest/ETag; never publish partial data. Even after receiving HTTP 200 headers, the operation can still fail at the body stage.

## 19. Cross-Checking curl Against Java Clients

| Question | curl | JDK HttpClient | RestClient/WebClient |
| --- | --- | --- | --- |
| Actual protocol | `%{http_version}` | `HttpResponse.version()` | Version-specific connector/server logs |
| DNS | `time_namelookup` | JVM resolver/cache, diagnostics | Underlying connector DNS |
| TCP connect | `time_connect` | connect timeout, JFR/OS | Transport TCP metrics |
| TLS | `time_appconnect` | SSLHandshakeException/JFR | TLS/SSL bundle/connector |
| Pool wait | Does not reflect Java pool | Limited pool stats in JDK public API | Apache/Netty pool metrics |
| Header TTFB | `time_starttransfer` | Custom timing/trace | Observation/transport metrics |
| Body completion | `time_total` | BodyHandler/stream lifecycle | bodyToMono/Flux, response consumption |
| Retry | curl retry options if enabled | Application policy | Spring/Resilience4j/Reactor policy |
| Overall operation | Single transfer or retry chain | App-level stopwatch | App observation/span |
| Cancellation | curl process/timeout | Future cancel, close stream | Reactive subscription cancel |

**The JDK HttpClient public API lacks a unified pool management API** equivalent to Reactor Netty's `ConnectionProvider`. Therefore, never conclude "no pool metrics visible" means "no pool exists"; use JFR/OS telemetry, in-flight counters, and controlled benchmarks.

### Choice of JDK HttpClient BodyHandler Also Changes Measurements

`BodyHandlers.ofString()` typically buffers the full body before returning the response; `BodyHandlers.ofInputStream()` may return once headers arrive, with body transfer occurring as the caller reads the `InputStream`. Thus, latency measured around `send` **does not equal** full-body latency when using a streaming handler.

## 20. Safe Java Instrumentation Example for HTTP Calls

The example below illustrates an adapter method using JDK HttpClient for small responses, logging the **operation template** instead of the real URL:

~~~java
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class CatalogHttpAdapter {
    private static final Logger log =
            LoggerFactory.getLogger(CatalogHttpAdapter.class);

    private final HttpClient client;

    public CatalogHttpAdapter(HttpClient client) {
        this.client = client;
    }

    public String getProduct(HttpRequest request)
            throws IOException, InterruptedException {

        // The real URI lives inside HttpRequest; do not log it directly.
        final String operation = "catalog.product.lookup";
        final String uriTemplate = "/v1/products/{productId}";
        long start = System.nanoTime();

        try {
            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            long elapsed = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - start);

            log.info(
                    "event=outbound_http_complete operation={} "
                    + "uriTemplate={} method=GET status={} "
                    + "protocol={} elapsedMs={}",
                    operation, uriTemplate, response.statusCode(),
                    response.version(), elapsed);

            if (response.statusCode() / 100 != 2) {
                throw new IllegalStateException(
                        "Partner HTTP status " + response.statusCode());
            }
            return response.body();

        } catch (IOException e) {
            log.warn(
                    "event=outbound_http_failed operation={} "
                    + "uriTemplate={} category=IO_FAILURE "
                    + "exceptionClass={} elapsedMs={}",
                    operation, uriTemplate,
                    e.getClass().getSimpleName(),
                    TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - start));
            throw e;
        }
    }
}
~~~

This is a minimal logging example; in production, use a structured JSON encoder, observation/tracing integration, and a finer-grained error taxonomy. Plain `IOException` here does not distinguish DNS, TLS, connect, and receive failures. Because `ofString()` buffers the body in memory, enforce a **size bound** or use a streaming handler for large payloads. For `InterruptedException`, callers must preserve interruption/cancellation semantics; this example propagates the exception upward.

**Never take the URI template from user input.** If an adapter serves multiple endpoints, use a finite operation enum/catalog. In metrics, use `operation`/`uriTemplate` as low-cardinality tags; never add `request.getURI().toString()` or a trace ID.

## 21. Observing the Connection Pool When curl Is Fast but Java Is Slow

If the app uses Reactor Netty or Apache HttpClient 5, compare:

- Active/idle/total connections.
- Pending acquire count/time, acquire timeouts/rejections.
- Max connections per remote/route.
- HTTP/2 active/pending streams if exposed.
- Connection lifetime, stale connections, idle eviction.
- Thread pool/event-loop utilization.
- Number of retries/fallback calls per application operation.
- Backpressure or slow downstream consumer.

Example:

~~~text
App overall p95:       1,200 ms
Curl time_total p95:      180 ms   (same origin, GET, no auth)
App pool acquire p95:    750 ms
App HTTP attempt p95:    210 ms
App mapping p95:          15 ms
~~~

These numbers are illustrative. If pool acquire dominates, suspect pool sizing, body leaks, high concurrency, or overload protection—**do not** raise the read timeout or conclude TLS is slow. If curl and the app differ in proxy, auth, payload, or endpoint, the comparison is not apples-to-apples; keep hypotheses open.

### Connections and Streams Are Different

With HTTP/2, multiple streams share one connection, but `SETTINGS_MAX_CONCURRENT_STREAMS` and flow control create their own queues. A healthy connection with many pending streams can still stall the app. Looking only at low active connection counts easily misses stream bottlenecks.

## 22. Reading Network and JVM Metrics Across the Same Time Window

| Layer | Metrics | Caveats |
| --- | --- | --- |
| DNS | Query latency, NXDOMAIN/SERVFAIL, cache hit/miss | Not every request performs a lookup |
| TCP | SYN retransmits, retransmission rate, RTT, resets | Node-wide counters must be normalized by traffic |
| TLS | Handshake errors, time, cert validation | curl and JVM can use different truststores |
| HTTP gateway | 4xx/5xx, queue, backend connect time | Gateway 504 does not prove origin returned 504 |
| Java pool | Active/idle/pending, acquire time | Pool metrics depend on the connector |
| HTTP/2 | Streams, GOAWAY/RST_STREAM, flow control | May be absent from public client APIs |
| JVM | GC pauses, CPU, thread states, direct memory | GC pauses can mimic network jitter |
| Application | In-flight requests, retries, deadlines | One operation can include multiple attempts |
| Server | Request queue, DB pool, CPU, upstream latency | High TTFB may stem from server queueing |
| File/storage | Download bytes, disk write time, checksum | Completed body transfer does not guarantee publication |

A request slowed by 900 ms during a 700 ms JVM stop-the-world GC pause can trigger an application-level timeout while the network is completely healthy. Correlate JVM GC/JFR, thread dumps, and timestamps instead of blaming DNS just because the caller saw a timeout.

### Reference Linux Network Commands

~~~bash
# Inspect TCP socket states and retransmission summary at measurement time:
ss -s
ss -tin state established

# Inspect the route to a verified IP:
ip route get 203.0.113.50

# Monitor OS counters (may require the sysstat package):
sar -n TCP,ETCP 1 5
~~~

These commands show metrics for the current host/namespace; inside a Kubernetes Pod, network namespace and host metrics can differ. On Windows, use `Get-NetTCPConnection`, `Get-NetRoute`, Resource Monitor, or PerfMon depending on permissions. **Never capture full packets/payloads automatically:** packet captures can contain credentials, personal information, and internal data.

## 23. When Packet Capture Is Necessary: Minimal, Approved, No Payload Exposure

Packet capture (`tcpdump`) is an escalation step when curl, app logs, pool metrics, and server logs cannot explain the fault. Requirements:

1. Approval from operations/security teams and compliance with authorized data scope.
2. Specific host/interface, short time window, and strict BPF filters limiting IP/port.
3. Byte/size/retention caps; prefer network metadata over full payloads.
4. Encrypt capture files, apply ACLs, and never upload raw captures to tickets or chat.
5. When inspecting TLS, check only authorized handshake timings and SNI/ALPN/cert metadata; do not attempt to decrypt sensitive payloads without explicit authorization.
6. Stop the capture and delete/retain files per incident policy.
7. Never extrapolate full application behavior from one packet trace if retries, pooling, NAT, TLS termination, or connection coalescing are present.

**By default, pcap is unnecessary for typical HTTP timeout incidents.** Most faults are isolated via timings, server access logs, pool metrics, and controlled experiments.

## 24. Evidence-Based Diagnostic Decision Tree

~~~text
Valid HTTP status received?
  |
  +-- NO
  |    |
  |    +-- DNS failed to resolve? -----> Check resolver, A/AAAA, proxy DNS
  |    |
  |    +-- TCP connect failed fast? ---> Refused, route, firewall, target port
  |    |
  |    +-- Connect timeout? -----------> SYN path, proxy, LB, network policy
  |    |
  |    +-- TLS verification? ----------> CA, SAN, SNI, mTLS, TLS proxy
  |    |
  |    +-- Request already sent? ------> Gateway/server access log,
  |                                      outcome unknown for mutations
  |
  +-- YES
       |
       +-- Status 3xx? ----------------> Redirect chain, auth forwarding
       |
       +-- Status 4xx? ----------------> Contract/auth/rate limit,
       |                                 429 + Retry-After
       |
       +-- Status 5xx? ----------------> Gateway or origin? Server queue,
       |                                 dependency, timeout budget
       |
       +-- Status 2xx?
            |
            +-- Body complete? --------> Content-Length, chunk framing,
            |                            checksum, schema, stream close
            |
            +-- Body slow? ------------> Bytes, bandwidth, idle/total timeout,
            |                            HTTP/2 flow control, consumer
            |
            +-- Decode failure? -------> Content-Type, charset, JSON contract

After every branch:
  Compare same network path -> logs/traces -> pool/OS metrics
  -> choose reversible mitigation -> verify recovery
~~~

This tree is an **isolation workflow**, not a formula that replaces engineering analysis. A single request can suffer sequential faults: attempt 1 connect timeout, attempt 2 HTTP 503, attempt 3 body timeout. Record both **per-attempt** and **overall operation** outcomes so history is not lost by logging only the final error.

## 25. Scenario A: curl Is Fast, Java WebClient Takes 2 Seconds

**Symptom**: Users report slow API responses, while a curl command from the Pod measures `time_total` around 100–180 ms. The application dashboard shows p95 outbound operation latency at 2 seconds.

Sample evidence:

~~~text
curl, GET /v1/items/{id}:
  dns=0.005 tcp=0.020 tls=0.044 first=0.110 total=0.155
  http=200 exit=0

WebClient:
  operation p95=2000ms
  pool pending acquire p95=1370ms
  HTTP attempt response p95=170ms
  active connections=maxConnections
  pending queue > 0
~~~

### Analysis

- A curl transfer does not use WebClient's pool, so it does not reflect pool wait time.
- The app exhibits high pending acquire time; once a connection is obtained, the network HTTP attempt closely matches curl.
- The bottleneck is very likely **connection capacity, unreleased bodies, or increased concurrency**, not DNS/TLS/server latency.
- If HTTP/2 is enabled, inspect active/pending streams; low connection counts may be normal while stream slots are saturated.

### Reasonable Actions

1. Inspect active/idle/pending connections, timeouts, and in-flight request count.
2. Check body consumption/cancellation; look for unclosed streams or reactive handlers retaining `DataBuffer`.
3. Verify server concurrency capacity before increasing pool connections.
4. Configure a bounded pending queue and deadline; reduce concurrency or apply bulkheads if overloaded.
5. After mitigation, re-check both p95 pool acquire and overall operation latency, not just TTFB.

**Avoid**: increasing `responseTimeout` from 2s to 30s without fixing queueing or resource leaks.

## 26. Scenario B: TLS Handshake Fails After Certificate Rotation

**Symptom**: Java JDK HttpClient starts throwing `SSLHandshakeException`, while curl on an operator's machine still succeeds.

Sample measurements:

~~~text
curl:
  exit=0 http=200 tls=0.090 total=0.230

Java:
  SSLHandshakeException
  status=null
  tls_validation=FAILED
  first_byte_received=false
~~~

### Why Results Can Differ

- curl uses a system CA bundle that differs from the JVM truststore.
- The app is using a stale mTLS client certificate or an un-reloaded secret.
- A Pod or proxy serves a different chain/cert by region.
- Java's DNS cache routes to a different IP.
- Wrong TLS SNI/hostname, or the cert SAN excludes the host.
- Older pooled connections keep using existing TLS sessions; failures appear only on new connections.

### Runbook

1. Verify host/SNI, issuer, expiry, SAN, and server chain using appropriate TLS tools.
2. Compare the app container's truststore with the curl host; never copy private trust material into tickets.
3. Check deployment/secret reloads and rotation timestamps.
4. Test from the exact network namespace, IP family, and proxy path.
5. If replacing the client/`SSLContext`, route new requests through the new pool and drain the old pool per ownership rules.
6. Verify via canary and error rates before expanding rollout.

**Avoid**: adding `--insecure` or disabling hostname verification in production clients. That alters security posture rather than fixing certificate rotation.

## 27. Scenario C: HTTP 200 Returned, but Downloaded File Is Truncated

**Symptom**: A report download returns status 200 with an 80 ms TTFB, yet the file hash mismatches; occasional `IOException`s occur while reading the body.

Sample data:

~~~text
HTTP response headers:
  HTTP/1.1 200 OK
  Content-Length: 10485760

Client:
  headers_received=true
  status=200
  bytes_received=655360
  expected_bytes=10485760
  checksum_verified=false
  final_file_published=false
~~~

### Analysis

HTTP status 200 proves headers arrived—**not** that transfer, body completion, or semantic validation succeeded. The failure can stem from server streaming, gateway idle timeout, TCP reset, receiver cancellation, disk write failure, or checksum mismatch.

Checks:

- Compare curl `time_starttransfer` against `time_total` and `size_download`.
- Check whether the curl process exit code reports a partial transfer or receive failure.
- Check server logs for body send completion and `bytesWritten`.
- Check network for retransmits/resets or proxy idle closures.
- Verify that the Java `InputStream` read until EOF and closed properly, and that byte count/hash match the expected manifest.
- Evaluate whether Range + ETag resume/retry is supported by the server and integrity-checked.

**Correct mitigation:** write to a temporary file; verify actual length/digest; publish atomically only when valid. Without a reliable checksum, domain-level contracts are needed to verify data completeness. Never promote HTTP status 200 to business success prematurely.

## 28. Scenario D: Did the 504 Come From the Gateway or the Origin?

**Symptom**: The API returns HTTP 504 after 30 seconds, while the upstream application server sometimes shows no access log entry.

~~~text
Caller ----> Ingress/Gateway ----> Origin API
             ^          |
             |          +--- origin connection / request queue
             |
             +--- timeout response 504
~~~

Possibilities:

- The gateway never connected to the origin.
- The origin received the request but exceeded the gateway timeout.
- The origin finished after the gateway already closed the downstream connection.
- The gateway routed or resolved DNS to the wrong backend.
- A service mesh/proxy is retrying at another layer, multiplying total attempts.

Cross-checks needed:

1. Exact UTC timestamp, request correlation ID, and gateway error reason.
2. Gateway upstream connect/response timings and origin access logs (mindful of sampling).
3. Trace from gateway to origin confirming whether an origin span exists.
4. Origin pending queue, CPU, and DB pool metrics.
5. HTTP client total deadline, proxy timeout, server timeout, and retry policy.
6. Check status/headers indicating the error source if the gateway provides trusted fields; do not rely solely on `504`.

**Never conclude "the origin returned 504" solely because the caller saw 504.** A gateway can synthesize 504 itself when the backend fails to respond in time.

## 29. Scenario E: Only HTTP/2 Requests Fail Intermittently in Bursts

**Symptom**: After a load balancer configuration change, a subset of JDK HttpClient/Netty requests fail with HTTP/2 stream errors, while HTTP/1.1 test calls appear stable.

Evidence to gather:

- Negotiated H1/H2 protocol per request (or sampled ratio).
- HTTP/2 `SETTINGS`/`GOAWAY`/`RST_STREAM` errors at authorized observability levels.
- Active streams and stream concurrency limits.
- Concurrent request count, body size, and flow-control backpressure.
- TCP resets, retransmission rate, and idle connection lifetimes.
- Proxy termination and backend protocol.

Run controlled tests with `curl --http1.1` and `curl --http2` (if built with H2), remembering **a single request does not prove stream concurrency behavior**. Reproduce using a staging fixture or approved canary load limits rather than stressing all of production.

If only H2 fails, investigate ALPN/gateway H2 configuration, `SETTINGS` limits, stream reset lifecycle, and library version mismatches. Do not permanently disable H2 by default; a temporary H1 rollback is acceptable if proven to improve SLOs while root cause analysis continues.

## 30. Reusable Incident Runbook Template

~~~text
INCIDENT:
  Incident ID:
  UTC start/end:
  Environment / region / node / Pod:
  Dependency + operation + URI template:
  User impact / affected rate / SLO:

SCOPE:
  Client library + version:
  JDK + curl versions, curl TLS/HTTP2 features:
  Proxy / LB / mesh path:
  Negotiated protocol:
  Effective connect/read/response/overall timeouts:
  Retry max attempts, backoff and deadline:

EVIDENCE:
  Curl exit code and HTTP status:
  Curl DNS/TCP/TLS/TTFB/total/bytes:
  App attempt/error category and total operation time:
  Pool active/idle/pending and acquire latency:
  Server/proxy access log at same UTC time:
  DNS status / TCP counters / GC/CPU:
  Correlation/trace reference (no raw secret):
  Data integrity/response body completion:

HYPOTHESIS:
  Likely failure phase:
  Supporting evidence:
  Contradicting evidence:
  Unknowns / sampling limitations:

ACTION:
  Mitigation:
  Owner:
  Rollback criteria:
  Changes deployed:
  Verification window + observations:

FOLLOW-UP:
  Root cause:
  Detection gap:
  Test to prevent regression:
  Documentation/alert to update:
~~~

The objective is an incident report complete enough for someone else to **reproduce the reasoning**, rather than reading "Network was slow." Never include raw URLs, queries, or tokens in a runbook; if forensic evidence contains sensitive data, store it in a protected system and add an access-controlled reference.

### Criteria Proving Mitigation Effectiveness

- Error rate and timeout rate drop for the specific dependency/operation.
- p95/p99 operation, pool wait, TTFB, and body completion improve.
- Retransmits/resets or TLS errors decrease if they were part of the initial hypothesis.
- No increase in duplicate side effects, retries, or upstream load.
- Resource usage and queues return to safe levels.
- Observation window after canary is long enough to rule out coincidental traffic drops.

## 31. Logging Policy and Privacy During Extended Incidents

When a system is failing, teams are often tempted to "turn on all logs." That is dangerous:

- HTTP trace/verbose logs can print `Authorization`, `Cookie`, `Proxy-Authorization`, or bodies containing PII.
- Signed URLs containing query tokens are easily copied into tickets or chat.
- Connection/stream IDs are high-cardinality data; never use them as metric labels.
- Debug logging under heavy load can worsen CPU, disk, and network pressure.
- Access logs may capture full paths, user IDs, or personal IP addresses.
- HTTP client exception messages may embed URLs or private hostnames.

**Recommended policy:**

1. Start with low-cardinality structured logs and metrics.
2. Raise log levels only for an approved dependency/operation, with sampling and an expiration TTL.
3. Use an allowlist of fields rather than logging everything and redacting afterward.
4. If request/response capture is unavoidable, obtain legal/privacy/security approval and verify storage encryption.
5. Never log request bodies for auth/payment/PII APIs except under specially authorized investigation procedures.
6. Automatically disable debug logging after the incident and verify log volume drops.
7. Audit who accessed, stored, or deleted sensitive diagnostic data.

### Metric Tags Must Remain Bounded

Prefer: `dependency=catalog`, `operation=product.lookup`, `uri=/v1/products/{productId}`, `errorCategory=CONNECT_TIMEOUT`.

Avoid: `uri=/v1/products/791124`, `traceId=...`, `tenantId=...`, `exceptionMessage=...`, `url_effective=...`. Metric cardinality explosions do not speed up debugging and can degrade the observability platform itself mid-incident.

## 32. Common Mistakes in HTTP Client Investigations

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `curl -I` to conclude GET is slow | HEAD can behave differently from GET and skips the body | Use a safe GET and measure the body |
| Running `curl -v` and pasting everything into a ticket | Leaks headers, cookies, URLs/tokens | Prefer `--write-out`; redact at the source |
| Looking only at `time_total` | Hides which phase failed | Record DNS/connect/TLS/first/total |
| Summing all `time_*` values | Double-counts cumulative milestones | Subtract only compatible milestones |
| Seeing `time_appconnect=0` and concluding TLS broke | Plain HTTP or reused connections skip new TLS handshakes | Check protocol and reuse |
| Seeing `response_code=000` and calling it HTTP 000 | No HTTP status exists | Read exit code / error phase |
| Seeing curl exit 0 and assuming business success | HTTP 4xx/5xx can still exit 0 | Read HTTP status separately |
| Using `--insecure` as a mitigation | MITM vulnerability | Fix truststore/SAN/SNI/mTLS |
| Running curl from a laptop instead of the Pod and calling infra healthy | Different network path | Test from the same namespace/egress |
| Pinning an IP with `--resolve` and concluding DNS is broken | May bypass proxy/LB routing differences | Compare full network paths |
| Treating 504 as definitely an origin error | Gateway can synthesize 504 | Read gateway and origin logs |
| Logging only the final attempt's error | Loses retry history | Log per-attempt and overall outcomes |
| Increasing read timeout when pool pending is high | Does not fix queueing or leaks | Measure acquire wait and fix ownership |
| Ignoring body integrity after HTTP 200 | Persists truncated data | Consume fully and verify length/hash |
| Retrying POST after a reset | Duplicate side effects | Idempotency / reconciliation |
| Checking `ss` once | Single snapshot misses transient faults | Measure rates / time series |
| Using node-wide TCP retransmits to blame one Pod | Wrong attribution scope | Combine per-workload and network data |
| Printing raw proxy env vars | Can expose credentials | Log state/config group only |
| Adding trace IDs as metric tags | Cardinality explosion | Keep trace IDs in logs/traces |
| Enabling full-traffic packet capture | Security risk and disk exhaustion | Scope, ACLs, time limit, approval |
| Confusing curl retry budget with app deadline | Actual duration multiplies | Track retries and overall cap |
| Ignoring clock skew and sampling | Faulty correlation | Normalize to UTC, note sampling |
| Changing multiple configs at once | Unknown which change helped | One hypothesis per experiment |
| Disabling HTTP/2 over a single failing request | Misses root cause | Controlled H1/H2 test + rollback plan |

## 33. Phase-by-Phase Verification Matrix

| ID | Phase | Simulated Fault | Required Evidence |
| --- | --- | --- | --- |
| D01 | DNS | Resolver timeout | curl DNS timing, resolver metrics |
| D02 | DNS | NXDOMAIN | Exit code, A/AAAA, and cache |
| C01 | TCP | Refused port | Exit 7, listener/route |
| C02 | TCP | SYN drop | Connect timeout, SYN retransmits |
| C03 | TCP | Broken IPv6 path | `--ipv4` vs `--ipv6` comparison |
| P01 | Proxy | 407 CONNECT | Proxy logs/config without leaking auth |
| T01 | TLS | Invalid trust chain | Exit 60, JVM SSL exception |
| T02 | TLS | Missing SNI/SAN | Host, cert SAN, ALPN |
| T03 | TLS | Rotated client cert | Connection reuse and secret reload |
| H01 | Headers | Server accepts then stays silent | TTFB, server queue |
| H02 | HTTP | 429 Retry-After | Status, retry budget |
| H03 | HTTP | Gateway 504 | Gateway/upstream timings |
| H04 | HTTP | Redirect loop | `num_redirects`, egress/security |
| B01 | Body | Slow trickle | `time_total` vs TTFB |
| B02 | Body | Content-Length missing bytes | curl exit/framing, actual bytes |
| B03 | Body | Hash mismatch | Do not publish; integrity logs |
| B04 | Body | Mid-stream cancel | Body cleanup / pool release |
| R01 | Retry | 503 then 200 | Attempts and total deadline |
| R02 | Mutation | POST commit then reset | No blind replay |
| L01 | Pool | `maxConnections` saturated | Pending acquire vs curl timings |
| L02 | HTTP/2 | Small `MAX_CONCURRENT_STREAMS` | Active/pending streams and settings |
| O01 | JVM | GC pause overlapping timeout | JFR/GC/CPU and operation timing |

Use WireMock/MockWebServer, a local TLS server, a raw TCP fixture, or a fault proxy inside an **authorized test environment**; never inject unannounced load or faults into production. Do not try to simulate a connect timeout using a random "non-existent" IP address because routing, firewalls, and VPNs make the result unpredictable.

## 34. First-15-Minutes On-Call Incident Checklist

- [ ] Identify blast radius, dependency, operation, and UTC time window.
- [ ] Check for risk of duplicate mutations/payments or truncated response bodies.
- [ ] Record HTTP status separately from transport exception / exit code.
- [ ] Pick an **authorized** GET/health endpoint that causes no side effects.
- [ ] Run curl with bounded timeouts, no body output, and bounded `--write-out` fields.
- [ ] Record negotiated protocol, IP family, and proxy presence.
- [ ] Analyze DNS, connect, TLS, TTFB, and total as cumulative milestones.
- [ ] Compare from the same Pod/namespace/host or explicitly note path differences.
- [ ] Inspect app attempt logs, overall operation time, retries, and fallbacks.
- [ ] Inspect pool active/idle/pending counts, stream limits, and cancellation metrics.
- [ ] Inspect gateway/origin logs; never infer the error source solely from status 504.
- [ ] Check JVM GC/CPU and network retransmission rates for the exact time window.
- [ ] For incomplete bodies, do not publish artifacts; verify size/checksum.
- [ ] Keep tokens, cookies, signed URLs, PII, and full bodies out of tickets/logs.
- [ ] Choose a reversible mitigation with an owner and rollback criteria.
- [ ] After mitigation, verify metric recovery on live/canary traffic.
- [ ] Turn off debug/captures when done and retain forensic evidence per policy.

## 35. Hands-On Exercise

**Scenario:** An order aggregation service uses Spring WebClient to call an Inventory API. Over 20 minutes, p99 latency jumps from 300 ms to 4 seconds and 3% of requests time out. An operator runs curl from a laptop and gets `time_total=0.15s, HTTP 200`. Inside the application Pod:

~~~text
curl:
  http=200 dns=0.009 connect=0.040 tls=0.085
  first=0.170 total=0.190

WebClient:
  request overall p99=4,050ms
  pool pending acquire p99=1,700ms
  HTTP attempts avg=1.6
  503 response rate=2.1%
  active connections near pool max
  occasional RESPONSE_INCOMPLETE
~~~

**Tasks:**

1. Explain why curl from a laptop does not rule out network/proxy/Pod issues.
2. Identify at least three failure phases showing symptoms.
3. Explain the difference between app overall p99 and curl `time_total`.
4. Craft a safe curl command from the Pod without printing the response body or `Authorization`.
5. Formulate three prioritized hypotheses and the verifying evidence for each.
6. Propose a reversible change that will not overload the upstream.
7. Write a sample structured log entry with dependency/operation/status/errorCategory/attempt/elapsedMs.
8. Distinguish upstream 503s from pool timeouts and incomplete bodies.
9. Propose how to test before changing production configuration.
10. Define recovery verification criteria aligned with SLOs.

**Solution guide:** Laptop curl differs in proxy and network namespace, so it does not represent the Pod. Pod measurements show fast single-transfer network/TLS, while pool acquire is slow; retry attempts >1 amplify overall latency, 503 is a genuine error status, and `RESPONSE_INCOMPLETE` occurs after headers. Inspect concurrency, pool active/idle/pending metrics, body release, client timeout budget, upstream capacity, and gateway logs. Mitigations may include reducing in-flight concurrency, bounding retries, fixing body leaks, or adjusting pool sizing after measurement—never blindly increase `maxConnections` if the server is overloaded. Verify via p95/p99, queue depth, error rate, server load, and integrity rather than a single clean curl run.

## 36. Self-Check Questions

1. Why does an "HTTP timeout" fail to identify which phase failed?
2. Are curl `time_namelookup`, `time_connect`, and `time_starttransfer` cumulative milestones or separate intervals?
3. Why must you not sum all `time_*` variables to obtain `time_total`?
4. Is `response_code=000` a valid HTTP status?
5. Does curl exit 0 prove the HTTP response was 2xx?
6. How does `--connect-timeout` differ from `--max-time`?
7. Does `--max-time 10` always cap all retries within 10 seconds?
8. Why does `time_appconnect=0` not automatically indicate TLS failure?
9. What hypothesis does `--resolve` test, and why is it not a long-term DNS solution?
10. Why can a single curl request not prove HTTP/2 active stream health?
11. Which fields belong in an outbound HTTP structured log?
12. Why should full URLs, query strings, `Authorization`, and raw exception messages be omitted?
13. When curl is fast and Java is slow, what checks confirm pool wait?
14. Why does receiving HTTP 200 not prove a downloaded file is complete?
15. If a gateway returns 504, can you conclude the origin application returned 504?
16. Why can the JVM and curl produce different TLS results?
17. Does a rise in `SYN-SENT`/retransmits alone prove a specific API is failing?
18. Why must comparisons share the same UTC window and network namespace?
19. When a POST loses its response after commit, what risk does retrying carry?
20. Why do `curl -v`/`--trace-ascii` require authorization and redaction?
21. When should packet capture be used instead of curl and metrics?
22. What proves a mitigation actually worked?

**Suggested answers:** (1) It can happen in DNS, TCP, TLS, pool, headers, body, or overall operation. (2) Cumulative milestones. (3) It double-counts elapsed time. (4) No; no status was received. (5) No; HTTP 4xx/5xx usually exits 0 without fail flags. (6) Connection phase vs total single transfer. (7) No; retries can reset transfer timers, requiring an explicit retry budget. (8) Plain HTTP without TLS, reused connection, or failure before reaching TLS. (9) Tests pinning a specific IP bypassing DNS for the hostname; does not handle long-term service discovery. (10) One transfer does not create stream concurrency. (11) Dependency, operation, URI template, attempt, status or null, error category, elapsed/overall time, trace correlation. (12) Privacy, security, and cardinality. (13) Pool active/pending/acquire metrics from the connector itself. (14) The body may be truncated, have wrong length/hash, or fail parsing. (15) No; the gateway can generate 504 itself. (16) CA/truststore, SNI, proxy, mTLS, TLS backend. (17) No; time series and per-destination evidence are needed. (18) Avoids comparing different network paths and time windows. (19) Duplicate side effects. (20) They can expose headers, bodies, and credentials. (21) Only when existing evidence is insufficient, with approval and narrow scope. (22) Error rate, tail latency, queues, and integrity recovering under representative traffic/canary.

## References

- [curl — Everything curl: available --write-out variables](https://everything.curl.dev/usingcurl/verbose/all-variables.html): meaning of timing milestones, protocol, response code, and connection count.
- [curl — Command-line manual](https://curl.se/docs/manpage.html): `--connect-timeout`, `--max-time`, `--write-out`, `--resolve`, `--http2`, `--verbose`, and redaction warnings.
- [curl — FAQ](https://curl.se/docs/faq.html): HTTP 4xx/5xx do not produce curl errors by default; `--fail` and timeout semantics.
- [curl — Exit Codes](https://everything.curl.dev/cmdline/exitcode.html): mapping curl exit codes when troubleshooting transport errors.
- [curl — Timeouts](https://everything.curl.dev/usingcurl/timeouts.html): connection, transfer, and low-speed timeouts.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP status codes, request methods, idempotency, and message semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing, `Content-Length`, and chunked transfer coding.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): multiplexing, stream reset, `GOAWAY`, and flow control.
- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): client observation, URI templates, and low/high-cardinality key-values.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): Spring RestClient/WebClient integration.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html): connection pools, timeouts, HTTP/2, and transport metrics.
- [Oracle Java — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): JDK HTTP client, protocols, and response handling.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/): HTTP client/server telemetry, traces, and metrics.

**Key takeaway:** `curl` shows how a single HTTP transfer progresses through DNS, TCP, TLS, TTFB, and body milestones; **structured logs** show what the application did, including pool wait, retries, and decoding; **network/JVM/server metrics** confirm what actually occurred along the path. Isolate by *phase and evidence*, never by a single error string. All measurements must preserve TLS verification, protect credentials/PII, and be correlated across matching timestamps, network paths, protocols, and realistic load.
