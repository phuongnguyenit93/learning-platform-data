# Production Deployment Approval

## 1. Why Is Deployment Approval a PAM Problem?

Production deployment approval is the decision permitting a specific change to be deployed into the production environment within a defined scope and time window. This decision must be bound to the change contents, the deployment object, and the executing identity; a standalone "Approve" button is insufficient to describe the privilege granted.

In CI/CD, pipelines can create workloads, modify network configurations, update services, run migrations, or alter application permissions. Therefore, a deployment pipeline is a privileged access path, even when the approver does not log directly into servers. PAM must control that access path from request time until credentials, sessions, and temporary privileges are revoked.

For example, a team wants to deploy a payment service image into production. What needs to be permitted is not "the pipeline gets to be administrator for 30 minutes," but rather:

> Permit the verified pipeline deployment identity to update specifically the payment service, in the exact environment and deployment region, using the exact approved artifact, within the validity window; forbid modifying IAM policies or reading unrelated secrets.

This lesson uses PAM in the sense of controlling privileges for both human and machine identities. The objective is to connect the approval decision with least privilege, just-in-time and just-enough access, credential management, execution monitoring, and reconcilable evidence.

## 2. Distinguishing Decisions Commonly Lumped Together

A deployment often involves several distinct decisions. Separating them prevents a valid signal from being used as a blanket license for every action.

| Decision | Question to Answer | Does Not Automatically Permit |
| --- | --- | --- |
| Source code review | Are the changes in code acceptable? | Moving every artifact from that branch into production |
| Artifact acceptance | Does the artifact have suitable provenance, tests, and check results? | Deploying into every environment |
| Change approval | Are the business and operational impacts of the change acceptable? | Granting unplanned infrastructure privileges |
| Deployment approval | Is this exact deployment permitted under the stated conditions? | Reusing the decision for another run |
| PAM grant | Which identity may perform which action, on which resource, for how long? | Bypassing approval conditions or artifact checks |
| Outcome verification | Did the system reach the desired state after deployment? | Confirming that all credentials have been revoked |

An organization may combine some decisions within the same workflow, yet must preserve the meaning and evidence of each decision. Reviewing a pull request yesterday does not mean the reviewer agreed to run a migration in production tonight.

Approval also does not guarantee a release is bug-free. It confirms that an authorized party accepts a defined change under specific conditions. Testing, privilege constraints, and recovery mechanisms must still operate independently.

## 3. Defining the Object Being Approved

### 3.1. Approving a Deployment Intent

A deployment intent is a structured description of what is intended to be done. This specific name is not mandatory; what matters is that all parties reference the same immutable object.

An intent should express at minimum:

- Request ID and deployment ID.
- Service, environment, tenant or infrastructure account, and deployment region.
- Artifact identified by digest or an equivalent immutable identifier.
- Commit and build details for provenance traceability.
- Deployment workflow version, configuration, and application plan.
- Pipeline identity along with the type of privilege to be granted.
- Permitted actions, excluded actions, and duration.
- Preconditions, stop criteria, and recovery plan.

If runtime configuration or migration scripts are released separately from the image, locking only the image digest is insufficient. Inputs capable of altering deployment behavior must be locked: configuration version, script digest, non-revealing secret references, significant parameters, and privilege change plans if any.

Do not place secret values inside the intent. Record only the identifier, version, or fingerprint needed to verify the exact secret source according to system policy.

### 3.2. Why Branch Names and Image Tags Are Not Enough

A branch name describes a line of development, not a single fixed content over time. An image tag can also be repointed to a different artifact depending on registry management.

If an approver accepts the `release-candidate` tag, and that tag changes before deployment, execution may use an unreviewed artifact. This is the gap between time of check and time of use.

An appropriate binding mechanism must:

1. Lock an immutable artifact before requesting approval.
2. Display that identifier in the request.
3. Bind the approval decision to the entire locked intent.
4. Re-verify the intent and artifact at the point of execution.
5. Require a new decision when contents or scope change meaningfully.

A digest of a canonicalized representation of the intent can be used to detect tampering. However, a digest only proves consistency if where it is computed, stored, and verified are all protected. Someone who can alter both the content and the "trusted digest" can still substitute the request.

### 3.3. Example Intent for Design Discussion

This is illustrative YAML data, not a live runnable configuration for a CI/CD or PAM product:

```yaml
deployment:
  requestId: DEP-2026-0178
  intentVersion: 1
  service: payments-api
  environment: production
  target:
    account: prod-payments
    region: region-a
    namespace: payments
  artifact:
    digest: "<immutable-artifact-digest>"
    buildId: build-4812
    sourceCommit: "<verified-commit>"
    provenanceEvidenceId: provenance-4812
  execution:
    workflowRevision: "<locked-workflow-revision>"
    configurationDigest: "<configuration-digest>"
    migrationDigest: null
    workloadIdentity: deploy-payments-prod
    actions:
      - update-existing-workload
      - read-rollout-health
    forbiddenActions:
      - modify-iam-policy
      - export-application-secret
      - create-unrelated-workload
  approval:
    policyVersion: prod-change-v4
    intentDigest: "<canonical-intent-digest>"
    requestedWindow:
      notBefore: "2026-12-02T02:00:00Z"
      notAfter: "2026-12-02T02:30:00Z"
  recovery:
    approvedArtifactDigest: "<previous-version-digest>"
    procedureRevision: rollback-payments-v3
    databaseRollbackIncluded: false
```

The `forbiddenActions` entries help readers understand scope, but do not by themselves create an enforcement policy. The granting system and target platform must enforce corresponding restrictions. If the actual role still holds full account administrative rights, a forbidden list in YAML does not reduce privilege.

## 4. Separation of Duties and Authority

### 4.1. Roles in a Deployment

| Role | Primary Responsibility | Required Constraints |
| --- | --- | --- |
| Requester | Prepare the change, intent, test results, and recovery plan | Cannot self-approve outside defined exceptions |
| Approver | Assess impact and acceptance conditions | Approve only within assigned scope |
| Policy engine | Check conditions, decision validity, and role relationships | Must not accept an "approved" result from untrusted input |
| PAM service or broker | Grant temporary privilege to verified execution identity | Must not grant broader access than intent and target policy |
| Deployment pipeline | Perform permitted actions | Cannot alter intent or self-escalate privileges |
| Monitoring operator | Observe rollout, decide to halt or trigger recovery per authority | Cannot use halt mechanisms to acquire extra admin privileges |
| Evidence reviewer | Reconcile request, decision, privilege grant, and outcome | Must not rely solely on logs self-recorded by the pipeline |

One person may hold multiple roles in a small team, yet conflicting relationships must be expressed and handled through policy. For high-risk changes, independent approvers or multiple authority groups may be required. There is no single number of approvers suitable for every case.

### 4.2. Self-Approval Controls Must Be Identity-Based

Blocking the same account from clicking two buttons is insufficient if one person holds multiple accounts or can control an approval bot. Requesters, change authors, approver identities, and delegation mechanisms must be cross-checked at the level supported by the identity management system.

At the same time, not every past commit by a person in the repository should be treated as an absolute conflict. Rules must clearly define which relationships break independence: author of the change under consideration, requester, someone able to modify evidence, or someone controlling a bot identity used for approval.

Changes capable of undermining the approval mechanism itself also require separate protection, such as:

- Modifying the approver list or authority group mappings.
- Modifying the production workflow or broker components.
- Modifying token issuance conditions, trust policies, and deployment roles.
- Disabling audit or altering evidence retention policies.

If a requester can edit the workflow to remove the gate and run with pre-existing production credentials, the approval mechanism is merely cosmetic.

### 4.3. Approval Privilege Is Also a Privilege

Production approval rights must be inventoried, assigned an owner, and periodically reviewed. Approver accounts require appropriate protection, especially when an approval decision leads directly to granting production privilege.

When personnel change teams or leave the organization, both deployment permissions and approval rights must be revoked. An approval group still containing former members can reopen a path into production even if deployment credentials have been rotated.

## 5. Control Flow from Request to Privilege Revocation

### 5.1. States and Transitions

```mermaid
flowchart TD
    A["Lock deployment intent"] --> B["Verify conditions and evidence"]
    B --> C["Await approval decision"]
    C --> D["Approved, privilege not yet granted"]
    D --> E["Re-verify intent, identity, and validity window"]
    E --> F["Grant temporary privilege for deployment session"]
    F --> G["Execute and monitor rollout"]
    G --> H["Close session, revoke privilege, reconcile evidence"]
    C --> X["Rejected or expired"]
    D --> X
    E --> X
    G --> Y["Halt or recover under appropriate privilege"]
    Y --> H
```

Every transition must have clear conditions. "Approved" is not yet "holding privilege." Approval may be requested ahead of a maintenance window, but credentials are only issued near execution time after re-checking all preconditions.

### 5.2. Before Approval

The requester provides sufficient information for the approver to understand the change and consequences:

- Artifact and build provenance verified under organizational mechanisms.
- Test and security check results bound to that exact artifact.
- Resource scope, expected impact, and execution window.
- Configuration, data schema, or application permission changes.
- Success criteria, stop conditions, and recovery plan.
- Privileges required by the pipeline, duration, and termination method.

Missing or artifact-mismatched evidence is a state requiring resolution, not a warning the pipeline ignores automatically. Policy may allow exceptions, but exceptions must have separate authority, scope, and evidence.

### 5.3. At Time of Grant

The broker or enforcement point must re-check:

1. The current intent matches the exact approved version.
2. The decision is still valid, unrevoked, and holds sufficient authority.
3. Workload identity, run, and environment match the request.
4. Required verification conditions remain valid per policy.
5. No deployment conflict or lost resource lock exists.
6. The privilege to be granted falls within permitted scope.

If required conditions cannot be verified, standard deployment must be blocked. When the approval or audit service fails, do not automatically fail over to backup administrative credentials embedded in the pipeline.

Checking the approver's current standing also requires rules. For instance, if an approver's authority is revoked prior to grant time, the system may require re-approval. A prior decision should not automatically bypass an emergency revocation order.

### 5.4. After Execution

The pipeline must report structured results, including the actual artifact, affected resources, health check outcomes, recovery actions, and temporary privilege status.

A failed run must still pass through session closure and privilege revocation. A "job canceled" status in CI does not prove that tokens have been invalidated or child processes on the runner have stopped.

If privilege revocation cannot be verified, record this separately and escalate for operational handling. Do not change this result to success simply because the application service is running stably.

## 6. Granting JIT/JEA Privileges to Pipelines

### 6.1. Approval Decisions Should Not Become Secrets

Approvers should not have to copy production passwords or personal tokens into CI to "unlock" a deployment. An approval decision is authorization data; execution credentials are issued separately to the verified pipeline identity.

Where supported by the platform, workload identity and short-lived token exchange can be used to obtain required privileges. The trust anchor must validate relevant attributes such as identity issuer, token audience, repository, environment, workflow, and run. Checking only repository name usually does not express sufficient trust scope.

If a vault must supply credentials, secret retrieval must also be bound to the decision, identity, and lifetime. Do not store long-lived production credentials on runners or use the same secret for every service.

### 6.2. Designing Privileges Around Actual Actions

JIT limits how long a privilege exists. JEA limits the set of actions that can be performed. Both are needed: a system-wide administrative token with a short lifetime can still cause massive impact during that window.

Example for an existing service:

| Need | Suitable Privilege Scope to Consider | Privileges That Should Not Arise by Default |
| --- | --- | --- |
| Update running version | Designated workload resource | Creating arbitrary resources across all namespaces |
| Check rollout | Relevant status and events | Reading all environment secrets |
| Record outcome | Evidence target for that deployment | Modifying or deleting completed evidence |
| Apply migration | Separately approved identity and schema | Administrative rights over the entire DBMS |
| Restore artifact | Permitted artifact and recovery procedure | Executing arbitrary scripts under the name of rollback |

Not every platform allows binding privileges down to an artifact digest directly at the IAM layer. In such cases, combine the IAM layer with a deployment enforcement point or appropriate admission policy. It must be explicit which constraints are enforced by the target platform, which by the broker, and what limitations remain.

### 6.3. Three Clocks to Manage

There are at least three distinct timeouts:

- Approval decision expiration: until when an approved action may start.
- Privilege or credential lifetime: how long the granted privilege persists.
- Execution time limit: how long a rollout is allowed to run.

Approval expiration does not necessarily invalidate an already-issued token automatically. Conversely, a token expiring mid-rollout can leave the system in a half-deployed state. Design must specify how to handle both situations.

Credential renewal must not be an unbounded operation by the pipeline. Each renewal must re-validate the session, intent, and applicable conditions. For rollouts running longer than expected, a new approval or transition to a defined recovery procedure may be needed.

Revoking existing tokens depends on platform mechanisms. If immediate invalidation is not possible, rely additionally on short lifetimes, enforcement points capable of blocking sessions, identity locking, or appropriate isolation measures; do not promise instant revocation when infrastructure does not support it.

## 7. Enforcing at the Trust Boundary

### 7.1. Do Not Trust an "Approved" Flag Self-Sent by the Pipeline

A parameter `approved=true` or a file generated by an earlier job may help orchestration, yet is not authorization evidence if that job can be modified by the requester.

The granting service should verify decisions via an authoritative source or an appropriately protected assertion. The verification channel must resist tampering and bind the assertion to the exact intent, recipient, expiration, and execution session.

The logic example below is pseudocode illustrating check ordering; it is not a complete policy engine:

```text
authorizeDeployment(request, workloadAssertion):
    identity = verifyWorkloadAssertion(workloadAssertion)
    intent = loadImmutableIntent(request.intentId)
    approval = loadAuthoritativeApproval(intent.id)

    require identity.matches(intent.allowedWorkload)
    require request.runId == intent.authorizedRunId
    require canonicalDigest(intent) == approval.intentDigest
    require approval.isApprovedAndNotRevoked()
    require approval.hasRequiredIndependentAuthority()
    require currentTime is within intent.allowedWindow
    require requiredEvidenceStillPasses(intent)
    require approval.isValidForCurrentPolicy()
    require targetAndActionsMatch(intent, request)
    require acquireExclusiveExecutionRight(intent.target, request.runId)

    return createBoundedDeploymentSession(
        identity = identity,
        intent = intent,
        maximumPrivilege = intent.allowedActions,
        lifetime = computePermittedSessionLifetime(intent)
    )
```

In real implementations, checks and state transitions must be designed to handle concurrency. Do not use a "read as unused, then mark later" pattern where two concurrent requests could both slip through.

### 7.2. Replay Protection and Retry Handling

A decision may be restricted to a single deployment or to a pre-defined multi-step plan. That model must be chosen explicitly.

If policy permits only single use, acquiring execution right must be atomic or use an equivalent mechanism to prevent two runs from consuming it simultaneously. Session IDs, run IDs, and idempotency keys distinguish valid retries from a new deployment.

Retries after network errors should not automatically spawn an unmanaged privilege session. The broker should be able to return the status of an already-created session or reject mismatched requests, rather than issuing new credentials on every retry call.

Do not record actual tokens in idempotency keys or logs. When credentials must be reissued for the same session, control the retry count, lifetime, and receiving identity.

### 7.3. Protecting Runners and Untrusted Code Sources

If code from an untrusted pull request can run on a runner holding production credentials, a later approval gate cannot undo prior secret exposure.

A proper design separates untrusted code testing from environments permitted to deploy to production. Deployment runners require appropriate lifecycles, OS permissions, network connectivity, and state cleanup mechanisms.

Do not give jobs processing unapproved code write access to data that production jobs will trust, such as approval marker files, deployment scripts fetched from writable locations, or caches containing execution tools.

An immutable artifact also cannot protect an arbitrary pipeline that executes other code before or after applying the artifact. Both the execution workflow and the components it loads must be controlled.

## 8. Post-Approval Changes and Concurrent Deployments

### 8.1. When Is Re-Approval Required?

The following changes typically alter the accepted object or risk:

- Changing the artifact, impactful configuration, or migration scripts.
- Changing environment, account, tenant, namespace, or deployment region.
- Expanding permissions of the execution identity.
- Switching the workflow to a version with different behavior.
- Exceeding the permitted time window or operational conditions.
- Required evidence changing from pass to fail.

Not every descriptive edit requires re-approval. Fixing a typo in notes might not alter intent meaning if the data model clearly separates descriptive fields from behavior-governing fields. This rule must be predefined; the pipeline cannot self-decide that a scope change is "just a metadata edit."

When an intent changes meaningfully, create a new version linked to the prior version. Preserve the history of the old decision while making clear that it does not authorize the new version.

### 8.2. Why Concurrency Control Is Necessary

Two releases may both be validly approved yet should not be applied concurrently to the same service. They may overwrite configurations, run migrations out of order, or cause the latter's rollback plan to rely on an altered baseline.

The workflow must define the locking unit, such as service and environment, or shared data resources. Avoid locking all of production when only a specific group of resources requires conflict prevention.

After acquiring the lock, verify that the baseline remains valid. If another change has altered the target state from the approved plan, re-evaluate rather than proceeding simply because the decision has not expired.

If the lock is lost mid-deployment, the pipeline should not continue writing arbitrarily. There must be a mechanism for the write point to reject stale session holders, or equivalent assurance that only the session holding valid execution right can mutate state.

## 9. Rollback, Migration, and Emergency Deployment

### 9.1. Rollback Is a Privileged Action

Reverting the system to an older artifact is also a production change. Define which rollbacks were accepted alongside the original request and which cases require a new decision.

A pre-approved recovery plan may specify the target artifact, procedure, scope, trigger conditions, and time limit. This scope should not allow fetching an arbitrary script and calling it a rollback.

Restoring an application version does not equal restoring data. A migration that deleted or transformed data may not be safely reversible by deploying the old image back. For data changes, separately specify compatibility, migration privileges, stop criteria, and data recovery plans.

### 9.2. Partial Deployment

If part of a workload updates and then the privilege session expires, the result is a mixed state. The system should clearly record what was completed, what remains undone, and permitted next actions.

Do not self-grant broader administrative privileges to "finish the job." Execution may resume with a re-verified session if policy allows, or trigger recovery within approved scope. When authority is insufficient, hold in a designed safe-stop state and escalate to incident coordination.

### 9.3. Conditional Break-Glass

During severe incidents, an emergency process may shorten certain routine steps. However, a pre-defined privilege path must exist:

1. Identify the incident and reason for emergency privilege use.
2. Verify the activator along with their delegated scope of authority.
3. Grant temporary privilege sufficient only to perform the specific action.
4. Record and notify according to incident policy.
5. Monitor execution, close the session, and revoke privilege.
6. Conduct post-incident review along with remediation actions.

If the primary approval platform is unavailable, the emergency mechanism must have verification and evidence storage suitable for that failure mode. Do not design a shared account with a permanent password in CI variables and treat it as a continuously operating fallback.

Post-incident review adds accountability; it does not retroactively make unauthorized actions valid after they occurred.

## 10. Deployment Evidence and Monitoring

### 10.1. Reconcilable Evidence Chain

Reviewers must be able to answer four questions: who approved, what was approved, who executed, and what was actually done.

| Evidence Group | Content to Store | Reconciliation Source |
| --- | --- | --- |
| Request | Intent, version, digest, scope, and rationale | Request management system or intent store |
| Decision | Approver identity, timestamp, outcome, policy, and conditions | Approval service |
| Privilege grant | Workload identity, session ID, role, scope, duration, grant outcome | Broker, PAM, or IAM platform |
| Execution | Run ID, workflow revision, actual artifact, actions, and resources | CI/CD and target platform audit |
| Outcome | Rollout status, health checks, halt or recovery | Deployment and monitoring platform |
| Privilege termination | Session revocation, temp credential deletion, or validity check results | PAM, broker, and target system |

Use stable correlation IDs across these sources. Matching solely by a mutable job name or approximate timestamps makes investigation unreliable.

Evidence should be sent somewhere the deployment identity cannot modify or delete completed history. Retention periods, read access, and integrity protections must align with organizational requirements.

Do not log passwords, bearer tokens, private keys, full environment variables, or secret values. When storing plan outputs, check whether plans may contain sensitive data and apply appropriate redaction mechanisms.

### 10.2. Signals to Watch

Operationally valuable signals include:

- Privilege requests without a valid decision.
- Executed artifact differing from approved artifact.
- Pipeline requesting broader privileges than the intent.
- Decision reused outside permitted session or time window.
- Sudden spikes in denials, privilege request retries, or break-glass usage.
- Deployment session remaining active after job completion.
- Evidence gaps between CI, PAM, and target audit logs.
- Approver policy changes close to production privilege grants.

Do not track only "Approve" counts. A dashboard showing high approval rates does not prove privilege is controlled.

Metrics such as approval wait time, number of lingering privilege sessions, and rate of intent revisions can help improve processes. Do not treat wait time as the sole target, as that may encourage approvers to click approve without reading.

## 11. End-to-End Example: Deploying the Payment Service

Suppose the development team prepares a new release of `payments-api`. This release changes processing logic without changing the data schema.

### Step 1: Prepare Artifact and Intent

The build pipeline produces an immutably identified artifact. The system stores provenance evidence, test results, and the selected production configuration. The requester creates an intent for a specific environment and deployment region.

The proposed role permits only updating the existing workload and reading rollout status. The intent does not request permission to read application secrets, modify IAM, or administer infrastructure accounts.

### Step 2: Authorized Approver Approves

The approver sees the exact artifact, impact scope, deployment window, and recovery artifact. The decision binds to the intent version, approver identity, and active policy version.

If the requester subsequently changes configuration, the intent gets a new version and must go through approval rules again. Do not reuse the old decision merely because the application commit did not change.

### Step 3: Grant Privilege at Deployment Start

The production job proves its workload identity. The broker verifies the decision, time window, run, scope, and exclusive execution right.

The broker creates a short-lived privilege session for the exact role. The token is not printed to console or passed to the approver. The runner only receives credentials over a protected channel appropriate to the platform.

### Step 4: Controlled Execution

The pipeline applies the exact artifact and monitors the rollout per plan. Target audit logs record the session identity along with modified resources.

If health checks fail, the pipeline halts rollout expansion. It recovers only using the permitted artifact and procedure; it does not spontaneously run a data-fixing script outside the intent.

### Step 5: Closure

After success or recovery, the system closes the privilege session and verifies credential status. The report links intent, decision, run, PAM session, actual artifact, and outcome.

A complete outcome must distinguish between "service healthy" and "temporary privilege terminated." If the second part cannot be verified, follow-up action is still required even if the release itself is error-free.

## 12. Common Design Pitfalls

| Pitfall | Why It Fails the Goal | Better Design Direction |
| --- | --- | --- |
| Approving a mutable tag | Running object may differ from reviewed object | Bind immutable artifact and verify at apply time |
| Rebuilding after approval | New artifact is not guaranteed to match evidenced artifact | Build once, verify, and promote locked artifact |
| Gate inside a workflow editable by requester | Gate can be removed or result forged | Protect workflow and enforce at grant point or target |
| Production token always present on runner | Privilege exists before and outside approval | Grant session-scoped privilege near execution time |
| Using personal accounts to deploy | Hard to separate approver from machine identity; poor lifecycle | Use workload identity and correlated privileged sessions |
| One admin role for all environments | Blast radius exceeds need | Separate roles, targets, and lifetimes per intent |
| Allowing unlimited retries | Can reuse decisions or spawn unmanaged privilege sessions | Define sessions, idempotency, and retry limits |
| Canceling job without ending privilege | Credentials or processes may remain active | Manage privilege lifecycle independently of job state |
| Rollback allowed to run any command | Recovery path becomes an arbitrary privilege path | Predefine recovery actions and scope |
| Storing only CI logs | Pipeline controller could control all evidence | Reconcile approval source, PAM, and target audit |

Another pitfall is requiring manual approval for every action while neglecting information quality. When requests lack scope or fail to distinguish high-risk changes, approvers easily become rubber-stampers clicking out of habit.

Policy may auto-approve certain well-defined change categories if permitted by the organization and backed by appropriate evidence. Even then, who issues the policy, applicable conditions, privilege scope, and how machine decisions are recorded must be defined. "Automated" does not mean skipping authorization.

## 13. Thought-Exercise Scenarios

### Scenario 1: Approved, but Window Expired

A request is approved for 02:00 to 02:30 UTC, yet the job queues for a runner and only starts requesting privilege at 02:35.

Expected outcome: the broker denies privilege under the expired start window. The team must obtain a new window and decision per policy; do not alter timestamps in the pipeline.

If privilege was granted at 02:25 and rollout continues past 02:30, handling depends on predefined session lifetime rules. Do not assume that expiration of the start window automatically makes all privileges vanish.

### Scenario 2: Same Request, Two Runs

Due to a network glitch, the system submits two start requests for the same intent. One request creates a session; the second arrives before the caller receives the response.

Expected outcome: the execution-right acquisition mechanism prevents creating two independent deployments. A retry with an appropriate identifier returns consistent status or is rejected with an explanation. Do not issue two new admin tokens "to make sure the job runs."

### Scenario 3: Approver Has Privileges Revoked

A decision has been made, but before deployment, the approver's account is disabled during an investigation into suspected compromise.

Expected outcome: the granting point handles the decision under active revocation policy, potentially requiring re-approval. Do not treat an old signature or record as a reason to ignore an authenticated revocation order.

### Scenario 4: CI Reports Success, but Artifact Mismatches

CI logs state deployment completed, while the target platform records a digest differing from the intent.

Expected outcome: treat this as a discrepancy requiring investigation and procedural handling, not finalized solely from a green job status. Cross-check tags, artifact resolvers, workflow revisions, and target audits to find the substitution point.

### Scenario 5: Privilege Revocation Fails

The application is stable, yet the broker cannot confirm that the temporary session has terminated.

Expected outcome: record explicitly that privilege status is unverified, alert operational contacts, and apply appropriate termination or isolation measures. Do not write the token into a report asking someone else to test it.

## 14. Self-Assessment Questions

After this lesson, learners should be able to explain:

1. Why is source code review insufficient to grant production deployment privileges?
2. Which fields bind an approval decision to the exact artifact and scope?
3. What mechanisms prevent a requester from bypassing gates in a workflow?
4. How do an approver's privileges differ from a pipeline's privileges?
5. Why must the decision be re-verified immediately before granting privilege?
6. How do JIT and JEA complement each other?
7. How does a system distinguish a retry of the same session from reusing a decision?
8. When does a change to an intent require re-approval?
9. Why must rollbacks and migrations be described separately?
10. What evidence proves temporary privileges ended after a job stopped?

Production deployment approval is meaningful when human or policy decisions translate into a scoped privilege session, enforced against the exact object, and closed with verifiable evidence. In PAM, managing the approve button is only one piece; the entire path from authority to production action is the scope that must be controlled.
