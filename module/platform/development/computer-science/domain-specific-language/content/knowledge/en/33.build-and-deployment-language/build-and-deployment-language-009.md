# Execution Permission Control

## What Is Execution Permission Control in Build and Deployment DSLs?

A DSL for building and deploying can describe steps to compile, run tests, package artifacts, invoke tools, access files, download dependencies, push images, provision infrastructure, or release applications. When an engine executes such a workflow, it can affect source code, build machines, registries, cloud accounts, and production environments. Determining who is allowed to request an action and which actions are permitted to run is therefore a core part of language and runtime design.

**Execution permission control** is the set of mechanisms determining which principal is permitted to perform which action on which resource, in which context, and under which conditions. These rules can be expressed in the DSL, checked during compilation or planning, and enforced at runtime before any impactful action executes.

For example, a pipeline might let any developer run compilation and unit tests, while only a release operator may publish artifacts or deploy to production:

~~~text
PIPELINE checkout {
  TASK compile {
    RUN build.compile
  }

  TASK test {
    RUN test.unit
  }

  TASK publish {
    RUN artifact.publish
    REQUIRES ROLE "release-operator"
  }

  TASK deployProduction {
    RUN deploy.apply
    TARGET production
    REQUIRES ROLE "production-deployer"
    REQUIRES APPROVAL "release-approval"
  }
}
~~~

This is illustrative syntax. Each DSL must clearly define how principals, roles, resources, permissions, policies, and approvals are declared. The crucial idea is that permissions are checked per specific action rather than trusting a user with the whole pipeline simply because they can trigger a job.

Execution permission control helps:

- Prevent workflows from executing actions beyond the initiator's authority.
- Restrict tools, filesystems, networks, secrets, and environments a task may access.
- Separate build, test, publish, and deploy privileges.
- Require approvals for high-risk actions.
- Isolate projects, tenants, and environments.
- Record who requested, approved, and executed actions.
- Revoke privileges or halt execution when policies change.
- Establish auditable and reproducible deployment workflows.

A secure design coordinates authorization, sandboxing, identity, secret management, approvals, auditing, and runtime enforcement. Checking permissions only in the UI or in DSL files is insufficient; executors must independently verify permissions right before executing protected actions.

## Distinguishing Authentication, Authorization, and Execution Policy

Security terms often appear together yet carry distinct responsibilities.

| Concept | Question | Example |
|---|---|---|
| Authentication | Who is requesting? | User signs in with corporate account |
| Authorization | What are they allowed to do? | Permitted to deploy `checkout` service |
| Execution policy | Under what conditions may the action run? | Only deploy from protected branches |
| Capability | Which specific rights does the process hold? | Token allows reading only artifact A |
| Approval | Who must confirm before proceeding? | Release manager approves production |
| Sandbox | In what environment is the action confined? | Task may write only to workspace directory |
| Audit | Who did what and under which policy? | Logs deploy request and decision |

Authentication establishes a trustworthy identity. Authorization uses identity and context to decide permissions. Execution policy can layer conditions such as branch, artifact provenance, time, environment, or test status.

Sandboxes restrict what a process can do even if code inside is buggy or exploited. Approvals add an extra checkpoint for critical actions. Audits provide evidence of decisions and outcomes.

These layers do not replace one another. An authenticated user may still lack deployment permission. A task authorized to invoke a tool still needs a sandbox restricting filesystem and network access. An approved deployment still must verify that the artifact and target match what was approved.

## Authorization Model: Principal, Action, Resource, and Context

A permission decision is typically represented with four core components:

~~~text
AuthorizationRequest
  principal
  action
  resource
  context
~~~

### Principal

The principal is the entity requesting or executing an action. It can be:

- User: developer, operator, or administrator.
- Service account: identity of a CI runner or deployment controller.
- Workload identity: identity bound to a specific job or task.
- Group: centrally managed group of users.
- Role: permission set assigned to a principal.
- Delegated identity: identity acting on behalf of another person or system.

Never trust a principal taken from a string self-declared by a pipeline author. The runtime must derive identity from authenticated sessions, verified tokens, or trusted workload identity providers.

### Action

An action is the requested operation. DSLs should use meaningful action names from a controlled vocabulary, such as:

- `build.compile`.
- `test.execute`.
- `artifact.read`.
- `artifact.publish`.
- `registry.push`.
- `filesystem.read`.
- `filesystem.write`.
- `network.connect`.
- `secret.read`.
- `deploy.plan`.
- `deploy.apply`.
- `infrastructure.destroy`.

The more specific the action, the easier it is to scope policy. Overly broad permissions like `execute-any-command` are hard to govern because they encompass vastly different behaviors.

### Resource

A resource is the affected object. Examples:

- Repository or branch.
- Workspace or file path.
- Build artifact.
- Container image.
- Package registry.
- Cloud project or account.
- Deployment environment.
- Service or cluster.
- Secret or secret namespace.
- Infrastructure stack.

Resources should have stable identities resolved within trusted namespaces. User-supplied resource names must be validated to prevent cross-project or cross-tenant access.

### Context

Context holds conditions at decision time:

- Running environment.
- Branch or commit.
- Pull request status.
- Test and scan results.
- Artifact digest and provenance.
- Time or deployment window.
- Network zone or runner class.
- Tenant and project ownership.
- Approval state.
- Action risk level.

Context must come from trustworthy sources. If a client can send `branchProtected=true` or `testsPassed=true` without server verification, policies can be bypassed.

## Common Access Control Models

### Role-Based Access Control (RBAC)

RBAC assigns permissions to roles, then assigns roles to users or service identities.

Example:

~~~text
ROLE developer {
  ALLOW build.compile
  ALLOW test.execute
  ALLOW artifact.read
}

ROLE release-operator {
  ALLOW artifact.publish
  ALLOW deploy.plan
}

ROLE production-deployer {
  ALLOW deploy.apply ON environment.production
}
~~~

RBAC is easy to administer when an organization has stable job functions. Updating a role's permissions applies across many users at once.

Its drawback is role explosion when expressing fine-grained conditions. Pure RBAC also struggles to express rights contingent on branch, time, artifact, or approval state.

### Attribute-Based Access Control (ABAC)

ABAC decides based on attributes of principal, action, resource, and context.

Example:

~~~text
POLICY productionDeploy {
  ALLOW deploy.apply
  WHEN principal.department == "platform"
   AND resource.environment == "production"
   AND context.branch == "main"
   AND context.testsPassed == true
}
~~~

ABAC is more flexible when permissions depend on multiple conditions. However, policies become hard to read and test if attributes are unstandardized or data sources are untrusted.

### Capability-Based Access Control

A capability is a specific right granted to a process or task. Rather than giving a task a broad identity, the runtime issues a capability scoped by action, resource, and expiration.

For instance, a task may receive a token allowing it to read only one specific artifact and write one output directory. The token grants no access to other artifacts or deployments.

Capabilities work well for sandboxed tasks and short-lived workload identities. Protect tokens from copying, bound lifetimes, and support revocation.

### Ownership-Based Access

Some systems let resource owners manage permissions. For example, a repository owner can grant read or write access to a team. However, ownership must not automatically permit every production deployment action; organization-wide policies still apply.

### Combining Models

Systems often combine RBAC for baseline rights, ABAC for contextual conditions, and capabilities to confine individual executions. Policy engines combine these decisions via explicit evaluation algorithms.

## ALLOW, DENY Rules, and Conflict Resolution

Policies must define behavior when multiple rules apply simultaneously.

Example:

~~~text
POLICY buildAccess {
  ALLOW build.compile
  ALLOW test.execute
  DENY deploy.apply
}
~~~

Common algorithms:

- **Default deny:** deny if no matching `ALLOW` rule exists.
- **Deny overrides:** any matching `DENY` rule overrides all `ALLOW` rules.
- **Permit overrides:** any matching `ALLOW` rule overrides `DENY`; use only with carefully designed policies.
- **First applicable:** apply the first rule matching in declared order.
- **Priority-based:** higher-priority rule wins.

For build and deploy execution permissions, default deny and deny-overrides are easiest to reason about securely. If a rule forbids production deploys, a generic `ALLOW` rule must not accidentally bypass that prohibition.

Policy engines should distinguish:
- `Permit`: authorized.
- `Deny`: rejected by policy.
- `NotApplicable`: no rules matched.
- `Indeterminate`: unable to decide due to missing data or evaluation failure.

`Indeterminate` must never be treated as `Permit`. For impactful actions, systems should fail closed and require re-evaluation once dependencies recover.

### Inherited Permissions

Roles or policies may inherit from other roles. Specify:
- Whether direct permissions or full policy conditions are inherited.
- Whether `DENY` rules are inherited.
- Whether role inheritance cycles are allowed.
- How parent-child conflicts are resolved.
- Whether organizational policies can be overridden.

Detect inheritance cycles during policy validation rather than letting the runtime recurse infinitely.

## Declaring Permissions in a DSL

A DSL can support declaring permissions by resource and action:

~~~text
PERMISSIONS {
  ROLE developer {
    ALLOW build.compile ON project.current
    ALLOW test.execute ON project.current
    ALLOW filesystem.read ON workspace.source
    ALLOW filesystem.write ON workspace.output
  }

  ROLE publisher {
    ALLOW artifact.publish ON registry.internal
  }

  ROLE deployer {
    ALLOW deploy.plan ON environment.staging
    ALLOW deploy.apply ON environment.staging
  }
}
~~~

This syntax only illustrates the model. The language must specify how roles, resources, actions, and scopes resolve.

### Scoped Permissions

Permissions can apply at levels:
- Organization.
- Project.
- Repository.
- Branch.
- Pipeline.
- Task.
- Artifact.
- Environment.
- Service or infrastructure stack.

Parent-scope permissions can inherit down to child scopes if policy permits. Never assume organization-wide rights automatically grant access to every sensitive resource.

### Per-Task Permissions

A pipeline can declare least-privilege permissions per task:

~~~text
TASK compile {
  REQUIRES build.compile
  REQUIRES filesystem.read ON workspace.source
  REQUIRES filesystem.write ON workspace.output
}

TASK publish {
  REQUIRES artifact.publish ON registry.internal
}
~~~

The `compile` task does not need `publish` rights. If all tasks share one broadly privileged service account, a bug or malicious script in `compile` could abuse publish rights unintentionally.

### Conditional Permissions

A policy can require multiple conditions:

~~~text
ALLOW deploy.apply ON environment.production
WHEN principal.hasRole("production-deployer")
 AND context.branch == "main"
 AND context.releaseApproved
 AND context.securityScanPassed
~~~

Every attribute must have a verified source. `releaseApproved` should come from an approval service or signed record, not an arbitrary pipeline variable set by the author.

## When Are Permissions Checked?

Authorization can be checked at multiple stages. A single check at pipeline start is usually insufficient.

### Parsing and Static Validation

At this stage, the compiler can catch:
- Non-existent actions.
- Invalid role or permission references.
- Unresolvable resource paths.
- Tasks declaring incompatible capabilities.
- Unreachable policy rules.
- Steps requesting rights exceeding project policy.

Static validation catches mistakes early, yet cannot replace runtime authorization because real identities and contexts change.

### Planning

When constructing an execution plan, the engine determines all required actions and permissions. It can reject the plan if a task requests a capability forbidden by policy.

Plan authorization also enables previews: which task needs which permissions, which resources are affected, and which approvals remain missing.

### At Runtime Before Each Action

Immediately before executing a protected action, the executor checks:
- Current principal.
- Specific action.
- Resolved resource.
- Context and approval status.
- Capability validity.
- Active policy version.

Just-in-time checks reduce the risk of revoked privileges or stale context between plan generation and execution.

### Re-Checking Before Commit

Some actions split into prepare and commit phases. For example, a deployment may provision resources first and shift traffic later. If policy or approvals change between phases, the engine may need to re-verify before committing or executing irreversible steps.

### Never Rely Solely on the UI

Hiding a Deploy button in an IDE only improves UX. APIs, CLIs, workers, and executors must each enforce authorization independently. Users can call endpoints directly or edit DSL files; server-side enforcement is the true trust boundary.

## Controlled Execution Workflow

An execution engine can use a flow like:

~~~text
Receive execution request
          |
          v
Authenticate principal
          |
          v
Resolve project and resources
          |
          v
Parse and validate DSL
          |
          v
Build execution plan
          |
          v
Evaluate policy for required actions
          |
          v
Collect approvals and capabilities
          |
          v
Create isolated execution context
          |
          v
Re-check authorization at runtime
          |
          v
Execute action
          |
          v
Record audit and result
~~~

### Plan First, Execute Later

The engine should produce a plan listing actions, resources, and permissions prior to running. This lets operators preview impacts and spot tasks requesting inappropriate privileges.

However, a plan is not permanent proof of authorization. The runtime must still re-verify when actions are invoked.

### Authorization Decision Records

A decision record may contain:

~~~text
AuthorizationDecision
  decisionId
  principalId
  action
  resourceId
  outcome
  policyVersion
  reasonCode
  evaluatedAt
  expiresAt
  contextReference
~~~

Records should hold enough detail for auditing without storing secrets or sensitive payloads. If context reconstruction is needed, reference a protected snapshot.

### Transaction Boundaries

An action may span multiple operations. The engine must define which operations are transactional, which have compensating actions, and where commit occurs. Authorization must be checked before impactful operations and potentially re-checked before commit.

## Least Privilege and Per-Task Capabilities

The least privilege principle states each principal or task holds only the permissions needed to complete its work.

For example, a pipeline has tasks:

| Task | Required permissions |
|---|---|
| Compile | Read source, write build output |
| Unit test | Read build artifact, write test report |
| Package | Read build output, write package artifact |
| Publish | Read package, write registry |
| Deploy staging | Read artifact, update staging |
| Deploy production | Read signed artifact, update production |

Never grant production deployment privileges to the entire pipeline merely because the final task needs them.

### Short-Lived Capabilities

The runtime can issue capabilities to tasks upon launch:

~~~text
CAPABILITY compileAccess {
  ALLOW filesystem.read ON workspace.source
  ALLOW filesystem.write ON workspace.output
  EXPIRES AFTER 10 MINUTES
}
~~~

Capabilities should:
- Bind to a task or workload identity.
- Restrict actions and resources.
- Have short lifetimes.
- Be revocable.
- Prevent self-escalation.
- Never transfer to another task without explicit delegation.

### Capability Attenuation

A parent task can issue narrower capabilities to child tasks. Child tasks must never receive broader privileges than their parent.

For instance, a package task only needs to read build outputs and write package outputs. It needs no access to secrets or networks. Attenuating capabilities limits blast radius if a child task is compromised.

### Delegation

If a service acts on a user's behalf, delegation must specify:
- Delegator.
- Delegatee service.
- Permitted actions.
- Resource scope.
- Expiration.
- Whether sub-delegation is allowed.

Never pass a user's raw access token into every task. Issue scoped tokens with appropriate audiences and permissions.

## Controlling Permissions for Commands and Plugins

Build DSLs frequently allow calling external commands, scripts, plugins, or tools. This is a major risk surface because one command can perform diverse actions.

### Command Allowlists

Instead of allowing arbitrary shell commands, policies can allow controlled executables and argument patterns.

Example:

~~~text
EXECUTION_POLICY {
  ALLOW COMMAND "compiler" WITH_ARGS ["--release", "17"]
  ALLOW COMMAND "test-runner" WITH_ARGS ["--suite", "unit"]
  DENY COMMAND "powershell"
  DENY COMMAND "curl"
}
~~~

Allowlists must verify the resolved executable path rather than matching user-supplied strings. Prevent executable shadowing via `PATH` or forged workspace files.

### Argument Validation

Permitted commands can still be abused via arguments. Measures:
- Separate executable and arguments structurally.
- Avoid shell string interpolation.
- Validate arguments against a schema.
- Restrict paths and URLs.
- Block dangerous flags if required by policy.
- Never concatenate untrusted data into shell commands.

### Plugin Permission Manifests

Plugins can declare needed permissions:

~~~text
PLUGIN deploy-tool {
  REQUIRES deploy.plan
  REQUIRES deploy.apply ON environment.staging
  REQUIRES network.connect TO "deployment-api"
}
~~~

The engine inspects manifests and grants matching capabilities. Plugins must never receive implicit privileges simply by being installed.

### Plugin Trust and Versions

Plugins need publisher provenance, versions, signatures or checksums, and update policies. Plugin permissions should be reviewed when versions or publishers change. A new plugin version must not automatically inherit all rights solely by sharing a package name.

### Command Output

Command outputs can contain secrets, tokens, or internal data. Logging needs masking and size limits. Do not blindly copy full `stdout`/`stderr` into audit records.

## Sandboxing and Execution Isolation

Authorization governs which actions are allowed. Sandboxing restricts the environment executed code can touch. Both mechanisms complement each other.

### Filesystem Sandboxes

A task can be confined to:
- Read-only source directories.
- Writable output directories.
- Dedicated temporary directories.
- No access to home directories.
- No access to credential files.
- No writes outside the workspace or granted areas.

Paths must be canonicalized prior to checking. Prefix string checks alone can be bypassed via path traversal, symbolic links, or junctions. Runtimes must validate resolved paths and handle symlinks per policy.

### Network Sandboxes

Tasks may need zero network access or access only to specific hosts/services. Policies can restrict:
- Egress destinations.
- Ports and protocols.
- DNS resolution.
- Metadata services.
- Localhost and private networks.
- Proxy configuration.

Blocking networks at the DSL layer while giving processes unrestricted sockets is ineffective. Enforcement belongs in containers, namespaces, firewalls, or network proxies.

### Process Isolation

Each task can run in its own process or container with:
- Unprivileged user IDs.
- Read-only root filesystems.
- CPU and memory limits.
- Process count limits.
- No shared host credentials.
- No mounted Docker or host control sockets unless strictly needed.
- Timeouts and cancellation.

Containers are not automatically complete sandboxes. Configure OS capabilities, mounts, namespaces, and runtimes per threat model.

### Resource Limits

A build script can exhaust CPU, memory, disk, or spawn fork bombs. Enforce:
- CPU quotas.
- Memory limits.
- Disk quotas.
- Maximum execution times.
- Maximum process/thread counts.
- Maximum output sizes.
- Maximum artifact sizes.

When limits breach, the engine must terminate the task and record a reason code. Never allow one task to starve the entire runner.

### Do Not Trust Workspace Code

Build scripts, plugins, and dependency hooks can execute arbitrary code. Externally cloned repositories must be treated as untrusted inputs until verified by trust policies. Having read access to a repository does not grant rights to run scripts with production credentials.

## Filesystem and Artifact Controls

Build DSLs routinely read sources, write intermediates, and produce artifacts. Each resource kind requires distinct permissions.

### Source Reads

Compile tasks typically read source and dependency manifests. They do not need source write access or access to user credential files.

### Output Writes

Output directories should be allocated per task or job. Tasks must not overwrite other jobs' artifacts or shared caches without policy approval.

### Artifact Reads vs. Publishing

Reading artifacts and publishing artifacts are separate permissions. A test task may read binaries without writing registries. Publishing should accept only artifacts with verified provenance and contents.

### Artifact Provenance

Artifacts can carry:
- Source commit.
- Build definition version.
- Dependency lockfile digest.
- Builder identity.
- Build run ID.
- Test and scan results.
- Artifact digest.
- Signature.

Deployment policies can require artifacts built by trusted builders with valid provenance. Never rely solely on mutable filenames or tags.

### Immutable Artifacts

Once published, artifacts should be referenced by digest or immutable version. If a mutable tag shifts to new contents, prior approvals no longer apply to the new artifact.

## Controlling Secret and Credential Access

Builds and deployments frequently need registry tokens, cloud credentials, signing keys, or database passwords. Secrets are highly sensitive resources.

### Separate Secret Permissions

Secret read rights should be separate from command execution rights:

~~~text
ALLOW secret.read ON secret.registry.publish
WHEN principal.hasRole("publisher")
 AND context.pipelineStage == "publish"
~~~

A compile task should not receive registry secrets if it does not need them. Fewer tasks holding secrets lowers leak risk.

### Secret Injection

Secret managers can inject short-lived secrets into environments or task-mounted files. Practices:
- Inject only into authorized tasks.
- Limit lifetimes.
- Avoid passing secrets on command lines where process lists may expose them.
- Mask in logs.
- Clean up or unmount after tasks finish.
- Keep secrets out of artifacts and caches.

### Workload-Identity Credentials

Instead of storing long-lived credentials in DSLs, workload identities issue temporary tokens scoped by task and target. Tokens should bound audience, scope, expiration, and support revocation.

### Secrets in Expressions

Do not allow DSLs to interpolate secrets into arbitrary command strings. Pass secrets via secure input channels or opaque handles that cannot be arbitrarily serialized. Redact secrets if they surface in error messages or diagnostics.

## Environment-Based Deployment Permission Control

Staging, test, and production carry different risk profiles. DSLs should reflect target environments and corresponding policies.

Example:

~~~text
DEPLOY checkout {
  TARGET staging
  REQUIRES deploy.apply ON environment.staging
}

DEPLOY checkout {
  TARGET production
  REQUIRES deploy.apply ON environment.production
  REQUIRES APPROVAL "production-release"
  REQUIRES artifact.signed
  REQUIRES security.scan.passed
}
~~~

### Environment Isolation

Each environment should maintain:
- Dedicated resource namespaces.
- Dedicated credentials.
- Dedicated network boundaries.
- Dedicated permission sets.
- Dedicated audit streams.
- Dedicated quotas and policies.

Staging privileges must never implicitly include production. A single service account holding rights across all clusters undermines environment separation.

### Deployment Gates

Prior to production deployment, policies may require:
- Protected branch.
- Merged pull request.
- Successful build.
- Passing tests.
- Passing security scans.
- Valid artifact signature.
- Open change window.
- Approval from the designated group.
- Deployer distinct from approver if separation of duties applies.

Conditions must be verified from authoritative sources. A pipeline variable set by the job itself is not independent proof that tests passed.

### Plan and Apply

Infrastructure deployments often have two steps:
- Plan: calculate proposed changes.
- Apply: execute changes.

Plan permissions can be broader than apply permissions. Approvals should bind to the plan digest or exact change set. If the plan changes after approval, re-approval is required.

### Destructive Actions

Dropping databases, destroying infrastructure, revoking keys, or altering network policies can cause major impacts. These actions need distinct permissions, explicit confirmation or approvals, tight scopes, and detailed audits.

## Approvals and Separation of Duties

Approvals require another person or group to confirm before an action proceeds.

### Approval Policy

A policy might specify:

~~~text
APPROVAL_POLICY productionRelease {
  REQUIRED_ROLE "release-manager"
  MIN_APPROVERS 1
  SEPARATION_OF_DUTIES true
  EXPIRES AFTER 4 HOURS
}
~~~

Approval records should bind to:
- Execution or release ID.
- Artifact digest.
- Deployment target.
- Plan/change set digest.
- Policy version.
- Approver identity.
- Timestamp and expiration.

If the artifact or plan changes, prior approvals become invalid.

### Separation of Duties

For sensitive operations, the change author should not self-approve their own change. Requirements may include:
- Author differs from approver.
- Approver belongs to a designated group.
- Two approvers for high-risk actions.
- Security approval independent of release approval.

### Approval Is Not Standing Permission

Being authorized to approve does not mean being authorized to execute deployment. Approval is a policy condition; executors still require separate deployment permission.

### Approval Timeouts and Revocation

Approvals can expire or be revoked. Runtimes must verify approval status at apply time. Never rely on a boolean cached at plan creation if deployment occurs hours later.

## Permission Control in CI/CD and Build Agents

CI runners typically process many repositories and pipelines. Sharing filesystems or credentials across jobs lets one job interfere with another.

### Runner Identity

Each runner or job should have a distinct identity. Permissions should bind to workload and repository context rather than a shared credential across all pipelines.

### Ephemeral Runners

Ephemeral runners reduce the risk of leftover data across jobs. Once a job finishes, workspaces, secret mounts, and temporary credentials must be wiped or revoked.

### Untrusted Pull Requests

Pipelines for pull requests from forks or untrusted contributors must never receive production secrets or publish permissions. Run compile and tests in credential-free sandboxes, then publish in a separate workflow after merge and trust verification.

### Shared Caches

Build caches can contain sensitive artifacts or intermediate data. Partition caches by trust boundary, repository, or tenant. Never let untrusted pipelines write caches consumed by trusted production pipelines without provenance checks.

### Worker-to-Worker Isolation

A job must never read another job's process memory, environment, or files. Enforce isolation at the OS/container and storage layers, not merely via directory naming conventions.

## Permissions in Multi-Tenant and Multi-Project Environments

A platform may run DSLs for multiple organizations or projects. Authorization must block cross-tenant access.

### Tenant Context

Tenant identity must be derived from authentication/sessions or workload identities. Never trust arbitrary tenant IDs inside DSL files or request bodies.

### Resource Namespaces

Resource IDs should be tenant-scoped. A path or short name like `production` must resolve inside the authenticated tenant's namespace.

### Policy Inheritance

Organizations can establish baseline policies; projects can add restrictions. Projects must not relax an organization-level `DENY` unless the policy hierarchy permits it.

### Cache and Capability Isolation

Policy decision caches, credential caches, and artifact caches must be partitioned by tenant/security context. Capabilities granted to tenant A must never access tenant B's resources.

### Quotas and Concurrency

Permission does not imply quota. A principal permitted to run builds can still face concurrency, CPU, or cloud cost caps. Quotas should be checked separately yet integrated into execution policies.

## Revoking Permissions and Mid-Execution Policy Changes

Privileges can be revoked after a job is created or while a deployment runs.

### Revocation

When a user leaves a group or a token is revoked, new requests must be rejected. For running executions, policies must define whether to:
- Halt immediately.
- Block only subsequent actions.
- Finish the current step without committing.
- Enter an intervention-required state.
- Revoke active capabilities and credentials.

Behavior depends on action type. Halting mid-infrastructure-update can leave inconsistent state, requiring compensation or recovery policies.

### Short-Lived Credentials

Short-lived credentials shrink the exposure window of compromised rights. Narrow-scoped tokens with expirations limit blast radius. Runtimes can refresh tokens while policy still permits.

### Policy Versions

Every decision should record its policy version. When policies update, the system can invalidate decision caches and re-evaluate actions not yet started.

### Time-of-Check to Time-of-Use

TOCTOU occurs when permissions are checked at `T1` while resources or policies change before the action runs at `T2`.

Mitigations:
- Check close to time of use.
- Use immutable resource identities or digests.
- Use locks or compare-and-swap where needed.
- Bind decisions to resource versions.
- Re-check approvals and policies before commit.
- Limit decision validity durations.

## Policy Failures and Fail-Safe Behavior

Authorization can fail due to unavailable policy services, identity provider errors, missing context, or unresolvable resources.

### Fail Closed

For impactful actions, if permissions cannot be determined, deny or pause execution. Never permit deployments merely because the policy service timed out.

### Distinguishing Deny vs. Unavailable

Users need clear feedback:
- `DENIED`: policy evaluated and rejected.
- `INDETERMINATE`: could not evaluate due to error or missing data.
- `EXPIRED`: capability or approval expired.
- `REVOKED`: permission was revoked.
- `RESOURCE_MISMATCH`: actual resource differs from authorized resource.

Clear reason codes aid troubleshooting without leaking internal policy logic excessively.

### Retry Policies

Transient dependency outages can be retried, yet retries must never turn authorization failures into permits. After retry exhaustion, execution must halt in a safe state.

### Partial Execution

If a pipeline completes compile and tests yet publish is denied, the engine can retain artifacts for debugging or delete them per retention policy. Never continue privileged actions simply because earlier steps succeeded.

## Auditing and Observability for Execution Permissions

Audit records must answer who requested an action, which policy applied, and what happened.

A record might include:

~~~text
ExecutionAudit
  timestamp
  principal
  workloadIdentity
  pipelineId
  taskId
  action
  resource
  decision
  reasonCode
  policyVersion
  approvalReference
  capabilityReference
  executionId
  result
~~~

### Decision Audits vs. Action Audits

Decision audits log authorization outcomes even when actions are denied. Action audits log actual actions started, completed, failed, or cancelled.

Both records should link via execution ID or correlation ID.

### Audit Integrity

Audit logs must be protected against tampering or deletion by the audited principals. Use append-only storage, separate access controls, signed records, or ship logs to an independent governance system.

### Do Not Log Secrets

Audits must record secret references or masked resource IDs, never secret values. Command arguments and environments can contain tokens and require redaction before storage.

### Metrics

Useful metrics include:
- Authorization request count.
- Permit/deny/indeterminate counts.
- Decision latency.
- Policy evaluation errors.
- Capability issuance/revocation.
- Approval wait times.
- Expired approval count.
- Sandbox violations.
- Resource limit breaches.
- Deployment actions by environment.

Avoid putting raw user IDs, file paths, or secret names into metric labels if doing so spikes cardinality or leaks sensitive info.

## IDE and Language Server Integration

Language servers can help DSL authors understand permissions before running.

Useful features:
- Completion for action, resource, role, and policy names.
- Hover explanations of required permissions.
- Diagnostics when tasks request non-existent permissions.
- Warnings for overly broad capabilities.
- Warnings when tasks hold higher privileges than declared needs.
- Out-of-scope resource reference checks.
- Previews of execution plan authorization requirements.
- Highlighting missing approval gates.
- Go-to-definition for roles and policies.
- Find-references for permissions.
- Policy decision explanations restricted to authorized details.

### Static Permission Analysis

Compilers can infer the set of actions a pipeline might invoke and compare against permission manifests. They can warn when declared capabilities go unused by tasks.

However, static analysis cannot always anticipate actions invoked dynamically by plugins or scripts. Runtime enforcement remains mandatory.

### Do Not Mistake Diagnostics for Security Controls

An editor warning does not stop a user from calling an API or running a file via another CLI. IDEs aid early detection and ergonomics. Final enforcement belongs to policy engines and executors.

## Testing Permission Control Systems

Policies and enforcement must be tested both independently and in integration.

### Policy Unit Tests

Verify:
- Roles grant expected actions.
- Principals lacking roles are denied.
- Matching and non-matching resource scopes.
- True/false context conditions.
- Deny-overrides.
- Default deny.
- `Indeterminate` never becomes `Permit`.
- Role inheritance and cycle detection.
- Policy versions and expirations.

### Capability Tests

Verify capabilities:
- Contain only granted actions.
- Cannot access out-of-scope resources.
- Expire on schedule.
- Revocations take effect.
- Cannot self-escalate.
- Cannot cross task or tenant boundaries.
- Tokens never appear in logs.

### Executor Integration Tests

Run pipelines in test environments and confirm:
- Compile tasks succeed with source-read/output-write rights.
- Compile tasks cannot publish artifacts.
- Publish tasks are rejected when roles are missing.
- Production deploys are blocked without approval.
- Sandboxes block path traversal and unauthorized egress.
- Secrets reach only authorized tasks.
- Policy updates before an action take effect.
- Action audits record both successes and denials.

### Negative Testing

Attack scenarios requiring tests:
- Spoofing principals or tenants.
- Editing DSLs to add self-declared roles.
- Shadowing executables via `PATH`.
- Using symlinks to escape filesystem sandboxes.
- Passing shell metacharacters in arguments.
- Reading credentials from home directories.
- Using expired capabilities.
- Reusing approvals for different artifact digests.
- Replaying deploy requests.
- Calling APIs directly bypassing the IDE.

### Concurrency and Revocation Tests

Simulate:
- Revoking a role while a job is queued.
- Revoking a token between prepare and commit.
- Two concurrent deploys to the same target.
- Approvals expiring mid-rollout.
- Policy service disconnecting.
- Runners terminating mid-action.

Verify execution halts in a defined state without unauthorized side effects and leaves complete audit records.

### Policy Regression Tests

Every policy edit should run test suites for critical actions. Store policy fixtures and expected authorization decisions. Changes broadening privileges must undergo explicit review.

## Workflow for Designing Execution Permission Control for a DSL

An implementation sequence:

1. **Define the threat model:** protect repositories, artifacts, credentials, runners, registries, cloud accounts, and production environments.
2. **Define principals:** users, groups, service accounts, and workload identities.
3. **Standardize actions and resources:** use stable names, clear scopes, and avoid overly broad rights.
4. **Choose authorization models:** RBAC, ABAC, capabilities, or combinations.
5. **Specify policy semantics:** `ALLOW`, `DENY`, default deny, precedence, and indeterminate handling.
6. **Declare permissions in the DSL:** bind rights to tasks, plugins, resources, and deployment targets.
7. **Build static validation:** resolve policy references, check permissions, and spot unused capabilities.
8. **Build runtime enforcement:** verify before actions and before commits at servers/executors.
9. **Grant minimal capabilities:** scope by task, resource, and lifetime.
10. **Isolate execution:** filesystem, network, processes, CPU, memory, and temp storage.
11. **Protect secrets:** workload identities, short-lived tokens, isolated injection, and redaction.
12. **Design approval gates:** bind approvals to artifact/plan digests with separation of duties.
13. **Manage lifecycles:** expiration, revocation, policy versioning, and TOCTOU defenses.
14. **Log audits:** decisions, actions, approvals, identities, and outcomes.
15. **Test:** positive, negative, sandbox escapes, concurrency, revocation, and policy regression.
16. **Operate:** dashboards, alerts, periodic privilege reviews, and incident response runbooks.

Every task should expose a clear permission manifest: required actions, accessed resources, granted capabilities, secret references, network destinations, and resource limits. Manifests help reviewers assess impact before workflows run.

## Conclusion

Execution permission control in build and deployment DSLs determines which principal may perform which action on which resource and in which context. It must combine authentication, authorization policies, capabilities, sandboxing, approvals, and auditing. RBAC suits role-based rights; ABAC expresses contextual conditions; capabilities confine specific rights per task.

A secure execution engine checks permissions during planning and immediately before actions, applies default deny, fails closed on policy errors, restricts command/plugin privileges, isolates filesystems and networks, safeguards secrets, and binds approvals to exact artifacts or change sets. Permissions need expiration, revocation, and policy versioning to handle changes during active jobs.

IDEs and static analysis help authors spot missing or overly broad permissions, yet enforcement must reside at runtime and system trust boundaries. Auditing, observability, negative-path testing, and concurrency testing verify that pipelines execute only authorized actions. When permissions are explicitly modeled in the DSL and enforced consistently, build and deployment workflows become easier to govern, explain, and operate safely.
