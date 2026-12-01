# Auditing, Change Tracking, and Detecting Anomalous Operations

An administrator opens the sales system dashboard and updates a vendor's discount cap. Moments later, numerous orders are created with invalid discount rates. In MongoDB, the configuration record merely shows `maxDiscountPercent = 90`. In the Change Stream, the system observes an `UPDATE` operation. Yet the security team needs deeper answers: **who** changed the value, **how** they authenticated, **whether** they were authorized, **whether** the operation genuinely succeeded, **before/after values**, **whether other unusual bulk accesses occurred**, and **whether the evidence can be trusted if the admin account itself was compromised?**

Those questions belong to the domain of **auditing and anomaly detection**. Simple application logs or CDC streams cannot answer them completely on their own. Auditing must capture the action, identity, and authorization decision together; change tracking must tie operations to committed data versions; and anomaly detection must turn event sequences into actionable, investigable risk signals.

This lesson belongs to the **Data Security** chapter of the **NoSQL Database** module. Its goal is to design audit trails suited to document, key-value, wide-column, and graph stores; distinguish audits from logs, traces, and CDC; bind actors and operations to mutations; protect evidence integrity; establish access and retention policies; and detect anomalous operations without violating privacy or degrading performance excessively.

> **Overarching principle:** A change record shows what was written; a trustworthy audit event must tell you who or which system initiated the action, under what context it was evaluated and executed, and to what degree the outcome was verified.

Retention periods, alert thresholds, schema names, and error codes below are **design examples**, not mandatory standards or legal guidance for every system. Each engine's actual audit configuration and capabilities also depend on edition, version, managed service offering, and deployment settings.

## 1. Three security goals of auditing

A useful audit system must provide:

1. **Accountability:** Ability to link an action to an authenticated principal or trusted service identity within an explicit trust boundary.
2. **Traceability:** Ability to trace from request/command through authorization decision, write operation, data version, and downstream effects.
3. **Detectability:** Ability to spot an access or mutation sequence deviating from permitted/normal behavior and emit actionable alerts.

There is another critical goal: **evidence integrity**. If whoever holds permission to modify data can also delete all audit records, investigations into their own actions are easily destroyed.

Auditing does not automatically make a system secure. It supports **deterrence, investigation, recovery, and control improvement**; authentication, authorization, encryption, transaction controls, and data minimization still remain essential on their own.

## 2. Distinguishing audits, application logs, traces, CDC, and domain events

| Source | Primary question | Example | Does not guarantee on its own |
|---|---|---|---|
| **Security audit** | Who did what, in what scope, was it allowed, and what was the outcome? | `role.grant.denied`, `order.export.allowed` | Full before/after state unless designed in |
| **Application log** | Which error or runtime condition did the service hit? | `db.timeout`, `cache.miss` | Evidentiary actor/action attribution |
| **Distributed trace** | At which hop did a request slow down or fail? | API → Redis → MongoDB | Immutable and complete record of all operations |
| **CDC / change stream** | Which storage mutations occurred? | UPDATE orders/101 | Business intent and true initiating actor |
| **Business/domain event** | Which business fact was committed? | `OrderCancelled` | Identity, authz rationale, login origin |
| **Version history** | Through which versions did data evolve? | v8 → v9 | Who changed it without trusted attribution |

A single action can emit multiple signals. Never equate **one CDC record = one audit event = one business event**.

## 3. Typical questions during an investigation

For a discount-policy configuration change, investigators might ask:

- Which user or service account initiated the change?
- Did the identity come from a session, access token, or delegated role?
- If an admin acted on behalf of someone else, who was the original actor and who was represented?
- Which tenant owned the resource, and what permission scope applied at the time?
- Which method, API, or action was invoked?
- Was the authorization decision allow or deny, and under which policy/version?
- Did the request pass validation?
- Did the mutation actually commit, or did the client merely send the request?
- What were the before/after values/versions, within allowed retention limits?
- Are there related requests sharing a correlation ID or trace ID?
- Did config changes, new logins, or bulk exports precede it?
- Were any audit records altered, dropped, delayed, or written to an unauthorized location?

Full answers require **multiple linked layers of evidence**, not one line of text.

## 4. Which audit layer records which action?

You can organize layers as:

| Layer | Event source | Examples |
|---|---|---|
| Identity/authentication | Identity provider, gateway | Login success/failure, MFA changes |
| Authorization | API / policy engine | Read allow/deny, role grants |
| Application/domain | Business handler | Order cancelled, price override |
| Data access | API/repository, database audit where available | Sensitive document read/export |
| Storage mutation | Database CDC, write history | Committed UPDATE/DELETE |
| Administration/operations | Control plane, cloud/IAM | Backup export, audit policy disabled |
| Telemetry integrity | Collector, audit backend | Queue gaps, integrity verification failures |

You do not necessarily log every single document `GET` if volume is huge; classify **sensitive reads, downloads/exports, permission changes, and privileged access** along with their obligations. Conversely, deleting an account should never live solely in an `INFO` log that sampling might drop.

## 5. One request chain has multiple distinct outcomes

~~~text
1. API receives DELETE /documents/{id}.
2. Verify token.
3. Evaluate DELETE authorization.
4. Check document version and business invariants.
5. Write mutation to database.
6. Database commits or returns error/timeout.
7. Return response.
8. CDC emits post-commit change to stream.
~~~

Outcomes you must distinguish:

- **Authentication denied:** principal is unauthenticated.
- **Authorization denied:** principal is authenticated yet lacks permission.
- **Validation rejected:** caller may invoke the action, yet business rules forbid it.
- **Write conflict:** expected version is stale.
- **Commit success:** mutation is durably confirmed per consistency/durability contract.
- **Outcome unknown:** request timed out and the client does not know whether commit occurred.
- **Downstream propagation pending:** state committed while caches or search indexes have not yet applied the change.

An audit `document.deleted` event must never be emitted just because the server **received** a `DELETE` request. When commit outcome is unknown, record `outcome=UNKNOWN` and reconcile later rather than fabricating success or failure.

## 6. Architecture diagram with multiple evidence sources

~~~mermaid
flowchart TD
    CLIENT["Client / service"] --> AUTH["Authentication"]
    AUTH --> AZ["Authorization policy"]
    AZ --> HANDLER["Command handler"]
    HANDLER --> DB["NoSQL authoritative state"]
    HANDLER --> OUTBOX["Committed audit/outbox record"]
    AUTH --> SEC["Security audit events"]
    AZ --> SEC
    DB --> CDC["Change Stream / CDC"]
    OUTBOX --> RELAY["Audit relay / broker"]
    SEC --> COL["Secure collector"]
    RELAY --> COL
    CDC --> CORR["Correlate source changes"]
    COL --> STORE["Restricted audit store"]
    CORR --> STORE
    STORE --> RULES["Anomaly detection"]
    RULES --> CASE["SOC / incident case"]
~~~

Key takeaways:

- **Emit audits where identity and authorization are known** whenever accountability is required.
- **Persist commit evidence alongside mutations** whenever proof of applied change is required.
- **Use CDC to verify mutations and source versions**, never to guess actors.
- **Separate audit storage privileges from business-data modification privileges.**

## 7. Actors must come from verified sources

A dangerous field:

~~~json
{
  "actorId": "admin-1",
  "source": "HTTP header X-User-Id from client"
}
~~~

Clients can spoof headers arbitrarily. Auditing must never treat them as trusted identity.

Instead:

~~~text
Gateway/IdP authenticates token or mTLS principal.
API verifies issuer, audience, signature, expiry, and policy.
Handler receives trusted principal inside server-side security context.
Audit builder reads actor from that context.
```

Not every system uses JWTs; sessions, service identities, workload identities, IAM, or certificates are all valid. The common rule is that **actor attribution must rely on identity verified at the proper trust boundary**, never self-asserted client parameters.

## 8. Human actors, service actors, and delegated actions

An operation may record:

~~~json
{
  "actor": {
    "type": "SERVICE",
    "id": "billing-reconciler"
  },
  "onBehalfOf": {
    "type": "USER",
    "id": "operator-17"
  },
  "delegationReason": "approved-support-ticket"
}
~~~

Key concepts:

- **Initiating principal:** the user or service that triggered the chain.
- **Executing principal:** the identity actually invoking the DB/API operation.
- **Delegated principal:** properly authorized delegation within approved bounds.
- **Impersonation / break-glass:** special cases demanding dedicated auditing.

If the backend connects to MongoDB via one shared service account, the database sees only `order-service`, not the end user. To attribute actions to human callers, the application must **record verified actor attribution** and link it reliably to the DB mutation.

## 9. Tenant and authorization scope are critical data

An audit event can record:

~~~json
{
  "tenantScope": "tenant-42",
  "resourceType": "Order",
  "action": "order.refund",
  "decision": "DENY",
  "policyId": "refund-policy",
  "policyVersion": "2026-11"
}
~~~

However, tenant IDs can also represent customer/enterprise identities. Restrict read access, partition audits by tenant, or tokenize identifiers where appropriate.

Never rely solely on `tenantId` from an HTTP request body. Authorization decisions must bind **principal, allowed tenant scope, and resource owner** reliably.

## 10. Structured audit event format

Illustrative envelope:

~~~json
{
  "auditEventId": "aud-2f8c...",
  "schemaVersion": 2,
  "eventType": "data.update.committed",
  "occurredAt": "2026-11-14T10:03:00Z",
  "recordedAt": "2026-11-14T10:03:01Z",
  "actor": {
    "type": "USER",
    "subjectToken": "sub-tok-17",
    "authnMethod": "MFA"
  },
  "tenantScope": "tenant-42",
  "service": "order-api",
  "action": "order.discount.override",
  "resource": {
    "type": "DiscountPolicy",
    "idToken": "resource-tok-3"
  },
  "authorization": {
    "decision": "ALLOW",
    "policyId": "discount-override",
    "policyVersion": "v12"
  },
  "outcome": "COMMITTED",
  "change": {
    "beforeVersion": 7,
    "afterVersion": 8,
    "changedFieldPaths": ["maxDiscountPercent"]
  },
  "correlationId": "checkout-control-551",
  "traceId": "9b0f...",
  "sourceCommitRef": "source-opaque-834"
}
~~~

This is an **application-defined schema**, not a built-in MongoDB, DynamoDB, or OpenTelemetry format.

## 11. Which audit fields are required?

| Field | Role | Notes |
|---|---|---|
| `auditEventId` | Stable identity across relays/replays | Deduplication |
| `schemaVersion` | Long-term decoding | Distinct from data version |
| `eventType`/`action` | Classify action | Controlled vocabulary |
| `actor`/source | Accountability | Must include trust level / provenance |
| `tenant`/`resource` scope | Identify target | May be sensitive |
| `outcome` | Allowed, denied, committed, failed, unknown | Never infer solely from request receipt |
| `occurredAt`/`recordedAt` | Timeline | Watch clock skew |
| `authorization` context | Policy decision | Never store raw tokens |
| `before`/`after` version | Mutation ordering | Within aggregate scope |
| `changed` field paths | Locate impact zone | Consider field sensitivity |
| `correlation`/`trace` ID |Stitch service hops | Not proof of actor |
| `source` commit ref | Tie back to storage | Opaque, engine-dependent |

Not every event needs every field. For example, an authentication denial has no resource version yet; tailor schemas by event class and mark unavailable fields explicitly rather than fabricating values.

## 12. Tracing one change requires layered IDs

A single flow:

~~~text
Request ID: req-551
Command ID: cmd-551
Audit Event ID: aud-551
Aggregate: order-101
Aggregate version: 12 -> 13
Database transaction reference: tx-opaque-A
CDC position: resume-token-B
Trace ID: trace-551
~~~

Each ID serves a different role:

- Request ID identifies one HTTP attempt and may change across retries.
- Command/idempotency ID identifies the logical intent.
- Audit event ID identifies a specific evidentiary record.
- Aggregate version orders mutations on the same entity.
- CDC cursor resumes the change stream.
- Trace ID correlates distributed execution paths.

**Never use a broker offset or request ID as the business operation ID** when a logical command can retry across multiple attempts.

## 13. Two audit event classes: attempted and committed

Practical designs separate them:

**Audit attempt/decision:**

~~~json
{
  "eventType": "data.delete.attempted",
  "outcome": "AUTHORIZATION_DENIED",
  "actor": {"type": "USER", "subjectToken": "sub-17"},
  "resourceType": "Order",
  "recordedAt": "2026-11-14T10:00:00Z"
}
~~~

**Audit mutation commit:**

~~~json
{
  "eventType": "data.delete.committed",
  "outcome": "COMMITTED",
  "actor": {"type": "USER", "subjectToken": "sub-21"},
  "resourceType": "Order",
  "resourceVersion": 8,
  "recordedAt": "2026-11-14T10:00:01Z"
}
~~~

Attempt events show what was requested and evaluated; committed events prove the source accepted the mutation. Logging only successes blinds you to probing and privilege-escalation attempts.

## 14. Before/after tracking does not always require storing full documents

An audit diff:

~~~json
{
  "resourceType": "DiscountPolicy",
  "beforeVersion": 7,
  "afterVersion": 8,
  "changes": [
    {
      "path": "maxDiscountPercent",
      "oldValue": 15,
      "newValue": 90
    }
  ]
}
~~~

is helpful when fields are non-sensitive and exact values aid investigation.

However, for fields like:

~~~text
users.email
users.passwordHash
payments.cardMetadata
documents.privateNote
```

raw values should not be stored in audits by default. Keep **field paths, change types, safe value buckets, source versions, classifications, or hashes/tokens**, or route truly necessary evidence into a tightly restricted evidence store.

**Never let audit logs become a shadow copy of customer data retained longer than the primary database.**

## 15. Distinguish patches, state snapshots, and business history

A change record may state:

~~~text
PATCH: status -> CANCELLED
~~~

Yet reconstructing full state requires knowing:
- Initial state.
- Every intervening change.
- Ordering within the aggregate.
- Delete vs replace semantics.
- Schema evolution.
- Any manual repair steps.

An audit stream covering only high-risk actions is **not enough** for full event-sourced state reconstruction. Conversely, a business event log often **lacks authorization context**.

Never force one log stream to play every role unless its contract truly supports all of them.

## 16. Writing audits with mutations via an atomic boundary

Two sequential calls:

~~~text
UPDATE order state -> DB COMMIT.
INSERT audit log -> separate storage.
~~~

If the process crashes between steps, state changes while the audit record vanishes.

Reversing the order fails too: the audit claims success even if state rolls back.

A strong pattern for **committed mutation** events is:

~~~text
Single transaction or atomic unit:
  update authoritative state
  insert committed audit/outbox record
commit
```

A relay then ships the outbox record to the restricted audit store. Condition: the underlying engine and data model **actually support that atomic boundary**. Where they do not, design explicit reconciliation/verification protocols rather than pretending two separate writes are atomic.

## 17. Example MongoDB transaction with an audit outbox

Illustrative Node.js example:

~~~javascript
async function changeDiscount(db, client, input, principal) {
  const session = client.startSession();
  const eventId = input.stableAuditEventId;

  try {
    await session.withTransaction(async () => {
      const result = await db.collection("discountPolicies").updateOne(
        {
          _id: input.policyId,
          tenantId: principal.authorizedTenantId,
          version: input.expectedVersion
        },
        {
          $set: { maxDiscountPercent: input.newPercent },
          $inc: { version: 1 }
        },
        { session }
      );

      if (result.matchedCount !== 1) {
        throw new Error("VERSION_OR_SCOPE_CONFLICT");
      }

      await db.collection("auditOutbox").insertOne(
        {
          _id: eventId,
          schemaVersion: 1,
          eventType: "discountPolicy.updated.committed",
          actorToken: principal.serverVerifiedSubjectToken,
          tenantScope: principal.authorizedTenantId,
          resourceId: input.policyId,
          oldVersion: input.expectedVersion,
          newVersion: input.expectedVersion + 1,
          changedFields: ["maxDiscountPercent"],
          outcome: "COMMITTED"
        },
        { session }
      );
    });
  } finally {
    await session.endSession();
  }
}
~~~

This is an **illustrative skeleton**, omitting full authentication, authorization, and validation logic. Remember to:
- Verify permissions using the trusted principal **before** starting the transaction.
- Validate value bounds and business invariants.
- Enforce stable event IDs / idempotency keys and uniqueness.
- Handle `UNKNOWN` commit outcomes and retries cleanly.
- Never send emails or trigger external side effects inside a retryable transaction callback.
- Configure topology, driver, and write concerns appropriate for transactions.
- Distinguish `matchedCount` from `modifiedCount`.

If authorization denials must be audited, emit **denied attempt** events via the appropriate security audit channel even when no business transaction starts.

## 18. Idempotency in audit relays

Timeline:

~~~text
1. DB commits state + auditOutbox aud-900.
2. Relay publishes aud-900.
3. Broker ACK is lost.
4. Relay republishes aud-900.
5. Consumer receives two copies.
~~~

Consumers should maintain an inbox/dedup table keyed on logical `auditEventId` + scope, or idempotent storage upserts. Storing two redeliveries as separate rows skews security reports into double-counting actions.

Distinguish clearly:
- **Two distinct attempts** of the same command: may yield two attempt audit facts.
- **One committed mutation event delivered twice:** still one logical fact.
- **Two separately committed mutations:** must yield two facts, never merged merely because the actor matches.

Never promise magic exactly-once delivery across databases, brokers, and audit backends.

## 19. What happens when commit outcome is `UNKNOWN`?

Suppose the client hits a timeout on commit:

~~~text
Command sent.
Network timeout.
Unknown whether DB committed.
```

An audit attempt may record `outcome=UNKNOWN` or `COMMIT_UNCONFIRMED`. Afterward, reconcile using `operationId`, version, or outbox ID.

Blindly retrying with a brand-new event ID while assuming failure can duplicate mutations and emit conflicting audit facts.

Verify:
- Is the idempotency key stable across retries?
- Does the mutation check `expectedVersion`?
- Does the outbox record carry a unique ID?
- Can you query operation outcome after a timeout?
- Who owns reconciliation of `UNKNOWN` records?

## 20. CDC supplements audits but never supplies the actor

Example CDC payload:

~~~json
{
  "operation": "UPDATE",
  "collection": "discountPolicies",
  "documentKey": {"_id": "policy-7"},
  "updatedFields": {"maxDiscountPercent": 90}
}
~~~

CDC knows a document changed. It does not know the **human user** if the source only saw a shared service credential, nor whether the change held workflow approval.

Never guess CDC actors by “picking the HTTP request with the nearest timestamp”: concurrent requests, clock skew, and background jobs frequently touch the same document.

When exact correlation is required, producers must persist **operationId, trusted actor context, and version** under a clearly bounded protocol.

## 21. MongoDB auditing and Change Streams are not the same product

MongoDB provides native auditing in specific editions/versions/configurations to track defined operations and authorization events. MongoDB Change Streams, by contrast, emit **committed data mutations** according to stream semantics.

Check:
- Which audit capabilities your edition and deployment support.
- Supported event types, filter configuration, and access controls.
- Whether authentication, authorization, DDL, and admin actions are recorded.
- Exact metadata fields captured at the source.
- Completeness guarantees across crashes and restarts.
- Performance overhead and storage retention.
- Whether Change Streams include `updateDescription`, full documents, or pre-images per configured options.

**Never claim enabling Change Streams equals enabling security auditing**, or that audit logs automatically store full before/after snapshots of every document.

## 22. DynamoDB Streams and IAM audit context

DynamoDB Streams deliver item-level mutations with keys and optional old/new images per stream view type.

However, an `UpdateItem` stream record does not automatically include the human identity or application authorization rationale.

On AWS, control-plane and data-plane auditing such as CloudTrail have distinct event scopes, data-event settings, region rules, policies, and service behaviors. Never assume every data operation is captured automatically without explicit configuration.

For domain traceability:
- Capture stable `operationId` and verified principal at the API layer.
- Write audit intents/records within the transaction scope where supported.
- Use Streams to propagate changes or outbox records.
- Distinguish TTL expirations from customer-initiated deletions via metadata/contracts rather than inferring intent from `DELETE` alone.
- Lock down IAM, stream consumers, and audit sinks independently.

## 23. Cassandra audit logging and partition boundaries

Apache Cassandra offers audit logging capabilities depending on version, configuration, and tooling; distributions vary. Verify which request types, usernames/roles, queries, and potentially sensitive bind parameters get recorded.

Keep in mind:
- Applications typically share service accounts, so the DB may not know end users.
- One logical write often fans out into multiple denormalized tables/partitions.
- Per-query DB audits do not form a single atomic business commit across partitions without transactional boundaries.
- Query text and partition keys may carry PII.
- Audit overhead and retention must be measured.
- Repairs and maintenance operations generate heavy I/O unrelated to business actions.

For business auditing, capture actor, tenant, and operation at the trusted service tier with durable persistence and recovery.

## 24. Redis: ACLs, Slow Log, and `MONITOR`

Redis exposes different diagnostic features:
- ACLs govern command and key-pattern privileges.
- ACL logs can surface certain authentication/authorization failures.
- Slow Log inspects slow commands.
- `MONITOR` streams live commands at significant overhead and data-exposure risk.
- Keyspace notifications signal key events per Redis semantics, not as a durable audit trail.

Never treat Redis `MONITOR`, Slow Log, or keyspace notifications as authoritative proof of who altered business state. Keys and arguments often carry user IDs or tokens, so minimize capture and restrict access.

To audit sensitive cache invalidations, log **action type and verified actor/service** at the application layer rather than dumping raw Redis keys.

## 25. CouchDB revisions and `_changes`

CouchDB tracks document revisions (`_rev`) and provides the `_changes` feed for replication and change tracking per engine semantics.

However:
- A revision ID does not identify the human end user.
- `_changes` does not prove authorization decisions.
- Concurrent revision conflicts require explicit app resolution policies.
- `purge` differs from logical document deletion.
- Sequences/cursors are not global wall-clock business timestamps.

Accountable document-editing trails require **trusted actor attribution at the API tier**, operation/version context, and secured audit storage rather than relying solely on `_rev`.

## 26. Audit granularity differs across graph, document, and key-value stores

For instance:
- Document DB: modifies one multi-field document.
- Key-value: overwrites an opaque byte-array value.
- Wide-column: writes across denormalized partitions and rows.
- Graph: adds or removes relationship edges between nodes.

One business fact like “revoke access” might:
- `UPDATE` an ACL document.
- `DELETE` a `user→resource` graph edge.
- `DELETE` a Redis cache key.
- Publish an invalidation event.

**Do not count four storage mutations as four separate privilege revocations.** Audit at the business-action level and store source change references for reconciliation.

## 27. Data versions and ordering reconstruct timelines

An aggregate:

~~~text
Policy p-7:
  v7 maxDiscountPercent=15
  v8 maxDiscountPercent=90
  v9 maxDiscountPercent=20
~~~

Bind audit events to transitions `7→8` and `8→9` rather than relying on timestamps alone.

When events arrive out of order:
- `v9` reaches the collector before `v8`.
- Events within the same aggregate can still be reordered cleanly using monotonic versions.
- Never assume a global total order across unrelated tenants and regions.
- A missing version signals an audit gap or undelivered event requiring reconciliation.

Use per-aggregate monotonic versions or a clearly contracted ordering source. Never trust wall-clock timestamps as strict ordering proof under clock skew.

## 28. Multiple non-identical timestamps

~~~text
requestReceivedAt
authorizationDecidedAt
sourceCommittedAt
auditRecordedAt
collectorReceivedAt
auditPersistedAt
anomalyAlertedAt
~~~

Timestamps differ due to queues, retries, network latency, and scheduling.

If a principal in Region A acts at `10:00:01` and Region B acts at `10:00:00` under skewed clocks, timestamps alone cannot establish strict precedence.

Practice:
- Synchronize clocks and monitor drift.
- Store source versions and transaction references.
- Track ingestion lag.
- Distinguish event time from processing time.
- Document timestamp uncertainty in forensic reports.

## 29. Audit completeness: proving nothing is missing

Potential blind spots:
- App crashes right before emitting the audit event.
- DB commit and outbox insert are non-atomic.
- Collector drops events under queue saturation.
- Broker retention expires before consumers catch up.
- Audit sink rejects ingestion.
- An admin disables logging.
- Direct DB connections bypass the application.
- A replica fails or a stream cursor expires.

A system cannot prove “every action was audited” merely by showing that some events arrived.

Maintain a **coverage inventory**, checkpoints/sequences, gap detection, reconciliation against DB state/CDC/admin logs, pipeline health monitoring, and audit-config verification.

## 30. Tamper resistance vs tamper evidence

**Tamper resistance:** makes unauthorized alteration or deletion difficult:
- Write-only / append-only ingestion paths.
- Separate IAM roles.
- Immutable/WORM storage where appropriate.
- Retention locks, object versioning, and access auditing.
- Network isolation and encryption.

**Tamper evidence:** makes alteration or deletion detectable if it happens:
- Cryptographic hash chaining.
- Signed batches and checkpoints.
- Externally anchored digests.
- Automated integrity verification and alerting.

Combine both. **Append-only semantics at an application API are insufficient** if the same admin can delete underlying storage files or shorten retention policies.

## 31. Conceptual hash chaining

For each defined partition with event sequence \(e_i\):

\[
h_i=H(h_{i-1}\,\Vert\,\operatorname{Canonical}(e_i))
\]

Where:
- \(H\): suitable cryptographic hash function.
- \(h_{i-1}\): prior hash in the chain.
- `Canonical`: deterministic serialization independent of JSON key order.
- \(\Vert\): byte concatenation.

Altering any past event invalidates subsequent hashes provided the verifier holds a trusted reference root.

However, an attacker with full write access to the store could **recompute the entire chain**. Therefore anchor root hashes externally, sign batches with protected keys, or store immutable checkpoints aligned with your threat model.

## 32. Hash chaining does not guarantee confidentiality or completeness

A valid hash chain verifies integrity after signing/anchoring; it does **not** by itself:
- Encrypt sensitive payloads.
- Prove the actor was genuine if the original event was forged at intake.
- Prove no operations were skipped before entering the chain.
- Eliminate clock skew.
- Establish a global total order across parallel partitions.
- Replace authorization and audit access controls.

When parallel ingest partitions run concurrently, maintain per-partition hash chains plus periodic signed manifest roots. Document partition scope, canonicalization rules, and anchoring cadence explicitly.

## 33. Signatures and independent evidence

An audit batch can:
1. Seal a sequence range and content hashes.
2. Compute a Merkle root or chained digest.
3. Sign it with a key outside the business-data admin's privileges.
4. Write the signed manifest into a separate immutable store.
5. Periodically verify manifests and alert on mismatches or missing seals.

Signing keys require full lifecycle management, rotation, tight usage permissions, and auditing. Never expose private signing keys in app logs or repositories.

**Strong evidence must withstand partial-system compromise assumptions**, not only work when every component behaves honestly.

## 34. Isolating the audit store from business-data write rights

Illustrative access matrix:

| Principal | Business DB | Audit store |
|---|---|---|
| Order service | Scoped read/write on orders | Append to ingest channel |
| Business DB admin | Bounded maintenance | No delete or alter on audits |
| Audit relay | Read outbox + publish | Append-only, no delete |
| SOC investigator | Read audits scoped to case | Read-only, no edit/delete |
| Audit administrator | Manage pipeline lifecycle | Policy changes require approval + audit |
| Privacy team | Execute policy-driven deletions | Controlled, audited workflow |

Separation of duties reduces the risk that one account can **both corrupt business data and erase its tracks**. Audits of audit-store permission changes should themselves ship to an independent destination.

## 35. Fail-open, fail-closed, and audit criticality

A classic trade-off:
> If the audit sink is unreachable, should an update to transfer limits be rejected?

Classify operations:
- **Routine telemetry:** typically fails open with bounded queues if no business invariant depends on it.
- **Mandatory compliance/security audits on high-risk actions:** may require failing closed or durably persisting locally/transactionally before confirming the operation.
- **Emergency break-glass:** may follow a pre-approved alternate workflow generating mandatory evidence and post-incident review.

Avoid one-size-fits-all policies. Do not block every benign `GET` because a debug exporter stalled; conversely, never let an operation legally/contractually requiring audit evidence silently succeed without recording it.

## 36. Bounding load and failures on the audit pipeline

Pipeline hazards:
- Event storms saturating ingestion.
- Full broker queues or runaway retries.
- Disk spools caching unencrypted PII.
- Collector crashes creating silent gaps.
- Synchronous audit writes blocking request-handling threads.

Controls:
- Classify event priority and criticality.
- Enforce bounded queues and retry budgets.
- Back mandatory audits with durable storage.
- Track `generated`, `accepted`, `persisted`, and `dropped` counters.
- Encrypt and bound retention on local spools.
- Apply circuit breakers and policy-approved degraded modes.
- Alert when backlog age exceeds SLAs.
- Never silently sample or drop critical security audits.

## 37. Sensitive data inside audit records

Audits often contain:
- User IDs, emails, IPs, and device metadata.
- Tenant and resource IDs.
- Old and new field values.
- Role and permission assignments.
- Search and query patterns.
- Attachment and document metadata.

Apply data minimization:
- Never log passwords, tokens, or private keys.
- Prefer scoped subject tokens or controlled identity references over raw PII where sufficient.
- Prefer changed field paths and versions over full document dumps.
- Record exact before/after values only for fields genuinely needed in investigations.
- Store sensitive evidence inside a dedicated restricted vault when required.
- Never paste raw audit JSON into public chats or broad tickets.

**Long-retention audits require stricter privacy care than short-lived logs**, not less.

## 38. Pseudonymization is not automatically anonymization

You can use mapping-service tokens or HMACs:

~~~text
subjectToken = HMAC(secretKey, tenantScope || ":" || principalId)
```

Benefit: correlates actions by one principal without exposing raw IDs directly.

Limitations:
- Stable tokens still allow behavioral linkage across events.
- Unsalted plain hashes of emails/phones succumb to dictionary attacks.
- Mapping tables and HMAC keys must themselves be tightly protected.
- Key rotation can complicate multi-year forensic correlation.
- Privacy regulations often still classify pseudonymized identifiers as personal data.

Never store HMAC keys or raw mapping tables inside the same store where broad investigators query logs.

## 39. Audit retention by data class

Illustrative schedule:

| Audit class | Purpose | Retention direction |
|---|---|---|
| Auth failures | Detect probing and credential misuse | Aligned with threat window/policy |
| Privileged role changes | Accountability for privilege grants | Longer when compliance requires |
| Data changes | Reconcile sensitive mutations | Per business/legal obligations |
| Sensitive reads/exports | Investigate unauthorized access | Per risk classification |
| Low-risk operational logs | Debugging and SLOs | Shorter than security audits |
| Incident evidence | Preserve case-specific artifacts | Case-driven hold and review |

No single day count fits every system. Set retention around jurisdiction/regulations, data sensitivity, investigative needs, cost, legal holds, deletion workflows, and data-subject rights.

## 40. True retention covers every copy

~~~text
Audit hot search index.
Immutable archive.
Collector disk spool.
Broker topic.
Backup/snapshot.
Incident case export.
SIEM copy.
DR replica.
```

Deleting records from a dashboard **does not erase every copy**. Legal holds may require preserving specific evidence, while privacy rules may demand erasing or restricting other fields. Define clear owners and approved lifecycles.

To minimize conflicts later, avoid writing unnecessary PII into long-term audit stores from the outset.

## 41. Anomaly detection is a sequence problem

Single events often look benign:
- Admin reads 20 orders.
- A role is granted.
- User signs in from a new device.
- Service account queries a table repeatedly.

Yet a sequence:
~~~text
1. Sign-in from an unseen context.
2. Grant export role to a newly active account.
3. Access large volumes of documents.
4. Trigger multiple downloads within minutes.
~~~

warrants investigation.

**Anomaly detection does not prove an attack on its own.** It produces **risk signals requiring verification** against business context and granted approvals.

## 42. Behavioral groups to monitor

| Category | Signals |
|---|---|
| Authentication | High failure rates, unusual MFA resets, suspicious session reuse |
| Authorization probing | Repeated `DENY` events across out-of-scope resources |
| Privilege escalation | Out-of-process role grants or policy edits |
| Data exfiltration risk | Accessing/exporting high volumes of sensitive records rapidly |
| Unusual mutations | Bulk `DELETE`/`UPDATE` across tenants, sensitive policy overrides |
| Credential/service misuse | Service accounts calling unexpected APIs |
| Data integrity risk | Abnormal financial/permission changes or out-of-band rollbacks |
| Audit evasion | Logging disabled, retention shortened, integrity mismatches |
| API abuse | Rapid enumeration, repeated invalid resource lookups |
| Operational misuse | Unscheduled/unapproved backup exports or restores |

Never assume every high-volume burst is malicious. Legitimate imports and migrations produce similar shapes—correlate signals against **change tickets, maintenance windows, owners, and approvals**.

## 43. Rule-based detection

Example requirement:
> Alert if a principal is denied access to more than 20 distinct resources within 5 minutes.

Conceptual pseudocode:

~~~text
for each audit event:
  if action = sensitive_read and outcome = AUTHORIZATION_DENIED:
    add (principalToken, resourceToken, timestamp) to bounded window

every minute:
  for each principalToken:
    distinctDeniedResources = count_distinct(last 5 minutes)
    if distinctDeniedResources >= configuredThreshold:
       raise candidate alert with safe metadata
```

Rule engineering needs:
- Event time vs ingest time handling.
- Late arrivals, retries, and deduplication.
- Per-tenant scoping.
- Bounded window TTLs.
- Protection against unbounded cardinality/memory growth.
- Controlled suppression during authorized drills/tests.
- Separate baselines for service accounts vs human users.

The 20-in-5-minutes threshold is **purely illustrative**—calibrate against real baselines.

## 44. Counting distinct resources beats counting raw log lines

An API client retrying the same call 50 times creates 50 `DENY` events, not 50 resource-enumeration targets.

Distinguish:
- Unique logical commands.
- Unique resources.
- Unique tenants.
- Distinct endpoints.
- Authenticated principals vs unauthenticated network traffic.
- Identified retry bursts.

When counting unique resources, emit **stable scoped resource tokens** rather than slapping raw resource IDs onto high-cardinality metrics.

## 45. Bulk exports and anomalous reads

Example:
~~~text
Normal actor reads 50 records/day.
Today actor reads 10,000 sensitive records in 10 minutes.
```

Record:
- Export action and dataset/tenant scope.
- Record/byte counts **as buckets or aggregates**.
- Policy decision.
- Actor class plus safe device/session context.
- Associated approval or change ticket if present.
- Baseline by role, service, and time window.

You rarely need to embed all 10,000 record IDs inside an alert event; store a detailed manifest inside a restricted evidence vault with strict retention and access controls when warranted.

## 46. Privilege changes are high-risk signals

Operations demanding dedicated auditing:
- Role assignments and revocations.
- Admin, export, and backup permission grants.
- Access-policy edits.
- MFA disabling and credential rotations.
- Service account and API token creation.
- Changes to audit logging configuration.
- Tenant ownership transfers.

A sound policy triggers rapid alerts when:
- An actor grants privileges without an approval ticket.
- A role change coincides with an anomalous login.
- A newly created privileged account performs bulk exports.
- Rapid successive grant/revoke cycles occur.

Support allowlists for legitimate maintenance without **silently suppressing all admin events**.

## 47. Baselines by actor, role, tenant, and time

A single static rule like “>1,000 reads/minute” can:
- False-positive on legitimate batch ETL jobs.
- Miss a user who normally reads 1 document/week suddenly reading 500.
- Mask anomalous behavior hidden under a noisy service account.

Build baselines around:
- Actor class (`user`, `admin`, `service`).
- Tenant workload scale.
- Normal operating hours.
- Endpoint sensitivity.
- Historical distinct resource counts.
- Approved business workflows.
- Scheduled maintenance windows.

Remember baselines can be poisoned by slow ongoing abuse or seasonal shifts. Detection rules need **drift monitoring and periodic review** rather than assuming historical traffic is always benign.

## 48. Risk scoring does not replace analyst judgment

Illustrative scoring model:

~~~text
+40: unauthorized export attempt.
+30: privilege grant without ticket.
+20: access from previously unseen device.
+20: bulk read exceeds baseline.
-30: approved maintenance workflow.
~~~

Weighted sums help triage queues, yet:
- Weights are not true probabilities of compromise.
- Correlated signals can get double-counted.
- Missing telemetry artificially lowers scores.
- Baselines skew noisily on small cohorts.
- High-scoring legitimate actions still need verification.

Never automatically lock out an entire enterprise customer solely because an additive or ML score crossed a threshold; automated responses must follow reviewed policies and escalation paths.

## 49. Sequence-based detection rules

~~~mermaid
flowchart LR
    LOGIN["Unusual login context"] --> PRIV["Privilege changed"]
    PRIV --> EXPORT["Sensitive export"]
    EXPORT --> ALERT["Risk alert / investigation"]
    APPROVAL["Change ticket / approval"] --> ALERT
~~~

Events frequently arrive out of order due to pipeline lag. Correlate by event time, identity/correlation tokens, and causal links—never merge two actors solely by IP address behind shared NATs or proxies.

A trace ID links distributed calls along one path, yet **it is neither an identity token nor proof of authorization**.

## 50. False positives, false negatives, and alert fatigue

**False positive:** Alerting on benign activity such as an approved migration.

**False negative:** Missing genuinely malicious activity, such as slow, low-rate exfiltration staying under per-minute caps.

Track:
- Precision of investigated alerts.
- Detection coverage mapped to threat scenarios.
- Mean time to detect and triage.
- Alert deduplication rates.
- Suppression rules and their expirations.
- Rule versions and rationale.
- Inconclusive cases caused by missing context.

Never silence noisy alerts by stripping sensitive event classes from the audit source. **Tune the detection layer** while preserving policy-required evidence intact.

## 51. Alerts must not leak sensitive data

Never send:
~~~text
USER person@example.com exported rows:
full names, addresses, payment identifiers...
```

Prefer:
~~~json
{
  "alertType": "sensitive_export_spike",
  "severity": "HIGH",
  "actorToken": "sub-tok-17",
  "tenantScopeToken": "tenant-tok-9",
  "datasetClass": "customer-profiles",
  "recordCountBucket": "10k-50k",
  "windowMinutes": 10,
  "caseLink": "restricted-investigation-link"
}
~~~

Protect linked case views with strict authorization. Email, chat tools, and paging platforms retain their own copies under separate retention schedules.

## 52. Defending against audit tampering and suppression

An insider admin or attacker may attempt to:
- Disable the audit pipeline.
- Alter filter configs to drop admin events.
- Shorten retention windows.
- Delete broker topics or archives.
- Skew system clocks.
- Mint a service principal bypassing the API gateway.
- Inflate sampling or drop rates.
- Strip integrity checks.

Record any such modifications **through an independent audit channel or privileged governance control**, paired with continuous health checks:
- Config-change attestation.
- Dual approval for critical audit changes.
- Immutable copies and signed checkpoints.
- Dead-man alerts when expected event rates suddenly drop to zero.
- Periodic synthetic coverage probes.

The absence of log entries **never proves no actions occurred**.

## 53. Audit coverage and event-loss metrics

| Metric | Question |
|---|---|
| `audit_events_generated` | How many events did the service emit? |
| `audit_events_committed` | How many persisted durably in source/outbox? |
| `audit_events_exported` | How many did the relay publish? |
| `audit_events_persisted` | How many reached durable backend storage? |
| `audit_gap_count` | Are any sequence/operation refs missing? |
| `audit_delivery_lag` | How long do events take to reach the sink? |
| `audit_queue_oldest_age` | How stale is the oldest queued backlog item? |
| `audit_integrity_failures` | Did any hash/signature checks fail? |
| `authz_deny_rate` | Is probing spiking? |
| `privileged_action_rate` | Are high-risk operations shifting? |
| `sensitive_export_bytes` | How much sensitive data is being exported? |
| `detector_alerts_by_rule` | Which rules are noisy? |
| `detector_false_positive_reviews` | Is tuning improving precision? |
| `audit_config_changes` | Did coverage or retention rules change? |

Never put unbounded `actorId`, `orderId`, or `traceId` values into metric labels; use controlled dimensions and run detailed queries inside the access-controlled audit store.

## 54. Ingestion volume, storage, and audit cost math

If a system emits 1,000 audit events/second at 1 KB (decimal) each:

\[
1.000\times1\ \mathrm{KB/s}=1\ \mathrm{MB/s}
\]

Over one constant-load day:

\[
1\times86.400=86.400\ \mathrm{MB}\approx86{,}4\ \mathrm{GB/day}
\]

Retaining 90 days raw equals roughly:

\[
86{,}4\times90=7.776\ \mathrm{GB}
\]

before accounting for indexes, compression, replicas, archives, snapshots, network ingress/egress, and query compute.

**Never randomly sample away critical security audits just to cut bills.** First trim unnecessary payload fields, tier retention properly, remove duplicate transport hops, and optimize high-cardinality indexes.

## 55. Audit event classification and retention

Illustrative policy:

~~~yaml
dataset: privileged-data-audit
owner: security-platform
classification: restricted
requiredEvents:
  - role.grant
  - role.revoke
  - sensitive.export
  - policy.update
  - audit.config.change
allowedFields:
  - eventType
  - actorToken
  - resourceType
  - tenantScopeToken
  - decision
  - outcome
  - sourceVersion
  - occurredAt
  - recordedAt
  - correlationId
integrity: "append-only plus signed checkpoints"
retention: "approved security/legal schedule"
accessRole: "authorized-investigator"
deletion: "case/legal-hold-aware lifecycle"
~~~

This is an illustrative policy structure, not ready-to-paste cloud or DB config. Real policies require an owner, approver, exception path, review cadence, and verification tests.

## 56. Evidence extraction and chain of custody

During an investigation:
1. Record case ID, investigator, timestamp, and collection scope.
2. Identify sources: IdP, API audit, DB audit/CDC, control plane, brokers.
3. Export via authorized tooling rather than ad-hoc copying.
4. Record content digests, file metadata, and recipients.
5. Keep originals read-only and analyze working copies.
6. Log every access and handoff.
7. Verify cryptographic signatures and hash checkpoints where available.
8. Explicitly document any gaps, late arrivals, and clock uncertainty.
9. State conclusions strictly supported by evidence strength.
10. Dispose of or retain evidence per approved retention and legal-hold schedules.

No log file is automatically “forensically admissible” if its origin, integrity, and custody chain are questionable.

## 57. Incident response: anomalous bulk export

Scenario: a service account newly receives export rights and reads hundreds of thousands of records.

Runbook:
1. Validate the alert rule, checking for false positives and approved change tickets.
2. Preserve audit context and check for gaps or integrity anomalies.
3. Inspect principal, session, device/network context, and recent IAM changes.
4. Reconcile exactly which data scope was accessed/exported against active privileges.
5. Quarantine/revoke credentials or suspend permissions per incident policy if warranted.
6. Check downstream exports, object storage buckets, logs, and authorized egress records.
7. Cross-check source data versions with audit logs.
8. Classify impact and affected subjects; execute internal and regulatory notifications if required.
9. Remediate safely: tighten controls, rotate keys, and improve detection rules.
10. Write an incident report detailing timeline, confidence levels, and supporting evidence.

Never attach bulk exported rows into alerts or tickets “to speed up triage.”

## 58. Incident response: unauthorized data modification

A policy's max discount jumped from 15 to 90:
1. Check current state and version.
2. Trace back to the `v7→v8` audit event.
3. Verify actor attribution and policy evaluation.
4. Inspect login sessions, role changes, and correlated calls.
5. Verify whether CDC and outbox records match the same operation and version.
6. Check audit-store integrity and sequence gaps.
7. Identify downstream orders and side effects affected.
8. Execute approved business corrections/rollbacks without fabricating fake historical entries.
9. Verify consumer, cache, and search-index propagation post-correction.
10. Add tighter guards and approval gates on sensitive configuration fields.

**Rolling back state never erases the fact that the mutation happened**; the correction itself must emit its own event and audit record.

## 59. Incident response: missing audit trail

Suppose the source holds versions 11 and 13, yet no committed audit for `v12` appears.

Investigate:
- Did the app emit an outbox record for `v12`?
- Did the source mutation and outbox share an atomic scope?
- Did the relay skip a checkpoint or offset?
- Did broker retention expire?
- Did the collector drop or reject the message?
- Did the sink expire or delete records early?
- Did deduplication mistakenly collapse the event ID?
- Did a direct DB write bypass the application?
- Did a database repair or migration bump the version?
- Were any audit configuration changes made?

Never invent a fake “`v12` committed by admin” entry without evidence. Record a dedicated **reconstruction finding** noting provenance and confidence while preserving the truth that the original audit event is absent.

## 60. Read auditing also has limits

Reading a document emits no CDC write event.

Therefore, if you need to answer:
- Who read a user profile?
- Who exported a report?
- Who opened financial records?
- Who was denied read access?

you need **data access auditing** at the API/query gateway or database audit layer—CDC alone cannot answer this.

Still, logging every `GET` with full resource IDs can be prohibitively expensive and invasive. Tier by risk:
- Sensitive reads: log per-request events.
- Bulk exports: audit transaction metadata and aggregate volume.
- Routine low-risk reads: aggregate metrics or sampled diagnostics per policy.
- Denied accesses: rate-guarded security events under explicit logging contracts.

## 61. Direct DB access can bypass application audits

An admin or batch script connecting straight to the database bypasses the API:
- API audits see nothing.
- CDC sees the storage mutation.
- DB-native auditing (when enabled) captures the DB principal and operation.
- Control-plane/IAM logs capture credential usage.

Controls needed:
- Network and IAM barriers preventing unauthorized direct access.
- DB-native auditing where supported.
- Distinct service accounts and privileged identities.
- Trusted correlation/operation tags where supported.
- Automated reconciliation comparing CDC against application audits.
- Alerts whenever storage mutations lack matching expected audit records.

Never assume every mutation lacking an app audit is malicious: approved migrations or emergency repairs are exceptions, yet every exception must retain ownership and approval evidence.

## 62. Designing audit tests for failures and abuse

| Scenario | What must be proven |
|---|---|
| Unauthorized read/write | Deny event records trusted principal and provenance |
| Authorized write commit | Committed audit matches exact tenant scope and version |
| Commit rollback | No false `committed-success` event emitted |
| Commit outcome unknown | `UNKNOWN` audit recorded and reconciled later |
| Crash after DB commit, before relay | Outbox still holds the durable event |
| Duplicate relay publish on ACK loss | Logical audit fact is not double-counted |
| Expired CDC cursor | Rebuild/gap alert fires rather than silently skipping |
| Direct DB admin mutation | DB-native/control-plane audit or gap detection catches it |
| Actor impersonation | Server-verified identity plus delegated context recorded |
| Cross-tenant attempt | Tenant scope and authorization accurately captured |
| Bulk export spike | Detector fires with safe context and low false positives |
| Unapproved role grant | Alert links to missing change approval |
| Log pipeline outage | Critical events follow defined fail-closed/spool policy |
| Audit admin tries deleting store | IAM/WORM/signatures block or detect tampering |
| Clock skew and out-of-order arrival | Versions/sequences preserve order over raw timestamps |
| PII in payloads | Minimization and redaction tests pass |
| Legal hold / deletion | Retention lifecycle executes with verifiable evidence |
| Replay / retry | Deterministic IDs and inbox dedup behave cleanly |

These technical tests belong to the engineering design checklist; content QA runs separately in the documentation workflow.

## 63. Checklist for designing business-aligned auditing

1. Inventory sensitive resources and operations.
2. Classify reads, writes, role/admin actions, and failed attempts.
3. Specify exact trust boundaries where actors are authenticated.
4. Separate human, service, delegated, and break-glass identities.
5. Capture authorization decisions alongside policy IDs and versions.
6. Distinguish attempted, denied, committed, failed, and unknown outcomes.
7. Bind data mutations via source versions and `operationId`.
8. Use transactions/outboxes or recoverable protocols for committed audits.
9. Use CDC to verify storage state rather than guessing actors blindly.
10. Design deterministic event IDs, dedup, ordering scope, and gap detection.
11. Capture changed field paths and safe before/after context per data classification.
12. Protect the audit store via separation of duties and append-only controls.
13. Add signed checkpoints and integrity verification matched to the threat model.
14. Enforce RBAC, encryption, tenant isolation, and read auditing on the audit store itself.
15. Assign owners for retention, legal holds, and deletion policies.
16. Monitor audit delivery lag, queue backlog, drops, and config edits.
17. Build detection rules, baselines, tuning loops, and alert triage runbooks.
18. Drill missing-event incidents, admin compromises, and anomalous exports.
19. Track ingestion, indexing, storage cost, and capacity budgets.
20. Re-review audit coverage whenever code, schemas, RBAC, or topology change.

## 64. Common misconceptions

| Misconception | Why it is wrong | Accurate view |
|---|---|---|
| CDC equals auditing | CDC usually lacks actor and authz context | Combine with trusted identity/authz sources |
| `INFO` logs are immutable evidence | Easily dropped, edited, or deleted | Enforce integrity controls and proper storage |
| Receiving a request means the mutation succeeded | Validation or commit can fail | Track distinct execution outcomes |
| Timeout means DB rolled back | Commit outcome may be `UNKNOWN` | Reconcile authoritatively |
| Actor ID from an HTTP header is trustworthy | Clients can spoof headers | Use server-verified identity |
| DB service account identifies the end user | Multiple users share one connection | Capture app-level actor attribution |
| One DB mutation = one business event | Fan-out writes/denormalization | Audit at business-action granularity |
| Timestamps suffice to order across regions | Clock skew and concurrency distort order | Rely on source versions/sequences |
| All `GET` reads show up in CDC | `GET` causes no storage write | Use dedicated data-access auditing |
| Hash chaining prevents all tampering | Attackers with full write access can recompute chains | Use external anchors and signatures |
| Immutable means confidential | Integrity differs from confidentiality | Also enforce encryption and RBAC |
| Append-only APIs stop DBAs | DBAs can alter underlying storage | Enforce separation of duties |
| Audits always need full before/after PII | Increases leak risk and retention conflict | Apply data minimization |
| Hashing emails provides complete anonymization | Vulnerable to dictionary and linkage attacks | Govern under pseudonymization policy |
| Trace ID equals principal identity | Only correlates spans | Enforce separate authn/authz |
| Broker offset is a good audit event ID | Republishing changes offsets | Use a stable logical `eventId` |
| Successful publish means consumer stored it | ACK loss and retries occur | Track end-to-end persistence |
| Log only successful operations | Misses probing and enumeration | Log security-relevant denied attempts |
| Full per-document audit on every `GET` is cheap | Huge volume and cost | Classify by risk |
| One global threshold catches every attack | Baselines vary by role and workload | Use scoped baselines and context |
| Every alert proves an attack | False positives happen | Follow structured investigation workflows |
| Nighttime role changes are always malicious | Scheduled maintenance exists | Correlate with approved change tickets |
| Silence means zero activity | Audit pipeline may be broken or disabled | Monitor coverage and pipeline health |
| Dashboard retention equals total system retention | Archives, backups, and spools remain | Govern full copy lifecycle |
| Keeping PII forever in WORM is ideal | Clashes with privacy/erasure laws | Minimize PII and govern retention |
| Randomly sample all audits at 1% to save money | Drops critical security evidence | Tier by criticality and retention |
| One audit store covers an entire investigation | IdP, DB, and control plane hold key pieces | Build multi-source timelines |
| Rolling back state erases prior actions | The unauthorized edit still happened | Emit separate correction audits |
| Direct DB mutations always trigger API audits | They bypass app services | Enable DB/control-plane audits + gap checks |
| If audit sink goes down, halt every API | Event criticality varies | Define per-operation failure policies |

## 65. Practice exercises

### Exercise 1 — Distinguishing five telemetry sources

Given an application log, a trace span, a MongoDB CDC `UPDATE`, a domain event `OrderCancelled`, and an audit `order.cancel.allowed`: identify which question each answers and what none can prove alone.

### Exercise 2 — Trusted actor attribution

An endpoint reads `X-User-Id` from client headers and records it as `actorId` in audits. Analyze the trust-boundary flaw and describe a proper identity source.

### Exercise 3 — Shared service accounts

All MongoDB requests authenticate as `order-service`. How do you attribute operations accurately to human users or admins without fabricating evidence?

### Exercise 4 — Attempted vs committed

A user sends `DELETE`; authorization passes, yet the DB transaction rolls back. Design the audit events and outcomes without falsely claiming the document was deleted.

### Exercise 5 — Authorization denials

A user attempts to read a resource outside their tenant. Which fields belong in the audit event, and what sensitive data must be omitted?

### Exercise 6 — Envelope schema design

Design an audit JSON envelope containing `eventId`, `schemaVersion`, `actor`, `tenant`, `action`, `resource`, policy decision, outcome, source version, and trace/correlation IDs. Explain the trust source for each field.

### Exercise 7 — Before/after tracking

You need to audit edits to `maxDiscountPercent` and `passwordHash`. For each field, decide whether to store raw values, buckets, hashes, field paths only, or omit—and justify why.

### Exercise 8 — Version reconstruction

A document progresses `v7→v8→v9`, yet events reach the collector in order `v9, v7, v8`. Design timeline reconstruction and missing-version detection.

### Exercise 9 — Transactional outbox

Write MongoDB pseudocode updating a policy guarded by `expectedVersion` and inserting into `auditOutbox` within the same transaction, handling `matchedCount=0`.

### Exercise 10 — Unknown commit outcomes

A client times out right after DB commit. How must outcomes and retries be handled so duplicate `committed` audit facts are never created?

### Exercise 11 — Broker duplicates

A relay publishes `aud-900` twice. Design deduplication distinguishing transport redelivery from two legitimate retry attempts.

### Exercise 12 — CDC lacks actors

A MongoDB Change Stream delivers only `documentKey` and `updateDescription`. Why must you never guess the actor using the closest-timestamp HTTP request?

### Exercise 13 — MongoDB auditing

Build a checklist to verify for your edition/config/version whether authn, authz, DDL, and data mutations are logged. Contrast Change Streams with security audit logging.

### Exercise 14 — DynamoDB Streams

Compare DynamoDB item images with IAM/control-plane/data-access audits; how do you tie mutations reliably to application actors?

### Exercise 15 — Cassandra denormalization

One logical operation updates three denormalized tables. Why should three DB/CDC records not be counted as three separate business actions?

### Exercise 16 — Redis diagnostics

A team proposes using `MONITOR` and keyspace notifications as their security audit trail. Critique durability, actor identity, performance overhead, and key privacy.

### Exercise 17 — CouchDB revisions

A document's `_rev` updates and shows up in `_changes`. Why is that insufficient to prove who edited it and whether they were authorized at that moment?

### Exercise 18 — Hash chaining

Write the formula \(h_i=H(h_{i-1}\Vert Canonical(e_i))\) and explain why external anchors or signed checkpoints are necessary against full-store chain recomputation.

### Exercise 19 — Separation of duties

Currently one DBA can both edit `orders` and delete audit store records. Design IAM roles, append-only policies, external anchors, and access audits to break that risk.

### Exercise 20 — Audit pipeline outages

The audit broker is down. Distinguish low-sensitivity `GET`s from mandatory-audit admin role grants, and propose a justified failure policy for each.

### Exercise 21 — Detecting unauthorized probing

Design a detection rule firing when a principal hits 20 denied distinct resources in 5 minutes. Account for retries, late events, tenant boundaries, and false positives.

### Exercise 22 — Bulk export anomalies

A user reads 10,000 records in 10 minutes against a 50/day baseline. Specify what investigative context is needed and how to alert without stuffing 10,000 PII IDs into the alert payload.

### Exercise 23 — Privilege-escalation chains

Map the sequence: new login context → export role granted → bulk export. Specify correlation keys and when to escalate to the SOC.

### Exercise 24 — Service-account baselines

A scheduled batch ETL legitimately reads thousands of rows nightly. How do you suppress false positives while still catching unauthorized off-schedule exports?

### Exercise 25 — Risk scoring

Design a multi-signal risk score. Explain why the score is not an attack probability and why tenants should never be locked solely on an automated threshold.

### Exercise 26 — Audit gaps

Source versions jump `v11→v13` while `v12` is missing from audits. Write an investigation runbook covering outbox, relay, broker, collector, retention, and direct DB writes.

### Exercise 27 — Sensitive data retention

Audit logs holding user emails and old/new addresses are kept for years. Propose data minimization, privacy review controls, restricted evidence stores, and retention policies.

### Exercise 28 — Legal holds

A user requests erasure while related audit records sit under a legal hold. Design a workflow classifying fields to retain vs erase, approvals, verification, and audit evidence.

### Exercise 29 — Cost estimation

At 1,000 audit events/s, 1 KB (decimal) per event, and 90-day retention, compute daily raw GB and 90-day raw GB before indexes and replicas.

### Exercise 30 — Detecting audit suppression

Design alerts for logging config changes, sudden drops to zero event rate, missing integrity checkpoints, and shortened retention windows.

### Exercise 31 — Discount-policy override incident

`maxDiscountPercent` changed from 15 to 90. Combine actor audits, authorization decisions, state versions, CDC, IdP sessions, change tickets, and downstream impact to reconstruct the timeline and remediate cleanly.

### Exercise 32 — Evidence custody

An incident requires exporting audit records for investigators. Define a procedure recording sources, digests, access permissions, timestamps, transfers, and verification without spawning uncontrolled copies.

### Exercise 33 — Comprehensive architecture exercise

A platform runs Java services with MongoDB orders, DynamoDB preferences, Cassandra activity logs, Redis caches, and an audit/SIEM backend. Design:

1. An inventory of sensitive operations requiring auditing.
2. Trusted actor, tenant, and authorization contexts.
3. Audit envelopes and deterministic event ID schemas.
4. Atomic mutation audit/outbox persistence where supported.
5. Integration of CDC, DB-native audits, and control-plane evidence.
6. Tamper-resistant/-evident storage and separation of duties.
7. Data minimization, field classifications, retention, and legal holds.
8. Detection rules for role grants, denied accesses, and bulk exports.
9. Gap, delivery, integrity metrics, replay, and reconciliation.
10. Incident runbooks and fault tests for compromise and collector outages.

### Exercise 34 — Critiquing a flawed design

A team proposes:

~~~text
Use MongoDB Change Streams as the entire audit system.
Read actorId from HTTP X-User-Id.
Emit data.deleted as soon as the API receives DELETE.
Log only successful operations.
Store full before/after documents and access tokens.
Let DBAs delete audit logs on demand.
Match mutations to requests by closest timestamp.
Use broker offsets as audit event IDs.
Treat DENY > 10 as proof of an attacker.
If the audit cursor is lost, resume from latest.
~~~

Identify every flawed assumption, explain its consequences, and redesign the architecture with trusted actor attribution, commit evidence, completeness checks, integrity controls, detection triage, privacy, and recovery.

---

**Conclusion:** NoSQL auditing must accurately record **who or which service acted, on which resource and scope, under what authorization decision, with what outcome, and how far mutation commit was verified**. **Application logs, traces, CDC streams, domain events, and audit records play complementary roles and never substitute automatically for one another.** Reliable traceability binds trusted identity, authorization context, operation IDs, source versions, and atomic transaction/outbox boundaries; strong evidence relies on separation of duties, append-only/tamper-evident controls, gap detection, governed retention, and privacy minimization. Anomaly detection must correlate sequences of logins, privilege changes, reads, exports, mutations, and audit-config edits against baselines and approvals while accounting for false positives before drawing conclusions. A sound audit architecture uncovers and resolves incidents **without turning the audit store itself into a PII leak vector, a blind spot for erased tracks, or a flood of meaningless alerts**.
