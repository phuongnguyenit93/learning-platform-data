# Documenting Decisions

In the SPRING_MODULITH_APPLICATION_EVENTS module, application events establish communication boundaries between emitting modules and receiving modules. Choices such as which events are published, what data payloads contain, when listeners run, whether events are externalized, how retries work, and who owns the contract all affect system maintainability. When only code is saved without recording the rationale, future developers struggle to distinguish intentional architectural choices from temporary implementation details.

Documenting decisions with an Architecture Decision Record (ADR) preserves context, options considered, the accepted decision, and its consequences. ADRs create a searchable history so the development team understands why events were designed the way they are, knows which boundaries must be preserved, and has a baseline for re-evaluating when context changes.

## 1. What is an ADR?

An Architecture Decision Record is a short document capturing a significant architectural decision at the time the decision is made. An ADR focuses on a specific question, for example:

- Does the Orders module emit `OrderConfirmed` after transaction commit or before commit?
- Does the event contract use an immutable DTO or pass a JPA entity?
- Do consumers receive a data snapshot or only an aggregate ID?
- Is an internal event externalized to a broker?
- Does the system handle incomplete publications via retries, resubmission, or an operational procedure?
- Is the event version represented in the type name or in schema metadata?

An ADR is not a full-system overview, not chronological meeting minutes, and not an event payload sent to listeners. It records the rationale and consequences of a decision so readers can understand, apply, and revisit that decision.

## 2. Why document application event decisions?

Event-driven design involves many tightly interrelated choices. A small change in a publisher can affect listeners, transaction boundaries, the Event Publication Registry, externalization, brokers, and consumers.

ADRs help to:

- **Preserve context:** explain the business or technical problem that forced the team to decide.
- **Clarify trade-offs:** document benefits, costs, and risks of the chosen option.
- **Reduce repeated debates:** newcomers can read the reasoning already weighed instead of guessing.
- **Protect module boundaries:** specify which module owns the event contract and what consumers are allowed to depend on.
- **Support operations:** record assumptions about retries, idempotency, retention, ordering, and recovery.
- **Support migrations:** identify which consumers are affected when contracts or event delivery mechanisms change.

A good ADR answers "Why does the system work this way?" and "What is affected if this changes?".

## 3. When should you create an ADR?

You do not need an ADR for every code change. Document when a decision has long-term impact, affects multiple modules, or is hard to reverse.

| Situation | Should write an ADR? | Reason |
| --- | --- | --- |
| Choosing an event DTO as the contract between two modules | Yes | Affects coupling and how consumers use data |
| Choosing after-commit and asynchronous listener execution | Yes | Affects transactions, latency, and testing approach |
| Choosing a persistent Event Publication Registry | Yes | Affects publication recovery across restarts |
| Choosing to externalize events to Kafka or another broker | Yes | Affects topology, contracts, security, and operations |
| Choosing retry, idempotency, and dead-letter policies | Yes | Affects reliability and side effects |
| Renaming a local variable inside a listener | Usually no | Does not alter architecture or contracts |
| Adjusting log formatting to match an agreed convention | Usually no | Can follow standard coding guidelines |
| Changing serializers or schemas in a way that affects consumers | Yes | Can break compatibility and replay |

Smaller decisions can still be noted inside an existing ADR if they are consequences of that decision. Avoid creating excessive documentation for choices with no architectural impact.

## 4. Principles for writing ADRs

A useful ADR should follow these principles:

1. **One primary decision:** each ADR addresses one clearly scoped question. If two decisions are independent, split them into two ADRs and link them.
2. **Write at decision time:** capture context and options while the team still remembers why they were evaluated.
3. **State alternatives:** record considered options and why they were rejected, avoiding recording only the final outcome.
4. **Document practical consequences:** include costs, constraints, operational work, and risks.
5. **Use concrete language:** name modules, event types, transaction boundaries, consumers, and applicability conditions.
6. **Preserve history:** when a decision changes, create a new ADR superseding the old one rather than rewriting the past.
7. **Keep traceable:** link the ADR to related code, schemas, tests, dashboards, or issues.

An ADR does not need to be long. A straightforward decision may need only one page, provided it gives readers enough information to understand context and consequences.

## 5. Standard structure of an ADR

A practical structure may include:

| Section | Question to answer |
| --- | --- |
| ID and title | What is this decision? |
| Status | Proposed, accepted, rejected, or superseded? |
| Date and deciders | When was the decision recorded and who is accountable? |
| Context | What is the current problem and background? |
| Decision drivers | Which criteria matter? |
| Options considered | Which alternatives were evaluated? |
| Decision | Which option did the team choose and what is its scope? |
| Consequences | What are the benefits, costs, risks, and follow-up tasks? |
| Validation | How do we verify the decision is implemented properly? |
| References | Where are related code, schemas, tests, dashboards, or ADRs located? |

Not every ADR needs the same length. Irrelevant sections can be omitted, yet Context, Decision, Consequences, and Status should always remain clear.

## 6. ADR lifecycle and statuses

Statuses tell readers what stage a decision is in:

| Status | Meaning |
| --- | --- |
| Proposed | Currently proposed and awaiting review |
| Accepted | Approved and represents the active implementation direction |
| Rejected | Considered and not chosen |
| Deprecated | No longer recommended for new work, though it may still exist in the system |
| Superseded | Replaced by another ADR |

A typical flow:

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Accepted
    Proposed --> Rejected
    Accepted --> Deprecated
    Accepted --> Superseded
    Deprecated --> Superseded
~~~

Do not mark an ADR `Accepted` merely because code was merged if responsible stakeholders have not reviewed the decision. Conversely, if a decision has been accepted while implementation is still underway, the ADR can still be Accepted with implementation status or follow-ups explicitly noted.

When an older ADR is replaced, update the old ADR's status and add a link to the new ADR. Keep the historical Context, Decision, and Consequences intact so readers can see which choices the system went through.

## 7. Documenting context and decision drivers

Context should describe the situation concretely enough for readers to understand why a decision was needed. For application events, you can include:

- Emitting module and consuming modules or services.
- Business flow and invariants to protect.
- Current events, payloads, and transaction boundaries.
- Traffic volume, latency, and recovery requirements.
- Security, personal data, and retention constraints.
- Existing consumers or deployed versions.

Decision drivers are the criteria used to compare options. For example:

- Preserve module boundaries and reduce compile-time coupling.
- Never emit events for rolled-back transactions.
- Recover listeners after application restarts.
- Prevent consumers from producing duplicate side effects on retries.
- Support schema changes without forcing all consumers to deploy simultaneously.
- Observe backlogs and investigate failed events.

Avoid generic Context statements such as "the system needs more flexibility." Describe the observable problem and the impact of leaving it unsolved.

## 8. Comparing options and recording trade-offs

An ADR should show that the team evaluated realistic alternatives. For example, when designing an event payload:

| Option | Benefits | Costs or risks |
| --- | --- | --- |
| Publish JPA entity directly | Minimal initial mapping code | Leaks persistence model, lazy loading, serialization, and coupling |
| Publish aggregate ID only | Small payload, minimal data exposure | Consumers must re-query; read data may reflect state newer than event time |
| Publish immutable DTO with minimal snapshot | Clear contract, consumers have event-time data | Requires schema/version management and careful field selection |

Do not list only the advantages of the chosen option. Record what is traded off as well—for instance, DTOs must be maintained as business rules evolve, or snapshots may contain sensitive data requiring protection.

## 9. Event decisions commonly worth documenting

In a Spring Modulith module, the following topics often warrant their own ADRs when they affect multiple components:

### 9.1. Event boundaries and ownership

Specify which module owns the business fact and which contract is published. Consumers should depend on event DTOs or public APIs; they must not depend on internal entities, repositories, or implementations of the emitting module.

### 9.2. Publication timing and transactions

Specify which transaction publishes the event, whether listeners run synchronously or asynchronously, whether post-commit execution is required, and what happens on rollback. For listeners using `@ApplicationModuleListener`, describe post-commit behavior and listener transaction handling per the active Spring Modulith configuration.

### 9.3. Payloads and schemas

Document why IDs or snapshots were chosen, published fields, units, timezones, nullability, sensitive data, and versioning rules. For integration events, record type identifiers and serialization contracts.

### 9.4. Reliability and recovery

Document publication tracking mechanisms, persistence, retry budgets, backoff, idempotency, ordering, quarantine, and resubmission procedures. Distinguish retrying dependency calls inside a listener from recovering publications via the registry.

### 9.5. Externalization and routing

Record which events are externalized, logical destinations, brokers/topics, partition keys or routing keys, consumer owners, and handling of unsupported message versions.

### 9.6. Security and retention

Record which data is permitted to leave the module, encryption, access controls, retention for publications/messages/DLTs, and how sensitive data is kept out of logs.

### 9.7. Observability

Document required metrics, log fields, trace context, SLOs, and alerts. Define who monitors pending publications, oldest pending age, listener failures, and consumer lag.

## 10. Example ADR: publishing OrderConfirmed as an immutable DTO

The following example illustrates a complete ADR for a payload decision. IDs, dates, and team names are sample data; real projects should use their own conventions and accountable owners.

### ADR-017 — Use an immutable DTO for the OrderConfirmed event

**Status:** Accepted  
**Date:** 2026-11-25  
**Deciders:** Orders team and Inventory team  
**Scope:** Event contract between the Orders module and internal consumers needing to know an order was confirmed

#### Context

The Orders module emits an event when an order transitions to CONFIRMED. The Inventory module and several projections need the order ID, confirmation timestamp, and amount at that moment. Previously, listeners received the JPA entity `Order` directly, coupling consumers to `Customer` and `OrderLine` associations and risking lazy-loading failures after the source transaction ended.

#### Decision drivers

- Consumers must not depend on the Orders persistence model.
- Events must be safe for asynchronous processing and retries.
- Consumers need a snapshot of the amount at confirmation time.
- Payloads must contain only required data and exclude unrelated personal details.

#### Options considered

1. Publish the JPA entity `Order`: less mapping code, but creates coupling and lazy-loading/serialization risks.
2. Publish `orderId` only: small payload, but consumers must re-query; results may reflect state newer than when the event fired.
3. Publish an immutable DTO with ID and minimal snapshot: requires maintaining a contract, yet preserves event meaning at emission time.

#### Decision

Select option 3. The V1 event contract uses an immutable record:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmedV1(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        Instant occurredAt,
        BigDecimal totalAmount,
        String currency) {
}
~~~

The publisher constructs the DTO from the aggregate inside the transaction after confirming the order. Listeners receive the DTO and do not access internal Orders entities or repositories. If a consumer needs current state, it uses the public Orders query API; if it needs values at event time, it uses the snapshot in the payload.

#### Consequences

**Positive:**

- Consumers do not depend on Orders entities or JPA relationships.
- The payload is independent of persistence contexts and is serializable.
- The snapshot preserves the exact amount at confirmation time.
- Event ID and aggregate version support idempotency and ordering detection.

**Trade-offs and responsibilities:**

- The Orders team must maintain the contract and manage versions on incompatible changes.
- Consumers must clearly distinguish which fields use the snapshot vs. which require querying current state.
- Payloads still require access controls and retention governance.
- Listeners must handle duplicate events idempotently.

#### Validation

- Module tests verify the publisher emits the expected DTO and does not publish entities.
- Serialization contract tests verify V1 payloads can be deserialized.
- Listener tests verify DTO processing after commit.
- Retry tests verify repeating an event ID creates no duplicate side effects.
- Module boundary tests verify consumers do not depend on internal Orders repositories.

#### References

- Event type: `OrderConfirmedV1`.
- Publisher: order confirmation use case in the Orders module.
- Consumer: projection/listener in the Inventory module.
- Event contract tests and module boundary tests.

This ADR decides contract shape. Independent decisions—such as which broker to externalize to, how many retries to configure, or retention duration—can be recorded in separate ADRs linked to ADR-017.

## 11. Reusable ADR template

You can use the following template for upcoming event decisions:

~~~markdown
# ADR-NNN — <Decision title>

**Status:** Proposed | Accepted | Rejected | Deprecated | Superseded
**Date:** YYYY-MM-DD
**Deciders:** <Accountable roles or teams>
**Scope:** <Affected modules, events, or consumers>

## Context

<The problem, current background, and why a decision is needed.>

## Decision drivers

- <Criterion 1>
- <Criterion 2>

## Options considered

1. <Option A>: benefits and limitations.
2. <Option B>: benefits and limitations.

## Decision

<Chosen option, scope of applicability, and concrete rules.>

## Consequences

### Positive
- <Benefits>

### Negative / trade-offs
- <Costs, constraints, or risks>

### Operational impact
- <Metrics, retries, retention, runbooks, or migrations>

## Validation

- <Tests or verification criteria>

## References

- <Related code, contracts, schemas, dashboards, or ADRs>
~~~

The template is a starting point, not a rigid form. Adapt sections to fit the decision, without omitting context, alternatives, and consequences.

## 12. Organizing ADRs in a repository

Place ADRs in a discoverable location under version control. For example:

~~~text
docs/
  decisions/
    README.md
    ADR-001-event-contract-ownership.md
    ADR-002-async-listener-after-commit.md
    ADR-003-event-publication-persistence.md
    ADR-017-order-confirmed-immutable-dto.md
~~~

A `README.md` index can list IDs, titles, statuses, and links to ADRs. File names and IDs should remain stable; do not change an ID simply because a title was edited.

For large modules, ADRs can live alongside the module's architecture docs or in a repository-wide ADR directory. What matters is that the team knows where decisions live and can search by event type, module, or topic.

Do not leave ADRs solely in unversioned chats, emails, or meeting notes. Those channels support discussion, whereas accepted decisions need an authoritative source.

## 13. Linking ADRs to code and operations

An ADR is only valuable when it can be cross-checked against the running system. Link to:

- The decided event record or schema.
- Relevant publishers and listeners.
- Configuration for `@ApplicationModuleListener`, `@Externalized`, or corresponding adapters.
- Module boundary tests and contract tests.
- Dashboards, metrics, alerts, and runbooks.
- Prior or superseding ADRs.

When implementation diverges from a decision, clarify whether it is a temporary deviation, an unfinished rollout, or a new decision. Never leave an Accepted ADR describing a changed system without an updated link.

## 14. Revisiting and superseding decisions

A decision may need re-evaluation when:

- Traffic volume or latency requirements shift significantly.
- New consumers or new external systems appear.
- Event contracts require a new version.
- Security or retention policies change.
- A dependency or broker no longer fits.
- Retries/backlogs frequently breach SLOs.
- Frameworks or persistence adapters change how publications are handled.

When revisiting, use the old ADR as context. If keeping the decision, document why it continues to hold as needed. If changing, create a new ADR, explain the new factors, and mark the previous ADR Superseded. Update the link from the old ADR to the new ADR.

Do not edit historical content to make an old decision look as though it chose the current option from the start. Honest history helps teams understand why the architecture evolved.

## 15. Mistakes to avoid

- Recording a decision without recording context or the problem being solved.
- Recording only the chosen option while omitting alternatives.
- Omitting trade-offs, operational costs, or risks.
- Cramming multiple independent decisions into one oversized ADR.
- Creating an ADR for every minor code change, making docs hard to browse.
- Leaving an ADR as Proposed while readers assume it is already accepted.
- Rewriting old ADRs when architecture changes, erasing history.
- Failing to link ADRs with code, schemas, tests, and runbooks.
- Recording a choice like `@ApplicationModuleListener` without stating rationale, transaction boundaries, and consequences.
- Confusing ADRs with event logs or application event payloads.

## 16. Checklist before accepting an ADR

Before moving an ADR to Accepted, confirm:

- The problem and decision scope are described concretely.
- The event-owning module and affected consumers are identified.
- Decision drivers reflect business and operational requirements.
- Realistic alternatives were evaluated.
- Rationale and trade-offs are stated clearly.
- Consequences for transactions, listeners, registry, externalization, or brokers are evaluated where relevant.
- Retries, idempotency, ordering, versioning, and security are addressed when impacted.
- Verification exists via tests, metrics, or operational criteria.
- Accountable owners and links to related docs/code are included.
- Responsible reviewers have reviewed and accepted the decision.

## Conclusion

Documenting decisions preserves context and rationale across many changes to an application-events architecture. Use ADRs to describe a cleanly scoped decision, stating context, criteria, alternatives, the chosen option, and consequences. With Spring Modulith, prioritize documenting decisions affecting module boundaries, transactions, listeners, payloads, the publication registry, externalization, retries, versioning, and operations. Keep ADRs in the repository, linked to code and tests, and create a new ADR whenever an older decision is superseded. That way, teams understand not only what the system does, but why it was designed that way.
