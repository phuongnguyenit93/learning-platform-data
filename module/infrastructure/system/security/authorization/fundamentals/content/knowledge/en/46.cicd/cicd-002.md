# Deployment Authorization — Controlling Deployment Permissions in CI/CD

## Learning Objectives

After this lesson, you will be able to:

- Explain **deployment authorization** and distinguish permissions to **write code, run pipelines, approve, release, and rollback** from **runtime application access permissions**.
- Model deployment requests using **subject – action – resource – context**, combining RBAC, ABAC, environment scope, service, tenant, and artifact version.
- Design layered controls across **source control, CI, CD, credential brokers, and deployment targets** following *least privilege* and *deny by default*.
- Use approvals, separation of duties, workload identities, and short-lived credentials to prevent a single person or job from unilaterally deploying to production.
- Test bypass paths: workflow edits in pull requests, mis-scoped secrets, swapped artifacts, stale tokens, wrong-environment releases, and jobs resuming after permission revocation.

## 1. What Is Deployment Authorization?

**Deployment authorization** is the decision of **which human or workload is permitted to execute a specific deployment operation, with which version, to which environment/target, and under what conditions**.

Example:

> A developer is allowed to open a pull request and run tests, but only an approved release pipeline, using an artifact with a verified digest, can deploy the `payment-api` service to the `production` environment.

A system can express the decision as:

~~~text
authorize(
  subject,    // authenticated requester or workload
  action,     // deploy, promote, rollback, approve, edit-policy...
  resource,   // service, environment, cluster, tenant, artifact
  context     // ref, digest, approval, time, change ticket...
) -> ALLOW | DENY
~~~

**Authentication** verifies the identity of the person or pipeline. **Authorization** determines whether that identity has the right to perform *the exact action on the exact target*. The fact that a job holds a valid token, runs from a company repository, or has access to a runner **does not by itself prove** the job is allowed to deploy to production.

### Distinguishing Permission Types

| Permission | Meaning | Does Not Automatically Imply |
| --- | --- | --- |
| `source:push` | Push changes to an allowed branch | Production deploy permission |
| `pipeline:run` | Trigger CI jobs | Permission to read production secrets |
| `build:create` | Produce application artifacts | Permission to choose artifacts for release |
| `release:approve` | Approve a specific deployment proposal | Permission to execute the deployment yourself |
| `deploy:staging` | Deploy staging for designated service/scope | Production deploy permission |
| `deploy:production` | Trigger a release in a designated production environment | Permission to alter policies, grant roles, or rollback any system |
| `deploy:rollback` | Restore a release within granted scope | Permission to skip required security checks |
| `iam:grant` / `policy:update` | Change system permissions or policies | Should not be bundled with routine deploy permissions |

Someone can be a repository owner yet lack release permissions. A service account might write to a staging cluster while being forbidden from writing to a production cluster. **Role names like `admin` or `maintainer` are insufficient to infer actual scope.**

## 2. Attack Surface and Trust Chain

CI/CD involves multiple components controlled by different identities:

~~~mermaid
flowchart TD
    U["Developer / release manager"] --> S["Source control + branch rules"]
    S --> C["CI: test, scan, build"]
    C --> A["Artifact registry + digest/provenance"]
    U --> P["Deployment request + approval"]
    A --> D["CD deploy controller"]
    P --> D
    D --> I["Federated identity / credential broker"]
    I --> E["Target API: cluster, cloud, environment"]
    E --> L["Audit + deployment state"]
    D --> L
~~~

At least three kinds of identities must be distinguished:

1. **Human identity:** developer, reviewer, release manager, operator; authenticated via IdP/SSO.
2. **Pipeline/workload identity:** CI/CD job, runner, workflow, or deployment controller identity; verified via assertions issued by a trusted platform.
3. **Target execution identity:** role/permission granted by the deployment target (cloud IAM, Kubernetes, release system) to the workload to apply changes.

A secure deployment decision typically requires **both the requester's permissions and the workload's permissions**, plus artifact validity and approval. Checking only one of these identities easily leaves privilege-escalation paths open.

### Crucial Boundary Example

Alice has the `developer` role and can create pull requests and run tests. An experimental branch must not be able to spoof a workflow as a "release job" to exchange for production credentials. The cloud/cluster side must verify **claims issued by a trusted issuer**, bound to the repository, workflow/ref/environment by design, rather than trusting variables set by scripts inside the job.

## 3. Combining RBAC and ABAC for Deploy Permissions

RBAC is convenient for describing responsibility groups. ABAC adds conditions based on environment, artifact, change, or deployment state.

### 3.1. Example Roles and Scopes

| Role | Development | Staging | Production |
| --- | --- | --- | --- |
| **developer** | Build, test, deploy own sandbox | May propose releases | Not allowed to deploy directly |
| **release-operator** | Per duties | Deploy managed services | Only trigger approved releases within scope |
| **release-approver** | View change information | Approve per duties | Approve specific requests; not automatically allowed to deploy |
| **security-reviewer** | Review policies/security tests | Evaluate rules and artifacts | Approve security conditions when required |
| **deployment-workload** | Per-job credentials | Only granted environments | Only designated cluster/namespace/service within duration |

This is an illustrative matrix, not a rule every organization must apply identically. A staging pipeline might be fully automated, whereas production requires human approvers and stricter release policies.

### 3.2. Attributes to Include in Decisions

| Component | Example Attributes | Source of Truth |
| --- | --- | --- |
| **Subject — human** | ID, roles, groups, account status, MFA | Organization's IdP/authorization store |
| **Subject — workload** | Issuer, audience, repository, workflow, ref, environment, run ID | Verified tokens/attestations from the CI/CD platform |
| **Action** | `deploy:create`, `deploy:execute`, `deploy:rollback`, `release:approve` | Action fixed by the server-side endpoint |
| **Resource** | Service, environment, cluster, namespace, tenant/project | Deployment config registry and allowed target inventory |
| **Artifact** | Immutable digest, provenance, scan/test status, build source | Registry and verification results from trusted mechanisms |
| **Context** | Change request, approver, timestamp, freeze window, risk tier, revision | Approval/change management system and server-side clock |

Illustrative policy for production deployment:

~~~text
ALLOW deploy:execute WHEN
  requester.active
  AND requester may release target.service to target.environment
  AND workload.identity is verified
  AND workload is approved for target service/environment
  AND artifact.digest = approvedRequest.artifactDigest
  AND artifact.provenance is verified
  AND approval is valid for this exact request/digest/environment
  AND required separation-of-duties is satisfied
  AND deployment window/change policy is satisfied
  AND target IAM scope matches authorized destination

DEFAULT: DENY
~~~

If evaluation fails due to a lost connection to the role, policy, or approval system, the pipeline must never default to `ALLOW`. For critical requests, it should pause and report an appropriate error rather than attempting to deploy without sufficient evidence.

### 3.3. Tenant and Project Scoping

In a SaaS system, a `tenant-admin` operator for `org-a` may be permitted to deploy configurations or extensions belonging to tenant `org-a`, but must not apply changes to `org-b` or the entire cluster. You need to:

- Bind roles by tenant/project and verify the actual target resource.
- Distinguish deploying tenant-specific configuration logic from deploying shared platform-wide software.
- Check specific namespace, account, cluster, and region; never let client input arbitrarily select targets out of scope.
- Never allow a tenant admin role to issue global cloud credentials for itself.

## 4. A Pipeline That Can Run Is Not Necessarily Allowed to Deploy

Separate **CI** (build/test) and **CD** (release orchestration) along trust boundaries.

~~~text
Untrusted PR source
  → lint / test / scan / trial build
  → NO production credentials

Merged commit on protected ref
  → verified build
  → artifact written with immutable digest
  → deployment request created specifying artifact + target
  → check conditions and approval
  → issue short-lived credential to trusted CD workload
  → deploy using approved digest
  → verify / record audit
~~~

Do not rely solely on a branch named "main," a mutable tag, or an environment flag in a script file. Someone with permission to edit a workflow can also edit how it requests credentials; therefore, guardrails must exist outside the workflow—such as branch/repository protection, credential broker policies, and target IAM permissions.

### 4.1. Pull Requests and Untrusted Code

Code from an unapproved PR or a fork must generally be treated as **untrusted input**:

- Tests/builds can execute code controlled by the PR author.
- That job must not read secrets or obtain credentials intended for production.
- Do not use a high-privilege workflow to directly run PR code and allow that code to interact with secrets.
- Do not trust artifacts produced by untrusted jobs for production deployment without an appropriate build, verification, and approval chain.

Even when a CI provider offers mechanisms to restrict secrets for forks, the pipeline still needs explicit permission configuration. Never assume all trigger types, reusable workflows, or runners share the same security boundaries.

### 4.2. Protecting Source and Pipeline Configuration

Changes that can escalate privileges include editing workflows, policy-as-code, deployment manifests, action dependencies, or IAM configurations. The review process should:

1. Define who can modify branches/refs and files affecting releases.
2. Require authorized review for changes to workflows, policies, and cloud permissions.
3. Prevent auto-merges based on test results that the author themselves could alter.
4. Protect the production environment using controls outside the job wherever available.
5. Verify CI components invoked via trusted versions or digests per supply-chain policy.

**UI approval is only one layer of control.** If target IAM still allows a developer to obtain production credentials from an arbitrary branch, the UI approval can be bypassed.

## 5. Workload Identity and Short-Lived Credentials

### 5.1. Why Broad Static Tokens Are Dangerous

A secret like a "production deploy token" stored in a repository can be exposed through:

- Modified workflows or malicious dependency scripts.
- Jobs running code from untrusted PRs.
- Logs, artifacts, caches, or environment variables accidentally exported.
- Self-hosted runners lacking proper isolation between jobs.

If that token has permissions to deploy all services, all regions, and all tenants and does not expire quickly, the impact far exceeds what a single job actually needs.

### 5.2. Identity Binding via OIDC / Workload Federation

A safer model:

1. The CI/CD platform authenticates the job and issues a **short-lived identity assertion** (e.g., an OIDC token).
2. The credential broker or cloud IAM checks issuer, audience, signature, expiry, and repository/workflow/ref/environment against policy.
3. If conditions hold, the broker issues a **short-lived credential** scoped only to the allowed target and actions.
4. The job uses the credential to deploy; the target API still enforces permissions.
5. After expiration/revocation, the job can no longer use the old credential; credentials are never saved into logs or artifacts.

~~~mermaid
sequenceDiagram
    participant H as Human / Release request
    participant C as CD workflow
    participant A as Authorization control
    participant I as Identity / Credential broker
    participant T as Deployment target
    H->>A: Request deploy service + environment + digest
    A->>A: Check RBAC/ABAC, approval, SoD
    A-->>C: Permit scoped release execution
    C->>I: Present OIDC workload identity
    I->>I: Verify issuer/audience/ref/workflow/environment
    I-->>C: Properly scoped short-lived credential
    C->>T: Deploy artifact by digest
    T->>T: Enforce IAM + target scope
    T-->>A: Deployment status and audit
~~~

**OIDC proves workload identity**; it does not replace checking the requester, approval, artifact, or target permissions. Trust policies must be designed around claims **actually signed by the issuer and verified by the broker**, never trusting environment variables easily altered by scripts.

### 5.3. Task-Scoped Credentials

Credentials for a specific release should be constrained across relevant dimensions:

~~~text
allowed:
  action: deploy rollout + read deployment status
  service: payment-api
  environment: production
  cluster: prod-cluster-1
  namespace: payments
  expiry: very short, sufficient for the job

not allowed:
  iam:grant
  policy:update
  cluster-admin
  delete unrelated resources
  deploy unrelated tenant/service
~~~

IAM details depend on the cloud/Kubernetes target, but the principle is that **permission to deploy one service does not equate to full infrastructure administration**. When more privileged operations are needed (e.g., risky database migrations), create separate permissions and approvals rather than raising every pipeline's privileges by default.

## 6. Approvals and Separation of Duties (SoD)

An approval is meaningful when bound to the **exact release**:

- **Who** requested: authenticated identity.
- **What** is deployed: service and immutable artifact digest.
- **Where**: environment, account/cluster, namespace, tenant/region.
- **When**: approval validity window, maintenance/freeze window, execution time.
- **Who approved**: someone with appropriate approval authority who does not violate SoD.
- **Check results**: tests, scans, provenance, and mandatory policy conditions.

### Example of Unauthorized Self-Approval

A developer opens a PR altering payment logic, while also being able to approve the PR themselves, edit the workflow, deploy to production, and modify audit records. This is an overly broad permission chain.

An SoD policy typically requires an approver independent from the requester or change author for high-risk releases. However, SoD details are organizational requirements: they might require two approvers, security review, a change ticket, or controlled emergency approval.

### Approvals Must Prevent Artifact Substitution

If an approval is granted for "tag `latest`," someone could overwrite the tag's content after approval. Bind approvals to **immutable digests**, targets, and policy revisions; if the artifact or target changes, the old approval is no longer sufficient.

~~~text
approval:
  requestId: release-481
  service: payment-api
  environment: production
  artifactDigest: sha256:<verified-digest>
  requestedBy: developer-42
  approvedBy: release-approver-7
  expiresAt: 2026-12-01T12:00:00Z

Invalid if:
  artifactDigest changes
  environment changes production -> another account
  approver has permissions revoked per policy
  approval has expired or been canceled
~~~

The string `<verified-digest>` is a data-description placeholder, not a valid deployable hash.

### Revalidate Immediately Before Side Effects

An approval at T0 does not guarantee continued validity at T1. Before starting a rollout, re-check:

- Requester and approver permissions per required policy.
- Approval status is not canceled/expired.
- Artifact digest has not changed and still meets conditions.
- Target environment/namespace remains within scope.
- Freeze windows, incident policies, or current release protection states.

For long-running queues, execution mechanisms must guard against TOCTOU: a decision made at queueing time must not be honored indefinitely when permissions or targets change.

## 7. Coordinating Multiple Enforcement Layers

| Layer | Primary Checks | Cannot Replace |
| --- | --- | --- |
| **Source control** | Commit/merge permissions, branch protection, reviews | Target API permissions |
| **CI** | Build/test/scan and job secret restrictions | Production approval |
| **CD control plane** | User/workload, approval, action, target, artifact, timing | Cloud/cluster IAM |
| **Credential broker / IAM** | Issuer, audience, workload claims, duration, resource scope | Business-level artifact/approval checks if unintegrated |
| **Deployment target** | Roles and permissions on cluster/account/namespace | Requester permissions when only workload is known |
| **Admission / deploy policy** | Valid image digests only, namespace/metadata, deployment rules | Release creation permissions and SoD |
| **Audit/monitoring** | Operation evidence, anomaly detection | Pre-execution enforcement |

**No layer should serve as an arbitrary permission bypass for other layers.** For example, cloud IAM only sees a service account and may not know who approved the release; the CD control plane must check approvals, while target IAM maintains tight scope to limit impact if CD has a bug.

### Deployment and Runtime Permissions Are Two Separate Domains

A pipeline permitted to update the `payment-api` image should not automatically be able to:

- Read secrets across all namespaces.
- Switch the application's service account to a higher-privilege one.
- Create new cluster role bindings.
- Modify admission policies to disable checks.
- Access data belonging to other tenants.

This also requires checking permissions inside deployment manifests/IaC. If someone with deploy permissions can edit a manifest to escalate IAM/runtime privileges, then **deploy permission has indirectly become privilege-granting permission**. Target permissions must be restricted, manifests reviewed, and policies enforced against privileged edits.

## 8. Policy-as-Code Example for Deployment Permissions

The YAML example below is a **conceptual specification**, not configuration for any specific engine:

~~~yaml
policyId: deployment-production-v1
defaultDecision: DENY
action: deploy:execute
resource:
  service: payment-api
  environment: production
conditions:
  - requester.active == true
  - requester.hasPermission("deploy:production", "payment-api")
  - workload.identityVerified == true
  - workload.isTrustedReleaseWorkflow == true
  - artifact.digest == approval.artifactDigest
  - artifact.provenanceVerified == true
  - approval.status == "approved"
  - approval.scopeMatchesRequest == true
  - approval.separationOfDutiesSatisfied == true
  - approval.notExpired == true
  - target.matchesApprovedScope == true
effect: PERMIT
~~~

Policies must be tested automatically; policy edits are **security changes**. Do not let users with deploy permissions edit policies to strip approval constraints or expand credentials.

## 9. TypeScript Example: Checking Permissions Directly at the Deployment Controller

The following example illustrates the service executing deployments. The `identities`, `registries`, `approvals`, `policies`, and `deployments` interfaces are hypothetical; token verification and transactions must use mechanisms supported by the actual platform.

~~~ts
type Actor = { id: string }; // Obtained from server-authenticated IdP/session
type WorkloadIdentity = {
  issuer: string;
  audience: string;
  repository: string;
  workflow: string;
  ref: string;
  environment: string;
  runId: string;
};

type DeploymentRequest = {
  requestId: string;
  serviceId: string;
  environment: "staging" | "production";
  targetCluster: string;
  targetNamespace: string;
  artifactDigest: string;
};

async function authorizeAndStartDeployment(
  actor: Actor,
  workloadToken: string,
  input: DeploymentRequest
) {
  // Identity is verified via signature/issuer/audience/expiry
  // and claims bound to trusted CI/CD platform sources.
  const workload: WorkloadIdentity =
    await identities.verifyWorkloadToken(workloadToken);

  const [artifact, target, request, requester] = await Promise.all([
    registries.getVerifiedArtifact(input.artifactDigest),
    deployments.getTrustedTarget(input.serviceId, input.environment),
    approvals.getDeploymentRequest(input.requestId),
    identities.getCurrentActor(actor.id)
  ]);

  // Do not trust cluster/namespace solely because client/job passed them.
  if (target.cluster !== input.targetCluster ||
      target.namespace !== input.targetNamespace) {
    throw new ForbiddenError("TARGET_SCOPE_MISMATCH");
  }
  if (!artifact || !artifact.provenanceVerified) {
    throw new ForbiddenError("UNVERIFIED_ARTIFACT");
  }
  if (request.serviceId !== input.serviceId ||
      request.environment !== input.environment ||
      request.artifactDigest !== artifact.digest ||
      request.requestedBy !== actor.id) {
    throw new ForbiddenError("APPROVAL_SCOPE_MISMATCH");
  }

  // Policy checks role, approval, SoD, expiry, workflow/ref,
  // target, change window, and other current conditions.
  const decision = await policies.evaluate({
    subject: requester,
    workload,
    action: "deploy:execute", // Fixed by server endpoint
    resource: { target, artifact },
    context: { request }
  });
  if (decision !== "PERMIT") throw new ForbiddenError();

  // In a real implementation, transactions/CAS/locks are needed to prevent
  // approval cancellation, permission revocation, or request replay
  // between check time and release state write time.
  const release = await deployments.startOnce({
    requestId: input.requestId,
    actorId: actor.id,
    workloadRunId: workload.runId,
    target,
    artifactDigest: artifact.digest
  });
  return { releaseId: release.id };
}
~~~

**Limitations of the example:** `verifyWorkloadToken` must enforce signature, issuer, audience, expiry, and signed claim checks—**not parse a JWT and trust its payload**. `getVerifiedArtifact` must compare digests and provenance evidence from trusted sources. `startOnce` is depicted as preventing replays, but real systems must design atomicity with approval, policy, and release state at the required consistency level; never rely on earlier checks if state can mutate mid-flight.

### What If Multiple People Deploy Simultaneously?

Explicitly define:

- Can two deployment requests for the same service/environment execute concurrently?
- If not, use concurrency controls, locks, or compare-and-swap based on release generation.
- If the artifact or approval changes while a job is running, must it halt and require re-approval?
- Who has permission to cancel a release, and who can restart after failure?
- Must rollbacks be executed under the same authorization and audit standards?

Avoid situations where **release A** was approved for digest A but a subsequent job runs with digest B simply because a tag variable changed.

## 10. Illustrative CI/CD Workflow: Least Privilege and Environment Gates

The YAML example below illustrates the **concept** of a GitHub Actions workflow; it cannot be used verbatim without configuring the organization's branch/environment protections, trust policies, actions, and deployment commands:

~~~yaml
name: release-production
on:
  workflow_dispatch:
    inputs:
      artifact_digest:
        required: true
        type: string
permissions:
  contents: read

jobs:
  deploy:
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Verify approved release and artifact
        run: |
          # Pseudocode: read deployment request from protected store,
          # verify approved service/environment/digest and provenance.
          # Abort if anything is missing, changed or expired.
          echo "Run trusted release verification here"
      - name: Exchange OIDC for scoped credential
        run: |
          # Pseudocode: trusted credential broker checks OIDC claims
          # and grants only production service/namespace permissions.
          echo "Run credential exchange here"
      - name: Deploy approved digest
        run: |
          # Pseudocode: deploy immutable digest, not a mutable tag.
          echo "Run protected deployment controller here"
~~~

The `echo` commands are only **placeholders** and do not implement or verify security. Configuring `environment: production` only acts as an approval gate when the organization properly configures environment protection, while OIDC constraints and target permissions must be enforced outside easily editable scripts.

Specifically:

- Do not place production secrets in build jobs triggered by untrusted PRs.
- Grant `id-token: write` only to jobs that truly require federation; that permission only allows requesting OIDC tokens and **does not** grant cloud permissions on its own.
- The credential broker must restrict based on sufficiently trusted workflow/ref/environment and appropriate target IAM.
- If a workflow/script can be edited by someone lacking deploy permissions, **relying solely on checks inside that script is insufficient**.
- If configuration allows manual runs from arbitrary refs, check the ref/commit against release policy before issuing credentials and deploying.

## 11. Rollback, Break-Glass, and Runtime Permission Changes

### 11.1. Rollback Is Still a Privileged Action

A rollback can:

- Restore an older binary containing a patched vulnerability.
- Encounter incompatible database schema changes.
- Bypass newly introduced admission rules or policies.
- Deploy to the wrong tenant/cluster if based on stale configuration.

Therefore, `deploy:rollback` requires its own scope and verification workflow. Rollbacks should target a **verified digest**, not "any old tag." When a rollback poses high security risk, use a verified hotfix or temporarily disable the risky feature.

### 11.2. Emergency Change / Break-Glass

Severe incidents may require an on-call responder to deploy immediately. A break-glass workflow should:

1. Grant access only to authorized personnel and only when specific incident criteria are met.
2. Use narrow permissions, short durations, strong authentication, and explicit action scopes.
3. Log the reason, related incident, initiator, artifact, and target; trigger immediate alerts.
4. Never silently skip artifact validity checks or issue unlimited credentials.
5. Require post-incident review, revocation of emergency privileges, and log auditing afterward.

Break-glass **is not** a permanent `super-admin` role for every pipeline to use whenever an approval step fails.

### 11.3. Permission Revocation and Queued Jobs

Suppose an operator has release permission at 09:00 but has it revoked at 09:03; the job is still waiting for a runner and starts at 09:10.

Testing must answer: **at execution time**, is the job still permitted? If policy requires the requester's permission to remain active, the CD controller must re-evaluate. If using a delegation issued specifically for an approved release, clearly define its scope, duration, and revocation rules.

Do not treat an `ALLOW` decision made at queueing time as an indefinite license; never store long-lived production credentials inside queues or artifacts.

## 12. Audit and Traceability of a Deployment

At a minimum, release events should include:

| Field | Purpose |
| --- | --- |
| `requestId`, `releaseId`, `runId` | Link request, approval, job, and deployment |
| Human actor and workload identity | Distinguish who requested/approved from which job executed |
| Action | `deploy:execute`, `deploy:rollback`, `release:approve`, `release:cancel` |
| Service, environment, target | Identify the exact target modified |
| Artifact digest/provenance result | Identify the immutable version used |
| Policy revision and decision | Explain why it was permitted or blocked |
| Approval/change reference | Verify SoD, expiry, and scope |
| Before/after timestamps and outcome | Investigate rollouts, rollbacks, partial failures |
| Correlation/trace ID | Connect audits across CI, CD, broker, and target |

Logs must not record bearer tokens, OIDC tokens, secrets, private keys, or full sensitive user data. Protect audits against unauthorized modification/deletion, restrict access, and retain per organizational policy.

A "deploy succeeded" response reflects only **technical status**; it must be reconciled against whether policy actually permitted it and whether the target applied the exact digest.

## 13. Testing Deployment Authorization

### 13.1. Mandatory Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Developer runs build/test on PR | Permitted within CI scope, **receives no** production credentials |
| T02 | Unauthorized developer calls production deployment controller | `DENY`; no release or cluster change |
| T03 | Release operator granted permission deploys staging | `ALLOW` on verified staging target |
| T04 | Staging credential used against production | `DENY` at broker/target |
| T05 | Release operator has valid approval, exact digest, and trusted ref | `ALLOW` when all other conditions hold |
| T06 | Approval for artifact A used for artifact B | `DENY`; no release |
| T07 | Approval expired or canceled | `DENY` |
| T08 | Requester self-approves when SoD prohibits | `DENY` |
| T09 | Valid OIDC workload but from disallowed repo/workflow/ref | Broker refuses production credential |
| T10 | Token with tampered signature, wrong audience, or expired | Workload identity rejected |
| T11 | User has deploy permission for service A but requests service B | `DENY` by resource scope |
| T12 | User is tenant-admin of `org-a` but deploys to `org-b` | `DENY`; no change to tenant B |
| T13 | Registry/policy/approval store unavailable | Do not fail open; no side effects |
| T14 | Requester permission revoked while job queued | Enforce current revocation rules; do not reuse stale grant against policy |
| T15 | Attempt to edit manifest to grant `cluster-admin` to workload | Blocked by review, policy, or target IAM/admission |
| T16 | Replay release ID or send two concurrent requests | Do not create unintended multiple rollouts; respect idempotency/concurrency |
| T17 | Rollback to version no longer meeting security criteria | Blocked or requires approved remediation plan |
| T18 | Break-glass activated per procedure | Scoped, alerted, and audited; does not permanently open permissions |

### 13.2. Vitest Example Testing the Controller

The TypeScript example below uses a hypothetical helper `createDeployFixture` and `Vitest` syntax. Real projects must implement mocks/fixtures for the IdP, workload issuer, registry, approval, policy, and target API.

~~~ts
import { describe, expect, it } from "vitest";

describe("deployment authorization regression", () => {
  it("rejects a developer who lacks production deploy permission", async () => {
    const f = await createDeployFixture();
    const before = await f.deployments.list("production");

    const response = await f.api.as("developer").post(
      "/release/production/deploy",
      f.requests.approvedProductionRelease
    );

    expect(response.status).toBe(403);
    expect(await f.deployments.list("production")).toEqual(before);
    expect(await f.target.getActiveDigest("payment-api", "production"))
      .toBe(f.baselineProductionDigest);
  });

  it("rejects using approval for a different artifact digest", async () => {
    const f = await createDeployFixture();
    const req = {
      ...f.requests.approvedProductionRelease,
      artifactDigest: f.artifacts.otherDigest
    };

    const response = await f.api.as("release-operator").post(
      "/release/production/deploy", req
    );

    expect(response.status).toBe(403);
    expect(await f.target.getActiveDigest("payment-api", "production"))
      .toBe(f.baselineProductionDigest);
  });

  it("refuses production credential for a staging workload", async () => {
    const f = await createDeployFixture();
    const token = await f.workloadIssuer.issueTestToken({
      workflow: "staging-deploy",
      environment: "staging",
      ref: "refs/heads/main"
    });

    const result = await f.credentialBroker.tryExchange({
      token,
      target: "production/payment-api"
    });

    expect(result.kind).toBe("DENIED");
  });

  it("does not deploy if the approval store becomes unavailable", async () => {
    const f = await createDeployFixture();
    const before = await f.target.getActiveDigest(
      "payment-api", "production"
    );

    try {
      await f.faults.disconnectApprovalStore();
      const response = await f.api.as("release-operator").post(
        "/release/production/deploy",
        f.requests.approvedProductionRelease
      );

      expect([503, 403]).toContain(response.status); // Per API contract.
      expect(await f.target.getActiveDigest("payment-api", "production"))
        .toBe(before);
    } finally {
      await f.faults.restoreAll();
    }
  });
});
~~~

**Important test limitations:** `as("release-operator")` simulates the caller's identity, whereas real systems must also check **workload identity**, approval, and job credentials. If the deployment API is asynchronous, wait until a steady state or inspect both the queue/outbox **and** the target; a `202` response does not mean the rollout was executed. Status codes `403`/`503` are illustrative and must match the actual API contract.

### 13.3. Do Not Assert Only HTTP Status Codes

For `DENY` requests, verify:

- No unauthorized new release/job is created, and no production secret/credential is issued.
- The active digest on the target remains unchanged.
- IAM, namespaces, workload identities, and policies are not unexpectedly expanded.
- No false audit log claiming "deployment succeeded" while blocked; denial logs exist at the required detail level.
- If a request is replayed after handling, no duplicate rollout is created and expired approvals are not reused.

Similarly, for valid `ALLOW` cases, verify **the exact authorized service, target, artifact digest, and timing**. Never rely solely on `DENY` tests, because a system that locks down all releases would still pass every negative test.

## 14. Common Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| "Anyone who can run a pipeline can deploy" | CI permission treated as CD permission | Separate `pipeline:run` and `deploy:execute` |
| Long-lived production secrets shared across all jobs | One leaked secret compromises multiple systems | Short-lived credentials, federated identity, narrow scope |
| Protecting only the deploy button in the UI | API/runner can call the target directly | Enforce at CD controller, broker, and target |
| Trusting workflow names or env vars declared by the job | Impersonated release jobs can request privileges | Verify token claims from a trusted issuer |
| Binding approval to tag `latest` | Content swapped after approval | Bind approval to immutable digest |
| Developer self-reviews, self-approves, and deploys to production | Bypasses separation of duties | Separate roles and protect branches/environments by risk |
| Credential has `cluster-admin` for convenience | Can alter IAM and all namespaces | Grant only required actions/resources at target |
| Allowing artifacts from untrusted PRs into production | Unvetted code becomes a release | Trusted build/release path, verify provenance |
| Skipping re-evaluation before running queued jobs | Reuses revoked approvals/permissions | Revalidate at execution time and expiry |
| Rollbacks skip all policies by default | Restores vulnerable versions | Verify artifact, rollback permission, and security criteria |
| Policy service fails so "continue to make the release deadline" | Infrastructure outage becomes a permission bypass | Fail closed, pause release |
| Checking only runner logs | Unclear how the target actually changed | Audit end-to-end across CI/CD/broker/target via correlation ID |

## 15. Case Study

A company operates a SaaS platform with three environments: `development`, `staging`, and `production`. The system runs a multi-tenant `billing-api` service and a shared CI/CD pipeline.

Current state:

- Every developer has permission to manually run workflows.
- A secret `PROD_DEPLOY_TOKEN` is stored in repository configuration with permissions to modify multiple production namespaces.
- Jobs accept `environment` and `imageTag` via input parameters.
- A release manager approves deployments in chat without binding to a digest.
- Workflows from experimental branches can run the same code path as production releases.
- When the approval system is unresponsive, the script skips the check and proceeds to deploy.

Design a remediation plan:

1. Distinguish `build:create`, `release:approve`, `deploy:staging`, `deploy:production`, and `deploy:rollback`; build a user and workload role matrix.
2. Propose how to bind workload identity to repository, ref, workflow, and environment using trusted verification.
3. Replace the static credential with short-lived credentials authorized **only for the `billing-api` namespace**.
4. Design an approval record containing digest, target, expiry, requester/approver, and SoD rules.
5. Describe how to fail safely if the policy store, approval store, or credential broker loses connectivity.
6. Write at least six negative tests covering untrusted branch execution, swapped digest, cross-environment access, self-approval, expiration, and wrong-tenant access.
7. For a queued release job whose requester has their permissions revoked, what should the system re-check?
8. Propose audit logging and post-release verification confirming the exact digest was deployed.

**Comparison hint:** merely hiding the deploy button does not close direct access paths. You must separate CI from CD, verify artifact origin and workload identity, bind approvals to immutable digests/targets, issue narrow short-lived credentials, enforce IAM at the target, revalidate when jobs start, and fail closed when conditions cannot be verified. Test results must prove no unauthorized target changes or credentials occurred.

## 16. Key Takeaways

**Deployment authorization controls changes to the running environment, not just who can click the "Deploy" button.** A secure deployment decision must combine human identity, workload identity, immutable artifacts, verified targets, RBAC/ABAC policies, approvals, and execution context.

Separate build permissions from deploy permissions, keep credentials short-lived and narrowly scoped, block untrusted pipelines from requesting production privileges, enforce checks at both the CD controller and the target, apply SoD, and **fail closed**. Test both `DENY` paths and valid `ALLOW` paths, and verify **actual effects** at the target environment rather than only job status.
