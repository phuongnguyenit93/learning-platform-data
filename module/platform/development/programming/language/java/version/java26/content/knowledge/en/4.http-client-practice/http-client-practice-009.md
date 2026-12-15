# Testing HTTP/3 Against a Server That Actually Supports It

## 1. Objectives and Required Versions

This hands-on lab verifies that a Java application actually communicates over HTTP/3 with a real server. The critical verification point is the protocol version returned by `HttpResponse`, not whether the application set HTTP/3 as its preferred version or whether the server sent an `Alt-Svc` header.

HTTP/3 for the HTTP Client API was introduced in JDK 26 via JEP 517. It is an official Java SE API, not preview or incubator. The APIs `HttpClient.Version.HTTP_3`, `HttpOption.H3_DISCOVERY`, and `HttpOption.Http3DiscoveryMode` continue to be available in JDK 27.

As of November 27, 2026, JDK 27 is the newer feature release. Perform this lab on JDK 27 or a JDK 26 release still supported by your vendor. JDK 25 LTS does not include built-in HTTP/3 in `java.net.http.HttpClient`; code using `HTTP_3` requires JDK 26 or later.

Objectives after completing this lab:

- Send an HTTPS request to a public server confirmed to support HTTP/3.
- Enforce HTTP/3-only so results are not masked by fallback.
- Read `HttpResponse.version()` and verify the value is `HTTP_3`.
- Compare with automatic selection and discovery via `Alt-Svc`.
- Distinguish server errors, UDP network issues, proxies, TLS, and JDK version issues.

## 2. Choosing a Real Test Server

Use the public endpoint:

~~~text
https://www.google.com/
~~~

This is an endpoint directly tested by members of the Java team at Oracle in the article about HTTP/3 in JDK 26. That article used `HTTP_3_URI_ONLY` and observed a status 200 response with version `HTTP_3`. It also observed Google's `Alt-Svc` header and retried using the same `HttpClient`.

This is reproducible technical evidence, not a fixed testing SLA. Google uses content delivery infrastructure, and behavior may vary by time, network region, DNS, access policies, or intermediaries. Re-verify from the exact environment where your application will run.

You may choose another server if it meets two conditions:

1. The server advertises or confirms HTTP/3 support.
2. HTTP/3 works directly at the URI's exact host and port, typically UDP 443.

A response containing `Alt-Svc: h3=...` indicates the server advertises HTTP/3 service. That header does not prove the current request went over HTTP/3. The definitive proof remains the response version or a strict HTTP/3 probe result.

## 3. Checking the Environment Before Running

### 3.1. Verifying the JDK

Open a terminal in the application's execution environment:

~~~bash
java --version
javac --version
~~~

Confirm that both the Java runtime and compiler are JDK 26 or later. On machines with multiple JDKs, the IDE, terminal, Maven/Gradle, and containers may use different runtimes. This lab uses `javac` and `java` commands directly.

No preview flags or incubator modules are needed for HTTP/3. If the compiler reports it cannot find `HTTP_3` or `HttpOption`, check the active JDK and the `--release` option; do not swap in an older library just to bypass configuration issues.

### 3.2. Checking the Network Path

HTTP/3 runs over QUIC on top of UDP. Before running, verify:

- The network permits UDP traffic to the server's port, usually UDP 443.
- Firewalls, VPNs, NATs, security gateways, and load balancers do not block or disrupt QUIC.
- The machine can resolve the endpoint's DNS and validate its TLS certificate.
- The JDK's built-in `HttpClient` does not send HTTP/3 through a proxy. If a proxy is selected for the request, strict `HTTP_3_URI_ONLY` mode will fail; other modes may fall back to HTTP/2 or HTTP/1.1.

If a corporate network mandates a proxy, work with your network administration team to get an authorized environment for HTTP/3 testing. Do not disable certificate validation or bypass proxy policies just to make the lab pass.

## 4. Writing a Program That Accepts Only HTTP/3

The program below uses `HTTP_3_URI_ONLY`. This mode instructs the client to attempt QUIC directly against the host and port in the URI, without using Alt-Svc and without falling back to HTTP/2 or HTTP/1.1.

Create a file named `Http3StrictProbe.java`:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpOption;
import java.net.http.HttpOption.Http3DiscoveryMode;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class Http3StrictProbe {
    public static void main(String[] args) throws Exception {
        URI uri = args.length == 0
                ? URI.create("https://www.google.com/")
                : URI.create(args[0]);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .version(HttpClient.Version.HTTP_3)
                .setOption(
                        HttpOption.H3_DISCOVERY,
                        Http3DiscoveryMode.HTTP_3_URI_ONLY
                )
                .timeout(Duration.ofSeconds(20))
                .GET()
                .build();

        try (HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(8))
                .build()) {

            HttpResponse<Void> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.discarding()
            );

            System.out.println("URI: " + response.uri());
            System.out.println("Status: " + response.statusCode());
            System.out.println("HTTP version: " + response.version());

            response.headers().firstValue("alt-svc")
                    .ifPresent(value -> System.out.println("Alt-Svc: " + value));

            if (response.version() != HttpClient.Version.HTTP_3) {
                throw new IllegalStateException(
                        "Could not confirm HTTP/3: " + response.version()
                );
            }

            System.out.println("PASS: response was received over HTTP/3.");
        }
    }
}
~~~

Key decisions in this example:

- Set `HTTP_3` at the request level to request that version for this specific request.
- Set `HTTP_3_URI_ONLY` so the probe fails if a direct HTTP/3 connection cannot be established.
- Use `BodyHandlers.discarding()` because the lab only needs status, headers, and protocol version; there is no need to download the entire page body.
- Set timeouts on both connect and request so network errors do not cause the probe to hang indefinitely.
- Print `response.version()` and explicitly assert `HTTP_3`.

The program does not automatically retry with HTTP/2 after an error. That keeps the outcome meaningful: if the program prints PASS, the response was received over HTTP/3.

## 5. Compiling and Running

If using JDK 27:

~~~bash
javac --release 27 -d out Http3StrictProbe.java
java -cp out Http3StrictProbe
~~~

If using a vendor-supported JDK 26 release, replace `27` with `26`:

~~~bash
javac --release 26 -d out Http3StrictProbe.java
java -cp out Http3StrictProbe
~~~

You can pass another endpoint confirmed to support HTTP/3:

~~~bash
java -cp out Http3StrictProbe https://www.google.com/
~~~

No `--enable-preview`, `--add-modules`, or incubator modules are required. This is an official part of the HTTP Client API as of JDK 26.

Successful output looks like:

~~~text
URI: https://www.google.com/
Status: 200
HTTP version: HTTP_3
Alt-Svc: h3=":443"; ma=...
PASS: response was received over HTTP/3.
~~~

The `Alt-Svc` header may be absent or have a different value. The status code may also vary according to server policy. The protocol confirmation condition is:

~~~text
HTTP version: HTTP_3
~~~

If the server returns status 403 or 429 while `response.version()` is still `HTTP_3`, the HTTP/3 transport layer succeeded; that status reflects an application or server policy decision. Do not confuse resource access errors with protocol setup failures.

## 6. Comparing HTTP/2 and HTTP/3

After running the strict HTTP/3 check, you can run an HTTP/2 request as a control baseline. Replace the request construction with:

~~~java
HttpRequest request = HttpRequest.newBuilder(uri)
        .version(HttpClient.Version.HTTP_2)
        .timeout(Duration.ofSeconds(20))
        .GET()
        .build();
~~~

Send the request the same way:

~~~java
HttpResponse<Void> response = client.send(
        request,
        HttpResponse.BodyHandlers.discarding()
);

System.out.println("Status: " + response.statusCode());
System.out.println("HTTP version: " + response.version());
~~~

The expected result is `HTTP_2` when the server and network support HTTP/2. This probe confirms that the HTTPS/TCP path works; it does not replace the HTTP/3 probe over QUIC/UDP.

| Probe | Configuration | Observed Result |
|---|---|---|
| HTTP/2 baseline | `HTTP_2` | `HTTP_2` if the server negotiates HTTP/2 successfully |
| Strict HTTP/3 | `HTTP_3` + `HTTP_3_URI_ONLY` | `HTTP_3`; if unable to connect, the request fails |
| Preferred HTTP/3 | `HTTP_3` + `ANY` | May be `HTTP_3`, `HTTP_2`, or `HTTP_1_1` |
| Alt-Svc discovery | `HTTP_3` + `ALT_SVC` | May start with HTTP/2 or 1.1; subsequent requests may use HTTP/3 if an Alt-Svc h3 record is received |

Important point: if `ANY` returns `HTTP_2`, that does not prove the server lacks HTTP/3 support. The client's algorithm may establish TCP first, or the client may not yet have alternative service information. To prove an endpoint supports HTTP/3 directly, use the strict probe in Section 4.

## 7. Observing Alt-Svc Learning with the Same HttpClient

A server may advertise an HTTP/3 endpoint via the `Alt-Svc` response header. When reusing the same `HttpClient`, the client can record that information and use it for subsequent requests.

The example below uses `ALT_SVC` mode and sends two consecutive requests to the same origin:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpOption;
import java.net.http.HttpOption.Http3DiscoveryMode;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class Http3AltSvcExperiment {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("https://www.google.com/");

        try (HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_3)
                .connectTimeout(Duration.ofSeconds(8))
                .build()) {

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .version(HttpClient.Version.HTTP_3)
                    .setOption(
                            HttpOption.H3_DISCOVERY,
                            Http3DiscoveryMode.ALT_SVC
                    )
                    .timeout(Duration.ofSeconds(20))
                    .GET()
                    .build();

            for (int i = 1; i <= 2; i++) {
                HttpResponse<Void> response = client.send(
                        request,
                        HttpResponse.BodyHandlers.discarding()
                );

                String altSvc = response.headers()
                        .firstValue("alt-svc")
                        .orElse("(no Alt-Svc)");

                System.out.printf(
                        "Request %d: status=%d, version=%s, alt-svc=%s%n",
                        i,
                        response.statusCode(),
                        response.version(),
                        altSvc
                );
            }
        }
    }
}
~~~

With a server advertising `Alt-Svc: h3=...`, you may observe:

- The first request uses HTTP/2 or HTTP/1.1 because the client has not yet received an h3 record.
- The first response may contain an `Alt-Svc` header.
- The second request on the same client may establish QUIC and receive the response over HTTP/3.

This is an experiment demonstrating the discovery mechanism, not a hard assertion for every server. A server might omit `Alt-Svc`, vary the advertisement max-age, or the network might block UDP. Consequently, the second request could still use HTTP/2 or HTTP/1.1.

Do not create a new `HttpClient` for each request in this experiment. Creating a new client loses both connection pooling and the discovery state maintained across the client's lifecycle.

## 8. Independent Verification with curl

You can use curl to test the same endpoint with another HTTP client. This helps distinguish JDK issues from network or server issues.

On Windows PowerShell, use `curl.exe` to invoke the real curl binary:

~~~powershell
curl.exe --version
curl.exe --http3-only --verbose https://www.google.com/
~~~

On Linux or macOS:

~~~bash
curl --version
curl --http3-only --verbose https://www.google.com/
~~~

`--http3-only` instructs curl to use only HTTP/3; if QUIC cannot be established, the command fails instead of falling back to HTTP/2 or HTTP/1.1. When successful, verbose output displays the HTTP/3 version.

You can discard the response body and print only the protocol version:

~~~powershell
curl.exe --http3-only -sS -o NUL -w "HTTP version: %{http_version}\n" https://www.google.com/
~~~

~~~bash
curl --http3-only -sS -o /dev/null -w 'HTTP version: %{http_version}\n' https://www.google.com/
~~~

Notes:

- Your curl build must be compiled with HTTP/3 support; not every curl distribution includes it.
- `--http3-only` was added in curl 7.88.0. If the command rejects the flag or reports the protocol is unsupported, inspect the curl build before drawing conclusions about the server.
- `--http3` may fall back to HTTP/2 or HTTP/1.1. When the goal is to prove HTTP/3, use `--http3-only`.
- According to current curl documentation, curl also does not use HTTP/3 over a proxy.

Do not use `--insecure` or flags that skip TLS verification to force a test to pass. Keep certificate verification intact just as in a real application.

## 9. Diagnosing Test Failures

| Symptom | Possible Cause | Next Diagnostic Step |
|---|---|---|
| Compiler cannot find `HTTP_3` or `HttpOption` | JDK older than 26 or compiled with a lower `--release` | Check `java --version`, `javac --version`, and `--release` |
| `HTTP_3_URI_ONLY` times out | UDP is blocked, server is not listening for QUIC on that host:port, or DNS/routing issues | Try `curl --http3-only`, check firewall/NAT, and verify the endpoint |
| `UnsupportedProtocolVersionException` | Implementation does not support HTTP/3 or `SSLContext`/`SSLParameters` configuration is incompatible with QUIC | Use the default built-in JDK HttpClient and inspect custom TLS settings |
| `SSLHandshakeException` | Invalid certificate, hostname, trust store, or TLS configuration | Inspect certificate chain and trust store; do not disable TLS verification |
| `ANY` returns `HTTP_2` | TCP won the race before QUIC or no Alt-Svc is present yet | Run `HTTP_3_URI_ONLY` to test directly |
| `ALT_SVC` always returns HTTP/2 | Server does not advertise h3, Alt-Svc expired, or client cannot connect over UDP | Inspect response headers and try strict URI-only |
| Java strict mode fails while curl strict succeeds | Differences in JDK, SSLContext, proxy, or runtime config | Use the same URI and network; check proxy, TLS provider, and JDK build |
| Both Java and curl fail while HTTP/2 succeeds | TCP path works, but QUIC/UDP or the HTTP/3 listener is not working | Check UDP 443, server HTTP/3 config, and network policy |
| HTTP version is HTTP_3 but status is 403/429 | HTTP/3 succeeded; server rejected the request by policy | Handle status, auth, or rate limiting separately from transport |

### Distinguishing Key Failure Causes

**HTTP/3 not used due to proxy:** the JDK's built-in HttpClient does not support HTTP/3 through a proxy. When a proxy is selected, `HTTP_3_URI_ONLY` fails; other modes may fall back to HTTP/2 or HTTP/1.1. Check whether a proxy is selected via client configuration or the default `ProxySelector`.

**HTTP/3 not used due to UDP:** HTTP/2 can run normally over TCP while UDP is blocked by a firewall. Therefore, a successful HTTPS request does not prove QUIC is working.

**HTTP/3 not used due to TLS configuration:** avoid using a custom `SSLContext` or `SSLParameters` in the initial probe. Start with the default SSL context to separate application configuration issues from network issues. Once the strict probe succeeds, add your trust store or custom TLS configuration and re-test.

**Server sends Alt-Svc yet the current request is HTTP/2:** the `Alt-Svc` header is only an advertisement of an alternative endpoint. It does not prove the response just received arrived via that endpoint. Verify with `response.version()` or an `HTTP_3_URI_ONLY` probe.

## 10. Result Verification Checklist

A test run is considered to confirm HTTP/3 when:

1. The application runs on JDK 26 or later and uses the JDK's built-in `HttpClient`.
2. The URI uses `https`.
3. The request sets `HTTP_3` as the preferred version.
4. The request uses `HTTP_3_URI_ONLY` to rule out fallback.
5. The network allows QUIC connections over UDP to the target endpoint.
6. The request receives a response.
7. `HttpResponse.version()` returns `HTTP_3`.
8. No options bypassing TLS certificate verification are used.
9. The result is recorded on the exact runtime and network of the target environment.

When testing discovery behavior rather than just endpoint capability, add an `ALT_SVC` run using the same `HttpClient` and log both the `Alt-Svc` header and the version of each response.

## 11. Conclusion

To test HTTP/3 against a real server, choose a public endpoint confirmed to support it such as `https://www.google.com/`, then send a request using the JDK's built-in HttpClient with `HTTP_3_URI_ONLY`. Declare success only when `HttpResponse.version()` equals `HTTP_3`.

The `ANY` mode is useful for observing protocol selection under normal conditions; it may return HTTP/2 even when the server supports HTTP/3. `ALT_SVC` is useful for testing how a server advertises an endpoint and how the client uses that information on subsequent requests. Use `curl --http3-only` as an independent cross-check if your curl build supports it.

HTTP/3 depends on QUIC/UDP, proxies, TLS, and the specific endpoint. When a strict probe fails, classify the error along those factors rather than assuming the server does not support HTTP/3.

## Official References

- [JEP 517 — HTTP/3 for the HTTP Client API](https://openjdk.org/jeps/517)
- [HTTP/3 Support in JDK 26 — Inside Java](https://inside.java/2025/10/22/http3-support/)
- [HTTP Client Updates in Java 26 — Inside Java](https://inside.java/2026/03/04/jdk-26-http-client/)
- [HttpClient — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html)
- [HttpOption — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpOption.html)
- [HttpOption.Http3DiscoveryMode — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpOption.Http3DiscoveryMode.html)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [curl — HTTP/3](https://curl.se/docs/http3.html)
- [curl command-line manual](https://curl.se/docs/manpage.html)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 7838 — HTTP Alternative Services](https://www.rfc-editor.org/rfc/rfc7838.html)
