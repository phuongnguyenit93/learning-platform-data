# Incremental Migration and Compatibility Control

> **Chapter:** Existing Code  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understanding the properties that determine whether source code is reliable, understandable, and easy to change.

A system that has operated for many years usually cannot be replaced all at once. It carries live data, legacy clients, integrated services, operational procedures, and behaviors that documentation may not fully capture. Writing a new system can be easier than safely replacing the old one, because **during the transition, both versions may have to coexist**.

For example, a team wants to migrate payment gateways from an old provider to a new provider. Switching everything in one cutover risks configuration errors, transaction-state differences, or an incompatible callback affecting every customer. Switching partially without idempotency controls can send the same request to both providers and cause double charges. Deploying a new schema first when the old application does not understand new columns or statuses can leave rollback unable to read persisted data.

**Incremental migration** breaks a large change into small steps that can be deployed, observed, and verified. **Compatibility control** ensures old and new components keep collaborating properly during the transition while preserving a path to roll back or roll forward when a step falls short.

In the **CODE_QUALITY_FUNDAMENTALS** module, this topic connects directly to reliability, changeability, and dependency structure in existing code. The goal is not merely building a new architecture; it is changing a system serving live users while keeping behavior and data under control.

After this lesson, you will be able to:

- Break a large migration into steps with clear boundaries and completion criteria.
- Identify contracts needing compatibility across callers, APIs, schemas, events, and dependencies.
- Use adapters, facades, or seams to route a portion of traffic to a new implementation.
- Safely apply the expand, data-migrate, switch-reads, and contract schema sequence.
- Choose rollout, observability, and rollback strategies aligned with system side effects.
- Design tests for the period where two versions coexist.
- Recognize risks such as dual-write, retries, data drift, legacy clients, and irreversible migrations.

## 1. Why Incremental Migration Is Usually Safer Than a Big-Bang Replacement

A big-bang migration typically has these traits:

- Many components change at the same time.
- Root causes are hard to isolate when failures occur.
- Testing full integration demands large environments and production-like data.
- Deployment ties to a high-pressure cutover event.
- Rollback can be hard if schemas or data changed in ways the old version cannot read.

Incremental migration divides a system along **boundaries of independent replaceability**. The team can migrate one flow, one customer cohort, or one data category first, observe outcomes, and then expand.

| Approach | Characteristics | Risks to Manage |
| --- | --- | --- |
| Big-bang | Switch everything simultaneously | Large blast radius, hard rollback, many concurrent changes |
| Incremental | Migrate step by step or by functional group | Two versions coexisting, requires compatibility contracts |
| Strangler pattern | Shift flows gradually across a routing boundary | Routing, shared data, and old/new ownership |
| Branch by abstraction | Build a stable abstraction then swap implementation behind it | Wrong abstraction or prolonged transition state |
| Expand-contract | Expand schema/API first, migrate callers, then drop old parts | Deployment ordering and backward/forward compatibility |

No single technique fits every migration. Choose based on **business boundaries, data separability, caller count, availability needs, and recoverability**.

### 1.1. Incremental Migration Does Not Mean Keeping Two Systems Forever

The transition may require two implementations, two schemas, or two API shapes. Yet every temporary element must have:

- A reason for existing.
- An owner.
- A usage scope.
- A way to measure migration progress.
- Completion and removal criteria.

Without exit criteria, legacy adapters, feature flags, and compatibility logic can become permanent system complexity.

## 2. Start with a Map of Contracts and Dependencies

Before swapping implementations, identify **who depends on which behavior**.

For a payment gateway, stakeholders can include:

| Component | Contract to Understand |
| --- | --- |
| Checkout API | How payment requests are created, validated, and status-reported |
| Payment service | Semantics of authorize, capture, refund, and intermediate states |
| Legacy provider | Transaction IDs, timeouts, callbacks, retries, and errors |
| New provider | Differences in identifiers, statuses, callback signatures, and limits |
| Order service | When an order is considered paid |
| Reconciliation job | How transactions without final responses are reconciled |
| Customer notifications | When notifications are sent and how duplicates are avoided |
| Reporting/accounting | Semantics and authoritative source of amounts, fees, and statuses |

A simple dependency diagram:

```mermaid
flowchart LR
    C["Checkout"] --> P["Payment facade"]
    P --> L["Legacy gateway"]
    P --> N["New gateway"]
    L --> O["Order / payment state"]
    N --> O
    L --> R["Reconciliation"]
    N --> R
    O --> E["Events / notifications"]
```

This diagram is only conceptual. In a real system, verify who actually writes state, where callbacks enter, and which providers reconciliation queries.

### 2.1. Document Observable Contracts Explicitly

For each boundary, record:

- Valid inputs, units, and identifiers.
- Success, decline, and unknown outcomes.
- Error types, timeouts, and retry rules.
- Side effects, execution order, and occurrence counts.
- Idempotency and keys used to detect repeated requests.
- Data formats, versions, and compatibility rules.
- Final data ownership and reconciliation procedures.

Do not record only method signatures. Two APIs both exposing `charge(amount)` can have very different contracts: one returns after capture completes, while the other merely acknowledges receipt and sends a callback later.

### 2.2. Classify What Must Be Kept, What May Change, and What Is Unclear

| Category | Example |
| --- | --- |
| Must preserve | A single payment ID must not produce two captures for the same request |
| Intentionally changed | Provider reference has a different format |
| Needs adapter translation | New provider's `AUTHORIZED` status maps to the matching domain status |
| Unclear — needs verification | Whether timeouts can occur after the provider already deducted funds |
| Out of scope | Checkout UI changes unless needed for provider migration |

An unresolved question around payments, data, or permissions must not be papered over with assumptions in code. Confirm contracts before shifting live traffic.

## 3. Choose a Seam to Separate Old and New Systems

A *seam* is a boundary allowing part of an implementation to change without editing every caller. In Java, a seam is typically an interface, facade, adapter, or routing point.

For example, callers know only the domain contract:

```java
// PaymentGateway.java
public interface PaymentGateway {
    PaymentResult authorize(PaymentCommand command);
}
```

```java
// PaymentCommand.java
public record PaymentCommand(
        String paymentId,
        long amountMinor,
        String currency,
        String accountId) {
}
```

```java
// PaymentResult.java
public record PaymentResult(
        String providerReference,
        PaymentStatus status) {
}
```

```java
// PaymentStatus.java
public enum PaymentStatus {
    APPROVED,
    DECLINED,
    PENDING
}
```

These types are an illustrative internal contract. `amountMinor` represents the currency's minor unit (such as cents for certain currencies), avoiding the assumption that every currency has two decimal places. Real applications must define exact precision per currency.

### 3.1. Adapters Translate Domain Contracts to Provider APIs

There can be two implementations:

```java
// LegacyPaymentGateway.java — illustrative
public final class LegacyPaymentGateway implements PaymentGateway {
    private final LegacyPaymentClient client;

    public LegacyPaymentGateway(LegacyPaymentClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult authorize(PaymentCommand command) {
        LegacyChargeResponse response = client.authorize(
                command.paymentId(),
                command.amountMinor(),
                command.currency());

        return LegacyPaymentMapper.toDomain(response);
    }
}
```

```java
// NewPaymentGateway.java — illustrative
public final class NewPaymentGateway implements PaymentGateway {
    private final NewProcessorClient client;

    public NewPaymentGateway(NewProcessorClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult authorize(PaymentCommand command) {
        NewAuthorizationResponse response = client.createAuthorization(
                command.paymentId(),
                command.amountMinor(),
                command.currency(),
                command.accountId());

        return NewPaymentMapper.toDomain(response);
    }
}
```

`LegacyPaymentClient`, `NewProcessorClient`, their responses, and mappers are hypothetical SDK types not defined in this snippet. Both adapters must translate errors, statuses, identifiers, and units into the domain contract; SDK types should not leak across the codebase.

### 3.2. Why Not Call the New Provider Directly from Every Caller?

If checkout, batch jobs, refunds, and reconciliation all know the provider API directly, migration requires editing many places. Later, any provider change ripples through the whole system again.

A stable seam lets you:

- Keep callers depending on the internal contract.
- Centralize data and error translation inside adapters.
- Route by cohort or feature flag.
- Test both implementations against the same contract suite.
- Remove the old implementation once all callers and related data migrate.

Do not create interfaces merely to add extra classes. A seam is valuable when it expresses **a truly stable contract** and separates implementations with independent reasons to change.

## 4. Branch by Abstraction: Swap Implementations Behind a Contract

A common strategy:

1. Build an abstraction around the existing capability.
2. Migrate callers to the abstraction while still using the old implementation.
3. Write contract tests for the abstraction.
4. Build the new implementation and verify it independently.
5. Route a slice of traffic to the new implementation.
6. Shift remaining traffic once evidence supports it.
7. Remove the old implementation and forwarding code.

```mermaid
flowchart TD
    A["Callers invoke LegacyClient directly"] --> B["Create PaymentGateway abstraction"]
    B --> C["Callers use PaymentGateway"]
    C --> D["LegacyPaymentGateway is default implementation"]
    D --> E["Add NewPaymentGateway"]
    E --> F["Controlled routing"]
    F --> G["Shift all eligible traffic"]
    G --> H["Remove legacy adapter and client"]
```

The benefit is changing callers first, then swapping implementations in a separate step. However, if the abstraction poorly reflects the domain, the team may have to revise the interface repeatedly or stuff provider-specific parameters into it.

### 4.1. Do Not Let the Internal Contract Mirror One SDK

Bad example:

```java
public interface PaymentGateway {
    NewProcessorResponse createAuthorization(
            NewProcessorRequest request);
}
```

This interface merely wraps the new provider's type names. Callers stay coupled to one specific vendor, making future provider switches hard.

A domain contract should express concepts the application needs, such as `authorize(PaymentCommand)` and `PaymentResult`, while adapters handle translation.

### 4.2. Preserve Compatibility While Migrating Callers

If some modules cannot migrate right away, keep a compatibility facade or adapter. Explicitly document:

- Which callers still use the old API.
- Until when the old API remains supported.
- Which behaviors must match between old and new paths.
- How remaining callers are measured.
- Criteria for removing the old API.

Never let a compatibility facade live indefinitely without an owner or retirement plan.

## 5. Strangler Pattern: Replace Incrementally by Business Flow

The *strangler pattern* places a boundary in front of the old system. Requests pass through this boundary and route to either old or new components. Over time, individual flows shift to the new implementation as the old part shrinks.

For example, a monolithic order application has flows for:

- Viewing order history.
- Creating new orders.
- Canceling orders.
- Processing refunds.

The team might migrate order creation first, leave history reads on the old system, and migrate cancellations and refunds once state contracts are verified.

```mermaid
flowchart LR
    U["Client"] --> R["Routing facade"]
    R -->|Unmigrated flow| L["Legacy application"]
    R -->|Migrated flow| N["New service"]
    L --> D["Data / integration"]
    N --> D
```

During the transition, both sides may share a database or integrate via APIs/events. This is usually the hardest part: **routing requests is easier than keeping data and state consistent**.

### 5.1. Migrate by Capability or Cohort

You can migrate by:

- A clearly bounded capability.
- A transaction or product type.
- A selected tenant/customer cohort.
- A region or account group.
- Read flows first, then write flows.

Do not pick a cohort solely because routing is easy. Ensure the chosen cohort can be operated independently, supported, and reconciled on failure.

### 5.2. Routing Must Be Sticky and Explainable

If a payment ID goes to the old provider on the first attempt yet retries route to the new provider, the same transaction can exist in two places. Routing for side-effecting operations needs deterministic stickiness, such as persisting the selected provider alongside the payment ID or account.

Never use per-request random routing for payment commands, data writes, or refunds. Rollout percentages should become deterministic decisions keyed on stable identifiers and persisted/governed when necessary.

## 6. Java Example: Controlled Routing via Facade

A facade can select an implementation based on a routing policy:

```java
// PaymentRoutePolicy.java
public interface PaymentRoutePolicy {
    boolean useNewGateway(PaymentCommand command);
}
```

```java
// SwitchingPaymentGateway.java
import java.util.Objects;

public final class SwitchingPaymentGateway implements PaymentGateway {
    private final PaymentGateway legacyGateway;
    private final PaymentGateway newGateway;
    private final PaymentRoutePolicy routePolicy;

    public SwitchingPaymentGateway(
            PaymentGateway legacyGateway,
            PaymentGateway newGateway,
            PaymentRoutePolicy routePolicy) {
        this.legacyGateway = Objects.requireNonNull(legacyGateway);
        this.newGateway = Objects.requireNonNull(newGateway);
        this.routePolicy = Objects.requireNonNull(routePolicy);
    }

    @Override
    public PaymentResult authorize(PaymentCommand command) {
        Objects.requireNonNull(command, "command");

        if (routePolicy.useNewGateway(command)) {
            return newGateway.authorize(command);
        }
        return legacyGateway.authorize(command);
    }
}
```

This snippet illustrates routing one request to **one** gateway based on policy. It does not by itself ensure route stability across retries; the `PaymentRoutePolicy` implementation must use an appropriate key and/or persisted routing decision. In a real system, check whether the payment ID already has an assigned provider so all subsequent retries use that same provider.

### 6.1. Tests Ensuring Each Request Takes Only One Path

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class SwitchingPaymentGatewayTest {
    @Test
    void routesToNewGatewayWhenPolicySelectsNew() {
        PaymentGateway legacy = mock(PaymentGateway.class);
        PaymentGateway newer = mock(PaymentGateway.class);
        PaymentCommand command =
                new PaymentCommand("PAY-1", 12500L, "USD", "ACCT-1");
        PaymentResult expected =
                new PaymentResult("NEW-REF-1", PaymentStatus.APPROVED);
        PaymentRoutePolicy policy = ignored -> true;
        when(newer.authorize(command)).thenReturn(expected);

        SwitchingPaymentGateway gateway =
                new SwitchingPaymentGateway(legacy, newer, policy);

        assertEquals(expected, gateway.authorize(command));
        verify(newer).authorize(command);
        verify(legacy, never()).authorize(command);
    }

    @Test
    void doesNotSilentlyFallbackAfterNewGatewayFails() {
        PaymentGateway legacy = mock(PaymentGateway.class);
        PaymentGateway newer = mock(PaymentGateway.class);
        PaymentCommand command =
                new PaymentCommand("PAY-2", 12500L, "USD", "ACCT-1");
        PaymentRoutePolicy policy = ignored -> true;
        when(newer.authorize(command))
                .thenThrow(new PaymentGatewayException("Timeout"));

        SwitchingPaymentGateway gateway =
                new SwitchingPaymentGateway(legacy, newer, policy);

        assertThrows(PaymentGatewayException.class,
                () -> gateway.authorize(command));
        verify(legacy, never()).authorize(command);
    }
}
```

`PaymentGatewayException` is a hypothetical domain exception type. The example uses Mockito to illustrate routing verification; if the project does not use Mockito, write a fake gateway recording invocations.

The second test deliberately ensures the facade does not automatically retry against the old gateway after the new gateway times out. **A timeout does not prove the provider did not process the request.** Automatic fallback could create a second transaction. Handling unknown states must rely on idempotency, status lookup, and reconciliation.

## 7. Control API Compatibility When Two Versions Coexist

A system may have a new producer and old consumers, or vice versa. Evaluate compatibility across dimensions:

- **Backward compatibility:** the new version still supports old callers/data.
- **Forward compatibility:** current consumers can handle new data or producers within committed bounds.
- **Source/binary compatibility:** old Java callers still compile and link.
- **Behavioral compatibility:** identical requests preserve contracted outcomes, errors, and side effects.

| API Change | Compatibility Risk | Usually Safer Approach |
| --- | --- | --- |
| Adding optional response field | Old consumers may reject unknown fields if strict parsers | Verify tolerant-reader behavior and contract tests |
| Adding required request field | Old producers/clients do not send it | Make optional/default first, migrate callers, then require |
| Renaming field | Old callers cannot find the field | Support both old and new names during transition, then deprecate on schedule |
| Removing field | Old consumers may still read it | Measure callers, deprecate, wait out support window |
| Adding enum value | Old consumers may fail on unknown value | Consumers handle unknown/forward-compatible values appropriately |
| Changing status meaning | Same name, different behavior | Use a new version/contract or clearer domain status |
| Changing HTTP status or exception | Client retry/error handling may change | Contract tests and error documentation |

Never assume all JSON parsers ignore unknown fields. Strict configurations reject them. Likewise, adding an enum value can make old Java clients throw exceptions or hit the wrong default branch.

### 7.1. Expand-Contract Workflow for APIs

A change can split into:

1. **Expand:** server accepts both old and new shapes; responses include the new field while keeping the old field.
2. **Migrate callers:** upgrade clients incrementally to send/read the new field.
3. **Observe:** measure clients still using the old field and confirm zero legacy requests remain within supported scope.
4. **Deprecate:** announce sunset timeline and provide migration guidance.
5. **Contract:** remove the old field once compatibility conditions are satisfied.

```mermaid
flowchart LR
    A["Old API"] --> B["Expand: support old + new"]
    B --> C["Migrate callers incrementally"]
    C --> D["Measure and verify legacy callers"]
    D --> E["Deprecate old field"]
    E --> F["Stable new API"]
```

If external clients cannot be observed directly, provide a support window, versioning, or contractual compatibility mechanisms. Do not delete a field solely because internal repositories have zero remaining references.

## 8. Migrate Schemas and Data via Expand-Migrate-Contract

Schema changes are where many migrations face rollback hazards. Suppose the `orders` table currently stores:

```sql
shipping_fee_vnd BIGINT NOT NULL
```

The team wants a new fee model adding `shipping_fee_minor` and `currency_code`. Renaming or dropping the old column immediately can break running old application instances.

### 8.1. Sequence: Expand, Migrate Data, Contract

| Phase | Schema | Application | Goal |
| --- | --- | --- | --- |
| Expand | Add new columns as nullable or with appropriate default | Old version still runs; new version can write new data | Schema compatible with both versions |
| Migrate | Both old and new columns exist | Backfill legacy data, verify discrepancies | New data populated and verified |
| Switch reads | Both columns still exist | Application reads new columns, with monitoring | Switch read source |
| Stop old writes | Old column exists but is no longer written | All writers migrated | Confirm zero remaining dependencies |
| Contract | After safety window, drop old column | Old version no longer running | Remove transitional structure |

```mermaid
flowchart TD
    A["Old schema"] --> B["Expand: add new structure"]
    B --> C["Deploy compatible application"]
    C --> D["Backfill and verify data"]
    D --> E["Switch reads to new structure"]
    E --> F["Stop writing old structure"]
    F --> G["Verify zero legacy consumers remain"]
    G --> H["Contract: drop old structure"]
```

This is a conceptual sequence. Real migrations must consider the database engine, locks, transactions, table size, replication, and rollback behavior.

### 8.2. Backfills Must Be Resumable and Verifiable

For large tables, never assume a single full-table update runs safely in one short transaction. Consider:

- Batching by key or range.
- Whether re-running can introduce discrepancies.
- Checkpoints to resume after failure.
- Impact on locks, replication lag, or production load.
- Whether newly inserted rows during backfill might be missed.
- Counting and reconciling row counts, monetary sums, checksums, or invariants.

Backfills must be **idempotent or have clear progress tracking**, avoiding overwriting newer data with stale values on re-run.

### 8.3. Dual-Write Carries Its Own Risks

An application can write both old and new columns. When both live in the same database and transaction, atomicity holds at transaction level. Yet when a write crosses two services or datastores, one succeeding while the other fails causes data drift.

Avoid naive distributed dual-writes like:

```java
legacyStore.save(oldRecord);
newStore.save(newRecord);
```

If the second call fails after the first succeeds, the two stores diverge. Blind retries can produce duplicate writes. Alternatives to evaluate include:

- One authoritative write source, updating the other via events/outbox.
- Change data capture (CDC) with checkpoints and replay capability.
- Distributed transactions if infrastructure and requirements truly support them, with full awareness of operational limits.
- A controlled reconciliation and repair process.

The **Outbox pattern** helps persist business state and outgoing events in the same database transaction; a publisher emits events afterward and consumers process idempotently. It does not automatically guarantee exactly-once delivery; you usually design for at-least-once delivery with deduplication.

## 9. Migrate Event and Message Contracts

Events often outlive a single deployment. Consumers may upgrade slower than producers, or messages may sit in queues for hours before processing.

When changing event schemas:

- Adding fields may require default or nullable semantics.
- Renaming/removing fields can break old consumers.
- Changing a field's meaning while keeping its name is a dangerous contract break.
- Adding new enums/statuses requires consumers to handle unknown values.
- Changing partition keys can affect processing order.
- Changing schema versions requires a strategy for reading and replaying old messages.

| Strategy | When Appropriate | What to Control |
| --- | --- | --- |
| Additive schema | Adding optional fields | Do old consumers ignore unknown fields? |
| Versioned events | Major structural/semantic changes | Which consumer reads which version? |
| Upcaster/translator | Normalizing old messages to the new model | Conversion rules and replayability |
| Dual publish | Migrating consumers group by group | Never trigger duplicate business side effects |
| Stop old event | After old consumers finish migrating | Queue backlogs, replays, and external clients |

### 9.1. Do Not Emit Two Business Events Just to Compare

If an event triggers emails, payments, or shipments, emitting both old and new events can execute side effects twice. When shadowing/comparing, use test data or read-only consumers that trigger no side effects, and explicitly designate which message is authoritative.

### 9.2. Consumers Must Handle Duplicate and Out-of-Order Messages

Migrating producers does not eliminate retries and duplicates. Consumers must use event IDs or business keys, store processed state, and ensure repeated delivery causes no unintended side effects. For stale messages arriving after newer ones, use version/sequence rules or state checks to avoid overwriting fresher data.

## 10. Gradual Rollout and Behavior Observation

Once a seam exists, shift traffic incrementally:

1. **Internal test:** only test environments use the new implementation.
2. **Shadow/read-only:** send a copy of input to the new implementation to compare outputs when side-effect-free.
3. **Canary:** shift a small, selected cohort of requests/tenants.
4. **Expand:** increase scope once metrics and reconciliation look healthy.
5. **Complete:** shift the entire flow in scope.
6. **Retire:** stop and remove the old implementation once zero dependencies remain.

```mermaid
flowchart LR
    A["Test"] --> B["Shadow"]
    B --> C["Canary"]
    C --> D["Expand"]
    D --> E["Full cutover"]
    E --> F["Retire legacy system"]
    C -->|Unmet| R["Halt expansion / revert to safe route"]
    D -->|Unmet| R
```

### 10.1. Choose Observable, Supportable Cohorts

A canary cohort should be:

- Small enough to bound impact.
- Representative of important data and flows.
- Deterministically identifiable via account/tenant/payment ID.
- Backed by support teams and a clear routing kill-switch.
- Never scrubbed of high-risk cases just to make dashboards look good.

Do not route randomly per request when a single business workflow spans multiple steps. A customer could create an order on the new provider while callbacks or retries hit the old provider if routing is unstable.

### 10.2. Measure the Signals That Matter

For payments, do not measure HTTP success rate alone. Consider:

| Signal | What to Detect |
| --- | --- |
| Approval/decline rates by provider and transaction type | Business outcome discrepancies |
| Timeouts and pending states | Transactions lacking final outcomes |
| Retry and duplicate rates | Risk of repeated commands |
| Response latency | Experience degradation or timeouts |
| Reconciliation discrepancies | Mismatches between application and provider |
| Amounts/fees by currency | Unit or mapping bugs |
| Callback signature failures | Authentication or integration issues |
| Error rate by cohort | Canary-specific problems |

Metrics need useful tags without recording PANs, payment tokens, or sensitive data in labels/logs. Metrics do not replace transaction data reconciliation.

### 10.3. Shadow Mode Is Only Safe Without Side Effects

For read operations, you can send the same request to both old and new implementations, compare results, and return only the old result to users. For writes or payments, **never arbitrarily duplicate real requests**. Shadow only pure calculations or use controlled sandboxes/fakes; never let two providers capture funds for the same real transaction.

## 11. Rollback, Roll-Forward, and Unknown States

Rolling back is not as simple as flipping a feature flag to false. If the new application wrote schema structures the old version cannot read, if transactions went through the new provider, or if new events were published, reverting code may not suffice.

### 11.1. Distinguish Code Rollback from Data Reversal

| Component | Question Before Rollback |
| --- | --- |
| Application code | Can the old version still read/write the current schema? |
| Database schema | Were migrations destructive or additive only? |
| Data backfill | Can new columns remain while running old code? |
| Events/messages | Can old consumers read new messages already queued? |
| External providers | Can transactions created on the new provider still be queried and completed? |
| Side effects | Can sent emails, shipments, or captures be reversed? |
| Feature flags | Is routing sticky for in-flight payments? |

A helpful rule is **keep the old version compatible with expanded structures during the rollback window**, and contract only after no rollback path remains needed.

### 11.2. Never Auto-Fallback After a Timeout When Outcome Is Unknown

Example:

```text
Application sends authorize to new provider
        |
        v
Provider may have received and processed it
        |
        v
Application times out before receiving response
        |
        v
Application does not know whether transaction was created
```

Sending the same command to the old provider merely because of a timeout can create two transactions. Before retrying or switching providers:

1. Query status by payment ID/provider reference.
2. Use an idempotency key per provider contract if supported.
3. Record `PENDING/UNKNOWN` instead of assuming failure.
4. Route to reconciliation when status cannot be determined immediately.
5. Take subsequent action only after obtaining reliable evidence.

### 11.3. When Is Roll-Forward Safer?

If new data was created that old code cannot read, patching the new version for compatibility may be safer than rolling back. The decision depends on data compatibility and how far side effects progressed.

Deployment plans should specify in advance:

- Rollout halt conditions.
- Who has authority to change routing.
- How in-flight pending payments/orders will be handled.
- Which version can safely be rolled back to.
- Which data is irreversible.
- How affected users will be reconciled and supported.

## 12. Testing While Two Versions Coexist

Testing only the new version does not prove compatibility. Test every producer/consumer or writer/reader pairing that can occur during rollout.

| Test Type | Question Answered |
| --- | --- |
| Adapter unit tests | Are request, response, status, and error mappings right? |
| Contract tests | Does the new implementation preserve the contract callers expect? |
| Consumer-driven contracts | Do APIs/events still satisfy deployed client needs? |
| Compatibility tests | Can the old version read new schemas/messages during the support window? |
| Migration tests | Are backfills, retries, and re-runs safe? |
| Integration tests | How do components interact against test DBs/brokers/providers? |
| Shadow comparisons | Do old and new read/calculation outputs diverge? |
| Load/soak tests | Does the new system sustain load and long runs? |
| Failure injection | How are timeouts, duplicates, late callbacks, and dependency failures handled? |

### 12.1. Test the Version Matrix

During a transition, you may need to verify:

| Producer / Writer | Consumer / Reader | Can It Occur? | Must Verify |
| --- | --- | --- | --- |
| Old | Old | Yes | Baseline |
| New | Old | Yes during staggered rollout | Backward compatibility |
| Old | New | Yes when upgrading consumers first | Forward compatibility/defaults |
| New | New | Yes | Target contract |

For databases, the corresponding matrix is old/new application instances reading/writing the expanded schema. Not every combination needs support; **design the rollout to prevent unsafe combinations** while testing every combination that can genuinely occur.

### 12.2. Test Migrations on Representative Data

A migration may pass on an empty table yet fail on real data due to nulls, duplicates, encodings, or scale. Use synthetic data with realistic distributions and edge cases, verifying:

- Record counts before/after.
- Keys and referential integrity.
- Monetary totals or meaningful aggregates.
- Nulls/defaults and unusual values.
- Idempotency on re-runs.
- Runtime, locks, and resource usage.

Never copy sensitive production data into test environments without proper protections and authorization.

## 13. Common Mistakes During Incremental Migration

### 13.1. Shifting Traffic Before Having a Clear Seam

Feature flags get scattered across multiple callers, each with its own provider-selection logic. When halting rollout, some callers keep taking the new path. Centralize routing at a testable, measurable boundary.

### 13.2. Blindly Falling Back After Every Error

Not every error allows trying another implementation. Timeouts after writes may leave state unknown; fallback can duplicate side effects. Distinguish explicit rejections from timeouts and connection failures.

### 13.3. Dual-Writing Without Reconciliation

Two datastores drift when one succeeds and the other fails. Establish an authoritative writer, events/outbox, or reconciliation instead of merely adding a second save call.

### 13.4. Contracting Schemas Too Early

Dropping old fields or columns while old consumers remain active causes post-rollout failures. Contract only after verifying no old callers/writers/readers remain in supported scope.

### 13.5. Keeping Feature Flags Forever

Old flags multiply branches, test combinations, and unpredictability. Every migration flag needs an owner, review date, and removal condition.

### 13.6. Migrating Incrementally Without Preserving Business Identifiers

If payment IDs, order IDs, or idempotency keys mutate across adapters, lookups, retries, and reconciliation can no longer correlate old and new records. Define mappings and keep correlation IDs consistent end-to-end.

### 13.7. Comparing Outputs While Ignoring Valid Contract Differences

A new provider may return different reference formats or finer-grained statuses. Not every differing byte is a bug. Compare by **domain semantics** and agreed rules, not blind raw response string matching.

### 13.8. Failing to Define When to Retire the Legacy System

Without measuring callers, queue backlogs, late callbacks, and dependent data, the team may shut down the legacy system while transactions are still in flight. Require evidence-based retirement criteria, not just a target calendar date.

## 14. A Reviewable Migration Plan

A strong plan can be laid out in phases:

| Phase | Changes | Required Evidence | Advancement Criteria |
| --- | --- | --- | --- |
| 1. Discovery | Map callers, contracts, data, and failures | Inventory, contracts, baseline | Boundaries and risks understood |
| 2. Create seam | Add interface/facade and legacy adapter | Caller and contract tests | Legacy behavior preserved |
| 3. Build new implementation | New adapter, mappings, and error handling | Unit/contract/integration tests | Matches target contract |
| 4. Shadow/canary | Compare or shift small cohort | Metrics, reconciliation, alerts | Zero unacceptable discrepancies |
| 5. Expand | Grow cohort, migrate callers | Cohort and state monitoring | Agreed thresholds met |
| 6. Stop old | Stop traffic, drain backlogs | Zero remaining dependent callers/transactions | Owner confirms readiness |
| 7. Contract | Delete old adapters/schemas | Compatibility tests and backup/restore plan | No rollback path needed |

### 14.1. State Stop Conditions Explicitly

Example rollout stop conditions:

- `PENDING/UNKNOWN` transaction rate exceeds agreed threshold.
- Reconciliation detects amount or transaction discrepancies.
- Abnormal rise in callback signature failures.
- Decline rate shifts beyond explainable bounds.
- Signs of duplicates or wrong currency mappings.
- Latency/timeouts breach service targets.

Exact thresholds must reflect the real system's baseline, SLOs, and business requirements; never treat illustrative documentation numbers as defaults.

### 14.2. State Responsibilities Explicitly

For every phase, identify:

- Who owns the old and new implementations?
- Who approves schema/API changes?
- Who monitors dashboards and receives alerts?
- Who has authority to halt rollout or switch routes?
- Who reconciles pending transactions?
- Who signs off on retirement readiness?

Without clear owners, a technically sound plan can still fail during an incident.

## 15. Compatibility Checklist Before Advancing Phases

| Question | Evidence to Have |
| --- | --- |
| Are business boundaries and callers mapped? | Call-path diagram, consumer inventory |
| Are old and new contracts clear? | Requests/responses, errors, states, side effects |
| Do adapters preserve domain semantics? | Mapping tests and contract tests |
| Is routing sticky across retries? | Provider choice bound to transaction identifier |
| Is there unsafe fallback after timeout? | Unknown-state handling and reconciliation |
| Is the new schema compatible with old apps? | Expand-contract and version matrix |
| Is backfill resumable and reconcilable? | Checkpoints, idempotency, invariants, and counts |
| Does dual-write have an authoritative source? | Transactions/outbox/CDC or reconciliation flow |
| Do event consumers handle versions and duplicates? | Contract, replay, and idempotency tests |
| Do canaries have clear cohorts and metrics? | Sticky routing, dashboards, and stop conditions |
| Is rollback safe with written data? | Schema compatibility, transactions, and event backlogs |
| Are retirement criteria defined? | Zero dependent callers, queues, and transactions |
| Do temporary flags/adapters have owners and expirations? | Post-migration cleanup list |

## 16. Practice Exercise

A Java system uses `LegacyPaymentGateway`. The team wants to migrate to `NewPaymentGateway` while checkout, batch jobs, and reconciliation keep running. Current payment contract:

- Each `paymentId` may be authorized only once from a business standpoint.
- Timeouts do not prove a transaction was not processed.
- `PENDING` status can be updated later via callback.
- Accounting reports must retain provider references and finalized amounts.
- Legacy clients cannot all upgrade in the same release.

Perform the following:

1. Draw the caller map and choose a suitable seam so callers do not depend on provider SDKs.
2. Propose Java domain types for command, result, and status; explain how adapters map provider statuses.
3. Design routing by tenant or payment ID so retries for the same transaction never switch providers.
4. Explain why automatic fallback to the old provider after a new-provider timeout is forbidden.
5. Design an expand-contract sequence if columns for provider and provider reference must be added to the payment table.
6. Specify how to backfill old records, reconcile data, and handle pending transactions during migration.
7. Propose contract tests and integration tests for both old and new adapters.
8. Select canary metrics and stop conditions. Do not rely on HTTP success rate alone.
9. Write a rollback plan distinguishing code rollback from provider-processed transactions and expanded schemas.
10. Define legacy retirement criteria: how must callers, callbacks, queue backlogs, reconciliation, and reports have transitioned?
11. Identify which API/event changes can be added compatibly and which require a new version or deprecation period.
12. Write a phased plan with owners, evidence, and advancement criteria per step.

**Hint:** A good solution is not just a single feature flag. It must guarantee **each transaction has a consistent identity and processing source**, data is not lost while two versions coexist, and the team knows when to stop, roll back, or roll forward.

## Key Takeaways

Migrating existing systems safely requires **splitting changes along verifiable boundaries and preserving compatibility contracts during transitions**. Start from callers, data, and side effects; build stable seams; migrate flow by flow or cohort by cohort; use expand-migrate-contract for schemas; test coexisting version pairs; roll out with observability and stop conditions. Especially remember that timeouts, retries, and dual-writes can create unknown states or data drift, requiring idempotency and reconciliation. Remove old parts only after proving zero dependent callers, data, or transactions remain. **A successful migration does not just ship new code to production; it keeps the system working correctly throughout the transition.**
