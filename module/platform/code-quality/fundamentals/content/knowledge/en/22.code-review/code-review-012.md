# Recording Decisions Whose Impact Extends Beyond a Single Change

A pull request adds order-creation functionality. During review, the team decides to use a **transactional outbox** to guarantee the `OrderCreated` event is recorded in the same transaction as the order before being published to the message broker. The PR merges, tests are green, and the author moves on to other work.

Three months later, another team needs to add an `OrderCancelled` event. They see the outbox table yet do not know why the system uses this mechanism, whether consumers might receive duplicate events, whether event ordering is guaranteed, or why events are not published directly after saving the order. Reading only the old PR's diff forces them to reconstruct the context and trade-offs the previous team weighed.

This is when you need to **record engineering decisions whose impact extends beyond a single change**. Source code and tests show what the system currently does; a decision record explains **why the team chose that approach, what options were considered, what consequences were accepted, and what conditions might warrant revisiting the decision**.

In the **Code Review** chapter of `CODE_QUALITY_FUNDAMENTALS`, this lesson explains how to identify and capture decisions worth preserving after a pull request concludes. The content connects to understanding attributes that make source code **reliable, understandable, and easy to change**: future maintainers must understand both current structure and why that structure exists.

After this lesson, you will be able to distinguish long-lived decisions from local implementation details, choose an appropriate recording format, write a concise Architecture Decision Record (ADR), link decisions to code/tests/reviews, and manage outdated decisions without erasing history.

## 1. Why Capture Decisions After Code Review?

Code reviews frequently settle questions like:

- Why does the service call through an interface instead of depending directly on an adapter?
- Why does the API return `404` when a user lacks permission to view a resource?
- Why must consumers handle duplicate events?
- Why did the team accept caching data for a time window?
- Why was the schema extended backward-compatibly instead of renaming fields right away?
- Why is an authorization check placed in the resource-owning service instead of only in the UI?

If answers live only in a reviewer's memory or a PR comment thread, they become hard to find after the change merges. Decisions affecting multiple modules or multiple releases will continue governing other people's work.

A **technical decision record** captures the context and rationale needed for readers to understand that decision without reconstructing the entire discussion.

### 1.1. What Source Code Tells You vs. What Decision Records Add

| Information Source | Which Question Does It Answer Well? | Limitations |
| --- | --- | --- |
| **Source code** | How does the system currently implement behavior? | Does not always explain why that approach was chosen |
| **Unit/integration/contract tests** | Which behaviors are verified? | Does not capture all alternatives once considered |
| **Inline code comments** | Why must a specific block or condition be kept? | Unsuitable for holding broad architectural context |
| **Pull request** | What changed, who discussed it, and which tests ran? | Long history, hard to browse as a durable decision log |
| **ADR / decision record** | Context, options, trade-offs, consequences, and decision status | Does not replace code, tests, or operational docs |
| **Operational runbooks** | How to deploy, observe, and operate the current system | May not explain rejected design options |

These sources complement each other. **An ADR is not a copy of source code**; it preserves rationale and consequences that stay valuable across many changes.

### 1.2. Decisions Outlive a Pull Request

A PR usually has a narrow scope: add an endpoint, update a repository, fix a payment flow. Yet decisions made inside the PR can shape:

- How modules communicate for years.
- Database table structures and migration capabilities.
- API contracts with mobile apps or external partners.
- Data ownership and responsibilities across services.
- Policies for retries, timeouts, idempotency, and error handling.
- How performance, monitoring, and incident response work.
- Deployment costs, release procedures, and version compatibility.

When impacts extend beyond the current change's scope, **the rationale behind the decision needs a durable home**.

## 2. Which Decisions Are Worth Recording?

Not every choice in a PR warrants an ADR. Renaming local variables, ordering two pure statements, or extracting a small helper is usually already clear from the diff and tests.

A decision is worth recording when it shows one or more signs:

1. **Affects multiple components:** alters how modules, services, or teams coordinate.
2. **Establishes a long-lived contract:** APIs, schemas, events, data formats, or compatibility conventions.
3. **Hard to reverse:** migrations, platform choices, storage, protocols, or external dependencies.
4. **Carries notable trade-offs:** latency vs. consistency, cost vs. scalability, security vs. convenience.
5. **Guides future changes:** subsequent PRs must follow a chosen principle.
6. **Had realistic alternatives:** the team weighed other options and needs to record why they were rejected.
7. **Operational/security risk:** affects retries, sensitive data, permissions, recovery, or observability.
8. **Rests on assumptions needing monitoring:** holds only within a given load, product scope, or stage.

### 2.1. Examples of Decisions Worth Recording Separately vs. Not Yet Needed

| Change in PR | Record as Durable Decision? | Rationale |
| --- | --- | --- |
| Rename variable `fee` to `shippingFeeVnd` | Usually no | Meaning is already expressed in code |
| Extract a pure method inside the same class | Usually no | Small scope, easy to infer from diff/tests |
| Choose transactional outbox for domain events | **Yes** | Affects schemas, transactions, publishers, consumers, and ops |
| Standardize all API errors into one JSON envelope | Likely yes | Creates a shared contract across many consumers |
| Define which service owns customer data | **Yes** | Affects write authority, sync, and multi-system responsibility |
| Pick cache TTL for pricing data | Depends on impact | May affect monetary correctness and data freshness |
| Reorder two independent pure calculations | Usually no | Creates no lasting constraints |
| Choose protocol version or shared library | Usually yes | Affects compatibility and upgrade paths |
| Temporarily allow skipping a flaky test | Record reason/issue if meaningful risk | Otherwise the exception may become permanent |

**The threshold for recording depends on the cost of recovering rationale and impact breadth**, not lines of code. A decision might take only a few lines if its impact is huge; a long change may need no ADR if it merely implements an already-recorded decision.

### 2.2. A Quick Question During Review

Reviewers can ask:

> “If another team modifies this area in six months, will they need to know rationale and trade-offs that cannot be inferred from code or tests?”

If yes, consider recording the decision. This question avoids logging trivial details while catching vital rationale.

## 3. What Is an ADR and When Should It Be Used?

An **Architecture Decision Record (ADR)** is a brief record describing an architectural or engineering decision with broad enough impact. One ADR usually focuses on **one decision**, covering context, options, final decision, and consequences.

ADRs do not have to be enterprise-wide architecture. A module-level decision can also be worth recording if it durably affects contracts or how components interact.

### 3.1. A Pragmatic ADR Structure

A template can include:

| Section | What It Must Answer |
| --- | --- |
| **Title and ID** | Which decision is being recorded? |
| **Status** | Proposed, accepted, rejected, superseded, or retired? |
| **Date and owners** | When was it made, and who owns tracking it? |
| **Context** | Which problem, requirements, constraints, and assumptions led to this decision? |
| **Options** | Which feasible alternatives were considered? |
| **Decision** | Which option did the team choose, and within what scope? |
| **Rationale** | Why does this option fit better than the alternatives? |
| **Positive consequences** | What capabilities or benefits are gained? |
| **Negative consequences / trade-offs** | What new costs, limits, or responsibilities are accepted? |
| **Risks and mitigations** | What can fail, and how is it controlled? |
| **Verification** | Which tests, metrics, rollouts, or observations confirm it works? |
| **Revisit conditions** | What events should trigger re-evaluating the decision? |

Not every ADR needs every section at identical depth. **The template is a thinking guide, not a mandatory bureaucratic form.** A small decision can be brief; one involving data, security, or multiple services needs deeper explanation.

### 3.2. Decision Statuses Must Be Explicit

A common status convention:

- **Proposed:** under discussion, not yet accepted as official direction.
- **Accepted:** approved and currently active decision.
- **Rejected:** considered yet not chosen.
- **Superseded:** replaced by a newer decision.
- **Deprecated/Retired:** no longer applies because the component or approach was retired.

Status labels can follow team convention. What matters is letting readers distinguish **ideas under discussion** from **decisions in effect**.

### 3.3. ADRs Should Preserve Historical Immutability

When an old decision no longer fits, it is usually best to **create a new ADR referencing the old ADR**, update the prior ADR's status to `Superseded`, and record why it was replaced. This preserves history: the team knows why the old way was chosen and what changed.

Editing old text to pretend the team always knew the new decision strips away historical context. Fixing typos or adding minor links is fine, while substantive changes to the decision should follow the team's versioning process.

## 4. Record Context and Trade-Offs, Not Just Outcomes

A note saying only “We use outbox” leaves the crucial question unanswered. Readers need to know **why** outbox fit those circumstances.

Context should clarify:

- What problem needs solving?
- Which behaviors or contracts must hold?
- What limits exist in the current system?
- What load, consistency, and latency levels are required?
- Which component owns data and transactions?
- What remains unknown or merely assumed?
- Where does this decision apply, and where does it not apply?

### 4.1. Alternatives Should Be Realistic Options

No need to list every technology on the market. Record only options the team could genuinely weigh in that context.

Example for publishing events after saving an order:

| Option | Pros | Trade-offs |
| --- | --- | --- |
| **Save order then publish directly** | Simple, fewer moving parts | Gap between DB commit and publish; one can succeed while the other fails |
| **Publish then save order** | Consumers receive events early | Event may be emitted even if the order-save transaction fails |
| **Transactional outbox** | Writes order and outbox message in same DB transaction | Requires background publisher, retries, deduplication, and outbox table ops |
| **Distributed transaction / 2PC** | Can coordinate commits across some supporting systems | Complex, infrastructure-dependent, impacts availability/operations |

The ADR should explain **why the chosen option meets the top requirement**, rather than claiming it is the best across all systems.

### 4.2. Record Negative Consequences Too

A quality decision is not a decision without trade-offs. It is a decision where the team **sees and accepts the trade-offs** in context.

With outbox, the benefit is reducing desynchronization between order-save transactions and event publishing. Consequences include:

- Adding an outbox table and data cleanup process.
- Background publisher requiring claim/lease or proper locking.
- Events may be redelivered after timeouts, so consumers need idempotency.
- Latency between order commit and consumer processing.
- Need metrics for pending row count, oldest pending age, retries, and publish errors.
- Operations must monitor stalled publishers or growing backlogs.

Listing only benefits turns an ADR into a sales pitch and hides the operational costs future teams inherit.

## 5. Running Example: Deciding on a Transactional Outbox

Consider a Java order-processing application. When an order succeeds, the system must publish `OrderCreated` so inventory and notification services proceed.

An initial implementation might read:

```java
@Transactional
public void placeOrder(CreateOrder command) {
    Order order = orderFactory.create(command);
    orderRepository.save(order);
    eventPublisher.publish(new OrderCreated(order.id()));
}
```

This is Spring/Jakarta-style pseudocode; `@Transactional`, repositories, and publishers depend on the real framework. The point to inspect is that **a database transaction and a message broker usually do not share one atomic transaction**.

Two failure scenarios occur:

1. Database commits the order yet publish fails: order exists, event is missing.
2. Broker receives the event yet database transaction rolls back: consumers see an order that was never saved.

A reviewer should ask not only “are tests green?” yet also **what contract bridges the gap between the two systems?** If choosing outbox shapes many subsequent edits, the rationale must be recorded.

### 5.1. The Chosen Flow

```mermaid
sequenceDiagram
    participant API as Order API
    participant S as OrderService
    participant DB as Database
    participant O as Outbox Publisher
    participant MQ as Message Broker
    participant C as Consumer

    API->>S: placeOrder(command)
    S->>DB: BEGIN transaction
    S->>DB: INSERT order
    S->>DB: INSERT outbox event
    S->>DB: COMMIT
    DB-->>S: commit succeeded
    S-->>API: order accepted
    O->>DB: claim pending outbox event
    DB-->>O: event payload + id
    O->>MQ: publish OrderCreated
    MQ-->>O: broker acknowledgement
    O->>DB: mark event published
    MQ-->>C: deliver event
    C->>C: process idempotently
```

The diagram illustrates **one common implementation**, without claiming every broker/database shares identical semantics. Outbox guarantees order and event row are written in the same DB transaction if both truly execute inside that transaction. It **does not automatically guarantee** single delivery to the broker, single processing by consumers, or global ordering.

### 5.2. Java Example Illustrating the Transactional Write

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

record CreateOrder(String customerId) {}

record OrderCreated(
        String eventId,
        String orderId,
        Instant occurredAt) {}

interface OrderRepository {
    void save(Order order);
}

interface OutboxRepository {
    void append(OrderCreated event);
}

interface OrderFactory {
    Order create(CreateOrder command);
}

final class Order {
    private final String id;

    Order(String id) {
        this.id = Objects.requireNonNull(id);
    }

    String id() {
        return id;
    }
}

/*
 * Pseudocode: @Transactional must come from the real transaction framework
 * and cover both OrderRepository and OutboxRepository on the same
 * transaction manager/database.
 */
final class OrderApplicationService {
    private final OrderFactory factory;
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    OrderApplicationService(
            OrderFactory factory,
            OrderRepository orders,
            OutboxRepository outbox) {
        this.factory = Objects.requireNonNull(factory);
        this.orders = Objects.requireNonNull(orders);
        this.outbox = Objects.requireNonNull(outbox);
    }

    // @Transactional
    void placeOrder(CreateOrder command) {
        Order order = factory.create(command);
        orders.save(order);

        OrderCreated event = new OrderCreated(
                UUID.randomUUID().toString(),
                order.id(),
                Instant.now());

        outbox.append(event);
    }
}
```

This example focuses on the decision **writing order and outbox event in the same transaction**. The `@Transactional` comment is a placeholder; real applications must use framework annotations/APIs and verify both repositories enlist in the right transaction manager. If one repository uses another database or opens transactions at the wrong boundary, the atomicity assumption fails.

### 5.3. Publishers Must Accept Possible Redelivery

A publisher might send an event to the broker successfully yet lose connection before receiving acknowledgement. It does not know whether the broker received it. Upon retry, the broker/consumer may see a duplicate event.

Therefore, outbox designs typically accept **at-least-once delivery** and require consumers to process idempotently by `eventId` or a fitting business key.

```java
record ProcessedEvent(String eventId) {}

interface ProcessedEventRepository {
    boolean alreadyProcessed(String eventId);
    void recordProcessed(String eventId);
}

interface InventoryService {
    void reserveForOrder(String orderId);
}

final class OrderCreatedConsumer {
    private final ProcessedEventRepository processed;
    private final InventoryService inventory;

    OrderCreatedConsumer(
            ProcessedEventRepository processed,
            InventoryService inventory) {
        this.processed = Objects.requireNonNull(processed);
        this.inventory = Objects.requireNonNull(inventory);
    }

    void handle(OrderCreated event) {
        if (processed.alreadyProcessed(event.eventId())) {
            return;
        }

        inventory.reserveForOrder(event.orderId());
        processed.recordProcessed(event.eventId());
    }
}
```

This consumer snippet only illustrates the concept and **is not safe enough when multiple consumer workers run concurrently**. In real implementations, checking, side effects, and recording processed status must use fitting transactions/unique constraints/idempotency keys. If `reserveForOrder` and `recordProcessed` are not atomic or idempotent, two workers can process the same event together.

That is precisely the kind of consequence to record in an ADR: **outbox trades dual-write risk for retries, duplicate handling, and publisher/consumer operations**.

## 6. Sample ADR for the Outbox Decision

The example below shows how to turn PR discussions into a record lookupable later. This is illustrative content; IDs, dates, and owners must reflect real project details when applied.

```markdown
# ADR-004: Record order events via transactional outbox

- **Status:** Accepted
- **Date:** 2026-11-16
- **Owners:** Order Platform Team
- **Related change:** PR adding OrderCreated event

## Context

When creating an order, the system must persist the order in the database
and publish OrderCreated to the message broker. Database transactions do not
span broker publishes, so the two operations can diverge when either system
fails or times out.

Requirements:
- Never publish an event for an uncommitted order.
- Never lose events simply because the broker is temporarily unavailable.
- Accept that consumers may receive events multiple times.
- Keep order-write transactions within the current database.

## Decision

Write orders and outbox events inside the same database transaction.
A background publisher reads pending events, publishes to the broker,
and marks them published after receiving acknowledgement.

Consumers must be idempotent by eventId.

## Alternatives considered

1. Publish directly after save: simple yet leaves a gap between
   database commit and broker publish.
2. Publish before save: risks emitting events for rolled-back orders.
3. Distributed transactions: ill-suited to current broker
   infrastructure and operations.

## Consequences

Positive:
- Order and event intent commit together.
- Publisher can retry during temporary broker outages.

Negative:
- Adds outbox table, background publisher, and cleanup process.
- Events may be delivered multiple times.
- Adds latency between order commit and consumer handling.
- Requires monitoring backlog, retries, and pending event age.

## Verification

- Integration test: rolling back order also rolls back outbox event.
- Integration test: publisher retries when broker fails.
- Consumer test: same eventId causes no duplicate side effects.
- Metrics: pending count, oldest pending age, publish failures.

## Revisit when

- Changing database or message broker.
- Latency/event-ordering requirements change substantially.
- Infrastructure supports another atomic publish mechanism with clear benefits.
```

The ADR above can be shorter or longer depending on risk. What matters is preserving **decision, rationale, trade-offs, and verification**, rather than copying full code or every PR comment.

### 6.1. Which Tests Support This Decision?

| Test | What to Verify |
| --- | --- |
| **OrderService unit test** | Service requests saving order and appending event per contract |
| **Transaction integration test** | When transaction rolls back, neither order nor outbox row exists |
| **Publisher integration test** | Pending events get published; broker errors trigger retries per policy |
| **Consumer test** | Duplicate events create no duplicate side effects |
| **Concurrency test** | Multiple publishers/consumers do not claim or apply the same work improperly |
| **System/operational test** | Backlog is observable; publisher can recover and drain backlogs |

Unit tests with mocks can confirm call order, yet cannot prove real database rollback. **Decisions recorded in an ADR must link to verification matching their risks.**

## 7. Linking Decisions to Code Reviews, Code, and Tests

ADRs should not sit isolated where no one finds them. When a PR introduces or implements a decision, establish two-way links.

### 7.1. Inside Pull Requests

The PR description can state:

- What new decision is being made?
- Which ADR is created or updated?
- What is the implementation scope in this PR?
- Which parts remain for later PRs?
- Which tests verify key consequences?
- Which risks or assumptions need reviewer confirmation?

Example:

```markdown
## Decision

Use transactional outbox for OrderCreated.
ADR: docs/adr/ADR-004-transactional-outbox.md

## Scope

- Write order and outbox event in the same transaction.
- Add publisher retry per current config.
- Consumer deduplicates by eventId.

## Verification

- Transaction rollback integration test.
- Publisher retry test.
- Consumer duplicate-event test.

## Follow-up

- Dashboard for oldest pending event.
- Dead-letter event handling process.
```

This is a PR description template. If dashboards or dead-letter workflows are not yet in this PR, clearly label them as **incomplete follow-ups**, never misleading reviewers into thinking they are already deployed.

### 7.2. Inside Source Code

A brief inline comment can point to an ADR when rationale cannot be inferred directly:

```java
// Order and outbox event must share the same DB transaction.
// Rationale and trade-offs: ADR-004.
orders.save(order);
outbox.append(event);
```

Comments should explain the **local critical invariant** and point to the full record. Do not repeat entire ADR context in every file.

If code is self-explanatory, do not add comments solely to announce an ADR exists. Links inside module docs or PRs may suffice.

### 7.3. Linking to Tests

ADRs should point to stable test names or paths whenever possible. When tests are renamed, update links so readers do not lose track of evidence.

Never write “fully tested” without stating what was tested. A good record specifies **which checks support which assumptions**, and what remains verified operationally.

## 8. Distinguishing Decisions, Requirements, Guidelines, and Implementation Details

A system has multiple kinds of docs. Stuffing everything into ADRs makes them long and hard to maintain.

| Information Type | Common Appropriate Home | Example |
| --- | --- | --- |
| **Long-term engineering decision** | ADR / decision record | Use outbox for events emitted after transaction |
| **Product requirement** | Product requirement/specification | Committed orders must emit order-created notification |
| **Interface contract** | OpenAPI, AsyncAPI, schemas, contract docs | Event name, required fields, versions |
| **Operational procedures** | Runbook | Check backlog and recover stalled publisher |
| **Single-change details** | PR description/diff | Add repository method, rename variable |
| **Local rationale** | Comment near code | Do not reorder two statements because they share a transaction |
| **Guarded behavior** | Tests | Rollback must remove both order and outbox row |

ADRs can link to those sources without replacing them. For instance, an ADR states at-least-once delivery; event contracts still define schemas, and runbooks describe handling real backlogs.

## 9. Recording Decisions Across Multiple Teams and Systems

When a decision affects multiple teams, clarify **who holds decision authority, who must be consulted, and who owns implementing consequences**.

### 9.1. Separating Proposer, Decision Maker, and Owner

- **Proposer:** Prepares options, evidence, and trade-offs.
- **Decision maker:** Person/team authorized to approve direction per organizational structure.
- **Implementer:** Builds changes and verification checks.
- **Operator / consumer:** Impacted by the contract and needs notification or review participation.
- **Long-term owner:** Tracks revisit conditions and keeps docs accurate.

One person may wear multiple hats, yet records must avoid implying that **opening a PR automatically grants authority over cross-system changes**.

### 9.2. Explicitly Stating Applicable Scope

Examples:

- “All domain events emitted by Order Service” vs. “only OrderCreated in the initial phase.”
- “All public APIs” vs. “one module's internal API.”
- “All customer data” vs. “recommendation cache records.”

Clear scope keeps future teams from stretching a decision beyond its original context.

### 9.3. When Consensus Is Not Yet Reached

Do not mark a decision `Accepted` before authorized stakeholders agree. You can:

1. Record the ADR as `Proposed`.
2. List open questions and evidence to collect.
3. Name the owner and decision deadline.
4. If an experiment is needed, state scope, success criteria, and exit rules.
5. Transition to `Accepted` or `Rejected` once a real decision is made.

If the team temporarily deployed a workaround to reduce risk, state plainly **this is temporary**, who approved it, and replacement conditions. Never let experimental state pass as a long-term standard.

## 10. Reversible vs. Hard-to-Reverse Decisions

Reversibility is a key factor in deciding how much documentation is needed.

| Kind | Example | Appropriate Recording |
| --- | --- | --- |
| **Easily reversible** | Choosing an internal helper or renaming a class | PR/tests alone may suffice if narrow scope |
| **Costly to reverse** | Choosing a serialization library used across modules | Record choice, version, compatibility, and replacement cost |
| **Hard to reverse** | Choosing a database, partition key, or public event contract | ADR detailing context, options, migration, and long-term impact |
| **Nearly irreversible** | Publishing data externally, changing public IDs, or irreversible data deletion | Risk review, proper approvals, data-protection plan, and complete decision record |

An easily reversible decision may still need recording if it impacts many teams. Conversely, hard-to-reverse decisions demand **more evidence and review**, even if touching only one component.

### 10.1. Bounded Experiments to Reduce Uncertainty

If it is unclear whether an option handles expected load, record a **spike/prototype decision**:

- Hypothesis to verify.
- Test environment and workload.
- Measurement criteria.
- Time/scope limits.
- Results and acceptance or rejection conditions.
- How to clean up the prototype if rejected.

A benchmark on a personal laptop does not automatically prove production targets are met. ADRs should record **measurement conditions and limits**, not just a single number.

## 11. Managing Old Decisions as Systems Change

A decision record can become obsolete because:

- Product needs shift.
- Traffic grows beyond assumptions.
- A technology is replaced or deprecated.
- Partner contracts change.
- New risks emerge.
- Actual implementation drifted from the original decision.

When that happens, never silently delete old ADRs. Instead:

1. Create a new record describing the new context.
2. Reference the old ADR and state what no longer holds.
3. Record the new decision and its consequences.
4. Mark the old ADR `Superseded` or equivalent status.
5. Link related PRs, migrations, tests, and operational docs.
6. Update current guidelines so readers stop applying the old approach.

### 11.1. An Outdated Decision Was Not Necessarily a Mistake

Suppose an old ADR picked a message broker because traffic was small and ops already knew it. Two years later, load grows and the organization standardizes on another platform. Replacing the broker does not prove the old decision was foolish; **context changed**.

ADRs shine when they help readers understand both eras: why the old choice fit back then and what triggered the shift.

### 11.2. Conditional Periodic Review

You do not need recurring meetings to re-read every ADR. Set **triggers**:

- Before major-version platform upgrades.
- When metrics cross thresholds noted in the ADR.
- When onboarding a new consumer.
- When a dependency reaches end-of-life.
- When an incident reveals an assumption no longer holds.
- When a proposed change needs to go against an active decision.

This keeps ADRs valuable without creating unnecessary administrative overhead.

## 12. Common Mistakes When Recording Decisions

### 12.1. Recording Only “We Chose X”

Without context and trade-offs, readers do not know what problem the choice solved. They may apply X to a different situation whose assumptions differ.

### 12.2. Logging Every Line of Code Review

An ADR is not a chat transcript. Capture only lasting decisions, outcomes, and rationale worth remembering. Local exchanges stay in the PR.

### 12.3. Writing Decisions as Eternal Truths

Decisions always depend on context. Document assumptions, limits, and review triggers instead of writing “this is the one true way.”

### 12.4. Omitting Rejected Options

When someone later re-proposes an old option, the team repeats the entire debate. Briefly noting rejection reasons saves time and prevents forgetting known risks.

### 12.5. Hiding Negative Consequences

Outbox adds publishers, retries, and duplicate handling; caching adds stale-data risks; shared libraries add version coupling. Without documenting them, future teams may mistake accepted costs for implementation bugs.

### 12.6. Hiding ADRs Where Nobody Finds Them

An undocumented folder, missing index, or unlinked PRs make ADRs invisible. Standardize location, filenames, IDs, and linking conventions inside the repository.

### 12.7. Overwriting Old ADRs and Erasing History

Replacing old content with new decisions deletes rationale from the earlier era. Create superseding ADRs and link statuses to keep history auditable.

### 12.8. Marking Unapproved Decisions as Accepted

Statuses must reflect reality. `Proposed` and `Accepted` mean different things, especially when multiple teams are impacted.

### 12.9. Duplicating Documentation Instead of Linking

Copying full schemas, runbooks, and API docs into ADRs guarantees drift. ADRs should record **rationale and decisions**, pointing to authoritative sources for details.

### 12.10. Omitting Who Owns Reviewing

A decision with triggers yet no owner may never be re-evaluated. Record owning team or role, not necessarily a fixed individual name.

### 12.11. Attaching an ADR to Every PR as Paperwork

If every tiny change needs a new ADR, the team produces empty boilerplate or repeats the same decision. Reuse existing ADRs and create new ones only when a new decision arises or an existing one changes.

### 12.12. Assuming an ADR Replaces Testing

An ADR stating consumers must be idempotent does not prove code is idempotent. Tests, data constraints, and observability are still required to verify implementation.

## 13. Decision-Recording Workflow Inside Code Review

A streamlined process can work as follows:

1. **Spot questions with long-term scope.** Reviewers notice changes affecting contracts, multiple modules, data, security, or ops.
2. **Identify authorized owners.** Who owns the system/rule? Who are affected consumers?
3. **State context and constraints.** Separate verified facts from assumptions.
4. **Compare feasible options.** List benefits, costs, and rejection reasons.
5. **Align on decision and scope.** Keep `Proposed` if unaligned; never assume approval.
6. **Write ADR / decision record.** One main decision per record; concise yet complete on consequences.
7. **Link to PR and evidence.** Code, tests, migrations, metrics, and related runbooks.
8. **Review execution.** Confirm code reflects the decision and key consequences are handled.
9. **Set revisit triggers.** Note triggers, owner, or signals showing the decision no longer fits.
10. **Update status later.** When replaced, write a superseding decision and preserve history.

### 13.1. Decision Flow Diagram

```mermaid
flowchart TD
    A["Change appears in PR"] --> B{"Decision impacts beyond PR scope?"}
    B -->|"No"| C["Record in diff/comments/tests if needed"]
    B -->|"Yes"| D["Identify context, owners, and consumers"]
    D --> E["Compare options and trade-offs"]
    E --> F{"Consensus reached?"}
    F -->|"Not yet"| G["Record Proposed + open questions"]
    F -->|"Yes"| H["Record ADR Accepted"]
    G --> I["Gather evidence / run experiment"]
    I --> F
    H --> J["Link code, tests, PR, runbook"]
    J --> K["Monitor triggers and revisit as needed"]
```

Not every PR runs through this entire diagram. If a decision already exists, the PR may simply **reference the active ADR and prove implementation compliance**.

## 14. Checklist for Reviewers and ADR Authors

When a change creates a decision with long-term impact, check:

1. **What is the concrete decision?** Can it be stated in one sentence?
2. **Where does it apply?** Module, service, API, data, or whole system?
3. **What context led to it?** Are requirements, limits, and assumptions clear?
4. **Who owns the decision?** Have affected teams/consumers been consulted?
5. **What realistic alternatives existed?** Why were they rejected?
6. **Are negative trade-offs recorded?** New costs, limits, retries, ops, coupling?
7. **Are security and data consequences clear?** Permissions, retention, privacy, migrations?
8. **Do external contracts change?** APIs, events, schemas, and compatibility?
9. **Is there verification evidence?** Tests, metrics, benchmarks, rollout, or observations?
10. **What are the revisit conditions?** Are triggers recognizable and owners clear?
11. **Is the ADR linked to PR/code/tests?** Can readers trace from decision to implementation?
12. **Is status accurate?** Proposed, Accepted, or Superseded?
13. **Does it duplicate authoritative sources?** Can it link to schemas/runbooks instead of copying?
14. **Will a newcomer understand why in six months?** If not, what context or consequence is missing?

A helpful review comment might read:

> “This change requires orders and events to commit together, yet the broker does not participate in the DB transaction. Because choosing outbox will govern publishers, consumers, and retries in future PRs, please record an ADR covering alternatives, duplicate delivery, idempotency, and backlog monitoring.”

This comment states **the problem, impact scope, and content to record**, rather than demanding documentation for bureaucracy's sake.

## 15. Self-Check Exercises

**Question 1.** A PR renames a local variable and extracts a pure helper. Is an ADR necessary?

*Hint:* Usually not. Diff and tests sufficiently explain local changes; ADRs are for decisions extending beyond scope with lasting impact.

**Question 2.** Why is writing “chose transactional outbox” insufficient?

*Hint:* Readers need to know the dual-write problem, rejected options, retry/duplicate consequences, latency, operations, and verification approach.

**Question 3.** An ADR has status `Proposed` yet code is already deployed to part of traffic. What needs clarifying?

*Hint:* State explicitly it is a temporary experiment/measure, who accepted the risk, rollout scope, and final decision criteria. Never let proposed status be mistaken for an official decision.

**Question 4.** Publisher sends an event successfully yet misses the acknowledgement. Why must an outbox ADR mention consumer idempotency?

*Hint:* The publisher may resend because it does not know whether the broker received the prior attempt. Consumers must handle duplicate events using an idempotency key or equivalent mechanism.

**Question 5.** When an old ADR no longer fits, should you delete the file and write the new content in its place?

*Hint:* Usually not. Create a new ADR referencing the old ADR, mark the old one `Superseded` to preserve history and rationale for change.

**Question 6.** A decision affects only one module yet alters database schema and is hard to roll back. Is it worth an ADR?

*Hint:* Very likely yes. Small module scope does not erase irreversibility or data consequences.

**Question 7.** An ADR states consumers must be idempotent. Can reading only the ADR prove the implementation guarantees it?

*Hint:* No. You need code, duplicate-event tests, transaction/unique-key constraints, and proper concurrency checks.

**Question 8.** Two teams disagree on a message broker. The team runs a bounded experiment. What status and details should be recorded?

*Hint:* Record `Proposed` or experimental status per convention, hypothesis, scope, duration, measurement criteria, owner, and acceptance/rejection criteria.

**Question 9.** One decision applies across multiple PRs. Must each PR copy the entire ADR into its description?

*Hint:* No. Link to the active ADR, describe the PR's specific implementation slice and evidence. Avoid creating drifting copies.

**Question 10.** An ADR notes publisher retries yet lacks backlog metrics or a runbook. Where is the gap?

*Hint:* Operational consequences were identified yet operational control evidence is missing. Identify follow-ups, owners, and monitoring/incident response.

**Question 11.** A decision is easily reversible yet affects API contracts of many consumers. Can recording be skipped just because code can roll back?

*Hint:* Not necessarily. Consumer count and coordination cost can make the decision worth recording even if code is reversible; weigh scope and rationale discoverability.

**Question 12.** An ADR describes every class and method of the current implementation. What is the risk?

*Hint:* Duplicated docs that quickly go stale and obscure the decision. ADRs should keep context, options, trade-offs, and consequences; implementation details belong in code/API docs.

## Key Takeaways

**Recording decisions whose impact extends beyond a single change preserves rationale and trade-offs so future contributors do not have to reconstruct history.** Consider an ADR when a decision establishes long-lived contracts, spans multiple components, is hard to reverse, or carries major consequences for data, security, performance, and operations.

A good record clearly states **context, options, decision, rationale, consequences, verification, and revisit conditions**. Link it to pull requests, source code, tests, and operational docs; update statuses when replaced while preserving history. ADRs do not replace code or tests, yet they explain why code is organized the way it is.

When decisions and evidence are recorded at the right level, reviews do more than approve isolated changes—they sustain **a system that stays reliable, understandable, and easy to change across many iterations**.
