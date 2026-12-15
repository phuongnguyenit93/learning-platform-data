# Secret Access Policy: Controlling Access to Secrets in CI/CD

## 1. Why Does CI/CD Need a Dedicated Secret Access Policy?

A CI/CD pipeline performs many tasks: fetching dependencies, running tests, building images, signing artifacts, deploying to staging/production, and sometimes executing database migrations. Certain steps need **secrets** such as container registry credentials, signing system tokens, encryption keys, service accounts, or database connection details. If every workflow can read every secret, a single malicious pull request or compromised runner can expose production-privileged credentials.

**Secret access policy** is the set of rules specifying **which subject may retrieve or use which secret, for what action, in which environment/context, and for how long**. In CI/CD, subjects are not just developers: they include workflow runs, jobs, runners, workload identities, deployment service accounts, and callers to a secret manager.

Example: `test-pr` running code from a fork pull request **must not** read `production/db-password`. Conversely, a `deploy-prod` workflow from a protected branch, after production approval and via a verified workload identity, may read a specific deployment secret. That permission does not automatically extend to another tenant's secrets, IAM changes, or other accounts.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, every authorization decision evaluates **subject, action, resource, and context**. We use RBAC to restrict pipeline administrators' roles, ABAC to evaluate branch, environment, workflow, approval, and run state, enforce per-secret/tenant permissions at the server, audit, and test privilege-escalation paths.

**Authentication differs from authorization:** a valid OIDC token proves the workload's identity per the issuer; it **does not by itself prove** the workload is permitted to read `production/payment-signing-key`. The secret manager or secret broker must still evaluate policy for action `secret:read` on the target secret.

## 2. Threat Model: Assets, Actors, and Trust Boundaries

Assets to protect include **secret values**, the privileges those secrets confer, sensitive metadata, access logs, secret broker credentials, and artifact release systems. Entry points span pull requests, workflow dispatches, runners, plugins/actions, build scripts, deployment APIs, secret managers, and runtime applications.

```mermaid
flowchart LR
    A[Developer / PR contributor] -->|Commit / workflow trigger| B[Source control + CI control plane]
    B -->|Signed run identity / OIDC| C[CI job / isolated runner]
    C -->|Identity assertion, secret reference| D[Secret broker / vault PEP]
    D --> E[PDP: subject/action/resource/context]
    E -->|ALLOW / DENY / ERROR| D
    D -->|Secret only when ALLOW| C
    C -->|Short-lived deploy credential| F[Deployment target / cloud API]
    C -->|Build output| G[Artifact registry]
    H[Policy registry / approvals] --> E
    I[(Secret store)] --> D
```

Critical boundaries:

| Boundary | False Assumption | Protection Requirement |
|---|---|---|
| Contributor → repository/workflow | "If a commit is in the repo, it's trustworthy." | Branch protection, reviews, workflow permissions, no production secrets in untrusted PRs. |
| CI control plane → runner | "A job named `deploy-prod` means a real production workflow." | Verify claims from trusted issuer: repo, ref, workflow, environment, run, and audience. |
| Runner → secret manager | "Network access or a token means permission to read any secret." | Authentication **and** authorization by identity, action, secret ID, environment/tenant. |
| Runner → action/dependency | "Third-party actions only run what's declared." | Pin/review dependencies, restrict tokens and environment exposure, isolate runners. |
| Secret manager → application/deploy | "Once fetched, a secret can be used forever." | Short-lived credentials, minimal scope, lifetimes, and rotation/revocation. |
| Build → artifact/log/cache | "Build outputs contain no secrets." | Prevent writing secrets into image layers, logs, artifacts, caches, test reports, and provenance. |

**Assumed attacker:** can open a pull request, edit a build file, alter workflow inputs, read public outputs, and try triggering jobs that hold secrets. Another attacker might compromise a runner or alter a third-party action. When modeling, clearly separate what an attacker can control from claims that only the CI issuer/secret manager may attest.

## 3. Classifying Secrets and Defining Lifecycles

Not every credential must be stored as a long-lived secret. Prefer **short-lived tokens or credentials issued per workload identity**; for secrets that cannot be replaced by identity federation, use a secret manager with versioning, rotation, and auditing.

| Type | Example | Preferred Management Approach |
|---|---|---|
| Cloud deployment credential | Tokens calling deploy APIs, AssumeRole credentials | OIDC federation / short-lived credentials scoped by account/role/environment. |
| Database credential | Migration passwords or test DB credentials | Dynamic short-lived credentials or secret manager; least-privilege roles, staging/prod separated. |
| Signing key | Release/artifact signing keys | KMS/HSM or usage-restricted signing service; avoid placing raw private keys on runners. |
| Registry token | Push/pull images or packages | Separate push/pull rights, repo-specific scope, short-lived tokens when supported. |
| SaaS/API key | External service tokens | Secret manager, restricted endpoints/scopes, rotation, and egress controls. |
| Webhook secret | Callback/event verification | Stored separately per environment, MAC verification, and key rotation support. |
| Test fixture | Non-sensitive demo data | Never use production credentials; dummy data need not become secrets. |

A **secret reference** like `prod/reporting/db-migrator` is a resource identifier for policy evaluation, not the secret value itself. Secret values must not appear in Git, IaC state, build configs, PR comments, or error messages. Even if secrets are encrypted in a repository, examine who holds decryption rights and when plaintext enters the runner; encryption at rest does not eliminate risks during use.

## 4. Permission Model: Subject, Action, Resource, Context

A strong policy evaluates all four dimensions together:

| Component | CI/CD Example | Why Needed? |
|---|---|---|
| **Subject** | `repo=company/payment-api`, `workflow=deploy.yml`, `run_id=852`, `workload_identity=deploy-prod` | Avoid granting access to all workflows or all accounts in the same repo. |
| **Action** | `secret:read`, `secret:rotate`, `secret:write`, `secret:delete`, `secret:grant`, `key:sign` | Reading a secret does not imply modifying/deleting it or changing access policies. |
| **Resource** | `prod/payment-api/deploy-token`, specific tenant/project/service | Avoid `prod/*` wildcards and cross-tenant privileges beyond need. |
| **Context** | Branch, commit/ref, protected environment, approval, token audience, TTL, run status | Ensure secrets are used only in approved release flows. |

### RBAC for Humans, ABAC for Workflows

RBAC may let `release-manager` **approve deployments**, `security-admin` **edit secret policies**, and `auditor` **view access metadata/logs**. Someone approving deployments does not automatically gain permission to read secret values on their personal laptop.

ABAC expresses that a job may read a secret only when simultaneously satisfying: **right repo**, **right workflow**, **protected ref**, **production environment with valid approval**, **unexpired identity assertion**, **secret belonging to the right service/tenant**, and **action=secret:read**. These conditions must originate from trusted claims/governance sources; request bodies or pipeline-set environment variables like `IS_PRODUCTION_APPROVED=true` **are not evidence**.

### Object and Tenant Permissions

Even when two secrets both belong to `production`, the `billing-api` job must not read `identity-api` secrets without explicit authorization. In multi-tenant SaaS, a runner or deployment service might technically handle multiple tenants, yet policies must bind `authorized_tenant_id` to `secret.tenant_id` and the tenant assigned to the job. A tenant ID chosen by a workflow input parameter must never become authorization by itself.

## 5. Sample Policy: Only the Production Workflow Reads a Narrow Secret

The example below is an **illustrative DSL explaining design**, not runnable configuration for GitHub Actions, Vault, AWS IAM, Google Cloud IAM, Azure, or OPA. Real systems must map these conditions into the policy mechanisms supported by their secret manager/identity provider.

```yaml
policy_id: cicd.secret.read
policy_version: v4
effect: allow
subject_match:
  workload_issuer: https://ci.example.test/oidc
  repository: company/payment-api
  workflow: .ci/deploy-production.yml
action_match:
  exact: secret:read
resource_match:
  secret_path: production/payment-api/deploy-credential
  environment: production
conditions:
  all_of:
    - oidc_audience_equals: secrets-broker
    - ref_equals: refs/heads/main
    - protected_environment_approved: true
    - run_status_equals: ACTIVE
    - credential_expires_before_seconds: 900
    - subject_and_secret_tenant_match: true
default_effect: deny
```

`credential_expires_before_seconds: 900` here bounds the **permitted issuance TTL** for a new credential (15 minutes)—**not** a claim that checking token `exp` alone proves safety. For long-running workflows, implement valid renewal, revocation, and session binding rather than issuing perpetual secrets to avoid refreshing.

**Verify full claims and semantics:** `repository`, `workflow`, `ref`, `environment`, `aud`, and `run_status` are trustworthy only when verified by the secret broker/IdP against the CI issuer and control plane. Even with valid claims, the environment can be abused if users can freely edit trusted workflows or self-approve production. Policies must account for permissions to **edit workflows, branches, environment rules, and approvals**.

### Secret Read Request Flow

```text
1. CI run is created from a controlled ref/workflow.
2. Runner obtains an OIDC assertion targeting the right secret broker.
3. Broker verifies issuer, signature, audience, expiry, replay/session claims.
4. Broker resolves identity and secret metadata from trusted sources.
5. PDP evaluates subject/action/resource/context + tenant + policy version.
6. PEP blocks DENY/ERROR; on ALLOW, returns scoped/TTL-bounded credential.
7. Audit read/credential issuance event without logging secret value.
8. Credential expires or is revoked; runner cleans up environment.
```

## 6. OIDC Federation and Authorizing CI Runners

Instead of storing a long-lived cloud access key as `CLOUD_ACCESS_KEY` in CI, use **OIDC workload identity federation**: CI issues a short-lived assertion to the job, and the cloud/secret broker verifies that identity before issuing **scoped temporary credentials**. This pattern is common, yet secure only when trust relationships are tightly configured.

Key claims/constraints:

- **Issuer (`iss`) and audience (`aud`):** accept tokens only from trusted CI issuers and intended for the right resource server. Tokens minted for API A must not be accepted by secret broker B.
- **Subject/job context:** bind repository, branch/ref or protected environment, and workflow/job identity as supported by issuer and provider. Never rely on user-editable display names.
- **Lifetime and token type:** check `exp`, `nbf`, `iat` if present, token type, and suitable constraints. Guard against replays or bound usage windows.
- **Cloud role permissions:** federation proves who the workload is, yet the cloud role must carry only least-privilege permissions for relevant secrets/resources.
- **Approval and provenance:** conditions hold only if branch/environment protections genuinely restrict who can trigger, edit workflows, or approve deployments.

**Note:** permission to request an OIDC assertion **does not automatically grant cloud permissions**. The receiving side must enforce trust conditions and IAM policies. Conversely, an overly broad cloud trust role like "any run from any repository in the organization" can leak production secrets even with OIDC enabled.

### Illustrative Workflow: Separating PR Checks from Production Deploy

Pipeline pseudocode close to common CI YAML (must be adapted per platform):

```yaml
workflows:
  pull_request_checks:
    source: pull_request
    environment: untrusted
    permissions: [source:read]
    secrets: []
    steps:
      - test_without_production_credentials
      - static_analysis

  production_deploy:
    source: protected_main_branch
    environment: production
    required_approval: true
    permissions: [source:read, oidc:request]
    steps:
      - verify_artifact_provenance
      - exchange_oidc_for_short_lived_cloud_role
      - fetch_only_required_deploy_secret
      - deploy_prebuilt_immutable_artifact
      - revoke_or_allow_short_credential_to_expire
```

**This is a conceptual workflow, not a valid schema for any specific CI.** In GitHub Actions, for example, `id-token: write` lets a job request an OIDC token; it **is not** default secret access and does not replace cloud trust policies. Protected environments and branch protections must be configured in the control plane, not merely written as an editable `required_approval: true` field in a file.

Fork PRs, untrusted dependencies, and PR scripts must run under identities **with no permission to fetch production secrets**. Never execute unreviewed code in a job whose environment already holds secrets. Build and deployment can be split: build artifacts without production credentials, then post-review use the deploy identity for verified immutable artifacts.

## 7. Enforcing PEP/PDP at the Secret Broker: TypeScript Example

The snippet below illustrates **the server receiving secret read requests**, not client-side self-authorization. Adapters are hypothetical, not a complete TypeScript application.

```ts
type VerifiedWorkload = {
  issuer: string;
  repository: string;
  workflow: string;
  ref: string;
  runId: string;
  environment: string;
  tenantId: string;
};

type SecretMetadata = {
  id: string;
  tenantId: string;
  environment: string;
  owningService: string;
  enabled: boolean;
};

type Decision = {
  effect: "ALLOW" | "DENY" | "ERROR";
  reasonCode: string;
  policyVersion: string;
};

async function obtainScopedSecret(
  oidcAssertion: string,
  requestedSecretId: string,
  requestId: string
) {
  // Authentication: verifier checks issuer, audience, signature, expiry,
  // token profile, and claim origin; never trust self-declared run/repo headers.
  const workload: VerifiedWorkload = await workloadIdentity.verifyOidc(
    oidcAssertion, { expectedAudience: "secrets-broker" }
  );

  // Resource ID in request is untrusted input.
  // True secret metadata and tenant come from server-managed catalog.
  const secret: SecretMetadata | null =
    await secretCatalog.getTrustedMetadata(requestedSecretId);
  if (!secret) throw new NotFoundError();

  let decision: Decision;
  try {
    decision = await policyEngine.evaluate({
      subject: workload,
      action: "secret:read", // assigned by broker per endpoint
      resource: secret,
      context: await deploymentControlPlane.getVerifiedRunContext({
        issuer: workload.issuer,
        runId: workload.runId
      })
    });
  } catch {
    decision = {
      effect: "ERROR", reasonCode: "POLICY_UNAVAILABLE",
      policyVersion: "unknown"
    };
  }

  // Block tenant/env mismatch independently of infrastructure role grants.
  if (workload.tenantId !== secret.tenantId ||
      workload.environment !== secret.environment || !secret.enabled) {
    decision = {
      effect: "DENY", reasonCode: "SECRET_SCOPE_MISMATCH",
      policyVersion: decision.policyVersion
    };
  }

  await authorizationAudit.record({
    requestId,
    runId: workload.runId,
    repository: workload.repository,
    action: "secret:read",
    secretId: secret.id,
    tenantId: secret.tenantId,
    effect: decision.effect,
    reasonCode: decision.reasonCode,
    policyVersion: decision.policyVersion
  });

  if (decision.effect === "ERROR") throw new ServiceUnavailableError();
  if (decision.effect !== "ALLOW") throw new ForbiddenError();

  // Vault must also bind broker identity and resource scope, preventing
  // confused deputy if the broker holds broad infrastructure credentials.
  return secretVault.issueScopedCredential({
    brokerIdentity: await workloadIdentity.currentBrokerIdentity(),
    workload,
    secretId: secret.id,
    tenantId: secret.tenantId,
    maxTtlSeconds: 900
  });
}
```

Mandatory points for real implementations:

- `getVerifiedRunContext` must pull run status, approvals, and environment from a **trusted control plane**, not JSON submitted by the runner.
- The PDP must genuinely evaluate repository/workflow/ref, action, secret, tenant, environment, approval, and duration. TypeScript interfaces **do not validate runtime data**.
- `issueScopedCredential` is illustrative: if the secret manager backend does not mint dynamic credentials, use a policy-controlled read path and return no unnecessary secrets. Libraries must avoid logging/caching values and protect transport channels.
- The broker's vault access permissions must be limited per administration, auditing, and usage conditions; prevent a broker bug from reading every secret via an omnipotent credential.
- If entitlements/secret metadata/approvals change between PDP and vault, apply **point-of-use checks or transactions/version binding** to reduce TOCTOU.

Never treat an `ALLOW` computed inside a runner or workflow YAML as proof for the secret manager to release a secret. **The real PEP must sit server-side**, before secret values or credentials enter untrusted environments.

## 8. IAM Policy Example for Narrowly Scoped Secret Access

A workload may receive infrastructure permissions solely to retrieve one specific secret. Illustrative AWS IAM identity policy example:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadDeploySecretOnly",
      "Effect": "Allow",
      "Action": ["secretsmanager:GetSecretValue"],
      "Resource": [
        "arn:aws:secretsmanager:ap-southeast-1:111122223333:secret:prod/payment-api/deploy-credential-ABC123"
      ]
    }
  ]
}
```

The ARN and account above are **fictional examples**; substitute vetted real resources. Effective permissions in AWS also depend on identity/resource policies, permissions boundaries, SCPs/RCPs, session policies, and explicit denies under the applied model. If the secret uses a customer-managed KMS key, grant only matching KMS permissions with key policies/conditions; never grant `kms:*` just to resolve a secret read error.

**Secret access policy is more than an IAM statement:** role trust must bind the exact OIDC/CI workload identity; secret resources must be managed by service, environment, and tenant; actions like `PutSecretValue`, `UpdateSecret`, `DeleteSecret`, and `PutResourcePolicy` should not accompany `GetSecretValue`. Organizations must inspect escalation paths via creating new roles, altering policies, changing tags, or modifying trust relationships.

## 9. Preventing Secret Leakage in Runners, Logs, Artifacts, and Caches

**Least privilege is insufficient** if a secret is handed to a job executing untrusted code. Once a step has a secret in its environment, scripts in the same step/job, dependencies, or compromised actions can read it. Separate permissions and execution lifecycles:

| Leakage Channel | Example | Control |
|---|---|---|
| Stdout/stderr logs | `set -x`, printing env, exceptions containing URLs with passwords | Disable verbose tracing in sensitive steps; redaction, keep secrets out of command arguments. |
| Build artifacts/images | Secret `COPY`ed into image or exported into metadata | Never embed secrets in image layers; inject at runtime via identity/secret store. |
| CI caches | Caching home directories containing credentials or cloud configs | Never cache credentials/tokens; restrict cache scopes and guard against cache poisoning. |
| Test reports/screenshots | Screenshots capturing secrets | Use synthetic fixtures; strip sensitive data from test artifacts. |
| Runner filesystem | Key files left in workspaces/shared runners | Ephemeral runners, cleanup, file permissions, and isolation; avoid reusing runners across trust levels. |
| PR/review outputs | Bot comments showing plans containing secrets or tokens | Never make plans/configs with secrets public; sanitize reports and restrict artifact access. |
| Third-party dependencies/actions | Build script exfiltrating secrets | Pin/review dependencies, restrict network egress, separate untrusted builds from trusted deploys. |
| IaC state | State holding secrets despite `sensitive` flags | Encrypted backends, RBAC, locking, retention, restricted state reads; avoid raw secrets where possible. |

Never rely solely on **CI secret masking**: masking generally matches known literal strings and misses transformed, encoded, split, or file-written values. Putting secrets in environment variables also fails to protect against processes permitted to read the environment or other code in the same job. **Not supplying secrets to untrusted code** is the far stronger boundary.

### Build-Time vs. Runtime: Where Should Secrets Live?

- **Build-time:** typically needs only short-lived credentials to fetch private dependencies or sign artifacts. Avoid putting secrets into build args/layers/caches; build-system secret mounts must be configured properly so secrets never persist into artifacts.
- **Deploy-time:** use a workload identity scoped to deploying one environment, never a shared admin token across all repos.
- **Runtime:** applications fetch secrets via their own workload identities when running, rather than baking production passwords into container images. Service/tenant workload permissions still require separate enforcement.

In multi-tenant systems, a secret shared across all tenants enlarges the blast radius. Where appropriate, partition secrets and permissions by tenant/service, establish explicit namespaces/ownership, and restrict bulk credential issuance paths.

## 10. Rotation, Revocation, and Secret Exposure Incidents

Secrets need an **operational lifecycle** from creation, granting, usage, rotation, and revocation to deletion. For dynamic credentials, prefer short TTLs and workload-identity re-issuance; for long-lived keys/passwords, maintain rotation schedules with non-disruptive cutovers.

A typical rotation workflow:

1. Identify the secret, owner, dependent services, environments, and mandatory revocation deadlines.
2. Issue a new credential/key version in the secret manager without writing plaintext to repos or logs.
3. Distribute via verified identities and policies; allow gradual consumer cutover if the backend supports overlapping versions.
4. Confirm apps/jobs use the new credential; monitor authentication errors and lagging consumers.
5. Revoke or disable the old version by the committed deadline; minimize overlap windows.
6. Audit policy edits, requesters/approvers, and outcomes; verify no old credentials linger in runners/caches/artifacts.

**When secret exposure is suspected**, merely deleting the value from Git or editing a CI variable **is insufficient**. Revoke/rotate at the issuer, assess which permissions could have been abused, inspect logs/audits, purge credentials from artifacts/caches, and control re-issuance. Deleted commits can still exist in repository history and caches. For signing keys, remediation plans must also evaluate trust in previously signed artifacts.

### Short-Lived Credentials Do Not Solve Everything Automatically

A 15-minute token can be abused immediately upon leakage. Therefore restrict scope, audience, target resource, token-request source, and egress, and monitor anomalies; sensitive permissions require revocation/session invalidation or time-window limits. Never bump TTLs to many hours just because a pipeline runs long; split jobs, perform controlled renewals, or fetch credentials only at the exact step needed.

## 11. CI/CD Supply Chain and Confused Deputy

A production workflow authorized to read secrets can become a **confused deputy** if a lower-privileged user controls inputs causing it to act with its strong credentials on their behalf. Example:

```text
User has permission to open PRs but not to deploy production.
  -> Edits build script in PR to read secret environment variables.
  -> Misconfigured workflow runs PR using deployment identity.
  -> Script exfiltrates secret over network to external endpoint.
```

Or a user triggers `workflow_dispatch` with input `target_environment=production`, and the pipeline selects secrets from that input without checking environment deploy permissions. The problem is not YAML syntax validity, but **the authorization boundary** from triggering user to secret-accessing job.

Critical guardrails:

- Never run unreviewed PR/fork code in jobs holding production credentials. Never let privileged workflows check out and execute arbitrary PR code.
- Protect workflow files, branches, environments, and approval rules; restrict who may edit them.
- Separate untrusted code build/test from deploying immutable artifacts post-review; avoid re-fetching source from mutable branches after approving a specific artifact.
- Pin and vet actions, plugins, images, and dependencies; verify provenance before deploying.
- Restrict network egress on runners holding secrets and restrict runner/cloud role permissions; never treat runner isolation as the sole safeguard.
- Secret brokers enforce authorization on every request: authenticated identity **plus** resource/action/tenant/context policies.

Even with sound policies, an actor permitted to **edit secret authorization policies** could expand their own access. Hence enforce separation of duties: policy/role editors, production approvers, and secret-reading workloads should not default to the same privilege set.

## 12. Audit, Monitoring, and Policy Governance

Strong audits must answer: **which human or workload requested which secret, for what purpose, with what result, from which workflow/run, and under which policy version?** Never (and no need to) log secret values.

```json
{
  "event_type": "SECRET_ACCESS_DECISION",
  "occurred_at": "2026-11-28T09:15:00Z",
  "request_id": "req-908",
  "subject_type": "ci_workload",
  "repository": "company/payment-api",
  "workflow": ".ci/deploy-production.yml",
  "run_id": "run-852",
  "environment": "production",
  "tenant_id": "tenant-A",
  "action": "secret:read",
  "secret_id": "production/payment-api/deploy-credential",
  "decision": "DENY",
  "reason_code": "WORKFLOW_NOT_APPROVED",
  "policy_id": "cicd.secret.read",
  "policy_version": "v4",
  "enforcement_point": "secrets-broker",
  "enforcement_result": "BLOCKED"
}
```

Distinguish **authorization decision logs** from **secret issuance/use logs**: the PDP may return `ALLOW` while the downstream secret manager fails; or an issued credential might later be misused. Correlate events via non-sensitive request/run/credential IDs without **logging tokens/secrets**. Permissions to view audit logs, edit secret policies, export logs, and list secret metadata also require RBAC and tenant scoping.

Signals to watch: `DENY` counts for production secrets from PR runners, issuer/audience mismatches, secrets read outside deployment windows, unfamiliar workflows reading many secrets, overly broad role grants, policy evaluator failures, credentials issued without matching approved releases, and overdue rotations. Alerts must account for normal baselines to avoid alert fatigue; a single `DENY` is not automatically an attack.

## 13. Testing Secret Access Policies

Test **policy units**, **identity/secret manager integration**, and **end-to-end pipelines**. A unit test where PDP returns `DENY` is insufficient if the runner already had the secret injected in its environment beforehand, or if the workflow ran with a privileged token via another route.

| Scenario | Outcomes to Verify |
|---|---|
| Deploy from exact repo/ref/workflow with valid production approval | Reads only authorized secret; right scope/TTL. |
| Fork PR requests production secret | `DENY`; no credential in environment, logs, artifacts, or caches. |
| Valid OIDC token with wrong audience | Secret broker rejects, issues no credentials. |
| Altered repository, workflow, branch/ref, or environment claim | Cannot read out-of-scope secrets; verify claims are checked. |
| Unauthorized user supplies `target_environment=production` input | Cannot select production identity/secrets via input alone. |
| User edits workflow files or environment rules without authority | SCM/CI control plane blocks or requires proper role approval. |
| Tenant A workflow requests tenant B secret | `DENY` even if runner has network access to secret manager. |
| Read-only job attempts rotate/delete/grant | `DENY`; secret metadata/values unchanged. |
| Runner receives cloud role broader than policy | Integration test proves IAM boundary blocks; review secret broker risk. |
| Approval revoked, run canceled, or token expired | No new credentials issued; active sessions honor revocation contract. |
| Secret manager/PDP/entitlement resolver fails | Fail closed; no fallback to default allow or unverified stale secrets. |
| Policy version updated to revoke read access | Caches/leases do not reuse `ALLOW` outside contract; version audited. |
| Build step writes secret into logs, images, or caches | DLP/secret scanning or artifact inspection catches and fails pipeline; leaked credentials rotated. |
| Build code contains malicious dependency/action | Job holds no production secrets; network and identity scopes bound blast radius. |
| Secret rotation while deployment runs | Consumers switch to new version cleanly; old credentials expire on schedule. |
| Secret admin self-grants read access to sensitive secrets | Enforces separation of duties, policy reviews, and auditing. |

### Table-Driven Policy Unit Test Example

The snippet below shows expectations for a system-implemented evaluation function; it is not a complete library:

```ts
import { describe, it, expect } from "vitest";
import { evaluateSecretAccess } from "./secret-access-policy";

const base = () => ({
  subject: {
    issuer: "https://ci.example.test/oidc",
    repository: "company/payment-api",
    workflow: ".ci/deploy-production.yml",
    ref: "refs/heads/main",
    tenantId: "tenant-A"
  },
  action: "secret:read",
  resource: {
    id: "production/payment-api/deploy-credential",
    environment: "production",
    tenantId: "tenant-A"
  },
  context: { audience: "secrets-broker", approved: true, runActive: true }
});

describe("cicd.secret.read@v4", () => {
  it("ALLOWS valid approved production workflow", () => {
    expect(evaluateSecretAccess(base()).effect).toBe("ALLOW");
  });

  it.each([
    ["repository", "untrusted/repo"],
    ["workflow", ".ci/test-pr.yml"],
    ["ref", "refs/heads/unreviewed"]
  ] as const)("DENIES when subject.%s changes", (field, value) => {
    const request = base();
    request.subject[field] = value;
    expect(evaluateSecretAccess(request).effect).toBe("DENY");
  });

  it("DENIES on tenant mismatch", () => {
    const request = base();
    request.resource.tenantId = "tenant-B";
    expect(evaluateSecretAccess(request).effect).toBe("DENY");
  });

  it("DENIES when production approval is missing", () => {
    const request = base();
    request.context.approved = false;
    expect(evaluateSecretAccess(request).effect).toBe("DENY");
  });

  it("DENIES when action is secret:delete", () => {
    const request = base();
    request.action = "secret:delete";
    expect(evaluateSecretAccess(request).effect).toBe("DENY");
  });
});
```

**Note on test samples:** these fixtures assume **trusted, post-verification claims and context**. Integration tests must also verify callers cannot self-set `approved=true`, `repository=company/payment-api`, or use the wrong `aud` and be trusted by the broker. In real policies, verification errors or `unknown` attributes may yield `ERROR`/`INDETERMINATE` instead of `DENY`; the PEP must block both.

### Avoiding "Green Tests While Production Still Leaks Secrets"

Beyond `expect(effect)`, verify **end effects**: credentials are genuinely not issued, secrets are absent from untrusted process environments, zero successful `GetSecretValue` events occur, artifacts/caches contain no secrets, and cloud roles cannot directly read resources by bypassing the broker. These negative tests matter for both **BFLA** (unauthorized secret management/rotation functions) and **BOLA/IDOR** (swapping secret IDs to read other objects).

## 14. Practice Lab: Could a PR Read Production Secrets?

A project has three jobs:

```text
job: test-pr
  trigger: pull_request (including forks)
  steps: checkout PR code, npm test

job: build-release
  trigger: push to main
  steps: checkout source, build and publish artifact

job: deploy-prod
  trigger: manual workflow dispatch
  input: target_environment
  steps: checkout source, get cloud credential, read db-migrator password,
         migrate database, deploy image
```

Currently all three jobs share a single `CI_ADMIN_TOKEN` permitted to read all secrets across both staging and production. `deploy-prod` takes the environment from caller input and requires no reviewers.

**Questions:** identify at least six flaws/risks and propose a safer permission design. What test cases are needed before enabling the new pipeline?

**Suggested solution:** (1) `test-pr` executes untrusted code while holding an admin token; (2) one shared token magnifies blast radius; (3) secrets are not separated by environment/tenant; (4) token permissions exceed job needs; (5) input selecting production does not prove the caller can deploy; (6) lacks branch/environment approvals; (7) raw DB secret placed on runner instead of short-lived credentials/appropriate identity; (8) hard to audit which workload used the token. Fix by giving PR jobs **no production secrets**, building immutable artifacts without production credentials, deploying production via protected environment + approval + strict OIDC trust, IAM/vault policies per action/resource/tenant, short-TTL credentials, and audits. Test fork PRs, unknown workflows/refs, unauthorized callers, wrong-audience tokens, cross-tenant secrets, canceled runs, policy failures, revoked roles, and scanning logs/artifacts/caches to confirm zero leaks.

## 15. Checklist Before Granting Secrets to a Pipeline

1. **Trusted workload identity:** CI issuer, repository, workflow, protected ref/environment, run context, and audience are server-verified.
2. **Least privilege:** separate read/use/rotate/manage actions; scope resources to exact secret, service, tenant, and environment; default deny.
3. **Separate trust levels:** PRs, forks, and unreviewed code receive no production secrets; deployments run with dedicated identities and approvals.
4. **Prefer short-lived credentials:** OIDC federation and secret managers, minimizing long-lived access keys; keep raw signing private keys off runners when KMS/HSM is viable.
5. **Prevent bypasses:** PEP at secret broker/cloud API, never trust workflow/runner inputs; IAM trust, policies, and workflow edit permissions all controlled.
6. **No auxiliary leaks:** never print secrets in logs or store them in images, caches, artifacts, test reports, Terraform state, or workflow outputs.
7. **Clear lifecycle:** owners, versions, rotation, revocation, expiry, credential reuse rules, incident response, and post-run cleanup.
8. **Accurate auditing:** log workload/run, action, secret ID, scope, decision, reason, and policy version; never log secret values.
9. **Test failures and unauthorized paths:** wrong-audience tokens, untrusted PRs, different tenants, different secrets, revoked grants, PDP timeouts, privileged roles, and unauthorized pipeline edits.

**Secret access policy** turns credential usage in CI/CD from "if an environment variable exists, read it" into **an explicit authorization decision with clear subject, action, resource, and context**. Only when workflow identities are trustworthy, policies pinpoint exact secrets, PEPs enforce server-side, and logs/artifacts/runners are controlled can pipelines deploy software without turning production credentials into an escalation path.
