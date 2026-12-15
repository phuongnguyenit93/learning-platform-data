# Registration endpoint

## Lesson objectives

After this lesson, you can identify identity creation and account registration endpoints in the attack surface, distinguish self-service registration, invitations, SSO registration, and provisioning from external systems, and evaluate identity verification, initial privilege assignment, and tenant binding. You will also know how to reduce automated abuse, prevent account information disclosure, protect verification tokens, monitor the registration lifecycle, and test workflows within an approved scope.

## 1. What is a registration endpoint?

A **registration endpoint** is an interface or API that accepts requests to create an identity, account, user profile, or associate a user with an organization. The endpoint may serve a website sign-up form, mobile app, tenant invitation, identity provider registration, or automated provisioning workflow.

Examples of related endpoints and flows:

- Registering a new account, such as `POST /register` or `POST /api/users`.
- Initiating email or phone number verification.
- Confirming an email address, phone number, or organization invitation.
- Accepting an invitation, creating a membership, or completing a profile.
- Registering or linking an account via OpenID Connect/SAML SSO.
- Just-in-Time (JIT) account creation on first SSO login.
- Provisioning or synchronizing identities from a user management system, such as SCIM.
- Creating a service account or workload identity through an administrative workflow.

A registration flow may span multiple endpoints, services, and dependencies: client interface, API gateway, identity service, email/SMS provider, identity provider, tenant service, database, and anti-fraud systems. Each handoff point can introduce distinct risks.

Registration is a critical security operation because it creates a new identity and often grants initial access rights. If the workflow allows the sender to self-select a role, tenant, or verification status, a flaw can result in forged accounts, privilege escalation, or access to another organization's data.

## 2. Registration models and trust boundaries

Not every application opens public registration. It is essential to determine the actual model because each model carries different assumptions and controls.

| Model | How it works | Risks to watch for |
|---|---|---|
| Self-service registration | Users submit information themselves to create an account | Bots, spam, email spoofing, enumeration, and overly broad initial permissions |
| Invitation-based registration | Authorized users send invitations; recipients accept to join | Exposed tokens, wrong tenant/role invitations, invitation reuse |
| Enterprise SSO / JIT | Accounts are created when users log in via an enterprise IdP | Trusting wrong issuer, faulty account linking, overly broad claim or group mapping |
| Admin-provisioned | Administrators or operations teams create accounts | Admin privilege abuse, lack of approvals and audit trail |
| SCIM / automated provisioning | Source systems create, update, or disable identities via API | Exposed provisioning tokens, faulty mapping, and inconsistent permission sync |
| Service/workload identity | Technical workflows create identities for apps or workloads | Long-lived secrets, ownerless identities, and excessive privileges |

Trust boundaries typically appear when registration data flows from users to the identity service, when an email or phone number is verified, when an invitation is redeemed for membership, or when claims from an external IdP are used to create an internal account.

A verified email should not be treated as complete proof of real-world identity. Email verification primarily proves the registrant could receive messages at that address at the time of verification. Services requiring higher identity assurance must define identity proofing levels commensurate with business risk and purpose.

## 3. Registration lifecycle and control points

A self-service registration workflow typically includes receiving the request, validating input, creating a pending record, sending a verification message, confirming control of the communication channel, finalizing the account, and granting initial permissions.

```mermaid
flowchart TD
    A[User submits registration request] --> B[Validate input and anti-abuse checks]
    B --> C{Valid request?}
    C -->|No| X[Reject or generic response]
    C -->|Yes| D[Create pending registration]
    D --> E[Generate verification token]
    E --> F[Send email/SMS]
    F --> G[User confirms]
    G --> H[Verify token, purpose, and expiry]
    H --> I{Valid token?}
    I -->|No| Y[Reject and record]
    I -->|Yes| J[Finalize account and assign least privilege]
    J --> K[Audit, notify, and monitor]
```

At each step, determine:

- Who submits the request and how their identity is verified.
- What data is received, stored, or sent to third parties.
- Account state before and after the operation.
- What permissions or memberships are created.
- What tokens, verification codes, or secrets are issued.
- Failure conditions, retries, expiration, and revocation.
- Which events are logged and who is accountable.

Not every system needs email verification before creating an account record. However, `pending`, `verified`, `active`, `suspended`, and `disabled` states must be clearly distinguished; access permissions must depend on confirmed state and policy.

## 4. Key risks of registration endpoints

### 4.1. Account enumeration

Account enumeration occurs when registration responses reveal whether an email address or username already exists. For example, an endpoint returns "email already registered" for an existing account and "registration successful" for a non-existing address. Attackers can exploit this difference to build an account list.

Disclosure signals are not limited to response body text. Status codes, response sizes, processing times, email-sending behavior, or differences in subsequent steps can also leak account status.

Mitigations:

- Use generic responses, such as stating that if the information meets eligibility criteria, further instructions will be sent.
- Keep response behavior and timing reasonably consistent where possible.
- Do not publicly confirm whether an email has an account in registration, recovery, or invitation flows.
- Rate limit lookup frequency and monitor probing across many addresses.
- Provide specific guidance to users via a verified channel.

Not every product needs to completely hide account status in all cases. The decision must balance privacy, usability, and risk; if disclosure is necessary, explicitly define authorized audiences and appropriate channels.

### 4.2. Automated signup, spam, and resource abuse

Bots can create bulk accounts to send spam, abuse trials, consume resources, distribute content, or inflate email/SMS costs. A public registration endpoint can become a drain on CPU, databases, verification codes, and provider quotas.

Common controls:

- Multi-signal rate limiting by IP, subnet, device/session, contact address, and tenant.
- Limits on email/SMS resend counts, cooldown timers, and periodic budgets.
- Detection of anomalous signup patterns, high velocity, or multiple accounts sharing traits.
- Risk-based CAPTCHA or interactive challenges with accessible alternatives.
- Requiring email/phone verification before granting valuable privileges or trial access.
- Quotas on free resources and monitoring provider costs.
- Mechanisms to block, delay, or manually review high-risk signups.

IP-only rate limiting can impact users behind shared networks or fail against distributed bots. Combining multiple signals and tuning to context reduces both abuse and false positives. CAPTCHA is a supporting layer, not a replacement for rate limiting, identity verification, or business controls.

### 4.3. Verification bypass and token abuse

Email or SMS verification helps prove control over a communication channel. If tokens are weak, predictable, reusable, or unbound to the intended purpose, another party may verify on behalf of the account owner or accept unintended invitations.

Verification tokens must:

- Be generated using a cryptographically secure random source with adequate entropy.
- Bind to the exact account or registration request, exact channel, and exact purpose.
- Be short-lived and single-use.
- Be stored hashed or with equivalent protection where appropriate.
- Be invalidated after use, expiration, contact address change, or replacement by a new request.
- Be verified and consumed atomically so two concurrent requests cannot both redeem the token.
- Never be logged in plaintext to logs, analytics, or third-party tracking systems.

Verification links often embed tokens in URLs. Limit leakage through access logs, browser history, referrers, and third-party scripts. One pattern is exchanging the token for verification state at a dedicated endpoint and then redirecting to a clean URL; the verification page should not load analytics or third-party assets before processing the token.

Some email security systems automatically open or scan links. Therefore, design confirmation steps so link prefetching does not inadvertently complete sensitive actions or consume invitations before the user actually accepts. A confirmation page requiring explicit user action can be displayed before finalizing membership or impactful actions.

### 4.4. Mass assignment and self-assigned privileges

Mass assignment occurs when the backend binds multiple request fields directly into a model or database record without restricting allowed fields. If clients can submit `role`, `isAdmin`, `emailVerified`, `tenantId`, `accountStatus`, or `billingPlan`, they may influence attributes restricted to the server or administrators.

Safeguards:

- Use an allowlist of permitted input fields per endpoint.
- Assign roles, verification status, account status, and admin privileges server-side per policy.
- Derive the tenant from a verified invitation or trusted context rather than trusting arbitrary values in the body.
- Check the inviter's permissions when creating memberships or invitations.
- Separate DTO/input models from database entities to prevent bulk binding.
- Log audit events when roles, tenants, or account statuses change.

New accounts should receive least-privilege access fitting the product model. Never grant administrative roles or tenant-wide access simply because a user selected an account type in a form.

### 4.5. Invitation abuse and tenant confusion

Invitations can grant membership in an organization or tenant. If a token is not bound to the tenant, recipient, role, and inviter, invitations might be accepted into the wrong organization or grant unintended privileges.

Invitations should bind to:

- Target tenant or organization.
- Recipient address or specific identity per policy.
- Role and permission scope chosen by an authorized inviter.
- The inviter and their permissions at creation time.
- Expiration, status, and a single-use identifier.
- Cancellation, replacement, or revocation conditions.

Upon acceptance, the server must retrieve the tenant and role from the verified invitation record, validate that the invitation is active, and check that the recipient meets criteria. Never trust tenant ID or role values sent back by the client. For forwarded emails, decide whether someone else is allowed to redeem the invitation or if it must strictly bind to the original recipient address.

### 4.6. SSO and faulty account linking

SSO registration can automatically create accounts on first login. Risks arise when the application trusts claims from an unauthorized issuer, fails to validate audience, state, or nonce, or automatically links accounts based solely on unverified emails.

For OpenID Connect, validate token signature, issuer, audience, expiration, nonce, and flow claims. Stable user identity should generally bind to the issuer and subject pair (`iss` + `sub`) per policy. When linking to an existing account, verify control over both identities through an explicit workflow; never merge automatically solely because two profiles share an email string.

Group or role claims from an IdP must be mapped via an allowlist and verified against the issuing source. A group name supplied by an external IdP does not automatically equate to an internal administrative role.

### 4.7. Race conditions, replay, and duplicate registration

Two concurrent requests can both pass an "email does not exist" check and create duplicate records. A token can be submitted concurrently across multiple requests if its usage state is not updated atomically. Repeated requests can send multiple emails or create multiple memberships.

Enforce unique constraints in the database for unique identifiers, use transactions or atomic operations for token consumption, apply idempotency keys where suitable, and handle retries safely. Never rely solely on pre-write existence checks because state can change between checking and record creation.

## 5. Data design and account state

Registration should produce explicit states rather than treating every successful request as a fully active account.

Example states:

| State | Meaning | Appropriate permissions |
|---|---|---|
| Pending | Request received but verification incomplete | No access to functions requiring a verified identity |
| Verified | Channel or required proofing step verified | Grant permissions only per subsequent policy |
| Active | Account eligible for use | Least privilege per role and tenant |
| Invited | Invitation pending recipient acceptance | No active membership yet |
| Suspended | Paused due to policy or investigation | Disallow login or actions per policy |
| Disabled | Deactivated | Do not issue new sessions or privileges |
| Deleted/retired | Processed per lifecycle policy | Cannot reuse identity in a confusing manner |

State transitions must occur via authorized actions and generate audit logs. For instance, users must not be able to submit `emailVerified: true` or `status: active` to bypass the workflow. Separately track account status, contact address verification status, membership status, and identity proofing status; they may differ.

## 6. Privacy and minimizing registration data

Registration forms often collect email, name, phone number, organization, country, or verification details. Over-collection increases impact if databases, logs, or vendors are compromised.

Principles to apply:

- Collect only fields required for account creation and defined legal/business needs.
- Clearly state purpose, retention period, and how users manage their data.
- Avoid requesting sensitive data without a clear need and valid basis.
- Protect data in transit, at rest, in backups, and in logs.
- Avoid forwarding full registration data to analytics or third-party tools unnecessarily.
- Establish procedures to delete or anonymize abandoned registrations per policy.
- Restrict which personnel and service accounts can read registration data.

Error messages should be helpful without exposing other accounts' data. Logs should capture event ID, result, source, and correlation ID; avoid logging passwords, verification tokens, session cookies, or unnecessary personal information.

## 7. Inventorying registration endpoints

Each identity creation flow should be recorded as an asset in the identity attack surface inventory.

Required fields:

| Field | Purpose |
|---|---|
| Endpoint/Flow ID | Stable identifier of the registration flow |
| URL and method | Address, HTTP method, or protocol |
| Registration model | Self-service, invitation, SSO/JIT, admin, SCIM, or workload |
| Exposure | Internet, partner, internal, or privileged |
| Accepted identity attributes | Email, phone, issuer/subject, group, or device identity |
| Verification/proofing | How the channel or identity is verified |
| Account state transitions | States and transition conditions |
| Initial roles/tenant | Rules for initial privilege and organization assignment |
| Token lifecycle | Token type, expiry, one-time use, revocation, and storage |
| Abuse controls | Rate limits, quotas, CAPTCHA/risk checks, and review |
| Dependencies | Email/SMS, IdP, tenant service, database, and fraud service |
| Owner | Team owning the identity flow and data |
| Logging/alerts | Logged events and alerting rules |
| Last verified | Timestamp and evidence of most recent verification |

Illustrative record example:

```yaml
flow_id: ID-SELF-SIGNUP-01
endpoint: /api/v1/registration
method: POST
registration_model: self_service
exposure: internet
verification: email_one_time_token
initial_state: pending
activation_condition: verified_email_and_policy_check
initial_role: customer
tenant_assignment: server_controlled
token_policy:
  single_use: true
  short_lived: true
  stored_as_hash: true
abuse_controls:
  rate_limit: enabled
  resend_cooldown: enabled
  risk_review: enabled
dependencies:
  - identity-service
  - email-provider
owner: identity-platform-team
last_verified: 2026-11-15
```

This is a structural example. Never store real tokens, passwords, sessions, or real personal data in the inventory.

## 8. Controlled testing of registration endpoints

Testing must clearly define the domain, endpoints, environment, test account types, tenants, mocked email/SMS providers, rate limits, and permitted operations. Never send bulk emails/SMS to real users, never create junk accounts in production, and never use personal address lists outside scope.

A safe testing process:

1. **Confirm scope:** check endpoints, environment, owner, test accounts, and test data.
2. **Map the flow:** trace requests, validation, tokens, email/SMS, verification callbacks, account state, and role assignment.
3. **Test input:** verify the server accepts only allowed fields, enforces size limits, and validates format/values.
4. **Test enumeration:** compare responses for new vs. existing test addresses, including status codes, bodies, and notification behavior.
5. **Test tokens:** verify expired, reused, wrong-purpose, wrong-account, and concurrent token requests are handled safely.
6. **Test initial privileges:** submit disallowed role/tenant/status values using test data and confirm the server ignores or rejects them.
7. **Test invitations/SSO:** verify tenant, recipient, issuer, audience, state, nonce, and role mapping within approved scenarios.
8. **Test abuse controls:** evaluate rate limits, cooldowns, quotas, and responses to controlled automated signup patterns.
9. **Test auditing:** confirm events are properly logged without storing plaintext tokens or sensitive data.
10. **Retest:** verify remediation changes and update inventory, owner, and evidence.

Prefer verification via configuration review, code review, test harnesses, and sandbox email/SMS. If runtime testing is necessary, use a small number of test accounts and stop at agreed thresholds. Never test others' credentials, take over real accounts, or generate service-impacting load.

## 9. Detecting, monitoring, and responding to abuse

Events worth monitoring include:

- Spikes in registration or verification requests.
- Multiple contact addresses submitted from the same IP, device, or behavioral pattern.
- Excessive email/SMS resends or abnormal provider cost increases.
- Expired, invalid, replayed, or context-anomalous verification tokens.
- Accounts created with out-of-policy roles, tenants, or attributes.
- High volumes of invitations created or accepted in a short period.
- Unexpected changes in IdP group/role mappings.
- Service account or workload identity creation outside approved workflows.
- High numbers of incomplete pending registrations or newly created accounts exhibiting abuse.

When detected, determine affected accounts and tenants, pause or throttle the account creation flow if needed, revoke related tokens/invitations, disable risky accounts per procedure, preserve logs, and investigate the root source. If an IdP or provisioning token/credential is suspected of compromise, coordinate with the owner to rotate or revoke it and review accounts created during the exposure window.

Do not rely solely on registration volume to lock out users. Combine multiple signals, apply step-up verification when needed, and maintain false-positive handling to avoid blocking legitimate users.

## 10. Example: customer registration and employee invitations

Suppose a SaaS platform supports two flows: customer self-registration and administrator invitations for employees into a tenant.

**Customer flow:** the user submits email and password; the server validates input, creates a `pending` record, sends a verification email, and activates the account only after a valid token. New accounts receive the default `customer` role. The tenant is created by server rules or linked via a verified workflow; the client cannot self-assign an admin role.

**Invitation flow:** an administrator authorized to invite users into a specific tenant selects a role within their allowed delegation set. The server stores tenant, recipient email, role, inviter, expiration, and token status. When accepted, the server verifies the token is active, matches the recipient per policy, and confirms the inviter still holds necessary privileges. Membership is created from the invitation record, never taking role or tenant from the acceptance request.

The security team tests using two test tenants. They verify a tenant A invitation cannot create membership in tenant B, role cannot be altered in the acceptance request, tokens are single-use, and resending does not spawn duplicate memberships. For customer registration, responses for new and existing emails do not disclose account status beyond defined policy.

## 11. Change tracking and lifecycle management

Registration flows change when adding login methods, changing email providers, updating tenant policies, adding roles, integrating IdPs, or updating proofing requirements. Such changes must be reviewed as changes to the identity attack surface.

Track:

- New endpoints or registration methods.
- New data fields collected or sent to third parties.
- Changes to token format, expiry, one-time use, or verification flows.
- Changes to default roles, tenant assignment, or inviter permissions.
- Changes to IdPs, issuers, audiences, group claims, or account linking.
- Changes to rate limits, CAPTCHA, quotas, and risk scoring.
- Changes to account states or activation conditions.
- Changes to SCIM scopes, provisioning tokens, and service account privileges.
- Changes to retention policies, account deletion, and handling of abandoned signups.

Schema/API diffs, policy diffs, and role-mapping checks can be integrated into CI/CD. Any change affecting initial privileges, tenants, or verification methods should have an owner and approval evidence. When retiring a registration method, disable endpoints, revoke related tokens and credentials, update documentation, and handle remaining invitations or pending records.

Metrics to monitor include:

- Percentage of registration flows with documented owners, threat models, and policies.
- Number of expired or incomplete pending accounts.
- Rate of expired, replayed, or rejected verification tokens.
- Email/SMS send counts per account, IP, or time interval.
- Number of new accounts created with privileges outside baseline.
- Number of expired, revoked, or anomalously accepted invitations.
- Number of accounts created via SSO/JIT and provisioning per IdP.
- Time to detect and mitigate an automated registration wave.

Metrics need clear definitions and thresholds aligned with the business model. High registration failure rates can indicate bots, or email delivery issues or user errors; cross-reference with telemetry and provider feedback.

## 12. Common mistakes

- **"Verified email means identity is proven."** It primarily proves control of the email address at the time of verification.
- **"An unpredictable verification URL is enough."** Tokens must bind to the exact purpose, account, and expiration, be single-use, and be revocable.
- **"CAPTCHA stops all bots."** CAPTCHA is just one signal; rate limits, quotas, risk analysis, and monitoring are required.
- **"Users can pick their role during registration."** Initial roles and permissions must be assigned server-side per policy.
- **"Invitations are emailed so only the recipient can use them."** Emails can be forwarded or compromised; bind tokens and recipients per policy.
- **"Same email means SSO accounts can be auto-merged."** Account linking must verify issuer, subject, and control of both identities.
- **"Checking if email exists before inserting prevents duplicates."** Unique constraints and atomic operations are required to handle race conditions.
- **"Disabling registration removes the entire attack surface."** Invitations, SSO/JIT, SCIM, admin provisioning, and service identities can still create identities.
- **"Logging full requests improves investigation."** Logs can expose passwords, tokens, and personal data; log minimal events and redact data.

## 13. Registration endpoint review checklist

- [ ] Are self-service, invitation, SSO/JIT, admin, SCIM, and service identity flows all listed?
- [ ] Does each endpoint have a clear owner, environment, exposure, and dependencies?
- [ ] Is registration data minimized for purpose with a retention policy?
- [ ] Do responses avoid disclosing account status beyond policy?
- [ ] Are multi-dimensional rate limits, quotas, resend cooldowns, and bot controls enforced?
- [ ] Are verification tokens sufficiently random, bound to purpose/account, expiring, single-use, and revocable?
- [ ] Are tokens protected from logs, referrers, analytics, and email prefetchers?
- [ ] Does the backend allowlist input fields and prevent clients from setting role, tenant, verified, or status?
- [ ] Are invitations bound to tenant, recipient, role, inviter, and expiration?
- [ ] Does SSO verify issuer, audience, signature, state, nonce, and secure account linking?
- [ ] Are unique constraints, transactions/idempotency, and replay/race-condition controls in place?
- [ ] Are privileges for pending, verified, active, suspended, and disabled accounts clearly enforced?
- [ ] Do logs and alerts detect abuse without storing secrets or raw sensitive data?
- [ ] Does testing use approved accounts, tenants, and sandbox providers within scope?
- [ ] Are endpoint, role, tenant mapping, and verification flow changes reviewed and updated in the inventory?

## Conclusion

Registration endpoints create identities and initial access rights, so they must be treated as a critical part of the identity attack surface. By thoroughly inventorying self-service, invitation, SSO, and provisioning flows; protecting verification and tokens; assigning roles/tenants server-side; controlling abuse; and tracking account state, teams can reduce forged accounts, prevent privilege misassignment, and maintain secure registration workflows throughout the system lifecycle.
