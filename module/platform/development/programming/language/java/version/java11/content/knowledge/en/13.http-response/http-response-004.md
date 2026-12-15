# Handling Business Status Instead of Relying Only on I/O Errors (Java 11)

When using `java.net.http.HttpClient` in **Java 11**, an HTTP call can **be sent and received successfully at the network layer**, yet the server returns `404`, `409`, `429`, or `503`. Similarly, a server can return **`200 OK`** while the body states that the transaction was declined, the order has not been approved, or a job is only queued for processing. Catching `IOException` alone **is not enough** to decide whether a business operation succeeded or failed.

Guiding principle of this lesson:

> **I/O errors**, **HTTP status**, and **business status inside the response body** are three distinct signals. Read, inspect, and map each signal according to the API contract before returning a result to the application.

This topic belongs to the **HTTP Response** group of Java 11. The APIs used in this lesson remain valid in currently maintained JDKs. You can use a supported LTS JDK and compile with `javac --release 11` as long as the compiler still supports targeting Java 11. The lesson does not rely on deprecated mechanisms or Java syntax newer than Java 11.

## 1. Learning outcomes

After this lesson, you will be able to:

1. Distinguish connection/response-reading errors from an HTTP response carrying a specific status code.
2. Use `HttpResponse.statusCode()` to check the endpoint contract, rather than guessing from `try/catch`.
3. Understand why `BodyHandlers.ofString()` **does not automatically interpret** `4xx/5xx`.
4. Distinguish three states: **HTTP success**, **business completion**, and **task only accepted for further processing**.
5. Build an API gateway that maps HTTP status and payload into an explicit business result type.
6. Classify `IOException`, `InterruptedException`, HTTP errors, schema errors, and rejected business states.
7. Write tests for `200`, `202`, `404`, `409`, `503`, and network error scenarios without connecting to the Internet.
8. Place retries, timeouts, logging, and response body limits at the right layer without masking serious errors behind default values.

## 2. Three result layers of an API call

Suppose an application queries order status from a partner API.

| Layer | Question answered | Example | Meaning to the application |
| --- | --- | --- | --- |
| **Transport/I/O** | Was the request sent and a response received? | `IOException` due to connection failure | Not enough information to assert business state |
| **HTTP protocol/status** | What does the server say about the request in HTTP terms? | `200 OK`, `404 Not Found`, `503 Service Unavailable` | Must be interpreted per endpoint |
| **Business outcome** | Was the order approved, declined, or still pending? | `APPROVED`, `DECLINED`, `PENDING` in a successful payload | The actual outcome the use case needs |

Examples of distinct scenarios:

```text
Scenario A: Connection fails
    -> IOException
    -> No HttpResponse available to read statusCode()

Scenario B: HTTP 503 response received
    -> Not necessarily an IOException
    -> response.statusCode() == 503
    -> Gateway classifies as "partner service unavailable"

Scenario C: HTTP 200, body "DECLINED|insufficient_stock"
    -> HTTP request processed and valid response returned
    -> Business outcome: order declined

Scenario D: HTTP 202 Accepted
    -> Server accepted the request
    -> Does not mean the work is already finished
```

**Two uses of "success" are not the same:** success in the **HTTP exchange** does not imply success of the **use case**. This is one of the most common logic bugs in clients integrating payment, order, booking, and workflow APIs.

### Do not infer business outcomes from status without checking the contract

One API may encode business rejection as `409 Conflict` or `422 Unprocessable Content`, while another uses `200` with field `success=false` or `status="REJECTED"`. There is no universal rule forcing every partner to use the same convention. The gateway must know the **endpoint contract** and map it explicitly.

## 3. What does Java 11 `HttpClient` actually return?

Core synchronous exchange:

```java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));

int httpStatus = response.statusCode();
String responseBody = response.body();
```

This is a **code snippet inside a method** that already has `HttpClient client`, `HttpRequest request`, `HttpResponse` and `StandardCharsets` imports, and handles `IOException`/`InterruptedException`. It is not a standalone program.

In Java 11:

- `HttpClient.send(request, bodyHandler)` can **throw `IOException`** if there is a send/receive I/O error.
- `send` can also **throw `InterruptedException`** when the thread is interrupted while waiting.
- If the server sends a `404`/`409`/`503` response and the HTTP exchange completes normally, the call **can return an `HttpResponse`**; that is not automatically an `IOException`.
- `HttpResponse.statusCode()` returns the HTTP code as an `int`.
- `HttpResponse.body()` returns type `T` depending on `BodyHandler<T>`, such as `String`, `byte[]`, `InputStream`, or `Void`.
- Standard `BodyHandlers` **do not inspect the HTTP status to reject a body**. For example, `BodyHandlers.ofString(UTF_8)` will read the content as a `String` even when the server returns `400` or `500`.

Therefore, the structure:

```java
try {
    HttpResponse<String> response =
            client.send(request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

    // CANNOT conclude business success yet here.
} catch (IOException ex) {
    // This is an I/O error, not the place to handle all HTTP 4xx/5xx.
}
```

only illustrates the **transport step**. You must inspect the response after receiving it. This snippet also requires `InterruptedException` to be handled or declared; it is **not a standalone program**.

### HTTP 200 does not guarantee a valid payload

Even when a response returns `200`, the body may be empty, invalid JSON, missing required fields, wrong types, contain an unrecognized business code, or mismatch the requested ID. These are **contract/data errors**, which should not be conflated with the server not finding a resource or with network errors.

## 4. Policy for interpreting HTTP status

Each API gateway should define an **endpoint-specific decision table** rather than applying a single rigid rule across the entire HTTP Client.

| Status / event | What does HTTP say? | Potentially appropriate handling |
| --- | --- | --- |
| `200 OK` | HTTP request succeeded and may have a representation | Decode, validate payload; **check business status** |
| `201 Created` | Resource was created | Read `Location`, ID, or body per contract; do not force every response into `200` |
| `202 Accepted` | Request accepted; processing may not be finished | Return **PENDING/ACCEPTED**, or poll status using a job ID |
| `204 No Content` | Success, response has no content | Do not parse empty JSON; map to result per contract |
| `304 Not Modified` | Conditional/cache result | Requires caching logic; do not treat as a fresh entity |
| `400 Bad Request` | Request syntax/value invalid per API | Validation/integration error |
| `401 Unauthorized` | Valid authentication required | Authentication/authorization error; avoid leaking tokens |
| `403 Forbidden` | Action not permitted | Report permission error; do not blindly retry |
| `404 Not Found` | Resource not found | May return `NOT_FOUND` if endpoint specifies; elsewhere may be an error |
| `409 Conflict` | Conflict with server state | May map to business state `CONFLICT` if contract specifies |
| `422 Unprocessable Content` | Server understood request but cannot process semantically | May carry structured business validation errors |
| `429 Too Many Requests` | Rate limit exceeded | Apply quota, `Retry-After`, and budgeted backoff |
| `500/502/503/504` | Server/gateway-side error | Report remote-service failure; selective retry when safe |
| `IOException` | I/O or connection failure; response may not be received | Classify as **TRANSPORT_FAILURE**, do not fabricate an HTTP status |
| `InterruptedException` | Waiting thread interrupted | Preserve interrupt flag and propagate to caller |
| Malformed body in `200` | HTTP succeeded but data violates contract | Report **BAD_PAYLOAD/CONTRACT_FAILURE**, do not return fake results |

Some endpoints have specialized contracts: for example, `404` when looking up an account may mean "does not exist," whereas `404` from a misconfigured licensing API is a system error. When branching on `statusCode()`, write **conditions appropriate for the specific endpoint** rather than drawing mechanical conclusions from the status code alone.

## 5. Boundary design: HTTP → gateway → domain

Separating responsibilities allows code to be tested without making network calls:

```text
OrderService (business logic)
     |
     v
OrderGateway.find(orderId)
     |
     |-- HttpTransport.get(uri)
     |       |-- HttpClient.send(...)      (real HTTP call)
     |       '-- RawHttpResponse(status, body)
     |
     |-- HTTP status policy               (200, 202, 404, 503 ...)
     |
     |-- Payload decoder/validator        ("APPROVED|paid", JSON ...)
     |
     '-- BusinessResult(Decision, detail)
     |
     v
OrderService knows APPROVED / DECLINED / PENDING / NOT_FOUND
```

**Important boundaries:**

1. **Transport** understands `HttpRequest`, `HttpResponse`, timeouts, charsets, and I/O exceptions, but does not need to know `orderStatus` or what `DECLINED` means.
2. **Gateway** understands the endpoint contract, covering both HTTP status and body schema.
3. **Mapper/decoder** turns the body into a validated data type without making HTTP calls.
4. **Application service** handles business outcomes rather than checking raw HTTP status codes throughout the codebase.

In small applications, the gateway and mapper can live in the same class; there is no need to add unnecessary layers. The primary value is **placing status rules in one well-defined location**, rather than mixing them into UI code or business handlers.

## 6. Complete Java 11 program: HTTP 200 can be business-declined

The example below simulates an order API. It uses simple text responses `APPROVED|paid`, `DECLINED|insufficient_stock`, or `PENDING|manual_review` to avoid installing a third-party JSON library outside Java SE. **This is an illustrative protocol**, not advice to parse real payloads with `|`. For real JSON, use a standard, maintained JSON decoder and validate against a schema.

The program also includes a `JdkHttpTransport` adapter using the real `java.net.http.HttpClient`, while `main` **injects a fake transport** so the entire example runs offline and produces deterministic stdout.

Create the file **`BusinessStatusDemo.java`**:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class BusinessStatusDemo {

    enum Decision {
        APPROVED, DECLINED, PENDING, NOT_FOUND
    }

    static final class BusinessResult {
        final Decision decision;
        final String detail;

        BusinessResult(Decision decision, String detail) {
            this.decision = decision;
            this.detail = detail;
        }
    }

    // HTTP-layer response, not yet a business result.
    static final class RawHttpResponse {
        final int statusCode;
        final String body;

        RawHttpResponse(int statusCode, String body) {
            this.statusCode = statusCode;
            this.body = body;
        }
    }

    interface HttpTransport {
        RawHttpResponse get(URI uri)
                throws IOException, InterruptedException;
    }

    // Real adapter: returns status and body without deciding order outcome.
    static final class JdkHttpTransport implements HttpTransport {
        private final HttpClient client;

        JdkHttpTransport(HttpClient client) {
            this.client = Objects.requireNonNull(client, "client");
        }

        @Override
        public RawHttpResponse get(URI uri)
                throws IOException, InterruptedException {
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(3))
                    .header("Accept", "text/plain")
                    .GET()
                    .build();

            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            return new RawHttpResponse(
                    response.statusCode(), response.body());
        }
    }

    // Fake transport: no network calls, enables testing many branches.
    static final class FakeHttpTransport implements HttpTransport {
        private final Map<String, RawHttpResponse> responses =
                new HashMap<>();

        FakeHttpTransport reply(
                String path, int httpStatus, String body) {
            responses.put(path,
                    new RawHttpResponse(httpStatus, body));
            return this;
        }

        @Override
        public RawHttpResponse get(URI uri) throws IOException {
            if ("/orders/6".equals(uri.getPath())) {
                throw new IOException("Simulated network outage");
            }

            RawHttpResponse response =
                    responses.get(uri.getPath());

            if (response == null) {
                throw new IOException("Missing fake response");
            }
            return response;
        }
    }

    static final class TransportFailure
            extends RuntimeException {
        TransportFailure(String message, Throwable cause) {
            super(message, cause);
        }
    }

    static final class RemoteHttpStatus
            extends RuntimeException {
        final int statusCode;

        RemoteHttpStatus(int statusCode) {
            super("Unexpected remote HTTP status: " + statusCode);
            this.statusCode = statusCode;
        }
    }

    static final class BadPayload extends RuntimeException {
        BadPayload(String message) {
            super(message);
        }
    }

    // Gateway: interprets both HTTP status and business status.
    static final class OrderGateway {
        private final HttpTransport transport;
        private final URI baseUri;

        OrderGateway(HttpTransport transport, URI baseUri) {
            this.transport = Objects.requireNonNull(
                    transport, "transport");
            this.baseUri = Objects.requireNonNull(
                    baseUri, "baseUri");
        }

        BusinessResult find(int orderId) {
            if (orderId <= 0) {
                throw new IllegalArgumentException(
                        "orderId must be positive");
            }

            RawHttpResponse response;
            try {
                URI uri = baseUri.resolve("orders/" + orderId);
                response = transport.get(uri);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new TransportFailure(
                        "Request interrupted", ex);
            } catch (IOException ex) {
                throw new TransportFailure(
                        "I/O failure", ex);
            }

            if (response.statusCode == 404) {
                return new BusinessResult(
                        Decision.NOT_FOUND, "missing");
            }
            if (response.statusCode == 202) {
                return new BusinessResult(
                        Decision.PENDING, "accepted");
            }
            if (response.statusCode != 200) {
                throw new RemoteHttpStatus(
                        response.statusCode);
            }

            return parseBusinessStatus(response.body);
        }

        private BusinessResult parseBusinessStatus(String body) {
            if (body == null) {
                throw new BadPayload("Missing response body");
            }

            int separator = body.indexOf('|');
            if (separator <= 0
                    || separator == body.length() - 1
                    || body.indexOf('|', separator + 1) >= 0) {
                throw new BadPayload("Malformed response body");
            }

            String code = body.substring(0, separator).strip();
            String detail = body.substring(separator + 1).strip();
            if (detail.isEmpty()) {
                throw new BadPayload("Missing detail");
            }

            switch (code) {
                case "APPROVED":
                    return new BusinessResult(
                            Decision.APPROVED, detail);
                case "DECLINED":
                    return new BusinessResult(
                            Decision.DECLINED, detail);
                case "PENDING":
                    return new BusinessResult(
                            Decision.PENDING, detail);
                default:
                    throw new BadPayload(
                            "Unsupported business status: " + code);
            }
        }
    }

    private static String describe(OrderGateway gateway, int id) {
        try {
            BusinessResult result = gateway.find(id);
            return id + ": " + result.decision
                    + " / " + result.detail;
        } catch (RemoteHttpStatus ex) {
            return id + ": HTTP_ERROR / " + ex.statusCode;
        } catch (TransportFailure ex) {
            return id + ": TRANSPORT_ERROR / " + ex.getMessage();
        } catch (BadPayload ex) {
            return id + ": BAD_PAYLOAD / " + ex.getMessage();
        }
    }

    public static void main(String[] args) {
        FakeHttpTransport fake = new FakeHttpTransport()
                .reply("/orders/1", 200, "APPROVED|paid")
                .reply("/orders/2", 200,
                        "DECLINED|insufficient_stock")
                .reply("/orders/3", 200,
                        "PENDING|manual_review")
                .reply("/orders/4", 404, "not found")
                .reply("/orders/5", 503, "service unavailable")
                .reply("/orders/7", 200, "UNKNOWN|unexpected")
                .reply("/orders/8", 202, "")
                .reply("/orders/9", 409, "conflict");

        OrderGateway gateway = new OrderGateway(
                fake, URI.create("https://api.example.invalid/"));

        for (int id = 1; id <= 9; id++) {
            System.out.println(describe(gateway, id));
        }
    }
}
```

### Run commands

Use a currently maintained JDK with `javac` supporting `--release 11`:

```sh
javac --release 11 -encoding UTF-8 BusinessStatusDemo.java
java BusinessStatusDemo
```

**Deterministic stdout of the program:**

```text
1: APPROVED / paid
2: DECLINED / insufficient_stock
3: PENDING / manual_review
4: NOT_FOUND / missing
5: HTTP_ERROR / 503
6: TRANSPORT_ERROR / I/O failure
7: BAD_PAYLOAD / Unsupported business status: UNKNOWN
8: PENDING / accepted
9: HTTP_ERROR / 409
```

`main` makes no real HTTP connections. Data is retrieved through `FakeHttpTransport` and a URI with a `.invalid` domain used as an illustrative name. Thus, the demo does not depend on accounts, partner APIs, DNS, or the Internet.

### Explaining the 9 cases

| ID | Simulated response/event | Business result or error | Why? |
| --- | --- | --- | --- |
| 1 | HTTP `200`, `APPROVED|paid` | `APPROVED` | Both the HTTP contract and business payload are valid |
| 2 | HTTP `200`, `DECLINED|insufficient_stock` | `DECLINED` | **HTTP 200 yet business-declined** |
| 3 | HTTP `200`, `PENDING|manual_review` | `PENDING` | Awaiting review, not yet completed |
| 4 | HTTP `404` | `NOT_FOUND` | Example lookup contract defines 404 as not found |
| 5 | HTTP `503` | `HTTP_ERROR / 503` | HTTP response received, but server unavailable |
| 6 | Simulated `IOException` | `TRANSPORT_ERROR` | No valid response received to read status |
| 7 | HTTP `200`, code `UNKNOWN` | `BAD_PAYLOAD` | Data violates the accepted business status contract |
| 8 | HTTP `202` | `PENDING` | Server has only accepted the request |
| 9 | HTTP `409` | `HTTP_ERROR / 409` | Sample gateway has no rule turning `409` into a business result |

Paths **2, 5, and 6** are the core takeaway: a single `catch(IOException)` cannot distinguish business rejection, HTTP errors, and connection loss.

### Notable code principles

**`JdkHttpTransport`** performs the actual HTTP work: builds the request, applies the timeout, and receives the response string and status. It **does not know** what a `"DECLINED"` string means.

**`OrderGateway`** knows the specific contract: `404` → `NOT_FOUND`, `202` → `PENDING`, `200` → decode business status, and any other status → `RemoteHttpStatus`. For a different API, these rules must change per partner documentation.

**`parseBusinessStatus`** is a pure data mapper. It checks the delimiter, non-empty detail, and `APPROVED/DECLINED/PENDING` codes. An unknown code triggers `BadPayload` rather than silently defaulting to `APPROVED`.

**`TransportFailure`** wraps `IOException` and `InterruptedException` while preserving the **cause**. When catching interruption, the code restores the interrupt flag via `Thread.currentThread().interrupt()`.

**`describe`** only formats results into illustrative lines. In a real application, the UI or service should consume typed results and classified exceptions rather than parsing log strings.

## 7. Replacing the fake with a real `HttpClient`

Once you have an accessible real HTTP server, you can create the client and inject the adapter:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpTransport transport = new JdkHttpTransport(client);

OrderGateway gateway = new OrderGateway(
        transport, URI.create("https://partner.example/"));
```

This snippet **is not a standalone program**: the `HttpTransport`, `JdkHttpTransport`, and `OrderGateway` interfaces/classes are in the program from section 6. Replace the illustrative URI with the real endpoint, and verify TLS/auth policy, body schema, timeouts, and the partner's HTTP contract.

When swapping transports, **the gateway and domain do not have to rewrite networking logic**. You only need to ensure the body format the mapper receives matches the real API. In real products, payloads are typically JSON and need a proper JSON parser/schema rather than splitting on `|`.

### Why separate `RawHttpResponse` from the domain?

An `HttpResponse<String>` holds many HTTP details such as status, headers, request, URI, and protocol version. If services depend directly on `HttpResponse`, every layer has to understand status codes. `RawHttpResponse` in the example is an intentionally small intermediate data type, sufficient for the gateway to work; `BusinessResult` is the type suited to the use case.

If retrying by `Retry-After` or propagating a correlation ID is needed, transport can pass a **selected subset of headers** into `RawHttpResponse`. Do not pass entire sensitive requests/responses deep into the domain by default.

## 8. Real-world JSON data: two status layers often coexist

Many APIs return JSON like:

```json
{
  "success": false,
  "code": "PAYMENT_DECLINED",
  "message": "Card rejected",
  "requestId": "req-123"
}
```

That payload may accompany HTTP `200`, `400`, or `422`, depending on the contract. When designing a gateway, you must:

1. Define the **accepted HTTP statuses** for each endpoint.
2. Verify `Content-Type` and the specified encoding, usually UTF-8 JSON.
3. Decode JSON with a currently maintained parser library and validate the schema (correct `boolean`, `String`, required fields).
4. Interpret `success`/`code`/`status` into a business enum or result type.
5. Distinguish **business validation errors** from **contract failures** if returned data is malformed.
6. Do not expose raw partner messages to end users if they may contain sensitive details or unvetted content.

Java 11's `HttpClient` **does not automatically map JSON to domain objects** just because `BodyHandlers.ofString()` is used. The `String body = response.body()` step only decodes bytes to text; JSON parsing and validation happen afterward.

### Example schema/policy

| HTTP status | JSON business fields | Gateway returns |
| --- | --- | --- |
| `200` | `success=true` + valid entity | `APPROVED` or domain entity |
| `200` | `success=false, code=PAYMENT_DECLINED` | `DECLINED`, **does not** throw `IOException` |
| `200` | Missing `success` or wrong data type | `BAD_PAYLOAD / CONTRACT_FAILURE` |
| `202` | `jobId` and `status=QUEUED` | `PENDING` with job ID if contract specifies |
| `400` / `422` | Valid validation error list | Structured validation result; do not parse as a success entity |
| `409` | `code=VERSION_CONFLICT` | Business conflict if explicitly defined by contract |
| `503` | Server error response | Remote service error; consider safe retry |

**Note:** This example does not prescribe a universal standard for every API. If a partner returns `success=false` on HTTP `200`, follow the contract rather than guessing.

### When is a `200` response still an error to report?

Two different kinds of incidents:

- `200 + DECLINED` is a **potentially completely valid business outcome**. It is not necessarily a software bug.
- `200 + invalid JSON/schema body` is a **contract/data error**. It cannot be trusted to proceed normally.

A well-designed gateway lets services distinguish the two without scattered string checks.

## 9. Separating transport, HTTP, and business exceptions

Exception/result design should clarify who can handle each case.

| Category | Examples | Handling approach |
| --- | --- | --- |
| **Transport failure** | DNS error, cannot connect, error reading body | Report service temporarily unavailable, log cause, conditional retry |
| **Interruption/cancellation** | Thread interrupted during `send` | Preserve interrupt flag, stop/escalate to caller as required |
| **Remote HTTP status** | `503`, `429`, `401`, `409` | Branch by status + endpoint contract |
| **Business rejection** | `DECLINED`, `OUT_OF_STOCK`, `LIMIT_EXCEEDED` | Normal business outcome that can be shown/explained |
| **Business pending** | `202 Accepted`, `status=PENDING` | Return pending status or track job |
| **Contract/payload failure** | Bad JSON, missing schema field, unknown code, ID mismatch | Report integration error; do not guess data |
| **Application input validation** | Non-positive ID, invalid URL config | Reject input before making a network call |

Not every project needs seven exception subclasses. Sealed outcomes can be used in newer Java versions, but since this lesson targets Java 11, the example uses only **enums, regular classes, and exceptions** (compatible with `--release 11`). What matters is **not collapsing all states into a single `boolean success`** or hiding all failures behind `Optional.empty()`.

### Do not catch `Exception` and return "success"

Anti-example:

```java
try {
    return callPartner();
} catch (Exception ex) {
    return new OrderResult(true);
}
```

This is solely an **anti-example inside a method**, not recommended code. If a network timeout or malformed JSON causes the method to return `true`, the application misreads the transaction state. In systems with side effects or money, this confusion can cause severe bugs.

A safer default is to **reflect an indeterminate state** and propagate the error to the appropriate handling boundary; do not claim the transaction failed or succeeded if the server may have processed it and the response was lost.

## 10. Checking status and body in the right order

Illustrative flow inside an API gateway:

```text
1. Send request.
2. If no response due to I/O error:
      -> TRANSPORT_FAILURE
3. If response received:
      -> Read statusCode().
4. Based on the contract:
      -> 200: decode body to DTO, validate, map business result.
      -> 202: PENDING/ACCEPTED if endpoint permits.
      -> 204: do not parse body as an entity; map per contract.
      -> 404: NOT_FOUND or ERROR depending on use case.
      -> 409/422: check if error payload matches a valid schema.
      -> 429/503: classify remote failure, apply retry policy.
      -> undefined status: ERROR/UNEXPECTED_STATUS.
5. Pass classified result to application service.
```

Some errors can occur while decoding the body or reading a stream after headers/status are already known. Those still fall under **transport/body processing** if they are `IOException`; a JSON parse failure is **data/contract**. When using a streaming `BodyHandler`, the timing of errors can differ from `BodyHandlers.ofString()`, which reads all text before returning.

### Why not use the rule "status less than 400 means success"?

The rule `statusCode() < 400` misses important distinctions:

- `202` has only **accepted** the request; the job may not be finished.
- `204` has no response content to map into a DTO.
- `304` relates to caching/conditional requests.
- `200` can carry a business outcome of `DECLINED`.

You can start by grouping statuses (2xx/4xx/5xx), but the **final step must follow the endpoint contract**. Do not treat a coarse check as confirmation that the use case succeeded.

## 11. Asynchronous `sendAsync` while still classifying status

Java 11 also supports `HttpClient.sendAsync`, returning `CompletableFuture<HttpResponse<T>>`. In this mode, a response containing HTTP `503` can still complete the future **normally** with an `HttpResponse` object; it is not an exceptional completion by default.

Illustrative snippet inside an **adapter class** that already has `HttpClient client`, `HttpRequest request`, and `mapResponse(...)`:

```java
CompletableFuture<BusinessResult> resultFuture =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8))
              .thenApply(response -> mapResponse(
                      response.statusCode(), response.body()));
```

This is an **illustrative snippet, not a standalone program**; `mapResponse` is an application-written adapter method interpreting status and payload; import `CompletableFuture` and the HTTP types.

Distinguish carefully:

- HTTP `503` returns a response → `thenApply` **still runs**, since the upstream future completed normally.
- `mapResponse` can choose to throw `RemoteHttpStatus` → the downstream future completes exceptionally with this business/integration error.
- Network errors cause `sendAsync`'s future to complete exceptionally; `thenApply` will **not run** with a fake response.
- `future.join()` on a failed future typically throws `CompletionException` wrapping the cause; classify the **underlying cause**, rather than just printing the wrapper class name.

An illustrative asynchronous error-handling pattern:

```java
resultFuture.whenComplete((result, failure) -> {
    if (failure != null) {
        // Record classified error; avoid logging sensitive tokens/bodies.
        return;
    }
    // Use result.decision to handle the use case.
});
```

This snippet is also **not a standalone program**. `whenComplete` is a callback for observing outcomes; if you need to turn an error into a result type, use `handle`/`exceptionally` deliberately while preserving cause information.

### Choosing an executor for mapping

Simple mapping can use `thenApply`; if JSON decoding is heavy or CPU-intensive, use `thenApplyAsync(..., executor)` with an appropriately bounded executor. Do not run long business logic or unbounded blocking operations on HTTP processing threads. Also do not rely on future cancellation to assert that the server has not processed the request.

## 12. Timeouts, retries, and idempotency: do not turn I/O errors into duplicate transactions

An I/O error after sending a request **does not prove the server did not process it**. For instance, a client POSTs a payment, the server receives the command and updates data, and the connection drops before the response returns. If the client retries unconditionally, it may create two transactions.

A retry policy must consider at least:

1. **Method and side effects:** GET is usually idempotent; POST may not be. Do not retry based on HTTP status alone.
2. **Which error:** `IOException`, `429`, `503`, or other codes per contract. `400`/`401` usually require fixing the request or credentials rather than retrying indefinitely.
3. **Presence of an idempotency key:** if the endpoint supports one, use a stable key when retrying the same operation.
4. **Attempt count and deadline:** bound retry count, backoff, jitter, total timeout, and in-flight requests.
5. **Quota/throttling:** read `Retry-After` when appropriate and avoid overloading the partner.
6. **Status tracking:** for `202` or a response lost after the server may have processed it, look for a status-query or correlation-ID mechanism instead of resending a side-effecting operation.

Example with `HttpRequest` on Java 11:

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .GET()
        .build();
```

This is a **snippet** requiring a valid `URI uri` and imports `HttpRequest`, `Duration`. The timeout is explicitly declared, but a timeout **does not automatically decide** retries or business outcomes.

`HttpClient.Builder.connectTimeout` sets the timeout for establishing a connection when opening a new connection is required; `HttpRequest.Builder.timeout` sets the request response timeout. In real applications, also account for the overall use-case deadline, proxy/server timeouts, connection limits, and future wait times. There is no single default value suitable for every system.

## 13. Reading error bodies properly without letting large bodies break the system

When the server returns `4xx/5xx`, the body may be a JSON error object, an HTML error page, plain text, or empty. Do not use the success-entity mapper to parse error bodies by default.

For example, if an error body contains:

```json
{
  "code": "RATE_LIMITED",
  "message": "Too many requests",
  "retryAfterSeconds": 15
}
```

the gateway can interpret a dedicated **ErrorDto** per schema. Still, do not blindly trust content from the server: fields may be missing, mistyped, or contain data that should not be logged or displayed verbatim. Rely on **status + schema + policy**.

### `BodyHandlers.ofString` does not enforce an application size limit out of the box

`BodyHandlers.ofString(UTF_8)` typically accumulates the body into a `String`, so it can consume significant RAM on large or untrusted responses. If the API may return large payloads, consider `BodyHandlers.ofInputStream()` or a custom `BodyHandler`/`BodySubscriber` to read as a stream, enforce a byte cap, and close resources.

Do not use `String.length()` to infer network size: a single Unicode character can take multiple UTF-8 bytes. If capping the body at 1 MiB, check **the number of bytes read**. For error bodies, you can limit the portion saved for logging while still managing the connection/stream per library policy.

### Protecting information in errors

- Do not log `Authorization` headers, API keys, cookies, access tokens, or payment details.
- Use request/correlation IDs for tracing without logging entire payloads.
- Do not display raw HTML error pages from partners directly to users.
- For error responses, log **status, sanitized endpoint, duration, request ID, and error category**, rather than the full body.
- If endpoint addresses can be controlled externally, enforce SSRF controls and redirect policies.

## 14. Organizing business result types

In Java 11, an enum and an immutable class are enough to build meaningful results. You might choose:

```java
enum Decision {
    APPROVED, DECLINED, PENDING, NOT_FOUND
}
```

For use cases needing finer distinctions, a result class can carry **status kind, data, structured error code, tracking ID, and expiration**, keeping only fields needed by the business. Depending on the domain:

- `APPROVED`: processed and valid.
- `DECLINED`: a confirmed business decision, not a technical error.
- `PENDING`: requires continued tracking; cannot report a final result.
- `NOT_FOUND`: target object was not found.
- `UNKNOWN`/`INDETERMINATE`: outcome unknown due to lost response or contract failure — **do not automatically turn into DECLINED**.

A common pitfall is designing only `boolean isSuccess()`. When both `PENDING` and `DECLINED` exist, a single boolean cannot convey enough information for retries, UX, metrics, and downstream actions.

### Should `404` be turned into `Optional.empty()`?

Only when the resource-lookup endpoint and domain genuinely treat "not found" as a normal outcome. On a payment status verification API, `404` might indicate a wrong transaction ID or incomplete synchronization; a separate contract is needed. Do not return `Optional.empty()` for `IOException`, `401`, `503`, or malformed payloads, as that hides critical failures.

## 15. Essential test suite

The `BusinessStatusDemo` example already covers 9 fixed cases. In a real project, expand by category:

| Test group | Scenarios | What to verify |
| --- | --- | --- |
| Transport | DNS/network failure, socket timeout, connection reset | Mapped to `TRANSPORT_FAILURE`, cause and metric preserved |
| HTTP status | `200`, `201`, `202`, `204`, `404`, `409`, `429`, `503` | Mapped accurately per endpoint contract |
| Success payload | Valid JSON/schema, null fields, wrong types, unknown business code | Validator/mapper determines outcome or contract failure |
| Business outcome | `APPROVED`, `DECLINED`, `PENDING` | HTTP 200 is not confused with "approved" |
| Error body | Empty body, HTML, JSON with different schema | Not parsed as success entity, raw body not leaked |
| Interruption | Thread interrupted during `send` | Signal preserved and stopped or propagated appropriately |
| Retry | GET/POST, idempotency key, `429 Retry-After`, `503` | Retries only when safe, with limits |
| Async | Future with 503 response, future completing exceptionally | `thenApply` and exceptional completion behave distinctly |
| Contract | Partner changes field/status codes | Tests catch drift early |
| Security | URL/token/header containing secrets | Sensitive data stripped from logs |

**Testing strategy:** unit test the gateway using a fake transport; unit test the pure-data mapper; integration test `JdkHttpTransport` against a local/mock HTTP server; contract test with schemas/fixtures or controlled test environments. A fake transport **does not prove TLS, proxy, DNS, or HTTP/2 work**; that belongs to integration testing.

## 16. Common mistakes

**Mistake 1 — Using only `catch(IOException)` to detect all failures.** `4xx/5xx` usually still return `HttpResponse`. Read `statusCode()`.

**Mistake 2 — Treating `statusCode() == 200` as order approved.** `200` only says the HTTP request succeeded. The body may still say `DECLINED` or `PENDING`.

**Mistake 3 — Parsing every body as the success DTO.** Error bodies often have a different schema. Select parser/mapping by status and endpoint.

**Mistake 4 — Treating `202 Accepted` as transaction finished.** It may mean only queued for processing. Poll or check status using a job ID when required by contract.

**Mistake 5 — Returning `Optional.empty()` for network failure, 404, 503, and bad bodies alike.** Loses the ability to distinguish not found from system outages.

**Mistake 6 — Auto-retrying POST after a timeout.** The server may have processed the request. Check idempotency and state before resending.

**Mistake 7 — Forgetting `InterruptedException`.** When translating exceptions, you may need `Thread.currentThread().interrupt()` to avoid losing the interrupt signal.

**Mistake 8 — Treating `sendAsync` like `send`.** Failed futures require handling exceptional completion; HTTP 503 may still complete normally with a response.

**Mistake 9 — Assuming `BodyHandlers.ofString()` automatically parses JSON or rejects `4xx`.** It only produces a `String` from bytes and applies no business policy.

**Mistake 10 — Failing to check unknown business enum/status codes.** Partners may add new statuses; do not default them to `APPROVED`.

**Mistake 11 — Assuming `204 No Content` always carries a parseable success body.** This status has no response content; handle per contract.

**Mistake 12 — Forgetting response size limits.** Overly large bodies can cause memory pressure. For untrusted sources, establish a size budget.

**Mistake 13 — Logging entire error responses.** May expose tokens, PII, or confidential data. Log required metadata with redaction.

**Mistake 14 — Duplicating HTTP business policies in every service.** Every place behaves differently and is hard to maintain. Centralize in the gateway and test against the contract.

## 17. Practice exercises

### Exercise 1 — Classify error layers

For the following situations, identify **transport**, **HTTP status**, or **business outcome**:

1. `HttpClient.send` throws `IOException`.
2. `503` response with body "Service unavailable".
3. `200` response with body `DECLINED|insufficient_stock`.
4. `200` response with an unparseable body.
5. `202` response with a job ID.

Hint: each situation may need different handling; **do not** collapse all five into the same `false`.

### Exercise 2 — Extend `FakeHttpTransport`

Add these cases:

- `/orders/10` → HTTP `200`, body `APPROVED|`: must report `BAD_PAYLOAD` due to missing detail.
- `/orders/11` → HTTP `204`, empty body: define the contract explicitly; with the current demo gateway, the status is not accepted so it reports `HTTP_ERROR`/unexpected status.
- `/orders/12` → HTTP `200`, body `"DECLINED|limit_exceeded"`: must return `DECLINED`, not throw `IOException`.
- `/orders/13` → HTTP `429`: report remote rate-limit status; if implementing retries, include backoff and cap policies.

### Exercise 3 — Real JSON and domain enum

Suppose an API returns:

```json
{
  "orderId": 7,
  "status": "DECLINED",
  "reason": "OUT_OF_STOCK"
}
```

Design a DTO, JSON decoder, and mapper from the `status` string to a business enum. Verify `orderId` matches the request, and handle unknown statuses, nulls, and missing fields. Do not modify the `JdkHttpTransport` layer to know about a new domain status.

### Exercise 4 — Create a status policy for another endpoint

A customer lookup endpoint defines `404` as non-existent, `200` returns the customer, and `503` signals temporary outage. Design a mapping to `Optional<Customer>` or an explicit result type. Why cannot `Optional.empty()` be returned for `503`?

### Exercise 5 — Async handling

With `sendAsync`, describe the difference between:
- a future completing normally with a `503` response;
- a future completing exceptionally due to `IOException`;
- an HTTP-valid `200` response where the mapper throws `BadPayload`.

Show where `thenApply` and `whenComplete` are used, and how to unwrap the cause from `CompletionException`.

### Exercise 6 — Plan a retry strategy

A payment creation command uses POST; the client times out before receiving a response. Propose an idempotency key mechanism, status query, retry limits, and how the UI should display an **indeterminate** state instead of guessing "failed" or "succeeded".

### Completion checklist

- [ ] Know that `IOException` is not equivalent to all HTTP error codes.
- [ ] Read and interpret `HttpResponse.statusCode()` per the endpoint contract.
- [ ] Do not treat `200 OK` as proof that the business outcome was approved.
- [ ] Distinguish `202 Accepted`/`204 No Content` from a complete entity response.
- [ ] Do not treat `BodyHandlers.ofString()` as a JSON mapper.
- [ ] Run `BusinessStatusDemo.java` on a Java 11-compatible JDK and verify the 9 output lines.
- [ ] Have fake tests for HTTP error, transport error, business rejection, pending, and bad payload.
- [ ] Understand interrupt flag restoration, async exceptional completion, and retry idempotency.
- [ ] Do not mask network errors with `Optional.empty()` or assume the transaction failed.
- [ ] Apply timeouts, body limits, schema validation, and redacted logging.

## 18. Official references

1. [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): `send`, `sendAsync`, `IOException`, `InterruptedException`, and response types.
2. [Java SE 11 — HttpResponse](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html): `statusCode()`, `headers()`, `body()`.
3. [Java SE 11 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): standard handlers, noting especially that they **do not inspect HTTP status**.
4. [Java SE 11 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): URI, method, headers, request timeout.
5. [Java SE 11 — CompletableFuture](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletableFuture.html): handling async stages and failed futures.
6. [Java SE 25 — HttpClient](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html): confirms standard HTTP APIs continue on modern LTS JDKs.

**Conclusion:** do not let `catch(IOException)` decide business status. With Java 11 HTTP Client, **separate I/O errors from HTTP status**, then **interpret the payload per the API contract** to return an explicit business outcome. Getting HTTP `200` does not mean business approval; getting HTTP `503` does not mean the client threw an exception; and a timeout alone is not enough to claim the server never executed the action.