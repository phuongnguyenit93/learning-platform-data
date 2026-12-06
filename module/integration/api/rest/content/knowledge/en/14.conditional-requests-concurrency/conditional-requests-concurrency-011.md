# Concurrency Testing with Multiple Simultaneous Requests

## 1. Problem: Two Clients Editing the Same Resource

In an inventory management system, product **P-100** has name **"Bút xanh"** and data version **7**. Two employees open the edit screen simultaneously. Person A changes the name to **"Bút xanh đậm"**; person B changes it to **"Bút xanh nhạt"**. Both click Save at nearly the same moment.

If the server simply runs **read → modify → write**, one request can overwrite the other's result without reporting any error. This is a **lost update**. If both operations are "reserve the last remaining unit," bad handling can also cause overselling or double booking.

A REST API with a conditional-update contract can use **ETag** and **If-Match** to catch stale versions. However, **sending one succeeding request and one failing request sequentially does not prove the API handles concurrency properly**. You must test multiple requests starting from **the same initial state**, at the same time, running across separate transactions.

In the **INTEGRATION_API_REST** module, this lesson links resources, URIs, HTTP methods and status codes, data contracts, idempotency, authn/authz, error handling, OpenAPI, and Java/Spring testing. The focus is **designing tests to prove correctness when multiple requests mutate data concurrently**, not merely measuring throughput under heavy load.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **concurrency testing**, load testing, sequential testing, and retry testing.
2. Design invariants and expected outcomes when two requests both send **If-Match** on the same version.
3. Verify **lost updates, double booking, overselling, duplicate processing**, and partial updates.
4. Generate real concurrency in Java/JUnit tests using **ExecutorService, CountDownLatch**, and an HTTP client against a live server.
5. Understand why **@Version**, atomic version checks, DB constraints, and transactions matter more than controller `if` checks.
6. Distinguish **412 Precondition Failed**, **428 Precondition Required**, **409 Conflict**, validation errors, and internal **5xx** failures.
7. Test retries/idempotency and asynchronous side effects without merely counting HTTP 2xx codes.
8. Build a test matrix, techniques to increase reproducibility, acceptance criteria, and observability for concurrent request tests.

## 2. How Does Concurrency Testing Differ from Sending Multiple Requests?

### 2.1. Sequential Requests Do Not Trigger the Same Race

Suppose a test runs:

~~~text
GET /products/P-100   -> ETag "p-v7"
PATCH name="X", If-Match "p-v7" -> 200, ETag "p-v8"
PATCH name="Y", If-Match "p-v7" -> 412
~~~

This test usefully proves **stale ETags are rejected**, yet the second request happens **after the first completes**. It never exercises the window where **both transactions read version v7** and attempt to commit almost simultaneously.

By contrast, a concurrency test must give both requests a genuine chance to **overlap in time**:

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant API as REST API
    participant DB as Database
    Note over A,B: Both already received ETag "p-v7"
    par Client A
        A->>API: PATCH name=X, If-Match "p-v7"
    and Client B
        B->>API: PATCH name=Y, If-Match "p-v7"
    end
    API->>DB: Transaction A checks v7 and updates
    API->>DB: Transaction B checks v7 and updates
    Note over DB: Only one transaction commits the update
    DB-->>API: One update succeeds, one conflicts
    API-->>A: 200 or 412 (whichever wins)
    API-->>B: 412 or 200 (whichever wins)
    Note over A,B: Final state is X or Y; no silent lost update
~~~

**Never assume A always wins.** Thread scheduling, network jitter, and transaction execution order can vary across runs. Given the same starting ETag, the system should guarantee **exactly one update is accepted**, rather than guaranteeing a particular client finishes first.

### 2.2. Four Types of Testing to Separate

| Type | Primary Goal | Example | What It Does Not Prove Alone |
|---|---|---|---|
| **Functional/Sequential test** | Status codes and data correct for ordered requests | PATCH v7 succeeds, next PATCH v7 gets 412 | Overlapping requests cannot cause lost updates |
| **Concurrency/race test** | Invariants hold when operations interleave | Two PATCHes on same version, two bookings on same seat | System meets SLO at 10,000 RPS |
| **Load/stress test** | Throughput, latency, saturation, errors under load | 500 clients querying and updating concurrently | Every business invariant is checked if measuring RPS only |
| **Resilience/retry test** | State stays right across lost responses, retries, timeouts, crashes | POST commits, client times out and retries same key | Zero races on all transaction branches |

Production projects should combine these test types. **1,000 concurrent requests asserting only "zero 500s" can still miss overselling or data overwrites.**

## 3. Identifying Race Conditions and Business Invariants

### 3.1. Lost Update

Two clients both read **stock=10**. A computes 10−3=7, B computes 10−2=8. Both write back absolute values, leaving **7 or 8** instead of **5**, even though both requests reported success.

If the API supports two independent stock decrements, design **atomic decrements**/quantity constraints or business-level optimistic concurrency + retries per requirements. If the API represents full state replacement, **`If-Match`** rejects updates based on stale representations.

### 3.2. Check-Then-Act and Double Booking

Two requests both execute:

~~~text
SELECT seat WHERE seat_id = 'S-01' AND available = true
if available:
    INSERT booking for seat S-01
~~~

Without proper transactions or unique constraints, both requests can pass the check and insert **two bookings** for one seat.

**Invariant:** the count of confirmed bookings for the same seat in the same event **never exceeds 1**. Tests must inspect DB rows and business state afterward, not just HTTP status codes.

### 3.3. Duplicate Processing from Retries

A client sends POST to create a payment; the server commits, yet the response is lost. The client retries; the same logical operation runs twice. This can occur even when the second request **does not overlap in time** with the first. Use an **idempotency key**, uniqueness, and outcome storage per contract, never substituting a correlation ID.

### 3.4. Write Skew and Cross-Row Invariants

Two doctors are on call; policy requires **at least one doctor on call at all times**. Each transaction reads that two doctors are on call, and each cancels their own shift. If allowed to commit independently without protecting the cross-row constraint, both turn off their status and **no doctor remains on call**.

**Row-level optimistic `@Version` does not automatically prevent all write skew**, because two transactions can update **two different rows**. Protect business invariants via appropriate transaction isolation, locking, constraints, or data modeling. Concurrency tests must cover two-row/multi-resource scenarios whenever such invariants exist.

### 3.5. Invariants to Write Before Testing

| Business Case | Invariant | Post-Test Observation |
|---|---|---|
| Editing product via `If-Match` | Two updates from same old ETag: at most one update is accepted | HTTP 200/204 and 412, DB version, final value |
| Reserving last seat | Zero duplicate confirmed bookings for same seat | Booking count, unique constraint, seat status |
| Deducting inventory | Stock non-negative; total sold never exceeds supply | Stock, reservation count, stock-out events |
| Order creation with idempotency key | One key + same logical request creates at most one order | Key table, orders, stored response, outbox |
| Two separate additive commands | Each valid command takes effect exactly once | Final counter, distinct keys, audit events |
| Multi-part resource update | Either all changes commit or none do | DB rows, events/outbox, zero partial writes |

**Rule:** status codes are one piece of evidence, yet **final data invariants determine whether the test passed or failed**.

## 4. HTTP Conditional Requests Under Contention

### 4.1. Reading ETag Before Editing

The server returns a **strong ETag** for the resource representation:

~~~http
GET /products/P-100 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "p-v7"

{
  "id": "P-100",
  "name": "Bút xanh",
  "version": 7
}
~~~

Clients A and B both receive **"p-v7"**, then send PATCH:

~~~http
PATCH /products/P-100 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "p-v7"

{"name":"Bút xanh đậm"}
~~~

**`If-Match`** requires the target representation's version to still match when the server applies the update. With strong ETags and atomic check-and-write, one request can win; the other must fail once state changed.

### 4.2. Valid Outcomes from the Same Version

Suppose the API returns **200** with the new representation and ETag on success. Given **two valid, authorized PATCHes with different values** both sending `If-Match: "p-v7"`:

| Condition | Expected Outcome |
|---|---|
| Request A wins | A gets 200, B gets 412 |
| Request B wins | B gets 200, A gets 412 |
| Final state | Name equals the exact value of the winning request |
| Version | Moves from v7 to v8 exactly once per example versioning policy |
| Business events | Emits event only for the committed update (if API emits events) |
| Unacceptable | **Both A and B get 200** and the later edit silently overwrites the earlier |

If a server infrastructure error occurs during the test, a 5xx might appear; that is a **failing test requiring investigation**, never an acceptable outcome for two valid requests.

### 4.3. 412, 428, and 409 Differ

| HTTP Code | Meaning in Example API | Scenario |
|---|---|---|
| **200 OK / 204 No Content** | Update succeeded per contract | One request wins, with or without body |
| **412 Precondition Failed** | **`If-Match`** sent yet mismatched, or transaction detected version no longer matched | Two requests share v7; one fails |
| **428 Precondition Required** | Server mandates conditional request and client **omitted** required precondition | PATCH without `If-Match` |
| **409 Conflict** | Business state conflict, not an HTTP precondition evaluating false | Booking an already-held seat or invalid state transition |
| **400 Bad Request** | Header/payload syntax violates contract | Unparseable `If-Match` or broken JSON |
| **401 / 403** | Unauthenticated / unauthorized | Not permitted to mutate resource |
| **404 Not Found** | Target resource has no representation or is hidden per policy | Product nonexistent/undisclosed |
| **422 Unprocessable Content** | Payload understood yet semantically invalid | Negative price or violated value constraint |

**412 is used when the `If-Match` precondition fails.** Never auto-substitute 409 merely because both feel like "conflicts." Likewise, never use 428 for every version error: 428 is for **missing required preconditions**, whereas 412 is for **mismatched preconditions**.

### 4.4. `If-Match` Uses Strong Validator Comparison

Notes when writing tests:

- Strong ETags usually appear as double-quoted strings, e.g., **"p-v7"**.
- Weak ETag **W/"p-v7"** fails `If-Match` under strong comparison rules.
- Per HTTP, `If-Match` can hold a **list of ETags** or **\***. Avoid deploying naive single-string equality parsers if full standard syntax must be supported.
- **\*** in `If-Match` checks existence of a current representation, not "ignore concurrency."
- ETags are **opaque validators**: clients never increment version numbers by editing the string.
- Strong ETags must change accurately whenever the protected representation changes; record version alone is not always sufficient if the representation depends on joins or variants.
- Checking ETag in the controller and writing to the DB **non-atomically** still leaves a race condition.

### 4.5. `If-None-Match` and `If-Unmodified-Since`

**`If-None-Match`** is normally used on GET to revalidate cached copies, receiving **304 Not Modified** when the representation is unchanged. On state-changing methods, **`If-None-Match: *`** is also used in some contracts to demand **create only if resource does not exist**, avoiding overwriting existing resources.

**`If-Unmodified-Since`** is a time-based precondition; it inherits HTTP-date resolution/limits and is generally weaker than strong ETags when resources change rapidly. When strict lost-update prevention is needed, **`If-Match` with strong ETag** is usually preferred.

If a request carries multiple conditional headers, the server must follow **HTTP precondition evaluation precedence**. Never invent arbitrary evaluation order if standard compliance matters.

## 5. Linearization Point: From HTTP Down to the Database

### 5.1. Separate Check Then Write Is Unsafe

This logic has a race:

~~~text
entity = repository.findById(id)
if entity.version != expectedVersion:
    return 412

entity.name = requestedName
repository.save(entity)
return 200
~~~

If two transactions both read `version=7` before either commits, both pass the check. If the database writes `name` without constraining version, one edit overwrites the other.

### 5.2. Optimistic Concurrency with Version and Compare-and-Swap

SQL demonstrating an **atomic conditional update**:

~~~sql
UPDATE products
SET name = :new_name,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
~~~

If both transactions pass **`expected_version = 7`**, only the one updating first advances version to 8. The second (respecting DB locking/isolation semantics) finds `version=7` no longer true and **updates zero rows**.

The service must inspect **affected rows**:

- **1 row:** update succeeded.
- **0 rows:** version changed, resource disappeared, or permissions/context no longer valid; classify status per contract rather than defaulting every case to 412.

The version column is an **internal concurrency token**; HTTP ETags must bind to representations and be emitted/parsed per contract, never letting clients submit arbitrary raw SQL versions as trusted checks.

### 5.3. `@Version` in JPA

JPA provides optimistic locking via **`@Version`**:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
class Product {
    @Id
    private String id;

    private String name;

    @Version
    private long version;

    // Constructors, getters, and domain methods omitted.
}
~~~

Within a transaction, the ORM includes `version` during UPDATE/flush. If two transactions update from the same old version, one receives **`OptimisticLockException`** (or its Spring translation) at flush/commit. Let the exception escape the transaction and map it to **412 when it represents an `If-Match` conflict under endpoint contract**, after proper classification.

**`@Version` does not automatically ensure:**

- That the API mandates clients send `If-Match`.
- Proper authorization by tenant/resource.
- That SQL updates outside the ORM check/increment version.
- That invariants spanning **multiple rows** or **multiple services** are protected.
- That emitting events, sending emails, or charging payments outside the transaction will not duplicate.

### 5.4. Isolation Levels, Locking, and Constraints

**READ COMMITTED**, **REPEATABLE READ**, **SERIALIZABLE**, pessimistic locks, and unique constraints have engine-specific semantics. Never conclude "wrapped in `@Transactional`" means "zero races."

| Problem | Mechanism to Consider | Test Evidence |
|---|---|---|
| Edit one record by version | Optimistic lock / compare-and-swap | One wins, one gets 412 |
| Deduct remaining quantity | Atomic conditional update or suitable lock | Non-negative, accurate total reservations |
| Reserve unique seat | Unique constraint, transaction, and booking status | Cannot have two confirmed bookings for same seat |
| Multi-row invariant | Proper lock, serializable/constraint, or different data model | Contention across different rows preserves invariant |
| Transaction with events | Transactional outbox | Event count matches commit count |
| Retry of a logical operation | Idempotency key + uniqueness/transaction | Zero duplicate business records |

Merely calling **`sleep()`** in production code to "avoid collisions" is not a concurrency solution. Latencies fluctuate; you need a defined **atomic control point** at storage or an appropriately semantic coordinator.

## 6. Defining an Endpoint Contract with Clear Test Criteria

### 6.1. Product API Example Contract

Suppose the system exposes:

~~~text
GET   /products/{id}
PATCH /products/{id}   Content-Type: application/merge-patch+json
~~~

Rules:

1. GET returns **200**, current representation, and **strong ETag**.
2. PATCH allows modifying only the **name** field and requires **`If-Match`**.
3. When `name` is valid and `If-Match` matches, the update commits atomically, returning **200** with the new representation and ETag.
4. If `If-Match` is missing, return **428** per endpoint policy.
5. If `If-Match` is sent yet no longer matches, return **412**, leaving data untouched.
6. If unauthenticated/unauthorized, handle with **401/403/404 hiding** per policy; never leak unauthorized ETags/versions.
7. A successful update emits **at most one** rename event if business events exist.

Example 412 response using **Problem Details (RFC 9457)**:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store
X-Correlation-ID: 6b76dafe-a0aa-478e-88ca-0b5e90e4f82d

{
  "type": "https://api.example.test/problems/stale-resource",
  "title": "Precondition Failed",
  "status": 412,
  "detail": "The resource has changed. Please reload before updating.",
  "code": "STALE_RESOURCE",
  "correlationId": "6b76dafe-a0aa-478e-88ca-0b5e90e4f82d"
}
~~~

**Correlation ID** only aids tracing; it is neither an idempotency key nor proof of commit. Error responses must never include stack traces, SQL, secrets, or unauthorized representations.

### 6.2. Illustrative Spring MVC Controller

~~~java
@RestController
@RequestMapping("/products")
class ProductController {
    private final ProductService service;

    ProductController(ProductService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    ResponseEntity<ProductView> get(@PathVariable String id) {
        VersionedProduct current = service.getAuthorized(id);
        return ResponseEntity.ok()
            .eTag(current.strongEtag())
            .body(current.view());
    }

    @PatchMapping(
        path = "/{id}",
        consumes = "application/merge-patch+json"
    )
    ResponseEntity<ProductView> rename(
            @PathVariable String id,
            @RequestHeader(
                name = "If-Match", required = false
            ) String ifMatch,
            @RequestBody RenameProductPatch patch) {

        if (ifMatch == null || ifMatch.isBlank()) {
            throw new ResponseStatusException(
                HttpStatus.PRECONDITION_REQUIRED,
                "If-Match is required"
            );
        }

        if (patch.name() == null || patch.name().isBlank()) {
            throw new ResponseStatusException(
                HttpStatus.UNPROCESSABLE_ENTITY,
                "name must not be blank"
            );
        }

        VersionedProduct updated =
            service.renameIfMatch(id, ifMatch, patch.name());

        return ResponseEntity.ok()
            .eTag(updated.strongEtag())
            .body(updated.view());
    }
}

record RenameProductPatch(String name) {}
// ProductService, ProductView, VersionedProduct are illustrative
// application types; imports omitted.
~~~

**Limitations of this code:** it only illustrates controller structure. To support **standard Merge Patch**, the API must explicitly handle **null**, absent fields, and disallowed fields; if supporting only a name-changing subset, document that in OpenAPI and reject unknown fields rather than binding arbitrary JSON straight onto a JPA entity. Inside the service, enforce **authorization, strong ETag**, and **atomic optimistic concurrency**, not merely controller-level checks.

### 6.3. Service Transaction Must Guard Through Commit

Service pseudocode:

~~~text
@Transactional
renameIfMatch(id, ifMatch, newName):
    product = lookup resource within caller's authorized scope
    if not found/visible: return 404 or appropriate auth error

    currentEtag = createStrongEtagForSelectedRepresentation(product)
    if not strongIfMatchSatisfied(ifMatch, currentEtag):
        return 412

    validate business rules for name
    change product.name
    flush / commit using @Version or conditional UPDATE
    if optimistic conflict:
        roll back and report 412 for this conditional write

    write domain/outbox event in same transaction if required
    return committed representation with correct new strong ETag
~~~

Pseudocode is an **algorithmic contract**, not runnable Java syntax. `strongIfMatchSatisfied` must implement strong ETag matching, validator lists, and **`*`**. If flush succeeds while an event is fired via HTTP to another service **before commit**, you still risk publishing an event when the transaction later rolls back; consider transactional outbox.

### 6.4. Who Is Permitted to Call the API in Tests?

Before running concurrency tests, fixtures must clarify who is authorized. Two competing requests on **the same resource** from two authorized principals constitute a business concurrency test. An unauthorized request should test **authorization** separately, rather than expecting 412 since the system may reject it prior to version checks. In cross-tenant tests, never conclude an object is "absent from the DB" merely because the repository filtered by principal scope.

## 7. Choosing Test Levels to Catch Real Races

### 7.1. Test Layers to Include

| Test Layer | Catches Well | Limitations to Remember |
|---|---|---|
| **Unit tests** | Strong ETag creation/comparison, request validation, error mapping, invariant math | Mock repositories cannot simulate DB locks or commit races |
| **Service/repository integration** | Transactions, `@Version`, compare-and-swap, unique constraints | Does not verify HTTP statuses, headers, gateways, or serialization |
| **HTTP integration (live server)** | Concurrency through endpoints, real transactions, 200/412/428, permissions | Simultaneous client launches do not guarantee simultaneous DB reads |
| **End-to-end multi-instance** | Multiple API instances sharing DB/queue, caches, proxies, network | Slower, harder to trigger exact races without hooks |
| **Load/stress + invariant checks** | System behavior under heavy traffic and typical contention | High RPS does not prove the target race window was exercised |

Use a **database engine and isolation/configuration close to production** to verify concurrency: an in-memory DB may implement locking or transactions differently from PostgreSQL/MySQL. Use dedicated test environments or container databases in CI where supported.

### 7.2. Fixture Preparation

A solid test needs:

- **Dedicated test resources per run** so other tests or workers do not interfere.
- Initial state **committed** before parallel HTTP requests begin.
- Both requests using **the same initial ETag**, never re-fetching ETags between competing calls.
- Users/tenants/test tokens with **explicit permissions**, not unconfigured dummy tokens.
- Never put **`@Transactional` rollback on the test method thread** expecting HTTP server threads to see uncommitted data: the test thread's transaction **does not propagate** over HTTP.
- Cleanup scoped to the test resource/tenant afterward; never wipe other tests' data or depend on test ordering.

Testing over HTTP on **`RANDOM_PORT`** with a real multi-threaded server and real database connections is far more trustworthy than sequential controller invocations.

### 7.3. Synchronizing Start Does Not Guarantee Synchronizing DB Reads

Using a client barrier to **fire two requests close together** is useful, yet does not guarantee both reach the DB `SELECT` at the exact same instant. One thread can finish and commit before the other even clears authentication.

To test the race window **deterministically**, you can add a **test-only synchronization hook** right after each transaction reads the same version and right before it writes, then release both. Conditions:

1. Enable the hook only in **an isolated test environment**, never intercepting production traffic.
2. Include timeouts to avoid deadlocks if one transaction fails to reach the barrier.
3. Do not hold transactions open excessively; watch whether locks/isolation block the second side before the barrier.
4. Claim "exercised the race window" only with evidence from the hook or logs, not merely thread count.

Both approaches complement each other: **real HTTP + entry barrier** proves the end-to-end contract, while **post-read coordination** forces rare DB interleavings deterministically.

## 8. JUnit 5: Sending Two Concurrent PATCHes Over HTTP

The example below illustrates a **Spring Boot 3 + JUnit 5 + Java HttpClient** integration test. It assumes the endpoint from Section 6, product data created by a test fixture, 200 responses returning JSON with a **name** field, and test-environment client permissions.

### 8.1. Creating Two Tasks with the Same ETag and Releasing Barrier Together

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ProductConcurrentPatchIT {

    @LocalServerPort
    int port;

    @Autowired ProductTestFixture fixture;
    @Autowired ObjectMapper objectMapper;

    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .build();

    @Test
    void onlyOnePatchWithSameEtagCanWin() throws Exception {
        // This fixture must create and COMMIT the resource before HTTP requests fire.
        String id = fixture.createCommittedProduct("Tên ban đầu");
        HttpResponse<String> firstGet = getProduct(id);
        assertEquals(200, firstGet.statusCode());

        String etag = firstGet.headers()
            .firstValue("ETag").orElseThrow();

        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);

        Callable<HttpResponse<String>> requestA = () -> {
            ready.countDown();
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Barrier timeout A");
            }
            return patchName(id, etag, "Tên A");
        };

        Callable<HttpResponse<String>> requestB = () -> {
            ready.countDown();
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Barrier timeout B");
            }
            return patchName(id, etag, "Tên B");
        };

        try {
            Future<HttpResponse<String>> futureA =
                pool.submit(requestA);
            Future<HttpResponse<String>> futureB =
                pool.submit(requestB);

            assertTrue(ready.await(5, TimeUnit.SECONDS));
            start.countDown();

            HttpResponse<String> a =
                futureA.get(10, TimeUnit.SECONDS);
            HttpResponse<String> b =
                futureB.get(10, TimeUnit.SECONDS);

            // Do not hardcode whether A wins or B wins.
            List<Integer> statuses = new ArrayList<>(
                List.of(a.statusCode(), b.statusCode())
            );
            statuses.sort(Integer::compareTo);
            assertEquals(List.of(200, 412), statuses);

            String winningName =
                a.statusCode() == 200 ? "Tên A" : "Tên B";

            HttpResponse<String> finalGet = getProduct(id);
            assertEquals(200, finalGet.statusCode());
            assertEquals(
                winningName,
                objectMapper.readTree(finalGet.body())
                    .path("name").asText()
            );

            String finalEtag = finalGet.headers()
                .firstValue("ETag").orElseThrow();
            assertNotEquals(etag, finalEtag);

            // If supported by fixture, assert version + 1 and
            // exactly one domain/outbox event record.
            fixture.assertExactlyOneCommittedRename(id);
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }

    private HttpResponse<String> getProduct(String id)
            throws Exception {
        HttpRequest req = HttpRequest.newBuilder()
            .uri(URI.create(
                "http://localhost:" + port + "/products/" + id))
            .GET()
            .timeout(Duration.ofSeconds(5))
            .build();
        return client.send(req,
            HttpResponse.BodyHandlers.ofString());
    }

    private HttpResponse<String> patchName(
            String id, String etag, String newName)
            throws Exception {
        String json = objectMapper.writeValueAsString(
            java.util.Map.of("name", newName));

        HttpRequest req = HttpRequest.newBuilder()
            .uri(URI.create(
                "http://localhost:" + port + "/products/" + id))
            .header("Content-Type", "application/merge-patch+json")
            .header("If-Match", etag)
            .timeout(Duration.ofSeconds(5))
            .method("PATCH",
                HttpRequest.BodyPublishers.ofString(
                    json, StandardCharsets.UTF_8))
            .build();
        return client.send(req,
            HttpResponse.BodyHandlers.ofString());
    }
}

// ProductTestFixture is a TEST-ONLY component.
// It must create committed data, inspect state, and clean up
// safely per test. Test authentication is omitted.
~~~

**Key points in the code:**

- **`ready`** ensures both tasks reached the waiting gate; **`start`** releases them nearly simultaneously.
- Each HTTP call runs on its own thread. The server uses separate worker threads, connections, and DB transactions.
- Both requests use the **ETag from the same GET**. If each task re-GETs right before PATCH, one task could grab v8 and both succeed **validly**, failing to test stale v7.
- The test **has no `@Transactional` on the test method**, preventing the fixture from remaining uncommitted on the test thread.
- The HTTP client sets timeouts; **`Future.get`** also has a timeout so CI does not hang on deadlocks.
- **`200/412`** follows the example contract. If an endpoint returns **`204`** on success, adjust the assertion accordingly without changing the invariant **only one update commits**.
- Never check statuses alone: re-read the resource, ETag, and domain/outbox event count.

### 8.2. Why Not Use Sleep to Create Contention?

Code like:

~~~java
// Flaky approach, does not guarantee a race:
executor.submit(() -> patchName(id, etag, "Tên A"));
Thread.sleep(10);
executor.submit(() -> patchName(id, etag, "Tên B"));
~~~

may let A finish before B on one machine while B runs ahead of A on another. **`CountDownLatch/Phaser/CyclicBarrier`** synchronize far better. Still, as noted, **a client barrier does not guarantee both transactions read v7**; deeper verification requires controlling the backend race window.

### 8.3. Extensions for Real Production Tests

In production projects, add:

- Mocked auth or test bearer tokens authorized for the resource, never real production tokens.
- Asserting 412 returns **Problem Details** with a stable code and zero leaked exceptions.
- Asserting the winning response body matches the new ETag/version.
- Verifying **affected row count**, transaction commit, audit, and outbox events post-test.
- Repeating across multiple independent resources with clear seeds/logs; never let multiple tests mutate one shared fixture.
- Testing client timeout **after server commit** to verify recovery.

If using **`MockMvc`**, you can run parallel tasks invoking MockMvc, yet it **does not simulate real networking, proxies, gateways, or isolated HTTP server connections**. MockMvc suits controller behavior; complement it with live HTTP port tests to prove the end-to-end contract.

## 9. Deterministic Race Testing at Repository/Service Layer

### 9.1. Goal: Hold Two Transactions Right After Reading v7

Suppose a bug occurs only when two transactions both read the record before either writes. An HTTP-entry test might miss it if request B arrives after A committed. A **test-only hook** clarifies the interleaving:

~~~mermaid
sequenceDiagram
    participant T1 as Transaction 1
    participant T2 as Transaction 2
    participant H as Test Barrier
    participant DB as Database
    T1->>DB: READ product v7
    T1->>H: afterRead(v7), wait
    T2->>DB: READ product v7
    T2->>H: afterRead(v7), wait
    Note over H: Confirm both read the same version
    H-->>T1: Release
    H-->>T2: Release
    T1->>DB: UPDATE ... WHERE version=7
    T2->>DB: UPDATE ... WHERE version=7
    Note over DB: Only one update is accepted
~~~

You can use **`CyclicBarrier(2)`** or **`Phaser`** across the two transactions, with timeouts and cleanup. Place the hook **after reading version and before updating**, active only in a controlled test environment.

Fixture pseudocode example:

~~~text
TestOnlyAfterReadHook.afterRead(productVersion):
    assert productVersion == 7
    barrier.await(timeout = 3 seconds)

Transaction A: read v7 -> barrier -> attempt update version=7
Transaction B: read v7 -> barrier -> attempt update version=7

assert:
    exactly one transaction commits the name change
    one transaction fails the stale-version condition
    committed product version == 8
    no duplicate outbox event
~~~

**Never embed `Thread.sleep()` or barriers directly into production code** as a "concurrency solution." Use hooks/interfaces in test configuration, stubbed repositories in unit tests, or fault-injection mechanisms in test environments; guarantee zero impact on non-test traffic.

### 9.2. Limitations of Post-Read Barriers

- **Pessimistic locking** can block the second transaction from reading the row until the first exits, causing a post-read barrier to deadlock.
- Under certain **isolation levels**, each transaction sees a different snapshot; read/write schedules and error types differ.
- Placing a barrier **after acquiring an exclusive lock** means the second side may never reach the barrier.
- Connection pools must have at least two connections available for the two test transactions, or false timeouts occur.
- Transaction timeouts must exceed the test wait time without hanging CI; set explicit bounds.

Not every design requires two transactions reading concurrently: **atomic SQL updates** can be verified by two contending statements without synchronizing reads. The test goal is proving **violations cannot happen**, rather than forcing a single schedule when concurrency works differently.

## 10. Verifying Final State Instead of Counting HTTP Statuses

### 10.1. Data State After a Race

For two PATCHes using ETag v7, verify:

1. **HTTP:** exactly one 200/204 and one 412 per contract.
2. **DB:** only one final value, never overwritten afterward.
3. **Version:** incremented once in this test case.
4. **Audit/outbox:** exactly one successful update event, zero events for the 412 request.
5. **Winner response:** body and ETag reflect the committed value.
6. **Loser response:** clear error status containing no unauthorized representation or stack trace.
7. **No silent late updates:** after a suitable wait and worker completion, state remains accurate.

**Do not treat "version increments by exactly one" as a universal rule**: systems with triggers, timestamps, or custom versioning may have different semantics. Here it is an invariant **specified for the tested endpoint**, grounded in its contract.

### 10.2. Never Use "HTTP 2xx Success" as Sole Proof

For example, if two POST requests booking one seat both return **201 Created** and the DB holds **two bookings**: the test must fail. Another case: a request returns **500** after committing and emitting an event, the client retries to get 201 and creates a second booking: tests must catch the **duplicate side effect**, never treating the initial 500 as proof nothing changed.

Cross-check results across relevant sources:

| Source | Evidence |
|---|---|
| HTTP status/body/headers | Contract 200/201/204/409/412/428, ETag, Location, Problem Details |
| Database | Row count, version, uniqueness, constraints, committed state |
| Outbox / message broker | Valid event count, event ID, duplicate delivery and consumer handling |
| External side effects | Payment capture, email, SMS, partner booking, if part of flow |
| Traces/logs | Two distinct requests, correlation IDs, transaction outcomes, timeouts/deadlocks |

Tests proving **no duplicate processing** must inspect final effects, not merely verify the idempotency-keys table has one row.

## 11. Concurrency Testing with Idempotency-Key

### 11.1. Why Doesn't `If-Match` Replace Idempotency?

**`If-Match`** controls update conditions on resource versions. **`Idempotency-Key`** (when supported by the API) identifies **one logical business operation** when clients retry due to timeouts, disconnects, or accidental double submits.

Example:

~~~http
POST /orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: 5dff9151-cb9c-4e4c-9215-43b4d6dbb498

{"cartId":"C-100","shippingMethod":"standard"}
~~~

If a client sends this request twice **nearly simultaneously**, the contract may require **only one order** to be created. Never rely on an in-memory queue or RAM variable in one instance to claim deduplication: multiple API instances can receive two requests sharing the key.

### 11.2. Four Crucial Key Scenarios

| Scenario | Test Purpose | Invariant |
|---|---|---|
| **Two concurrent requests, same key and payload** | Catch check-then-insert races | Only one business operation commits |
| **Retry after first request completed** | Return consistent outcome after lost response | No extra order/event/charge; replays or lets client query per contract |
| **Same key, different payload** | Prevent key misuse | Must not execute a different operation under old key |
| **Two different keys, possibly identical payloads** | Distinguish two independent operations | Processed as two separate commands if allowed; other constraints still apply |

While a request with the same key is in flight, the API may:

- Wait for the in-progress request and return **the stored response**.
- Return **409 Conflict** or a contract-specific status telling the client to wait and retry safely.
- Return **202 Accepted** with a resource/status URL when processing asynchronously.

**No single status code is mandated across all `Idempotency-Key` implementations.** Document and test **in-progress, completed, conflicting fingerprint, and expired key** states consistently.

### 11.3. Designing Deduplication Where Atomicity Lives

Illustrative table:

~~~sql
CREATE TABLE idempotency_requests (
    tenant_id        VARCHAR(80) NOT NULL,
    operation        VARCHAR(80) NOT NULL,
    idempotency_key  VARCHAR(120) NOT NULL,
    request_hash     VARCHAR(128) NOT NULL,
    state            VARCHAR(30) NOT NULL,
    resource_id      VARCHAR(80),
    response_body    TEXT,
    created_at       TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, operation, idempotency_key)
);
~~~

This is an **illustrative schema**; data types, timezones, TTL, error handling, and data protection depend on the real platform. Placing a **UNIQUE/PRIMARY KEY** on the key scope lets the DB arbitrate competing requests, instead of:

~~~text
if key does not exist:
    insert key
    create order
~~~

which races when two requests both see "key absent" before inserting.

Designs should keep **key recording and business action atomic** in one transaction where possible. For external side effects (payments, emails), downstream idempotency, transactional outbox, and reconciliation are needed; a local transaction cannot single-handedly guarantee **end-to-end exactly-once** across the whole system.

### 11.4. The 50-Request Same-Key Test

Fire N=50 requests with identical key and payload, synchronized by a client barrier:

~~~text
Arrange:
    create valid test cart
    generate unused key "create-order-test-abc"
    prepare 50 clients/tasks with identical key + request body

Act:
    release barrier to send concurrently
    collect all HTTP results or timeouts
    wait for all transactions/jobs to settle within test timeout

Assert:
    exactly one order created for the key in scope
    no two payment captures for the same logical operation
    events/outbox emit no duplicate business effects
    duplicate request responses obey contract
    same key + different body is rejected
    new key is treated as a separate operation when allowed
~~~

Do not count only **201**: the other 49 requests may receive replayed **201**, **200**, **202**, or **409** depending on contract. **Final data and side effects** prove duplicate processing was stopped.

### 11.5. Key Scoping and Security

Never store/look up keys solely by the client-supplied string in multi-tenant systems. Scope them by **verified principal/tenant, operation/endpoint**, and fingerprints of key parameters.

For identical keys submitted by different tenants, behavior must remain **isolated**; never let tenant A block or read tenant B's response. Keys are not credentials; knowing a key never grants access to the order.

## 12. Reservations, Inventory Deductions, and Multi-Request Constraints

### 12.1. One Unit of Inventory Left

Suppose **available=1** remains and two customers both order **1**:

~~~sql
UPDATE inventory
SET available = available - 1
WHERE sku = :sku
  AND available >= 1;
~~~

With an atomic statement and proper transaction/DB guarantees, **at most one UPDATE** decrements from 1 to 0; the other updates 0 rows once the condition fails.

**Results to verify:**

- **final available = 0**, never -1.
- Only **one reservation succeeds**.
- Failed request maps to **409** or an appropriate domain error without creating extra reservations/events/charges.
- If the request succeeded yet its response was lost, retrying must **not decrement stock a second time** for the same logical operation (separate idempotency).

`available >= 1` protects remaining stock, yet does not guard against **duplicate requests from one customer**. These are two separate invariants.

### 12.2. Unique Constraints Against Double Booking

A bookings table may need a uniqueness constraint on **(event_id, seat_id)** for confirmed bookings; exact representation depends on lifecycle (`hold`, `confirmed`, `cancelled`, `expired`). For databases supporting partial unique indexes:

~~~sql
-- PostgreSQL syntax example, not portable verbatim across all DBs.
CREATE UNIQUE INDEX uq_confirmed_seat
ON bookings (event_id, seat_id)
WHERE status = 'CONFIRMED';
~~~

Do not index only `(seat_id)` if seat **S-01** exists across multiple events. Do not let cancelled bookings block seats forever if the lifecycle releases seats.

Tests should drive two parallel transactions into the **check available → confirm** window. The database constraint acts as the last line of defense; the service must translate **unique violations** into business conflicts, roll back, and ensure neither customer is double-charged.

### 12.3. Contention Across Multiple Records

In a funds-transfer system, correctness may require:

\[
\text{Total Balance Before} = \text{Total Balance After}
\]

excluding transparently accounted fees/adjustments. A transaction updating one account before another transaction reads can break the invariant if transfers are not executed atomically.

Do not test only two PATCHes on **one** resource; test opposing transfers, concurrent transfers from the same account, or operations sharing a credit limit. **Single-entity `@Version`** is not the answer for every cross-row invariant.

### 12.4. When Caches or Search Indices Exist

A DB commit succeeds while a **stale cache** causes a second request to read an old version. If the API uses a stale cached ETag without checking atomically at the write store, lost updates or inconsistent 412/200 responses still occur.

Tests should distinguish:

1. GET fetching representation/ETag from CDN or app cache.
2. PATCH reaching origin and checking version **at the DB/source of truth**.
3. Re-GETting before/after invalidation and conditional GET to confirm staleness stays within SLO.

Reads do not always need immediate post-commit visibility if the contract permits eventual consistency; however, **conditional writes must check versions at the authoritative source**, never relying on stale caches as sole arbiter.

## 13. Lost Responses, Retries, and Post-Commit Uncertainty

### 13.1. When a Timeout Does Not Mean Failure

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as REST API
    participant DB as Database
    C->>API: PATCH /products/P-100 If-Match "p-v7"
    API->>DB: UPDATE WHERE version=7
    DB-->>API: Commit succeeded, version=8
    Note over API,C: Response lost on network
    C->>API: Retry PATCH same If-Match "p-v7"
    API-->>C: 412 Precondition Failed
~~~

A client receiving 412 on retry **cannot conclude**:

- "My first request definitely succeeded" — because **someone else** may have edited the resource.
- "My first request definitely never ran" — because the first attempt may have committed.

Clients must **re-GET the resource**, verify desired outcome, and consider mechanisms confirming whether the original request ran, especially when PATCH carries external side effects. For non-idempotent operations, the API may need **`Idempotency-Key`** to retrieve logical results.

### 13.2. When Are Retries Safe?

| Request Type | Retry After Network Timeout | Notes |
|---|---|---|
| GET (safe) | Usually safe with bounds | Still need timeouts/backoff to avoid overload |
| Conditional representation-replacing PUT | Retryable **per contract**, must handle 412 and reconcile state | Semantic PUT idempotency does not require identical retry statuses |
| PATCH setting absolute field values | May be state-idempotent, watch `If-Match` and side effects | Never assume every PATCH is safe |
| Increment/append PATCH | **Never auto-retry** without deduplication | Each application can accumulate |
| POST creating order/charge | Needs idempotency contract for safe retries | Never use correlation ID as idempotency key |
| Retry after 409/412 | Resolve state/conflict first | Never loop infinitely with same precondition |
| Retry after 429/503 | Backoff/`Retry-After` when provided and **semantically safe** | Backoff does not prevent double charges |

### 13.3. Testing Commit Followed by Lost Response

In a dedicated test, use **controlled fault injection** after DB commit and before sending the HTTP response, or a test proxy dropping the connection at that point. Never throw an exception inside the transaction **before commit** and pretend it models "response lost after commit."

Scenario:

1. Client sends request with contracted key/precondition.
2. Server commits business state, yet client observes connection reset or timeout.
3. Client resends identical operation and key/precondition.
4. Verify status/response per contract, DB, and all side effects.

The aim is verifying **lost responses do not corrupt correctness**, not merely checking one status code.

### 13.4. Deadlocks and Database-Layer Retries

Under heavy contention, databases can raise **deadlocks**, **serialization failures**, or lock timeouts. If a service retries an entire transaction, it must:

- Retry at a controlled **transaction boundary**, never retrying code that already fired external side effects.
- Start a fresh transaction when needed, re-read fresh state, and re-evaluate invariants/preconditions.
- Bound retry counts, backoff, and deadlines; never silently turn every conflict into 200.
- Verify events/outbox and idempotency so side effects never duplicate.

**Not every optimistic lock exception should be retried automatically.** When the client sent `If-Match`, a version change normally must return **412** so the client decides based on the new representation. Silently updating against the new version can violate the client's intent.

## 14. Conditional GET Racing with PATCH and Observability

Contention is not just between two writers. Readers may validate caches while writers update.

### 14.1. Conditional GET While Data Changes

Suppose a client holds ETag **"p-v7"** and sends:

~~~http
GET /products/P-100 HTTP/1.1
If-None-Match: "p-v7"
~~~

If the selected representation is unchanged per GET conditions, the server can return **304 Not Modified**. Once a writer commits version v8 and the ETag reflects the change, the server should return **200** with the new representation.

**Testing:** run conditional GET concurrently with PATCH, noting when the server determines the representation. The outcome can validly be **304** if evaluated pre-commit or **200** if post-commit, depending on ordering. Do not assert "GET must always see v8" unless strong read consistency at an explicit point is guaranteed.

However, the server must never return **304 with ETag v7** once it has selected/evaluated a v8 representation per contract; ETag, body, and validator must stay consistent at the decision point.

### 14.2. GET Must Never Observe Half-Updated State

When PATCH updates multiple fields or spans multiple tables, tests can run continuous readers during writes. If the contract promises atomicity, no reader may ever see a torn mix of **new and old fields** from a partial commit.

Example:

~~~text
Before:  price=100, discount=10, total=90
After:   price=120, discount=20, total=100

Invalid state in test:
         price=120, discount=10, total=90
~~~

Outcomes depend on transaction isolation and multi-store reads (DB, cache, search). Define the representation invariant the API guarantees; never test for strict strong consistency if the architecture advertises eventual consistency without accounting for its delay/scope.

### 14.3. 304 Is Not a Substitute for 412

- **`If-None-Match`** on GET can yield **304** when the representation is unchanged.
- **`If-Match`** on PATCH/PUT can yield **412** when the precondition fails.
- **304** does not mean "the record was updated by an earlier client."
- **412** does not mean "no updated content available."

Testing both preconditions prevents sharing a single buggy handler that emits semantically wrong status codes.

## 15. OpenAPI Contract for Conditional Updates

OpenAPI should clearly specify **`If-Match`, patch media type, schemas, error codes, and retry semantics**. Abbreviated OpenAPI 3.0.3 example:

~~~yaml
openapi: 3.0.3
info:
  title: Concurrent Products API
  version: 1.0.0
paths:
  /products/{id}:
    get:
      summary: Read product and current version
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: string}
      responses:
        "200":
          description: Current representation
          headers:
            ETag:
              description: Strong ETag for use with If-Match
              schema: {type: string}
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Product"
        "404":
          description: Product not found
    patch:
      summary: Conditionally rename to prevent lost updates
      description: >
        Requires If-Match. If precondition no longer holds,
        do not write data; return 412.
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: string}
        - name: If-Match
          in: header
          required: true
          description: Strong ETag of the read representation
          schema: {type: string}
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              properties:
                name:
                  type: string
                  minLength: 1
              required: [name]
              additionalProperties: false
            example:
              name: Bút xanh đậm
      responses:
        "200":
          description: Update succeeded
          headers:
            ETag:
              schema: {type: string}
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Product"
        "400":
          description: Invalid request or header
        "401":
          description: Missing or invalid authentication
        "403":
          description: Not authorized to update
        "404":
          description: No visible resource
        "412":
          description: If-Match mismatched or stale
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "422":
          description: Name value violates rules
        "428":
          description: Missing mandatory precondition
components:
  schemas:
    Product:
      type: object
      properties:
        id: {type: string}
        name: {type: string}
        version: {type: integer, format: int64}
      required: [id, name, version]
    ApiProblem:
      type: object
      properties:
        type: {type: string}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        code: {type: string}
      required: [type, title, status, code]
~~~

This example supports only a **name-changing subset** of Merge Patch and must be validated/enforced consistently. For POST order-creation endpoints using `Idempotency-Key`, document the header, key scope, TTL, in-progress/completed states, mismatched-payload key reuse, and specific statuses separately rather than conflating them with `If-Match`.

**OpenAPI describes the contract; it does not implement transactions, optimistic locking, or race tests.** Code, database, and downstream services must all be verified.

## 16. Prioritized Concurrency Test Matrix

A thorough suite covers **happy paths**, **intentional rejections**, **network failures**, and **transaction behaviors**. Starter matrix:

| ID | Condition / Concurrent Operation | Expected HTTP Outcome | Invariant to Verify |
|---|---|---|---|
| C01 | Single GET fetching strong ETag | 200 with ETag | ETag reflects current representation |
| C02 | Single valid PATCH, matching `If-Match` | 200/204 per contract | Update commits, new version |
| C03 | Single PATCH missing `If-Match` | **428** | Resource untouched |
| C04 | Single PATCH with stale ETag | **412** | Newer value not overwritten |
| C05 | Two concurrent PATCHes with different names, same ETag | **One 200, one 412** per example | Exactly one edit and one version increment |
| C06 | N requests sharing initial ETag | One wins, rest 412 per contract (barring secondary errors) | Zero lost updates, at most one commit |
| C07 | Two requests using **weak ETag** with `If-Match` | Fails strong comparison | No improper resource write |
| C08 | `If-Match` with valid validator list | Per strong match and current state | No broken header/condition parsing |
| C09 | `If-Match: *` on existing and absent resource | Per current-representation existence semantics | Never treats `*` as an unrestricted version bypass |
| C10 | Two authorized principals editing same resource | One updates per concurrency contract | Independent of thread order |
| C11 | Unauthorized principal PATCHing with known ETag | 401/403/404 per policy | Zero data leakage or unauthorized writes |
| C12 | Two POSTs sharing key/payload | In-progress/replay status per contract | One logical order, zero duplicate side effects |
| C13 | Same key, different payload | Key reuse error per contract | No new operation created |
| C14 | Two valid operations with distinct keys | Both can succeed if business permits | Each applied exactly once |
| C15 | Two customers buying last seat | One succeeds, one conflicts | Zero double bookings |
| C16 | Two inventory decrements exceeding available stock | Success/conflict per contract | Non-negative stock, accurate reservations |
| C17 | Two transactions updating **two rows** with shared invariant | Per semantics | Cross-row invariant still holds |
| C18 | Multi-step PATCH, later step fails | Status per contract | Zero partial commits |
| C19 | Commit succeeds yet response lost | Timeout then retry result per contract | No repeated business effect |
| C20 | GET `If-None-Match` racing with PATCH | 304 or 200 depending on evaluation timing | Consistent ETag/body |
| C21 | Stale cache read after PATCH | GET status per cache contract | Respects staleness budget/permissions |
| C22 | Two API instances handling same key or ETag | Contracted responses | DB uniqueness/version works across instances |
| C23 | Lock timeout, deadlock, or serialization failure | Documented status and retry policy | Zero partial commits or duplicate side effects |
| C24 | Worker receives duplicate event after transaction | HTTP may already have finished | Consumer creates zero duplicate effects |

### 16.1. Priority Tiers

For **PATCH endpoints requiring `If-Match`**, cover at least **C01–C05**, malformed/weak ETag tests, missing auth, and post-race DB verification. For **POST order-creation endpoints with `Idempotency-Key`**, prioritize **C12–C14, C19, C22, C24**. For ticketing/inventory systems, add **C15–C17** with database constraints.

Do not run a huge test list merely for "test count" without verifying invariants. Every test should state **its concurrency point, initial state, permitted outcomes, and forbidden states**.

### 16.2. Parameterization and Randomization

You can run:

- 2 requests contending directly on the same ETag.
- 10–100 requests targeting the same resource and precondition.
- Multiple independent resources to contrast against single-resource hotspots.
- Small delays **randomized with a recorded seed** to explore varied interleavings.
- One or multiple API instances sharing the database and broker.

**Randomization supplements**, never replaces, deterministic tests at critical race windows. When a test fails, log seed, request ID, resource ID, version, environment, and trace for reproduction.

## 17. Observing Failed Tests and Preventing Flakiness

### 17.1. What Should Logs and Traces Show?

Concurrency bugs are hard to diagnose from HTTP responses alone. Use **structured logs** and per-request tracing:

~~~json
{
  "event": "product.rename.conflict",
  "correlationId": "ceacf6b3-710e-4c98-97f8-c10ab13baf56",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "http.method": "PATCH",
  "http.route": "/products/{id}",
  "http.status_code": 412,
  "resource.type": "product",
  "expected.version": 7,
  "actual.version": 8,
  "transaction.outcome": "rolled_back",
  "duration_ms": 34
}
~~~

Fields are illustrative. Production logs must **mask or restrict resource/user/tenant IDs**, never logging Authorization headers, sensitive values, or raw SQL containing user data. **Correlation ID** aids investigation; never use it as a label on time-series metrics due to unbounded cardinality.

### 17.2. Metrics Worth Tracking

| Metric | Purpose |
|---|---|
| **`412` rate** by route | Shows whether multiple clients frequently edit the same version |
| **`428` rate** | Clients not yet following `If-Match` contract |
| Optimistic-lock conflict count | Contention pressure at DB layer |
| Deadlock/serialization failures | Transaction and locking risk |
| Retries per operation | Detect retry storms and load amplification |
| Duplicate key/replay counts | Idempotency mechanism load and effectiveness |
| Write p95/p99 latency | Impact of locks and contention on SLOs |
| Outbox backlog / consumer duplicate rate | Event consistency and processing speed |
| Invariant violation count | Must remain strictly 0 for critical business invariants |

**Not every 412 is an incident.** Under optimistic concurrency, conflicts are **expected** protective behavior. An excessively high 412 rate degrades UX, signaling a need to revisit resource granularity, workflows, or merge handling.

### 17.3. Common Causes of Flaky Tests

| Symptom | Likely Cause | Adjustment |
|---|---|---|
| Race occurs sometimes, not always | Requests hit DB sequentially in varying order | Client barrier + test-only post-read hook when needed |
| Passes locally, fails in CI | Different CPU, pool size, scheduler, DB | Sensible timeouts; matching DB; log schedules |
| One request unexpectedly gets 404 | Fixture uncommitted or deleted by another test | Unique data, commit before start, isolated cleanup |
| One request hangs until timeout | Deadlock at barrier/connection pool | Set timeouts, provision enough connections, avoid barriers under wrong locks |
| Status 200/412 passes yet DB is wrong | Handler responded before commit or transaction logic is broken | Inspect DB state post-commit, outbox, and winner |
| Event assertions see 0 or 2 | Slow async processing, duplicate delivery | Await final state with deadline, assert business outcome & idempotency |
| MockMvc passes yet production breaks | Mock skips gateways and real DB locks | Real HTTP integration + multi-instance tests |
| Multiple threads share one `EntityManager` | JPA context is not thread-safe | Each request/transaction uses its own framework-managed context |
| Asserting "A always wins" | Non-deterministic thread scheduler | Assert outcome set and invariants, not thread order |
| Fixed `sleep` to "wait for consumer" | Async tasks vary in duration | Poll state until condition with timeout instead of sleeping |

### 17.4. Tests Must Not Accidentally Corrupt Production Conditions

When testing concurrency:

- Never use real payment data, production tokens, or real customer accounts.
- Never intentionally trigger races in production outside approved isolated scenarios.
- Never turn on debug logging of sensitive bodies in shared environments just to debug test failures.
- When injecting network/DB faults, enforce strict scope bounds, rollback/cleanup, and clear ownership.

An **invariant test run repeatedly against synthetic resources** is far safer than an uncontrolled load test with side effects.

## 18. Case Study: Two Customers Buying the Last Seat

### 18.1. Business Model

A ticketing platform **TicketFlow** has one remaining seat **S-01** for event **E-2026**. Two customers A and B click Buy almost simultaneously.

Illustrative REST API:

~~~text
GET  /events/E-2026/seats/S-01
POST /reservations
GET  /reservations/{reservationId}
~~~

GET seat returns advisory availability. POST reservation must control inventory inside a transaction rather than trusting cached GET data. Each logical reservation carries an `Idempotency-Key` if supported by the API.

### 18.2. An Error-Prone Design

~~~text
POST /reservations:
    seat = repository.findById(S-01)
    if seat.available:
        paymentService.chargeCard(...)
        bookingRepository.save(confirmedBooking)
        seat.available = false
        return 201
    else:
        return 409
~~~

Both threads see **`seat.available = true`**; both can charge the card before either commits a booking. A later transaction rollback **does not automatically reverse** a payment capture already executed in an external system.

### 18.3. Safer Candidate Design

1. Create a **logical reservation** with an idempotency key, deduplicating in transactional storage.
2. Within the transaction, atomically check and hold the seat via conditional update, unique constraint, or appropriate locking.
3. Only one reservation is confirmed; the other returns **409** with code **`SEAT_NOT_AVAILABLE`** per contract.
4. Write an outbox event or pending-payment state inside the same transaction, avoiding uncontrolled pre-commit payment calls.
5. Payment workers enforce downstream idempotency alongside reconciliation/compensation on failure.
6. Return **201 Created** with `Location` when the reservation resource is created per contract; if confirmed asynchronously, use **202 Accepted** and a status endpoint.

**No single architecture fits every ticketing system.** Some hold seats with a TTL before charging; others authorize payment first and refund if seat allocation fails. Whichever you choose, invariants and failure paths must be explicit.

### 18.4. Concurrency Test Suite for TicketFlow

| Test | Action | Mandatory Condition |
|---|---|---|
| Two users, two keys, same last seat | Send 2 concurrent POSTs | At most 1 confirmed reservation |
| One user, one key, 20 retries | Send 20 concurrent POSTs | At most 1 logical reservation and 1 payment operation |
| Two users accidentally collide on key string | Send from different principals/tenants | Idempotency scope neither blocks nor leaks cross-tenant |
| Response lost after holding seat | Drop connection, retry same key | Never reserves/charges twice; retrieves original result |
| Payment worker replays event | Duplicate delivery | Zero double captures |
| Unauthorized request | Caller lacks access to event | Appropriate 401/403/404, zero reservations |
| 100 buyers race for last seat | 100-request barrier | Zero overselling, system does not hang indefinitely |

### 18.5. Conclusions from Testing

If 100 users race for one seat and **99 requests return 409**, that can be the **correct** outcome: only one buyer gets the seat. If only one 201 returns yet **two payment captures** happen, the test still **catastrophically fails**. If every request returns 500 under contention, the database may have protected data, yet the API failed to translate conflicts into a client-actionable contract.

## 19. Practice Exercises: Designing and Interpreting Concurrency Tests

### Exercise 1: Shared ETag Across Two PATCHes

**Context:** `GET /documents/D-100` returns:

~~~http
HTTP/1.1 200 OK
ETag: "doc-v12"
Content-Type: application/json

{"id":"D-100","title":"Hướng dẫn","version":12}
~~~

Clients A and B both PATCH **title** with **`If-Match: "doc-v12"`** and differing values. The API returns 200 on commit, 412 when preconditions fail, and increments version by 1 per real update.

**Tasks:**

1. List all valid HTTP status pairs for two normally executed competing requests.
2. State permitted final states and forbidden states.
3. Design a client `CountDownLatch` to launch both requests close together.
4. Explain why checking `If-Match` in the controller before UPDATE **is insufficient**.
5. List evidence to gather from the DB and event log to draw conclusions.

**Suggested answer:** Status pairs are **(200,412)** or **(412,200)**; final state must be title A or title B matching the winning request, version=13, with no two success events. Require **`@Version`/atomic conditional update** or equivalent DB mechanism. A client barrier increases race odds; a post-read hook forces exact interleaving when needed.

### Exercise 2: Clicking "Increment Stock" Twice

**Context:** `PATCH /products/P-100/stock` with JSON:

~~~json
{"operation":"increment","amount":3}
~~~

The client loses network after the first request, unsure if the server committed. The system plans to support **`Idempotency-Key`**.

**Tasks:**

1. Compute stock after one and after two actual applications starting from stock=10.
2. Design tests for two requests with **same key, same payload** and two requests with **different keys**.
3. Specify required unique constraints and transactions.
4. If one request committed yet retries hit 409 in-progress due to a stuck key state, what should client/server do?

**Suggested answer:** One increment gives 13; two real increments give 16. The same logical key must never apply twice, while two distinct keys increment to 16 if representing two valid operations. The server needs an idempotency state machine, recovery for stuck/timed-out in-progress records, and reconciliation against committed effects; **never blindly delete a stuck key and re-run**.

### Exercise 3: Deducting Stock Under Load

**Context:** 5 items left; 20 buyers order 1 unit each concurrently, each using its own key.

**Tasks:**

1. Write invariants for stock and confirmed order count.
2. Propose SQL or locking preventing negative stock.
3. Design a 20-request concurrent test; which status distribution is normal?
4. If the API scales to multiple instances, what must the test verify?
5. If one request placed an order yet timed out on the response, why is idempotency still needed?

**Suggested answer:** At most **5 valid reservations/orders** (assuming no cancellations), final stock 0, never negative, remaining requests receive conflict/out-of-stock per contract. Run tests across multiple API instances sharing the DB; DB uniqueness/conditional updates must enforce invariants cross-instance. Idempotency prevents the same buyer from creating a second order on retry.

### Exercise 4: True/False with Explanations

1. "Sending 1,000 requests and getting all 2xx proves there are no race conditions."
2. "`@Transactional` automatically prevents all lost updates, double bookings, and write skew."
3. "If two PATCHes share an ETag, request A must always win."
4. "`If-Match` guards version preconditions, not replacing idempotency keys."
5. "A client receiving 412 after a timeout proves its prior request committed."
6. "`MockMvc` is useful, yet does not replace all live-server HTTP tests."
7. "An API returning 409 to the second buyer racing for the last seat can be correct behavior."
8. "Counting HTTP 201 responses alone suffices to prove zero double charges."

**Answers:** 1 False (must check data/invariants); 2 False (isolation, locking, and constraints matter too); 3 False (thread ordering is non-deterministic); 4 True; 5 False (another client may have modified it); 6 True; 7 True; 8 False (must verify payment side effects).

## 20. Anti-Patterns in Concurrency Testing

| Anti-Pattern | Why Dangerous | Fix |
|---|---|---|
| Running two requests sequentially and calling it a concurrency test | Zero overlap window | Parallel tasks, barriers, and deep race hooks when needed |
| Asserting only **200/412 statuses** | DB/events may still be wrong | Check version, final value, outbox, and downstream |
| Hardcoding "request A always wins" | Scheduler-dependent, flaky | Assert valid outcome set and invariants |
| Adding **`Thread.sleep`** to "fix races" | Gives zero atomicity guarantees | Use CAS, `@Version`, locks, constraints, proper transactions |
| Using an in-memory mock DB to prove production locking | DB semantics differ | Integrate against production-like engine/isolation |
| Putting `@Transactional` on JUnit test while calling live HTTP | Fixture remains uncommitted on test thread | Commit fixture before firing HTTP |
| Sharing one `EntityManager` across multiple threads | JPA context is not thread-safe | Give each request/transaction its own context |
| Hitting the same resource while each request grabs a fresh ETag | Fails to contend on one version | Share initial ETag across competing tasks |
| Ignoring **affected row count** of conditional UPDATE | Losing request reports success | Distinguish 0 vs. 1 row updated |
| Catching every optimistic lock exception as 500 | Client does not know to re-read | Map to 412 per conditional write contract |
| Auto-retrying when `If-Match` is stale | Violates client intent or causes retry storms | Return 412, let client decide from fresh state |
| Using correlation ID as idempotency key | Gives zero logical deduplication guarantees | Separate tracing from duplicate suppression |
| Storing keys only in RAM on one API instance | Other instances still execute duplicates | Shared atomic constraints in persistence |
| Returning 201 once and assuming zero double charges | External side effects can repeat | Outbox, provider idempotency, and reconciliation |
| Load testing without checking invariants | High RPS hides overselling | Assert post-load conditions |
| Tests lacking timeouts/cleanup | Hung CI, leaked locks/resources | Timeouts, `finally`, isolated fixtures and cleanup |
| Logging tokens/payment data to debug races | Sensitive data leaks | Structured logs with error codes, traces, and redaction |

## 21. Checklist Before Declaring an API Concurrency-Safe

- [ ] Written **business invariants** for every contendable operation.
- [ ] Separated sequential tests, race tests, load tests, and retry tests.
- [ ] For conditional updates, contract defines **strong ETag, `If-Match`, 412, 428**, and proper HTTP methods.
- [ ] Precondition checks and data mutations are **atomic**, never controller-only version checks.
- [ ] Verified `@Version`/conditional UPDATE/unique constraints on the production database engine.
- [ ] Tests include **at least two parallel requests sharing an ETag** without depending on who wins.
- [ ] Tests verify **final data, version, and events**, not just HTTP status codes.
- [ ] Hard-to-hit race windows have barrier/test hooks with timeouts in isolated test environments.
- [ ] Fixture transactions commit before HTTP calls; tests never share `EntityManager` across threads.
- [ ] Multi-row/multi-resource updates have tests verifying cross-row invariants.
- [ ] Non-idempotent operations have **`Idempotency-Key`** contracts and tests for in-flight/completed duplicates.
- [ ] Tests cover **lost responses after commit**, retries, and zero duplicate side effects.
- [ ] Multi-instance tests share DB/queue and test duplicate message handling where applicable.
- [ ] Authorization/tenant scoping holds when principals contend or share key strings.
- [ ] 409/412/428 and 4xx/5xx errors classify cleanly, with Problem Details leaking zero internal details.
- [ ] Tests include timeouts, cleanup, seeds/traces, and reproducibility on failure.
- [ ] Observability tracks optimistic conflicts, deadlocks, retries, p95/p99, and invariant violations.
- [ ] Tests cover conditional GET `If-None-Match`, cache/stale ETags, and representation consistency during writes.
- [ ] Runbooks exist for investigating duplicate bookings, lost updates, or double payment captures.

## 22. Takeaways and Reference Materials

**Concurrency testing with multiple simultaneous requests** must prove what **must never happen** to API state and side effects. Two PATCHes sharing **`If-Match`** must never overwrite each other under an optimistic concurrency contract; one wins while the other receives **412**. Checking headers and status codes alone is not enough: guards must run **atomically at the database**, final state must preserve **invariants**, and asynchronous side effects must reconcile cleanly.

Remember:

1. **`If-Match` + strong ETag** controls resource version preconditions; **`@Version`/CAS/transactions** enforce contention in persistence; **412/428** express outcomes over HTTP.
2. **`Idempotency-Key`** identifies retries of **one logical operation**; it is neither a correlation ID nor an ETag and must be tested when duplicate-key requests arrive simultaneously.
3. **`CountDownLatch` and multiple threads** push requests close together, while tricky race windows may require barriers inside the transaction window. **Real tests** verify final data, events, permissions, and side effects—not merely 2xx counts or throughput.

Standards and guides:

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `If-Match`, `If-None-Match`, conditional requests, ETags, **412**, and HTTP methods.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): **428 Precondition Required**.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789): PATCH atomicity and conditional requests.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902): operation-based patch documents and semantics.
- [RFC 7386 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7386): merge-style partial update format.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured error format.
- [Spring Data JPA — Locking](https://docs.spring.io/spring-data/jpa/reference/jpa/locking.html): locking mechanisms for repository access.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transactions, propagation, and transaction management limits.
- [JUnit 5 User Guide](https://docs.junit.org/current/user-guide/): organizing automated tests.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): documenting headers, requests/responses, and REST API error codes.
