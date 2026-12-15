# Do Not Use a Shared Admin Token in CI/CD

## Learning Objectives

After this lesson, you will be able to:

- Explain why **sharing a single admin token across multiple pipelines, users, services, or environments** violates least privilege and complicates auditing.
- Distinguish **the human identity initiating a change**, **the workload identity executing a job**, **credential permissions**, and **authorization decisions on target resources**.
- Design permissions by **subject – action – resource – context**, bounded by repository, workflow, ref, environment, tenant, service, and duration.
- Apply verified workload identities, short-lived credentials, federation/OIDC where suitable, and separation of CI and CD permissions.
- Plan the elimination of shared admin tokens, handle exposed secrets, revoke credentials, monitor, audit, and test privilege-escalation paths.

## 1. The Problem: One Token to Rule Them All

In a CI/CD system, a **token** is an authentication credential used by a program to prove its identity when calling APIs, clouds, registries, or Kubernetes. A token may carry or confer the permissions assigned to its owning principal.

A dangerous design stores a single `ADMIN_TOKEN` value in the secret store and lets multiple pipelines share it:

~~~text
ADMIN_TOKEN
  ├─ build pipeline of service A
  ├─ staging pipeline of service A
  ├─ production pipeline of service A
  ├─ pipeline of service B
  └─ manual admin scripts

Actual permissions of the token:
  deploy all services
  manage secrets across all environments
  modify IAM / roles
  delete resources
  administer multiple tenants
~~~

A job that only needs to update service A's image in staging possesses a credential capable of editing IAM and deploying production. If that job is compromised, the impact can spread across the entire system.

**A shared admin token is a risky design even if its value has never leaked.** It breaks responsibility boundaries and causes unrelated operations to share enormous privileges. Keeping the token in a secret manager instead of a plaintext file only reduces some secret-exposure paths; **it does not narrow the token's permissions**.

### Authentication Differs from Authorization

A valid token might answer: "this request represents principal `ci-admin`." Yet we must still answer:

~~~text
authorize(
  subject = workload release-job-184,
  action = deploy:update,
  resource = payment-api / production / namespace payments,
  context = approved digest, trusted workflow, release request
) -> ALLOW | DENY
~~~

A token holding a global admin role renders the authorization step overly permissive. A valid token also fails to prove the job holds an approval or that the artifact is eligible for release.

## 2. Specific Risks of a Shared Admin Token

| Risk | Scenario | Consequence |
| --- | --- | --- |
| **Large blast radius** | A staging pipeline is compromised while using a production admin token | A staging incident becomes a production incident |
| **Loss of accountability** | Multiple jobs authenticate as principal `ci-admin` | Logs show a single identity, obscuring which job or person made the change |
| **Difficult isolated revocation** | Shared token suspected leaked in one job | Revoking the token can halt all pipelines |
| **Privilege escalation** | Build pipeline holds `iam:grant` when it only needs to read dependencies | Job can mint permissions higher than its duty |
| **Cross-service / cross-tenant** | Token can modify any namespace and tenant | Pipeline A impacts resources of B |
| **Secret sprawl** | Token copied into runners, scripts, and environment variables | Hard to inventory every storage location and access point |
| **Hard-to-control expiration** | Token lives for months, unbound to any release | Privileges stay active after operators change roles |
| **Approval bypass** | Anyone running a script with the token can deploy | UI approvals bypassed via direct API calls |
| **Unsafe testing** | Untrusted PR runs job holding shared secret | Unreviewed code gains access to privileged credentials |

These are **risk possibilities**, not assertions that every pipeline using a shared token has already been breached. The architectural goal is eliminating unnecessary privileges and dependencies before an incident happens.

### Example: A Change Supposedly Limited to Staging

A company has two products, `shop-api` and `billing-api`, each with staging and production environments. The build team uses `ADMIN_TOKEN` to fetch artifacts and deploy staging. That very same token can alter production secrets for `billing-api`.

A developer is allowed to edit the build workflow of `shop-api`. If the workflow can use `ADMIN_TOKEN`, permission to edit a low-risk pipeline indirectly becomes **administrative control over production systems**. Checking user permissions on the Deploy page helps nothing if the cloud API accepts the token directly.

## 3. Three Identities That Must Be Separated

During a release, at least three subjects exist:

1. **Human actor:** person proposing or approving the change; permissions derive from IdP, roles, and separation of duties rules.
2. **Workload identity:** executing job/workflow; verified via CI/CD platform assertions such as issuer, audience, repository, workflow, ref, environment, and run ID.
3. **Target identity:** credential actually accepted by the cloud/cluster/registry; holds technical permissions against target APIs and resources.

~~~mermaid
flowchart TD
    H["Release creator"] --> R["Release request + artifact digest"]
    A["Independent approver"] --> R
    R --> C["Deployment controller / policy check"]
    W["CI/CD workload identity"] --> C
    C --> B["Credential broker / IAM"]
    B --> T["Short-lived, narrowly scoped credential"]
    T --> D["Target cloud / cluster / namespace"]
    C --> L["Audit: actor + workflow + target + decision"]
    D --> L
~~~

Two authorization layers must not be skipped:

- **At the control plane:** are the creator and job allowed to propose/execute this release? Are artifact, target, approval, and policy valid?
- **At the target:** does the workload's credential hold only `deploy:update` on the approved service/namespace? Is it barred from modifying IAM, secrets, or other tenants?

If you check human permissions only in the UI while the target accepts a shared admin token, a bypass remains open. If you restrict job IAM without checking approvals, a trusted workflow can still deploy outside process.

## 4. The Replacement Principle: One Workload, One Permission Scope

You do not need to create a separate static account for every run; use **a workload identity distinguishable per job/run**, verified and exchanged for short-lived credentials scoped precisely to the task. The core rule is that tasks never share **a global admin secret**.

| Property | Shared Admin Token Design | Target Design |
| --- | --- | --- |
| Identity | Single shared principal, hard to distinguish jobs | Workload identity with verified workflow/run |
| Lifetime | Long-lived secret | Short-lived credentials with bounded expiry and revocation |
| Permissions | `admin`, `*:*`, all environments | Only required actions and resources |
| Scope | Multiple repositories/services/tenants | Specific repository, workflow, service, environment, tenant |
| Approval | Token works even without approval | Credentials issued only after release conditions pass |
| Audit | Every operation shows actor `ci-admin` | Links human actor, workload/run, and target |
| Revocation | Revoking one token breaks many jobs | Targeted identity/policy/scope revocation |
| Incident recovery | Often forced to keep old token so pipelines stay up | Dedicated, bounded, post-reviewed emergency procedure |

**Crucial limitation:** short-lived credentials can still be abused **while active** if their permissions are overly broad. Pair short durations with tight scopes, verified issuance sources, and target protections.

## 5. Building a Permission Matrix by Action, Resource, and Environment

Replace the generic `ci-admin` role with specific duties:

| Workload | Allowed Actions | Resource Scope | Prohibited |
| --- | --- | --- | --- |
| `pull-request-test` | Read permitted code, test, scan, trial build | Sandbox/build context without production secrets | Deploy, alter IAM, read production secrets |
| `artifact-publisher` | Push built and verified artifacts | Designated artifact registry/repository | Push images to other repos, edit registry IAM |
| `staging-deployer` | Update staging workload and view rollout | Service A / staging namespace A | Production and service B |
| `production-deployer` | Deploy approved release | Service A / production namespace A | IAM admin, cluster admin, system-wide secrets |
| `rollback-operator` | Roll back exact designated release | Approved service and environment | Arbitrary rollback to invalid binaries |
| `policy-maintainer` | Propose/update policies via dedicated process | Managed policy scope | Granting self admin roles and self-approving |

In RBAC, role names describe duty groups; in ABAC, conditions like artifact digest, ref, environment, approval state, change window, and tenant boundaries narrow permissions at time of use.

Decision example:

~~~text
PERMIT deploy:execute WHEN
  workload.issuer is trusted
  AND workload.repository = approvedRelease.repository
  AND workload.workflow is an allowed release workflow
  AND workload.environment = approvedRelease.environment
  AND workload.ref is trusted for that environment
  AND approvedRelease.artifactDigest = requestedArtifact.digest
  AND approvedRelease.status = approved
  AND required separationOfDuties holds
  AND target.service / namespace / tenant are within authorized scope
  AND target operation needs no forbidden privilege escalation

DEFAULT DENY
~~~

A person's role in tenant `org-a` does not automatically apply in `org-b`. Likewise, `deploy:staging` does not imply `deploy:production`, and `registry:push` does not imply `iam:grant`.

## 6. Workload Federation and Short-Lived Credentials

### 6.1. Model with OIDC

A common way to eliminate static secrets is **workload identity federation**. For instance, the CI/CD platform issues a short-lived OIDC token, and the receiver (credential broker/cloud IAM) checks claims and grants appropriate permissions only when policy allows.

~~~mermaid
sequenceDiagram
    participant P as Deployment job
    participant O as Trusted CI issuer
    participant B as Credential broker / IAM
    participant D as Deployment target
    P->>O: Request workload identity
    O-->>P: Signed short-lived token
    P->>B: Present token + requested scope
    B->>B: Verify issuer, signature, audience, expiry, claims
    B->>B: Enforce repository/workflow/ref/environment + release approval
    B-->>P: Scoped short-lived credential or DENY
    P->>D: Deploy with issued credential
    D->>D: Enforce target permissions and resource boundaries
    D-->>P: Result + audit
~~~

The trust anchor must fully verify **issuer, signature, audience, lifetime, and issuer-asserted claims**. Decoding JWT payloads without signature verification **is not** authentication. Never trust environment variables like `WORKFLOW_NAME`, `TARGET_ENV`, or `ACTOR_ROLE` sent by scripts as authorization evidence.

### 6.2. OIDC Tokens Do Not Equal Cloud Permissions

An OIDC token describes workload identity within the issuer's capabilities. Cloud/IAM grants permissions only when **the receiver's trust policy** accepts that identity and maps it to an explicitly scoped role/credential.

Consider two jobs both obtaining OIDC tokens:

- `test-on-pr` running unreviewed code: **must not** receive production credentials.
- `release-production` running in a protected workflow/ref/environment with an approved release: **may** receive short-lived credentials for the exact service.

An `environment=production` claim is trustworthy only if the environment has protection mechanisms configured and jobs cannot arbitrarily self-select claims to mint privileges. Trust policies must be built around **real platform guarantees**, not friendly workflow names.

### 6.3. Authorization at the Target Remains Mandatory

A broker rejecting bad credentials is one layer, yet target IAM must constrain actual actions. A `deployment-worker` credential needing only to update one workload should not be able to:

- Grant roles to other principals.
- Alter admission policies or create cluster-wide role bindings.
- Read secrets in unrelated namespaces.
- Deploy into other environments.
- Create or edit service accounts with privileges exceeding approved scope.

Even permission to edit a Deployment manifest can have indirect consequences: if allowed to swap service accounts or mount privileged secrets, a pipeline can gain broader rights than intended. Pair target RBAC with admission policies, manifest inspection, and runtime identity boundaries.

## 7. CI Differs from CD: Never Place Deploy Credentials in Build Jobs

Build/test pipelines routinely execute code from repositories and dependencies. In particular, changes from pull requests or forks may contain unreviewed code. Therefore:

1. **Untrusted CI:** runs lint, unit tests, scans, and trial builds in a sandbox; holds no production secrets/credentials.
2. **Trusted build:** produces artifacts from protected refs per workflow, recording immutable digests and appropriate provenance evidence.
3. **CD:** verifies release requests, approvals, workload identities, artifact digests, and targets.
4. **Credential broker:** issues credentials **only** to authorized CD workloads and verified targets.
5. **Target API:** checks permissions and required constraints prior to modifying data/clusters.

~~~text
PR/fork ─── CI sandbox ─── test ─── trial build
               |
               X receives no production credentials

Protected ref ─── trusted build ─── immutable digest
                                          |
Approved release ─── CD controller ─── scope validation
                                          |
                          short-lived target credential
                                          |
                                 deploy exact target
~~~

Do not reuse an unisolated self-hosted runner for both untrusted code and high-privilege releases if runner boundaries allow credentials or data to persist between jobs. Managing runner, cache, log, and artifact permissions is part of the threat model.

### Illustrative Workflow (GitHub Actions)

This is a **structural example**, not an immediately runnable production workflow: broker steps, artifact verification, and deployment must be implemented with trusted components.

~~~yaml
name: production-release
on:
  workflow_dispatch:
    inputs:
      release_id:
        description: "ID of the approved release"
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
      - name: Verify immutable release request
        run: |
          # Pseudocode: trusted controller loads release_id,
          # validates artifact digest, target, approval and SoD.
          echo "Verify release through trusted controller"

      - name: Exchange workload identity for scoped access
        run: |
          # Pseudocode: broker validates signed workload claims.
          # Grant short-lived permission only to approved target.
          echo "Exchange OIDC using trusted broker"

      - name: Deploy approved artifact digest
        run: |
          # Pseudocode: target IAM/admission enforces boundaries.
          echo "Deploy immutable artifact with scoped credential"
~~~

In real configurations, enable branch protection and production environment protection per organizational policy. `id-token: write` only lets the job **request OIDC tokens**; it does not automatically grant cloud permissions. Never assume all `workflow_dispatch` invocations are safe: verify source ref, commit, workflow, and release ID at the broker/controller, especially if users can select refs.

## 8. TypeScript Example: Broker Rejects Self-Declared Job Permissions

The sample below illustrates **a server-side authorization point**. `verifier`, `releases`, `policies`, and `iam` are hypothetical interfaces. This snippet does not replace signature/issuer verification libraries suited to your actual platform.

~~~ts
type VerifiedWorkload = {
  issuer: string;
  subject: string;
  audience: string;
  repository: string;
  workflow: string;
  ref: string;
  environment: string;
  runId: string;
};

type ExchangeRequest = {
  releaseId: string;
};

async function exchangeForDeploymentCredential(
  signedWorkloadToken: string,
  input: ExchangeRequest
) {
  // Verify signature, issuer, audience, expiry and replay policy.
  // Never use raw JWT decoding or client-supplied claims.
  const workload: VerifiedWorkload = await verifier.verifyWorkload(
    signedWorkloadToken,
    { expectedAudience: "deployment-broker" }
  );

  // Release requests and targets come from trusted storage; never accept
  // arbitrary role/cluster/namespace from the request body.
  const release = await releases.getCurrentApproved(input.releaseId);
  if (!release) throw new ForbiddenError("RELEASE_NOT_APPROVED");

  const target = await deploymentTargets.getTrustedTarget(
    release.serviceId, release.environment
  );
  const artifact = await artifacts.getVerifiedByDigest(
    release.artifactDigest
  );
  if (!target || !artifact) throw new ForbiddenError("INVALID_RELEASE");

  const decision = await policies.authorize({
    subject: workload,                 // Authenticated identity
    action: "credential:issue_deploy", // Fixed by endpoint
    resource: {
      serviceId: release.serviceId,
      environment: release.environment,
      target,
      artifactDigest: artifact.digest
    },
    context: {
      releaseId: release.id,
      requesterId: release.requestedBy,
      approvedBy: release.approvedBy,
      approvalVersion: release.approvalVersion,
      expiresAt: release.expiresAt
    }
  });

  // Any evaluation error or missing attribute denies credential issuance.
  if (decision !== "PERMIT") throw new ForbiddenError("NOT_AUTHORIZED");

  // Issue scope derived from the trusted target record.
  // Target IAM must independently enforce corresponding permissions.
  return iam.issueShortLivedCredential({
    workloadRunId: workload.runId,
    purpose: "deploy",
    serviceId: release.serviceId,
    environment: release.environment,
    clusterId: target.clusterId,
    namespace: target.namespace,
    allowedActions: ["deployment:update", "deployment:read_status"],
    maxTtlSeconds: 600
  });
}
~~~

**Assumptions to implement in production:** `policies.authorize` must validate repository/workflow/ref/environment claims plus approval matching digest, requester/approver, SoD, expiry, and risk policies. `iam.issueShortLivedCredential` must bind lifetime/authority at the receiver and may require transactions/CAS or single-use release authorization to prevent races and replays. If approval is canceled right as credentials issue, ensure appropriate revocation or risk caps; short TTLs alone do not solve all TOCTOU issues.

Specifically, credential-issuing functions **must not accept** `requestedRole="admin"`, `targetNamespace`, or `allowedActions` lists supplied by the client. If a request body includes such fields, the broker must reject or ignore them and use the approved scope from trusted storage.

## 9. Distinguishing Runtime Permissions from Deploy Permissions

A token might be used for three very different operations:

| Activity | Subject | Illustrative Least Privilege |
| --- | --- | --- |
| Build image | CI builder | Read source/dependencies and write build artifacts |
| Deploy image | CD deployer | Update workload in exact namespace and view rollout status |
| Run application | Application runtime identity | Access exact DB/queue/secrets the app needs |

If a CD deployer can arbitrarily pick a high-privilege runtime service account or mount every tenant's secrets, deploy permission indirectly becomes **data read permission**. Therefore:

- Fix or constrain allowed service accounts inside manifests.
- Block manifests attempting arbitrary privilege escalation via validation/admission.
- Separate IAM for runtime, CI, and CD.
- Never use a cluster admin token as an application secret.
- Enforce resource and tenant authorization in the runtime service; successful deployment does not bypass application authorization.

**Principle:** altering how an application runs and accessing data while it runs are two distinct permission domains, yet escalation paths between them must be evaluated.

## 10. When a Shared Token Cannot Be Eliminated Immediately

Legacy systems may currently depend on a shared token. Replacement requires a phased plan and explicit exit criteria.

### Phase 1 — Inventory and Isolate

- Identify active tokens, their principals, effective IAM permissions, and reachable services/environments/tenants.
- Locate workflows, scripts, runners, and secret stores depending on the token; check visibility in PR and build jobs.
- Use secret scanning and **non-secret-bearing** logs to locate copies or unintended storage places.
- Close unnecessary production access paths from untrusted jobs; narrow token scope if supported by the system.
- Assign technical owners and a replacement schedule. Never copy the old token into new places "to avoid disruption."

### Phase 2 — Create Dedicated Identities and Target Policies

Partition workloads by duty group (build, publish, staging, production, rollback), mapping repository/workflow/ref/environment and target permissions.

Define clear invariants:

~~~text
I1. Pull-request jobs must not receive production credentials.
I2. Staging identities cannot deploy to production.
I3. Service A cannot modify IAM or workloads of service B.
I4. A release deploys only the approved artifact digest and target.
I5. No valid release => no credentials issued.
I6. Every privileged action is traceable to requester,
    workload/run, and target.
I7. Broker/policy/approval store errors must never fail open.
~~~

### Phase 3 — Pilot and Cutover

1. Adopt federation or dedicated identities with short-lived secrets per platform support.
2. Pilot in lower-risk environments using defined `ALLOW` and `DENY` cases.
3. Measure broker/target policy decisions and audits; compare granted permissions against actual need.
4. Migrate workflows one by one to new identities, ensuring jobs no longer rely on the admin token.
5. Time-box parallel running; **never let the old credential remain an indefinite bypass**.
6. Revoke/rotate the old token and invalidate copies where possible; verify jobs can no longer use it.
7. Audit all pipelines, environments, queues, and runners post-cutover; update runbooks.

If a token ever appeared in logs or public sources, treat it as a **credential exposure incident requiring evaluation**; deleting the string from a file does not invalidate copied tokens. Revoke/rotate, inspect anomalous activity, and investigate per your organization's incident response process.

### Phase 4 — Monitor and Periodically Review

Audit wildcard roles, long-TTL credentials, pipelines not using their own identities, expiring tokens, and newly added workflows. Re-review trust policies when renaming repositories, reusable workflows, branches, or environments.

**Reducing static secret counts** is merely one metric; the real objective is curtailing out-of-scope privilege grants and strengthening accountability.

## 11. Revocation, Fail-Closed Behavior, and Emergencies

### 11.1. Revoking Workload Credentials and Permissions

When a repository/workflow is compromised, you must be able to:

- Halt issuing new credentials for the corresponding workload identity.
- Revoke or constrain already-issued credentials if supported by the receiver, or block operations at the target via appropriate controls.
- Disable permissions for the workflow or environment without necessarily halting all independent pipelines.
- Identify affected releases/jobs/runners that used the compromised identity via audits.
- Check credential caches and queued tasks; never honor stale `PERMIT` decisions violating current policy.

If a system cannot revoke issued tokens instantaneously, understand **the exposure window until expiration** and bound scopes tightly. Never promise OIDC or short TTLs guarantee immediate revocation on their own.

### 11.2. Authorization Service Failures

If the broker, policy engine, approval store, or identity source is unavailable:

~~~text
Cannot authenticate workload       -> DENY / service error
Cannot fetch trusted approval      -> DENY / pause deployment
Cannot verify artifact             -> DENY
Wrong-audience / expired token     -> DENY
Target mismatch with approval      -> DENY
Policy returns INDETERMINATE       -> issue no credential
~~~

HTTP status may be `403`/`401`/`503` per contract, yet **no privileged credential may be issued and no side effects may occur without a valid `PERMIT`**.

### 11.3. Break-Glass Is Not Reusing a Shared Admin Token

During severe incidents, an emergency break-glass process may be needed:

- Independent emergency identity, restricted to authorized on-call personnel with strong authentication.
- Scoped permissions, short duration, specific incident justification.
- Immediate alerts, tamper-resistant audits, and post-incident review.
- Revoke immediately after resolution; never share one secret across the entire operations team.

A permanent admin token sitting in a secret manager and shared by all workflows **is not** a safe break-glass mechanism.

## 12. Testing the Elimination of Shared Admin Tokens

### 12.1. Test Matrix

| ID | Case | Expectation |
| --- | --- | --- |
| T01 | PR/fork job requests production credential | `DENY` at broker, zero credentials issued |
| T02 | Staging workflow requests production deploy | `DENY` |
| T03 | Service A job requests editing namespace/service B | `DENY` |
| T04 | Workload token has wrong issuer/audience, invalid signature, or expired | Fails authentication, issues no credential |
| T05 | Unapproved workflow/ref in valid repo | `DENY` |
| T06 | Valid OIDC token but release lacks approval | `DENY` |
| T07 | Approval for digest A, job requests deploy for digest B | `DENY` |
| T08 | Author self-approves when policy requires SoD | `DENY` |
| T09 | Workload requests `cluster-admin` role instead of scoped deploy | Never grants that role, even if self-declared by job |
| T10 | Release token expired or run ID mismatched | `DENY` or rejected per policy |
| T11 | Broker/policy/approval store fails | Fail closed, zero credentials or rollouts |
| T12 | Staging identity revoked while job is queued | Does not honor stale grant against policy |
| T13 | Retired shared admin token used post-cutover | Rejected, performs no operation |
| T14 | Valid release from protected workflow, matching digest and target | `ALLOW` with least-privilege scope |
| T15 | Manifest attempts to escalate runtime rights/change IAM | Blocked by admission/target policy |
| T16 | Concurrent jobs run for same release ID | Does not duplicate rollouts or over-issue credentials |
| T17 | Token or credential accidentally appears in logs | Verify redaction and appropriate incident handling |
| T18 | Valid workload requests credential for wrong tenant | `DENY` per tenant/resource scope |

For every rejected case, verify **zero side effects**: no credentials issued, no jobs launched, no IAM altered, no Deployments changed, no secrets leaked, and no false "success" audit recorded.

### 12.2. Vitest Example Testing the Credential Broker

The snippet below uses **hypothetical** helpers `createFixture`, `broker`, `issuer`, `target`, and `audit`. It cannot run directly without building suitable fixtures.

~~~ts
import { describe, it, expect } from "vitest";

describe("no shared admin token in deployment CI/CD", () => {
  it("refuses credentials for an untrusted pull-request job", async () => {
    const f = await createFixture();
    const issuedBefore = await f.broker.listIssuedCredentials();
    const prToken = await f.issuer.issueTestIdentity({
      repository: "org/shop-api",
      workflow: "pull-request-test",
      ref: "refs/pull/123/merge",
      environment: "test"
    });

    const response = await f.broker.tryExchange(prToken, {
      releaseId: "release-prod-001"
    });

    expect(response.kind).toBe("DENIED");
    expect(await f.broker.listIssuedCredentials()).toEqual(issuedBefore);
  });

  it("does not allow staging identity to deploy production", async () => {
    const f = await createFixture();
    const stagingToken = await f.issuer.issueTestIdentity({
      repository: "org/shop-api",
      workflow: "staging-deploy",
      ref: "refs/heads/main",
      environment: "staging"
    });

    const response = await f.broker.tryExchange(stagingToken, {
      releaseId: "release-prod-001"
    });
    expect(response.kind).toBe("DENIED");
  });

  it("never accepts an admin scope supplied by the requesting job", async () => {
    const f = await createFixture();
    const token = await f.issuer.issueTrustedProductionIdentity();

    const response = await f.broker.tryExchange(token, {
      releaseId: "release-prod-001",
      requestedRole: "cluster-admin" // Deliberately out-of-contract input.
    } as unknown as { releaseId: string });

    if (response.kind === "ISSUED") {
      expect(response.credential.scope).not.toContain("cluster-admin");
      expect(response.credential.scope).toEqual(
        f.expectedMinimalDeployScope
      );
    } else {
      expect(response.kind).toBe("DENIED");
    }
  });

  it("rejects use of the retired shared admin token", async () => {
    const f = await createFixture();
    const before = await f.target.getDeployment("shop-api", "production");

    const result = await f.target.tryDeployWithRetiredToken({
      tokenAlias: "retired-admin-token-fixture",
      artifactDigest: f.artifacts.approvedDigest
    });

    expect(result.kind).toBe("DENIED");
    expect(await f.target.getDeployment("shop-api", "production"))
      .toEqual(before);
  });
});
~~~

In the third test, the type cast is solely to **simulate out-of-contract input at runtime**; the server must validate the body before processing and ignore any job-declared scope. In real systems, verify outcomes at both **the broker and target**, not just controller responses. The fourth test must run with a revoked test credential in an authorized environment—never embed real production tokens in fixtures or logs.

### 12.3. Invariant and Regression Testing

A strong test suite maintains **security invariants**:

~~~text
NoUntrustedPRProductionCredential
NoCrossEnvironmentCredential
NoCrossTenantOrServiceAccess
NoMutableArtifactApprovalReuse
NoRoleEscalationFromDeploy
NoCredentialOnEvaluationError
NoUseOfRetiredSharedToken
EveryPrivilegedActionIsAttributable
~~~

Check both nominal IAM permissions and **effective permissions**, including role inheritance, permission groups, wildcards, ability to swap runtime service accounts, secrets, and IaC-managed resources. Re-enabling an old `ADMIN_TOKEN` in an auxiliary script to "quickly fix the pipeline" must be treated as a regression.

## 13. Auditing, Observability, and Operational Metrics

To know who, which job, and which permission truly executed a deployment, correlate:

| Audit Field | Purpose |
| --- | --- |
| `releaseId` / `requestId` | Tie credential issuance to a specific release |
| Human requester / approver | Trace human accountability and SoD |
| Workload issuer / repository / workflow / ref / run ID | Identify which authenticated job requested access |
| Non-sensitive subject and credential ID | Distinguish issued credentials without logging token values |
| Action, target service, environment, tenant, namespace | Confirm granted and used scope |
| Artifact digest | Verify deployed version |
| Policy revision, decision, reason code | Reconcile allow/deny criteria |
| Issue/expiry/revocation timestamps | Investigate credential validity windows |
| Target outcome and correlation ID | Link broker, CD, and cloud/cluster |

**Never record access tokens, OIDC tokens, refresh tokens, secret keys, or cookies in audits.** Log safe credential identifiers, run IDs, and verified attributes sufficient for investigations.

Useful observability metrics: count of remaining long-lived credentials, count of wildcard-privileged identities, count of shared-token rejections post-cutover, ratio of tightly scoped credentials issued, expired-credential usage attempts, revocation latency, policy-blocked deployments, and releases lacking correlation IDs.

Never use "number of static secrets deleted" as the sole metric. A single workload identity still holding `cluster-admin` across all namespaces poses huge risk.

## 14. Case Study

An e-commerce platform has three services: `checkout`, `catalog`, and `billing`. Currently all pipelines share a repository secret `ADMIN_TOKEN` to execute cloud/Kubernetes commands:

- The token can modify all services across staging and production.
- Workflows from multiple branches can be triggered manually.
- Build and deploy jobs share the same self-hosted runner.
- Anyone with merge access to the development branch can edit workflow files.
- Operations saves approvals in chat, referencing only the `latest` tag.
- Whenever a deploy hits a permission error, the team copies the token into a new script to work around it.

**Practice requirements:**

1. Analyze at least five consequences of the shared admin token across **blast radius, tenant/environment, secret sprawl, audit, and revocation**.
2. Build an identity/permission matrix separating build, artifact publish, staging deploy, production deploy, and rollback.
3. Design a trust policy for the production workload: which claims and context must be verified? Which claims must never come from self-declared environment variables?
4. Construct an approval schema binding service, target, digest, requester, approver, expiry, and SoD rules.
5. Propose how to restrict target IAM/Kubernetes permissions so the `checkout` workload cannot modify `billing` or create admin roles.
6. Describe how to handle queued jobs when an operator's permission or approval is revoked.
7. Plan the migration, revocation of the old token, verification that no workflow depends on it, and incident response if the token ever appeared in logs.
8. Write at least eight tests, including valid `ALLOW` cases and `DENY` cases for PRs, wrong environment, wrong service, wrong digest, self-approval, broker errors, and reusing the old token.

**Comparison hint:** separate CI/CD, assign distinct identities per workload type, have the broker verify signed OIDC claims and release approvals, issue short-lived credentials per exact service/namespace, protect environments and refs, and deploy via immutable digests. Revoke the shared token post-cutover; test from both broker and cloud/cluster sides and reconcile audits against real actions.

## 15. Key Takeaways

**Avoiding a shared admin token** is an authorization architecture requirement, not merely a secret-hygiene tip. A single credential spanning multiple pipelines and environments erases duty boundaries, inflates incident blast radius, and hampers revocation and auditing.

Use **verified workload identities**, **short-lived and narrowly scoped credentials**, separate CI from CD permissions, protect approvals/artifacts/targets, and enforce permissions at both the broker and deployment target. Always evaluate **subject – action – resource – context** server-side, refuse access when evidence is incomplete, and verify via tests that legacy tokens or out-of-scope jobs **cannot trigger unauthorized side effects**.
