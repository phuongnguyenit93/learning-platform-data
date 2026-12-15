# Ordinary and Admin Accounts Separated

## 1. Purpose of the Check

In the production checklist of a Privileged Access Management (PAM) system, "ordinary and admin accounts separated" must be demonstrated by how the system actually grants, uses, and revokes permissions. Two different usernames alone are not enough to conclude separation.

An ordinary account supports daily work: reading email, messaging, writing documentation, working in business applications, and submitting access requests. An admin account supports authorized privileged operations within a defined scope, through the corresponding administrative environment and process.

The goal is to reduce the likelihood that an incident in daily operations immediately escalates into an administrative compromise. If an ordinary account is compromised, an attacker should not automatically gain infrastructure admin privileges, read secret stores, grant themselves permissions, or hijack an already-open admin session in the same compromised environment.

Account separation is one control layer. It must be combined with least privilege, JIT/JEA, appropriate authentication, vaulting, device controls, session monitoring, and audit evidence. Creating extra accounts alone does not guarantee these layers are working.

After this lesson, learners should be able to:

- Distinguish identity separation from merely renaming accounts or separating browser windows.
- Map a person to their ordinary account, admin account, and administrative scope.
- Inspect effective permissions and indirect paths that can lead to privilege.
- Design positive, negative, and revocation tests for acceptance.
- Make evidence-based PASS, FAIL, or approved exception decisions.

## 2. What Does Account Separation Actually Separate?

### 2.1. Three Concepts to Distinguish

**The human person** is the accountable subject, such as an employee with a stable employee ID.

**An identity or account** is an object recognized and authenticated by a system. One person may own multiple accounts serving different purposes.

**Effective permissions** are the set of actions a subject can perform at a given point in time, after accounting for direct grants, groups, roles, policies, conditions, active sessions, and delegation mechanisms.

An account without "admin" in its name may still hold privileges. Conversely, an account with an "admin" suffix may have no permissions granted yet. The checklist must verify action execution capabilities rather than relying on naming conventions as sole evidence.

Illustrative example:

| Component | Illustrative Identity | Purpose | Boundaries to Verify |
|---|---|---|---|
| Accountable person | Employee ID P-0187 | Ties accounts to a single owner | Do not use display name as a unique key |
| Ordinary account | mai.nguyen | Daily work, submitting PAM requests | No production administration, cannot self-grant admin |
| Server admin account | mai.ops-admin | Administering assigned application server group | Does not implicitly administer identity systems or all of cloud |
| Identity admin account | mai.identity-admin | Separate identity admin duties if applicable | Separate scope and usage path per tiered model |
| Workload identity | svc-payment-deploy | Automated deployments | Has an owner, not Mai's personal admin account |

Not every organization needs the same number of accounts per person. The count and separation model depend on trust boundaries, platforms, and task scope. However, all administrative tiers should not be collapsed into one account just because a separate ordinary account exists.

### 2.2. Four Dimensions of Separation

| Control Dimension | What Must Be Proven | Example of Failure |
|---|---|---|
| Identity | Ordinary and admin accounts are distinct identity objects with clear purpose and owner | Two aliases pointing to the same object holding admin rights |
| Permission | Ordinary account has no direct privileges or out-of-band self-elevation paths | Ordinary account remains in a nested admin group |
| Usage context | Admin sessions go through approved devices, channels, and admin tools | User reads email and downloads arbitrary files inside a session holding admin tokens |
| Lifecycle & traceability | Provisioning, changes, revocation, and investigations link each account to the person | Employee transfers teams, but old admin account is not reviewed |

Separation of authentication and recovery must also be evaluated. Two accounts sharing one password or saved together in the same browser create an obvious lateral path. For federated or passwordless login, actual policies must be verified rather than assuming "no password" implies independence.

Two accounts may still depend on the same identity provider and the same organization-approved authenticator device. A shared trust boundary still exists there. That risk must be understood and addressed with policies for admin actions; do not claim two accounts are completely independent simply because they have different IDs.

### 2.3. Account Separation Differs from JIT

JIT — Just-In-Time — limits when and how long permissions exist. Account separation limits which identity is used for privileged activity.

A sound model may look like:

1. Employee uses ordinary account to submit a work request.
2. PAM evaluates the request, approvers, and access conditions.
3. The admin account or privileged session is bound to the defined administrative identity.
4. Permissions or sessions expire when time runs out or upon revocation.
5. Logs correlate the requester, admin account, role, resource, and actions.

In this model, the ordinary account's permission to submit a PAM request does not mean the ordinary account has become an admin on the target resource.

Conversely, if the JIT workflow adds an admin role directly onto the account used for reading email, that is time-bound privilege on an ordinary account. It does not satisfy a criterion requiring separation of ordinary and admin accounts. This model must be explicitly documented for reviewers to decide per policy, rather than marking PASS just because of the JIT label.

## 3. Why Can Both Accounts Still Be Compromised Together?

### 3.1. Residual Admin Permissions on the Ordinary Account

An engineer is issued a separate admin account, yet their ordinary account remains in a group authorized to edit access policies. If the ordinary account is compromised, an attacker can grant it administrative permissions or weaken protections to use privilege afterward.

Paths to watch include:

- Direct administrative permissions and permissions inherited from nested groups.
- Ability to modify membership of privileged groups.
- Permission to reset credentials or alter MFA configuration on the admin account.
- Permission to modify policies, authorization configs, or token issuance mechanisms.
- Permission to read secrets enabling login as another privileged identity.
- Permission to edit pipelines, runners, or deployment configs that can impact production.

Permission to modify a production pipeline can be a privileged impact path even if the editor lacks a cloud admin role. Intermediate protections, such as change approvals and deployment identities, must be evaluated before concluding whether the path is exploitable.

### 3.2. Separate Accounts Sharing an Unsafe Session Environment

If both accounts are signed in within a compromised environment, an attacker may abuse the admin session, steal tokens, or drive actions inside that session. MFA does not prevent all abuse once a session is established.

Common misconceptions:

- Two browser windows on the same machine do not create a boundary equivalent to two protected environments.
- Separate browser profiles help prevent accidental account mix-ups, but do not isolate against malware with sufficient privileges on the host.
- A VM running on a compromised personal machine does not automatically carry the assurance of a dedicated managed admin workstation.
- A jump host or session proxy helps, but requires checking how it authenticates, handles secrets, logs, and restricts direct access paths.

Environment separation strength should match permission sensitivity. Administering the identity platform typically requires stricter boundaries than limited operations on a low-sensitivity app.

### 3.3. Ordinary Account Controls Admin Recovery

If compromising the ordinary account's mailbox allows immediately resetting the admin account, recovery has bridged the two boundaries.

A vulnerability cannot be concluded merely because admin notification emails go to the work mailbox. The key question is: can someone controlling that mailbox complete recovery, swap authentication factors, or acquire privileges without an independent control?

Manual support processes must also be checked. A help desk could inadvertently bypass separation by allowing an admin account reset based solely on info or a session from a compromised ordinary account.

### 3.4. Admin Account Used for Daily Work

An admin account that is kept separate yet used to read email, browse arbitrary content, or sign into personal apps becomes exposed to additional risk surfaces.

If the platform does not provision a mailbox for admin accounts, "no mailbox provisioned" is a good safeguard within that scope. If the admin account can still sign into webmail, other SaaS apps, or SSO services, restrictions must be tested and enforced at the appropriate layer. Never mark "blocked" simply because a desktop app isn't installed.

## 4. Establishing the Account Model Before Acceptance

### 4.1. Define Privilege Scope

List the systems the checklist will cover:

- Identity platforms and authorization systems.
- Servers, operating systems, network devices, and databases.
- Cloud accounts, projects, subscriptions, or management scopes.
- Kubernetes, container platforms, and configuration management systems.
- Vault, PAM, backup systems, and logging platforms.
- CI/CD tools, code repositories, and workloads with deployment permissions.

The list must include both control planes and sensitive data access when they fall within PAM scope. Config modification permissions and bulk data read permissions are distinct impact types, yet both may require protection as privileges.

Uninventoried scope must be recorded as unverified. Do not extrapolate test results from one server group to all of production.

### 4.2. Bind Accounts to Stable Owners

For personal admin accounts, record at least:

- Stable owner identifier.
- Technical account ID and the system managing that account.
- Purpose, resource groups, and permitted roles.
- Approvers, operating team, and revocation mechanism.
- Valid access paths and authentication requirements.
- Review date or re-review trigger conditions.

Email addresses or display names can change. Use a stable key mapped to account IDs in each system to avoid misattributing accountability.

Passwords, private keys, recovery codes, and tokens do not belong in the inventory table. The inventory holds references to the secret management system and approval records.

### 4.3. Classify Exception Accounts

Do not force every identity into a "one person — one ordinary account — one admin account" mold:

| Identity Type | Appropriate Controls | Non-Negotiables |
|---|---|---|
| Personal admin account | Direct mapping to individual user | No sharing credentials among multiple people |
| Shared privileged account on legacy systems | PAM session brokering or checkout with individual accountability | Target login logs for shared account alone cannot identify the individual |
| Workload identity | Accountable owner, least privilege, credential/token management | Never use ordinary or personal admin accounts to run persistent services |
| Emergency account | Dedicated emergency workflow, availability checks, monitoring on every use | Not for daily use and never omitted from inventory |
| Vendor account | Bound to individual and vendor organization, scoped and time-bound | Generic vendor company name is insufficient for accountability |

A controlled exception must still appear in the report. An exception does not automatically turn the baseline criterion into PASS.

### 4.4. Specify Admin Usage Paths

For each permission tier, define:

- Permitted administrative devices or environments.
- Authentication method and step-up authentication requirements where needed.
- Requestable roles and who approves them.
- JIT mechanism or JEA scope if applied.
- Session duration, termination method, and revocation mechanism.
- Log pipelines, alerts, and evidence storage locations.
- Conditions permitting emergency access usage.

If an admin account can bypass PAM via SSH, RDP, cloud console, or direct API, you must prove that path is blocked or is an approved, separately controlled path. Having one working PAM path does not prove remaining paths are controlled.

## 5. Safe Implementation and Verification Process

### Step 1 — Snapshot Current Permission State

Collect accounts, groups, roles, and delegation relationships in scope. For conditional access systems, record conditions and observation timestamps as well.

Clearly distinguish:

- Currently effective permissions.
- Eligible permissions for activation.
- Configured permissions currently blocked by conditions.
- Sessions or tokens issued prior to a permission change.

Configuration snapshots are point-in-time evidence only. Results must be cross-checked with behavioral testing.

### Step 2 — Create or Verify Separate Admin Identities

Verify that the admin account is genuinely an independent object with an owner and purpose, not just an alias of the ordinary account.

Apply least privilege by duty and administrative boundary. If one person administers multiple different sensitivity tiers, evaluate further separation of administrative identities or contexts. Do not automatically grant broad permissions to a new account to "avoid missing access."

### Step 3 — Prepare Authentication, Devices, and Access Paths

Test the admin path before removing old permissions:

1. Admin account authenticates via approved method.
2. Device and management channel conditions work.
3. PAM grants the right role or session for test resources.
4. Monitoring captures individual subject and actions.
5. Fallback handling exists if new configuration disrupts legitimate access.

Test on a small approved scope before expanding. Never test by bulk-disabling accounts or locking out the entire operations team.

### Step 4 — Remove Privileges from Ordinary Accounts

Strip direct and indirect permissions unrelated to daily work. Simultaneously address paths for self-re-granting permissions, reading credentials, or modifying trust mechanisms leading to privilege.

An ordinary account may still hold necessary business permissions, such as editing docs or submitting deployment requests. Distinguish such business permissions from the ability to bypass approvals, alter runtime environments, or execute arbitrary production changes.

Record removed permissions, approvers, and post-change verification results. Do not just write "removed admin."

### Step 5 — Handle Pre-Existing Sessions and Credentials

Changing groups or roles does not guarantee all existing sessions invalidate immediately across all platforms. Different systems evaluate permissions at different times.

Therefore verify:

- Existing login sessions of the ordinary account.
- Tokens and credentials issued before the change.
- Long-lived connections, proxy sessions, and running jobs.
- Admin credentials cached on the machine or in ordinary account tools.
- Ability to reuse credentials after permission revocation.

Handling must align with each system's mechanics and an approved change plan: terminate sessions, revoke tokens, rotate exposed credentials, or wait out controlled lifetimes if policy permits. Do not assume a single "revoke" action terminates every token type and connection.

### Step 6 — Run Acceptance Tests

Use test accounts or suitable test resources within an approved window. Actions demonstrating permissions should be low-impact, avoiding data deletion or sensitive config changes as tests.

After each test, record allow/deny outcome, reason, timestamp, and log reference. Do not capture tokens or secrets in screenshots to prove login success.

## 6. Acceptance Test Matrix

The table below is a template to adapt to the platform. "Test admin operation" must be predefined, observable, and safe within test scope.

| ID | Subject & Conditions | Test Action | Expected Result | Evidence |
|---|---|---|---|---|
| T01 | Ordinary account, fresh session | Test admin operation on in-scope production | Denied | Authorization decision log and account ID |
| T02 | Ordinary account | Modify group, role, or policy to self-grant privilege | Blocked by permission model | Inspected permission relations and deny logs |
| T03 | Ordinary account | Read admin secret or access admin session via unauthorized path | Denied | Vault/PAM logs and control configuration |
| T04 | Admin account, compliant device & channel | Perform approved task | Allowed within scope | Request, approval, session, and action logs |
| T05 | Admin account | Administer resource outside assigned scope | Denied | Target resource authorization log |
| T06 | Admin account, non-compliant device/channel | Sign in or open admin session | Blocked at defined control point | Access condition logs |
| T07 | Admin account | Use daily-work app prohibited by policy | Blocked or capability absent | App policy and live verification |
| T08 | Formerly privileged ordinary account | Use session or token issued prior to removal | No privilege remains past approved revocation window | Timeline and before/after results |
| T09 | User whose duty ended | Continue or recreate admin session after revocation | Does not exceed defined revocation window | PAM, IdP, and target system logs |
| T10 | Ordinary account | Request privilege via PAM workflow | Can submit if permitted; has no target admin rights yet | Request log and pre-approval permission check |
| T11 | Simulated compromised ordinary account | Complete admin reset using only ordinary account rights | Cannot bypass designed independent recovery controls | Support process test scenario |
| T12 | Emergency account in approved drill | Open emergency access and close session | Operates per runbook, triggers alerts and full trail | Drill record and logs |

T07 must reflect actual platform capabilities. If a layer does not yet support per-account app blocking, document the limitation and approved compensating controls. Never write fabricated expected results and mark PASS based on user promises not to use it.

T08 and T09 require organization-defined time bounds. Do not apply one default number to all token types, resources, and risk levels. If the platform cannot meet required revocation bounds, that is a gap to address.

Positive tests show legitimate work still succeeds. Negative tests show boundaries block invalid paths. Both are required; successful admin login alone does not verify separation.

## 7. Evidence Package for Checklist Sign-Off

### 7.1. Minimum Contents

An acceptance package may include:

1. Resource scope, identity systems, and inspection timestamp.
2. Mapping table of owner, ordinary account, admin account, and roles.
3. Inspection results for direct, indirect, and self-escalation paths.
4. Policies for daily apps, devices, admin channels, and account recovery.
5. Results of applicable test cases, including revocation of old sessions or tokens.
6. References to individual, session, and target resource logs.
7. Exception list, risk acceptors, and remediation deadlines.
8. Executor, reviewer, and final decision.

Reviewers should have independence commensurate with risk. Having an admin self-certify all their own permissions without cross-checks diminishes control value.

Evidence detailing permission structures and admin activity is itself sensitive data. Enforce read permissions, minimize collected data, and retain per organizational policy.

### 7.2. Sample Inspection Record

The YAML sample below illustrates an operational record only, not deployment config, and contains no authentication data:

```yaml
checkId: PAM-ACCOUNT-SEPARATION
scope:
  environment: production
  systems:
    - identity-platform
    - application-server-group-a
inspection:
  reviewer: security-reviewer-02
  privilegeSnapshotRef: evidence/access-review-184
  identityMappingRef: evidence/identity-map-184
  testRunRef: evidence/test-run-184
results:
  ordinaryAccountAdminRights: FAIL
  approvedAdminPath: PASS
  traceability: PASS
findings:
  - id: FINDING-021
    description: Ordinary account retains permission to edit admin group via nested group
    owner: identity-operations
    disposition: REMEDIATION_REQUIRED
decision: NO_GO_FOR_AFFECTED_SCOPE
```

The crucial point is that the decision matches the findings. The record must not say "accounts separated" while test results show the ordinary account can re-grant itself privileges.

After remediation, create retest evidence linked to the prior finding. Keep before-and-after history so reviewers understand what changed.

### 7.3. Cross-System Traceability

A useful evidence chain must connect:

```text
Accountable person
  -> requesting account
  -> request and approval
  -> target admin account or identity
  -> granted role / scope
  -> associated session or token
  -> action on resource
  -> termination / revocation
```

IDs may differ at each step. Reliable correlation keys or mappings are needed; matching display names is not a reliable correlation mechanism.

Where targets only see a shared account, PAM must provide evidence of who was granted the session or checkout at that time. If multiple people share a credential outside PAM with no mechanism to distinguish actions, the actor cannot be conclusively deduced from shared-account target login logs alone.

## 8. Measuring Completion

Do not rely solely on "how many admin accounts were created." That metric measures account provisioning, not privilege separation.

You can track these metrics with clearly defined denominators:

| Metric | Denominator | Pass Condition |
|---|---|---|
| % of privileged users verified for account separation | Users capable of using privilege in scope | Mapped accounts and verified permissions, access paths, and revocation per criteria |
| % of identities with valid owner | All inventoried privileged identities, including emergency and workloads | Owner is valid and lifecycle accountability exists |
| % of boundaries tested | Identity–permission scope pairs selected per test plan | Has positive, negative results and corresponding evidence |
| Number of remaining privileged paths on ordinary accounts | All findings in scope | Track open count and impact level, not just account count |
| Number of overdue exceptions | All approved exceptions | No longer treated as valid exception once expired |

Example: a unit has 24 privileged users. All 24 now have separate admin accounts, yet 2 still have ordinary accounts with permission to modify admin groups. Then:

- Dedicated admin account creation rate is 24/24.
- Users with proven separation cannot be reported as 24/24.
- If the remaining 22 completed all verification criteria, per-user pass rate is 22/24.
- Report uninventoried systems and non-person identity types separately from the per-user denominator.

A single finding on a shared group can affect many users. Do not infer that "only one finding" means only one account is affected.

Metrics track progress but do not replace risk judgment. A single ordinary account able to administer the identity platform can still block go-live for its affected scope even when overall completion is very high.

## 9. PASS, FAIL, and Exception Decisions

### 9.1. When Can You Mark PASS?

Within the evaluated scope, PASS may be proposed when:

- Ordinary and admin accounts are distinct identities with clear owners and purposes.
- Ordinary accounts hold no policy-violating privileges or uncontrolled self-escalation capabilities.
- Admin accounts have enforced task scope, access paths, and usage conditions.
- No stale sessions or credentials invalidate separation past revocation criteria.
- Applicable test cases have results and evidence.
- Special accounts follow dedicated models and are fully reported.
- Authorized reviewers have inspected results, scope, and limitations.

PASS applies only to the recorded scope and timestamp. Adding permissions, changing groups, altering recovery methods, or modifying access architecture can require re-verification.

### 9.2. Indicators Calling for FAIL

Common examples that fail criteria:

- Ordinary account retains admin permissions or can add itself to an admin group.
- Admin account cannot be mapped to a human user or is shared outside controls.
- Direct access path bypasses the designed admin mechanism.
- Ordinary account can retrieve admin credentials from unprotected storage.
- Permission changes were made, yet old sessions retain privilege beyond revocation requirements.
- No verification evidence exists; only verbal confirmation or a list of account names.
- Recovery model allows using the ordinary account alone to take over the admin account against policy.

Go-live blocking severity should align with affected scope and risk policy. Do not use project-wide completion percentages to mask a critical privilege takeover path.

### 9.3. Exceptions Must Be Bounded

A legacy system may only support one shared admin account. An exception may be considered when technical rationale and compensating controls exist, such as:

- Individual authentication prior to opening a session via PAM.
- Blocking direct access from other networks or devices.
- Session brokering or checkout via an approved workflow.
- Action logging and user correlation checks.
- Credential management and rotation within platform and policy capabilities.
- Tracking a plan to retire the legacy limitation.

Records must include scope, residual risk, owner, risk acceptor, expiration, and review date. Record decisions like `GO_WITH_APPROVED_EXCEPTION` if organizational process allows, while showing the base criterion is not fully met. Never convert an exception into an unqualified PASS.

Not every risk can be compensated by session recording. If out-of-band credential usage cannot be prevented or detected, PAM session recordings do not cover that activity.

## 10. Practice Scenario

An operations team has 24 engineers managing production. The PAM project created individual admin accounts for each engineer, required access through a management gateway, and enabled session logging.

During acceptance, the team finds:

1. Two ordinary accounts still receive permission to edit admin group membership through a nested group.
2. One admin account can still sign into the email app via SSO.
3. An admin session opened prior to permission removal can still run actions during a window the team has not evaluated.
4. Four legacy servers use one shared admin account; three go through PAM, while the fourth allows direct access.
5. The mapping table only contains emails, missing account IDs on several systems.

### 10.1. Assessment

Account separation cannot be concluded complete merely because all 24 engineers have two accounts.

The two ordinary accounts with group-edit rights indicate a remaining privileged impact path. Effective permissions must be analyzed and the path removed by design, then retested with a safe operation.

The admin account signing into email is a gap if policy prohibits daily-work apps for admin accounts. Block at the appropriate enforcement point or file a formal exception if the platform does not yet support it.

The stale session requires establishing actual revocation behavior, required timeframe, and session termination mechanisms. Insufficient data exists to declare pass or pick an arbitrary acceptance window.

The server permitting shared-account use outside PAM has traceability and access-path control gaps. Address the bypass path or establish an approved, bounded exception.

The mapping table must be completed with stable identifiers to support personnel changes and log correlation.

### 10.2. Applicable Remediation Order

- Identify and control paths allowing ordinary accounts to exert administrative impact.
- Verify valid admin paths so operations can still perform duties.
- Remove old permissions and address remaining active sessions, tokens, or credentials.
- Restrict daily-work applications on admin identities per policy.
- Close or control direct access paths to servers using shared accounts.
- Complete identity mappings and retest affected cases.
- Deliver results, open scope, and exceptions to the go-live decision maker.

Actual sequencing must weigh operational impact. Never lock accounts en masse before proving a valid admin path and recovery option exist.

### 10.3. Self-Check Questions

**Do two different usernames mean accounts are separated?**

Not enough. You must verify two identity objects, effective permissions, usage paths, and lifecycle. Two different names can still point to the same object or both retain privilege.

**Does allowing an ordinary account to submit a PAM request violate separation?**

Not automatically. Distinguish request submission rights from target admin permissions. The session or identity executing privileged actions must match the approved model.

**Is removing an ordinary account from an admin group enough?**

Not necessarily. Nested groups, direct permissions, other roles, re-grant paths, or stale sessions may remain. Conclusions must rely on effective permissions and testing.

**Can two browser profiles replace a separate admin environment?**

They should not be treated as equivalent. Profiles separate browser state but share the operating system and can both be compromised if the endpoint is taken over.

**Does a service running under an engineer's admin account count as separated?**

It fails the goal of separate lifecycles between humans and workloads. Services need appropriate identities and owners, least privilege, and separate credential/token workflows.

**Can emergency accounts be skipped to make PASS easier?**

No. They must be inventoried, tested, and monitored under emergency procedures. Not being used daily does not mean having no privileges.

## 11. Pre-Sign-Off Checklist

- [ ] System scope, resources, and inspection timestamp are clearly documented.
- [ ] All privileged identities in scope are inventoried and classified.
- [ ] Personal admin accounts are linked to owners using stable keys.
- [ ] Ordinary and admin accounts are distinct identity objects per the approved model.
- [ ] Direct permissions, nested groups, roles, and self-escalation paths have been inspected.
- [ ] Ordinary accounts cannot obtain credentials or take over admin accounts via policy-violating recovery paths.
- [ ] Permission scopes and usage paths for each admin account tier are defined.
- [ ] Device, authentication, and daily-work application policies have been tested at enforcement points.
- [ ] Access paths outside PAM or management channels are explicitly controlled.
- [ ] Pre-existing sessions, tokens, and credentials have been handled per revocation requirements.
- [ ] Positive, negative, and revocation tests have recorded results.
- [ ] Logs link human user, admin account, session, and target actions.
- [ ] Workloads, vendors, shared accounts, and emergency accounts have dedicated controls.
- [ ] Open findings and exceptions have owners, dispositions, and deadlines.
- [ ] Reviewers have verified evidence before signing the decision.

When signing, state the passing scope, referenced evidence, remaining limitations, and conditions requiring re-evaluation. A checkmark holds value only when operators can use that record to prove the boundary between daily work and privileged activity is enforced.
