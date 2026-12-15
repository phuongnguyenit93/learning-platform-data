# Runner Identity: Identity and Permissions of CI/CD Runners

In a CI/CD pipeline, source code is fetched, tests are executed, artifacts are built, registries are accessed, infrastructure is deployed, or database migrations are run. These tasks are typically executed automatically by a **runner**—a process/machine executing jobs. If a runner, job, or the token a job receives has overly broad permissions, malicious code entering the pipeline via dependencies, pull requests, or workflow configurations can escalate into access to cloud accounts, repositories, secrets, or production environments.

**Runner identity** concerns how to identify **the entity executing a job, prove which trusted workflow/source the job belongs to, map it to least-privilege permissions, and manage the entire lifecycle of that identity**. This differs from simply installing a CI agent or naming a runner `production-runner`.

This lesson belongs to the **CI/CD** chapter of the **`SECURITY_AUTHORIZATION_FUNDAMENTALS`** module. Learners apply the **subject – action – resource – context** model, distinguish authentication from authorization, use RBAC/ABAC, enforce object-level and tenant permissions, enforce at the server/control plane, manage policies, audit, and test privilege-escalation paths. The running example is a pipeline building and deploying the `billing-api` service to staging and production environments of a multi-tenant system.

## 1. Which Identities Comprise Runner Identity?

First, separate the entities often lumped together under "runner":

| Identity | Who/What Does It Represent? | Example | Risk if Conflated |
| --- | --- | --- | --- |
| **Triggering actor** | User or bot creating commits, opening PRs, clicking dispatch | Developer opening a PR | Assuming the PR author holds the job's cloud permissions |
| **Repository/workflow identity** | Workflow and code source identified by the CI platform | Repo `acme/billing-api`, ref `main`, deploy workflow | Trusting repo/branch names self-declared by the job |
| **Runner host/agent identity** | Machine/agent registered with the CI platform to receive jobs | Self-hosted runner ID `runner-14` | Treating runner labels as proof of permission |
| **Job identity** | Specific execution instance with run/job ID and claims | Deploy job in run `2041` | Sharing one token across all jobs |
| **CI platform token** | Credential issued by CI platform to call platform APIs | Token to read repositories, download artifacts | Default token carrying overly broad repo write permissions |
| **Cloud workload principal** | Role/service account recognized by the cloud after attestation | `ci-prod-deployer` | PR build job impersonating production deployer |
| **Database/registry principal** | Execution privileges at the destination | DB migration role, container registry writer | Granting data write rights just because the job authenticated |

These identities can relate to one another, but they are **not automatically equivalent**. For example, a self-hosted runner registered to an organization only means the CI platform can dispatch jobs to that agent per configuration. It **does not** prove every job running on that agent is authorized to access production.

Similarly, a job holding a CI API token is not automatically allowed to modify cloud IAM, download secrets for any tenant, or create database snapshots. Permissions must be granted per **verified job/workload, action, resource, and context**.

## 2. Authenticating a Runner Differs from Authorizing a Job

For instance, an agent registers with the CI platform using a registration credential/token per vendor workflow:

- The CI platform verifies the agent is registered in the proper place and eligible to pick up matching jobs.
- The scheduler decides which agent receives a job based on groups, labels, capabilities, and routing rules.
- When the job runs, CI supplies certain credentials or a mechanism to obtain a job-scoped identity token.
- The cloud/registry/database **independently verifies identity and policy** before allowing the job to perform actions.

Crucial point: **labels such as `linux`, `high-memory`, or `prod` must not be used as proof of production authorization**. Labels assist scheduling, can be misconfigured, and do not express policy approval.

The distinction can be depicted as follows:

```mermaid
flowchart TD
    A[Developer / bot action] --> B[CI platform: event + repository + workflow]
    B --> C[Schedule job to runner]
    C --> D[Runner host executes job]
    D --> E[Job obtains short-lived identity assertion]
    E --> F[Cloud / registry trust verification]
    F --> G{Authorization policy}
    G -->|Permit| H[Scoped workload credentials]
    G -->|Deny| I[No privileged credentials]
    H --> J[Deploy / publish / migrate scoped resource]
    J --> K[Audit run and action outcome]
```

The **PEP** in this chain can sit at cloud IAM/STS, the registry, secret manager, Kubernetes API, or database. The **PDP** evaluates rules/roles/policies. Cloud acceptance of a valid assertion is only the job authentication step; to access resources, the assumed role must hold matching permissions and all additional conditions must hold.

## 3. Subject – Action – Resource – Context Model for Runners

A CI/CD authorization policy should clearly state:

| Element | Example | Source of Truth |
| --- | --- | --- |
| Subject | Deploy job workload identity | Token verified for signature, issuer/audience/claims |
| Action | `artifact:publish`, `service:deploy`, `secret:read`, `db:migrate` | API/action checked by the target system |
| Resource | Registry repository, Kubernetes namespace, cloud account/project, DB schema | Resource ID on target cloud/service |
| Context | Repo ID, branch/ref, workflow identity, event, environment, approval, time, run ID | CI-issued claims and state/conditions verified by trusted systems |
| Effect | Permit/Deny | Versioned policy of the target system |

Illustrative policy:

```text
Permit ci-prod-deployer to service:deploy
when
  token.issuer == trusted_ci_issuer
  AND token.audience == target_sts_audience
  AND token.repository_id == trusted_repository_id
  AND token.workflow_identity == approved_deploy_workflow
  AND token.environment == production
  AND environment_protection_conditions_are_met
  AND token_is_valid_now
on
  resource == production/billing-api

Otherwise deny.
```

This is **pseudocode**, not a standard DSL across all providers. Not every CI/cloud emits or supports conditions for all claims. Verify actual claims and provider evaluation capabilities. If an essential claim/condition is unavailable, **do not assume it holds**.

One repository can hold code for multiple tenants; `repository=trusted` **does not mean** the job may access every tenant database. Deployment tasks and data migrations require additional policies scoped to environment, namespace, account, schema, or granted resources.

## 4. Threat: From Untrusted Code to Production Privileges

A dangerous scenario:

1. A pipeline runs a pull request from a fork.
2. The job downloads and executes PR code via tests/scripts/builds.
3. The runner already has cloud secrets, container registry permissions, or volumes containing credentials.
4. PR code reads credentials from the job environment or leftovers from a previous job.
5. Those credentials allow writing production artifacts, reading secrets, or deploying services.

The issue is not that testing PR code is wrong; the issue is **untrusted code executing inside a context with privileges exceeding testing needs**.

| Surface | False Assumption | Potential Consequence |
| --- | --- | --- |
| Pull request from fork | Submitter only edits code so won't touch secrets | Build scripts are still executable code |
| Workflow with shared secrets | Private repo means every job is trustworthy | Compromised dependency/action can read secrets |
| Reused self-hosted runner | When a job finishes, no traces remain | Caches, workspaces, processes, or credentials persist |
| Container job | Containers always isolate from the host | Volumes/sockets/privileged mode can break host boundaries |
| Broad CI platform token | Builds need repository write access | Can alter workflows, releases, or artifacts |
| Deploy step inside build job | Only runs if build is green | Build code can access credentials before deploy |
| Trust based on branch text | Branch named `main` means it was approved | Ref/event/claims or workflow may differ from assumptions |
| Runner label `prod` | Assigned by scheduler so it is safe | Jobs from untrusted sources can still land on sensitive hosts |

Primary control: **tier trust** across PR validation, builds from reviewed code, artifact signing/publishing, and deployment. Never grant deploy rights merely because a job runs on a machine in the production runner group.

## 5. Hosted Runners vs. Self-Hosted Runners

| Criterion | CI-Platform-Managed Hosted Runner | Self-Hosted Runner |
| --- | --- | --- |
| Machine lifecycle | Typically provisioned/cleaned by platform per model | Managed by organization; isolation must be verified |
| Network to internal resources | Requires dedicated connectivity design | Closer to internal infra, higher network risk |
| Patch/OS hardening | Partially provider responsibility | Primarily organization responsibility |
| Runner registration credentials | Per provider mechanism | Must be protected on host and during bootstrap |
| Cross-job interference | Depends on provider isolation layer | Risky if long-lived host or mixed trust levels |
| Environment control | Less flexible | Flexible but larger attack surface |
| Job cloud permissions | Still must be provisioned separately | Still must be provisioned separately; never rely on host permissions |

**Ephemeral self-hosted runners** are generally better than reused hosts for risky workloads: a runner/VM/pod is created for one job or equivalent-trust workload and destroyed under a controlled lifecycle. However, "ephemeral" **does not guarantee full isolation** if multiple runners share a host, privileged containers, disks, metadata endpoints, Docker sockets, or overly broad IAM roles.

A long-lived self-hosted host serving both fork PRs and production deployments is a **top-priority anti-pattern to eliminate**. If self-hosted runners are mandatory, partition runner pools by trust level, accepted repositories/workflows, network segments, and separate workload identities; restrict scheduling of untrusted jobs.

## 6. Runner Registration, Lifecycle, and Tokens

Runners have a lifecycle distinct from jobs:

```text
Provision isolated host -> Install/verify runner -> Register with CI
  -> Receive permitted job -> Execute -> Revoke/expire credentials
  -> Clean workspace, process, caches -> Deregister/destroy host
```

Risks to control:

- Exposed **registration tokens** or enrollment credentials allow another actor to register rogue runners under the org/repo scope if enrollment is unprotected.
- **Long-lived runner credentials** stored on disk can be extracted if jobs can read the host filesystem.
- **Replaced or cloned runners** can become unmanaged devices still receiving jobs if not deregistered.
- **Hosts with default cloud permissions** (instance metadata/service accounts) can grant privileges to every job even if workflow-level OIDC is configured properly.
- **Leftover disk/workspace/cache artifacts** from prior jobs can hold source, config, secrets, or tokens.
- **Runner self-updates or extensions** are also supply-chain components requiring trust, integrity, and version management.

Best practices:

1. Issue registration credentials with tight scope and duration per platform guidance; never hardcode into images/logs.
2. Register runners only from authenticated provisioning pipelines; explicitly assign runner groups and job eligibility.
3. Prefer ephemeral runners for workloads with differing trust; rebuild standard images, purge credentials, and deregister after jobs.
4. Never mount host secrets, credential stores, container runtime sockets, or cloud instance metadata into untrusted jobs.
5. Monitor stale runners, agent versions, host integrity, job pickup rules, and anomalous behavior.
6. When a host is suspected compromised, **treat all credentials accessible to that host/job as compromised**, revoking per each system's capabilities.

Runner tokens and job tokens serve different purposes; never substitute a registration token for a cloud deployment identity or pass it to build scripts.

## 7. Least Privilege for CI Platform Tokens

CI platforms may issue job tokens to check out code, read metadata, post statuses, upload artifacts, or create releases. Token scope must be controlled even without cloud credentials.

Example separation:

| Job | CI Platform Permission | Cloud/Registry Permission |
| --- | --- | --- |
| `lint-test-pr` | Read source and post results if truly needed | No production role |
| `build-main` | Read source, bounded artifact upload | Write scoped build artifact area |
| `release-artifact` | Read verified artifacts, sign/publish per workflow | Narrow registry publisher |
| `deploy-staging` | Read artifact; issue identity assertion to STS if needed | Staging deployer |
| `deploy-production` | Minimal read permissions, OIDC token for protected job | Resource-scoped production deployer |
| `db-migration` | Read verified migration artifact | Temporary DB migration role, per schema/environment |
| `security-audit` | Read needed metadata/attestations | Audit view permissions, no policy edits |

A token capable of modifying repository contents or workflows is especially dangerous if over-scoped because an attacker can **alter the pipeline definition** to acquire privileges on the next run.

Set minimal default permissions, then expand scope only for **specific jobs**. Never assume "the token lives only a few minutes" is enough: short-lived tokens can still execute severe changes within their lifetime.

## 8. OIDC Workload Identity Federation: Avoiding Long-Lived Cloud Secrets

**OIDC federation** enables a job to present claims signed by the CI platform via a short-lived token and exchange that token with cloud trust systems for scoped credentials.

Conceptual flow:

```mermaid
sequenceDiagram
    participant CI as CI platform / job
    participant OIDC as CI OIDC issuer
    participant STS as Cloud STS / identity provider
    participant IAM as Cloud IAM policy
    participant TGT as Cloud resource
    CI->>OIDC: Request job identity token (specific audience)
    OIDC-->>CI: Signed short-lived OIDC token
    CI->>STS: Exchange token with trust policy
    STS->>STS: Verify issuer, signature, audience, expiry and claims
    STS->>IAM: Evaluate role trust conditions
    IAM-->>STS: Permit / Deny role assumption
    STS-->>CI: Scoped short-lived cloud credentials (if permitted)
    CI->>TGT: Deploy with scoped credentials
    TGT->>IAM: Evaluate action and resource permissions
    IAM-->>TGT: Permit / Deny
```

Two independent checkpoints:

1. **Trust/assume-role policy:** is the job permitted to become workload principal `ci-prod-deployer`?
2. **Principal permission policy:** once assumed, which actions on which resources is it allowed to perform?

A strict trust policy paired with account-wide admin permissions still yields massive blast radius. A least-privilege permission policy is equally useless if the trust policy lets **any repository** assume that role.

Elements to verify:

- Trusted `issuer` and proper signature/JWKS verification.
- Exact `audience` for the target STS/service; never reuse tokens issued for another service.
- `expiration/not-before`, token freshness, and provider acceptance rules.
- Strong claims identifying repo/workflow/environment/ref; check immutable identifiers like repository ID when supported.
- Jobs must never forge trusted claims via environment variables; STS relies strictly on issuer-signed tokens.
- Conditions separating production/staging/PR without dangerous wildcards.

**A job's `id-token: write` only permits fetching an OIDC token from CI; by itself it grants zero cloud permissions.** Cloud permissions arise only when STS verifies the token and policy permits role assumption.

## 9. GitHub Actions Example: Granting OIDC Only to Necessary Jobs

Illustrative example of separating jobs. The GitHub Actions syntax below demonstrates only CI OIDC permission scoping; **it is not a runnable deploy workflow** since cloud provider setup and deploy commands are omitted. In real deployments, third-party actions must be vetted and pinned by approved commit SHA.

```yaml
name: Build and deploy
on:
  push:
    branches: [main]

permissions: {} # Default to no broad repository permissions.

jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Test with unprivileged build logic
        run: echo "Run vetted checkout/build/test steps here"

  deploy-production:
    needs: [test]
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Exchange OIDC token with cloud STS
        run: echo "Use a vetted provider-specific OIDC login step"
      - name: Deploy a verified artifact
        run: echo "Deploy only the approved artifact digest"
```

In real deployments:

- `production` must be an environment configured with appropriate **protection rules and approvals**; merely naming an environment without protection provides no review guarantee.
- Cloud tokens/credentials should be obtained **only after** the job qualifies and reaches the deploy step, governed by independent cloud policies.
- Never allow unreviewed PR code to execute in the same job holding a production identity, even if fetched during a "prep" step.
- Production artifacts require verified provenance/integrity; never pull artifacts by mutable name while skipping digests/attestations.
- `permissions: {}` narrows the default `GITHUB_TOKEN` scope, but does not block credentials provided via runner hosts, secrets, federation, or other actions.

For workflows running on fork PRs, never add production OIDC permissions or production secrets to jobs for convenience. When validating PR changes, use environments with zero sensitive credentials and no path to production infrastructure.

## 10. AWS IAM Trust Policy Example for GitHub OIDC

The example below illustrates **trust conditions** only for a role assumed by a GitHub Actions job. Replace placeholders with actual account IDs, repositories, and environments per your deployment process. The policy governs only **role assumption**, not the role's deploy permissions.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::<AWS_ACCOUNT_ID>:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:example-org/billing-api:environment:production"
        }
      }
    }
  ]
}
```

Meaning:

1. STS verifies tokens issued by the GitHub OIDC issuer against the registered trust provider and correct AWS audience.
2. `sub` must match the repository and environment mandated by the trust policy. Subject format can be customized by configuration/provider; verify actual values before applying.
3. The `production` suffix in an environment-style `sub` **does not automatically verify `main` branch or a specific workflow**. Protect the environment and evaluate additional provenance conditions supported by available IAM/claims.
4. The assumed role still needs a **least-privilege permission policy** permitting deployment only to the right production resources; trust policies must not imply `*` permissions on the account.
5. When restricting by workflow/ref/repository ID, use conditions/claims genuinely supported by the provider and IAM, or an approved custom subject template. Never assume every OIDC claim works directly as an IAM condition key.
6. Never place real IDs/tokens in examples or logs; placeholders are intentional.

Crucial point: `sub=repo:...:environment:production` **is insufficient** to prove a workflow was reviewed if the environment lacks protection or another workflow in the same repo can freely attach that environment. Threat models must consider workflow file edits, approval grants, tags/refs, and protected branches.

## 11. Separating Build and Deploy into Trust Domains

A CI/CD design typically needs at least these trust zones:

| Zone | Code/Artifact Source | Credentials Issued | Primary Controls |
| --- | --- | --- | --- |
| PR validation | Unreviewed code, possibly from forks | No cloud production secrets/roles | Isolated runner, read-only CI token, restricted network |
| Main build | Commits on protected branches | Build/staging artifact write permissions only | Review/branch protection, dependency trust |
| Artifact promotion | Produced and verified artifacts | Scoped verification, signing, or promotion rights | Digest, provenance, attestations, approvals |
| Staging deployment | Selected artifacts | Staging-only deployer | STS trust bound to staging job/environment |
| Production deployment | Approved artifacts | Resource-scoped production deployer | Protected environment, job identity trust, audit |
| Migration | Dedicated migration artifacts | Per-schema, time-bound DB role | Change approval, transactions/rollback, separation of duties |

Separating jobs while sharing a self-hosted runner that stores credentials on the host creates no real boundary. Separate **credentials, runner pools/hosts, environments, networks, artifact provenance, and trust policies**.

When using reusable workflows, define trusted workflows by source/version and who may invoke them. A secure reusable workflow cannot compensate for granting broad roles to every caller. Never let PRs arbitrarily specify workflows/actions/refs executed in high-privilege jobs.

Be especially cautious with `pull_request_target` or workflows running in the target repository's context: if a job holds broad credentials and checks out/executes code from an untrusted PR head, a privilege-escalation channel opens. Such events fit only tasks designed **not to execute untrusted content** under sensitive credentials, or operating behind thoroughly evaluated isolation boundaries.

## 12. Runner Identity in Kubernetes and Cloud Workloads

When CI runs on Kubernetes or cloud VMs, infrastructure identities also exist:

- Kubernetes ServiceAccount of the runner/controller pod.
- Cloud instance profile/managed identity attached to the node/VM.
- ServiceAccount or workload identity bound to a specific pod.
- Control-plane identity of the runner autoscaler.
- Short-lived job token/identity issued via CI OIDC.

These identities **do not replace** job identity. For example, a Kubernetes job pod could inherit permission to read cluster secrets if its pod service account is overly broad, even if CI OIDC is denied by cloud STS. A VM runner with a storage-admin instance profile can expose credentials to any job hitting the metadata service unless blocked.

Controls to consider:

1. Controllers/autoscalers may only create/delete runners and manage required resources; never use `cluster-admin` by default.
2. Job pods use restricted ServiceAccounts; disable mounting API server tokens if jobs do not need them, per orchestration config.
3. Restrict volumes, `hostPath`, Docker sockets, privileged mode, namespaces/PSA/network policies per platform.
4. Untrusted code should execute in disposable isolated zones, never sharing hosts/secret stores with production deployments.
5. Cloud deploy identities are issued conditionally upon valid job provenance, never solely from VM/node metadata.
6. If a host service account/role must hold broad privileges to provision runners, isolate it from build-code processes/namespaces behind tested boundaries.

Also remember: a user permitted Kubernetes `create pod` in a sensitive cluster could indirectly leverage ServiceAccounts or volumes if admission policies and RBAC are weak; separating build/deploy namespaces, admission controls, and workload identities is part of the threat model.

## 13. Permissions by Repository, Environment, Resource, and Tenant

Runner identity must be constrained on both ends: **which role a job may assume** and **what that role may do**.

Multi-environment example:

```text
Subject:
  trusted deploy job from billing-api repository
Action:
  deploy revision of billing-api
Resource:
  cloud account production, namespace billing, service billing-api
Context:
  approved production environment, trusted workflow provenance,
  verified artifact digest, valid short-lived credential
Effect:
  Permit only these deployment actions

Else:
  Deny
```

If a pipeline creates schemas or processes tenant data, check **tenant scope as well**; a production deployer runner must not arbitrarily read every tenant's database or run arbitrary SQL.

This is also the defense against **BOLA/IDOR** when jobs operate on identified resources: knowing `documentId`, `tenantId`, or `projectId` does not prove permission on that object. Workers must enforce object-level authorization at the service/database per the authorization contract, not rely on the job holding a cloud credential.

For example, a migration role might be granted within an approval window with specific schema permissions, while service runtime lacks DDL rights. Likewise, publishing an artifact to a registry does not automatically permit deleting arbitrary images/tags or altering signing policies.

**Never use a job variable like `TENANT_ID` or `ENVIRONMENT=production` as proof.** Those values can be altered by workflow code; authorization systems must obtain identity from issuer-verified tokens and controlled protection/approval states.

## 14. Permission Lifecycle and Revocability

Runners/jobs are typically short-lived, yet revocation and incident handling remain essential:

| Scenario | Risk | Action Required |
| --- | --- | --- |
| Runner host suspected compromised | Registration secret, cloud credentials, or workspace exposed | Stop/revoke runner, isolate host, evaluate all reachable credentials |
| Workflow file modified unauthorized | Malicious job can request OIDC role | Rollback/review, tighten trust, protect branch/environment |
| Repository transferred/renamed | Name-based trust may become invalid/hijackable | Re-check repo IDs, subject templates, and IAM trust policies |
| Role trust policy widened | More jobs than intended can assume role | Restore policy, audit STS role assumptions and actions |
| Short-lived cloud credential still valid | Job canceled yet cloud session remains unexpired | Cap TTL and use provider-supported revocation/session invalidation |
| Runner group adds new repo | Lower-trust job scheduled onto sensitive host | Review runner group allowlist and workload trust levels |
| CI secret exposed | Usable outside CI environment | Rotate, block anomalous usage, eliminate long-lived secrets |
| Artifact tag replaced | Deploys unreviewed source | Pin digests and check provenance/trust before deploy |

**Canceling a job does not necessarily immediately revoke already-issued cloud credentials.** Understand session durations and provider revocation capabilities. Updating a trust policy blocks new role assumptions, while existing credentials may stay usable until expiration or explicit invalidation.

For high-privilege workloads, shorten session durations, narrow role permissions, and apply monitoring metrics to cap impact even if credentials are extracted.

## 15. Auditing the Identity and Action Chain

To answer "who deployed to production?", a single log is usually insufficient. Correlate:

```text
human/bot trigger
  -> repository + commit/ref
  -> workflow file/version + run ID + job ID
  -> runner ID / runner group
  -> verified OIDC subject/audience/issuer
  -> cloud assumed role / session identifier
  -> target resource/action
  -> deployment result/artifact digest
```

An internal audit event may look like:

```json
{
  "eventType": "deployment.authorization",
  "ciRunId": "run-2041",
  "ciJobId": "job-deploy-production",
  "repository": "example-org/billing-api",
  "commitSha": "example-commit-sha",
  "environment": "production",
  "subject": "verified-ci-job-subject",
  "cloudPrincipal": "ci-prod-deployer",
  "action": "service:deploy",
  "resource": "production/billing-api",
  "policyRevision": "deploy-policy-8",
  "decision": "Permit",
  "artifactDigest": "sha256:example-digest",
  "requestId": "deploy-2041"
}
```

This is **sample data**, not a claim that every provider emits all these fields automatically. Verify and normalize data from trusted CI and cloud audit sources. Never let a workflow write `approved=true` and treat it as approval proof.

Audits should distinguish:

- **Authentication:** OIDC token/credential verified.
- **Authorization:** trust policy allowed role assumption and permission policy allowed action.
- **Execution outcome:** deployment succeeded, failed, or rolled back. A `Permit` does not guarantee rollout success.

Never log raw OIDC tokens, access tokens, secrets, private keys, or cloud credentials to console logs. Run IDs, resources, and artifact digests may be logged after verifying they contain no sensitive data and under proper retention/access controls.

## 16. STRIDE Threat Model and Abuse Scenarios

| Category | Scenario | Threatened Boundary | Control |
| --- | --- | --- | --- |
| Spoofing | Job self-declares `repo=trusted` in env var | Unattested claims | Verify OIDC signature/issuer/audience and source claims |
| Tampering | PR alters workflow to deploy different image | Source/workflow → production | Protected refs, reviews, artifact digest/provenance |
| Repudiation | Unable to correlate cloud assume-role with CI run | CI audit ↔ cloud audit | Controlled correlation IDs/session naming |
| Information disclosure | PR build reads host secrets | Job sandbox ↔ host secrets | Ephemeral isolation, no secrets for untrusted jobs |
| Denial of service | Job exhausts runner/registry API rate limits | Shared CI resources | Quotas, concurrency limits, job timeouts, separate pools |
| Elevation of privilege | Staging job assumes production role | STS trust ↔ environment | Audience/subject/environment trust constraints |
| Elevation of privilege | Overly broad runner instance role | Job ↔ host metadata/cloud | Separate workload identity, restrict host credentials |
| Integrity | Artifact swapped between build and deploy | Artifact store ↔ deploy | Digests/attestations, access controls |
| Cross-tenant abuse | Migration job runs on another tenant's schema | Cloud role ↔ DB tenant/resource | Scoped DB principal, tenant-aware policies, audits |

An illustrative attack path:

```mermaid
flowchart TD
    A[Untrusted PR executes build code] --> B{Privileged resource reachable?}
    B -->|Secret in env or disk| C[Credential exposure]
    B -->|Host cloud identity reachable| D[Use ambient privilege]
    B -->|No privileged path| E[Contained PR test]
    C --> F{Cloud IAM scope}
    D --> F
    F -->|Overbroad| G[Unauthorized production changes]
    F -->|Least privilege| H[Denied or limited impact]
```

The goal of threat modeling is to trace paths from untrusted code to sensitive permissions/resources and place controls at each boundary. You do not need production credentials or real mutations to prove hypotheses; validate using staging, contract-verified mock STSs, policy simulations, and audits in authorized environments.

## 17. Runner Identity and Trust Policy Test Matrix

Negative tests must verify that **untrusted jobs receive no privileged credentials**, while positive controls confirm qualifying jobs still work.

| Case | Job Identity/Context | Target Action | Expected Outcome |
| --- | --- | --- | --- |
| `RI-01` | Approved deploy job, protected production environment | Assume prod role | Permit per trust policy |
| `RI-02` | Fork PR job | Assume prod role | Deny, no credential |
| `RI-03` | Test workflow on main without deploy approval | Assume prod role | Deny per designed boundary |
| `RI-04` | Different repo with similar workflow name | Assume prod role | Deny |
| `RI-05` | Job from right repo but wrong audience | Assume prod role | Deny |
| `RI-06` | Expired OIDC token, bad signature | Assume prod role | Authentication failure |
| `RI-07` | Staging job uses production trust | Assume prod role | Deny |
| `RI-08` | Production job has right role but touches out-of-scope resource | Update different cloud resource | Deny per permission policy |
| `RI-09` | PR job runs on runner with host credential | Attempt reading metadata/secrets in lab | No path to privileged credentials |
| `RI-10` | Self-hosted runner runs two jobs of differing trust levels | Read old workspace/cache | No sensitive secrets/artifacts remain |
| `RI-11` | Repo/trust policy edited or runner group widened | Assume prod role | Does not accidentally add callers |
| `RI-12` | Cloud credential revoked/session expired | Deploy post-expiry | Fails, no auto-fallback to admin |
| `RI-13` | Migration job has only schema A role | Migrate schema B | Deny, no changes to data B |
| `RI-14` | Read-only CI token | Modify workflow/release | Deny |
| `RI-15` | Approved job but wrong artifact digest | Deploy different artifact | Blocked by promotion workflow |
| `RI-16` | STS/policy service error | Assume role or deploy | Fail closed, issue no broad credentials |

Verification does not end at CI UI statuses. Verify via trust/IAM audits: which principal was assumed, which session was issued, which target resources changed, and on Deny whether zero side effects occurred.

### Testing Independence from Runner Names

An important test: change a runner label from `staging` to `production` **without changing the job source/provenance**. Expect cloud trust policies to still reject the production role. If merely renaming a label grants production credentials, the design has confused scheduling with authorization.

### Testing Permission Changes Over Time

Try modifying protection rules, revoking principals, or changing trust policies while a job is queued/running. Pinpoint exactly when a job can obtain new credentials and how long issued sessions remain valid. Conclusions must match real provider behavior and defined revocation levels—never assume canceling a job instantaneously invalidates all tokens.

## 18. TypeScript Example: Evaluating Decisions from Verified Claims

The example below illustrates **policy logic** in a service issuing internal deploy capabilities, not how to verify JWTs manually. Systems must call this function only after a trusted library/identity provider has verified signature, issuer, audience, expiration, and applicable claims.

```ts
type VerifiedJobClaims = Readonly<{
  verified: true;                    // Created by trusted verifier, never client JSON.
  issuer: string;
  audience: string;
  repositoryId: string;              // Stable repository identity.
  workflowRef: string;               // Attested workflow source.
  environment: string;
  ref: string;
  runId: string;
}>;

type DeploymentRequest = Readonly<{
  action: "service:deploy" | "secret:read" | "db:migrate";
  resource: string;
}>;

type Effect = "Permit" | "Deny";

function decideDeployment(
  job: VerifiedJobClaims,
  request: DeploymentRequest
): Effect {
  const trustedJob =
    job.verified &&
    job.issuer === "https://token.actions.githubusercontent.com" &&
    job.audience === "ci-deploy-internal" &&
    job.repositoryId === "123456789" &&
    job.workflowRef ===
      "example-org/billing-api/.github/workflows/deploy.yml@refs/heads/main" &&
    job.ref === "refs/heads/main" &&
    job.environment === "production";

  if (!trustedJob) return "Deny";

  // Action/resource matching is mandatory, not just trusting the token.
  if (
    request.action === "service:deploy" &&
    request.resource === "production/billing-api"
  ) {
    return "Permit";
  }

  return "Deny";
}
```

**Very important limitations:**

- `VerifiedJobClaims` is a **post-verification type**, not a reason to trust a caller-supplied object. A `verified: true` property in JSON proves neither signature, environment protection, nor provenance.
- `repositoryId`, `workflowRef`, `ref`, and `environment` are usable only if the issuer/provider actually attests and supplies them; verify current token support and trust mappings.
- `workflowRef` represents a trusted workflow source in illustrative format. If reusable workflows or custom subjects are used, redesign mappings around actual claims.
- The code above **does not** verify protected environment approval; that condition must be enforced by the CI platform and/or other verified constraints. Never treat `environment=production` as proof of independent approval.
- Target systems must still authorize backend operations; never forward a Permit result from a job to let it modify arbitrary resources.
- In real cloud federation for AWS/GCP/Azure credentials, use the provider's official verification and trust policy mechanisms rather than replacing them with this simple TypeScript function.

The example highlights a general truth: **having a trusted job identity is only the first condition; the specific action and resource must still be authorized**.

## 19. Auditing, Drift Prevention, and Incident Operations

Runner identity is not a configure-once-and-forget setting:

- When adding a new repository to a runner group, check whether new jobs could access hosts/secrets/identities meant for production.
- When adding new workflows or environments, review trust conditions, default token permissions, and approval mechanisms.
- When editing cloud role permissions, diff newly granted permissions, especially wildcards and IAM/secret/export actions.
- When renaming/transferring a repository, verify whether trust relies on names or stable IDs and update accordingly.
- When upgrading runner images or base actions, verify publishers, provenance, commit pins, and new permissions.
- When changing artifact flows, ensure digests/attestations and promotion permissions cannot be bypassed.
- During incidents, identify cloud tokens issued within the exposure window; revoke/limit usage per provider, rotate secrets, remove suspected compromised runners, and reconcile cloud audits.
- Periodically run negative tests for fork PRs, wrong audience claims, disallowed repositories, wrong environments, and resource limits.

Use **policy-as-code / Infrastructure-as-Code** to review edits to runner groups, cloud IAM, secret stores, and environments. Reconcile actual state to detect **drift** caused by direct console edits or CI config changes outside protected PRs.

Do not monitor only "deployment succeeded": also track OIDC assumption successes/failures by principal, sensitive cloud actions, credential lifetimes, which runner executed which job, and artifact verification outcomes.

## 20. Practice Lab: Multi-Environment Deployment Pipeline

An organization has repo `example-org/billing-api` with `test`, `staging`, and `production` environments. CI uses hosted runners for PR tests, dedicated self-hosted runners for heavy builds, and a production deploy job running post-approval. Cloud defines three principals: `ci-build`, `ci-staging-deployer`, and `ci-prod-deployer`.

Business requirements:

- Fork PRs may run tests but receive **no** deploy permissions or production secrets.
- Only artifacts from reviewed commits with digests and accepted origin evidence may be promoted.
- Production deploys may only operate on the `billing-api` service in production; cannot arbitrarily read customer databases or change cloud IAM.
- Schema migrations use a dedicated principal granted only the target database/schema within a change window.
- Self-hosted runners must not share production secrets or host credentials with untrusted code jobs.

Tasks:

1. Distinguish trigger actor, runner host identity, job identity, CI token, cloud role, and database principal.
2. Build a **subject – action – resource – context** matrix for build, publish, staging deploy, production deploy, and migrate.
3. Diagram the OIDC token exchange with cloud STS and distinguish trust policy from permission policy.
4. Choose trust conditions by repository/workflow/environment/provenance actually supported by the provider; explain why checking only runner names is insufficient.
5. Write at least **10 negative tests** covering fork PRs, wrong audience/issuer, different repository, staging attempting to assume prod, wrong artifact digest, and expired cloud credentials.
6. Propose an ephemeral runner / group isolation strategy and controls protecting host metadata/secret caches.
7. Write a sample audit event linking CI run/job to cloud principal, resource, and deploy outcome.
8. Describe a runbook when discovering a self-hosted runner executed malicious code: stop job, isolate host, inspect credentials, revoke/rotate, audit, recover, and retest.

**Evaluation hint:** a strong design proves PRs can still be tested while unable to obtain production cloud rights; production jobs with trusted identities deploy only exact resources, and cloud credentials have bounded lifecycles and permission thresholds.

## 21. Runner Identity Implementation Checklist

Before putting a CI/CD pipeline with infrastructure access into operation, confirm:

1. Distinguished **triggering actor, runner host, job identity, CI platform token, cloud role, and target resource principal**.
2. Never use runner labels, job-declared branch names, or client environment variables to decide production permissions.
3. CI tokens carry minimal default permissions, escalating scope only in jobs that genuinely need it.
4. PRs/forks/untrusted code receive no production secrets, broad cloud instance roles, or paths to host/volume/cache credentials.
5. Hosted/self-hosted runners are grouped by trust level; long-lived hosts enforce hardening and job isolation, preferring ephemeral where suitable.
6. OIDC federation verifies issuer, signature, audience, expiry, and supported claims, binding role trust to repo/workflow/environment/provenance as designed.
7. **Assume role** permissions and **resource action** permissions are reviewed independently; no privileged wildcards beyond need.
8. Production environments enforce branch/workflow protection, approvals, and artifact promotion per designed workflow.
9. Artifacts undergo integrity/provenance checks before deploy; jobs cannot arbitrarily swap approved digests.
10. Migrations/databases/secrets/exports have dedicated principals and permissions; deployers do not default to multi-tenant access.
11. Clear procedures exist for runner registration, credential rotation, session TTLs, revocation, and host cleanup.
12. Audits link run/job, identity assertion, assumed cloud principal, target resource, policy decision, and action outcome.
13. Negative tests cover fork PRs, wrong issuer/audience, wrong repo, wrong environment, expired tokens, wrong resources, and revoked roles.
14. Policy-as-code, drift detection, incident runbooks, and retests run after every change to runner groups/role trust.

**Core takeaway:** Runner identity is not a machine account with fixed permissions. It is a **chain of evidence spanning job, workflow origin, environment, and target resource permissions**. Pipelines are secure when untrusted code is isolated, short-lived cloud credentials issue only to qualifying jobs, every action/resource is authorized under least privilege, and every change leaves an audit trail.
