# Calling an HTTP/3 Service, Verifying the Protocol, and Fallback Paths

JDK 26 adds HTTP/3 support to `java.net.http.HttpClient` through **JEP 517**. Applications can prefer HTTP/3, require HTTP/3 strictly for a confirmed endpoint, or let the client choose a connection path and fall back to HTTP/2 or HTTP/1.1 when QUIC is unavailable.

Key point to remember in this lab: configuring `HTTP_3` is only a preference. The actual protocol used for a response must be verified with `HttpResponse.version()`. A request returning HTTP 200 does not prove it went over HTTP/3; the client may have used HTTP/2 or HTTP/1.1 after falling back.

The APIs `HttpClient.Version.HTTP_3`, `HttpOption.H3_DISCOVERY`, and `HttpOption.Http3DiscoveryMode` were introduced in JDK 26 as stable Java SE APIs, not preview/incubator APIs. JDK 27 continues to support them. HTTP/3 is not selected by default: a new `HttpClient` still prefers HTTP/2 by default.

## 1. Background: How HTTP/3 Differs from HTTP/2 at the Transport Layer

HTTP/1.1 and HTTP/2 typically run over TCP. HTTP/3 runs over **QUIC**, a UDP-based transport, and uses TLS 1.3 during connection establishment. Because TCP and QUIC are different transports, a client cannot upgrade an existing TCP connection to QUIC the way HTTP/2 can be negotiated over a TCP/TLS connection.

This creates a discovery problem: before connecting, the client does not know whether the endpoint is serving HTTP/3. JDK 26 adds strategies to select the connection path:

```text
Java Application
     |
     v
HttpClient preferring HTTP/3
     |
     +--------------------------+
     |                          |
     v                          v
QUIC / UDP                  TLS / TCP
     |                          |
     v                          v
HTTP/3                     HTTP/2 or HTTP/1.1
     |                          |
     +------------+-------------+
                  |
                  v
        HttpResponse.version()
        actual protocol used
```

HTTP/3 can reduce transport-layer head-of-line blocking across streams and has different packet-loss recovery behavior than TCP. However, there is no rule that HTTP/3 is always faster than HTTP/2: results depend on the network, RTT, packet loss, server, CDN, firewall, and how the client discovers the endpoint.

## 2. Enabling HTTP/3 on HttpClient or per HttpRequest

There are two places to set the preferred version:

```java
HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_3)
        .build();
```

When set on `HttpClient`, every request that does not override the version inherits the HTTP/3 preference.

Or enable it on a single request only:

```java
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/status"))
        .version(HttpClient.Version.HTTP_3)
        .GET()
        .build();
```

Setting it on the request lets an application choose HTTP/3 for a set of endpoints known to support it, while remaining requests continue using the client's preference. When HTTP/3 is preferred on a request, the implementation may try QUIC before TCP. If the endpoint does not support QUIC, the wait time before falling back may differ from preferring HTTP/3 at the client level.

If neither is configured, `HttpClient` prefers HTTP/2 by default. Setting `H3_DISCOVERY` alone without selecting `HTTP_3` on the client or request makes the discovery option have no effect.

## 3. Three Discovery Modes and Fallback Behavior

`HttpOption.H3_DISCOVERY` is set on `HttpRequest.Builder.setOption(...)`. The JDK built-in `HttpClient` supports three values:

| Mode | How HTTP/3 is discovered | Fallback path | Use case |
| --- | --- | --- | --- |
| `ANY` | Implementation-defined algorithm; typically may try QUIC and TLS/TCP and use whichever connects first. May use known Alt-Svc | HTTP/2 or HTTP/1.1 if TCP wins or QUIC is unavailable | Suitable for a mixed set of endpoints; this is the default when HTTP/3 is enabled without specifying the option |
| `ALT_SVC` | Uses only HTTP Alternative Services advertised by the origin to locate the HTTP/3 endpoint | Initially uses HTTP/2 or HTTP/1.1; switches to HTTP/3 when an `h3` Alt-Svc is present | Suitable when you want the server to explicitly advertise the HTTP/3 endpoint before the client uses QUIC |
| `HTTP_3_URI_ONLY` | Attempts HTTP/3 only at the exact host and port of the URI; does not use Alt-Svc | No fallback | Used for endpoints you manage and have confirmed to serve HTTP/3 at the same authority |

### `ANY`: Prefer HTTP/3 while Allowing Fallback

If there is no existing connection or Alt-Svc information, the JDK built-in client can typically establish a QUIC path and a TLS/TCP path and use the one that succeeds first. When the request version is set directly to HTTP/3, the implementation may prefer trying QUIC before TCP. Exact ordering and timing details are implementation-specific.

`ANY` is suitable when calling multiple services where some support HTTP/3 and others only support HTTP/2 or HTTP/1.1. The application still receives a response if the TCP path can connect, provided other network and request conditions are valid.

### `ALT_SVC`: Letting the Server Advertise the HTTP/3 Path

HTTP Alternative Services is defined in RFC 7838. A server can advertise an HTTP/3 endpoint using an `h3` value in `Alt-Svc`, for example `h3=":443"; ma=3600`. A server can also send Alternative Service information through the corresponding HTTP/2 mechanism.

In `ALT_SVC` mode, the client continues using HTTP/1.1 or HTTP/2 until it receives an HTTP/3 advertisement. Subsequent requests to the same origin can use the learned `h3` endpoint. Therefore, you should reuse the same `HttpClient` so requests share the connection pool and discovery state; creating a new client for each request can lose the reuse benefit.

If the server does not advertise HTTP/3, this mode continues using HTTP/2 or HTTP/1.1. It does not directly probe UDP at the host/port in the URI.

### `HTTP_3_URI_ONLY`: Requiring the QUIC Path at the URI

This mode connects with HTTP/3 only at the exact host and port of the URI, without using Alternative Services. If the server only serves HTTP/3 on a different port advertised via Alt-Svc, `URI_ONLY` still does not look up that alternative port.

If QUIC is unavailable, the request fails instead of falling back. Use this mode in integration tests or when the endpoint is controlled by your operations team; do not use it for a heterogeneous list of services.

## 4. Practice: Building a Verifiable HTTP/3 Probe

The following program accepts an HTTPS URL, a discovery mode, and a call count. It uses a single `HttpClient` across all calls to reuse connections and Alt-Svc state, prints the actual protocol for each response, and distinguishes timeouts from HTTP/3 unsupported errors.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpOption;
import java.net.http.HttpOption.Http3DiscoveryMode;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.net.http.UnsupportedProtocolVersionException;
import java.time.Duration;
import java.util.Locale;

public final class Http3Probe {
    private Http3Probe() {}

    public static void main(String[] args) throws InterruptedException {
        if (args.length < 2 || args.length > 3) {
            System.err.println(
                    "Usage: java Http3Probe <https-url> <any|alt-svc|h3-only> [count]");
            System.exit(2);
        }

        URI uri = URI.create(args[0]);
        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException("HTTP/3 requires an https URI");
        }

        Http3DiscoveryMode mode = parseMode(args[1]);
        int count = args.length == 3 ? Integer.parseInt(args[2]) : 3;
        if (count < 1) {
            throw new IllegalArgumentException("count must be positive");
        }

        HttpClient client;
        try {
            client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_3)
                    .connectTimeout(Duration.ofSeconds(5))
                    .followRedirects(HttpClient.Redirect.NORMAL)
                    .build();
        } catch (java.io.UncheckedIOException e) {
            System.err.println("Cannot create HTTP/3 client: " + e.getCause());
            return;
        }

        try (client) {

            for (int attempt = 1; attempt <= count; attempt++) {
                HttpRequest request = HttpRequest.newBuilder(uri)
                        .timeout(Duration.ofSeconds(20))
                        .setOption(HttpOption.H3_DISCOVERY, mode)
                        .GET()
                        .build();

                try {
                    HttpResponse<String> response = client.send(
                            request,
                            HttpResponse.BodyHandlers.ofString());

                    System.out.printf(
                            "attempt=%d requested=%s discovery=%s actual=%s status=%d uri=%s%n",
                            attempt,
                            HttpClient.Version.HTTP_3,
                            mode,
                            response.version(),
                            response.statusCode(),
                            response.uri());

                    if (mode == Http3DiscoveryMode.HTTP_3_URI_ONLY
                            && response.version() != HttpClient.Version.HTTP_3) {
                        throw new IllegalStateException(
                                "Strict HTTP/3 probe received " + response.version());
                    }

                    response.headers().firstValue("alt-svc")
                            .ifPresent(value -> System.out.println("Alt-Svc: " + value));

                } catch (UnsupportedProtocolVersionException e) {
                    System.err.println("HTTP/3 is not supported by this client configuration: "
                            + e.getMessage());
                    break;
                } catch (HttpTimeoutException e) {
                    System.err.println("Request timed out: " + e.getMessage());
                    break;
                } catch (IOException e) {
                    System.err.println("HTTP exchange failed: " + e.getMessage());
                    break;
                }
            }
        }
    }

    private static Http3DiscoveryMode parseMode(String value) {
        return switch (value.toLowerCase(Locale.ROOT)) {
            case "any" -> Http3DiscoveryMode.ANY;
            case "alt-svc" -> Http3DiscoveryMode.ALT_SVC;
            case "h3-only" -> Http3DiscoveryMode.HTTP_3_URI_ONLY;
            default -> throw new IllegalArgumentException(
                    "Unknown discovery mode: " + value);
        };
    }
}
```

The `HttpClient` is closed with try-with-resources after the probe finishes. In a long-running server application, keep a shared client in an appropriate scope instead of creating a new client for every request; the connection pool and Alt-Svc information are tied to the client instance.

### Compiling and Running

Use JDK 26 or later:

```bash
javac --release 26 -encoding UTF-8 Http3Probe.java

java Http3Probe https://your-h3-service.example/status any 3
java Http3Probe https://your-h3-service.example/status alt-svc 3
java Http3Probe https://your-h3-service.example/status h3-only 3
```

Replace the example URL with an actual HTTPS endpoint. If you build with JDK 27 while the artifact still needs to run on JDK 26, keep `--release 26`. Code referencing `HttpClient.Version.HTTP_3` cannot compile on JDK 25 or earlier because this API does not exist in those releases.

No `--enable-preview` or `--add-modules` flag is needed; the HTTP/3 API has been a final API since JDK 26 in the `java.net.http` module.

## 5. Verifying the Actual Protocol

`HttpClient.version()` and `HttpRequest.version()` express the preferred version. They do not confirm which protocol was successfully negotiated. Read `HttpResponse.version()` after every response:

```java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString());

System.out.println("Requested: " + request.version());
System.out.println("Client preference: " + client.version());
System.out.println("Actual: " + response.version());
```

If a request does not set its own version, `request.version()` may be `Optional.empty()`; in that case the client preference is used as the effective request preference. `response.version()` is always the source to check to know whether a specific response used HTTP/1.1, HTTP/2, or HTTP/3.

Distinguish two independent outcomes:

- `response.statusCode()` indicates the application-layer HTTP result, such as 200, 404, or 503.
- `response.version()` indicates the protocol version that carried the response.

For example, `status=200 actual=HTTP_2` means the request succeeded, but fell back to or was served over HTTP/2. If the test objective is HTTP/3, that result fails the protocol criterion even though the status is 200.

If redirects are enabled, `response.uri()` is the URI that received the final response. When you need to inspect each hop, check `response.previousResponse()` to trace back to earlier responses; a redirect can change the origin or scheme and therefore change the actual protocol.

## 6. Test Matrix for the Three Discovery Paths

Prepare at least two team-controlled endpoints:

- Endpoint A: HTTPS, serving HTTP/2 or HTTP/1.1 and HTTP/3; optionally advertising `h3` via Alt-Svc.
- Endpoint B: HTTPS, serving only HTTP/2 or HTTP/1.1, with no QUIC listener.

Run each mode with a fresh `HttpClient` for the first attempt, then repeat requests on the same client.

| Endpoint | `ANY` | `ALT_SVC` | `HTTP_3_URI_ONLY` |
| --- | --- | --- | --- |
| A, H3 enabled directly at URI authority | May be HTTP/3 or HTTP/2 on the first request depending on which path wins; subsequent requests may use H3 | Uses HTTP/2/1.1 until Alt-Svc is received; may use H3 afterward | Must use H3 if the connection succeeds |
| A, H3 only at an alternative authority/port via Alt-Svc | May use the learned H3 endpoint or fall back | Uses the H3 endpoint after receiving the advertisement | Does not use the alternative endpoint; may fail |
| B, no QUIC | Falls back to HTTP/2 or HTTP/1.1 if TCP connects | HTTP/2 or HTTP/1.1 | Fails or times out, no fallback |
| B, UDP blocked by firewall | Typically falls back to TCP | Continues with TCP if no Alt-Svc is usable | Fails or times out |

Do not write a test asserting that the first request in `ANY` mode is always HTTP/3. The JDK may attempt multiple connection paths and use whichever succeeds first. A stable test should verify an H3-only endpoint with `HTTP_3_URI_ONLY`, and fallback tests should use a TCP-only endpoint and verify that the response is HTTP/2 or HTTP/1.1.

### Illustrative Sample Output

A server supporting both HTTP/2 and HTTP/3 and advertising Alt-Svc might produce a sequence like:

```text
ANY              -> HTTP_2, HTTP_3, HTTP_3
ALT_SVC          -> HTTP_2, HTTP_3, HTTP_3
HTTP_3_URI_ONLY  -> HTTP_3, HTTP_3, HTTP_3
```

This is not a fixed result. `ANY` might return HTTP/3 on the very first attempt or HTTP/2 first; `ALT_SVC` only switches to H3 after the client receives the Alternative Service information; the server, cache, and network determine when the switch occurs.

## 7. When HTTP/3 Cannot Be Used: Analyzing Fallback

HTTP/3 requires QUIC over UDP. A request may fail to use H3 because:

- The server has not enabled HTTP/3 or has no QUIC listener.
- A firewall, NAT, VPN, or corporate network blocks UDP to the H3 endpoint/port.
- The server advertises a bad Alt-Svc or the alternative endpoint is unreachable.
- The client is going through a proxy and the JDK built-in implementation does not support HTTP/3 over a proxy.
- A custom `SSLContext` or `SSLParameters` is incompatible with the implementation's QUIC transport.
- The URI does not use the `https` scheme.

With `ANY`, the JDK can continue over HTTP/2 or HTTP/1.1 if the TCP path is usable. With `ALT_SVC`, the client tries only the advertised H3 path; if no advertisement is available yet, it continues over HTTP/2 or HTTP/1.1. With `HTTP_3_URI_ONLY`, there is no fallback path.

An `HttpTimeoutException`, `ConnectException`, or `UnsupportedProtocolVersionException` does not necessarily share the same root cause. Check the mode, URL scheme, proxy, SSL context, UDP reachability, and logs before concluding that the server does not support H3.

## 8. Special Note on Proxies

In the current JDK built-in `HttpClient`, HTTP/3 through a proxy is not supported:

- If a proxy is selected for the URI and the mode is `ANY` or `ALT_SVC`, the client downgrades to HTTP/2 or HTTP/1.1 and ignores `H3_DISCOVERY`.
- If a proxy is selected and the mode is `HTTP_3_URI_ONLY`, the request fails.

This can cause an application to return HTTP 200 without ever using HTTP/3. Check the proxy selector and system properties such as `https.proxyHost` in CI/container environments. Do not infer that QUIC was used merely because `.version(HTTP_3)` was configured.

If H3 is strictly required, verify that the actual path does not select a proxy and test `HTTP_3_URI_ONLY` against a team-managed endpoint. Do not arbitrarily disable proxies or bypass organizational network controls; configure network routing according to operational policy.

## 9. SSLContext and UnsupportedProtocolVersionException

The JDK built-in client uses a QUIC implementation with specific requirements on TLS. If the client configures an `SSLContext` or `SSLParameters` that the implementation cannot use for HTTP/3, it may throw `UnsupportedProtocolVersionException` when building the client with an HTTP/3 preference or when sending an `HTTP_3_URI_ONLY` request.

When starting integration, use the default `SSLContext` and default `SSLParameters`. Add mutual TLS, custom providers, or TLS customization only after verifying that configuration's compatibility with HTTP/3 on the exact JDK update. Do not manually override internal TLS application protocols/ALPN that `HttpClient` needs to manage.

`UnsupportedProtocolVersionException` differs from the server lacking a QUIC listener: this exception indicates that the client instance does not support the protocol in its current configuration. In a fallback mode, the client may still use HTTP/2 or HTTP/1.1 depending on conditions and the implementation.

`HttpClient.Builder.build()` declares no checked exceptions; if the protocol configuration is not supported by the implementation, it may throw `UncheckedIOException`. The probe example handles this when creating the client. When sending a request, `UnsupportedProtocolVersionException` can be caught as a distinct `IOException` to separate it from timeouts or network failures.

`HttpOption` is a request option hint. The JDK built-in `HttpClient` understands `H3_DISCOVERY`; another implementation may ignore the hint or reject the request if it does not understand the option. If an application swaps implementations, consult that implementation's documentation and integration tests.

## 10. Enabling HTTP/3 and QUIC Logs for Investigation

The `java.net.http` module provides the `jdk.httpclient.HttpClient.log` system property to enable logging for event categories. For example:

```bash
java \
  -Djdk.httpclient.HttpClient.log=errors,requests,http3,quic \
  Http3Probe https://your-h3-service.example/status any 3
```

You can enable specific QUIC subcategories when you need to inspect control frames and retransmissions:

```bash
java \
  -Djdk.httpclient.HttpClient.log=errors,requests,http3,quic:control:retransmit \
  Http3Probe https://your-h3-service.example/status h3-only 1
```

The logger is named `jdk.httpclient.HttpClient` and logs at INFO level via the Platform Logging API. Configure an appropriate logging backend to observe the logs. Do not enable `content` or sensitive header logging in production without a data protection policy; network logs can contain URLs, headers, and internal metadata.

QPACK and QUIC properties such as `jdk.httpclient.qpack.decoderMaxTableCapacity`, `jdk.httpclient.qpack.encoderTableCapacityLimit`, `jdk.httpclient.quic.receiveBufferSize`, and `jdk.httpclient.quic.sendBufferSize` are implementation tuning settings. Change them only with measured data and specific operational requirements; do not treat these properties as portable Java APIs.

## 11. Evaluating Performance Before Switching the Default

HTTP/3 is not inherently faster for every request. Before changing a service's strategy, benchmark the same endpoint and the same workload over HTTP/2 and HTTP/3.

Keep conditions consistent:

1. Same JDK update, CPU, container limits, DNS, and TLS certificate.
2. Same endpoint, payload, request headers, and concurrency level.
3. Separate cold connections from warmed/reused connections.
4. Measure both the first request and subsequent requests, especially when using `ALT_SVC`.
5. Run on networks representative of production: LAN, mobile, VPN, WAN, or networks with packet loss.
6. Record `response.version()` for every sample; do not lump HTTP/2 fallback samples into the H3 bucket.

Metrics to collect:

| Metric | Objective |
| --- | --- |
| Connect/handshake time | Measure QUIC setup cost compared to TCP/TLS |
| Time to first byte (TTFB) | Determine time until the first byte arrives |
| p50/p95/p99 latency | Detect impact on tail latency |
| Throughput and transfer time | Compare single-request and concurrent multi-stream loads |
| Retransmission/packet loss | Understand QUIC behavior on unstable networks |
| Actual HTTP/3 ratio | Determine how many requests actually used H3 instead of falling back |
| Timeout/error rate | Detect incompatible endpoints or networks |

Do not decide solely from loopback benchmarks or a single CDN. QUIC's advantages may show up more clearly on networks with packet loss or many concurrent streams, whereas on a clean LAN setup overhead or implementation differences may yield different results. Measure real workloads before shifting all traffic.

## 12. Selection Strategy for Applications

| Context | Starting configuration | Rationale |
| --- | --- | --- |
| Multiple origins, unknown which support H3 | Client preference `HTTP_3` + `ANY` | Tries H3 while keeping a TCP fallback path |
| Origin normally uses H2, rolling out H3 gradually | Client preference `HTTP_3` + `ALT_SVC` | Uses H3 after the server actively advertises it |
| H3 endpoint controlled by operations team | Request preference `HTTP_3` + `HTTP_3_URI_ONLY` in tests | Detects immediately when QUIC/H3 is unavailable |
| Network with mandatory proxy | Keep HTTP/2 or HTTP/1.1 for the JDK built-in client | The proxy path does not currently support H3 in this implementation |
| No production data yet | Keep HTTP/2 default, pilot H3 per endpoint group | Avoids mass protocol changes without measurements |

Example opt-in HTTP/3 configuration with fallback:

```java
HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_3)
        .connectTimeout(Duration.ofSeconds(5))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(15))
        .setOption(HttpOption.H3_DISCOVERY, Http3DiscoveryMode.ANY)
        .GET()
        .build();
```

Example strict H3 verification for a confirmed endpoint:

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(15))
        .version(HttpClient.Version.HTTP_3)
        .setOption(HttpOption.H3_DISCOVERY,
                Http3DiscoveryMode.HTTP_3_URI_ONLY)
        .GET()
        .build();
```

If the application must guarantee that a request is never sent over HTTP/2 or HTTP/1.1, verify `response.version() == HTTP_3` before treating the operation as successful. If transport-layer fail-fast behavior is needed, `HTTP_3_URI_ONLY` disables fallback; exceptions and timeouts must still be handled.

## 13. Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Compile error: `HTTP_3` not found | Compiling with JDK 25 or earlier | Use JDK 26+; if targeting Java 26, set `--release 26` |
| Response 200 but `version()` is HTTP/2 | Fallback, Alt-Svc not yet received, TCP won the race, or a proxy was selected | Check discovery mode, Alt-Svc, proxy, and actual response version |
| `H3_DISCOVERY` does not change protocol | HTTP/3 was not selected on the client or request | Set `version(HTTP_3)` in at least one of the two places |
| `ALT_SVC` always uses HTTP/2 | Server has not advertised `h3` or client has not received Alt-Svc | Check response/ALTSVC advertisement and reuse the same client |
| `HTTP_3_URI_ONLY` fails | No QUIC listener at that exact host/port, UDP blocked, or proxy present | Check endpoint and UDP path; do not expect fallback in this mode |
| `UnsupportedProtocolVersionException` | Client/`SSLContext`/`SSLParameters` does not support H3, or proxy combined with URI_ONLY | Try default SSL context, remove custom TLS config, check proxy |
| Timeout when using HTTP/3 | UDP blocked, QUIC handshake incomplete, or timeout too short | Check firewall/NAT/UDP and measure setup time; try ANY if fallback is allowed |
| First call HTTP/2, later calls HTTP/3 | ANY race or Alt-Svc learned after the first response | This may be expected behavior; verify each response |
| Using HTTP/3 on an `http://` URI | HTTP/3 requires HTTPS | Use an HTTPS URI with a valid certificate |

## 14. Checklist Before Enabling HTTP/3 for a Service

- [ ] Runtime is JDK 26+ and uses an `HttpClient` implementation that supports HTTP/3.
- [ ] URL is `https://` with a valid certificate and hostname.
- [ ] Server or CDN has HTTP/3/QUIC enabled.
- [ ] Firewall/NAT permits UDP to the H3 host/port; if using Alt-Svc, also check the advertised endpoint/port.
- [ ] Proxy selector behavior is verified on developer machines, CI, containers, and production.
- [ ] Explicitly choose `ANY`, `ALT_SVC`, or `HTTP_3_URI_ONLY` according to fallback requirements.
- [ ] Reuse `HttpClient` when you want to retain the connection pool and Alt-Svc state.
- [ ] Record `HttpResponse.version()` for every response in tests.
- [ ] Verify status codes separately from the actual protocol.
- [ ] Have tests covering H3-capable, TCP-only, UDP-blocked, and proxy paths.
- [ ] Have timeouts, logging, and metrics for fallback/error cases.
- [ ] Benchmark latency/throughput on representative networks before changing defaults.

## Key Takeaways

- JEP 517 brings HTTP/3 to `java.net.http.HttpClient` starting in JDK 26; it is a final API requiring no preview flags.
- HTTP/3 runs over QUIC/UDP; HTTP/2 and HTTP/1.1 typically run over TCP.
- `HttpClient` still prefers HTTP/2 by default; to use H3, select `HttpClient.Version.HTTP_3` on the client or request.
- `HttpOption.H3_DISCOVERY` takes effect only when HTTP/3 has already been selected.
- `ANY` lets the client choose a connection path and fall back; `ALT_SVC` waits for the server to advertise H3; `HTTP_3_URI_ONLY` uses QUIC only at the URI host/port with no fallback.
- Only `HttpResponse.version()` confirms the actual protocol; status 200 does not prove the response went over H3.
- HTTP/3 requires HTTPS. The JDK built-in client does not currently support HTTP/3 through a proxy; a proxy can cause ANY/ALT_SVC to silently downgrade and URI_ONLY to fail.
- Custom `SSLContext`/`SSLParameters` may be incompatible with QUIC and result in `UnsupportedProtocolVersionException`.
- Use the same `HttpClient` to reuse connections and Alt-Svc information; measure the first request separately from subsequent requests.
- Test UDP, proxy, fallback, actual protocol, and tail latency before broad rollout.

## References

- [JEP 517 — HTTP/3 for the HTTP Client API](https://openjdk.org/jeps/517) — goals and design choices for HTTP/3 in JDK 26.
- [HttpClient, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html) — version preference, HTTP/3 opt-in, HTTPS/proxy constraints, and UnsupportedProtocolVersionException.
- [HttpClient.Version, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.Version.html) — `HTTP_3` added in JDK 26.
- [HttpOption, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpOption.html) — `H3_DISCOVERY` and conditions for taking effect.
- [HttpOption.Http3DiscoveryMode, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpOption.Http3DiscoveryMode.html) — semantics of `ANY`, `ALT_SVC`, and `HTTP_3_URI_ONLY`.
- [HttpRequest.Builder, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html) — request version, `setOption`, and timeout.
- [HttpResponse, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.html) — `version()` and response URI.
- [java.net.http Module Summary, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/module-summary.html) — HTTP/3, QUIC, and QPACK logging and implementation properties.
- [HttpOption.Http3DiscoveryMode, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpOption.Http3DiscoveryMode.html) — confirms the discovery modes continue to exist in JDK 27.
- [HTTP Client Updates in Java 26 — Inside.java](https://inside.java/2026/03/04/jdk-26-http-client/) — examples of HTTP/1.1/2 to HTTP/3 migration strategies.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114) — HTTP/3 specification.
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000) — QUIC transport.
- [RFC 7838 — HTTP Alternative Services](https://www.rfc-editor.org/rfc/rfc7838) — Alt-Svc discovery mechanism.
