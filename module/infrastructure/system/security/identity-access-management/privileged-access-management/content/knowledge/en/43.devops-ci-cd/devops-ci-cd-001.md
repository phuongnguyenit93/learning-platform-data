# Deploy Privilege: Controlling Deployment Privileges in DevOps and CI/CD

## 1. Lesson Objectives

A deployment pipeline can change running code, service configurations, and how an application accesses data. Therefore, the permission to deploy into sensitive environments must be treated as a form of privilege that requires PAM governance, even when the pipeline does not use an administrative account with a familiar name such as `root` or `Administrator`.

After this lesson, learners will be able to:

- Identify direct and indirect privileges held by a deployment pipeline.
- Separate build, deploy, and runtime identities to limit blast radius.
- Design deployment privileges by application, environment, operation, and time.
- Combine approvals, machine identities, short-lived credentials, and target-side checks.
- Determine the evidence to retain, how to revoke access, and how to handle a deployment failure or incident.

The scope of this lesson is privileged access management for deployment activities. Software testing processes, code review, and supply chain checks are referenced insofar as they determine whether a deployment request is eligible to receive privilege.

## 2. What Does Deploy Privilege Actually Allow?

**Deploy privilege is the ability to create or modify a running state within a defined scope.** That scope may be a service, a group of hosts, a namespace, or an environment. The operation may be launching a new version, changing configuration, adjusting replica counts, or restoring an approved version.

A statement like "the pipeline only has deploy permission" is not enough to assess risk. You must ask further: deploy what, to where, under which identity, which fields can be modified, and what privileges will the new state inherit?

For example, a pipeline may not have direct database read permission, yet it is allowed to replace the image of the payment service with an arbitrary image. The new image runs under a runtime identity that has permission to read payment data. In that case, the pipeline can indirectly introduce code into a position capable of reading data. Withholding direct database read permission from the deploy identity itself does not eliminate this indirect access path.

### 2.1. Distinguishing Permission Types

| Permission Type | Example Capabilities | Risks to Consider |
|---|---|---|
| Pipeline orchestration permission | Edit workflows, select runners, rerun jobs | Changing how or where credentials are used |
| Build permission | Fetch source, produce and push artifacts | Creating counterfeit artifacts or overwriting artifacts on a mutable reference |
| Deploy permission | Update the version of a service | Introducing new code or configuration into a sensitive environment |
| Platform administration permission | Modify roles, policies, cluster configuration, or OS settings | Self-escalating privileges and affecting multiple applications |
| Runtime permission | Application access to data and dependent services | Deployed code exercises these permissions once running |
| Evidence management permission | Modify or delete deployment logs | Concealing who deployed what and under which privilege |

These permissions may reside across multiple distinct systems. A PAM assessment must examine the entire chain rather than merely reading the role attached to the deploy account.

### 2.2. Deployment Privileges Are Often Broader Than Their Name Suggests

The following capabilities can turn a seemingly narrow deploy role into a very broad privilege:

- Arbitrarily choosing the account or identity under which a workload will run.
- Adding mounts containing secrets or changing configuration to exfiltrate data to another destination.
- Running arbitrary commands on target hosts under a high-privilege identity.
- Updating every service in an environment, even though the pipeline is responsible for only one application.
- Modifying authorization policies or pre-deployment verification mechanisms.
- Creating a background task that outlives the deployment execution.
- Modifying log collectors or disabling security checks.

Therefore, controlling deploy privilege must cover **the properties of the target state allowed to be created**, not just the API name or command invoked.

## 3. Permission Model: Who, What, Where, and Under What Conditions?

A deployment request should be described specifically enough for both the granting authority and the target system to verify together.

| Control Dimension | Example for a Valid Request |
|---|---|
| Subject | Deploy job identity of the `payment-api` application |
| Request source | Managed workflow running from a protected source |
| Resource | `payment-api` service in the production environment |
| Action | Update artifact to an approved digest |
| Field constraints | Preserve existing runtime identity and privileged execution settings |
| Conditions | Required checks passed, approval still valid |
| Time | Only within the short execution window of the deployment |
| Evidence | Bound to release, job, artifact, and authorization decision |

This model distinguishes between two statements:

> "The ci-admin account is allowed to administer production."

and:

> "The authenticated deploy job of payment-api may update specifically the payment-api service to the approved digest, within the allowed window, with privileged fields locked."

The second statement still needs to be enforced at the policy layer and at the target. Writing a neat description in documentation alone does not make the actual privilege narrower.

### 3.1. Effective Privilege Is Not Just the Pipeline's Role

When analyzing effective privilege, consider all of the following together:

1. Roles and policies of the deploy identity.
2. Ability to use credentials from the runner.
3. Configuration fields allowed to be modified.
4. Privileges that the new workload will inherit.
5. Secondary operations performed on the pipeline's behalf by a controller or deployment service.
6. Paths bypassing the process, such as directly using a legacy administrative credential.

A job with a restricted role can still pose high risk if it controls inputs to an intermediary service running with administrative privileges. The intermediary service must validate and constrain inputs on the server side; it cannot trust that the pipeline will always send valid parameters.

## 4. Separating Build, Deploy, and Runtime Identities

Identity separation ensures that an incident at one stage does not automatically open the entire privilege chain.

### 4.1. Build Identity

The build identity typically needs to read source code and dependencies, execute tests, produce artifacts, and push artifacts to a designated storage area. It does not inherently need to log in to production or retrieve production secrets.

The critical point is that build inputs may contain code that is not fully trusted. A change from an experimental branch might modify build scripts or test configurations. If that job can use deploy credentials, code executed during the test step can access privileges before any release approval takes place.

### 4.2. Deploy Identity

The deploy identity receives an identified artifact, checks preconditions, and performs a narrow set of operations on the target. It does not need permission to modify all repositories, rewrite build history, or administer the entire artifact storage system.

For sensitive environments, deploy identities should be distinct per application and environment. For example, `payment-staging-deployer` and `payment-production-deployer` are two principals with separate policies. Naming them differently is only meaningful when authentication bindings and actual permissions are also separated.

### 4.3. Runtime Identity

The runtime identity is used by the application after deployment. Runtime credentials should not be copied into the deploy job merely for convenience. When supported by the platform, the application obtains the required identity or secrets at runtime through a controlled mechanism.

Conversely, the deploy job should not be allowed to arbitrarily choose a runtime identity with higher privileges. Changing the runtime identity must be controlled separately or belong to an explicitly reviewed privileged change workflow.

### 4.4. Policy Administration Identity

Permission to modify grant policies, approval conditions, and trust configurations must be separated from regular deploy permission. If the same pipeline can both modify grant conditions and request privileges for itself, those conditions are no longer an independent control boundary.

For human operators, PAM can manage platform administrative sessions using named individual accounts, temporary privileges, and session recording. For pipelines, separate machine identities must be maintained for each task type, without using personal accounts or a shared administrative account as the default identity.

## 5. Trust Boundaries in a Deployment

A typical design includes the following components:

```mermaid
sequenceDiagram
    participant R as Code Repo & Workflow
    participant J as Deploy Job
    participant P as Privilege Controller
    participant T as Target System
    participant A as Evidence Store

    R->>J: Trigger job with defined context
    J->>P: Machine auth & request privilege per release
    P->>P: Verify source, artifact, scope, approval
    P-->>J: Issue temporary privilege or bound request token
    J->>T: Request update to exact resource
    T->>T: Verify identity, permission, and allowed state
    T-->>J: Operation result
    P->>A: Grant or deny decision
    T->>A: Actual change and outcome
    J->>P: End or terminate execution session
```

"Privilege controller" is an architectural role. Depending on the system, this role may be fulfilled by a credential issuance service, a federation mechanism, a vault, a deployment controller, or multiple collaborating components.

There are two common enforcement patterns:

- **Issuing temporary credentials to the job:** the job calls the target directly. Credentials must be scoped and the job execution environment protected.
- **Executing through an orchestrator:** the job submits a structured request; the orchestrator uses its own identity to deploy. Actions and parameters must be restricted at the orchestrator, while avoiding turning it into a service that executes arbitrary administrative commands.

The second approach can reduce exposing privileged credentials to the runner, but it is not automatically safer if the orchestrator accepts arbitrary scripts from the pipeline.

## 6. From Long-Lived Credentials to Time-Bounded Privileges

### 6.1. The Problem with Long-Lived Credentials

A static password, private key, or administrative token stored in CI/CD configuration can outlive the needs of a single job. If exfiltrated, it can continue operating after the pipeline finishes.

A vault helps control credential storage, retrieval, and rotation. However, merely moving a long-lived administrative credential from an environment variable into a vault does not by itself solve overly broad privileges. You must examine who can retrieve the secret, when it can be retrieved, where it can be used, and when it actually ceases to be valid.

### 6.2. Machine Authentication with Trusted Context

When using federated identity, the job presents evidence issued by a trusted identity provider. The granting authority must verify details such as issuer, audience, expiration, and attributes identifying the job's origin.

Values governing privilege grants must come from verified evidence or server-side lookups. Do not treat a variable like `ENVIRONMENT=production` self-reported by the job as proof that the job is allowed to deploy to production.

Trust conditions must be narrow enough not to merely state "comes from the CI system." They must accurately distinguish the organization or repository, workflow or run configuration, event type, and permitted environment. Support for specific claims and verification mechanisms depends on the platform used.

An identity token proving who the subject is does not equate to deploy permission. The granting authority must still make an authorization decision for the specific resource and action.

### 6.3. JIT and Scope-Limited Operations

In this context:

- **Just-in-Time (JIT):** open privileges only when there is a valid need and close them after the necessary window.
- **On-demand operation scoping:** allow only the actions required for the deployment, with controlled resource scope and parameters.

A job only receives privileges after required preconditions are met. Do not provision production credentials at the beginning of a job and then wait for human approval in a later step.

The privilege window should cover a reasonable execution time, with a maximum cap and a revalidation mechanism if renewal is needed. Any numbers such as ten or twenty minutes must be chosen based on actual deployment duration and revocation capability; they are not universal safety thresholds applicable to every system.

### 6.4. TTL Does Not Equal Immediate Revocation

An expired credential can prevent new requests, but it does not guarantee termination of all open connections, queued tasks, or created workloads. A deployment that has already written malicious code into the environment is also not "undone" when the token expires.

Three actions must be separated:

1. Prevent issuing new privileges to the suspected subject.
2. Invalidate existing credentials or sessions according to platform capabilities.
3. Inspect and remediate changes already performed using that privilege.

If the platform does not support instant revocation, the design must document this limitation. The risk window can be reduced via short lifetimes, restricted access paths, checks at the orchestrator, and task termination mechanisms at the target.

## 7. Binding Privileges to the Exact Artifact and Approval

Approving a release must be bound to a stably identifiable deployment object. A mutable label like `latest`, a branch name, or a rewritable version name is insufficient to prove that the executed artifact is the approved artifact.

### 7.1. Minimum Information Set to Bind

A deployment request should link at minimum:

- Application and environment identifiers.
- Associated source revision.
- Build identifier or artifact provenance.
- Digest or equivalent immutable identifier of the artifact.
- Digest of the deployment configuration if configuration determines target state.
- Relevant workflow or policy version.
- Approver or approval mechanism and scope of approval.
- Executing job, privilege-receiving identity, and validity window.

If approval is bound only to an image digest, yet the job is allowed to change secret mounts, runtime identity, or data destinations, the final state may still differ substantially from what the approver understood. Approval scope must cover security-significant inputs.

### 7.2. Revalidation at Time of Use

A release may be approved at 09:00 and executed at 11:00. In the meantime, the artifact, configuration, policy, or environment state may have changed.

Immediately before granting or using privilege, verify that conditions still hold. If changes affect the approved scope, the request must be re-evaluated or re-approved according to policy. Do not use a past approval as a ticket for every subsequent version.

### 7.3. Provenance and Signatures Do Not Replace Authorization

Provenance information or signatures help verify which source built an artifact and whether it has been altered under the established trust model. They do not by themselves prove that the artifact is bug-free, free of malicious code, or authorized to deploy to production.

A valid artifact from an experimental build may still be disallowed from production. Artifact verification must be combined with policies governing release origin, application, environment, and release conditions.

## 8. Policy Example Expressing Control Intent

The following example expresses intent in pseudocode YAML. This is not a configuration that can be loaded directly into a PAM, CI/CD, or cloud platform product.

```yaml
# PSEUDOCODE — illustrative schema for policy analysis
deploymentGrant:
  subject:
    application: payment-api
    jobType: approved-deploy
    trustedSource: protected-release-workflow

  resource:
    environment: production
    service: payment-api

  permittedChange:
    action: update-artifact
    artifactDigest: "<digest bound to approved release>"
    configurationDigest: "<approved configuration digest>"
    preserve:
      - runtimeIdentity
      - privilegedExecutionSettings
      - secretBindings

  preconditions:
    - verifiedJobIdentity
    - approvedReleaseStillValid
    - requiredChecksPassed
    - artifactAndConfigurationUnchanged
    - targetWithinApprovedScope

  lifetime:
    issueAfterApproval: true
    maximumDuration: "<operationally defined limit>"
    extensionRequiresRevalidation: true

  prohibited:
    - manageAuthorizationPolicies
    - chooseArbitraryRuntimeIdentity
    - executeArbitraryAdministrativeCommands
    - modifyOtherApplications
    - disableAuditCollection
```

When translating this intent to a real system, determine where each condition is enforced. Some conditions live in the identity trust policy, some in the deployment controller, and some require configuration controls at the target.

If a platform can only restrict the service name without restricting configuration fields, do not claim the entire policy has been implemented. Add appropriate control layers or document that actual privileges remain broader than designed.

A parameter `service=payment-api` in a script is merely input data. The security boundary lies in the receiving side verifying that this identity is only allowed to affect `payment-api`, even if the script is modified or bypassed.

## 9. Designing a Controlled Deployment Flow

### Step 1 — Prepare Release Without Production Privileges

Build and testing produce the artifact along with required evidence. Jobs processing untrusted code have no path to obtain production credentials.

The artifact and configuration are stably identified so downstream steps refer to the same deployment object. Do not arbitrarily rebuild after approval and treat the new artifact as the old object.

### Step 2 — Evaluate and Approve the Request

The system gathers the application, environment, artifact, configuration, and scope of change. Approvers have sufficient information to recognize what will be changed.

For sensitive production environments, policy may require that the initiator cannot self-approve. Controls must also cover permissions to modify approval rules, approver groups, and bypass mechanisms—not merely displaying an approve button in the UI.

### Step 3 — Authenticate the Executing Job

The deploy job is launched in a controlled execution environment. The granting authority verifies machine identity evidence and source context against established trust.

If the job is rerun, determine whether it is a new execution or a valid continuation. Do not assume by default that every rerun may reuse the previous run's privileges.

### Step 4 — Grant Exact Required Privilege

The granting authority re-checks preconditions and issues time-bounded privilege for the specific scope. The authorization decision is bound to a request identifier and recorded in the evidence store.

If identity or required conditions cannot be verified, the request does not receive privilege. Emergency procedures must be a separately designed flow rather than automatically skipping checks when a control component fails.

### Step 5 — Execute at the Target

The target or orchestrator verifies identity, action, resource, and constraints on the new state. An out-of-scope request is rejected even if the job holds a valid credential.

During version transition, the system tracks results by release and target. If deploying multiple components, you must know which parts have already changed before deciding to continue, halt, or recover.

### Step 6 — Terminate Privilege and Reconcile Outcome

Upon completion, the job closes its session and returns or closes the lease if supported by the mechanism. The process must also handle failure paths, timeouts, job cancellations, and lost connections, rather than cleaning up credentials only on the success branch.

The system reconciles the request outcome against the actual state at the target. "Job exited successfully" and "production is running the exact approved artifact" are two related but distinct pieces of evidence.

## 10. Protecting Runners and Bypass Paths

Narrow, short-lived credentials can still be abused while valid. Therefore, the environment in which privileges are used is part of the PAM scope.

### 10.1. Isolating Privileged Jobs

Deploy runners should not share an uncontrolled execution environment with jobs running arbitrary code. Separation of filesystem, processes, cache, network, and access to metadata or identity issuance services must be examined.

Ephemeral single-use runners reduce persistent state between jobs, but do not guarantee isolation if the host or orchestration layer is already compromised. Deleting the workspace is also not equivalent to removing all traces on a shared machine.

### 10.2. Restricting Credential Exposure in Processes

If a job must receive credentials, inject them only into the exact step that needs them and do not write them to artifacts, caches, or debug reports. Do not print all environment variables to diagnose a privileged job.

Masking secrets in logs is a leakage-reduction layer, not an authorization boundary. It does not prevent a process that already holds a secret from using it or exfiltrating it in another form.

Do not assume a script will always execute its final cleanup block. Runners can be terminated abruptly. Credential expiration and revocation mechanisms must exist at the granting authority or target, independent of the script's cooperation.

### 10.3. Protecting Orchestration Configuration

An identity that can only edit workflows can still become very powerful if that workflow is permitted to receive production privileges. Changes to workflows, execution dependencies, runner configurations, and trust policies must be governed as changes on a privileged access path.

A condition like "run only from protected branches" must be paired with protection of the actual configuration used by the job. If a job from a protected branch fetches the latest script from an uncontrolled writable source, the trust boundary has extended to that source.

### 10.4. Inventorying Alternative Access Paths

A well-controlled deployment controller provides little protection if legacy administrative keys allow pipelines to connect directly to hosts. Inventory fallback credentials, legacy service accounts, SSH keys, and permissions assigned directly outside the new policy.

An emergency administrative path may still be needed, but it must have an owner, activation conditions, time limits, usage evidence, and post-event review.

## 11. Normal Deploy, Rollback, and Break-Glass

Rollback is a change to production state. It requires controlled privileges similar to deployment, even though its goal is service restoration.

| Scenario | Privilege to Be Defined | Additional Checks Required |
|---|---|---|
| Deploy new version | Update specific application to approved release | Artifact, configuration, release conditions |
| Planned rollback | Revert to a permitted version | Compatibility and current data state |
| Retry after partial failure | Re-execute within verified request scope | Already-changed parts, avoiding unintended repeated side effects |
| Break-glass | Emergency privilege with separate scope and lifetime | Justification, accountable owner, evidence, post-incident review |

### 11.1. Rollback Does Not Always Reverse Everything

Reverting an image to a previous version does not automatically reverse data migrations, schema changes, rotated secrets, or external system side effects. Before granting rollback privilege, understand which operations can be restored and which require separate compensating actions.

Do not use rollback as a rationale to grant full administrative privileges to the pipeline. If sensitive database operations are needed, separate privileges and procedures should exist with corresponding principals and evidence.

### 11.2. Retry Must Distinguish Job Identity and Change Intent

A retry job may receive a new job ID while targeting the same release. The system must correlate the two executions while re-checking authorization conditions. A stable request identifier and appropriate idempotency mechanism can help handle already-executed operations, but do not replace target state verification.

Do not reuse an old credential simply because the pipeline indicates "this is a retry." The granting authority must decide whether the new execution is eligible to receive privilege.

### 11.3. Break-Glass Still Requires Traceability

When normal mechanisms fail, the emergency flow must clearly specify who is authorized to activate it, authentication method, resources and actions unlocked, time limits, and where evidence is stored.

After the event, close privileges, handle used credentials, verify actual changes, and review why the emergency path was needed. A shared account that exists permanently and cannot be attributed to an individual is not an adequate break-glass design.

## 12. Audit Evidence and Monitoring Deploy Privileges

The goal of evidence is to reconstruct the chain: **who or which job requested privilege, what basis was accepted, what privilege was granted, and how the target actually changed**.

An illustrative record may contain:

```yaml
# PSEUDOCODE — audit data, contains no credentials
deploymentEvent:
  requestId: DEPLOY-EXAMPLE-042
  releaseId: payment-release-example
  application: payment-api
  environment: production
  sourceRevision: "<verified revision>"
  artifactDigest: "<artifact digest>"
  configurationDigest: "<configuration digest>"
  pipelineRunId: "<run>"
  deployJobId: "<job>"
  initiatorIdentity: "<initiating principal>"
  executionIdentity: "<executing machine identity>"
  approvalDecisionId: "<approval decision>"
  grantDecisionId: "<grant decision>"
  privilegeLeaseId: "<lease identifier if applicable>"
  policyVersion: "<policy version>"
  targetResource: payment-api
  action: update-artifact
  outcome: succeeded
  observedArtifactDigest: "<digest observed at target>"
```

Actual records also need timestamps, originating sources, and details suitable for investigation. Do not store tokens, passwords, private keys, or full secret contents in logs. A lease or credential identifier in logs must be a safe reference, not a value usable for authentication.

Evidence from the job must be reconciled with granting authority logs and target-side logs. If a runner has been compromised, relying solely on a "deploy successful" line self-generated by the runner is not trustworthy.

Regular deploy identities should not have permission to modify or delete the evidence store. Log transport, read permissions for sensitive logs, and retention policies must also be managed according to organizational requirements.

### 12.1. Indicators Warranting Investigation

- Production requests originating from a job source outside established trust.
- The same lease appearing across multiple execution sources inconsistent with the design.
- A job requesting privileges for application A but invoking resources of application B.
- Changing runtime identity or privileged settings in a release approved only for an artifact update.
- Successful deployment at the target with no corresponding authorization grant decision found.
- Unusual numbers of renewal requests or credentials still being used after job cancellation.
- Artifact observed at the target differing from the approved object.

Each signal must be interpreted in operational context. For instance, a different network source might be valid orchestrator behavior, yet must still be explainable and correlated with the execution identity.

## 13. Practical Scenario: Payment Pipeline

### 13.1. Initial Design

A team uses the account `ci-production-admin` across multiple pipelines. Credentials are stored in CI/CD configuration. Both build jobs and deploy jobs can access them. The deploy job accepts parameters for application name, environment, and image tag.

The operations team adds an approve step before running the deploy script. However, the credential is already present in the job environment before the approve step. The script can select the runtime account and modify service configuration. That account can also delete deploy logs.

The main weaknesses are:

1. Code running during build has a path to access production credentials.
2. A shared credential makes attribution and blast-radius containment difficult.
3. Approval does not prevent credentials from being used outside the script once retrieved.
4. Mutable image tags and self-declared parameters do not strongly bind to the approved object.
5. Permission to choose runtime and delete logs allows impact escalation and concealment.

### 13.2. Redesign Within PAM Scope

The team separates build from deploy and removes production privileges from the build identity. Artifacts are identified by digest; deployment configurations carry an identifier bound to the release.

The production deploy identity for `payment-api` is granted privilege only after verifying the job and release conditions. Permissions apply solely to the `payment-api` service. A control layer at the target prevents modifying runtime identity, secret bindings, and privileged attributes outside the allowed scope.

Approval binds to the specific artifact, configuration, environment, and request. Modifying these inputs can invalidate the request and require re-evaluation. Credentials or leases are time-bounded; canceling the job triggers a privilege closure process within platform capabilities.

Grant logs and target changes go to a store where the deploy identity cannot modify or delete records. The operations team retains a separate break-glass path for incidents, using individual identities and post-incident review.

### 13.3. Residual Risk

The design above does not guarantee that approved code is always safe. If a malicious artifact passes checks and gets approved, it can still run under the application's runtime privileges.

Therefore, PAM scope must integrate with release controls and runtime permissions. Runtime constraints, artifact evaluation, and post-deployment monitoring together help limit impact. Do not equate "privilege was properly authorized" with "all behavior of the new version is safe."

## 14. Self-Check Exercises

### Exercise 1 — Pipeline Only Allowed to Edit Deployment

A role has no permission to read secrets, yet is allowed to edit all fields of a deployment. Workloads are permitted to mount secrets used by the application.

**Question:** Can we conclude that the pipeline cannot access secrets?

**Answer Hint:** No. The ability to modify a workload's code or configuration can create an indirect path to secrets. You must inspect editable fields, runtime identity, mount mechanisms, and target-state controls. Blocking direct secret-read APIs addresses only one access path.

### Exercise 2 — Token Expires After Ten Minutes

A job creates a background task using a temporary token and is canceled at minute three. The token expires at minute ten.

**Question:** Is the background task guaranteed to stop at minute ten?

**Answer Hint:** No. Token expiration primarily governs credential usage under the platform's authentication mechanism; an already-created task has its own lifecycle. Cancellation procedures must inspect tasks at the target, remaining privileges or sessions, and changes already made.

### Exercise 3 — Artifact Approved via Tag

An operator approves `payment:v7`. Afterward, the same tag is updated to point to a different digest before deployment. The pipeline still uses that tag name.

**Question:** What binding point is missing?

**Answer Hint:** Approval is not bound to an immutable artifact identifier and is not re-verified at time of use. You must pin the approved digest, verify the exact executed object, and record the digest observed at the target. If configuration also changes, configuration must be controlled as well.

### Exercise 4 — Broker Executes Commands on Behalf of Pipeline

The pipeline does not receive production secrets. It sends an arbitrary command string to a broker that holds administrative privileges.

**Question:** Is keeping secrets inside the broker sufficient to restrict deploy privilege?

**Answer Hint:** Not yet. The broker is exposing administrative capabilities through unconstrained input. It must authenticate the caller and validate actions, resources, parameters, and desired state on the server side. Keeping secrets off the runner is a useful property, but it does not replace authorization.

## 15. Deploy Privilege Design Checklist

Before considering a deployment flow controlled, you should be able to answer the following questions:

- Which identities initiate, approve, authorize, and execute the deployment?
- Do build jobs or untrusted code have any path to obtain production privileges?
- Which exact application, environment, and actions is deploy privilege limited to?
- Can the pipeline change runtime identity, attach secrets, or enable privileged execution?
- How is approval bound to a specific artifact, configuration, and scope of change?
- How are conditions verified at the granting authority and at the target?
- When is privilege opened, when does it expire, and how is it revoked?
- When a job is canceled, how are existing privileges and target tasks handled?
- Do retry, rollback, and break-glass have separate privilege scopes and evidence?
- Are there legacy administrative paths that allow bypassing the entire process?
- Can release, job, authorization decision, and actual target state be reconciled?
- Can the deploy identity modify policies or delete its own evidence?

Deploy privilege is well managed when a deployment request receives only the exact capability needed for the exact target, for the appropriate duration, and all changes are traceable. Role names, approve buttons, or secret storage locations are only parts of that mechanism; the ultimate boundary must lie in the actual privileges granted and the states the target system permits to be created.
