# Access Control for Identifying Data in Operations

## Lesson objectives

After this lesson, learners will be able to classify identifying data in OAuth 2.0/OIDC systems; determine who can access which data, for what purpose, and for what duration; design role-, attribute-, tenant-, and field-level permissions; apply least privilege, Just-in-Time (JIT) access, masking, and break-glass procedures; and build audit trails sufficient for traceability without exposing additional personal data.

This lesson belongs to the module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. The module distinguishes OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token validation, session management, consent, refresh and revocation, and attack defenses for web, mobile, and service applications. The content applies at the general protocol and security architecture level; Java-, Spring-, or Spring Security-specific content is omitted.

## Where does identifying data appear?

OAuth 2.0/OIDC systems handle many types of data that can identify or link back to a user. Data may reside in tokens, UserInfo responses, account profiles, session records, operational logs, customer support data, and analytics systems.

Examples:

- **Identifiers:** `sub`, username, email, phone number, employee ID, or customer ID.
- **Profile attributes:** Name, avatar image, address, language, birth date, or contact information.
- **Authentication information:** Authentication timestamp, method/MFA, assurance level, account status, credentials, and associated keys.
- **Session information:** Session ID, `sid`, login time, device, IP address, and session history.
- **Authorization information:** Scopes, roles, groups, consent, grants, accessed clients, and permitted resources.
- **Operational data:** Failed login events, account recovery requests, risk alerts, audit logs, and support tickets.

Not all fields carry the same sensitivity. `sub` may not directly reveal a user's name, yet it remains a stable identifier capable of correlating activity across visits. Session IDs, refresh tokens, and credentials are secrets requiring credential-grade protection. Emails or phone numbers are personal data that create risks if leaked or misused.

## Classify data before granting access

A sound access policy starts with knowing what data is stored, who owns it, why it is processed, where it appears, and the impact of exposure.

| Data category | Examples | Suggested protection level |
|---|---|---|
| Internal identifiers | Internal user ID, tenant ID, subject reference | Restrict by duty; never expose publicly unless needed. |
| Contact/profile details | Email, phone, address, full name | Purpose-bound access; mask when displaying to support or operations. |
| Sensitive attributes | Birth date, government-issued IDs, sensitive account info | Require explicit business justification, narrow field scope, approval, and enhanced auditing. |
| Credentials and tokens | Password verifiers, refresh tokens, access tokens, private keys, recovery codes | Never allow operations staff to view raw values; use secret/key management and dedicated operations. |
| Auth/session data | `auth_time`, `acr`, `amr`, `sid`, session history | Access only when needed to investigate logins, risk, or session support. |
| Audit and telemetry | Timestamp, client, outcome, correlation ID, IP | Limit viewers, retention period, and ability to link back to individuals. |

Classification must cover both raw data and derived data. A log stripped of email that still contains `sub`, IP, and timestamp can still allow linking back to a specific individual. Pseudonymization reduces direct identifiability, but does not render data anonymous in all circumstances.

## Distinguishing user/client permissions from operational staff permissions

OAuth scopes and OIDC consent primarily describe permissions a client may request or exercise in a user's context. They do not automatically grant support staff, administrators, or operations engineers permission to view profile data in internal systems.

For example, a user consenting to `profile email` for an application means the client may receive corresponding claims under OP policy. It does not mean every employee at the organization may open that user's email, address, or sign-in history in support tools.

Systems must separate at least three permission planes:

1. **Client/developer permissions:** Which scopes a client is granted and which APIs it can call.
2. **User permissions:** Which of their own data a user can view/edit or which actions they can perform.
3. **Internal operational permissions:** Which staff, administrators, auditors, or internal services can access which data to complete their duties.

These three planes interact but do not substitute for one another. An access token with `profile.read` scope is not evidence that an operations employee using an internal tool is authorized to inspect every profile.

## Principles of access control design

### Least privilege

Grant only permissions needed for a defined task. Tier-1 support staff do not need read access to all identifying attributes; they may only need to look up an account by ticket code and check verification status. Operations engineers may need endpoint statuses and error codes without viewing refresh tokens or profile contents.

Least privilege applies simultaneously across:

- **Subject:** Which person or service account has access.
- **Action:** Read, update, export, delete, revoke, or modify permissions.
- **Resource:** Which tenant, user record, session, or account group.
- **Data field:** Email, phone, address, MFA status, or credential metadata.
- **Context:** Purpose, ticket, environment, time window, and risk level.

### Separation of duties

Do not allow one individual to request, approve, execute, and erase the audit trail for a high-risk operation. For example, changing a recovery email address or unlocking a privileged account may require different people to execute and approve.

### Specific purpose

Each data access must tie to an authorized business purpose: handling a ticket, investigating fraud, resolving an incident, auditing, or fulfilling a data subject request. Never use generic reasons such as "to check" for every access.

### Time-bounded

Support permissions or access to sensitive data should expire. When a ticket closes, an incident ends, or a shift finishes, temporary access must expire or be revoked.

### Server-side enforcement

Never rely on hiding UI buttons to protect data. APIs must verify operator identity, permissions, tenant, purpose, and field scope on every request. Client-side filtering improves UX, not security boundaries.

## RBAC and ABAC in operational tools

**Role-Based Access Control (RBAC)** grants permissions by job role. For example, `support_agent`, `identity_operator`, `security_analyst`, and `privacy_auditor` hold distinct permission sets.

**Attribute-Based Access Control (ABAC)** decides based on attributes of the subject, resource, action, and environment. For example, a support agent may view profiles belonging only to an assigned tenant, when an open ticket exists, and during working hours.

The two models combine well: RBAC defines job responsibilities, while ABAC constrains resources and conditions.

| Role | Default permissions that may be granted | Boundaries to enforce |
|---|---|---|
| Support agent | Look up accounts by reference, view basic status and ticket state. | Mask email/phone; never read credentials or bulk export. |
| Identity operator | View provider, client, endpoint statuses, configs, and technical errors. | No default view of user profile contents. |
| Security analyst | Access security events and investigation data per case. | Use pseudonymous IDs when sufficient; require justification for sensitive fields. |
| Privacy officer/auditor | View audits, approvals, and compliance reports. | Typically does not need permissions to modify profiles or credentials. |
| Account administrator | Execute assigned account administration tasks. | Separate approval rights and restrict by tenant/object. |

Illustrative ABAC policy example:

```yaml
policy:
  action: identity.profile.read
  allow_when:
    subject.role: support_agent
    subject.active: true
    resource.tenant_id: subject.assigned_tenant_id
    context.ticket.status: open
    context.purpose: customer_support
  fields:
    allow:
      - display_name
      - account_status
    mask:
      - email
      - phone
    deny:
      - password_verifier
      - refresh_token
      - recovery_secret
```

This is an illustrative policy, not standard syntax. Production systems must define how missing, unknown, or unloadable attributes are handled. For sensitive data, default to deny if conditions cannot be fully evaluated.

## Tenant-scoped and resource-scoped authorization

In multi-tenant systems, checking a role alone is insufficient. A support agent with `identity.profile.read` must not be able to read profiles across every tenant.

APIs should constrain queries by permitted tenants derived from the verified operator identity. Never trust a browser-supplied `tenant_id` unless validated against server-side assignments and policies.

Example:

```text
Staff S holds role support_agent
Staff S is assigned to tenant T-17
Open ticket belongs to tenant T-17
Request asks to read account A-55 in tenant T-17
=> May proceed to field-level permission checks

If account A-55 belongs to tenant T-22
=> Deny, even though staff holds role support_agent
```

Tenant boundaries must be enforced across every access path: profile read APIs, search, exports, reports, admin tools, background jobs, and audit queries. Never filter data solely in the UI or list views.

## Field-level permissions and masking

Someone may be allowed to see part of a profile without seeing all fields. Field-level authorization limits returned data to match the task.

Display example:

| Field | Basic support | Security investigation | Privacy audit |
|---|---|---|---|
| Display name | Visible | Visible if relevant | Per audit purpose |
| Email | Partially masked | Unmasked only when necessary | Usually reference/masked suffices |
| Phone number | Partially masked | Unmasked only when necessary | Usually unnecessary |
| MFA status | General status | Event details per case | Control evidence as needed |
| Refresh token | Not visible | Never view raw value | Not visible |
| Recovery secret | Not visible | Never view raw value | Not visible |
| Sign-in history | Limited summary | Scoped by case and window | Per audit scope |

Masking may show `a***@example.com` or only the last four digits of a phone number. Masking reduces data exposure in the UI; the API itself must restrict the actual data returned. Never return the full email and use CSS to hide the middle characters.

For data staff never need to read, use controlled actions instead of displaying values. For instance, an agent can trigger resending a verification email without ever viewing the verification code or link containing the token.

## Just-in-Time access and privileged permissions

Do not grant permanent sensitive permissions to everyone merely because rare situations might occur. Just-in-Time (JIT) access allows staff to request time-bounded permissions when a valid task arises.

A JIT workflow can include:

1. Operator signs in using an individual account and appropriate MFA.
2. Submits a request specifying ticket/incident, purpose, resource, data fields, and needed duration.
3. Policy engine checks role, tenant, risk level, and approval rules.
4. Authorized approver approves if permissions exceed default baseline.
5. Temporary permissions are granted with explicit action/resource/field scopes.
6. Audits record grant, usage, extension, or revocation.
7. Upon expiration or ticket closure, permissions automatically expire.

JIT must bound both duration and the number of accessible objects. Permission to "view all accounts for 8 hours" remains overly broad if the task requires only one profile.

## Break-glass for emergencies

Break-glass is a special access mechanism when standard workflows cannot address a critical incident. It is not a shared account or a way to bypass controls.

Break-glass workflows require:

- Application only to pre-defined scenarios, such as system-wide login outages or severe account takeover mitigation.
- Strong authentication using a traceable personal identity.
- Requiring justification, incident ID, and resource scope.
- Short-lived, action-bounded grants with immutable/segregated auditing.
- Sending alerts to monitoring teams or independent approvers.
- Post-incident review: who accessed what, what data was viewed/changed, why, and whether notifications or remediation are needed.
- Revoking emergency permissions and credentials immediately after the incident ends.

When actions cannot be pre-approved, enforce independent post-hoc review per approved policy. Never erase audit records or allow break-glass users to alter their own trails.

## Accessing data via OAuth/OIDC APIs

Internal APIs backing operational tools also require a clear authorization model. Access tokens can authenticate clients or staff, but tokens are only inputs to access decisions.

An operational profile-read API should verify:

1. Valid token: signature/introspection, issuer, audience, expiration, and token type.
2. Subject identity: which staff member or workload is calling.
3. Client: which operational tool acts on the subject's behalf.
4. Permissions: role/permission matching the action.
5. Scope: whether tenant, account, ticket, or incident falls under assignment.
6. Purpose: whether the request ties to an authorized use case.
7. Data fields: return only necessary fields and apply masking.
8. Audit: log the decision and reference for investigation.

Never derive internal operational permissions from scopes users consented to for external apps. Use dedicated clients/audiences for administrative APIs and apply policies designed for internal staff.

## Accessing tokens and credentials

Tokens and credentials are not ordinary profile data. Support staff or administrators should not read raw values of access tokens, refresh tokens, client secrets, password verifiers, private keys, or recovery secrets.

Instead of exposing credentials, operational tools should offer controlled actions:

- Revoke refresh tokens or sessions by user/client/device.
- Rotate client secrets or certificates via secret/key management.
- Reset authentication workflows or issue fresh recovery flows.
- Inspect expiration, status, issuer, client reference, or `kid` without displaying full tokens.
- Inspect usage counts, issuance times, and related events in audits.

If private key operations are needed, use an HSM/KMS or signing service; staff receive permission only to invoke authorized operations, never downloading private keys to personal machines.

## User consent does not replace internal controls

Consent records a user's choice regarding a client accessing specific data or features within explained boundaries. Consent does not replace:

- The organization's lawful basis and data processing purposes.
- Internal operational staff permissions.
- Tenant and per-record access controls.
- Retention, sharing, and export restrictions.
- Obligations to protect sensitive data.

Conversely, staff having support permissions does not mean the organization may bypass user consent choices when sharing data with clients. Both decision systems serve distinct purposes and require separate controls.

## Auditing access to identifying data

Audit trails establish who accessed what data, when, under what authority, and for what purpose. Audit events should carry sufficient metadata for investigations without copying sensitive data values.

Useful fields:

| Audit field | Example |
|---|---|
| Actor | Authenticated staff/service account reference. |
| Role/permission | `support_agent`, `identity.profile.read`. |
| Client/application | `support-console`. |
| Action | `profile.read`, `session.revoke`, `email.masked_view`. |
| Resource reference | Controlled pseudonymous account reference or internal ID. |
| Tenant | Authorized tenant reference. |
| Purpose/ticket | `customer_support`, `CASE-...`. |
| Decision | Allow/deny and policy rule reference. |
| Data fields | List of read/modified field names, without necessarily storing values. |
| Timestamp/correlation | Timestamp, request ID, incident ID. |

Never log raw access tokens, refresh tokens, client secrets, passwords, recovery codes, or full profiles in audit logs. If proving a value changed is required, store metadata, hashes, or references per appropriate design instead of copying sensitive contents.

Audit stores require tamper resistance, viewer access control, synchronized clocks, and bounded retention. Read access to audits must also be controlled; audit metadata can reveal user behavior and relationships.

## Minimizing data in logs and telemetry

Logs, traces, crash reports, and metrics are often accessible to broader teams than profile databases. Thus, they are common sources of over-exposure.

Best practices:

- Redact `Authorization`, `Cookie`, `Set-Cookie`, token endpoint form bodies, and sensitive headers.
- Never log ID tokens, access tokens, refresh tokens, authorization codes, PKCE verifiers, or DPoP proofs.
- Minimize logging email/phone; use account references or pseudonymous values when sufficient.
- Never put high-cardinality user IDs, emails, or session IDs into metric labels.
- Govern access to traces and crash reports as sensitive operational data.
- Set distinct retention for authentication logs, audits, and telemetry.
- Maintain processes to delete or restrict access if logs accidentally capture personal data.

Do not rely on unkeyed hashes of emails/phones as a default anonymization technique: value spaces are predictable and prone to reversal. When pseudonymization is needed, use random identifiers or keyed HMAC with managed keys, while limiting linkability.

## Access requests and permission lifecycles

Operational permissions need a lifecycle similar to credentials:

```mermaid
flowchart TD
    A[Task or ticket arises] --> B[Request access and state purpose]
    B --> C[Evaluate actor, tenant, resource, and fields]
    C --> D{Eligible?}
    D -- No --> E[Deny and record audit]
    D -- Yes --> F{Approval required?}
    F -- Yes --> G[Authorized approver approves]
    F -- No --> H[Grant bounded permissions]
    G --> H
    H --> I[Access and record audit]
    I --> J[Expire or ticket closes]
    J --> K[Revoke permissions and review]
```

Permission governance workflows should include:

1. **Request:** Explicitly state purpose, data, action, tenant, ticket, and duration.
2. **Approval:** Identify approvers by sensitivity and separation of duties.
3. **Grant:** Issue scoped, time-bounded permissions.
4. **Use:** Enforce server-side authorization on every request.
5. **Monitor:** Detect anomalous access, large exports, or out-of-hours/out-of-scope behavior.
6. **Revoke:** Auto-expire, close ticket, role change, offboarding, or incident.
7. **Review:** Periodically review standing privileges, inactive accounts, and exceptions.

## Example: handling a ticket where a user did not receive a verification email

A support agent receives a ticket from a user reporting they did not receive a verification email.

A design that avoids letting the agent view the full profile or verification token:

1. The agent signs into the support console with an individual identity and MFA.
2. The ticket is bound to a specific account reference and tenant.
3. The API verifies the agent is assigned to the tenant and the ticket is open.
4. The UI displays a shortened name, masked email, and email verification status.
5. The agent can trigger resending the email via an authorized server-side action; never viewing the verification code or tokenized link.
6. The system records an audit event: actor, ticket, account reference, action `verification_email.resend`, outcome, and timestamp.
7. When the ticket closes, temporary access expires.

If viewing the full email is needed for verification, the agent submits a justified field-level access request; policy may require approval or extra verification. Every data unmasking event is audited.

## Example: investigating suspicious logins

The security team investigates an account with multiple failed login attempts. They need to inspect events, devices, IPs, and related sessions, without viewing passwords, refresh tokens, or full profile details.

Workflow:

1. Open an incident and identify the account reference/tenant.
2. Grant JIT permissions to `security_analyst` for the investigation window.
3. APIs return login history and session metadata scoped to the incident time window.
4. Email/phone are masked; raw credentials and tokens are never returned.
5. If sessions must be terminated, the analyst invokes `session.revoke` within approved scope.
6. Audits record revoked sessions and policy decisions.
7. When the incident closes, JIT permissions are revoked and investigation findings are retained per retention policy.

## Common design mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Treating `profile` consent as staff permission to view profiles | Confusing client permissions with internal permissions. | Separate client authorization, user authorization, and staff access. |
| Granting tenant-wide access to support agents | Staff can view data outside their assignments. | Enforce tenant, ticket, and resource bindings server-side. |
| Hiding fields only in the UI | APIs still return raw data. | Backend field-level authorization returning only permitted fields. |
| Granting sensitive permissions permanently | Increases abuse risk and obscures purpose traceability. | Use JIT, expirations, and proper approvals. |
| Using shared support accounts | Cannot attribute actions to individuals. | Individual identities, MFA, and per-actor auditing. |
| Letting staff view raw tokens/secrets | Credentials can be copied and misused. | Provide revoke/rotate actions without displaying secrets. |
| Logging full ID tokens or UserInfo responses | Expands exposure of personal data and credentials. | Redact, minimize data, and restrict log access. |
| Using email as the sole audit key | Emails change or collide; mis-links profiles. | Use internal references and issuer-scoped subjects where appropriate. |
| Not expiring temporary permissions | JIT permissions become permanent privileges. | Automatic expiry and periodic reviews. |
| Break-glass without post-incident review | Emergency mechanism can be abused. | Record incidents, alert, independent approval/review, and revoke. |
| Unkeyed email hashing treated as anonymous | Vulnerable to dictionary reversal. | Use pseudonymous IDs or keyed HMAC with managed keys. |
| Auditing only data reads, not exports/updates | Insufficient evidence of data usage. | Audit reads, exports, updates, revocations, denials, and admin actions. |

## Identifying data access control checklist

- Is data classified by sensitivity, purpose, and lifecycle?
- Are client permissions, user permissions, and internal operational permissions separated?
- Does each role have a minimal permission set, an owner, and periodic review?
- Are permissions bounded by tenant, resource, action, and data field?
- Do APIs enforce server-side policy checks on every request?
- Are sensitive fields masked or omitted from responses when unnecessary?
- Can sensitive permissions be granted JIT with expiration and proper approval?
- Does break-glass require justification, incident ID, MFA, alerts, auditing, and review?
- Can staff perform actions without viewing raw tokens/secrets?
- Do audits log actor, purpose, resource reference, action, decision, and timestamp?
- Do logs/traces/metrics exclude unnecessary tokens, credentials, and personal data?
- Are retention, deletion, access restrictions, and leaked-log runbooks established?
- Do permissions automatically revoke on ticket closure, expiration, role change, or offboarding?
- Are anomalous accesses, bulk exports, and out-of-scope behaviors monitored?

## Self-check

1. Why does `sub` still require protection even though it does not directly contain a name or email?
2. How does a `profile email` consent scope differ from internal permissions for support staff?
3. How can RBAC and ABAC work together to restrict profile access by tenant and ticket?
4. Why is UI masking insufficient if the API still returns raw data?
5. What steps does JIT access require, and why must permissions auto-expire?
6. How does break-glass differ from a shared administrative account?
7. Which metadata should audit events store, and which values must be avoided?
8. Why is an unkeyed hash of an email not always anonymous?
9. How can support staff resend a verification email without viewing the verification token or code?
10. When an employee changes teams or leaves the company, how must the system handle permission lifecycles?

Operational access control for identifying data must tie permissions to the right person, purpose, resource, data field, and duration. Separate client permissions from internal staff permissions, enforce server-side policies, grant sensitive access just in time, maintain controlled audits, and keep raw tokens/credentials out of support tools. This enables organizations to run operations while reducing over-privileged access and personal data leakage.
