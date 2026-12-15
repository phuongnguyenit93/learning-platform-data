# Shared Accounts: An Anti-Pattern in IAM Identity Lifecycle Management

## 1. Context and Objectives

In Identity and Access Management (IAM), a foundational principle is that **every human action must be attributable to an identifiable individual identity**. From the moment a person joins (Joiner), changes roles (Mover), until they leave the organization (Leaver), the system must know precisely who holds which permissions, why those permissions were granted, and when they must be revoked.

A **shared account** occurs when two or more people sign in, operate, or perform tasks using the **same login identity** of an application/system—for example, an entire support team using `support-admin` and sharing the same password. This practice may feel convenient, but it breaks the link between the *actual actor* and the *recorded action*.

After this lesson, readers will be able to:

- Identify human shared accounts and distinguish them from permission groups, service identities, and break-glass accounts.
- Explain the consequences for traceability, MFA, SSO, RBAC/ABAC, auditing, and the Joiner–Mover–Leaver workflow.
- Propose ways to migrate applications to individual accounts while applying compensating controls when legacy systems do not yet support them.
- Establish detection indicators, acceptance criteria, and review processes to prevent residual access.

## 2. Where Exactly Does the Anti-Pattern Occur?

Within a working session, there are three distinct concepts:

1. **Actual user (human actor):** the individual performing the action, such as employee An.
2. **Identity/principal:** the subject authenticated and authorized by the system, such as `an.nguyen` or `ops-admin`.
3. **Credentials and session:** passwords, keys, MFA, tokens, session cookies, or access tickets used to prove and maintain that identity.

The core problem is **multiple human actors sharing a single interactive principal**. Password sharing is a common implementation, but even if each person goes through an individual SSO portal and is then mapped to the same `admin` user in the target application, the application's logs can still lose information about the actual actor.

| Scenario | Is it a shared-account anti-pattern? | Reason |
|---|---|---|
| An and Binh both sign in to `ops-admin` using the same credentials | **Yes** | The application sees only one principal for two people |
| An and Binh have individual accounts and both belong to the IdP group `operations` | **No** | The group shares *permissions*, while each activity still carries an individual identity |
| Each person signs in via SSO, but the application merges everyone into `local-admin` | **Equivalent risk** | Must verify the ability to attribute target activity to the real person |
| An automated backup job uses its own workload identity, with no interactive human sign-in | **Not by default** | This is a non-human identity; owner, permissions, and keys must still be controlled |
| An emergency account is stored in a secure vault and accessed only under controlled procedures | **Governed exception** | Restricted purpose; must have retrieval audit trails, alerts, and reviews |

**Important distinction:** sharing a *role* or *group* is a normal RBAC mechanism; sharing a *login identity* undermines accountability. A service account may be used by a workload or a clearly designed set of components, but that is not a valid reason for multiple employees to use it as a personal account.

## 3. Why Do Shared Accounts Create Risk?

### 3.1. Loss of Accountability in Audits

If logs record only `principal=ops-admin` and action `DELETE_USER`, the organization cannot confirm whether An or Binh deleted the user. IP addresses, timestamps, or workstation IDs can assist investigations, but they do not always identify the human actor—especially when using VPNs, jump hosts, shared sessions, or NAT.

Audit processes typically require a chain of evidence: **requester → approver → login/session → used permission → application action**. Shared accounts break this chain at the identity link.

### 3.2. Revocation Under Joiner–Mover–Leaver Becomes Unreliable

| Stage | With individual accounts | With shared accounts |
|---|---|---|
| **Joiner** | Verify the individual; create a dedicated principal in the IdP; assign groups/roles based on job function | Send a password or token already known by many people; lacks individual provisioning records |
| **Mover** | Remove old groups/roles and grant new permissions by role; check active sessions | A person transferring departments can continue using the team's old credential |
| **Leaver** | Disable the identity, terminate sessions, revoke tokens/keys and related permissions | Disabling the individual's account in the IdP does not necessarily invalidate the shared credential |
| **Periodic review** | Reconcile each individual against business need and approver | Managers may see only one account without knowing everyone using it |

**Changing a shared password after someone leaves reduces only part of the risk.** That person may still hold tokens, cookies, API keys, SSH keys, or active sessions; the new password may also be shared again. All valid access paths must be inspected and revoked.

### 3.3. MFA, SSO, and Access Conditions Are Hard to Enforce

- **MFA:** if multiple people share a single OTP device, recovery codes, or an authenticated session, the authentication step is weakened. MFA bound individually to each person is far more reliable.
- **SSO/IdP:** an IdP can manage users well, yet cannot fix the issue when the target application still uses a shared principal or accepts local logins outside SSO.
- **SCIM:** SCIM synchronizes account and group lifecycles from the IdP to applications; if everyone still uses a shared account not managed per individual, provisioning/deprovisioning cannot handle individual revocation.
- **RBAC/ABAC:** roles, department attributes, job levels, devices, and context are meaningful only when the system knows the true subject. A shared principal often has to receive the **union of permissions** of multiple people, easily leading to over-privilege.
- **Session control:** it is difficult to determine who needs to be blocked, who can continue, and which sessions must be invalidated without disrupting the entire team.

### 3.4. Expanded Blast Radius When Secrets Leak

A credential distributed to many people typically has many copies: group chats, notes, configuration files, personal password managers, or pipelines. When the secret leaks, defenders struggle to determine who has seen it and cannot rotate it without disrupting dependent users or services.

## 4. Real-World Scenario: The Operations Team's `ops-admin` Account

Suppose an order management application has a single `ops-admin` user with permissions to create refund orders and modify configuration. Three employees—An, Binh, and Chi—all use that user:

1. **Month 1 – Joiner:** Chi joins the team and is sent the `ops-admin` password via group chat. There is no direct permission grant record for Chi in the application.
2. **Month 3 – Mover:** Binh transfers to another department. Binh's old IdP group is removed, but Binh still knows the application's local credential.
3. **Month 4 – Leaver:** An leaves the company. An's personal account is locked, but active `ops-admin` sessions are neither inventoried nor terminated.
4. **Month 5 – Incident:** an anomalous refund order is created at 22:15. Logs record only `actor=ops-admin`; all three people had potential access.

Example of a log insufficient for accountability:

```text
2026-05-10T22:15:03Z actor=ops-admin action=REFUND_CREATE order=O-2048
```

Once each person has an individual principal, the event can be linked to the subject and authorization decision:

```text
2026-05-10T22:15:03Z actor=chi.tran action=REFUND_CREATE order=O-2048
  session=s-982 request=r-551 role=refund-operator decision=allowed
```

The second log **improves traceability**, but authentication logs, retention policies, log integrity, and event correlation are still needed for a complete investigation. The `actor` in the application must also come from trusted authentication rather than a client-supplied header.

## 5. Common Root Causes and Detection Indicators

Shared accounts often arise because legacy applications support only one admin user; teams share accounts to save provisioning time; license restrictions; vendors supporting only one integration account; slow access request processes; or incident handling relying on "hand-me-down" passwords. An account originally created to run a service can also gradually turn into a manual login account.

Indicators worth investigating:

- Accounts named `admin`, `team`, `support`, `shared`, `operator`, or `svc-*` whose credentials are known by multiple people. **Names are only hints, not conclusive proof.**
- A user account appearing across multiple devices, locations, or concurrent sessions with anomalous activity patterns.
- No identifiable **single business owner** and technical administrator for a privileged account.
- Evidence of granting/revoking access relying on "sent password to the group" instead of tickets, approvals, and specific user subjects.
- Local accounts remaining active after a user is disabled in the IdP; tokens or sessions not revoked upon termination.
- Service identities having interactive logins; the same secret appearing in multiple scripts, servers, or code repositories.
- Application logs recording all high-risk operations under a single account name with no session ID correlating to the human actor.

Assessments must rely on **corroborating evidence**: application configuration, provisioning workflows, PAM/vault records, IdP data, authorized user lists, and system logs. Do not automatically conclude a violation merely because one user operates from multiple machines.

## 6. Alternative Architecture: Individual User Identities, Shared Permissions

The target design properly connects the workforce lifecycle to identities and access sessions:

```mermaid
flowchart TD
    HR[HR or workforce identity source] --> JML[Joiner / Mover / Leaver]
    JML --> IDP[IdP: individual accounts, MFA, groups]
    IDP --> SSO[SSO: per-person sign-in]
    IDP --> SCIM[SCIM / provisioning: create, update, disable]
    SSO --> APP[Application: authenticates individual identity]
    SCIM --> APP
    POLICY[RBAC / ABAC / approval / JIT] --> APP
    APP --> AUDIT[Audit: actor, session, action, decision]
    IDP --> AUDIT
    JML --> AUDIT
```

**Joiner:** verify the person, create an individual account in the IdP, enforce MFA, assign least-privilege groups/roles; create the application user via SCIM or a supported mechanism; ensure SSO can pass a stable identifier to the application.

**Mover:** a role-change event triggers **revoking old permissions before or at the same time as granting new permissions** under a controlled workflow; update groups and ABAC attributes; review privileged roles, secondary accounts, local permissions, and active sessions.

**Leaver:** disable the account in the IdP and target systems; revoke sessions, refresh tokens, API tokens, federated access, secrets vault access, and secondary accounts owned by the person; check applications not covered by SCIM. Record completion evidence and exceptions.

If the business requires multiple people to hold the same permissions, give each person an individual account and **assign a shared role/group**. When temporary elevation is needed, consider just-in-time (JIT) access, approvals, and session auditing via Privileged Access Management (PAM) instead of standing shared admin passwords.

## 7. Plan to Eliminate Shared Accounts

### Step 1. Inventory and Classification

For each suspected account, confirm: system; environment; whether interactive login is possible; current users; business/technical owner; effective permissions; authentication method; secret/token type; dependent integrations; availability requirements; and risk level. Do not expose passwords in inventory reports.

Classify into **human shared**, **non-human/workload**, **break-glass**, or **unidentified**. Use evidence from the application and owner rather than relying solely on prefixes like `svc` or `admin`.

### Step 2. Prioritize Remediation by Impact

Prioritize infrastructure admin accounts, IAM, sensitive data, payments, production, and accounts capable of bypassing SSO/MFA policies. Freeze the issuance of new shared credentials; establish additional monitoring for accounts that cannot be migrated immediately.

### Step 3. Create Individual Identities and Per-Person Authorization

- Integrate IdP and SSO if supported by the application; implement SCIM or controlled provisioning to create/update/disable users.
- Assign a stable identity to each person; separate standard permissions from administrative permissions as needed.
- Build RBAC roles based on job functions; use ABAC attributes (department, device type, context) when supported by the system and when attribute data is trustworthy.
- Test business tasks with least privilege and approval workflows for sensitive operations.
- Require individual accounts to have appropriate MFA and session policies. Verify that the application logs the **individual actor at the target**, even when authentication occurs at the IdP.

### Step 4. Safely Cut Over from the Old Account

Perform a final check of all jobs, schedules, integrations, webhooks, and tokens that may depend on the old account. Migrate machine tasks to dedicated workload identities, migrate users to individual accounts, and then **disable the shared interactive account** once flows are running stably.

Revoke valid sessions and tokens; remove local permissions, access keys, and unnecessary secrets; rotate secrets for legitimate flows that must remain. Record the cutover timestamp, migrated dependencies, verifier, and incident rollback plan. Avoid merely "changing the password and calling it done."

### Step 5. Reconcile and Sustain

Run Joiner–Mover–Leaver checks across both integrated and exception applications. Reconcile approved user lists against effective permissions, usage logs, and owner identities. Schedule periodic reviews and alert when shared accounts reappear or service identities log in interactively.

## 8. When Legacy Applications Do Not Support Individual Accounts

Not every system supports SSO, SCIM, or individual users. When an application cannot yet be replaced, **time-bound compensating controls** can be applied:

| Control | Value | Limitations to understand |
|---|---|---|
| PAM or vault with checkout tied to individual user | Identifies who requested the credential, when, why, and who approved | Target application logs may still show only a single account |
| Proxy/jump host issuing individual sessions with action logging | Improves correlation between sessions and employees, aiding investigations | Must protect logs and block direct access paths bypassing the proxy |
| Short-window access grants requiring JIT/approval | Narrows the lifetime of standing privileges | Does not replace one-person-one-principal when the application supports it |
| Storing secrets in a vault, limiting viewers, rotating after each checkout | Reduces credential sprawl and aids revocation | Cannot prove who acted solely from who viewed the secret |
| Network, device, login source restrictions, and alerting | Narrows the attack surface | Does not fix missing human attribution at the application layer |

Every exception must have an **owner, business justification, system scope, authorized users, least privilege, review date, replacement plan, and monitoring evidence**. If a vendor sells only a single shared license, business and legal teams must verify usage terms; cost or technical constraints do not eliminate the risk.

Avoid letting multiple people know permanent secrets. If PAM uses a shared backend account, configure each checkout with individual authentication, session limits, user attribution, and technical barriers against out-of-band use outside PAM wherever feasible. Even a properly working proxy layer **does not automatically turn target application logs into individual-identity logs**; evidence correlation must be maintained.

## 9. Service Accounts and Break-Glass Accounts: Governing Legitimate Exceptions

### 9.1. Non-Human Identities (Service/Workload Identity)

A service account serves applications, batch jobs, pipelines, or system integrations; it must not be used as a daily interactive user account. Minimum governance includes:

- A clearly identified purpose/workload; separate identities for services with distinct scopes and permissions where feasible.
- An accountable owner, target environment, review schedule, least privilege, and activity logs.
- Preference for workload identity federation or platform-issued short-lived certificates/tokens; avoid widely distributed static secrets.
- Store remaining mandatory secrets in a secrets manager; restrict access locations, rotate, and revoke when applications/owners change.
- Prohibit or alert on unintended interactive logins; do not allow employees to use service accounts to bypass MFA.
- When an owner leaves the company, transfer ownership and secret-management access, and review dependencies; do not arbitrarily delete identities serving production.

A service principal may legitimately be used by multiple components by architecture, but splitting workloads should be evaluated to reduce cross-permissions and blast radius. "Multiple processes" is different from "multiple employees sharing login credentials."

### 9.2. Emergency Access Accounts (Break-Glass)

To avoid total administrative lockout during IdP/SSO outages, organizations may need emergency identities outside normal flows. Prefer **individual break-glass accounts per authorized responder** when the platform allows. Where a shared account is unavoidable, use it only with controls such as storing credentials in a protected vault; emergency approval or access rules; immediate alerting; session logging; reason ticketing; post-incident review; and session revocation plus credential rotation upon completion.

Break-glass accounts must be tested for operability on a controlled schedule, yet **must not become a convenient daily login path**. Do not disable recovery mechanisms merely to achieve a "zero shared accounts" goal before a safe alternative exists.

## 10. Sample Policy and Continuous Detection

The following example is an **illustrative organization-defined rule**, not a standard SCIM/IdP schema or out-of-the-box vendor configuration:

```yaml
identityPolicy:
  human:
    uniquePrincipalPerPerson: true
    mfaRequired: true
    interactiveSharedLoginAllowed: false
    accessReviewOnRoleChange: true
    revokeSessionsOnTermination: true
  workload:
    ownerRequired: true
    interactiveLoginAllowed: false
    leastPrivilege: true
    shortLivedCredentialsPreferred: true
  exceptions:
    documentedBusinessReason: true
    namedOwner: true
    approvedUsers: true
    auditAndAlerting: true
    reviewDeadlineRequired: true
```

*Candidates requiring investigation* can be detected via the number of devices used by a human principal within a short timeframe. Illustrative query on a hypothetical `auth_events` log table:

```sql
SELECT principal_id,
       COUNT(DISTINCT device_id) AS device_count
FROM auth_events
WHERE event_time >= CURRENT_TIMESTAMP - INTERVAL '7 days'
  AND result = 'SUCCESS'
  AND principal_type = 'HUMAN'
GROUP BY principal_id
HAVING COUNT(DISTINCT device_id) >= 5;
```

This query **does not prove an account is shared**: one individual may use multiple devices. It must be combined with PAM events, sessions, approved user lists, account owner information, and exception investigations. With PAM checkout data (if available), a target account checked out by multiple people is more direct evidence that it is shared:

```sql
SELECT target_principal,
       COUNT(DISTINCT checked_out_by) AS human_count
FROM pam_checkouts
WHERE checkout_time >= CURRENT_TIMESTAMP - INTERVAL '30 days'
GROUP BY target_principal
HAVING COUNT(DISTINCT checked_out_by) > 1;
```

Before raising a violation alert, cross-check the account against the workload/break-glass inventory and valid exception records. Log data should capture actor, principal, session/correlation ID, synchronized timestamps, action, resource, outcome, authentication source, and authorization decision. Protect logs from unauthorized modification/deletion and define retention periods per audit needs.

## 11. Acceptance Criteria and Monitoring Metrics

A shared-account remediation program is complete only when it proves **identity uniqueness, revocability, and accountability**:

| Verification question | Expected evidence |
|---|---|
| Does each employee have an individual principal in critical applications? | IdP and application user lists reconciled against the workforce source |
| Are sensitive operations linked to a real person? | Application + authentication + session + approval logs trace to the same actor |
| During Mover, are old permissions revoked? | Role-change events, group/role removal records, and effective permission checks |
| During Leaver, are all access paths closed? | Disabled in IdP/target; sessions/tokens revoked; local accounts, vaults, and exceptions checked |
| Do service identities have proper purpose, owner, and permissions? | Workload inventory, current permissions, secret/rotation records, and execution logs |
| Are shared-account exceptions controlled? | Approval records, PAM logs, owner, review date, replacement roadmap |

Reference metrics include **number of remaining interactive shared accounts**, **number of privileged accounts without an owner**, **percentage of applications with automated deprovisioning**, **time to revoke permissions on Mover/Leaver**, **number of anomalous service-account sessions**, and **number of overdue exception reviews**. Interpret trends alongside the scope of monitored systems; rising detections may reflect better visibility rather than increased risk.

## 12. Self-Check Scenarios

**Scenario A:** Five support staff are all in the `refund-operator` RBAC group; each logs in with an individual user, dedicated MFA, and logs record each person's identity. Is this a shared account?  
**No.** They share role-based permissions, not a principal.

**Scenario B:** The company disables a departing employee's IdP account, but that person still knows the local admin password used by the whole team. Is Leaver complete?  
**No.** Local access paths must be revoked, active sessions/tokens controlled, and the system migrated to individual identities or documented compensating controls.

**Scenario C:** A CI/CD job uses a dedicated token granted deploy permissions; the token sits in a secrets manager and has an owner. Should the token be deleted as a "shared account"?  
**Not by default.** This is a workload identity requiring governance over permissions, usage sources, expiration, and secrets; short-lived credentials should be preferred where feasible. It must not be used by humans to sign in instead of personal accounts.

**Scenario D:** A legacy system only has `root`. Each engineer checks out access via individual PAM, and sessions are recorded. Is the anti-pattern completely resolved?  
**No.** PAM provides accountability at the access layer, but the target application still logs `root`. Bypass paths must be blocked and an upgrade plan to individual accounts maintained.

## Conclusion

In IAM, **human shared accounts are an anti-pattern because they sever the link between person, permission, and action**. The risk spans across Joiner–Mover–Leaver: permissions are not granted per individual, role changes fail to revoke cleanly, departing staff retain access, and audits cannot establish clear accountability. A sound design uses **individual user identities + SSO/MFA + RBAC/ABAC + provisioning/deprovisioning + correlatable logs**, while separately governing workload identities and emergency access. For legacy systems, compensating controls must be tracked as time-bound, evidence-backed exceptions.
