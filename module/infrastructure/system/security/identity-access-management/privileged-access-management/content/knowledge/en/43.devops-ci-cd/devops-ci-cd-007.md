# Break-Glass Deployment

## 1. What Problem Does Break-Glass Deployment Solve?

In CI/CD operations, there are moments when normal deployment processes cannot meet emergency needs: the approval gate fails, the identity service goes down, the CI platform is compromised, or a running release causes severe outages. The business still must restore service, yet a shared administrative account can turn an operational incident into a larger security incident.

**Break-glass deployment** is a pre-designed and pre-tested emergency deployment path enabling an identified principal to execute a specific action within a bounded scope and timeframe. Granted privileges bind to the incident, recovery objective, deployment artifact, and auditable evidence.

Within the Privileged Access Management (PAM) module, the focus is not merely pushing a version to production. The focus is governing the entire emergency privilege lifecycle:

1. Who may request and who may approve?
2. What does that privilege actually allow on which resources?
3. How does the system verify people and workloads?
4. When do privileges expire, and who verifies revocation?
5. How do we prove actual actions match the approved decision?

A solid break-glass mechanism still needs to work when certain normal components fail. However, it cannot assume by default that having an incident waives all controls.

### Learning Objectives

After this lesson, you can:

- Distinguish emergency deployments from standing administrative privileges.
- Design JIT/JEA privilege requirements for a single deployment.
- Define exception boundaries and mandatory preserved controls.
- Analyze dependencies when CI, IAM, PAM, or vault experiences an outage.
- Build an execution, revocation, and evidence-retention sequence.
- Test the emergency path without placing production credentials in routine pipelines.

## 2. Distinguishing Deployment Paths

| Deployment Path | Situation | Privileges and Process |
| --- | --- | --- |
| Standard deployment | Planned release | Standard pipeline, testing, and approvals per normal policy |
| Emergency change | Change needed urgently to handle an incident | Shortened change process, yet may still fully use the standard deployment path |
| Break-glass deployment | Standard path unavailable or unable to meet defined emergency goal | Special path with restricted privileges, clear activation criteria, separate evidence and revocation |
| Interactive privileged admin | Diagnosing or fixing infrastructure via admin session | Different scope from deployment; may require separate assignment and approval |

Not every emergency change requires break-glass. If the normal pipeline remains secure and fast enough, use that pipeline under the organization's approved emergency change procedure.

Similarly, permission to redeploy an application does not automatically include permission to edit firewalls, create admin accounts, read customer data, or disable monitoring systems. Every action beyond deployment scope requires separate evaluation.

### Example of a Sufficiently Specific Objective

A request might be:

> During incident INC-EXAMPLE-042, redeploy the verified version of the checkout service to production to restore payment processing. Allow only one launch within a 15-minute window; monitor health post-deployment and close privileges upon completion.

Time values in this lesson are design examples only. Organizations must choose limits suited to their risk, execution duration, and revocation capabilities.

A request to "give the on-call team admin rights until the system stabilizes" is insufficiently defined: operations, resources, end time, and success criteria are unclear.

## 3. Activation Criteria and Exception Boundaries

Break-glass must have activation criteria to avoid becoming a shortcut for daily work.

A criteria set might require simultaneously:

- An active incident with severity matching policy.
- A concrete recovery or damage-prevention objective.
- The standard deployment path being unavailable, untrusted, or unable to meet recovery timelines.
- An accountable decision-maker.
- A prepared emergency execution path along with evidence capture.
- A method to terminate privileges and verify outcomes.

High severity does not by itself prove the requested privilege is necessary. A critical incident might still require only permission to deploy one service, not administrative access across the entire infrastructure.

### Which Controls Are Modified?

Exceptions must be documented explicitly prior to granting privileges. Never use a blanket flag like `emergency=true` to disable all policies.

| Control | Handling in the Emergency Path |
| --- | --- |
| Release schedule | May permit off-schedule execution if incident qualifies |
| Standard change approval tiers | May substitute defined emergency approval mechanism |
| Tests unrelated directly to a verified rollback version | Waived only per specific policy, with justification and impact review |
| Identifying executing principal | Must maintain or use pre-prepared and verified emergency method |
| Deployment target scope | Must remain constrained; do not auto-expand to all environments |
| Protecting credentials and sensitive data | Must be maintained |
| Artifact integrity and provenance verification | Needs a reliable verification path; specific exceptions, if policy permits, require concrete compensating controls |
| Recording decisions and actions | Must produce trusted evidence, even if central logging fails |
| Privilege revocation or invalidation | Must have a mechanism and verifier |

No single exception list applies uniformly across every organization. What matters is knowing exactly which controls change, who holds authority to alter them, and what compensating conditions apply.

If no way remains to verify the principal or know which artifact is about to run, that emergency path does not yet meet safe execution conditions. The incident commander should select another recovery option or activate an approved fallback rather than inventing a new admin path mid-incident.

## 4. Privilege Model: Combining JIT, JEA, and Single Execution

**Just-in-Time (JIT)** limits when privilege exists. **Just Enough Administration (JEA)** limits what the principal can do. Break-glass deployment requires both.

A privilege lasting 10 minutes that can create permanent admin accounts can still cause lasting consequences. Conversely, a very narrow privilege kept permanently still creates unnecessary standing access surface.

### 4.1. Binding Privilege to the Deployment Transaction

An assignment should bind to at minimum:

- Incident ID and emergency request ID.
- Requester, decision-maker, and operator.
- Executing workload or executor identity.
- Service, environment, and target resource set.
- Permitted actions, such as deploying or rolling back a defined release.
- Artifact digest and, when relevant, deployment manifest/configuration digest.
- Start time, launch deadline, and execution limit.
- Allowed usage count.
- Stop, revocation, and observable outcome criteria.

Distinguish **allowed launch window** from **remaining execution duration**. A job starting before the deadline may continue running after the initial token expires. Separate policies must govern job duration, renewal, process termination, and target-system behavior.

### 4.2. Role Separation

| Role | Primary Responsibility |
| --- | --- |
| Requester | Describe impact, objective, and required privilege scope |
| Emergency authority | Accept risk and exceptions within delegated authority |
| Operator | Trigger the permitted operation and monitor outcomes |
| Executor | Perform deployment using bounded workload identity |
| Post-incident reviewer | Reconcile decision, actions, revocation, and evidence |

In staffing-constrained situations, policy may permit one person to hold multiple roles. This must be defined and recorded, never hidden via shared accounts.

Some organizations permit activation before a second person joins during extreme emergencies. That requires highly specific criteria, immediate independent alerting upon use, and time-bound post-incident review. Post-incident review does not convert an out-of-policy self-grant into valid authorization.

### 4.3. Logical Privileges Must Be Enforced by Appropriate Mechanisms

A ticket stating "deploy checkout only" is insufficient if the underlying credential remains `cluster-admin` or account-wide administrator.

Constraints must map to components capable of enforcing them:

- Identity and policy engines verify people, workloads, timing, and approvals.
- Deployment controller restricts actions and run counts.
- Target system restricts resources and API operations.
- Admission mechanisms or equivalent checks verify artifacts and deployment attributes.
- Audit records principal, assignment, and actual changes.

Not every authorization system can express limits by image digest or deployment count. For example, API-level permission to update a deployment does not itself guarantee only one specific image can be used. When the platform lacks needed constraints, add an appropriate enforcement layer or narrow the operation interface; never describe a privilege as "narrow" merely because the request ticket says so.

## 5. Emergency Path Architecture

A design can separate these components:

```text
Verified Operator
          |
          v
Emergency Request + Decision + Scope
          |
          v
PAM/JIT Granter or Prepared Fallback Mechanism
          |
          v
Controlled Emergency Executor
          |
          +----> Artifact Store & Provenance Evidence
          |
          +----> Target System: Deploy Within Granted Scope
          |
          +----> Independent Audit / Backup Evidence Queue
```

The diagram depicts logical responsibilities. Components may live across different products or be combined, yet trust boundaries must remain clear.

### 5.1. Do Not Depend Wholly on Failing Components

If normal pipelines and emergency pipelines depend on the exact same runner, admin identity, vault, and audit channel, they can fail simultaneously.

However, "independent" does not mean copying every production credential onto a backup machine. Design should start from failure scenarios:

| Failing Component | Question to Answer |
| --- | --- |
| CI controller | Is a pre-prepared emergency executor available without needing that controller to launch it? |
| Identity provider | Is there a pre-provisioned and pre-tested emergency authentication method? |
| Vault/PAM | Is there a managed fallback mechanism with clear scope, custodians, and inventory? |
| Artifact registry | Are trusted artifacts replicated in a backup region with verifiable integrity? |
| Central audit system | Can protected local evidence or an independent sink record events? |
| Management network | Is there an approved, target-restricted alternative access path? |
| Clock or time source | Can drift and credential validity still be evaluated reliably? |

A fallback path may still retain shared dependencies. Identify those dependencies and accept them consciously, rather than assuming renaming a pipeline provides resilience.

### 5.2. If CI Is Compromised

The emergency path should not rely on a runner suspected of compromise as its credential store or sole evidence verifier.

A pre-prepared option may use:

- An administrative workstation or emergency runner with a verified baseline.
- A dedicated executor identity, avoiding standard runner credentials.
- Artifacts retrieved from an independently verified source.
- Approval and audit channels not controlled by that runner.
- Review and revocation of legacy credentials per incident scope.

A different pipeline still running on the same compromised host creates no new trust boundary.

### 5.3. Fallback Credentials Require Separate Governance

If the organization must retain long-lived emergency credentials due to platform limits, those credentials require storage, inventory, and testing under dedicated break-glass policy. Apply split custodianship, dedicated authentication devices, alerting on every use, and post-access rotation.

Never leave these credentials as secret variables permanently available in routine CI jobs. Hiding values in the UI does not prevent a job holding access from exfiltrating data externally.

## 6. Illustrative Emergency Deployment Contract

The example below is a **design data model**, not executable configuration for a specific product. Field names like `maxStarts` take effect only if the deployment system actually checks and updates them safely.

```yaml
requestId: BG-EXAMPLE-017
incidentId: INC-EXAMPLE-042
purpose: Restore checkout after faulty release
requester: operator-a
decision:
  authority: incident-commander-b
  mode: emergency-approved
  exception:
    control: normal-release-window
    reason: Ongoing production incident
scope:
  environment: production
  service: checkout
  targets:
    - workload-checkout-primary
  action: deploy-approved-release
artifact:
  digest: "<VERIFIED_ARTIFACT_DIGEST>"
  deploymentSpecDigest: "<APPROVED_MANIFEST_DIGEST>"
  provenanceReference: evidence/release-record
execution:
  executorIdentity: emergency-checkout-deployer
  maxStarts: 1
  launchWindowMinutes: 15
  maxExecutionMinutes: 20
  allowInteractiveShell: false
  allowPrivilegeDelegation: false
stopConditions:
  - error-rate-exceeds-incident-threshold
  - target-or-artifact-mismatch
  - identity-or-evidence-integrity-lost
evidence:
  sink: independent-emergency-audit
  fallback: protected-local-journal
closure:
  revokeAssignment: true
  verifyOutstandingExecutions: true
  credentialRotation: based-on-credential-type-and-exposure
```

Placeholders must be populated with verified data before execution. An incident ID or digest manually typed by an operator is not proof it was approved.

### 6.1. Approval Must Bind to Content

Approval decisions must bind to key request fields: environment, target resources, action, artifact, manifest, and exceptions.

If an operator changes the image digest after approval while the decision remains reusable, the approval mechanism loses its meaning.

One implementation approach canonicalizes request content, hashes the immutable portion, and embeds that fingerprint into the decision or grant token. The enforcement system checks the fingerprint at launch time. Canonicalization, verification keys, and anti-tampering must be designed specifically for the platform.

### 6.2. Single Use Requires Atomic Mechanisms

Checking `maxStarts: 1` by reading a variable and updating it after the job starts can let two concurrent requests pass together.

The controller must transition assignment state atomically, such as from `AUTHORIZED` to `STARTING`, before creating execution. An idempotency key linking request to execution prevents retries from spawning extra deployments.

If duplicate requests arrive when it is unclear whether the previous one created a job, query actual state. Never automatically spawn a new job simply because the client timed out.

## 7. Execution Workflow from Request to Privilege Closure

### Step 1: Confirm Incident and Select Action

The commander and operator agree on current impact, desired outcome, and why the emergency path is needed.

Compare at least the options suited to the situation:

- Redeploy a known-good version.
- Roll back.
- Disable a feature via a managed mechanism.
- Shift traffic to healthy regions.
- Hold current state and isolate faulty regions.

Do not assume rollback is always safe. Incompatible data schemas, protocols, configurations, or migrations can make source/image rollback worsen system failures.

### Step 2: Define Scope and Authorized Approver

Create a request specifying service, environment, artifact, manifest, deployment target, duration, and stop conditions. Explicitly note privileges that do not need granting.

The approver must hold authority for that environment and exception type. A routine release manager might lack authority to waive a dedicated security control.

### Step 3: Verify Emergency Path Readiness

Before granting privilege:

- Verify executor environment and execution identity.
- Check artifact source and configuration.
- Confirm primary or backup evidence sink.
- Check target resources and current deployment state.
- Confirm revocation mechanisms are actually available.
- Verify the action does not depend on components suspected of compromise.

If a precondition fails, resolve that condition or select an approved fallback path. Never unilaterally waive preconditions just to keep moving.

### Step 4: Grant JIT Privilege and Create Execution

PAM or the granting component creates an assignment matching scope. The executor receives credentials via platform-supported mechanisms: workload identity, short-lived certificates, or time-bounded tokens.

Prefer issuing credentials directly to an eligible executor. Operators only trigger execution without copying secrets onto personal machines.

Credentials must never appear in CLI arguments, debug logs, artifacts, tickets, or chat. If the target tool requires a credential file, use temporary storage with restricted permissions and proper cleanup; account for child processes, caches, and crash dumps.

### Step 5: Execute with Final Verification

Immediately prior to mutation, the executor re-checks:

- Assignment remains valid and unrevoked.
- Requester/workload/target match request.
- Artifact digest and deployment spec match approved contents.
- Privilege-constraining policies remain active.
- Execution does not already exist or is resuming under valid idempotency.
- Evidence can be written along the chosen path.

Submission-time checks do not replace run-time checks. A job queued too long may start past deadline or after the incident has closed.

### Step 6: Observe and Decide Whether to Halt

Monitor recovery metrics, resource changes, and out-of-scope indicators. Success criteria should bind to service health, not merely deployment tool exit codes.

For example: if the tool exits 0 yet payment success rate stays flat, or new workloads fail readiness, the incident cannot be considered resolved.

If stop conditions trigger, halt issuing new operations, evaluate actual state, and execute the defined recovery plan. A halted deployment may leave partial state; reconcile target systems before retrying or rolling back.

### Step 7: Revoke and Close

Upon completion or cancellation:

1. Close the ability to start new launches.
2. Revoke assignments and revocable credentials.
3. Identify remaining running jobs, queued jobs, sessions, and child processes.
4. Inspect generated privileges, temporary accounts, or policy changes created by the execution.
5. Rotate long-lived credentials that were opened or exposed per policy.
6. Reconcile target state, recovery outcomes, and audit records.
7. Record who closed and who verified.

"Token expired" alone does not prove all effects of the privilege have ended.

## 8. Revoking Privileges: Understanding Limits of Each Mechanism

Different platforms exhibit different revocation behaviors. Test rather than assuming that deleting an assignment in PAM immediately terminates all access.

| Component | Residual Risk After Closing Assignment | How to Verify |
| --- | --- | --- |
| Issued token | May remain accepted until expiration or cache refresh | Test an appropriate call post-revocation and measure actual validity lag |
| Federated session credential | Target session may outlive initial grant session | Check TTL, session store, and target termination mechanism |
| Queued job | Job may start late using pre-stored credentials | Cancel queues, re-check privileges at launch time |
| Running job | Process may continue mutating resources | Confirm job state and behavior upon credential expiration |
| Retrieved long-lived credential | Copies may exist outside the vault | Rotate, invalidate old copy, and investigate usage locations |
| Privileges or accounts created in session | May persist after grantor loses access | Compare IAM/policy/account changes against baseline |
| Agent or child processes | May hold separate identities or connections | Inspect process lists, sessions, and active connections |

### Example of "Revoked" Yet Not Ended

An operator is permitted to launch a deployment for 15 minutes. At minute 14, the job starts and obtains a credential with a 30-minute TTL. At minute 15, PAM closes the assignment.

If the target system still trusts the issued credential, the job can keep calling APIs. PAM closed the assignment on schedule, yet effective privilege at the target did not terminate immediately.

Design must address this gap via suitable TTLs, executor-side assignment status checks, target-side termination mechanisms, or execution duration caps. Report actual measured revocation lag; never promise "instant revocation" if the platform does not guarantee it.

## 9. Artifacts, Configurations, and Data Changes

### 9.1. Use Immutable Artifacts

Version names or image tags can point to different contents over time if the registry permits overwriting. Emergency decisions should reference immutable artifacts by digest and verify actual contents upon retrieval.

A digest proves content matches a known value; it does not by itself prove the artifact is safe. You must know where the accepted value came from, who built it, what verification occurred, and which keys or evidence sources are trusted.

If CI itself was compromised, a fresh release built by that CI may be untrusted despite having a clear digest. Re-evaluate build sources, signing keys, and related evidence according to incident scope.

### 9.2. Manifests Can Also Carry Privileges

A valid image can still be deployed with dangerous configuration:

- Running under a privileged service account.
- Mounting unnecessary secrets or volumes.
- Opening out-of-scope network connections or admin ports.
- Changing configuration to exfiltrate data.
- Triggering high-privilege pre/post-deployment hooks.

Therefore, if approval scope depends on configuration, bind and check the deployment spec alongside the image digest. Controlling image source while ignoring manifests fails to fully control deployment actions.

### 9.3. Rollback and Migration

Before rollback, determine whether the older version can read current data, whether migrations are reversible, and whether rollback drops newly created data.

An application deployment privilege does not automatically authorize destructive migrations or database restores. Those operations may require separate privileges, recovery points, approvers, and data-handling plans.

Break-glass shortens privilege wait time; it does not erase the irreversibility of a data change.

## 10. Evidence and Session Monitoring

Useful auditing connects decisions to actual actions. A line saying "operator-a used break-glass" is insufficient to know what that person did.

### 10.1. Minimum Evidence Chain

A record should contain:

- Request ID, incident ID, and purpose.
- Identities of requester, decision-maker, operator, and executor.
- Scope details, exceptions, timestamps, and applied policy version.
- Fingerprint or version of the approved request.
- Artifact digest, deployment spec digest, and provenance evidence reference.
- Grant, launch, stop, revocation, and revocation-verification timestamps.
- Execution ID, target resources, and observed changes.
- Health monitoring outcomes and follow-up decisions.
- Anomalies, audit errors, renewals, or unexpected actions.

Never record raw tokens, secrets, private keys, or sensitive application data in the record. References to credential IDs or lease IDs are generally preferable to credential values.

### 10.2. Backup Auditing

When the central log store is unavailable, use a pre-designed backup journal:

- Append sequentially with sequence numbers or unique event IDs.
- Restrict executor modify/delete permissions.
- Protect using signatures, checksums with trusted anchors, or write-once storage per platform capabilities.
- Record time source and known drift.
- Sync back to central storage post-recovery, detecting duplicates and missing events.

A checksum on a log file stored in the same location where an attacker can alter both logs and checksums creates no independent evidence. Tamper resistance depends on key protection, permissions, and evidence anchoring.

If both primary and backup auditing fail, apply the exact decision predefined for that situation. Never silently switch to running without a trace.

### 10.3. Interactive Sessions and Workloads

For interactive user sessions, session recording, command auditing, and clipboard/file-transfer controls may be needed per platform. Appropriately restrict or mask sensitive data.

For automated deployments, key evidence typically consists of authorization decisions, target API audits, execution configurations, digests, and change outcomes. A screen video does not replace API audits and workload identity.

Every break-glass activation should alert an appropriate monitoring channel. Alerts must include sufficient investigative context without carrying secrets.

## 11. Practical Scenario: Recovering Checkout

Suppose a new release causes most payment requests to fail. The normal pipeline is stuck because the approval service is down. Identity verification, registry, and independent auditing remain operational.

The prior version has build evidence and verified compatibility with current data. Operations has a rehearsed emergency executor.

| Illustrative Time | Action | Evidence and Constraints |
| --- | --- | --- |
| 09:00 | Open incident, confirm impact | Incident ID and error metrics |
| 09:03 | Select redeployment of previous version | Digest, deployment spec, compatibility assessment |
| 09:05 | Approve exception for standard approval gate | Authorized approver, request fingerprint |
| 09:06 | Issue single-launch privilege | Scope checkout/production, expires 09:21 |
| 09:08 | Executor checks and starts | Execution ID and atomic assignment state |
| 09:12 | Workload stabilizes, metrics improve | Rollout status, error rate, and traffic |
| 09:16 | Close privilege and verify | No queued jobs left, credentials handled by type |
| 09:20 | Reconcile records | Request, decision, target audit, and outcome match |

There is no need to unlock reading all production secrets or disable auditing to perform this. If a need to edit network policies arises mid-deployment, that is a scope change requiring explicit handling.

### If the Previous Version Is Data-Incompatible

Operations does not force a rollback merely because privilege was granted. They halt the request, log the reason, and choose another option: a hotfix with trusted evidence, bounded configuration changes, or data recovery under a separate procedure.

### If the Job Returns an Error After Partially Modifying Resources

First query execution and target state. Retry only when knowing the repeated action is safe or idempotency ensures continuing the exact execution. Creating a new assignment does not make an unsafe repeated operation safe.

## 12. Common Design Pitfalls

### "Shared Emergency Admin Account"

Cannot reliably attribute who did what, hard to revoke individually, and easily becomes standing privilege. If the platform mandates a shared backup account, require user-attributed checkout, authentication, monitoring, secure custody, and rotation; never share passwords in group chat.

### "Runners Always Hold Secrets Just in Case"

Any job or code executable inside the runner can attempt to use that credential. Separate the emergency path and grant privileges only after preconditions pass, rather than merely naming a variable `emergency`.

### "Short TTL Is Enough"

TTL does not prevent a credential from creating longer-lived privileges, does not kill all target sessions, and does not delete secret copies. Restrict actions as well and check derived privileges.

### "An Approved Person Can Swap the Artifact"

Approval becomes detached from deployment content. Bind decisions to immutable requests and re-check immediately prior to mutation.

### "Disable Admission or Audit to Let Deployment Run"

An overly broad exception can let many other principals perform out-of-scope actions simultaneously. Prefer local, verifiable, time-bounded exceptions; any infrastructure-level control change requires separate authority, monitoring, and restoration mechanisms.

### "Run and Forget to Close"

Assignments, queued jobs, or temporary accounts can linger after the incident. Closure procedures require an accountable owner and verification evidence at target systems.

### "Emergency Path Never Rehearsed"

Credentials may have expired, key custodians changed teams, runners stopped working, or backup registries lack artifacts. Written runbooks alone do not prove usability during a real incident.

## 13. Drills and Acceptance Criteria

Drills should begin in environments matching risk, using test credentials and artifacts. Production drills must occur within an organizationally approved plan.

### 13.1. Essential Test Cases

| Test Scenario | Expected Outcome |
| --- | --- |
| Valid request, exact target and artifact | Creates exactly one execution with full evidence |
| Digest changed post-approval | Rejected before mutation |
| Manifest altered to use higher-privilege identity | Content/scope mismatch detected and rejected |
| Unassigned user attempts to use assignment | Rejected and event logged |
| Two concurrent requests submitted | Does not create two executions outside policy |
| Job expires while queued | Does not launch using stale privilege |
| Revoked before job starts | Job never executes |
| Revoked while job is running | Behavior matches policy and measured real-world limits |
| Central audit lost | Backup path operates and reconciles post-recovery |
| Both primary and backup audit lost | Behavior strictly matches predefined policy |
| CI deemed untrusted | Does not pull credentials or sole evidence from that CI |
| Client times out after submit | Looks up execution, creates no duplicate |
| Assignment closed | No launch path left, remaining privileges and executions inspected |

Negative testing is critical. One successful run proves only that deployment works; it does not prove privilege limits actually block invalid actions.

### 13.2. Verifying Control Restoration

If a drill or incident used temporary exceptions, prove those exceptions were removed. Compare policy configurations, accounts, permissions, and queue states against expected baselines.

Do not check only whether the operator logged out. A policy edited during the session can keep granting access after the person leaves the system.

### 13.3. Useful Metrics

Track:

- Time from request to suitable privilege readiness.
- Time from execution to service-goal recovery.
- Actual revocation lag at target systems.
- Percentage of closed assignments with complete evidence chains.
- Renewal counts and justifications.
- Rate of usage outside activation criteria.
- Number of residual credentials or privileges discovered.
- Rate of drills passing dependency-loss scenarios.

Never optimize privilege-grant speed alone by widening scope or dropping controls. A fast deployment leaving persistent admin rights fails PAM objectives.

## 14. Design Exercise

A system has two services: `checkout` and `reporting`. The CI controller fails, yet an old runner remains operational. That runner holds credentials capable of modifying any production workload. The vault remains up; the central audit system is disconnected. The on-call team wants to roll back `checkout`.

Describe:

1. Conditions to verify before deciding rollback is feasible.
2. Which executor path is sufficiently trustworthy and why.
3. JIT/JEA scope for `checkout`, artifact, and deployment spec.
4. How to handle the old runner's overly broad credentials.
5. How to write backup audits and reconcile post-recovery.
6. How to prevent duplicate jobs on client timeout.
7. How to terminate privileges, sessions, and queued jobs.

### Self-Check Hints

A proper design does not default to grabbing the old runner's broad credentials simply because it is still running. Evaluate runner trustworthiness and use scoped grant mechanisms or a pre-prepared emergency executor.

Privileges for `checkout` must not extend to `reporting`. Target, artifact, and manifest must match the decision. Backup auditing requires reliable integrity; "save to an arbitrary directory and ship later" falls short if the executor can arbitrarily edit or delete it.

Finally, confirm whether rollback is compatible with current data. Granted privileges answer only who may do what; they do not prove a recovery plan is correct.

## 15. Conclusion

Break-glass deployment is a recovery capability that must be governed as a privileged access path. It is useful only when operations can execute it during real incidents while still proving principal, scope, artifact, timing, and outcome.

Design must connect three parts: appropriate JIT/JEA privilege grants, controlled execution, and verified closure. A complete emergency path must also address failing dependencies, platform revocation limits, and evidence when central auditing is unavailable.

Once rehearsed under these conditions, break-glass restores service without turning emergency access into permanent standing privilege.
