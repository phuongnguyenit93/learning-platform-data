# Affected user identification

## 1. Objectives and scope

In business logic security incident response, **affected user identification** is the process of determining which users were or may have been impacted when a business rule is violated. The output must answer: who was affected, through which objects, at what time, with what impact, based on what evidence, and what remains unknown.

A list of accounts appearing in access logs is insufficient to answer those questions. The request sender may have acted on someone else's order. A request returning an error may still have committed data. A successful request may only have created a pending task without altering goods or funds. Conversely, sensitive data may have been disclosed even with zero database mutations.

This lesson situates affected user identification within **business logic security**: checking business invariants, business state, object-level authorization, transactions, idempotency, and external system effects. The practical goal is producing an explainable, verifiable list that can be updated as new evidence emerges.

End-to-end example: an endpoint for changing delivery addresses verified authentication but lacked **per-order** authorization checks. An account can swap `orderId` to modify orders belonging to other users. Responders must identify which order owners were affected, which recipient details may have been exposed, and which shipments used the altered address.

## 2. Start from the broken invariant

Before writing queries, clearly state the correct behavior the system must protect:

> An address-change request may be applied only when the caller is authorized to act on the order at request time, the updated information is valid, and the order state still permits address changes. The snapshot sent to the shipping system must originate from an authorized change.

This invariant leads to distinct investigative questions:

| Question | Evidence to look for | Who may be affected |
| --- | --- | --- |
| Were there unauthorized object operations? | Authenticated caller, order actually accessed by server, authorization policy at that time | Order owners and related data subjects |
| Did the change commit? | Audit or change history bound to transaction and object | Order owners whose addresses were altered without authorization |
| Was data returned outside authorization? | Evidence of which fields were actually included in responses | Individuals whose name, address, phone number, or other fields appeared in responses |
| Did the shipping system use the altered data? | Address version in shipment snapshot, outbox, and carrier confirmation | Order owners, intended recipients, and operational owners |
| Was the edit reverted before shipping? | Version history, revert timing, and carrier-side snapshot | Users who experienced unauthorized modification, though final impact may be reduced |

Never use the final outcome to erase an earlier violation event. An address modified without authorization and later restored is still an integrity impact case. If data was already disclosed, reverting the address cannot undo that exposure.

For other incidents, substitute the corresponding invariant: coupon usage limits, total refunded not exceeding captured amount, only authorized principals approving, or each idempotent request producing one effect. Reasoning still begins from the broken business rule and traces outward to the affected individuals.

## 3. Distinguish roles before counting people

A single event can involve multiple identities in different roles:

| Role | Meaning | Common mistake |
| --- | --- | --- |
| Actor | Account or service principal executing the operation | Treating every actor as a victim or immediately concluding it is a human attacker |
| Object owner | Person or organization owning the object at the relevant time | Using current owner for an object whose ownership changed |
| Data subject | Individual whose data appears in the object or response | Searching only by user ID, missing recipients without accounts |
| Intended recipient | Legitimate recipient per transaction | Assuming it always matches the buyer |
| Beneficiary | Party actually receiving the benefit of the action | Treating an actor-entered address as proof goods were received |
| Tenant | Organizational or customer scope containing data | Merging identical user IDs across multiple tenants |

The account making requests may have been compromised. The `actor` label describes only the observed role, not attribution of the human behind it. Shared IP addresses, devices, similar emails, or common delivery addresses are investigative leads; they do not by themselves prove two accounts belong to the same person.

For example, actor `U-A` modifies `U-B`'s order containing recipient details `R-C`. The affected set may include `U-B` and `R-C`; `U-A` belongs in the actor set for investigation. Include `U-A` in the affected set only with separate evidence, such as account takeover or their own orders being impacted.

In multi-tenant systems, the canonical identifier is usually `(tenant_id, user_id)`, unless architecture guarantees globally unique `user_id` values. Never use current email as the unique key: emails can change, be recycled, or differ from historical records.

## 4. Select investigation windows and evidence sources

### 4.1. Investigation windows have multiple milestones

Do not assume the first alert timestamp is when the incident began. Nor assume the patch deployment timestamp is when all consequences ended.

Determine at minimum:

- **Vulnerability window:** when the vulnerable version or configuration began serving requests, on which instances, regions, and paths.
- **Observed behavior window:** earliest and latest suspicious requests or actions with evidence.
- **Effect window:** how long jobs, outboxes, caches, or shipping services continued processing pre-containment data.
- **Data availability window:** which sources have complete logs, which are sampled, expired past retention, or have data gaps.

For instance, the API is patched at 10:00, yet an address-change command sitting in a queue is processed by an old worker at 10:12. Consequence scope must follow those commands too. An address restoration inside the app at 10:15 likewise does not prove the carrier replaced its old snapshot.

Normalize timestamps to UTC and retain original timestamps plus time zones when cross-checking is needed. Distinguish `event_time` from `ingested_at`: an event occurring at 09:55 might reach the analytics store at 10:20. For clock-skewed sources, record uncertainty intervals rather than forcing artificial precision.

Use half-open intervals `[from, to)` per query to reduce boundary duplication. Run backfills for late-arriving data using watermarks and merge on stable event keys rather than simply advancing `from` and ignoring the past.

### 4.2. Each source proves a different piece

| Source | Primary value | Limitations to note |
| --- | --- | --- |
| Gateway or application request logs | Caller, route, service version, time, and request correlation | HTTP 200 does not prove commit; HTTP 500 does not prove rollback |
| Authentication and session audits | Actually authenticated principal, login session, tenant | Does not prove a human was controlling the account |
| Authorization decisions or permission history | Granted permissions, revocations, delegation scope | Logs from a buggy checker itself may record false allows |
| Database audits, CDC, or business history | Before/after changes, object versions, transaction links | Current data does not show full history; must know commit status |
| Outbox and inbox | Outbound intent, ingestion, retries, idempotency keys | An outbox entry does not mean the external service executed |
| Shipping or payment services | Received snapshot, actual effects, and confirmation status | May return data late or lack granular history |
| User tickets and complaints | Impact signals and supplementary details | Reflects only users who noticed and actively reported |

In the example, reconstructing permissions must use the policy that **should have applied**, together with historical order ownership and delegations. Never treat an `authorization=ALLOW` log from the buggy build as proof an operation was valid.

Store references to original evidence, source, collection time, and the person or job producing the extract. Hashing detects post-storage modification of an extract, yet does not itself prove the original source was accurate or complete. Avoid copying full personal data into analysis tables when verifiable identifiers and references suffice.

## 5. Build the candidate set first, classify second

A repeatable process consists of these steps:

```mermaid
flowchart TD
    A[Identify violated invariant and buggy version] --> B[Collect related requests and effects]
    B --> C[Map objects and historical identities]
    C --> D[Reconstruct permissions and state at event time]
    D --> E[Cross-check commits and external effects]
    E --> F[Classify impacts and unknown gaps]
    F --> G[Consolidate user list and evidence]
    G --> H[Update via watermarks and review discrepancies]
```

### 5.1. Build a sufficiently broad candidate set

A starting point can be requests hitting the vulnerable route on relevant builds and configurations. Expand outward by `order_id`, transactions, outboxes, shipments, and alternative routes sharing the same flaw. If batch processing exists, one request may affect multiple orders; expand down to individual objects.

Do not filter solely to 2xx responses, known IPs, or users who filed tickets. Those filters drop partial successes, other actors, or victims unaware of the impact.

For object-level authorization flaws, separate the **actor's tenant** from the **accessed object's actual tenant**. Querying logs scoped solely to the actor's tenant can miss cross-tenant incidents right at candidate discovery.

### 5.2. Map through trusted identifiers

Prefer the object the server actually resolved or mutated inside the transaction, not just the client-declared `orderId`. Use keys combining tenant and object per the data model. Map owners, recipients, and delegations at the relevant time.

If only unverified emails, names, or phone numbers exist, place cases in an unmapped-with-certainty group. Never auto-merge accounts by string similarity. A data subject without an account must still remain on the affected-subjects list, separate from identified user-account counts.

### 5.3. Reconstruct permissions, state, and effects

For each candidate, answer in order:

1. Was the actor identity authenticated and reliably bound to the request?
2. Are the target object and related subjects clearly identified?
3. Under the right policy and historical data, did the actor hold permission to perform the operation? Were there valid delegations, support roles, or service principals?
4. At the time the operation took effect, did business state allow the change?
5. Did the change commit, expose data externally, or trigger external effects?
6. Were any remediation steps completed, and which impact types did they remediate?

Do not infer privilege escalation solely from `actor_user_id != owner_user_id`. Support staff or delegates may hold legitimate access. Conversely, an actor being the order owner does not legitimize skipping approvals or editing an order past a locked state.

## 6. Classify impacts and represent unknowns

Publish classification definitions before summing counts:

| Label | Usage condition | Example |
| --- | --- | --- |
| `CONFIRMED` | Sufficient evidence links the subject to at least one violation effect | Unauthorized change committed on that user's order |
| `POTENTIAL` | Relevant exposure path exists, but evidence is lacking to confirm effect | Request hit buggy path, yet commit or response history is missing |
| `EXCLUDED_WITH_EVIDENCE` | Evidence explains why candidate did not violate the evaluated condition | Valid historical delegation and valid state transition |

Exclusion labels always bind to a **specific inspection scope**. Proving an operation did not violate authorization does not exclude state-machine bypass impacts in the same incident. A user with multiple events needs only one confirmed effect to belong to the user-level `CONFIRMED` set.

Separate impact labels from **impact types**, **severity**, and **confidence**. For example:

```text
subject: (tenant-T2, user-U17)
affected_status: CONFIRMED
impact_types: [UNAUTHORIZED_ADDRESS_CHANGE]
external_effect_status: UNKNOWN
evidence_quality: HIGH_FOR_DB_CHANGE
remediation_status: ADDRESS_RESTORED_IN_APP
```

This record confirms an unauthorized change inside the app, without claiming whether the shipment was diverted or restored at the carrier. Never compress all that meaning into a single `affected=true` column.

One person experiencing multiple impact types may appear in multiple per-type breakdowns. Per-type totals can therefore exceed unique user counts. When reporting, state clearly whether the counting unit is users, data subjects, orders, requests, shipments, or financial transactions.

Absent records in a log-deficient source must be interpreted as **unknown**, not **did not happen**. If retention does not span the full vulnerability window, report confirmed counts as a lower bound alongside the data-gap window; never present it as the definitive total victims of the whole incident.

## 7. Query example for generating unauthorized-access evidence

The SQL snippet below illustrates using PostgreSQL and hypothetical investigative views. It is a design pattern, not a ready-to-run query against production.

Views require clear contracts:

- `incident_request_evidence`: one row per normalized request event; `target_tenant_id` and `target_order_id` come from the server-resolved object, separate from the actor's tenant.
- `reconstructed_order_authorization`: at most one conclusion per event, reconstructed from the right policy and historical permissions; `decision` is `ALLOWED`, `DENIED`, or `UNKNOWN`. `DENIED` is used only when required data is complete.
- `order_effect_evidence`: at most one summary row per event reflecting commit evidence and verified return of sensitive fields. Unconfirmed evidence remains `NULL` or `UNKNOWN`, never coerced to `false`.
- `order_owner_at_event`: maps order owner at event time, checking non-overlapping validity intervals. Missing mappings must be retained for investigation.

```sql
WITH candidates AS (
    SELECT
        request_event_id,
        event_time,
        actor_tenant_id,
        actor_user_id,
        actor_identity_verified,
        target_tenant_id,
        target_order_id
    FROM incident_request_evidence
    WHERE environment = 'production'
      AND http_method = 'PATCH'
      AND route_template = '/orders/{orderId}/delivery-address'
      AND service_build = ANY (:vulnerable_builds)
      AND event_time >= :from_utc
      AND event_time < :to_utc
), assessed AS (
    SELECT
        c.*,
        o.owner_user_id,
        COALESCE(a.decision, 'UNKNOWN') AS authorization_result,
        e.mutation_commit_status,
        e.sensitive_fields_returned_verified,
        CASE
            WHEN c.actor_identity_verified IS TRUE
             AND a.decision = 'DENIED'
             AND (
                 e.mutation_commit_status = 'COMMITTED'
                 OR e.sensitive_fields_returned_verified IS TRUE
             )
            THEN 'CONFIRMED'
            ELSE 'POTENTIAL'
        END AS event_affected_status
    FROM candidates c
    LEFT JOIN reconstructed_order_authorization a
      ON a.request_event_id = c.request_event_id
    LEFT JOIN order_effect_evidence e
      ON e.request_event_id = c.request_event_id
    LEFT JOIN order_owner_at_event o
      ON o.request_event_id = c.request_event_id
     AND o.tenant_id = c.target_tenant_id
     AND o.order_id = c.target_order_id
)
SELECT *
FROM assessed
WHERE authorization_result <> 'ALLOWED';
```

The query intentionally uses `LEFT JOIN` so candidates lacking historical permissions, effects, or owners do not vanish. Rows missing `owner_user_id` remain in the investigation set; they are not yet counted as confirmed specific users. When additionally mapping recipients or data subjects, verify the link before attributing impact to them.

Requests reconstructed as `ALLOWED` are excluded from this query's **unauthorized-access cohort**, yet still must undergo state-invariant checks if the incident includes out-of-step address changes. The query also does not cover other routes, requests with unknown builds, or log-loss gaps; those gaps require separate cohorts and reporting.

Before counting users, verify the views genuinely maintain at most a one-to-one relationship as described. Joining requests with multiple audit records and multiple shipments multiplies rows. Aggregate at the event or object level first before counting verified identities; never use `COUNT(*)` over join results to report affected user counts.

## 8. Reconcile transactions, idempotency, and external systems

### 8.1. A request is not the sole unit of impact

One request may produce zero effects, one effect, or multiple effects if duplicate-prevention fails. One effect may also leave multiple traces due to retries, webhooks, or message redeliveries. To avoid miscounting:

- Keep `request_event_id` for evidence of each invocation.
- Keep transaction or committed-change IDs for data impacts.
- Keep operation IDs or scoped idempotency keys for business intents.
- Keep shipment IDs, provider transaction IDs, or entitlement IDs for real effects.

If one operation has three retry requests and only one address updated, there may be three calls but one business mutation. If an idempotency bug causes the same operation to generate two independent shipments, do not merge both shipments into one merely because they share a request key.

Never treat an arbitrary client-supplied idempotency key as a globally unique identifier. Understand tenant, principal, operation type, retention, and key fingerprint scopes. Identical keys across two accounts do not imply the same business action.

### 8.2. Distinguish intent, commit, and external effect

In the address-change example, the evidence chain might look like:

```text
request R101
  -> transaction TX55 committed address version V8
  -> outbox O77 carrying version V8
  -> shipment S9 ingested snapshot V8
  -> carrier confirmed using snapshot V8
```

Having only `O77` confirms sync intent at most. If the app rolled back to `V7` while `S9` still uses `V8`, current order data does not reflect full consequences. If carrier history is missing, external effect status must be recorded as unknown.

For payment or refund incidents, cross-check ledgers and provider statuses. Never infer money moved from a "refund requested" log line, and never treat a timeout as proof no refund occurred. In-flight or unknown-outcome items must stay separate from confirmed items.

### 8.3. Separate remediation from raw evidence

Before restoring data, preserve versions, links, and timestamps needed to establish scope. If repair tasks overwrite history, responders may lose the ability to distinguish attacker-modified data from valid data.

Restoration commands must also check permissions, state, and idempotency. Never replay suspicious requests in production to "see if it's affected," as doing so can create fresh effects and pollute evidence.

## 9. Create a handoff-ready, updatable list

Maintain two output layers:

1. **Events and evidence table:** one analysis record per event/object with source links, classification criteria, and unknown gaps.
2. **Affected users or subjects table:** aggregated from verified links, retaining traceability back to individual events.

A minimum schema for the summary table includes:

| Field | Purpose |
| --- | --- |
| `incident_id`, `analysis_run_id` | Identifies which incident and analysis run produced the output |
| `subject_type`, `tenant_id`, `subject_id` | Controlled identifier for user, organization, or data subject |
| `affected_status`, `impact_types` | Separates confirmed vs. potential and lists impact types |
| `first_event_at`, `last_event_at` | Observed range of related events |
| `object_refs`, `evidence_refs` | Traceability back to orders, transactions, or evidence |
| `external_effect_status` | Prevents confusing internal changes with external consequences |
| `uncertainty_reasons` | States missing logs, missing historical permissions, or unmapped identities |
| `remediation_status` | Tracks restoration, refunds, or other measures separately from impact status |
| `classification_rule_version` | Explains which criteria produced the conclusion |

An analysis run manifest should record query windows, sources and watermarks, query version, run timestamp, data limitations, and reviewer. A consistent snapshot within one database reduces mid-read skew; it does not create a joint snapshot across database, carrier, and log store. Across multiple sources, record each source's freshness and unsynchronized gaps.

When late data arrives or criteria change, create a new analysis run and emit a diff: which subjects were added, which labels changed, and based on what evidence. Never silently drop someone previously listed. Moving from `CONFIRMED` to another label requires justification and review because it may impact actions already taken.

This list feeds remediation, support, and notification decisions. Contact information should be pulled during a controlled handoff step with appropriateness checks; never conflate list compilation with bulk email sending.

## 10. Validate coverage and error rates

A query running without errors does not prove the list is accurate. Test both **false positives** and **false negatives** using scenarios with clear expected outcomes.

| Validation scenario | Expected outcome |
| --- | --- |
| Order owner edits own address in an allowed state | Excluded from unauthorized-access cohort |
| Staff with valid delegation at operation time | Not flagged as unauthorized merely because actor differs from owner |
| Delegation revoked prior to request | Evaluated as of request time, not current role |
| Tenant A actor edits tenant B order | Identifies exact target tenant and owner B |
| HTTP 500 yet transaction committed | Still confirms integrity impact if unauthorized action is proven |
| HTTP 200 yet no data mutated and no data disclosed | Do not use HTTP status to prove impact; require full evidence before excluding |
| No commit yet returned unauthorized sensitive fields | Confirms data-exposure impact type given suitable response evidence |
| One operation with multiple retry requests | Counts requests, mutations, and users accurately per unit |
| One batch request affecting multiple orders | Expands completely to every target object and affected person |
| Order currently restored | Preserves impact history; inspects carrier-side snapshot separately |
| Recipient without an account | Tracks data subject separately without fabricating user IDs |
| Soft-deleted user or changed email | Maps via historical identifiers permitted for use |
| Late-arriving logs or exact window boundaries | Captured by backfill runs without gaps or double-counting |
| Missing permission history or object mappings | Retains unknown status rather than auto-excluding |

Purposefully sample from each group and verify against raw evidence, especially confirmed, excluded, and unknown groups. Check balancing totals such as changed objects, shipments receiving snapshots, and unique subjects. Discrepancies are not necessarily bugs, yet must be explainable via relationship cardinality or data gaps.

In real incidents, a second reviewer should audit classification criteria and high-impact conclusions. The aim is verifying logic and evidence, not merely reviewing SQL syntax.

## 11. Protect data during incident response

An affected-user list can concentrate more sensitive information than individual source systems. Grant access strictly on a need-to-know basis; separate summary reports from identity tables; log access and enforce retention per organizational policy.

In coordination reports, prefer subject IDs and evidence references over addresses, phone numbers, or full response payloads. Never put login tokens, passwords, secrets, card data, or sensitive payloads in summary tables. When inspecting detailed evidence, access through protected stores instead of copying into multiple files or chat tools.

Unverified contact details, attacker-entered addresses, or emails inside attack payloads must not become notification destinations automatically. Choose contact channels based on trusted account data and account security posture.

## 12. Result presentation template and completion criteria

A useful report can be written as follows (figures are illustrative only):

> Based on data collected through 12:00 UTC, analysis run IR-07 identified 18 accounts across 2 tenants with committed unauthorized address changes on 23 orders. Among these, 4 accounts had shipments confirmed using the altered address version. An additional 7 accounts fall in the potential group due to missing commit or response history. The 4 accounts with affected shipments are a subset of the 18 confirmed accounts. Additionally, 3 events lack mapped order owners and 2 non-account recipients are tracked separately. The log store lost data during the first 20 minutes of the vulnerability window, so confirmed counts do not fully represent the entire incident.

This template separates user counts, order counts, external impacts, and unknown gaps. If one recipient is also among the 18 accounts, link verified identities before summing or merging; never mechanically add tables together into total people.

Before handing off the list, check:

1. Violated invariant, processing path, and investigation windows are clearly described.
2. Actor, object owner, data subject, and tenant roles are cleanly separated with historical context.
3. Every confirmed case has effect evidence; every excluded case has rationale within the exact inspection scope.
4. Missing data, unknown external effects, and unmapped identities remain visible in the report.
5. Retries, idempotency, batching, and multi-source joins neither drop nor inflate user counts.
6. A manifest exists enabling reproducibility and updates as late sources arrive.
7. Handoff data suffices for remediation while respecting access minimization.

An affected-user identification output is a set of conclusions tied to a point in time and evidence level. Once supplementary reconciliation completes, responders must update the result set and explain why the scope changed.
