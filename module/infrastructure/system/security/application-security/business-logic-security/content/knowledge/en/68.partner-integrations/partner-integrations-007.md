# Partner action audit — Auditing partner actions

A partner reports that inventory changed unexpectedly. Access logs show only that a credential called `PATCH /partner/offers/...` and received HTTP 200. That alone cannot answer: whom the credential represented, which tenant the data belonged to, under what permission the action was allowed, which values actually changed, and whether the request was an initial call or a retry.

**Partner action audit** is the structured recording of partner-related actions so authorization decisions and business impacts can be reconstructed. It is especially critical when investigating price tampering, approval bypasses, unauthorized actions, ownership transfers, or duplicate requests.

This lesson belongs to the **Partner Integrations** chapter of module **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY**. The focus is designing audit trails tied to business invariants, state machines, object-level permissions, transactions, and idempotency.

After this lesson, learners will be able to:

- Design audit events distinguishing intent, authorization decisions, and actual outcomes.
- Ensure critical changes never commit without corresponding audit records.
- Track retries, webhooks, and background tasks without double-counting business effects.
- Protect audits from tampering, leaks, and forged caller-supplied data.
- Define test cases proving audit trails accurately reflect business reality.

## 1. Audits must answer business questions

Suppose a platform serves multiple tenants and integrates multiple suppliers. Partner A may update stock on A's offers in tenant T1. A may only propose prices; the platform retains authority to approve official prices.

A log line like this has very limited diagnostic value:

~~~text
INFO partner update successful
~~~

Even a more detailed message can be misleading:

~~~text
partner=A action=UPDATE status=SUCCESS resource=offer-42
~~~

If logged before commit, `SUCCESS` can persist even if the transaction rolls back. If `partner=A` came from the body, the caller could impersonate A in the audit trail.

Useful audits must answer at least six groups of questions:

| Group | Questions |
|---|---|
| Principal | Who was authenticated, with which credential, acting on behalf of another party? |
| Scope | Which tenant, integration, partner, and resource were involved? |
| Action | What business operation was attempted, and on which fields? |
| Authorization basis | Which policy, scope, ownership, or grant was evaluated? |
| Outcome | Denied, blocked by invariant, committed, or still undetermined? |
| Correlation | How do request, operation, retries, background jobs, and side effects connect? |

Audits record **events for which the system holds confirmed evidence**. A payment-send intent is not proof funds moved; an accepted export command is not proof the file was downloaded.

## 2. Distinguish audit from other telemetry types

| Data type | Primary purpose | Limitations |
|---|---|---|
| Access log | Record HTTP exchanges | Does not know whether business changes committed |
| Application log | Error diagnosis and operations | Content varies with log levels and implementation |
| Trace | Track execution paths and latency | Often sampled; does not guarantee audit completeness |
| Business audit | Reconstruct actions, permissions, and impact | Requires dedicated schema, durability, and access controls |
| Data version history | Store values over time | May lack actor, authorization decision, and denied requests |

These types may share `trace_id` or `attempt_id`, yet none replaces the others.

Database triggers can also capture row changes, but triggers do not inherently know the true partner principal, which policy allowed it, or requests denied before reaching the database. If context is passed to triggers, it must be server-managed and cleanly reset across connection pools.

Auditing also does not automatically equal event sourcing. Never assume every audit event carries enough data to rebuild full application state or is safe to replay as a business command.

## 3. Which events should be recorded?

Audit catalogs should follow **business actions**, not just endpoint names:

| Action group | Examples to observe |
|---|---|
| Partner-managed data changes | Stock updates, SKU edits, fulfillment info adjustments |
| Pricing and approval actions | Price proposal submissions, approvals, rejections, applying approved prices |
| Permission changes | Granting or revoking grants, changing scopes, ownership transfers |
| Integration lifecycle | Activation, suspension, revocation, credential rotation |
| Sensitive data access | Export creation, export downloads, protected dataset reads |
| Webhooks and sync | Intake, application, stale-event skips, duplicate or conflict detection |
| Security and business failures | Wrong object, forbidden field edits, skipped steps, stale versions |
| Background jobs | Command intake, execution start, application, failure, cancellation due to revoked rights |

Never lump all actions into one generic `PARTNER_UPDATE` event. Names like `OFFER_STOCK_CHANGE`, `PRICE_PROPOSAL_SUBMIT`, or `OWNERSHIP_TRANSFER_APPROVE` distinguish impacts and relevant invariants.

Even partners marked "trusted" require auditing. Credential compromises, misconfigurations, or insider abuse can occur in long-standing integrations too.

## 4. Event model: intent, authorization, and outcome

### 4.1. Choose unambiguous outcomes

This example uses the following `outcome` values:

| Outcome | Meaning |
|---|---|
| `RECEIVED` | System recorded an inbound attempt, not yet asserting permission or success |
| `ACCEPTED` | Command durably accepted for later processing |
| `DENIED` | Authentication or authorization checks disallowed the action |
| `REJECTED` | Failed validation, state, version, or business invariant checks |
| `COMMITTED` | Effects within the transaction scope recorded as committed |
| `REPLAYED` | Returned or referenced prior operation result; no new effect created |
| `FAILED` | Evidence confirms step failed and failure scope is established |
| `UNKNOWN` | Insufficient evidence to conclude whether effects committed |

`authz_decision` is a separate field, such as `ALLOW`, `DENY`, `NOT_EVALUATED`, or `UNKNOWN`. Never force every failed request into `DENY`: an authorized partner sending a stale version is a different outcome.

`COMMITTED` must state its exact scope. Committing a database request to call a payment gateway does not mean the payment gateway executed successfully.

### 4.2. HTTP status is not business state

HTTP 202 indicates a request was accepted for processing while processing is incomplete and may not even execute later. Therefore, audits must never infer "completed" from 202 alone. [RFC 9110, Section 15.3.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3).

HTTP 200 may also come from a retry returning a stored result. Never emit a second "stock changed" record for that retry.

### 4.3. Never overwrite history to update outcomes

Multiple linked events can be emitted:

~~~text
partner.action.received
partner.command.accepted
partner.action.committed
partner.external_effect.confirmed
~~~

If a table showing current operation state is needed, maintain an updatable projection. Original audit events remain immutable. When errors are discovered, append a corrective event referencing the old record rather than silently editing history.

Not every action requires all four events. Simple synchronous flows may emit only an intake event and one terminal outcome; choose based on evidentiary needs and storage costs.

## 5. Which identities and contexts can be trusted?

### 5.1. Distinguish subject, initiator, and executor

In a background job:

~~~text
Partner A sends request
    → API accepts command
    → internal worker executes
    → another service applies mutation
~~~

Recording only `actor=inventory-worker` loses track of A. Recording only `actor=PARTNER_A` loses track of which service actually executed.

Separate these fields:

- `actor_subject_id`: principal authenticated at the intake boundary.
- `partner_id` and `integration_id`: server-verified integration relationship.
- `initiator_subject_id`: original initiating principal when valid context-propagation evidence exists.
- `executor_service`: service or worker executing the current step.
- `delegation_ref`: delegation or grant evidence when acting on behalf of another party.

"On behalf of" details must be verified via authorization mechanisms, never copied verbatim from self-declared headers.

Audits prove which credential or session the system accepted. They do not by themselves prove which specific human used that credential; incident investigations require correlating additional evidence.

### 5.2. Self-declared data needs separate labels

| Field | Appropriate source | Interpretation |
|---|---|---|
| `verified_tenant_id` | Server mapping and verification | Verified scope |
| `partner_id` | Authenticated credential or session | Identified partner |
| `credential_ref` | Internal credential reference ID | Investigating key rotation or exposure |
| `client_correlation_id` | Bounded header or body field | Client-declared correlation data only |
| `requested_resource_ref` | Format-checked request parameter | Requested resource; not necessarily permitted |
| `source_address` | Network connection or trusted proxy config | Supporting signal, not identity |

When authentication fails, a verified `partner_id` may not exist. Record an unknown actor and appropriate error type; never promote `partnerId` from the request body into a verified identity.

Do not treat `X-Forwarded-For` from arbitrary sources as trusted addresses. If needed, trusted proxy boundaries must be explicitly configured.

## 6. Designing schemas sufficient to reconstruct decisions

A successful stock-update audit event might look like:

~~~json
{
  "schema_version": 1,
  "event_id": "a5f61860-fdc1-4bc8-ad24-52197258a030",
  "event_type": "partner.action.committed",
  "action": "OFFER_STOCK_CHANGE",
  "outcome": "COMMITTED",
  "effect_scope": "LOCAL_DATABASE",
  "occurred_at": "2026-11-22T09:15:00.120Z",
  "recorded_at": "2026-11-22T09:15:00.126Z",
  "attempt_id": "9db35761-41bd-4f49-b9f7-b12b18935032",
  "operation_id": "f14e1dc7-d257-47c6-b91a-24fc9da0c193",
  "business_effect_id": "47c58041-eb42-4f9b-80da-ae547916d431",
  "actor": {
    "kind": "PARTNER_CLIENT",
    "subject_id": "client-17",
    "partner_id": "PARTNER_A",
    "credential_ref": "credential-23",
    "executor_service": "partner-api"
  },
  "scope": {
    "verified_tenant_id": "TENANT_1",
    "integration_id": "integration-8"
  },
  "target": {
    "resource_type": "PARTNER_OFFER",
    "resource_id": "offer-42"
  },
  "authorization": {
    "decision": "ALLOW",
    "policy_version": "partner-policy-12",
    "matched_rule": "OWNER_MAY_UPDATE_ACTIVE_STOCK",
    "basis": "DIRECT_OWNER",
    "required_scope": "offers:inventory:write",
    "authz_epoch": 4,
    "owner_epoch": 2
  },
  "change": {
    "before_version": 7,
    "after_version": 8,
    "fields": {
      "available_quantity": {
        "before": 120,
        "after": 50
      }
    }
  },
  "reason_code": "STOCK_CHANGE_APPLIED",
  "causation_event_id": "27268b84-5ee7-409b-8093-d8954fa7d21a",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

These IDs and values are illustrative, not a mandatory system-wide format.

### 6.1. Meaning of identifier types

| ID | Identification scope | Rule |
|---|---|---|
| `event_id` | One logical audit event | Keep unchanged when relays redeliver the same event |
| `attempt_id` | One request or execution attempt | Retries mint a new attempt ID |
| `operation_id` | One recognized business intent | Retries of the same operation link here |
| `business_effect_id` | One concrete business effect | Do not create a new effect when returning a stored result |
| `causation_event_id` | Event that directly caused this event | Links asynchronous steps |
| `trace_id` | Technical execution path | Never substitutes for idempotency keys or permission evidence |

One operation may have multiple attempts and multiple effects, such as a batch. Do not enforce a single-`COMMITTED` unique constraint per operation if the design permits multiple independent effects.

### 6.2. Timestamps do not prove commit order

`occurred_at` records when the business event was noted at source. `recorded_at` records when the source created the record. `observed_at` may be added at the collector.

OpenTelemetry similarly separates event occurrence time from observation time, alongside trace and span correlation fields. This is a useful reference model when mapping audits to telemetry. [OpenTelemetry Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/).

In this example, the event is prepared pre-commit yet becomes a durable audit record together with the data only when commit succeeds. `recorded_at` is not the exact commit timestamp.

Never order mutations on the same resource solely by clocks across machines. Combine resource versions, causal links, and ownership epochs. Pre-commit UUIDs or sequences also do not prove commit order.

### 6.3. Permission snapshots must suffice yet remain bounded

Recording `policy_version`, matched rule, ownership or grant basis, and authorization epochs answers "why was it permitted then?"

To reconstruct policies, retain or keep accessible the matching policy version. Recording `policy-v12` while deleting all v12 contents hampers investigations.

Storing raw tokens or full claim lists is unnecessary. Store the verified attributes that actually participated in the decision under proper access controls and retention periods.

## 7. Ensuring success audits travel with business transactions

A core invariant of the example is:

> No committed stock change lacks a corresponding audit event; no audit event asserts a committed change when the transaction actually rolled back.

### 7.1. Three common ways gaps appear

**Logging "success" before commit:**

~~~text
UPDATE stock
logger.info("committed")
COMMIT fails
~~~

The false message persists in logs.

**Committing then calling an audit service over HTTP:**

~~~text
COMMIT stock
process crashes
audit not sent
~~~

The mutation occurred while the success trail is missing.

**Using an independent transaction for success audits:**

~~~text
COMMIT success audit in separate transaction
ROLLBACK business transaction
~~~

A success record exists without any corresponding business effect.

### 7.2. Writing audit and outbox in the same database transaction

~~~mermaid
flowchart TD
    A[Receive request and create attempt] --> B[Record attempt via independent channel]
    B --> C[Begin business transaction]
    C --> D[Lock and check permissions, state, version]
    D --> E[Write business mutation]
    E --> F[INSERT audit event]
    F --> G[INSERT outbox]
    G --> H{Commit succeeded?}
    H -->|Yes| I[Relay reads committed outbox]
    I --> J[Central audit store]
    H -->|No or unclear| K[Rollback or reconcile outcome]
    D -->|Rejected| L[Rollback and record rejection independently]
~~~

Conditions required for this model to uphold the invariant:

- Business data, source audit, and outbox share the same real transaction.
- Audit insert failures must roll back critical mutation transactions.
- Relays read only committed data.
- Emitted events carry stable `event_id` values so receivers deduplicate safely.
- Outbox rows are not deleted before durable storage confirmation per receiver contract.

If audits reside in a separate database, one local transaction cannot span both. The outbox bridges the durable source record to the central store.

In Spring, `@TransactionalEventListener` defaults to the `AFTER_COMMIT` phase. That callback phase does not create a durable queue: if delivery must survive process crashes, a persistent store like an outbox is still required. [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html).

## 8. Java illustration and audit storage structure

### 8.1. Source table and outbox

The PostgreSQL example below is a simplified model:

~~~sql
CREATE TABLE partner_action_audit (
    event_id              UUID PRIMARY KEY,
    schema_version        INTEGER NOT NULL,
    event_type            VARCHAR(80) NOT NULL,
    action                VARCHAR(80) NOT NULL,
    outcome               VARCHAR(24) NOT NULL,
    recorded_at           TIMESTAMPTZ NOT NULL,

    verified_tenant_id    UUID,
    partner_id            UUID,
    actor_subject_id      VARCHAR(128),
    credential_ref        VARCHAR(128),

    attempt_id            UUID NOT NULL,
    operation_id          UUID,
    business_effect_id    UUID,

    resource_type         VARCHAR(80),
    resource_id           UUID,
    authz_decision        VARCHAR(24) NOT NULL,
    reason_code           VARCHAR(80) NOT NULL,
    details               JSONB NOT NULL,

    CHECK (schema_version > 0)
);

CREATE INDEX partner_audit_tenant_time_idx
ON partner_action_audit (verified_tenant_id, recorded_at);

CREATE INDEX partner_audit_operation_idx
ON partner_action_audit (operation_id);

CREATE TABLE partner_audit_outbox (
    event_id              UUID PRIMARY KEY
        REFERENCES partner_action_audit (event_id),
    payload               JSONB NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL,
    published_at          TIMESTAMPTZ,
    delivery_attempts     INTEGER NOT NULL DEFAULT 0,
    CHECK (delivery_attempts >= 0)
);
~~~

`details` is not a dumping ground for full request bodies. It is built from per-event schemas and allowlists with bounded size and versions.

Tenant and actor fields may be null because some events happen before authentication succeeds. For `COMMITTED` in authenticated partner flows, the application must require full context; matching constraints can be added per finalized event schema.

The application must hold no `UPDATE` or `DELETE` privileges on source audits to alter historical content. Outboxes have a delivery lifecycle, so relays may update delivery columns.

These sample tables omit partitioning, retention policies, IAM integration, per-event-type constraints, or isolated archival stores.

### 8.2. Service illustrating transaction boundaries

This is structural illustration code, not a standalone program. Components assume:

- `businessTx` manages a fresh transaction on one DataSource; business, audit, and outbox repositories share that transaction.
- `attemptJournal` writes durably and independently, unaffected by business transaction rollbacks.
- `lockAndAuthorizeStockChange` locks in consistent order and validates tenant, integration, scopes, ownership, and authorization epochs.
- `OfferSnapshot` is an immutable snapshot taken before mutating the entity.
- Rejection and rule-violation exceptions are runtime exceptions thrown before commit.

~~~java
public StockResult changeStock(
        TrustedPartnerContext context,
        UUID offerId,
        StockCommand command
) {
    AttemptContext attempt = attempts.create(context, offerId);

    attemptJournal.appendReceived(
            attempt, "OFFER_STOCK_CHANGE"
    );

    try {
        return businessTx.execute(txStatus -> {
            AuthorizedOffer authorized =
                    policy.lockAndAuthorizeStockChange(
                            context, offerId
                    );

            Offer offer = authorized.offer();
            OfferSnapshot before = offer.snapshot();

            offer.requireActive();
            offer.requireVersion(command.expectedVersion());
            offer.changeStock(command.availableQuantity());

            OfferSnapshot after = offers.saveAndSnapshot(
                    offer, before.version()
            );

            UUID effectId = UUID.randomUUID();

            AuditEvent event = auditFactory.stockCommitted(
                    attempt,
                    authorized.decisionSnapshot(),
                    before,
                    after,
                    effectId
            );

            auditRepository.insert(event);
            auditOutbox.insert(
                    event.eventId(), event.exportPayload()
            );

            return new StockResult(
                    offer.id(), after.version(), effectId
            );
        });
    } catch (PartnerAccessDeniedException ex) {
        attemptJournal.appendDenied(
                attempt, ex.safeReasonCode()
        );
        throw ex;
    } catch (BusinessRuleRejectedException ex) {
        attemptJournal.appendRejected(
                attempt, ex.safeReasonCode()
        );
        throw ex;
    } catch (RuntimeException ex) {
        attemptJournal.appendOutcomeUnknown(
                attempt, "RECONCILIATION_REQUIRED"
        );
        throw ex;
    }
}
~~~

Key details to note:

1. `stockCommitted` builds a candidate record inside the transaction. It persists durably only if the transaction commits together.
2. If inserting the audit or outbox fails, the transaction must not commit the stock mutation.
3. Exceptions outside the two known rejection classes conservatively record `UNKNOWN`. Not every connection error at commit proves the transaction rolled back.
4. Independent journals require explicit failure policies; never silently swallow errors while assuming audit completeness holds.
5. This code does not yet implement idempotency. When adding key-based retries, replay branches must follow the rules in Section 10.

Never mark success audits `REQUIRES_NEW` to "avoid losing logs on rollback." For audits asserting a committed mutation, rolling back alongside the mutation is the exact required behavior.

### 8.3. Why do denied outcomes need an independent channel?

Denied requests make no business changes, yet can provide vital evidence of logic attacks. Writing a `DENIED` event into a transaction about to roll back on exception causes that record to disappear too.

Options include a separate durable journal, a controlled independent transaction, or a durable intake queue. In Java/Spring, if choosing an independent transaction, verify calls actually pass through transaction proxies; merely adding an annotation to a self-invoked internal method does not suffice.

When the journal fails, unauthorized requests must still be denied. Never treat missing audit capability as grounds to allow the action.

## 9. Handling audit failures by business impact

Distinguish **source audit write failures** from **central collector temporary unavailability**.

| Failure | Illustrative policy |
|---|---|
| Cannot insert source audit for critical price, permission, or stock changes | Roll back mutation; return retryable error per contract |
| Source and outbox committed, collector temporarily down | Retain durable backlog, controlled retries, alert on lag |
| Cannot record event for a denied request | Still deny; emit failure signal via independent channel if available |
| Event rejected due to invalid schema | Quarantine event, preserve safe original, alert; never drop silently |
| Outbox approaching capacity | Shed or throttle intake per policy before losing audit guarantees |
| Client loses connection after commit | Do not assume business failure; look up operation and idempotency record |

A "no audit, no execution" policy must be scoped by action criticality and remain operationally feasible. Never apply it blindly to every debug log or routine read query.

For undetermined commit outcomes, reconcile using `operation_id`, effect traces, and source data. Append a post-reconciliation confirmation event linked to the `UNKNOWN` event; never overwrite historical events.

Never automatically replay non-idempotent operations merely because the prior call timed out.

## 10. Retries and webhooks: multiple attempts do not mean multiple effects

Suppose a partner sends a command to decrement one unit of stock; the server commits, but the response is lost. The partner retries with the same idempotency key.

Desired audit trail:

~~~text
attempt-1 → operation-X → effect-E → COMMITTED
attempt-2 → operation-X → references effect-E → REPLAYED
~~~

Wrong audit trail:

~~~text
attempt-1 → STOCK_DECREMENTED
attempt-2 → STOCK_DECREMENTED
~~~

Even if the database did not decrement twice, the wrong audit misleads reconciliation into thinking two effects occurred.

### 10.1. Distinguish transport duplicates from business duplicates

- Relay resending the same audit event: preserve `event_id`; central store deduplicates.
- Partner retrying a request: create a new `attempt_id`, yet link to the same `operation_id` when idempotency matches.
- Partner reusing the same key with a different payload: record conflict; do not label as successful replay.
- Consumer reprocessing the same webhook: preserve source event and operation references; create no second business effect.

Idempotency keys must be scoped, e.g., `(tenant_id, partner_id, action, idempotency_key)`. Store fingerprints of normalized business data and target resource. If event IDs are unique only per integration account, include that account in scope.

Do not log raw idempotency keys everywhere if keys may contain sensitive data. Use safe reference IDs or keyed digests where appropriate, while managing keys and access controls properly.

### 10.2. Replays still require current permission checks

Prior results may contain data no longer permitted after ownership transfer or grant revocation. Idempotency records must never become a read-authorization shortcut.

Replay audits should include:

~~~text
original_operation_id
original_effect_reference
current_authorization_result
replay_attempt_id
replay_reason
~~~

If current permissions disallow returning the result, record the corresponding denial; never return the cached response merely because the key matched.

### 10.3. Audit deduplication does not create system-wide exactly-once execution

A unique constraint on `event_id` at the central store prevents storing the same transport event twice. It does not prevent two distinct business operations from issuing the same refund.

Protecting business effects requires invariants, locks, or unique constraints on appropriate business identifiers combined with transactions and idempotency. Auditing provides the evidence trail for those controls.

## 11. Background jobs, approvals, and cross-service effects

### 11.1. Preserve original principal; recheck permissions at execution

An internal envelope may carry:

~~~text
operation_id
initiating_attempt_id
initiator_subject_id
verified_tenant_id
partner_id
integration_id
authorization_epoch_at_acceptance
target_resource_id
owner_epoch_at_acceptance
causation_event_id
~~~

Envelopes must be protected by internal transport boundaries and origin verification. Client-declared epoch values are not authorization proof.

Workers record both intake context and runtime recheck results. If the integration was revoked, events might read:

~~~text
partner.command.accepted
    → partner.execution.denied
       reason=INTEGRATION_REVOKED
~~~

Never emit `COMMITTED` for business changes that were not applied.

### 11.2. Approval audits must point to the exact proposal

For price changes:

~~~text
Price proposal P at version 3
    → Authorized approver approves version 3
    → Platform applies exact contents of version 3
~~~

Audits must link the proposal, approved version or fingerprint, approver, policy, and actual applied values.

A record stating "approved" without identifying what was approved cannot detect a partner modifying the proposal post-approval. Auditing alone cannot fix that bug either; the applying transaction must strictly bind to the approved version.

### 11.3. Outcomes in other services are separate events

Model cross-service flows as:

~~~text
LOCAL_CHANGE_COMMITTED
    → EXTERNAL_REQUEST_DISPATCHED
    → EXTERNAL_EFFECT_CONFIRMED
~~~

When external confirmation is absent, record pending or undetermined states per design. If compensation runs later, record a compensation event linked to the original effect; never delete historical effect records.

Never use a single `success=true` flag for an entire saga when only one step completed.

## 12. Protecting audits from becoming a risk source

### 12.1. Collect only necessary data

Never write tokens, passwords, secret keys, or connection strings into audits. For sensitive data, store only what investigations require and protect read access accordingly. OWASP recommends removing or sanitizing sensitive data and defending against log injection. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Applied to our example:

- `credential_ref` is a reference ID, not the API key value.
- `changed_fields` may record only field names; store before/after values only when needed and permitted.
- Emails or phone numbers should not appear verbatim in every event.
- Hashing low-entropy values does not make them secret; values like monetary amounts or short codes can be guessed.
- If raw payloads are needed for forensics, store them in a separate restricted evidence vault rather than copying everything into searchable logs.

Never use audits as backups of entire entities.

### 12.2. Defending against log injection and oversized payloads

Free-text fields may contain:

~~~text
normal note\r\nactor=ADMIN outcome=COMMITTED
~~~

Concatenating into plain-text logs makes user data look like another log record. Use structured serializers, proper encoding, length bounds, and validation on free-text fields. Even structured JSON is unsafe if applications assemble JSON via manual string concatenation.

Audit viewer UIs must escape values on render. CSV exports must neutralize values executable as formulas by spreadsheet viewers; never assume JSON-safe values remain safe across other export formats.

Never truncate JSON mid-byte and treat it as a valid event. Enforce per-field limits or drop details at schema construction time, marking truncation where needed.

### 12.3. Restricting read and write access

Separate permissions for:

- Emitting or inserting audits.
- Transporting audits.
- Querying audits scoped by tenant and role.
- Exporting audits.
- Managing retention or archival vaults.

Partners must not view full internal audits merely because events involve them. Provide a curated history view with allowed fields and tenant filtering. Internal rejection details, other partners' data, or anti-fraud rules may be withheld.

Reading and exporting sensitive audits must itself be audited. Never grant an application account delete permissions on history merely because it needs insert rights.

### 12.4. Realistic understanding of tamper resistance

Application-level append-only logic does not stop privileged database administrators from altering rows. For stronger guarantees, add replication to an independent administrative domain, immutable storage, digests, or cryptographic signatures with key management.

Hash chains can detect mid-chain edits, yet an attacker able to alter the entire chain and its verification anchor can recompute the chain. Independent anchors or verification proofs are required, alongside monitoring for missing records.

Never claim "non-repudiation" merely because events are hashed or requests use API keys. Every mechanism has specific evidentiary limits.

## 13. Completeness, timeliness, and operability

Audits have two distinct properties:

- **Completeness:** whether mandatory events are durably recorded.
- **Timeliness:** how fast recorded source events become searchable and alertable.

A healthy collector does not prove events weren't dropped before dispatch. An event missing from a dashboard does not prove the business action never occurred.

Useful metrics include:

| Metric | Detects |
|---|---|
| Source audit write failures | Risk of failing to record mandatory operations |
| Pending outbox event count and oldest age | Blocked collectors or relays |
| Source-to-central-store latency | Stale alerting |
| Events quarantined for bad schema | Deployment bugs or incompatible data |
| Redelivery and deduplication counts | Transport instability |
| Discrepancies between source effects and audits by business ID | Missing trails or incomplete reconciliation |
| Events thinned or dropped per policy | Practical bounds on completeness |

Mandatory success audits should never depend on trace sampling. If throttling detailed logs during massive denial bursts, establish explicit policies, record dropped counts, and document coverage limits rather than claiming every attempt was retained.

Apply quotas, payload caps, partitioning, and dedicated channels to hinder attackers from flooding audit storage with invalid requests. Never let denial floods evict records of permission changes or critical transactions.

Retention policies must align with data classification and agreed needs. No single day count fits every system. Enforce retention consistently across replicas, search indexes, and exports.

## 14. From auditing to logic-abuse detection

Investigative queries must correlate principal, action, and outcome. Example: finding attempts to modify unauthorized fields:

~~~sql
SELECT
    verified_tenant_id,
    partner_id,
    credential_ref,
    COUNT(*) AS denied_attempts
FROM partner_action_audit
WHERE recorded_at >= :windowStart
  AND recorded_at < :windowEnd
  AND action = 'OFFER_STOCK_CHANGE'
  AND outcome = 'DENIED'
  AND reason_code = 'FORBIDDEN_FIELD_ATTEMPT'
GROUP BY verified_tenant_id, partner_id, credential_ref;
~~~

`reason_code` values should come from stable enums or catalogs, never parsed by substring searches over free-form error messages.

Patterns warranting investigation include:

- One credential probing multiple IDs outside owned scope.
- Repeated requests injecting `approvedUnitPrice` or `ownerPartnerId` into stock updates.
- One operation producing multiple effects of the same kind when invariants permit only one.
- Frequent idempotency key conflicts with differing fingerprints.
- Tasks repeatedly presenting stale authorization or ownership epochs after revocation.
- Applied prices mismatching approved proposals or versions.
- Export spikes or continued downloads post-revocation per system policy.

Never conclude fraud from a single isolated error. Distinguish misconfigured integrations, deployment bugs, and intentional abuse using frequency, context, and actual impact.

Never use unbounded resource IDs or request IDs as metric labels. They belong in queryable audits; alerting metrics should use controlled-cardinality dimensions.

## 15. Audit test matrix to build

This is an implementation test specification, not an assertion that any specific application already passes these cases.

| Scenario | Evidence to verify |
|---|---|
| A updates A's stock with proper permissions | Data mutates; `COMMITTED` event has accurate context and versions |
| A sends a different `partnerId` in body | Verified identity unchanged; self-declared data separated |
| Authentication fails | Client data never misattributed as verified partner |
| A uses B's ID | Appropriate denial recorded; no success mutation event |
| A injects approved price field | Stable reason code logged; price unchanged |
| Permitted actor but disallowed state | Distinguishes `REJECTED` from `DENIED` per chosen model |
| Business transaction rolls back | No durable `COMMITTED` audit or outbox for that mutation |
| Source audit insert fails | Audit-mandatory operation does not commit |
| Commit succeeds, process stops before relay runs | Audit and outbox persist; relay can resume |
| Relay delivers twice | Central store records one logical event per `event_id` |
| Client retries with same key and payload | New attempt, same operation, no new effect |
| Same key with altered payload | Conflict audited; no success replay logged |
| Connection error right at commit | Does not blindly record `FAILED`; routes to `UNKNOWN` reconciliation |
| Request denied and transaction rolls back | Denial trail still persists in independent channel |
| Job accepted before yet runs after revocation | Preserves original principal; logs recheck failure without unauthorized mutation |
| Proposal altered after approval | Wrong version never applied; audit identifies approved version |
| CR/LF or HTML injected into free-text fields | Cannot spoof extra events; UI does not execute markup |
| Oversized payload or correlation ID | Bounded; valid event produced without copying secrets |
| User from another tenant queries audits | No cross-tenant reads |
| Application role attempts to edit or delete audits | Blocked per designed database privileges |
| Central store goes offline | Durable backlog, alerts, and intake policy engage |
| Clocks skew across hosts | Investigations still reconstruct order via versions and causal links |
| Compensation executed | Compensation event linked to original effect; history intact |

Transaction and crash tests require real databases or environments with equivalent semantics. Mocking "audit method was called" does not prove records survive commits or vanish on rollbacks.

To test revocation and races, coordinate two transactions with barriers or latches and observe commit order. Never rely on random sleeps as proof.

## 16. Decisions to finalize before implementation

Designs must clearly answer:

1. Which actions mandate auditing, and what are the exact semantics of each outcome?
2. Which fields are verified, which are client-declared, and who may view each?
3. Which transaction boundaries guarantee effects and audits coexist?
4. When commit outcomes are unknown or collectors go offline, how does reconciliation work?
5. How do retries link to operations and effects?
6. Are permissions rechecked in workers and at effect-application points?
7. Are policy, proposal, and data versions sufficient to reconstruct decisions?
8. Who may write, read, export, manage retention, and verify integrity of audits?

For the stock-update flow, an effective trail must demonstrate that A's credential in T1 passed proper authorization checks, mutated the exact allowed field from version X to version Y, and committed once. Retries, rejections, and downstream execution steps must each be recorded under their exact distinct semantics.
