# Auditing Authorization Decisions and Privileged Actions

> **Chapter:** Identity and Access  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Context:** An Internal Developer Platform (IDP) helps developers self-create services, provision resources, and deploy via the service catalog, templates, self-service APIs, and paved roads. The platform makes frequent authorization decisions and executes privileged actions across cloud providers, Kubernetes, databases, networking, secrets, CI/CD, and the catalog. Every decision needs sufficient evidence to explain who requested it, who or which component executed it, which policy permitted it, which resource was affected, and what the actual outcome was.

## 1. The problem: action logs exist, yet cannot explain why permission was granted

A developer requests production deploy rights for `invoice-api`. The authorization service returns Allow, the portal shows success, and an adapter applies the change. Days later, an auditor asks:

- Who was the requester, and who approved?
- Did that person belong to the owner team at decision time?
- Which policy/rule version was evaluated?
- Which principal received rights, on which resource, and for how long?
- Was the request executed against the exact approved target?
- What did the provider API actually change?
- Which credential/session performed the work?
- Were any actions taken outside the authorized operation?

Current logs record only `permission granted` and `role updated`. There is no policy input snapshot, decision ID, grant reference, provider request ID, or observed state. The platform team cannot reconstruct the decision, verify actors, or prove changes stayed inside approved scope.

**Auditing authorization decisions** must record the rationale, context, outcome, and policy version at authorization time. **Auditing privileged actions** must link that decision to actual backend actions, credential sessions, and verified outcomes.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish auditing for authentication, authorization decisions, grant lifecycles, and provider actions.
2. Specify minimum data to record for Allow, Deny, Challenge, Pending, and Error outcomes.
3. Design decision records capturing actor, subject, resource, action, context, policy version, and reason.
4. Correlate requests, approvals, delegations, operations, workload identities, credential sessions, and provider events.
5. Audit JIT access, PAM, break-glass, impersonation, and destructive operations.
6. Protect audit trails against tampering, deletion, missing events, replays, and spoofing.
7. Design redaction, privacy, retention, audit access controls, and evidence exports.
8. Build alerts, reconciliation, threat models, and test matrices for privileged operations.
9. Measure audit coverage, decision quality, and incident investigation readiness.

## 2. Which layers make up IDP auditing?

A complete audit system spans the full chain from request to verified outcome. Each layer answers a distinct question.

| Layer | Question | Example |
|---|---|---|
| Authentication | Which principal was authenticated? | User SSO, workload OIDC subject |
| Authorization | Was the action permitted? | Allow `database.create` on target |
| Access grant | Which rights were granted, to whom, until when? | JIT grant `production-read` for 30 minutes |
| Approval | Who approved, based on what evidence? | Service owner + incident commander |
| Execution | Which adapter/workload executed? | `db-provisioner` session |
| Provider audit | Which API calls reached the backend? | Cloud `CreateDB` request |
| Verification | What is the actual post-action state? | DB private, encrypted, Ready |
| Governance | Were any policy exceptions or risk acceptances active? | Exception with owner/expiry |

### One log never replaces the whole audit trail

- Authentication logs prove an identity signed in.
- Authorization logs prove the policy engine reached a decision.
- Grant logs prove temporary privileges were created, altered, or revoked.
- Provider logs prove the backend received an API call.
- Application logs explain business workflow progress.
- Reconciliation records prove desired and observed state align or flag drift.

Correlation IDs tie these sources together while keeping each event independent with a clear authoritative producer.

## 3. Distinguishing decisions, grants, and privileged actions

Conflating these three concepts leads to flawed audits.

A **decision** is the evaluation outcome of one request at a point in time—for instance, policy allowing a service owner to create a staging database.

A **grant** is a permission or delegation carrying its own lifecycle, scope, and subject—for instance, granting `db-provisioner` rights to create a database in billing staging for operation `op-271`.

A **privileged action** is an actual operation causing side effects or modifying permissions—for instance, creating a database, adding an IAM binding, reading a secret value, deleting a namespace, or altering a policy.

An Allow decision does not mean the provider action succeeded. An active grant does not mean the principal used it. A successful provider action also does not prove initial authorization was valid.

### Linked lifecycle

~~~mermaid
flowchart LR
    R["Access request"] --> D["Authorization decision"]
    D --> A["Approval / conditions"]
    A --> G["Grant issued"]
    G --> O["Operation created"]
    O --> C["Credential/session"]
    C --> P["Privileged provider action"]
    P --> V["Observed verification"]
    D --> L["Audit event chain"]
    G --> L
    O --> L
    C --> L
    P --> L
    V --> L
~~~

### Statuses that must remain distinct

- `Allowed`: policy permits the request.
- `Denied`: policy rejects it.
- `Challenge`/`Step-up`: requires stronger auth or extra conditions.
- `PendingApproval`: awaiting reviewer.
- `Granted`: grant created.
- `Claimed`/`Executing`: worker picked up operation.
- `Succeeded`: provider returned success.
- `Verified`: actual state satisfies postconditions.
- `Failed`/`Partial`: operation failed or completed partway.
- `Revoked`/`Expired`: grant or credential is no longer valid.

## 4. Audit decision records: capturing enough context to explain decisions

A decision record must hold enough context for an independent reviewer to understand why the policy engine returned Allow or Deny. Never log merely `decision=true`.

### Field groups

| Group | Suggested fields | Purpose |
|---|---|---|
| Event identity | `eventId`, `decisionId`, `schemaVersion` | Identify and version the record |
| Time | `occurredAt`, `receivedAt`, `evaluatedAt` | Separate business time from ingestion time |
| Actor | `actorPrincipal`, `actorType`, `issuer` | Who submitted the request |
| Subject | `effectiveSubject`, `workloadSubject` | Whose permissions are evaluated |
| Delegation | `grantor`, `beneficiary`, `grantRef`, `chainRef` | Whether rights were delegated |
| Request | `action`, `resourceRef`, `operationRef` | Action and target |
| Context | `tenant`, `environment`, `source`, device/workload attributes | Evaluation inputs |
| Policy | `policyId`, `version`, `bundleDigest`, `evaluatorVersion` | Which rules ran |
| Decision | `outcome`, `reasonCodes`, `obligations` | Verdict and attached duties |
| Approval | `approvalRefs`, reviewer principals | Approval evidence |
| Correlation | `traceId`, `requestId`, `parentEventId` | Cross-system linking |
| Integrity | `producerId`, `sequence`, signature/checksum | Origin and tamper resistance |

### Decision record example

~~~json
{
  "schemaVersion": "1.0",
  "eventId": "evt-authz-271",
  "decisionId": "dec-271",
  "occurredAt": "2026-12-01T17:10:00Z",
  "actor": {
    "principal": "user://org/u-73",
    "type": "human"
  },
  "subject": {
    "principal": "worker://platform/db-provisioner",
    "type": "workload"
  },
  "action": "database.create",
  "resource": "database://billing/invoice-api/staging/orders",
  "context": {
    "tenant": "billing",
    "environment": "staging",
    "operationRef": "op-271"
  },
  "policy": {
    "id": "db-provisioning",
    "version": "v5",
    "bundleDigest": "sha256:example"
  },
  "decision": {
    "outcome": "ALLOW",
    "reasonCodes": ["OWNER_AUTHORIZED", "CAPABILITY_ALLOWED"],
    "obligations": ["USE_SCOPED_CREDENTIAL", "AUDIT_PROVIDER_CALL"]
  }
}
~~~

This data is illustrative. Avoid storing personal emails, tokens, or secrets when stable principal references and metadata satisfy audit needs.

## 5. Actor, subject, beneficiary, and effective principal

A single request involves multiple identity roles:

- **Actor:** person or workload directly sending the request.
- **Subject:** principal whose permissions are under evaluation.
- **Beneficiary:** principal or resource receiving the granted access.
- **Grantor:** authority permitting the delegation.
- **Approver:** person or policy authority confirming conditions.
- **Executor:** workload/adapter performing the action.
- **Provider principal:** identity observed by the cloud, Kubernetes, or database.

For instance, a developer asks the platform to create a database; the service owner approves; a platform worker uses a workload identity to call the cloud API. Never log everything under `platform-admin` and lose attribution.

### Auditing delegation chains

~~~text
actor = user://org/u-73
  -> request = req-271
  -> approver = user://org/service-owner-9
  -> grantor = authz://policy/db-provisioning-v5
  -> beneficiary = worker://platform/db-provisioner
  -> operation = op-271
  -> credential = sts-session/session-991
  -> providerPrincipal = cloud-role/db-staging-provisioner
  -> target = database://billing/invoice-api/staging/orders
~~~

### Never spoof actors by forwarding identities

When the platform executes on a developer's behalf, the provider principal may be a workload. Record the developer as requester/initiator and the workload as executor. Never tag a provider API call as if the developer called the cloud directly if that is untrue.

### Impersonation requires dedicated events

When an administrator impersonates a user to troubleshoot, audits must log both the admin actor and the impersonated subject, plus justification, scope, timestamps, approval, and every action in that session. Never log only the impersonated subject.

## 6. Auditing policy inputs and policy versions

To explain a past decision, you must know which attributes the policy engine evaluated and which rule version ran. Keeping only the latest policy is insufficient because policies evolve.

### Policy evidence

- Immutable policy ID and version.
- Bundle digest or commit/release reference.
- Evaluator/engine version.
- Input attributes used in the decision.
- Data sources and versions for ownership, membership, and tenant mappings.
- Decision outcome, reason codes, and obligations.
- Approval evidence and exception references.
- Policy deployment time / effective window.

### Snapshots and data minimization

Not every input needs verbatim archival. Record a snapshot of the attributes that actually drove the decision—e.g., `ownerTeam=billing`, `environment=production`, `mfaLevel=phishingResistant`, `grantExpiresAt`. For sensitive payloads, store references/versions or normalized assertions rather than raw inputs.

### Policy replay

Some systems replay decisions during investigations. Replay must run against the historical policy bundle and historical input snapshot; evaluating today's policy against today's data only answers “what would happen now,” not what happened back then.

## 7. Auditing Allow, Deny, Step-up, and policy errors

Logging only Allow outcomes is a mistake. Denials and policy errors are vital signals for spotting probing, misconfigurations, and false positives.

| Outcome | What to record | What to avoid |
|---|---|---|
| Allow | Action/resource, policy, obligations, grant reference | Logging merely “success” |
| Deny | Reason code, policy, actor, target | Leaking sensitive internal rules to requesters |
| Step-up | Auth requirement and outcome | Logging OTPs, assertions, or secrets |
| Pending approval | Reviewer/approval workflow and expiration | Treating the request as already permitted |
| Policy error | Evaluator error, policy bundle, correlation | Failing open or hiding errors |
| Indeterminate | Dependency unavailable / stale context | Faking a Deny or Allow |
| Override | Authority, reason, scope, expiry, evidence | Permitting overrides without an actor |

### Fail closed while auditing the true cause

If the policy engine cannot reach the ownership registry, the verdict may be `Indeterminate`/`Unavailable` and the request is held. Never log it as a user permission Deny when the real issue is a dependency outage. Separating security denials from system failures drives accurate operations without tempting teams to loosen permissions during outages.

## 8. Auditing privileged actions: before, during, and after execution

Privileged actions require multiple lifecycle checkpoints rather than one final log line.

### Pre-execution

- Request, decision, and grant references.
- Actor, subject, executor, and target.
- Action set and plan digest.
- Approval and policy version.
- Intended credential profile.
- Preconditions and resource generation.

### During execution

- Worker identity and lease/claim.
- Credential/session issuance reference and expiration.
- Provider endpoint, action, and resource.
- Provider request ID and retry/idempotency key.
- Start/end timestamps, attempt count, and side-effect checkpoints.
- Cancel/revoke signals and the actor sending them.

### Post-execution

- Provider response/status.
- Observed state and verification evidence.
- Drift or partial failures.
- Compensation/recovery actions if triggered.
- Grant/session revocation or expiration.
- Final operation status and owner.

### Never treat provider success as Verified

A cloud API returning HTTP 200 may only mean the request was accepted. An observer must read actual state and confirm postconditions: encryption, private access, owner tags, backups, policy bindings, or resource lifecycle. Audit provider acceptance and verified readiness separately.

## 9. Auditing privileged operations by risk tier

Not all actions carry equal risk. Reading catalog metadata differs vastly from deleting a production database or altering an IAM trust policy.

| Risk tier | Example | Audit controls |
|---|---|---|
| Low | Catalog metadata read | Actor, resource, decision, request ID |
| Moderate | Create sandbox resource | Decision, operation, provider action, outcome |
| High | Production deploy, secret binding | Approval, grant, credential session, target, verification |
| Critical | IAM policy change, secret export, destructive delete, break-glass | Step-up/dual control, detailed before/after, immutable evidence, real-time alert |

### Classification based on side effects

Risk tiering must consider:
- Environment and data classification.
- Resource criticality and blast radius.
- Whether identities or permissions change.
- Whether secrets or sensitive data are read.
- Whether side effects are destructive/irreversible.
- Shared dependencies or cross-tenant impacts.
- Rollback/recovery feasibility.

### Audit depth scales with risk

For critical actions, capture before/after state or snapshot digests/references, approval chains, session IDs, provider request IDs, exact resource scopes, and verification. Never dump raw payloads containing secrets; store verifiable redacted evidence.

## 10. JIT access and privileged access management

Just-in-Time (JIT) access grants elevated rights briefly for a specific need. PAM (Privileged Access Management) governs requests, approvals, credentials/sessions, monitoring, and revocation of privileged access.

### JIT lifecycle

1. Principal requests an action/resource and duration.
2. Policy verifies eligibility, owner, risk tier, and business justification.
3. Reviewer/approver approves per separation of duties.
4. PAM/broker issues a short-lived grant or credential.
5. Session binds to requester, target, and ticket/incident.
6. Activity is audited/monitored during use.
7. Grant/session expires or is revoked.
8. Reconcile effective permissions and close the request.

### JIT is not standing privilege with a fake expiry

Never grant a broad admin role for an hour when someone only needs to restart one service. Constrain action, resource, environment, and duration. If the provider only issues broad roles, wrap access in a PAM proxy/session enforcing command allowlists, target isolation, or extra approvals, and document residual risk.

### Session recording

For sensitive interactive access, record command/event metadata or session transcripts per policy. Provide user notice, restrict viewers, redact secrets, and respect privacy. Session recordings do not replace provider audits; recordings show what happened inside the session, while provider audits confirm backend side effects.

## 11. Break-glass and emergency overrides

Break-glass is emergency access used when normal processes cannot resolve an incident. It demands rigorous auditing because it can bypass routine controls.

### Mandatory evidence

- Incident/ticket reference and severity.
- Human actor and emergency workload identity if any.
- Justification and exact policy/guardrail overridden.
- Exact resource, action, tenant, and environment.
- Approval/dual control per policy; true emergencies unable to wait require post-incident review.
- Start/end timestamps and credential/session references.
- Provider actions, before/after state, and verification.
- Revocation/expiration evidence and post-incident review.

### Overrides must never erase tracks

Never allow emergency admins to edit or delete prior audit events. Record overrides as new events referencing the overridden rule/event with justification. If the audit pipeline is down, route to an append-only emergency evidence path and reconcile once restored.

### Real-time alerts

Break-glass usage, policy overrides, IAM trust changes, audit config edits, and secret exports must trigger immediate alerts to security/on-call channels per risk policy. Alerts carry event references and minimal context—never secrets or raw tokens.

## 12. Impersonation, delegation, and service-on-behalf-of

Platforms act on behalf of users or other services. Audits must preserve the entire authority chain rather than flattening it to a single principal.

### Patterns to distinguish

| Pattern | Actor | Subject/effective principal | What audits must clarify |
|---|---|---|---|
| Direct user action | Developer | Developer | User directly invoked resource |
| Delegated action | Grantor/developer | Authorized worker | Delegation grant and scope |
| On-behalf-of | User initiator | Platform service/workload | User context and service executor |
| Impersonation | Administrator | Impersonated user | Admin actor, target subject, approval |
| Workload-to-workload | Calling service | Receiving service | Both workload IDs and service AuthZ |
| Break-glass | Emergency operator | Emergency role/session | Incident, override, expiration |

### Never swap actors in audits

If an API gateway forwards user context, preserve the original actor and record the service hop separately. Never let downstream services trust a client-supplied `X-User` header. User context must be signed, verified, or obtained via trusted token introspection while still recording the service identity as executor.

### Multi-hop delegation chains

Every delegation link requires a grant reference, grantor, beneficiary, audience, scope, expiry, and parent link. If a chain breaks or cannot be verified, privileged operations must fail closed. Store chain references and digests—not merely the final role name.

## 13. Before/after evidence for privileged changes

A `role.updated` event fails to show which rights were added, removed, or conditioned. Audits need comparable before-and-after representations.

### Changes warranting diffs

- IAM policies, role trusts, and permission boundaries.
- Kubernetes `RoleBinding`/`ClusterRoleBinding`.
- Database grants, users, and schema privileges.
- Secret ACLs, access bindings, and rotation policies.
- Network security rules, routes, and private endpoint policies.
- Catalog owners, capability mappings, and lifecycle states.
- CI/CD environment approvals and deployment permissions.

### Diff record

~~~json
{
  "changeId": "chg-271",
  "targetRef": "iam://billing-staging/role/db-provisioner",
  "changeType": "POLICY_UPDATE",
  "before": {
    "policyVersion": "v4",
    "actionsDigest": "sha256:before"
  },
  "after": {
    "policyVersion": "v5",
    "actionsDigest": "sha256:after"
  },
  "initiatingDecisionRef": "dec-271",
  "providerRequestRef": "provider-req-882",
  "verifiedAt": "2026-12-01T17:12:00Z"
}
~~~

For large policies or sensitive data, store digests and immutable snapshot references rather than embedding full policies in every event. Store snapshots with matching retention, access controls, and integrity checks.

### Never use diffs in place of decision evidence

Before/after shows what changed. It does not explain who was allowed to request it or which policy approved it. Preserve links to decisions, approvals, and operations.

## 14. Audit event schemas and versioning

Event schemas must be stable enough for multiple connectors, adapters, and SIEM tools to consume consistently. Never let each adapter invent its own field names and semantics.

### Standard envelope

~~~json
{
  "eventId": "evt-unique-271",
  "eventType": "PrivilegedActionCompleted",
  "schemaVersion": "1.0",
  "producer": "adapter://db-provisioner",
  "producerInstance": "worker-pool/platform-3",
  "sequence": 1842,
  "occurredAt": "2026-12-01T17:12:00Z",
  "ingestedAt": "2026-12-01T17:12:02Z",
  "tenantRef": "tenant://billing",
  "correlation": {
    "traceId": "trace-271",
    "requestId": "req-271",
    "operationId": "op-271",
    "parentEventId": "evt-authz-271"
  },
  "payload": {
    "decisionRef": "dec-271",
    "targetRef": "database://billing/invoice-api/staging/orders",
    "providerRequestRef": "provider-req-882",
    "result": "SUCCEEDED"
  }
}
~~~

### Schema governance

- Every event type has a definition and owner.
- Schemas are versioned; breaking changes require a new version.
- Fields specify type, semantics, cardinality, and sensitivity classification.
- Consumers ignore unknown optional fields without misinterpreting existing ones.
- Unknown event types are quarantined or handled safely.
- Producers emit their own version and identity.
- Schema registries or contract tests verify compatibility.

### Never rely solely on free-text messages

Human-readable reason text helps operators, yet systems need stable reason codes like `OWNER_MISMATCH`, `MFA_REQUIRED`, `GRANT_EXPIRED`, and `POLICY_UNAVAILABLE`. Avoid parsers matching English/Vietnamese UI strings that change over time.

## 15. Correlation: linking decisions to provider audit logs

One authorization decision can trigger multiple sub-operations and provider API calls. Provider events may not carry portal request IDs. Design explicit end-to-end correlation.

### Correlation graph

~~~mermaid
flowchart TD
    U["Human request req-271"] --> D["Decision dec-271"]
    D --> AP["Approval appr-19"]
    AP --> G["Grant grant-271"]
    G --> O["Operation op-271"]
    O --> W["Worker execution exec-88"]
    W --> C["Credential session sts-991"]
    C --> P1["Provider request cloud-882"]
    C --> P2["Provider request network-883"]
    P1 --> V["Verification verify-271"]
    P2 --> V
    V --> E["Audit evidence bundle"]
~~~

### Correlation fields

- Request ID: identifies the API request.
- Decision ID: identifies policy evaluation.
- Approval ID: links the approval workflow.
- Grant ID: identifies issued privileges/delegation.
- Operation ID: tracks the unit of work.
- Execution/attempt ID: identifies a specific worker run.
- Credential/session reference: identifies the provider session.
- Provider request/resource ID: links backend calls.
- Trace ID: distributed tracing handle.
- Parent event ID: explicit causal link across events.

### Never rely solely on trace IDs

Distributed traces may sample out events and have shorter retention than audit logs. Audit events must be self-contained with minimal identity, action, resource, and decision references. Trace IDs are investigative aids, not primary audit storage.

### Propagate context securely

Queue messages can carry correlation IDs and immutable operation references—never bearer tokens. Adapters fetch trusted details from the operation store and credential broker. Never allow callers to supply parent event IDs or provider request IDs to forge chains.

## 16. Audit integrity: append-only, hash chains, and signed events

An audit trail is trustworthy only if modifications, deletions, or insertions are detectable. A database where the audited administrator holds broad update/delete permissions cannot provide independent proof.

### Protective layers

1. Append-only writer API; producers can only append events.
2. Separate audit write permissions from IDP and provider admin privileges.
3. Storage immutability/WORM or retention locks on critical evidence.
4. Hash chains or Merkle structures to detect edits, deletions, or insertions.
5. Sign batches/checkpoints using separately managed keys.
6. Replicate to an isolated security account or independent storage system.
7. Monitor sequence gaps, duplicate IDs, and ingest lag.
8. Run periodic integrity checks and persist verification results.

### Illustrative hash chain

~~~text
eventHash[n] = SHA256(canonicalEvent[n])
chainHash[n] = SHA256(chainHash[n-1] || eventHash[n])
checkpoint[n] = Sign(auditSigningKey, chainHash[n])
~~~

Canonicalization must standardize encoding, field ordering, and representation prior to hashing. If JSON serializes differently, hashes diverge despite identical logical contents.

### Limitations

Hash chains detect tampering only if attackers cannot simultaneously alter checkpoints/signing keys and independent replicas. They cannot prevent an event from never being written in the first place. Pair hash chains with sequence numbers, producer heartbeats, independent provider logs, and reconciliation to spot missing events.

### Key separation and separation of duties

Audit signing keys must never sit in the same workload role that edits policies or deletes logs. Use KMS/HSM or a dedicated signing service with isolated permissions, dual control for rotation, and audits on all key administration.

## 17. Delivery guarantees, duplicates, and missing events

Event pipelines retry, reorder, or drop items when brokers or providers fail. Audit architectures must define delivery semantics and gap detection.

### At-least-once and deduplication

At-least-once delivery is usually more practical than attempting distributed exactly-once across systems. Use stable event IDs, idempotent sinks, and deduplication windows. Never erase duplicate evidence if the duplicate delivery itself matters; store delivery metadata separately.

### Outbox pattern

When persisting an operation or grant, write the audit/outbox event inside the same transaction where the datastore supports it. A publisher reads the outbox, pushes to the event bus, and marks delivered upon ack—preventing operations from committing without corresponding audit events.

### Detecting missing events

- Per-producer or per-partition sequence numbers.
- Expected lifecycle progression: request → decision → grant → execution → outcome.
- Producer heartbeats and last-seen timestamps.
- Dead-letter queues and retry age monitoring.
- Reconciling the operation store against the audit store.
- Comparing provider CloudTrail/activity logs against internal action events.

Never assume a missing event means no action occurred. If provider logs show an action absent from internal audits, trigger an audit-gap incident.

## 18. Audit storage, retention, and legal hold

Retention must last long enough for investigations, audits, contracts, and regulations. No single retention window fits every event class.

### Retention tiers

| Evidence type | Suggested policy |
|---|---|
| Authentication/session metadata | Per risk and security retention policy |
| Authorization decisions | Long enough to reconstruct permissions and access audits |
| Privileged action/provider evidence | Longer retention for critical actions |
| Break-glass/overrides | Extended immutable retention per policy |
| Debug/trace logs | Shorter than audits; avoid sensitive data |
| Raw payloads/secret material | Never store, or redact prior to persistence |
| Legal hold / incident evidence | Retained per approved hold orders |

### Audit data lifecycle

- Retention policies have owners, scopes, and versions.
- Legal holds block purging of targeted records.
- Expirations/purges produce their own audit records and evidence.
- Audit exports preserve provenance and integrity metadata.
- Backups and replicas obey retention and deletion policies.
- Audit read access is separated from policy editing and platform administration.

### Data minimization

Never store passwords, private keys, raw access tokens, full secret values, or sensitive HR details. Record stable principal IDs, resource references, reason codes, token `jti`/session IDs, and digests where sufficient. For IP/device attributes, define purpose, retention, and access restrictions.

## 19. Audit access controls and separation of duties

Audit logs contain sensitive data about people, privileges, resources, and operations. Overbroad readers can surveil sensitive activity; overbroad admins can weaken evidence.

### Suggested roles

| Role | Permissions |
|---|---|
| Audit producer | Append schema-valid events; cannot read or delete others' events |
| Platform operator | View operational status needed for support; cannot alter audit history |
| Security analyst | Search/query evidence within incident scope |
| Auditor | Read-only access to scoped evidence |
| Audit storage admin | Manage storage/retention; all actions independently audited |
| Key custodian | Manage signing keys under dual control |
| Privacy/data steward | Review retention, redaction, and access policies |

### Access controls on audit data

- Enforce RBAC/ABAC by tenant, incident, and data classification.
- Audit every search/query as a privileged action.
- Exports require purpose, scope, requester, and expiration.
- Cap bulk exports and alert on anomalous queries.
- Prevent any single platform admin from deleting or altering audit evidence.
- Break-glass audit access requires an incident reference and post-review.

### Auditor independence

Whoever approves a change should not be the sole party able to delete evidence of that change. For critical actions, separate requester, approver, executor, policy admin, and audit storage admin wherever organizationally feasible.

## 20. Redaction and protecting sensitive data in audits

Audits need enough context for investigations without becoming a secondary secret vault.

### Field classification

| Field | Handling |
|---|---|
| Stable principal/resource IDs | Store per access policy |
| Action, decision, reason code | Store clearly |
| Policy version/digest | Store clearly |
| Email/display name | Minimize or pseudonymize when unneeded |
| IP/device metadata | Store strictly per purpose and retention |
| JWT/access token | Never store raw; record `jti`/hash/reference |
| Password/private key/secret value | Never record |
| Policy payloads containing secrets | Redact before persisting; keep digest/reference |
| SQL/queries/body data | Record only when essential; prefer summaries/redaction |

### Redaction must happen before the sink

If raw secrets reach a log aggregator before being masked in a dashboard, the secrets still live in storage, indexes, and replicas. Redact at the producer/collector prior to persistence; test exception stack traces, tracing baggage, and debug logs.

### Useful without leaking secrets

Record safely:
- Secret reference/version, never the secret value.
- Token issuer, subject, audience, `jti`, and expiry, never the bearer token.
- Policy digest and redacted diff, never raw sensitive configuration.
- Query fingerprint and resource reference, never row data.
- Principal ID, without necessarily repeating display names.

## 21. Auditing policy and governance changes

Policy changes alter which future requests get Allowed or Denied. Policy administration requires auditing as deep as privileged infrastructure actions.

### Changes to record

- Policy create/update/delete and versions.
- Role/permission mappings.
- Service ownership authority and group-to-role mappings.
- Credential broker execution profiles and trust policies.
- Audit routing, retention, signing keys, and storage policies.
- Exceptions and risk acceptances.
- Approval thresholds and separation-of-duties configurations.

### Change record

~~~yaml
apiVersion: platform.example.org/v1
kind: PolicyChange
metadata:
  changeId: policy-change-271
spec:
  policyRef: authz://production-deploy
  previousVersion: v8
  newVersion: v9
  changeDigest: sha256:example
  requestedBy: user://org/platform-engineer-3
  approvedBy:
    - user://org/security-reviewer-2
  reasonRef: ticket://SEC-271
  effectiveAt: "2026-12-01T18:00:00Z"
status:
  phase: Deployed
~~~

This is an example contract. Policy changes need review/diffs, tests, approvals, and staged rollouts. Audits must link deployments to subsequent decision events running on the new version.

### Retroactive impact

When a faulty policy is discovered, identify every decision, grant, and operation evaluated under that version. Revoke grants, re-evaluate pending operations, or initiate remediation. Never rewrite historical decisions to pretend the corrected policy applied from the start.

## 22. Auditing credentials, workload identities, and provider sessions

Privileged operations run using workload identities and short-lived credentials. Audits must link identity proofs to provider sessions without storing secrets.

### Required evidence

- Workload subject, issuer/trust domain, and attestation summary.
- Audience, token `jti`, or assertion reference.
- Broker decision and execution profile.
- Credential/session reference, `issuedAt`, `expiresAt`.
- Operation, grant, tenant, and resource scope.
- Provider role/principal and request IDs.
- Renewal and revocation events.
- Provider-side actions and verification results.

### Correlation example

~~~text
workloadSubject = spiffe://platform/ns/platform/sa/db-provisioner
  -> federationDecision = fed-271
  -> operation = op-271
  -> brokerDecision = cred-dec-271
  -> profile = db-staging-provisioner
  -> providerSession = sts-session-991
  -> providerRequest = cloud-req-882
  -> verifiedResource = database://billing/invoice-api/staging/orders
~~~

Never record raw OIDC assertions, SVID private keys, STS secret keys, or `Authorization` headers. If provider logs lack custom session tags, use session names or provider-supported correlation fields paired with an integrity-protected internal mapping.

## 23. Threat model: how can an audit trail be undermined?

The audit pipeline is an attractive target because it holds proof of privileges and actions. Attackers may try to suppress events, spoof actors, tamper with records, delete checkpoints, or flood the pipeline to bury critical events.

| Risk | Scenario | Mitigation |
|---|---|---|
| **Event omission** | Adapter calls provider without emitting audit event | Outbox, provider log reconciliation, completion gate |
| **Event forgery** | Caller sends fake events with arbitrary actor/decision | Producer identity, signed context, schema validation |
| **Actor spoofing** | Client sends forged user header | Trusted token claims, signed gateway context |
| **Tampering** | Admin edits or deletes old events | WORM, hash chain, independent replica |
| **Checkpoint compromise** | Attacker steals audit signing key | KMS/HSM, key separation, dual control |
| **Sequence gap** | Producer skips events or resets sequence | Monotonic sequences, heartbeats, gap alerts |
| **Replay/duplicate flood** | Old events resent to create noise | Event IDs, dedup, rate limits, retain replay evidence |
| **Log injection** | Payload injects newlines/JSON fields | Structured logging, canonicalization, escaping |
| **Secret leakage** | Tokens/secrets appear in logs | Pre-sink redaction, canary tests |
| **Retention bypass** | Admin shortens retention or deletes backups | Change auditing, immutable retention locks |
| **Audit access abuse** | Analyst bulk-exports sensitive data | Purpose-bound access, query audits, alerts |
| **Policy version ambiguity** | Events omit versions, breaking replay | Immutable bundle versions/digests |
| **Correlation forgery** | Requester injects fake parent/provider IDs | Server-generated IDs, trusted operation store |
| **Provider/internal mismatch** | Cloud shows action absent from IDP audits | Independent provider reconciliation |
| **Clock manipulation** | Skewed timestamps hide ordering | Trusted time, sequences, `occurredAt` and `ingestedAt` |
| **Pipeline exhaustion** | Event flood drops/delays critical audits | Priority queues, quotas, durable buffers, backpressure |

### Invariants to protect

- Every privileged provider action links to a decision/operation reference or triggers an audit-gap alert.
- Producers cannot declare actors or approvals without trusted evidence.
- No single platform administrator can alter policies, delete audits, and replace checkpoints.
- Duplicate events neither alter history nor duplicate side effects.
- Audit pipeline outages never let privileged actions proceed unchecked.
- Raw credentials and secrets never land in audit storage.
- Every export, retention edit, and signing-key action is independently audited.

## 24. Anomaly detection and SIEM integration

Audits are not only for post-incident reading. Critical events must feed detection rules and alerts with clear owners.

### Detection use cases

| Signal | Investigation |
|---|---|
| Repeated Denies on same target | Credential probing or permission misconfiguration |
| Allows at unusual hours/regions | Account compromise or abnormal automation |
| Repeatedly extended JIT grants | Privilege persistence |
| Break-glass without incident | Emergency path misuse |
| Policy edit right before privileged action | Policy manipulation |
| IAM trust/permissions widened with wildcards | Privilege escalation |
| Secret value read outside runtime path | Secret exfiltration |
| Provider action lacking decision ID | Authorization/audit bypass |
| Audit sequence gap or rising ingest lag | Pipeline tampering or outage |
| Same actor approves and executes critical change | Separation-of-duties violation |
| Workload assumes another tenant's role | Trust/tenant isolation failure |
| Bulk audit queries/exports | Insider threat or data exfiltration |
| Credential issued post-revocation | Broker/cache consistency bug |
| Repeated failed verifications | Provider drift or unauthorized side effects |

### Alerts must be actionable

Useful alerts contain:
- Severity and detection rule/version.
- Event, decision, and operation references.
- Actor, subject, target, and environment.
- Reason codes and evidence pointers.
- Owner/on-call team and response SLA.
- Permitted runbook and containment actions.
- Deduplication keys to prevent alert storms.

Never dump raw audit payloads into chat or email. Pass access-controlled references with proper redaction and retention.

### SIEM integration

Forward events via a stable schema carrying tenant, severity, producer, event time, and correlation references. Mapping to a common event model must preserve raw source references without stripping semantics such as delegation chains, policy versions, or provider sessions.

## 25. Investigating incidents via the evidence chain

When suspecting unauthorized developer or workload activity, investigations start from the resource/provider event or alert and trace backward to decisions and authority.

### Investigation procedure

1. Identify resource, provider event ID, and timestamp.
2. Locate internal action events via provider request/session references.
3. Retrieve the operation, execution attempt, worker identity, and credential session.
4. Trace decision ID, policy version, input snapshot, outcome, and obligations.
5. Verify requester, approver, grantor, beneficiary, and delegation chain.
6. Cross-check service ownership, memberships, and grant states at that exact timestamp.
7. Inspect before/after snapshots, observed state, and any compensation.
8. Search related actions sharing the same actor, subject, session, target, or trace.
9. Assess any audit gaps, event delays, duplicates, or integrity failures.
10. Document timeline, findings, confidence, residual uncertainty, and containment.

### Timelines must distinguish timestamp types

- `occurredAt`: event happened at producer.
- `evaluatedAt`: policy engine made decision.
- `issuedAt`: credential/grant was issued.
- `providerAcceptedAt`: backend accepted request.
- `verifiedAt`: observer confirmed postconditions.
- `ingestedAt`: audit platform received event.

Never sort solely by ingest time; events can arrive delayed or with clock skew. Combine sequence numbers, provider request IDs, and causal links to reconstruct timelines.

### Evidence bundles

An evidence bundle may contain:
- Event manifest, schema versions, and source references.
- Decision/policy snapshots and approval records.
- Grant, credential, and session metadata.
- Provider logs and resource before/after snapshots.
- Hash, checkpoint, and signature verification results.
- Timeline, query parameters, and analyst actions.
- Residual gaps, missing provider support, and chain-of-custody notes.

Export bundles strictly within scope, accompanied by manifests/digests and dedicated audit logs. Never alter original records when producing a redacted copy for external recipients.

## 26. Testing audits and privileged actions

Tests must prove events are accurate, complete, correlatable, and free of leaked secrets. Testing a log formatter alone is insufficient.

### Decision and attribution matrix

| Case | Test | Expected result |
|---|---|---|
| A01 | Allow under specific policy version | Decision record holds version/digest and reason |
| A02 | Deny due to owner mismatch | Reason code logged without exposing internal policies |
| A03 | Policy engine unavailable | Indeterminate/blocked; never fail open |
| A04 | Step-up required | Requirement/result logged; zero OTPs logged |
| A05 | Delegated action | Actor, grantor, beneficiary, and executor kept distinct |
| A06 | Impersonation | Both admin actor and target subject retained |
| A07 | Stale group claim | Decision records exact data version/context evaluated |
| A08 | Policy version changed post-decision | Historical replay runs against old bundle/input snapshot |
| A09 | Expired approval | Zero grants issued or executed |
| A10 | Requester revoked pre-apply | Policy revalidation runs; revocation event linked |

### Privileged execution and integrity matrix

| Case | Test | Expected result |
|---|---|---|
| P01 | Provider action succeeds | Provider request/session linked to operation |
| P02 | Provider succeeds, verify fails | `Succeeded` kept separate from `Verified`; drift logged |
| P03 | Duplicate provider callback | Idempotent; no repeated side effects |
| P04 | Provider action lacks decision | Audit-gap alert and completion block |
| P05 | Break-glass | Incident, approval, scope, expiry, and alert recorded |
| P06 | Policy change | Before/after, reviewer, digest, and effective time logged |
| P07 | Audit event tampered | Hash/checkpoint verification fails |
| P08 | Missing sequence number | Gap detection and alert fire |
| P09 | Audit sink unavailable | Durable buffer/outbox; privileged flow obeys fail policy |
| P10 | Secret in exception/log | Redaction test fails |
| P11 | Bulk audit export | Purpose/access audited and alerted |
| P12 | Retention lock altered | Dual control and independent audit enforced |
| P13 | Provider log lacks correlation tag | Fallback mapping links via trusted references |
| P14 | Clock skew | Timeline retains `occurredAt`/`ingestedAt` and sequence |
| P15 | Breaking event schema change | Consumer contract test fails pre-rollout |
| P16 | SIEM mapping | Preserves tenant, actor, decision, severity, and source ref |

### End-to-end test

Using a sandbox provider:
1. Submit a valid access request.
2. Evaluate policy and emit decision record.
3. Complete approval / JIT grant.
4. Claim operation and issue credentials.
5. Execute provider action.
6. Verify resource state.
7. Revoke grant/session.
8. Export evidence bundle and verify integrity.

The outcome must prove an independent reviewer can determine who requested, who approved, which policy allowed, who executed, which resource changed, and whether postconditions were verified.

## 27. Rollout roadmap for IDP auditing

### Phase A — Standardize events and inventory

- Inventory authorization points, privileged adapters, providers, and audit sources.
- Classify actions by risk tier and data sensitivity.
- Define event taxonomy, schemas, reason codes, and correlation IDs.
- Assign owners for producers, collectors, storage, SIEM, and signing keys.
- Document providers lacking native audit or verification APIs.

**Output:** Audit event catalog and coverage matrix.

### Phase B — Instrument decisions and grants

- Emit decision records for Allow, Deny, Step-up, and Errors.
- Record policy versions, minimal input snapshots, and obligations.
- Link requester, approver, grantor, beneficiary, and executor.
- Record grant issue, renew, revoke, expire, and JIT sessions.
- Add outbox/durable delivery and schema contract tests.

**Output:** Full explainability for why permissions were granted or denied.

### Phase C — Instrument privileged execution

- Record operation, worker, credential/session, and provider request IDs.
- Capture before/after diffs or immutable snapshot references.
- Verify postconditions and log `Verified` separately from provider `Accepted`.
- Integrate provider audits, SIEM detections, and audit-gap alerts.
- Add break-glass, policy change, and audit administration events.

**Output:** Authorization decisions connected end-to-end to real side effects.

### Phase D — Evidence protection and operations

- Separate audit writer, storage admin, and signing-key duties.
- Enable append-only/WORM, checkpoints/signatures, and independent replicas.
- Enforce retention, legal holds, redaction, and query access policies.
- Rehearse tampering, missing events, broker outages, and incident investigations.
- Measure coverage, integrity verification, detection latency, and export quality.

**Output:** Verifiable audit trail ready for investigations and compliance audits.

## 28. Developer experience: explainable audits without friction

Audits primarily serve security, platform operators, and auditors, yet developers also need to know why a self-service request was denied or awaits approval.

### What the portal should show

- Request/operation ID and current status.
- Publicly disclosable outcome and reason code.
- Requested action, resource, and environment.
- Whose approval is pending or which preconditions remain unmet.
- Policy version/reference at permitted visibility.
- Link to audit details if the viewer holds access rights.
- How to fix the request or submit a valid access request.

### Avoid disclosing overly sensitive internals

Never display raw policy internals, identity risk signals, sensitive secret references, cross-tenant audit evidence, or HR details. Show general reason codes to requesters while reserving detailed evidence for security and auditors.

### Separate feedback from overrides

A “request review” or “appeal decision” button initiates a new workflow and audit event. It never alters a past decision or opens permissions directly. Changing rules requires a proper policy-change workflow with reviewers, tests, and a new version.

## 29. Practical scenario: auditing a production IAM change

A platform operator requests extra permissions for the database adapter to launch a new capability. The request targets a production IAM role. The policy engine returns Allow because the operator belongs to `platform-admin`; a reviewer approves; the policy deployment adapter applies the change. Later, SIEM detects the updated role contains wildcard resources.

### Evidence to collect

- Requester, service owner, approver, and policy admin.
- Decision record, input snapshot, and policy version.
- Group membership/version used at decision time.
- JIT grant, session, workload identity, and credential profile.
- Before/after policy diff, provider request ID, and role trust policy.
- Provider audit event and observed effective permissions.
- SIEM alert, reviewer actions, and remediation steps.

### Investigation steps

1. Locate the provider IAM change event and identify the role/resource.
2. Link the provider request to adapter execution, operation, and credential session.
3. Trace decision ID, policy version, and group membership snapshot.
4. Verify whether the reviewer was independent of the requester and policy author.
5. Inspect the policy diff and pinpoint the wildcard action/resource.
6. Check effective permissions and live trust relationships.
7. Determine which workloads assumed the role after the change.
8. Revoke/replace the role or policy per incident plan while preserving original snapshots.
9. Re-evaluate operations and grants depending on that role.
10. Record remediation decisions, approver, verification, and post-incident review.

### Expected outcome

The platform team determines who requested, who approved, which policy permitted, which adapter executed, which credentials were used, and how effective rights changed. The wildcard is remediated via a controlled policy change while keeping original audit history intact. Affected operations are identified and re-evaluated.

## 30. Acceptance checklist: auditable decisions and privileged actions

- [ ] Authentication, authorization decisions, grants, approvals, execution, provider actions, and verification are distinct events.
- [ ] Decision records include event/decision ID, timestamps, actor, subject, action, resource, context, policy version, outcome, and reason.
- [ ] Actor, subject, beneficiary, grantor, approver, executor, and provider principal are clearly separated.
- [ ] Delegation, impersonation, and OBO preserve full chains without spoofing actors.
- [ ] Policy bundles/versions/digests and input snapshots suffice to explain historical decisions.
- [ ] Allow, Deny, Step-up, Pending, Indeterminate, and policy errors maintain distinct semantics.
- [ ] Privileged actions are classified by risk tier and side effects.
- [ ] JIT/PAM grants record scope, target, requester, approver, TTL, session, and revocation evidence.
- [ ] Break-glass captures incident, justification, approval/dual control, exact scope, expiry, and post-review.
- [ ] Provider `Accepted` and `Verified` are recorded separately; critical changes capture before/after evidence.
- [ ] Policy, role, trust, retention, and audit configuration changes capture diffs, approvals, and versions.
- [ ] Event schemas have owners, versions, sensitivity classifications, and compatibility tests.
- [ ] Correlation links request, decision, approval, grant, operation, execution, credential session, provider request, and verification.
- [ ] Trace IDs are never the sole audit proof.
- [ ] Audit writers are append-only with authenticated producer identities.
- [ ] WORM/retention locks, hashes/checkpoints/signatures, and independent replicas protect integrity.
- [ ] Sequence gaps, duplicates, ingest lag, missing events, and provider/internal mismatches trigger detection.
- [ ] Outboxes/durable buffers and retries prevent privileged actions from losing audit evidence.
- [ ] Audit signing keys are separated from platform admins under dual control.
- [ ] Retention, legal holds, purges, and backups have owners, versions, and audits.
- [ ] Audit queries and exports are themselves authorized and audited.
- [ ] Redaction runs prior to sink persistence; zero tokens, passwords, private keys, or secret values are stored.
- [ ] SIEM rules detect break-glass, policy changes, wildcard permissions, audit gaps, and anomalous access.
- [ ] Evidence bundles include manifests, source references, integrity proofs, and chain-of-custody notes.
- [ ] Incident runbooks reconstruct timelines using event time, sequences, and causal references.
- [ ] Tests cover decisions, delegation, privileged actions, integrity, missing events, privacy, and SIEM.
- [ ] End-to-end tests connect requesters to provider side effects and observed verification.
- [ ] Developer portal surfaces reason codes and approval states tailored to viewing rights.
- [ ] Metrics track audit coverage, integrity, correlation, detection latency, and investigation time.
- [ ] Owners and roadmaps exist for providers lacking native revocation, audit, or verification APIs.

### Conclusion

**Auditing authorization decisions and privileged actions** enables an Internal Developer Platform to explain both why access was granted and what infrastructure actually changed. A single “success” log line is inadequate; evidence must link actor, subject, policy, approval, grant, workload identity, credential session, provider actions, and observed outcomes.

An auditable platform combines **versioned decision records, standardized audit schemas, end-to-end correlation, before/after evidence, append-only storage, integrity checkpoints, gap detection, pre-sink redaction, retention, separation of duties, SIEM detections, and end-to-end testing**. Recording evidence directly inside workflows keeps self-service fast while enabling teams to investigate incidents, spot overreach, and prove every privileged action was properly authorized, executed, and verified.
