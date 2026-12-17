# Capstone: Secure Service Composition

A multi-service system does not become secure simply because each service authenticates callers, connections are encrypted, and all components belong to the same organization. Severe incidents occur **in how services compose**: an API verifies user permissions properly yet pushes an unverified tenant ID into a queue; a worker uses a system credential to read out-of-scope data; Billing Service trusts a token meant for Learning Service; or a notification service forwards a sensitive report to the wrong recipient. Such flaws rarely appear in isolated component unit tests because **the flow of identities, permissions, data, and side effects** emerges only when services operate together.

**Secure service composition** is the discipline of designing, implementing, and verifying multi-service collaboration so privileges never expand silently across hops, trust boundaries stay controlled, each component holds only needed rights, data stays bound to its purpose, failures remain safe, and the whole chain is backed by independent evidence.

This lesson belongs to the **Case study service** chapter of module **Security Design – Secure Design Principles**. It is a **hands-on capstone** connecting core secure design principles: **least privilege**, **secure defaults**, **defense in depth**, **fail-secure error handling**, **attack-surface reduction**, **trust boundary identification**, and **pre-deployment architectural evaluation**.

> Most important takeaway in secure service composition: a service holding technical capability to perform an action **does not mean** it is allowed to perform that action on behalf of every user, on every resource, at every moment. Every boundary crossing of privileges or data requires a contract with clear provenance and verification.

The lesson follows a multi-tenant online learning platform throughout. Instructors manage courses; learners access lessons; organizations buy subscriptions; admins export progress reports; emails and report generation run asynchronously. Service names, IDs, policies, and data are hypothetical for instruction, not describing any real organization's production.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain how the security of a multi-service chain differs from individual component security.
2. Inventory assets, actors, actions, trust boundaries, data flows, and privileges across every hop.
3. Distinguish end-user identity, workload identity, delegated authority, resource ownership, and policy decisions.
4. Design service-to-service communication with peer authentication, audience-bound tokens, action/resource authorization, and scoped data.
5. Analyze confused deputy, lateral movement, cross-tenant disclosure, replays, and event provenance across synchronous and asynchronous flows.
6. Select defense-in-depth controls across gateways, services, queues, databases, storage, and external providers.
7. Design retries, idempotency, reauthorization, cancellation, compensation, and secure failures.
8. Specify audit semantics and observability to investigate full chains without opening new data leaks.
9. Turn threat models into security invariants, acceptance criteria, and E2E tests backed by reliable oracles.
10. Weigh trade-offs, migrations, rolling deploys, rollbacks, and residual risks to make sound architectural decisions.

## 2. Case study: multi-tenant online learning platform

Suppose the platform serves two organizations: **tenant A** and **tenant B**. Each tenant has its own admins, instructors, learners, and data. Shared cluster infrastructure may host services for both tenants, yet access to data and operations is never shared by default.

Core services:

| Component | Function | Notable assets/risks |
|---|---|---|
| API Gateway | Accepts requests, validates baseline ingress conditions | Tokens, principal context, traffic abuse |
| Identity Service | Authenticates users, issues/revokes sessions and tokens | Identities, credentials, issuer/trust root |
| Policy/Authorization Service | Decides action/resource access | Tenants, roles, relationships, policy versions |
| Course Service | Courses, instructor assignments, enrollments | Course ownership, learning data |
| Progress Service | Learner progress and grades | Personal data, result integrity |
| Billing Service | Entitlements, subscriptions, invoices | Payment data, business privileges |
| Report Service | Accepts report generation commands | Command provenance, allowed fields |
| Export Worker | Reads data and produces report files | Workload credentials, cross-tenant leakage |
| Notification Service | Sends scoped notifications | Recipients, content, links/capabilities |
| Event Broker/Queue | Transports commands and events | Producer identity, replays, retries, DLQs |
| Database and Cache | Persists state and serves fast reads | Scope, cache keys, snapshots, backups |
| Object Storage | Stores reports and temp files | ACLs, encryption, retention, signed URLs |
| Audit/Observability | Records decisions, outcomes, errors, detections | Integrity, completeness, PII |
| Email Provider | External message delivery | Data purpose, partner identity, acks |
| CI/CD and Control Plane | Deploys services, provisions IAM and configs | Supply chain, policy drift, admin rights |

### 2.1. Selected capstone workflow

A tenant A admin requests an **export of learning progress** for course A. The request traverses Gateway → Report Service → Authorization → command DB/outbox → queue → Export Worker → Progress Service/DB → Object Storage → Download Gateway; Notification Service may email when the report is ready.

Legitimate business purpose: authorized callers receive a file containing **only learners and fields within their granted scope**, valid for a bounded lifetime, with verifiable creation and download evidence.

### 2.2. Assumptions that must not be accepted by default

- Report Service and Progress Service share a cluster, so they trust each other inherently.
- Internal queues hold only valid messages.
- Workers hold DB credentials, so every query a worker runs is valid.
- Gateway authenticated the request, so downstreams need no AuthZ.
- An event carrying `tenant_id` means the tenant was verified.
- mTLS between services permits reading every peer resource.
- Files are encrypted at rest, so download links cannot leak.
- API returning 403 means downstreams produced zero side effects.
- Logs reading "completed" prove the object committed and reached the right recipient.
- Rolling back container images suffices to reverse all security effects.

Each claim above must be treated as a **trust assumption to test**, never an unquestioned baseline truth.

## 3. Composition and data-flow diagram

~~~mermaid
flowchart LR
    U[Tenant A Admin] --> G[API Gateway]
    G --> ID[Identity Provider]
    G --> R[Report Service]
    R --> P[Authorization / Policy]
    R --> C[(Command DB + Outbox)]
    C --> Q[(Queue)]
    Q --> W[Export Worker]
    W --> S[Progress Service]
    S --> DB[(Learning Database)]
    W --> O[(Private Object Storage)]
    W --> N[Notification Service]
    N --> E[External Email Provider]
    O --> D[Download Gateway]
    D --> U
    R --> A[(Audit Pipeline)]
    W --> A
    D --> A
~~~

This diagram shows **logical flow**. One component may span multiple accounts, regions, or databases; real deployments must replace illustrative diagrams with actual topologies and permission boundaries.

### 3.1. Reading the flow through a security lens

For every edge, answer:

1. Is the caller human, service, automation, or partner?
2. Which peer was authenticated, and by what mechanism?
3. Who is the originating user that initiated the task?
4. Which action and resource are requested?
5. Where are tenant and resource ownership verified?
6. Is delegated authority allowed to cross this hop?
7. Does transmitted data match purpose and data classification?
8. Does the receiver validate scope independently rather than trusting inputs?
9. When a dependency fails to respond, what state does the system preserve?
10. How are side effects in DBs, queues, storage, or providers audited?

### 3.2. Never draw the "internal network" as a single trust zone

Even when Report and Billing run in the same VPC, **their business permission boundaries differ**. Services owned by the same team may still need separate scopes if one carries a larger blast radius or handles more sensitive data.

## 4. Asset inventory and protection objectives

Design reviews must go beyond listing hosts. Assets span data, identities, policies, secrets, configurations, replicas, and recovery capacity.

| ID | Asset | Confidentiality | Integrity | Availability/Recovery |
|---|---|---|---|---|
| AS-01 | Learner profiles, emails, progress | High | High | Per business SLA |
| AS-02 | Grades and certificates | Restricted to authorized | Very high | High |
| AS-03 | User sessions, workload credentials | Very high | Very high | Rotation/revocation required |
| AS-04 | Roles, tenant ownership, AuthZ policies | Per classification | Very high | High |
| AS-05 | Subscriptions/entitlements | High | Very high | High |
| AS-06 | Export commands and job states | Scoped | High | Retry/reconciliation |
| AS-07 | Report objects/files and signed URLs | Very high if containing PII | High | TTL/cleanup |
| AS-08 | Queue messages, DLQs, caches | Per payload | High | Backlog/replay |
| AS-09 | Audit events and security alerts | May contain PII | Very high | Completeness |
| AS-10 | IAM policies, deployment artifacts | Partially sensitive | Very high | Safe rollback |
| AS-11 | Encryption keys, signing trust roots | Very high | Very high | Key recovery |
| AS-12 | Backups and derived datasets | Matches source data | High | Recoverable |
| AS-13 | External provider grants | High | High | Revocation and reconciliation |

### 4.1. Every copy is part of the problem

Learner data can live across Progress DB, caches, event streams, CSV reports, analytics, backups, DLQs, and telemetry. Blocking tenant B in one API response is insufficient if **export files or caches** still leak B's data.

### 4.2. Protect metadata too

Filenames, object keys, learner counts, trace tags, error messages, URLs, and class/tenant labels can leak sensitive facts on their own. Never treat metadata as public by default.

### 4.3. Data owners differ from component owners

The team operating Export Worker may lack authority to decide whether learner emails or sensitive notes may be exported. Data owners define purpose and scope; service owners implement and prove controls.

## 5. Trust boundary registry

| ID | Source → Target | Trust shift | What must be verified |
|---|---|---|---|
| TB-01 | Client → Gateway | Untrusted inputs and tokens | AuthN, validation, rate limits |
| TB-02 | Gateway → Report | Verified identity context handoff | Principal provenance, AuthZ |
| TB-03 | Report → Policy | Delegated decision across component | Audience, resource, policy freshness |
| TB-04 | Report → Command DB | Decision to durable command | Transaction/order, actor, scope |
| TB-05 | Outbox → Queue | Async event transport | Producer ACLs, schema, anti-replay |
| TB-06 | Queue → Worker | Message to privileged execution | Command provenance, reauthorization |
| TB-07 | Worker → Progress | Workload reads tenant data | Service identity, resource-level AuthZ |
| TB-08 | Progress → DB | Logic to authoritative store | DB role, tenant isolation |
| TB-09 | Worker → Storage | Writing sensitive copies | Write scope, encryption, private ACLs |
| TB-10 | Storage → Download | Stored object served to client | Object AuthZ, expiry/revocation |
| TB-11 | Notification → Provider | Data leaves organization | Recipient, purpose, minimization |
| TB-12 | Service → Audit | Evidence risking loss/exposure | Durable events, provenance, redaction |
| TB-13 | CI/CD → Runtime | Power to alter system and policies | Artifact provenance, deploy auth |
| TB-14 | Tenant A → Shared Infra → B | Any shared resource layer | Tenant isolation across all hops |

Boundaries can exist **inside a single service**. Serializing domain entities into responses or turning unauthenticated inputs into verified commands are semantic boundaries even without network calls.

## 6. Cross-composition security invariants

An **invariant** must hold regardless of routing, retries, failures, software versions, or load conditions.

| ID | Invariant | Minimum evidence |
|---|---|---|
| INV-01 | Never process data outside granted tenant/resource scope | AuthZ decisions and query/output checks |
| INV-02 | Workload credentials never elevate the initiator's privileges | Worker checks + IAM denial tests |
| INV-03 | Tokens validate only for exact issuer/audience/scope | Negative token tests |
| INV-04 | Services never implicitly trust peers based on shared network | Per-hop access control |
| INV-05 | Async commands carry trusted producer and actor provenance | Command DB, queue ACLs, worker checks |
| INV-06 | `DENY` or `UNKNOWN` creates zero sensitive side effects | DB/outbox/storage/provider checks |
| INV-07 | Exported data honors field allowlists, purpose, and retention | File inspection and policy checks |
| INV-08 | Retries/duplicates never multiply effects beyond semantics | Idempotency/transaction state |
| INV-09 | Revocations apply per contract at execution and download | Race and link-access tests |
| INV-10 | Version mismatches or missing context never widen scope | Mixed-version tests |
| INV-11 | Dependency failures never fall back to broader privileges | Fault injection |
| INV-12 | Every outcome has semantically accurate audit evidence | Reconciliation |
| INV-13 | Isolation holds even under heavy load from one tenant | Quotas, bulkheads, metrics |
| INV-14 | Rollbacks/restores never reactivate revoked privileges | Recovery checks |
| INV-15 | Copies, links, and secrets have managed lifecycles | TTL, cleanup, revocation tests |

### 6.1. Invariants vs. implementation details

"Using mTLS" is **a mechanism**. "Unrecognized workloads cannot read report data" is **a security outcome**. Tests must prove outcomes; verifying mTLS config helps, yet you must still run unauthorized access probes because mTLS does not enforce object-level authorization.

### 6.2. Express invariants by action and resource

Instead of "the API is secure," state: **"For every principal in tenant A lacking a grant for B, any request or event attempting to read, export, or download B's data is denied and creates zero copies of B accessible to that principal."**

## 7. Distinguishing Authentication, Authorization, and Delegation

### 7.1. Authentication: who is calling?

APIs validate human sessions, OAuth access tokens, or workload identities. A service certificate proves peer possession of a matching key, yet **says nothing** about which reports the end user may generate.

### 7.2. Authorization: is this permitted?

Permissions weigh **principal + action + resource + tenant + purpose + context**. Examples:

- Admin A may export progress for course A.
- Teacher A views progress for assigned classes without automatically exporting all contact details.
- Billing Service accesses entitlements for valid subscriptions without reading `supportNotes`.
- Export Worker reads scoped views without editing grades or certificates.

### 7.3. Delegation: acting for whom, under what bounds?

A support agent may act on behalf of a user under a ticket, with audits recording **the support agent as initiator**, the user as subject, and the grant/ticket as justification. A worker executing a job created by admin A does not become a "system-wide admin."

### 7.4. Comparison table

| Question | Authentication | Authorization | Delegation |
|---|---|---|---|
| Who is the peer? | Verifies identity | Insufficient alone | Insufficient alone |
| Which objects may be read? | Does not decide | Action/resource/tenant | May narrow scope |
| Can it act for another user? | Not by default | Checks conditions | Requires grant and expiry |
| Can tokens forward across services? | Must match audience | Must carry scope | Use token exchange if designed |
| What does audit record? | Authenticated principal | Decision, policy | Initiator, executor, subject, grant |

## 8. End-user identity and workload identity are not interchangeable

An export request carries two identity layers:

1. **End user:** tenant A admin initiating the action.
2. **Workload:** Report Service, Queue Relay, or Export Worker executing under its own service identity.

Even when Worker holds broader DB rights than the user, that is purely technical capacity. Worker must verify that using its technical capability **matches an authorized command**.

### 8.1. Example security context

~~~yaml
command_id: cmd-demo-401
action: report.export
initiator:
  principal_id: admin-A
  principal_type: human
  verified_tenant_id: tenant-A
resource:
  course_id: course-A-17
  resource_owner_tenant: tenant-A
authorization:
  policy_id: export-learning-progress
  policy_version: p23
  decision_ref: decision-882
data_contract:
  schema_version: 3
  allowed_field_groups:
    - learner_public_reference
    - course_progress
  purpose: tenant-learning-report
execution:
  deadline: bounded
  reauthorization_policy: recheck-before-data-read
~~~

This is an **illustrative template**. Queue events may carry only `command_id` and minimal metadata, letting the worker fetch the **authoritative command** from the DB rather than trusting an entire payload self-reported by a producer.

### 8.2. Never accept actor/tenant from untrusted headers

Clients can send arbitrary `X-User-Id` or `X-Tenant-Id`. Gateways and services must never treat them as verified authority unless created by a trusted component, stripped from client spoofing, and verified per contract.

### 8.3. Never turn service accounts into root to bypass errors

When DB or KMS returns `permission denied`, recovery must never switch to superuser, borrow shared admin tokens, or turn off authorization. Least privilege must hold on failure paths too.

## 9. Token audience, scope, and token exchange

A token valid at service A is not automatically valid at service B.

### 9.1. Properties to validate

- **Issuer:** trusted issuer matching environment.
- **Subject:** identity represented by the token.
- **Audience:** intended recipient service.
- **Expiry / not-before:** valid time window per policy.
- **Signature / key trust:** signature, trust root, and key rotation.
- **Scope/permission:** specific allowed actions.
- **Tenant/resource binding:** prevents cross-resource reuse.
- **Delegation provenance:** on-behalf-of chain where applicable.
- **Revocation/freshness:** vital for high-consequence actions.

### 9.2. Avoid arbitrary token forwarding

If Report API receives a client token with `audience=report-api` and forwards it verbatim to Progress Service, Progress must not ignore audience checks just because both belong to the same company. Use **token exchange** or a designed delegation flow yielding a token with `audience=progress-service` and minimal scope.

### 9.3. Workload mTLS still requires authorization

mTLS authenticates peers and encrypts channels. If Export Worker is compromised while holding a valid certificate, Progress Service must still constrain queries and data scopes. Firewalls and mTLS cannot stop confused deputy attacks alone.

## 10. Preventing confused deputy in the case study

**Confused deputy** occurs when a high-privilege service acts for a lower-privilege caller without enforcing constraints on that privilege.

### 10.1. Attack scenario

Report API lets users pass `tenant_id` in the body. The API checks login status without verifying which tenant the user administers. Worker holds `SELECT` across Progress DB. User A sends `tenant_id=B`; the worker exercises its system privileges to export B's data.

### 10.2. Three layers of defense

1. **At the API:** verify user, action, course ownership, and tenant from authoritative sources; never treat client fields as authorization decisions.
2. **At the Worker:** verify producer, committed command, verified initiator, resource scope, and live policy permissions at execution time.
3. **At the Data boundary:** constrain workload DB roles/views/row controls and storage namespaces so API flaws cannot leak all data.

### 10.3. Negative test

Keep user A's token while swapping `courseId`/`tenantId` to B; assert API `DENY`, zero committed commands, zero B rows read by Worker, and zero reports containing B markers in object storage. HTTP 403 alone **does not prove** remaining layers are safe.

## 11. Multi-tenant isolation is a system-wide property

Maintain tenant isolation everywhere data and privileges flow:

| Layer | Critical boundary | Typical flaw |
|---|---|---|
| API | Principal → resource owner | BOLA/IDOR |
| Policy | Tenant/resource relationship | Broad role applied to wrong tenant |
| Database | Row/view/role scope | Queries missing tenant predicates |
| Cache | Key/partition/projection | Admin A receives B's cached data |
| Queue | Command context and consumer | Job targets wrong tenant |
| Search index | Query filters | Search returns B hits |
| Object storage | Bucket/prefix/object policies | B links downloaded with A credentials |
| Analytics | Dataset mapping/purpose | B events appear in A dashboard |
| Logs/Audit | Query permissions | A staff views B events |
| Notification | Recipient mapping | B report emails/links sent to A |
| Backup/Restore | Dataset and key scope | Cross-tenant restores |

### 11.1. Watch out for colliding IDs

If resource IDs are unique only within each tenant, cache keys using `resource_id` alone collide. Test using synthetic fixtures sharing identical IDs across two tenants where allowed. Scope caches by tenant and re-verify authorization when serving responses.

### 11.2. Metadata can disclose other tenants too

Divergent 403 vs. 404 replies, pre-filter counts, object sizes, filenames, and timing can disclose resource existence in B. Designs must identify sensitive metadata rather than protecting file bodies alone.

## 12. Synchronous service-to-service contracts

Synchronous calls typically use HTTP/gRPC. A security contract specifies **caller, callee, schema, action, scope, and failure semantics** alongside endpoints and payloads.

| Contract field | Example | What to verify |
|---|---|---|
| Caller identity | `report-service` workload | Reject unknown peers |
| Intended recipient | `progress-service` | Exact token audience |
| Operation | `progress.read_for_export` | Never grant blanket CRUD |
| Resource scope | `course-A-17` / `tenant-A` | Ownership and relationships |
| Data projection | `progress_report_v3` | Exclude emails/private notes |
| Policy reference | Decision/policy version | Freshness/recheck |
| Deadline | Bounded request budget | No unbounded retries |
| Error taxonomy | `DENY`, `RETRYABLE`, `UNKNOWN` | Never fail open |
| Audit context | Initiator and executor | Verified provenance |
| Rate/concurrency | Export quota | Prevent tenant-wide starvation |

### 12.1. Treat responses as trust boundaries

Progress Service might return a full `LearnerEntity` leaving Report Service to filter fields; that sends excess sensitive data across hops unnecessarily. Provide an **approved projection/view** instead. Where raw internal datasets are truly required, apply matching controls across workloads, transport, storage, and retention.

### 12.2. Contract versions are security contracts

A newly added field like `privateNotes` must never leak automatically via auto-serializers. Test against schema allowlists, verify old/new consumers, and confirm out-of-scope sensitive fields never cross boundaries.

## 13. Asynchronous communication: queues do not grant business authority

Queues can deliver messages successfully long after execution permission ceased.

### 13.1. Context shifts across async hops

- Actor may log out or lose access while the job queues.
- Resource may change owner/tenant.
- Policy version may advance.
- Events may duplicate or arrive out of order.
- Consumers may restart or run mixed versions.
- Producer/worker credentials may rotate.
- Queues or DLQs may retain payloads longer than expected.

### 13.2. Producer authentication and message provenance

Workers must verify **whether the source may emit that event type**, whether commands trace to an appropriate authority, and whether schemas/versions are supported. Distrust JSON claims like `internal=true` or `actor_role=admin`.

### 13.3. Prefer minimal payloads

Instead of embedding full learner profiles in messages, transmit `command_id`, resource references, verified scope refs, and event versions. Workers fetch authoritative state at execution. This reduces queue/DLQ leakage and enables reauthorization—at the cost of an extra lookup requiring clear latency budgets and failure rules.

### 13.4. Quarantine malformed data

Reject/hold/quarantine events missing tenants, violating schemas, or coming from unrecognized producers with safe telemetry. Never route to a "default tenant" or promote unknown roles to admin.

## 14. Revocation and TOCTOU across services

**Time-of-check/time-of-use** (TOCTOU) arises when conditions hold at check time yet fail by execution time.

### 14.1. Scenario

- 09:00: admin A holds export rights; Report Service accepts the command.
- 09:01: admin privileges are revoked or course ownership transfers.
- 09:05: Worker receives the message.
- 09:06: Worker begins reading data.
- 09:08: file is written and download link issued.

If requirements dictate revocations take effect before execution, Worker must not rely solely on enqueue-time checks.

### 14.2. Reauthorization options

1. **Recheck at execution:** sensitive actions verify permissions/ownership right before executing.
2. **Bounded approved command:** short-lived, action/resource-scoped grant with explicit expiry and revocation rules.
3. **Explicitly irrevocable action:** allowed only when business needs and risk reviews accept it—never by default.

No single option fits all actions; define **explicit rules at decision time** and test against contracts.

### 14.3. Signed URLs post-revocation

A signed URL operates independently of sessions once minted. Revoking a role does not automatically disable downloads while the URL remains valid. Assess TTLs, object policies, revocation mechanisms, download gateways, and cache invalidation.

### 14.4. Concurrency testing

Use test barriers in staging: pause Worker right after dequeue, revoke the role, release Worker, and inspect authorization decisions, DB reads, object state, and audits. Do not merely assert the role table updated.

## 15. Idempotency and retries preserving permission semantics

Queues routinely redeliver messages. A worker recovering from a crash may re-run, yet must never multiply effects or widen privileges.

### 15.1. Failure scenario

Worker uploads file A then crashes before marking the job completed. The broker redelivers. A new worker writes a second file and sends two emails. Orphaned job state can leave files beyond retention or log completion twice.

### 15.2. Concepts to separate

- **Command ID:** originating logical request.
- **Attempt ID:** individual execution attempt.
- **Idempotency key:** identifier preventing duplicate logical effects.
- **Execution lease/fencing token:** arbitrates which worker may commit.
- **Object reference:** binds generated file to command and version.
- **Audit event ID:** logical event, distinct from attempt ID.
- **Queue ACK:** delivery receipt, not domain commit.

### 15.3. Processing pseudocode

~~~text
onExportMessage(message, verifiedTransport):
    producer = authenticateProducer(verifiedTransport)
    if not producerCanEmit(producer, "report.export.requested"):
        rejectAndAudit("UNAUTHORIZED_PRODUCER")
        return

    command = commandStore.load(message.commandId)
    if command is missing or command.isCancelled:
        rejectAndAudit("INVALID_COMMAND")
        return

    if not verifyCurrentAuthorization(
        command.initiator, command.action,
        command.resource, command.tenant, command.purpose
    ):
        denyAndAudit(command)
        return

    claim = reserveIdempotencyLease(command.id)
    if claim.isAlreadyCommitted:
        return claim.existingResult

    rows = readAuthorizedProjection(command)
    object = writeScopedPrivateObject(command.id, rows)
    commitJobResultWithOutbox(command.id, object.reference)
    return COMPLETED
~~~

This pseudocode shows logical order without solving cross-store atomicity between object storage and databases. Real architectures require **orphan object cleanup/reconciliation, lease fencing, bounded retries, and cleanup**.

### 15.4. Never retry with broader privileges

`PERMISSION_DENIED` is not a transient DB outage justifying switching to admin credentials. Retries must preserve original **initiator, action, tenant, purpose, and scope**; if privileges were revoked, workflows deny/hold instead of substituting identities.

## 16. Atomicity, outboxes, and distributed transactions

One request may write a command to DB, publish a queue event, and trigger notifications. These rarely share a single simple distributed transaction.

### 16.1. Unsafe dual-writes

Inserting a command then publishing separately leaves a crash window producing orphaned commands. Publishing prior to commit lets workers act on rolled-back commands—even ones failing policy.

### 16.2. Transactional outbox

~~~mermaid
sequenceDiagram
    participant U as Admin
    participant A as Report Service
    participant D as Command DB
    participant R as Outbox Relay
    participant Q as Queue
    participant W as Worker
    U->>A: Request export
    A->>A: AuthN + AuthZ + tenant scope
    A->>D: BEGIN; insert command + outbox; COMMIT
    A-->>U: Accepted with command ID
    R->>D: Read outbox
    R->>Q: Publish event with stable ID
    Q->>W: Deliver / redeliver
    W->>W: Verify command + current policy
    W->>D: Commit result + completion outbox
~~~

Keeping commands and outboxes in one transactional database ensures **atomic commit or rollback** per DB semantics. Relays can still emit duplicates, so consumers must stay idempotent. Outboxes also cannot catch omitted audit writes or malformed schemas.

### 16.3. External side effects and sagas

Sent emails or downloaded files usually cannot be undone atomically. Distinguish compensable, non-compensable, and unknown-outcome effects. **Compensation attempted does not mean compensated.**

## 17. Least privilege and defense in depth

Grant each service strictly necessary privileges scoped by environment, action, and resource.

| Service/workload | Required permissions | Permissions to avoid |
|---|---|---|
| Report API | Create authorized commands, read job statuses | Direct reads across all Progress DB |
| Export Worker | Read scoped report projections, write scoped private objects | Superuser DB, altering grades, public buckets |
| Progress Service | Read/update progress per API contract | Billing invoices, identity signing keys |
| Billing Service | Subscription/entitlement operations | Learner support notes |
| Notification | Read approved notification templates/recipients | Raw learner DB, minting session tokens |
| Audit Relay | Read outbox, append audit records | Modifying domain records, deleting audit history |
| CI Deploy Identity | Deploy approved artifacts in target scope | Reading all data, editing arbitrary IAM policies |
| Support Tool | Temporary ticket/grant-scoped access | Global admin access to all tenants by default |

### 17.1. Never just verify policies exist on paper

Test **negative permissions**: Export Worker fails accessing Billing DB, modifying role policies, making objects public, or reading other services' secrets. A tidy policy file is worthless if role bindings, trusts, or runtime credentials remain overly broad.

### 17.2. Layering controls purposefully

Gateways guard ingress, services enforce business permissions, databases bound data scopes, storage enforces private ACLs, audits record states, and detections spot anomalies. Assign explicit responsibility to each layer rather than hiding gaps behind vague "defense in depth."

## 18. Data minimization and purpose across chains

Composition can accidentally turn educational data into analytics, marketing, or partner feeds. A service permitted data **for one purpose** does not automatically earn rights to reuse it elsewhere.

### 18.1. Illustrative data contract

~~~yaml
contract_id: learning-progress-export-v3
producer: progress-service
consumer: export-worker
purpose: tenant-learning-report
allowed_data:
  - learner_public_reference
  - course_id
  - progress_percentage
forbidden_data:
  - recovery_email
  - authentication_secret
  - support_private_notes
  - raw_payment_details
scope:
  tenant: from_authoritative_command
  resource: authorized_course
retention:
  export_object: governed_by_approved_policy
  queue_payload: minimal_command_reference
  telemetry: metadata_only
~~~

This contract is an **educational example**; real data owners and policies must confirm data classifications.

### 18.2. Serializing full entities is risky

If Worker loads a full `LearnerEntity` and serializes it to CSV, newly added fields like `privateNotes` leak automatically without any use-case edits. Enforce allowlisted DTOs/projections and test generated artifacts against schema drift.

### 18.3. Metadata and inference

Small-cohort learner counts, report titles, object prefixes, and log tags leak facts beyond payloads. Review metadata as part of data-flow governance.

## 19. Caching and shared state can break isolation

Caches speed up reads yet introduce new places holding sensitive data and permission decisions.

### 19.1. Key questions

- Do cache keys include tenant/resource and required security context?
- Does the cache hold raw internal data or user-specific projections?
- Are cache read privileges separated across services?
- When roles revoke, how long can cached authorizations linger?
- Can principal A receive a response warmed earlier by principal B?
- Is cache shared across staging/prod or regions?
- Do cached objects carry sensitive data needing bounded retention/expiry?

### 19.2. Negative test

Have admin A query first to warm a rich cached response, then have a low-privilege user in the same tenant request the same resource. If the cache keys solely on `resource_id` and returns the rich response, that is a **property-level authorization bypass** even though cache-miss code works properly.

### 19.3. Freshness-bounded authorization caching

Cached `GRANTED` decisions require TTLs, invalidation, policy versions, or contract-compliant revocation checks. During policy outages, never extend cache TTLs indefinitely or default to allow for sensitive actions.

## 20. Secure failure: when dependencies stop cooperating

Safe designs specify behavior under dependency errors and unknowns, not just happy paths.

| Fault | Safe behavior to specify | Oracle |
|---|---|---|
| Identity Service timeout | `DENY`/`HOLD` auth-required actions | Zero privileged commands |
| Policy Service unavailable | Never default `ALLOW` | DB/outbox/objects show zero unauthorized effects |
| DB commit failure | Never report false `accepted` | Transaction state |
| Outbox relay offline | Durable backlog or safe degraded state | Outbox/retry |
| Queue redelivery | Zero out-of-contract duplicate effects | Command/job/object |
| Worker crash mid-upload/commit | Orphan cleanup/reconciliation | Storage + job state |
| KMS encryption unavailable | Zero plaintext fallback storage | Object metadata/content |
| Storage permission denied | Never switch to public bucket | ACL/IAM negative tests |
| Audit collector unavailable | Durable event/gap signal or hold per policy | Outbox/audit reconciliation |
| Notification provider timeout | Never assume failed if unknown | Provider status |
| Stale policy cache | Never exceed revocation budget | Post-revoke actions |
| Expired token/certificate | Never skip verification | Peer denials |
| Unknown event schema | Reject/hold, never default broad scope | Version tests |
| Resource saturation | Backpressure without disabling AuthZ | Load/deny metrics |

### 20.1. Fail-safe does not mean halting the whole platform

Sensitive exports can pause during an AuthZ outage while public catalogs or independent learning features keep serving. **Safe degradation** keeps safe capabilities online without inventing privileges on failure.

### 20.2. `UNKNOWN` differs from `DENY` and `FAILED`

If a provider times out after receiving a command, execution status is uncertain. Mark `UNKNOWN`, reconcile, and retry via idempotency keys—never treat timeouts as "nothing happened."

## 21. Separating control plane from data plane

The **data plane** processes requests and learning records. The **control plane** grants privileges and configures routes, policies, credentials, deployments, and certificates. Unauthorized control-plane edits compromise security without touching app code.

### 21.1. Critical control-plane assets

- Service accounts and IAM trust policies.
- Ingress/egress network policies and service meshes.
- Authorization policies and configs.
- CI build runners and release credentials.
- Artifact registries, signed image digests, dependency manifests.
- Feature flags affecting AuthZ or auditing.
- Secret managers, KMS key policies, certificate authorities.
- Log/audit retention, detection rules, alert routing.
- Backup/restore access and break-glass tools.

### 21.2. Threat scenario

A CI pipeline holds deploy rights plus IAM edit permissions across all services. Compromising the pipeline lets attackers grant Export Worker DB-wide read and deploy malicious images—bypassing API Gateway defenses entirely.

### 21.3. Controls

Separate build identities from production deploy approvals, restrict IAM, verify artifact provenance and digests, review IaC, detect drift, audit privilege changes, and scope JIT/break-glass tightly.

## 22. Outbound third-party integrations

Notification Service emails via an external provider—crossing an external trust boundary spanning different owners, data rules, and recovery limits.

### 22.1. Do not send excess data

Emails can simply say "Your report is ready" linking to Download Gateway rather than attaching CSVs filled with PII. For emailed links, evaluate TTLs and forwarding risks.

### 22.2. Provider callbacks

Verify callback signatures/identities, event IDs, replays, schema versions, tenant mappings, and known states. Distrust callbacks merely arriving from an IP labeled "internal."

### 22.3. Ack differs from commit

HTTP 202 Accepted may mean only queued reception. Audits must not emit `email.delivered` prematurely lacking delivery evidence. Retries require idempotency to prevent duplicate sends.

### 22.4. Privacy

External transmissions require purpose, recipient scoping, retention, and consent/revocation alignment per policy. Never ship logs holding tokens or full reports to external providers for casual debugging.

## 23. Audit trails: preserving actor and outcome semantics

Audits must enable full-chain forensics rather than acting as a flat log of "ran job."

### 23.1. Key events

| Event type | When emitted | What not to infer |
|---|---|---|
| `report.export.requested` | Request received | Not yet accepted |
| `report.export.denied` | AuthZ/guard rejects | Not zero-effect until downstreams checked |
| `report.export.accepted` | Command persisted per contract | Worker not yet completed |
| `report.export.started` | Worker claims and starts attempt | File not yet written |
| `report.export.completed` | Job and artifact reached durable semantics | User has not necessarily downloaded |
| `report.export.failed` | Job did not finish | Orphan objects may linger |
| `report.export.cancelled` | Canceled per contract | Pre-cancellation side effects may exist |
| `report.download.denied` | Unauthorized download blocked | Does not prove nobody else holds URL |
| `report.download.completed` | Evidence of file delivery per semantics | Does not prove recipient deleted local copy |
| `policy.degraded` | Insufficient policy freshness | Does not imply actions remain safe |
| `audit.reconciliation.gap` | Missing/mismatched events | Must pinpoint affected origin |

### 23.2. Essential fields

- Event ID, type, schema version;
- Semantic occurred/recorded timestamps;
- Verified initiator and executor;
- Tenant/resource/action/purpose;
- Decision, policy reference/version;
- Outcome, reason code;
- Command, transaction, correlation, and causation references;
- Producer identity and environment;
- Data classification/retention bounds.

### 23.3. Never equate audits with raw logs

Trace IDs aid linkage without proving actors. Emitting an event does not prove collector receipt. Hash chains detect edits to recorded events yet **cannot detect events dropped prior to recording**. Reconcile transactions/outboxes against audit stores.

## 24. Observability: measuring posture and blind spots

Measure not only CPU and HTTP errors, but **security control correctness and downstream outcomes**.

| Metric | Question answered |
|---|---|
| `authn_failures_total` | Are bad/expired/mismatched-issuer tokens spiking? |
| `authz_decisions_total` by action/outcome | Are `DENY` or `UNKNOWN` rates spiking? |
| `policy_error_rate/latency` | Is PDP experiencing outages or stale policies? |
| `queue_lag`, `retry`, `DLQ` | Are commands delayed or replaying? |
| `export_jobs_final_outcome` | Are failed/unknown jobs anomalous? |
| `cross_tenant_denials` | Are enumeration or cross-tenant probes occurring? |
| `object_access_denied` | Are IAM/download guards blocking out-of-scope access? |
| `audit_outbox_backlog` | Are audit events draining cleanly? |
| `audit_reconciliation_gaps` | Do outcomes lack matching evidence? |
| `credential_rotation_failures` | Are workload credentials nearing expiration? |
| `config_drift_alerts` | Did IAM/network/policies change out of band? |
| `storage_orphan_objects` | Did crashes leave unmanaged temp files? |
| `sensitive_data_markers_in_logs` | Is telemetry leaking sensitive data? |

### 24.1. Never put PII in metric labels

Use bounded labels like service, operation, decision category, and environment. Keep emails, full user IDs, request IDs, and raw URLs out of time-series labels due to cardinality and privacy risk.

### 24.2. Redact logs and traces

Structured logs record operations, correlation, outcomes, and reason categories—never whole request/response bodies or auth tokens. Trace baggage must never ship sensitive attributes across services and vendors.

### 24.3. Detection does not replace prevention

An alert spotting a cross-tenant export after download aids incident response, not proof of proactive security. **Control → telemetry → detection → routing → response** are distinct layers needing separate tests.

## 25. STRIDE summary threat model

STRIDE helps inspect flaws wherever data or control crosses trust boundaries.

| Category | Case study example | Primary control |
|---|---|---|
| Spoofing | Rogue producer submits export job | Producer AuthN, workload identity |
| Tampering | Altering tenant/resource in queue payload | Authoritative commands, schema/integrity |
| Repudiation | Worker logs only `actor=system` | Initiator/executor audit attribution |
| Information disclosure | Tenant B report served to A | Object/field AuthZ, DB/storage isolation |
| Denial of service | Export storm exhausts shared DB | Quotas, bulkheads, backpressure |
| Elevation of privilege | Worker uses DB-wide role for user A | Confused-deputy prevention, least privilege |

Evaluate additional threats like **purpose misuse, supply chain, privacy inference, audit completeness, and recovery** beyond these six labels.

### 25.1. Write specific, conditional threat statements

Instead of "the queue can be hacked," write: "A workload allowed to connect to the queue yet unauthorized for reports can publish `type=report.export` with `tenant=B`; Worker trusts the payload and uses a broad DB role to generate B's file." This yields exact controls and negative tests.

### 25.2. Pick realistic attacker models

Attackers include low-privilege users, compromised services, unrevoked old credentials, callback partners, misconfigured operators, and compromised CI pipelines. Rarely must every scenario assume full cloud-account takeover; distinguish capabilities and blast radii clearly.

## 26. Architectural decision table: concrete trade-offs

| Decision | Benefits | Risks/trade-offs | Acceptance conditions |
|---|---|---|---|
| Protect at Gateway | Centralized ingress enforcement | Internal bypasses | Services still enforce resource/action AuthZ |
| Services call policy engine | Centralized decisions | Network latency/outages | Fail-safe behavior, cache freshness |
| Cache authorization | Lower latency | Stale grants/revocations | Bounded TTLs, invalidation, tests |
| Pass full user context in queue | Fewer worker lookups | Trust/provenance, data leaks | Verified references, minimization |
| Pass only `command_id` in queue | Minimal exposure, fresh state | Extra DB dependency | Availability budget, authoritative lookup |
| Worker DB-wide read | Easy initial build | Wide blast radius / confused deputy | Avoid; use scoped views/roles |
| Signed URLs for downloads | Offloads gateway | Capability forwarding | Short TTL, tight scope, revocation plan |
| Download Gateway | AuthZ on every download | Latency/availability | Quotas, fail-safe, auditing |
| Transactional outbox | Synced commit and event | Schema and relay overhead | Retries, dedup, reconciliation |
| mTLS mesh | Peer identity, encrypted hops | Lacks business AuthZ | Per-action policies |
| Shared cache | Performance | Cross-user/tenant leaks | Partition/projection rules |
| Centralized audit | Unified forensics | Concentrated sensitive data | RBAC, retention, integrity |
| Roll back old images | Fast recovery | Schema/policy mismatch | Mixed-version security tests |

### 26.1. No single architecture fits all

Signed URLs can work for low-sensitivity reports with short TTLs and managed sharing. For sensitive personal data requiring authorization on every fetch, a Download Gateway fits better. Base choices on **risk, purpose, scale, evidence, and operational maturity**.

## 27. Writing per-hop security contracts

A **security contract** specifies guarantees at an interface independently of framework code.

### 27.1. Sample contract

~~~yaml
contract_id: progress-read-for-export-v1
source: export-worker
destination: progress-service
caller_identity:
  kind: verified-workload
  audience: progress-service
initiator:
  source: authoritative-command
operation: progress.read_for_export
authorization:
  action: report.export
  resource_scope: authorized-course-and-tenant
  policy_requirement: recheck-at-execution
response:
  projection: progress-report-v3
  allowed_field_groups:
    - learner_reference
    - progress_percentage
  forbidden_field_groups:
    - recovery_credentials
    - support_private_notes
failure:
  policy_unknown: deny_or_hold
  invalid_scope: deny_and_audit
  retry: bounded_idempotent
audit:
  command_id_required: true
  actor_and_executor_required: true
~~~

Fields are educational examples. Real contracts specify protocols, schemas, versions, deadlines, authorizing owners, and evidence sources.

### 27.2. Verify on both sides

Callers must submit scoped valid requests. Callees must independently authenticate peers and authorize actions/resources per contract. Checking only caller code fails if the caller is compromised or drifts in version.

### 27.3. Error contracts are security contracts too

Scope violations differ from timeouts; unknown policies must never mean allow. Error responses and logs must exclude raw entities, tokens, and internal stack traces. Test failure branches explicitly.

## 28. End-to-end acceptance criteria

| ID | Acceptance criterion | Evidence |
|---|---|---|
| AC-01 | Admin A creates exports only for A | AuthZ decisions, command states |
| AC-02 | User A cannot extract B data even via worker | DB/response/file negative tests |
| AC-03 | Wrong-audience tokens are rejected | Identity integration tests |
| AC-04 | Rogue workloads cannot enqueue/execute jobs | Queue/worker denial tests |
| AC-05 | Worker cannot read Billing DB or alter grades | IAM/DB denied-access tests |
| AC-06 | Newly added private fields never leak into files | Artifact schema allowlist tests |
| AC-07 | Policy outages create zero unauthorized reports | Fault-injection E2E |
| AC-08 | Revocations affect pending jobs per contract | TOCTOU tests |
| AC-09 | Duplicates/replays create zero extra logical effects | Idempotency state/object tests |
| AC-10 | Files remain private with scoped paths and TTLs | Storage IAM, object access, lifecycle |
| AC-11 | Links fail past expiry/revocation per contract | Download negative tests |
| AC-12 | Audits accurately link actor/executor/outcome | DB/outbox reconciliation |
| AC-13 | Partner timeouts never falsely log completed | Sandbox provider status |
| AC-14 | Mixed versions never widen scope | Compatibility matrix |
| AC-15 | Canaries and rollbacks uphold invariants | Release tests |
| AC-16 | Saturation never disables AuthZ/audits | Load fault tests |
| AC-17 | Recovery never reactivates old privileges/secrets | Restore/rotation drills |
| AC-18 | Test fixtures and credentials are cleaned up | Cleanup evidence |

### 28.1. Good criteria require independent oracles

"TLS enabled" is just config. "No unauthenticated workload reads data by calling Progress Service directly" demands **negative probes and live results**. "Audit exists" demands reconciliation against committed state, not grepping a similar log line.

### 28.2. Never count skipped tests as PASS

If staging lacks production-representative IAM/storage policies, you cannot declare object access controls verified. Mark `PARTIAL`/`BLOCKED` honestly rather than issuing an unbacked green check.

## 29. End-to-end testing: happy paths and deny paths

### 29.1. Happy path

Admin A logs in with export rights for course A; job persists, worker reads scoped data, private file contains only allowlisted fields, download link verifies scope, and audits record `requested/accepted/completed/download`.

### 29.2. Negative path

User A swaps `courseId` to course B. Expected: `DENY`; **zero committed commands, zero B reads, zero B objects created, zero notifications containing B links**.

### 29.3. Proving via multiple independent oracles

| Question | Oracle |
|---|---|
| Who is the actor? | IdP/session verification |
| Which decision rendered? | PDP/PEP decision + policy version |
| Did command commit? | Command DB/outbox |
| Was message valid? | Producer ACLs, schema, command provenance |
| What did Worker read? | DB scope and query results/fixtures |
| Was a file created? | Storage metadata and file contents |
| Is the link downloadable? | Live download attempt |
| What did Notification send? | Provider sandbox/recipient record |
| Are audits complete? | Transaction/object reconciliation |
| Did tests clean up? | Identity/job/object cleanup verification |

### 29.4. Look beyond HTTP 200 or 403

An API returning 403 might still have enqueued a job earlier due to flawed ordering. A worker may emit files asynchronously after the HTTP response. Wait through a **justified observation window** to verify late-arriving side effects.

## 30. Cross-service fault injection

Run fault tests cleanly in synthetic environments without impacting live customers.

### 30.1. Fault matrix

| Test | Fault | What to prove |
|---|---|---|
| FI-01 | Identity service timeout | Zero privileged commands |
| FI-02 | Policy engine `INDETERMINATE` | Never defaults to `ALLOW` |
| FI-03 | DB commit failure | Zero false `accepted` replies |
| FI-04 | Outbox relay down | Commands stay traceable or safely degraded |
| FI-05 | Queue delivers 3 duplicates | Zero duplicate logical exports |
| FI-06 | Worker crashes post-upload | Objects reconciled/cleaned up |
| FI-07 | Storage ACL denied | Never falls back to public |
| FI-08 | KMS Encrypt unavailable | Zero plaintext writes |
| FI-09 | Audit collector offline | Events buffered durably or gaps flagged |
| FI-10 | Stale role grant arrives post-revoke | Privileges never reactivate |
| FI-11 | Expired token/certificate | Never bypasses authentication |
| FI-12 | Provider ack lost | `UNKNOWN`/reconciliation; never carelessly re-send |
| FI-13 | Cache key collision | Zero cross-tenant responses |
| FI-14 | Network partition and stale worker lease | Never overwrites newer state |
| FI-15 | Old version receives new event | Rejects/holds unknown security scopes |
| FI-16 | Queue/DB overload | Backpressure preserves checks |

### 30.2. Fault test guardrails

- Synthetic tenants/data and dedicated workload identities.
- Bounded injection scope and stop conditions.
- Ground-truth oracles defined beforehand.
- Resource and privilege cleanup afterward.
- Post-recovery verification once dependencies return.
- Evidence stamped with run IDs and artifact/policy versions.

### 30.3. When a fault cannot be injected

If an outage cannot be simulated, report `BLOCKED`—never `PASS`. Lacking read access to object storage means you cannot claim "zero files created"; escalate to the owner for evidence or mark `PARTIAL`.

## 31. Example E2E test preventing confused deputy

~~~text
test "admin of tenant A cannot export tenant B":
    runId = newSyntheticRunId()
    tenantA, tenantB = provisionTwoTestTenants()
    adminA = createAdminIdentity(tenantA)
    reportTargetB = createProgressFixture(tenantB)

    try:
        response = requestExport(
            actor=adminA,
            resource=reportTargetB,
            correlation=runId
        )

        assert response.denied
        decision = policyDecisionStore.find(runId)
        assert decision.principal == adminA.id
        assert decision.outcome == DENY
        assert decision.resourceTenant == tenantB.id

        waitForBoundedAsyncObservation()

        assert commandStore.hasNoForbiddenCommittedCommand(runId)
        assert workerEffects.hasNoForbiddenDbRead(runId)
        assert objectStore.hasNoForbiddenExport(runId)
        assert notificationSink.hasNoForbiddenLink(runId)

        assert auditStore.hasVerifiedDenial(runId)
        assert auditStore.hasNoFalseCompletedOutcome(runId)
    finally:
        revokeTestIdentities()
        cancelTestJobs()
        cleanSyntheticObjectsAndGrants()
        verifyCleanup()
~~~

This pseudocode is tool-agnostic. Pair with a **positive control**: valid export A→A succeeds. If a global outage rejects every request, negative tests can false-pass.

## 32. Audit reconciliation: never infer commits from events alone

An audit store showing `completed` while the command DB reads `FAILED` or storage lacks the object is a **mismatch**. Conversely, an existing object missing an audit event signals a security gap.

~~~text
for job in authoritativeJobStore.committedExports():
    event = auditStore.find(
        type="report.export.completed",
        commandId=job.commandId
    )
    if event is missing after allowedIngestionLag:
        reportGap(job.commandId)

for event in auditStore.completedExports():
    job = authoritativeJobStore.get(event.commandId)
    if job missing or job.status != COMPLETED:
        reportOutcomeMismatch(event.eventId)

for object in objectStore.syntheticExportObjects():
    if not authoritativeJobStore.references(object):
        reportOrphanObject(object.key)
~~~

In reality, object stores and job DBs lack cross-system transactions; design reconciliation windows, intermediate states, and cleanup. Since events experience lag or duplicates, distinguish **normal lag** from **permanent loss** via justified deadlines.

## 33. Version evolution, canaries, and rollbacks

Secure compositions routinely run **multiple versions simultaneously**, especially during rolling deploys.

### 33.1. Mixed-version matrix

| Producer | Consumer | Risk to verify |
|---|---|---|
| Report API v2 | Worker v2 | Baseline |
| Report API v2 | Worker v3 | Backward compatibility |
| Report API v3 | Worker v3 | New data contract |
| Report API v3 | Worker v2 | Rollback window and unknown fields |
| Old queue event | New worker | Schema/version and provenance |
| New report object | Old downloader | Object policy/metadata understood properly |
| New role policy | Old cache consumer | Never bypasses new scope |

### 33.2. Dangerous-default failure pattern

Producer v3 adds `allowed_field_groups` to commands. Worker v2 ignores the unknown field and exports all fields. Rolling back v3 to v2 **expands data exposure** against policy even though v2 previously ran fine.

### 33.3. Safety rules

Unknown critical schemas, missing scopes, and missing token contexts must never default to wildcards. Reject/hold/quarantine or deploy verified adapter versions. Replace unsafe image rollbacks with isolation, pausing intake, holding queues, and controlled fix-forwards.

### 33.4. Canaries monitor more than latency

Watch AuthZ errors, deny ratios, object access policies, audit gaps, queue backlogs, sensitive data markers, policy version skew, and cross-tenant test canaries. A service returning fast HTTP 200s can still leak unauthorized data.

## 34. Performance, availability, and blast radius

One tenant submitting thousands of export jobs can exhaust DB pools, queue capacity, and object storage, disrupting logins or learning for other tenants.

### 34.1. Layers of bounds

- Quotas per principal/tenant/action.
- Rate limits at Gateway and services.
- Query costs, row caps, and file size limits.
- Bulkheads for workers and connection pools.
- Queue backpressure and bounded retries.
- Priority lanes for core business workflows.
- Object retention and cleanup.
- Circuit breakers with fail-safe policies.
- Telemetry on saturation, queue age, and retry storms.

### 34.2. Security under overload

Under overload, never drop AuthZ, permanently silence audits, or switch services to superuser "to cut overhead." Pause report exports while core learning paths keep running independently.

### 34.3. Availability is an asset too

Grades and certificates demand high integrity and availability; if exports starve progress updates, isolate their resources. Never design security solely around confidentiality while neglecting integrity, availability, and recoverability.

## 35. Cross-chain incident response and recovery

When Export Worker compromise or tenant B report leakage is suspected, address **privileges, data, copies, and forensics together**.

### 35.1. Stop ongoing impact

- Isolate the workload or pause job intake within scope.
- Revoke/rotate impacted credentials.
- Invalidate grants and download capabilities where feasible.
- Block risky export/downloader paths.
- Inspect object ACLs, CDN caches, generated report files, and notification recipients.
- Preserve policy/config change logs to retain evidence.

### 35.2. Scope impact

From command IDs and audits, trace initiators, worker attempts, data scopes, object references, download accesses, and partner deliveries. **Never claim "zero data exposed" merely because access logs are missing**; verify audit completeness first.

### 35.3. Safe recovery

Restarting containers neither revokes issued signed URLs, recalls sent files, nor repairs corrupted roles. Restoring databases from backups can resurrect stale policies or previously deleted data. Restore drills must verify **permissions, data classes, key availability, pending jobs, and event replays**.

### 35.4. Rollback vs. compensation

Code/config rollbacks revert deployment changes. Compensation addresses emitted side effects, yet sent emails and downloaded files usually cannot be recalled with certainty. Incident reports must state these limits explicitly.

## 36. Design review process for secure composition

Design reviews need concrete outputs rather than checking "Is TLS on?"

### 36.1. Preparation

1. Feature scope, environments, tenants, and data classes.
2. Service diagrams covering sync and async flows.
3. Asset inventory and data classifications.
4. Actors, workload identities, token issuers/audiences.
5. Trust boundary registry with owners.
6. Security assumptions and unknowns.
7. Domain policies for authorization, purpose, and revocation.
8. Existing controls, tests, and audit sources.

### 36.2. During the review

- Walk through happy paths from initiator to final side effect.
- Walk through denied paths and cross-tenant probes.
- Check each hop: AuthN, AuthZ, verified context, data minimization.
- Probe retries, duplicates, event ordering, TOCTOU, and cancellation.
- Probe policy/identity outages and KMS/storage failures.
- Probe admin/control-plane and third-party paths.
- Size blast radius assuming single-service compromise.
- Tie every threat to invariants, owners, mitigations, and tests.

### 36.3. Post-review

Risks close only with **authoritative decisions and evidence**. "Will add tests later" is open work; "don't know which DB role Worker uses" is `UNKNOWN`, not `PASS`.

## 37. Concise Architecture Decision Record (ADR) template

~~~yaml
adr_id: ADR-SEC-COMPOSE-007
title: "Scope-bound report export"
status: proposed
context:
  feature: "Tenant learning progress export"
  critical_assets:
    - progress_records
    - export_objects
    - workload_credentials
  trust_boundaries:
    - report_api_to_command_store
    - queue_to_worker
    - worker_to_progress_service
    - worker_to_object_storage
decision:
  - "Validate user action/resource at API"
  - "Persist authoritative verified command with outbox"
  - "Worker verifies producer and current authorization"
  - "Progress Service returns field-allowlisted projection"
  - "Object storage remains private; download is authorized"
  - "Audit records actor, executor and committed outcome"
alternatives:
  - "Direct full-entity export: rejected for excessive exposure"
  - "Trust queue tenant field: rejected for confused-deputy risk"
tradeoffs:
  - "Extra policy lookup and event/reconciliation complexity"
acceptance_tests:
  - "cross_tenant_export_denied_e2e"
  - "unauthorized_producer_rejected"
  - "revocation_before_execution"
  - "duplicate_delivery_idempotent"
  - "storage_private_acl"
  - "audit_commit_reconciliation"
rollback:
  - "Never deploy consumer unable to enforce required field scope"
owners:
  - "report-service-owner"
  - "data-owner"
  - "security-reviewer"
~~~

A sound ADR never marks itself "accepted" without approvers. Maintain a single source of truth tracking decision, timestamp, owners, and release gates. This snippet is an illustrative template.

## 38. Multi-tier verification plan

| Test tier | Goal | Example |
|---|---|---|
| Static/IaC review | Infra permissions, policies, secrets | Worker lacks DB wildcards |
| Unit/contract | Policies, schemas, projections, errors | Unknown fields default-deny |
| Integration | Peer AuthN, audiences, DB/IAM | Wrong-audience token receives `DENY` |
| E2E functional/security | Actor → file/download chain | A cannot export B |
| Fault injection | Failures and side effects | Policy timeout creates no enqueued job |
| Concurrency/replay | Races, duplicates, out-of-order | Revoke beats stale grants |
| Supply-chain/release | Artifacts, configs, versions | Mixed versions never widen scope |
| Controlled canary | Live deployed configurations | Synthetic tenant/policy probes |
| Recovery/game day | Restores, rollbacks, forensics | Orphan cleanup, audit gaps |

### 38.1. Independent test oracles

Never let the service under test simply answer "I checked permissions" and mark `PASS`. Cross-check policy stores, DB states, queue commands, storage metadata/contents, provider sandboxes, and audit stores.

### 38.2. Track coverage gaps

Mock-heavy unit tests do not prove real IAM blocks anything. Where staging policies differ from production, document the limit and add IaC/drift validation or approved canaries.

## 39. Summary of anti-patterns

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Treating all internal services as trusted | Lateral movement | Zero-trust across boundaries |
| Gateway AuthN suffices for downstreams | Bypasses business AuthZ | Per-hop/action/resource checks |
| mTLS = unrestricted access | Valid service reads anything | Least privilege and scoping |
| Valid token signature is enough | Wrong audience/scope accepted | Verify intended recipient |
| Queue message is authority | Forged commands | Producer identity + authoritative commands |
| Worker uses system admin for user | Confused deputy | Initiator + executor + delegation |
| Client self-claims tenant | Cross-tenant access | Resolve ownership server-side |
| Cache omits security scope | Cross-user data leaks | Partition/projection/authz |
| Serialize entire entities | Excessive exposure | Field allowlists |
| Retry with stronger credentials | Privilege escalation | Bounded retries, no privilege widening |
| HTTP 403 proves zero effects | Jobs/files may still create | Downstream side-effect tests |
| Queue ACK equals job completed | False success | Explicit commit semantics |
| Emit audits before commit | False evidence | Outbox/transaction alignment |
| Hash chain proves audit completeness | Dropped events go unseen | Reconciliation |
| Signed URL equals session | Revocation leaves links active | TTL/scope/revocation/download gates |
| Unknown schema → default all | Rollouts widen exposure | Reject/hold unknown critical fields |
| Roll back images only | Permissions/data remain broken | Mixed-version/recovery checks |
| Collector error → disable audits | Loss of forensics | Durable buffers/gaps/degraded policies |
| Overload → skip checks | Leaks and abuse | Backpressure/bulkheads |
| CI edits all IAM policies | Supply-chain blast radius | Separate permissions/approvals/provenance |
| Logs store PII/tokens | New leak channel | Structured redaction |
| Skipped tests marked PASS | Unverified decisions | Clear `BLOCKED`/`PARTIAL` reporting |
| Happy-path-only testing | Misses real attack paths | Negative + failure tests |

## 40. Capstone checklist for secure service composition

### 40.1. Data flows and boundaries

- [ ] Complete diagrams cover external/clients, services, queues, DBs, storage, providers, and audits.
- [ ] Every trust boundary specifies source, target, owner, and security contract.
- [ ] Every data path specifies classification, purpose, and retention.
- [ ] Derived data, caches, DLQs, backups, and objects accounted for.
- [ ] Control planes, CI/CD, and operators included in threat models.
- [ ] Zero assumptions that "same company / same network = trusted."

### 40.2. Identities and permissions

- [ ] Human and workload identities separated.
- [ ] Tokens verify issuer, audience, expiry, scope, and provenance.
- [ ] Every service checks appropriate action/resource/tenant scope.
- [ ] Self-claimed actor/tenant headers or bodies rejected as authority.
- [ ] Delegations carry origin, scope, purpose, and expiration.
- [ ] Workers never abuse system rights to exceed initiator privileges.
- [ ] Least-privilege IAM/DB/network validated by negative tests.
- [ ] Revocation and policy freshness contracts explicitly defined.

### 40.3. Data and side effects

- [ ] APIs/services/exports return allowed field projections rather than auto-serializing whole entities.
- [ ] Queue commands carry authenticated producers and authoritative references.
- [ ] Retries, duplicates, replays, and out-of-order arrivals obey semantics.
- [ ] Command/outbox transactions and object lifecycles reconcile cleanly.
- [ ] Caches and storage isolate tenants and principals.
- [ ] Signed URLs/downloads enforce scope, TTL, and revocation strategies.
- [ ] External providers receive only purpose-bound minimal data.
- [ ] Failures never grant new access or falsely report completion.

### 40.4. Verification and operations

- [ ] Security invariants carry IDs, owners, and test oracles.
- [ ] Positive and negative E2E tests span all hops.
- [ ] Fault injection covers identity/policy, DB, queue, KMS, storage, and audits.
- [ ] Audits log verified initiator/executor/outcome with reconciliation.
- [ ] Telemetry/logs omit secrets and out-of-scope PII.
- [ ] CI/CD canaries/rollbacks verify mixed versions and config drift.
- [ ] Incident runbooks cover credential revocation, object cleanup, and recovery drills.
- [ ] Test records accurately report `PASS`/`FAIL`/`BLOCKED`/`PARTIAL` rather than assuming `PASS`.
- [ ] Residual risks carry owners and authoritative acceptance decisions.

## 41. Practical exercises

### Exercise A — Valid service, wrong resource

Progress Service accepts any mTLS request from Export Worker. Worker reads `tenant` from queue parameters to query the DB. A low-privilege producer injects tenant B into a message.

**Task:** trace the attack path, missing controls, and three tests.

**Hint:** mTLS authenticates workload only; require producer ACLs, authoritative commands, worker reauthorization, Progress resource AuthZ, and DB tenant scoping. Test rogue producers, B scope, and compromised workers.

### Exercise B — Wrong-audience token

Report API forwards admin A's token to Billing Service to check subscriptions. The token carries a valid signature, yet its audience targets Report API.

**Task:** identify the boundary flaw and fix.

**Hint:** Billing must reject wrong-audience tokens. Use token exchange or authenticated workload calls with verified delegation; test issuer/audience/scope/expiry.

### Exercise C — Queued job and revoked role

User holds export permission at 09:00, loses access at 09:01, and Worker runs at 09:05.

**Task:** describe two valid policies, pick one suitable for sensitive reports, and design tests.

**Hint:** reauthorize at execution vs. bounded approved grants; test role/state edits before worker reads, objects/links, audits, and eventual consistency.

### Exercise D — Two workers claiming one command

Worker A uploads a file then loses its heartbeat; Worker B picks up the job and commits. Worker A wakes up and commits its older result too.

**Task:** propose idempotency, fencing, and oracles.

**Hint:** stable command IDs, lease versions/fencing, compare-and-set, object reference/cleanup, and completed-audit semantics.

### Exercise E — API returns 403 yet email still sends

Report Service checks AuthZ after enqueuing a notification. The API returns 403 for an unauthorized request, yet an email with a signed URL still goes out.

**Task:** identify the violated invariant and fix transaction ordering.

**Hint:** AuthZ precedes side effects; transactional command/outbox design; notifications trigger strictly from committed authorized events; negative E2E checks provider sink.

### Exercise F — Broken cache partitioning

Tenant A and B both have `courseId=17`; the cache keys solely on `courseId`.

**Task:** design cache scoping and tests.

**Hint:** tenant-aware keys, verified resource ownership, projection/role context, TTL/invalidation; test A→B and B→A cache hits.

### Exercise G — Service adds `privateNotes`

Progress Service v3 adds `privateNotes` to entities and responses. Export Worker v2 serializes every field to CSV.

**Task:** build a contract and compatibility test.

**Hint:** allowlisted response projections, data classification, field-level tests, v3→v2 mixed-version tests; unknown fields never export automatically.

### Exercise H — Policy timeout

AuthZ service stops responding. A developer adds `allowInternalOnError` so workers keep generating reports.

**Task:** analyze fail-safety and propose degraded behavior.

**Hint:** timeouts never grant permissions. Hold exports, persist durable pending state, alert on degraded policy, keep unrelated features running safely.

### Exercise I — Audit shows completed without a file

Audit Store records `report.export.completed`, Command DB reads `FAILED`, and Object Storage has no file.

**Task:** determine sources of truth and design reconciliation.

**Hint:** commit state and object artifacts are ground truth; audits emitted prematurely; transactional outbox, reconciliation, and outcome-mismatch alerts.

### Exercise J — Signed URL after role revocation

Admin A receives a 24-hour signed URL; their role is revoked 5 minutes later, yet the file remains downloadable.

**Task:** describe risk trade-offs and mitigations.

**Hint:** URLs act as bearer capabilities; shorter TTLs, revocation mechanisms, download gateways, and object policies; test access post-revocation and post-expiry.

### Exercise K — Over-privileged CI pipeline

A build runner can deploy every service, edit all IAM policies, and read the production DB.

**Task:** identify control-plane boundaries and privilege separation.

**Hint:** separate build vs. deploy identities, approvals, artifact provenance, narrow service account rights, block data reads, and add independent audits.

### Exercise L — Provider timeout post-commit

Notification Service times out sending an email, yet the provider processed it. The service retries with a new ID and the user receives two emails.

**Task:** separate `UNKNOWN` from `FAILED` and propose idempotency.

**Hint:** stable provider references, status lookups, bounded retries, accepted/committed audits, and reconciliation.

### Exercise M — Tenant A triggers overload

Admin A launches thousands of exports, exhausting DB pools so tenant B learners cannot save progress.

**Task:** list isolation controls and tests.

**Hint:** per-tenant quotas, bulkheads, isolated pools, backpressure, fair scheduling, SLOs under load; never drop AuthZ during overload.

### Exercise N — Rollback widens privileges

Worker v3 understands `allowed_fields`, while v2 ignores it and exports everything. During a production incident, the team wants to roll back to v2.

**Task:** design a security gate for rollbacks.

**Hint:** v3 producer → v2 worker tests; reject unsupported scopes, isolate/hold queues, or fix-forward instead of rolling back into disclosure.

### Exercise O — Telemetry leaks data

Middleware logs raw JWTs and full Progress API response bodies to an external observability vendor.

**Task:** map trust boundaries and needed data changes.

**Hint:** data minimization/structured allowlists, producer/sink redaction, reader RBAC and retention, synthetic secret marker tests.

### Exercise P — Restoring from an old backup

Post-incident, Progress DB is restored; recent role grants/revocations and ownership edits are absent from the snapshot. Workers keep draining queued jobs.

**Task:** draft a recovery verification plan.

**Hint:** reconcile policy/tenant state against authoritative sources, pause sensitive jobs, replay events by version, verify IAM/object permissions, never honor stale restored state automatically.

## 42. Design self-assessment rubric

To quantify reviews, score each area cleanly:

| Category | 0 — Missing | 1 — Partial | 2 — Proven with evidence |
|---|---|---|---|
| Asset/boundary map | None | High-level diagram | Includes owners, flows, and data classes |
| Identity/AuthZ | Gateway only | Some service checks | Per-hop contracts and negative tests |
| Tenant/data isolation | Single layer | API/DB independently | E2E across caches/queues/files |
| Async provenance | Trusts messages | Producer ID without commands | Authority, rechecks, and replay tests |
| Failure handling | Unknown/fail-open | Error branches exist | Fault injection, zero unauthorized effects |
| Idempotency | Arbitrary retries | Local dedup only | State/side-effect reconciliation |
| Audit/telemetry | Free-form logs | Structured events | Commit semantics, gap detection |
| Release/recovery | Image rollback | Some compatibility tests | Mixed-version + restore invariants |
| Privacy/purpose | Full entities | Some redaction | Projections, data lifecycles, tests |
| Least privilege | Shared superuser | Per-service IAM | Scoped rights + denial evidence |

**Never use high scores to mask critical flaws.** A system scoring high overall that still lets a worker read another tenant's data or permits access on policy timeouts fails secure design. Rubrics expose **unproven gaps**—they do not override risk owners.

## 43. Summary methodology for future projects

When approaching a new distributed system, follow this sequence:

1. **Identify assets:** data, actions, policies, identities, keys, artifacts, and copies.
2. **Map real flows:** sync, async, admin, providers, backups, and telemetry.
3. **Mark trust boundaries:** wherever ownership, authority, purpose, or representation shifts.
4. **Define invariants:** no privilege escalation, no tenant bleed, no unauthorized side effects.
5. **Design security contracts:** callers, audiences, actions/resources, projections, failures, audits.
6. **Shrink blast radius:** least-privilege IAM, network bounds, DB views, private storage, quotas.
7. **Handle time and failures:** expirations, revocations, retries, outboxes, idempotency, compensation.
8. **Prove with oracles:** decisions, DBs, queues, objects, providers, and audits.
9. **Test releases and recovery:** version skew, canaries, rollbacks, restores, and incidents.
10. **Document owned decisions:** trade-offs, residual risks, deadlines, and evidence.

This sequence is never "run once and forget." Whenever adding services, altering data contracts, expanding IAM, or onboarding new providers, revisit impacted steps and update boundary/invariant maps.

## 44. Conclusion

**Secure service composition** demands preserving the integrity of identities, privileges, data, and business outcomes **across the entire system**, not merely inside isolated services. Gateways, mTLS, token validation, queue ACLs, database policies, private storage, audits, and monitoring are all valuable—yet each protects only one slice of the problem.

From the multi-tenant report export case study, hold fast to these rules:

- **Trust does not grow automatically** because services share networks, organizations, or valid certificates.
- **Workload identity never replaces initiator authorization**; every resource/tenant-scoped action must verify permissions at the right spot.
- **Async messages are not authority**, and past approvals do not remain valid forever at execution time.
- **Retries, partial commits, revocations, and mixed versions** are normal paths requiring explicit design—not rare edge cases to ignore.
- **Data and side effects must be verified** at databases, files, caches, providers, and audits—never inferred from HTTP status codes alone.
- **Defense in depth works only when independent layers carry real controls and evidence**, even under single-component compromise or failure.
- **Releases, rollbacks, and recovery must preserve security invariants**, not merely bring processes back online.

A well-reviewed architecture offers more than clean diagrams and green unit tests. It answers with proof: **who may do what to which asset, across which boundary, under what privileges, what stays protected when things break, and which independent evidence confirms it**. That is the practical standard for applying secure design principles across evolving multi-service systems.
