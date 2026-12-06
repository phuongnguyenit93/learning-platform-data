# Integrated Exercise: Calling APIs from Java Clients and Browsers to Test CORS and Errors

## 1. Objectives and Deliverables

A REST API may work cleanly when called from Java `HttpClient` or `curl`, yet fail in a web browser. The culprit is usually **Cross-Origin Resource Sharing (CORS)** policy, preflight `OPTIONS` checks, authentication handling, or how the client classifies errors. This exercise requires running the same API contract across **two client environments** so you know exactly where a failure occurs and how to handle it.

This is an **Integrated Exercise** in module **INTEGRATION_API_REST**: applying resources, URIs, HTTP methods and status codes, data contracts, error handling, authentication/authorization, and API testing while connecting with caching, idempotency, and retry concepts. The focus is integrating Java/Spring with browser applications rather than building a full e-commerce system.

After this lesson, learners will be able to:

1. Issue `GET` and `POST` via Java `HttpClient` and `fetch`, reading statuses, headers, and bodies even on error status codes.
2. Distinguish **HTTP errors**, **network errors**, **JSON parsing errors**, **timeouts**, and **browser CORS blocks**.
3. Explain when browsers send `OPTIONS`, how to configure CORS by origin/method/headers, and how to inspect exchanges in DevTools.
4. Handle `400`, `401`, `403`, `404`, `422`, `429`, and `500` per contract without recklessly retrying requests with side effects.
5. Design a test matrix comparing Java, browser, and server behavior before releasing an API.

**Deliverables** include: Java client code; `fetch` test page code; DevTools Network screenshots or captures for `GET`, `POST`, and preflight; a test case table with expected/actual results; and explanations of at least three intentionally triggered failures and their fixes.

## 2. API Contract Used in the Lab

Suppose a test order management API runs on `http://localhost:8080`, while the HTML page is served from `http://localhost:5500`. These two addresses have **different origins** because their ports differ, even on the same machine.

| Method and URI | Condition | Expected result |
| --- | --- | --- |
| `GET /api/lab/orders/100` | Order exists | `200 OK`, order JSON |
| `GET /api/lab/orders/9999` | Order does not exist | `404 Not Found`, `application/problem+json` |
| `POST /api/lab/orders` | JSON with `sku` and `quantity > 0` | `201 Created`, `Location`, new order JSON |
| `POST /api/lab/orders` | `quantity <= 0` or blank `sku` | `422 Unprocessable Content`, Problem Details |
| `POST /api/lab/orders` | Malformed JSON body | `400 Bad Request`, Problem Details |
| `GET /api/lab/orders/100` + `X-Lab-Failure: 401` | Simulate authentication failure | `401 Unauthorized`, `WWW-Authenticate: Bearer` |
| `GET /api/lab/orders/100` + `X-Lab-Failure: 403` | Simulate missing permission | `403 Forbidden` |
| `GET /api/lab/orders/100` + `X-Lab-Failure: 429` | Simulate rate limit | `429 Too Many Requests`, `Retry-After: 2` |
| `GET /api/lab/orders/100` + `X-Lab-Failure: 500` | Simulate server error | `500 Internal Server Error` |

The `X-Lab-Failure` header is a **learning-only fault switch**, never an authentication/authorization mechanism, and must never ship in a real API. In real systems, `401`/`403` must originate from the security layer and authorization policies, while `429` comes from a real rate limiter. The sample server keeps orders in memory, so data resets on restart.

### Response Conventions

Success example:

~~~http
GET /api/lab/orders/100 HTTP/1.1
Host: localhost:8080
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"id":100,"sku":"BOOK-JAVA","quantity":2,"status":"draft"}
~~~

Business error example:

~~~http
HTTP/1.1 422 Unprocessable Entity
Content-Type: application/problem+json

{"type":"about:blank","title":"Unprocessable Entity","status":422,
 "detail":"sku must not be blank and quantity must be greater than 0",
 "code":"INVALID_ORDER"}
~~~

In real designs, `type` is typically a documentation URI defining the error; this lab uses a minimal `ProblemDetail` structure. Clients rely on the **HTTP status** to identify the error category and `code` to drive UI/business actions, rather than parsing `detail` text which may change.

## 3. Building the Test API with Spring Boot

Create a Spring Boot 3.x (or compatible) project on Java 17+ with the **Spring Web** dependency. Place the following class under package `lab.cors`, e.g., `src/main/java/lab/cors/CorsLabApplication.java`. In `application.properties`, set `server.address=127.0.0.1` and `server.port=8080` so the lab service listens locally only.

~~~java
package lab.cors;

import java.net.URI;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@SpringBootApplication
public class CorsLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(CorsLabApplication.class, args);
    }

    @Bean
    WebMvcConfigurer corsPolicy() {
        return new WebMvcConfigurer() {
            @Override
            public void addCorsMappings(CorsRegistry registry) {
                registry.addMapping("/api/lab/**")
                    .allowedOrigins("http://localhost:5500")
                    .allowedMethods("GET", "POST", "OPTIONS")
                    .allowedHeaders(
                        "Content-Type", "Authorization", "X-Lab-Failure")
                    .exposedHeaders(
                        "Location", "Retry-After", "WWW-Authenticate")
                    .maxAge(600);
            }
        };
    }

    @RestController
    @RequestMapping("/api/lab/orders")
    static class OrdersController {
        record CreateOrder(String sku, Integer quantity) {}
        record Order(long id, String sku, int quantity, String status) {}

        private final AtomicLong ids = new AtomicLong(100);
        private final Map<Long, Order> orders = new ConcurrentHashMap<>();

        OrdersController() {
            orders.put(100L, new Order(100, "BOOK-JAVA", 2, "draft"));
        }

        @GetMapping("/{id}")
        ResponseEntity<?> get(
            @PathVariable long id,
            @RequestHeader(name = "X-Lab-Failure", required = false)
                String simulatedFailure
        ) {
            // Only for observing error branches from clients.
            if ("401".equals(simulatedFailure)) {
                return fail(HttpStatus.UNAUTHORIZED,
                    "AUTH_REQUIRED", "Missing or expired token");
            }
            if ("403".equals(simulatedFailure)) {
                return fail(HttpStatus.FORBIDDEN,
                    "PERMISSION_DENIED", "Caller lacks permission");
            }
            if ("429".equals(simulatedFailure)) {
                return fail(HttpStatus.TOO_MANY_REQUESTS,
                    "RATE_LIMITED", "Retry later");
            }
            if ("500".equals(simulatedFailure)) {
                return fail(HttpStatus.INTERNAL_SERVER_ERROR,
                    "SERVER_ERROR", "System encountered a temporary error");
            }
            Order order = orders.get(id);
            if (order == null) {
                return fail(HttpStatus.NOT_FOUND,
                    "ORDER_NOT_FOUND", "Order not found");
            }
            return ResponseEntity.ok(order);
        }

        @PostMapping
        ResponseEntity<?> create(@RequestBody CreateOrder input) {
            if (input.sku() == null || input.sku().isBlank()
                || input.quantity() == null || input.quantity() <= 0) {
                return fail(HttpStatus.UNPROCESSABLE_ENTITY,
                    "INVALID_ORDER",
                    "sku must not be blank and quantity must be greater than 0");
            }
            long id = ids.incrementAndGet();
            Order result = new Order(
                id, input.sku(), input.quantity(), "draft");
            orders.put(id, result);
            return ResponseEntity
                .created(URI.create("/api/lab/orders/" + id))
                .body(result);
        }

        static ResponseEntity<ProblemDetail> fail(
            HttpStatus status, String code, String detail
        ) {
            ProblemDetail payload =
                ProblemDetail.forStatusAndDetail(status, detail);
            payload.setProperty("code", code);
            var response = ResponseEntity.status(status)
                .contentType(MediaType.parseMediaType(
                    "application/problem+json"));
            if (status == HttpStatus.UNAUTHORIZED) {
                response.header("WWW-Authenticate", "Bearer");
            }
            if (status == HttpStatus.TOO_MANY_REQUESTS) {
                response.header("Retry-After", "2");
            }
            return response.body(payload);
        }
    }

    @RestControllerAdvice
    static class BadJsonAdvice {
        @ExceptionHandler(HttpMessageNotReadableException.class)
        ResponseEntity<ProblemDetail> malformedJson(
            HttpMessageNotReadableException exception
        ) {
            return OrdersController.fail(HttpStatus.BAD_REQUEST,
                "MALFORMED_JSON", "JSON body has invalid syntax or types");
        }
    }
}
~~~

Start the app by running `CorsLabApplication` in your IDE or `mvn spring-boot:run` in a configured Maven project. Smoke-test:

~~~powershell
curl.exe -i http://localhost:8080/api/lab/orders/100
curl.exe -i http://localhost:8080/api/lab/orders/9999
~~~

Note when integrating **Spring Security**: `OPTIONS` preflight requests usually carry no token, so the security layer must process CORS before requiring authentication. The config above is for plain Spring MVC with Spring Web only; in projects using Spring Security, enable CORS on `SecurityFilterChain` (e.g., `http.cors(Customizer.withDefaults())`) and verify security picks up the right CORS policy. Never disable CSRF globally if the app uses cookies/sessions. When using bearer tokens in `Authorization`, test real endpoint security rules rather than the lab's mock switch.

## 4. Java Client: Reading Status, Headers, and Body

Create `ClientLab.java` running on JDK 17 or newer. Java `HttpClient` speaks HTTP directly; **it does not enforce browser CORS restrictions**. Thus the exact same URI can succeed from Java while being blocked under `fetch`.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ClientLab {
    static final String BASE = "http://localhost:8080/api/lab/orders";

    static HttpRequest.Builder request(String path) {
        return HttpRequest.newBuilder(URI.create(BASE + path))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json, application/problem+json");
    }

    static void send(HttpClient client, HttpRequest request) {
        try {
            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8));
            int status = response.statusCode();
            String contentType = response.headers()
                .firstValue("Content-Type").orElse("");
            System.out.println("\n" + request.method() + " "
                + request.uri() + " => " + status);
            System.out.println("Content-Type: " + contentType);
            System.out.println("Location: " + response.headers()
                .firstValue("Location").orElse("(none)"));
            System.out.println("Retry-After: " + response.headers()
                .firstValue("Retry-After").orElse("(none)"));
            if (status >= 400) {
                System.out.println("HTTP error; body: "
                    + response.body());
            } else {
                System.out.println("Success; body: "
                    + response.body());
            }
        } catch (HttpTimeoutException ex) {
            System.out.println("TIMEOUT: timed out waiting for response");
        } catch (IOException ex) {
            System.out.println("NETWORK: " + ex.getClass().getSimpleName());
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            System.out.println("INTERRUPTED: request interrupted");
        }
    }

    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        send(client, request("/100").GET().build());
        send(client, request("/9999").GET().build());

        send(client, request("")
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"sku\":\"BOOK-JAVA\",\"quantity\":2}"))
            .build());

        send(client, request("")
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"sku\":\"BOOK-JAVA\",\"quantity\":0}"))
            .build());

        send(client, request("/100")
            .header("X-Lab-Failure", "429")
            .GET().build());
    }
}
~~~

This uses JDK 17-compatible syntax. Starting in JDK 21, `HttpClient` implements `AutoCloseable` and supports `try-with-resources`. In real apps, share a single `HttpClient` instance rather than creating a new one per request.

Observations:

- `404`, `422`, and `429` are **HTTP responses successfully received at the transport layer**. `client.send` does not throw exceptions just for `4xx` or `5xx` statuses.
- `IOException` typically indicates connection, DNS, TLS, or network issues; `HttpTimeoutException` specifically signals a timeout; `InterruptedException` must restore the interrupt flag.
- Never log tokens, cookies, or customer info; this example prints only the test API's response.
- In production clients, parse `application/problem+json` into an error DTO with `status`, `code`, and `detail` and apply an explicit retry policy rather than checking `contains("error")` on raw body text.

## 5. Browser Client: `fetch`, CORS, and Problem Details

Create `index.html` in a temporary directory and serve it via a local web server, such as VS Code Live Server on **`http://localhost:5500`**. Alternatively run `npx http-server . -p 5500 -c-1` in that folder if Node.js is installed. Never open the HTML directly via `file://`, as its origin becomes `null` and the test no longer matches the configuration.

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>REST Client / CORS Lab</title>
</head>
<body>
  <h1>Testing REST API from the Browser</h1>
  <p>Frontend: localhost:5500 — API: localhost:8080</p>
  <div>
    <button data-test="ok">GET 200</button>
    <button data-test="missing">GET 404</button>
    <button data-test="create">POST 201</button>
    <button data-test="invalid">POST 422</button>
    <button data-test="badJson">POST 400</button>
    <button data-test="unauthorized">GET 401</button>
    <button data-test="forbidden">GET 403</button>
    <button data-test="rate">GET 429</button>
    <button data-test="server">GET 500</button>
  </div>
  <pre id="result" aria-live="polite"></pre>

  <script>
    const BASE = "http://localhost:8080/api/lab/orders";
    const result = document.querySelector("#result");
    const cases = {
      ok: {path: "/100"},
      missing: {path: "/9999"},
      create: {method: "POST", body: {sku: "BOOK-JAVA", quantity: 2}},
      invalid: {method: "POST", body: {sku: "BOOK-JAVA", quantity: 0}},
      badJson: {method: "POST", body: "{broken"},
      unauthorized: {path: "/100", failure: "401"},
      forbidden: {path: "/100", failure: "403"},
      rate: {path: "/100", failure: "429"},
      server: {path: "/100", failure: "500"}
    };

    function display(data) {
      // textContent renders data as plain text, never executing HTML from the API.
      result.textContent = JSON.stringify(data, null, 2);
    }

    async function run(test) {
      const {path = "", method = "GET", body, failure} = test;
      const headers = {"Accept": "application/json, application/problem+json"};
      if (body !== undefined) headers["Content-Type"] = "application/json";
      if (failure) headers["X-Lab-Failure"] = failure;

      const options = {method, mode: "cors", credentials: "omit", headers};
      if (body !== undefined) {
        options.body = typeof body === "string" ? body : JSON.stringify(body);
      }
      const abort = new AbortController();
      options.signal = abort.signal;
      const timer = setTimeout(() => abort.abort(), 5000);
      display({state: "loading", method, path});

      try {
        const response = await fetch(BASE + path, options);
        const contentType = response.headers.get("Content-Type") || "";
        const raw = response.status === 204 || response.status === 304
          ? "" : await response.text();
        let payload = raw;
        if (raw && contentType.includes("json")) {
          try {
            payload = JSON.parse(raw);
          } catch (parseError) {
            display({kind: "BAD_RESPONSE_JSON",
              status: response.status, raw});
            return;
          }
        }
        display({
          kind: response.ok ? "SUCCESS" : "HTTP_ERROR",
          status: response.status,
          location: response.headers.get("Location"),
          retryAfter: response.headers.get("Retry-After"),
          wwwAuthenticate: response.headers.get("WWW-Authenticate"),
          payload
        });
      } catch (error) {
        if (error.name === "AbortError") {
          display({kind: "TIMEOUT_OR_ABORT", message: error.message});
        } else {
          display({
            kind: "FETCH_REJECTED",
            message: error.message,
            action: "Check Console and Network tabs to distinguish CORS from network failure"
          });
        }
      } finally {
        clearTimeout(timer);
      }
    }

    document.querySelectorAll("button[data-test]").forEach(button => {
      button.addEventListener("click", () => run(cases[button.dataset.test]));
    });
  </script>
</body>
</html>
~~~

Notice that `fetch` **does not reject just because the server returns `401`, `404`, or `500`**; the Promise resolves to a `Response` with `response.ok === false`. Only when the browser withholds the response from JavaScript (connection failure, CORS block, or aborted request) does `fetch` reject. JavaScript cannot reliably distinguish CORS from a network outage via `TypeError: Failed to fetch` alone; inspect **DevTools Console and Network**.

When adapting this into a client using real bearer tokens, add `Authorization: Bearer …` only after obtaining a valid token dynamically; never hardcode tokens or secrets in public HTML files. Here `credentials: "omit"` prevents automatic cookie/credential sending; the lab API uses neither cookies nor tokens.

## 6. Understanding and Reproducing CORS Preflight

An **Origin** is the tuple `scheme + host + port`. For example, `http://localhost:5500` differs from `http://localhost:8080`, `http://127.0.0.1:5500`, and `https://localhost:5500`. CORS is a policy **enforced by browsers on JavaScript reading cross-origin responses**; it never substitutes for server authentication or authorization.

### When Does `OPTIONS` Occur?

- `GET` with safelisted headers like `Accept` typically **requires no preflight**.
- `POST` with `Content-Type: application/json` requires preflight because `application/json` is not a CORS-safelisted `Content-Type`.
- `GET` with custom headers like `X-Lab-Failure` or `Authorization` also triggers preflight.
- `PUT`, `PATCH`, and `DELETE` trigger preflight; only allowed methods/headers proceed.

Example preflight check sent by a browser before `POST`:

~~~http
OPTIONS /api/lab/orders HTTP/1.1
Host: localhost:8080
Origin: http://localhost:5500
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type

HTTP/1.1 200 OK
Access-Control-Allow-Origin: http://localhost:5500
Access-Control-Allow-Methods: GET,POST,OPTIONS
Access-Control-Allow-Headers: content-type
Access-Control-Max-Age: 600
~~~

This is an **illustration**; preflight status may be `200` or `204` depending on framework/config, and header/method formatting can vary. The core requirement is that the browser confirms matching `Access-Control-Allow-Origin`, method, and requested headers. If preflight fails, the browser **does not send the actual POST**.

You can inspect preflight responses directly with `curl.exe` (PowerShell/Windows):

~~~powershell
curl.exe -i -X OPTIONS "http://localhost:8080/api/lab/orders" -H "Origin: http://localhost:5500" -H "Access-Control-Request-Method: POST" -H "Access-Control-Request-Headers: content-type"
curl.exe -i -X OPTIONS "http://localhost:8080/api/lab/orders/100" -H "Origin: http://localhost:5500" -H "Access-Control-Request-Method: GET" -H "Access-Control-Request-Headers: x-lab-failure"
curl.exe -i -X OPTIONS "http://localhost:8080/api/lab/orders" -H "Origin: http://localhost:5501" -H "Access-Control-Request-Method: POST" -H "Access-Control-Request-Headers: content-type"
~~~

The last command deliberately changes the origin to `5501`, which **is not permitted** by our policy. Depending on framework, the server may return `403` or omit a valid `Access-Control-Allow-Origin`; what matters is that the browser refuses to proceed with the cross-origin request.

> `curl` can send an `Origin` header to **observe** CORS headers, yet `curl` itself still reads responses that a browser would block. Calling `curl -X OPTIONS` checks server headers—it never replaces testing in a real browser.

### CORS Does Not Automatically Expose Every Response Header

Even when JavaScript can read the JSON body, headers like `Location`, `Retry-After`, and `WWW-Authenticate` **are hidden from JavaScript** unless listed in `Access-Control-Expose-Headers`. The sample config sets `exposedHeaders` so our test buttons can display them. `Content-Type` is CORS-safelisted by default.

If using cross-origin cookies, you must coordinate `credentials: "include"`, `Access-Control-Allow-Credentials: true`, an explicit origin (never `*`), `SameSite`/`Secure` cookie flags, and CSRF protection. This lab uses no cookies. **Allowing CORS never expands data access permissions on the server**: still enforce tokens, scopes, and per-resource authorization.

### Client and Browser Decision Flow

~~~mermaid
flowchart TD
    A["JavaScript calls cross-origin fetch()"] --> B{"Method/headers require preflight?"}
    B -->|Yes| C["Browser sends OPTIONS with Origin"]
    C --> D{"CORS policy allows?"}
    D -->|No| E["Browser blocks; fetch rejects"]
    D -->|Yes| F["Browser sends actual request"]
    B -->|No| F
    F --> G{"Connection & CORS response valid?"}
    G -->|No| E
    G -->|Yes| H{"HTTP status?"}
    H -->|2xx| I["Read body as success"]
    H -->|4xx or 5xx| J["fetch resolves; check response.ok = false"]
    J --> K["Read application/problem+json"]
~~~

A `403` on **preflight** is a cross-origin policy failure, unlike a `403` on the **actual GET/POST** from server business authorization. In the first case, JavaScript usually receives only a `TypeError` and cannot read the `403` status.

## 7. Fault-Diagnosis Experiments

Open DevTools → **Network** tab (filter **Fetch/XHR** or **All**) and **Console**. For each test, record method, request URL, Origin, response status, CORS headers, and JavaScript output. Preflight responses can be cached up to `Access-Control-Max-Age`; if you do not see `OPTIONS` on a repeat call, do not assume the request skips preflight. Test a fresh URL/session or wait for cache expiry when observing preflight.

| Experiment | Action | Expected signs and conclusion |
| --- | --- | --- |
| A. Same machine, different origin | Serve web `:5500`, API `:8080`, click `GET 200` | `GET 200` with `Access-Control-Allow-Origin`; no `OPTIONS` if only safelisted headers |
| B. JSON preflight | Click `POST 201` | Usually `OPTIONS` then `POST 201`; `Location` readable because exposed |
| C. Business-invalid payload | Click `POST 422` | `OPTIONS` succeeds; `POST 422` has Problem Details and `response.ok=false` |
| D. Malformed JSON | Click `POST 400` | Server parser returns `400`; client reads JSON error |
| E. Simulated missing/expired token | Click `GET 401` | Preflight due to `X-Lab-Failure`, then `401`; client sees `WWW-Authenticate` |
| F. Simulated permission denied | Click `GET 403` | Preflight succeeds, then `403`; distinct from rejected preflight |
| G. Simulated rate limit | Click `GET 429` | `Retry-After=2` visible; do not retry infinitely |
| H. Simulated server error | Click `GET 500` | `fetch` still resolves with `response.ok=false`; error body follows contract |
| I. Disallowed origin | Serve frontend on `http://localhost:5501` with policy allowing only `5500` | Console logs CORS error; JavaScript cannot read response |
| J. API offline | Stop server, click `GET 200` | `fetch` rejects; Network shows connection failure—do not misdiagnose as CORS |
| K. Java client | Run `ClientLab` against `:8080` | Java reads status/body without CORS; difference proves policy is browser-enforced |
| L. New header | Add `X-Debug-Id` in browser request without adding to `allowedHeaders` | Preflight rejected; add header explicitly to policy and retest |

**Additional status-code experiment:** run the Java client with `GET /9999` (404) and try calling `PUT /api/lab/orders/100`. From Java, the server returns `405 Method Not Allowed`. From the browser, if CORS excludes `PUT`, the browser blocks during preflight before the server evaluates the method. The two outcomes do not contradict—they happen at different layers.

## 8. Proper Error Handling in Client Applications

In production clients, separate these cases into clear branches:

| Category | How to detect | Recommended action |
| --- | --- | --- |
| HTTP 400/422 | `Response` present, error code, Problem Details | Bind errors to form fields; fix inputs; never resend verbatim |
| HTTP 401 | `401` response, typically with `WWW-Authenticate` | Trigger login or refresh token per contract with bounded attempts |
| HTTP 403 | `403` response on the actual request | Notify user of missing permission; do not retry with same privileges |
| HTTP 404 | Resource missing or hidden | Display not found; verify ID and permissions |
| HTTP 409/412 | Business conflict or ETag precondition failure | Re-GET resource, inspect current state before deciding edits |
| HTTP 429 | `429` response, possibly with `Retry-After` | Delay next call per header, backoff + jitter, cap retries |
| HTTP 500/502/503 | Server/gateway error | Show transient failure; bounded retries only for safe operations |
| Timeout/abort | Java `HttpTimeoutException` or JS `AbortError` | Surface unknown outcome; reconcile before repeating writes |
| CORS/network failure | Browser `fetch` rejects, DevTools confirms cause | Fix server CORS policy or connectivity; never bypass browser CORS |
| Malformed response body | JSON header declared yet parse fails, or schema mismatch | Log contract error with correlation ID; never mislabel as client 400 |

**Retries and idempotency:** `GET` is semantically safe, so bounded retries on transient errors are appropriate. `POST` order creation in this lab **has no `Idempotency-Key` yet**; if `POST` times out after the server already created the order, the client does not know if it committed. Never auto-retry that `POST`. In production APIs, add an idempotency key or lookup/reconciliation before enabling creation retries.

**Caching:** if clients cache `GET` responses, honor `Cache-Control`, permissions, and authentication contexts; user orders must never enter shared public caches. This lab focuses on CORS/errors and omits ETags/conditional requests. Never pass `cache: "no-cors"` (not a valid cache mode) or `mode: "no-cors"` to "work around" blocks: `opaque` responses prevent JavaScript from reading status or body.

## 9. Review Checklist and Acceptance Testing

Before declaring integration complete, fill out this table for both Java and browser clients:

| ID | Criterion | Pass condition |
| --- | --- | --- |
| TC-01 | Valid GET | Both Java and browser receive `200` and schema-valid JSON |
| TC-02 | Missing GET | Both read `404` with `code=ORDER_NOT_FOUND` |
| TC-03 | Valid JSON POST | Returns `201`, `Location` header, and GET on new URL returns the created order |
| TC-04 | Business-invalid POST | `422` with `code=INVALID_ORDER`, no order created |
| TC-05 | Malformed JSON POST | `400` with `code=MALFORMED_JSON` |
| TC-06 | Request with custom header | Browser sends preflight and sends real request only when policy allows |
| TC-07 | Blocked origin | Browser cannot read body; Java still calls directly |
| TC-08 | Simulated 401/403 | Client distinguishes both and never confuses them with CORS |
| TC-09 | Simulated 429 | Client reads `Retry-After` and respects retry limits |
| TC-10 | Simulated 500 | Client receives displayable HTTP error rather than treating as network drop |
| TC-11 | Server offline | Java handles IOException/timeout; browser handles rejected fetch |
| TC-12 | JSON parsing | Client catches malformed response JSON independently of HTTP status |
| TC-13 | Real security checks | Once Security is wired: expired token → `401`, missing scope → `403`, ownership checked server-side |
| TC-14 | Contract review | Field names, media types, CORS headers, statuses, and Problem Details agreed between client/backend |

**Sample lab test record**:

~~~text
Environment:
  API       : http://localhost:8080
  Frontend  : http://localhost:5500
  Java      : <JDK version>
  Browser   : <browser version>
Case ID     : TC-06
Request     : POST /api/lab/orders; Content-Type: application/json
Preflight   : OPTIONS; Origin: http://localhost:5500
Observed    : <OPTIONS and POST statuses/headers>
Expected    : OPTIONS allowed; POST returns 201
Result      : PASS / FAIL
Evidence    : <DevTools screenshot or redacted HAR without tokens>
Root cause  : <if FAIL>
Fix / Retest: <fix decision, owner, retest result>
~~~

### Extension Questions

1. Why does `curl` return `200` while the browser throws `TypeError: Failed to fetch`? Which headers and Network entries should you inspect first?
2. Why must `OPTIONS` preflight pass CORS checks even when the real endpoint requires a bearer token?
3. When the browser shows `403` in Network, how do you distinguish a preflight `403` from an authorization `403` on the real `GET`?
4. Why is `Access-Control-Allow-Origin: *` incompatible with cross-origin cookies?
5. If a response includes `Location` yet JavaScript reads `response.headers.get("Location")` as `null`, what configuration should you check?
6. When a `POST` times out after sending, why can immediate retry create duplicate orders, and what mechanism should the API add?

**Reference hints:** (1) inspect origin, OPTIONS, allowed headers, and connectivity; (2) preflight does not carry real request credentials and must run before auth; (3) inspect the method of the failing Network row and whether the real request was ever dispatched; (4) wildcards are forbidden with credentialed CORS; (5) `Access-Control-Expose-Headers`; (6) add an idempotency key or outcome reconciliation.

Upon completion, learners must demonstrate how **the exact same HTTP contract** is consumed by a Java client and permitted or blocked by a browser. DevTools captures, Java outputs, and the error matrix provide the evidence needed to refine CORS, API contracts, or client logic before shipping a real application.
