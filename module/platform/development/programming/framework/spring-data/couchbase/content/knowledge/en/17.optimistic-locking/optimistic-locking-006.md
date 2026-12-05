# Retrying the Entire Cycle on the Latest Data in Spring Data Couchbase

## 1. Scenario: A Proper Retry Redoes the Decision, Not Just the Write Call

A course registration system stores remaining seat capacity in Couchbase:

```json
{
  "tenantId": "acme",
  "courseId": "java-101",
  "remainingSeats": 2,
  "status": "OPEN"
}
```

Document ID:

```text
course-capacity::acme::java-101
```

Two requests A and B both register for one seat. Each reads `remainingSeats = 2`, checks availability, and computes the new value `1`. With CAS, one request writes successfully; the other gets an **optimistic locking conflict** because the document changed.

A common mistake is repeating only:

```java
repository.save(staleEntity); // Entity still carries the stale CAS.
```

That write attempt **has no fresh information**. It still relies on the stale body and stale CAS token. The right approach, when business rules allow automatic retries, is to repeat **the entire read → check → compute → write cycle**:

```mermaid
flowchart TD
    A["Start a logical request with a stable operationId"] --> B["Read current document and CAS"]
    B --> C["Check permissions + business invariants on read data"]
    C -->|No longer valid| D["Return business error; do not retry"]
    C -->|Valid| E["Compute new content from read snapshot"]
    E --> F["Conditional replace/save with CAS"]
    F -->|Success| G["Confirm once; return new version"]
    F -->|CAS conflict| H{"Retry budget remaining?"}
    H -->|Yes| I["Short backoff with jitter"]
    I --> B
    H -->|No| J["Return conflict / escalate"]
    F -->|Timeout with unknown commit| K["Reconcile via operationId; DO NOT retry as CAS conflict"]
```

This is a deep-dive lesson on **retrying the full read–modify–write cycle on the latest data** in the **Optimistic Locking** chapter of Spring Data Couchbase. It covers CAS/`@Version` mechanics, repository and Java SDK code, backoff/retry budgets, reactive resubscription, idempotency requirements, HTTP `If-Match`, transactions, TTL, and race testing.

### 1.1. Defining Two Easily Confused Terms

**Retrying a mutation** means resending a write command, possibly with the old body and CAS. For optimistic conflicts, this usually solves nothing.

**Retrying a business command** means reloading the data, re-evaluating the request on the fresh version, and recomputing the change. That is the goal of this lesson — **but it is only allowed** if the command is designed for safe re-evaluation.

> **Rule:** A CAS mismatch reminds you that an assumption about the data became invalid. Recheck the assumption — do not just increase `save` call counts.

## 2. Seeing the Race Inside Read–Modify–Write Clearly

The *read–modify–write* (RMW) workflow is:

```text
READ  -> read body of document K along with CAS c0
CHECK -> check business preconditions on that body
MODIFY-> produce new content from that body
WRITE -> request replace K if current CAS still equals c0
```

With two requests:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Couchbase
    A->>C: get(K)
    C-->>A: seats=2, CAS=c0
    B->>C: get(K)
    C-->>B: seats=2, CAS=c0
    A->>A: check >=1, compute 2-1=1
    B->>B: check >=1, compute 2-1=1
    A->>C: replace(K, seats=1, cas=c0)
    C-->>A: OK, CAS=c1
    B->>C: replace(K, seats=1, cas=c0)
    C-->>B: CAS mismatch
    B->>C: get(K) on new attempt
    C-->>B: seats=1, CAS=c1
    B->>B: check >=1, compute 1-1=0
    B->>C: replace(K, seats=0, cas=c1)
    C-->>B: OK, CAS=c2
```

At the end, two valid requests claimed both seats and the stored value is `0`. If initial seats had been `1`, B would re-read `0` and **must not write**, even if B still had retries left.

### 2.1. What Happens Without CAS?

Both requests read `2` and write `1`; the final value could be `1` even though both requests were accepted. That is a **lost update**. An individual `replace`/`upsert` command executes atomically, yet **the multi-step RMW cycle is not automatically atomic**.

### 2.2. CAS Does Not Lock the Document While Java Computes

Couchbase returns CAS as an **opaque 64-bit version token**. It is not a business counter or timestamp and cannot be computed manually via `cas + 1`. Between `get` and `replace`, other writers remain free to update the document. At write time, the server compares the observed token with the current token and rejects mismatches.

| Concept | Question Answered | Not Automatically Guaranteed |
| --- | --- | --- |
| Document ID / `@Id` | Which document in the collection is targeted? | That the document stays unchanged |
| CAS / `@Version` | Is the read version still current at write time? | That business preconditions still hold after conflict |
| Full-cycle retry | Can the command recompute on the new version? | That the request did not commit before a timeout |
| Idempotency key | Do two submissions share one logical intent? | Atomicity across multiple documents |
| Transaction | Do multiple operations share one commit? | Inclusion of side effects outside Couchbase |

## 3. Why Repeating `save(staleEntity)` Is Wrong

Suppose an entity holds:

```text
id      = course-capacity::acme::java-101
seats   = 2
version = c0
```

Another writer saves successfully, creating version `c1`. Then:

```java
// Anti-pattern: reusing stale snapshot and CAS.
for (int attempt = 0; attempt < 10; attempt++) {
    repository.save(staleEntity);
}
```

If `save` enforces optimistic locking, attempts with CAS `c0` keep getting rejected. If code "fixes" it by tampering with `version` or issuing an unconditional `upsert`, it **overwrites newer data and defeats optimistic locking**.

Three flaws of a broken retry:

1. **Stale CAS:** the server rejects the conditional update.
2. **Stale body:** the payload may lack updates from other writers.
3. **Stale validation:** reserving a seat may no longer be valid if capacity hit zero.

A valid retry loop must perform **a fresh read and business re-evaluation** before each write.

### 3.1. Some Transformations Can Reapply; Others Cannot

| Intent | Can Reapply on Fresh Data? | Conditions |
| --- | --- | --- |
| Set `displayName` to X | Potentially | Endpoint is permitted to write on latest; no UI `If-Match` violation |
| Add a tag to a tag set | Usually yes | Check whether tag already exists; avoid duplicate side effects |
| Deduct one remaining seat | Conditionally | Recheck `remainingSeats >= 1` and reservation idempotency |
| Advance `completedLessons` from event | Only per policy | Never move progress backward; may need sequence/event ID |
| Deduct wallet balance | Not automatically | Needs operation ID, balance check, transaction/idempotency |
| Transition order `NEW → PAID` | Depends on current state | Must not overwrite if `CANCELLED` or stale event |
| Save whole form from old snapshot | Usually no | Must respect `ETag`/`If-Match` the user viewed |

**Retrying is valid only when the business transformation is defined on the latest state and can be revalidated on every attempt.**

## 4. Spring Data Couchbase Model Using `@Version`

Example entity storing remaining seats:

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class CourseCapacityDocument {

    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String courseId;
    private int remainingSeats;
    private String status;
    private Instant updatedAt;

    protected CourseCapacityDocument() {}

    public CourseCapacityDocument(
            String id, String tenantId, String courseId, int seats) {
        if (seats < 0) {
            throw new IllegalArgumentException("seats must be >= 0");
        }
        this.id = id;
        this.tenantId = tenantId;
        this.courseId = courseId;
        this.remainingSeats = seats;
        this.status = "OPEN";
        this.updatedAt = Instant.now();
    }

    public String getId() { return id; }
    public Long getVersion() { return version; }
    public int getRemainingSeats() { return remainingSeats; }
    public String getStatus() { return status; }

    public void reserve(int units) {
        if (units <= 0) {
            throw new IllegalArgumentException("units must be positive");
        }
        if (!"OPEN".equals(status)) {
            throw new CapacityClosedException();
        }
        if (remainingSeats < units) {
            throw new NotEnoughSeatsException();
        }

        remainingSeats -= units;
        updatedAt = Instant.now();
    }
}

class CapacityClosedException extends RuntimeException {
    CapacityClosedException() {
        super("Registration is closed");
    }
}

class NotEnoughSeatsException extends RuntimeException {
    NotEnoughSeatsException() {
        super("Not enough seats remaining");
    }
}
```

Repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CourseCapacityRepository
        extends CouchbaseRepository<CourseCapacityDocument, String> {
}
```

**Meaning of fields:**

- `@Id` is the document ID in the target collection, e.g. `course-capacity::acme::java-101`.
- `@Version` comes from `org.springframework.data.annotation.Version`. With Couchbase, the framework uses this field to map CAS.
- `remainingSeats` and `status` are **business state**; they must be rechecked after reading the fresh version.
- `updatedAt` is for auditing/observability; **it does not replace CAS**.
- There is no public setter allowing callers to manually increment CAS or clear `version`.

A new entity without a version is handled differently from an entity loaded from the database. A newly constructed object with a pre-assigned `id` can still **lack a CAS**; do not rebuild an entity from an HTTP body and call `save` assuming it performs a conditional update.

## 5. Full-Cycle Retry Loop Using a Blocking Repository

The method below performs **one single-document RMW command**, attempts up to three tries, and retries only conflicts recognized by optimistic locking.

```java
import java.util.NoSuchElementException;
import org.springframework.dao.OptimisticLockingFailureException;

public final class CapacityService {
    private final CourseCapacityRepository repository;

    public CapacityService(CourseCapacityRepository repository) {
        this.repository = repository;
    }

    public CourseCapacityDocument reserveWithRetry(
            String authorizedCapacityId,
            int units) {

        if (units <= 0) {
            throw new IllegalArgumentException("units must be positive");
        }

        final int maxAttempts = 3;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            // Step 1: fresh GET on EVERY attempt.
            CourseCapacityDocument current = repository
                .findById(authorizedCapacityId)
                .orElseThrow(() ->
                    new NoSuchElementException("Course capacity not found"));

            // Step 2: check business rules and recompute on fresh data.
            // If closed/not enough seats: domain error, DO NOT CAS-retry.
            current.reserve(units);

            try {
                // Step 3: save with the CAS belonging to the newly read entity.
                // Only a writer whose version is still current may write.
                return repository.save(current);
            } catch (OptimisticLockingFailureException conflict) {
                if (attempt == maxAttempts) {
                    throw conflict;
                }
                // Production: apply backoff/jitter and total time limit;
                // do not place payment/email calls here.
            }
        }

        throw new IllegalStateException("Unreachable branch");
    }
}
```

This assumes `authorizedCapacityId` has already been authenticated, authorized for the tenant, and the repository targets the right collection. The example intentionally omits full booking/payment orchestration to highlight **the retry scope**.

### 5.1. Why Does the Position of `findById` Matter?

If `findById` sat **outside** the `for` loop, subsequent iterations would reuse the stale snapshot. Here, every iteration:

1. Loads the fresh body and CAS.
2. Checks `OPEN` status and remaining seats.
3. Computes seats after reservation.
4. Calls `save` with the CAS condition.
5. On CAS conflict, restarts from step 1.

Never call `current.setVersion(...)` with a calculated value or deliberately null out `version`. CAS is server-managed metadata; it must come from the real document.

### 5.2. When Does the Loop Stop?

There are three main outcomes:

| Outcome After an Attempt | Action |
| --- | --- |
| `save` succeeds | Return resulting entity/new CAS; **stop** looping |
| `reserve` finds insufficient seats or closed class | Return business error; CAS retries cannot help |
| `save` hits optimistic conflict | May re-read if budget remains |
| Retry budget exhausted | Return conflict / escalate; never write blindly |
| Timeout or network error with unknown commit | **Do not** treat as CAS mismatch; reconcile |
| Document deleted / TTL expired | Follow not-found policy; do not reset version and insert |

A bounded retry algorithm must have a clear **stopping condition**. A `while(true)` loop risks starvation when many writers hammer one hot key.

### 5.3. What Does "Retry Up to Three Times" Mean?

In the blocking code above, `maxAttempts=3` means **at most three total attempts**, including the initial try. In Reactor's `Retry.backoff(2, ...)` shown later, `2` means **two additional retries**, i.e. up to three total subscriptions/attempts.

When configuring budgets, align your counting convention so you do not inadvertently multiply load on Couchbase.

## 6. Retry Budgets, Backoff, and Jitter Are Essential

An immediate retry loop causes contending workers to collide on the same document simultaneously:

```text
100 workers concurrently read CAS c0
1 writer succeeds
99 workers retry concurrently -> contend on CAS c1 again
...
```

This phenomenon is a **retry storm**. A production design should enforce:

- **Attempt limit:** e.g., 2–4 attempts depending on workload, not one blind constant for every operation.
- **Total time budget:** stop retrying once the request approaches its deadline/SLA.
- **Backoff:** pause briefly after a conflict rather than hammering the hot key immediately.
- **Jitter:** stagger wakeups across workers so they do not wake up in lockstep.
- **Metrics and alerts:** conflict rate, retry count, latency, and budget-exhaustion rate.

Example illustrative schedule:

| After Failed Attempt | Base Wait | Illustrative Jitter |
| --- | ---: | ---: |
| Attempt 1 | 20 ms | 10–30 ms |
| Attempt 2 | 40 ms | 20–60 ms |
| Attempt 3 | 80 ms | 40–120 ms |

**These numbers are illustrative only**, not universal Couchbase recommendations. Tune based on real write speed, contention, latency, and timeout budgets. In blocking code, `sleep`/backoff holds threads and queued requests; in reactive code, use non-blocking operators.

### 6.1. When Should You Not Retry Repeatedly?

If a stateful document faces contention from thousands of writers, more retries can degrade performance further. Consider splitting aggregates, serializing per key, atomic sub-document operations, or atomic counters when semantics allow.

Do not use a blind counter if the business requires `remainingSeats >= 0`: decrements must enforce the invariant and prevent duplicate processing. CAS can be replaced by a suitable atomic design, while business invariants remain mandatory.

## 7. The Same Pattern with the Couchbase Java SDK

The direct SDK uses `GetResult.cas()` and `ReplaceOptions.cas(...)`. Unlike repositories, the SDK does not read `@Version` annotations on Java classes.

```java
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.MutationResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class CapacityKvService {
    private final Collection collection;

    public CapacityKvService(Collection collection) {
        this.collection = collection;
    }

    public long reserveWithCasRetry(String key, int units) {
        if (units <= 0) {
            throw new IllegalArgumentException("units must be positive");
        }

        final int maxAttempts = 3;
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            // FRESH read per attempt; CAS from the same version as body.
            GetResult observed = collection.get(key);
            JsonObject content = observed.contentAsObject();

            int remaining = content.getInt("remainingSeats");
            String status = content.getString("status");

            if (!"OPEN".equals(status)) {
                throw new CapacityClosedException();
            }
            if (remaining < units) {
                throw new NotEnoughSeatsException();
            }

            content.put("remainingSeats", remaining - units);

            try {
                MutationResult written = collection.replace(
                    key,
                    content,
                    replaceOptions().cas(observed.cas()));

                return written.cas();
            } catch (CasMismatchException conflict) {
                if (attempt == maxAttempts) {
                    throw conflict;
                }
                // Add appropriate backoff/jitter/deadline in production.
            }
        }

        throw new IllegalStateException("Unreachable branch");
    }
}
```

This handles a single **logical command** not committed elsewhere. It does not provide HTTP retry idempotency after timeouts or cover every infrastructure failure.

### 7.1. Never Mix CAS from Another Read into the Body Being Modified

Wrong:

```java
GetResult oldRead = collection.get(key);
JsonObject oldBody = oldRead.contentAsObject();

// Meanwhile another writer updates...
GetResult latestRead = collection.get(key);

// Wrong: using old body with new CAS to legitimize a stale snapshot.
collection.replace(
    key,
    oldBody,
    replaceOptions().cas(latestRead.cas()));
```

Here, the fresh CAS does not make `oldBody` fresh. It causes the server to accept overwriting changes that `latestRead` already saw.

**Each attempt must keep the paired "read body + CAS of that exact body"**, compute from that version, and pass that matching CAS.

### 7.2. Do Not Treat `DocumentExistsException` as a CAS Conflict

- `insert(key, body)` creates a document only if absent; key collision causes a create error.
- `replace(key, body, CAS)` updates an existing document at a specific version.
- Unconditional `upsert` can overwrite and offers no automatic lost-update protection.
- `remove` can use CAS to delete only the exact read version.

Never replace a `replace` that threw `CasMismatchException` with an `upsert` just to "make it succeed".

## 8. Reactive: Retries Must Wrap the Entire Read–Modify–Write Chain

In Reactor, **where you place `retryWhen(...)`** is critical. Retrying only a `save(staleEntity)` publisher reuses the stale entity and CAS. Retrying from the start of `findById → reserve → save` makes every resubscription re-read the document.

```java
import java.time.Duration;
import java.util.NoSuchElementException;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public interface ReactiveCapacityRepository
        extends ReactiveCouchbaseRepository<CourseCapacityDocument, String> {
}

public final class ReactiveCapacityService {
    private final ReactiveCapacityRepository repository;

    public ReactiveCapacityService(ReactiveCapacityRepository repository) {
        this.repository = repository;
    }

    public Mono<CourseCapacityDocument> reserveWithRetry(
            String authorizedCapacityId, int units) {

        if (units <= 0) {
            return Mono.error(
                new IllegalArgumentException("units must be positive"));
        }

        return Mono.defer(() ->
                repository.findById(authorizedCapacityId)
                    .switchIfEmpty(Mono.error(
                        new NoSuchElementException("Course capacity not found")))
                    .flatMap(current -> {
                        // Gets a fresh version on each subscription.
                        current.reserve(units);
                        return repository.save(current);
                    }))
            .retryWhen(
                Retry.backoff(2, Duration.ofMillis(30))
                    .maxBackoff(Duration.ofMillis(250))
                    .jitter(0.5)
                    .filter(OptimisticLockingFailureException.class::isInstance)
                    .onRetryExhaustedThrow(
                        (spec, signal) -> signal.failure()));
    }
}
```

How it works:

- `Mono.defer` constructs the execution chain on subscription; each resubscription enters a **fresh `findById`**.
- `retryWhen` wraps **the entire flow**, not just `save`.
- `filter` retries only optimistic locking errors; `NotEnoughSeatsException`, validation errors, not-found, and timeouts are excluded.
- `Retry.backoff(2, ...)` grants up to **two retries after the initial attempt**.
- `onRetryExhaustedThrow` preserves the final error for controller classification instead of wrapping it unintentionally.
- No payment, email, or event publishing sits inside the resubscribable branch.

This illustrates a configured, authorized reactive repository path. Production code must also account for request deadlines, cancellation, metrics, idempotency contracts, and non-CAS writers.

### 8.1. Wrong Retry Placement

```java
// Anti-pattern: staleEntity was read earlier and holds a stale CAS.
// Illustrative method inside a class with a repository field.
public Mono<CourseCapacityDocument> retryOnlySave(
        CourseCapacityDocument staleEntity) {
    return repository.save(staleEntity)
        .retryWhen(Retry.max(3));
}
```

This is a **retry-scope** anti-pattern: although the method compiles, resubscriptions neither perform a fresh `findById` nor re-evaluate business rules. Never use this pattern for handling optimistic locking conflicts.

### 8.2. Retrying Does Not Make Subscriptions "Exactly Once"

Reactor can resubscribe the pipeline. If you generate UUIDs, call a payment gateway, or send emails inside a retried segment, those side effects can execute multiple times.

Therefore:

1. Use a **stable** business operation ID / idempotency key for the logical request.
2. During CAS retries, repeat only eligible read/validate/write steps.
3. Move external side effects after confirmed commit, or use an outbox / downstream idempotency.
4. Never rely on `retryWhen` as proof that only one order or enrollment was created.

## 9. Spring Retry: Annotating the Method Containing the Full Cycle

Some applications use Spring Retry or AOP. Annotations can be convenient, provided retry wraps **the method containing find + validate + save**, not just `repository.save`.

Illustrative example when Spring Retry is present and enabled:

```java
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.retry.annotation.Backoff;
import org.springframework.retry.annotation.Retryable;

public class CapacityRetryFacade {
    private final CourseCapacityRepository repository;

    public CapacityRetryFacade(CourseCapacityRepository repository) {
        this.repository = repository;
    }

    @Retryable(
        retryFor = OptimisticLockingFailureException.class,
        maxAttempts = 3,
        backoff = @Backoff(delay = 30, multiplier = 2.0, random = true))
    public CourseCapacityDocument reserve(
            String authorizedCapacityId, int units) {

        CourseCapacityDocument fresh = repository.findById(
            authorizedCapacityId).orElseThrow();

        fresh.reserve(units);
        return repository.save(fresh);
    }
}
```

This illustrates scope only. The class must be a **Spring-managed bean invoked through its proxy** for the annotation to activate as intended. For your specific Spring Retry version, verify `@Retryable` / `@Backoff` availability and syntax, enable retry configuration, and bound total retry time within request deadlines.

**Two crucial AOP traps:**

- **Self-invocation:** calling a `@Retryable` method from another method **on the same instance** bypasses the proxy, so retry does not trigger.
- **Transaction boundaries:** `@Retryable` and `@Transactional` have interceptor ordering and scope interactions. Never assume every retry automatically opens a clean transaction or can reuse an aborted one. Configure and test retry–transaction ordering explicitly for your stack.

Do not slap `@Retryable` on and treat all errors as retryable. Domain errors, permission errors, ambiguous timeouts, and unrecoverable faults need distinct handling.

## 10. Classify Errors Before Deciding to Retry

The same `save` endpoint can fail for many reasons. Proper behavior depends on semantics, not merely HTTP status:

| Error or Situation | Auto-Retry Full RMW? | Explanation |
| --- | --- | --- |
| `OptimisticLockingFailureException` from stale CAS | **Conditionally** | Re-read + re-evaluate if command permits |
| SDK `CasMismatchException` | **Conditionally** | Retry only while preserving logical intent |
| No seats left, `CLOSED` status | **No** | Business invariant no longer holds |
| Invalid input payload | **No** | Caller must fix the request |
| Missing tenant permission | **No** | Retrying does not grant authorization |
| Document no longer exists | Usually **no** for update-only | Apply TTL/deletion/recreation policy |
| Insert duplicate key | Do not treat as stale CAS | Check ID/identity and idempotency |
| Timeout unsure whether mutation committed | **Never** blind-retry | Reconcile first; see Section 11 |
| Transient infrastructure error | Per separate resilience policy | Do not mix with optimistic retries |
| Transaction abort/conflict | Per transaction API | Re-run transaction per guidelines; avoid duplicate effects |
| Client `If-Match` is stale | **Never bypass** | Return `412` so caller decides |
| Stale worker event while state is newer | **No** | Discard or merge by business sequence |

### 10.1. Expected Failures Should Not Be Masked as `500`

For command APIs not requiring `If-Match` from callers, returning `409 Conflict` with a stable error code when optimistic retries exhaust is usually appropriate.

For APIs with client `If-Match`, a stale version is a **failed HTTP precondition**: return `412 Precondition Failed` instead of reading the latest version and overwriting. If `If-Match` is required and omitted, return `428 Precondition Required`.

Never silently turn optimistic conflicts into infinite retries or generic `500` errors.

## 11. Post-Mutation Timeouts: More Dangerous Than CAS Mismatches

A CAS mismatch on a conditional `replace` guarantees the operation **did not write onto the requested version**. A timeout, however, can occur **after Couchbase already committed** and before the response reached the client.

```text
T0: Worker A GET K -> CAS c0, remaining=2
T1: A REPLACE remaining=1, CAS c0
T2: Server may commit; response is lost
T3: A sees timeout, unsure whether seat was deducted
T4: If A re-reads K and deducts 1 again -> may deduct twice
```

This is why you cannot handle every exception with one "re-read and recompute" algorithm.

### 11.1. Protecting One Logical Operation Across Retries

If the business operation is **reserving a seat** for a learner, give the reservation request its own identity:

```text
reservationOperationId = reg-2026-00017
document ID capacity   = course-capacity::acme::java-101
document ID enrollment = enrollment::acme::reg-2026-00017
```

A workflow can:

1. Check or claim the operation ID via a deduplication document.
2. Persist state/identity consistently with seat deduction and enrollment creation.
3. On timeout, look up the outcome by operation ID before trying again.
4. Use an appropriate transaction if both documents must update atomically.
5. Emit emails/events via an outbox or downstream idempotency.

**Never use `@Version` as an idempotency key.** CAS changes on every mutation, whereas an operation ID must remain stable across retries of the same intent.

### 11.2. A CAS Mismatch After a Timeout Cannot Explain the Initial Outcome

Suppose A times out, then retries with CAS `c0` and receives a CAS mismatch. Possible explanations:

- The first attempt **succeeded**, changing CAS to `c1`.
- **Another writer** wrote, changing CAS to `c1`.
- Multiple changes occurred in between.

Seeing a CAS mismatch alone cannot distinguish these cases. Reconcile against the business operation ID, durable records, and related state.

## 12. HTTP `If-Match`: Never Auto-Retry by Accepting the Newer Version

A UI course-editing endpoint usually requires the client to supply the version it viewed:

```http
GET /api/courses/java-101

HTTP/1.1 200 OK
ETag: "opaque-version-c0"
Content-Type: application/json

{"displayTitle":"Java Fundamentals"}
```

After someone else edits the course, the client sends:

```http
PUT /api/courses/java-101
If-Match: "opaque-version-c0"
Content-Type: application/json

{"displayTitle":"Java Advanced"}
```

If the current CAS has changed, the contract requires **rejecting the precondition** (typically `412`), not reading the new CAS and saving `"Java Advanced"`. Doing the latter can overwrite edits the user never saw.

### 12.1. Distinguishing Two Command Types

| Command Type | Goal | Behavior on CAS Mismatch |
| --- | --- | --- |
| "Apply this change onto **the latest state**" | Suits workers with clear merge rules | May retry full RMW after revalidation |
| "Modify **only the version I saw**" | Suits UIs / conditional HTTP | **Never** bypass `If-Match`; return `412` |
| "Execute operation X **logically once**" | Suits charges / enrollments | Needs idempotency and transaction/workflow; CAS is only one piece |

You cannot decide whether to retry by exception name alone while ignoring the command type.

### 12.2. Why Still Use CAS at the Final Step of `If-Match`?

Even when the client's version matches what the server reads, another writer can slip in between the version check and the write:

```text
T0: server reads c0, sees If-Match=c0
T1: another worker writes -> CAS c1
T2: server calls save(entity c0)
```

CAS in the mutation guards the T0–T2 race. If `save` hits a conflict, the `If-Match` endpoint translates it to `412` per contract — **do not retry onto `c1`**.

## 13. Retrying When Business Rules Depend on Newer Data

One benefit of full-cycle retries is that **business rules are re-evaluated against current data**. Consider order states:

```text
NEW -> APPROVED -> PAID
NEW -> CANCELLED
CANCELLED cannot transition to APPROVED
```

Worker A tries to approve the order while Worker B concurrently cancels it. Both read `NEW`:

```text
A reads NEW, c0 -> wants APPROVED
B reads NEW, c0 -> wants CANCELLED
B writes CANCELLED, c1
A writes APPROVED with c0 -> conflict
```

When A re-reads and sees `CANCELLED`, the rule "approve only when `NEW`" no longer holds, so A must **reject approval** rather than forcing `APPROVED`.

Domain method example:

```java
public void approve() {
    if (!"NEW".equals(status)) {
        throw new IllegalStateException(
            "Only orders in NEW status can be approved");
    }
    status = "APPROVED";
}
```

In the retry loop, invoke the domain method on the freshly loaded object. Never keep a precomputed `APPROVED` snapshot derived from `NEW` and merely swap in the new CAS.

### 13.1. Same-Field vs. Different-Field Conflicts

If two writers edit **the same field**, a retry may require human intervention or explicit precedence rules.

If two writers edit **different fields**, overwriting the whole document from a stale snapshot still loses updates. A full RMW retry can enable intentional merging: read the fresh body, apply only the field belonging to the command, and write with the current CAS.

Yet "different fields" **does not prove business independence**. Currency and amount, for instance, are separate fields tightly coupled by domain rules — never merge blindly.

## 14. Updating with SQL++ and Writers Not Using `@Version`

Spring Data Couchbase supports SQL++ queries and indexes to search by fields. Example finding courses with open seats:

```sql
CREATE INDEX ix_course_capacity_open
ON `learning`.`enrollment`.`capacity`(
    tenantId, status, remainingSeats
);
```

```sql
SELECT META(c).id AS documentId,
       c.courseId,
       c.remainingSeats
FROM `learning`.`enrollment`.`capacity` AS c
WHERE c.tenantId = $tenantId
  AND c.status = "OPEN"
  AND c.remainingSeats > 0;
```

Bind `$tenantId` from the authorized security context. Queries and indexes help **find candidates**, yet hold no lock until the service writes. Between query return and RMW execution, capacity may change.

If the application writes via **SQL++ `UPDATE`** or direct SDK `upsert`, those paths **do not automatically use a Java entity's `@Version`**. They create new CAS values that will cause repositories holding stale snapshots to conflict, while those direct writers need their own concurrency policies.

**Simpler rule when the document ID is known:** load via KV/repository to get body + CAS, then perform a conditional write. For complex multi-condition updates, verify the semantics of your exact query/transaction API rather than assuming an earlier `SELECT` locks results.

## 15. TTL, Delete/Recreate, and Collections Are Independent Variables

A document can hit its TTL after being read:

```text
T0: GET K -> CAS c0
T1: K expires via TTL
T2: REPLACE K, cas=c0 -> document may no longer exist
```

This is a **not-found** scenario, not necessarily a CAS mismatch. If business rules dictate update-only, **never** recreate the entity by setting `version=null` and calling `save`. That can resurrect expired data.

Similarly:

- The document was deleted by another worker.
- A document was recreated with the same ID after deletion.
- Reader/writer paths point to different buckets, scopes, or collections.
- The write alters expiry due to the selected option or method.

CAS identifies the version **of a document at that key in the current collection**. It does not prove entity lifecycle continuity, guarantee TTL preservation, or guarantee durability.

### 15.1. Preserving Expiry on Replace

If using the Couchbase Java SDK to replace a body, check the preserve-expiry option when policy requires keeping the original expiration time. A successful CAS mutation does not automatically prove the document kept its prior TTL.

Test expired documents, near-expiry updates, same-key recreations, and stale event policies before enabling retries on TTL-bound data.

## 16. Transactions: Single-Document Full-RMW Retries Do Not Cover Multi-Document Workflows

Suppose course registration requires:

```text
capacity::acme::java-101.remainingSeats -= 1
enrollment::acme::reg-17 = created
```

Retrying RMW on `capacity` with CAS guards seat count against lost updates, but does not ensure enrollment creation succeeds together. If `capacity` is decremented and inserting `enrollment` fails, data becomes inconsistent.

When multi-document atomicity is required:

1. Consider **Couchbase distributed ACID transactions** and use only operations supported inside transactions.
2. For external systems or multi-step workflows, use state machines/sagas, compensation, and idempotency.
3. Inside a retriable transaction callback, **never** invoke non-idempotent payments, emails, or events.
4. Do not nest a manual CAS retry loop inside a transaction callback assuming the transaction can commit anyway; handle aborts/retries per the SDK transaction contract.
5. Measure contention on shared documents instead of blindly bumping retry limits.

### 16.1. Lost Updates and Write Skew Are Different

CAS prevents writes based on a stale version of **one document**. For cross-document invariants, **write skew** can still occur: two flows read a shared precondition, each updates a different document, and both CAS checks pass — yet the shared invariant is violated.

Use appropriate transactions or aggregate boundaries to enforce cross-document invariants. Retrying individual documents separately is not enough.

## 17. Designing Responses After Retry Budget Exhaustion

When a command has retried safely yet keeps hitting optimistic conflicts, return a meaningful result:

| Context | Handling Suggestion |
| --- | --- |
| Command API without client version | Return `409 Conflict` with code `CONCURRENT_MODIFICATION`, or enqueue if contract allows |
| API requiring `If-Match` | Return `412 Precondition Failed` immediately on stale token; **never** fetch a newer token silently |
| Missing required `If-Match` | Return `428 Precondition Required` |
| Business invariant invalid after reload | Return domain error (e.g., no seats left); do not label as CAS conflict |
| Document does not exist | Return `404` or follow deletion/TTL policy |
| Backend worker with no waiting caller | Bounded retries, then dead-letter/reconcile or escalate per SLA |
| Timeout with unknown commit | Look up / reconcile via operation ID; avoid creating a new logical request |

HTTP Problem Details example:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
```

```json
{
  "type": "about:blank",
  "title": "Document is being updated",
  "status": 409,
  "detail": "Unable to write after the bounded number of attempts. Please reload and retry when appropriate.",
  "code": "CONCURRENT_MODIFICATION"
}
```

Never return stack traces, raw CAS values, bodies with PII, or internal access-control details to unauthorized callers. Include a `requestId`/correlation ID for diagnostics without exposing secrets.

## 18. Properly Testing Full-Cycle Retries

A simple sequential single-request test cannot prove a retry loop works. You must **deliberately inject a conflict** between read and save.

### 18.1. Integration Test with Two Snapshots Sharing CAS

1. Create a document with `remainingSeats = 2`.
2. Read copy A and copy B **before any write** so both share CAS `c0`.
3. Have A call `reserve(1)` and save successfully; document has `1` left, CAS `c1`.
4. Have B call `reserve(1)` on snapshot `c0` and save; assert `OptimisticLockingFailureException`.
5. Have B **re-read** from the repository, receiving `remaining=1` and CAS `c1`.
6. Have B call `reserve(1)` again and save successfully; document has `0` left.
7. Verify the final value and successful write count. Do not assert that CAS increased by exactly `1`.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.dao.OptimisticLockingFailureException;

class CapacityConflictIntegrationTest {
    // Repository is injected in a real test fixture.
    private CourseCapacityRepository repository;

    @Test
    void staleWriterMustReloadBeforeRetry() {
        String id = "capacity::test::java-101";

        repository.save(
            new CourseCapacityDocument(id, "test", "java-101", 2));

        CourseCapacityDocument a =
            repository.findById(id).orElseThrow();
        CourseCapacityDocument b =
            repository.findById(id).orElseThrow();

        assertEquals(a.getVersion(), b.getVersion());

        a.reserve(1);
        repository.save(a);

        b.reserve(1);
        assertThrows(
            OptimisticLockingFailureException.class,
            () -> repository.save(b));

        CourseCapacityDocument fresh =
            repository.findById(id).orElseThrow();
        assertEquals(1, fresh.getRemainingSeats());

        fresh.reserve(1);
        repository.save(fresh);

        assertEquals(
            0,
            repository.findById(id).orElseThrow().getRemainingSeats());
    }
}
```

This is an **integration test skeleton**, not runnable standalone: the test fixture requires Couchbase, a repository bean, clean test IDs, cleanup, and verified exception translation for your Spring Data version.

### 18.2. Testing Automatic Retries in the Service

For `CapacityService.reserveWithRetry`, use a mocked repository or concurrency-coordinated fixture:

- Attempt 1: `findById` returns snapshot `c0`.
- Attempt 1 `save`: throws simulated `OptimisticLockingFailureException`.
- Attempt 2: `findById` must return snapshot `c1` with updated state.
- Assert the domain method runs on `c1`, not reusing the `c0` instance.
- Assert that after succeeding, the service **stops** and returns the new entity/CAS.
- Assert no retries occur on `NotEnoughSeatsException`, `NoSuchElementException`, or timeouts.
- Assert `maxAttempts=3` permits at most three write attempts.

When mocking, ensure the mock returns **two independent snapshots**, not the same mutable object mutated across calls.

### 18.3. Testing Reactive Flows with `StepVerifier`

Cases worth verifying:

1. Mock `findById` to return a fresh snapshot **per subscription**.
2. `repository.save` fails with `OptimisticLockingFailureException` on the first attempt and succeeds on the next.
3. `StepVerifier` asserts the publisher succeeds and `findById` executed again.
4. `NotEnoughSeatsException` is not retried.
5. Once the retry budget is exhausted, the publisher emits the final error rather than swallowing it as success.
6. Test timeouts with unknown commit separately, ensuring `retryWhen` does not treat them as CAS mismatches.

Do not test only `save` invocation counts; test **re-reading and revalidating business rules**.

### 18.4. Essential Error Matrix

| Case | Expectation |
| --- | --- |
| Single conflict; re-read still has seats | Retry succeeds on new CAS |
| Conflict; re-read shows zero seats | Stops with business error |
| Repeated conflicts | Stops at max attempts / deadline |
| Retry with same stale entity | Test catches missing fresh read |
| Other writer modified unrelated field | Preserves the other writer's update |
| Other writer closed registration | Does not reopen via stale snapshot |
| Timeout after successful write | Recovers via operation ID; does not deduct again |
| Same HTTP request replayed | One logical reservation; never double-deducted |
| Document hit TTL between read/write | Follows policy; never resets version blindly |
| Two collections sharing same ID | Uses correct collection throughout cycle |
| Multi-document enrollment | Transaction/compensation guards invariant |
| SQL++/SDK `upsert` writer | Flags writer not honoring shared CAS policy |
| Client sent stale `If-Match` | `412`; never bypasses precondition via retry |
| Reactive resubscription | No new IDs or extra side effects |
| High contention | Conflict/retry/latency measured; no retry storm |

## 19. Observability, Resource Limits, and Performance

Even a logically sound retry strategy can cause harm without observability:

- **Conflict rate:** optimistic locking failures by operation and document type.
- **Retry count:** attempts per request and budget-exhaustion rate.
- **Total request duration:** time from receiving the command until completion or failure.
- **Read–write window:** how long snapshots are held before writing; longer windows raise conflicts.
- **Hot key distribution:** which documents attract concentrated writers.
- **Business rejections after retry:** e.g., insufficient seats after reloading.
- **Ambiguous timeouts / reconciliations:** how many requests have unknown commit state.
- **Idempotency hit rate:** how many duplicate requests are caught and replayed cleanly.
- **Data correctness:** non-negative seats, no duplicate enrollments, no backward state regressions.
- **Downstream side effects:** whether emails/payments/events duplicated during retries.

Internal logs can follow:

```text
event=optimistic_retry
operation=capacity.reserve
requestId=<correlation-id>
attempt=2
failure=CAS_CONFLICT
decision=RELOAD_AND_REVALIDATE
```

Never log raw bodies containing sensitive info, and never treat numeric CAS values as an update-count metric. Metrics must distinguish normal CAS conflicts from hot-key incidents and retry storms.

### 19.1. When Should You Redesign the Data Model?

If too many requests contend on a single document:

- Shorten the read-to-write window; avoid external API calls while holding a snapshot.
- Use atomic counters or sub-document mutations **when business invariants permit**.
- Split independent state into separate aggregates instead of rewriting one large document.
- Queue or serialize commands by document ID.
- Use transactions or state machines when cross-document invariants must hold.
- Limit application-level concurrency to stop all workers from piling onto one hot key.

Do not keep raising `maxAttempts` indefinitely when the data model creates structural contention.

## 20. Case Study Exercise: Two Learners Competing for the Last Seat

Document:

```text
ID: course-capacity::acme::spring-couchbase
status: OPEN
remainingSeats: 1
CAS: c0
```

Requests A and B both call the API to reserve one seat. A carries operation ID `reg-A`; B carries `reg-B`. Both read `c0`. A saves successfully and gets `c1`; B gets an optimistic conflict. Meanwhile, a background worker may close registration.

**Tasks:**

1. Draw the timeline of A and B from `get` to `replace`.
2. State the exact step where B's retry loop must restart.
3. If B re-reads `remainingSeats=0`, what must it return? May it increment seats to satisfy the request?
4. If the worker closed registration before B re-reads, which fields must B recheck?
5. If A times out after deducting the seat and before the client receives a response, why must the operation not simply re-run without idempotency?
6. If deducting a seat and creating the enrollment live in two documents, how must they be coordinated?
7. If a client sends PUT from an old form with `If-Match=c0`, may the server auto-retry with `c1`?
8. List the tests needed to prove zero overbooking and zero duplicate enrollments.

**Solution hints:** A commits and lowers seats to `0`. B restarts at `get`, reads the new body/CAS, checks `OPEN` and `remainingSeats >= 1`, and stops with an insufficient-seats error — never adding seats or skipping checks. A must use `reg-A` to reconcile the prior attempt before retrying HTTP. Creating the enrollment and deducting capacity require an appropriate transaction or compensation/idempotency workflow. An endpoint with stale `If-Match` must return `412` rather than switching to `c1`.

## 21. Checklist for Implementing Full Read–Modify–Write Retries

1. Have you clearly defined **which commands may safely reapply onto fresh data**?
2. Does the retry loop include `findById`/`get` **inside every iteration**?
3. Does every iteration **recheck permissions, state, and business invariants**?
4. Does every iteration compute the new body from **that iteration's snapshot and CAS**?
5. Does `save` genuinely use an entity with `@Version` or SDK `replace` with `cas(...)`?
6. Do you avoid manually incrementing CAS, resetting `version`, or using `upsert` to bypass conflicts?
7. Do you retry only expected optimistic locking errors instead of catching every `Exception`?
8. Do you avoid retrying `NotEnoughSeatsException`, validation errors, or permission errors?
9. Do you enforce a retry budget with max attempts, deadline, and backoff/jitter?
10. When the budget runs out, do you return a clear conflict or escalate rather than hanging indefinitely?
11. Are non-DB side effects kept outside non-idempotent retry loops?
12. When requests are retried after timeouts, is there a durable operation ID / idempotency key?
13. Do you distinguish CAS conflicts from timeouts with **unknown commit**?
14. If the API uses `If-Match`, do you **never** bypass the version the user viewed?
15. Do detached entities/builders preserve `@Version` rather than rebuilding entities for blind updates?
16. Does Spring Retry/AOP run through a proxy covering the full method scope?
17. Does reactive `retryWhen` resubscribe **the entire `find` → `validate` → `save`** chain?
18. Do repositories, templates, SDK, and SQL++ writers follow the same concurrency policy?
19. Are there explicit policies for document TTL, deletion, and recreation?
20. Do multi-document workflows use transactions or consistent workflows?
21. Are concurrency, stale CAS, invalid-after-reload business rules, timeouts, and reactive resubscription tested?
22. Are conflict rates, hot keys, retry counts, deadlines, and idempotency outcomes tracked via metrics?

## References

- [Spring Data Couchbase Reference](https://docs.spring.io/spring-data/couchbase/reference/): entity mapping, optimistic locking, repositories, and reactive operations.
- [Spring Data Commons Reference](https://docs.spring.io/spring-data/commons/reference/): entity versioning and concurrent state detection/write principles.
- [Couchbase Java SDK — Key-Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `get`, `replace`, CAS, KV errors, and expiry.
- [Couchbase Java SDK — Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transactions when changes span multiple documents.
- [Project Reactor — Retry](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): retry/resubscribe mechanics and effects on publishers.
- [Spring Retry Reference](https://docs.spring.io/spring-retry/reference/): retry policies and annotation configuration when using Spring Retry.

## Conclusion

**"Retrying the entire cycle on the latest data" means that after an optimistic conflict you must re-read the document, capture the current CAS, recheck business invariants, recompute changes, and write only if that exact version's CAS still matches.** In Spring Data Couchbase, this can be implemented as a retry loop around `findById → domain method → save` with `@Version`, `get → replace(cas=...)` in the Java SDK, or Reactor `retryWhen` wrapping the full publisher. Always bound attempts and duration, separate conflicts from ambiguous-commit timeouts, and never repeat external side effects or overwrite a user's stale `If-Match` snapshot. CAS, idempotency, transactions, and invariant checks together ensure system correctness — retrying alone cannot replace any of them.
