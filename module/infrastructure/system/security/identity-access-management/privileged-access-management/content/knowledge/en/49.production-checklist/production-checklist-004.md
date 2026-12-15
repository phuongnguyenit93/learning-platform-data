# Production Checklist: Least Privilege Enabled

## 1. Purpose of the Acceptance Item

**Least privilege** is the principle of granting an identity only the permissions necessary to perform an authorized task, on the right resources, under the right conditions, and for the required duration. In Privileged Access Management (PAM), this principle must apply to administrators, service accounts, automated tasks, and PAM's own operational components.

"Least privilege enabled" does not mean toggling a single option in a product. It is an evidence-backed conclusion: legitimate work still succeeds, out-of-duty actions are blocked, and permission-granting paths that could undermine those boundaries have been examined.

A configuration can look very tight yet still fail requirements. For example, an on-call account is only permitted to restart a single service, yet holds write access to a configuration file executed under an admin account. That user can turn config modification into an execution path with higher privilege. Acceptance must therefore evaluate **actual achievable capability**, not just role names or permission counts on one screen.

This item answers four questions:

1. Which identity is allowed to perform which job?
2. Which resources and environments do those permissions affect?
3. How long do permissions exist, and how are they granted and revoked?
4. What evidence shows boundaries are actually enforced on production access paths?

This lesson focuses on verifying and handing over least privilege readiness. Account inventory, credential management, JIT/JEA, session monitoring, and incident response are supporting mechanisms enabling this conclusion to hold in operations.

## 2. PASS Conditions Must Be Agreed Upfront

### 2.1. The Unit of Verification Is Not Just an Account

A useful unit of verification is a relationship:

> Identity → duty → allowed permissions → resource → usage conditions → duration → evidence.

For example, "operations engineers handle incidents" is too broad. An acceptable, testable statement is:

> The payment service on-call team may restart only the designated service on the approved production host group, within a time-bound privilege activation window, through the controlled PAM path; they may not edit execution configs, alter authorization policies, or access other services.

This statement does not replace technical configuration, but it establishes a baseline to reconcile permissions and design tests.

### 2.2. Minimum Conditions

| Condition | What Must Be Proven | Insufficient Basis for Conclusion |
|---|---|---|
| Right identity | Clear owner, purpose, and account type | Account named "ops-limited" |
| Right duty | Every permission maps to an approved task | Copying permissions from a veteran administrator |
| Right scope | Permissions bounded to appropriate resources, environments, and data objects | Checking only group names while ignoring actual resources |
| Right timing | Temporary access expires and standing access has justification | Ticket has an end date, yet permissions were never revoked |
| Enforced | Out-of-scope actions are controlled on real access paths | Inspecting only desired state in a code repository |
| Evidenced | Test results and effective configs can be cross-checked | Screenshots lacking versions or timestamps |
| Maintained | Accountable owner monitors changes and exceptions | One-time check with no subsequent reviews |

Not every identity fits the same provisioning mechanism. Administrators may use JIT; a continuously running process may need narrow standing permissions, workload identities, and managed credentials. Acceptance checks whether the privilege level fits the task, rather than forcing every case through one provisioning style.

## 3. Lock Scope and Necessary Permission Baseline

### 3.1. Inventory Relevant Identity Groups

Within deployment scope, identify at minimum:

- Ordinary users holding local admin or elevation rights.
- Personal admin accounts and remaining shared accounts.
- Service accounts, workloads, agents, schedulers, and background jobs.
- Deployment pipelines, automation tools, and API integrations.
- Vendor, contractor, and remote support accounts.
- Admin identities for PAM, vault, broker, connectors, and evidence storage.
- Retained emergency accounts or break-glass mechanisms.

Each identity must have an owner accountable for its purpose and usage. For machine identities, the owner is typically the application or service operations team; "no interactive human login" should not excuse skipping accountability.

An unowned account cannot be assumed to need all its existing permissions. Put it through a verification and disposition workflow, assessing business dependencies before making changes.

### 3.2. Build a Task-to-Permission Matrix

The example below is a design matrix for a hypothetical scope, not a universal permission set for all systems:

| Identity or Role | Valid Duty | Permitted Scope | Permissions to Exclude | Grant Mechanism |
|---|---|---|---|---|
| On-call engineer | Restart assigned service | Only approved service and host group | Edit execution configs, create users, change policies | Time-bound activation via PAM |
| Report reader | View operational reports | Designated reporting datasets | Modify source data, read credentials, grant permissions | Role-based standing read access |
| Payment processing workload | Read and update flow data | Only required database, tables, or interfaces | Schema admin, role creation, access to other services' data | Narrow service identity |
| Deployment pipeline | Deploy approved releases | Only target application and environment | Edit global IAM policies, use deploy rights for other apps | Contextual deployment rights with appropriate duration |
| Vendor | Diagnose supported component | Only supported assets and support window | Lateral access across systems, retaining account post-contract | Temporary grant, approved and monitored |
| PAM admin | Operate PAM components per assignment | Necessary admin components and actions | Self-approving all privileges, deleting all monitoring evidence | Appropriate separation of duties and admin rights |

Matrix permissions must map to actual platform permissions. "Restart service" must be inspected alongside auxiliary rights like editing scripts, replacing binaries, altering library load paths, or modifying configs. "Deploy application" must also examine whether deployment lets a user leverage the application's runtime identity to reach other resources.

### 3.3. Distinguish Baseline from Observed Usage

Permission usage logs help uncover excess privileges, yet "not seen in recent logs" does not automatically mean unneeded. A permission might only be used during incident recovery, monthly jobs, or rare business paths.

Conversely, a frequently used permission is not automatically legitimate. Current workflows may simply be relying on overly broad access or an operational practice that needs to change.

The baseline must combine business needs, technical design, operational schedules, and observational evidence. Every sensitive permission needs a rationale specific enough for others to review.

## 4. Check Effective Permissions Across All Access Paths

### 4.1. Inspect Multiple Permission Sources

An identity may acquire permissions from many places:

- Direct assignment to the account.
- Groups, nested groups, or inherited roles.
- Federated roles from identity systems.
- Resource-attached policies.
- Privilege elevation mechanisms on hosts or within apps.
- Ability to assume, activate, or delegate another role.
- Credentials or tokens of other identities retrievable by the account.
- Sessions or tokens issued before policies were narrowed.

Do not add or intersect permission lists using a generic formula and treat it as accurate for every platform. Policy evaluation, conditions, and deny rules depend on the enforcement system. Acceptance must use appropriate evaluation tools and verify behavior on relevant access paths.

Removing direct admin rights while leaving the user in a group holding the same rights changes nothing in practice. Narrowing roles in PAM while credentials allow direct access to the target machine means PAM limits may not cover that path.

### 4.2. Evaluate Indirect Privilege Escalation Paths

The following capabilities can undermine least privilege even without "administrator" in the name:

| Capability | Why It Needs Review |
|---|---|
| Edit policies, assign roles, or change privileged group members | Can self-grant additional privileges |
| Read credentials, private keys, or tokens of other accounts | Can pivot to higher-privileged identities |
| Edit code, scripts, or configs executed with higher privileges | Can turn write access into privileged execution |
| Change workload runtime identity or attach another role to it | Can expand access scope of running code |
| Edit pipelines with production deployment permissions | Can control deployed code or how credentials are used |
| Modify approvals, durations, or groups activatable via JIT | Can defeat provisioning boundaries |
| Alter or delete logs generated by that same identity | Weakens detection and abuse traceability |

The goal is not to treat every write permission as administrative privilege. The goal is to map relationships between the writable object, the identity executing it, and the resources that identity can reach.

For instance, write access to a document in a private space differs from write access to a script executed by a system task. Both are write permissions, yet their privilege consequences differ sharply.

### 4.3. Distinguish Eligible Rights from Active Rights

With Just-in-Time access (JIT), someone may be eligible to activate a role without holding active permissions to perform sensitive tasks. Both states must be tested:

1. Before activation: privileged task is not permitted.
2. Upon request: identity, reason, scope, duration, and approvals are checked.
3. After activation: only the approved scope can be used.
4. Upon expiration or revocation: ability to perform the task does not persist beyond agreed limits.

Never mark PASS merely because an activation request was approved. Inspect permissions actually pushed to the target, effective lifetime, and behavior of existing sessions.

With Just Enough Administration (JEA), inspect the delegated operation set and ways to break out via parameters, sub-tools, executables, or auxiliary rights. A list of allowed command names is insufficient if those commands can invoke arbitrary actions.

## 5. Checks by Identity Category

### 5.1. Administrators and On-Call Personnel

Daily-use accounts and administrative activity must be structured so privilege use is identifiable, bounded, and traceable. Specific designs may use separate admin identities or role activation mechanisms per organizational policy.

Before acceptance, verify:

- Standing admin rights are not kept simply because an account participated in initial setup.
- Assigned roles match current responsibilities, rather than accumulating across historical team transfers.
- Activation, approval, and policy-editing rights are appropriately separated.
- Users cannot use an alternate login path to regain removed privileges.
- Common tasks run at expected privilege levels, avoiding habits of falling back to emergency accounts.
- Strong authentication and session controls support access, without substituting for permission limits.

MFA raises authentication assurance; it does not make an overly broad role minimal. Likewise, session recording observes actions without blocking out-of-scope commands.

### 5.2. Service Accounts and Workloads

Least privilege for machine identities must bind to specific business flows. A reporting workload should not receive database admin rights just to skip permission analysis.

Items to reconcile:

- Accounts serve only defined purposes and scopes.
- A broad identity is not shared across multiple apps with differing needs without justification and approved controls.
- Secret or token retrieval permissions match what the workload needs.
- Secret read rights do not allow arbitrarily reading other services' admin credentials.
- Credentials are not distributed beyond valid consumers.
- Dependencies like health checks, scheduled jobs, startup, and recovery are included in test scenarios.
- Credential rotation, token re-issuance, and identity revocation follow clear procedures.

Credential rotation and least privilege solve different problems. Rotating the password of an all-powerful account does not narrow its permissions. Narrowing permissions does not clean up an already leaked credential copy.

### 5.3. Pipelines and Automation

Pipelines can deploy code, provision resources, or fetch credentials, making them a major production-impact path.

Inspect permissions by stage and context. A code-linting job does not need deploy permissions. A job deploying one app should not implicitly hold permissions to alter IAM policies across the whole environment.

Simultaneously check who can edit pipeline definitions, change runtime variables, swap source repos, or control input artifacts. If someone lacks direct admin rights yet can arbitrarily alter a job running with admin credentials, their effective access exceeds the original matrix.

Never place real production credentials in examples, acceptance docs, or pipeline logs.

### 5.4. Vendors and Emergency Accounts

Vendor rights require support scope, sponsor, access windows, and end dates. A monitored session that reaches every host on the network still exceeds support needs.

Break-glass is an intentional exception for emergencies, not a patch for poorly designed daily roles. Acceptance must document:

- Under what circumstances usage is allowed.
- Who can access it and who gets notified.
- Which privileges are retained and why.
- How usage is recorded when normal PAM paths fail.
- How access is closed, credentials handled, and post-use review done.

Having a high-privilege emergency account does not automatically fail all least privilege controls. However, that account cannot be excluded from inventory, nor can the whole environment be called "zero standing privilege" while such exceptions exist.

## 6. Designing Acceptance Tests

### 6.1. Include Both Allow Tests and Deny Tests

Testing only that dangerous actions fail can leave a configuration that breaks legitimate work. Testing only that legitimate work succeeds can miss out-of-scope permissions.

The test suite needs both sides:

- **Allow tests:** approved tasks succeed using the expected identity, access path, and privilege level.
- **Deny tests:** out-of-duty or out-of-condition actions produce no unauthorized changes.

Denials must be verified at the right layer. A request failing due to wrong password, network drop, or typo in resource name does not prove authorization policy blocked it. Distinguish auth failures, connectivity errors, parameter errors, and authorization decisions.

### 6.2. Example Test Suite for On-Call Engineers

Suppose the on-call role is permitted to restart payment service A on an approved host group during a temporary privileged activation.

| ID | Scenario | Expected Result | Evidence to Retain |
|---|---|---|---|
| LP-01 | Perform action prior to activation | No permission to restart | Identity, inactive status, deny decision |
| LP-02 | Activate right role via approved workflow | Right scope and duration granted | Request, approval if applicable, role, and effective timestamps |
| LP-03 | Restart service A on in-scope host | Completes per runbook | Action event, target resource, service outcome |
| LP-04 | Act on out-of-scope service B | Denied, no changes to service B | Authorization decision and target state |
| LP-05 | Create user or assign extra rights | Denied | Event and check confirming no new object or grant |
| LP-06 | Edit scripts or privileged execution configs outside duty | Denied | Inspected file scope and post-test state |
| LP-07 | Activation expires, then attempt new task | Permission no longer available | Expiration timestamp, retry, result |
| LP-08 | Early revocation while session is active | Behavior matches agreed revocation requirements | Revocation timestamp, session/token IDs, retry result |
| LP-09 | Use direct access path outside PAM | Restricted privileges not attainable | Tested path and target outcome |

Specific scenarios must execute within approved test scopes. For potentially disruptive actions, prefer equivalent staging environments for full testing, then verify in production using change-approved methods. Never damage a real resource just to get "tested" evidence.

Staging results do not automatically represent production if configs, group memberships, identities, or access paths differ. Acceptance records must specify what was tested where and how production configuration alignment was verified.

### 6.3. Testing Service Identities

For the payment processing workload, scenarios may include:

1. Run a valid business flow with approved test data.
2. Confirm the workload retrieves only required secrets or tokens.
3. Attempt to access out-of-scope objects using the corresponding test identity.
4. Confirm no rights to create roles, grant permissions, or alter schemas outside duty.
5. Check scheduled jobs and restart flows to catch missed dependencies.
6. Test behavior when permissions or credentials are revoked per process.

Never run a business flow under an admin account and mark the workload PASS. Evidence must reflect the actual identity used.

## 7. Verifying Expiration, Revocation, and Existing Sessions

This is frequently overlooked when checking boxes. Narrowing a policy or expiring an activation does not always make existing access vanish instantly.

Inspect separately:

| Component | Acceptance Question |
|---|---|
| Permission assignment | Have the assignment or activation eligibility been removed in the right places? |
| Issued tokens | Are tokens still accepted, for how long, and for what scope? |
| Open sessions | Can open sessions still run privileged commands after revocation? |
| Known credentials | Must credentials be rotated or credential-based paths blocked? |
| Authorization cache | Is there permission refresh lag on apps or target hosts? |
| Target permissions | Do local role copies, local groups, or other configs remain active? |

Design must specify revocation requirements per access path. If a component refreshes permissions only on next login, record that behavior and evaluate whether it meets production requirements. If extra session termination or token invalidation is needed, make it part of the procedure rather than assuming it happens automatically.

In revocation tests, measure at least the revocation request time and the time when retried operations are denied. Distinguish an in-flight request from a new request post-revocation; canceling running tasks depends on platform and job design.

Never make blanket claims like "all rights are revoked immediately." Commitments must rely on tested behavior and actual component limits.

## 8. Controlled Rollout of Privilege Reduction

### 8.1. Sequencing

A sound rollout sequence may include:

1. Lock identities, resources, and baseline version.
2. Reconcile existing rights against approved duties.
3. Design narrow roles, temporary grants, and retained exceptions.
4. Test in appropriate environments, including rare flows.
5. Apply to small groups or observable scopes.
6. Verify effective permissions and business operations post-change.
7. Remove legacy grant paths once new paths are ready per plan.
8. Finalize evidence and hand over monitoring accountability.

During transitions, old and new permissions may coexist. During that time, negative tests can fail due to lingering old rights. Record transitional states clearly and close the item only once the final configuration is verified.

### 8.2. Monitoring Business Impact

Signals to watch include app authorization errors, failed background tasks, queue backlogs, failing recovery jobs, and spikes in support tickets.

Analyze post-tightening failures by action, identity, and resource. Do not immediately restore broad admin roles just because one job failed. The root cause may be a single missing narrow permission, wrong resource scope, or an app using the wrong identity.

If restoring permissions is necessary to protect service availability, tie that change to an incident, owner, expiration, and remediation plan. After restoration, prior acceptance conclusions must be revisited against the new configuration.

### 8.3. Rollback Must Not Become Permanent Privilege

Rollback plans must specify:

- Trigger conditions and decision-makers.
- Which configuration or permission scope gets restored.
- Time limit and monitoring level while broad permissions are re-opened.
- How service recovery is verified.
- Who is responsible for narrowing permissions back down afterward.
- Which evidence must be updated before re-closing the item.

Rolling back a permission change does not always mean simply reverting a policy file. Tokens, sessions, credentials, or target-side assignments may also need corresponding handling.

## 9. Handover Evidence Package

Good evidence lets someone else answer: **who had what rights, on what targets, at what time, under which config, and what was tested.**

A package may include:

| Component | Required Content |
|---|---|
| Acceptance scope | Services, environments, resource groups, identity types |
| Baseline | Version of duty-to-permission matrix, approving owner |
| Effective configuration | Relevant policies/roles/group memberships, extraction time, source references |
| Test results | Scenarios, identities used, expected vs. actual outcomes |
| Revocation evidence | Expiration or revocation timestamps, token/session behavior, observed lag |
| Exceptions | Rationale, scope, risk, compensating controls, approver, expiration |
| Operational handover | Monitoring owner, re-review triggers, and change workflow |

Timestamps should include clear timezones; related systems need time correlation to stitch events. Event IDs or request IDs are usually more useful than contextless screenshots.

Do not place passwords, private keys, usable tokens, or real secrets into the package. Keep only identifiers, versions, and sufficient verification evidence; redact or scrub sensitive data per organizational retention policy.

Evidence should not depend entirely on the person who just received privileges. For critical assets, separate permissions for editing configs, approving access, and protecting evidence appropriately. Letting someone grant themselves rights and delete all traces undermines post-facto verification.

## 10. Sample Result Record

The sample below illustrates acceptance record content only. It is not a PAM product configuration schema or a file to load directly to enforce permissions.

```yaml
control: least-privilege
scope:
  environment: production
  service: payment-service-a
  resource_set: approved-payment-hosts
baseline:
  reference: LP-BASELINE-PAYMENT-A-v3
  owner: payment-operations
checks:
  identity_inventory: PASS
  effective_permissions: PASS
  allowed_operations: PASS
  denied_operations: PASS
  expiry_and_revocation: PASS
  alternate_access_paths: PASS
evidence:
  configuration_reference: CHANGE-EXAMPLE-104
  test_reference: LP-TEST-EXAMPLE-021
  observed_revocation_seconds: 45
  revocation_scope: new-privileged-operations
  existing_sessions: terminated-and-retested
exceptions:
  - id: LP-EXCEPTION-EXAMPLE-02
    purpose: emergency-recovery
    owner: platform-security
    review_due: before-next-production-release
decision:
  result: PASS_WITH_APPROVED_EXCEPTION
  approved_by: designated-risk-owner
  review_trigger: privilege-policy-or-access-path-change
```

The 45-second figure is illustrative dummy data, not a target or guarantee for all systems. Every scope requires its own revocation targets and measurements. The PASS labels in the sample must be replaced with real, evidence-backed outcomes before use.

Status with exceptions must be displayed transparently rather than changed to pure PASS to beautify the checklist. If release policy does not allow that exception type, keep the item failing.

## 11. Practical Acceptance Checklist

### 11.1. Scope and Grant Justification

- [ ] Human and machine identities in scope are identified.
- [ ] Every identity has a clear owner and usage purpose.
- [ ] Valid duties and resource scopes are agreed upon.
- [ ] Every sensitive permission has a rationale matching the duty.
- [ ] Periodic tasks, recovery, and infrequent business flows are accounted for.
- [ ] Standing permissions and exceptions have dedicated justifications.

### 11.2. Effective Permissions and Privilege Boundaries

- [ ] Direct assignments, groups, inheritance, and federated roles are reconciled.
- [ ] Ability to activate or assume additional roles is checked.
- [ ] Paths to obtain credentials/tokens of other identities are inspected.
- [ ] Permissions to modify code, scripts, configs, and pipelines that could escalate privilege are examined.
- [ ] Production scope is cleanly separated from other environments.
- [ ] Secret retrieval rights are scoped to each workload's needs.
- [ ] Direct access paths outside PAM have been checked.
- [ ] PAM administration and evidence rights have appropriate separation of duties.

### 11.3. Temporary Grants, Expiration, and Revocation

- [ ] JIT, if used, has clear scope, conditions, and duration.
- [ ] Pre-activation and post-activation permissions have been tested.
- [ ] JEA or equivalent delegation mechanisms have tested operations and parameters.
- [ ] Expiration and early revocation have been tested.
- [ ] Behavior of tokens, caches, and active sessions is documented.
- [ ] Revocation lag and scope meet agreed requirements.
- [ ] Break-glass has usage controls and post-use handling.

### 11.4. Testing and Handover

- [ ] Authorized tasks execute under the intended identity.
- [ ] Out-of-scope tasks are denied by genuine permission controls.
- [ ] Tests caused no unauthorized changes or out-of-scope impact.
- [ ] Final configuration matches the tested version.
- [ ] Evidence includes sufficient timestamps, identities, resources, and outcomes.
- [ ] Exceptions have approvers, expirations, and remediation plans.
- [ ] Rollback and re-narrowing plans exist if needed.
- [ ] Monitoring of changes and re-review triggers have been handed over.

Do not check a box based solely on verbal assurance without proper evidence. When an item does not apply, record the rationale; "not applicable" is not a way to skip an uninventoried access path.

## 12. PASS, Exception, or Not Ready Decisions

Three operational dispositions may be used depending on internal process:

**PASS:** mandatory conditions in scope are met; legitimate work and permission limits are proven; evidence matches final configuration.

**PASS_WITH_APPROVED_EXCEPTION:** foundational conditions are verified, with a process-permitted exception remaining. Exceptions must specify limits, acceptor, expiration, compensating controls, and closure plan. Acceptance belongs to authorized decision-makers, not inferred by whoever fills out the checklist.

**NOT_READY:** critical evidence is missing, uncontrolled escalation paths remain, legitimate work fails, or revocation fails requirements. Record clear criteria for retesting.

Examples insufficient to sign off PASS:

- On-call account holds one narrow role, yet remains in a legacy admin group.
- JIT is enabled, yet expired sessions still let tokens run new privileged commands past requirements.
- Workload runs successfully only thanks to an admin's temporarily placed credentials.
- Actions are denied only because the test account couldn't log in.
- Staging passed, yet production has different group assignments not reconciled.
- An exception expired while the permissions remain active.
- Monitoring logs exist, yet there is no evidence out-of-duty actions are blocked.

A finite test suite never proves absolutely zero escalation paths remain. Conclusions must state exact inventoried scope, reviewed configs, and tested scenarios; residual risks must flow through appropriate risk processes.

## 13. Sustaining State After Go-Live

Least privilege can erode after acceptance when adding apps, rotating on-call staff, opening temporary incident rights, or changing pipelines. Handover must therefore include re-review triggers:

- Changes to roles, groups, or policies affecting production.
- Changes to service identity owner or purpose.
- Addition of new resources, environments, or access paths.
- Changes to PAM components, vaults, connectors, or identity mechanisms.
- Changes to credentials, tokens, provisioning, or revocation workflows.
- Incidents requiring broadened permissions, break-glass use, or rollback to old rights.
- Expiring exceptions or detection of rights exceeding baseline.

Supporting metrics may include count of unowned identities, unjustified standing permissions, overdue exceptions, and unreviewed permission changes. Metrics need clear scopes and denominators; attractive numbers do not replace checking effective permissions.

Do not automatically remove a permission solely because no logs show usage over a short period. Conversely, do not keep a permission forever just because an incident once needed it. Owners must re-evaluate need and pick the appropriate grant method.

## 14. Self-Check Scenario

An operations team reports least privilege is complete because all users log in via PAM and all sessions are recorded. Further inspection reveals on-call accounts can still read shared admin credentials in the vault, and target host sessions can still perform admin tasks after activation expires.

In this scenario, login path and observability improved, yet insufficient basis exists to sign off least privilege. You must establish the purpose and scope of credential read rights, check whether those credentials work outside duty scope, and reconcile session behavior against expiration and revocation requirements.

If the valid need is solely restarting a service, remediation should target that exact capability: narrow target-side rights, restrict credential retrieval paths, enforce time bounds, and retest both allowed and denied actions. Post-change, acceptance records must reflect the new config, actual results, and any retained exceptions.

"Least privilege enabled" is signed off only when approved duties, effective permissions, test results, and operational accountability connect cleanly within a well-defined production scope.
