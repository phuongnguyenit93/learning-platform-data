# Distinguishing Requester, Approver, and Execution Identity

In a CI/CD pipeline, the question "who ran this build?" often has multiple answers. One person may submit a change request, another person may approve promoting the change into production, while a service account or workload identity is the actual identity used to call APIs, read secrets, write artifacts, or deploy the application.

These three roles must be identified and controlled separately. If logs only record the name of the person who clicked the Run button, operations teams will not know which permissions the job used. If an approval is not bound to a specific commit and artifact, that decision could be reused for a different build. If jobs share an administrative token, determining who performed an action and limiting damage when a runner is compromised becomes very difficult.

Within the scope of securing the entire pipeline—from source code and workflow definitions to runners, dependencies, secrets, and release artifacts—it is essential to clearly distinguish the **requester**, the **approver**, and the **execution identity**. Each role represents a different type of accountability and a different trust boundary.

## Learning Objectives

After this lesson, learners can:

- Identify who initiated a change or pipeline run request, who authorized the change to pass a control gate, and which principal actually executed commands inside the job.
- Distinguish user identities on the source code management platform from the identities of runners, jobs, service accounts, or workload identities.
- Design approvals bound to the exact commit, artifact, and target environment.
- Grant least privilege per job, verify artifact provenance, and preserve audit evidence sufficient to trace a deployment.

## 1. Three Roles Answer Three Different Questions

### Requester: Who Requested the Change or Triggered the Process?

The requester is the principal that initiates a request for the pipeline to process. Depending on the workflow, this may be:

- The person who opened a pull request or merge request.
- The person requesting a version release or deployment to an environment.
- The person manually triggering a pipeline and supplying input parameters.
- A dependency update bot, release bot, or automated system submitting a request.

The requester indicates **where the request originated**. This role does not automatically prove that the source code is safe, the workflow is trustworthy, or the request is authorized for deployment. Someone permitted to open a pull request can still propose malicious code, alter a workflow to steal secrets, or pass parameters affecting the deployment environment. Bots must also be authenticated and restricted as distinct principals.

Do not collapse the following fields into a single "author" concept:

- **Commit author** is metadata inside a commit. The name and email in a commit can be self-declared by whoever created the commit; these fields alone do not prove an authenticated identity.
- **Change submitter** is the account that created the pull request or equivalent request on the source control platform.
- **Run triggerer** is the account or automation that created the pipeline run. This can differ from the change submitter, such as a schedule or a bot re-running the workflow.
- **Release requester** is the principal requesting that a specific version move to the release stage.

When recording the requester, store the platform-authenticated principal, trigger event type, repository, branch or tag, immutable commit ID, and related request ID. Do not rely on a display name string or commit email as sole evidence.

### Approver: Who Authorized a Specific Action to Occur?

The approver is the principal making the decision to allow a change or action to cross a control gate. The decision may come from:

- Code reviewers approving a merge according to repository policy.
- An environment owner or authorized person permitting production deployment.
- Operations or security teams confirming a time-bound exception.
- An automated policy engine evaluating evidence and returning an allow or deny decision.

Approvals must have **explicit scope**. A code review does not implicitly equate to authorization for production deployment. A release approver must know which artifact they are authorizing, which commit produced it, which environment it targets, and which checks it passed.

An auditable approval record should contain the approving principal, decision, timestamp, reason or applied policy, approved target object, and target environment. The object should be identified by commit SHA or artifact digest rather than mutable branch or tag names. If source code, workflow, critical parameters, or artifact digest changes after approval, the system must re-evaluate and require a new approval per policy.

Approvers should be independent from requesters for high-risk changes. Controls can include mandatory CODEOWNERS reviews, no self-approval rules, two-person approval for production, or approval by designated owning groups. The level of separation should match system impact, and any exceptions must include justification, an accountable owner, and an audit trail.

If a decision is made automatically, record the **identity of the policy engine**, policy version, evaluated inputs, and outcome. Do not record an automated decision as though a human reviewed and approved it.

### Execution Identity: Which Principal Uses Privileges to Perform the Work?

The execution identity is the principal used by a CI/CD job or process when accessing resources. This is the identity that appears in authentication requests to registries, cloud APIs, secret management systems, deployment hosts, or internal services.

This identity is typically a service account, service principal, role federated via workload identity, or short-lived token issued by an identity provider. It does not necessarily match the person who clicked the button to run the pipeline. When a human triggers a workflow, the runner should not implicitly inherit all of that person's permissions; the job must be given a dedicated machine identity with permissions scoped to the task.

One must also distinguish the **runner machine identity** from the **job workload identity**. The runner machine may need permission to register or pick up jobs from the CI system, whereas a build job only needs to read source code and push artifacts to a specific repository. A deploy job may need permission to deploy one service to a given environment. If both share one administrative account, a compromised script in the build step can seize deployment privileges.

Execution identity design principles:

- Issue distinct identities per job type and environment; separate at least build, test, artifact signing, and deploy where risk boundaries require.
- Use short-lived tokens or workload identity federation when supported by the platform. Constrain issuer, audience, repository, ref, workflow, environment, and required claims before granting privileges.
- Grant the exact permissions and exact resources the job requires. For instance, a build job can write to a dedicated artifact area without permission to modify production configs; a deploy job only deploys verified artifacts to its assigned service.
- Enable token acquisition or secret access only on jobs that require them. Do not pass credentials via global environment variables or expose them to every step if only one step needs them.
- Prefer ephemeral, isolated runners destroyed after each job. Restrict shared runners between untrusted code and high-privilege workloads; control caches, workspaces, and intermediate artifacts to prevent leakage or data poisoning.
- Track the actual principal in target system logs. A job name or runner name does not substitute for the identity authenticated by the API.

## 2. Placing the Three Roles in the CI/CD Flow

A typical release flow can be represented as follows:

```mermaid
flowchart LR
    P[Requester] --> S[Change or release request]
    S --> B[Build and test job]
    IB[Build execution identity] --> B
    B --> A[Artifact and provenance]
    A --> G[Release approval gate]
    AP[Approver] --> G
    G --> D[Deployment job]
    ID[Deploy execution identity] --> D
    D --> E[Target environment]
```

The diagram shows that the three roles are not interchangeable. The requester supplies the workflow input. The approver authorizes a specific transition after reviewing evidence. The execution identity exercises technical privileges to build artifacts or modify environments. In practice, there can be multiple requesters, multiple approval gates, and multiple jobs with distinct identities.

| Stage | Requester or initiator | Approver | Execution identity | Evidence to retain |
|---|---|---|---|---|
| Change submission | Pull request creator or bot | Reviewer per repository rules | Platform account receiving and processing the event | Authenticated principal, commit SHA, change request, reviews, and branch protection status |
| Build and testing | Merge event or triggered run | Policy gate checking build conditions; not every build requires human approval | Build job workload identity | Workflow revision, runner image, dependencies, test logs, artifact digest, and provenance |
| Release | Human or automation requesting release of a specific digest | Authorized person or policy engine | Identity of verification/approval service if any | Digest, provenance verification result, security gate results, environment, and approval decision |
| Deployment | Approved release request | Environment gate confirming valid approval | Deploy job workload identity | Deploy principal, deployed digest, environment, timestamp, outcome, and run ID |

Not every row in the table requires a manual human approver. What is essential is defining which gates require a decision, which person or component holds authority to make that decision, and what evidence proves the conditions were satisfied.

## 3. Trust Boundaries That Must Be Protected

### From Contributor to Source Code and Workflow

Both source code and workflow files can influence pipeline behavior. A pull request can alter build scripts, invoked actions, token permissions, dependency download steps, or secret handling. Therefore, every workflow triggered from an untrusted branch must not be assumed controlled merely because it runs inside the main repository.

For changes from forks or untrusted sources, restrict tokens to necessary read permissions, withhold sensitive secrets, and prevent the job from obtaining deployment privileges. Separate untrusted code checking flows from release flows. Parameters supplied by the requester must also be treated as untrusted data; do not interpolate them directly into shell commands, paths, or privileged queries.

### From Control Plane to Runner

The control plane decides which workflows, jobs, runners, and credentials are used. Modification permissions for workflows, runner configs, reusable workflows, and permission policies must be protected. Pin actions or reusable workflows by immutable reference wherever possible; restrict who can edit sensitive configs; require reviews for changes that elevate privileges or alter execution sources.

The runner is where code and scripts actually execute. If runners are long-lived or shared across workloads with different trust levels, a malicious job can leave behind processes, files, credentials, or cache data for subsequent jobs. Using ephemeral runners, isolating workspaces, managing caches along trust boundaries, and revoking credentials after the job reduces this risk.

### From Job to Secrets and External Systems

All access to secrets, registries, and cloud APIs must be bound to a specific execution identity. The fact that a person has production access does not mean every workflow triggered by that person may use production privileges. The identity issuer must verify workload attributes and issue tokens only to the right job, repository, protected ref, or environment.

Do not store long-lived credentials in source code, logs, or artifacts. If static secrets are unavoidable due to platform constraints, restrict their scope, lifetime, rotation capability, and exposure locations; provide secrets only to the step that needs them. Log masking is a supporting measure, not a replacement for preventing untrusted jobs from receiving secrets.

### From Artifact to Release Environment

Artifacts need an immutable identifier, typically a content digest. Tag names such as `latest`, `stable`, or `release` can be moved and are insufficient to prove that the approved artifact is the one being deployed.

Provenance or attestation should bind the artifact digest to source code, commit, builder, workflow revision, inputs, and key dependencies. Before deployment, the release gate must verify signatures or trusted issuer origin, check provenance against policy, and confirm the digest matches the approved object. Approval does not replace provenance verification; valid provenance likewise does not replace authorization to deploy into a sensitive environment.

## 4. Designing Controls for Each Role

| Role | Required controls | Verification questions |
|---|---|---|
| Requester | Account or bot authentication; branch protection; required reviews; trigger source and parameter controls; restricted permissions for workflows running untrusted code | Who submitted the request? Which commit is it bound to? Which workflows or inputs can the requester modify? |
| Approver | Risk-based separation of duties; scoped approvals; binding to commit/digest and environment; re-approval when the target changes; stored decisions and policies | Who authorized the action? What evidence did they review? Does the decision still apply to this exact artifact and environment? |
| Execution identity | Per-job dedicated identities; short-lived tokens; least privilege; claim constraints; build/deploy separation; isolated runners; logs from target systems | Which principal is the job authenticating as? Which resources does the token allow accessing? Does that privilege expire after the job? |

Cross-cutting principles:

1. **Separate initiation, decision, and execution permissions.** A requester does not gain deployment rights just because they can trigger a pipeline. A job with deploy rights does not gain permission to alter approval policies.
2. **Bind decisions to immutable objects.** Approvals should reference commit SHA, artifact digest, and target environment. Avoid approving only a branch or tag that can later change.
3. **Grant permissions per job.** Jobs that read source, build artifacts, sign artifacts, and deploy may require different privileges. Grant write or token acquisition permissions only when genuinely needed.
4. **Verify before trusting.** Check artifact provenance, workflow version, dependencies, and security gate results before moving an artifact across the release boundary.
5. **Record the identity authenticated by the target system.** Pipeline logs must correlate with registry, cloud, and target environment logs to trace the principal that performed the action.

## 5. Example: Taking a Pull Request to Production

Suppose an engineer opens a pull request modifying a payment service. A bot may also act as the requester in the case of a dependency update. The control flow should proceed as follows:

1. **Record the request.** The source control platform authenticates the account submitting the pull request and records the commit ID. The pipeline records submitter, run triggerer, repository, ref, and commit SHA. Commit author details are stored as separate metadata, not used in place of the authenticated principal.
2. **Review the change.** Designated reviewers inspect the code and workflow changes. Branch protection rules require independent reviews and necessary security gates. Pull request check jobs run with least privilege, receive no production secrets, and have no deploy tokens.
3. **Build from the accepted revision.** Once merged, the build job uses a dedicated workload identity. This identity only has permission to read necessary source and write artifacts to a designated repository. The runner builds the artifact, computes its digest, and emits provenance bound to the commit, workflow, and builder.
4. **Request release authorization.** The release requester selects a specific digest. The release gate checks signatures, provenance, scan results, and security gates. An authorized approver inspects the exact digest, commit, and production environment and issues a decision. The system stores the approving principal, timestamp, and decision scope.
5. **Deploy.** Only after the gate confirms a valid decision does the deploy job receive a workload identity permitted to deploy the payment service to production. The job fetches the artifact by the approved digest, re-verifies the digest, and logs the deployment outcome.
6. **Audit reconciliation.** During an investigation, the security team can trace requester, approver, build identity, deploy identity, commit, workflow revision, artifact digest, and target environment. If the requested digest differs from the approved digest, the process must halt and require re-evaluation.

In this example, one engineer may be both commit author and pull request submitter, yet still not be the identity of the build or deploy job. A reviewer may approve a merge without having authority to approve production. A policy engine may automatically allow a check step, but that decision must be recorded under its own identity and policy version.

## 6. Implementation Patterns Prone to Vulnerabilities

| Practice | Risk | Control |
|---|---|---|
| Logging only "pipeline run by account A" | Unclear which credentials the job used or which principal called the target system | Log initiator and workload principal separately; reconcile with target system logs |
| Using one admin token for all jobs | A compromised build step or dependency can seize deploy rights and modify sensitive resources | Separate identities per job and environment; constrain token scope, lifetime, and audience |
| Approving `main` branch or `release` tag without locking digest | The target content pointed to can change after approval | Approve specific commit/digest and re-verify before deploy |
| Allowing untrusted pull requests to access secrets | Externally proposed code can exfiltrate secrets | Run checks in a sandbox, use read-only tokens, and withhold sensitive secrets |
| Treating code reviewers as approvers for every deployment | Code review rights may exceed production operational authority | Separate approvals for merge, release, and per-environment deploy |
| Using long-lived runners for both untrusted and production jobs | Data, processes, or credentials may persist and be exploited by later jobs | Use ephemeral runners, isolate workloads, and partition caches |
| Recording approval without recording reviewed evidence | Impossible to determine which revision or artifact the decision applied to | Bind approvals to commit, digest, security gates, environment, and policy version |

## 7. Minimum Audit Evidence

To reconstruct a release, store and link the following groups of information:

- **Request:** authenticated principal, trigger type, repository, ref, commit SHA, pull request or release request ID, initiation timestamp.
- **Approval:** principal or policy engine, decision, timestamp, scope, target environment, approved commit/digest, policy version, and evaluated evidence.
- **Execution:** workload principal, token issuer and audience where applicable, job/run ID, workflow revision, runner image, granted permissions, start and end times.
- **Artifact:** digest, signature, provenance/attestation, builder identity, code source, key dependencies, and verification results.
- **Deployment:** deploy principal, actual digest, environment, target service, timestamp, outcome, change ID, and rollback actions if any.

Logs must be protected from alteration by the job being audited. Ship logs and critical events to a centralized system with dedicated write permissions, access controls, and appropriate retention. Use run ID or correlation ID to link events across the CI platform, identity provider, artifact registry, and target environment. Do not log raw secret or token values.

## 8. Pre-Release Self-Check

- [ ] Can the principal who proposed or triggered the change be identified and distinguished from the commit author?
- [ ] Can it be identified who or which policy engine approved, what was approved, and for which environment?
- [ ] Are approvals bound to an immutable commit or digest, with object changes triggering re-evaluation?
- [ ] Does each job use an execution identity with least privilege, without build and deploy sharing admin credentials?
- [ ] Are jobs processing untrusted code prevented from reading secrets or acquiring deployment rights?
- [ ] Are runners, caches, and intermediate artifacts isolated by trust level?
- [ ] Are artifacts identified by digest with provenance verified before release?
- [ ] Do logs capture all three roles plus build and deployment evidence, and can they be reconciled with target systems?

A secure pipeline must answer three independent questions: **who requested**, **who authorized**, and **which principal executed**. When all three answers are bound to the same revision, artifact, and environment, the organization can enforce least privilege, verify build provenance, enforce security gates, and reliably audit deployment activity.
