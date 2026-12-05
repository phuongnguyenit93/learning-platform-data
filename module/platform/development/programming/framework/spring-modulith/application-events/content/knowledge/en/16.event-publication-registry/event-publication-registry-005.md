# Querying Incomplete Publications

## 1. Why Query Incomplete Publications?

In a **Spring Modulith** application, the `orders` module may emit `OrderConfirmed` so that `notifications` sends a notification, `loyalty` records points, and `reporting` updates reporting data. With post-commit listeners, the order may already be saved successfully in the source database **before** these secondary tasks finish.

Consider an operational incident:

> The customer sees the order confirmed, yet never received an email. The `orders` module recorded a successful commit. So was the event emitted to `notifications`, did the listener run, or did sending fail and remain unrecovered?

The **Event Publication Registry** helps track which transactional listeners an application event was published to and whether processing of the publication has been recorded as completed. An **incomplete publication** is an event-delivery record to **one target listener** for which the registry **has not yet recorded completion**.

Querying these publications helps:

- Identify post-commit tasks still waiting or unfinished.
- Pinpoint the specific listener causing a backlog instead of only knowing "an event has an issue."
- Distinguish normal in-flight deliveries from publications exceeding expected age.
- Investigate listener exceptions, mid-flight JVM stops, or executor incidents.
- Identify the **target needing recovery** without arbitrarily re-emitting the entire business event.
- Build alerts and reconciliation around inter-module event-delivery reliability.

In the **SPRING_MODULITH_APPLICATION_EVENTS** learning unit, querying the registry bridges publisher/post-commit listener design with **observability, retries, and reliable event-delivery testing**. This article focuses on reading and interpreting incomplete publications, without treating the registry as a workflow engine or event-sourcing store.

## 2. Publication Does Not Equal Domain Event

Suppose `orders` emits **one** `OrderConfirmed` event with `eventId = E-100`. There are three listeners:

~~~mermaid
flowchart TB
    E["OrderConfirmed<br/>eventId = E-100"]
    E --> P1["Publication: notifications"]
    E --> P2["Publication: loyalty"]
    E --> P3["Publication: reporting"]
    P1 --> D1["COMPLETED"]
    P2 --> D2["INCOMPLETE"]
    P3 --> D3["COMPLETED"]
~~~

This is **one business event**, yet there can be **three publications** corresponding to the three transactional listeners tracked by the registry. If `loyalty` is incomplete, you cannot conclude `notifications` and `reporting` also failed.

| Concept | Question Answered | Example |
| --- | --- | --- |
| Domain event | What happened in the business? | `OrderConfirmed(E-100)` |
| Application-designed `eventId` | Which logical event is this? | `E-100` |
| Publication | Which listener is this event delivered to? | `E-100 → LoyaltyListener` |
| Target identifier | How does the registry identify the target listener? | Infrastructure-managed listener identifier |
| Completion | Has the registry recorded successful processing at the target? | `LoyaltyListener` has no completion yet |
| `correlationId` | Which business flow does this event belong to? | `C-42` |

Several common points of confusion:

1. `eventId` in the record you write **is not** the publication record ID assigned by the registry.
2. A publication has **its own target**: the same event with a different listener has a different completion lifecycle.
3. An incomplete publication **does not automatically prove the listener never ran**. The listener may have performed its effect and then the JVM stopped before writing completion.
4. One consumer succeeding **does not** cause all publications of other consumers to be marked completed.

Thus, the proper operational question is not just "did event `E-100` fail?" but **"for which listener of event `E-100` has the publication not yet been recorded as completed by the registry?"**

## 3. Lifecycle of a Publication

A typical flow when using transactional listeners and a durable registry:

~~~mermaid
sequenceDiagram
    participant O as orders
    participant DB as Database
    participant R as Publication Registry
    participant N as notifications
    O->>DB: Update order status in T1
    O->>R: Publish and register publication in T1
    Note over O,R: Transaction T1 not yet committed
    O->>DB: COMMIT T1
    R-->>N: Deliver OrderConfirmed after commit
    N->>N: Execute side effects
    alt Listener succeeds
        N-->>R: Record completion
    else Listener fails / process stops
        Note over R,N: Publication may remain incomplete
    end
~~~

The diagram illustrates the **conceptual** mechanism; exact SQL flush timing, storage layout, and callbacks can vary by version, transaction manager, and registry implementation.

A prerequisite for publications surviving restarts is configuring an appropriate **durable registry backend**, such as JDBC or JPA, with records registered consistently with the source transaction. An in-memory-only registry **cannot** provide the same durability across process restarts.

### 3.1. Status Is Not Always a `status` Column

Depending on the implementation/version, publication status may be represented by:

- A record **lacking a completion timestamp**.
- A record still residing in an **incomplete store**.
- A completed record being marked, moved to a completed store, or deleted under a retention policy.

Therefore, never assume every backend has a table named `event_publication` with a column `status = 'FAILED'`. In practice, prefer the **public query API** provided by your Spring Modulith version; if operational SQL is needed, read the exact official schema of the running implementation and verify access permissions.

### 3.2. Incomplete ≠ Failed ≠ Pending

| Observation from Registry | What Can Be Inferred | What Cannot Yet Be Inferred |
| --- | --- | --- |
| Newly created incomplete publication | Completion has not been recorded yet | Whether the listener failed or simply hasn't run yet |
| Long-lived incomplete publication | Backlog exceeds expected duration | That the root cause is definitely a code bug |
| No incomplete publications left for listener | Registry no longer marks that delivery as incomplete | That external side effects executed exactly once |
| Many incomplete publications for same listener | Concentrated hotspot needing investigation | Whether all of them must be replayed immediately |

For example, publication `OrderConfirmed(E-100) → NotificationListener` has an age of 5 seconds. If the email gateway normally takes 10 seconds, it may be incomplete **without any error**. Conversely, a publication still incomplete after 30 minutes when the SLO requires 60 seconds is a signal to investigate.

**A query is only a snapshot at read time.** Immediately after querying, the listener may complete. Operational actions must tolerate concurrently changing data.

## 4. Prerequisites Before Querying

Before querying, verify that the system actually has the publication data you expect.

| Check | Why Does It Matter? |
| --- | --- |
| Using application events in Spring Modulith | Calling plain Spring `ApplicationEventPublisher` alone does not automatically provide a durable publication store |
| Appropriate transactional listeners exist | The registry tracks deliveries to listeners under supported transactional mechanisms, not necessarily every plain `@EventListener` |
| Publisher runs inside a valid transaction | Enables registering publications and committing source data per the designed mechanism |
| Registry backend configured | JDBC/JPA or another backend with durability and matching schema/beans |
| Consistent transaction manager and database | Avoids order commits without publications being registered as expected |
| Retention strategy defined | Know whether completed publications remain stored or are purged |
| Least-privilege query access | Records may contain payloads, user IDs, or sensitive data |

An application with only synchronous `@EventListener` handlers usually **does not** receive the same guarantees as transactional listeners with a publication registry. If delivery happened purely in memory, "seeing no incomplete entries" is not enough proof that the system never dropped a task.

Specifically, a **source rollback** before commit can roll back both the source changes and the publication records registered inside that transaction. In that case, you should not expect to find an incomplete publication for business data that never committed.

## 5. Two Query Paths: API and Database

There are two common approaches to finding incomplete publications:

1. **Spring Modulith Public API:** suitable when the application needs to query/inspect directly in Java and wants to minimize coupling to the storage schema.
2. **Read-only queries against the registry backend:** suitable for operations, dashboards, or database investigation, provided you use the exact running implementation and current schema.

**Prefer the public API** when possible. Interfaces, lookup methods, and time-filtering capabilities can differ across Spring Modulith versions. Do not write production code by guessing method names or treating a pseudo-code snippet as official API.

Queries typically aim to retrieve at least:

| Observed Attribute | Meaning |
| --- | --- |
| Publication identifier | Specific event-delivery record |
| Event type | Delivered business event |
| Target/listener identifier | Incomplete consumer |
| Publication/registration time | Baseline to compute publication age |
| Completion (if present) | Whether the publication has been recorded as completed |
| Controlled event metadata | `eventId`, `correlationId`, `orderId` for reconciliation |

**Do not assume** all metadata fields are indexed into SQL columns. Events may be serialized into an opaque payload, and some fields may only be readable by deserializing with the proper codec.

## 6. Querying in Java Without Locking Into a Schema

An operationally convenient design is placing a **read-only inspection port** in an infrastructure/operations module. A concrete adapter connects to the public registry API of the running version; business modules like `orders` need no dependency on registry details.

### 6.1. Defining Safe Observation Data

~~~java
// com/example/shop/operations/IncompletePublicationView.java
package com.example.shop.operations;

import java.time.Instant;

public record IncompletePublicationView(
        String publicationId,
        String eventType,
        String listenerTarget,
        Instant registeredAt,
        String eventId,
        String correlationId
) {}
~~~

This is an **application-defined DTO**, not a class provided by Spring Modulith. Fields `eventId` and `correlationId` may be absent if an older event lacks metadata or the query infrastructure cannot decode them; the adapter must then represent "unknown" under an explicit contract rather than fabricating fake IDs.

### 6.2. Port for Bounded Queries

~~~java
// com/example/shop/operations/IncompletePublicationReader.java
package com.example.shop.operations;

import java.time.Instant;
import java.util.List;

public interface IncompletePublicationReader {
    List<IncompletePublicationView> findRegisteredBefore(
            Instant cutoff, int limit);
}
~~~

Semantics of `findRegisteredBefore(cutoff, limit)`:

- Returns only **incomplete** publications.
- Fetches only publications registered before `cutoff`.
- Enforces a row limit to avoid unbounded scans under load.
- Does not mutate completion or trigger retries when merely inspecting status.

The real adapter can use the publication management API **provided by the deployed Spring Modulith version**, or a read-only repository against the chosen backend. If a specific API only allows fetching all records before filtering, account for that cost and do not expose it as a high-frequency polling endpoint when the registry is large.

### 6.3. Service for Aging and Grouping

~~~java
// com/example/shop/operations/PublicationHealthService.java
package com.example.shop.operations;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class PublicationHealthService {
    private final IncompletePublicationReader reader;
    private final Clock clock;

    public PublicationHealthService(
            IncompletePublicationReader reader, Clock clock) {
        this.reader = reader;
        this.clock = clock;
    }

    public List<IncompletePublicationView> findStale(
            Duration threshold, int limit) {
        if (threshold.isNegative() || threshold.isZero()) {
            throw new IllegalArgumentException(
                    "threshold must be positive");
        }
        if (limit < 1 || limit > 500) {
            throw new IllegalArgumentException("limit out of range");
        }

        Instant cutoff = clock.instant().minus(threshold);
        return reader.findRegisteredBefore(cutoff, limit);
    }
}
~~~

**Limitation of the example:** no implementation is provided for `IncompletePublicationReader` because how publications are accessed depends on the **Spring Modulith version, persistence module, and schema** of the deployed system. This is a port that can run and be tested independently once you supply an adapter, not a claim that `IncompletePublicationReader` is a framework API.

A "stale" threshold such as **2 minutes** must come from SLOs and task characteristics. A reporting listener taking 10 minutes might still be running legitimately; conversely, an email task with a 30-second deadline needs earlier alerting.

## 7. SQL Queries: Rely Only on a Verified Schema

In operations, responders sometimes have database read access without calling a Java API directly. A safe pattern is creating a **read-only view** controlled by the operations team, mapping data from the actual registry table to stable column names.

**Conceptual SQL** example, assuming you created a view named `ops.incomplete_publication_view` with matching columns:

~~~sql
-- Illustrative read-only query on an APPLICATION-DEFINED VIEW.
-- NOT a default Spring Modulith table/schema name.
SELECT
    publication_id,
    event_type,
    listener_target,
    registered_at
FROM ops.incomplete_publication_view
WHERE completed_at IS NULL
  AND registered_at < :cutoff
ORDER BY registered_at ASC
LIMIT :max_rows;
~~~

Implementation steps:

1. **Confirm the actual backend:** JDBC, JPA, or another implementation; inspect the schema/definition matching your running version.
2. **Verify completion representation:** some backends store a completion timestamp, while others separate completed/incomplete or purge records.
3. **Map via a dedicated view:** column names like `registered_at` and `listener_target` in the example are **application-chosen names**, not framework database API guarantees.
4. **Use read-only privileges and bound results.** Avoid querying full serialized event payloads in public endpoints or dashboards.
5. **Use bind parameters (`:cutoff`, `:max_rows`)** to prevent SQL injection and make thresholds easy to tune.
6. **Retest queries when upgrading Spring Modulith.** Schema changes or completed-storage strategy changes may require updating views/adapters.

To aggregate publication counts per listener, you can query the same view:

~~~sql
SELECT
    listener_target,
    COUNT(*) AS incomplete_count,
    MIN(registered_at) AS oldest_registered_at
FROM ops.incomplete_publication_view
WHERE completed_at IS NULL
GROUP BY listener_target
ORDER BY incomplete_count DESC;
~~~

This query provides an overview; it does not tell **why** a listener remains incomplete. You must correlate with logs, deployments, executor health, and dependent systems.

### 7.1. When Completed Records Are Deleted from the Table

If the implementation only keeps incomplete publications, remaining rows **are already incomplete**; a `completed_at IS NULL` condition may not exist or make sense. Similarly, if data has been archived, querying the active table does not show full history.

**Do not blindly copy illustrative SQL onto real tables.** Read the schema of your configured backend, build a compatible adapter/view, and only then wire dashboards or operational scripts.

## 8. Publication Age vs. Commit Time

An intuitive metric is:

\[
\mathrm{age} = \mathrm{now} - \mathrm{registeredAt}
\]

If the registry records publication registration **inside the source transaction**, `registeredAt` can be **earlier** than the actual commit timestamp. Thus publication age measures **roughly how long it has been unfinished since registration**, which does not necessarily equal exact `commit-to-completion latency`.

Suppose:

~~~text
14:00:00  publisher publishes OrderConfirmed (publication registered)
14:00:04  source transaction commits
14:00:05  listener starts
14:00:08  listener finishes
~~~

At `14:00:07`, the publication may have **age ≈ 7 seconds**, whereas time since commit is only about **3 seconds**. This matters when setting SLOs measured from source commit time.

Distinguish clearly:

| Quantity | Meaning | Used For |
| --- | --- | --- |
| Publication age | Now minus registration timestamp | Backlog alerts, investigating prolonged non-completion |
| Queue wait | Listener start minus time eligible to execute | Detecting executor/backpressure bottlenecks |
| Listener duration | From listener start to end of an attempt | Spotting slow logic and network timeouts |
| Commit-to-effect latency | Successful side effect minus source commit | Measuring business SLOs |
| Recovery lag | Time from being deemed recoverable to completion | Measuring retry/runbook effectiveness |

These timestamps can only be computed accurately if the system is instrumented accordingly. Do not treat `occurredAt` in the payload as `committedAt` automatically, and do not assume the registry contains every timestamp across all backends.

## 9. Determining When a Publication Is "Overdue"

Do not alert whenever `incomplete_count > 0`. A healthy running listener can still have unrecorded completions in flight. Instead, define **thresholds by task type**:

| Listener | Illustrative Expectation | Suggested Observability Policy |
| --- | --- | --- |
| `notifications` | Email finishes within 30 seconds | Alert when exceeding email operational threshold |
| `reporting` | Projection updates within 2 minutes | Track backlog count and max age |
| `loyalty` | Reward points may lag 1 minute | Alert on overdue publications |
| `analytics` batch | Allowed multi-minute processing | Higher threshold; measure throughput and backlog |

**These numbers are examples only**, not built-in Spring Modulith standards. Real thresholds must rest on business SLOs and observed registry-write/commit/executor latencies.

Monitor these together:

- Count of incomplete publications per listener.
- Age of the oldest incomplete publication.
- Rate of incomplete growth/drain over a time window.
- Count of completed publications per time interval.
- Listener error count, executor rejections, and recovery attempts.

A steadily growing backlog can indicate **event arrival rate exceeding processing capacity**, rather than a single exception on one event. If a listener handles 10 events per second but receives 15, publication age rises even with zero code bugs.

Do not attach `eventId` or `correlationId` (per-event UUIDs) as metric labels: cardinality explodes. Use `listenerTarget`, `eventType`, `status`, and `errorCategory` as bounded-cardinality labels; keep specific IDs in logs/traces and protected query views.

## 10. An Incomplete Publication Is Not Necessarily a Failure

To interpret correctly, form a **cause hypothesis** and verify with evidence:

| Symptom | Possibility | How to Check |
| --- | --- | --- |
| Newly created incomplete publication | Listener queued in executor / actively running | Queue depth, active threads, listener start logs |
| Old publication with no start log | JVM stopped before dispatch; executor rejection; startup not recovered | Startup logs, executor metrics, recovery configuration |
| Listener start log and exception present | Error in listener, dependency, or data | Stack trace with event/listener, downstream health |
| Log says "email sent" yet still incomplete | Process died before completion or completion write failed | Check delivery/idempotency status and registry logs |
| Multiple publications with same deserialization error | Schema/event type changed after deploy | Compare producer/consumer versions and serializer |
| One listener has many old publications, others normal | Hotspot at that specific consumer | Pool, locks, circuit breaker, per-listener config |
| Incomplete entry disappeared on re-read | Listener just finished, recovery handled it, or data purged | Cross-check completed history and logs if available |

**Do not infer "listener has not run" solely because the publication is incomplete.** Remember the hardest case: an external side effect succeeded, yet completion was not recorded in time. This is why recovery needs **idempotency**, not just a "call again" action.

## 11. Step-by-Step Operational Investigation Workflow

An investigation workflow can be structured as follows:

~~~mermaid
flowchart TD
    Q["Query incomplete publications by age"] --> S{"Exceeds expected threshold?"}
    S -->|"No"| M["Monitor; avoid retrying while running"]
    S -->|"Yes"| T["Identify target listener + event"]
    T --> L{"Listener log / exception exists?"}
    L -->|"Yes"| E["Classify error: transient or permanent"]
    L -->|"No"| X["Check executor, restarts, recovery"]
    E --> C{"Could side effect have occurred?"}
    X --> C
    C -->|"Yes or unsure"| I["Reconcile + verify idempotency"]
    C -->|"Definitely not"| I
    I --> R["Controlled recovery/resubmit"]
    R --> V["Re-query + verify business effect"]
~~~

**Step 1 — Narrow scope.** Filter overdue publications by listener and event type. Do not dump millions of rows with serialized payloads.

**Step 2 — Verify the source fact.** For `OrderConfirmed`, check that the order committed in the expected state. If the source rolled back, revisit assumptions about publications sharing the source transaction.

**Step 3 — Identify target listener.** The same event may be completed at `reporting` while still pending at `notifications`. Never replay the entire order-confirmation command to "fix notification."

**Step 4 — Find trails.** Use `eventId`, `correlationId`, `orderId`, target listener, and time window to locate logs/traces. If the event is serialized as a payload, use a safe/authorized deserialization path; do not dump sensitive data into logs arbitrarily.

**Step 5 — Classify the failure.** Network timeouts are recoverable. Invalid JSON schemas, removed enums, missing required fields, or permanent business-logic bugs require code fixes/migrations or manual investigation before retrying.

**Step 6 — Choose action.** Wait for an active listener to finish, scale processing capacity, fix downstream dependencies, use the version-matched resubmit API, or escalate to manual intervention.

**Step 7 — Reconcile completion.** After recovery, verify both publication completion and the **actual business effect**. Seeing the publication disappear is not enough to conclude the email reached the customer's inbox.

## 12. Distinguishing Publication Resubmit from Publishing a New Event

A very dangerous mistake is handling an incomplete publication by invoking the business command again. For example:

~~~text
T1: orders confirms order, emits OrderConfirmed(E1)
T1: commits successfully
notifications: fails processing E1, publication incomplete

Wrong: call confirmOrder() again to try producing OrderConfirmed(E2)
Right: recover the publication targeting NotificationListener for E1
~~~

Why?

- `OrderConfirmed(E1)` expresses a fact that already happened. An event-delivery failure **does not make that fact happen a second time**.
- Re-calling the command may emit nothing because the order is already confirmed, or emit a semantically wrong new event if code lacks idempotency.
- Resubmitting **the same logical publication/event** preserves recovery state and avoids needlessly re-triggering consumers that already succeeded.
- Even when only resubmitting the old event, if the listener already performed its side effect before completion failed, it still must deduplicate.

Spring Modulith provides mechanisms to manage/recover publications, yet **API names, resubmit scopes, and automatic vs. manual policies depend on version/configuration**. When implementing, follow the exact documentation and API contract of your running version; never write raw SQL `UPDATE completed_at = NOW()` to "fix status."

**Manually marking completed does not execute the side effect.** It only alters metadata and can hide unfinished tasks. Likewise, deleting incomplete publications destroys evidence and recovery paths; never delete rows just to make a dashboard "green."

## 13. Idempotency and Multiple Completion Attempts

The registry helps track event delivery, yet does not establish **end-to-end exactly-once** guarantees for every side effect.

Typical scenario:

~~~mermaid
sequenceDiagram
    participant R as Registry
    participant N as NotificationListener
    participant G as Email Gateway
    R-->>N: OrderConfirmed(E1)
    N->>G: Send email (idempotency key K1)
    G-->>N: Accepted / succeeded
    Note over N,R: JVM stops before completion is written
    R-->>N: Resubmit OrderConfirmed(E1)
    N->>G: Send with SAME key K1
    G-->>N: Return previously processed result
    N-->>R: Completion
~~~

If the gateway supports an idempotency key, preserve the same key across attempts. Otherwise, use a notification status/outbox table, unique constraints, and reconciliation; still, "sending exactly one email" against an external gateway lacking idempotency must account for the limits of distributed transactions.

| Effect | Suggested Idempotency Key | Note |
| --- | --- | --- |
| One confirmation email per order | `(orderId, notificationType)` | If legitimate resends are allowed, another key is needed |
| One event application to a projection | `(eventId, projectionName)` | Persist marker and update projection in the same transaction |
| One reward bonus per order | `(orderId, rewardType)` | Depends on reward policy |
| Execute one external command | `commandId` or stable business idempotency key | Receiver must honor the same key on retries |

`correlationId` is not a default deduplication key: one workflow can legitimately have multiple events sharing the same correlation ID.

## 14. Reading Data While Recovery Is Running

The publication registry is **concurrently mutating** data. This can happen:

1. One process is currently running the listener.
2. A dashboard query sees the publication as incomplete.
3. A recovery job concurrently picks the same publication to resubmit.
4. Two attempts may execute close together without an appropriate claim/lock mechanism.

Therefore:

- Do not resubmit every incomplete record the instant it appears in a query, especially very fresh publications.
- Establish a **minimum age** rule or stalled-attempt detection and an explicit recovery policy.
- If multiple application instances share the registry, ensure selecting/claiming publications is concurrency-safe under the active implementation; never assume a read API acts as a lock.
- Listeners must remain idempotent because locks/leases cannot eliminate every crash right after a side effect.
- Log who triggered recovery, under what criteria, the result, and the timestamp; avoid manual interventions colliding unknowingly with automated jobs.
- Avoid long-running read transactions on registry tables under load, especially full-table scans and large payload serialization.

**Querying is observation, not claiming.** Reading an incomplete publication does not grant exclusive ownership to the reader. Use the framework's recovery mechanism or application-level coordination with explicit concurrency guarantees.

## 15. Security, Retention, and Version Compatibility

### 15.1. Payloads May Contain Sensitive Information

Publications may store serialized events. Even though events should carry minimal data, they can still contain `customerId`, `orderId`, or sensitive business fields. Accordingly:

- Grant registry read access only to authorized operational roles.
- Separate overview views (counts, ages, listeners) from detailed payload inspection paths.
- Never dump full event payloads into logs/metrics or forward them to dashboards lacking access control.
- Filter or mask fields when exporting reports and comply with organizational data-retention policies.

### 15.2. Retention of Completed and Incomplete Records

Implementations may purge or move completed publications according to configuration. That does not mean events were lost; the registry **is not necessarily a full audit log**. For incomplete publications, premature deletion destroys the chance of recovery.

Organizations should specify:

1. How long are completed publications kept to aid investigations?
2. Above what threshold are incomplete publications alerted on or escalated to manual handling?
3. After confirming a permanent error, who has authority to close the incident and track the outcome?
4. Where is reconciliation evidence (IDs, target, error class, recovery action) stored?

Never tweak retention policies arbitrarily just to shrink table size. The registry holds **work needing completion**; improper cleanup can drop business tasks.

### 15.3. Upgrading Spring Modulith and Renaming Listeners

Publications typically store target listener identifiers so recipients can be resolved on resubmission. If you refactor beans, method/package names, event types, or serialization configuration, an old publication may **no longer map to the new listener**.

Before deploying contract changes:

- Inspect existing incomplete publications and affected event types.
- Verify old event records deserialize under the new code.
- Verify old target identifiers still resolve or have a migration/compatibility path.
- Plan how to drain or migrate pending publications from the previous version rather than losing track via renames.
- Check dashboard adapters/SQL when changing registry implementations or schemas.

## 16. Testing Incomplete Publication Queries

To test this topic properly, merely asserting that a listener was invoked is insufficient. You must **verify the registry reflects incomplete and completed states** per listener.

### 16.1. Test Matrix

| Scenario | Expected Result |
| --- | --- |
| Event published in transaction and committed; listener succeeds | Listener's publication is recorded as completed |
| Source transaction rolls back before commit | No committed publication exists to recover for that source change |
| Listener A succeeds, B throws exception | A completes; B remains incomplete under the active registry mechanism |
| Listener suffers transient network failure | B stays incomplete and can be reprocessed after the issue is fixed |
| Listener executed side effect but completion was not written | Recovery causes no duplicate effects thanks to idempotency |
| Multiple publications created for same target | Query distinguishes by publication/event and age |
| Brand-new publication just registered | Not treated as failed before exceeding threshold |
| Event deserialization fails after upgrade | Query still surfaces backlog; compatibility handled before resubmit |
| Two instances run recovery simultaneously | No duplicate side effects; proper claim/lock mechanism |
| Backend purges completed records | Dashboard does not equate "no completed row visible" with "never processed" |

### 16.2. Unit Test for Age-Filtering Logic

JUnit 5 + Mockito + AssertJ example testing the observation service without connecting to a real registry:

~~~java
package com.example.shop.operations;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;

class PublicationHealthServiceTest {

    @Test
    void selectsOnlyPublicationsOlderThanThreshold() {
        var reader = mock(IncompletePublicationReader.class);
        var clock = Clock.fixed(
                Instant.parse("2026-02-01T12:00:00Z"),
                ZoneOffset.UTC);
        var service = new PublicationHealthService(reader, clock);
        var cutoff = Instant.parse("2026-02-01T11:58:00Z");
        var older = new IncompletePublicationView(
                "P1", "OrderConfirmed", "notifications",
                Instant.parse("2026-02-01T11:55:00Z"), "E1", "C1");

        when(reader.findRegisteredBefore(cutoff, 50))
                .thenReturn(List.of(older));

        var results = service.findStale(Duration.ofMinutes(2), 50);

        assertThat(results).containsExactly(older);
        verify(reader).findRegisteredBefore(cutoff, 50);
    }
}
~~~

This test only proves **the application logic selecting cutoff/limit**. It does not prove the adapter returns actual incomplete publications from Spring Modulith. An integration test is needed for the real query path.

### 16.3. Integration Test with a Real Publication Registry

A trustworthy integration test should:

1. Bootstrap a Spring context with a transaction manager, durable registry backend, table schema, and configured listeners.
2. Emit `OrderConfirmed` from a source transaction that **genuinely commits**.
3. Let `NotificationListener` succeed and make `LoyaltyListener` intentionally fail on the first run.
4. Wait asynchronously with a timeout; query the registry/adapter under steady conditions.
5. Confirm `LoyaltyListener`'s publication remains incomplete while `NotificationListener`'s is recorded completed per the implementation.
6. Fix the failure and trigger the active version's recovery mechanism; confirm the publication records completion.
7. Verify the points ledger and notifications are not duplicated if the same event is redelivered.

**Note:** `@Transactional` test methods roll back at the end by default, which can prevent `AFTER_COMMIT` callbacks from running. Structure the test so the source transaction genuinely commits; use polling/assertions with a timeout instead of arbitrary `Thread.sleep`. If the registry purges completed entries, assert against the backend contract rather than assuming all completed rows stay in the same table.

## 17. Operations Checklist

Before concluding a publication needs reprocessing, verify:

- [ ] Which Event Publication Registry backend is in use, and is it durably configured?
- [ ] Which **event** and **target listener** does this publication belong to?
- [ ] Has the publication age exceeded a reasonable threshold for that listener?
- [ ] Is the listener running, queued, holding a lock, or throwing an exception?
- [ ] Did the source transaction commit, and is the event payload still readable?
- [ ] Could the side effect have already executed before completion was lost?
- [ ] Does the consumer have an appropriate idempotency key / unique constraint?
- [ ] Does the new application version still match the old event type and target listener?
- [ ] Is resubmission done via a verified framework API/capability rather than manually editing SQL status?
- [ ] After recovery, are **both completion and actual business effects** verified?

This checklist aims to prevent two opposite mistakes: **ignoring backlogged publications** and **retrying too early causing duplicate execution of the same effect**.

## 18. Practice Exercise: Investigating an Incomplete Listener

Build a Spring Modulith application with modules `orders`, `notifications`, and `loyalty`. `orders` emits `OrderConfirmed(eventId, correlationId, orderId, occurredAt)` inside a transaction. The other two modules use `@ApplicationModuleListener`.

Scenario: on the first run, `notifications` sends successfully; `loyalty` hits a database error and fails to record points. The order committed.

Practice requirements:

1. Configure a durable Event Publication Registry suitable for the application's database.
2. Design DTO `IncompletePublicationView` containing publication ID, target listener, event type, and registration time; keep sensitive payloads out of observation APIs.
3. Write an adapter reading incomplete entries via a **verified API or actual schema**. Add a result limit and age filter.
4. Query and prove that `loyalty`'s publication remains incomplete while `notifications` has completed.
5. Simulate an application restart and verify the incomplete record persists for recovery.
6. Fix the `loyalty` error and trigger the resubmission mechanism suited to your version. Do not re-call `orders.confirm(...)`.
7. Re-run the query, check completion, and verify points are not awarded twice when the event is redelivered.
8. Design alerts based on `incomplete_count`, `oldest_age`, and listener target; explain why `incomplete_count > 0` does not necessarily mean an error.
9. Simulate refactoring a listener name or event structure to recognize compatibility risks with older publications.

**Self-Assessment Questions:**

- How many publications correspond to one `OrderConfirmed` with two transactional listeners?
- Why does incomplete status not prove the listener never ran?
- Can you query a table named `event_publication` directly on every Spring Modulith backend?
- Does age calculated from registration time always equal latency from commit?
- When a listener fails, why should you not re-call the order-confirmation command to emit a new event?
- Why is idempotency still required even when using the registry and recovery?
- Does querying incomplete records automatically lock them to prevent two instances from resubmitting simultaneously?

## 19. Remember

**Querying incomplete publications** is a way to inspect **application event delivery status per listener**, rather than looking up a single global success flag on a domain event. In Spring Modulith, a durable registry helps detect publications not yet recorded as completed after the source transaction commits and supports investigation/recovery; however, **incomplete only indicates missing completion**—it neither diagnoses the cause nor guarantees the side effect never happened.

Prefer the public API of your running Spring Modulith version, or a backend-verified adapter/read-only view. Filter by listener, event type, and age; combine logs, traces, executors, transactions, retries, idempotency, and SLOs. Recovery must target the exact publication rather than emitting fake business events or hand-updating completion just to silence alerts. **Accurate observation, accurate investigation, and safe resubmission** are the three steps that let application events reduce coupling while operating reliably.

**Official References:**

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Modulith — API Documentation](https://docs.spring.io/spring-modulith/docs/current/api/)
