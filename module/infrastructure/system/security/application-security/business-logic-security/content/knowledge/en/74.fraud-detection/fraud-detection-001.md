# Fraud signal collection: collecting fraud signals from business flows

## 1. Objectives and scope

Fraud signal collection is the process of collecting structured observations to detect and investigate potentially fraudulent behavior. The data must describe the actor, action, target object, business context, outcome, and trustworthiness of each source.

This lesson belongs to the **Fraud Detection** chapter of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`. The scope covers collecting signals related to approval bypass, price tampering, unauthorized actions, duplicate requests, and product benefit abuse. Signals are tied to business invariants, state machines, object-level authorization, transactions, and idempotency.

After this lesson, learners will be able to:

- Translate a business abuse hypothesis into a catalog of data to collect.
- Distinguish client-claimed data from backend-confirmed events.
- Design schemas, identifiers, and data provenance for event correlation.
- Accurately record attempts, committed changes, and external outcomes without double-counting.
- Handle late-arriving events, missing data, and pipeline failures.
- Minimize sensitive data and test against signal tampering.

The event names, identifiers, time windows, and figures in this lesson are design examples. They must be adapted to each product and are not universal fraud detection thresholds.

## 2. Distinguishing events, signals, features, decisions, and labels

If every anomalous record is labeled as "fraud", the system becomes hard to explain and difficult to evaluate for errors. It is necessary to distinguish these concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| Observed event | Something recorded by a data source | Backend rejects a refund request for exceeding the limit |
| Signal | An observation potentially useful in risk assessment | Multiple rejections due to exceeding the limit |
| Feature | A quantity computed according to a specific definition | Number of rejected attempts for an account in 15 minutes |
| Decision | Outcome of a policy or evaluator | Require additional verification or escalate for human review |
| Outcome label | A conclusion with its own source and status | Case investigated, suspicion confirmed or refuted |

An IP address used by multiple accounts may come from a corporate or mobile network. A resent request may be due to a lost connection. Those observations are valuable with context, but they do not prove an individual committed fraud.

Conversely, a strict invariant such as "never refund beyond the permitted amount" must be enforced by the backend even when no suspicious signals are present. Data collection supports risk assessment and investigation; it does not replace authorization, limit, or state checks.

## 3. Starting from business abuse hypotheses

Before adding logs, identify the behavior to observe and which decisions can use that data. Logging entire requests easily generates large amounts of sensitive data while still lacking business context.

| Abuse hypothesis | Required events and data | What must be distinguished |
| --- | --- | --- |
| Skipping approval steps | Requested action, server state, proposal version, approval check result | Out-of-order calls vs. a valid pending proposal |
| Tampering with price or benefit | Client-claimed price, server-computed price, policy version, rejection reason code | Stale displayed price vs. intentionally altered price |
| Unauthorized action | Authenticated principal, allowed tenant scope, action, authorization result | Client-supplied object ID vs. authorized object |
| Resubmitting to claim benefits multiple times | Attempt, command, business obligation, idempotency result | Network retries, redelivered events, and new transactions |
| Multiple accounts claiming the same promotion | Benefit claims, campaign, links with trusted provenance | One person with multiple accounts vs. multiple users sharing a network |
| Abuse of internal tools | Actual employee, workload, grant, approval, target object, outcome | Initiator vs. executing service account |

[OWASP API6:2023](https://api-security.owasp.org/editions/2023/en/0xa6-unrestricted-access-to-sensitive-business-flows/) describes the risk when sensitive flows are over-exploited, even through technically valid operations. Therefore, the signal catalog should align with the flow's value and rules, rather than only counting HTTP errors or malicious input patterns.

For each hypothesis, explicitly document the data owner, originating source, criticality level, data latency requirements, and impact if data is missing. If a field does not serve a defined hypothesis or investigation, reconsider whether it genuinely needs to be collected.

## 4. Signal sources and trust levels

### 4.1. Recording provenance per field group

An event emitted by the backend can still contain client-claimed values. Authenticating the producer does not turn its entire payload into proven fact.

| Source | Example | Assurances and limitations |
| --- | --- | --- |
| Verified auth context | Actor, workload, internal auth session | Represents the identity the system authenticated; account takeover remains possible |
| Business service | State, server-computed price, limits, check results | Authoritative within its domain at the time of observation |
| Database or transaction ledger | Command, reservation, committed outcome | Must bind to the right version or read timestamp |
| Controlled ingress | Observed source address, route, receive timestamp | Depends on proxy chain configuration and connection termination point |
| Client | Device ID, user agent, UI interactions, timezone | Can be spoofed, omitted, or replayed |
| External provider | Transaction result, payment method reference | Requires source verification, replay protection, and understanding of data semantics |
| Investigation team | Case label, evidence, conclusion reason | Has a workflow, timestamp, and possibility of revision |

A webhook with a valid signature helps prove the source and integrity under the provider's mechanism. It does not by itself prove the user is the cardholder or that a transaction is guaranteed free of fraud.

OWASP notes that data from other trust boundaries can be missing, modified, forged, or replayed in the [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html). The design below uses data provenance to keep those boundaries explicit.

### 4.2. IP addresses and device information

The source address must be captured at a trusted observation point. If using forwarded headers through proxies, trust only configured proxies and apply consistent chain parsing rules. Do not treat an arbitrary `X-Forwarded-For` value from the Internet as a verified IP.

A browser-sent device ID is a client-provided correlation identifier. Users can clear browser storage; attackers can also generate many distinct IDs. Device fingerprints can change, collide, or be affected by browsers and shared devices. Record the method version and appropriate assurance level.

If an enrichment service infers location from an IP, that result is an inference with its own source and timestamp. It is not equivalent to a user's verified physical location.

### 4.3. Tenant scope must come from authorization checks

`tenantId` used for data partitioning must not be taken directly from an unverified header. The backend establishes the tenant through the authenticated context, trusted route mapping, and authorized object relationships.

When a user in tenant A attempts to access an unauthorized resource, the rejection event should not leak the owner or data of tenant B. A protected request reference and generic reason code may be recorded alongside the actor's authorized scope.

If the tenant cannot be determined, mark the scope as unresolved. Do not assign a default tenant and allow the event into that customer's data store.

## 5. Event semantics and identifiers to separate

### 5.1. Naming by what actually occurred

An illustrative event catalog for refunds:

| Event | What is asserted |
| --- | --- |
| `refund.attempt.observed` | Backend processed an attempt; outcome specifies the result |
| `refund.command.submitted` | A new refund proposal committed into pending review state |
| `refund.approval.recorded` | An approval or rejection decision was persisted |
| `refund.execution.accepted` | The system accepted a valid execution |
| `refund.provider.result.verified` | A result from the provider was authenticated and reconciled |
| `refund.succeeded` | The business domain recorded a successful refund per defined criteria |

`submitted` does not yet mean approved; `accepted` does not yet mean the provider finished processing. An HTTP 200 or 202 status code is insufficient to infer that funds were refunded.

Attempt outcomes can be `ACCEPTED`, `REJECTED`, `IDEMPOTENT_REPLAY`, or `SYSTEM_ERROR`, with clear definitions. Infrastructure errors should not be converted into business rejections because the two cases produce different signals.

### 5.2. Do not use a single ID for everything

| Identifier | Unit represented | Key rule |
| --- | --- | --- |
| `eventId` | A single event record | Keep unchanged when the broker redelivers the same event |
| `requestId` | A server-received request | Do not trust client-sent values for security purposes |
| `attemptId` | One business processing attempt at a defined boundary | A new retry request is typically a new attempt |
| `commandId` | A business command or proposal | Remain stable when resending the same valid intent |
| `obligationId` | An entitlement or obligation to fulfill | Helps prevent multiple commands from consuming the same obligation |
| `executionId` | An execution with side effects to track | Links to the provider and reconciliation |
| `correlationId` | A group of related activities | Useful for tracing; not proof of authorization |
| `aggregateVersion` | Version of the business object | Ordered only within the defined object scope |

A client sending the same request three times may generate three attempts but only one command. A broker delivering the same event three times is still one event. A long-lived command transitioning through multiple states does not become multiple successful transactions.

The raw idempotency key does not necessarily need to enter analytical data. An internal command ID or protected reference can be used, sufficient for correlation without duplicating unnecessary information.

## 6. Event schema with business context

### 6.1. Envelope and event-type-specific fields

An envelope should include schema version, event type, producer, timestamps, scope, correlation identifiers, and data classification. Business fields are defined per event type; do not create an arbitrary map dumping the entire request.

The mock example below records a rejected refund proposal. Monetary amounts are represented as integers in the currency's smallest minor unit; in this VND example, one unit equals one dong.

```json
{
  "schemaVersion": 1,
  "eventId": "EVT-932",
  "eventType": "refund.attempt.observed",
  "producer": {
    "service": "refund-service",
    "sourceKind": "APPLICATION_SERVER"
  },
  "occurredAt": "2026-11-22T10:00:00.120Z",
  "observedAt": "2026-11-22T10:00:00.100Z",
  "ingestedAt": "2026-11-22T10:00:00.480Z",
  "tenantId": "TENANT-A",
  "actor": {
    "accountRef": "ACCOUNT-61",
    "identitySource": "VERIFIED_AUTH_CONTEXT"
  },
  "requestId": "REQ-212",
  "attemptId": "ATT-212",
  "correlationId": "CORR-401",
  "commandId": null,
  "target": {
    "paymentRef": "PAY-481"
  },
  "requestClaim": {
    "requestedAmountMinor": 800000,
    "currency": "VND"
  },
  "serverSnapshot": {
    "snapshotVersion": 25,
    "capturedAmountMinor": 1200000,
    "confirmedRefundAmountMinor": 300000,
    "activeReservationAmountMinor": 200000,
    "remainingAmountMinor": 700000,
    "currency": "VND"
  },
  "network": {
    "sourceIpRef": "IPREF-72",
    "source": "TRUSTED_INGRESS",
    "keyVersion": "fraud-link-key-3"
  },
  "clientSignals": {
    "deviceRef": "DEVREF-12",
    "assurance": "CLIENT_CLAIM"
  },
  "outcome": "REJECTED",
  "reasonCode": "REFUND_LIMIT_EXCEEDED",
  "businessPolicyVersion": "refund-policy-7"
}
```

`requestClaim` records what was requested; it does not assert that the amount is valid. `serverSnapshot` contains the consistent values the backend used at check time. The remaining limit is `1,200,000 - 300,000 - 200,000 = 700,000 VND`, lower than the proposed 800,000 VND.

`commandId` is null because no new proposal was created. `snapshotVersion` is usable only if the data model genuinely provides a version representing the entire snapshot; otherwise, use a consistent snapshot mechanism and appropriate metadata instead of fabricating a fake version number.

In the example, the collector adds `ingestedAt` upon receipt. The producer does not self-declare the collector's ingestion time. The IP and device references are illustrative values, not real IP addresses or device information.

### 6.2. Schema rules

Event contracts must specify:

- Required fields, data types, length limits, and allowed value sets.
- Provenance of each field group, and how unknown and not-applicable fields are represented.
- Currency, monetary unit, normalization rules, and overflow handling.
- Semantics of states, outcomes, and reason codes; do not use free-form error messages as classification codes.
- Compatibility rules when adding fields or changing semantics.
- Schema owner, versioning, and handling behavior for invalid events.

Do not use `0`, an empty string, or `false` to simultaneously represent "none", "could not collect", and "not applicable". A system that did not observe device data must preserve a missing-data state rather than concluding the device is low risk.

## 7. Placing collection points close to business decisions

### 7.1. Illustrative pipeline

```mermaid
flowchart TD
    A[Request and client source] --> B[Ingress and authentication]
    B --> C[Business service: authorization, state, limits]
    C --> D[(Committed changes and outbox)]
    C --> E[Journal for rejected attempts]
    D --> F[Collector authenticates producer and validates schema]
    E --> F
    G[Verified webhooks and reconciliation] --> F
    F --> H[Deduplicate redelivered events and normalize]
    H --> I[(Access-controlled event store)]
    H --> J[Features with windows, timestamps, and quality]
    I --> K[Investigation and outcome labels]
    J --> L[Policy-based risk evaluation]
```

Ingress helps observe traffic, but typically does not know the server-computed price, which version an approval was bound to, or whether a transaction committed. Business services must emit events with those semantics.

[OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html) recommends recording the subject, resource, action, result, and business context for operations that grant value, change privileges, or move funds. In this design, those fields are formalized into an event contract.

### 7.2. Successful changes travel with the transaction

If a proposal commits but its event is lost, the analytics system may miss critical activity. If an event is emitted before commit and the transaction rolls back, the system may count an action that never existed.

A transactional outbox resolves the link between internal state changes and the intent to emit an event: the same transaction persists both the business record and the outbox entry. A worker dispatches the outbox afterward with retries and backlog monitoring.

There is no need to hold the transaction open while calling a remote collector or broker. An outbox also does not by itself guarantee exactly-once consumer processing; the receiving layer must still handle redelivery.

### 7.3. Rejected attempts must survive rolled-back transactions

A failed check can be an important signal. If a rejection event lives inside the same rolled-back transaction, it gets erased too.

The Java pseudocode below illustrates a collection point for **submitting a refund proposal**, not executing the refund. Repositories, locking mechanisms, authorization checks, and the journal require real implementations; this snippet is not standalone runnable code.

```java
RefundReceipt submitRefund(
        RefundRequest input,
        TrustedRequestContext requestContext) {

    try {
        return transactions.required(() -> {
            PaymentContext payment = repository.loadAuthorizedAndLock(
                    requestContext.principal(), input.paymentId());
            RefundIntent intent = canonicalizeOnServer(payment, input);

            RefundCommand previous = commands.findByScopedRequestKey(
                    payment, input.requestKey());
            if (previous != null) {
                previous.requireSameIntent(intent);
                outbox.append(events.attemptObserved(
                        requestContext, previous, IDEMPOTENT_REPLAY));
                return previous.receipt();
            }

            businessRules.requireSubmissionAllowed(payment, intent);
            RefundCommand command = commands.createPendingReview(
                    payment, intent, input.requestKey());

            outbox.append(events.commandSubmitted(command, requestContext));
            outbox.append(events.attemptObserved(
                    requestContext, command, ACCEPTED));
            return command.receipt();
        });
    } catch (ExpectedDecisionRejection rejection) {
        // Here the business transaction has already rolled back.
        // Extract only permitted reason codes and snapshots for the event.
        attemptJournal.appendDurablyOrApplyFailurePolicy(
                events.safeRejectedAttempt(requestContext, rejection));
        throw rejection;
    }
}
```

A new command event is emitted only when a new proposal is created. A valid resubmission may produce an attempt with outcome `IDEMPOTENT_REPLAY`, without emitting another `command.submitted`.

Checking limits at submission time is insufficient to protect later execution. At approval and execution time, the backend must re-verify permissions, state, limits, and approvals against current data according to business rules.

`safeRejectedAttempt` must use data approved for logging, especially when the rejection cause is an authorization failure. Do not put entire objects, raw requests, stack traces, or exception messages containing secrets into events. Infrastructure errors and unparseable requests need corresponding collection points at the processing boundary with separate classification.

The rejection journal must also have a predefined failure policy. If it fails to write, the system must emit a quality signal and behave according to criticality; never silently assume data remains complete.

## 8. Preventing double-counting and separating units of measurement

### 8.1. Redelivery of the same event

A broker or outbox may deliver the same event multiple times. Collectors or consumers need an authenticated producer identity and stable `eventId`, then process idempotently within the defined scope.

One model can use a unique key `(producer_id, event_id)`. A producer must not arbitrarily emit events under another service's identity. If the same key arrives with different content, record a conflict and route it for inspection; do not silently overwrite.

Marking processed and updating counters must use a consistent mechanism. If a counter updates without persisting the deduplication marker, redelivered events will be counted again. If the marker is saved first and the update is lost, data will be missing.

Deduplication retention must match replay capabilities and operational latency. For historical replays beyond that window, use a rebuild workflow with a separate namespace or computation version to avoid adding counts back into live features.

### 8.2. Request retries and commands are different

| Phenomenon | Attempt count | New command count | Successful refund count |
| --- | --- | --- | --- |
| A request creating a new proposal | Increment by one attempt | Increment by one command | Not incremented yet |
| New request resending the same valid proposal | Increment by one attempt with replay outcome | No increment | Not automatically incremented |
| Broker redelivering the same event | No additional increment via event deduplication | No increment | No increment |
| Verified success callback recorded for the first time | Per separate callback event contract | Does not recreate command | Increment per confirmed execution |
| Replayed success callback | Not treated as a new transaction | No increment | Do not increment again |

A client rotating its idempotency key may create a different request intent, yet it must still pass obligation checks and business invariants. Signal collection must preserve command–obligation links to detect or investigate cases where multiple commands contend for the same entitlement.

Do not name a feature generically as `refund_count` if it could be interpreted as attempts, proposals, executions, or successful refunds. The unit of measurement is part of the data contract.

## 9. Time, ordering, and late-arriving data

### 9.1. Timestamps have distinct meanings

- `observedAt`: when the server started observing or received the action per the event type's definition.
- `occurredAt`: when the business event or decision was recorded at the authoritative source.
- `ingestedAt`: when the collector received the event.
- `availableAt`: when the data or feature actually became available to the decision engine.

Client-supplied timestamps may be kept as a separate claim if needed, but must not replace server time. For external sources, store both the provider-reported timestamp and the system receipt time, along with verification status.

Synchronize and monitor clock skew across services. A single timestamp cannot establish a reliable global total order across all objects. Aggregate versions order events within an object scope; correlation and causation explain relationships between events.

### 9.2. Explicit window definitions

An illustrative feature:

```text
refund_limit_rejected_attempts_15m(account, tenant, t)
  = count of distinct attemptId values where:
      eventType = refund.attempt.observed
      outcome = REJECTED
      reasonCode = REFUND_LIMIT_EXCEEDED
      occurredAt in (t - 15 minutes, t]
```

This feature counts distinct attempts; it does not count successful commands. Before computing, redelivered copies of the same event must be deduplicated.

The design must also specify acceptable lateness bounds, how windows update upon late events, and how incomplete windows are represented. Provisional results followed by revisions may exist; feature consumers need to know that status.

An event arriving after the decision window can still be useful for investigation or historical recomputation. Never alter the original event to pretend it was known earlier.

### 9.3. Avoiding future data leakage in backtesting

When evaluating historical detection effectiveness, use only data that was available at decision time. Investigation findings or payment chargebacks arriving days later cannot be treated as features available at checkout time.

Therefore, store when data became known and the feature version alongside the actual event time. This is required for decision reconstruction even when the system uses only rules and has no machine learning models.

## 10. Feature contracts and linkage quality

Signal collection must ensure sufficient data to build features, without baking fraud conclusions into input fields. A feature contract should specify unit of measurement, source, scope, window, freshness, and missing-data behavior.

| Illustrative feature | Unit and source | Limitation to record |
| --- | --- | --- |
| Account age | Elapsed time from creation timestamp confirmed by account service | Do not use client-claimed creation date |
| Out-of-order attempts in 15m | Attempts rejected with invalid state transition code | Distinguish integration/UI bugs from abuse |
| `accountRef` linked to `deviceRef` in 10m | Distinct `accountRef` count within permitted scope | Device claims can be altered or shared |
| Refund obligations with multiple commands | Command–obligation relations from business service | Must define what constitutes the same obligation |
| Post-approval proposal edit frequency | Version change and approval invalidation events | A change can be a valid error correction |
| Payment state freshness | Time elapsed since last verification | Stale or unknown results require a quality flag |

Do not use IP, device, or payment method as absolute human identifiers. A linkage should carry relationship type, source, start/end or observation timestamps, and appropriate assurance level.

If using a provider-supplied payment method fingerprint, understand its comparison scope. The same method may be represented differently across providers or service scopes; a token string may be a payment secret and should not be treated as a safe analytical identifier.

Missing data is different from zero anomalous behavior. Features should carry states such as `AVAILABLE`, `MISSING`, `STALE`, `PARTIAL`, or `NOT_APPLICABLE`, along with update timestamps. If the pipeline lags, the evaluator must recognize that quality state instead of defaulting to 0.

Co-occurring signals also require source-aware interpretation. An IP address and a geolocation inferred from that same IP are not two independent pieces of evidence. Accounts sharing a corporate or household network must be included in false-positive testing.

## 11. Data protection and linkability

### 11.1. Collect only data serving defined purposes

Sensitive fields such as passwords, OTPs, session cookies, access tokens, secret keys, CVVs, and raw payment credentials must not enter the signal pipeline. Do not log full headers or request bodies just in case they are needed later.

For contact info, IPs, or device attributes, define the purpose, granularity, access controls, and retention period. Investigations needing finer details can be served by a separate evidence store with dedicated access controls and access logs.

Data in the example events uses internal references and mock values. Monetary amounts can still be sensitive business data, so never treat an entire event as public merely because it lacks a username.

### 11.2. Keyed references with explicit scope

If a sensitive value must be linked without storing the raw value in the feature store, HMAC with a protected key may be used. Input encoding must be canonical and unambiguous, for example:

```text
reference = HMAC(
  K_version,
  Encode([purpose, tenantId, identifierType, normalizedValue])
)
```

`Encode` must clearly delimit types and lengths; avoid naive string concatenation that can produce identical encodings for different tuples. Normalization must fit each data type to prevent collapsing two distinct values into a false link.

Plain hashes of low-entropy data like phone numbers are vulnerable to dictionary lookups. HMAC mitigates that when the key stays secret, yet still creates linkable data. Do not call such data fully anonymous.

`purpose` and tenant limit linkability by purpose and scope. If cross-tenant detection is required, design an explicit, authorized analytical scope rather than dropping tenant from the key and accidentally exposing data across customers.

Maintain `keyVersion`, key-usage authorization, and a key rotation plan. Upon rotation, the same value yields a new reference; without transition handling, windowed features will break links. Transition periods, linkability, and deletion requirements must be designed together.

### 11.3. Data lifecycle

Define separate retention periods for raw events, features, decision snapshots, investigation labels, and data exports. Expiration or deletion requests must account for caches, analytical replicas, derived data, and backups under the system's management mechanisms.

Encryption in transit and at rest, role- and tenant-based access control, access logging, export controls, and tamper/deletion protection are part of pipeline design. Permission to read aggregated features does not imply permission to read raw evidence or reverse references.

## 12. Operational reliability and resistance to data poisoning

### 12.1. Criticality tiers

| Data category | Illustrative collection mechanism | Failure behavior |
| --- | --- | --- |
| Critical committed business events | Transactional outbox | Do not commit the change if the required outbox write fails in this design |
| Critical rejected attempts | Separate durable journal | Apply defined failure policy and emit quality alert |
| Clicks or UI interaction timing | Separate telemetry channel, client trust level | May be dropped or sampled if usage contract permits |
| External outcomes | Verify, reconcile, store, and replay-protect | Keep unknown state and retry/reconcile per source contract |

If the central collector goes down while the outbox remains writable, business operations may continue per policy and sync later. If data for online decisions becomes too stale, surface freshness and select the predefined fallback for that action.

Do not default to disabling all controls when the risk assessment service is unreachable. Authorization, state, monetary, and deduplication invariants must still be enforced by the business service.

### 12.2. Attacks against collectors and feature stores

Attackers may send floods of device IDs, oversized fields, duplicate event IDs, future timestamps, or claims that another account performed suspicious activity. Therefore:

- Authenticate producers and restrict which event types each producer may emit.
- Separate client events from authoritative business events.
- Enforce schemas, size limits, allowed field sets, and safe log rendering.
- Apply rate and cardinality limits to prevent exhausting memory, storage, or computation windows.
- Monitor invalid events, ID conflicts, clock skew, and abnormal volume spikes.
- Protect investigation label ingestion channels so users cannot assign bad labels to other accounts.

Do not discard an entire security event over a single malformed optional field if the safe portion can be retained and the bad field flagged. Conversely, events missing mandatory identifiers or provenance must not enter authoritative counters directly.

Missing client telemetry may be intentional or simply due to script blockers, browser errors, or network loss. Preserve the missing state and context; do not conclude fraud solely from the absence of an easily tampered source.

### 12.3. Quality monitoring as part of the signal

Useful metrics include:

- Latency from `occurredAt` to `ingestedAt` and to feature availability, by source.
- Count, oldest age, and growth rate of unsent outbox entries.
- Rate of events missing required fields, failing schema checks, or from unauthenticated sources.
- Redelivered event count, same-ID content conflicts, and late-arriving events.
- Rate of `MISSING`, `STALE`, or `PARTIAL` features.
- Reconciliation of committed command counts against corresponding command event counts after a defined propagation delay.

Reconciliation should match tenant, source, command type, and window. Event emission lag is not necessarily data loss; distinguish backlog from permanent absence.

If sampling is forced under overload, explicitly record the source and sampling rate. Counters requiring exact totals must not silently read sampled data as complete data. Events critical for invariants and investigations need dedicated priority policies.

## 13. End-to-end example: three submissions, one proposal

Suppose a customer submits a valid refund proposal. The first response is lost, so the app resends twice with the same intent and properly scoped idempotency key.

**First attempt:** backend creates command `RCMD-19` in pending review state. The transaction commits one `refund.command.submitted` event and one `refund.attempt.observed` event with outcome `ACCEPTED`.

**Second and third attempts:** backend recognizes the existing command, verifies matching intent, and returns the current result. Each attempt emits a new attempt event with outcome `IDEMPOTENT_REPLAY`; no new command is created.

**Redelivery:** the broker redelivers the `command.submitted` record twice more. All three deliveries of the same event are deduplicated into a single business event.

Observed counts:

| Metric | Value |
| --- | --- |
| Attempts processed by backend | 3 |
| Attempts with replay outcome | 2 |
| New commands | 1 |
| Distinct `command.submitted` events | 1 |
| Successful refunds at this point | No confirmed success outcome yet |

If a feature only counts messages received from the broker, it may falsely report multiple proposals. If it only counts commands, it misses that the client had to retry. Keeping both layers with clear units enables accurate analysis.

Another scenario is a client changing keys to create multiple commands for the same obligation. Here, business constraints must prevent repeated benefit consumption; command–obligation data and rejected attempts aid investigation. Merely raising a risk score while still allowing repeated payouts fails to protect the invariant.

## 14. Outcome labels and decision reconstruction

Investigation labels must be separated from observed events, carrying human or system creator, evidence, timestamp, version, and statuses such as under review, confirmed, or revised.

A payment dispute does not automatically equate to confirmed fraud. A record without complaints does not prove legitimacy either. Outcome categories must be defined according to the product's workflow.

If reviewers conclude solely based on alerts generated from those very features, using that conclusion as independent ground truth creates a bias loop. Record evidence provenance and separate business labels from automated system decisions.

To reconstruct a decision, retain the rule or model version, features used, data availability timestamps, quality status, and input event references per retention policy. This supports explanation and false-positive/false-negative evaluation without requiring every raw input to be copied into every decision record.

## 15. Testing signal collection and rollout plan

Tests must use mock data in a controlled environment. The goal is to prove data semantics and quality alongside detecting suspicious patterns.

| Test scenario | Result to verify |
| --- | --- |
| Client sends forged actor or tenant | Authoritative actor and scope are not overwritten |
| Spoofed `X-Forwarded-For` outside trusted proxy chain | Claim is not promoted to a verified IP address |
| Client directly submits `refund.succeeded` event | Rejected from authoritative business sources |
| Unauthorized resource access | Safe rejection signal emitted without leaking other tenant data |
| Command creation transaction rolls back | No event asserts the command committed |
| Business rejection triggers rollback | Rejection journal still persists under its separate contract |
| Resending the same valid request | Replay attempt recorded, no extra command created |
| Broker redelivers the same event | Features do not inflate from duplicate messages |
| Same event ID with different payload | Conflict tracked, not silently overwritten |
| Late events or clock skew | Quality flagged and windows handled per contract |
| Missing device claim or enrichment source | Feature represents missing data, not defaulted to zero risk |
| Multiple users sharing an IP or device | Preserves observed relationship without merging into one person |
| Oversized fields or control characters | No log injection, UI breakage, or unbounded resource growth |
| Collector outage and recovery | Backlog monitored, safely replayed, and reconciled |
| HMAC key version rotation | Knows which linkage scopes persist, break, or transition |
| Data deletion or expiration | Replicas and features handled per defined lifecycle |
| Investigation result arrives days later | Does not leak into features treated as known at past decision time |
| Producer changes schema | Consumer remains compatible or rejects controllably with operational signal |

A practical rollout sequence:

1. Select a valuable flow to protect and document its abuse hypotheses.
2. Define events, identifiers, per-field-group provenance, and fields to strip.
3. Collect valid outcomes, rejections, and replays with clear semantics.
4. Add outbox, separate journal, schema validation, and redelivery deduplication.
5. Reconcile completeness against business records before driving user-impacting decisions.
6. Monitor in observation mode, evaluate legitimate behaviors with similar patterns, and tune quality.
7. Connect features to enforcement policies, investigation workflows, and label revision processes.

The target output is a dataset whose provenance, semantics, timing, and completeness can be explained. When a signal spikes, investigators must be able to tell whether it reflects multiple attempts, multiple business intents, realized effects, or simply a pipeline bug.
