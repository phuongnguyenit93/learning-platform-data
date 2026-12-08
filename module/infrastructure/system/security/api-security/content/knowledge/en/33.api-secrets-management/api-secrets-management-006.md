# Break-Glass Access with Approval and Auditing

Break-glass is an emergency access procedure used when normal operational mechanisms are insufficient to restore a service or handle a critical incident. In APIs and secret management systems, this access can allow an operator to read a secret, rotate credentials, edit policies, or perform administrative actions that are locked under normal conditions.

Because emergency privileges carry high impact, they must be governed as a special process: requiring justification, independent approval, minimal scope, short lifetime, strong authentication, immutable auditing, and revocation upon completion. Break-glass is not a shared admin API key or a permanently privileged account kept around just in case.

The goal is ensuring operations teams can recover systems in true emergencies while keeping every use of elevated privileges accountable, investigable, and revocable.

## 1. When Is Break-Glass Needed?

Normal workflows can become unavailable or too slow in certain situations:

- The primary identity provider or authorization system experiences an outage preventing operators from logging in via standard flows.
- A production secret is exposed and requires immediate revocation/rotation, yet normal secret administrators are unreachable.
- An IAM or policy misconfiguration inadvertently blocks service recovery permissions.
- A critical security dependency fails and requires controlled recovery actions.
- Incident response must isolate credentials, revoke API keys, or disable a compromised integration.
- A production service is down and only a privileged administrative action can restore it.

Do not use break-glass for convenience, such as forgetting to request access in advance, bypassing normal change processes, wanting to view data for ad-hoc debugging, or avoiding approval waits for non-urgent tasks.

### 1.1. Defining Activation Conditions

Organizations must define objective criteria, such as severity level, impact scope, outage duration, risk of data loss, or active credential exploitation. Requesters should not unilaterally decide that a situation qualifies as an emergency.

Example matrix:

| Scenario | Is Break-Glass Appropriate? | Conditions |
|---|---|---|
| Severe production outage, standard access paths broken | Yes | Valid incident ID, scoped actions, and independent approver |
| Production secret confirmed exposed | Yes | Prioritize revoke/rotate; restrict to affected secret and service |
| Operator needs to view a secret for routine debugging | No | Use read-only/JIT access via standard process |
| Desire to deploy an after-hours change | Not automatically | Use change process; invoke break-glass only if an actual incident exists |
| IdP outage blocking recovery operations | Possibly | Use independent emergency identity, strong MFA, and fallback audit |
| No ticket or clear justification | No | Require creating an incident record first, barring explicitly defined exceptions |

## 2. Design Principles for Emergency Privileges

A break-glass design should follow these principles:

1. **Least privilege:** grant only the exact permissions needed for the incident, never blanket full access by default.
2. **Just-in-time:** permissions are granted only when needed and expire automatically after a short window.
3. **Independent approval:** requesters cannot approve their own requests.
4. **Strong authentication:** verify identity with phishing-resistant MFA or an equivalent mechanism.
5. **Separation of duties:** requester, approver, and post-incident reviewer occupy distinct roles when feasible.
6. **Auditable:** every significant step is logged in a system independent of the resources being recovered.
7. **Revocable:** resulting grants, sessions, tokens, and credentials can be revoked immediately.
8. **Tested:** procedures are drilled regularly so they do not become paper-only documentation.

Never allow an emergency account to bypass all authentication, network controls, or auditing. If the primary identity system is down, emergency identities must have independent verification protected to an equivalent or higher standard.

## 3. Separating Emergency Identities from Regular Accounts

An emergency identity is an identity pre-provisioned specifically for extraordinary situations. It can be a dedicated operator account, an emergency workload identity, or access mediated through privileged access management (PAM).

Key requirements:

- No shared admin accounts across multiple people.
- Each person receives a distinct emergency identity or actions remain attributable to a specific individual.
- No static passwords/secrets shared in chat, email, or internal docs.
- Credentials stored in an access-controlled, rotated vault/PAM.
- MFA should be independent of the failing factor where possible; prefer hardware security keys/passkeys or phishing-resistant methods.
- Emergency identity privileges remain locked or inactive under normal conditions, activated solely via workflow.
- Procedures exist to revoke and replace credentials upon suspected exposure.

Never embed emergency credentials in source code, shared CI variables, container images, ops scripts, or config files on personal machines. Putting an admin API key into a vault does not make it safe if that key carries permanent privileges and any operator can read it.

### 3.1. Never Share One Secret Across a Team

If multiple people know the same password or API key, audit logs only show the credential was used—not who acted. Every activation must tie to an authenticated principal and a specific incident.

If infrastructure strictly requires a shared fallback credential at the infrastructure layer, only a PAM or broker may access it; end users must never view the raw secret. The broker must record the requester, approval, session, executed commands or API operations, and termination timestamp.

## 4. Request and Approval Workflow

Break-glass should be an explicit stateful workflow rather than a simplistic `POST /admin/unlock` endpoint.

Minimum request information:

- Requester and authenticated identity.
- Incident/ticket ID and severity level.
- Specific reason and impact if not executed.
- Affected service, tenant, environment, and secret/resource.
- Permissions/actions requested.
- Desired duration and expiration time.
- Mitigations and revocation plan.
- Required independent approver or quorum.

Example states:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> REJECTED: Approver denies
    REQUESTED --> APPROVED: Independent approval
    APPROVED --> ACTIVE: Strong authentication + grant
    ACTIVE --> EXPIRED: TTL reached
    ACTIVE --> REVOKED: Manual revoke / incident closed
    EXPIRED --> REVIEW_PENDING
    REVOKED --> REVIEW_PENDING
    REVIEW_PENDING --> CLOSED: Post-incident review
    REJECTED --> [*]
    CLOSED --> [*]
```

Never allow a request to jump directly from `REQUESTED` to `ACTIVE` merely because the requester holds a regular admin role.

### 4.1. Independent Approval and Dual Control

For permissions able to read production secrets, modify IAM, or affect multiple tenants, require at least one independent approver; for especially dangerous actions, require a two-person or two-role quorum.

Approvers must see enough context to evaluate:

- Is the incident valid and active?
- Is the requester connected to the affected service?
- Are the proposed permissions genuinely necessary?
- Is scope bounded by service, tenant, secret, and action?
- Is there a lower-privilege option or safer alternative action?
- Are the TTL and post-incident review plan reasonable?

Approvers should never click "Approve" without reviewing scope. The system must persist approver identity, decision, timestamp, and reason. Prevent requesters from adding themselves as approvers or altering requests post-approval without triggering a new approval cycle.

### 4.2. When Approvers or the IdP Are Unavailable

An incident may disable the approval system or identity provider itself. Design independent emergency paths before an incident hits:

- An emergency approver roster maintained and verified periodically.
- Independent verification methods such as hardware security keys or pre-approved out-of-band verification workflows.
- Backup quorums or two-person control via PAM.
- If temporary access must be issued without an approver, enforce an ultra-narrow scope, very short duration, full logging, and mandatory immediate independent post-review.

Never use "break-glass" as an excuse to drop approvals permanently. Approverless exceptions must be a distinct state with pre-approved trigger criteria and limits in organizational policy.

## 5. Minimal, Time-Bounded Privilege Grants

Once approved, the system should create a temporary grant rather than modifying the user's long-lived roles.

A grant must bind:

- Granted principal.
- Incident ID.
- Resource scope: specific project, environment, service, tenant, or secret.
- Permitted actions: `secret.read`, `secret.rotate`, `credential.revoke`, or `policy.restore`.
- Start and expiration timestamps.
- Approver and approval record.
- Additional conditions such as source network, device posture, or session assurance.

For example, an incident handling an exposed API key needs only `credential.revoke` and `secret.rotate` on one production integration. Do not grant `secret.read` across the entire vault if the operator has no need to view the old secret value.

### 5.1. Short TTL and Automatic Expiration

Grants must carry a mandatory `expires_at`. Never let clients request arbitrary TTLs; the server enforces maximum caps per action type. Upon expiration, permissions must cease at the authorization layer even if old sessions or tokens remain alive.

Illustrative policy example:

```yaml
break_glass:
  enabled: true
  max_ttl_minutes: 30
  require_incident_id: true
  require_independent_approval: true
  mfa_assurance: phishing_resistant
  default_actions:
    - secret.rotate
    - credential.revoke
  forbidden_by_default:
    - vault.export
    - secret.bulk_read
    - iam.owner_grant
```

This is an illustrative configuration. Actual TTLs must reflect risk and incident procedures. Never allow continuous auto-renewal; every extension requires justification, re-evaluated scope, and policy-compliant approval.

### 5.2. Grants Must Be Checked on Every API Operation

Do not check only at session creation. Every sensitive request must verify that the grant remains `ACTIVE`, unexpired, and matches the principal, incident, resource, and action. If a grant is revoked, subsequent requests must be denied within the defined propagation bound.

Never use a generic `isBreakGlass=true` claim to bypass all authorization. That claim is merely context; actual permissions must derive from the specific grant and active policy.

## 6. Controlling Secret Access During Break-Glass

Break-glass in secret management must distinguish different operations:

| Action | Risk Level | Suggested Controls |
|---|---|---|
| View secret metadata | Lower than reading values | Narrow scope, access audit |
| Read secret value | High | Explicit approval, one-time retrieval where appropriate, no re-display/logging |
| Rotate secret | High | Approval, new version, consumer coordination, and rollback plan |
| Revoke credential | High but may be urgent | Incident linkage, resource confirmation, and outcome audit |
| Alter policy/ACL | Very high | Dual control, diff review, time limit, and rollback |
| Bulk export secrets | Very high | Forbidden by default; high-level approval and special justification exceptions only |

If the goal is recovery, prefer rotate/revoke actions over reading the current secret. If reading is necessary to restore an integration, restrict to one specific secret and display only over a controlled channel.

### 6.1. One-Time Retrieval and Preventing Secret Exposure

When a secret value must be viewed, a one-time reveal mechanism can be used:

- Returned only over a strongly authenticated, short-lived session.
- Only the approved individual can view the exact specified secret/version.
- Never store secrets in response caches, browser local storage, or logs.
- Never place secrets in URLs, query strings, tickets, chats, or screenshots.
- Audit that the secret was revealed without logging its value.
- Optionally require re-authentication immediately prior to reveal.

One-time reveal cannot stop an authorized user from capturing or copying the value. Therefore, restrict authorized users, endpoints, sessions, and durations; whenever possible, have a broker execute the operation on the user's behalf so they never need the raw secret.

### 6.2. Prefer Credential Brokers Over Handing Out Secrets

A safer model has the operator request an operation, while a broker validates the grant and calls the vault/provider using workload identity. For instance, a broker can rotate an API key or revoke a credential without exposing the secret to the operator.

The broker must:

- Verify the grant and approval record.
- Execute only allowlisted operations.
- Never accept arbitrary commands/scripts.
- Omit secrets from responses when only an operation ID or status is needed.
- Record audits before and after the operation.
- Enforce idempotency so retries do not create unintended extra credentials.
- Restrict network egress to call only configured vaults/providers.

## 7. API Workflow for Break-Glass

Avoid designing a single endpoint that requests, approves, and executes all at once. Separate steps so policies can be enforced independently.

Illustrative API contract:

```http
POST /admin/break-glass/requests
Authorization: Bearer <operator-token>
Content-Type: application/json

{
  "incidentId": "INC-2026-1042",
  "resource": "production/orders-api/payment-provider-key",
  "actions": ["credential.revoke", "secret.rotate"],
  "requestedTtlMinutes": 20,
  "justification": "Provider key is confirmed exposed; revoke and rotate to restore trust."
}
```

The response returns only the request ID and status:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "requestId": "bg-req-82f1",
  "status": "REQUESTED",
  "approvalRequired": true
}
```

Approvers use a separate endpoint requiring a different principal from the requester:

```http
POST /admin/break-glass/requests/bg-req-82f1/approvals
Authorization: Bearer <approver-token>
Content-Type: application/json

{
  "decision": "APPROVE",
  "reason": "Incident confirmed; scope is limited to one production credential."
}
```

After approval and re-authentication, the system activates the grant or the broker executes the operation. Never return long-lived access tokens or secrets in approval responses. If issuing a temporary session token, give it a dedicated audience, narrow scope, short TTL, and revocation capability.

### 7.1. Mandatory Server-Side Checks

The server must independently verify:

- Whether the requester is permitted to initiate emergency requests.
- Whether the incident ID exists and is in an eligible state.
- Which service/environment/tenant the resource belongs to.
- Whether requested actions are within the break-glass policy allowlist.
- That TTL does not exceed limits.
- That the approver is independent, has sufficient assurance, and has no role conflict.
- That the approval has not been withdrawn or altered.
- That the grant is unexpired and unrevoked.
- Specific resource/action checks on every operation.

Never trust client-supplied fields like `approved=true`, `approverId`, `role=admin`, or `expiresAt`. Those values must be server-generated after workflow verification.

## 8. Complete and Immutable Auditing

Auditing is core to break-glass. Without knowing who requested, who approved, what permissions were granted, and what actions ran, an organization cannot prove or investigate emergency privilege usage.

Events to log:

1. `break_glass.requested` — principal, incident, resource, actions, justification reference.
2. `break_glass.approved` or `break_glass.rejected` — approver, decision, reason, and timestamp.
3. `break_glass.mfa_verified` — assurance method and outcome, never OTP/credentials.
4. `break_glass.grant_activated` — grant ID, scope, TTL, and policy version.
5. `break_glass.secret_accessed` — secret reference/version and access mode, never secret value.
6. `break_glass.operation_executed` — action, target, outcome, correlation ID.
7. `break_glass.grant_extended` — reason and additional approval.
8. `break_glass.grant_revoked` or `break_glass.expired` — timestamp and actor/system.
9. `break_glass.post_reviewed` — reviewer, outcome, and follow-up actions.

### 8.1. Sample Audit Record

```json
{
  "event": "break_glass.operation_executed",
  "timestamp": "2026-11-18T10:35:00Z",
  "requestId": "bg-req-82f1",
  "incidentId": "INC-2026-1042",
  "requester": "operator-17",
  "approver": "security-lead-04",
  "grantId": "bg-grant-19a2",
  "resourceRef": "production/orders-api/payment-provider-key",
  "action": "credential.revoke",
  "result": "SUCCESS",
  "policyVersion": "break-glass-7",
  "correlationId": "req-3a91"
}
```

Never log secret values, access tokens, MFA codes, private keys, or raw request bodies into audits. If artifact contents must be evidenced, log resource/version references or appropriately designed digests.

### 8.2. Store Audits Independently of the Recovered System

If audits are written only to the same database or account that emergency operators can alter/delete, a break-glass user could erase traces. Send audits to an independent system with append-only writes, immutable/WORM retention, or integrity protection.

Audit pipelines need buffering/durable delivery if collectors temporarily fail. For highly sensitive operations, policy may require durable audit writes before execution; if auditing fails, the action must be blocked unless a pre-defined exception applies. Never silently drop audits.

### 8.3. Do Not Let Logs Become Secret Leaks

Audits must record that a secret was read or rotated, never its value. Redaction must apply across APIs, brokers, application loggers, gateways, APMs, and log collectors. Use dummy secret fixtures in tests to confirm values appear in no channel.

## 9. Revoking Privileges and Post-Use Cleanup

Finishing an operation is not just closing a terminal window. Revoke all resulting privileges and credentials:

- Revoke the break-glass grant and session.
- Revoke temporary tokens, refresh tokens, certificates, or delegated credentials.
- Remove temporary IAM/role bindings if created by the workflow.
- Cancel issued leases or dynamic secrets.
- Rotate secrets if values were displayed or potentially copied.
- Delete temporary files/caches/clipboard artifacts per policy.
- Revoke temporary network rules or elevated access.
- Verify brokers, queues, and jobs contain no messages holding credentials.
- Confirm permissions have ceased across all services/regions.

TTL is an automatic safeguard, not a substitute for active revocation. Revocations must propagate to all authorization caches and session stores. If propagation has latency, measure and monitor the upper bound.

### 9.1. Handling Incomplete Rotation

If the old secret was revoked yet the new secret has not deployed to consumers, services may keep failing. Workflows need clear states such as `ROTATION_PENDING`, `VALIDATION_FAILED`, or `ROLLBACK_REQUIRED` with accountable owners.

Never automatically restore a confirmed-compromised secret just to restore availability. Rollbacks should use a verified new credential or a pre-prepared safe recovery path.

## 10. Mandatory Post-Incident Review

After emergency access expires or is revoked, conduct an independent review:

- Did the incident meet break-glass criteria?
- Were requester and approver in appropriate roles, independent, and at sufficient assurance?
- Were scope and TTL broader than necessary?
- Were any operations run outside the approved list?
- Which secrets were revealed, rotated, or revoked?
- Do any temporary credentials/sessions/roles still persist?
- Were audits complete and uninterrupted?
- Are there signs of out-of-scope access, export, or exfiltration?
- Do additional secrets need rotation, tokens revocation, or endpoints investigation?
- Should normal workflows be fixed to prevent repeating break-glass usage?

Tie review outcomes to the incident ID, reviewer, and completion deadline. Anomalous findings must open a separate follow-up incident or security action.

## 11. Monitoring and Alerting

Break-glass is rarely invoked; every activation should emit clear monitoring signals. Critical alerts:

- A new break-glass request is created.
- Approval, rejection, or approver changes occur.
- A grant is activated, extended, or revoked.
- A secret value is revealed or a bulk operation is requested.
- Out-of-scope actions or post-expiry requests occur.
- Multiple activations occur within a short period.
- A grant remains active past its expected TTL.
- Audit delivery fails or log integrity checks fail.
- Emergency identity logs in from an unusual device/network.

Notifications must go to an incident/security channel independent of the failing system. Never send secret values or tokens into Slack/email alerts; send only request ID, incident ID, actor reference, and a link to the protected audit console.

## 12. Common Risks

**Break-glass accounts having permanent admin rights.** An attacker only needs that credential to own the entire system. Keep dedicated identities locked by default and issue scope/time-bounded JIT grants.

**Requesters self-approving.** The workflow loses dual control. Enforce that requester and approver are two independent principals; use quorums for highly sensitive operations.

**Using shared API keys.** Individual accountability becomes impossible. Use dedicated identities or a broker logging principals and operations.

**Granting overly broad scope.** An incident in one integration does not require reading the entire vault. Scope by resource, action, tenant, and environment.

**No TTL or infinite auto-renewal.** Emergency access turns into permanent access. Require `expires_at`, hard maximum caps, and re-approval for extensions.

**Auditing only after operation success.** If the process crashes or an actor deletes traces, events vanish. Log requests/approvals/grants prior to execution and store audits independently.

**Logging secrets for debugging convenience.** Audits inadvertently become a credential store. Log only secret references/versions and reveal/rotate/revoke events.

**Trusting client-supplied `isBreakGlass` flags.** Callers can self-assert privileges. Grants must be server-created and verified on every operation.

**Failing to revoke resulting sessions and credentials.** UI timeouts do not mean tokens or roles have lost validity. Revoke at every layer and confirm propagation.

**Never running drills.** When a real incident strikes, approvers cannot access systems or emergency identities have expired. Conduct safe periodic drills and verify runbooks.

## 13. Testing the Break-Glass Workflow

Tests must cover workflow, authorization, auditing, expiry, and recovery. Use test environments, dummy secrets, and simulated incidents; never test by opening unplanned production access.

| Scenario | Outcome to Verify |
|---|---|
| Unauthorized user creates request | Rejected; no grant created |
| Request missing incident ID/justification | Rejected or prompted for completion per policy |
| Requester attempts self-approval | Rejected |
| Approver not on roster or lacking MFA assurance | Rejected |
| Independent approver approves | Request transitions to activatable state |
| Scope contains out-of-allowlist resource/action | Rejected or requires new approval |
| TTL exceeds cap | Server enforces cap or rejects; ignores client TTL |
| Grant expires | All subsequent operations rejected |
| Grant revoked mid-session | Permissions cease within propagation SLA |
| Secret reveal | No secret appears in logs, traces, caches, or audits |
| Broker rotates/revokes on user's behalf | Only approved operations execute; audit contains request/grant ID |
| API request after approval is withdrawn | Rejected |
| Primary IdP outage | Emergency identity operates via independent workflow with auditing |
| Approval service outage | Does not fail open outside defined exceptions |
| Audit collector temporary outage | Durable buffering or operation blocked per policy; no silent audit loss |
| Process crash mid-operation | Recovery/reconciliation state exists; no unbounded grant issued |
| Rotation failure | Old secret is not restored if exposed; follow-up workflow exists |
| Grant active past TTL | Alerts fire and auto-revokes per policy |
| Incomplete post-incident review | Alerts, owner, and deadline triggered |
| Suspected compromise of emergency identity | Procedures exist to lock, revoke, and replace credentials |

Drill both normal conditions and scenarios where the approval system, IdP, or logging itself is impaired. Measure activation time, revocation time, audit retrievability, and manual steps still reliant on a single individual.

## 14. Implementation Checklist

- [ ] Break-glass trigger criteria are defined by severity and incident.
- [ ] Emergency identities are separated from regular accounts without direct shared credentials.
- [ ] Strong MFA and independent verification are required.
- [ ] Requesters cannot self-approve; dual control/quorums apply to high-risk actions.
- [ ] Requests carry incident ID, justification, resource, actions, TTL, and revocation plan.
- [ ] Grants are issued JIT, least-privilege, with mandatory `expires_at`.
- [ ] Every API operation checks grant, principal, scope, action, and current state.
- [ ] No client-side flags or generic admin roles bypass authorization.
- [ ] Secret access prefers broker operations; reveals occur only when necessary under strict control.
- [ ] Audits cover requests, approvals, MFA, grants, operations, revocations, and post-reviews.
- [ ] Audits are stored independently, append-only/immutable as appropriate, without secret values.
- [ ] Resulting tokens, sessions, IAM bindings, leases, and credentials are revoked.
- [ ] Independent post-incident review and follow-up action tracking exist.
- [ ] Alerts route to an independent security/incident channel.
- [ ] Tests cover expiry, revocation, approver separation, IdP outages, audit outages, and rotation failures.
- [ ] Workflows are periodically drilled and emergency rosters verified.

## 15. Design Principles

Break-glass must enable service recovery during emergencies without creating an uncontrolled admin backdoor. Use dedicated emergency identities, strong authentication, independent approvals, narrow-scope short-TTL JIT grants, per-operation permission checks, and immutable auditing in an independent system.

Prefer brokers executing rotate/revoke actions over handing raw secrets to operators. Afterward, revoke grants, sessions, tokens, and temporary roles; rotate revealed credentials when needed; and conduct post-incident reviews and drills to improve the process. **Every use of emergency privileges must answer who requested it, who approved it, what permissions were granted, what actions were taken, within what scope, and when access was revoked.**
