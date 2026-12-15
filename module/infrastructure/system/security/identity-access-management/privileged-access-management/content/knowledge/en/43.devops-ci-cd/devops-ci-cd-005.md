# PAM for Runners

## 1. Runners Are Execution Points That Can Touch Privileges

A runner is a machine, virtual machine, container, or execution environment that receives jobs from a CI/CD system. It checks out source code, runs tests, packages artifacts, and sometimes deploys to operational environments. When a job can obtain deployment credentials, call administrative APIs, or execute commands on sensitive infrastructure, the runner becomes part of the privileged access path.

In PAM, the question to answer is not merely "where are secrets stored?" You must define **which job may perform which action, on which resource, during which time window, based on what evidence, and who is accountable**. The runner must enforce these limits even if a script in the repository is modified or a dependency executes unexpected code.

For example, a runner compiling the payment application only needs to read source code and write artifacts to a staging area. A production deployment runner might be permitted to update one exact service with an approved artifact. There is no reason for these two tasks to share an administrative account with permissions across the entire cluster.

After this lesson, learners will be able to:

- Distinguish identities of the triggerer, runner, job, and target account.
- Design per-job JIT privileges and action scopes following least privilege.
- Select isolation levels matching source code trust levels.
- Manage lifecycles of credentials, access sessions, and execution evidence.
- Build response plans when a runner is suspected of compromise or a job is canceled mid-run.

Policies and configurations in this lesson are vendor-neutral design examples. During implementation, map them to the actual capabilities of the CI platform, PAM system, and target systems.

## 2. Separate Four Identity Types Before Granting Privileges

A job typically involves multiple principals. Collapsing all of them into one account like "ci-admin" destroys the ability to constrain privileges and trace actions.

| Identity | What Does It Represent? | Privileges It Should Have | What Should Not Be Inferred |
| --- | --- | --- | --- |
| Triggerer or approver | Individual making changes, triggering runs, or approving deployments | Trigger workflows, approve environments by role | Someone allowed to trigger runs does not automatically get a production shell |
| Runner manager or autoscaler | Component creating, registering, and orchestrating runner capacity | Create/destroy runners within assigned scope | Runner management credentials must not be passed down to jobs |
| Runner host | Machine or environment executing one or more jobs | Minimal host operational permissions | Being on an internal network does not suffice to trust all code running on it |
| Job/workload | A specific workflow execution | Short-lived privileges bound to repository, workflow, and environment | User-chosen job names or runner labels are not identity evidence |
| Target system principal | Account, role, or session issued by PAM to perform operations | Only required actions on exact resources | A short-lived credential remains dangerous if the role is too broad |

An access record must connect the chain:

**Requester → code change → workflow/job → runner instance → PAM decision → target principal → actual operation.**

Not every workflow is triggered directly by a human clicking run. For scheduled runs or machine events, record trigger type, orchestrating service identity, and business owner. Do not arbitrarily attribute every automated action to the author of the last commit.

### 2.1. Registering Runners and Acquiring Deployment Privileges Are Separate

Credentials used to register a runner with the CI system serve only the runner lifecycle. They must not become production deployment credentials. Conversely, a job with deployment privileges should not be able to edit pool configurations, register new runners, or obtain org-wide management tokens.

If a job captures runner management privileges, an attacker can create rogue execution nodes, intercept other jobs, or maintain access beyond the original job's lifecycle. Therefore, runner manager privileges are a separate privileged asset requiring inventory and control.

### 2.2. Machine Identity Does Not Replace Job Identity

A runner host having a workload identity does not mean every job on that host gets to use all of those privileges. If any script can query the metadata endpoint or pull host tokens, privilege boundaries between jobs are effectively bypassed.

The design must answer: which identities can a script inside a job obtain besides credentials issued specifically for that job? Inspect cloud identities, pod-attached service accounts, credential agents, sockets, and configuration files available on the host.

## 3. Threat Model for Runners

Runners execute code that changes frequently. Code sources include the main repository, pull requests, build scripts, plugins, actions, dependencies, and build images. Orchestration by the CI system does not render all of these code sources trustworthy.

| Entry Point | Potential Impact | Primary Control |
| --- | --- | --- |
| Pull request from untrusted source | Reading secrets injected into job or calling APIs for tokens | Run in unprivileged pool; grant no production identity |
| Modified workflow or deploy script | Using valid privileges for unintended operations | Protect workflow changes; bind exact version, approval, and target scope |
| Malicious dependency or build tool | Running code in a process holding credentials | Reduce build job permissions; separate privilege issuance step; control dependency sources |
| Runner reused across jobs | Reading leftover credentials, processes, or workspace | Isolate per job; destroy environment; check cleanup and background processes |
| Overly broad host or container privileges | Escaping job scope, accessing host or other jobs | Restrict host permissions, mounts, sockets, and shared environments |
| Poisoned artifact or cache | Production job executes substituted code | Protect artifact provenance, digests, caches, and promotion paths |
| Credentials written to logs | Log or artifact readers use the privilege | Do not log secrets; shorten duration; restrict scope; control evidence access |
| Compromised runner manager | Spawning rogue runners or misrouting jobs | Separate admin, restrict registration, monitor pool and template changes |

### 3.1. Trust Boundaries Follow Executed Code

A "trusted" workflow that checks out and runs a script from an untrusted branch is still executing untrusted code. Protecting only the workflow file while ignoring scripts invoked from it leaves a privilege acquisition path open.

Similarly, privileged jobs must not download arbitrary artifacts produced by an untrusted job and execute them as deployment tools. Checking a digest proves only that bytes have not changed relative to a reference digest; you must still prove the reference digest came from the allowed source and process.

### 3.2. Ephemeral Reduces Persistence, Does Not Prevent Abuse During Execution

Ephemeral runners created for a single job and destroyed afterward reduce the risk of cross-job contamination. However, malicious code can still use or exfiltrate credentials during the job's execution window.

Therefore, ephemeral runners must be paired with least privilege, network segmentation, workflow source control, and credential constraints. Do not treat "destroying the machine after the job" as proof that production privileges have been revoked.

## 4. Designing Runner Pools by Trust Level

A single pool shared across pull request tests, release builds, and production deployments typically forces privileges to expand to the most sensitive workload. Execution domains should be designed around trust boundaries and operation types.

| Pool | Work Source | Target Privileges | Operational Characteristics |
| --- | --- | --- | --- |
| Untrusted code testing | Pull requests, experimental branches | No access to sensitive systems | Receives no production secrets; restricted internal network paths |
| Trusted build | Code passing control gates | Write to exact artifact repo or staging area | No permission to deploy to production |
| Staging deployment | Artifacts from valid build flow | Update exact staging services | Identity, secrets, and network isolated from production |
| Production deployment | Protected workflows, approved artifacts | Narrow deployment actions on production services | Policy-driven approval, per-job credentials, complete evidence |
| Special maintenance | Planned or emergency admin tasks | Separately approved supplementary privileges | Dedicated jobs, separate timeouts, monitoring, post-execution review |

A label like "production-runner" provides meaningful routing only if the CI platform actually restricts who can target that pool. If any repository can self-label to run on the production pool, the label creates no security boundary.

### 4.1. Choosing the Isolation Unit

Isolation can use per-job virtual machines, per-job containers, or other sandboxes. The suitable level depends on executed code, required privileges, and kernel/host sharing risks.

- Per-job VMs create a boundary different from co-located containers, yet VM templates and management privileges still require protection.
- Standard containers do not equal isolated machines. Mounting container management sockets, host directories, or sensitive devices can grant host-level privileges outside the container.
- Running non-root reduces certain privileges, yet does not fix pre-existing credentials, broad management APIs, or host-controlling sockets.
- If builds truly require high privileges, use a dedicated build pool and assess isolated build mechanisms. Do not carry all those privileges over to deployment jobs.

For long-lived runners kept for performance, explicitly document cleanup limitations. Deleting a workspace does not ensure background processes, OS modifications, or credentials stored outside the workspace are removed. After suspected compromise, rebuilding hosts from a trusted source is more reliable than merely running a file-cleanup script.

### 4.2. Separating Management Path and Execution Path

The runner manager must communicate with CI and infrastructure platforms to create/destroy runners. Jobs must communicate with services supporting their tasks. These two flows should not automatically share credentials or administrative privileges.

Permissions to modify runner images, startup scripts, network policies, and pool mappings can also affect many future privilege grants. People editing templates should not automatically bypass change controls on those templates.

## 5. JIT Privilege Issuance via Workload Identity

JIT, or just-in-time privilege issuance, ensures runners receive privileges only when the job step actually needs them. When platforms support workload identities and targets accept identity federation, storing long-lived deployment passwords on runners can be avoided.

A typical flow:

1. CI platform authenticates the job and supplies a short-lived assertion or identity token to eligible jobs.
2. The job sends identity evidence to the broker/PAM.
3. The broker verifies evidence and evaluates grant policies.
4. The broker creates a dynamic credential, access session, or bounded temporary privilege.
5. The job performs the operation and systems record audits.
6. When the job ends, is canceled, or times out, a mechanism external to the runner performs revocation and verifies the outcome.

The CI identity token, PAM access token, and target credential can be three distinct objects with different audiences, permissions, lifetimes, and revocation mechanisms. Revoking one object does not automatically prove the other two have lost validity.

### 5.1. Verify Evidence Before Reading Claims for Decisions

The broker must verify signatures using trusted issuer keys, issuer, audience, expiration, and token validity constraints. Decoding a payload to see a repository name is not equivalent to validating the token.

Only then use claims with known semantics to check:

- Organization or tenant and exact repository identifier.
- Which workflows may request privilege and trusted workflow version or origin.
- Trigger type: release, schedule, push, or pull request.
- Whether branch, tag, or environment satisfies protection policies.
- Which run, job, and retry attempt is requesting privilege.
- Approval status if the operation requires approval.
- Whether the pool or execution environment belongs to the required trust domain.

Not every platform issues all of these claims inside tokens. Conditions lacking trusted evidence must be checked via authenticated CI APIs or external policy sources. Never replace a missing condition with an environment variable self-declared by a script.

Immutable identifiers for repositories or workflows, if supported, help avoid confusion caused by renaming. Understand exact claim semantics of the platform in use; never assume display names are immutable.

### 5.2. Binding Approval to the Exact Change

A deployment approval should bind to the exact environment, artifact or digest, workflow/run, and meaningful code version in the process. If the artifact changes post-approval, the system must re-evaluate conditions rather than reusing the old approval.

For high-risk operations, role-based independent approvers may be required. The privilege requester must not be allowed to edit policies to waive approval requirements for themselves.

Job reruns are also executions requiring tracking. Policy must specify whether approval remains valid or requires re-approval; fresh credentials must not silently inherit all conditions of a previous run.

### 5.3. Vendor-Neutral Policy Example

This is a decision-modeling example, not configuration syntax for a specific PAM system:

~~~yaml
policy_id: payments-prod-deploy
trusted_identity:
  issuer: "<VERIFIED_CI_ISSUER>"
  audience: pam-deployment-broker
request_conditions:
  repository_id: repo-payments-017
  workflow_identity: payments-release-approved
  event_type: approved-release
  execution_pool: trusted-production-deploy
  environment: production
  approval:
    bound_to: [run_id, artifact_digest, environment]
    required: true
grant:
  target_role: payments-deployer
  resource_scope: production/payments-api
  allowed_operation: deploy-approved-artifact
  maximum_duration_seconds: 600
  renewable: false
audit:
  required_context:
    - run_id
    - job_id
    - attempt_id
    - runner_instance_id
    - artifact_digest
    - approval_id
    - policy_version
~~~

These field names express design requirements. The broker must derive data from verified claims or trusted sources; never trust a YAML request directly submitted by a runner.

The `payments-deployer` role on the target system must also be constrained correspondingly. If broker policy says "only payments-api" yet the actual credential is cluster administrator, the restriction exists only on paper.

## 6. Target-Side Constraints: JIT Needs JEA

JIT answers when the runner has privilege. JEA, meaning permitting only necessary operations, answers what the runner can do once granted privilege. This idea can be implemented via IAM roles, dedicated deployment APIs, restricted command runners, or tightly scoped administrative endpoints; no single technology is mandatory.

A deployment job may only need to:

- Read status of a single service.
- Update that service to an approved artifact.
- Monitor the rollout.
- Revert to a permitted version if rollback conditions are met.

It typically does not need to create admin accounts, edit IAM policies, read all secrets, open arbitrary shells, or delete shared namespaces.

### 6.1. Beware Operations with Indirect Privileges

A role limited to "update workload" can still be very powerful. If the holder can arbitrarily alter images, commands, volumes, service accounts, or security contexts, they can spawn workloads to read secrets or reach other resources.

Therefore, beyond restricting service names, control which attributes can be modified. An intermediary deployment service might accept only an approved digest and safe parameters, rather than accepting full manifests self-submitted by the runner.

Similarly, allowlisting a shell command may fail to constrain behavior if arguments allow loading scripts, reading arbitrary files, or invoking other programs. For sensitive privileges, structured operation interfaces are usually easier to restrict and audit than general shells.

### 6.2. Avoid Shared Accounts When Per-Job Principals Are Possible

Per-job principals or sessions aid time-bounding, revocation, and traceability. If a legacy system forces shared accounts, keep checkout-session mappings to runs/jobs, coordinate access, rotate credentials, and check old credentials.

Having a dedicated CI account is better than using an administrator's personal account, yet remains insufficient if that account still holds system-wide permissions and is shared across hundreds of jobs.

## 7. Managing Credentials Throughout the Job Lifecycle

### 7.1. Retrieve Credentials Only at the Step Requiring Them

Build jobs should not hold production credentials from the start of the pipeline "to have them ready." Obtain privileges only after verifying the artifact, environment conditions, and approval. The longer credentials exist, the more stages have an opportunity to use them.

Splitting a pipeline into multiple steps does not by itself create isolation. If steps run on the same host and share a workspace or processes, malicious code in an earlier step can wait for credentials to appear in a later step. Separating jobs or runners must be accompanied by appropriate execution boundaries.

### 7.2. Minimize Storage Locations and Processes Seeing Credentials

Depending on tooling, credentials may be passed via API clients, agents, environment variables, or temporary files. No single method is automatically safe in all circumstances:

| Delivery Method | Risks to Understand | Practical Measures |
| --- | --- | --- |
| Environment variable | Inherited by child processes; diagnostics or crash dumps can leak it | Restrict process environment, avoid dumps, unset after step use |
| Temporary file | Pulled into caches/artifacts or left behind after job | Narrow permissions, directory outside workspace, exclude from upload, clean up |
| Command-line argument | May appear in command logs or process listings depending on system | Avoid placing secrets directly in arguments if tools support alternatives |
| Agent/proxy | Can be abused to perform operations even without leaking raw secret | Restrict connections, sessions, targets, and job call rights |
| Process memory | Same-privilege code or dumps can access it | Minimize process scope, isolate, and restrict debugging capabilities |

Log masking is a supporting layer. It cannot stop every form of transformation, splitting, encoding, or network exfiltration. Never log credentials and rely entirely on masking to hide them.

If tooling supports proxying target access without returning raw secrets to the job, the number of secret-holding locations decreases. However, the job still holds the capability to use the proxy during the granted session; that capability must also be constrained and audited.

### 7.3. Control Expiration and Renewal

Expiration must fit the operation and bound risk, not match the runner's entire lifespan. As an illustrative example, a rollout normally taking a few minutes might receive a session capped at ten minutes, with job timeouts and an independent stop mechanism.

If work runs longer than expiration, choose explicitly between two approaches:

- Split operations into checkpointed parts, requesting fresh privileges when needed.
- Allow conditional renewal, verifying the job is still alive, approval remains valid, and maximum total duration is not exceeded.

Do not renew infinitely merely because a process still sends heartbeats. A compromised job can also continue sending valid heartbeats.

### 7.4. Handling Legacy Systems Accepting Only Static Secrets

Credentials can be retrieved from a vault just before use, with checkouts controlled and rotated according to target capabilities. Verify effective permissions of the account, number of shared consumers, and whether deployment tools cache the credentials.

Rotating after every job can cause disruptions if multiple jobs share an account. Coordinate access or separate principals so the last job does not invalidate credentials another job is validly using.

If the target system does not support short-lived privileges or instant session revocation, document that limitation clearly. Risk can be reduced via proxies, network restrictions, account locking, or rotation where appropriate, yet never call a static secret freshly pulled from a vault a dynamic credential.

## 8. Network, Cache, and Artifact Isolation

### 8.1. Restrict Runner Network Paths

Production runners should reach only necessary endpoints such as CI, broker/PAM, trusted artifact repositories, deployment services, and logging systems. They should not have paths to every administrative port on the internal network.

Evaluate both outbound egress and inbound ingress to the runner. If jobs do not require inbound administrative connections from general networks, do not leave SSH/RDP open for troubleshooting convenience. Host maintenance access must go through a separately controlled administrative path.

For metadata endpoints, workload identity, or local sockets, verify accessibility from the exact job environment. Blocking the Internet while letting jobs fetch host administrative credentials still fails PAM goals.

Network restrictions reduce access and exfiltration paths; they do not replace authorization. A permitted endpoint can still allow dangerous actions if the principal is overly powerful.

### 8.2. Caches Are Not Secret Vaults

Do not put files such as CLI configs with tokens, SSH keys, cloud credentials, copies of vault responses, or home directories containing login material into caches or artifacts.

Caches must be partitioned by trust level. Jobs testing untrusted code must not write into caches that production deployment jobs download and execute. For sensitive payloads, use immutable artifact sources and protected provenance metadata.

### 8.3. Promote the Exact Same Artifact

A sound flow builds once, determines the digest, verifies checks, and deploys that exact artifact. If a production job rebuilds from a mutable tag, the deployed result may differ from what was approved.

Provenance evidence must link the artifact to the workflow that built it, source code, and corresponding control conditions. Artifact signatures carry meaning only when the system verifies the exact trusted signer and release policy.

## 9. Job Termination Must Terminate Privileges

Cleanup scripts inside the runner are helpful, yet may fail to execute if the host shuts down, the job is killed, or the network breaks. Privilege revocation requires a controller external to the runner and an ultimate deadline enforced by the target system.

A lifecycle can be described by states:

~~~text
REQUESTED
  -> IDENTITY_VERIFIED
  -> CONDITIONS_AND_APPROVAL_CHECKED
  -> GRANTED
  -> EXECUTING
  -> REVOKING
  -> TERMINATION_VERIFIED
  -> JOB_CLOSED

Any state after GRANTED:
  on cancel / timeout / lost-runner / suspected-compromise
  -> INDEPENDENT_REVOCATION_PATH
~~~

This is the desired state model; map each transition to concrete events, APIs, and operational responsibilities.

### 9.1. Distinguish Revoking Leases, Credentials, and Sessions

Revoking a lease at the vault/PAM does not always immediately terminate active sessions on the target. For example, a previously authenticated connection may continue working depending on target behavior. Similarly, a self-contained token may remain accepted by the target until expiration if no revocation check exists.

Verify separately:

1. Broker has stopped issuing or renewing privileges for the job.
2. Temporary credentials or roles have expired under the target's actual mechanisms.
3. Whether already-created sessions, connections, or tasks can still continue.
4. Whether resources created by the job contain newly established persistent privileges.

Do not conclude "everything is safe" simply because the runner was deleted or the revoke endpoint returned success. Verification must reflect denial behavior at the target and session status within permitted operational bounds.

### 9.2. Idempotent Cleanup

The controller may receive termination events multiple times or retry after network errors. Revocation operations should be designed to run idempotently and safely, using clear session/job IDs without affecting other jobs.

If revocation fails, record an action-required state, alert, and retry with limits per policy. Do not mark a job fully closed merely because the deployment portion succeeded.

### 9.3. When PAM or Audit Paths Are Unavailable

For new sensitive privilege grants, deny issuance if required preconditions cannot be verified. Never fail over to a static administrative password simply because the broker is throwing errors.

Existing sessions must behave per predefined policy: continue until their short granted timeout, halt new actions, or be closed via an independent controller. Know this behavior beforehand, especially for mid-flight deployments.

If mandatory auditing cannot record events, deny new grants or use an approved durable buffer. Never let the runner decide on its own to skip auditing and report deployment success.

## 10. Example: Deploying `payments-api` to Production

### 10.1. Context and Privilege Separation

The Payments team owns the `payments-api` application. The pipeline receives reviewed changes, builds artifacts, tests in staging, and requests production deployment.

The design divides into three domains:

- Build runners read source code, run tests, and write artifacts to the build area.
- Staging runners use a staging principal to deploy eligible artifacts.
- Production runners receive privileges to deploy `payments-api` only after checking approval and artifact provenance.

Runner pool management credentials are held by the orchestration component. Production credentials do not exist in runner images and are never used during build steps.

### 10.2. Illustrative Execution Flow

Below is pseudocode describing component responsibilities, not a runnable SDK or workflow:

~~~text
on_production_deployment_request(request):
    verified_job = ci.verify_workload_identity(request.identity_assertion)
    context = ci.fetch_trusted_run_context(verified_job.run_id)

    require context.repository_id == "repo-payments-017"
    require context.workflow_is_trusted
    require context.execution_pool == "trusted-production-deploy"
    require context.environment == "production"
    require context.job_is_active

    artifact = registry.resolve_verified_artifact(request.artifact_digest)
    approval = approvals.find_valid_approval(
        run_id=context.run_id,
        artifact_digest=artifact.digest,
        environment="production"
    )
    require approval.satisfies_policy

    grant = pam.issue_job_scoped_grant(
        principal_scope="production/payments-api",
        operation="deploy-approved-artifact",
        maximum_duration_seconds=600,
        artifact_digest=artifact.digest,
        job_id=context.job_id,
        attempt_id=context.attempt_id
    )

    audit.record_grant(context, artifact.digest, approval.id, grant.id)
    deployment_service.deploy_with_grant(grant, artifact.digest)

external_job_lifecycle_controller.on_terminal_event(job_id, attempt_id):
    grants = pam.find_grants(job_id, attempt_id)
    for grant in grants:
        pam.revoke(grant.id)
        target.verify_grant_no_longer_authorizes(grant)
        target.check_remaining_sessions_and_operations(grant)
    audit.record_cleanup_result(job_id, attempt_id)
~~~

The deployment service must enforce artifact and resource-scope limits; do not check only at the runner. The broker must also handle job cancellation occurring mid-grant by checking state, coordinating grant status, and revoking independently.

A deployment command may already have been accepted by the target prior to revocation. Revocation does not automatically revert changes that already occurred. Therefore, beyond privilege control, rollout, rollback, and service health verification policies are required.

### 10.3. Scenarios That Must Be Blocked

| Request | Expected Outcome | Reason |
| --- | --- | --- |
| Pull request requests production role | Deny grant | Execution source does not belong to production flow |
| Staging job changes environment variable to production | Deny grant | Job variables cannot replace verified CI context |
| Right repository but wrong workflow | Deny grant | Repository identity alone is insufficient for privilege |
| Approval for digest A, deploying digest B | Deny grant or require re-approval | Approval is no longer bound to executed artifact |
| `payments-api` credential used to modify another service | Target denies | Scope must be enforced at the target |
| Canceled job continues requesting renewal | Deny and revoke remaining privileges | Active-job precondition not met |
| Valid job requests reading all production secrets | Target and policy deny | Not a required operation for deployment |
| Runner submits forged production pool name | Deny or ignore self-declared value | Pool must be verified from a trusted source |

## 11. Audit and Responding When a Runner Is Suspected of Compromise

### 11.1. Evidence Sufficient to Reconstruct Actions

Build logs show which commands ran, yet do not replace broker and target-system audits. A privilege grant record should include:

- Clearly identified repository/workflow; associated commit or revision.
- Run ID, job ID, retry attempt, and runner instance ID.
- Artifact digest and target environment.
- Requester user or service; approver and approval ID if applicable.
- Policy ID, policy version, and evaluation outcome.
- Grant/lease/session ID, target principal, scope, and expiration.
- Grant, usage, renewal, revocation, and termination-verification timestamps.
- Target operation results and cleanup status.

Do not place raw tokens, passwords, private keys, or sensitive payloads in evidence. Correlation IDs connect logs without storing secrets.

Use synchronized timestamps and monitor clock drift across systems so event ordering can be reconstructed. Ship audits off runners early; if a host is destroyed or compromised, logs stored solely on the host can be lost or altered.

### 11.2. Signals to Monitor

Valuable signals include ineligible jobs repeatedly requesting production roles, abnormal renewal requests, out-of-scope target access, runner template modifications, credential usage after job completion, and cleanup failures.

Distinguish misconfiguration alerts from abuse indicators, yet never automatically widen roles merely to silence denial errors. Every privilege change requires a clear business need and scope review.

### 11.3. Incident Response Procedure

When a runner is suspected of compromise:

1. Stop scheduling new jobs onto affected instances/pools and isolate access paths appropriately.
2. Block granting or renewing related grants, and revoke active privileges on target systems.
3. Inspect open sessions, running operations, and resources with persistent privileges created by the job.
4. Preserve required forensic evidence per procedure while preventing the host from causing further harm.
5. Identify which credentials were injected into the job or could have been extracted from host, caches, logs, and artifacts.
6. Rotate or replace exposed credentials according to the identified blast radius.
7. Rebuild runners from trusted sources; inspect images, workflows, dependencies, and orchestration configurations.
8. Restore pools in a controlled manner once root cause and grant conditions are addressed.

Do not simply change one account password and put the old host back into the pool without understanding the compromise path. For production runners, investigation scope may include changes performed by the credential on target systems, not stopping at the runner itself.

Emergency privileges for incident response must also have separate identities, scopes, lifetimes, and evidence. Do not keep a non-expiring administrative key inside every runner just in case an incident happens.

## 12. Design Practice and Acceptance Criteria

### 12.1. Exercise

Suppose a team uses one long-lived runner to build, test, and deploy. The runner stores credentials with cluster-admin rights in its home directory. Any pull request can run on this runner; credentials are hidden by log masking.

Redesign the flow with these requirements:

- Pull requests still run tests yet have no path to obtain production privileges.
- Only protected release workflows request deployment privileges.
- Deployment privileges bind to one artifact and one service.
- Canceling a job leads to privilege revocation via an off-runner mechanism.
- Evidence connects approver, artifact, job, and target operation.

One solution creates a separate testing pool with no production identity; separates build from deploy; uses per-job ephemeral production runners; removes credentials from images/home directories; uses workload identity for the broker to grant JIT privileges; applies narrow deployment roles; and stores audits off-runner.

The design meets requirements only when the target system actually enforces scope and the revocation process produces verifiable evidence. Renaming an account from "admin" to "ci-deployer" does not alter its permissions.

### 12.2. Tests in a Staging/Test Environment

| Test | Evidence to Observe |
| --- | --- |
| Untrusted job calls broker | Request denied with reason and correlation ID |
| Token with wrong audience or issuer | Denied before granting privilege |
| Valid job deploys exact artifact | Granted exact principal/scope and operation logged |
| Valid job tries to edit out-of-scope resource | Target denies |
| Artifact changed post-approval | Old approval does not permit deploying new artifact |
| Job canceled or runner loses connection | Off-runner controller acts; privilege terminates per policy |
| Expired credential reused | Target denies; old sessions checked via separate mechanism |
| Cleanup invoked repeatedly | Does not affect grants of other jobs |
| Revocation or target temporarily fails | Alert raised and unclosed status recorded; never report cleanup succeeded |
| Inspect workspace, cache, and artifact post-job | Contains no credentials issued to the job |

Tests may use simulated or sandbox resources. Do not put real production secrets into test cases.

### 12.3. Principles to Uphold

Runners are where code executes, so their privileges must follow the trust level of the code and the needs of each job. Separating runner manager, host identity, and job identity prevents one account from becoming a path around every limit.

PAM for runners must combine JIT with narrow action scope, execution boundaries, artifact protection, and off-runner revocation. Ephemerality, vaults, and masking are useful in their respective roles; no single component guarantees the entire privileged access lifecycle on its own.

When looking at a deployment, operations teams must be able to prove why privilege was granted, what the actual privilege was, how it was used, and when that privilege ended.
