# Deploy permission

## 1. Deployment permissions in privileged access management

Deploy permission is permission to introduce a software version or configuration into an execution environment. Deployed objects may be applications, container images, internal library packages, service configurations, database migrations, or infrastructure declarations serving the application.

In PAM, deployment permission is a form of privilege because it can alter the code and configuration a system trusts to operate. Someone permitted to put code into production can affect data, availability, credentials, and authorization boundaries, even if they do not hold an application admin role in the UI.

For example, an employee not permitted to export customer data via business APIs might be allowed to push arbitrary code into the customer-processing service. If the service has permission to read that data, the deployment path can become an indirect access path. Permission analysis based solely on the employee's interactive account would miss this capability.

Managing deploy permission requires answering simultaneously:

- Who may request, approve, and execute deployments?
- Which applications may be deployed, into which environments and resource scopes?
- Which artifacts may be selected and which parameters edited?
- What permissions do the deployment identity and running application identity hold?
- How long do permissions remain valid, and how are they revoked?
- What evidence links an approved change to the version actually running?

After this lesson, you will be able to analyze privilege paths in a deployment workflow, design least privilege for humans and workloads, and verify both access boundaries and revocation outcomes.

## 2. Separating development, release, deployment, and operations permissions

A software delivery chain typically has multiple control points. They are related, not the same permission.

| Permission type | Typical capability | Risks to identify |
|---|---|---|
| Modify source code | Propose or merge changes | Introducing logic that alters permissions or data handling |
| Modify pipeline definition | Change build steps, artifact sources, execution identities | Turning the pipeline into a tool executing unintended tasks |
| Build | Turn inputs into artifacts | Injecting or swapping dependencies, producing artifacts mismatched with inputs |
| Release | Approve an artifact as a usage candidate | Granting validity to an untested version |
| Deploy | Push artifacts and configuration to targets | Executing code under the target environment's permissions |
| Runtime operations | Intervene in processes, machines, pods, or services | Running commands, reading secrets, editing state outside deployment flow |
| Approval | Accept a change within a specific scope | Self-legitimizing changes if lacking independence |
| Modify protection policies | Alter conditions for the above permissions to apply | Disabling the control points themselves |

One person may need multiple permission types, but each type must be identified. The phrase "allowed to use CI/CD" is too broad as a permission description.

For example, being allowed to trigger a locked workflow deploying an approved artifact to staging differs entirely from being allowed to edit the workflow and run it using production credentials. In the second case, the permission boundary does not lie in the "Deploy" button name, but in the full ability to edit commands, inputs, and execution identities.

## 3. Analyzing effective permissions across the deployment chain

### 3.1. Three identities to distinguish

A deployment can involve at least three principals:

1. The person requesting or triggering the deployment.
2. The workload identity of the orchestrator or deployment job.
3. The runtime identity the application uses after starting.

For example, Lan triggers a production job. The job uses the `deploy-orders-prod` identity. The application runs under `runtime-orders-prod`.

If the deployment identity is only allowed to update the Orders service yet can assign the service any powerful runtime identity, its blast radius can still be huge. Similarly, direct secret-read permission is unnecessary if the deployer can replace code in an application granted those secrets.

The goal is not to treat every deployment permission as equivalent to system-wide administration. The actual permission chain and system-enforced limits must be determined accurately.

### 3.2. Illustrative trust graph

~~~mermaid
flowchart LR
    A[Requester] --> B[Deployment workflow]
    C[Workflow editor] --> B
    D[Approved artifact] --> B
    E[Approval bound to artifact and target] --> B
    B --> F[Deployment identity]
    F --> G[Production application]
    G --> H[Runtime identity]
    H --> I[Data and dependent services]
~~~

Arrows represent influence relationships, not that every principal has direct access to the next object.

When evaluating permissions, ask who can modify each node and each connecting condition between them. An account lacking direct production permissions can still manipulate build steps or release policies to impact production.

### 3.3. Checking indirect escalation paths

Some key questions:

- Can the initiator enter arbitrary commands?
- Can they choose a different runner, environment, or credential?
- Can they alter the role the pipeline requests when obtaining credentials?
- Can they modify artifact sources, tags, or digests?
- Can they edit runtime identity, secret access, or volumes attached to the application?
- Can they swap sidecars, init tasks, deployment hooks, or migrations?
- Can they cause the pipeline to use code or configuration from unapproved sources?
- Can they disable auditing, verification policies, or approval steps?

Not every system has every capability on this list. These are paths to verify, not conclusions about a specific product.

## 4. Defining deploy permission scope

A permission grant should describe principal, action, resource, conditions, and time.

| Scope dimension | Example | What to avoid |
|---|---|---|
| Application | Only the Orders service | Permission to deploy the entire app catalog because it's the same team |
| Environment | Specific staging or production | All environments sharing one credential |
| Ownership unit | Approved project, account, tenant, cluster, or namespace | Using namespace names as proof of complete isolation |
| Operation type | Update existing version | Implicitly allowing role creation, permission grants, and policy edits |
| Artifact | Specific digest from trusted source | Allowing arbitrary URLs or mutable tags |
| Configuration | Permitted key set and value domains | Passing arbitrary environment variables or any manifest |
| Runtime identity | Approved identity for the application | Selecting higher-privileged identities freely |
| Time | Activation window tied to task | Standing permissions for someone deploying only periodically |

An organizational boundary is not automatically a security boundary. For example, if a deployer can create workloads accessing host-level resources or identities outside the application, restricting solely to one namespace may fail to meet control intent.

Check both permission to update resources and permission to decide the updated content.

### Permission description examples

Insufficient description:

> Release group has deploy production permission.

Clearer description:

> Release group may request deployment of approved Orders artifacts into unit A production. The orchestrator accepts only registered digests, uses a dedicated deployment identity, and preserves the approved runtime identity. Changes to permissions, secrets, and protection policies follow separate workflows.

This description is only intent. Each constraint must be mapped to enforcement capabilities and corresponding test cases.

## 5. Task-based role design and separation of duties

Small teams do not necessarily need to create many job titles. However, workflows must reflect who may propose, accept, and execute high-impact changes.

The matrix below is an illustrative design:

| Action | Developer | Release approver | Deployment orchestrator | Platform admin | Auditor |
|---|---|---|---|---|---|
| Propose code change | Yes | Per role | No | Per role | No |
| Create build | Via approved pipeline | Not by default | Not by default | Not by default | No |
| Approve artifact for production | No self-approval of own changes | Yes within scope | No | Not by default | No |
| Request production deployment | Per policy | Per policy | Accepts valid requests | Not by default | No |
| Write changes to production target | Not directly in standard flow | Not directly | Yes within scope | Via separate admin permission | No |
| Edit credential-issuance policy | No | No | No | Via controlled change | No |
| Read deployment evidence | As needed | Yes within scope | Records evidence | As needed | Yes within scope |

Permission combinations must also be controlled. Someone might not self-approve a release yet still be able to edit the approver list, turn off environment protections, or alter the workflow to bypass approval. Then, separation on forms creates no real independence.

Two accounts controlled by the same individual also do not constitute two independent parties.

### Pipeline administration is a separate privilege

Whoever can edit the pipeline can decide:

- Which commands run on the runner.
- Which inputs are trusted.
- Which credentials are requested.
- Which conditions lead to production.
- Which evidence is generated or skipped.

Therefore, changes to pipelines, environment protection configurations, and pipeline identity policies must be governed as privileged changes. Do not control only the person clicking deploy at the end of the chain.

## 6. Workload identities and credential management

### 6.1. Use separate identities per boundary

Builds do not implicitly need production credentials. Test jobs should also not inherit deployment permissions merely for using the same CI system.

Boundaries can be separated appropriately:

- Build and deployment.
- Staging and production.
- Applications or resource groups.
- Normal workflows and emergency workflows.
- Trusted jobs and jobs processing untrusted inputs.

The number of identities should suffice to bound scope while remaining manageable. Do not create too many accounts and forget owners, policies, and lifecycles.

Each identity must have an owner, purpose, scope, valid calling sources, and revocation mechanism.

### 6.2. Short-lived credentials must bind to the exact context

If the platform supports issuing short-lived credentials from workload identity, trust policies must verify appropriate attributes such as issuer, audience, workflow identity, code source, and system-protected environment.

A user-entered environment name is insufficient to prove a job passed through a production gate. Attributes used for authorization must have clear security meaning and not be spoofable by the initiator.

Conceptual model:

~~~text
Request credential
    -> Verify workload identity evidence
    -> Check workflow source and protected conditions
    -> Select allowed role and scope from authorizing side
    -> Issue short-lived credential
    -> Log event with job ID and expiration
~~~

Do not let jobs arbitrarily request a stronger role by altering input parameters.

Short-lived credentials reduce how long a compromised credential can be used. They neither narrow the credential's permissions nor prevent continuously obtaining new credentials if issuance permission remains.

### 6.3. When vault-stored credentials must be used

For systems not yet supporting appropriate workload identities, credentials managed in a vault may be needed. Restrict:

- Which jobs may retrieve the credential.
- Which workflow versions or sources may be used.
- Retrieval timing and purpose.
- Permissions at the target system.
- Rotation, invalidation, and incident response methods.

Do not write credentials into logs, build artifacts, caches, or debug outputs. Masking strings in log UIs is a supporting layer; it does not guarantee secrets did not leak elsewhere.

Runners handling untrusted jobs should not have ready access to production credentials. If runners are reused, control leftover state from prior jobs, including files, processes, caches, and modified tools.

## 7. Artifacts, configuration, and approvals must bind together

### 7.1. Content identifiers rather than just tag identifiers

Tags like "release-candidate" or "latest" can point to different content if the system allows updating tags. If a tag is approved and then deployed later, the two steps might not use the same artifact.

A deployment record should link to an immutable content identifier, such as a digest, alongside issuer and related build evidence.

A digest helps detect whether content differs. It does not by itself prove the code is safe, the artifact came from an authorized source, or the build passed tests.

Similarly, a signature is only meaningful when verification policy checks the exact signing person or workload, purpose, scope, and relationship to a trusted build source. "Signed" does not equate to "approved for production deployment."

### 7.2. Approve inputs that alter behavior as well

The same artifact can behave drastically differently if you alter:

- Database connection configuration.
- Webhook destinations or data export targets.
- Feature flags.
- Runtime identity.
- Secret references.
- Accompanying migrations or hooks.
- Network and resource policies attached to the workload.

Therefore, approval requests must bind meaningful inputs for the task, not just the software version name.

For example, a change is approved for artifact A, config C, and target T. If the executor swaps to artifact B or picks a different runtime identity, the system must re-evaluate per policy. A generic "approved" marker should not be reused for a different set of inputs.

### 7.3. Prevent changes between approval and execution

Re-check critical references and conditions at deployment time. If possible, use immutable content references, configuration snapshots, or specific revisions.

For long rollouts, define what happens if approval or permissions are revoked while the task is running. Policy must distinguish stopping acceptance of new operations, halting unexecuted steps, and handling already-applied changes.

Do not assume revoking permissions automatically reverts updated replicas.

## 8. JIT and JEA for deployment activities

### 8.1. JIT: permissions active when needed

In a JIT flow, a user or workload holds deployment permissions only during an allowed window tied to a specific request.

Illustrative flow:

1. User creates a request with application, target, artifact, and configuration.
2. System checks conditions and required approvals.
3. Deployment permission or session is activated for an appropriate duration.
4. Pipeline receives credentials scoped precisely to the request.
5. Deploy, collect evidence, and end permissions.
6. Re-check new issuance permissions, existing sessions, and remaining changes.

Human permission durations, job credential lifetimes, and rollout times may differ. Define their relationships instead of treating a single expiration field as solving the entire lifecycle.

### 8.2. JEA: able to perform only defined tasks

An interface to "deploy Orders using approved digest" can be significantly narrower than shell permission on production machines.

JEA in this context can restrict:

- Set of applications and environments.
- Permitted actions.
- Artifact sources and identifiers.
- Modifiable configuration keys.
- Runtime identities used.
- Hooks, plugins, and extra commands.
- Permitted rollback options.

If a job accepts an arbitrary command string or unconstrained manifest, naming it "JEA deployment" does not narrow execution scope.

### 8.3. Temporary permissions can still create lasting consequences

Within minutes of deployment, a principal can introduce new code running for months, create secondary accounts, edit policies, or schedule recurring tasks if permissions allow.

Permission expiration does not automatically delete these changes. JIT analysis must examine artifacts and access paths the job could create.

For valid deployments, the new version continuing to run is the expected result. What needs control is whether the deployer can leave behind access paths outside the approved request.

## 9. Illustrative policy model

The template below describes governance intent, not configuration syntax of a specific product:

~~~yaml
deployment_grant:
  request_id: CHANGE-EX-042
  application: orders
  environment: production
  target_scope: orders-production-A
  requester_reference: "<requester identity>"
  executor_identity: deploy-orders-prod
  allowed_action: update-approved-release

  release:
    artifact_reference: "<approved artifact source>"
    artifact_digest: "<full content digest>"
    configuration_revision: "<approved config revision>"
    runtime_identity: runtime-orders-prod
    migration_revision: "<migration revision or none>"

  approval:
    record_reference: APPROVAL-EX-042
    independent_review_required: true
    bind_to_release_and_target: true

  activation:
    start: "<timestamp with timezone>"
    end: "<timestamp with timezone>"
    request_new_credentials_after_expiry: deny

  boundaries:
    arbitrary_command_execution: deny
    change_runtime_identity: deny
    manage_access_policy: deny
    read_secret_values: deny
    change_audit_configuration: deny

  evidence:
    correlation_id: DEPLOY-EX-042
    accountable_owner: team-orders
~~~

The "deny" values in the template are design requirements. They take effect only when mapped to appropriate enforcement layers.

For example, blocking direct secret-read APIs does not yet eliminate reading secrets via application code. If deploy permission allows arbitrary code swaps under a runtime identity holding secrets, evaluate and control that path across review, build, release, and deployment chains.

## 10. Checkpoints in the orchestrator

An orchestrator should not trust that every request arriving from a protected UI is valid.

The following pseudocode illustrates check groups:

~~~text
process_deployment(request):
    requester = verify_identity_and_session(request)
    target = establish_target_within_permitted_scope(requester, request)
    release = load_immutable_release(request.release_id)

    check_active_permissions(requester, target)
    check_approval_bound_to(
        release,
        target,
        configuration,
        runtime_identity,
        migration
    )
    verify_artifact_source_and_required_evidence()
    verify_configuration_limits_and_target_policy()

    job_identity = establish_trusted_workload_identity()
    credential = issue_bounded_credential(job_identity, target, duration)

    record_start_event_without_secrets()
    apply_changes_per_plan()
    reconcile_actual_version_and_configuration()
    record_outcome_and_uncompleted_steps()
    end_credential_issuance_capability_per_policy()
~~~

This is not a complete implementation. A real system also needs partial-failure handling, safe idempotency, duplicate request handling, contention between rollouts, and checkpoint availability.

Production gates must also apply to APIs, schedulers, and other automated paths. Requiring approval only when clicking a UI button is insufficient if direct API calls can bypass the same conditions.

## 11. Pull-based deployments and GitOps

In a pull mechanism, an agent or controller inside the environment fetches desired state from a configured source and applies changes.

This model can reduce the need to hand direct target-environment credentials to external users or pipelines. However, privilege shifts to other points:

- Who can edit the desired-state source?
- Who can change the repository, branch, or path the controller watches?
- Who can edit the controller's permissions and identity?
- Are artifact and configuration sources properly bound?
- Who can pause synchronization or apply changes directly?
- Who can edit target verification and protection policies?

Write permission to the source trusted by the controller can be indirect deploy permission. A pull request editing a manifest remains a privileged request if merging it changes production.

The controller needs sufficient permissions for its managed scope, not implicitly system-wide permissions. If self-healing exists, emergency intervention procedures must consider that the controller may re-apply an unsafe configuration after an operator fixed it directly.

## 12. Migrations, rollbacks, and emergency changes

### 12.1. Migrations are changes with separate permission boundaries

Migrations may require schema-modification or data-transformation permissions that normal runtime does not need.

If the same strong credential is used for runtime and migrations, the application may hold data-administration permissions throughout its lifetime. Another design separates migration identity, grants permissions per task, and reconciles after completion.

Migration permissions must still fit approved content. Do not treat an arbitrary script as safe merely because it resides inside the deployment package.

### 12.2. Rollback is also a deployment

Permission to revert to a previous version can cause major impact:

- Restoring a version with a known vulnerability.
- Bringing back old configuration or permissions.
- Causing incompatibility with the current schema.
- Losing or altering data processing.

Therefore, rollbacks need identified artifacts, usage conditions, and accountable owners. A pre-evaluated set of fallback versions can be prepared for rapid response instead of allowing arbitrary historical versions.

Code rollback does not equate to data rollback. Irreversible migrations require separate handling plans.

### 12.3. Emergency workflows must be executable

When the standard pipeline fails, an organization may need a break-glass path. This path needs a separate identity or clear identification mechanism, scope, expiration, activator, evidence, and post-incident review.

If a control gate must be bypassed, determine which gate, who decides, and which controls remain in effect. Do not create an indefinite shared administrative credential merely as a backup.

After use, reconcile actual changes, issued credentials, altered configurations, and potential residual access paths.

## 13. Logs and audit evidence

A "pipeline succeeded" event does not prove the approved version is running on the right target.

The evidence chain should link:

~~~text
Change request
  -> Approval and approved input set
  -> Identified code source, build, and artifact
  -> Job with execution identity
  -> Issued credential and scope
  -> Operations at target system
  -> Actual version and configuration post-deployment
  -> Permission termination and exception handling
~~~

Appropriate fields may include:

| Evidence group | Data to link |
|---|---|
| Request | Change ID, application, environment, reason, owner |
| Approval | Approver, timestamp, input-set revision |
| Artifact | Digest, source, build reference, required verification results |
| Execution | Job ID, workflow source, human and workload identities |
| Permission | Role, scope, duration, credential issuance or denial events |
| Outcome | Modified objects, actual revision, full or partial rollout |
| Revocation | New credential issuance capability, old sessions, exceptions and remediation |

Do not record secret values, tokens, or private keys in evidence. When storing before-and-after configuration, remove or mask secret data as designed.

If deployers can edit logs in the target environment, send critical evidence where those deployment permissions cannot arbitrarily alter it.

### Signals worth investigating

Some changes must be reconciled with approved requests:

- Production workflow edited and immediately used to obtain credentials.
- Credential requests from unexpected sources or environments.
- Actual artifact differs from approved digest.
- Runtime identity, secret references, or data destinations altered out of scope.
- Direct production changes unlinkable to valid jobs.
- Deployment permissions used past expiration or outside permitted applications.
- Audit, environment protection, or trust policy configuration weakened.

A signal does not by itself prove misconduct. Sufficient context is needed to determine whether it is a valid change, misconfiguration, or unauthorized use.

## 14. Permission revocation and incident response

Revoking deploy permission must cover actual permission-granting points, not merely removing a user from one group.

A sequence may include:

1. Stop accepting new deployment requests from the revoked principal.
2. Revoke related direct assignments, groups, and delegated permissions.
3. Prevent obtaining further credentials from affected workflow sources or identities.
4. Determine how long issued credentials remain usable and what invalidation mechanisms exist.
5. Check running jobs, queues, and unexecuted operations.
6. Reconcile applied changes and artifacts that could create residual access.
7. Verify outcomes at both the orchestrator and target systems.

Blocking new credential issuance does not automatically invalidate existing credentials. Stopping a job also does not guarantee ending all actions already sent to the target system.

In a compromised credential incident, determine the scope of impactable resources and reconcile actual changes. If artifact or build source compromise is suspected, rotating deployment credentials alone does not resolve the entire incident.

Also distinguish:

- Revoking permission to perform subsequent changes.
- Blocking or halting ongoing rollouts.
- Restoring desired state.
- Handling impacted data or secrets.

Each requires a separate mechanism and evidence.

## 15. Practical scenario: deploying the Orders service

### Context

The application team needs to release Orders to production. The current flow allows developers to edit workflows, choose images by tag, and use a shared production credential. This credential is also permitted to change runtime identity.

A team member only needs to update the service version, yet in practice can do much more:

- Edit the workflow to run commands outside deployment purposes.
- Select different content under the same tag.
- Use the credential for other resources.
- Swap runtime identity to expand access capabilities.

### Proposed design

The team separates build from production deployment. Builds produce artifacts with digests and store source evidence. Release records bind digest, configuration revision, runtime identity, and the Orders production target.

Approvers accept this input set. The orchestrator accepts only approved releases, not arbitrary commands. The deployment identity receives short-lived credentials for Orders production resources. Target policies restrict update types and usable runtime identities.

Production workflow changes and credential-issuance policies are controlled separately. Developers can request deployments, yet cannot turn an unapproved workflow into a trusted source themselves.

### Boundary testing

| Test case | Expected result |
|---|---|
| Deploy approved release to Orders production | Succeeds with linked evidence |
| Change digest after approval | Denied or requires re-evaluation |
| Use same permission to update Payments | Denied |
| Change runtime identity outside permitted set | Denied |
| Add arbitrary shell command to request | Not accepted |
| Request credential from untrusted workflow | Denied |
| Call deploy API directly to bypass approval | Still subject to same conditions |
| Obtain new credential after permission expires | Denied |
| Use old credential after revocation | Result matches designed invalidation mechanism |
| Reconcile runtime against release | Digest and revision match or clear mismatch reported |

Remaining limits must be documented. For example, if already-issued credentials cannot be canceled immediately, policy must specify lifetime and enforceable target blocks. Do not report immediate revocation when architecture cannot achieve it.

## 16. Common mistakes

### Examining only who clicks the deploy button

Someone editing pipelines, artifact sources, or trust policies can have greater influence than the button-clicker. Review the entire control chain.

### Using one identity for all environments

Compromised staging credentials can drag down production if sharing the same identity and scope. Real boundaries must be established at authorizing and target systems.

### Allowing arbitrary artifact selection after approval

Approving a release does not protect deployment if the executor can swap contents while keeping the same approval ID.

### Treating short TTL as least privilege

Short-lived credentials can still edit policies, create new identities, or deploy long-lived code if permissions are overly broad.

### Blocking only direct secret reading

Deployed code can access secrets via runtime. Evaluate indirect usage paths and code-modification permissions.

### Equating pipeline success with correct outcome

A job may succeed while rollout is incomplete, some replicas still run old versions, or configuration differs from the approved copy. Reconcile actual state.

### Treating rollback as harmless

An old version may no longer be permitted or may be incompatible with current data. Rollbacks must fall within permission scope and change plans.

### Marking revoked immediately upon group removal

Old sessions, issued credentials, running jobs, and permissions created via other paths may still exist. Effective permissions must be checked.

## 17. Practical exercise

Design deployment permissions for two services, Orders and Payments, each having staging and production.

Business requirements:

- Developers may deploy test versions to staging.
- Production accepts only approved releases.
- Staff overseeing Orders cannot independently deploy Payments.
- Build jobs have no production credentials.
- Rollback and emergency deployment plans exist.
- One person's permissions can be revoked while keeping the system running.

Deliverables to create:

1. Diagram of three identity groups: human, deployment, and runtime.
2. Operation matrix by application, environment, and role.
3. Catalog of who can edit workflows, artifact sources, and trust policies.
4. Approval record binding artifact, configuration, runtime identity, and target.
5. Credential issuance, lifetime, rotation, and revocation plan.
6. Test table with cross-application, artifact-swap, approval-bypass, and post-revocation cases.
7. Deployment evidence template containing no secrets.
8. Plan for handling partial rollouts and permission revocation while jobs run.

A passing solution must indicate where each constraint is enforced. If the platform does not yet support a constraint, explicitly state the gap and compensating controls instead of merely placing an illustrative config field and treating it as protected.

## 18. Self-check questions

**Why is deploy permission considered privileged even when users have no application admin account?**

Because they can alter code or configuration executed by the application, thereby affecting data and capabilities held by the runtime.

**Does someone permitted to trigger a pipeline always have permission to edit the pipeline?**

No. These are two distinct capabilities and should be evaluated separately. If combined, users can alter the very tasks the pipeline is allowed to run.

**Does a digest prove an artifact is safe?**

No. A digest identifies content. Source, build evidence, checks, and release decisions per policy must still be evaluated.

**Do short-lived credentials make deployment permissions minimal?**

No. Lifetime and scope are two different dimensions. Short-lived credentials can still hold very broad permissions.

**Why must runtime identity be controlled when granting deploy permissions?**

Because deployed code will use the runtime identity's capabilities. Allowing choice of a stronger identity can create a privilege escalation path.

**Is removing a user's permission enough to stop a running job?**

It cannot be assumed by default. The job may already have received credentials or sent operations to the target. Separate handling mechanisms and tests according to actual architecture are needed.

**What evidence helps confirm a correct deployment?**

Evidence must link request and approval to artifact, configuration, target, execution identity, and actual post-deployment state.

**Do rollback permissions need to be controlled like deploy permissions?**

Yes. Rollback also alters running code or configuration and can affect permissions, data, and availability.
