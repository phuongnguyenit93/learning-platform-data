# Separating HTTP Transport from Business Data Mapping (Java 11)

Java 11 introduces `java.net.http.HttpClient` into the standard Java SE API. `HttpClient` handles **sending HTTP requests and receiving responses**; the result can be `HttpResponse<String>`, `HttpResponse<byte[]>`, `HttpResponse<InputStream>`, or another type depending on the `BodyHandler`. However, a JSON string or response bytes are **not yet business objects** of the application.

When writing a program that integrates with an external API, you need to distinguish these responsibilities:

- **HTTP transport:** building requests, connecting, TLS, timeouts, sending/receiving HTTP, retrieving status, headers, body, and handling network errors.
- **HTTP/API adapter (gateway):** understanding the endpoint contract, deciding `200` is success, what `404` means, and how other error codes are represented.
- **Payload decoder and mapper:** reading the data format (for example, JSON into a DTO), checking types/required fields, and converting the DTO into a **business model**.
- **Application/domain service:** executing use cases with business objects without needing to know about `HttpRequest`, `HttpResponse`, or HTTP details.

Separating these layers makes it easy to swap API providers, write tests without network calls, handle errors accurately, and protect business logic from transport-format changes. This knowledge **still applies to Java 11 and currently maintained JDKs**; the lesson does not rely on legacy APIs.

## 1. Objectives

After this lesson, you will be able to:

1. Explain why `HttpResponse<String>` should not be used as a business data type.
2. Organize an API call flow through `HttpTransport` → `ApiGateway` → `PayloadMapper` → `Service`.
3. Build a Java 11 adapter using `HttpClient` and `HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)`.
4. Interpret `2xx`, `404`, `4xx`, and `5xx` according to the **endpoint contract**, instead of parsing every body as valid data.
5. Separately handle network errors, invalid responses, missing or malformed business data, and not-found cases.
6. Use dependency injection to pass a **fake transport** into tests without calling a real API.
7. Know where to place timeouts, retries, authentication, body limits, and JSON/DTO/domain mapping rules.
8. Apply a similar model with `sendAsync` while preserving the boundary between I/O and business logic.

## 2. Viewing the Same Result Across Four Layers

Suppose the system queries a user with ID `7`:

```text
PersonService.findSummary(7)
             |
             v
PersonGateway.find(7)          <-- business-facing interface
             |
             +--> HttpTransport.get(URI, timeout)
             |           |
             |           +--> HttpClient.send(...)   <-- HTTP transport
             |           +--> HTTP status/headers/body
             |
             +--> API status policy (200 / 404 / 503 ...)
             |
             +--> Payload decoder: text/JSON -> DTO
             |
             +--> PersonMapper: DTO -> Person
             v
Optional<Person>
             |
             v
"Found: 7 / Lan Anh"
```

This is a **diagram of responsibilities**, not a mandatory framework. In a small program you can group several classes in one file; in a larger project you should usually separate them into packages/modules. What matters is the **direction of dependencies**: business logic sees only contracts meaningful to it.

### Responsibility Assignment Table

| Task | Appropriate Place | Why |
| --- | --- | --- |
| Creating `HttpClient`, HTTPS connections, managing timeouts, redirects, proxy | HTTP transport | These are communication mechanics, not business rules |
| Building `HttpRequest`, receiving `HttpResponse` | HTTP transport | Changing how communication happens will not force changes in the domain |
| Interpreting status `200/404/503` per the endpoint contract | API gateway/adapter | The same `404` code can carry different meanings across endpoints |
| Decoding JSON into DTOs per schema | Payload decoder | A data-formatting detail of the provider |
| Checking required fields, translating status codes to business enums | Mapper / anti-corruption layer | Reduces leakage of partner models into the domain |
| Computing, making decisions, and displaying business data | Service / domain | Does not need to know HTTP status, headers, or JSON libraries |
| Defining retry policy on network errors / `429` / `503` | Gateway / transport policy | Requires knowledge of HTTP, idempotency, and safety of resending |
| Writing tests on business objects | Service + fake gateway | Runs fast, is network-independent, and yields deterministic results |

**There is no rule that "all 2xx codes are the same":** one endpoint returns `200` with data, while another may use `201`, `202`, or `204`. The adapter must interpret the exact **API contract being integrated**; the illustrative example below deliberately requires `200` for a GET returning data.

## 3. Why Should You Not Mix HTTP with Mapping?

The snippet below is a **counter-example**, illustrating an organization lacking boundaries (not a standalone program):

```java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() == 200) {
    // Parse response.body() and build business data directly here.
    // Then continue processing the use case inside the same method.
}
```

When code simultaneously makes HTTP calls, parses payloads, and applies business rules, three kinds of changes affect the same method:

- Changing TLS, timeouts, or authentication mechanisms can force edits to business logic.
- Renaming a JSON field from `full_name` to `displayName` can affect the HTTP-calling layer as well.
- Testing business rules requires connecting to a real API or mocking many unrelated details.
- A `500` error can accidentally get parsed as a success DTO, causing confusing exceptions.

An easily misunderstood point in Java 11: **`HttpResponse.BodyHandlers.ofString()` only converts response bytes into a `String`**; it does not turn JSON into `Person` and does not validate business schemas. Standard `BodyHandler`s do not automatically reject bodies based on HTTP status; calling code must inspect `response.statusCode()`. Likewise, `HttpClient.send()` can return an `HttpResponse` carrying `404` or `503` as a normal HTTP result; those codes **do not automatically turn into `IOException`**.

## 4. Complete Java 11 Example: Transport, Gateway, Mapper, and Service

To run **without network access**, the program uses a fake transport providing fixed responses. It also includes the **`JdkHttpTransport` adapter actually using `java.net.http.HttpClient`** so you see where the real connection plugs in. The payload intentionally uses the **`id|name`** format for brevity and visual inspection: this is **not a JSON parser**, nor a recommended format for production.

Create the file **`HttpLayersDemo.java`**, containing all of the following code:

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
import java.util.Optional;

public class HttpLayersDemo {

    // 1. Transport contract: knows nothing about Person or business rules.
    interface HttpTransport {
        RawResponse get(URI uri, Duration timeout)
                throws IOException, InterruptedException;
    }

    static final class RawResponse {
        final int statusCode;
        final String body;

        RawResponse(int statusCode, String body) {
            this.statusCode = statusCode;
            this.body = body;
        }
    }

    // 2. Real HTTP transport, using only standard Java 11 APIs.
    static final class JdkHttpTransport implements HttpTransport {
        private final HttpClient client;

        JdkHttpTransport(HttpClient client) {
            this.client = Objects.requireNonNull(client, "client");
        }

        @Override
        public RawResponse get(URI uri, Duration timeout)
                throws IOException, InterruptedException {
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(timeout)
                    .header("Accept", "text/plain")
                    .GET()
                    .build();

            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            return new RawResponse(
                    response.statusCode(), response.body());
        }
    }

    // 3. Fake for testing: no HTTP server and no network needed.
    static final class FakeHttpTransport implements HttpTransport {
        private final Map<String, RawResponse> responses =
                new HashMap<>();

        void reply(String path, int statusCode, String body) {
            responses.put(path, new RawResponse(statusCode, body));
        }

        @Override
        public RawResponse get(URI uri, Duration timeout)
                throws IOException {
            RawResponse response = responses.get(uri.getPath());
            if (response == null) {
                throw new IOException("No fake for " + uri.getPath());
            }
            return response;
        }
    }

    // 4. Domain model: completely free of HttpResponse.
    static final class Person {
        final long id;
        final String name;

        Person(long id, String name) {
            this.id = id;
            this.name = name;
        }
    }

    // 5. Payload mapping per illustrative contract "id|name".
    static final class PersonTextMapper {
        Person map(String payload) {
            if (payload == null) {
                throw new IllegalArgumentException("Invalid person payload");
            }

            int separator = payload.indexOf('|');
            if (separator <= 0
                    || separator == payload.length() - 1
                    || payload.indexOf('|', separator + 1) >= 0) {
                throw new IllegalArgumentException("Invalid person payload");
            }

            long id;
            try {
                id = Long.parseLong(
                        payload.substring(0, separator).strip());
            } catch (NumberFormatException ex) {
                throw new IllegalArgumentException(
                        "Invalid person payload", ex);
            }

            String name = payload.substring(separator + 1).strip();
            if (id <= 0 || name.isBlank()) {
                throw new IllegalArgumentException("Invalid person payload");
            }

            return new Person(id, name);
        }
    }

    // 6. Gateway interprets status + payload contract.
    interface PersonGateway {
        Optional<Person> find(long id);
    }

    static class GatewayException extends RuntimeException {
        GatewayException(String message) {
            super(message);
        }

        GatewayException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    static final class RemoteStatusException extends GatewayException {
        final int statusCode;

        RemoteStatusException(int statusCode) {
            super("Remote HTTP status: " + statusCode);
            this.statusCode = statusCode;
        }
    }

    static final class RemotePersonGateway implements PersonGateway {
        private final HttpTransport transport;
        private final URI baseUri;
        private final PersonTextMapper mapper;

        RemotePersonGateway(HttpTransport transport, URI baseUri,
                            PersonTextMapper mapper) {
            this.transport = Objects.requireNonNull(
                    transport, "transport");
            this.baseUri = Objects.requireNonNull(baseUri, "baseUri");
            this.mapper = Objects.requireNonNull(mapper, "mapper");
        }

        @Override
        public Optional<Person> find(long id) {
            if (id <= 0) {
                throw new IllegalArgumentException("id must be positive");
            }

            URI uri = baseUri.resolve("persons/" + id);
            RawResponse response;

            try {
                response = transport.get(uri, Duration.ofSeconds(3));
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new GatewayException("Request interrupted", ex);
            } catch (IOException ex) {
                throw new GatewayException("Transport failed", ex);
            }

            if (response.statusCode == 404) {
                return Optional.empty();
            }
            if (response.statusCode != 200) {
                throw new RemoteStatusException(response.statusCode);
            }

            final Person person;
            try {
                person = mapper.map(response.body);
            } catch (IllegalArgumentException ex) {
                throw new GatewayException(
                        "Invalid person payload", ex);
            }

            if (person.id != id) {
                throw new GatewayException("Response id mismatch");
            }

            return Optional.of(person);
        }
    }

    // 7. Service depends only on the business-facing interface.
    static final class PersonService {
        private final PersonGateway gateway;

        PersonService(PersonGateway gateway) {
            this.gateway = gateway;
        }

        String summary(long id) {
            return gateway.find(id)
                    .map(p -> "Found: " + p.id + " / " + p.name)
                    .orElse("Not found");
        }
    }

    public static void main(String[] args) {
        FakeHttpTransport fake = new FakeHttpTransport();
        fake.reply("/persons/7", 200, "7|Lan Anh");
        fake.reply("/persons/8", 404, "Not found");
        fake.reply("/persons/9", 503, "Temporarily unavailable");
        fake.reply("/persons/10", 200, "broken payload");
        fake.reply("/persons/11", 200, "999|Wrong person");

        PersonGateway gateway = new RemotePersonGateway(
                fake,
                URI.create("https://api.example.invalid/"),
                new PersonTextMapper());

        PersonService service = new PersonService(gateway);

        System.out.println(service.summary(7));
        System.out.println(service.summary(8));

        try {
            service.summary(9);
        } catch (RemoteStatusException ex) {
            System.out.println("HTTP status: " + ex.statusCode);
        }

        try {
            service.summary(10);
        } catch (GatewayException ex) {
            System.out.println("Payload error: " + ex.getMessage());
        }

        try {
            service.summary(11);
        } catch (GatewayException ex) {
            System.out.println("Contract error: " + ex.getMessage());
        }
    }
}
```

### Compiling and Running

Open a terminal in the folder containing `HttpLayersDemo.java`. Using a vendor-supported JDK with a compiler supporting Java 11 level:

```sh
javac --release 11 -encoding UTF-8 HttpLayersDemo.java
java HttpLayersDemo
```

**Expected stdout:**

```text
Found: 7 / Lan Anh
Not found
HTTP status: 503
Payload error: Invalid person payload
Contract error: Response id mismatch
```

There are no real HTTP requests in `main` because `FakeHttpTransport` is passed into the gateway. The domain `api.example.invalid` is only an illustrative name to construct URIs; the fake uses `uri.getPath()` to look up responses. Therefore, the example runs **offline** and yields deterministic output when the code executes properly.

### What Is Each Class Responsible For?

**`JdkHttpTransport`** builds the `HttpRequest`, calls `HttpClient.send` with `BodyHandlers.ofString(UTF_8)`, and returns `RawResponse`. It knows nothing about `Person`, touches no database, and applies no "user does not exist" rules.

**`RawResponse`** is a tiny intermediate data type holding **status** and **body**. In a real system, you can add needed headers, a request ID, or sanitized metadata. Avoid dragging the entire domain model into the transport.

**`PersonTextMapper`** only turns the payload `"7|Lan Anh"` into `Person(7, "Lan Anh")`. This function is independent of network connections and can be tested with any string. With real JSON data, replace the text mapper with a **JSON decoder + DTO/domain mapper**.

**`RemotePersonGateway`** knows the `persons/{id}` endpoint and contract: `200` has data; `404` means not found; other statuses raise `RemoteStatusException`; malformed bodies or mismatched IDs also report errors. The gateway **shields HTTP details** before the service receives `Optional<Person>`.

**`PersonService`** works only with `PersonGateway`. When switching HTTP to another API, or swapping the fake for the real transport, the service class **requires no logic changes**. Displaying `summary` illustrates a small use case; larger applications can return a view model instead of a string.

### Switching from Fake to Real Transport

The snippet below is an **initialization example inside a program sharing access scope with the nested classes above**, not a standalone program:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpTransport http = new JdkHttpTransport(client);

PersonGateway remote = new RemotePersonGateway(
        http,
        URI.create("https://partner.example/"),
        new PersonTextMapper());

PersonService service = new PersonService(remote);
```

In real production code, replace `https://partner.example/` with an **authorized endpoint** and use the provider's actual payload format. Do not run this snippet against the illustrative domain expecting live data.

**Important:** switching to the real transport only requires changing the injected object. `PersonTextMapper` and `PersonService` do not need to know whether requests go over HTTP/1.1 or HTTP/2, through a proxy or not, or what TLS settings apply.

## 5. JSON, DTO, and Domain: Separating Another Boundary

Real HTTP services commonly return JSON:

```json
{
  "id": 7,
  "full_name": "Lan Anh",
  "account_status": "ACTIVE"
}
```

This is an **API payload example**, not input for `PersonTextMapper` in Section 4. In Java 11, `HttpClient` **does not include a built-in JSON-to-POJO/domain mapper**. Choose a currently maintained JSON library compatible with the project's JDK (such as Jackson), or an equivalent decoding mechanism already supported by your framework.

Steps should be delineated clearly:

```text
HTTP bytes
   |
   | Content-Type / charset (transport, adapter)
   v
JSON text
   |
   | JSON decoder (checks JSON syntax)
   v
PersonDto { id, full_name, account_status }
   |
   | Mapper (renaming, typing, validation, policies)
   v
Person { id, name, status }
   |
   v
Business use case
```

A DTO mirrors the **partner's JSON contract**. A domain object reflects your product's **internal semantics**. Do not force external field names and enums to become domain names across every layer.

Example mapping policies:

| Data from API | DTO / Adapter | Business Data |
| --- | --- | --- |
| `id: 7` | `Long id` | Valid, positive `PersonId` or `long` |
| `full_name: "Lan Anh"` | `String fullName` | `Person.name`, validated non-blank |
| `account_status: "ACTIVE"` | `String statusCode` | Business enum `ACTIVE` when value is recognized |
| `account_status: "SUSPENDED"` | New external value | Explicit policy: map status, mark unknown, or reject |
| Missing / mistyped required field | Decoder / schema validation | Integration contract error; **never** invent a meaningful business value |

In a clean design, you might define:

```java
interface PayloadDecoder<T> {
    T decode(String payload);
}

interface DomainMapper<S, T> {
    T map(S source);
}
```

These are **illustrative interfaces**, not a complete program. An implementation can use a JSON decoder to build a DTO, then a plain Java mapper to produce the domain object. The classes above do not need to import `HttpClient`.

**Do not parse JSON with `split(",")`, ad-hoc regexes, or field-name substring tricks.** JSON has escapes, quotes, arrays, nested objects, `null`, and type variations; a standard parser with contract validation is the right tool. If a success payload is invalid, report a clear **mapping/contract** error instead of treating it as a socket failure.

## 6. Interpreting HTTP Status Before Converting to Business Data

Some policy examples:

| HTTP Status / Event | HTTP Meaning | Decision at Gateway |
| --- | --- | --- |
| `200 OK` | Request succeeded | Per the GET example contract, decode body then map to domain |
| `201 Created` | Resource created | For creation endpoints, may read Location/body per contract |
| `202 Accepted` | Request accepted for further processing | May return an "in progress" state; do not assume business work is finished |
| `204 No Content` | Success with no body | Do not attempt to parse body into DTO; handle per contract |
| `400 Bad Request` | Invalid input at protocol/API level | Return corresponding integration/validation error; do not map error body as domain success |
| `401 Unauthorized`, `403 Forbidden` | Insufficient authentication or authorization | Handle per security/login policy without leaking tokens |
| `404 Not Found` | Resource not found at URL | May become `Optional.empty()` **if business contract specifies so** |
| `409 Conflict` | Resource state conflict | May need a distinct business error per operation |
| `429 Too Many Requests` | Rate limited | Inspect `Retry-After`, apply bounded retries/backoff |
| `500`/`502`/`503`/`504` | Server/gateway error | Report integration error; may retry with control when safe |
| `IOException` | Error sending/receiving HTTP or connecting | Distinguish from HTTP status; there may be no response |
| `InterruptedException` | Executing thread interrupted during sync send | Restore interrupt flag when wrapping; never swallow silently |
| Decode/mapping failure | HTTP returned a body, but content violates contract | Data/partner error; do not conflate with timeout |

**`HttpClient.send()` does not throw `IOException` merely because the server returned `404`/`503`.** The gateway must check `statusCode()` itself. Likewise, getting `200` does not mean the payload satisfies the schema or business field rules.

In the example, `RemotePersonGateway` maps `404` to `Optional.empty()`. A payment endpoint might treat `404` as a critical error. Never copy the `404 -> empty` rule blindly across all business domains.

## 7. Exception and Cancellation Boundaries

Synchronous transport in Java 11 has the general signature:

```java
<T> HttpResponse<T> send(
        HttpRequest request,
        HttpResponse.BodyHandler<T> bodyHandler)
        throws IOException, InterruptedException;
```

When handling:

- `IOException` indicates an I/O error, which can happen before receiving a response or while reading the body. Retries (if any) must depend on operation context.
- `InterruptedException` signals the thread was interrupted. If translating it into another exception at the gateway, a common practice is calling `Thread.currentThread().interrupt()` before propagating, as in the example, to preserve the interruption signal for the caller.
- `IllegalArgumentException` from the mapper typically means **malformed payload**, not a network error. Avoid returning an empty `Person` to mask data errors.
- On the business interface, you can use a dedicated error type such as `GatewayException` so HTTP-library-specific exception classes do not leak. However, preserve `cause` so logs/diagnostics have the technical root cause.

Only the integration layer should know about `HttpResponse<?>` or specific HTTP codes. Business services can handle a **result** with business meaning (`found`, `not found`, `unavailable`) or receive a classified exception. When finer-grained error handling is required, design an explicit result type instead of abusing `Optional.empty()` to hide all failures.

## 8. Asynchronous `sendAsync` Preserves the Same Boundary

Java 11 supports:

```java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));
```

This is an **illustrative code snippet inside a method** that already has `HttpClient client` and `HttpRequest request`, importing `java.util.concurrent.CompletableFuture` and `java.nio.charset.StandardCharsets`.

`sendAsync` returns a `CompletableFuture`, enabling step composition. Yet **mapping should still sit behind the transport**, for example inside an adapter:

```java
CompletableFuture<Person> personFuture =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8))
              .thenApply(response -> {
                  if (response.statusCode() != 200) {
                      throw new RemoteStatusException(
                              response.statusCode());
                  }
                  return mapper.map(response.body());
              });
```

This is an **illustrative snippet inside an adapter class** where `client`, `request`, `mapper`, and `RemoteStatusException` are already declared; it does not replace `HttpLayersDemo.java` verbatim. In a full implementation, add policies for `404`, JSON errors, interruption/cancellation, and an appropriate executor.

**Key points:**

1. `sendAsync` still performs HTTP; `thenApply` receives the result and runs the interpretation/mapping step afterward.
2. HTTP status exceptions thrown by the adapter inside `thenApply` make the future complete **exceptionally**; transport errors can also cause the future to fail.
3. `CompletableFuture.join()` may throw `CompletionException` wrapping the cause; consuming code should unwrap/log the real cause.
4. CPU-heavy mapping should not run casually on HTTP processing threads; use `thenApplyAsync(..., executor)` with a bounded, managed executor.
5. Cancelling a future is not a guaranteed contract that all server-side work was rolled back. Do not automatically retry requests with side effects before verifying idempotency.

Each layer remains independently testable: fake a future returning `200`, `404`, `503`, a network error future, or a parsing error; verify the domain result without opening connections to the partner.

## 9. Designing for Real Applications: Security, Resources, and Performance

### Reusing `HttpClient`

A built `HttpClient` is **immutable** and can send many requests, sharing configuration and connection resources. You should create and manage one instance over an appropriate lifecycle (for example, via dependency injection) instead of creating a new client for each entity or call. `HttpRequest` can be created per operation.

### Timeout Is Not a Single Value

- `HttpClient.Builder.connectTimeout(Duration)` is the **connection-establishment** timeout when a new connection is needed.
- `HttpRequest.Builder.timeout(Duration)` is the timeout for the request; error/limit details depend on the invocation and JDK.
- Applications may also need an **overall deadline**, server/proxy-layer timeouts, concurrent connection caps, and cancellation policies.
- A 3-second timeout in the example is merely an illustrative value; configure per SLAs and product requirements.

### Controlling Body Size and Data

`BodyHandlers.ofString(UTF_8)` **accumulates the entire body into a `String`**. It suits small, controlled responses; it is not safe by default for very large or untrusted responses. For large bodies, consider `BodyHandlers.ofInputStream()`, processing the stream in chunks with a byte cap, then closing the stream properly. When enforcing payload limits, **count actual bytes**, rather than using `String.length()` as a network size cap.

HTTP `Content-Type` and charset are part of the contract that must be checked. The Section 4 example fixes UTF-8 for deterministic results; for other APIs, the decoder must match the specification. For JSON, use a standard decoder and validate the schema. Never log raw responses if they contain sensitive information.

### HTTPS, Authentication, and Input URLs

- For production systems, prefer HTTPS and trusted endpoints/hosts; do not let users freely control internal URIs without SSRF protections.
- `Authorization` headers or cookies carrying secrets belong in the adapter/configuration, never moved into domain objects or logs.
- Review redirect policies; for instance, use `Redirect.NEVER` to make explicit decisions before switching hosts, forwarding sensitive headers, or changing methods.
- Limit concurrent requests, enforce backpressure, and apply circuit breakers when real-world requirements call for them.

### Retries in the Right Place

Retries are a policy of the **integration layer**, not a pure data mapper:

- For idempotent `GET`, certain network errors or `503` can be retried with limits, exponential backoff, and jitter.
- For `429`, honor `Retry-After` and partner quotas.
- For `POST` creating orders/payments, do not auto-resend without knowing whether the operation can repeat safely or having an endpoint-supported idempotency key.
- Always cap total retry attempts, overall deadline, and concurrent requests; report final failures with clear root causes.

**Do not write retries inside `PersonTextMapper.map`.** The mapper can run purely on CPU and be tested with static inputs; it should know nothing about networks, timeouts, or HTTP statuses.

## 10. Testing by Responsibility Without Forcing Every Test to Hit the Network

`HttpLayersDemo.java` self-tests five paths:

| Path | Fake Response | Observed Output |
| --- | --- | --- |
| Success | `200` + `7|Lan Anh` | `Found: 7 / Lan Anh` |
| Not found | `404` | `Not found` |
| Server unavailable | `503` | `HTTP status: 503` |
| Malformed payload | `200` + `broken payload` | `Payload error: Invalid person payload` |
| API returns wrong ID | `200` + `999|Wrong person` | `Contract error: Response id mismatch` |

Beyond these five paths, a real project should have these test layers:

1. **Mapper tests (no network):** valid input; missing ID; wrong type; missing name; `null`; unknown enum values; domain rule checks. For JSON, test the decoder against the schema and Unicode escapes.
2. **Gateway tests with fake transport:** `200`, `204`, `404`, `429`, `503`, I/O errors, timeouts, interrupted, corrupted response body; verify errors are classified correctly.
3. **Service tests with fake `PersonGateway`:** business rules and outcomes, without needing to import `HttpClient`.
4. **HTTP adapter integration tests:** spin up a local test server or mock HTTP server to verify URI, HTTP method, headers, redirect policy, charset, body handler, timeout, and the actual outgoing request. These test the transport without hitting production APIs.
5. **Contract tests with partners:** check schema, versioning, field renames, and error codes. Use staging/test environments or up-to-date fixtures; do not depend by default on public networks in every unit test.

A fake transport does not prove real-world TLS, DNS, HTTP/2, or timeouts work. Conversely, an HTTP integration test does not replace mapper tests covering all business data edge cases. Each kind of test verifies its own responsibility.

## 11. Suggested Package Structure When Splitting Out of One File

The practice exercise puts all classes in `HttpLayersDemo.java` so it compiles immediately. In a real application, you can organize them as:

```text
com.example.app
├── domain
│   ├── Person.java
│   └── PersonGateway.java        # Port used by business logic
├── application
│   └── PersonService.java
└── infrastructure
    ├── http
    │   ├── HttpTransport.java
    │   ├── JdkHttpTransport.java
    │   └── RawResponse.java
    ├── partner
    │   ├── RemotePersonGateway.java
    │   ├── PersonResponseDto.java
    │   └── PersonMapper.java
    └── config
        └── HttpClientConfig.java
```

This is a **reference structure**, not a mandatory Java rule. With Spring, Micronaut, Quarkus, or another framework, dependency injection and DTO mapping mechanics may differ, yet the core idea holds: the domain does not depend on `java.net.http` or a partner's specific HTTP model.

Interfaces should be introduced where there is a **boundary needing substitution/testing**, avoiding excessive wrappers if a small app does not need them. The key boundaries to preserve are **HTTP mechanics**, **API contract**, **payload interpretation**, and **domain behavior**.

## 12. Common Mistakes

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| Returning `HttpResponse<String>` directly from a business service | Domain must know HTTP; hard to swap APIs and test | Gateway returns `Person`, `Optional<Person>`, or a business result type |
| Mistaking `BodyHandlers.ofString()` for a JSON mapper | Only receives a `String`; schema is unvalidated | Use a dedicated JSON decoder, then map DTO to domain |
| Parsing the body before checking HTTP status | `4xx/5xx` error bodies get processed as valid data | Check status according to the endpoint contract |
| Putting `statusCode == 404` into the domain model | Leaks transport details | Gateway converts it to "not found" if business rules match |
| Turning all errors into `Optional.empty()` | Hides network errors, API failures, and invalid data | Distinguish not-found, unavailable, invalid payload, and authorization failure |
| Swallowing `InterruptedException` | Loses cancellation/blocking signal; hard to control tasks | Restore interrupt flag when translating exceptions |
| Having the mapper make HTTP calls itself | Mapper becomes hard to test and violates responsibilities | Keep mapper a pure function taking payload/DTO |
| Making tests always call the real API | Slow, flaky, dependent on accounts and network | Inject fake transport/gateway for unit tests |
| Creating a new `HttpClient` for every request | Wastes resources and complicates config management | Reuse a managed instance |
| Not bounding response body size or timeouts | Tasks can hang or consume excessive RAM | Appropriate timeouts/deadlines, `BodyHandler`, and size limits |
| Retrying all errors under the same rule | Can create duplicate data or overload partners | Retry based on method, status, idempotency, and time budget |
| Logging sensitive tokens or responses | Information exposure | Redact secrets, log needed metadata, and enforce access controls |
| Having the mapper silently fill defaults for missing fields | Wrong business meaning without detecting contract drift | Validation, unknown-enum policy, and contract tests |

## 13. Exercises

**Exercise 1 — Identify boundaries.** In the Section 4 program, state clearly which class knows `HttpClient`, which knows HTTP status, which knows the `id|name` format, and which knows the `Person` object. Explain why `PersonService` does not need to know the URL.

**Exercise 2 — Extend fake responses.** Add:
- `200` with `"0|Invalid"` → mapper must reject the invalid ID;
- `200` with `"7|   "` → mapper must reject a blank name;
- `401` → gateway must report a classified integration error;
- an unconfigured fake path → `IOException` must be wrapped by the gateway as `GatewayException("Transport failed", cause)`.

**Exercise 3 — Add a JSON DTO.** Suppose the API returns `{"id":7,"full_name":"Lan Anh"}`. Write the corresponding DTO, use a currently maintained JSON parser to decode it, and map to `Person`. Do not modify `JdkHttpTransport` to contain business fields; change only the decoder/mapper and gateway contract if needed.

**Exercise 4 — `204` policy.** If an endpoint returns `204 No Content`, decide its business meaning in the gateway interface. Do not call `mapper.map("")` hoping for a valid result; this status code must have an explicit contract.

**Exercise 5 — Error and retry test.** Design a fake that returns `503` twice and `200` on the third attempt; specify where retry lives, maximum attempts, and backoff. Explain why this retry is not applied by default to a payment POST command.

**Exercise 6 — Synchronous and asynchronous.** Point out why `client.send(...)` throws `IOException/InterruptedException`, whereas `client.sendAsync(...)` surfaces most errors via the exceptionally completed state of `CompletableFuture`. Keep status and data mapping in the gateway layer in both cases.

### Completion Checklist

- [ ] Can distinguish `HttpClient`/`HttpResponse` from business data.
- [ ] Understand that `BodyHandlers.ofString` only turns the body into a string, without parsing JSON/domain objects.
- [ ] Can compile and run `HttpLayersDemo.java` with `javac --release 11` and verify all 5 stdout lines.
- [ ] Can explain why `404` does not throw `IOException` automatically and must be interpreted by the gateway.
- [ ] Can use a fake transport to test mapper, gateway, and service without network calls.
- [ ] Can distinguish network errors, error statuses, invalid payloads, and business mismatches.
- [ ] Know where to place timeouts, retries, authentication, and response limits.
- [ ] Can swap HTTP transport without modifying domain/service code.

## 14. Still-Applicable References

1. [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): creating clients, `send`, `sendAsync`, reuse, and transport options.
2. [Java SE 11 — HttpRequest](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html): URI, method, headers, timeout, and creating requests.
3. [Java SE 11 — HttpResponse](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html): `statusCode`, headers, body, and `HttpResponse<T>`.
4. [Java SE 11 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofString`, `ofInputStream`, `ofByteArray`, and the contract of not auto-interpreting status.
5. [Java SE 11 — CompletableFuture](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletableFuture.html): composing asynchronous steps and handling error completion.
6. [Java SE 25 — HttpClient](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html): API reference on a modern LTS JDK line.

**Practical conclusion:** `HttpClient` is the HTTP communication tool, while **mapping payloads into business data** is the responsibility of decoders/mappers in the integration layer. Building this boundary into your design, and using a gateway to interpret statuses and hide transport details from the domain, keeps code easy to change, testable without a network, and resilient against external data changes.