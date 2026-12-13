# Webhook endpoint ownership — Management rights and control over webhook destinations

> This lesson belongs to the **Webhooks** chapter of the **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY** module. The focus is on protecting endpoint registration, verification, modification, and usage rights so that data or business actions are not diverted to a recipient outside the authorized scope.

## 1. Endpoint ownership is more than owning a URL

A platform allows customers to register a URL to receive payment notifications. If it simply stores the URL and starts sending, someone could register a destination they control for another tenant, change the URL of an already approved endpoint, or leverage the verification feature to access the internal network.

**Webhook endpoint ownership** is the set of relationships that must be proven and maintained among the endpoint, the tenant, the authorized manager, the party controlling the destination, and the authorized data scope.

The word "ownership" in this lesson describes control and relationships recognized by the system. It does not by itself confirm legal ownership of a domain name.

Four questions need to be separated:

| Question | Example | What cannot be inferred |
|---|---|---|
| Which tenant in the system does the endpoint belong to? | `EP-21` belongs to `shop-a` | Anyone who knows the endpoint ID has permission to edit it |
| Who is allowed to manage the endpoint? | An actor authorized to configure integrations for `shop-a` | The actor is allowed to export every type of tenant data |
| Who controls the destination? | The administrator who configured the receiver to complete verification proof | The recipient has the right to receive data of another tenant |
| What is the endpoint allowed to receive? | Only approved payment events | All events or sensitive data may be sent |

Someone who controls `attacker.example` can prove they control that destination. That proof does not give them the right to register it to receive events from `shop-b`.

Conversely, an administrator of `shop-a` with permission to configure integrations can still enter the wrong URL. Administrative authorization and proof of destination control address two different risks.

## 2. Object model and invariants

An endpoint should be a business resource with its own identifier and history, not just a URL string sitting in a shared configuration table.

```text
Endpoint identity
  endpointId
  tenantId
  createdBy
  lifecycleState

Endpoint configuration revision
  endpointId
  revision
  destinationUrl
  receiverAccountBinding
  verificationEvidence
  verifiedAt
  proofValidityPolicy
  approvedEventScopes
  approvalReferences
  signingKeyReference

Delivery
  deliveryId
  tenantId
  endpointId
  endpointRevision
  eventId
  subscriptionGrantRevision
  deliveryState
```

This is a conceptual model. A system may store the parts differently, but it must preserve equivalent relationships and permission boundaries.

### Invariants to protect

1. An endpoint's tenant cannot be arbitrarily changed by the client. Management operations must check permissions against the actual tenant and endpoint.
2. Verification evidence is bound to the exact endpoint, revision, and destination it checked.
3. Controlling a domain name or URL does not automatically grant permission to receive business data.
4. Only a configuration that satisfies verification, approval, and is still permitted for use may be authorized for sending.
5. A delivery must not automatically switch to a new URL merely because a worker loads the "latest configuration".
6. Revoking or suspending an endpoint must prevent new send authorizations in accordance with the defined contract.
7. Retries must not create an additional unauthorized business effect on the recipient side.
8. No registration or verification step may be used as an arbitrary HTTP sender into the internal network.

An unguessable endpoint ID does not replace authorization checks. A `verified=true` field from the client is not verification evidence either.

## 3. Endpoint management permissions and data reception permissions

### 3.1. Separating permissions by action

Permissions may differ across actions:

- Creating an endpoint for a tenant.
- Proposing a change to the URL or receiver account.
- Completing proof of destination control.
- Approving event types and the level of data to be sent.
- Activating, suspending, or revoking an endpoint.
- Rotating signing keys and requesting delivery retries.

An operations support user may view delivery status without being allowed to read secrets or change the destination. Someone allowed to edit the endpoint display name should not thereby be able to change a URL receiving financial data.

An activation decision can be expressed as:

```text
mayActivate = actorAuthorizedForTenantAndEndpoint
              AND destinationControlEvidenceValidForThisRevision
              AND recipientBindingValid
              AND requestedEventScopesApproved
              AND requiredIndependentApprovalSatisfied
              AND destinationAllowedByNetworkPolicy
```

Do not use a single condition such as "the endpoint creator is still logged in" to replace this entire decision.

### 3.2. BOLA and tenant changes

Illustrative API:

```text
PATCH /webhook-endpoints/{endpointId}
POST  /webhook-endpoints/{endpointId}/verification-requests
POST  /webhook-endpoints/{endpointId}/activation-requests
```

Every operation loads the endpoint within the authorized scope and checks permissions on that resource. Do not trust `tenantId` or `ownerId` in the request body to determine who has permission to edit.

If a client of `shop-b` submits an endpoint ID belonging to `shop-a`, the system must not allow changing the URL, verifying, rotating keys, or reading the delivery history of that endpoint.

Transferring an endpoint from one tenant to another, if supported, is a controlled handover workflow. It should not be a `PATCH tenantId` that preserves all existing approvals, keys, and pending data.

### 3.3. Shared endpoints are a valid case but require account binding

A SaaS platform may use the same host, or even the same URL, to receive webhooks for multiple customers. Therefore, a system should not assume by default that one domain or URL belongs to only one tenant system-wide.

Instead, it must identify which SaaS-side account or receiving route is linked to which tenant through a grounded process. Proof of controlling the SaaS provider's domain does not prove that the configuring user is authorized to receive data in a specific customer account.

The same logic applies when a single host contains multiple applications or multiple paths managed by different teams. Control over one part of a host does not automatically prove control over all paths on that host.

## 4. Destination verification: proving the right thing

### 4.1. Different types of evidence have different scopes

| Mechanism | What it can help prove | Limitation to note |
|---|---|---|
| Publishing a token via DNS according to a defined workflow | Ability to configure the relevant domain zone | Does not automatically prove administrative rights over individual paths or SaaS accounts |
| Configuring the receiver to return proof at a verification route | Ability to configure the corresponding receiver component | Must avoid endpoints that merely echo back incoming data |
| Account linking with the receiver provider | The recipient account and granted scope | Must bind the right tenant, destination, and permissions of that account |
| Proof via a trusted registered key | The party holding the key participates in confirming the binding | Must know who owns the key and what scope it was issued for |

No single mechanism replaces the actor's permissions on the sending platform and approval of the data scope.

### 4.2. Avoid confusing an HTTP response with proof of control

Sending a request and seeing an HTTP success only proves that a service answered. Sending a nonce and asking the service to return the exact same nonce can be satisfied by an echoing endpoint without any configuration action by the receiver administrator.

Such a handshake can be useful to check connectivity or execute an integration contract that is already grounded elsewhere. It should not by default be treated as strong proof that the registrant has permission to configure the destination.

If the threat model requires proving permission to configure the receiver, the workflow needs verifiable participation from the receiver's administrative boundary.

### 4.3. Example verification protocol with receiver-side configuration

An illustrative design may work as follows:

1. An authorized actor creates a pending revision for the endpoint and exact destination.
2. The platform generates a challenge ID and an unpredictable random nonce, storing them bound to the tenant, endpoint, revision, destination, purpose, and expiration.
3. The nonce is provided through the configuration channel to an authorized user. This user installs the nonce into the receiver's verification mode or onto a proof-publishing route defined by the contract.
4. The platform sends a check request carrying only the challenge ID and necessary non-sensitive information. **The nonce must not be sent in the check request**, whether in headers, query, or body.
5. The receiver returns proof containing the configured nonce. The platform matches it against the pending challenge, bound to the exact revision and checked destination.
6. The result is recorded under replay-prevention and expiration controls. Completing the proof does not automatically activate data reception rights.

This protocol requires the receiver to support the corresponding configuration mechanism; it is not a universal webhook standard or a requirement that can be applied as-is to every recipient.

If a separate publishing route is used, it must be proven that the route lies within the same administrative boundary being verified. For a multi-tenant host or SaaS, do not accept proof on a user-controlled path to certify another path belonging to another customer.

Verification requests must only be sent after necessary destination and permission checks. They must not carry real business payloads, production signing secrets, or customer data just to "test whether it can be received".

### 4.4. Challenges must have their own lifecycle

- Have a clear expiration, purpose, and scope.
- Not be reused for another endpoint or revision.
- Not log the raw nonce or return it to unauthorized users.
- Limit retry attempts and disallow cross-tenant verification.
- Not allow the client to set `verifiedAt`, `verifiedBy`, or a success state.
- When the destination changes, old proof must not automatically carry over to the new destination.

Verification evidence is security data. It needs sufficient references and history for auditing, but should not be turned into a permanent secret for all purposes.

## 5. Ownership verification does not replace network destination controls

An actor authorized to configure an endpoint must still not use the platform as a proxy to arbitrary network addresses. Connectivity tests and ownership verification must enforce the same destination policy as the real sending flow.

### 5.1. URL parsing and restrictions

A policy may require:

- HTTPS only, allowed ports, and a URL unambiguously parsed by the parser.
- No userinfo credentials in the URL; restrict secrets in query parameters and avoid exposing them in logs.
- No fragments or ambiguous representations outside the contract.
- Host matched by exact rules, not by checking whether the URL string contains an allowed domain name.
- Path and routing-relevant query parameters preserved strictly according to the verified configuration.

For example, a string of the form `https://trusted.example@other.example/hook` does not mean the target host is `trusted.example`. Similarly, `hooks.partner.example.other.example` does not belong to host `hooks.partner.example` just because that name appears at the beginning.

Do not truncate, decode, or normalize a URL one way at the validation step and use it another way when sending. If the contract only supports one representation, reject ambiguous forms instead of guessing.

### 5.2. DNS, redirects, and the actual destination

Checking the hostname at registration time is not enough. DNS can change between validation and connection time; redirects can also lead to an unapproved destination.

On every connection, ensure the actual resolved address complies with policy, blocking loopback, private networks, link-local, and other internal destinations outside the authorized scope. The policy must cover both IPv4, IPv6, and related representations, rather than merely blocking a few common strings.

A secure implementation needs to bind the validated resolution result to the actual connection while still verifying TLS for the right hostname. Resolving manually and then letting the HTTP client resolve independently again can leave a gap.

Redirects can be disabled by default for verification and delivery. If the business allows redirects, each target and ownership boundary must be checked against an explicit policy; do not forward data, tokens, or signatures elsewhere simply because the response asks for it.

Controlled egress layers can provide additional protection. Ownership evidence is not an exception for skipping network checks on subsequent deliveries.

### 5.3. Do not treat every IP change as a change of owner

Receiver infrastructure can legitimately change IPs. It is not always necessary to pin an IP permanently or re-verify ownership after every CDN change.

Separate:

- **Network safety:** is the current connection target within the allowed scope?
- **Receiver binding:** do the URL, account, and administrative boundary still match the certified configuration?
- **Evidence maintenance policy:** when is re-verification required due to configuration changes, account changes, expiration, or signs of takeover?

Valid TLS helps verify the channel to the hostname as designed. It does not prove the receiver is authorized to receive a specific tenant's data.

## 6. Endpoint lifecycle and configuration revisions

An illustrative lifecycle for a revision:

```mermaid
stateDiagram-v2
    [*] --> PENDING_VERIFICATION
    PENDING_VERIFICATION --> VERIFIED_PENDING_APPROVAL: Valid destination proof
    VERIFIED_PENDING_APPROVAL --> ACTIVE: Sufficient permissions and data approval
    ACTIVE --> SUSPENDED: Suspend send authorization
    SUSPENDED --> ACTIVE: Re-verify conditions met
    PENDING_VERIFICATION --> REVOKED: Cancel configuration
    VERIFIED_PENDING_APPROVAL --> REVOKED: Revoke
    ACTIVE --> REVOKED: Revoke
    SUSPENDED --> REVOKED: Revoke
    REVOKED --> [*]
```

The states carry business meaning:

- `PENDING_VERIFICATION`: must not receive real data yet; only policy-restricted checks may be performed.
- `VERIFIED_PENDING_APPROVAL`: proof of destination control exists, pending permissions and data scope approval.
- `ACTIVE`: eligible for send authorization within the approved scope.
- `SUSPENDED`: blocks new send authorizations, preserves history, and manages in-flight work.
- `REVOKED`: the revision is no longer used. Must not be automatically re-enabled by an old callback or retry.

A system may merge states if there is no separate approval step, but it must not collapse the required checks into a flag arbitrarily set by the client.

### 6.1. Changing the URL must create a new decision boundary

Example:

```text
EP-21 revision 4:
  https://receiver.example/hooks/payments/shop-a
  verified and approved

EP-21 revision 5:
  https://new-receiver.example/hooks/shop-a
  pending verification
```

Revision 5 must not inherit the verified state of revision 4. This must also be considered when changing the path, routing query parameters, receiver account, or recipient binding—not only when changing the hostname.

While the new revision is pending, the system may keep the old revision active or suspend the entire endpoint according to policy. The choice must be explicit. If the reason for the change is suspected compromise of the old destination, do not silently keep sending to it merely because it was once verified.

### 6.2. Avoiding races between verification and URL updates

Dangerous scenario:

```text
T1: Start verifying the URL of revision 4.
T2: Another request changes the URL to revision 5.
T3: The old verification result writes verified = true onto the current endpoint.
```

The result at T3 may only update if the challenge is still bound to the checked revision and destination. Use locking or conditional updates against the expected revision; do not update a generic flag that does not know which URL it certified.

Two users editing the same configuration must also not silently overwrite each other. A change that expands the data scope or changes the recipient requires separate authorization and approval commensurate with the impact.

## 7. Binding deliveries to the right recipient

### 7.1. Do not look up the latest URL and resend old data

Dangerous design:

```text
retryDelivery(delivery):
  endpoint = loadEndpoint(delivery.endpointId)
  send(endpoint.currentUrl, delivery.savedPayload)
```

If the URL has changed, data generated for an old revision may be sent to a new recipient without a corresponding authorization decision.

A delivery should record the endpoint revision and approval scope it relies on. The worker must verify that the revision is still permitted to receive deliveries, along with current revocation or suspension orders. Remembering an old approval must not be used to bypass a new revocation decision.

If pending deliveries need to be moved to a new revision, an authorized migration action is required that checks the recipient, event type, data scope, and replay conditions. Do not change the URL field in a queue and treat it as a technical detail with no business impact.

### 7.2. Checks at the send authorization point

Illustrative pseudocode:

```text
authorizeDelivery(deliveryId):
  BEGIN
  load and lock delivery, endpoint revision and relevant grant records
  verify delivery tenant matches endpoint and source event tenant
  verify recipient account binding and approved event scope
  verify configuration is active and ownership evidence remains valid
  verify current revocation / suspension policy
  verify this attempt follows delivery idempotency rules
  prepare the approved payload fields for that recipient
  record a send authorization for this specific attempt and revision
  write audit / dispatch work durably
  COMMIT

  send only to the authorized destination under the network policy
```

This is a conceptual algorithm, not syntax for a specific database engine. Revocation APIs, grant modification APIs, and workers must use corresponding synchronization mechanisms so that the effective boundary is meaningful.

Outgoing payloads must be constructed from the event and authorized data scope. Subscribing to an event type does not automatically allow sending the entire entity, internal fields, or information on related objects belonging to another tenant.

### 7.3. Revocation with an effective boundary and clear limits

A contract may commit that after a suspension command is committed at the authoritative control point, no further new attempts will be authorized. Attempts authorized prior to that point must be tracked and handled according to active policy.

The gap between internal authorization and HTTP transmission must be described honestly. Suspending an endpoint cannot recall data that has already reached the receiver. If blocking at the network boundary is required, corresponding mechanisms on the egress path and proof of enforcement must exist.

Do not report "fully revoked" merely because a configuration flag changed while workers still use stale caches or already-authorized requests are still in flight.

### 7.4. Retries and receiver-side effects

Webhooks may be redelivered. Delivery ID and event ID should be stable per contract so the receiver can detect duplicates; attempt ID serves to track individual tries.

Changing an endpoint revision or manually retrying should not accidentally turn the same event into a new business command at the receiver. If the receiver uses webhooks to create orders, post ledger entries, or issue refunds, it needs its own idempotency and state checks.

The sender cannot guarantee the receiver causes only one effect merely by storing one delivery row. A timeout may occur after the receiver has already processed the request.

## 8. Signing keys, secret viewing permissions, and recipient changes

A signing key helps the receiver verify the content source under the contract. It does not prove that the endpoint belongs to the tenant or that the actor is authorized to change the destination.

Keys should be managed by reference with clear scope, avoiding a single system-wide secret across all tenants and endpoints. Permission to edit a URL does not implicitly include permission to read the secret.

When changing the recipient or the receiving account boundary, re-evaluate key issuance. Do not automatically transfer the old receiver's secret to a new party or reuse one secret indefinitely just because the endpoint ID has not changed.

Rotating a key for the same authorized receiver may require a bounded overlap period. The contract must specify which key is used for which delivery and until when the receiver accepts the old key. Do not extend the transition indefinitely to avoid delivery errors.

A secret in a query URL may appear in logs, configuration history, or support tools. If it must be supported by a partner contract, protect storage, display, and logging accordingly; do not treat the URL as public data by default.

### Administrative handover

When changing tenant administrators or migrating an integration to a new provider, check specifically:

- Who still has permission to configure, activate, and replay.
- Whether receiver evidence and account bindings are still appropriate.
- Which secrets or tokens need to be revoked and reissued.
- How pending deliveries, in-flight deliveries, and stored data copies are handled.
- Which revision is still permitted to receive data during the transition.

Deleting a user account does not automatically prove that all integrations created by that user have been disabled. An endpoint is a resource with its own lifecycle and accountable owner.

## 9. The webhook receiver also needs ownership binding

This lesson focuses on the platform registering and sending to endpoints, but the same principles apply when your application is the receiver.

A shared multi-tenant webhook receiving endpoint must not trust `tenantId` in the body or query to record a payment for an arbitrary tenant. It must bind the authenticated source identity, provider account, integration configuration, and original business object.

Example:

```text
Verified provider source
  + provider account / integration binding
  + external payment reference
    -> internal payment
    -> authoritative tenant
```

Then compare the assertions in the payload against the authoritative binding. If they conflict, do not record it under a tenant chosen by the client.

A valid signature indicates that the content came from the party holding the key under the designed model. It does not by itself authorize applying an event from provider account A to an invoice belonging to tenant B.

If the URL contains a routing token, knowing the token may help look up the configuration, but it should not replace all source and authorization checks. Do not let users swap a token or integration ID in an administrative request to hijack another tenant's receiving route.

## 10. End-to-end scenario: changing the payment event recipient

### 10.1. Initial state

`shop-a` has endpoint `EP-21`, where revision 4 has been verified and approved to receive a subset of payment event fields. Two deliveries exist:

| Delivery | Revision | State |
|---|---:|---|
| `D-70` | 4 | Not yet authorized to send |
| `D-71` | 4 | Sent, timed out, unknown whether the receiver processed it |

The manager wants to switch to a different receiver provider.

### 10.2. Correct behavior

1. The API authenticates the actor and checks permissions on `EP-21` belonging to `shop-a`.
2. The new URL and receiver account are saved as pending revision 5. The verification status of revision 4 is not copied over.
3. Revision 5 goes through network destination checks, proof of destination control, and corresponding data scope approval.
4. A worker loading `D-70` does not automatically send to revision 5's URL. It uses the recorded binding and checks current policy for revision 4.
5. If `D-70` needs to be moved, an authorized migration command re-checks the recipient and payload and records handover history. This command does not silently alter the entire queue.
6. `D-71` has an unknown outcome at the old destination. The system does not by default shift it to the new destination and treat it as never having been sent. Reconciliation or an explicit replay workflow is needed, considering how the receiver uses the event to cause effects.
7. When retiring revision 4, the system revokes new send authorization rights, handles in-flight attempts, and manages keys according to handover policy.
8. Revision 5's evidence, permissions, and configuration are stored independently to explain where data went and based on which decision.

### 10.3. Attack variants

| Variant | Control that must block it |
|---|---|
| Actor of `shop-b` edits `EP-21` | Per-tenant and per-endpoint authorization |
| Actor allowed to edit endpoint label tries to change URL | Separate permissions for changing recipient and data scope |
| Sending `verified: true` in the body | Security state is updated only by the system from the verification workflow |
| Using revision 4's challenge to certify revision 5 | Challenge bound to destination, revision, and expiration |
| Picking a path belonging to another SaaS account on the same host | Checking account binding and actual administrative boundary |
| Changing URL after check but before worker sends | Delivery and send authorization bound to revision, conditional updates |
| Using an internal URL in the connectivity check step | Network policy applies even before the endpoint is activated |
| Changing URL then replaying all old deliveries | Authorized migration checking recipient and old attempt state |
| Revoked, yet worker uses stale cache | Validity check at send authorization point per committed contract |

If the same person has permission to configure and to approve the full scope under organizational policy, they may legitimately choose a new receiver they manage. The system must record that decision accurately; allowed behavior must not be confused with proving every actor has similar rights.

## 11. Maintaining ownership when accounts and infrastructure change

### 11.1. Domains or receivers can change control

A domain can expire, a SaaS account can be closed, or a receiving route can be reassigned. Proof obtained at registration time does not guarantee that the relationship remains true forever.

Maintenance policies may be based on evidence expiration, configuration changes, transfer notifications, anomalous signals, and data sensitivity. It must be defined when re-verification is required, when to suspend, and who is authorized to restore.

Do not claim a single fixed verification frequency fits all integrations. What matters is that the system has clear policies, an accountable owner, and defined behavior when re-verification fails.

An endpoint returning HTTP success after a long period of failures does not automatically prove the controlling owner is still the same party. If the suspension reason relates to takeover or account transfer, restoration requires re-evaluating relevant evidence.

### 11.2. Account lockouts and permission revocation

When a tenant is locked or an integration is revoked, that decision must be reflected in send authorization, not only in the management UI.

If an employee's permissions are revoked but the endpoint is a valid organizational integration, the system may keep the endpoint operating according to policy. If the endpoint relies on an expired personal delegation, it must be handled differently.

Clearly model whether an endpoint belongs to the organization, an integration account, or a personal delegation. Do not assume the creator's permissions and the endpoint's lifecycle are always identical.

### 11.3. Deleting an endpoint does not delete traceability obligations

Removing from the UI must not erase relationships among tenant, revision, delivery, and sent evidence. Sufficient data or markers must be retained according to retention and access policies to handle callbacks, investigations, and disputes.

Old messages must not recreate a revoked endpoint. Do not reuse identifiers in a way that causes old deliveries to point to a new recipient.

Data retained after deletion also requires access control. Retaining history does not mean letting every employee view old payloads and secrets.

## 12. Audit and metrics to help detect unauthorized redirection

### 12.1. Decisions requiring traceability

A change record should link:

- Tenant, endpoint ID, before and after revisions.
- Actor, authorization basis, and approver if applicable.
- Change type: URL, receiver account, event scope, key, or state.
- Checked destination, evidence type, and verification timestamp.
- Challenge ID, outcome, and failure reason; do not unnecessarily log raw nonces.
- Activation, suspension, revocation decisions, and effective timestamp.
- Affected deliveries or migrations and authorized attempts.

For deliveries, it is necessary to know the authorized destination and revision, not just the endpoint's current URL. If configuration has changed multiple times, a log line recording `endpointId` and looking up the latest configuration will not accurately reconstruct the past.

Write configuration changes and audit or durable outbox records in the appropriate transaction. Endpoint management permissions should not include permission to alter approval history or delete redirection trails.

### 12.2. Avoid turning logs into a data leak source

URLs may contain tokens or sensitive identifiers. Webhook payloads may contain personal data. Limit logged details, mask secrets, and use references when sufficient for investigation.

Error logs from receivers are also untrusted data: bound their length and do not render raw responses in the admin UI in a way that could execute content.

### 12.3. Meaningful metrics

What can be tracked:

- Number of recipient or event scope changes by actor and tenant.
- Number of active endpoints with evidence needing re-verification per policy.
- Number of challenges used on the wrong revision, expired, or replayed.
- Number of requests blocked by network destination policy, including during verification.
- Number of pending deliveries for suspended or revoked revisions.
- Number of attempts erroneously authorized after a published stop boundary.
- Number of replays or migrations and reconciliation results prior to transfer.

A high delivery success rate does not prove data reached the right recipient. Ownership and authorized scope require separate verification.

## 13. Test matrix for permissions, evidence, and races

The following scenarios are suggested tests when building a system, not a report of tests already run in this document.

| Scenario | Outcome to verify |
|---|---|
| Actor edits another tenant's endpoint | Rejected across all management, verification, key rotation, and replay paths |
| Actor only allowed to view status | Cannot change URL, read secrets, or activate |
| Client submits verified state | Not accepted in place of system evidence |
| Challenge with right nonce but wrong endpoint or revision | Does not certify another configuration |
| Used or expired challenge | Does not re-trigger verification approval |
| Receiver merely echoes the request | Not treated as proof of configuration rights if it does not satisfy the chosen protocol |
| Two paths belonging to two accounts on the same host | Do not infer permission to receive on one path from control of another |
| Two tenants using the same SaaS provider | Supports valid linking without mixing accounts, secrets, or data |
| URL with userinfo or host tricking string checks | Parser and destination policy identify the true target host |
| Redirect to another destination | Does not automatically forward data or evidence to an unauthorized place |
| DNS changes to an internal destination | Actual connection is blocked by policy, not only checked at registration |
| IPv6 or unusual IP representations | Network policy covers all forms supported by the client |
| Editing URL while old challenge is in progress | Old result does not mark the new revision as verified |
| Two users edit event scope concurrently | No silent overwrite or unintended expansion of data reception rights |
| Retry after URL change | Does not automatically use the new recipient for a delivery bound to an old revision |
| Suspension racing with send-authorizing worker | Outcome matches the published effective order |
| Attempt authorized before revocation | Tracked per contract; does not promise recalling already-sent data |
| Migration encountering delivery with unknown outcome | Does not by default resend as if the old destination never processed it |
| Key rotation or receiver transfer | Does not leak or automatically grant the old recipient's secret to the new party |
| Old message arriving after endpoint deletion | Does not resurrect the endpoint or point to a different recipient |
| Incoming webhook with valid signature but bound to wrong tenant | Does not apply event to an object arbitrarily chosen by the payload |

Concurrency tests need active ordering control—for example, pausing the verification process after reading the revision, changing the URL, and then letting the old result write back; or holding a worker before the authorization point, revoking the endpoint, and then letting the worker continue.

For networking, use mock receivers and a controlled test environment to create redirects, resolution changes, and slow responses. Do not try sending real customer data or probing real internal systems to test a policy.

The outcomes to evaluate are the actual recipient, tenant, revision, and data scope authorized—not merely the HTTP status or whether the verification button turned green.

## 14. Designs that commonly get ownership wrong

- **Storing a URL and a perpetual `verified` flag:** unknown which configuration the evidence certified.
- **Trusting anyone who knows the endpoint ID:** bypasses object-level and tenant-level authorization.
- **Treating label-edit permission as recipient-change permission:** opens a path to divert data outside the granted scope.
- **Treating HTTP success or nonce echo as sufficient proof for every model:** confuses responsiveness with permission to configure the destination.
- **Treating domain control as control over every account and path:** fails with multi-admin infrastructure or multi-tenant SaaS.
- **Verifying first by requesting any URL and checking network safety afterward:** the verification step itself becomes an out-of-scope access agent.
- **Automatically using the latest URL on retry:** sends old data to a recipient not authorized for that delivery.
- **Carrying over old approvals and secrets to a new recipient:** ignores transfer boundaries.
- **Revoking only in the UI:** workers and queues can still authorize sending.
- **Trusting a webhook signature in place of account and tenant binding:** authenticates the source but applies the event to the wrong subject.
- **Deleting history when deleting an endpoint:** leaves no basis to determine where data went.

## 15. Self-assessment questions

1. How does your system separate endpoint management rights, proof of receiver control, and data reception authorization?
2. Is evidence bound to a domain, path, SaaS account, or the entire configuration revision? Does it generalize beyond what was proven?
3. If the URL changes during verification or retry, what prevents data from being diverted to the new destination outside an authorized decision?
4. Does the connectivity check step share the same network destination, redirect, and data restrictions as the real sending flow?
5. At which send-authorization point does suspension or revocation take effect? How are already-authorized attempts managed?
6. Do multi-tenant shared endpoints have independent account bindings and secrets, or an equivalent model that protects each tenant's rights?
7. For incoming webhooks, do you determine the tenant from an authoritative binding or from a self-declared field sent by the caller?

A properly managed endpoint needs a clear chain of links from tenant, actor, and data permissions to receiver, revision, and each send authorization. Ownership must be maintained throughout the lifecycle, including across administrator changes, destination changes, retries, or integration revocations.
