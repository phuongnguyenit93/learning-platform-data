# Distinguishing DNS, TLS, Connection, and HTTP Error Responses

"The API call failed" is not specific enough to fix a bug. Failing to resolve a hostname, failing to open a connection, failing to verify a certificate, and receiving `403 Forbidden` are different situations. They require different evidence, handling, and retry policies.

In the **HTTP Foundations** chapter of the **INTEGRATION_API_REST** module, this lesson builds a fault-classification framework by phase and by communication hop. You will relate failures to REST contracts, gateways, authentication, idempotency, testing, and error handling in Java/Spring or equivalent technologies.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish DNS errors, connection setup/maintenance errors, TLS errors, and HTTP error responses.
- Explain why a client-side timeout does not automatically become HTTP `504`.
- Recognize differences between what a client observes and root causes at the gateway/upstream.
- Read exceptions, exit codes, and status codes without conflating them into one category.
- Choose diagnostic steps, logging fields, and retry strategies matching the likelihood that a request executed.

## 2. What Phases Does an HTTPS Call Pass Through?

### 2.1. Simple Model for a Fresh TCP Connection

For HTTPS over HTTP/1.1 or HTTP/2 on a fresh TCP connection, picture:

~~~mermaid
flowchart LR
    A[Read URI and config] --> B[Resolve hostname]
    B --> C[Establish TCP]
    C --> D[Negotiate TLS]
    D --> E[Send HTTP request]
    E --> F[Receive response headers]
    F --> G[Read content]
    G --> H[Decode and process data]
~~~

Example URI:

~~~text
https://api.example.test:443/orders/ord-1042
        └─ hostname ──┘       └──── path ────┘
~~~

Hostname, port, protocol, and path serve distinct roles. DNS does not look up orders by path; TLS does not decide whether a user may cancel an order; HTTP `404` does not mean DNS failed to find the hostname.

This model helps localize faults, even though not every request runs all steps from scratch:

- DNS may use caches or other resolution mechanisms.
- Clients may reuse already-open connections.
- Proxies may change where DNS runs or add a tunnel setup step.
- HTTP/3 uses QUIC; do not apply "TCP then TLS" literally to every HTTP version.
- Redirects can lead to another hostname and a fresh exchange sequence.

### 2.2. Evidence at a Later Phase Does Not Prove the Entire System Is Healthy

Reading a real HTTP response from an HTTPS peer shows the hop to that peer functioned well enough to exchange HTTP. It does not prove the business service behind a gateway is healthy, nor that the request just performed a fresh DNS lookup.

Conversely, failing to receive a complete response is not proof the request never reached the server. Failures can happen after the server processed the call yet before the client read the outcome.

## 3. DNS Errors: Unable to Locate the Target Address

### 3.1. What Question Does DNS Answer?

DNS helps translate names like `api.example.test` into address information needed to connect. In real environments, resolution is also affected by resolvers, caches, network config, VPNs, hosts files, and service discovery.

Cases to distinguish:

| Symptom | Diagnostic Lead | Cannot Yet Conclude |
|---|---|---|
| Name does not exist per resolution result | Possible typo in hostname or missing record in queried zone | Entire service was deleted |
| Resolver returns a processing failure | Resolution system has an issue or could not finish query | API is returning HTTP 500 |
| No reply before timeout | Possible path issue to resolver, slow resolver, or misconfiguration | Hostname definitely does not exist |
| Returns unexpected address | Possible stale cache, split DNS, misconfig, or target changed | Error always surfaces as a DNS exception |

A wrong DNS record that still returns an IP can produce connection errors, certificate mismatches, or HTTP `404` from a different service. Looking solely at exception class names does not prove DNS configuration is right.

### 3.2. Client-Side Symptoms

Common messages you may encounter:

~~~text
Could not resolve host
UnknownHostException
UnresolvedAddressException in the cause chain
~~~

Exact exception names and wrapping depend on library, JDK, and call path. An outer exception named after connection failure can still wrap an unresolved-address root cause inside.

If the client itself cannot resolve the target and no HTTP exchange occurred, it never received an HTTP status from that target. Never record "DNS returned 404"; domain name failures and `404 Not Found` responses belong to different layers.

### 3.3. Diagnosing the Exact Environment

Compare:

- The actual hostname in the URI after configuration is applied.
- Resolution output from the exact machine, container, or pod experiencing the failure.
- Which resolver, VPN, and network the process uses.
- IPv4/IPv6 address sets and which address the client tried.
- OS, runtime, and discovery caches if present.

Successful resolution on a laptop does not prove a container or gateway resolves the same way. Never swap a URL to an arbitrary IP and claim DNS is solved, as doing so alters TLS verification and routing too.

## 4. Connection Errors: Cannot Establish or Maintain the Channel

### 4.1. Connection Refused and Connect Timeout

**Connection refused** typically means an element on the connection path actively rejected the attempt—for instance, no process listening on that port or a network policy returning a refusal.

**Connect timeout** means connection setup did not finish within the client's time budget. This may involve firewall packet drops, routing, unreachable addresses, load, or other network issues.

Neither message points to a single cause. "Timeout definitely means the server is slow" goes beyond the evidence if TCP has not even been established.

### 4.2. Reset, EOF, and Mid-Stream Drops

A connection can break after being established:

~~~text
Connection reset
Unexpected EOF
Connection closed before response completed
~~~

Ask when the error occurred:

1. Before sending the request?
2. While sending headers/body?
3. After finishing sending, before receiving response headers?
4. After receiving status, while reading content?

A reset after sending the request can leave an **unknown business outcome**. The server might not have executed it, might be executing it, or might have finished. Connection exceptions carry no answer about transaction status.

### 4.3. Not Every Wait Is a Connect Timeout

A client can wait to acquire a connection from a pool, wait for a response, wait for the next byte, or wait against an overall application deadline. These timeouts mean different things.

If the pool is exhausted while the network is healthy, increasing connect timeout fixes nothing. If the response body gets cut off, changing DNS has no basis. Name metrics and logs after the exact phase observed.

## 5. TLS Errors: Cannot Establish or Maintain a Proper Secure Channel

### 5.1. Common Causes

| Issue Group | Examples |
|---|---|
| Certificate trust | Client cannot build a chain to a CA trusted by its truststore |
| Validity period | Certificate expired or not yet valid against the verification clock |
| Target identity | URI hostname does not match identities certified in the certificate |
| Negotiation | Sides fail to agree on compatible TLS/application-protocol parameters |
| Mutual auth | Server requires a client certificate, yet client lacks one or fails policy |
| Middlebox | Proxy or TLS-inspection device injects a different certificate chain |

Symptoms include `SSLHandshakeException`, certificate path-building failures, hostname mismatches, or TLS alerts. TLS has its own alert system; codes like `handshake_failure`, `certificate_expired`, or `unknown_ca` are not HTTP statuses. [RFC 8446 on TLS alerts](https://www.rfc-editor.org/rfc/rfc8446.html#section-6).

### 5.2. TCP Success Does Not Prove TLS Success

Port 443 may accept TCP yet present the wrong certificate, require unconfigured mTLS, or not even speak TLS as expected.

Likewise, a successful TLS handshake only confirms the corresponding TLS conditions. It grants no permission to read arbitrary resources. A subsequent request can still receive `401` or `403` at the HTTP layer.

### 5.3. Fix Identity and Trust Sources Properly

Check hostname, SNI sent by the client, the certificate chain served by the server, the truststore actually used by the process, system time, and mTLS config.

Keep certificate verification enabled in integration paths. Disabling verification weakens identity guarantees and masks configuration bugs. Changing a URI from hostname to IP can also introduce a new hostname error even when the IP is right.

If the TLS handshake on that hop fails before HTTP exchange begins, no standard JSON error response from the application on the other side exists for the client to read. A gateway that finished TLS with the client can still synthesize an HTTP response for an upstream TLS failure; that is a separate case.

## 6. HTTP Error Responses: An HTTP Message Exists to Interpret

### 6.1. A 503 Response Is Information, Not a Timeout Exception

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Retry-After: 30

{
  "code": "SERVICE_TEMPORARILY_UNAVAILABLE",
  "message": "Dịch vụ tạm thời chưa xử lý được yêu cầu.",
  "requestId": "rq-29"
}
~~~

Here there is status `503`, headers, and a body matching an illustrative JSON contract. Clients should handle the response rather than reporting a generic "could not connect."

`Retry-After: 30` suggests a wait in seconds in this example. Whether to retry still depends on operation semantics, deduplication capability, and caller deadline; never automatically retry every request solely because this header appeared.

### 6.2. Key Status Codes to Distinguish

| Status | Meaning to Recognize | Initial Investigation Lead |
| --- | --- | --- |
| `400` | Request has an issue per server validation semantics | Check structure and contract |
| `401` | Valid authentication credentials required for the resource | Check auth scheme and challenge |
| `403` | Server refuses to fulfill the request | Check permissions and policy |
| `404` | Resource not found or not exposed per response semantics | Check URI, routing, and related access rules |
| `409` | Conflict with current state | Read error details and current state |
| `500` | Unexpected condition prevented completing the request | Correlate logs and request/correlation IDs |
| `502` | Gateway/proxy received an invalid upstream response | Inspect gateway–upstream hop |
| `503` | Server temporarily unable to serve, e.g., overload or maintenance | Check recovery and retry policies |
| `504` | Gateway/proxy did not receive a timely upstream response | Inspect upstream latency and timeouts |

`5xx` codes have specific semantics; in particular, `504` is a response generated by a gateway/proxy waiting on upstream, not a generic label for every timeout. [RFC 9110, Section 15.6](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6).

### 6.3. Framework Exceptions Can Still Hold HTTP Responses

Some Java/Spring libraries represent `4xx`/`5xx` responses as exceptions. If an exception carries status, headers, and body, an HTTP response still exists even though code handles it in a `catch` block.

By contrast, I/O exceptions may have no status at all. Never use the mere presence of an exception as the sole criterion to distinguish HTTP errors from transport errors.

Error bodies are not guaranteed to be JSON either. Gateways can return HTML or plain text. Check `Content-Type`, read size limits, and contract before passing bytes to a JSON parser.

### 6.4. Having a Status Does Not Guarantee Complete Response Reading

You can receive `200 OK` and then lose the connection mid-body, or receive `503` without reading the full error payload. Track separately:

- Was a status received?
- Did the body complete?
- Was the payload decoded and validated against the contract?

Logging `success=true` solely from seeing `200` can hide truncated responses.

## 7. Looking Hop by Hop: Client Sees HTTP While Upstream Fails at Network Level

### 7.1. Two Separate Exchanges

~~~mermaid
flowchart LR
    C[Client] -->|HTTPS succeeds| G[Gateway]
    G -->|DNS, connection, or TLS fails| U[Upstream service]
    G -->|HTTP response generated by gateway| C
~~~

The client may receive `502` or another gateway-policy response while the gateway logs a DNS resolution failure for upstream.

Separate the perspectives:

| Perspective | What Was Observed |
|---|---|
| Client | Received an HTTP response from the gateway |
| Gateway calling upstream | May have hit a DNS/TLS/connection failure with no upstream response |
| Business service | May never have received the request, or received it on another attempt |

There is no universal rule that "every upstream DNS error always maps to 502." Mapping depends on role, gateway product, and operational contract. Record specific root causes in internal telemetry and interpret statuses per the hop that emitted them.

### 7.2. The Server Header Is Not Enough to Identify the Source

Headers or error pages can suggest whether a response came from a proxy, WAF, or application, yet are not absolute proof. Combine access logs, traces, and request IDs across observation points.

If a gateway rejects before calling the app, finding no controller logs makes sense. If logging is sampled or fails to flush, missing logs alone do not prove the request never arrived. Conclusions require corroborating signals.

### 7.3. Do Not Lose Classification When Emitting Outbound Failures

A backend calling another service may choose to return an HTTP response to its own client. Keep separate fields in its logs:

~~~text
outbound_failure_category=TLS
outbound_http_status=null
inbound_http_status=502
response_source=this_service
~~~

This example depicts one service's policy, not a mandate that every service return 502 for that situation. `outbound_http_status=null` prevents falsely implying upstream returned a status it never sent.

## 8. Timeout Is Not a Single Cause

### 8.1. Read Timer Names Before Tuning

| Timer | What Might Be Waiting |
|---|---|
| DNS timeout | Resolution result |
| Pool acquisition timeout | Permission to lease a connection or client resource |
| Connect timeout | Connection establishment as defined by the library |
| TLS handshake timeout | Completion of security negotiation if stack has a dedicated timer |
| Response/read timeout | Headers, bytes, or read operations per client definition |
| Business deadline | Total allowed time for an operation across a boundary |

Timer names and scopes vary across libraries. Some components fold multiple phases into one budget. Never infer scope solely from a familiar-sounding setting name.

### 8.2. The Same System Can Produce Two Different Observations

Suppose a gateway waits for upstream up to 5 seconds:

- If the client waits long enough, it can receive `504` generated by the gateway.
- If the client hits its own 2-second deadline, it raises a client-side timeout exception before the gateway replies.

The second case must not be logged as "received HTTP 504" if the client never read that status. The gateway might still log returning 504 after the client gave up, which is a gateway-side observation.

### 8.3. Post-Send Timeouts Can Leave Unknown Outcomes

For `POST /orders`, the sequence can be:

~~~text
Client sends request
Server creates order and commits data
Response path fails or client times out
Client does not know the created order ID
~~~

Automatically resending POST can create two orders. APIs need idempotency contracts, operation IDs for lookup, or reconciliation workflows. Timeouts do not roll back committed transactions.

Never cite "client received no response" as proof that "server did not execute." Phase classification guides decisions, yet does not replace end-to-end business guarantees.

## 9. Layered Diagnostic Toolkit

Commands below are study examples on Windows. `api.example.test` is an illustrative hostname; replace with a target and environment you are authorized to test.

### 9.1. Checking Name Resolution

~~~powershell
Resolve-DnsName -Name api.example.test
~~~

This checks resolution from the environment running the command. It does not check the endpoint, certificates, or HTTP permissions. [Microsoft Resolve-DnsName documentation](https://learn.microsoft.com/en-us/powershell/module/dnsclient/resolve-dnsname).

If your application uses a proxy or custom resolver, OS tool output may not reflect the application's actual path.

### 9.2. Checking TCP Reachability

~~~powershell
Test-NetConnection -ComputerName api.example.test -Port 443
~~~

A successful TCP result applies only to that TCP check. It does not verify TLS, HTTP, mTLS, or HTTP/3 QUIC flows. When multiple addresses exist, note which address was actually tested.

### 9.3. Inspecting curl and Timing Milestones

~~~powershell
$curlArgs = @(
    '--verbose',
    '--connect-timeout', '3',
    '--max-time', '8',
    '--output', 'NUL',
    '--write-out',
    'http=%{http_code} remote=%{remote_ip} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first=%{time_starttransfer} total=%{time_total}\n',
    'https://api.example.test/health'
)
& curl.exe @curlArgs
$curlExitCode = $LASTEXITCODE
"curl_exit=$curlExitCode"
~~~

Use `curl.exe` to invoke curl on Windows. The example discards the body to `NUL` and includes no credentials. When running verbose against real requests, guard against storing or sharing sensitive credentials/headers.

Timing milestones are cumulative from transfer start to each milestone—not independent durations to sum together. Connection reuse, proxies, or redirects complicate interpretation. `time_starttransfer` is not purely server business processing time. [curl manual on write-out and timing](https://curl.se/docs/manpage.html#-w).

### 9.4. Distinguishing Exit Codes from HTTP Statuses

| curl Result | Lead |
|---|---|
| Exit code `6` | Could not resolve host |
| Exit code `7` | Failed to connect to target |
| Exit code `28` | Transfer hit timeout condition |
| Exit code `35` | Problem during TLS handshake |
| Exit code `60` | Peer certificate verification failed |
| HTTP `503` | An HTTP response was observed; also check transfer completion |

These are tool codes, not HTTP status codes. Specifically, exit code 28 does not by itself tell whether timeout occurred in DNS, connect, or waiting for response. [Official libcurl error codes](https://curl.se/libcurl/c/libcurl-errors.html).

`http_code=000` is not a valid server status; it is displayed when the tool has no HTTP response code to report. It does not pinpoint a single failure type on its own.

By default, curl can finish transfer cleanly even on HTTP 4xx/5xx. Options like `--fail` change exit code behavior; always inspect options, exit code, and HTTP status together. [curl manual on --fail](https://curl.se/docs/manpage.html#-f).

### 9.5. Testing a Known IP While Preserving TLS Hostname

In controlled tests, you can use:

~~~powershell
curl.exe --verbose --connect-timeout 3 --max-time 8 --resolve api.example.test:443:203.0.113.10 https://api.example.test/health
~~~

The IP above is illustrative. `--resolve` supplies an address for the host/port pair while keeping the URL's hostname for identity checks and headers. This isolates resolution hypotheses from subsequent layers without altering application DNS. With proxies, check which side resolves the target. [curl manual on --resolve](https://curl.se/docs/manpage.html#--resolve).

Never change a URL directly to an IP and cite the resulting certificate mismatch as proof the API is broken.

## 10. Distinguishing Failures in Java with JDK HttpClient

### 10.1. Error Responses Are Still HttpResponse Objects

JDK `HttpClient` surfaces statuses via `HttpResponse`; `4xx`/`5xx` responses do not automatically raise I/O exceptions solely from status codes. Send/receive errors and body handling also depend on the call and `BodyHandler`. [JDK HttpClient documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html).

This Java snippet illustrates observation branches only. It discards bodies to focus on status and exceptions, and is not a complete business client:

~~~java
import java.io.IOException;
import java.net.ConnectException;
import java.net.URI;
import java.net.UnknownHostException;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.channels.UnresolvedAddressException;
import java.time.Duration;
import javax.net.ssl.SSLException;

public class HttpFailureDemo {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/health"))
            .timeout(Duration.ofSeconds(8))
            .GET()
            .build();

        try {
            HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding()
            );
            System.out.printf(
                "outcome=HTTP_RESPONSE http_status=%d%n",
                response.statusCode()
            );
        } catch (HttpConnectTimeoutException e) {
            report("CONNECT_TIMEOUT", e);
        } catch (HttpTimeoutException e) {
            report("REQUEST_TIMEOUT", e);
        } catch (IOException e) {
            report(classify(e), e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.out.println("outcome=INTERRUPTED");
        }
    }

    private static String classify(Throwable error) {
        if (hasCause(error, UnknownHostException.class)
                || hasCause(error, UnresolvedAddressException.class)) {
            return "DNS_OR_ADDRESS";
        }
        if (hasCause(error, SSLException.class)) {
            return "TLS_IO";
        }
        if (hasCause(error, ConnectException.class)) {
            return "CONNECTION";
        }
        return "IO_UNCLASSIFIED";
    }

    private static boolean hasCause(
            Throwable error, Class<? extends Throwable> type) {
        for (Throwable current = error;
             current != null;
             current = current.getCause()) {
            if (type.isInstance(current)) {
                return true;
            }
        }
        return false;
    }

    private static void report(String category, Throwable error) {
        System.out.printf(
            "outcome=CLIENT_FAILURE category=%s exception=%s%n",
            category, error.getClass().getSimpleName()
        );
    }
}
~~~

`HttpConnectTimeoutException` is caught before `HttpTimeoutException` because it is a more specific subtype. `classify` inspects clues in the cause chain rather than claiming a definitive operational root cause.

The example uses a placeholder hostname and does not run against a live service. In real applications, reuse client instances appropriately across the app lifecycle and add proper telemetry, time budgets, and body handling.

### 10.2. Two Timeouts with Different Scopes

JDK's connect timeout applies when establishing a new connection; if an existing connection is reused, that setting does not apply to that call. [JDK HttpClient.Builder.connectTimeout](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html#connectTimeout(java.time.Duration)).

Timeout on `HttpRequest` configures waiting for the request's response per JDK behavior. Do not assume it works identically to read timeouts in every other library, or treat it as a deadline for all application work after receiving the response. [JDK HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration)).

When streaming bodies, explicitly check body-read deadlines and cancellation. A builder-level timeout does not replace an end-to-end time budget across the full business workflow.

### 10.3. With Spring or Other Clients

Start with two questions:

1. Does the exception contain an actual HTTP response with status and headers?
2. If not, which phase do the exception and its cause chain indicate?

Adapters should keep two sets of information distinct: the outbound communication failure and the HTTP response emitted by the current service to its own caller. Never turn every exception into "upstream returned 500" when upstream returned no status at all.

## 11. Retrying Based on Semantics and Evidence

| Situation | Handling Considerations |
|---|---|
| Misconfigured hostname | Fix config; rapid retries will not fix a wrong name |
| Invalid certificate | Fix identity/trust chain/clock/related configuration |
| Transient connection error on GET | Bounded retries may be appropriate if contract and load allow |
| Received 401/403 | Handle auth/permissions; do not retry the exact request endlessly |
| Received 503/504 | Evaluate recoverability, Retry-After if present, deadline, and side effects |
| POST timed out after sending | Determine outcome via idempotency or reconciliation before risking duplicates |
| Incomplete body received | Do not treat as a full response; consult operation recovery contract |

Retries should have capped attempts, appropriate backoff, jitter, and an overall budget. Retrying across multiple layers multiplies load: 3 client attempts × 3 gateway attempts × 3 backend attempts does not equal 3 total calls.

Never base retry policies solely on "5xx" or an exception class name. An error response can follow partial business side effects; safety must tie to the specific operation.

## 12. Logging and Metrics Without Losing Evidence

A transport-failure log entry might look like:

~~~text
operation=createOrder
outcome=CLIENT_FAILURE
stage=TLS
http_status=null
exception=SSLHandshakeException
attempt=1
elapsed_ms=183
request_id=client-rq-57
~~~

An HTTP-response log entry might look like:

~~~text
operation=getOrder
outcome=HTTP_RESPONSE
http_status=503
body_complete=true
attempt=1
elapsed_ms=842
request_id=rq-29
~~~

Field names are illustrative conventions. The key is never filling in fake statuses where none exist, and never marking `body_complete=true` unless the observing layer verified it.

Record essential details such as environment, logical target, call hop, error category, duration, attempt count, relevant config version, and correlation ID. A client-generated request ID aids correlation, though it does not prove the server received the request.

Metrics should group failures with bounded cardinality. Never put individual request IDs, full URLs with entity IDs, or full exception messages into metric labels. For cross-component timing correlation, log wall-clock timestamps and use monotonic timers inside a process for elapsed durations.

Credentials, keys, cookies, and sensitive bodies never need to be logged merely to distinguish DNS/TLS/connection issues. Share sanitized evidence scoped to the problem under investigation.

## 13. Situations That Resemble Network Errors but Must Be Separated

### 13.1. Browser Blocked by CORS

JavaScript may be blocked from reading a response due to CORS policy even though a network exchange succeeded. An error shown in a web app does not prove DNS or TLS failed.

Inspect browser console messages, preflight, and the actual request. In particular, JavaScript being unable to read the result does not guarantee side effects did not occur.

### 13.2. HTTP Succeeded, but Data Violated Contract

A `200` response may contain a login HTML page, schema-invalid JSON, or unexpected business data. Depending on evidence, that is an auth, routing, or contract issue—not a DNS error.

Separating states—"HTTP received," "full body read," "parsed," and "business-valid"—makes tests far more precise.

### 13.3. Configuration Errors Before Any Network Call

Malformed URIs, missing configuration, or requests rejected locally by a circuit breaker fail before DNS or connection setup. Do not blame the server just because a user clicked a button to call an API.

## 14. Classification Exercises

For each scenario, identify the observed failure layer, what remains unknown, and the next diagnostic step.

### A. Client Reports UnknownHostException

No HTTP status exists. This points to client-side name resolution/addressing. Check hostname, resolver, and the failing process's actual environment. Do not conclude the business service is down.

### B. TCP 443 Succeeds, but Certificate Does Not Match Hostname

TCP reachability passed, while TLS identity verification failed. Check URI, certificate, SNI, and TLS termination point; TCP success does not disprove a TLS failure.

### C. Client Receives HTTP 502; Gateway Logs Upstream DNS Failure

The client observed an HTTP response from the gateway. The gateway observed a resolution failure on another hop. Preserve both facts rather than picking one label and discarding the other.

### D. Client Times Out at 2 Seconds; Gateway Emits 504 at 5 Seconds

The client must not report receiving 504 if it never read that status. Correlate logs by hop and timestamp; tuning budgets must account for both response times and business targets.

### E. Order Creation POST Resets Before Client Receives Order ID

The business outcome is unknown. Use idempotency or query/reconcile status; never blindly submit a fresh request.

### F. curl Receives 404 with Exit Code 0

That can be curl's default behavior when the transfer completed. Read both HTTP status and curl flags; exit code 0 does not prove business success.

### G. Java Receives 200 and Fails While Reading Body

Evidence shows response headers arrived, yet response content is incomplete. Log both the observed status and the read failure; never treat an incomplete body as valid data.

## 15. Pre-Conclusion Checklist

- [ ] Distinguished bad URI/config from failures during transport.
- [ ] Confirmed whether a real HTTP response arrived or only a client exception occurred.
- [ ] Identified which hop is under discussion: client–gateway or gateway–upstream.
- [ ] Checked root-cause exception, status code, and body completeness.
- [ ] Tested from the actual network environment of the failing process.
- [ ] Read exact timeout scope instead of calling every timeout a 504.
- [ ] Separated TLS failures from HTTP authentication/authorization.
- [ ] Evaluated possible side effects before retrying.
- [ ] Kept tool exit codes, internal labels, and HTTP status codes distinct.
- [ ] Recorded sufficient correlation evidence without leaking sensitive data.

A helpful question during incidents is: which process observed the failure, on which hop, how far did it get, and what evidence proves it? Answering those questions guides you to the right fix, preserves error contracts, and protects business integrity when a call's outcome is uncertain.
