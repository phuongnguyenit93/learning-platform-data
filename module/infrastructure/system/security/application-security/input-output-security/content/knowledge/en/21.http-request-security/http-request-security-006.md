# Header, Body, and Idle Connection Timeouts

An HTTP server must never wait indefinitely for a client to send a request. A client can open a connection and send headers very slowly, trickle the body at a low rate, or hold a keep-alive connection inactive for a long time. Such connections occupy sockets, memory, file descriptors, workers, connection pools, and intermediary resources. As their count grows, legitimate requests may experience latency or fail to be served.

Three timeouts that must be designed separately are **header-read timeout**, **body-read timeout**, and **idle connection timeout**. Header-read timeout bounds the time to receive complete request headers. Body-read timeout bounds the time to receive the request body. Idle connection timeout bounds how long a connection stays open when there are no active requests or required activity. Each has a different start trigger, termination condition, and impact; a single timeout setting usually cannot protect all three cases.

This lesson explains how to distinguish these three timeout types, select absolute deadlines vs. inactivity limits, coordinate configuration across clients, reverse proxies, and application servers, mitigate slow-client denial of service, handle timed-out requests, and test behavior in controlled environments.

## 1. Three Timeout Types Address Three Different Phases

An HTTP request typically moves through these phases:

~~~text
Client opens connection
       |
       v
TLS handshake (if applicable)
       |
       v
Read request line and headers
       |
       v
Read request body (if present)
       |
       v
Process request and call upstream
       |
       v
Send response
       |
       v
Keep-alive wait or close connection
~~~

The three timeouts in this lesson focus on when the server receives the request and when the connection waits:

| Timeout | Bounded Interval | Scenario Prevented |
|---|---|---|
| Header-read timeout | From starting to receive a request until headers finish reading | Client holds connections open while dripping header bytes very slowly |
| Body-read timeout | While receiving the request body | Client uploads or streams a body too slowly or never finishes |
| Idle connection timeout | Duration a keep-alive connection has no requests/activity | Client holds many idle connections consuming sockets and memory |

Other timeouts may also be needed in a system, such as TLS handshake timeout, upstream response timeout, application processing deadline, and response write timeout. Each protects a distinct phase. Avoid generic names like `request timeout` if the actual configuration bounds only one phase.

## 2. Header-Read Timeout

Header-read timeout limits how long the server waits to receive the complete request line and headers. It starts when the server begins reading a request on the connection and ends when the header section is complete, typically signaled by the empty line terminating headers.

Without this limit, a client can open many connections and drip headers slowly. Each connection ties up a socket, parser state, memory, and sometimes a worker or handler slot. This behavior is commonly called slow headers or Slowloris-style resource exhaustion.

Header-read timeout should be tuned according to valid header sizes, network latency, TLS/proxy topology, and server capacity. It must allow enough time for legitimate clients on slow networks without letting a connection occupy resources indefinitely.

Additional controls:

- Cap total request header size.
- Cap the number of header fields.
- Cap individual field size if supported by the platform.
- Reject ambiguous or invalid header framing.
- Cap concurrent connections per source under an appropriate policy.
- Apply rate limiting or connection admission control at the edge.
- Monitor the number of connections currently in the header-reading state.

Timeouts do not replace size limits. A client can send a huge header rapidly; in that case, size limits are the direct control. Conversely, small headers sent extremely slowly require a timeout.

### Absolute Deadlines vs. Inactivity Timeouts

Two common implementations exist:

- **Absolute header deadline:** measures total elapsed time from when header reading begins until completion. Arriving bytes do not extend the deadline.
- **Header inactivity timeout:** limits the silent gap without receiving a new byte. Any byte arriving before expiration can reset the timer.

A pure inactivity timeout can be abused if a client sends one byte right before expiration. An overall deadline or minimum data rate mitigates that risk. Check server/proxy documentation to know whether a timeout setting is an absolute deadline or an inactivity timeout; parameter names vary across platforms.

## 3. Body-Read Timeout

Once headers complete, the server may need to read a body for `POST`, `PUT`, `PATCH`, or other payload-bearing requests. Body-read timeout limits how long receiving this data may take.

A body may be:

- JSON or form data.
- A multipart upload.
- File content.
- Streaming data.
- A legitimate large payload for an API or integration service.

A client might declare a body and transmit chunks very slowly, or stall partway through. If the server retains request context, buffers, temporary files, workers, or stream state while waiting, many such requests can exhaust resources.

Body-read timeout should work alongside:

- Total body size limits.
- Individual file and multipart part size limits.
- Part counts and structural depth limits if supported by the parser.
- Minimum upload rate over an appropriate measurement window.
- Overall duration for receiving the body.
- Temporary storage quotas and per-user/tenant limits.
- Stream cancellation and temporary file cleanup when a request aborts.

### Overall Deadlines and Minimum Rates

An inactivity timeout only requires a new byte within each interval. A client can still drag out an upload by periodically sending tiny chunks. An absolute deadline caps the total time allowed to receive the body. A minimum data rate requires average throughput or throughput within a measurement window to stay above a threshold.

Illustrative policy example:

~~~text
Body size limit:        per endpoint category
Absolute body deadline: based on size budget and connection profile
Inactivity limit:       caps silent gaps between chunks
Minimum upload rate:    applied to appropriate upload endpoints
Temporary storage:      enforced quotas and mandatory cleanup
~~~

No single body timeout fits every endpoint. An endpoint accepting a few KB of JSON needs a much shorter window than one accepting large file uploads over mobile networks. Group endpoints by data contract and maximum payload size.

### Calculating Timeouts from Data Limits

A baseline deadline can be estimated from the maximum allowed size and the lowest acceptable transfer rate:

\[
T_{\text{body}} \geq \frac{S_{\text{max}}}{R_{\text{min}}} + T_{\text{overhead}}
\]

Where:

- $S_{\text{max}}$ is the maximum permitted body size.
- $R_{\text{min}}$ is the minimum acceptable receive rate.
- $T_{\text{overhead}}$ accounts for latency, TLS/proxy buffering, and network jitter.

This is only an initial model. Validate against operational telemetry and avoid setting timeouts so long that a single client can pin resources excessively. For streaming, combine per-chunk deadlines or inactivity windows with an overall maximum duration.

## 4. Idle Connection Timeout

HTTP/1.1 commonly reuses connections via persistent connections / keep-alive. After completing a response, the server may hold the socket open for the client's next request. While no request is actively being processed, the connection is idle.

Idle connection timeout caps how long the server keeps such a connection open. Upon expiration, the server closes the connection or initiates graceful shutdown per protocol rules. The goal is reclaiming sockets, file descriptors, and unused connection state.

Idle timeout differs from header-read timeout. When a client starts sending a new request on a keep-alive connection, the server transitions to reading the request; at that point, the header-read timeout takes over.

### Differences by HTTP Version

In HTTP/1.1, sequential requests reuse a single connection; idle keep-alive usually means waiting for the next request after the previous response finishes. In HTTP/2, a single connection multiplexes multiple streams. Distinguish a connection with zero active streams from a single stream waiting for data: one stream timing out should not inadvertently tear down the entire connection serving other active streams. HTTP/3 runs over QUIC and has its own transport idle timeout; HTTP server, proxy, and QUIC transport settings may live in separate layers.

Therefore, clarify whether a timeout applies to the connection or the stream, and verify behavior when one stream stalls while sibling streams stay active. Keep-alive probes or `PING` frames verify peer liveness; they do not replace header/body read timeouts or business deadlines.

Factors to consider:

- Frequency of subsequent requests from clients.
- Cost of establishing new connections and TLS handshakes.
- Average and peak idle connection counts.
- Connection pool limits across clients, proxies, and servers.
- Timeouts of load balancers, firewalls, NAT devices, and reverse proxies.
- Client resilience when a server closes a connection just as the client attempts reuse.

If idle timeout is too short, clients encounter frequent connection resets or must open new connections, raising latency and handshake cost. If too long, idle connections tie up resources. Pick values based on real traffic patterns and infrastructure capacity.

### Keep-Alive Timeouts and Connection Pools

Clients typically maintain connection pools for reuse. If a client believes a connection is still alive after a proxy closed it, the next request can fail during write or read. Therefore, layers must coordinate:

- Client pool idle timeouts should align with server/proxy idle timeouts.
- Proxies should not hold upstream connections open longer than the backend allows.
- Servers should close idle connections gracefully with protocol signaling.
- Clients need safe retry policies for retryable requests; never blindly retry non-idempotent operations.

A common operational rule is that the client stops reusing idle connections before—or no later than—the intermediary with the shortest timeout, leaving a safety margin. Verify with configuration and telemetry rather than assuming.

## 5. Distinguishing Timeouts, Size Limits, and Rate Limits

These controls complement one another:

| Control | Bounds | Example Issue Prevented |
|---|---|---|
| Header-read timeout | Time to receive headers | Headers dripped slowly over a long period |
| Header size/count limit | Volume and count of headers | Oversized headers or too many fields |
| Body-read timeout | Time to receive body | Prolonged or stalled uploads |
| Body size limit | Total body volume | Oversized uploads |
| Minimum data rate | Transfer rate over an interval | Client sending data too slowly |
| Idle connection timeout | Idle connection lifetime | Keep-alive sockets held open too long |
| Connection limit | Concurrent connections | One source exhausting connection slots |
| Request rate limit | Request count per interval | Excessive request bursts |

Never substitute a body timeout for a body size limit. A huge body can arrive quickly yet still violate policy. Never substitute a rate limit for a timeout; a client sending one request per hour can still hold a socket open continuously. Layer these defenses together.

## 6. Placing Timeouts at Edge, Reverse Proxy, and Application Server

In production deployments, requests traverse multiple layers:

~~~text
Client
  |
  v
CDN / WAF / Load balancer
  |
  v
Reverse proxy / API gateway
  |
  v
Application server
  |
  v
Service / database / object storage
~~~

Each layer may maintain its own timeouts and buffering. Configuring only the application server still allows slow clients to pin connections at the reverse proxy before requests even reach the app. If a proxy buffers the entire body, the application never observes the real upload speed; the proxy itself must enforce appropriate timeouts and size limits.

Map out configuration per hop:

| Layer | Header Read | Body Read | Idle Connection | Additional Controls |
|---|---|---|---|---|
| Edge/WAF | Limit header receive time | Limit upload time | Client connection timeout | Header/body sizes, connection/rate limits |
| Reverse proxy | Client header timeout | Client body timeout | Client keep-alive and upstream idle | Buffering, temp storage, max body |
| Application server | Parser/request header timeout | Request body deadline | Server keep-alive | Worker/connection caps, cancellation |
| Upstream service | Usually does not read client headers directly | Per internal protocol | Pool idle timeout | Processing deadline, queue limits |

Clarify which timeouts govern client-facing connections versus upstream connections. Names like `read_timeout`, `request_timeout`, or `keepalive_timeout` carry different meanings across products.

### Avoiding Inconsistent Timeouts

If the edge drops a connection after 20 seconds while the application keeps processing for 90 seconds, the application wastes resources for a client that already disconnected. Conversely, if the application server closes far earlier than the proxy expects, the proxy may report upstream errors and trigger unnecessary retries.

Design around a time budget:

1. Define the maximum time a client may spend in each phase.
2. Enforce edge bounds to shed slow connections before they consume deeper resources.
3. Align proxy and application server limits accordingly.
4. Propagate cancellation/deadlines to handlers and downstream operations.
5. Keep sensible margins so outer layers can return controlled errors.
6. Measure real timings at each hop to catch mismatches.

Never copy the same timeout number to every layer without considering buffering, network hops, and how each layer measures time.

## 7. Slow-Client Denial of Service and Resource Management

Slow-client attacks exploit the state servers hold while waiting for data. Common patterns:

- Sending request headers piecemeal with long pauses.
- Declaring a large body and transmitting slowly.
- Sending multipart bodies with many parts or complex structures.
- Opening many keep-alive connections and leaving them idle.
- Holding multiple concurrent body-reading requests to pin buffers or temporary files.
- Sending requests to streaming endpoints without completing them.

Timeouts bound duration, yet effectiveness depends on how the server allocates resources. If a server dedicates a worker thread immediately upon connection open, enough slow connections can exhaust threads before timeouts fire. Non-blocking architectures reduce some overhead but still consume sockets, memory, buffers, and connection slots.

Additional mitigations:

- Use event-driven/non-blocking I/O where appropriate.
- Cap concurrent connections and in-flight body-reading requests.
- Bound buffer memory and stream large uploads instead of buffering fully.
- Apply backpressure so slow downstreams do not inflate buffers unboundedly.
- Cap temporary file storage capacity and lifetime.
- Cancel request contexts and release resources on client disconnect.
- Apply rate/connection limits by IP, account, or tenant with appropriate handling for NAT/shared networks.
- Monitor header/body read time distributions and idle connection counts.

Timeouts are not a reason to block every legitimately slow client. Balance resource protection with accessibility and real user network profiles. Measure actual distributions before selecting thresholds, and apply separate policies for upload endpoints when necessary.

## 8. Handling Timed-Out Requests

When a timeout fires, the server must terminate the request cleanly:

1. Stop reading additional data from the request.
2. Mark the request context as canceled or timed out.
3. Cancel downstream work that is no longer needed.
4. Close or drain the connection per protocol and server rules.
5. Release buffers, streams, temporary files, and semaphores/worker slots.
6. Emit telemetry recording the timeout type and phase.
7. Avoid processing an incomplete body as if it were valid.

If headers are incomplete, the server cannot reliably treat the input as a complete HTTP message. The server may close the connection or return an error if protocol and state allow.

If body reading times out after headers arrived, the server may return `408 Request Timeout` if it can still write a response. Some proxies or servers close the connection without writing a response depending on timing and protocol. Never assume the client always receives a specific status code on timeout.

### Distinguishing Status Codes

| Status | Common Meaning | When Appropriate |
|---|---|---|
| 408 Request Timeout | Server did not receive the complete request within the wait window | Request headers/body did not complete in time, if a response can still be sent |
| 413 Content Too Large | Request content exceeds limit | Body or payload exceeds size limit |
| 429 Too Many Requests | Client sends too many requests per rate policy | Rate limit or quota exceeded |
| 400 Bad Request | Invalid request | Syntax or framing error, not a pure timeout |
| 504 Gateway Timeout | Gateway did not receive a timely upstream response | Upstream took too long, unlike a slow client sending a request |

`408` and `504` are not interchangeable. `408` concerns the server waiting for the client to finish sending the request; `504` concerns a gateway waiting on an upstream. `413` enforces size limits, not time limits.

## 9. Cancellation and Timeout Propagation

When a request times out or the client disconnects, application code may still be executing. If the handler continues querying databases, object storage, or other services, resources are wasted when no recipient remains.

Applications should propagate a request cancellation token or deadline across layers:

~~~text
Client read timeout / disconnect
          |
          v
Proxy detects closed request
          |
          v
Application request context canceled
          |
          +----> Cancel database query
          |
          +----> Abort object storage upload
          |
          +----> Stop background stream
          |
          v
Release buffers, temp files and permits
~~~

Pseudocode:

~~~javascript
async function handleUpload(request, response) {
  const controller = new AbortController();

  request.on("aborted", () => controller.abort());
  response.on("close", () => {
    if (!response.writableEnded) controller.abort();
  });

  try {
    await storeUpload(request, {
      signal: controller.signal
    });

    response.status(201).json({ accepted: true });
  } catch (error) {
    if (controller.signal.aborted) {
      cleanupTemporaryUpload();
      return;
    }
    throw error;
  }
}
~~~

This example illustrates only the cancellation pattern; exact events and APIs depend on the framework. Ensure cleanup is idempotent because multiple error paths may trigger it simultaneously.

Do not convert every timed-out request into an unbounded background job. If business logic requires asynchronous execution, acknowledge the request, persist a bounded job, and return a job identifier under an explicit contract. Never hold an HTTP connection open merely to wait on a long non-streaming task.

## 10. Budgeted Deadlines and Timeout Layering

A request spends time across multiple stages: receiving headers, receiving the body, queuing, executing business logic, calling upstreams, and sending the response. If every layer sets an independent long timeout, total duration can far exceed what the client or system expects.

Distinguish:

- **Connection/read timeout:** socket wait limit for incoming data.
- **Request deadline:** final timestamp by which the entire request must complete.
- **Application processing timeout:** limit on business logic execution.
- **Upstream timeout:** wait limit for dependent services.
- **Response write timeout:** limit on writing the response to a slow client.

You can set an overall request deadline and allocate budgets across phases. Illustrative example, not default values:

~~~text
Request budget: 30 s
  Header receive:       3 s maximum
  Body receive:        10 s maximum (small JSON endpoint)
  Queue + application: 12 s remaining budget
  Response reserve:     5 s
~~~

In practice, body timeout may scale with upload size; these budgets need not sum rigidly if stages run concurrently or proxy buffering alters measurement. Crucially, downstream calls must never receive a new deadline longer than the request's remaining budget.

When calling other services, pass the remaining time rather than resetting the timeout to a full value. This prevents service chains from stretching indefinitely as each hop starts a fresh timer.

## 11. Configuring Timeouts by Endpoint Type

Endpoints have different profiles. Group them by contract instead of forcing one global configuration:

| Endpoint Type | Characteristics | Policy Considerations |
|---|---|---|
| Small JSON API | Small body, brief request | Relatively short header/body deadlines, small body size cap |
| Form submit | Small or medium body | Size limit and body-read timeout |
| File upload | Large body, possibly over mobile networks | Size quota, windowed minimum rate, size-adjusted deadline, streaming |
| Streaming request | Long-lived active connection | Heartbeat/chunk idle timeout and separate business deadline |
| WebSocket upgrade | Long-lived connection post-handshake | Dedicated idle/heartbeat policy for the upgraded protocol |
| Internal service | Internal network and controlled payloads | Short deadlines, connection pool and retry bounds |
| Webhook | Requests from external systems | Header/body limits, finite timeouts, and authentication prior to processing |

WebSockets or upgraded streams must not be conflated with an ordinary HTTP request body. Post-upgrade, protocol and lifecycle differ; configure idle and heartbeat settings suited to long-lived connections.

For large uploads, consider direct-to-object-storage uploads using time-limited URLs or multipart/resumable protocols. The application server avoids pinning full bodies or workers during transfer, while still enforcing time, size, access permissions, and upload integrity.

## 12. Testing Timeouts

Tests must verify that the server actually closes or terminates the request properly and frees resources—not merely that the client observes an error after some delay.

### Header-Read Test

Use a test client capable of sending request headers piecemeal with controlled pauses:

- Send the request line and partial headers.
- Pause longer than the header deadline.
- Verify the server/proxy closes or returns an error per policy.
- Verify the connection does not keep occupying a slot after timeout.
- Repeat with valid headers sent within the deadline to confirm normal clients are not blocked.

### Body-Read Test

- Send valid headers with `Content-Length` or valid framing.
- Send body chunks at a rate below the acceptable threshold.
- Verify inactivity timeout, absolute deadline, or minimum rate triggers properly.
- Test a body finishing just before the deadline.
- Test an oversized body sent rapidly to verify size limits operate independently of timeouts.
- Verify temporary files, buffers, and request contexts are cleaned up.

### Idle Connection Test

- Complete one request over a keep-alive connection.
- Leave the connection idle longer than the idle timeout.
- Verify the server closes the connection as expected.
- Issue a new request afterward and confirm the client establishes a fresh connection.
- Verify the connection pool does not reuse an expired socket.
- Test with many idle connections to verify sockets and file descriptors are reclaimed.

### Multi-Layer Coordinated Tests

Run tests across the full `client → edge → proxy → application` path. Check:

- Which layer times out first.
- Status and connection behavior observed by the client.
- Whether upstream processing continues after client disconnect.
- Whether the proxy leaves body data in temporary storage after timeout.
- Whether telemetry accurately classifies header, body, idle, or upstream timeouts.
- Whether retries create duplicate side effects.

Use staging or an isolated test harness with small payloads and bounded connection counts. Never execute slow-client load tests against production or unauthorized systems.

## 13. Observability and Operations

Timeouts are only effective if observable. Collect per-phase metrics:

| Metric | Meaning |
|---|---|
| Header read duration | Time spent receiving complete headers |
| Body read duration | Time spent receiving the body |
| Body bytes received | Bytes received prior to completion or abort |
| Header/body timeout count | Number of timed-out requests by phase |
| Idle connection count | Number of connections awaiting the next request |
| Connection close reason | Reason a connection closed |
| Active request read slots | Concurrent requests reading headers/body |
| Temporary upload bytes | Disk usage currently occupied by temp files |
| Client disconnect cancellation count | Downstream tasks canceled due to disconnect |
| Timeout by route/tenant | Endpoints or tenants exhibiting anomalous timeouts |

Logs should include request ID, route template, timeout type, elapsed time, bytes received, and the hop where the failure occurred. Avoid logging full headers or bodies since they can contain tokens, cookies, personal data, and sensitive content. Never use IP or user ID as unbounded-cardinality metric labels.

Track p50/p95/p99 percentiles, timeout rates, and held connections. If you raise timeouts to accommodate slower networks, simultaneously evaluate sockets, workers, buffers, and temp storage so you do not trade timeout errors for resource exhaustion.

## 14. Common Configuration Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Setting only one generic request timeout | Can leave header reads or idle keep-alive unprotected | Configure each phase separately |
| Using inactivity timeout without overall deadline/rate policy | Trickling clients still hold connections open indefinitely | Combine with an overall deadline or minimum data rate |
| Setting timeouts without a body size limit | Fast oversized uploads still exhaust storage | Bound body size and part counts |
| Proxy timeout much longer than application timeout | Proxy waits on closed upstream and returns confusing errors | Synchronize timeouts and budgets across layers |
| Application keeps running after client disconnect | Wastes DB, CPU, storage, and workers | Propagate cancellation and clean up |
| Idle timeout too short | Increases handshakes, retries, and latency | Measure connection reuse and align pool timeouts |
| Idle timeout too long | Sockets and file descriptors held unnecessarily | Cap based on capacity and traffic |
| Retrying every request after timeout | Can trigger duplicate side effects | Retry only safe/idempotent calls or use idempotency keys |
| Returning 504 for all timeouts | Misleads clients about request-receive failures | Distinguish `408`, `413`, `429`, `504`, and connection close |
| Skipping tests through the reverse proxy | Production behavior diverges from direct app server tests | Test end-to-end through all hops |

## 15. Implementation Checklist

- [ ] Dedicated header-read timeout configured, with clarity on whether it is an absolute deadline or inactivity timeout.
- [ ] Dedicated body-read timeout configured for request bodies.
- [ ] Dedicated idle keep-alive timeout configured for inactive connections.
- [ ] Limits enforced on total header size, field count, and body size.
- [ ] Large uploads enforce quotas, streaming/backpressure, and temp file cleanup.
- [ ] Minimum data rates or overall deadlines considered to defeat trickling.
- [ ] Timeouts configured at the edge, reverse proxy, and application server.
- [ ] Client, proxy, upstream, and connection pool timeouts coordinated.
- [ ] Request deadlines propagated to dependent services using remaining time.
- [ ] Client disconnects/timeouts trigger cancellation and release resources.
- [ ] `408`, `413`, `429`, and `504` used in the right context; never assume a response can always be written on a closed socket.
- [ ] Retries restricted to safe operations or guarded by idempotency controls.
- [ ] Tests cover slow headers, slow bodies, oversized bodies, and idle keep-alive.
- [ ] End-to-end tests traverse the proxy/load balancer in an isolated environment.
- [ ] Metrics and logs classify timeouts by phase without recording sensitive data.

Header-read timeouts protect the header reception phase; body-read timeouts protect body reception; idle connection timeouts reclaim inactive keep-alive connections. Combine them with size limits, connection/rate limits, overall deadlines, and cancellation. Configure them consistently across the edge, proxy, and application server, and test with controlled slow clients to confirm the system protects resources while continuing to serve legitimate users on slower networks.
