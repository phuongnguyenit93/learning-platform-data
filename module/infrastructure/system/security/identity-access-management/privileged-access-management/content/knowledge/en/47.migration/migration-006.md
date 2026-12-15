# Migrate Cloud Role

## 1. Objectives and Scope

Migrating cloud roles in a Privileged Access Management (PAM) program means moving how a person or workload receives, uses, and loses privileged cloud access from a legacy model into a controlled model. This work is not just creating a new role and copying policies. A role may already have well-scoped permissions yet still be reachable via overly broad trust, long-lived credentials, role chaining, or an entitlement path outside PAM.

After this lesson, learners can:

- Thoroughly inventory roles, permissions, entitled principals, and dependent systems.
- Distinguish permissions, trust, assignments, sessions, and organizational boundaries when planning migration.
- Design target least-privilege roles for administrators and workloads.
- Run pilots, test positive and negative permissions, and execute cutover in waves.
- Revoke legacy access paths, inspect live sessions, and retain evidence for auditing.
- Roll back by user or workload cohort without unconditionally restoring old privileges.

In this lesson, "cloud role" is used in a general sense. Providers have different models: some platforms use roles with attached permission policies and trust policies; some use role definitions with role assignments at a scope; some assign a role to a principal via policy bindings. Similar names must not be assumed to carry identical semantics.

YAML templates and pseudocode in this lesson express design intent, not configurations directly applicable to a specific provider.

## 2. Identify What Is Being Migrated

A project named "migrate role" may actually involve several types of changes.

| Change Type | Example | Key Risk |
|---|---|---|
| Change authentication path | From access-key accounts to federation | Legacy path remains active |
| Change authorization method | From standing privilege to time-bounded activation | Approval expires, yet assignment is not removed |
| Split roles | From one shared admin role into task-specific roles | Missing dependencies or keeping excess privileges |
| Change scope | From organization-wide to one account, subscription, or project | Accidentally granting at parent or broader scope |
| Change workload identity | From service account keys to workload identity | Mismatched claims, audience, or deployment environment |
| Change PAM platform | Switching brokers or approval systems | Two systems both holding authority to grant privileges |
| Change cloud or org structure | From one resource model to another | Mapping by name with wrong permission semantics |

Explicitly record which types of changes are executed in the current wave. Changing identity provider, policies, environment boundaries, and deployment tools simultaneously makes root-cause analysis difficult when failures occur.

A good baseline answers:

1. Who currently has the ability to assume the role?
2. Who actually used the role and for which tasks?
3. Which resources can the role affect?
4. Which paths can continue granting or restoring old privileges?
5. Which conditions prove the transition is complete?

Successful migration must be demonstrated by access behavior and revocation capability, not merely by the existence of target roles.

## 3. Modeling Effective Permissions

### 3.1. Five Components to Separate

**Principal** is the user, group, service identity, or workload wishing to perform an action.

**Permission** describes the actions and resources the role permits. In some systems, a role is simply a set of permissions; assigning the role brings those privileges to the principal.

**Trust or federation relationship** defines who can assume or impersonate that identity, from which issuer, with what claims and conditions. Not every platform attaches trust directly to a role.

**Assignment or binding** connects a principal to a role at a scope and may carry conditions, durations, or an activation mechanism.

**Session or token** is the bearer of privilege used after authorization. Token lifecycle may not align with request, approval, or assignment lifecycles.

Beyond these components, effective permissions are also shaped by organizational policies, resource policies, permission boundaries, deny policies, network controls, device controls, and other platform-specific mechanisms.

A mental model can be used:

~~~text
Access request
    |
    v
Verify principal and identity source
    |
    v
Check trust / binding / assignment
    |
    v
Evaluate permissions + scope + conditions + related policies
    |
    v
Issue or use token / session
    |
    v
Target resource decides allow or deny
~~~

This is not a universal policy evaluation formula for every cloud. Evaluation order, allow/deny combination rules, and caching behavior must be confirmed for the deployed platform.

### 3.2. JIT Authorization Differs from Short-Lived Tokens

Just-in-time (JIT) grants privileges for a specific duration or need. Short-lived tokens reduce the lifetime of the privilege bearer. The two mechanisms complement each other but do not replace one another.

A role allowing continuous retrieval of short-lived tokens without activation can still produce effective standing access. Conversely, an approval expiring after 20 minutes does not guarantee already-issued tokens expire after 20 minutes.

Manage at least these timestamps:

- When the request was approved.
- When the assignment or activation starts and ends.
- When each token is issued and expires.
- Ability to exchange, refresh, or continue obtaining tokens.
- Policy propagation latency and revocation enforcement latency.
- Long-lived sessions or connections already established with target services.

When designing durations, do not just take the smallest number and assume it takes effect. Verify whether the token-issuing system actually caps lifetime to remaining activation time. If unsupported, choose token lifetimes, buffers, and session-termination mechanisms suited to risk.

## 4. Inventory Roles and Access Paths

### 4.1. Data to Collect

For each source role, build a minimum profile:

| Data Group | Content |
|---|---|
| Identification | Immutable role ID, display name, environment, scope |
| Owners | Service owner, data owner, IAM team, approver |
| Human and machine users | Users, groups, service principals, workloads, third parties |
| Permissions | Direct policies, inherited policies, data permissions, and admin permissions |
| Trust and bindings | Issuers, trusted principals, claims, conditions, scope |
| Sessions | Token lifetime, renewal capability, role chaining, long-lived connections |
| Dependencies | Pipelines, schedulers, scripts, SDKs, infrastructure templates, recovery paths |
| Usage trace | Executed tasks, touched resources, denied errors |
| Bypass paths | Legacy credentials, other groups, standby roles, role-granting or impersonation rights |
| Constraints | Organizational, regional, network, device, and operational schedule limits |

Do not infer a role is unnecessary simply because no activity appears in a short log window. Quarterly tasks, disaster recovery, failover, or incident response may not appear. Combine logs, configurations, schedules, and owner confirmation.

### 4.2. Dependency Relationships Matter More Than Role Lists

For example, a deployment pipeline may traverse the chain:

~~~text
CI workload
  -> federated identity
  -> deployment role in production environment
  -> ability to assign runtime identity to application
  -> application accesses data and encryption keys
~~~

The pipeline may not read data directly, yet it has permission to assign or change an identity that can read data. Inspecting only the role's direct action list would underestimate privilege.

Identify transitive privileges such as:

- Creating or modifying roles, policies, assignments, and bindings.
- Changing trust or federation source configurations.
- Impersonating principals or attaching identities to compute.
- Modifying pipelines, artifacts, bootstrap scripts, or privileged app configs.
- Reading, replacing, or using secrets, encryption keys, and credentials.
- Disabling or modifying audit logs, alerts, and evidence storage.

These permissions do not always create escalation paths in every configuration. Analyze against target resources, attached conditions, and other permissions held by the same principal.

### 4.3. Baseline Must Include How Configuration Is Maintained

Manually deleting an assignment may hold only until the next run of Terraform, a group-sync tool, or an internal reconciler.

Before cutover, identify the authoritative configuration sources:

- Which repository manages the infrastructure?
- Which system automatically recreates roles or assignments?
- Are there sync jobs from directories or ticketing?
- Which pipelines have permission to modify IAM?
- Who can change policies out of process?

Changes must be reflected in the configuration source and verified on the live cloud. A clean plan does not prove the running state is right; conversely, a right current state does not prove it will survive the next reconciliation run.

## 5. Design Target Roles Under Least Privilege

### 5.1. Map by Task and Resource

Do not map by name alone, such as "AdminOld" to "AdminNew." A legacy admin role may contain multiple purposes needing separation:

| Legacy Need | Target Design Direction | Boundaries to Test |
|---|---|---|
| View production status | Observer role | Cannot read secrets or sensitive data payloads beyond need |
| Restart services | Operational role with activation | Cannot modify IAM or runtime identities itself |
| Deploy releases | Pipeline-dedicated role | Restricted to specific environment, artifacts, and resources |
| Modify IAM | Dedicated identity-admin role | Independent approval and change evidence |
| Emergency recovery | Dedicated break-glass path | Periodic testing, limits, and alerts on every use |

These boundaries are design targets. Test specifically because a seemingly narrow action can open other privileges. For instance, deploying code to a running service with a strong identity may allow that code to exercise runtime privileges.

If the platform does not support controls at the desired granularity, constrain further via scopes, intermediate resources, approvals, execution environments, and monitoring. Do not describe a limit as enforced if it exists only in procedural documentation.

### 5.2. Separate Human and Workload Access

For humans:

- Use individual identities to preserve accountability.
- Require authentication commensurate with privilege level, potentially including MFA and device signals.
- Tie activation to purpose, ticket, scope, and duration.
- Separate requester and approver for tasks requiring separation of duties.
- Limit ability to chain into other roles or identities.

For workloads:

- Use workload identities or appropriate federation mechanisms if supported by the platform.
- Restrict issuer, audience, subject, and claims tied to a specific repository, environment, or service.
- Separate production and non-production workloads.
- Do not apply interactive human MFA flows to automated jobs.
- Control bootstrap credentials and permissions to edit federation config.
- Establish an owner, review schedule, and deprovisioning mechanism when workloads retire.

Do not grant a workload a human role just for convenience. Conversely, do not let administrators use workload identities to bypass approvals.

### 5.3. Target Trust Is Part of the Permission Change

A very narrow permission policy can still pose risk if any workload from the same organization can assume the role.

For federation, verify:

1. Which token issuer is trusted?
2. For which audience are tokens issued?
3. Do subject or claim sets tightly identify the workload?
4. Are claims guaranteed by the token issuer or self-asserted by the caller?
5. Who can modify the repository, branch, environment, or job definition the trust relies upon?
6. Is there any path to use a test-environment token to obtain production privileges?

Do not use easily changed emails, labels, or names as sole proof of identity when the platform offers immutable identifiers and reliable claims. Do not assume session tags or caller-passed attributes are verified at every step.

## 6. Build Manifests and Acceptance Criteria

Manifests help the deployment team reconcile each source role against the target design. They are design records, containing no tokens or secrets.

~~~yaml
migration:
  id: pam-cloud-wave-03
  environment: production
  source:
    roleRef: legacy-prod-operations
    scopeRef: payments-production
    configurationOwner: platform-iam
  target:
    roleRef: payments-operations-jit
    permissionProfile: restart-and-observe
    scopeRef: payments-production
    accessClass: human
    activation:
      requestedMinutes: 20
      approvalRequired: true
      independentApprover: true
    session:
      requestedMaximumMinutes: 15
      refreshAfterActivationEnds: false
      terminationBehavior: must-be-verified
  dependencies:
    - scheduled-maintenance
    - incident-runbook
  validation:
    positive:
      - observe-service-health
      - restart-approved-service
    negative:
      - change-iam-assignment
      - read-production-secret
      - access-nonapproved-scope
  cutover:
    owner: platform-operations
    evidenceRef: pam-cloud-wave-03-evidence
    rollbackUnit: service-and-principal-cohort
~~~

Duration fields record design intent only. Before deployment, reconcile against actual limits of the provider, PAM mechanism, and target service. If unenforceable, revise the design or record compensating controls and accepted risk.

Acceptance criteria must be measurable. For example:

- Principals in the pilot complete defined operational tasks.
- Principals outside the pilot cannot obtain the new role.
- Production activations do not self-approve.
- New tokens cannot be obtained after activation ends.
- Behavior of already-issued tokens and long-lived sessions is tested, with residual duration recorded.
- IAM edits, secret reads, and out-of-plan scopes are denied.
- Audit events trace back to the exact person or workload.
- Old assignments are removed in config source and cloud, and do not reappear.
- A verified emergency path exists if the PAM service is unavailable.

Each criterion requires an owner, test, and evidence. Time thresholds are chosen based on system risk, not a fixed set of numbers applied as a standard for every environment.

## 7. Prepare Pilot and Testing

### 7.1. Choose a Representative Pilot

A pilot should not consist solely of easy-to-move read-only roles. It should represent primary patterns:

- A user group with interactive activation.
- A scheduled workload.
- A federated pipeline.
- A cross-account, cross-project, or cross-tenant access case if applicable.
- An infrequent yet critical task such as maintenance or recovery.

The pilot set must be small enough to contain impact. Other groups remain on the current plan until given an explicit migration schedule.

### 7.2. Test Matrix

| Test Group | How to Observe | Required Outcome |
|---|---|---|
| Permitted tasks | Execute with pilot principal and scope | Succeeds, with audit |
| Out-of-need tasks | Call action outside permission profile | Denied |
| Wrong principal | Use identity outside permitted group | Does not receive privileges |
| Wrong claim or issuer | Use controlled negative case | Rejected |
| Wrong environment | Test workload requests production role | Denied |
| Activation expired | Attempt to obtain new token | Not newly issued |
| Existing token | Attempt action before and after revocation point | Matches designed behavior and duration |
| Long-lived session | Keep connection across expiration boundary | Behavior verified separately |
| Role chaining or impersonation | Attempt transition to another identity | Only approved paths work |
| PAM or IdP outage | Execute bounded drill | Access control and recovery match design |
| Config reconciliation | Run configuration management process | Does not restore old assignments |

Policy simulators or static analyzers help catch bugs but do not replace testing on the real access path. They may not cover all resource policies, dynamic conditions, caches, or target service behaviors.

Negative permission tests must use test resources and non-destructive actions. Reading real sensitive data is unnecessary to prove data read access is denied.

### 7.3. Evidence to Retain

Each test should store:

- Plan ID, source role, and target role.
- Version or fingerprint of policy and trust configurations.
- Executing principal, scope, and timestamps using an agreed clock source.
- Corresponding request, approval, and activation.
- Sanitized API call or administrative operation results.
- Audit event ID, session ID, or correlation ID if available.
- Expected result, observed result, and resolution decision.

A single HTTP code or "AccessDenied" line does not prove the new role is right. It could stem from networking, wrong resource, or another policy. Reconcile identity, request, and effective policies for that exact test case.

## 8. Phased Cutover

A practical procedure can include the following steps.

### Step 1: Lock Baseline and Change Window

Record current configuration, dependency list, owners, and emergency access methods. Lock the authoritative configuration source and drift detection mechanism. If concurrent IAM changes exist, bring them into the same workflow or temporarily freeze them during the cutover window.

Do not disable auditing to reduce noise during the transition.

### Step 2: Create and Verify Target Path

Create roles, trust, bindings, activation workflows, and appropriate logging. Initially allow only the selected pilot group or workload. Check effective privileges of the migration execution account or automation; do not grant a migration tool permanent org-wide admin rights just because it needs to create some assignments.

### Step 3: Switch One Rollback Unit

For humans, switch one defined principal group and scope. For workloads, update identity-retrieval config, role references, or token mechanisms for the specific deployment.

After updating, prove the task is using the new identity. A succeeding job may still be using old credentials due to SDK credential provider chain order, caches, environment variables, or leftover configs.

### Step 4: Observe and Reconcile

Monitor authentication errors, authorization errors, activation counts, sensitive permissions, and audit correlation. Compare against real task schedules, including scheduled jobs that have not run immediately post-deploy.

Do not automatically add wildcard permissions when hitting a denial error. Find the failing action, resource, principal, and condition; confirm the need before adjusting to the narrowest scope required.

### Step 5: Block New Issuance via Source Path

Depending on platform and model, it may be necessary to remove old bindings, update trust, lock role-assumption paths, or disable long-lived credentials. Actions must be chosen per actual mechanism, tested, and owned.

The goal here is preventing new privilege issuance via the old path. Do not yet conclude that all existing tokens or sessions have terminated.

### Step 6: Handle Old Tokens, Sessions, and Connections

Identify issued tokens, revocation capability, remaining lifetimes, and services still accepting them. Where revocation features exist, test actual scope and effectiveness on the specific token type.

If immediate revocation is impossible, block new issuance, apply suitable restrictions if available, monitor until residual lifetimes expire, and verify no usage remains. For high-risk privileges, unacceptable residual duration may be grounds to block cutover.

Changing trust or deleting a role must not be assumed to instantly invalidate all issued tokens and connections.

### Step 7: Clean Up Legacy Paths and Close Wave

Remove old references in pipelines, scripts, runbooks, and configs. Remove unneeded groups or assignments; dispose of credentials, secrets, and migration automation privileges per plan.

After one reconciliation cycle, verify legacy paths are not recreated. Retain configurations and evidence per defined retention periods, without keeping active credentials as a "backup."

Proceed to the next wave only when current wave criteria pass or open items have explicit resolution decisions.

## 9. Coexistence and Controlled Rollback

### 9.1. Coexistence Must Be Bounded

During a pilot, old and new paths may coexist for a period. That creates risk of effective permissions exceeding the target design.

For example, a user receives a new role allowing only restarts while still belonging to the old admin group. A successful restart test does not prove new privileges suffice, and a successful secret read might come from the old group.

Verify separately which identity and grant path was used during testing. When negative-testing the new role, avoid letting other privileges of the same principal skew results; use a controlled test principal or session.

Coexistence windows require:

- Purpose, scope, and end timestamp.
- List of principals still using the legacy path.
- Alerts for legacy-path activity post-cutover.
- Authority permitted to approve extensions.
- Closure criteria and revocation evidence.

### 9.2. Rollback by Root Cause

Rollback restores capability to perform necessary tasks within a defined scope. It does not mean restoring all legacy privileges.

| Situation | Handling Approach |
|---|---|
| Missing permission for a valid task | Add minimally via process or roll back specific workload |
| Claim mismatch preventing workload from assuming role | Fix trust with verification or revert deployment identity config |
| PAM service failure | Use approved emergency path per runbook |
| New role grants excessive scope | Block new issuance, handle sessions, and fix policy before continuing |
| Legacy credential or role suspected compromised | Isolate and rotate credentials; do not re-enable suspected path |
| System recreates old bindings automatically | Fix config source and reconciler, then verify state |

A rollback trigger should be specific, such as a critical production task blocked beyond allowed recovery time, or loss of audit correlation for privileged access. Thresholds are set by owners prior to cutover.

Each rollback must log before/after state, principals whose access was restored, exception expiration, and plan to return to the target role. If temporary privileges are needed, they must also have an owner and revocation timestamp.

## 10. Example: Moving a Production Operations Role to PAM

### 10.1. Source State

The operations team uses one shared role with broad permissions across all of production. A directory group can assume the role at any time. Deployment pipelines also use this role via credentials stored in the CI system.

Problems:

- No separation between administrators and pipelines.
- Users hold standing privileges.
- One compromised or misconfigured scope affects multiple services.
- Hard to distinguish human actions from automation.
- CI credentials live longer than a single run.

### 10.2. Target Design

Split into three paths:

1. Observer role for users within service scope.
2. JIT operations role for defined tasks, requiring approval in production.
3. Dedicated deployment role for CI workloads, using federation and trust restricted by workload and environment.

IAM administration remains on a separate path. If the pipeline must assign runtime identities, that permission is analyzed separately to prevent arbitrarily selecting a stronger identity.

### 10.3. Transition Sequence

~~~text
Inventory shared role and dependencies
  -> Create three target paths, configure auditing
  -> Pilot operations group + one pipeline
  -> Prove tasks use exact new identities
  -> Run negative tests and activation/token expiration behavior
  -> Block assuming shared role by both humans and CI
  -> Handle remaining sessions/credentials
  -> Verify reconciliation and close source role
~~~

Two especially important tests:

- Operations users cannot edit trust on the deployment role.
- CI workloads outside approved environments cannot assume the production role.

Post-cutover, if the job still succeeds yet logs show the old principal, the transition has failed. Locate the old credential or fallback path before deleting source configurations.

### 10.4. Wave Closure Evidence

Closure records include role mappings, test results, sample requests and approvals, target operation audits, proof no new tokens are issued via old paths, residual session check results, and reconciliation results.

The service owner confirms both routine and scheduled tasks are covered. The IAM team confirms trust and permissions did not expand beyond design. Operations keeps updated recovery runbooks.

## 11. Common Mistakes and How to Fix Them

### Mistake 1: Copying Legacy Admin Policies Verbatim

**Symptom:** new role still has broad privileges, differing only in name and granting tool.

**Resolution:** classify tasks, separate humans and machines, narrow scope, inspect transitive privileges. For privileges not yet reducible, document reason and remediation plan instead of claiming migration solved least privilege.

### Mistake 2: Changing Only Permissions, Ignoring Trust

**Symptom:** unintended workloads or principals can still assume the role.

**Resolution:** review issuers, audiences, subjects, assignments, nested groups, and config-edit permissions. Run negative cases for wrong principals and wrong environments.

### Mistake 3: Assuming Approval Expiry Equals Privilege Expiry

**Symptom:** after activation ends, already-issued tokens can still call APIs.

**Resolution:** separate approval, assignment, token, and connection lifecycles. Check real revocation capability; constrain tokens and renewals upfront as needed.

### Mistake 4: Testing Only the "Happy Path"

**Symptom:** required tasks run, yet it is unknown whether users can read secrets or modify IAM.

**Resolution:** build a negative test matrix before cutover, use controlled-privilege principals, and reconcile access decision logs.

### Mistake 5: Keeping Old Credentials Indefinitely as a Backup

**Symptom:** all tasks migrated, yet old keys remain in CI or secret stores.

**Resolution:** assign owner, deadline, and deactivation evidence; replace backup keys with a controlled emergency runbook.

### Mistake 6: Evaluating Privileges Solely from Usage Logs

**Symptom:** removing privileges needed for recovery tasks that did not appear in the log window.

**Resolution:** supplement with job schedules, drills, owner confirmations, and dependency docs. Treat logs as evidence of what was observed, not all valid needs.

### Mistake 7: Removing Cloud Privileges While Leaving Old Code Configs

**Symptom:** assignments reappear after a deployment.

**Resolution:** update config sources, block pipelines from recreating old paths, check drift after reconciliation.

### Mistake 8: Audits Record Only Broker or Shared Role Identity

**Symptom:** privileged actions are seen, yet cannot be traced back to requester or workload run.

**Resolution:** preserve identity chain from request to session and cloud events via platform-supported mechanisms. Verify trust in claims and correlation labels, rather than relying solely on caller-supplied strings.

## 12. Practice Exercise

### Problem Statement

A payment service has three needs:

- Operations team views logs and restarts services.
- Pipeline deploys production releases.
- Security team modifies assignments upon approved requests.

Currently all use one shared administrative role. This role has long-lived credentials in CI; operations can assume the role at any time. A weekly reconciliation job also uses the role but lacks an owner in the migration list.

Create a plan to migrate this cloud role to PAM.

### Required Deliverables

1. Profile of the source role, principals, and dependencies, including the reconciliation job.
2. Target role mapping by task, scope, and identity type.
3. Trust and duration design for humans and workloads.
4. Test matrix of at least eight test cases including negative permissions.
5. Cutover runbook by rollback unit.
6. Criteria to close legacy paths and evidence record.

Do not include real secrets or tokens in exercise artifacts.

### Self-Assessment Prompts

- Does the reconciliation job have a confirmed owner and tasks before moving or removing privileges?
- Can the pipeline choose arbitrary runtime identities or edit its own trust?
- Can operators bypass approvals via old groups or role chaining?
- Does deployment permission indirectly allow running code under a stronger identity?
- Was the credential provider chain checked to prove CI uses the new path?
- Were existing tokens tested after activation expiration?
- Does rollback restore suspected compromised credentials?
- Can the reconciler recreate old assignments?
- Can a cloud event be linked to the exact user or workload run?
- Do completion criteria include revoking old paths rather than merely creating new roles?

A sound plan separates operations, deployment, and IAM administration; treats the reconciliation job as an owned workload; verifies trust, transitive privileges, and residual sessions; and keeps rollback scope small enough for controlled service recovery.

## 13. Key Takeaways

Migrating cloud roles in PAM means migrating the entire privilege-granting and usage path: principal, trust, permissions, assignments, tokens, audits, and revocation mechanisms.

Target roles must be proven through permitted tasks, denied tasks, and accountability. Expiring approvals, removing bindings, or changing trust does not by itself prove all tokens stopped working.

A migration wave closes only when new paths meet needs, legacy paths no longer grant or sustain unplanned privileges, configurations do not recreate old privileges, and evidence suffices for another reviewer to audit the transition decision.
