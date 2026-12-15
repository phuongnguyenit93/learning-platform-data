# Webhook approval in PAM

## 1. Objectives and scope

Webhook approval is a method of connecting a privileged access request to an external approval system using messages sent over HTTP. In a PAM workflow, the external system may be a service request portal, a change management platform, or an internal approval service. When an authorized person makes a decision, that system notifies PAM via a webhook so PAM can continue processing the request.

The goal of the integration is not merely flipping a state from "pending" to "approved." What matters is proving that the decision belongs to the right request, the right privilege revision, the right approver, and remains valid at privilege-issuance time.

After this lesson, learners will be able to:

- Distinguish webhook notifications, approval decisions, and privilege-granting actions.
- Design time-bounded request states, and handle duplicate and out-of-order events.
- Bind approvals to identity, resource, role, duration, and PAM policies.
- Design an authenticated webhook ingestion path with retry controls and audit evidence.
- Handle failures safely when the approval system, queues, or privilege issuer experience incidents.

This lesson sits in the **API and automation** chapter of the **Privileged Access Management** module. It focuses on approving administrative privileges, service account permissions, and access to sensitive infrastructure. API structures, codes, and timings below are design examples, not the interface of a specific product.

## 2. Webhooks do not create authority by themselves

Consider an on-call operations engineer needing to open an administrative session to a production database server for 30 minutes. The workflow may proceed as follows:

1. The engineer submits a JIT request to PAM, specifying resource, role, duration, and justification.
2. PAM stores a versioned immutable request and sends an approval proposal to the external system.
3. An authorized person logs into the external system, inspects the request scope, and makes a decision.
4. The external system sends an event to PAM's webhook endpoint.
5. PAM authenticates the event, verifies approver authority and current policy.
6. The privilege issuer creates a time-bounded entitlement or access session, then records the outcome.

Three concepts must be kept separate:

| Concept | Content | What it does not prove |
|---|---|---|
| Webhook message | An event from a trusted integration source | Does not automatically prove the person clicking approve has authority to approve the request |
| Approval decision | An authorized person agrees to a defined scope | Does not guarantee the resource or requester still qualifies for access |
| Grant outcome | PAM actually creates the privilege or opens the session | Does not imply privilege was used, session ended, or revocation succeeded |

A valid signature only indicates the message is authenticated under the agreed mechanism. If the signing account can arbitrarily fabricate an `approver_id` field, PAM still needs a clear trust model to know that field reflects an authenticated person who genuinely made the decision.

A suitable model is having PAM trust only pre-mapped approver identities received from a tightly governed approval service and checking approval authority against internal policy. A stricter model treats the webhook as a wake-up signal: PAM uses an authenticated API to fetch the decision directly from the approval source before accepting it. Re-reading reduces the risk of trusting tampered callback payloads, though it does not replace authorization checks and protecting the external system itself.

## 3. Approval flow architecture

```mermaid
sequenceDiagram
    participant U as Requester
    participant P as PAM API
    participant DB as Request and event store
    participant A as Approval system
    participant W as Webhook receiver
    participant E as Policy and grant issuer
    participant T as Target resource

    U->>P: JIT request with scope and TTL
    P->>DB: Store request and approval outbox
    P-->>U: request_id, PENDING_APPROVAL
    P->>A: Dispatch approval proposal from outbox
    A->>A: Authenticate approver, record decision
    A->>W: Webhook with event_id and signature
    W->>W: Authenticate source, enforce size limit
    W->>DB: Store durable inbox, deduplicate
    W-->>A: Acknowledge receipt
    E->>DB: Fetch pending event
    E->>E: Verify decision, policy, revision, TTL
    E->>DB: Save APPROVED and grant outbox
    E->>T: Issue privilege with grant_id and lifetime
    T-->>E: Issuance outcome
    E->>DB: Record ACTIVE or needs reconciliation
```

The receiver should do minimal work: transport and message authentication, minimal structural validation, then durable event storage. Business checks and privilege issuance can run asynchronously so they do not block on target resource response times.

If success is returned before durable persistence, a restart can lose the decision. If success is returned only after privilege issuance finishes, sender timeouts or retries can trigger duplicate processing and hold connections open too long. A durable inbox decouples these two concerns.

HTTP acknowledgment means only that PAM accepted the event per integration contract. Business state must be tracked via status APIs or a separate outcome channel.

## 4. Data model: what should an approval bind to?

A request should use a PAM-generated identifier rather than a hostname or ticket number as its unique key. Ticket numbers may be reused across multiple requests, while hostnames can change or collide across environments.

Example request record:

```json
{
  "request_id": "pamreq-2026-004281",
  "tenant_id": "tenant-acme",
  "revision": 3,
  "requester_id": "usr-1042",
  "subject_id": "usr-1042",
  "target_id": "asset-db-prod-17",
  "role_id": "role-db-maintenance-limited",
  "environment": "production",
  "requested_duration_seconds": 1800,
  "approval_deadline": "2026-11-27T03:15:00Z",
  "access_not_after": "2026-11-27T04:00:00Z",
  "ticket_id": "CHG-8421",
  "policy_version": "pam-policy-42",
  "scope_digest": "sha256:<digest-computed-by-PAM>",
  "status": "PENDING_APPROVAL"
}
```

Identities carry distinct meanings:

- `requester_id`: human or workload submitting the request.
- `subject_id`: principal that will receive the privilege, which may differ from requester if automation acts on someone's behalf.
- `target_id`: resource identifier from inventory, accompanied by PAM-verified tenant and environment.
- `role_id`: requested privilege set, preferring least privilege or JEA where applicable.
- `revision`: version of the content awaiting approval.
- `policy_version`: policy version used to explain and audit the decision.
- `scope_digest`: fingerprint binding approved content to a canonical representation defined by PAM.

Digests do not replace authentication and are not secrets. They are useful for detecting whether request content changed. Exactly which fields contribute to the digest, how strings, numbers, timestamps, and ordering are represented must be specified. Never compute it by arbitrary string concatenation or relying on arbitrary JSON key ordering.

Approvers must see at least the receiving principal, resource, environment, privileges, duration, usage deadline, and justification. Displaying only "Approve ticket CHG-8421?" lacks enough context for a meaningful decision.

If the resource changes, role increases, subject changes, or duration extends, PAM must create a new revision and invalidate approvals for old revisions per policy. Never keep the word "approved" and attach a new scope to it.

## 5. Webhook event contract

Example decision event:

```json
{
  "schema_version": "1",
  "event_id": "evt-approval-98731",
  "event_type": "approval.decision_recorded",
  "occurred_at": "2026-11-27T03:02:11Z",
  "tenant_id": "tenant-acme",
  "approval_id": "apr-33210",
  "request_id": "pamreq-2026-004281",
  "request_revision": 3,
  "scope_digest": "sha256:<digest-computed-by-PAM>",
  "decision": "APPROVE",
  "decision_id": "decision-6621",
  "approver": {
    "issuer": "approval-service-internal",
    "subject": "employee-204"
  },
  "correlation_id": "corr-78104"
}
```

Never put passwords, private keys, access tokens, vault secrets, or resource credentials in payloads. Webhooks carry decisions; credentials remain managed by PAM, vaults, and session-opening mechanisms.

Identifiers are not interchangeable:

| Field | Purpose |
|---|---|
| `event_id` | Identifies the same event being redelivered |
| `delivery_id` in headers, if present | Identifies each individual delivery attempt of an event |
| `decision_id` | Identifies one business decision in the approval source |
| `approval_id` | Maps external approval transaction to PAM request |
| `request_id` and `request_revision` | Binds decision to the exact request object and version |
| `correlation_id` | Connects operational trails; never used for authorization |

PAM must verify that `approval_id` belongs to the right request and tenant. Never trust a payload-asserted `tenant_id`; the authenticated integration identity must be authorized to send events for that tenant. If an integration spans multiple tenants, mapping configuration must explicitly state allowed scope.

Do not take `role` or `target` directly from callbacks and use them to grant access. The event worker must load the canonical scope stored on the request and compare revision/digest. This prevents callbacks from turning into arbitrary privilege-granting APIs.

## 6. Message authentication and replay protection

### 6.1. Transport and caller origin

Webhook endpoints require HTTPS, proper server certificate validation, and limits on rate, body size, and connections. mTLS or network restrictions can be added if infrastructure allows. IP allowlists are a supplementary layer; never use them as sole proof of an approval decision.

If using mTLS via a reverse proxy, certificate identity is trustworthy only when received over a protected proxy leg and the proxy strips externally injected identity headers. A header that looks like a client identity carries no authentication value by itself.

Never let a public URL containing only a request ID or "hard-to-guess" string become an approval mechanism. Notification links should direct users to a logged-in interface; decision actions require session controls, anti-CSRF protection, and authentication strength matching sensitivity.

### 6.2. HMAC signature example

A hypothetical contract uses these headers:

```text
X-PAM-Key-Id: approval-signing-2026-11
X-PAM-Timestamp: 1795748531
X-PAM-Event-Id: evt-approval-98731
X-PAM-Delivery-Id: delivery-0002
X-PAM-Signature: <HMAC-SHA256-encoded>
```

Both sides may agree on a signing string like:

```text
v1 + LF +
timestamp + LF +
event_id + LF +
delivery_id + LF +
POST + LF +
/integrations/approval/events + LF +
raw_body_bytes
```

This is only an illustrative contract. Specify the encoding of each segment, forbid invalid delimiter characters in headers, define signature format, and account for proxy routing. Use supported cryptographic libraries; never hand-roll HMAC algorithms.

The receiver executes in order:

1. Enforce size limits before reading oversized bodies.
2. Identify the integration and permitted keys from trusted configuration.
3. Validate header formats and timestamp against the configured window.
4. Compute the signature over exact raw bytes and agreed context.
5. Compare signatures using an appropriate constant-time function.
6. After authentication, parse JSON, validate schema, and cross-check header/body event IDs.
7. Store the event under the deduplication key in the inbox.

Never parse JSON and re-serialize it to verify a raw-body signature. Whitespace, Unicode escaping, or key ordering can change even when data looks equivalent.

Never use `key_id` as a file path or URL to dynamically fetch keys from a callback-supplied source. It is strictly a lookup key in the pre-configured key set for that integration. For asymmetric signatures, public key selection and accepted algorithms must likewise be pinned to trusted configuration, never letting payloads widen algorithms or key sources.

### 6.3. Freshness and replay are two separate issues

For example, a timestamp window of a few minutes limits reuse of an old delivery. Exact numbers depend on network latency and allowed clock skew, not a universal constant across all systems.

A valid timestamp does not stop the same event from being resent multiple times within that window. PAM still needs an inbox with a unique key, such as `(integration_id, tenant_id, event_id)`.

When retrying after a long period, the sender should keep the original event ID and business content, while generating a new timestamp, delivery ID, and transport signature per contract. `occurred_at` is when the business decision happened; the delivery timestamp is when that delivery attempt was sent. Never conflate the two to "refresh" an expired decision.

Retain deduplication records for at least the window during which replays/retries and reconciliation can occur. Request state controls and grant locks may still need to persist longer if business lifecycles require. Purging the inbox after one day must not allow an old approval to re-grant privileges on day two.

## 7. States and state transitions

A simple model:

```mermaid
stateDiagram-v2
    [*] --> PENDING_APPROVAL
    PENDING_APPROVAL --> APPROVED: Sufficient valid decisions
    PENDING_APPROVAL --> REJECTED: Valid rejection decision
    PENDING_APPROVAL --> EXPIRED: Approval wait expired
    PENDING_APPROVAL --> CANCELLED: Request cancelled
    APPROVED --> GRANTING: Recheck policy and lifetime
    APPROVED --> EXPIRED: No longer inside grant window
    APPROVED --> CANCELLED: Cancelled before granting
    GRANTING --> ACTIVE: Privilege issuance confirmed
    GRANTING --> RECONCILING: Outcome unknown
    GRANTING --> FAILED: Confirmed failure to grant
    RECONCILING --> ACTIVE: Reconciliation found privilege granted
    RECONCILING --> FAILED: Reconciliation confirmed not granted
    RECONCILING --> REVOKING: Found privilege needing revocation
    ACTIVE --> REVOKING: TTL expired or revocation requested
    REVOKING --> REVOKED: Revocation confirmed
```

States represent what PAM knows and has confirmed. Never mark `FAILED` merely because a grant-issuance call timed out: the target system may have created the privilege while the response was lost. `RECONCILING` lets the system reconcile by `grant_id` and handle privileges that may already exist.

Some transition rules:

| Event and current state | Desired outcome |
|---|---|
| Approval matching revision while pending and unexpired | Record decision; transition when policy conditions are met |
| Approval arrives after request expired | Record event, do not grant privilege |
| Old event for revision 2 while request is at revision 3 | Mark stale, do not apply to new revision |
| Duplicate approval after already ACTIVE | Do not create a second grant |
| Approval for a CANCELLED request | Do not resurrect request |
| Decision conflicting with finalized decision | Apply conflict rules, save evidence and alert |
| "Cancel approval" notice when privilege is already ACTIVE | Follow revocation workflow if contract and policy support it |

Do not pick a decision simply because a webhook arrived last. Network arrival order does not prove decision order at the source. If decision updates are allowed, require a sequence/version from the authoritative source or re-read canonical state via API. Where decisions are immutable, conflicting payloads must be quarantined for reconciliation.

Expiration must be checked inside the decision transaction and right before granting privileges. A slow background job updating `EXPIRED` states must not leave a gap for a late approval.

## 8. Verifying authority and dual control

An `APPROVE` event is usable only when all relevant conditions hold:

- Integration is authorized to send that decision type for the tenant and approval source under evaluation.
- Approver identity maps by a stable issuer/subject pair, not merely display name or email.
- Approver holds a role allowed by policy for this resource and privilege type.
- Requester did not self-approve if workflow forbids self-approval.
- Approver satisfies authentication strength required by workflow; authentication level data must come from a trusted source.
- Request, revision, scope digest, and approval ID match canonical records.
- Decision and grant window remain valid.
- No current condition requires denial or re-approval.

With dual control, two callbacks do not inherently mean two independent approvers. Store decisions per canonical principal and ensure the two people satisfy separation-of-duties conditions.

For example, policy requires one person from database operations and one from change control. One individual belonging to both groups still fails the "two independent people" rule. When two webhooks arrive concurrently, transactions and unique constraints on decisions must prevent one person from being counted twice or two workers from creating two grants.

If an approver's permissions or group memberships change, policy must be clear: accept authority at decision time, require authority still held at grant time, or require re-approval. For sensitive access, re-checking before granting is often a necessary safeguard. Store enough context so audits show which policy applied.

Never turn a webhook outage into an automatic approval bypass. Break-glass is a separate flow with distinct scope, lifetime, accountability, and monitoring; never an "if API fails, auto-approve" branch.

## 9. Timestamps in JIT

At minimum distinguish:

| Timestamp | Meaning |
|---|---|
| Approval deadline | Cutoff for accepting decisions on the request |
| Grant deadline | Cutoff for PAM to begin issuing privilege from the approval |
| Access not before / not after | Window during which the principal is permitted access |
| Requested duration | Maximum privilege duration requested by user |
| Grant TTL | Actual duration applied to entitlement or session |
| Delivery freshness | Required recency of a webhook delivery |

For example, a request is approved at 03:02 UTC, grant may start at 03:05 UTC, and the access window ends at 04:00 UTC. With a 30-minute duration, the actual end time must compute from published rules, such as:

```text
effective_start = timestamp PAM confirms activation
effective_end = min(
    effective_start + requested_duration,
    request.access_not_after,
    duration_limit_per_policy
)
```

If insufficient useful time remains or the grant deadline has passed, reject issuance or require re-approval per policy. Never let retries reset TTL back to 30 minutes on each processing attempt.

A time-bounded approval does not guarantee target-system permissions expire. PAM must configure TTLs where supported, schedule revocation, reconcile, and alert on overdue privileges. If a resource supports only long-lived permissions, compensating controls and appropriate risk bounds are needed before integration.

## 10. Durable processing: inbox, transaction, and outbox

### 10.1. Receiver

The pseudocode below illustrates the idea, not complete production code:

```text
receiveApprovalWebhook(httpRequest):
    raw = readBodyWithinLimit(httpRequest)
    integration = authenticateAndVerifySignature(httpRequest, raw)
    event = parseAndValidateSchema(raw)

    require integration.allowsTenant(event.tenant_id)
    require headerEventId(httpRequest) == event.event_id

    payloadHash = sha256(raw)

    begin transaction
        existing = findInbox(integration.id, event.tenant_id, event.event_id)

        if existing exists:
            require existing.payload_hash == payloadHash
            commit
            return accepted_duplicate

        insertInbox(
            integration_id = integration.id,
            tenant_id = event.tenant_id,
            event_id = event.event_id,
            payload_hash = payloadHash,
            authenticated_event = event,
            state = RECEIVED
        )
    commit

    return accepted_durable
```

Database unique constraints remain necessary even when code checks `existing`. Two deliveries can run concurrently and both observe "not found." The receiver must handle unique violation errors by reading the existing record and comparing data.

If the same event ID arrives with a different payload, do not overwrite the old record. This may be a sender bug or a security anomaly. Retain trails of rejected deliveries, limit sensitive log data, and alert per severity.

This contract assumes an event's body stays identical upon redelivery. If the source mutates transport metadata inside the body, design a principled comparison fingerprint; never arbitrarily ignore differing fields at the receiver.

### 10.2. Business processing worker

```text
processInboxEvent(inboxId):
    begin transaction
        inbox = lockInbox(inboxId)
        if inbox.state is terminal:
            commit
            return

        request = lockRequest(inbox.tenant_id, inbox.event.request_id)

        validateApprovalMapping(inbox.integration_id, request, inbox.event)
        validateRevisionAndDigest(request, inbox.event)
        validateDeadlineUsingTrustedClock(request)
        validateApproverAuthority(request, inbox.event)
        recordDecisionIdempotently(request, inbox.event)

        if request is pending and approvalPolicySatisfied(request):
            setRequestApproved(request)
            insertGrantOutboxIfAbsent(
                grant_id = stableGrantId(request.id, request.revision),
                request_id = request.id,
                revision = request.revision
            )

        markInboxProcessed(inbox)
    commit
```

Real code must distinguish permanent errors, retryable errors, and business-rejected events. For example, a missing request might stem from wrong tenant or bad mapping, or from unfinished synchronization in a specific architecture. Classification must follow contract, with bounded retries and retention; never loop indefinitely.

External system calls should not hold long database locks. If decisions must be re-read from the source, the worker can take a snapshot, call outside the transaction, then open a transaction to lock and confirm revision/state still match before accepting.

### 10.3. Issuing privileges from the outbox

The privilege issuer receives a deterministic `grant_id` for the request/revision and uses it as an idempotency key when the target system supports it. If the target API lacks that feature, inspect target state and store entitlement mappings to avoid duplicate grants.

Before granting, the issuer reloads the request and verifies status, expiration, and current policy conditions. An approval valid yesterday does not guarantee the user's account was not locked today.

"Exactly once" cannot be guaranteed for every external effect solely via an inbox unique constraint. The inbox deduplicates events; the outbox ensures pending work is not forgotten after commit; idempotency and reconciliation at the target control real effects.

Also handle races between granting and cancellation: if cancellation occurs while a grant is being created, flag a revocation request and execute compensation after determining the outcome. If the resource supports fencing/versioning, use it to reject stale commands. Never report full cancellation success while target privileges are not confirmed removed.

## 11. Retries, response codes, and error operations

HTTP contracts must be agreed upon by both sides. A common design:

| Situation | Example response and handling |
|---|---|
| Invalid signature or unauthenticated integration | Reject; do not record as trusted event |
| Invalid payload schema or oversized | Sender error; require fixing contract or data |
| Durable inbox storage succeeded | Return acceptance; process business logic asynchronously |
| Duplicate delivery, body matches prior receipt | Return success; do not repeat business effect |
| Same event ID with different body | Reject conflict, alert, and preserve trail |
| Inbox store temporarily unwritable | Temporary error so sender retries |
| Rate limit | Respond per contract, with retry guidance if supported |
| Valid event yet request already expired | Record business rejection outcome; do not ask sender to retry forever |

200, 202, or 204 can be used for different receipt meanings per contract. Never assume every system retries the exact same status groups. Check the actual retry configuration, timeouts, and event delivery lifetimes of the integrated source.

Retries should use exponential backoff, jitter, maximum attempt or duration limits, then move to a dead-letter or investigation queue. One failing event must not block all other requests.

When replaying from dead-letter, keep the original event ID and decision content; only transport metadata updates per contract. PAM re-checks current state, revision, and deadlines. Operators must never replay by editing expiration dates or changing event IDs to bypass deduplication.

If the approval system loses the response despite PAM saving to the inbox, retries are normal. Design for them upfront—neither treat every duplicate as an attack nor stay silent on duplicates with conflicting payloads.

## 12. Revocation, credentials, and session management

Approval ends the request phase, not PAM's responsibility.

For opening administrative sessions, access may need to traverse a broker/proxy to enforce session duration, command restrictions, and recording or logging per policy. Entitlement expiration does not always mean open sessions automatically close; explicitly define session termination mechanisms.

For retrieving vault credentials, approval should bind secret type, usage mode, checkout duration, and permitted recipient. Never return secrets in callbacks or attach credentials to approval emails. If a credential was disclosed to a user, revoking the entitlement may be insufficient; consider rotating the credential after use or incident.

For service accounts, the subject is a workload and the requester may be a pipeline or operator. Webhook approvals still must bind to workload identity, environment, task, and resource scope. Avoid using one approval to issue shared credentials for all pipelines.

An approval-revocation event takes effect only if the source is authorized to emit that event type and policy defines its impact. When privileges are active, PAM must create a revocation task, track outcomes, and alert if removal fails. Never simply update an internal database to `REVOKED` and ignore target systems.

## 13. Audit evidence and observability

A useful evidence chain answers:

- Who requested, for which subject, and why?
- What scope was displayed and approved?
- Under which policy did the approver hold authority?
- Which integration sent the event, using which key, and did authentication succeed?
- When did PAM accept or reject the decision?
- Which grant was created, with what lifetime, and how did the target confirm?
- Have privileges and sessions ended; did credentials need rotation and were they rotated?

Link request ID, revision, approval ID, decision ID, event ID, delivery ID, grant ID, session ID if any, along with receipt and processing timestamps. Store policy version, validation results, and scope digest. To prove what content was approved, retain an access-controlled snapshot; a digest alone does not reveal original content.

Audit logs must be protected against unauthorized alteration and have proper retention policies. Do not call logs "immutable" if ordinary operations accounts can still edit data. Limit justification contents that might contain sensitive details; never log secrets, `Authorization` headers, or signing keys.

Metrics to monitor include:

| Metric | Operational question |
|---|---|
| Authentication/signature failure rate | Are key rotation, clock skew, or source configuration misbehaving? |
| Latency from decision to inbox and to grant | Are users waiting in transport, queues, or target systems? |
| Valid duplicates vs. payload conflicts | Normal retries or broken event contract? |
| Stale revision and expired decision counts | Are time windows and request edits appropriate? |
| Max age of unprocessed inbox/outbox items | Is work stuck or are workers down? |
| Grants reconciling or overdue for revocation | Are privileges persisting unexpectedly? |

Aggregate metrics should avoid high-cardinality labels like request IDs or user IDs. Granular identifiers belong in access-controlled logs and traces.

## 14. Practical scenario and verification criteria

### 14.1. Database administration request

In a test environment, create a request for user A to open a restricted maintenance session to resource DB-17 for 30 minutes. Users B and C are two independent approvers per policy; A cannot self-approve.

Prepare mock approval sources and target resources. Use dedicated test signing keys; do not connect production credentials. Pre-define approval deadline, grant deadline, access window, and session termination mechanism.

Execute in order:

1. Create request and verify the scope snapshot seen by B/C.
2. Send B's decision; request stays pending if policy requires two people.
3. Resend the same event B multiple times and concurrently; valid approver count stays one.
4. Send C's decision; verify only one grant ID exists.
5. Drop the response from the privilege-granting API after the target created the entitlement.
6. Verify PAM moves to reconciliation, finds the grant, and does not create a second privilege.
7. At TTL, verify entitlement and session are revoked per policy.
8. Assemble the audit trail from request to revocation and confirm no secrets exist in payloads/logs.

### 14.2. Failure test matrix

| Test case | Observed outcome required |
|---|---|
| Flip one body byte while keeping signature | Not accepted as a valid event |
| Use another tenant's key | Not applied to target tenant's request |
| Replay same event within timestamp window | One logical inbox record, no extra grant |
| Replay decision after access deadline | Does not restore deadline or grant privilege |
| Two people send callbacks simultaneously | Finalized only once and creates one grant outbox entry |
| One person sends two event IDs to double-count votes | Not counted as two independent approvers |
| Callback for old revision after elevating role | Old approval not used |
| `APPROVE` arrives after `CANCELLED` or `REJECTED` | Does not automatically reopen request |
| Receiver loses connection before commit | Source retries and event is safely received |
| Receiver committed yet response lost | Duplicate delivery acknowledged, no repeated effect |
| Privilege issuance times out yet target granted | Reconciled by grant ID, not falsely concluded ungranted |
| Revocation fails | Retried, alerted, and state reflects privilege not confirmed removed |
| Dead-letter replayed when request expired | Replay trail preserved, deadline not bypassed |
| Signing key undergoing rotation | Keys in overlap window handled per config, revoked key denied |

Do not check only HTTP success codes. Check actual grant count, target resource state, TTL, active sessions, and the evidence chain.

## 15. Design flaws to recognize

**Granting privileges immediately upon seeing the string `APPROVE`.** This skips event origin, approver authority, revision, and current conditions. The receiver must authenticate and record; business decisions must be evaluated against canonical data.

**Using ticket ID as sufficient proof to grant access.** Tickets are workflow links, not precise representations of role, target, subject, and time. Bind to specific request scopes.

**Deduplicating only in process memory.** Caches vanish on restart and desynchronize across instances. Durable unique constraints alongside business state form the foundation.

**Letting retries create new IDs and reset TTL.** This turns network errors into privilege extension. Keep deterministic idempotency keys for grant effects and compute lifetimes from approved business rules.

**Trusting approver email in JSON without an authority model.** An integration's signature does not turn arbitrary emails into authorized principals. Stable identity mapping and approval-role verification are distinct steps.

**Placing secrets in callbacks or approval URLs.** Data can pass through logs, proxies, or diagnostic tools. Approvals carry decisions; vaults and session brokers handle credentials in controlled flows.

**Marking revoked only inside PAM.** Privileges may persist on targets or inside open sessions. Confirm termination only with sufficient evidence per resource mechanism and policy.

**Auto-approving when external services experience outages.** Integration failures must yield clear pending, failed, or reconciling states. If emergency access is needed, route through a dedicated break-glass process.

## 16. Practical conclusion

Reliable webhook approvals connect an authorized person's decision to the exact PAM request revision, then translate it into minimal, time-bounded, revocable privileges. Protections must work together: source authentication, approver verification, scope binding, durable inbox/outbox, idempotency at privilege issuance, and reconciliation of actual state.

The completion criterion for an integration flow is that privileges are granted and terminated under proper conditions, with evidence explaining the entire process. A valid callback or HTTP success response is only one link in that chain.
