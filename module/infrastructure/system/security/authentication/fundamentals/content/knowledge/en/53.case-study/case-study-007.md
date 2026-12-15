# Recovery Systems — Case Study on Designing Multi-Tenant Account Recovery

> **Chapter:** Case study  
> **Topic:** Recovery systems

This case study builds an account recovery system for a multi-organization learning platform. The platform serves learners, instructors, support staff, tenant administrators, and platform administrators. Users sign in using passkeys or passwords combined with MFA; some organizations use SSO. Users may lose their phone, lose a security key, change emails, lose IdP access, or suspect account compromise. The system must help legitimate users regain access while preventing attackers from turning recovery into an authentication bypass.

Recovery is a security transaction spanning multiple components: account directory, identity provider, recovery service, notification provider, credential registry, session/token service, tenant authorization, helpdesk, and audit pipeline. Success is not merely changing a password or adding a passkey. The system must also bind requests to the exact principal and purpose, verify sufficient assurance, defend against enumeration/replay/races, handle old sessions, notify the right channels, and retain investigable evidence.

The scenario uses fictional data and organization names to illustrate requirements analysis, architecture selection, API/state-machine design, exception handling, and testing. Specific thresholds, wait times, and policies must be calibrated by each organization to its threat model, applicable regulations, and data sensitivity.

## 1. System Context

**LearnSpace** provides learning services to multiple schools and enterprises. Each tenant has its own users and roles. One person may be a learner in tenant A, an instructor in tenant B, and a support operator in tenant C through separately managed accounts/roles.

### 1.1. Principal Groups

| Group | Example | Recovery Characteristics |
| --- | --- | --- |
| Learner | Student | Primarily self-service; personal data and learning progress |
| Instructor | Teacher | May access grades, submissions, and class data |
| Tenant administrator | School/org admin | High privileges within one tenant; requires strong assurance |
| Platform administrator | Platform admin | Large blast radius; phishing-resistant MFA and approval |
| Support operator | Support staff | Recovers on user's behalf, but requires case, purpose, and scope |
| Workload identity | API service, worker | Machine credentials; rotated via control plane, never human recovery |

### 1.2. Existing Authentication Methods

- Passkey/WebAuthn is the preferred method for supported accounts.
- Some accounts use passwords combined with MFA.
- Users can enroll backup security keys or authenticators.
- Recovery codes are issued during MFA enrollment if policy permits.
- Tenants may configure OIDC or SAML SSO.
- Workloads use short-lived credentials and mTLS.
- Sessions are centrally managed; access tokens are audience-scoped per resource server.

### 1.3. Current Issues

LearnSpace accumulated multiple recovery flows built at different times. Password reset checks only an email link; MFA reset relies on support; passkey replacement uses a separate endpoint; SSO accounts simply redirect users to the IdP. Without a unified transaction model, the system struggles to know which recoveries are pending, which credentials changed, which sessions need revocation, and who approved what.

Illustrative weaknesses in the legacy system:

- Recovery links had long lifetimes and lacked explicit purpose binding;
- Public responses differed between existing and non-existent accounts;
- Helpdesk could swap factors after asking a few personal questions;
- Password reset did not always revoke refresh tokens;
- New passkeys could be added in the same flow using weak email OTPs;
- Tenant context was taken directly from the request;
- Notifications and audits ran asynchronously without reconciliation;
- No dashboard existed to detect recovery abuse.

## 2. Objectives and Scope

### 2.1. Functional Objectives

1. Users can initiate recovery using a supported identifier.
2. System resolves the account internally without publicly disclosing account existence.
3. Recovery methods include only enrolled credentials/factors permitted by policy.
4. Users can prove control using an appropriate method.
5. High-risk recoveries enforce approval or cooldowns.
6. Recovery transactions issue artifacts bound to subject, purpose, and expiry.
7. Artifacts are consumed only once.
8. Users can change passwords, add passkeys, or restore factors per policy.
9. Old credentials/sessions/tokens are revoked or flagged per policy.
10. Notifications and audits are generated with trackable state.

### 2.2. Security Objectives

- Prevent account enumeration and recovery token replay;
- Prevent changing recovery channels via the unverified channel itself;
- Prevent helpdesk social engineering and insider misuse;
- Prevent cross-tenant recovery and improper account linking;
- Never downgrade assurance for privileged accounts;
- Prevent attacker sessions from staying active after recovery;
- Protect secrets and personal data in logs, queues, tickets, and analytics;
- Maintain consistent state when providers or services experience outages.

### 2.3. Out of Scope

This case study focuses on recovery for user identities and credentials managed by LearnSpace. National ID document proofing workflows, legal dispute resolution, and operational details of external IdPs must be integrated under separate policies. Workload credentials are covered from a rotation/service-identity restoration perspective and never use human recovery.

## 3. Non-Functional Requirements and Design Principles

| Attribute | Design Requirement |
| --- | --- |
| Security | Every step enforces trust boundaries, subject binding, purpose, and authorization |
| Availability | Retries/idempotency and bounded degraded modes |
| Consistency | Token consumption and credential updates use atomic state transitions |
| Privacy | Generic public responses; sensitive data minimized |
| Accessibility | Supports keyboard, screen readers, paste/autofill, and clear language |
| Observability | Events, correlation, alerts, and pipeline health |
| Auditability | Actor, subject, tenant, purpose, approver, and policy version |
| Operability | Runbooks, owners, SLAs, rollback, and reconciliation |
| Scalability | Rate limits and queues do not depend on a single source |
| Maintainability | Versioned policies and state machines |

### 3.1. Architectural Principles

- Recovery is a stateful transaction, not a collection of isolated endpoints.
- Identity proofing, authorization, and credential changes are distinct decisions.
- Never trust client-asserted identifiers, tenants, or recovery methods.
- Never use email/SMS alone to re-grant high assurance.
- Every sensitive action carries actor, subject, purpose, and audit.
- Every side effect supports idempotency or reconciliation.
- When sufficient verification is impossible, fail closed gracefully.

## 4. Threat Model and Trust Boundaries

### 4.1. Assets to Protect

- Principal identities and account mappings;
- Password verifiers, passkey public keys, and credential registry;
- MFA seeds/verifiers and recovery code verifiers;
- Recovery transactions and token verifiers;
- Sessions, refresh-token families, and API credentials;
- Tenant memberships, roles, and resource ownership;
- Helpdesk approvals and evidence;
- Notification destinations;
- Audit events and incident evidence.

### 4.2. Attacker Capabilities

Attackers may know public emails/usernames, control a mailbox or phone number, hold stale sessions, call APIs directly, brute-force recovery codes, send concurrent requests, impersonate users to helpdesk, or compromise a tenant administrator. Attackers may also exploit outages, queue retries, stale caches, or sync delays to retain access post-recovery.

### 4.3. Trust Boundaries

~~~mermaid
flowchart TD
    U["User / browser / mobile"] -->|TLS| G["API gateway"]
    G --> R["Recovery service"]
    R --> D["Account directory"]
    R --> P["Policy and risk engine"]
    R --> C["Credential registry"]
    R --> N["Notification queue"]
    R --> A["Approval / helpdesk"]
    R --> S["Session and token service"]
    R --> T["Tenant authorization"]
    R --> L["Audit event pipeline"]
    N --> M["Email / SMS / push provider"]
    S --> RS["Gateway and resource servers"]
~~~

Clients submit only requests and proofs; the server resolves the principal, selects policy, and verifies the transaction. The recovery service must never trust client identity headers. Notification providers are delivery channels, not proof of account ownership. Helpdesk is a bounded-privilege actor, not a source of truth overriding policy.

### 4.4. Threat-to-Control Mapping

| Threat | Primary Controls |
| --- | --- |
| Account enumeration | Generic response contract, rate limits, and timing analysis |
| Token theft | Entropy, verifier storage, TTL, no-referrer, and redaction |
| Replay | Atomic one-time consume, purpose/subject binding |
| Helpdesk social engineering | RBAC, proofing, approval, and separation of duties |
| Downgrade | Assurance policies per account/action |
| Cross-tenant recovery | Principal binding, server-side tenant authorization |
| Session persistence | Refresh-token family revocation and propagation |
| Queue redelivery | Outbox, idempotency, and consumer deduplication |
| Insider misuse | Case purpose, dual control, auditing, and periodic review |
| Provider outage | Fail-closed/degraded policy and reconciliation |

## 5. Recovery Policy by Account Class

Not all accounts require the same proofing path.

| Account Class | Expected Proofing | Recovery Outcome |
| --- | --- | --- |
| Learner | Backup passkey/security key, recovery code, or appropriate proofing | Reset credentials and review sessions |
| Instructor | Enrolled method; may require step-up for sensitive data | Recover with notification and revoke lost credentials |
| Tenant admin | Backup phishing-resistant factor or independent approval | Session review; optional cooldown |
| Platform admin | Phishing-resistant factor, dual control, or break-glass policy | Tight scope/TTL, immediate alert, and post-use review |
| Support operator | Internal workflow verifying employee and manager approval | Never allow self-recovery using support privileges |
| Workload | Identity control plane, certificate/token rotation | Issue new credentials per workload identity |

### 5.1. Assurance Cannot Be Inferred from Step Count

Two factors might depend on the same mailbox or the same device. Policies must evaluate phishing resistance, independence, enrollment, recovery, and action. Never treat email OTP + password as equivalent to phishing-resistant passkeys for platform admins.

### 5.2. Action-Specific Assurance

A user might recover permission to read learning content after appropriate proofing without immediately being allowed to add authenticators, change email, export data, or perform admin actions. Recovery completion and privileged authorization are two separate decisions.

## 6. Component Architecture

~~~mermaid
flowchart LR
    UI["Recovery UI"] --> API["Recovery API"]
    API --> ORCH["Recovery orchestrator"]
    ORCH --> POLICY["Policy / risk engine"]
    ORCH --> DIR["Identity directory"]
    ORCH --> FACTOR["Factor verifier"]
    ORCH --> TX["Recovery transaction store"]
    ORCH --> CRED["Credential registry"]
    ORCH --> OUTBOX["Transactional outbox"]
    OUTBOX --> WORKER["Notification / revocation workers"]
    WORKER --> EMAIL["Notification provider"]
    WORKER --> SESSION["Session / token revocation"]
    WORKER --> AUDIT["Audit pipeline"]
    HELP["Helpdesk console"] --> API
    RS["Resource servers"] --> SESSION
~~~

### 6.1. Recovery UI

Displays entry points, allowed method choices, pending state, next steps, and help paths. The UI never decides account existence, factor eligibility, or transaction completion.

### 6.2. Recovery API/Orchestrator

Drives the state machine. Validates callers, normalizes identifiers, resolves accounts internally, loads policy, verifies proofs, and executes transitions. The orchestrator contains no custom cryptography; it uses vetted verifiers/libraries.

### 6.3. Policy/Risk Engine

Evaluates account class, action, tenant, factor assurance, source/device risk, recovery history, and approval requirements. Policies carry versions and decision reasons.

### 6.4. Transaction Store

Stores recovery state, subject reference, purpose, expiry, method allowlist, attempt counters, approval state, and token verifiers. Never stores raw recovery secrets.

### 6.5. Credential Registry

Authoritative source for passkeys, MFA factors, certificates, and revoked states. Credential enrollment/revocation emits audit events.

### 6.6. Outbox and Workers

The outbox ensures events/side effects emit after transaction commit. Workers send notifications, revoke sessions, and create audit events by idempotency key; retries never duplicate side effects.

## 7. Data Model and State Machine

### 7.1. Recovery Transaction

A conceptual record may contain:

| Field | Purpose |
| --- | --- |
| `transaction_id` | Internal transaction identifier |
| `public_reference` | Non-secret handle for UI status polling |
| `subject_id` | Server-side resolved principal |
| `tenant_context` | Verified tenant if transaction requires scoping |
| `purpose` | `PASSWORD_RESET`, `MFA_REPLACEMENT`, `PASSKEY_REPLACEMENT`, ... |
| `status` | Current status |
| `allowed_methods` | Methods permitted by policy |
| `proof_level` | Attained proof level; never self-elevated |
| `token_verifier` | Secret verifier/hash if applicable |
| `created_at` / `expires_at` | Timestamps and TTL |
| `attempts` / `risk_state` | Attempt bounds and risk |
| `approval_state` | Not needed, pending, approved, denied |
| `policy_version` | Policy governing the transaction |
| `consumed_at` | Consumption timestamp |
| `completed_at` | Completion timestamp |

Never put raw emails, passwords, OTPs, or tokens into `public_reference`. Subject and tenant must be stored as internal identifiers with access controls.

### 7.2. State Machine

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PROOF_PENDING
    REQUESTED --> DENIED
    PROOF_PENDING --> PROOF_VERIFIED
    PROOF_PENDING --> EXPIRED
    PROOF_PENDING --> DENIED
    PROOF_VERIFIED --> APPROVAL_PENDING
    PROOF_VERIFIED --> READY
    APPROVAL_PENDING --> READY
    APPROVAL_PENDING --> DENIED
    APPROVAL_PENDING --> EXPIRED
    READY --> CONSUMED
    READY --> EXPIRED
    CONSUMED --> COMPLETING
    COMPLETING --> COMPLETED
    COMPLETING --> COMPENSATION_REQUIRED
    COMPENSATION_REQUIRED --> COMPLETED
    COMPENSATION_REQUIRED --> FAILED
    COMPLETED --> [*]
~~~

### 7.3. Transition Rules

- Only valid state transitions are permitted.
- Transitions verify current state and version to prevent race conditions.
- Expired/consumed/denied transactions can never revert to `READY`.
- Cancellation must revoke artifacts and stop unexecuted side effects.
- Approvals apply only to a specific transaction/purpose/subject.
- Every significant transition emits an audit event.

## 8. Proposed API Contract

APIs are design examples only. Endpoint names and schemas must adapt to product conventions.

### 8.1. Initiate Recovery

~~~http
POST /v1/recovery/requests
Content-Type: application/json
Idempotency-Key: 9b5d...

{
  "identifier": "learner@example.invalid",
  "requested_purpose": "ACCOUNT_ACCESS"
}
~~~

Public responses can look identical for existing and non-existent accounts:

~~~http
202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "If the information matches an account, instructions will be sent via a registered channel.",
  "request_reference": "rcv_pub_..."
}
~~~

The public reference only checks status under appropriate permissions; it cannot consume recovery. Never return `account_exists`, `account_status`, `recovery_channel`, or factor lists prior to proofing.

### 8.2. Check Status

~~~http
GET /v1/recovery/requests/{public_reference}
~~~

The response shows only statuses permitted for a caller holding the right transaction context. Never let this endpoint become an oracle for accounts or approvals.

### 8.3. Submit Proof

~~~http
POST /v1/recovery/requests/{public_reference}/proof
Content-Type: application/json

{
  "method": "REGISTERED_SECURITY_KEY",
  "proof": {
    "challenge_response": "<proof handled by authenticator flow>"
  }
}
~~~

Proofs are verified server-side against method, challenge, RP/origin, transaction, and policy. Placeholders are not real values; never log proof payloads.

### 8.4. Complete Credential Change

~~~http
POST /v1/recovery/requests/{public_reference}/complete
Content-Type: application/json
Idempotency-Key: 3d72...

{
  "change": {
    "type": "REGISTER_NEW_PASSKEY"
  }
}
~~~

Never allow the client to supply subject, tenant, or assurance. The server pulls them from the verified transaction. Completion requests check state, expiry, approval, and policy immediately before commit.

## 9. Flow 1 — Self-Service Password Reset

1. User initiates recovery from the official login page.
2. Enters identifier; UI supports paste and password managers.
3. API returns a generic response without disclosing account existence.
4. If the account exists and policy allows, the server creates a transaction and enqueues notification.
5. User opens the link on the official domain.
6. Recovery service verifies token, subject, purpose, expiry, and transaction state.
7. User sets a new password; server checks policy and breached-password screening.
8. Server atomically consumes the transaction and updates the password verifier.
9. Outbox emits session/token revocation events per policy and notification.
10. UI confirms completion only after transaction commit; user is guided to sign in again.

### 9.1. Control Points

- Links must not be usable for passkey enrollment or email changes;
- Tokens must not appear in analytics/referrers/logs;
- Passwords must never reach client telemetry;
- Retries after timeout must be idempotent;
- Old sessions handled per policy;
- Notifications never sent to unverified new addresses.

## 10. Flow 2 — Lost Device with Passkey/MFA

Suppose a learner loses their phone holding a passkey and TOTP. They still possess a previously enrolled backup security key.

1. Select "I no longer have this device."
2. Server resolves account and policy, while public responses still conceal account state.
3. After appropriate steps, UI offers the backup security key.
4. Recovery service generates a WebAuthn challenge bound to RP ID, origin, subject, and transaction.
5. Server verifies assertion and user verification per policy.
6. User confirms the lost device and selects credentials to revoke.
7. Server revokes relevant passkey/TOTP references; never assume private keys on the device can be deleted.
8. User enrolls a new passkey on the current device.
9. Server verifies the new enrollment, updates the registry, and triggers notifications.
10. Related sessions/tokens are revoked or flagged per risk policy.

If the user has no remaining backup authenticator, the flow routes to identity proofing/assisted recovery. Never automatically downgrade accounts requiring phishing-resistant authentication to email OTP.

## 11. Flow 3 — Tenant Admin and Platform Admin

### 11.1. Tenant Administrator

- Recovery requires a policy-compliant backup factor or independent proofing/approval;
- Tenant support may act only within their assigned tenant;
- Tenant membership and admin roles are re-verified;
- Cooldowns may apply before new credentials can perform sensitive actions;
- Notifications go to verified channels and tenant security contacts per policy.

### 11.2. Platform Administrator

- Prefer registered backup security keys/passkeys;
- If all factors are lost, follow break-glass/dual-control procedures;
- Never grant full admin access via email OTP or personal details alone;
- Every recovery opens a high-priority alert;
- Old sessions/tokens are revoked per policy;
- Conduct post-recovery review and confirm credential inventory.

### 11.3. Prevent Support Self-Approval

Requester, verifier, and approver must be separated when policy requires. Support operators must never use support privileges to prove their own identity or self-approve requests they initiated.

## 12. Flow 4 — SSO and IdP Outage

If a tenant uses OIDC/SAML SSO, LearnSpace does not own user passwords. Password recovery must occur at the IdP, not in the application.

### 12.1. IdP Outage

- Check provider status to distinguish an outage from an account-specific failure;
- Communicate service status at a confirmed level;
- Never create local password resets for managed-only accounts;
- Fail over only to a pre-trusted, pre-mapped backup IdP;
- Without a valid backup IdP, allow public content and deny actions requiring authentication.

### 12.2. Subject Mapping

Never auto-link accounts on matching emails. Mapping requires `issuer` + `subject` or a verified external identity key. Emails can change or be recycled.

### 12.3. SAML/OIDC Validation

Check signatures, issuer, audience, recipient/redirect URI, expiry, state, nonce, and replay per protocol. Never disable validation to preserve availability.

## 13. Flow 5 — Helpdesk-Assisted Recovery

1. User opens a case through the official support portal.
2. System creates a case reference and records the purpose.
3. Support verifies the caller per approved procedure—never asking for passwords/OTPs/recovery codes.
4. Policy determines whether one or multiple approvers are needed.
5. Verifier records proofing outcomes; independent approver decides.
6. Recovery service creates a scoped transaction with its own TTL.
7. User completes factor replacement via a verified channel.
8. Notifications go to appropriate channels.
9. Audit logs requester, support actor, approver, tenant, reason, and evidence reference.
10. Case closes after verifying credential/session state.

### 13.1. Support UI

The UI must clearly show:
- Verified principal reference;
- Tenant scope;
- Recovery purpose;
- Proofing status;
- Approver/status;
- Requested credential change;
- Session/token actions;
- Case owner and expiry.

Never display secrets or let agents enter tokens on a user's behalf.

## 14. Session, Token, and Credential Revocation

Recovery truly protects an account only when lost credentials and stale access are handled.

### 14.1. Revocation Matrix

| Recovery Event | Credential Action | Session/Token Action |
| --- | --- | --- |
| Forgotten password reset | Replace password verifier | Revoke per policy; usually handle refresh-token families |
| Password compromise | Change password and review related credentials | Revoke suspected compromised sessions/tokens |
| Lost passkey | Revoke corresponding credential ID | Revoke related sessions per risk |
| MFA factor replacement | Revoke old factor after new factor is valid | Re-evaluate session assurance |
| Email/phone change | Verify new channel and maintain audit | Step-up/revoke sessions per risk |
| Account takeover recovery | Revoke suspected attacker-controlled credentials | Revoke all sessions/tokens per incident policy |
| Workload key rotation | Revoke old certificates/tokens | Rotate workload credentials and connections |
| SSO account disable | Sync deprovisioning | Revoke local/federated sessions per contract |

### 14.2. Propagation

Revocation events must reach session stores, gateways, backends, refresh-token services, and caches within a propagation SLA. Resource servers must not accept old tokens indefinitely simply because an event bus failed.

### 14.3. In-Flight Requests

For sensitive actions, backends may need to re-check account/session version prior to commit. Policy must define which requests may complete after revocation.

## 15. Data Protection and Secret Handling

### 15.1. Recovery Tokens

- Generated by CSPRNG;
- Sufficient entropy;
- Store only verifiers/hashes when feasible;
- Bound to subject, purpose, transaction, and expiry;
- Atomically consumed;
- Revoked on cancel/complete;
- Absent from URL analytics, referrers, or logs;
- Never sent through support tickets.

### 15.2. Passwords and Authenticator Material

Passwords use vetted KDFs. Recovery code verifiers are protected; TOTP seeds are encrypted with strict access control. Passkey private keys live in authenticators; the RP stores public keys and metadata. Certificate private keys never enter the recovery database.

### 15.3. Pseudonymous References

Alerts and dashboards use pseudonymized principal/credential/session references. Resolving real identities happens only inside a secured console with permissions, purpose, and auditing.

## 16. Audit Events and Observability

A recovery transaction should emit events for:
- Request accepted;
- Internal account match/no-match decision;
- Methods offered/selected;
- Proof success/failure;
- Approval requested/approved/denied;
- Token issued/consumed/rejected;
- Credential added/removed/revoked;
- Session/token revocation requested/completed;
- Notification queued/delivered/failed;
- Transaction completed/expired/cancelled.

### 16.1. Example Event Schema

~~~json
{
  "event_id": "evt_01JQ...",
  "transaction_ref": "rcv_ref_...",
  "event_type": "recovery.credential.replaced",
  "event_time": "2026-11-22T08:15:00Z",
  "subject_ref": "principal_ref_...",
  "actor_ref": "user_or_support_ref_...",
  "tenant_ref": "tenant_ref_...",
  "purpose": "PASSKEY_REPLACEMENT",
  "method": "REGISTERED_SECURITY_KEY",
  "outcome": "SUCCESS",
  "policy_version": "recovery-policy-7",
  "correlation_id": "corr_..."
}
~~~

Events never contain tokens, OTPs, passwords, private keys, or full assertions. Do not log raw emails/phones if pseudonymous references suffice for detection.

### 16.2. Metrics to Monitor

- Recovery requests/completions/abandonments;
- Proof failures and retry rates;
- Token replay/expiry rejections;
- Recoveries per principal/source/tenant;
- Helpdesk overrides and approval latency;
- Session revocation latency;
- Notification delivery;
- Recovery abuse/false rejections;
- Queue lag and event loss;
- Post-recovery credential enrollment.

### 16.3. Alerts

Alert on admin recoveries, recoveries from unusual sources, multiple accounts targeted together, new passkeys after weak proofs, helpdesk overrides, token replay, or sessions remaining active post-revocation. Distinguish security alerts from IdP/provider outages.

## 17. Failure Modes and Consistency

Recovery often involves multiple side effects that cannot commit inside a single database transaction. Designs must handle partial failures.

| Failure | Required Behavior |
| --- | --- |
| Notification provider outage | Transaction retains accurate state; bounded retries; UI does not claim sent unless delivered |
| Session service outage | Record outbox/retry; sensitive actions may be restricted |
| Audit pipeline outage | Never silently drop evidence; fail/degrade per policy |
| Directory timeout | Never guess account state or permit recovery |
| Approval service outage | Never treat pending as approved |
| Queue redelivery | Idempotent consumers; no duplicate credential changes |
| Region partition | Only one transaction consumes per consistency model |
| Clock skew | TTL checked against clock policy with bounded leeway |
| Credential registry outage | Do not enroll/revoke without verifying required state |
| IdP outage | Use only pre-approved backup trust paths |

### 17.1. Transactional Outbox

Credential updates and outbox records should commit in the same database transaction. Workers read the outbox, execute revocation/notification/audits, and mark completion. If a worker crashes after completing a side effect before acknowledging, idempotency keys keep retries safe.

### 17.2. Reconciliation

Reconciliation jobs compare recovery transactions against actual credential/session states. For instance, a `COMPLETED` transaction with pending session revocation raises a task and alert; never assume an event executed merely because an outbox record exists.

## 18. Privacy and UX

### 18.1. Generic Public Responses

For existing vs. non-existent accounts, responses remain consistent per privacy policy. Never disclose email, phone, factor count, tenant membership, or suspended status prior to proofing.

### 18.2. Clear Guidance

Every screen answers:
- Which step the user is on;
- What to do next;
- Whether codes/tokens expire or are single-use;
- What happens to old sessions/credentials;
- Where to contact support via official channels.

### 18.3. Accessibility

Support keyboards, screen readers, paste/autofill, async status announcements, error summaries, and CAPTCHA alternatives. Never rely solely on color to indicate errors. Users should not have to re-enter identifiers from scratch while a transaction remains valid.

### 18.4. Phishing-Resistant Notifications

Notifications contain no secrets; links use official domains; messages specify change type, time, and how to report. Never ask users to reply to emails with OTPs or call unpublished numbers.

## 19. Threat Scenarios and Decision Analysis

### Scenario A — Attacker Controls Mailbox

An attacker knows the email and can read the mailbox. If an email link is the sole proof to swap a platform admin's passkey, the attacker can take over the account.

**Decision:** Email serves only as a notification or one step under appropriate policy; admins require backup phishing-resistant factors or assisted proofing/dual control. Email links never grant admin assurance on their own.

### Scenario B — Two Requests Consume the Same Token

A user double-clicks or an attacker replays concurrently. If the service reads pending state and updates non-atomically, both requests could succeed.

**Decision:** Atomic compare-and-set/state transition; only one request wins; the other receives an already-consumed outcome with zero side effects.

### Scenario C — Recovery Succeeds but Old Sessions Survive

Password changes, yet a refresh token family stays active in another region.

**Decision:** Outbox + revocation events + propagation SLA + reconciliation. Account takeover recovery revokes per incident policy; test multi-region behavior.

### Scenario D — Helpdesk Social Engineered

An attacker supplies publicly available personal information and asks to add a new passkey.

**Decision:** Support does not decide proofing unilaterally; require independent evidence, scoped roles, separate approval, case purpose, and notification. Never ask for OTPs/passwords.

### Scenario E — IdP Outage

An application wants to accept tokens from another issuer to maintain availability.

**Decision:** Accept only pre-registered backup issuers with tested key/audience/subject mappings and assurance context. Without a valid trust path, restrict features or deny authentication.

### Scenario F — Tampered Tenant Context

A client sends another tenant ID to recover a principal in a different tenant.

**Decision:** Resolve tenant from server-side mappings and check current membership/resource ownership. Client selectors are untrusted input.

## 20. Test Strategy

Test across layers using test accounts, IdP sandboxes, email/SMS sinks, fake clocks, and isolated tenants.

| Layer | Scope | Examples |
| --- | --- | --- |
| Unit | Policy/state machine/token verifier | TTL, purpose, subject, expiry |
| Component | Recovery service + DB/outbox | Atomic consume, idempotency |
| Integration | IdP, notification, session service | Proof, delivery, revocation |
| End-to-end | Web/mobile journeys | Accessibility, UX, recovery completion |
| Security negative | Replay, enumeration, tampering | Zero bypasses |
| Concurrency | Parallel consume/approve | Only one transition |
| Resilience | Timeouts, queue retries, outages | No invalid partial success |
| Multi-tenant | Principal/membership isolation | Zero cross-tenant leakage |
| Operational | Alerts, runbooks, reconciliation | Detection and recovery |

### 20.1. Test Case Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| RCV-001 | Valid identifier | Generic response; internal transaction if eligible |
| RCV-002 | Non-existent identifier | Equivalent public response |
| RCV-003 | Suspended account | Cannot complete outside policy |
| RCV-004 | Valid proof | State transitions per policy |
| RCV-005 | Invalid proof | Rejected, rate-limited, and audited |
| RCV-006 | Unenrolled factor | Rejected |
| RCV-007 | Wrong-subject token | Rejected |
| RCV-008 | Wrong-purpose token | Rejected |
| RCV-009 | Expired token | Rejected |
| RCV-010 | Consumed token | Replay rejected |
| RCV-011 | Two concurrent consume requests | Only one request succeeds |
| RCV-012 | Code brute force | Throttled/challenged and alerted |
| RCV-013 | Password reset | Verifier updated properly |
| RCV-014 | Password reset on account disabled mid-flow | Rejected |
| RCV-015 | Passkey enrollment post-recovery | Valid RP/origin/challenge/UV |
| RCV-016 | Assertion with wrong origin | Rejected |
| RCV-017 | Reused MFA recovery code | Rejected |
| RCV-018 | Stale push challenge | Cannot approve new transaction |
| RCV-019 | Helpdesk agent lacks role | DENY |
| RCV-020 | Requester self-approves | DENY per separation policy |
| RCV-021 | Wrong-tenant support | DENY |
| RCV-022 | Matching emails across two IdPs | No auto-link |
| RCV-023 | Untrusted backup IdP | Rejected |
| RCV-024 | Wrong issuer/audience | Rejected |
| RCV-025 | Session revoke service outage | Outbox/retry; sensitive actions governed by policy |
| RCV-026 | Queue redelivery | Idempotent side effects |
| RCV-027 | Notification outage | No false "sent" confirmation |
| RCV-028 | Audit pipeline outage | Fail/degrade per policy |
| RCV-029 | Tenant membership revoked | Membership not restored |
| RCV-030 | Old refresh token reused | Rejected and alerted |
| RCV-031 | Recovery cancelled | Artifacts revoked |
| RCV-032 | Recovery transaction expired | Cannot continue |
| RCV-033 | Recovery succeeded | Notifications and audits hold evidence |
| RCV-034 | Log inspection | Zero passwords/OTPs/tokens |
| RCV-035 | Multi-region revoke | Propagation within SLA |
| RCV-036 | Admin account recovery | Phishing-resistant proof/approval enforced |
| RCV-037 | Degraded mode expires | Auto-closes or requires fresh approval |
| RCV-038 | Client retries after timeout | Idempotent outcome |
| RCV-039 | Credential registry outage | Blocks enrollment when state cannot be verified |
| RCV-040 | Reconciliation detects pending revoke | Creates task/alert to owner |

## 21. Orchestration Pseudocode

~~~text
begin_recovery(identifier, requested_purpose, request_context):
    enforce_multidimensional_rate_limits(request_context, identifier)
    account = resolve_account_privately(identifier)

    if account is absent:
        record_minimized_nonmatch_event()
        return generic_public_response()

    policy = load_versioned_policy(
        account_class = account.class,
        purpose = requested_purpose,
        tenant = resolve_verified_tenant(account, request_context)
    )

    require policy.recovery_enabled
    methods = registered_nonrevoked_methods(account)
    eligible_methods = filter_by_assurance(methods, policy)

    transaction = create_pending_transaction(
        subject = account.internal_id,
        purpose = requested_purpose,
        allowed_methods = eligible_methods,
        expires_at = policy.transaction_expiry,
        policy_version = policy.version
    )

    enqueue_notification_if_allowed(transaction)
    return generic_public_response()
~~~

~~~text
complete_recovery(public_reference, proof, requested_change):
    tx = load_transaction(public_reference)
    require tx.status permits completion
    require now is before tx.expires_at
    require requested_change.purpose == tx.purpose

    account = load_account(tx.subject_id)
    require account.status permits recovery
    require verify_registered_proof(tx, proof)
    require approval_satisfied(tx)
    require current_policy_allows(tx, account, requested_change)

    atomically:
        consume_transaction_once(tx)
        apply_credential_change(account, requested_change)
        write_outbox_events(
            credential_changed,
            revoke_sessions_by_policy,
            notify_verified_channels,
            audit_recovery_completed
        )

    return completion_reference()
~~~

This pseudocode depicts orchestration only. Real implementations need transaction isolation, compare-and-set, secure randomness, password KDFs, vetted WebAuthn/PKI/OIDC libraries, idempotency, clock policies, and permission checks at commit time.

## 22. Rollout and Migration

### 22.1. Phase 1 — Inventory

- List recovery endpoints, factors, and account classes;
- Identify owners of IdP, sessions, credential registry, and notifications;
- Measure recovery volume, failures, and support overrides;
- Locate long token TTLs, raw token storage, and shared accounts;
- Identify tenants with custom policies.

### 22.2. Phase 2 — Shadow/Audit Mode

Standardize events and the state model; run policy decisions in observation mode. Compare new policy decisions against current behavior; do not auto-block until false positives and user impacts are understood.

### 22.3. Phase 3 — Pilot

Enable for a lower-risk cohort of tenants and account classes. Test password reset, backup factors, session revocation, support workflows, and notifications. Maintain a rollback plan.

### 22.4. Phase 4 — Privileged Rollout

Enable strict policies for admins after backup authenticators, helpdesk approvals, break-glass, and alerts have been drilled. Never migrate all admins to a new flow without a verified recovery path.

### 22.5. Phase 5 — Decommission Legacy

Retire old endpoints, old token formats, and unneeded bypasses. Check for clients/versions still calling legacy flows; keep compatibility windows time-boxed and audited. Never leave legacy bypasses active indefinitely.

## 23. Operations and Incident Response

### 23.1. Dashboards

Monitor:
- Recovery requests and completions by purpose;
- Proof failures and retries;
- Token replay/expiry;
- Helpdesk approvals/overrides;
- Credential enrollments/removals;
- Session revocation latency;
- Notification delivery;
- Queue lag/outbox backlog;
- Tenant distribution;
- Privileged account recoveries.

### 23.2. Runbook

When a recovery abuse alert fires:
1. Identify transaction, subject reference, tenant, and purpose;
2. Inspect proofing/approval and source context;
3. Inspect new credentials and post-recovery sessions/tokens;
4. Determine whether account takeover occurred or requests failed;
5. Revoke relevant sessions/credentials per incident policy;
6. Notify users via verified channels;
7. Preserve evidence references;
8. Check other accounts/tenants showing the same pattern;
9. Document disposition and root cause.

### 23.3. Avoid Overreacting

Never lock an entire tenant simply because one account experienced anomalous recovery requests. Scope containment to the specific principal, session, credential, or source. Large-blast-radius actions require approval per policy.

## 24. Design Decisions and Trade-offs

| Decision | Benefit | Cost/Risk to Manage |
| --- | --- | --- |
| Generic public responses | Reduces enumeration | Less immediate user feedback; needs solid notifications |
| Stateful recovery transactions | Resists replay/races and simplifies auditing | Increases storage/state management |
| Backup authenticators | Reduces lockouts | Users must enroll and safeguard them |
| Admin approval/cooldowns | Mitigates social engineering | Slower recovery; requires support capacity |
| Outbox/reconciliation | Handles partial failures | Increases operational complexity |
| Pseudonymous telemetry | Reduces PII exposure | Requires secured mapping for investigations |
| Fail closed for sensitive actions | Protects assurance | Can lower availability during outages |
| Time-boxed degraded mode | Preserves selected functions | Requires owner, reviews, and auto-expiry |

### 24.1. Unavoidable Trade-offs

Self-service convenience, zero lockouts, phishing resistance, and low support costs cannot all be simultaneously maximized in every situation. Organizations must choose acceptable risk levels per account class and action, justifying choices with policy and evidence.

## 25. Analysis Exercise

A large tenant reports that many instructors cannot recover accounts after changing phones. Helpdesk proposes allowing MFA resets via email OTP. Simultaneously, monitoring detects several admin recoveries from new networks; the notification provider is lagging; session revocation events are delayed in one region.

**Tasks:**

1. Categorize the issues into usability, security, availability, and operational buckets.
2. Identify which account classes, if any, may use email OTP, and which actions must remain restricted.
3. Design a flow for instructors who still have a backup security key and a flow for those who lost all factors.
4. Propose a response for admin recoveries originating from new networks.
5. Determine how to handle slow notifications when the recovery transaction has already been created.
6. Design reconciliation for delayed session revocations.
7. Choose metrics/alerts to assess tenant health without introducing enumeration.
8. Write test cases for replay, races, wrong tenant, helpdesk abuse, and degraded modes.

**Analysis hints:** Do not apply one fallback method to all accounts; prefer enrolled factors meeting assurance; admins require strong proofing/approval; notification state must remain truthful; session revocation requires outbox/reconciliation; never equate email OTP with passkeys.

## 26. Recovery System Evaluation Checklist

1. **Identity:** Is the principal resolved from an authoritative source?
2. **Purpose:** Is the transaction bound to the exact purpose and action?
3. **Policy:** Are account class and assurance requirements enforced?
4. **Proof:** Are factors enrolled, valid, and verified server-side?
5. **Token:** Entropy, TTL, verifier, subject binding, and one-time use?
6. **Replay/race:** Atomic consumption and idempotency?
7. **Enumeration:** Do public responses and timing conceal account state?
8. **Helpdesk:** RBAC, purpose, approval, and separation of duties?
9. **Tenant:** Are membership/resource ownership verified in current state?
10. **Credential:** Are new/old credential states updated accurately?
11. **Session:** Are refresh tokens, sessions, and caches revoked within SLA?
12. **Notification:** Sent to verified channels, secret-free, idempotent retries?
13. **Audit:** Actor, subject, tenant, purpose, policy version, and evidence?
14. **Privacy:** Are logs, queues, tickets, and analytics data-minimized?
15. **Resilience:** Are outages/partial commits/reconciliation tested?
16. **UX/accessibility:** Are state, errors, cooldowns, and next steps clear?
17. **Monitoring:** Are abuse, completion, proof failures, and revoke latency alerted?
18. **Governance:** Owners, runbooks, exception expiries, and periodic reviews?

## 27. Case Study Conclusion

LearnSpace needs a unified recovery service orchestrating a state machine, account/action-based policies, proofing via enrolled authenticators, approvals for high-risk cases, and outbox-driven side effects. Public responses are minimized to curb enumeration; recovery artifacts bind subject/purpose/expiry and consume once; old credentials/sessions are handled per policy; tenant authorization is re-verified; helpdesk operates with narrow scope and separation of duties; audits and notifications remain traceable without storing secrets.

The solution does not assume every outage can be bypassed with a weaker factor. When no trust path satisfies assurance, the system restricts actions or fails closed gracefully. This approach preserves self-service UX for routine cases while safeguarding privileged accounts, tenant data, and workload identities in complex recovery scenarios.

A recovery system is mature when **legitimate users can regain control along a clear journey, while every identity and credential change is backed by evidence, boundaries, and revocability**.
