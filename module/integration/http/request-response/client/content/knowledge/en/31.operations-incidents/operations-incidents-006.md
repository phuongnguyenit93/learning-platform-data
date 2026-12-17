# Too Many Open Files, Socket Growth, and Response Body Leaks

An OrderService runs stably for hours, then starts throwing errors calling Inventory and Pricing. Logs show `java.net.SocketException: Too many open files` or `java.io.IOException: Too many open files`; TCP connections climb steadily, and requests time out waiting for connections. Restarting pods gives temporary relief, yet hours later the outage returns. One team proposes raising `ulimit -n`, another raising the connection pool, and a third changing retries to automatically replay failed requests.

Those steps can worsen the outage if the true cause is **response bodies never being consumed/closed**, creating a new HTTP client per request, a stream holding connections indefinitely, or retries causing connection churn. Raising the file descriptor limit only delays the next exhaustion while the leak continues.

This lesson belongs to the **Operations and Incidents** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. The module teaches reliable HTTP client design for service integration: URIs, headers, methods, responses, auth, timeouts, retries, and connection management; practicing JDK HttpClient, Spring RestClient/WebClient, error handling, observability, and testing abnormal networks. This lesson focuses on **Too many open files, socket growth, and response body leaks**.

Practice scope uses **Java 21**, **Spring Framework 6.1 / Spring Boot 3.3**, **JDK HttpClient**, **Apache HttpClient 5**, **RestClient/RestTemplate**, **WebClient/Reactor Netty**, Linux containers, and Windows diagnostics.

**Expected outcomes:** Read FD/socket exhaustion symptoms, separate socket leaks from `TIME_WAIT`/churn, prove response bodies are pinning resources, isolate the right pool/transport, mitigate safely during incidents, and add tests/metrics preventing recurrence. Numbers, process names, and commands in examples are illustrative; match them to your deployed OS/runtime.

## 1. Understanding “Too Many Open Files” Properly

In Linux/Unix, every process maintains a **file descriptor (FD)** table. An FD is an integer referencing an open resource: regular files, sockets, pipes, event descriptors, epoll instances, and various kernel objects. Each JVM HTTP TCP socket also consumes one FD in the process.

Common errors:

| Error/symptom | Typical meaning |
|---|---|
| `EMFILE: Too many open files` | Process hit the soft/hard FD limit enforced on it |
| `ENFILE: File table overflow` | Kernel-wide file table resource limit exhausted (Linux) |
| `SocketException: Too many open files` | Socket creation/accept/open could not allocate an FD; exact wording varies by OS/JDK |
| `BindException: Address already in use` | Local address/port conflict; does not equal FD exhaustion |
| `SocketTimeoutException` | Timeout in one phase; does not alone prove an FD leak |
| Pool acquire timeout | Waiting too long for a connection/stream slot in the pool |
| Rising `CLOSE_WAIT` | Peer closed, local side has not completed close |
| Rising `TIME_WAIT` | Post-close TCP cleanup state; does not automatically mean the process still holds FDs |

**Never assume every “too many open files” comes from the HTTP client.** A JVM can open too many log files, temporary files, database sockets, message broker connections, metrics exporters, or file watchers. Compare total process FD count against socket counts and FD types.

### 1.1. Per-Process Limits and System-Wide Limits Differ

Linux enforces distinct limit layers:

- `RLIMIT_NOFILE`: soft/hard FD limit per process; shell `ulimit -n` reflects the shell's limit, whereas service managers/containers can configure different limits.
- `fs.file-max`: kernel-level file handle cap.
- `/proc/sys/fs/file-nr`: system-wide file handle status.
- Container runtime/systemd: can inject dedicated limits into processes/pods.
- Kubernetes: containers typically inherit resource/process limits from runtime/node; inspect **inside the container**, never guess from a host shell.

A process can hit `RLIMIT_NOFILE` while the node has plenty of file handles; conversely, the kernel-wide table can run dry before any single process hits its own limit.

### 1.2. Why Does Restarting Temporarily Clear the Errors?

Restarting closes file descriptors/sockets owned by the old process, freeing memory and pool state. Yet restarting **does not fix the leak**. If every request drops a body stream unclosed, FD counts climb again with traffic post-restart. Frequent restarts also spike connection churn/TLS handshakes and overload upstreams.

## 2. FD, Socket, TCP Connection, and HTTP Connection Are Not the Same Concept

| Concept | What is it? | Where is it counted? |
|---|---|---|
| FD | Process handle to a kernel object | `/proc/<pid>/fd`, process handle tools |
| Socket | Kernel endpoint for network I/O | OS socket tables |
| TCP connection | Two-ended IP:port/protocol TCP flow | `ss`, `netstat`, network telemetry |
| HTTP/1.1 connection | Sequential HTTP exchanges on a persistent TCP connection | Client/server pool metrics + wire evidence |
| HTTP/2 connection | TCP+TLS connection carrying multiple streams | Connector/H2 metrics |
| HTTP request | One HTTP exchange | HTTP client observations |
| Response body stream | Unconsumed payload bytes | Body/stream lifecycle, pool state |

An open TCP connection inside a process usually holds a socket FD. However, **`TIME_WAIT`** is a post-close kernel TCP state; the process's file descriptor may already be closed. Therefore:

- Many FDs + many `ESTABLISHED`/`CLOSE_WAIT` sockets: app is likely holding connections.
- Many `TIME_WAIT` yet low FD count: likely connection churn, not a direct FD leak.
- High FD count yet few TCP sockets: look for files, pipes, eventpoll, unix sockets, and other resources.
- High pool leased yet steady OS socket count: response/body may be holding a logical lease or pool accounting differs.
- Many H2 streams on one TCP socket: low socket count does not mean low in-flight requests.

### 2.1. One Request Does Not Necessarily Create One TCP Connection

Under HTTP/1.1 keep-alive, many exchanges can reuse one TCP/TLS connection once bodies are consumed/closed and peer/pool allow. Under HTTP/2, many concurrent streams multiplex onto one connection. If code creates a client/pool per request or leaves bodies unreleased, reuse drops and socket counts climb.

### 2.2. Pool Leases Differ from OS FDs

A connection pool normally tracks leased/in-use, available/idle, pending acquisitions, and closed/expired connections. OS FD counts include socket descriptors plus everything else. One leased connection might be an HTTP/2 stream lease rather than a standalone TCP socket. Use **both pool stats and OS metrics** during investigations.

## 3. Critical TCP States When Hunting Socket Leaks

| TCP state | General meaning | Clues to check |
|---|---|---|
| `ESTABLISHED` | Open TCP connection | Count, remote endpoint, pool ownership |
| `CLOSE_WAIT` | Peer sent FIN; local side hasn't closed | Strongly suspect missing app/body/stream cleanup |
| `TIME_WAIT` | Active closer waiting TCP cleanup | Connection churn/short-lived connections |
| `SYN_SENT` | Opening TCP | DNS/route/firewall/remote accept/connect storm |
| `FIN_WAIT_1/2` | Waiting on close handshake | Incomplete peer/network close |
| `LAST_ACK` | Waiting on ACK for final FIN | Network/peer behavior |
| `LISTEN` | Server accept socket | Not an outbound client connection |

**Sustained rising `CLOSE_WAIT`** is a strong signal to check whether the app closes bodies/sockets after peers close; verify ownership, transport logs, and age. **Rising `TIME_WAIT`** can be normal under heavy short-lived TCP connections, especially when the client closes actively; it does not prove the JVM holds FDs.

### 3.1. Separate Count from Connection Age

A snapshot showing `ESTABLISHED=500` does not prove 500 connections are leaked. That could be legitimate concurrency. Inspect:

- Connection age: how long have connections stayed alive?
- State trend: climbing monotonically or rising/falling with traffic?
- Per-origin distribution: Inventory, Pricing, or Payment?
- Local/remote ports: many connections to one endpoint or many destinations?
- FD ownership: do socket inodes appear in `/proc/<pid>/fd`?
- Pool leased/idle/pending: what does the pool think of those connections?
- In-flight requests/body consumption: which requests remain unfinished?

### 3.2. One Snapshot Does Not Prove a Leak

A leak means **resources are not released per expected lifecycle**, not just “high count.” Compare snapshots over time alongside traffic rate and workload; if FDs/active sockets climb continuously without dropping after requests finish/idle timeout, that is solid evidence to investigate.

## 4. How Response Body Leaks Form

An HTTP client receives response headers and a body. In many client engines, a connection returns to the pool only once the response body is consumed or properly released. If an application reads status/headers and ignores the body, the stream can pin the connection/FD, driving leased counts up until the pool starves.

### 4.1. HTTP/1.1: Unconsumed Bodies Block Reuse

Buggy JDK HttpClient example:

```java
HttpResponse<InputStream> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofInputStream());

if (response.statusCode() == 404) {
    return Optional.empty(); // BUG: body stream never closed
}
```

A 404 response can still carry an error body. Returning early without closing holds stream/socket resources. Minimal fix:

```java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() == 404) {
        return Optional.empty();
    }
    byte[] bytes = body.readNBytes(MAX_BYTES + 1);
    if (bytes.length > MAX_BYTES) {
        throw new IOException("BODY_TOO_LARGE");
    }
    return decode(bytes);
}
```

Here `MAX_BYTES` and `decode(bytes)` are app-defined bounds/helpers. Closing the stream frees resources; if the body was not fully drained, the connection may be discarded from reuse depending on transport/protocol. For maximum reuse, consume bodies sensibly and boundedly.

### 4.2. Reading Status Does Not Mean Consuming the Response

Some response handlers read the full body before `send()` returns; handlers like `ofInputStream()` return a stream for the caller to read afterward. Never infer lifecycle from `HttpResponse.statusCode()`; check which `BodyHandler`/`BodySubscriber` is active.

### 4.3. Error Paths Are Where Leaks Hide Most

Commonly missed branches:

- 404 → immediate empty return.
- 429 → throwing exception before draining/closing body.
- 503 → retrying without releasing the first attempt's body.
- JSON decoder throwing mid-stream.
- Caller cancellation/timeout.
- Logging interceptor reading partway and leaving unclosed.
- Oversized body rejected before stream cleanup.
- `exchangeToMono` callback returning a `Mono` without consuming/releasing the response.
- Streaming file download abandoned when caller cancels.

**Every response path must have a clear owner** responsible for consuming or releasing the body, even when deserialization/validation fails.

## 5. How a Response Body Leak Differs from Other Connection Leaks

| Signal | Response body leak | Other connection leak |
|---|---|---|
| Pool leased/in-use | Climbs, fails to drop post-response | May climb |
| Pending acquire | Climbs once pool runs out of capacity | May climb |
| Body bytes consumed | Often low/unfinished | May be fully consumed |
| `CLOSE_WAIT` | May climb if peer closes | May not |
| TCP `ESTABLISHED` | May climb | May climb |
| Thread dumps | Often waiting on body/read/caller | Can appear anywhere |
| JDK `InputStream` | Unclosed stream | May leak another client/socket |
| File descriptors | Socket FDs may climb | Can also climb |
| Root cause | Response lifecycle missing cleanup | Wrong client/pool/socket ownership |

**A full connection pool alone does not prove a response body leak.** Responses could legitimately be slow, concurrency may exceed pool size, servers may lag, pools may be undersized, or bulkhead queues long. Correlate request age, body state, and pool stats.

### 5.1. Missing Body Consumption Differs from Legitimate Backpressure

A slow `Flux<DataBuffer>` where the subscriber actively consumes and requests via backpressure is a **live working stream**. It holds a connection long, yet is not a leak if its lifecycle is bounded and completes/cancels cleanly. A leak is a stream with no consumer/cleanup, left pinned after the logical operation gave up.

### 5.2. GC Does Not Guarantee Timely Socket Closure

Never rely on the garbage collector to free network resources. Objects remain reachable through futures/callbacks/collections; even when unreachable, finalization/cleanup is non-deterministic. Use try-with-resources, `finally`, reactive cleanup operators, and explicit lifecycle owners.

## 6. Hypothesis-Driven Investigation: Do Not Raise ulimit Immediately

When alerted, form competing hypotheses:

1. **FD leak in the JVM:** FD count climbs steadily; sockets/files do not drop.
2. **Connection churn:** high new connections/sec, `TIME_WAIT` climbs, active FDs do not grow infinitely.
3. **Pool saturation:** leased hits max, pending climbs, yet FD count stays steady near pool capacity.
4. **Upstream slowness:** response headers/bodies are slow; leases stay held longer yet eventually drop.
5. **Concurrency burst:** sockets surge with traffic then drop once the burst passes.
6. **Non-HTTP leak:** logs/file watchers/pipes/DB descriptors climb.
7. **OS/container limit:** soft/hard limits lower than expected or system-wide file table nears exhaustion.

Never apply mitigations before capturing minimum evidence: PID, FD count, FD limits, TCP state counts, pool stats, traffic/in-flight rates, error rates, and onset timestamp.

## 7. Linux Diagnostics: Process FDs, Limits, and File Types

### 7.1. Checking Actual Limits of the Running JVM Process

```bash
PID=12345

cat /proc/$PID/limits | grep -i "open files"
ls -1 /proc/$PID/fd | wc -l
ulimit -n
```

- `/proc/$PID/limits` shows the limits of the **running process**, far more reliable than opening a fresh shell.
- `/proc/$PID/fd` lists all FDs currently held by the process.
- `ulimit -n` in your current terminal does not necessarily match the service/pod.
- `PID=12345` is a placeholder; replace with the real PID in an authorized environment.

### 7.2. Seeing What Types of Resources FDs Point To

```bash
PID=12345
ls -l /proc/$PID/fd
```

Symlinks reveal:

- `socket:[inode]`: network/unix socket.
- `pipe:[inode]`: pipe.
- `anon_inode:[eventpoll]`: eventpoll/epoll-related descriptor.
- Paths to logs, configs, temp files, or jars/resources.

A JVM naturally opens multiple epoll/event descriptors; what matters is **trend, ownership, and baseline**. Never paste full paths into public incident tickets if they contain sensitive data.

### 7.3. Using lsof When Installed

```bash
lsof -nP -p "$PID"
lsof -nP -p "$PID" | grep TCP
lsof -nP -p "$PID" | wc -l
```

`lsof` separates TCP sockets, files, pipes, and unix sockets. It carries overhead on processes with huge FD counts; use controlledly during incidents and store outputs securely.

### 7.4. Counting Sockets by TCP State

```bash
ss -tanp
ss -tan state established
ss -tan state close-wait
ss -tan state time-wait
ss -s
```

`ss -tanp` inspects TCP sockets; process ownership may require elevated privileges. Some `TIME_WAIT` entries have no PID because their FDs are already closed. Never sum all TCP states and equate them to open process FDs.

### 7.5. Comparing Against System-Wide File Tables

```bash
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
```

`file-nr` reports kernel allocated/unused/max file handles per kernel version semantics; check docs for your kernel. If a process hits `RLIMIT_NOFILE` while `file-nr` is far from max, it is per-process. If the kernel-wide table runs out, multiple processes suffer.

### 7.6. Observing Trends Over Time

Take periodic snapshots (e.g., every 30–60 seconds) alongside PID/uptime/traffic:

```bash
date -Is
ls -1 /proc/$PID/fd | wc -l
ss -s
grep -i "open files" /proc/$PID/limits
```

Record timestamps, deployment version, requests/s, and pool metrics. A process restart changes PID; track instance identity rather than stitching old/new PID series together by mistake.

## 8. Windows Diagnostics: Process Handles and TCP Connections

Windows does not expose `/proc/<pid>/fd` like Linux. Java sockets map to OS handles; separate **process handle count** from TCP connection states.

### 8.1. Finding Processes and Basic Handle Counts

```powershell
Get-Process -Id 12345 |
    Select-Object Id, ProcessName, HandleCount, Threads, WorkingSet64
```

`HandleCount` covers all process handles (not just TCP sockets), so growth alone does not prove an HTTP leak. Use approved handle-inspection tools if you need per-handle breakdowns.

### 8.2. Viewing TCP Connections by PID

```powershell
Get-NetTCPConnection -OwningProcess 12345 |
    Group-Object State |
    Select-Object Name, Count

Get-NetTCPConnection -OwningProcess 12345 |
    Sort-Object State, RemoteAddress, RemotePort
```

These commands group `Established`/`TimeWait`/`CloseWait`/`SynSent` depending on OS state. Permissions and Windows versions affect output.

### 8.3. netstat and PID

```powershell
netstat -ano
netstat -ano | findstr 12345
```

Match PIDs to processes. `TIME_WAIT` often lacks active process handle ownership; `netstat` shows TCP state, not process handle counts.

### 8.4. Sysinternals Handle When Needed

Microsoft Sysinternals `handle.exe` lists process handles, including socket-related handles depending on provider/permissions. Use IT-approved downloads with required privileges, avoiding exposing sensitive handle/path info. Never install unapproved tools on production mid-incident.

### 8.5. Do Not Apply Linux ulimit Mental Models to Windows

Windows uses different socket/handle/resource limits; `ulimit -n`, `/proc`, and `fs.file-max` do not apply. Check process handle trends, TCP states, ephemeral port exhaustion, Winsock errors, and app connection pool metrics. Never edit TCP port registry settings from old blog posts before confirming actual ephemeral port exhaustion.

## 9. Containers, systemd, and Kubernetes: Where Is the Real Limit?

### 9.1. systemd Services

`LimitNOFILE=` in unit files sets soft/hard limits for JVM services. Check:

```bash
systemctl show order-service -p LimitNOFILE
systemctl cat order-service
cat /proc/12345/limits
```

`systemctl show` reports unit config; `/proc/<pid>/limits` reports the runtime value. Updating units requires restarting the service per change process; raising the limit **does not close leaked FDs**.

### 9.2. Docker/Container Runtimes

Inside containers, inspect:

```bash
cat /proc/1/limits
ls -1 /proc/1/fd | wc -l
```

PID 1 is not always the Java process if an init/supervisor wrapper runs; find the real JVM PID. Containers inherit per-process limits passed by the runtime from the host; host shell `ulimit` does not prove container limits.

### 9.3. Kubernetes Pods

- Check FD limits inside the container.
- Find the real JVM PID, not just PID 1.
- Check pod restart counts, container image/deployment version, and node pressure.
- Check CPU/memory resource limits; CPU throttling can slow body processing and hold connections longer.
- Check sidecars/service mesh proxies, which maintain separate FD/socket counts.
- Check per-container metrics; pod traffic may traverse Envoy/sidecar rather than direct JVM sockets.
- Check node-level file tables/network conntrack if suspecting system-wide exhaustion.

### 9.4. Raising FD Limits Is Valid Only After Capacity Review

Raise limits sensibly when baseline concurrency/connection architecture genuinely needs more FDs and the node/container has capacity. Sum FD budgets across sockets + logs + pipes + DB + telemetry + runtime; multiply by replicas and check node ceilings. Never set `nofile` to infinity as a leak workaround.

## 10. Java 21 JDK HttpClient: Response Body Handlers and Lifecycles

JDK `HttpClient` manages connections internally; the chosen `BodyHandler` dictates how response bodies are delivered. Some handlers consume the body before `send` returns; `ofInputStream` hands reading/closing responsibility to the caller.

### 10.1. Safe When You Need a JSON String

```java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

if (response.statusCode() == 404) {
    return Optional.empty();
}

if (response.statusCode() >= 400) {
    throw new UpstreamHttpFailure(
            response.statusCode(), response.body());
}

return Optional.of(mapper.readValue(
        response.body(), OrderDto.class));
```

The body is read into a `String` by the handler before `send` returns. Still enforce **response size bounds** to prevent huge payloads; `ofString` is not bounded streaming.

### 10.2. Safe When Using InputStream

```java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() == 404) {
        return Optional.empty();
    }

    byte[] bytes = body.readNBytes(MAX_BODY_BYTES + 1);
    if (bytes.length > MAX_BODY_BYTES) {
        throw new ResponseTooLargeException();
    }

    if (body.read() != -1) {
        throw new ResponseTooLargeException();
    }

    return Optional.of(mapper.readValue(bytes, OrderDto.class));
}
```

`MAX_BODY_BYTES` is a validated positive cap; `ResponseTooLargeException` is an app exception. Reading one extra byte detects overflow, and try-with-resources ensures body closure even when decoding throws. For file streaming, copy into a quota/deadline-bounded sink rather than buffering all bytes on heap.

### 10.3. Async Body Streams Also Need an Owner

```java
CompletableFuture<HttpResponse<InputStream>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofInputStream());

return future.thenApply(response -> {
    try (InputStream body = response.body()) {
        if (response.statusCode() != 200) {
            throw new UpstreamHttpFailure(
                    response.statusCode());
        }
        return decodeBounded(body);
    } catch (IOException ex) {
        throw new CompletionException(ex);
    }
});
```

Never abandon the future or body. If the caller cancels, ensure clear ownership closes the stream if headers already arrived; canceling a `CompletableFuture` does not guarantee immediate release of all downstream resources. Build abstractions with explicit ownership and test both cancel-before-response and cancel-after-headers.

### 10.4. Closing HttpClient per Lifecycle

Java 21 `HttpClient` supports lifecycle shutdown/close. For an application singleton, instantiate at startup and close in shutdown hooks/container lifecycles. Never create/close a client per request; that kills reuse and drives socket/TLS churn. If maintaining multiple clients for distinct TLS identities, cap their count and close each properly.

**Note:** JDK `HttpClient` lacks universal public leased/idle pool metrics like HC5. Combine HTTP observations, process FD/TCP metrics, and controlled diagnostics without assuming built-in pool meters exist.

## 11. Apache HttpClient 5: Consume Entities So Connections Return to the Pool

In Apache HC5 classic clients, response entities are stream-backed resources. A clean pattern uses `HttpClientResponseHandler` so the library manages response lifecycle; the handler reads or discards the body before returning.

### 11.1. Prefer ResponseHandler for Synchronous Requests

```java
import java.nio.charset.StandardCharsets;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.HttpClientResponseHandler;
import org.apache.hc.core5.http.io.entity.EntityUtils;

HttpClientResponseHandler<String> handler = response -> {
    int status = response.getCode();
    HttpEntity entity = response.getEntity();

    String body = entity == null
            ? ""
            : EntityUtils.toString(
                    entity, StandardCharsets.UTF_8);

    if (status == 404) {
        return "";
    }
    if (status >= 400) {
        throw new UpstreamHttpFailure(status, body);
    }
    return body;
};

String json = apacheClient.execute(
        new HttpGet("https://inventory.partner.example/v1/stock"),
        handler);
```

`ResponseHandler` confines response/entity processing to the callback while the client enforces cleanup/release per contract. In production, bound body sizes; `EntityUtils.toString` reads everything and suits only controlled small responses.

### 11.2. If Using CloseableHttpResponse Directly

```java
try (CloseableHttpResponse response =
        apacheClient.execute(request)) {

    int status = response.getCode();
    HttpEntity entity = response.getEntity();

    if (entity != null) {
        EntityUtils.consume(entity);
    }

    return classify(status);
}
```

Closing the response guarantees cleanup, yet if the entity was not fully consumed, the connection may not be reused and the client may discard it. Never store `CloseableHttpResponse` in fields/collections or return it outside without an explicit ownership/close contract.

### 11.3. Pool Stats: Leased, Available, Pending, Max

With `PoolingHttpClientConnectionManager`, inspect:

```java
PoolStats total = manager.getTotalStats();
PoolStats inventory = manager.getStats(
        new HttpRoute(
            new HttpHost("https", "inventory.partner.example", 443)));

log.info(
    "leased={}, available={}, pending={}, max={}",
    total.getLeased(),
    total.getAvailable(),
    total.getPending(),
    total.getMax());
```

This snippet is illustrative; adjust imports/types per HC5 version, and ensure `HttpRoute` matches the client's exact scheme/host/port. Pool stats are not OS FD counts: proxy routes/TLS layering and HTTP/2 streams alter semantics.

### 11.4. Connection Manager/Client Lifecycle

- One connection manager and client with clear ownership (Spring bean/app lifecycle).
- Never build a new pool per service method.
- Close client/manager on shutdown.
- Configure idle/expired eviction policies without making timeouts so short they trigger churn.
- Bound `maxConnTotal` and `maxConnPerRoute` per capacity/quotas, never unlimited.
- Bound pending acquires with timeouts and alerts.
- Ensure every response body path consumes or releases, especially exceptions/retries.

## 12. Spring RestClient/RestTemplate: Bodies Managed via Message Converters

With `RestClient.retrieve().body(...)`, Spring reads bodies via message converters during deserialization. When only status/headers are needed, use bodiless response APIs instead of opening raw streams and abandoning them.

### 12.1. Deserialize DTOs With Concrete Types

```java
OrderDto order = restClient.get()
        .uri("/v1/orders/{id}", id)
        .retrieve()
        .body(OrderDto.class);
```

The message converter reads the body and builds the DTO. For generic responses, use `ParameterizedTypeReference<T>` as covered in JSON contract lessons, not raw classes. On mapping failures, the framework still manages response lifecycles; never retain underlying body streams inside DTOs/callbacks.

### 12.2. Need Only Status/Headers: Bodiless Entity

```java
ResponseEntity<Void> result = restClient.get()
        .uri("/v1/health")
        .retrieve()
        .toBodilessEntity();

HttpStatusCode status = result.getStatusCode();
```

This expresses no body is required at the RestClient layer; Spring handles response cleanup. For custom `exchange` callbacks, callers must read/close responses inside the callback and never return `InputStream`/`ClientHttpResponse` outside the lifecycle.

### 12.3. RestTemplate exchange/execute

With `RestTemplate`, use `getForObject`/`exchange` returning DTOs so converters consume bodies. When using `ResponseExtractor`/`ClientHttpResponse` directly, ensure streams close. Test 404/429/503 because custom error handlers/interceptors can read bodies and forget to close responses.

### 12.4. Interceptors Reading Bodies Can Leak or Strip Payloads

A logging interceptor reading response bodies once can leave downstream converters seeing empty bodies, or misuse buffering wrappers. Never log bodies by default. When diagnostics truly require it, bound bytes, redact secrets/PII, use bounded buffering wrappers, and verify who consumes/closes the body.

## 13. WebClient/Reactor Netty: Consume or Release Every ClientResponse

In reactive WebClient, bodies are publishers. `retrieve().bodyToMono(...)` and `bodyToFlux(...)` consume bodies via decoders. With `exchangeToMono`/`exchangeToFlux`, callbacks must handle bodies explicitly.

### 13.1. Safe Pattern: Map Body to DTO

```java
Mono<OrderDto> result = webClient.get()
        .uri("/v1/orders/{id}", id)
        .retrieve()
        .bodyToMono(OrderDto.class);
```

Callers subscribe to this publisher; without subscription, no exchange occurs. Upon completion, decoders consume the response body per lifecycle. Never cache or retain a `ClientResponse` long-term in fields.

### 13.2. Special Statuses: Release Body When Not Decoding

```java
Mono<Optional<OrderDto>> result = webClient.get()
        .uri("/v1/orders/{id}", id)
        .exchangeToMono(response -> {
            if (response.statusCode().value() == 404) {
                return response.releaseBody()
                        .thenReturn(Optional.empty());
            }

            if (response.statusCode().isError()) {
                return response.createException()
                        .flatMap(Mono::error);
            }

            return response.bodyToMono(OrderDto.class)
                    .map(Optional::of);
        });
```

`releaseBody()` explicitly discards/releases when 404 payloads are unwanted. `createException()` reads error responses per Spring WebClient rules to construct exceptions; if parsing error bodies yourself, consume once with size bounds. Never call `bodyToMono()` twice on the same response body.

### 13.3. Raw DataBuffer: Explicit Release Responsibility

When consuming `Flux<DataBuffer>` directly, consume/release per lifecycle; handle unconsumed buffers on discard/cancel. One pattern to verify across operator chains:

```java
Flux<DataBuffer> body = response.bodyToFlux(DataBuffer.class)
        .doOnDiscard(
                DataBuffer.class,
                DataBufferUtils::release);
```

This is only **part** of a lifecycle policy and does not replace consumers reading/releasing each received buffer. When reading buffers manually, call `DataBufferUtils.release(buffer)` in `finally` or operators with clear ownership. Test cancellations, errors, and operator discards to avoid direct memory leaks.

### 13.4. Do Not Abuse block()/subscribe() to “Release”

Calling `subscribe()` in services to discard results breaks structured cancellation/error propagation; calling `block()` on event loops blocks I/O. Return publishers to callers or bridge to bounded blocking boundaries with owners/deadlines. Leaks often happen when code builds unconsumed publishers or unmanaged side subscriptions.

### 13.5. Reactor Netty ConnectionProvider Metrics

`ConnectionProvider` emits metrics when configured; track active/idle/pending connections, pending acquire times, max connections, and lifecycles. Exact meter names/fields vary by Reactor Netty version and metrics setup; inspect actual exporters rather than hardcoding names across versions. Dispose providers at app shutdown, never per request.

## 14. Body Cleanup Across Retries, Timeouts, and Cancellations

### 14.1. Retries Must Start Only After Releasing the Prior Attempt's Response

Buggy logic:

```java
try {
    HttpResponse<InputStream> response = send();
    if (response.statusCode() == 503) {
        return retry(); // BUG if body stays unclosed
    }
} catch (IOException ex) {
    return retry();
}
```

Fix by consuming/releasing the response inside a bounded scope before deciding to retry:

```java
int status;
try (InputStream body = response.body()) {
    status = response.statusCode();
    if (status == 503) {
        discardBoundedOrClose(body);
    } else {
        return decode(body);
    }
}
if (status == 503 && retryPolicy.mayRetry()) {
    return retry();
}
throw new UpstreamHttpFailure(status);
```

`discardBoundedOrClose` and `retryPolicy` are application logic. Never drain massive error bodies endlessly; close after a byte cap and accept non-reuse of the connection when needed.

### 14.2. Timeouts Do Not Guarantee Bodies Were Closed

A caller timeout can fire while transport still reads responses or futures finish late. Ensure cancellation propagates to HTTP exchanges and response body cleanup has a clear owner. With blocking JDK `send`, handle interruption properly; with async/reactive, test both cancel-before-headers and cancel-after-headers.

### 14.3. Cancellation Differs from Remote Operation Rollback

Closing sockets/canceling requests does not undo server-side POST commits. For Payments, timeouts after body send leave outcomes unknown. Body/connection cleanup is a local duty; reconciling side effects is a distinct business workflow.

### 14.4. Error Logging Must Not Retain Response Bodies

Never retain full response objects/error bodies long-term inside exceptions/metrics contexts. Keep status, bounded redacted error codes/previews, and safe correlation metadata; release bodies early. Never log Authorization, Cookie, tokens, PII, or full binary bodies.

## 15. Minimum Metrics to Detect FD/Socket Leaks

Do not wait until FDs hit zero to start observing. Track trends and correlations across process, TCP, HTTP pools, and app operations.

| Metric | Unit | Interpretation |
|---|---|---|
| Process open FDs/handles | count | Resources held by the process |
| Soft/hard FD limits | count | Process open ceiling |
| System file handles | count/ratio | Kernel-wide pressure |
| TCP sockets by state | count | `ESTABLISHED`/`CLOSE_WAIT`/`TIME_WAIT`/`SYN_SENT` |
| New TCP connections | connections/s | Connection churn |
| Active/idle/pending pool | count | Pool utilization/queueing |
| Leased connection age | seconds | Connections/requests held too long |
| Pool acquire duration | seconds | Waiting for slots/connections |
| In-flight HTTP requests | count | Unfinished work |
| Response body bytes consumed | bytes | Payload read |
| Response body completion/cancel | count | Lifecycle outcomes |
| HTTP requests/errors/timeouts | req/s, ratio | Downstream behavior |
| Retry attempts/backoff | count/seconds | Amplification |
| JVM threads/heap/direct memory | count/bytes | Resource pressure |
| GC pauses/CPU throttling | seconds/% | Slow processing extending leases |

**Not all transports expose identical metrics or meter names.** Apache HC5 exposes `PoolStats`; Reactor Netty exposes `ConnectionProvider` metrics when enabled; JDK `HttpClient` has no unified public pool metrics suite. Document sources/versions and measurement boundaries per metric.

### 15.1. Computing FD Utilization Ratio

\[
FD\_utilization=\frac{FD\_open}{FD\_soft\_limit}
\]

For example, 7,200 FDs / 8,192 soft limit ≈ 87.9%. That merits investigation, though alert thresholds should match baseline/burst headroom. Never wait for 100% to alert.

### 15.2. Growth Slope Differs from High Count

- High FD count steady around pool capacity: can be legitimate.
- FD count climbing steadily under flat traffic while requests finish: suspect leak.
- `TIME_WAIT` climbing alongside new TCP connections/s: suspect connection churn.
- `CLOSE_WAIT` climbing with request error paths: inspect response/stream cleanup.
- Pool `leased=max`, pending climbing, FD count flat: suspect pool saturation/body holds.
- High FD count with low socket count: inspect files/pipes/event descriptors.

### 15.3. Correlate Within the Exact Same Instance

Compare FD counts, pool stats, TCP states, HTTP rates, and GC within the **same process/container and time window**. Cluster-wide averages can mask one leaking pod among healthy siblings. Keep instance labels bounded; never create labels per socket ID or request ID.

### 15.4. Suggested Alerts

- FD utilization > 80% sustained or jumping sharply over baseline.
- Continuous positive FD slope after traffic returns to normal.
- `CLOSE_WAIT` climbing without dropping over time.
- Pool leased pinned at max while pending acquires breach thresholds.
- Connection creation rate disproportionately higher than HTTP request rate.
- Concurrent spikes in HTTP request timeouts/pool acquire timeouts.
- Container restarts/OOM/FD exhaustion events.
- Abnormal growth in JDK direct memory/Netty pooled buffers.

Tune thresholds to limits, peak concurrency, and pool configs; values above are suggestions, not universal production defaults.

## 16. Transport-Specific Connection Pool Diagnostics

### 16.1. Apache HC5 PoolStats

With an application-exposed connection manager, register:

```java
metrics.gauge(
        "outbound.http.pool.leased",
        Tags.of("downstream", "inventory"),
        manager,
        m -> m.getTotalStats().getLeased());

metrics.gauge(
        "outbound.http.pool.available",
        Tags.of("downstream", "inventory"),
        manager,
        m -> m.getTotalStats().getAvailable());

metrics.gauge(
        "outbound.http.pool.pending",
        Tags.of("downstream", "inventory"),
        manager,
        m -> m.getTotalStats().getPending());
```

This illustrates Micrometer usage; **never register a new gauge per poll**. Register gauges once against an object/reference with stable lifecycle, verifying `PoolStats` is fetched freshly from the manager per scrape (e.g., via custom `MeterBinder`/dynamic supplier). Holding an immutable snapshot object measures stale values forever; production code must query live stats.

### 16.2. Reactor Netty

Enable `ConnectionProvider` metrics where supported and check real meter names in your registry/exporter. Track active, idle, pending, max connections, and acquire times. Also monitor direct memory/buffer pressure when managing `DataBuffer`s manually.

Never inspect private fields via reflection to “count sockets” in production. Use the locked version's public metrics APIs; where absent, rely on OS telemetry and controlled tests.

### 16.3. JDK HttpClient

For JDK clients, measure at application boundaries:

- Requests started/completed/canceled.
- In-flight calls.
- Body streams opened/closed.
- Response bytes consumed.
- Connections/TCP states via OS telemetry.
- New TCP/handshake evidence in tests/diagnostics when needed.

Never assume a built-in active pool meter exists across all JDK runtimes.

### 16.4. Connection Pools and FD Budgets

Under HTTP/1.1, total socket capacity approximates total pool connections across routes/proxies plus DB/telemetry/other sockets and non-socket FDs. Under HTTP/2, streams outnumber sockets; do not rely solely on `maxConnections` as a concurrent request cap. Add per-downstream bulkheads/concurrency caps.

## 17. Incident Response: First 15 Minutes When FDs Near Exhaustion

The first priority is **protecting service availability and data integrity** while preserving enough evidence to isolate root cause.

### 17.1. Immediate Triage

1. Identify affected service/pod/process, deployment version, and start time.
2. Check exact error: `EMFILE`/`ENFILE`, `SocketException`, pool acquire timeout, connection refused, or read timeout.
3. Capture FD/handle counts, soft/hard limits, and TCP states.
4. Capture pool leased/available/pending, in-flight operations, requests/s, and retries.
5. Compare against a healthy replica under similar traffic.
6. Identify which dependency drives socket/FD growth; avoid cluster-wide restarts.
7. Check node-level FD/conntrack pressure and sidecars/service meshes.
8. Record incident timeline and redacted command outputs; never log credentials/bodies.

### 17.2. Evidence-Driven Mitigation

| Evidence | Appropriate mitigation | Avoid doing |
|---|---|---|
| Response bodies unclosed on error paths | Rollback/fix code; throttle traffic safely; canary restart if needed | Only raising `ulimit` |
| Pool pending rising, leased=max, no leak | Lower concurrency/queues, inspect response latency; tune pool | Unlimited pool |
| High connection churn/`TIME_WAIT` | Reuse clients, align keep-alive/idle policies | Randomly shrinking TCP safety timers |
| Rising `CLOSE_WAIT` sockets | Find owner/stream lifecycle; release bodies; canary restart post-evidence | Tweaking kernel `TIME_WAIT` |
| Non-HTTP files climbing | Check log rotation/file watchers/temp cleanup | Tweaking HTTP pools |
| Slow upstream driving in-flight up | Circuit breaker/bulkhead/deadline/load shed | Retrying harder |
| Kernel-wide file table exhausted | Platform capacity mitigation, node-level analysis | Only raising process soft limit |
| Container FD limit below baseline | Capacity review and bounded limit increase | Setting unlimited without monitoring |

When restarts are required to recover, capture evidence first if time/safety allows; restart **one canary/instance at a time**, monitoring traffic distribution and upstream capacity. Cluster-wide restarts trigger TLS/connection storms and overload partners.

### 17.3. Beware of Retries During Incidents

When sockets/FDs near exhaustion, retries add load, pending tasks, and connection attempts. Lowering retries or opening circuit breakers per policy protects downstreams. Still, do not strip retries blindly from critical resilient paths if a safe plan exists; tune based on idempotency, retry budgets, and deadlines. Never blindly replay side-effecting POSTs.

### 17.4. Capacity Headroom

Reserve headroom for logs, health probes, DB connections, metrics, shutdown hooks, and diagnostics. Once a process hits its limit, recovery steps like opening logs, running health checks, or attaching diagnostics also fail. Never set FD limits equal to max HTTP pool sizes; include all non-HTTP descriptors and burst margins.

## 18. Runbook: Finding Response Body Leaks by Correlation

1. Capture FD counts/limits and TCP states per process.
2. Capture pool leased/idle/pending per downstream.
3. Identify endpoints/methods/statuses/error paths leaving bodies unconsumed.
4. Compare completed HTTP responses against closed/consumed bodies.
5. Capture thread dumps and app traces to spot long-held streams.
6. Audit JDK `InputStream`, HC5 response/entity, Spring `ClientHttpResponse`, and WebClient `ClientResponse`/`DataBuffer`.
7. Audit cancellations/timeouts/decoder exceptions/error-logging interceptors.
8. Compare a healthy request path against an error path.
9. Reproduce cleanly in a controlled environment with a small pool and large-enough response bodies.
10. Add instrumentation/tests confirming body cleanup across success, error, timeout, and cancellation.
11. Roll out fixes via canary, watching FD slope, `CLOSE_WAIT`, pool pending, and retries.
12. Only after the leak stops, revisit capacity/limits if justified by baseline.

### 18.1. What to Look For in Thread Dumps

- Threads blocked reading response bodies/sockets.
- Blocking callers holding `InputStream` or `CloseableHttpResponse`.
- Async futures retaining references to responses/bodies.
- Reactor subscriptions failing to complete/cancel.
- App code calling `subscribe()` for side effects without keeping `Disposable`/lifecycle handles.
- Pool acquisition waiters blocked on leased connections.
- Interceptors/error handlers reading bodies and starving downstream converters.

A thread dump is a point-in-time snapshot; correlate with safe request/trace IDs and capture multiple snapshots. Never paste raw headers/bodies/tokens into tickets.

### 18.2. Heap Dumps Help, Yet Are Not Sole Proof

Heap dumps expose references to response streams, futures, buffers, or client instances; native/direct memory and OS FDs may not appear cleanly on heap. Dumps can hold PII/credentials and trigger pauses/disk usage; follow incident/privacy protocols.

## 19. Tests to Prevent Response Body Leaks and Socket Growth

### 19.1. Small Pool Tests Expose Leaks Fast

A strong test configures pool max=1 or 2, has the server return bodies on 404/503, and repeats calls. If error paths skip consuming/releasing bodies, the next request times out waiting on a lease. Never rely solely on random timings as oracles; assert request counts, pool stats, and eventual completion.

### 19.2. JDK InputStream Test

```java
@Test
void closesBodyOnNotFound() throws Exception {
    HttpResponse<InputStream> response = send404();

    try (InputStream body = response.body()) {
        assertEquals(404, response.statusCode());
        // Payload unneeded; try-with-resources still closes the stream.
    }

    assertEquals(0, openBodyStreams.get());
}
```

`send404()` and `openBodyStreams` are test fixtures/instrumentation. Tests should cover decode exceptions and timeouts/cancellations too, not just 404.

### 19.3. Apache HC5 Test

Use a local server returning a long 503 body followed by 200; the adapter consumes/discards bounded error bodies and retries per policy. Assert:

- Server receives expected request counts.
- HTTP 503 does not retain leased connections.
- Pool leased returns to baseline after completion.
- Pending acquisitions do not climb monotonically.
- Connections reuse cleanly when bodies are consumed and the server keeps alive.
- When bodies exceed caps, cleanup still finishes cleanly even if the socket is discarded.

### 19.4. WebClient Cancellation Test

Use a mock server sending headers followed by slow body chunks; subscribe, cancel mid-stream, and check:

- Client request/cancel lifecycle finishes as expected.
- `DataBuffer`s release/discard per lifecycle.
- Active/pending connections return to baseline after cleanup window.
- No unbounded direct memory growth.
- Follow-up requests still succeed.
- No orphaned side subscriptions created.

### 19.5. Comparing FD Snapshots Across Test Lifecycles

In dedicated Linux integration tests, check process FD counts before and after N requests once cleaned up/settled. Never assert exact absolute FD counts since JVM/test runners open descriptors independently. Assert **non-linear/non-monotonic growth** across batches alongside pool/HTTP counts. On Windows, use handle counts/TCP states similarly against baselines.

### 19.6. Multi-Batch Leak Slope Load Test

Run identical workloads across repeated batches:

| Round | Completed requests | Open FDs | Leased | Pending | CloseWait |
|---|---:|---:|---:|---:|---:|
| Baseline | 0 | 120 | 0 | 0 | 0 |
| Batch 1 | 1,000 | 125 | 0 | 0 | 0 |
| Batch 2 | 2,000 | 127 | 0 | 0 | 0 |
| Batch 3 | 3,000 | 128 | 0 | 0 | 0 |

Numbers are illustrative; baseline FDs fluctuate slightly. If FDs grow by hundreds every batch even after traffic/in-flight drops to zero, hunt the leak. Repeat batches in the same JVM and measure after settling; never call forced GC as proof of resource cleanup.

## 20. Application Architecture Safeguards

### 20.1. One Client/Pool Owner per Application Lifecycle

- Construct HTTP clients/connection managers/`ConnectionProvider`s via dependency injection or application factories.
- Reuse clients sharing origin/trust/proxy policies.
- Close clients/pools at shutdown lifecycle.
- Never create clients inside controllers/service methods per request.
- Separate pools when downstreams have different TLS identities, proxies, auth isolation, or priorities.
- Cap total/per-route connections, pending queues, and acquire timeouts.
- Enforce per-downstream bulkheads so one partner cannot starve the service.

### 20.2. Every Response Body Always Has One Owner

Simple review rule:

> Every response body must have exactly one owner responsible for consuming or releasing it across all success, error, timeout, and cancellation branches.

In blocking code, use try-with-resources. In Apache HC5, prefer `ResponseHandler` or proper response/entity closure. In RestClient, let converters/bodiless APIs manage bodies or close responses inside `exchange` callbacks. In WebClient, consume via decoders or explicit release; raw `DataBuffer`s need clear ownership/release. In JDK `InputStream`, close streams with try-with-resources.

### 20.3. Error Bodies Are Still Response Bodies

Error handlers must never read status and immediately throw. Pick one:

- Decode a byte-bounded error DTO.
- Consume/discard bounded body, then throw a typed exception.
- Close the body and accept discarding the connection if safe draining is impossible.

Never drain unbounded error bodies just to keep connections alive; memory/safety budgets outweigh reusing one socket.

### 20.4. Retries Must Clean Up Before Scheduling the Next Attempt

Design attempt wrappers so the response lifecycle closes before returning a retry decision. Never carry response objects/streams across attempts. Retry only when predicates allow, deadlines/budgets remain, and operations are idempotent/replay-safe. Avoid unbounded nested retry layers.

### 20.5. Concurrency Caps and Deadlines

Pool size alone is not a complete concurrency policy. Set:

- Max in-flight calls per downstream.
- Bounded pending queues or fail-fast.
- Pool acquire timeouts.
- Transport connect/response/body timeouts.
- Overall logical deadlines covering retries/backoff.
- Circuit breakers/load shedding when upstreams stall.
- Cancellation propagation and cleanup.

Never let thousands of tasks queue for leases while FDs/pools are saturated.

### 20.6. Logging/Observability Must Not Retain Resources

Interceptors/filters should not buffer entire bodies for logging. Record safe metadata: downstream, operation, status, error kind, elapsed time, body size, and permitted correlation references. Avoid storing raw bodies/headers in long-lived exceptions; redaction does not replace size bounding.

## 21. Example Spring Boot 3.3 Configuration with Managed Apache HC5 Pool Lifecycle

One wiring approach manages HC5 clients and request factories as Spring beans. This is a **configuration pattern**; check imports/bean shutdown behavior against your BOM-managed HC5/Spring versions.

```java
@Configuration
class InventoryHttpConfiguration {

    @Bean(destroyMethod = "close")
    PoolingHttpClientConnectionManager inventoryConnectionManager() {
        return PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(30)
                .build();
    }

    @Bean(destroyMethod = "close")
    CloseableHttpClient inventoryApacheClient(
            PoolingHttpClientConnectionManager manager) {
        return HttpClients.custom()
                .setConnectionManager(manager)
                .setConnectionManagerShared(true)
                .evictExpiredConnections()
                .evictIdleConnections(TimeValue.ofSeconds(45))
                .build();
    }

    @Bean
    RestClient inventoryRestClient(
            RestClient.Builder bootBuilder,
            CloseableHttpClient inventoryApacheClient) {

        var factory =
                new HttpComponentsClientHttpRequestFactory(
                        inventoryApacheClient);

        return bootBuilder.clone()
                .baseUrl("https://inventory.partner.example")
                .requestFactory(factory)
                .build();
    }
}
```

**Lifecycle note:** If a manager is shared across multiple clients, ensure clients do not accidentally close the shared manager prematurely; define explicit ownership/close order. Bean destruction must close clients first (or follow ownership semantics) so the manager is not disposed while clients still use it. Spring bean dependency graphs help, yet verify shutdown in tests. In production, you can expose the manager strictly via the client bean with one custom destroy method closing in exact order.

Do not copy 80/30/45 seconds as defaults. Size to traffic, per-route quotas, FD budgets, upstream keep-alive, and latency. When using Spring Boot's auto-configured builder, preserve needed customizers/`ObservationRegistry`.

## 22. Pool Stats Gauges: Read Fresh Snapshots per Scrape

A subtle instrumentation bug registers a Gauge using a one-time `PoolStats` snapshot:

```java
PoolStats snapshot = manager.getTotalStats();
Gauge.builder(
        "outbound.http.pool.leased",
        manager,
        m -> m.getTotalStats().getLeased())
    .register(registry);
```

Using a captured snapshot keeps reporting stale values forever instead of querying the manager. Pass the manager itself as the state object so suppliers read current stats:

```java
Gauge.builder(
        "outbound.http.pool.leased",
        manager,
        m -> m.getTotalStats().getLeased())
    .tag("downstream", "inventory")
    .register(registry);

Gauge.builder(
        "outbound.http.pool.pending",
        manager,
        m -> m.getTotalStats().getPending())
    .tag("downstream", "inventory")
    .register(registry);
```

Exact API overloads vary by Micrometer version; the semantic rule is: **gauge suppliers must read live stats at scrape time**, never capture an old `PoolStats` snapshot. Register meters once at startup, never per request/poll. Encapsulate in a custom `MeterBinder` if desired.

## 23. Capacity Planning: Estimating FD Budgets With Headroom

A straightforward budgeting model:

\[
FD_{\text{required}}
\approx
FD_{\text{HTTP sockets}}
+ FD_{\text{DB}}
+ FD_{\text{messaging}}
+ FD_{\text{logs/files}}
+ FD_{\text{pipes/telemetry/runtime}}
+ FD_{\text{headroom}}
\]

Example pod budget:

| Component | Estimated FDs |
|---|---:|
| Inventory HTTP connections | 80 |
| Pricing HTTP connections | 40 |
| Payment/mTLS connections | 20 |
| Database connections | 30 |
| Messaging connections | 12 |
| Logs, pipes, event loops, metrics, runtime | 90 |
| Headroom for bursts/diagnostics | 128 |
| **Total estimated budget** | **400** |

Illustrative example. Under HTTP/2, socket counts differ from stream counts; under service meshes, sidecars carry separate FDs; connection pools may open sockets to proxies/routes; DNS/metrics/log agents consume descriptors too. Recalculate per actual process/container.

### 23.1. Limits Must Exceed Average Budgets

If baseline uses 400 FDs and soft limit is 400, a burst or log rotation crashes the service. Set limits with headroom covering measured peaks, max configured pools, non-HTTP descriptors, and node/container capacity. Pair with alerts well below the hard limit.

### 23.2. Sockets and Ephemeral Ports

A process can stay under its FD limit yet hit ephemeral port exhaustion when opening massive numbers of outbound connections to the same destination tuple rapidly. Symptoms include connect failures/`EADDRNOTAVAIL`, surging `TIME_WAIT`, and port-range pressure. That differs from `EMFILE`; inspect source IP/port ranges, NAT/conntrack, and connection churn. Never tweak TCP registry/kernel timers by guesswork.

### 23.3. File Descriptor Limits Are Not Connection Pool Settings

Raising `RLIMIT_NOFILE` does not expand connection pool max connections. Raising pool max does not raise process FD limits. Plan both configurations together, knowing each serves a separate role. Combine with concurrency caps/bulkheads to protect upstreams and local resources.

## 24. Sample Incident Report: Recording Evidence Instead of Guesses

A solid postmortem entry:

```text
Service: order-service
Instance: pod/order-service-7d9c
Window: 10:10–10:28 UTC
Symptom: EMFILE, inventory calls failed
FD count: 7,950 / soft limit 8,192
TCP: ESTABLISHED 310, CLOSE_WAIT 180, TIME_WAIT 45
HC5 inventory pool: leased 30/30, available 0, pending 74
Traffic: 420 req/s, retries 2.1 attempts/logical call
Evidence: 404 error path returned before closing InputStream
Mitigation: rate limited non-critical reads; restarted one canary
Root cause: body stream owner missing on 404 branch
Fix: try-with-resources; consume bounded error body; add regression test
Validation: leased/pending returned to baseline; FD slope stable under replay load
Follow-up: alert CLOSE_WAIT + FD utilization; review other error branches
```

This is a **synthetic incident**. Never include real URLs, tokens, customer IDs, or response bodies in reports.

### 24.1. Root Cause Must Be Proven

A postmortem should not merely assert “FDs rose due to response body leak” from correlation alone. Stronger proof:

- Exact code path lacking a response body owner cleanup.
- Reproduction causing leased pool slots to rise and fail to return to baseline.
- Fix adding cleanup makes the test pass.
- Load replay post-fix eliminates the FD growth slope.
- Competing hypotheses (non-HTTP FD leaks, upstream latency, `TIME_WAIT` churn) checked and ruled out.

### 24.2. Separate Trigger from Root Cause

The trigger may be an upstream 404 spike after a deploy; the root cause is the error branch abandoning response bodies. Contributing factors: low pool max, missing leased/pending alerts, test suite covering only 200 paths. Document all of them to prevent recurrence.

## 25. Before/During/After Mitigation Runbook Checklist

### Before

- [ ] Record deployment version, instance/pod ID, start time.
- [ ] Capture FD count and soft/hard limits.
- [ ] Capture TCP states and remote destinations.
- [ ] Capture pool leased/idle/pending/max per downstream.
- [ ] Record requests/s, in-flight, timeouts, retries, body bytes.
- [ ] Compare healthy replicas/previous baselines.
- [ ] Save thread dumps/diagnostics securely if needed.
- [ ] Redact tokens, Cookies, query secrets, PII, and payloads.

### During

- [ ] Shed non-essential traffic/concurrency if pools/FDs near exhaustion.
- [ ] Keep retries bounded; disable unsafe retries where side effects exist.
- [ ] Open breakers/load shed per runbook when upstreams/pools saturate.
- [ ] Restart a canary after capturing evidence if recovery is needed.
- [ ] Avoid restarting the entire fleet at once if it triggers connection/TLS storms.
- [ ] Raise limits only after capacity review and via change control.

### After

- [ ] Verify FD slope flattens under steady traffic.
- [ ] Verify `CLOSE_WAIT`/pool pending/leased return to baseline.
- [ ] Verify request success/error/timeout and retry rates.
- [ ] Replay tests for 404/429/503, decode exceptions, and cancels/timeouts.
- [ ] Ensure body ownership/cleanup has regression tests.
- [ ] Add dashboards/alerts and clear owners for each downstream pool.
- [ ] Observe across at least one relevant traffic/idle TTL cycle.
- [ ] Document root cause, trigger, contributing factors, and follow-ups.

## 26. Operational Test Matrix for Response-Body/Socket Lifecycle

| ID | Scenario | Expected |
|---|---|---|
| R01 | JDK 200 + `ofString` | Body consumed before return |
| R02 | JDK 404 + `ofInputStream` | Stream closed when returning empty |
| R03 | JDK decoder exception | Stream still closed in `finally` |
| R04 | JDK oversized body | Byte cap hit; stream closed |
| R05 | JDK async response then cancel | Body owner closes if response arrived |
| R06 | HC5 200 `ResponseHandler` | Entity consumed; pool lease released |
| R07 | HC5 503 + large error body | Bounded error handling, cleanup |
| R08 | HC5 exception during entity read | Response/connection closed/discarded |
| R09 | RestClient `retrieve` DTO | Converter consumes response |
| R10 | RestClient `toBodilessEntity` | Body handled by framework |
| R11 | RestClient `exchange` callback | Response/body does not escape lifecycle |
| R12 | RestTemplate custom extractor | Stream closes on exception paths too |
| R13 | Interceptor reads body | Does not leave converter with empty body/leak |
| R14 | WebClient `bodyToMono` | Body consumed after subscription |
| R15 | WebClient 404 `releaseBody` | Body released, follow-up requests work |
| R16 | WebClient `createException` | Error body lifecycle completes |
| R17 | WebClient manual `DataBuffer` | Released on success/error/cancel/discard |
| R18 | WebClient cancel after headers | Stream/connection/buffers cleaned up |
| R19 | Retry 503 then 200 | Prior attempt cleans up before retry |
| R20 | Timeout during body | Proper cancellation/cleanup |
| R21 | Empty response body | Zero resources retained |
| R22 | Upstream closes early | `CLOSE_WAIT`/RESET properly classified |
| R23 | Server keeps alive | Reuse possible after body consumed |
| R24 | Server `Connection: close` | New connection expected |
| R25 | Pool max=1 with error responses | Zero indefinite leased/pending growth |
| R26 | 10k sequential requests | FD count steady after settling |
| R27 | 100 concurrent slow responses | In-flight/pool bounded |
| R28 | HTTP/2 multiple streams | Stream count distinct from socket count |
| R29 | HTTP client created per request | Test/architecture check flags churn |
| R30 | Application shutdown | Clients/pools/providers closed |
| R31 | Linux `EMFILE` simulation | Failure classification/diagnostics verified |
| R32 | Windows handle/TCP snapshot | Accurate OS-specific diagnostics |
| R33 | Container limit lower than host | Runtime limit detected |
| R34 | Non-HTTP file leak | FD classification pinpoints files/pipes |
| R35 | `TIME_WAIT` spike | Not mislabeled as process FD leak |
| R36 | Growing `CLOSE_WAIT` | Identifies socket/body owner |
| R37 | Retry storm | Budget/concurrency caps hold |
| R38 | Breaker OPEN | Logical rejects climb; zero sockets opened |
| R39 | TLS reconnect after idle | Connection churn/handshake metrics |
| R40 | Error body contains secret | Logs redacted, body released |

## 27. Anti-Patterns and Fixes

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Only raising `ulimit` when FDs hit 100% | Leak persists, merely delays crash | Find FD owner and leak slope |
| Creating HttpClient/RestClient/WebClient per request | Pool churn, sockets/TLS handshakes surge | Reuse per lifecycle |
| Ignoring response body after reading status | Socket/lease pinned | Consume/discard/close body |
| Retrying before cleaning up old response | Leased connections climb, pool starves | Clean up inside attempt scope |
| Relying on GC to close streams | Non-deterministic cleanup | `try-with-resources`/`finally`/reactive release |
| Testing only HTTP 200 | Misses error branches | Test 404/429/503/decode/cancel |
| Error handler reading unbounded body | Heap pressure/huge payloads | Bounded error bodies |
| Logging interceptor buffering every body | Memory spikes, payload exposure | Safe metadata, bounded redaction |
| Lumping `CLOSE_WAIT` and `TIME_WAIT` together | Wrong root cause | Separate peer-close from TCP cleanup |
| Calling rising `TIME_WAIT` a process FD leak | Misguided restarts/tuning | Compare FD counts vs TCP states |
| Equating FD count with TCP connection count | Misses files/pipes/event descriptors | Categorize `/proc/<pid>/fd`/handles |
| Treating pool `leased=max` as definite leak | Misses concurrency/upstream slowness | Correlate in-flight/body age/pending |
| Growing pools without bounds | Upstream overload and FD exhaustion | Bounded pools + bulkheads |
| Creating Gauges from one-shot snapshots | Stale dashboards | Supplier querying live stats |
| Not closing clients/pools at shutdown | Resources linger during lifecycle | Clear bean destroy/close owners |
| Building WebClient `Mono` without subscribing | No request or orphaned side effects | Structured reactive chains |
| Leaving manual WebClient `DataBuffer` unreleased | Direct memory/resource leak | Consume/release on all paths |
| Unclosed JDK `InputStream` | Socket/body resource pinned | `try-with-resources` |
| Unconsumed/unclosed Apache response | Connection never returns to pool | `ResponseHandler`/entity lifecycle |
| Returning raw streams out of RestClient `exchange` | Response lifecycle escapes callback | Consume/map inside callback |
| Retrying every `SocketException` | Retry storm when FDs are already gone | Separate transient from local exhaustion |
| Blindly retrying Payment POST on timeout | Double side effects | Idempotency/reconciliation |
| Restarting the entire cluster at once | Connection/TLS storm | Canary/rolling recovery |
| Tweaking `TIME_WAIT` timers without proof | Adds network risk | Measure connection churn/ephemeral ports |
| Treating host `ulimit` as container limit | Wrong capacity estimate | Inspect runtime process limits |
| Using Linux `/proc`/`ulimit` on Windows | Fails to diagnose | Process handles/`Get-NetTCPConnection` |
| Not monitoring pool pending | Discovered only upon request timeouts | Alert on pool acquire pressure |
| Not monitoring FD slope | Discovered only when exhausted | Trend + headroom alerts |
| Blaming everything on “network” | Hides phase/owner | Classify FD/pool/TCP/body/upstream |

## 28. Hands-On Exercises

### Exercise A — Reproduce a Response Body Leak With a Small Pool

**Goal:** Prove error paths can pin connection leases.

1. Stand up a local HTTP/1.1 server returning 404 with a long body.
2. Set Apache HC5 per-route pool max=1.
3. Write an adapter whose 404 branch returns immediately without consuming/releasing the entity.
4. Send the first request, then a second, and observe pool pending/timeouts.
5. Fix with `ResponseHandler`/bounded `EntityUtils` consumption or proper response closure.
6. Repeat hundreds of requests, observing leased/pending/FD counts post-settle.

**Pass criteria:** Explain differences among unconsumed response bodies, non-reusable connections, and FD leaks rather than relying on one random timeout.

### Exercise B — JDK InputStream Cleanup

1. Local `HttpServer` returns 200, 404, 503, and oversized bodies.
2. Use `BodyHandlers.ofInputStream`.
3. Write tests for success, not found, decode exceptions, and oversized bodies.
4. Ensure every branch closes the stream.
5. Send follow-up requests proving the client still operates cleanly.
6. Compare against `BodyHandlers.ofString`/`discarding` and document body-consumption semantics.

**Pass criteria:** Zero return/throw paths skip stream ownership; byte limits apply before unbounded buffering.

### Exercise C — WebClient Cancellation and DataBuffer

1. Use a mock server sending headers immediately, followed by slow body chunks.
2. Consume via `bodyToMono`/`bodyToFlux`.
3. Write mid-stream cancellation tests using `StepVerifier`.
4. If handling `DataBuffer` manually, verify release across success/error/cancel/discard.
5. Verify pool active/pending/direct memory return to baseline.
6. Issue a fresh request post-cancel to catch pinned connections.

**Pass criteria:** Zero ownerless side-effect `subscribe()` calls, zero event-loop blocking, proper cancellation cleanup.

### Exercise D — FD Diagnostics on Linux and Windows

1. Run a local service firing 100 parallel requests at a slow test server.
2. Capture FD/process handle counts, TCP states, and pool stats.
3. Close/consume bodies cleanly and repeat across multiple workload batches.
4. Create a test-only variant intentionally leaking `InputStream`/responses.
5. Compare before/after trends, separating `ESTABLISHED`, `CLOSE_WAIT`, and `TIME_WAIT`.
6. Repeat on Windows if available using `Get-NetTCPConnection` and `HandleCount`.

**Pass criteria:** Distinguish process FD leaks from `TIME_WAIT` churn with evidence; never tune OS TCP timers by guesswork.

### Exercise E — Incident Drill

1. Use synthetic load to drive pool pending and FD utilization high in a test environment.
2. Practice a 15-minute triage: snapshot limits, FDs, TCP states, pools, retries, and traffic.
3. Apply controlled mitigations: rate limits, bulkheads, canary restart, or evidence-backed limit adjustment.
4. Write incident timeline, trigger, root cause, and follow-up tests.
5. Prove post-fix FD slope stabilizes and error rates recover.

**Pass criteria:** Preserve evidence, avoid cluster-wide restarts or unbounded pools, never blindly retry side-effecting requests.

## 29. Self-Check Questions

1. What is a file descriptor in Linux?
2. Why does a TCP socket consume an FD in the JVM?
3. How do `EMFILE` and `ENFILE` differ in scope?
4. Why does `SocketException: Too many open files` not automatically prove a response body leak?
5. How do `RLIMIT_NOFILE` and `fs.file-max` differ?
6. Why can shell `ulimit` differ from a systemd service's limit?
7. Why can host limits differ from container runtime limits?
8. Does Windows `HandleCount` equal TCP socket count?
9. How do FDs, sockets, TCP connections, and HTTP requests differ?
10. Does `TIME_WAIT` necessarily hold a process FD?
11. What does `CLOSE_WAIT` reveal about peer and local actions?
12. What issues can climbing `SYN_SENT` suggest?
13. Why can one HTTP/2 connection carry multiple in-flight requests?
14. How do connection pool leased counts differ from OS FD counts?
15. How can unconsumed response bodies impair HTTP/1.1 reuse?
16. Why does reading status 404 not mean the body was closed?
17. How do JDK `BodyHandlers.ofString` and `ofInputStream` differ?
18. With `ofInputStream`, who owns the stream and where must it close?
19. Why must response bodies be handled on 429/503 branches too?
20. Why can retrying before response cleanup exhaust pools?
21. How does Apache HC5 `ResponseHandler` manage response lifecycles?
22. When using `CloseableHttpResponse` directly, what must happen to the entity?
23. How does RestClient `retrieve` handle bodies through message converters?
24. When is `toBodilessEntity` appropriate?
25. What lifecycle constraints apply to RestClient `exchange` callbacks?
26. How does WebClient `bodyToMono` differ from `Mono.empty`?
27. Inside `exchangeToMono`, what does `releaseBody` do?
28. Why must `bodyToMono` never be invoked twice on one `ClientResponse`?
29. Along which execution paths must manual `DataBuffer`s be released?
30. What resources need cleanup upon reactive chain cancellation?
31. Why is GC an unreliable mechanism for closing response streams?
32. Does pool `leased=max` always indicate a leak?
33. What can rising pool pending alongside steady FD counts indicate?
34. What does `TIME_WAIT` rising with connection creation rate typically reflect?
35. Which Linux commands inspect process FDs and TCP states?
36. Why is `/proc/<pid>/limits` more trustworthy than shell `ulimit` during incidents?
37. What does `/proc/sys/fs/file-nr` check?
38. When is `Get-NetTCPConnection -OwningProcess` used?
39. Why inspect sidecar/service mesh descriptors separately?
40. Why might raising `ulimit` merely postpone the outage?
41. When is raising FD limits a valid remediation?
42. What minimum metrics detect FD leaks early?
43. Why observe both FD utilization and FD slope?
44. Why can a Gauge built from a `PoolStats` snapshot go stale?
45. Why register gauges once rather than per request?
46. How can retries worsen FD/socket exhaustion?
47. When should you lower concurrency or open a circuit breaker?
48. Why avoid restarting all pods simultaneously?
49. What outcomes are possible when a Payment POST times out after sending its body?
50. How does a `max=1` pool test expose lifecycle bugs?
51. Why shouldn't leak tests assert absolute FD counts?
52. How do you distinguish a response body leak from genuinely slow responses?
53. How can thread dumps pinpoint which stream owner holds resources?
54. What limitations do heap dumps have when investigating native FDs/direct memory?
55. Why can a logging interceptor reading response bodies break apps?
56. Why avoid logging entire error bodies during incidents?
57. Which components besides HTTP sockets must enter an FD budget?
58. How does ephemeral port exhaustion differ from `EMFILE`?
59. Why does HTTP/2 stream concurrency need a bulkhead separate from max connections?
60. Which conditions prove a fix stopped leaks from recurring?

## 30. Operations and Release Checklist

- [ ] `EMFILE`/`ENFILE` and per-process/system-wide limits understood.
- [ ] FD counts, socket counts, TCP states, and HTTP pool metrics separated.
- [ ] `CLOSE_WAIT` distinguished from `TIME_WAIT`.
- [ ] Real process limits inspected inside containers/services.
- [ ] FD trends evaluated on the same instance and time window.
- [ ] Socket FDs distinguished from files/pipes/event descriptors.
- [ ] Platform-appropriate Linux/Windows diagnostics verified.
- [ ] Sidecar/service mesh descriptors checked when present.
- [ ] Clients/pools/`ConnectionProvider`s have clear owners and application lifecycles.
- [ ] Zero clients/pools created per request.
- [ ] Total/per-route connections bounded.
- [ ] Pending acquire queues/timeouts bounded.
- [ ] Bulkheads/concurrency caps set per downstream.
- [ ] Every response body has exactly one owner.
- [ ] JDK `InputStream` closed on success/error/exception/cancel.
- [ ] Apache HC5 entities consumed/released on every path.
- [ ] RestClient/RestTemplate converters and callbacks never retain raw responses.
- [ ] WebClient response bodies consumed or released.
- [ ] Manual `DataBuffer`s released across success/error/cancel/discard.
- [ ] Retries scheduled only after cleaning up the prior attempt.
- [ ] Error bodies have byte caps.
- [ ] Logging/tracing never buffers unbounded bodies or leaks secrets.
- [ ] Timeout/cancellation propagation tested.
- [ ] POST side effects covered by idempotency/reconciliation.
- [ ] Pool stats and FD metrics read live current values.
- [ ] Alerts track FD utilization/slope, `CLOSE_WAIT`, pool pending, and churn.
- [ ] `TIME_WAIT` never mislabeled as a process FD leak.
- [ ] Capacity budgets cover DB/logs/telemetry/runtime/headroom.
- [ ] FD limits raised only after capacity review.
- [ ] Incident runbooks preserve evidence before restarts where feasible.
- [ ] Canary/rolling restarts prevent TLS connection storms.
- [ ] Tests cover `pool max=1/2` and error body paths.
- [ ] Tests cover JDK `InputStream` cleanup and bounded responses.
- [ ] Tests verify HC5 pool leased returns to baseline.
- [ ] Tests cover WebClient cancel/`DataBuffer` release.
- [ ] Multi-batch load tests show no linear FD growth slope.
- [ ] Shutdown closes clients/pools/providers in proper order.
- [ ] Incident report records trigger/root cause/evidence/fix.
- [ ] Regression tests and owners assigned for downstream/client pools.
- [ ] Technical Content QA is the next pipeline step.

## 31. Official Documentation and API References

Sources below support Java 21, Spring Framework 6.1/Spring Boot 3.3, Apache HttpClient 5, and Linux networking. Exact API/metric names must match runtime dependencies.

- **Java SE 21 HttpClient:** [HttpClient Javadoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — client lifecycle, `send`/`sendAsync`, and body handlers.
- **Java SE 21 HttpResponse BodyHandlers:** [BodyHandlers Javadoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — `ofString`, `discarding`, `ofInputStream`, and `BodySubscriber`.
- **Java SE 21 InputStream:** [InputStream Javadoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/InputStream.html) — `readNBytes`, `close`, and resource ownership.
- **Spring Framework 6.1 RestClient:** [REST Clients Reference](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — `retrieve`, `exchange`, converters, request factories.
- **Spring Framework 6.1 WebClient:** [WebClient Reference](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html), [ClientResponse Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/reactive/function/client/ClientResponse.html) — `bodyToMono`/`Flux`, `releaseBody`, `exchangeToMono`.
- **Spring Core DataBuffer:** [DataBufferUtils Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html) — buffer release/ownership.
- **Apache HttpComponents Client 5:** [Client 5 Reference](https://hc.apache.org/httpcomponents-client-5.5.x/index.html) — classic response handling, pooling, manager lifecycle.
- **Apache HC5 Pooling Connection Manager:** [Javadoc](https://javadoc.io/doc/org.apache.httpcomponents.client5/httpclient5/latest/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManager.html) — total/per-route stats and pool management.
- **Reactor Netty HTTP Client:** [Reference](https://projectreactor.io/docs/netty/release/reference/http-client.html) — `ConnectionProvider`, pool metrics, and lifecycle.
- **Micrometer Gauges:** [Micrometer meter concepts](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html) — gauge state objects and sampling semantics.
- **Linux procfs:** [proc_pid_fd(5)](https://man7.org/linux/man-pages/man5/proc_pid_fd.5.html), [proc_pid_limits(5)](https://man7.org/linux/man-pages/man5/proc_pid_limits.5.html), [proc_sys_fs(5)](https://man7.org/linux/man-pages/man5/proc_sys_fs.5.html) — process descriptors, limits, and file tables.
- **Linux ss:** [ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html) — socket statistics/TCP states.
- **Linux lsof:** [lsof documentation](https://github.com/lsof-org/lsof) — open file/socket ownership.
- **systemd resource limits:** [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html) — `LimitNOFILE` and process execution context.
- **Docker run ulimit:** [Docker run reference](https://docs.docker.com/reference/cli/docker/container/run/) — runtime ulimit configuration.
- **Windows TCP diagnostics:** [Get-NetTCPConnection](https://learn.microsoft.com/en-us/powershell/module/nettcpip/get-nettcpconnection), [Get-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-process) — connection states and process metadata.
- **Microsoft Sysinternals Handle:** [Handle documentation](https://learn.microsoft.com/en-us/sysinternals/downloads/handle) — process handle inspection.

**Application note:** Code snippets are teaching samples requiring proper imports/dependencies/beans and local mock servers before compiling. Do not run Gradle/JUnit, access unrelated files, or perform technical Content QA during this authoring step. When implementing, verify exact HC5/Reactor Netty versions, Spring request factories, body ownership, pool shutdown ordering, OS limits, and security policies. Diagnostic commands must run with authorized permissions; outputs may contain sensitive paths/hosts/process metadata.

**Remember:** **FD exhaustion, socket churn, and response body leaks are related yet distinct phenomena.** `EMFILE`/`ENFILE` require checking process/kernel limits; `TIME_WAIT` usually reflects TCP cleanup/churn rather than proving the process still holds FDs; sustained `CLOSE_WAIT` is a cue to inspect local socket/body cleanup. In HTTP clients, every response body must be consumed or released across every success, error, timeout, and cancellation branch. Reuse clients/pools per application lifecycle, bound concurrency/pending, and track FD trends alongside TCP states and pool leased/idle/pending. Raise FD limits only after capacity reviews; fix ownership/lifecycles and validate with small pools, mock servers, multiple batches, and canaries. That restores services with proof rather than temporarily masking leaks with restarts.
