# Retries Based on Idempotency and Replayable Bodies (Java 11)

An asynchronous HTTP request can fail due to connection loss, timeout, server overload, or rate limiting. When that happens, the question **is not simply "should we retry?"** but consists of three independent conditions:

1. **Is the operation semantically safe to repeat?** Would resending create another order, payment, email, or unintended side effect?
2. **Can the request body be replayed with the exact same bytes as the first attempt?** Will the `BodyPublisher` emit the same byte sequence on every send?
3. **Is the current error worth retrying, and does the budget still allow it?** Status/exception, attempt count, backoff, `Retry-After`, and overall deadline must all align.

In **Java 11**, `java.net.http.HttpClient.sendAsync(...)` returns `CompletableFuture<HttpResponse<T>>`. Java provides building blocks for asynchronous chaining, **but does not automatically define business retry policies** for your endpoints. This lesson shows how to make retry decisions and use replayable `HttpRequest.BodyPublisher`s, avoiding duplicate business actions or accidentally sending an empty body after an initial failure.

The core APIs (`HttpClient`, `HttpRequest`, `BodyPublishers`, `CompletableFuture`, `Flow`) remain applicable on currently supported JDKs. Examples compile at the **`--release 11`** level; you do not need to run an end-of-life Java 11 runtime just to practice.

## 1. Objectives

After this lesson, you will be able to:

1. Distinguish **safe**, **idempotent**, and **replayable body** — three non-equivalent concepts.
2. State retry policies for GET/HEAD, PUT/DELETE, and POST/PATCH per RFC 9110 and endpoint contracts.
3. Use `HttpRequest.BodyPublishers.ofString`, `ofByteArray`, and `ofInputStream(Supplier<InputStream>)` in accordance with replay requirements.
4. Understand that each time the HTTP Client resends a request body, it may create **a new `Flow.Subscription`**, whose bytes must match the first send.
5. Handle `CompletableFuture` completing normally with HTTP `429`/`503` separately from completing exceptionally with `IOException`.
6. Write asynchronous retries with bounded attempt counts and delays without blocking callback threads via `Thread.sleep`.
7. Design idempotency keys for POST operations with side effects **only when the server supports that contract**.
8. Explain why retrying after a timeout does not guarantee the original request was not applied.
9. Configure backoff/jitter, `Retry-After`, deadlines, body caps, cancellation conditions, and attempt observability.
10. Test retry logic with a fake transport and verify publisher replayability independently of the network.

## 2. Three Conditions That Must All Hold Before Retrying

```text
               An attempt failed / returned a retryable status
                                 |
                                 v
                    [1] Is retry appropriate for error?
                          /             \
                         NO              YES
                         |                |
                   Do not retry           v
                              [2] Safe to repeat operation?
                                    /        \
                                   NO         YES
                                   |           |
                             Do not retry      v
                                     [3] Body replayable?
                                             /       \
                                            NO        YES
                                            |          |
                                      Do not retry     v
                                             [4] Retry budget remaining?
                                                  /     \
                                                 NO      YES
                                                 |        |
                                             Finish    Bounded delay
                                                         |
                                                         v
                                                Send next attempt
```

**A "replayable body" does not replace idempotency.** A `byte[]` body can be replayed faithfully, yet if that POST creates a new order each time, retrying remains dangerous. Conversely, a semantically idempotent PUT cannot be retried if its initial body came from a single-read stream.

When any condition is missing, the application should return an error or **indeterminate** state instead of guessing success/failure. For operations with side effects, querying server state via an operation ID or correlation ID may be required.

## 3. Safe vs Idempotent in HTTP: Keep Them Crystal Clear

Per **RFC 9110**, a method is **safe** when its requested semantics are essentially read-only, without intending to alter server state. **Idempotent** means multiple **identical** requests produce an **intended effect** equivalent to a single request. A method can be idempotent yet **not safe**.

| Method | Safe per HTTP semantics? | Idempotent per HTTP semantics? | Retry guidance |
| --- | --- | --- | --- |
| `GET` | Yes | Yes | Usually a good retry candidate; still check endpoint, caching, quotas, and status |
| `HEAD` | Yes | Yes | Similar to GET; no response body per HEAD semantics |
| `OPTIONS` | Yes | Yes | Retryable when API/protocol permits |
| `TRACE` | Yes per spec | Yes | Often disabled for security; never enable solely to test retries |
| `PUT` | No | Yes | Retryable **if the same representation is resent** and endpoint honors PUT semantics |
| `DELETE` | No | Yes | Intended effect is idempotent; second response may differ (`204` then `404`) |
| `POST` | Not by default | Not by default | Retry only when the **server defines** explicit idempotency/reconciliation |
| `PATCH` | Not by default | Not by default | Can be designed idempotently, but never infer that from method name |

### "Idempotent" Does Not Mean Identical Responses

Example deleting a resource:

```text
DELETE /items/7   -> attempt 1: 204 No Content
DELETE /items/7   -> attempt 2: 404 Not Found (API-dependent)
```

The final state of the resource in both cases is **item 7 no longer exists**, though the two status codes may differ. The server may still log each request or emit audit events. Idempotency refers to the **intended state effect**, not a guarantee that every observation, header, counter, or response is identical.

### "Safe" Does Not Mean Zero Physical Side Effects

A GET may record access logs, metrics, or cache updates. However, by GET semantics it is **not designed** to place orders or charge money. If a legacy system uses `GET /charge` to bill customers, **never apply default GET retries**; that endpoint violates standard safe semantics.

**Operational rule:** mark operations as retryable via **an explicit reviewed policy per operation**, never using `method.equals("GET")` or `method.equals("PUT")` as the sole criterion.

## 4. Did the Request Reach the Server? Why Timeouts Are Tricky

When a client sends a payment POST and receives an I/O error:

```text
Client                        Server
  |  POST /payments              |
  |----------------------------->|
  |                         Write transaction
  |                          Commit succeeds
  |                               |
  |               response lost   X
  |<----------------------------- X
  |
  +-- Client sees timeout / IOException
```

The client **does not know** whether the server never received the request, is still processing it, or already finished. Unconditional retries can create a duplicate transaction.

Conversely, a failure right when the client failed to open a connection might tempt someone to think "the server definitely did not execute it", yet reliably classifying such cases depends on client, proxy, reused connections, and transport layers. Never deduce from a generic `IOException` that no side effects occurred.

Therefore, for POSTs with external side effects:

- Prefer a **server-understood and server-enforced idempotency key**, if supported by the API.
- Use a stable **operation ID** and verify status via a dedicated lookup endpoint when needed.
- Without a safe mechanism, return **UNKNOWN/INDETERMINATE** for reconciliation instead of blindly retrying or reporting failure.
- Never treat future cancellation as proof the transaction was cancelled on the server.

## 5. Request Body Replayability: The Java 11 Contract

Java 11's `HttpRequest.BodyPublisher` extends:

```java
Flow.Publisher<ByteBuffer>
```

Sending a request with a body creates a subscriber so the HTTP Client can pull bytes from the publisher. **If the request must be sent again**, a **new subscription** is created and **is expected to emit the exact same data as before**.

This is central to this lesson. An immutable `HttpRequest` **can** be reused, provided the attached publisher truly supports equivalent re-subscription. Rebuilding a fresh `HttpRequest` **does not fix** a custom publisher that reads a single-use source once.

### Evaluating `BodyPublishers`

| Body publisher | Replayability | Conditions / pitfalls |
| --- | --- | --- |
| `BodyPublishers.noBody()` | No body bytes to replay | **Does not** make a side-effecting method idempotent |
| `BodyPublishers.ofString(text, UTF_8)` | Normally easy to replay | Preserve exact payload and charset; snapshot data before sending |
| `BodyPublishers.ofByteArray(bytes)` | Replayable via standard publisher | Do not mutate the underlying array concurrently with sending/retrying |
| `BodyPublishers.ofFile(path)` | Reads file content on send | File must exist, stay readable, and **remain unchanged across attempts** |
| **`BodyPublishers.ofInputStream(supplier)`** | Designed for re-send support | `Supplier` must return a **new, open stream with identical bytes** each time needed |
| `BodyPublishers.ofByteArrays(iterable)` | Depends on data/`Iterable` | Never use a one-shot iterable or mutated data if replay is desired |
| `BodyPublishers.fromPublisher(flowPublisher)` | Depends on underlying publisher | Hot/one-shot sources may **fail re-subscription** or emit different bytes |
| Custom `BodyPublisher` | Must uphold contract yourself | Every subscription must emit identical bytes, accurate length, proper backpressure, and lifecycle |

**Distinguish request from response:** request bodies use `Flow.Publisher<ByteBuffer>`; response streaming via `BodyHandlers.ofPublisher()` delivers `Flow.Publisher<List<ByteBuffer>>`. The two types serve opposite directions; never confuse them when designing retries.

### Published Buffers: Ownership

Per Java 11, `ByteBuffer`s emitted by a request-body publisher must be allocated by the publisher and **must not be accessed or modified after being published to the HTTP Client**. A retry subscription must produce an equivalent fresh sequence and manage data independently. Never reuse a `ByteBuffer` whose position has already advanced and expect it to rewind automatically.

### `contentLength()` Does Not Prove Replayability

`BodyPublisher.contentLength()` can return:

- `0`: no body bytes;
- positive number: known byte count;
- negative number: unknown beforehand.

Length **does not** indicate whether content can be replayed. A publisher with `contentLength() == 100` reading a one-shot stream may still **fail on the second attempt**.

The API requires `contentLength()` to return **the same fixed value across calls**. When declaring a concrete byte count, the publisher must emit that exact byte count. Never change content length between attempts.

## 6. `ofInputStream(Supplier<InputStream>)`: Opening a Fresh Stream Every Read

`BodyPublishers.ofInputStream` takes a **supplier**, not an `InputStream` directly. Java 11 designed it this way because streams are normally **consumed as they are read**:

```java
byte[] payload = "payload-7".getBytes(StandardCharsets.UTF_8);

HttpRequest.BodyPublisher publisher =
        HttpRequest.BodyPublishers.ofInputStream(
                () -> new ByteArrayInputStream(payload));
```

This is a **snippet inside a method** requiring imports for `ByteArrayInputStream`, `StandardCharsets`, and `HttpRequest`. Each time the supplier is invoked, it returns a **new** `InputStream` starting from byte zero. The `payload` array must be treated as an immutable snapshot throughout sending and retrying.

**Easy mistake:**

```java
InputStream oneShot = openSomeStream();
HttpRequest.BodyPublisher publisher =
        HttpRequest.BodyPublishers.ofInputStream(() -> oneShot);
```

This is an **illustrative anti-pattern inside a method** containing `InputStream` and a user-provided helper. The supplier repeatedly returns **the same already-consumed instance**, so a retry hits EOF or a closed stream. Do not rely on `mark/reset` as a universal workaround; many streams do not support it or support only bounded lookahead.

### When the Supplier Cannot Open a Stream

Java 11 docs allow the supplier to return `null` on a subsequent invocation, causing the request to **fail**. Failing to open a file or source can also raise errors during creation/reading. Never silently substitute an empty byte array and send a different request from the original intent.

### When Files or Data Sources Change Over Time

If a supplier reopens a file each time and the file is modified between attempts, two requests can carry **different contents** despite sharing URI, method, and idempotency key. To guarantee faithful replay:

1. Snapshot payloads into `byte[]` when small and memory-safe.
2. For large payloads, spool to a managed temporary file with lifecycle, checksum, and access controls.
3. Never mutate the snapshot until the operation finishes or is cancelled.
4. When the server uses idempotency keys, all attempts with the same key must represent **the same logical operation and logical payload**.
5. Guard against file deletion/permission changes between attempts; handle replay failures explicitly.

## 7. Complete Example 1: Conditional Asynchronous Retries

The following **`AsyncRetryDemo.java`** program includes:

- An `AsyncSender` interface decoupling HTTP transport from retry policy.
- `JdkHttpSender` adapter using Java 11's `HttpClient.sendAsync`.
- `FakeSender` returning deterministic responses/statuses/I/O failures **without accessing the network**.
- `RetryEngine` retrying only when **operation policy permits**, body is replayable, error/status falls in the allowed set, and `maxAttempts` is not exceeded.
- Delay between attempts using `CompletableFuture.delayedExecutor` (**built into Java 11**), avoiding `Thread.sleep` inside callbacks.

The example **does not assume adding an `Idempotency-Key` header makes the server idempotent**. The `allowedByContract` flag must be set **only after verifying the endpoint's contract**; `main` sets it explicitly to true/false for verification.

Create the file **`AsyncRetryDemo.java`**:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public class AsyncRetryDemo {
    static final class Plan {
        final String label, method, idempotencyKey;
        final boolean allowedByContract, replayableBody;
        final Supplier<HttpRequest.BodyPublisher> bodyFactory;

        Plan(String label, String method, String idempotencyKey,
             boolean allowedByContract, boolean replayableBody,
             Supplier<HttpRequest.BodyPublisher> bodyFactory) {
            this.label = label;
            this.method = method;
            this.idempotencyKey = idempotencyKey;
            this.allowedByContract = allowedByContract;
            this.replayableBody = replayableBody;
            this.bodyFactory = bodyFactory;
        }

        HttpRequest newRequest() {
            HttpRequest.Builder builder = HttpRequest.newBuilder(
                    URI.create("https://api.example.invalid/" + label))
                    .timeout(Duration.ofSeconds(2));
            if (idempotencyKey != null) {
                builder.header("Idempotency-Key", idempotencyKey);
            }
            if ("GET".equals(method)) {
                return builder.GET().build();
            }
            return builder.method(method, bodyFactory.get()).build();
        }

        boolean safeToRetry() {
            return allowedByContract && replayableBody;
        }
    }

    static final class Reply {
        final int status;
        Reply(int status) { this.status = status; }
    }

    interface AsyncSender {
        CompletableFuture<Reply> send(Plan plan);
    }

    static final class JdkHttpSender implements AsyncSender {
        private final HttpClient client;
        JdkHttpSender(HttpClient client) { this.client = client; }

        @Override
        public CompletableFuture<Reply> send(Plan plan) {
            return client.sendAsync(plan.newRequest(),
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8))
                    .thenApply(response -> new Reply(
                            response.statusCode()));
        }
    }

    static final class FakeSender implements AsyncSender {
        private final ConcurrentHashMap<String, AtomicInteger> attempts =
                new ConcurrentHashMap<>();

        int count(String label) {
            AtomicInteger count = attempts.get(label);
            return count == null ? 0 : count.get();
        }

        @Override
        public CompletableFuture<Reply> send(Plan plan) {
            plan.newRequest(); // A new request for each attempt.
            int n = attempts.computeIfAbsent(
                    plan.label, ignored -> new AtomicInteger())
                    .incrementAndGet();

            if ("get".equals(plan.label)) {
                return CompletableFuture.completedFuture(
                        new Reply(n < 3 ? 503 : 200));
            }
            if ("postKey".equals(plan.label)) {
                return CompletableFuture.completedFuture(
                        new Reply(n == 1 ? 503 : 200));
            }
            if ("network".equals(plan.label) && n == 1) {
                return CompletableFuture.failedFuture(
                        new IOException("Simulated connection reset"));
            }
            if ("network".equals(plan.label)) {
                return CompletableFuture.completedFuture(new Reply(200));
            }
            return CompletableFuture.completedFuture(new Reply(503));
        }
    }

    static final class RetryEngine {
        private final AsyncSender sender;
        private final int maxAttempts;

        RetryEngine(AsyncSender sender, int maxAttempts) {
            this.sender = sender;
            this.maxAttempts = maxAttempts;
        }

        CompletableFuture<Reply> execute(Plan plan) {
            return attempt(plan, 1);
        }

        private CompletableFuture<Reply> attempt(Plan plan, int number) {
            CompletableFuture<Reply> current;
            try {
                current = sender.send(plan);
            } catch (RuntimeException failure) {
                current = CompletableFuture.failedFuture(failure);
            }

            return current.handle((response, failure) -> {
                boolean retry = false;
                if (failure != null) {
                    Throwable cause = unwrap(failure);
                    retry = cause instanceof IOException;
                    if (!retry || !plan.safeToRetry()
                            || number >= maxAttempts) {
                        return CompletableFuture.<Reply>failedFuture(cause);
                    }
                } else {
                    retry = response.status == 429
                            || response.status == 502
                            || response.status == 503
                            || response.status == 504;
                    if (!retry || !plan.safeToRetry()
                            || number >= maxAttempts) {
                        return CompletableFuture.completedFuture(response);
                    }
                }

                long delayMillis = 10L * number;
                return CompletableFuture.runAsync(
                        () -> {},
                        CompletableFuture.delayedExecutor(
                                delayMillis, TimeUnit.MILLISECONDS))
                        .thenCompose(ignored -> attempt(plan, number + 1));
            }).thenCompose(next -> next);
        }

        private static Throwable unwrap(Throwable failure) {
            while (failure instanceof CompletionException
                    && failure.getCause() != null) {
                failure = failure.getCause();
            }
            return failure;
        }
    }

    private static Plan get(String label) {
        return new Plan(label, "GET", null, true, true,
                HttpRequest.BodyPublishers::noBody);
    }

    private static Plan post(String label, String key,
                             boolean contract, boolean replayable) {
        return new Plan(label, "POST", key, contract, replayable,
                () -> HttpRequest.BodyPublishers.ofString(
                        "{\"job\":7}", StandardCharsets.UTF_8));
    }

    private static void show(
            String caption, Plan plan,
            RetryEngine retry, FakeSender fake) {
        Reply response = retry.execute(plan).join();
        System.out.println(caption + ": status=" + response.status
                + ", attempts=" + fake.count(plan.label));
    }

    public static void main(String[] args) {
        FakeSender fake = new FakeSender();
        RetryEngine retry = new RetryEngine(fake, 3);

        show("GET", get("get"), retry, fake);
        show("POST without contract",
                post("postNoKey", null, false, true), retry, fake);
        show("POST with documented key",
                post("postKey", "stable-operation-7", true, true),
                retry, fake);
        show("GET with I/O failure",
                get("network"), retry, fake);
        show("Non-replayable body",
                post("oneShot", "stable-operation-8", true, false),
                retry, fake);
    }
}
```

Compile and run with an up-to-date JDK whose compiler supports Java 11:

```sh
javac --release 11 -encoding UTF-8 AsyncRetryDemo.java
java AsyncRetryDemo
```

**Exact stdout:**

```text
GET: status=200, attempts=3
POST without contract: status=503, attempts=1
POST with documented key: status=200, attempts=2
GET with I/O failure: status=200, attempts=2
Non-replayable body: status=503, attempts=1
```

### Line-by-Line Analysis

1. **GET:** fake returns `503` on the first two attempts and `200` on the third. Since `allowedByContract=true` and the body is marked replayable, the policy sends up to three attempts.
2. **POST without idempotency contract:** even though fake returns `503`, the body is replayable, and retry budget remains, `allowedByContract=false` ensures **only one attempt** is made.
3. **POST with key and contract:** the example assumes the API documented key `stable-operation-7` with idempotent semantics. Fake returns `503` then `200`, resulting in **two** attempts. If the real server does not honor the key, **do not** set the flag to true.
4. **GET with I/O failure:** `CompletableFuture.failedFuture(IOException)` on the first attempt, then fake returns `200`. The retry engine treats `IOException` here merely as an illustrative transient error candidate.
5. **Non-replayable body:** even though business policy permits retries, `replayableBody=false` blocks retrying. Only one send occurs, preserving the `503` result.

### Distinguishing Classes in the Demo

**`Plan`** captures the policy of **one operation**: method, payload factory, replayability, and contract-level retryability. Method alone is insufficient. `Plan.newRequest()` builds a fresh request per attempt; that helps plug in a fresh publisher when needed, yet **does not prove** an arbitrary supplier emits identical bytes.

**`JdkHttpSender`** is the real HTTP adapter: `sendAsync`, `BodyHandlers.ofString(UTF_8)`, reading status. It **does not retry itself**. In `main`, the real adapter is not used against the Internet; fake keeps output deterministic.

**`RetryEngine`** orchestrates attempts: executes attempt, separates exceptional completion from HTTP status, retries only four sample statuses (`429`, `502`, `503`, `504`), checks safety and max attempts. Uses `handle(...)` followed by `thenCompose(...)` to flatten `CompletableFuture<CompletableFuture<Reply>>` into `CompletableFuture<Reply>`.

**`CompletableFuture.delayedExecutor(...)`** delays the next attempt without calling `Thread.sleep` directly inside callbacks. Delays of 10/20 ms are only to run the demo fast; they are **not** realistic production backoffs. Production needs jitter, `Retry-After`, overall deadlines, and resource limits.

### Intentional Simplifications in the Demo

- The code simulates status codes without parsing response bodies/error DTOs. Real systems need separate policies for `200/202/204` and business state.
- `FakeSender` constructs the request to confirm each attempt gets a fresh request, **but does not subscribe to the request-body publisher**. Thus it tests retry policy logic, **not byte replay on the wire**. Example 2 tests the publisher separately.
- `replayableBody` and `allowedByContract` are **verified** metadata in the example, not properties Java infers automatically.
- Retrying every `IOException` for an allowed operation is a **simplified illustrative policy**. In production, a body-read error, TLS certificate failure, misconfigured DNS, or payload error should stop retries immediately; never lump all I/O under "transient".
- `maxAttempts=3` means **three total sends**, not three retries after the first attempt.
- After exhausting attempts on status `503`, the example **returns the `503` response**; real gateways must map this status to an appropriate error/result rather than reporting business success.
- The demo lacks an **overall deadline across attempts**, does not honor `Retry-After`, and does not propagate caller cancellation down to pending attempts. Those are mandatory for production clients.

## 8. Complete Example 2: Verifying a Replayable Body Publisher

To verify that `ofInputStream` uses its supplier to open a fresh stream, create **`ReplayBodyDemo.java`**. This example **sends no HTTP**; instead, it registers two subscribers **sequentially** on the same publisher and collects bytes just as an HTTP Client would across separate subscriptions.

Create the file **`ReplayBodyDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.net.http.HttpRequest;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Flow;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class ReplayBodyDemo {
    private static String collect(
            HttpRequest.BodyPublisher publisher) throws Exception {
        CompletableFuture<String> finished = new CompletableFuture<>();
        ByteArrayOutputStream result = new ByteArrayOutputStream();

        publisher.subscribe(new Flow.Subscriber<ByteBuffer>() {
            private Flow.Subscription subscription;

            @Override
            public void onSubscribe(Flow.Subscription subscription) {
                this.subscription = subscription;
                subscription.request(1);
            }

            @Override
            public void onNext(ByteBuffer original) {
                ByteBuffer view = original.duplicate();
                byte[] bytes = new byte[view.remaining()];
                view.get(bytes);
                result.write(bytes, 0, bytes.length);
                subscription.request(1);
            }

            @Override
            public void onError(Throwable failure) {
                finished.completeExceptionally(failure);
            }

            @Override
            public void onComplete() {
                finished.complete(new String(
                        result.toByteArray(), StandardCharsets.UTF_8));
            }
        });
        return finished.get(3, TimeUnit.SECONDS);
    }

    public static void main(String[] args) throws Exception {
        AtomicInteger opens = new AtomicInteger();
        byte[] snapshot = "payload-7".getBytes(
                StandardCharsets.UTF_8);

        HttpRequest.BodyPublisher publisher =
                HttpRequest.BodyPublishers.ofInputStream(() -> {
                    opens.incrementAndGet();
                    return new ByteArrayInputStream(snapshot);
                });

        System.out.println("First: " + collect(publisher));
        System.out.println("Second: " + collect(publisher));
        System.out.println("Stream openings: " + opens.get());
        System.out.println("Unknown length: " +
                (publisher.contentLength() < 0));
    }
}
```

Run:

```sh
javac --release 11 -encoding UTF-8 ReplayBodyDemo.java
java ReplayBodyDemo
```

**Exact stdout:**

```text
First: payload-7
Second: payload-7
Stream openings: 2
Unknown length: true
```

### Why These Results Matter

- The same publisher accepts **two independent subscriptions**, and both collect `payload-7`.
- `Supplier<InputStream>` opens **two fresh `ByteArrayInputStream`s**; `opens` becomes 2.
- `ofInputStream` uses a source of unknown length, so `contentLength() < 0`. A negative value **does not mean an error occurred**; it merely means length was not declared upfront.
- Subscribers receive `ByteBuffer` chunks of no fixed size; the example accumulates all bytes before decoding UTF-8.
- `ByteBuffer.duplicate()` maintains an independent read cursor from `original`, yet **does not** copy underlying bytes. The newly allocated `byte[]` owns its data.
- The test intentionally checks only a short string; for large payloads, never buffer everything in RAM without bounds.

**Warning:** the ability to re-subscribe to a standalone publisher **does not prove** retrying a POST is business-safe. The two conditions are independent. Moreover, testing subscriptions manually does not replace real HTTP integration tests covering headers, framing, proxies, TLS, and mid-upload errors.

## 9. Bodies from Custom `Flow.Publisher`: Common Pitfalls

Example:

```java
HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.fromPublisher(myPublisher);
```

This is a **snippet inside a method** where `myPublisher` is a `Flow.Publisher<ByteBuffer>`.

An arbitrary publisher may be:

- A **cold/replayable publisher**: new subscriptions emit identical bytes from the beginning.
- A **hot publisher**: data flows over time and later subscribers receive different slices.
- **Single-subscription only**: the second subscription fails.
- Reading an already-consumed stream/file: the second subscription sees only the tail/EOF.
- Emitting `ByteBuffer`s whose positions were mutated or reused after publishing.

**There is no simple automatic check via `contentLength()` to tell if a publisher is replayable.** Define explicit contracts, test two subscriptions, or use a **body supplier** constructing a fresh publisher per attempt from a stable snapshot.

With `ByteBuffer`, `duplicate()` creates a view with independent position/limit while sharing backing storage. If a custom publisher must replay bytes, hold an immutable `byte[]` snapshot or reopen an immutable file, allocating fresh buffers per subscription per the `Flow` contract. Never reuse an already-published buffer for resending while the HTTP Client may still be reading it.

## 10. Idempotency Keys for POST: What Must Be Guaranteed?

Some APIs support a header like:

```text
Idempotency-Key: 27f44739-8c1c-4a3b-9837-16a7a1c08426
```

Exact header name and syntax **must follow partner documentation**. A key can be used by the server to recognize identical operations and avoid duplicate execution when clients resend after timeouts or transient errors.

### Required Conditions

1. **Server has a contract supporting the key**: simply sending a header named `Idempotency-Key` creates zero idempotency if the server ignores it.
2. **One unique key per logical operation**: a new payment must generate a new key, never reusing a key from another transaction.
3. **Keep the exact same key across retries of the same operation**: never generate a fresh key per attempt if the server must recognize them as the same logical request.
4. **Keep the same payload or server-permitted equivalent semantics**: never reuse a key with a different amount, address, or target entity.
5. **Understand server-side key TTL/retention**: many APIs retain keys only for a limited window; retrying after expiration may fail to deduplicate.
6. **Have a status-lookup path when status is uncertain**: an I/O failure can occur after the server already applied the action.

Illustrative Java 11 snippet building a request inside a method with `URI uri` and `String stableKey`:

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(5))
        .header("Idempotency-Key", stableKey)
        .header("Content-Type", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(
                "{\"amount\":1200}", StandardCharsets.UTF_8))
        .build();
```

This is a **snippet** requiring imports for `HttpRequest`, `Duration`, and `StandardCharsets`. To send in production, the server must enforce a contract for this operation. On retries of **the same operation**, use the **same `stableKey` and same body**, without altering amounts. If the API does not support idempotency, never assume safety merely because the header is present.

### Should `POST` Be Retried After a `409` Response?

**Not by default.** Some servers use `409` to report a key is currently in progress or conflicting; others use `409` for optimistic version conflicts. Read the endpoint documentation and error schema. Do not add `409` to an automatic retry list merely because it looks like a "temporary" 4xx status.

## 11. Classifying Errors and Statuses for a Retry Policy

| Attempt outcome | Sensible default | When is retry possible? |
| --- | --- | --- |
| `200/201` | HTTP-level success; inspect body/business state | Normally do not retry; business status has its own contract |
| `202 Accepted` | Job not necessarily finished | Usually **poll status** instead of resending a side-effecting operation |
| `204 No Content` | HTTP completion with no body | Do not parse body as JSON; normally do not retry |
| `400 Bad Request` | Malformed request | Fix data; do not retry verbatim |
| `401/403` | Auth/authorization | Do not retry blindly; fix credentials/permissions |
| `404 Not Found` | Not found | Per endpoint; do not retry by default |
| `408 Request Timeout` | Server reports request timeout | May consider for idempotent operations with replayable bodies |
| `409 Conflict` | State conflict | Per contract; do not retry by default |
| `422 Unprocessable Content` | Semantically invalid request | Fix request instead of retrying |
| `429 Too Many Requests` | Rate limited | Bounded retry possible, **honoring `Retry-After`** |
| `500/502/503/504` | Server/gateway error | Selective retry if safe, without amplifying outages |
| `IOException` in `sendAsync` | I/O issue | Verify transient vs permanent; retry only if operation is safe |
| `HttpTimeoutException` | Request timed out | Do not assume server never applied it; check idempotency and deadline |
| `ConnectException` | Connection could not be established | May be transient, or wrong address/configuration |
| `SSLHandshakeException` | TLS failed to complete | Usually requires fixing config/certificates; avoid burst retries |
| `CancellationException` | Caller/application cancelled | Normally **do not retry** after cancellation |
| `IllegalArgumentException` when building request | Programming/config bug | Never retry with same input |
| `CompletionException` | Wrapper when future fails | Inspect `getCause()`; do not treat wrapper as root cause |

**Never retry blindly by exception class.** For instance, an `IOException` reading a deleted request body file will not heal after waiting 100 ms; an `SSLHandshakeException` from an invalid certificate requires fixing configuration. The demo uses a simplified policy for clarity, whereas production requires a **clear taxonomy**.

### Do Not Confuse HTTP Errors with Exceptional Completions

`sendAsync(...)` returns `CompletableFuture<HttpResponse<T>>`:

- HTTP `503` received intact → future can complete **normally** with an `HttpResponse` where `statusCode() == 503`.
- Connection/body-read failure → future can complete **exceptionally**, with no valid `HttpResponse`.
- Decoding/mapping inside `thenApply(...)` throws → downstream future also completes exceptionally, yet this is **not necessarily a transport error**.

Inspect statuses on the response branch and causes on the error branch; never rely solely on `exceptionally(...)` to catch `429`/`503`.

## 12. Backoff, Jitter, `Retry-After`, and Time Budgets

Retries must not fire immediately in lockstep after a `503`. If thousands of clients retry at once, an overloaded server gets pushed deeper into failure.

### Capped Exponential Backoff with Jitter

Sample policy (illustrative only, not universal numbers):

```text
Attempt 1: send immediately
After failure 1: wait between 0..200 ms
After failure 2: wait between 0..400 ms
After failure 3: wait between 0..800 ms
...
Never exceed maxBackoff, maxAttempts, or overallDeadline
```

Jitter prevents clients from synchronizing on the same retry instant. You can use `ThreadLocalRandom` or an appropriate random source for bounded backoff jitter; cryptographic RNG is unnecessary for normal backoff.

**At minimum, enforce:**

- `maxAttempts`: total send attempts, e.g., at most 3.
- `maxBackoff`: never wait unboundedly on a single turn.
- **Overall deadline**: total time across attempts + delays must stay within the use case's budget.
- **Concurrency limit**: prevent failed requests from spawning unbounded futures/delayed tasks.
- **Cancellation policy**: stop scheduling further attempts when the caller no longer needs the result.
- **Metrics**: attempt counts, final error, operation, delay, outcome; never log secrets.

### `Retry-After` Has Two Formats

RFC 9110 allows:

```http
Retry-After: 120
```

meaning wait **120 seconds**, or:

```http
Retry-After: Fri, 31 Dec 1999 23:59:59 GMT
```

an **HTTP-date** specifying when to resume. The format examples above illustrate syntax, **not current wall time**.

When handling `429`/`503`, read `response.headers().firstValue("Retry-After")` and parse **both integer seconds and HTTP-dates**, with bounds and error checks. Never parse only integers and default everything else to `0`. If the server's requested wait exceeds the **overall deadline**, normally stop retrying and return an appropriate error rather than holding the request indefinitely.

Headers may be absent, malformed, or altered in transit; always have a fallback policy and clamp absurdly large values against overflow. Never bypass server limits by retrying early merely because local backoff is small.

### Avoid `Thread.sleep` Inside Callbacks

`CompletableFuture.delayedExecutor(delay, TimeUnit.MILLISECONDS)` is included in Java 11 and schedules tasks after a delay without parking a thread just to sleep. For production workloads, a managed `ScheduledExecutorService` provides shutdown hooks, metrics, and delayed-task caps.

Never call `Thread.sleep(2000)` inside `thenApply` or `whenComplete` on an HTTP Client thread. Blocking callbacks lowers throughput and causes cascading delays when many requests fail.

## 13. Deadlines and Cancellation: Attempt Timeout vs Overall Timeout

At least three time limits exist:

1. **`HttpClient.Builder.connectTimeout(Duration)`**: limit for establishing a new connection per API contract.
2. **`HttpRequest.Builder.timeout(Duration)`**: timeout of a single request/attempt.
3. **Overall deadline of the use case**: covers all attempts, backoffs, queue waits, and result processing.

If each attempt has a 5-second timeout and 3 attempts are allowed, total time can **exceed 15 seconds** once backoffs, scheduling, and other steps are included. Hence request timeouts never replace an overall deadline.

### Does `CompletableFuture.orTimeout` Solve Everything?

`orTimeout(t, unit)` has existed since Java 9 and works in Java 11; it completes a future exceptionally upon expiration. However, **future timeout/cancellation does not mean the server never received or processed the request**. Within a retry chain, propagate stop signals to both the scheduler and any in-flight attempt when possible, avoiding an old attempt continuing to send after the caller gave up.

Never auto-retry from a `TimeoutException` branch if the operation is non-idempotent. Even for a POST with a key, verify remaining time and server contract before resending.

### When the Application Stops Mid-Body Send

If the request body is a large stream, clean up resources:

- The HTTP Client may cancel the subscription when the request stops, yet source code must respect `Flow.Subscription.cancel()` and file/stream lifecycles.
- With `ofInputStream`, ensure opened streams are properly closed when the subscriber/HTTP Client stops consuming.
- For custom publishers, handle cancellation, source errors, backpressure, and never reuse handed-off buffers.
- If a user cancels from the UI, stop **scheduling further attempts**. Never interpret an exceptional future as "the server rolled back".

## 14. Reuse the Same `HttpRequest` or Build a New One?

Two valid patterns:

**Approach A — reuse an immutable request** when `BodyPublisher` accurately supports re-subscription:

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .POST(HttpRequest.BodyPublishers.ofString(
                payload, StandardCharsets.UTF_8))
        .build();

// Can call sendAsync with this request across attempts per policy,
// provided the publisher is replayable and retrying the operation is safe.
```

**Approach B — provide a factory creating a fresh request/publisher per attempt**, like `Plan.newRequest()` in the demo:

```java
Supplier<HttpRequest> newRequest = () ->
        HttpRequest.newBuilder(uri)
                .POST(HttpRequest.BodyPublishers.ofString(
                        payload, StandardCharsets.UTF_8))
                .build();
```

Both are **snippets inside a method** assuming `URI uri`, `String payload`, and required imports. Neither defines a retry policy by itself. With streaming bodies, a request factory clarifies opening **fresh inputs**. Yet if the factory still returns the exact same one-shot `Flow.Publisher`, the bug remains.

**Values that must stay invariant across retries of the same operation:** target URI/operation (unless controlled redirects), method, logical payload, idempotency key, content type, auth policy, and target data version. Retrying a POST with the same key but a different body is a severe contract bug.

## 15. Relationship Between Application Retries and Internal HTTP Client Retries

The Java HTTP Client may perform certain internal transport retries, such as connection retries depending on implementation/protocol. However, never rely on a fixed internal retry count or imagine the client understands **business idempotency**. Internal details vary by JDK, HTTP version, and configuration.

The application itself must define:

- Which operations may be retried, and under what conditions.
- Which statuses/exceptions signify transient failures.
- Guaranteed byte-identical replayable bodies.
- Backoff, `Retry-After`, and budgets.
- Mapping responses into business outcomes and preventing double-processing.

Because retries can exist at multiple layers (client, proxy, service mesh, load balancer, application), establish clear **retry ownership** and a total system budget. Retrying at multiple layers simultaneously multiplies real request traffic exponentially.

**In practice:** never assume three `sendAsync` calls from the application equal exactly three wire transmission attempts in every environment; reconcile client and server metrics.

## 16. Testing Retries and Replayability

| Scenario | Expected outcome |
| --- | --- |
| GET, fake returns `503, 503, 200` | Up to 3 attempts, receives `200` |
| GET, fake returns `200` immediately | 1 attempt, no retry |
| GET, fake returns `401` | 1 attempt, no retry |
| POST without idempotency contract, fake returns `503` | 1 attempt, preserves error |
| POST with key contract, replayable body, `503` then `200` | 2 attempts, identical key and payload |
| POST with key but one-shot body, `503` | Does not retry because body is not replayable |
| PUT same URI, body differs between attempts | **Test fails**; retry payload not equivalent |
| `ofInputStream` opens new stream per subscription | Two identical byte sequences, opens = 2 |
| Supplier returns same already-read stream | Second attempt detects missing/corrupt data |
| `fromPublisher` wraps a hot source | Must mark non-replayable or snapshot first |
| Future exceptional with transient `IOException` | Retry only eligible operations |
| Future exceptional due to TLS/config | Never retry blindly |
| `429` with `Retry-After` | Apply appropriate delay and deadline |
| Continuous `503` until maxAttempts exhausted | Returns final error/status; stops sending |
| Caller cancels during backoff | Does not dispatch next attempt |
| Timeout after server processed POST | No duplicate action; use key/reconciliation |
| `202 Accepted` with job ID | Poll status; do not blindly re-POST |

**Separate two test groups:**

- **Policy unit tests:** use a fake `AsyncSender` like `AsyncRetryDemo`. Verify attempt counts, statuses, error handling, policy, and budgets without networking.
- **Replay/transport integration tests:** use `ReplayBodyDemo`, a local HTTP server, or a mock server to verify request body contents across attempts, headers, cancellation, and how `HttpClient` handles failures. Fake senders that merely build `HttpRequest` **do not prove** streams actually emitted accurate bytes.

For production, also run **contract tests** proving the server genuinely supports idempotency keys, retains keys for the expected window, and returns consistent responses/lookups on duplicate requests.

## 17. Common Mistakes

**Mistake 1 — Retrying every `IOException`.** Some I/O errors are permanent or stem from non-replayable bodies; classify accurately and check operation rules.

**Mistake 2 — Assuming an idempotent method makes body replay irrelevant.** A PUT with a one-shot stream cannot guarantee sending the same representation next time.

**Mistake 3 — Assuming a replayable body makes POST safe.** Replayability solves only **re-sending bytes**, not duplicate business side effects.

**Mistake 4 — Adding an `Idempotency-Key` header and turning on retries.** If the server ignores the header or the key TTL expired, deduplication is not guaranteed.

**Mistake 5 — Generating a fresh idempotency key per attempt.** The server sees unrelated operations; preserve the same key across one logical transaction.

**Mistake 6 — Supplier returning the same `InputStream`.** The second attempt hits EOF or leftover tail bytes instead of starting from byte zero. The supplier must open a fresh stream.

**Mistake 7 — File/payload mutated between attempts.** Same key with different bytes causes conflicts or inconsistent state. Snapshot first.

**Mistake 8 — Using `BodyPublisher.contentLength()` to test replayability.** `contentLength()` is byte-count metadata, not proof of multi-subscription support.

**Mistake 9 — Handling only `exceptionally(...)`, ignoring HTTP `429`/`503`.** Those statuses can arrive inside `HttpResponse` of a transport-normal future.

**Mistake 10 — Retrying `200` merely because a business status is not ready.** Distinguish `PENDING` from transient failure; poll status rather than replaying operations.

**Mistake 11 — Retrying `POST` after timeout assuming the server never received it.** The server may already have committed; use keys/reconciliation.

**Mistake 12 — Calling `Thread.sleep` inside `sendAsync` callbacks.** Blocks callback execution threads; use a scheduler/delayed executor.

**Mistake 13 — Unbounded exponential backoff or missing jitter.** Can stall far too long or cause retry storms; enforce caps and deadlines.

**Mistake 14 — Ignoring `Retry-After` or supporting only integer seconds.** RFC also allows HTTP-dates; parse both with bounds.

**Mistake 15 — Bounding only per-attempt timeouts without an overall workflow deadline.** Total duration and resource hold time can exceed SLAs.

**Mistake 16 — Cancelling the future while the retry scheduler keeps firing.** Propagate cancellation state to both retry scheduling and transport.

**Mistake 17 — Logging request bodies/tokens on every attempt.** Increases secret-exposure risk; log redacted metadata only.

**Mistake 18 — Enabling retries at multiple layers without coordination.** Client + proxy + gateway + service all retrying amplifies load.

## 18. Practice Exercises

### Exercise 1 — Determine Retry Safety

For each operation, choose **retryable / do not retry by default / retry only when a specific contract guarantees safety**:

1. GET fetching order status.
2. DELETE removing a resource.
3. PUT replacing a fixed representation.
4. POST creating a payment without an idempotency key.
5. POST creating a payment where the server supports a valid idempotency key and the request body is replayable.
6. PATCH incrementing inventory count by a relative delta.

Explain **method semantics**, **body replayability**, and **server-side deduplication** separately.

### Exercise 2 — Reading Retry Policy Stdout

Run `AsyncRetryDemo.java` and confirm attempt counts `3, 1, 2, 2, 1`. Explain each case: why the first GET needs three attempts, why POST without contract takes one, and why one-shot POST does not retry despite having an idempotency key.

### Exercise 3 — Stream Replayability

Run `ReplayBodyDemo.java` and change the supplier to return a single shared `ByteArrayInputStream` variable every time. Observe/explain why the two subscriptions no longer yield matching payloads. Restore the fresh-stream supplier; compare actual bytes across runs rather than only length.

### Exercise 4 — Adding a Non-Retryable Status

Have fake return `401` on the first GET attempt. Verify the policy does not retry and returns `401`. Explain why expired tokens require controlled auth/refresh flows instead of blindly retrying the same request.

### Exercise 5 — `Retry-After` and Budget

Design a policy for `429 Retry-After: 120` when only 3 seconds remain on the overall deadline. You should **not wait 120 seconds** inside a 3-second SLA use case; return an error/retry-later hint per contract or offload to a separate queueing system.

### Exercise 6 — Multi-Layer Attempt Multiplication

If the application attempts 3 times, a proxy attempts up to 2 times per request, and a backend client attempts 2 times per connection, the worst case can reach **12 attempts**. Explain why retry ownership must be centralized, total attempts capped, and metrics tracked per layer.

### Exercise 7 — Production Readiness

Write a checklist for a POST client sending large JSON bodies:

- Does the operation have a server-supported idempotency key?
- Can the body be snapshotted or reopened as a fresh stream with **identical bytes**?
- Which retryable statuses/errors are permitted?
- Are overall deadline, per-attempt timeout, backoff/jitter, and `Retry-After` configured?
- Are RAM/disk limits, stream closing, cancellation, and metrics in place?
- If a timeout occurs after server processing, how do you query outcome by operation ID?

### Completion Checklist

- [ ] Distinguish safe, idempotent, and body replayability.
- [ ] Understand GET/HEAD are HTTP-safe, PUT/DELETE are idempotent with side effects, and POST/PATCH are not idempotent by default.
- [ ] Know `HttpClient.sendAsync` uses `CompletableFuture` and HTTP 503 can be an I/O-normal response.
- [ ] Understand `BodyPublisher` may be re-subscribed on retries, and emitted data must match.
- [ ] Know `ofInputStream` requires a fresh-stream supplier; `ofFile` requires a stable file; custom publishers must support replay.
- [ ] Do not treat `contentLength` as proof of replayability.
- [ ] Use idempotency keys **per server contract**, stable per operation, without altering bodies.
- [ ] Enforce retry budgets, backoff/jitter, `Retry-After`, deadlines, and cancellation policies.
- [ ] Run and verify the outputs of both Java 11 examples.
- [ ] Never blindly retry side effects after network failures or timeouts.

## 19. Applicable Reference Documentation

1. [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html) — `sendAsync`, future types, and exception handling.
2. [Java SE 11 — HttpRequest.BodyPublisher](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html) — `Flow.Publisher<ByteBuffer>` contract, new subscriptions on resend, length, and buffer lifecycle.
3. [Java SE 11 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html) — `ofString`, `ofByteArray`, `ofFile`, `ofInputStream(Supplier)`, and `fromPublisher`.
4. [Java SE 11 — CompletableFuture](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletableFuture.html) — `handle`, `thenCompose`, `failedFuture`, `delayedExecutor`, and `orTimeout`.
5. [Java SE 11 — Flow.Subscription](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/Flow.Subscription.html) — `request`, `cancel`, and backpressure.
6. [RFC 9110 — HTTP Semantics, Section 9.2](https://www.rfc-editor.org/rfc/rfc9110#section-9.2) — safe/idempotent methods and notes on automatic retries.
7. [RFC 9110 — Retry-After](https://www.rfc-editor.org/rfc/rfc9110#section-10.2.3) — delay-seconds and HTTP-date.
8. [Java SE 25 — HttpClient](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html) — verifying continued presence of HTTP Client APIs on modern LTS JDKs.

**Remember:** asynchronous HTTP retries are safe only when the **operation is permitted to repeat**, the **request body replays identical data**, and the **error/status genuinely qualifies for retry within time and resource budgets**. Java 11 provides `sendAsync`, `CompletableFuture`, and the necessary `BodyPublisher`s, yet POST idempotency, preventing duplicate transactions, and final retry rules must still be **confirmed by application/server contracts**, never guessed from method names or exceptions.