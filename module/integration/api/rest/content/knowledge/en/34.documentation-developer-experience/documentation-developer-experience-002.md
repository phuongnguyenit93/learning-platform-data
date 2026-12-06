# Getting Started Guide with Re-runnable Requests and Responses

Good REST API documentation must answer the question: **"Can I send my first request and know for sure what the correct result is?"**. A page that merely lists endpoints without stating the environment, authentication method, copyable requests, and sample responses forces integrators to guess. Conversely, a re-runnable getting started guide (*quickstart*) lets learners confirm connectivity on their own, understand the data contract, distinguish client vs. server errors, and detect API changes early.

This lesson belongs to the **Documentation and Developer Experience** chapter of the `INTEGRATION_API_REST` module. We use resources, URIs, HTTP methods/status codes, and request/response contracts with Java/Spring Boot examples. The principles apply to other REST frameworks as well.

After this lesson, you can:

- Identify the components needed in a self-contained and verifiable quickstart.
- Run `GET`/`POST` requests with `curl`, compare status, headers, and JSON bodies; reproduce `400`, `404`, `409` errors and `304` caching.
- Use fixtures, idempotency keys, and scripts to re-run examples without creating uncontrolled side effects.
- Connect examples with OpenAPI, API testing, and the documentation update workflow.

## 1. What Makes a Request and Response "Re-runnable"?

Three properties must be distinguished:

- **Runnable:** there is an accessible server or sandbox and an executable HTTP command.
- **Reproducible:** the input state is known; the same conditions lead to comparable results.
- **Verifiable:** clearly defines which status, headers, and JSON fields constitute the contract to check.

| Quickstart component | Required information | What goes wrong if missing |
| --- | --- | --- |
| Environment | Base URL, version, how to start the server, sample data | Requests go to the wrong host, route, or nonexistent data |
| Tooling | Java/Maven for demo; `curl`, bash, or PowerShell | Copy-pasted commands fail due to shell syntax differences |
| Auth | Does the demo need a token; what permissions are required in prod | `401/403` or secret leaks in documentation |
| Request | Method, URI, query, headers, body, content type | `400/415` from invalid data or `Content-Type` |
| Response | Status, key headers, body, meaning of each field | Unclear whether success actually matches the contract |
| Errors | `4xx` examples with remediation | Client cannot distinguish contract errors from service outages |
| Re-running | Fixtures, IDs/keys, how to reset state, test scripts | Second run gives different results without explanation |

**Do not compare responses byte-for-byte**: `Date`, `traceId`, randomly generated IDs, JSON property ordering, or proxy-added headers may vary. Only compare dynamic values if they are part of a fixture or intentionally fixed by contract.

## 2. Contract of the Demo API

We build a local API at `http://127.0.0.1:8080`. The single fixture is product `42`: "Insulated bottle", price `190000` VND. Endpoints:

| Method | URI | Success / error | Meaning |
| --- | --- | --- | --- |
| `GET` | `/v1/products/42` | `200`; `304` if matching ETag | Read product and conditional caching |
| `POST` | `/v1/orders` | `201`; `400` invalid data; `409` key conflict | Create order with duplicate protection |
| `GET` | `/v1/orders/{id}` | `200` or `404` | View newly created order |
| `GET` | `/v1/products/999` | `404` | Resource does not exist |

Contract rules:

- JSON is exchanged using `Content-Type: application/json` and `Accept: application/json`.
- `productId` is the **string** `"42"`, `quantity` is an integer from 1 to 10.
- `POST /v1/orders` requires `Idempotency-Key`; resending the same key **and the same payload** returns the same order.
- Reusing the key with a different payload returns `409 Conflict`; the demo endpoint returns `400 Bad Request` if the key is missing or data is invalid.
- After `201 Created`, the `Location` header points to the path of the new resource.
- Intentionally triggered errors use `application/problem+json` with fields `type`, `title`, `status`, `detail`.

The demo API requires no auth and stores data **in the memory of a single process**, keeping reproduction simple: restarting the server clears order data and resets the ID counter. This is a learning fixture, not a production-grade idempotency persistence architecture.

## 3. Building a Spring Boot Server for a Truly Runnable Target

### 3.1. Tools and File Structure

Requires **Java 21**, **Maven 3.9+**, `curl`, and network access for Maven to download dependencies on the first run. The example uses Spring Boot **3.5.6**. Create a directory `rest-quickstart` with this structure:

```text
rest-quickstart/
├── pom.xml
└── src/main/java/dev/example/quickstart/QuickstartApplication.java
```

Contents of `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.6</version>
        <relativePath/>
    </parent>
    <groupId>dev.example</groupId>
    <artifactId>rest-quickstart</artifactId>
    <version>1.0.0</version>
    <properties>
        <java.version>21</java.version>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

Save the Java snippet below at the exact package path. For convenience, `@SpringBootApplication` and `@RestController` live in the same file:

```java
package dev.example.quickstart;

import java.net.URI;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@SpringBootApplication
public class QuickstartApplication {
    public static void main(String[] args) {
        SpringApplication.run(QuickstartApplication.class, args);
    }
}

@RestController
@RequestMapping("/v1")
class DemoController {
    private final AtomicInteger nextId = new AtomicInteger();
    private final Map<String, Order> orders = new ConcurrentHashMap<>();
    private final Map<String, Saved> keys = new ConcurrentHashMap<>();

    record Product(String id, String name, long priceVnd) {}
    record CreateOrder(String productId, int quantity) {}
    record Order(String id, String productId, int quantity, String status) {}
    record Saved(CreateOrder input, Order order) {}

    @GetMapping("/products/{id}")
    ResponseEntity<?> product(
            @PathVariable String id,
            @RequestHeader(value = HttpHeaders.IF_NONE_MATCH, required = false)
            String ifNoneMatch) {
        if (!"42".equals(id)) {
            return error(HttpStatus.NOT_FOUND, "Product not found",
                    "No product for id " + id);
        }

        String etag = "\"product-42-v1\"";
        if (etag.equals(ifNoneMatch)) {
            return ResponseEntity.status(HttpStatus.NOT_MODIFIED)
                    .eTag(etag).build();
        }
        return ResponseEntity.ok()
                .eTag(etag)
                .body(new Product("42", "Insulated bottle", 190000));
    }

    @PostMapping("/orders")
    synchronized ResponseEntity<?> createOrder(
            @RequestHeader(value = "Idempotency-Key", required = false)
            String key,
            @RequestBody(required = false) CreateOrder input) {
        if (key == null || key.isBlank()) {
            return error(HttpStatus.BAD_REQUEST, "Missing idempotency key",
                    "Provide a non-empty Idempotency-Key header");
        }
        if (input == null || !"42".equals(input.productId())
                || input.quantity() < 1 || input.quantity() > 10) {
            return error(HttpStatus.BAD_REQUEST, "Invalid order",
                    "productId must be 42; quantity must be 1..10");
        }

        Saved old = keys.get(key);
        if (old != null) {
            if (!old.input().equals(input)) {
                return error(HttpStatus.CONFLICT, "Key reused",
                        "The same key was used with a different payload");
            }
            return created(old.order());
        }

        String id = String.format("ord-%03d", nextId.incrementAndGet());
        Order order = new Order(id, input.productId(),
                input.quantity(), "CREATED");
        orders.put(id, order);
        keys.put(key, new Saved(input, order));
        return created(order);
    }

    @GetMapping("/orders/{id}")
    ResponseEntity<?> order(@PathVariable String id) {
        Order found = orders.get(id);
        return found == null
                ? error(HttpStatus.NOT_FOUND, "Order not found",
                        "No order for id " + id)
                : ResponseEntity.ok(found);
    }

    private ResponseEntity<Order> created(Order order) {
        return ResponseEntity.created(
                URI.create("/v1/orders/" + order.id())).body(order);
    }

    private ResponseEntity<ProblemDetail> error(
            HttpStatus status, String title, String detail) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(status, detail);
        problem.setTitle(title);
        return ResponseEntity.status(status)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem);
    }
}
```

This is a minimal implementation so learners can verify the **HTTP contract**. `synchronized` only coordinates order creation within a single JVM; `Map` loses data on restart. The `If-None-Match` comparison is simplified and does not yet support full ETag syntax and semantics. Production requires transactions, unique constraints, durable idempotency keys across multiple replicas, authentication/authorization, validation, and full cache semantics.

Start the server inside the `rest-quickstart` directory:

```bash
mvn spring-boot:run -Dspring-boot.run.arguments=--server.address=127.0.0.1
```

Once the logs report that the server is listening on port `8080`, keep that terminal open. Binding to the loopback address restricts this unauthenticated demo API to local machine access only. If port `8080` is busy, run with `--server.port=8081` and replace the base URL in subsequent examples.

## 4. Sending GET Requests and Checking ETag

Check your tools:

```bash
java -version
mvn -version
curl --version
```

In bash (Linux/macOS, Git Bash, WSL):

```bash
BASE_URL=http://127.0.0.1:8080
curl -i -sS -H 'Accept: application/json' "$BASE_URL/v1/products/42"
```

In PowerShell, use `curl.exe` to avoid differences with the `curl` alias on some Windows versions:

```powershell
$baseUrl = "http://127.0.0.1:8080"
curl.exe -i -sS -H "Accept: application/json" "$baseUrl/v1/products/42"
```

Illustrative response (unrelated headers omitted):

```http
HTTP/1.1 200
Content-Type: application/json
ETag: "product-42-v1"

{"id":"42","name":"Insulated bottle","priceVnd":190000}
```

Check status `200`, `Content-Type`, `id` as a string, `priceVnd` as a number, and `ETag`. Property/header ordering does not need to match the example identically.

Next, test conditional caching:

```bash
curl -i -sS -H 'If-None-Match: "product-42-v1"' \
  "$BASE_URL/v1/products/42"
```

Expect status `304 Not Modified`, header `ETag: "product-42-v1"`, and **no response body**. On a real API, the client should use the ETag read from the previous response rather than hardcoding it when data can change. Cache rules are also affected by `Cache-Control` and middleware.

## 5. POST to Create an Order and GET to Read Back the Resource

To observe the exact ID `ord-001`, restart the server before the first POST step if you created orders in previous attempts:

```bash
curl -i -sS -X POST "$BASE_URL/v1/orders" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: quickstart-order-001' \
  --data-raw '{"productId":"42","quantity":2}'
```

Expected response when this is the first order:

```http
HTTP/1.1 201
Location: /v1/orders/ord-001
Content-Type: application/json

{"id":"ord-001","productId":"42","quantity":2,"status":"CREATED"}
```

`201 Created` means the server created the resource; `Location` provides the resource's URI. `Idempotency-Key` is a header required by **the demo API**, not a header automatically applicable to every REST API. The request contains `productId`/`quantity`; the response adds `id`/`status`.

Verify that the order was created:

```bash
curl -i -sS "$BASE_URL/v1/orders/ord-001"
```

Expect `200 OK` with the same order. For real systems with DBs and replicas, read-after-write consistency must be documented according to the contract.

Resend the exact same request and key:

```bash
curl -i -sS -X POST "$BASE_URL/v1/orders" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: quickstart-order-001' \
  --data-raw '{"productId":"42","quantity":2}'
```

The demo returns the same `201`, the same `Location`, and the previous order body; **no extra order is created**. Other APIs may specify `200` or replay the prior response verbatim; document your choice consistently. For production, idempotency must be scoped by tenant/caller, match payloads, handle concurrency, use durable storage, and enforce a TTL policy.

## 6. Reproducible Error Responses

Documentation should walk through triggering errors intentionally so integrators know how to distinguish an invalid URI, an invalid payload, and a business conflict.

### 6.1. Nonexistent Resource: 404

```bash
curl -i -sS "$BASE_URL/v1/products/999"
```

Illustrative response:

```http
HTTP/1.1 404
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Product not found",
  "status": 404,
  "detail": "No product for id 999"
}
```

### 6.2. Invalid Payload: 400

```bash
curl -i -sS -X POST "$BASE_URL/v1/orders" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: bad-quantity-001' \
  --data-raw '{"productId":"42","quantity":0}'
```

Expect `400 Bad Request`, `Content-Type: application/problem+json`, and `title` equal to `"Invalid order"`. Another API might choose `422 Unprocessable Content` for semantic errors if clearly specified by its contract.

### 6.3. Same Key with Different Payload: 409

After creating the order in section 5, run:

```bash
curl -i -sS -X POST "$BASE_URL/v1/orders" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: quickstart-order-001' \
  --data-raw '{"productId":"42","quantity":3}'
```

Expect `409 Conflict`, `title` equal to `"Key reused"`. **The precondition** is that the key was already used to create an order with `quantity: 2`. If you restart the server and run this request alone, it will return `201`. Explicitly stating execution order or fixture setup is critical to making examples truly reproducible.

Problem Details per RFC 9457 uses the common fields `type`, `title`, `status`, `detail`, and optionally `instance`. When testing, assert against contract fields; do not rely on JSON ordering or dynamic values like `traceId`. For authenticated APIs, also demonstrate `401 Unauthorized` (not validly authenticated) and `403 Forbidden` (authenticated but lacking permissions).

| Scenario | Client handling |
| --- | --- |
| `400` invalid body | Fix the request before resending |
| `404` | Check URI/resource and data consistency |
| `409` mismatched idempotency key | Keep original payload or use a new key for a new intent |
| `429`/`503` | Bounded retry with backoff + jitter and honor `Retry-After` when present |
| Timeout/reset during `POST` | Retry safely only if the API designs idempotency; the server may have already committed |

## 7. Quick Contract Smoke Test

With the server running, save the snippet below as `smoke.sh`. The script uses bash + curl to check statuses and response stability on replay. It uses its own key `smoke-order-001` so it does not depend on whether section 5 was run.

```bash
#!/usr/bin/env bash
set -eu

BASE_URL="$1"
get_status() {
  curl -sS -o /dev/null -w '%{http_code}' "$@"
}

test "$(get_status "$BASE_URL/v1/products/42")" = "200"
test "$(get_status -H 'If-None-Match: "product-42-v1"' \
  "$BASE_URL/v1/products/42")" = "304"
test "$(get_status "$BASE_URL/v1/products/999")" = "404"

order1=$(curl -fsS -X POST "$BASE_URL/v1/orders" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: smoke-order-001' \
  --data-raw '{"productId":"42","quantity":2}')
order2=$(curl -fsS -X POST "$BASE_URL/v1/orders" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: smoke-order-001' \
  --data-raw '{"productId":"42","quantity":2}')
test "$order1" = "$order2"

test "$(get_status -X POST "$BASE_URL/v1/orders" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: smoke-invalid-001' \
  --data-raw '{"productId":"42","quantity":0}')" = "400"
test "$(get_status -X POST "$BASE_URL/v1/orders" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: smoke-order-001' \
  --data-raw '{"productId":"42","quantity":3}')" = "409"

printf 'Smoke test PASS\n'
```

Run in bash:

```bash
bash smoke.sh http://127.0.0.1:8080
```

When a `test` assertion fails, `set -e` exits the script with a non-zero exit code. `curl -f` makes the two successful POSTs fail if the server returns HTTP 4xx/5xx. Re-running the script against the same server creates no additional orders: the key and payload remain unchanged. After a restart, the ID resets, yet the script still verifies the contract.

**Limitation:** whole-body string equality only makes sense for a demo with fixed serialization. In production CI, use a JSON parser/JSON Schema or contract-testing tool to verify `Content-Type`, `Location`, schemas, status, and key fields, rather than requiring byte-identical responses. Never run write-performing scripts against production unless given a dedicated sandbox/fixture and proper permissions.

## 8. Linking the Quickstart to OpenAPI

The quickstart describes the user's minimal journey; **OpenAPI** describes the machine-readable contract. Both must stay consistent on URIs, methods, schemas, and responses. OpenAPI 3.1 excerpt for getting a product:

```yaml
openapi: 3.1.0
info:
  title: REST Quickstart Demo
  version: 1.0.0
servers:
  - url: http://127.0.0.1:8080
paths:
  /v1/products/{id}:
    get:
      summary: Read a product
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
          example: "42"
        - name: If-None-Match
          in: header
          required: false
          schema:
            type: string
      responses:
        "200":
          description: Product found
          content:
            application/json:
              schema:
                type: object
                required: [id, name, priceVnd]
                properties:
                  id: { type: string }
                  name: { type: string }
                  priceVnd: { type: integer, format: int64 }
              example:
                id: "42"
                name: Insulated bottle
                priceVnd: 190000
        "304":
          description: Representation unchanged per ETag
        "404":
          description: Product not found
          content:
            application/problem+json:
              schema:
                type: object
                properties:
                  type: { type: string }
                  title: { type: string }
                  status: { type: integer }
                  detail: { type: string }
```

The official OpenAPI document must also describe `POST /v1/orders`: required `Idempotency-Key` header, `CreateOrder` body, `201` with `Location`, and `400`/`409` in Problem Details format. When adding pagination, specify `limit`, `cursor`, `nextCursor`, or `Link` and how to advance to the next page. When adding auth, declare `securitySchemes` along with operation scopes/permissions.

To prevent docs from drifting away from code, every API change should update **the implementation, OpenAPI, sample requests, sample responses, and tests** in the same PR. CI can generate a client from the spec, run contract tests, run smoke tests against a staging server, and check for breaking changes before releasing a new version.

### APIs Requiring Authentication

The local example disables auth to focus on HTTP. Production documentation must explain how to obtain a sandbox token, minimum required permissions, expiration time, and how to handle `401/403`. Once a token is obtained through the authorized provisioning mechanism:

```bash
# API_BASE_URL and API_TOKEN are configured in the test environment.
curl -i -sS "$API_BASE_URL/v1/products/42" \
  -H "Authorization: Bearer $API_TOKEN" \
  -H 'Accept: application/json'
```

Never commit real tokens into source code, sample requests, screenshots, or logs. In browsers, CORS, cookies/`SameSite`, and CSRF can also affect API calls; a passing `curl` example does not prove the frontend has CORS configured correctly.

## 9. When Examples Fail to Run: Diagnostic Workflow

| Symptom | Check | Fix |
| --- | --- | --- |
| `curl: (7) Failed to connect` | Server, port, host, startup logs | Start the server and fix the base URL |
| Unexpected `404` | `/v1`, route, fixture ID | Use the exact URI and sample data |
| `400` on POST | JSON, `Content-Type`, field types and values | Compare against request contract |
| `401`/`403` on authenticated API | Token, scope, resource permissions | Verify auth and authorization |
| `409` on replay | Key already used with a different payload | Replay only with the same payload or use a new key |
| Not getting `304` | ETag or proxy modifying headers | Reuse the ETag from the first GET |
| `429`/`503` | Rate limit, overload, maintenance | Wait and perform bounded retry if safe |
| Body differs from illustration | Version, fixture, dynamic data | Compare schema and stable fields |

Before publishing a quickstart, editors should test from a clean environment: install the required tools, start the server, send requests in exact order, inspect responses, replay keys, run the smoke test, and document encountered errors. Examples are trustworthy only when **someone else can copy the commands, predict the results, and pinpoint what went wrong**.

## 10. Practice Exercises

**Exercise 1 — Write a complete quickstart.** A page only says "POST /v1/orders, body `{"productId":42}`". Add the base URL, method, headers, schema, properly typed JSON, `201` response, `Location`, and a GET request to verify the new order.

**Exercise 2 — Controlled replay.** Run section 5 twice with the same key/payload, then change quantity to 3 while keeping the key. Record status, body, and number of orders created; explain why production needs durable idempotency key storage across multiple Pods.

**Exercise 3 — Negative tests.** Use curl to reproduce `400`, `404`, `409`, and write assertions checking status, `Content-Type`, and stable fields in Problem Details. Do not assert on trace IDs or JSON property order.

**Exercise 4 — OpenAPI.** Extend section 8 for `POST /v1/orders`, describing `requestBody`, `Idempotency-Key`, quantity min/max, `201`/`400`/`409`, and response examples. Propose a CI step to detect spec drift from implementation.

**Exercise 5 — Two shells.** Call GET/POST using bash/curl and PowerShell/`curl.exe`. Document differences in JSON quoting, URL variables, and reading headers/statuses; write instructions so users on both operating systems can copy and run them.

**Completion criteria:** learners can stand up the demo API themselves, send and replay requests, verify status/headers/body, explain the errors and idempotency, run a safely repeatable smoke test, and link examples to the OpenAPI contract and API test suite.
