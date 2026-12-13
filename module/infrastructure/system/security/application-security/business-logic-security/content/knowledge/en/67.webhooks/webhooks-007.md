# Webhook subscription audit

## 1. A subscription is a data reception privilege with a lifecycle

A webhook subscription is a configuration authorizing a group of events to be sent to a destination within a defined data scope. Subscribing to invoice events for a store means granting an outbound data access stream outside the system. A subscription must therefore be governed like an access privilege, not merely like a URL.

**Webhook subscription audit** comprises two tasks:

- Recording who creates, edits, verifies, approves, activates, pauses, or revokes a subscription, and which changes actually committed.
- Reviewing existing subscriptions to determine whether they still match the right principal, scope, destination, and approval workflow.

In business logic security, auditing helps protect invariants against approval bypasses, cross-object tampering, privilege escalation, race exploitation, and duplicate requests. Auditing does not replace blocking invalid actions directly at the API.

After this lesson, you can design change histories bound to transactions, trace a delivery back to the configuration that authorized sending, and build logic-attack test cases.

### End-to-end scenario

An e-commerce platform serves multiple businesses; each business is a tenant. Tenant "t-acme" has two stores, "shop-01" and "shop-02". The accounting app "integration-acc" is only allowed to receive "invoice.paid" events for "shop-01" at:

~~~text
https://receiver.example/hooks/invoices
~~~

Staff can draft an integration proposal; an authorized approver must approve before invoice data is sent. An abuser could change the URL, expand the store filter to the entire tenant, call the activation API directly, reuse old verification evidence, or replay jobs after revocation.

**A valid webhook signature does not prove sending the data was authorized.** Signatures verify that a message was signed with the corresponding key. Deciding who is permitted to receive invoices remains business logic.

## 2. Three categories of evidence to distinguish

| Data type | Question answered | Example |
| --- | --- | --- |
| Subscription management history | Who changed data reception permissions? Did the change succeed? | Who altered scope, before/after revisions, approval |
| Delivery history | Which events were attempted, under which configuration, to where? | Delivery ID, event ID, endpoint revision, outcome |
| Review findings | Does the existing configuration still comply with current permissions and policy? | Revoked grant, mismatched approval |

HTTP access logs are usually insufficient to reconstruct before/after data scopes, approval basis, and authorization decisions. A delivery returning 200 does not prove the recipient had authority to receive the data.

Conversely, an audit record with outcome COMMITTED proves a change was persisted; it does not prove the recipient processed successfully. A timeout also does not prove data never reached the destination. Link evidence using stable IDs.

A subscription model for this lesson has the following fields:

| Field | Security meaning |
| --- | --- |
| tenant_id, subscription_id | Data boundary and target object for authorization checks |
| integration_id, grant_id | Integration principal and grant sustaining the data flow |
| created_by | Creator, not necessarily the long-term privilege holder |
| event_types, resource_scope, payload_profile | Event types, target objects, and exported field group |
| endpoint_id, endpoint_revision | Specific verified destination |
| state, revision, authorization_epoch | State, configuration revision, and authorization generation |
| verification_id, approval_id | Verification and approval evidence |
| signing_key_id | Key reference, not the secret value |
| created_at, updated_at, revoked_at | Server-recorded timestamps |

This is an illustrative model, not a mandatory schema for any webhook provider. Systems may use fewer fields, yet must clearly define when permissions and evidence expire.

## 3. Invariants to audit

### 3.1. Tenant, objects, and data export rights

For subscription s and event e:

~~~text
s.tenant_id = e.tenant_id
s.integration_id belongs to s.tenant_id
the integration's grant is still valid
s.event_types is a subset of event types permitted by the grant
s.resource_scope is a subset of object scopes permitted by the grant
payload contains only fields permitted by payload_profile
~~~

Permission to view invoices on screen does not automatically imply permission to continuously export invoices to an external system. Separately check permission to manage webhooks and permission to grant data streams, on the exact tenant, integration, store, and event type.

The caller executing the request must be authorized for that action. Authority to sustain a subscription may belong to an integration or service account rather than permanently depending on whoever clicked create. When a creator leaves the company, personal subscriptions may be suspended, while company subscriptions can continue if the grant and accountable principal remain valid. This rule must be explicit, not inferred from `created_by`.

Principles for checking authorization on every request and on the exact object are detailed in [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html). For webhooks, apply this across configuration, viewing audits, viewing deliveries, test sends, and replays.

### 3.2. State and approval evidence

~~~text
ACTIVE(s, r)
  => endpoint revision has been verified
  AND approval matches the security configuration of revision r
  AND current grant remains valid
  AND policy conditions remain satisfied

Security configuration change
  => do not reuse old evidence when it no longer matches

REVOKED(s)
  => do not authorize new deliveries after the effective revocation point
~~~

Approvals should bind to a `config_digest`: a hash of a canonical representation of authorization-impacting fields, such as tenant, integration, endpoint, event set, scope, and payload profile. Sets must be deterministically sorted before hashing. Do not include secrets in hashes stored in audit records.

Changing a URL or expanding scope invalidates the prior approval. Changing a display name may not require re-approval. You can separate the full record revision from the security configuration digest so unrelated edits do not invalidate evidence.

### 3.3. Transactions, concurrency, and duplicate requests

- Every successful change has a corresponding audit record durably persisted in the same data transaction, or via an explicitly documented equivalent mechanism.
- Rejected requests leave no dangling subscription edits, quota changes, or test-send jobs.
- The same command and idempotency key produce only one canonical business effect.
- Two requests based on the same prior revision must not silently overwrite each other.
- Two subscription creation requests must not both claim the last remaining quota slot.

Logs only show that an invariant was broken. The service, transactions, and send-authorization gate must enforce the invariant.

## 4. Auditing along the state machine

The following example uses a halt-on-sensitive-edit policy:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_VERIFICATION: Request verification
    PENDING_VERIFICATION --> PENDING_APPROVAL: Verify endpoint
    PENDING_APPROVAL --> ACTIVE: Approve exact configuration
    ACTIVE --> PAUSED: Pause
    PAUSED --> ACTIVE: Re-verify conditions
    ACTIVE --> PENDING_VERIFICATION: Change endpoint and halt sends
    ACTIVE --> PENDING_APPROVAL: Change scope and halt sends
    ACTIVE --> REVOKED: Revoke
    PAUSED --> REVOKED: Revoke
    PENDING_APPROVAL --> REVOKED: Cancel proposal
    PENDING_VERIFICATION --> REVOKED: Cancel proposal
    DRAFT --> REVOKED: Cancel draft
    REVOKED --> [*]
~~~

Products needing zero-downtime transitions can keep the old revision active and create a separate pending proposal revision. The old revision retains its existing permissions; the new revision receives permissions only after completing all requirements. Do not edit a running configuration while keeping an `approved` flag from a previous review.

| Operation | Checks required | Evidence persisted |
| --- | --- | --- |
| Create | Permissions on tenant/integration, grant, and quota | Actor, proposed config with secrets masked |
| Verify | Challenge matches endpoint revision, unexpired, unused | Verification ID, revision, outcome |
| Approve | Approver authorized for the entire scope | Approval ID, config digest, policy/grant version |
| Activate | Evidence still valid, no intervening changes | Revision and authorization decision |
| Change URL/scope | Edit rights, expected revision, re-approval workflow | Safe diff and invalidated evidence |
| Rotate key | Dedicated permission, new key ready | Old/new key IDs, overlap deadline |
| Pause/revoke | Permissions on subscription, appropriate reason | Effective boundary, authorization epoch |
| Replay | Replay permission, scope, and destination still valid | Batch ID, event range, reason |

If policy requires two independent people, the server must verify the approver differs from the proposer. Re-evaluate authority at approval time; do not trust a role list snapshotted when the proposal was created.

Do not mass-bind entire entities from requests so clients can inject `state`, `approved_by`, `verified_at`, `tenant_id`, or `signing_key_id`. Each command accepts only permitted editable fields. For cookie-authenticated admin UIs, subscription-mutating commands also need appropriate CSRF protection.

## 5. Endpoint verification is not data export approval

A successful challenge proves only a level of technical control over the endpoint at verification time. It does not prove the recipient is allowed to receive invoices, or that the verifier has approval authority.

Challenges should bind to the tuple:

~~~text
tenant_id + subscription_id + endpoint_revision + nonce + expires_at
~~~

Challenges are single-use, time-bounded, and carry only synthetic data. Never send real invoices to test connectivity. Never accept client-supplied `verified=true`; outcomes must go through the challenge-verifying channel.

Changing host, port, path, or meaningful routing components must create a new endpoint revision per product contract. Do not normalize paths/queries in ways that alter semantics and treat two distinct URLs as one. This lesson's example forbids credentials in URLs; supplementary auth secrets live separately in a secret store.

Verify, test, and replay APIs all cause outbound server calls. They must share egress controls with delivery. Having permission to edit a subscription does not grant permission to turn the server into an internal-network scanner.

[OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) discusses application and network-layer controls, redirect risks, and pinning connections to checked IPs. The illustrative design uses HTTPS, evaluates IPv4/IPv6, blocks loopback, private networks, link-local, and metadata addresses, and disables auto-redirects. Controls apply to retries and fallback addresses too, while keeping the proper hostname for TLS verification.

Safe DNS at registration does not prove a safe destination at delivery time. Audits record egress policy versions and decision outcomes, yet periodic reviews do not replace connection-time enforcement.

Rate-limit verifications, test sends, and replays per tenant, integration, and principal. Subscription quota checks must be atomic: counting then inserting in two separate transactions can be bypassed by concurrent requests. Synthetic test sends are still auditable actions.

## 6. Audit records: sufficient to reconstruct decisions

Use a versioned schema, stable action codes, and an allowlist of logged fields. Avoid serializing entire requests or entities.

| Field group | Example | Source |
| --- | --- | --- |
| Record | audit_id, schema_version, occurred_at | Server-generated |
| Subject | actor_type, actor_id, effective_subject_id | Verified authentication/authorization context |
| Target | tenant_id, subscription_id, integration_id | Object fetched within valid tenant |
| Decision | action, outcome, reason_code | Actual processing outcome |
| Version | before_revision, after_revision, authorization_epoch | Transactional state |
| Diff | changed_fields, before_summary, after_summary | Safe projection |
| Evidence | approval_id, verification_id, policy_version, grant_version | Verified sources |
| Links | request_id, command_id, trace_id, outbox_id | System-generated or normalized |

Example expanding scope from one to two stores, pending approval for the new scope:

~~~json
{
  "schema_version": 1,
  "audit_id": "aud-2041",
  "occurred_at": "2026-11-22T03:15:04Z",
  "tenant_id": "t-acme",
  "subscription_id": "sub-17",
  "integration_id": "integration-acc",
  "actor_type": "HUMAN",
  "actor_id": "user-42",
  "action": "SUBSCRIPTION_SCOPE_CHANGE_REQUESTED",
  "outcome": "COMMITTED",
  "reason_code": "REAPPROVAL_REQUIRED",
  "before_revision": 7,
  "after_revision": 8,
  "authorization_epoch": 4,
  "changed_fields": ["resource_scope", "state"],
  "before_summary": {
    "shops": ["shop-01"],
    "state": "ACTIVE"
  },
  "after_summary": {
    "shops": ["shop-01", "shop-02"],
    "state": "PENDING_APPROVAL"
  },
  "config_digest": "sha256:example-redacted",
  "invalidated_approval_id": "apr-91",
  "policy_version": "policy-12",
  "grant_version": 5,
  "request_id": "req-901",
  "command_id": "cmd-660"
}
~~~

`COMMITTED` here means the proposal and pending-approval state were persisted, not that the new scope was authorized to send. Per the lesson's halt-on-edit model, leaving `ACTIVE` simultaneously increments `authorization_epoch` to invalidate old send authority.

Unauthorized requests use outcome `DENIED` with a safe reason code; never create a `COMMITTED` record. Never expose tenant names or configurations the caller is not permitted to see in responses or audit views.

Never take client-declared `actor_id`, `approved_by`, or `tenant_id` as audit truth. Administrative actions on behalf of customers must preserve both the real actor, the represented principal, and a controlled reason reference. Automated jobs use specific service identities, job names, and run IDs, avoiding logging everything under a generic "system" actor.

### Avoid creating another data leak store

OWASP recommends logging sufficient time, origin, subject, and action while avoiding logging access tokens, keys, and sensitive data directly. Webhook audits should use controlled projections and separate read permissions. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Never log signing secrets, authorization headers, cookies, challenge tokens, or full invoice payloads. For endpoints, store ID, revision, and a redacted description. Exact historical configurations for investigation can reside in a more tightly protected historical store. Digests cannot reconstruct lost URLs; design both historical configuration retention and access control.

Bound lengths of reasons, User-Agents, and request IDs; use structured logging and safe encoding so newline characters cannot forge records. Source IPs must come from trusted proxies, not arbitrary headers. IPs and identifying metadata also need access control and appropriate retention limits.

## 7. Transactions for configuration, audit, and outbox

Editing configuration first and calling a remote logging service afterward can lose evidence if the logging call fails. Writing "success" before commit creates history for a change that later rolls back.

The illustrative model places these steps inside one database transaction:

~~~text
BEGIN
  check current permissions and related revision controls
  reserve idempotency key, verify fingerprint
  update subscription and related quota/state
  INSERT subscription_audit with outcome COMMITTED
  INSERT outbox_event linking audit_id and revision
  persist command idempotency outcome
COMMIT
~~~

The outbox relay forwards records to the monitoring store after commit. Relays may deliver duplicates, so receivers deduplicate by `audit_id` or `outbox_id`. When the relay is down, local data remains intact for forwarding.

In this model, failure to write mandatory audit inside the transaction rolls back the privilege-changing command. Outages in the remote monitoring store need not block commands once audit and outbox are durably persisted. Do not force every request to wait on a log service outside the database.

`DENIED`, conflicted, or rolled-back requests require an independent security event channel, because audit rows inside a rolled-back transaction disappear too. This channel must monitor log loss and resist spam. Never convert a rejected operation into success because logging failed. If a timeout leaves commit status unknown, look up `command_id` before concluding or retrying with a new command.

### Java pseudocode: changing an endpoint

This is application-layer pseudocode illustrating control ordering, not directly compilable code:

~~~java
ChangeResult changeEndpoint(AuthContext auth, ChangeEndpoint cmd) {
    TrustedActor actor = authentication.requireActor(auth);
    TenantId tenant = authorization.requireTenantContext(actor);
    EndpointProposal proposal = endpointPolicy.validateSyntax(cmd.endpoint());
    // Do not perform external HTTP/DNS calls inside the config transaction.

    return unitOfWork.inTransaction(() -> {
        Subscription current = subscriptions.lockByTenantAndId(
            tenant, cmd.subscriptionId());

        PolicySnapshot policy = authorization.lockAndRequireChange(
            actor, current); // Also checks the integration's sustaining grant.

        String fingerprint = fingerprints.ofCanonicalCommand(
            tenant, actor.id(), cmd.subscriptionId(), "CHANGE_ENDPOINT",
            proposal, cmd.expectedRevision());

        IdempotencyClaim claim = commands.claimOrRead(
            tenant, actor.id(), "CHANGE_ENDPOINT", cmd.idempotencyKey(),
            fingerprint); // Unique constraint; handles concurrent requests.
        claim.requireSameFingerprint();

        if (claim.completed()) {
            return claim.storedResult(); // Current permissions already checked.
        }

        current.requireRevision(cmd.expectedRevision());
        current.requireNotRevoked();
        SafeSnapshot before = auditProjection.of(current);

        current.proposeEndpoint(proposal); // New endpoint revision.
        current.invalidateVerificationAndApproval();
        current.moveToPendingVerification();
        current.incrementRevisionAndAuthorizationEpoch();
        subscriptions.save(current);

        AuditRecord record = audit.committedChange(
            actor, policy, claim.commandId(), before,
            auditProjection.of(current));
        auditRepository.insert(record);
        outboxRepository.insertForAudit(record);

        ChangeResult result = ChangeResult.from(current, record.id());
        commands.complete(claim, result);
        return result;
    });
}
~~~

The `lockAndRequireChange` contract must be real: grant-updating paths and subscription paths use the same locking strategy or version checks, preventing a gap where permissions are checked and the grant is revoked before commit. Lock acquisition ordering must be consistent to minimize deadlocks. If policy lives in an external service, an explicit versioning, lease, or revocation protocol is needed; a remote authorization check call does not form an atomic transaction with the local database.

Network endpoint verification runs asynchronously outside lock-holding transactions. When the result returns, the verification command re-locks the object and verifies endpoint revision, nonce, and expiration. Old endpoint results must not activate a new configuration.

Secret-store operations also do not automatically roll back with the database. During key rotation, prepare an immutable key reference first, commit the configuration referencing it alongside audit, and clean up unused keys if commit fails. Separate workflows are needed for key activation and destruction.

## 8. Idempotency and concurrency

Idempotency key namespaces must be explicit, for example:

~~~text
(tenant_id, actor_id, operation, idempotency_key)
~~~

A unique constraint ensures two concurrent requests cannot both own a key. Fingerprints include the target object, meaningful fields, and expected revision. Reusing a key while changing URL or scope must be rejected rather than returning old results for new content.

When returning a stored result, still authenticate and check current read permissions so configurations are not leaked after the caller loses access. Idempotency results in this example contain no secrets.

| Scenario | Desired effect | Trail |
| --- | --- | --- |
| Same key, same content, sent concurrently | One commit; the other gets the shared result or in-progress status | One change audit, linked retries |
| Same key, different content | Conflict, no further changes | Safe rejection record |
| Two keys, same expected revision | Only one change from that revision succeeds | One commit, one revision conflict |
| Two requests racing for last quota slot | Only one request secures the slot | Creation audit and quota denied |
| Retry after key expires | Per published API contract | Business uniqueness still protects where needed |

The API may use 409 for conflicts or 412 when `If-Match` fails, per contract. Partial changes must never be committed before returning an error.

Idempotency does not stop an authorized user from creating multiple subscriptions with different keys. If duplicate registrations for the same integration, endpoint, and scope make no sense, add a dedicated business uniqueness constraint. Quotas must cover subscriptions, pending proposals, challenges, and replays.

Multiple retry attempts may be logged for investigation, yet only one committed configuration-change record exists. Do not emit another "subscription created" event every time an idempotency result is re-read.

## 9. From audit to delivery and revocation

If the queue stores only `subscription_id` and workers look up the current URL, old events can be diverted to a destination never authorized for those events.

Jobs in this example reference:

~~~text
delivery_id, event_id, event_tenant_id
subscription_id, subscription_revision, authorization_epoch
endpoint_id, endpoint_revision, payload_profile_version
routing_decision_id or origin_command_id
~~~

Metadata contains no signing secrets. Historical configuration must suffice to build the exact payload and target, yet historical records must never authorize continuing sends once current permissions are revoked.

Before authorizing each attempt, verify the subscription is still `ACTIVE`, grant remains valid, tenant/scope match, `authorization_epoch` has not been superseded, and endpoint revision remains permitted. Narrowing permissions must not wait for old queues to drain. De-authorized jobs are marked `CANCELLED_AUTHORIZATION_CHANGED`, linked to the invalidating audit record.

### Race between check and send

A worker may read `ACTIVE`, then the subscription is revoked, and then HTTP is sent. A single status read does not solve the race. Define a serialization point between **send authorization** and **revocation**.

One design uses a coordinator or per-subscription lock to serialize issuing send permits and revocations. Permits bind to an epoch, are short-lived, cover a single attempt, and are enforced by workers per a deterministic protocol. Workers must not self-issue new permits when the coordinator is unreachable.

Permits issued prior to the revocation point may already be executing. Policy must define how to wait for completion, cancel, or report those attempts. Bytes already placed on the wire cannot be recalled.

The example's default commitment is "no new send attempts authorized after the effective revocation point", while reporting previously authorized in-flight attempts. If the API promises that upon return no sending attempts remain, coordinated draining and hung-worker handling are required; flipping one status column is insufficient.

### Replay is a new authorization

Knowing `event_id` is insufficient to replay. Check replay permissions, event tenant, scope, time range, endpoint, and current grant. Data predating subscription activation needs an explicit backfill policy rather than automatically riding on live-event permissions.

Replays have their own batch ID, reason, quota, and idempotency. Keep the business event ID and generate delivery/attempt metadata per integration contract so the receiver deduplicates properly. Never use test-send features as a shortcut to replay real payloads.

GitHub recommends subscribing only to needed events, using webhook secrets, HTTPS, and verifying certificates. These transport controls are helpful, yet applications must still govern permissions and subscription lifecycles. [GitHub: Best practices for using webhooks](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks).

## 10. Reviewing existing subscriptions

An endpoint returning 200 may still be receiving data beyond its authority. Reviews must reconcile actual state against authorization sources and accepted evidence.

Each run should have `audit_run_id`, snapshot time, policy version, and tenant scope. Use consistent snapshots or clear checkpoints to distinguish real drift from data mutating mid-scan.

1. List subscriptions with integration, grant, endpoint revision, and evidence.
2. Compute current entitlement from the authoritative permission source, including scope and payload profile.
3. Cross-check `ACTIVE` configurations against verification, approval, and config digest.
4. Reconcile revision chains against audits; look for admin APIs, scripts, or migrations missing history.
5. Inspect jobs/deliveries around URL changes, permission reductions, and revocations.
6. Generate findings with evidence, severity, owner, and remediation.
7. Before remediating, re-read permissions and revision to avoid acting on a stale snapshot.

| Finding | Evidence | Remediation direction |
| --- | --- | --- |
| ORPHANED_INTEGRATION | Integration deleted or grant revoked | Halt send authorizations per policy, review deliveries |
| SCOPE_EXCEEDS_GRANT | Events, stores, or data fields exceed entitlement | Narrow/suspend via audited command |
| APPROVAL_STALE | Config digest mismatches approval | Re-approve; block improper activation paths |
| ENDPOINT_PROOF_STALE | Verification mismatches revision or expired per policy | Re-verify via synthetic challenge |
| REVISION_HISTORY_GAP | Current state mismatches revision transition chain | Investigate update sources and audit completeness |
| DELIVERY_AFTER_REVOCATION | New permit issued after revocation point | Investigate races, permission caches, and replay paths |
| STALE_UNUSED_SUBSCRIPTION | No activity within policy-defined period | Request accountable owner confirmation |

Having no recent deliveries does not prove a subscription is unneeded: events may be rare. Endpoint timeouts do not prove the owner lost authority. Errors reading the permission service produce an indeterminate state; halting sends or retrying must follow policy rather than concluding all subscriptions are unauthorized.

Auto-suspend only when conditions and remediation authority are clear. Audit jobs have least privilege and must not bulk-call collected URLs. If testing connectivity, use protected egress and rate limits just like deliveries. Job remediation actions are separate commands with their own service identity and audit trail.

### Querying for mismatched approvals

Suppose PostgreSQL is used; subscriptions hold `security_config_digest`, approvals hold `approved_config_digest`, status, and `expires_at`. Approval IDs are unique within a tenant:

~~~sql
SELECT s.tenant_id,
       s.id AS subscription_id,
       s.revision,
       s.approval_id
FROM webhook_subscription s
LEFT JOIN webhook_approval a
       ON a.tenant_id = s.tenant_id
      AND a.id = s.approval_id
      AND a.subscription_id = s.id
WHERE s.state = 'ACTIVE'
  AND (
       a.id IS NULL
       OR a.status IS DISTINCT FROM 'APPROVED'
       OR a.approved_config_digest
             IS DISTINCT FROM s.security_config_digest
       OR (a.expires_at IS NOT NULL AND a.expires_at <= CURRENT_TIMESTAMP)
  );
~~~

This query only identifies candidates in the illustrative schema. It does not evaluate approver authority, grant version, endpoint proof, or policy changes. Supplement those checks when finalizing findings, ideally at the same snapshot. Never take the query output and bulk-disable subscriptions automatically.

Do not use `updated_at` matching the latest audit timestamp as proof of complete history. Clocks, concurrent transactions, and log-shipping delays can skew results. Linking by revision, command ID, and audit ID written in the same transaction is more reliable.

## 11. Protecting the audit history itself

Someone editing a subscription must not be able to erase their own change history. Separate audit write permissions from update/delete permissions, grant least privilege to application accounts, and consider replicating copies to a store with an independent administrative boundary.

Service-layer append-only enforcement does not stop privileged database/infrastructure accounts. Immutable storage, retention locks, or independent checkpoints can improve tamper detection and resistance. Hash chains are useful only when anchors and keys do not lie wholly within the same control boundary as the modified data; they do not provide absolute non-repudiation.

Define retention periods for audits, historical configurations, delivery metadata, backups, and exports per investigation needs and data policies. Do not retain all payloads forever by default. Synchronize clocks, store UTC, and use revisions so ordering does not depend solely on timestamps.

Audit view/export APIs must verify tenant, object, and specialized roles. Permission to edit webhooks does not implicitly grant permission to download the entire company's history. Viewing, exporting, or changing audit policies also requires trails; export files need restricted access and must not expose secrets.

Monitor outbox/ingest lag, schema errors, dropped logs, and pipeline health. Absence of audit events might mean no changes occurred, yet could also mean the pipeline stalled; separate health signals are needed to tell them apart.

## 12. Testing logic attack scenarios

Each test case must verify API responses, data state, audits, and side effects. Receiving 403 is insufficient if background jobs still send data.

| Scenario | How to test in test environment | Outcome to assert |
| --- | --- | --- |
| Cross-tenant edit | Account A calls B's subscription | No edit, no test send, no info leak of B |
| Mass assignment | Inject state=ACTIVE, approved_by, tenant_id | Privileged fields ignored, no silent activation |
| Approval bypass | Call activate before approval | No send permit; rejection reason logged |
| Policy-violating self-approval | Proposer self-approves | Server rejects; state unchanged |
| URL changed after approval | Approve revision 7, change endpoint in revision 8 | Old approval does not permit sending to new URL |
| Stale challenge | Complete challenge of prior endpoint revision | Does not verify current configuration |
| Filter-based expansion | Drop filter, use wildcard, or larger store set | Permissions checked semantically, not silently tenant-wide |
| Retry / quota race | Send concurrently with same and different idempotency keys | One effect on retry, quota not exceeded |
| Concurrent overwrite | Two updates with same expected revision | One commit; diff and revision audit accurate |
| Audit insert fails | Inject audit write failure inside transaction | Config, outbox, and command outcome roll back together |
| External log store down | Stop relay after local commit | Audit/outbox retained; redelivery creates no duplicate records |
| Revocation / send race | Pause worker at permit step then revoke | No new permit after effective boundary |
| Old-epoch job | Enqueue stale job after permission change | Job cancelled, does not auto-fetch current URL |
| Unauthorized replay | Pick another tenant or ungranted historical data | No unauthorized data-export batch created |
| SSRF via test/retry | Use internal endpoint or redirect in lab | Egress blocks verify, test, retry, and replay |
| Secret in audit | Place canary in secret/header then run commands | Canary never appears in logs, diffs, errors, or exports |
| Log injection | Put CR/LF in reason/name | One structured record, no forged lines |
| Cross-tenant audit read | Call list/get/export as another tenant | Protected history and configs cannot be read |

For concurrency cases, use barriers/latches to control ordering rather than adding sleeps and hoping races occur. Observe committed transactions, change audit records, outbox events, and send permits. Also test cases where the response is lost yet the transaction committed.

Network tests use endpoints and data controlled by the test team. Real payloads or third-party infrastructure are unnecessary to prove invariants.

## 13. Investigating a suspicious subscription

Suppose `sub-17` expanded from one store to the entire tenant and then requested a historical replay. The investigation chain should answer:

1. Which real actor sent the command, whom did they represent, and how were they authenticated?
2. Which revision/digest was proposed, which approval accepted it, and was stale evidence reused?
3. Which grant/policy was active at commit? Do current permissions allow continuing sends?
4. Which routing decisions, replay batches, send permits, and delivery attempts are involved?
5. Which events, time ranges, target objects, and payload profiles likely exited the system?
6. Which revocation/suspension commands halted further sends? How were queued and in-flight attempts handled?

Do not take 200 response counts as the complete scope of potentially leaked data. Preserve old history intact, record additional findings and remediation actions; never edit audits to sanitize outcomes.

Rotating signing secrets may be necessary when secrets are exposed, though it does not recall already-sent data or fix tenant/store authorization bugs. Remediation must target the root cause: authorization, state transitions, approval binding, races, or execution paths bypassing checks.

## 14. Design completion criteria

- For any `ACTIVE` subscription, pinpoint the exact grant, endpoint proof, approval, and configuration authorizing sends.
- For any sensitive change, pinpoint the real actor, before/after revisions, authorization decision, and audit committed alongside the data.
- For any delivery, trace back to the event, tenant, revision, endpoint, and attempt authorization basis.
- On URL changes, scope reductions, or revocations, clearly specify the fate of queued jobs and in-flight attempts.
- Under duplicate requests, concurrency, or logging pipeline failures, business data and history preserve published invariants.
- Audits, deliveries, and exports do not leak secrets or cross-tenant data.
- Review jobs produce evidence-backed findings and remediate through controlled commands.
