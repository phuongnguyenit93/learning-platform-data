# 409 and 412 Due to Business Conflicts or Stale ETag

In a REST API, two users editing the same order or document can produce two very different kinds of conflicts. One user tries to cancel an **already paid** order: the current business state forbids the operation, which fits `409 Conflict`. Another updates based on a **stale version** of the resource: the `If-Match` precondition no longer holds, which fits `412 Precondition Failed`. Both can arise on the very same endpoint, yet client diagnosis and recovery must differ.

This lesson belongs to the **Troubleshooting** chapter of module `INTEGRATION_API_REST`. Learners will connect resources/URIs, HTTP methods, status codes, data contracts, ETag caching, idempotency, authorization, Problem Details, and Java/Spring API testing to handle errors commonly lumped together as "conflict".

After this lesson, you will be able to:

- Determine when to use `409`, `412`, or `428 Precondition Required`, and distinguish them from `400`, `404`, `422`, and `304`.
- Read and send strong ETags via `ETag` and `If-Match`, understanding why requests receive `412` when a resource has changed.
- Build conditional updates in Spring Boot ensuring version checks and writes execute as a single **atomic** operation.
- Diagnose failures using logs, HTTP traces, database versions, and concurrent-request tests.
- Design clear error responses telling clients when to reload, reconcile changes, or choose a different business action.

## 1. Recognizing the True Nature of 409 and 412

| Situation | Typically appropriate code | Diagnostic question |
| --- | --- | --- |
| Client requests cancelling a paid order, forbidden by rules | `409 Conflict` | Does the **current business state** forbid the operation? |
| Client PATCHes with `If-Match: "ord-42-v7"` while current ETag is `"ord-42-v8"` | `412 Precondition Failed` | Does the **HTTP precondition** supplied by the client still hold? |
| Server requires `If-Match` for mutations, client omits it | `428 Precondition Required` | Did the request include the **contract-required precondition**? |
| Malformed JSON or missing required fields | `400 Bad Request` | Is there a syntax error or input contract violation? |
| Syntactically valid data violating semantic API rules | `422 Unprocessable Content`, per contract | Are the submitted values invalid regardless of resource version? |
| Resource does not exist or existence cannot be revealed | `404 Not Found` | Can the requested resource be found and accessed? |
| `GET` with `If-None-Match` matching current ETag | `304 Not Modified` | Can the client reuse its cached representation? |

**`409`** indicates the request cannot complete because it conflicts with the current state of the resource. The server should provide enough detail for the client to identify the conflict source and resolve it. Examples: transitioning an order from `PAID` to `CANCELLED` violates workflow rules; two users try to reserve the same single seat; a resource is locked by another operation.

**`412`** means at least one **HTTP request precondition** evaluated to false on the server. A classic example is `If-Match` on `PUT`, `PATCH`, or `DELETE`. `412` is not synonymous with any custom "version mismatch" invented by a developer: verify whether the request uses HTTP conditional mechanisms. If an API sends `version` inside the JSON body instead of headers, choosing `409` or another code must be specified consistently in the contract.

With `409`, users typically need to **change their decision or business flow**. With `412`, users typically need to **fetch the latest version and reconcile changes**; blindly swapping in the new ETag and resending the old body risks overwriting someone else's work.

## 2. Reproducing the Issue: Two Clients Updating One Order

The resource starts in state `PENDING`:

```http
GET /v1/orders/ord-42 HTTP/1.1
Host: api.example.com
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "ord-42-v7"
Cache-Control: no-store

{"id":"ord-42","status":"PENDING"}
```

Clients A and B both read ETag `"ord-42-v7"`. Client A pays the order:

```http
PATCH /v1/orders/ord-42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-Match: "ord-42-v7"

{"status":"PAID"}
```

The server verifies ETag version 7 is still current, permits the transition, and increments version to 8:

```http
HTTP/1.1 204 No Content
ETag: "ord-42-v8"
```

Client B still holds the old ETag and tries to cancel the order:

```http
PATCH /v1/orders/ord-42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-Match: "ord-42-v7"

{"status":"CANCELLED"}
```

Response now:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/stale-representation",
  "title": "Resource version is stale",
  "status": 412,
  "detail": "Reload the resource and review the latest state."
}
```

Client B performs a fresh `GET` and sees `"ord-42-v8"` with status `PAID`. If B resends the cancel request using the **correct version 8 ETag**, the HTTP precondition passes, yet business rules still forbid cancelling a paid order:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-state-transition",
  "title": "Order cannot be cancelled",
  "status": 409,
  "detail": "Orders in PAID state cannot transition to CANCELLED."
}
```

Key point: **with the exact same goal "cancel order", client B can hit `412` first and `409` second**. `412` signals the client acted on a stale copy; `409` signals the action is invalid even against the latest state.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant API as REST API
    A->>API: GET /orders/ord-42
    API-->>A: 200, ETag v7, PENDING
    B->>API: GET /orders/ord-42
    API-->>B: 200, ETag v7, PENDING
    A->>API: PATCH PAID, If-Match v7
    API-->>A: 204, ETag v8
    B->>API: PATCH CANCELLED, If-Match v7
    API-->>B: 412 Precondition Failed
    B->>API: GET /orders/ord-42
    API-->>B: 200, ETag v8, PAID
    B->>API: PATCH CANCELLED, If-Match v8
    API-->>B: 409 Conflict
```

The diagram illustrates the **principle** without dictating that every server emit these exact error bodies. The API contract should specify status codes, `type`, `title`, and extension fields consistently.

## 3. Understanding ETags and HTTP Preconditions

### 3.1. ETag Is a Validator, Not a Decorative Label

`ETag` is an HTTP response header representing a **validator** for the returned representation. Example:

```http
ETag: "ord-42-v7"
```

ETag values are double-quoted. Servers may generate ETags from resource versions, content hashes, or other mechanisms, provided they accurately match the served representation. Although `"ord-42-v7"` encodes a version in this demo contract, clients must treat it as an **opaque token** and never assume incrementing `v7` to `v8` is valid.

There are two kinds:

- **Strong ETag**, e.g., `"ord-42-v7"`, suitable for byte-exact representation comparisons with `If-Match`.
- **Weak ETag**, e.g., `W/"ord-42-v7"`, indicates semantic equivalence in certain caching scenarios and **does not satisfy strong comparison in `If-Match`**.

Never strip `W/`, drop quotation marks, or alter an ETag. Representation variants such as language, media type, or content encoding must also be accounted for when designing strong validators and caches. Never reuse the same strong tag across differing representations in a way that violates strong comparison rules.

### 3.2. Which Headers Pair with ETag?

| Request | Header | When condition matches / fails |
| --- | --- | --- |
| `GET` or `HEAD` | `If-None-Match: "tag"` | Matches → typically `304`; differs → returns current representation |
| `PATCH`, `PUT`, `DELETE` | `If-Match: "tag"` | Matches strong ETag → proceeds if business rules allow; differs → `412` |
| `PATCH`, `PUT`, `DELETE` | `If-Match: *` | Only requires the resource currently exists; **does not prevent lost updates from version changes** |
| Non-`GET`/`HEAD` methods | `If-None-Match` | If the "no match" condition fails, typically `412` |
| Update methods | `If-Unmodified-Since` | Fails → `412` per HTTP rules, though timestamp precision is weaker than ETag |
| Update methods where server requires precondition | Required header omitted | Can return `428 Precondition Required` per API policy |

`If-Match` accepts a list of ETags or `*` per HTTP syntax; servers must apply **strong comparison** rules. The illustrative code in Section 5 checks only a **single strong ETag** for clarity and must be extended for production. Evaluation order of preconditions and resource state follows HTTP rules; preconditions do not bypass authentication, authorization, resource existence, or basic request validity checks.

### 3.3. Why ETags Prevent Lost Updates

Without preconditions, two requests reading version 7 and writing sequentially can suffer an unintended **last write wins** overwrite:

```text
Read state v7
  Client A ----------------> PATCH status PAID
  Client B ----------------> PATCH status CANCELLED
                                         |
                         Without conditional writes,
                         the later update can overwrite the earlier result
```

With `If-Match`, the client states: "apply my change only if the representation is still the version I read." The server must **check the precondition and write the update in one atomic operation or safe concurrency mechanism**; splitting into `SELECT version` followed by an unconditional `UPDATE` allows both requests to pass the check and overwrite each other.

ETags do not solve business conflicts on their own: even when a client sends the latest version, "cancel a paid order" must still be blocked by domain rules.

## 4. Rapid Diagnosis from HTTP Traces

When encountering `409` or `412`, do not rush to change exception mappings in the controller. Capture the **actual request and response** (minus sensitive data) and ask:

1. **Which endpoint failed?** Do method, URI template, request ID, and HTTP status match across client, gateway, and application?
2. **Did the request include a precondition header?** Is `If-Match` or `If-Unmodified-Since` present? Is it properly quoted? Did a proxy strip it, an SDK omit it, or something downgrade it to a weak ETag?
3. **What is the resource's current state?** After valid authentication and authorization, read the latest copy along with its ETag, business status, and storage version.
4. **Did the precondition fail or the domain rule fail?** Stale `If-Match` → `412`; valid precondition with disallowed transition → `409`.
5. **Was there real concurrency?** Check near-simultaneous requests, DB commits, transaction rollbacks, gateway/client retries, and optimistic-lock failures.
6. **Which layer emitted the error?** Proxy, service, or database constraint? Never infer root cause from status code alone.

Symptom table:

| Observation | Hypothesis | How to confirm |
| --- | --- | --- |
| `412` after user leaves screen open a long time | Stale ETag from old version | Fresh `GET`, compare ETags and update history |
| `412` right after client did a `GET` | Race between GET and PATCH, stale read replica, or wrong representation variant | Trace by resource, DB version, routing, caching |
| `412` with `If-Match: W/"..."` | Weak tag fails strong comparison | Compare raw ETag on GET vs. request |
| `428` on PATCH | Client omitted `If-Match` | Compare HTTP request before and after SDK/proxy |
| `409` when cancelling `PAID` order | Transition forbidden by business rules | State machine and audit events |
| `409` when creating resource | Unique key, reservation, or idempotency conflict | Constraints, domain rules, and contract |
| Update disappears with no `412` | Version check and write are non-atomic | Audit `UPDATE WHERE version=?`, `@Version`, transactions |
| `409` spikes after rollout | Client/server contract version skew, unsafe retries, or changed domain rules | Correlation IDs, release diffs, error `type`, request payloads |

**Authorization note:** only read current state or return an ETag after verifying the caller has access to the resource. Error payloads must never disclose order status, customer info, or the existence of unauthorized resources.

## 5. Spring Boot Demo: Version Contention and Business State

The example below uses **Spring Boot Web** and `ConcurrentHashMap.compute` to make the ETag check + state update a single atomic step **within one JVM**. Only order `ord-42` exists, starting in `PENDING` at version 7. There is no database, auth, or multi-instance support; this simulation highlights the difference between `412` and `409`.

### 5.1. Creating the Minimal App

Requires Java 17+ and a Spring Boot 3 project with `spring-boot-starter-web`. To build from scratch with Maven, use this minimal `pom.xml`:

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
    <artifactId>rest-conflict-demo</artifactId>
    <version>1.0.0</version>
    <properties>
        <java.version>17</java.version>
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

File `src/main/java/dev/example/ConflictDemoApplication.java`:

```java
package dev.example;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@SpringBootApplication
public class ConflictDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConflictDemoApplication.class, args);
    }
}

@RestController
@RequestMapping("/v1/orders")
class OrdersController {
    record Order(String id, String status, long version) {}
    record ChangeStatus(String status) {}

    private final Map<String, Order> orders = new ConcurrentHashMap<>(
            Map.of("ord-42", new Order("ord-42", "PENDING", 7)));

    @GetMapping("/{id}")
    ResponseEntity<?> get(@PathVariable String id) {
        Order order = orders.get(id);
        if (order == null) {
            return problem(HttpStatus.NOT_FOUND, "Order not found",
                    "No order for the requested id");
        }
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .eTag(etag(order))
                .body(Map.of("id", order.id(), "status", order.status()));
    }

    @PatchMapping(path = "/{id}", consumes = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<?> patch(
            @PathVariable String id,
            @RequestHeader(value = HttpHeaders.IF_MATCH, required = false)
            String ifMatch,
            @RequestBody(required = false) ChangeStatus body) {
        if (ifMatch == null || ifMatch.isBlank()) {
            return problem(HttpStatus.PRECONDITION_REQUIRED,
                    "If-Match required", "Send the ETag from the last GET");
        }
        if (body == null || (!"PAID".equals(body.status())
                && !"CANCELLED".equals(body.status()))) {
            return problem(HttpStatus.BAD_REQUEST,
                    "Invalid status", "Expected PAID or CANCELLED");
        }

        AtomicReference<ResponseEntity<?>> result = new AtomicReference<>();

        // compute keeps version check + mutation in one atomic step.
        orders.compute(id, (key, current) -> {
            if (current == null) {
                result.set(problem(HttpStatus.NOT_FOUND,
                        "Order not found", "No order for the requested id"));
                return null;
            }
            // Demo checks a single strong ETag only: does not parse lists or *.
            if (!etag(current).equals(ifMatch)) {
                result.set(problem(HttpStatus.PRECONDITION_FAILED,
                        "Stale ETag", "Reload the order before updating"));
                return current;
            }
            if ("PAID".equals(current.status())
                    && "CANCELLED".equals(body.status())) {
                result.set(problem(HttpStatus.CONFLICT,
                        "Invalid state transition",
                        "A paid order cannot be cancelled"));
                return current;
            }
            if (current.status().equals(body.status())) {
                result.set(ResponseEntity.noContent()
                        .eTag(etag(current)).build());
                return current;
            }
            if (!"PENDING".equals(current.status())) {
                result.set(problem(HttpStatus.CONFLICT,
                        "Invalid state transition",
                        "This order cannot change state again"));
                return current;
            }
            Order updated = new Order(
                    current.id(), body.status(), current.version() + 1);
            result.set(ResponseEntity.noContent()
                    .eTag(etag(updated)).build());
            return updated;
        });

        return result.get();
    }

    private String etag(Order order) {
        return "\"" + order.id() + "-v" + order.version() + "\"";
    }

    private ResponseEntity<ProblemDetail> problem(
            HttpStatus status, String title, String detail) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(status, detail);
        body.setTitle(title);
        return ResponseEntity.status(status)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(body);
    }
}
```

Run in the project directory:

```bash
mvn spring-boot:run
```

The app listens on port `8080` by default. Run this demo only on a learning machine and test network. `ConcurrentHashMap.compute` protects updates to a key **within one process**; it cannot replace database transactions/locking across multiple Pods.

### 5.2. Reproducing 204, 412, and 409 with curl

Use bash/Linux/macOS/WSL. Inspect both headers and bodies with `-i`:

**Step 1 — Read initial ETag:**

```bash
BASE_URL=http://127.0.0.1:8080

curl -i -sS "$BASE_URL/v1/orders/ord-42"
```

Expected: `200`, `ETag: "ord-42-v7"`, body containing `"status":"PENDING"`.

**Step 2 — Pay using version v7:**

```bash
curl -i -sS -X PATCH "$BASE_URL/v1/orders/ord-42" \
  -H 'Content-Type: application/json' \
  -H 'If-Match: "ord-42-v7"' \
  --data-raw '{"status":"PAID"}'
```

Expected: `204 No Content`, `ETag: "ord-42-v8"`, no body.

**Step 3 — Resend with stale precondition:**

```bash
curl -i -sS -X PATCH "$BASE_URL/v1/orders/ord-42" \
  -H 'Content-Type: application/json' \
  -H 'If-Match: "ord-42-v7"' \
  --data-raw '{"status":"CANCELLED"}'
```

Expected: `412` with `title: "Stale ETag"`. Verify again:

```bash
curl -i -sS "$BASE_URL/v1/orders/ord-42"
```

The `200` response now returns `"status":"PAID"` and ETag `"ord-42-v8"`.

**Step 4 — Send fresh precondition for invalid operation:**

```bash
curl -i -sS -X PATCH "$BASE_URL/v1/orders/ord-42" \
  -H 'Content-Type: application/json' \
  -H 'If-Match: "ord-42-v8"' \
  --data-raw '{"status":"CANCELLED"}'
```

Expected: `409` with `title: "Invalid state transition"`. Neither status nor version changed in Steps 3 and 4.

**Step 5 — Omit If-Match:**

```bash
curl -i -sS -X PATCH "$BASE_URL/v1/orders/ord-42" \
  -H 'Content-Type: application/json' \
  --data-raw '{"status":"CANCELLED"}'
```

Expected: `428`, requiring a precondition before updating.

On PowerShell, use `curl.exe` and pass JSON according to your PowerShell version's quoting rules. If quoting gets tricky, save the body to a local JSON file and pass `--data-binary @body.json` (path and quoting depend on your shell). Never use `-k` to skip TLS verification against real APIs.

To reproduce from the beginning, restart the **demo server** to restore `ord-42` to `PENDING`, version 7. Resetting state is essential because the payment step mutated in-memory state.

### 5.3. Contention When Two Requests Arrive Simultaneously

Open two terminals, both sending `If-Match: "ord-42-v7"`, one PATCHing `PAID` and the other `CANCELLED`. With `ConcurrentHashMap.compute`, updates to the same key serialize through the atomic block: whichever arrives first may receive `204`, and the later request sees version 8 and receives `412`. **Do not predict which side wins**: network timing and scheduling decide execution order.

When testing races, follow up with a final GET to confirm the version incremented only once and no data was silently overwritten. Across multiple instances, replace JVM-local locking with shared-storage concurrency control.

## 6. From Demo to Database: Atomic Check-and-Write

In Spring Data JPA, optimistic locking typically uses a `@Version` field:

```java
@Entity
class OrderEntity {
    @Id
    private String id;

    @Version
    private Long version;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;
}
```

Typical update flow:

1. Read the entity after authentication/authorization; compute ETag from the right version/representation.
2. Evaluate `If-Match` right before modifying state inside the transaction.
3. Validate state transition rules: e.g., `PAID` cannot transition to `CANCELLED`.
4. Save the entity; on flush/commit, `@Version` detects if another writer modified the row concurrently.
5. If the transaction fails with an optimistic lock exception on a request **carrying an HTTP precondition**, return `412` after rollback (confirming the exception type). If version matches yet domain rules forbid the change, return `409`.
6. Only return the ETag of the **committed version** after persistence genuinely succeeds; never emit a new ETag if the transaction subsequently rolls back.

Crucially, `@Version` by itself **does not read the `If-Match` header**. If the client sends a stale ETag and code ignores the header, JPA reads the latest entity and overwrites it under the old request. You must bind **the HTTP validator to the DB version**.

Without an ORM, an illustrative SQL optimistic compare-and-swap pattern is:

```sql
UPDATE orders
   SET status = :new_status,
       version = version + 1
 WHERE id = :id
   AND version = :expected_version;
```

`affected_rows = 1` means the conditional update succeeded on one row. If `0`, distinguish non-existent resource (`404`), version changed (`412` for `If-Match`), or another business constraint. A single `UPDATE` with `WHERE version = ?` prevents split check-then-write races. Domain state checks must also occur under appropriate transactions/locks or within the `WHERE` predicate when needed.

Avoid the "`SELECT version` → compare ETag → unconditional `UPDATE`" pattern outside a transaction: two requests can read the same version, both pass the check, and cause a **lost update**.

### 6.1. Representation ETag vs. DB Row Version

An internal row version is only **one way** to build an ETag. If the response combines data from multiple tables, field-level visibility permissions, language, media type, or representation mapping where the main row version doesn't change, using a single row version directly can produce an invalid strong ETag. Pick a validator reflecting the actual representation, aligned with caching, `Vary`, and `Content-Encoding` as needed.

Conversely, do not arbitrarily leak internal `version` numbers in JSON and expect clients to compute ETags themselves. The HTTP contract should deliver `ETag` as a response header and have clients send back the **exact value**. If architecture also requires a JSON version field, specify the relationship between both clearly.

## 7. Defining Clear Error Responses with Problem Details

RFC 9457 standardizes `application/problem+json` error bodies. Example for a state conflict:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-state-transition",
  "title": "Invalid state transition",
  "status": 409,
  "detail": "Cannot cancel an order after payment.",
  "instance": "/v1/orders/ord-42",
  "currentState": "PAID",
  "allowedActions": ["refund"]
}
```

Here `currentState` and `allowedActions` are **API-defined extensions**, included only when the caller is authorized to view the resource. `type` should be a stable URI identifying the error category; never force clients to parse `detail` strings for control flow. For `412`:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/stale-representation",
  "title": "Stale representation",
  "status": 412,
  "detail": "The order changed after the client last read it."
}
```

Clients should branch on **status + type**, combined with request IDs and recovery guidance. `detail` is human-readable and may be localized. Never put stack traces, SQL, tokens, personal data, or ETags of unauthorized resources into error responses.

| Error type | Client / user guidance |
| --- | --- |
| `412` stale ETag | Reload latest copy, inspect diff, merge if needed, and ask user to confirm before writing |
| `409` domain conflict | Choose a valid action for the current state, e.g., request a refund instead of cancelling a paid order |
| `428` missing precondition | GET the ETag and send `If-Match` on the next PATCH/PUT/DELETE |
| `400`/`422` invalid input | Fix payload/schema; never retry the same request infinitely |
| `404` | Verify resource/URI and access permissions |

Never blindly auto-retry `409` or `412` with random backoff hoping it succeeds. Certain transient contention `409`s may be retried under specialized policies, but **business-rule `409`s and stale-ETag `412`s normally require changed action**. If a client automatically fetches the new ETag and replays the old body without prompting the user, overwrite protection is defeated at the UX layer.

## 8. Caches, Proxies, Idempotency, and Sources of Confusion

### 8.1. Conditional Caching Differs from Conditional Updates

`If-None-Match` is used on reads: if the tag still matches, the server returns `304` so the client reuses its cached copy. `If-Match` **protects updates**: if the tag no longer matches, the server typically returns `412`. The two headers differ in intent and ETag comparison rules.

A `GET` returning `ETag` can still include `Cache-Control: no-store` for sensitive resources. Using ETags to prevent lost updates **does not require** allowing caches to store responses. Conversely, when a CDN or browser caches representations, inspect `Cache-Control`, `Vary`, ETags, and request routing so clients do not receive overly stale validators.

### 8.2. Idempotency Keys and Versions Are Not the Same

- **`Idempotency-Key`**: identifies a single intent to create/execute an operation so retries do not duplicate side effects, especially useful on `POST`. Requires storing key, payload fingerprint, and status/result per API policy.
- **`If-Match` + ETag**: permits updating a resource only if its representation has not changed since the client read it.

Both mechanisms can be combined. For example, paying an order: an idempotency key prevents double-charging on retries; ETag prevents updating from a stale state. Reusing an idempotency key with a different payload or sending a duplicate while the first is still in flight is mapped to `409` by some APIs; that is a **conflict under the API's idempotency contract**, not a `412`.

### 8.3. Proxies and Multiple Replicas

When an API runs across multiple Pods:

- If ETags are computed in Pod-local memory, clients receive inconsistent validators across requests.
- If `GET` reads from a lagging replica while `PATCH` writes to the primary, clients may send stale ETags immediately after reading. Measure replication lag and define a read-after-write policy.
- If a proxy strips or mis-normalizes `If-Match`, the server may unexpectedly return `428`/`412`.
- If a gateway retries unsafe methods after timeouts without idempotency, it can create extra contention or side effects.

Inspect **raw HTTP** at client, gateway, and server with correlation IDs. Never use ETags, URIs with customer IDs, or sensitive headers as high-cardinality metric labels.

## 9. Testing and Real-World Incident Runbook

### 9.1. High-Value Test Suite

| Test case | Setup | Expected outcome |
| --- | --- | --- |
| Read version | GET `ord-42` while `PENDING` | `200`, strong ETag v7 |
| Update with matching ETag | PATCH `PAID` with `If-Match v7` | `204`, ETag v8, DB updated once |
| Stale ETag | PATCH with `If-Match v7` after v8 | `412`, DB unchanged |
| Business conflict | PATCH `CANCELLED` with ETag v8 when `PAID` | `409`, DB unchanged |
| Missing precondition | PATCH without `If-Match` | `428` per demo contract |
| Non-existent resource | GET/PATCH missing ID with precondition | Proper `404` after auth check |
| Concurrent updates | Two PATCHes with ETag v7 from two clients | One succeeds, other gets `412`; zero lost updates |
| Cache validator | GET with `If-None-Match` matching current tag on conditional-GET endpoint | `304` with no body per contract |

The `GET` demo in Section 5 attaches an ETag via `ResponseEntity`; Spring MVC supports conditional GET checks when returning an ETag. Always **send an `If-None-Match` request and verify `304` on your exact Spring version**, as framework or proxy behavior can differ from hand-rolled HTTP handling. On other stacks, verify or implement conditional GET logic accordingly.

When testing Spring/JPA, force two transactions to race against a real DB rather than issuing two sequential HTTP calls. Verify optimistic locking on flush/commit, final state, and change history.

### 9.2. Runbook for Sudden `409` or `412` Spikes

1. **Scope the impact:** route, method, client version, start time, latest release, and proportion of conditional requests.
2. **Group by status and problem `type`:** stale ETag, invalid state transition, duplicate command, missing precondition; never lump everything into "conflict".
3. **Correlate logs by correlation ID:** what `If-Match` the request carried, what version the server saw, domain state, and whether transactions rolled back or threw optimistic-lock exceptions.
4. **Safely reproduce on one resource in staging:** GET → PATCH with current ETag → PATCH with old ETag → GET → PATCH domain conflict.
5. **Inspect concurrency and storage:** transaction boundaries, `@Version`, conditional updates, cache/replica lag, proxies, retries, and background jobs touching the same resource.
6. **Fix the root cause:** fix UI caching stale ETags, sync validator caches, add atomic CAS, adjust business rules/contracts, or add conflict-reconciliation UX.
7. **Verify post-fix:** `409`/`412` rates match expected behavior, zero lost updates, zero duplicate writes, and no auth/cache regressions.

Suggested safe internal log format:

```text
request_id=req-7f1 method=PATCH route=/v1/orders/{id}
outcome=412 reason=stale_if_match resource_kind=order
requested_version=7 current_version=8
transaction=not_started
```

`requested_version`/`current_version` are internal diagnostic fields if the system uses numeric versions; never assume clients can parse ETags into numbers. Never log tokens, sensitive bodies, customer identities, or full validators unnecessarily.

## 10. Practice Exercises and Self-Check Questions

**Exercise 1 — Status Code Classification.** Classify these cases: (a) cancelling a paid order; (b) PATCH with stale `If-Match`; (c) PATCH omitting `If-Match` when required; (d) malformed JSON body; (e) non-existent resource ID. Pick the right codes and explain their semantics. Which cases require reloading the resource, and which require changing the business action?

**Exercise 2 — Reproducing the Error Chain.** Run the Spring Boot demo and note ETag v7; PATCH `PAID` and note ETag v8; try cancelling with v7 then v8. Verify `204 → 412 → 409` and confirm the final resource remains `PAID`. Explain why blindly swapping in the new ETag is dangerous.

**Exercise 3 — Catching Races.** Two clients read v7 and send PATCH simultaneously. Write a test creating genuine concurrency (barrier, executor, or distributed setup), asserting only one write commits and version increments once. If code uses separate `SELECT` and `UPDATE`, explain how both writers can win.

**Exercise 4 — Spring Data JPA Design.** Add `@Version` to an entity, passing the GET ETag into `If-Match` on PATCH. Identify where optimistic lock exceptions are caught, transaction rollback occurs, and the new ETag is issued. Race two transactions on the same entity to verify the resulting status.

**Exercise 5 — Production Diagnosis.** After a rollout, `412` rates jump 10x; most clients GET from read replicas and PATCH against the primary. Propose hypotheses, metrics/logs to read, a read-after-write test, and remediation steps. Do not assume clearing caches alone is sufficient.

**Exercise 6 — Helpful Error Responses.** Design two Problem Details payloads: one for `409 invalid-state-transition` and one for `412 stale-representation`, including `type` and UI recovery hints. Expose current state only when the caller is authorized to view the resource.

**Completion criteria:** accurately identify **`409` from state/business conflicts** and **`412` from failed HTTP preconditions**, handle `428` when preconditions are omitted, use strong ETag/`If-Match` properly, understand atomicity of conditional updates, and prove via requests/tests that the system never silently overwrites another client's changes.
