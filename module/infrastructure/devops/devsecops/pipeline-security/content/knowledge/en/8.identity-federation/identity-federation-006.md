# Why Short-Lived Tokens Remain Dangerous If the Trust Policy Is Too Broad

In the `DEVSECOPS_PIPELINE_SECURITY` module, identity federation allows CI/CD workflows to prove workload identity to clouds, registries, or external services to obtain temporary credentials. This reduces the need to store long-lived access keys in pipeline secrets. However, **short-lived tokens do not automatically make a workload trustworthy**. If a trust policy accepts too many repositories, branches, workflows, events, or audiences, an unintended job can still exchange a token for high-privilege credentials during the token or session validity window.

Risk does not lie solely in credential lifetime. It begins with the target service's decision: which tokens are accepted, which claims are checked, and which role is granted after verification. A token valid for only a few minutes remains dangerous if any workflow in the organization can obtain an accepted token, or if the granted role has permissions to write to the entire registry and deploy across multiple environments. Therefore, you must control **trust policies**, **role permissions**, **token issuance conditions**, and **credential lifetimes**.

## 1. How Does Identity Federation Work?

In the common model, the CI/CD platform acts as an identity provider (IdP) and issues an OIDC token to a job. The job sends the token to the cloud or target service. The target service verifies signature, issuer, audience, expiration, and claims; if the trust policy matches, the service issues temporary credentials for a role or service account.

Basic flow:

```mermaid
flowchart LR
    A[CI event] --> B[Workflow / job]
    B -->|Request token| C[OIDC issuer]
    C -->|JWT with claims| D[Job]
    D -->|Exchange token| E[Cloud / Registry]
    E --> F{Trust policy passes?}
    F -- No --> G[Deny]
    F -- Yes --> H[Temporary credential]
    H --> I[Role and resource permissions]
    I --> J[Publish / Deploy]
```

Key components:

- **Issuer (`iss`):** the system issuing tokens. The target service must trust the exact issuer and verify metadata/signatures per that issuer's mechanism.
- **Subject (`sub`):** identifier of the entity represented by the token. Depending on the platform, subject may bind to repository, branch, tag, pull request, environment, or workflow.
- **Audience (`aud`):** the service for which the token is intended. Audience helps prevent a token intended for one service from being used on another if both check the exact value.
- **Claims:** contextual attributes signed by the issuer, such as repository, owner, ref, event, workflow, environment, or runner environment.
- **Trust policy:** target service conditions deciding which tokens are permitted to receive a role or credential.
- **Role/session policy:** limits on actions and resources that the issued credential can use, along with session duration.

An OIDC token is proof of identity and context attested by the issuer. It is not a conclusion that the code running in the job is safe. Nor can the target service deduce that a pull request was reviewed merely from a valid token signature, unless the trust policy checks a trusted claim representing that condition.

## 2. Which Risks Do Short-Lived Tokens Reduce?

Temporary credentials offer clear advantages over static long-lived keys stored in repository secrets:

1. Credentials expire automatically after a bounded period.
2. No need to maintain a static cloud key in the CI secret store for every run.
3. Permissions can be granted per job, repository, ref, or environment based on claims.
4. Credential usage events are easier to correlate with run ID, workflow, and workload identity.
5. Once the job finishes, credentials usually cease to be useful after the session lifetime.

Yet these benefits limit only part of the impact. If malicious code runs in a job permitted to request OIDC tokens, it can fetch and exchange a token immediately while the job is active. If the role has overly broad permissions, malicious code can read data, write artifacts, or modify environments before the credential expires. If the trust policy allows any branch or any workflow, an attacker only needs to inject code into an accepted context to obtain fresh credentials on every run.

| Control | Risk reduced | Remaining risk if configured broadly |
|---|---|---|
| Short-lived OIDC token | Leaked credentials are hard to reuse long-term | Attacker can request a new token whenever the job keeps running |
| Specific audience | Reduces chance of using tokens against wrong service | Trust policy may still accept too many workloads for that audience |
| Subject with repository | Restricts tokens to one repository | All branches, workflows, or events in that repository may still be accepted |
| Branch/tag conditions | Restricts revision source | Branches/tags may change or contain unreviewed code contrary to expectations |
| Separate role per job | Reduces credential privileges | Role remains dangerous if resource and action permissions are too broad |
| Short session duration | Narrows credential usage window | Does not stop dangerous actions occurring within that short window |

Short lifetimes are a defense layer, not a replacement for tight trust policies and least-privilege roles.

## 3. Broad Trust Policies Create Unintended Credential Issuance Paths

A trust policy answers: **which workloads are allowed to exchange tokens for credentials?** If a policy checks only the issuer without restricting subject or claims, any workflow able to receive a token from that issuer becomes eligible for permissions.

Common risky configuration patterns:

- Accepting any subject belonging to an organization or any repository, even though the role serves only one application.
- Using overly broad wildcards for branch, tag, environment, or workflow.
- Checking only repository while ignoring ref and event type.
- Accepting a generic audience shared by multiple services or workflows without justification.
- Allowing every workflow in a repository, including workflows that may run untrusted pull request code.
- Assuming branch or tag names are protected when tag creation, editing, or deletion permissions are uncontrolled.
- Granting roles with broad administrative privileges even though the workflow only needs to write a package or deploy a service.

For example, a policy accepting `repo:acme/*` can extend permissions to every repository in the `acme` organization. If only `payments-api` needs to publish, accepting the whole organization drastically increases the number of workflows that can attempt to assume the role. Similarly, a policy accepting any branch of `payments-api` can allow a workflow from an experimental branch to obtain release credentials if other conditions do not restrict it.

Do not evaluate a trust policy solely by token length or session duration. Inspect the actual set of workloads that can satisfy the conditions and the actions they can perform after assuming the role.

## 4. Verifying Issuer, Audience, and Subject Accurately

### Issuer

Trust only the official issuer and the exact tenant/instance needed. If the system has multiple organizations, GitHub Enterprise Server instances, CI tenants, or environments, identify the specific issuer. Do not accept an issuer merely because its domain name looks similar or because the token arrived from an internal network.

The target service must verify the token signature using the corresponding public key, check lifetimes (`exp`, `nbf`, `iat` per platform capability), and handle key rotation via issuer metadata. Do not implement JWT verification by merely decoding the payload; JWT contents can be read without verifying the signature.

### Audience

Audience must represent the exact token-receiving service. Avoid using one shared audience across multiple systems without clear architectural requirements. If the registry and deployment service can use separate audiences, split them so a token issued for one service cannot be used on the other.

Audience does not replace subject. A token with the right `aud` but issued for an inappropriate repository or workflow must still be rejected. The target service must check both audience and workload identity.

### Subject and claims

Subject should identify the exact permitted workload. For CI, useful attributes may include repository ID, repository owner ID, ref, ref type, workflow, reusable workflow, environment, event name, and runner environment. Actual claims depend on the issuer, and not every claim may be supported by the cloud provider as a policy condition.

When possible, prefer immutable IDs for repository/owner rather than relying solely on names that can change or be transferred. Repository names, branches, and tags remain useful for human readability, but you must understand platform rules when repositories are renamed, transferred, or tags are moved.

With GitHub Actions, the default subject can vary by context, such as ref, environment, or pull request. Claims such as `repository`, `repository_id`, `repository_owner_id`, `ref`, `ref_type`, `event_name`, `workflow`, `environment`, `job_workflow_ref`, and `runner_environment` can help describe context, though which claims can be checked depends on configuration and the target service. Do not copy a sample `sub` string without verifying the actual token emitted for the workflow in use.

## 5. Restricting by Repository, Ref, and Workflow

A trust policy for a release pipeline should describe the specific workload rather than accepting all activity in a repository. Specify:

- Which repository/owner is permitted to request credentials.
- Which branch or tag is permitted to release.
- Which workflow file or reusable workflow is permitted to use the identity.
- Which event is permitted to trigger the high-privilege job.
- Which environment must be referenced and protected.
- Which runner environment or runner group is appropriate, if the issuer provides trusted claims.

For example, the publish role of `payments-api` may be granted only to a reviewed release workflow, running on a protected release tag and bound to the `release` environment. A test workflow on a pull request should not satisfy these conditions, even though it belongs to the same repository.

Workflow paths must also be protected by review. If unauthorized people can edit a workflow file trusted by the policy, they can change how the job runs or add steps to obtain credentials. Use CODEOWNERS or equivalent mechanisms to require responsible team reviews for changes to release workflows, authentication scripts, and deployment configurations.

When using reusable workflows, verify both the calling workflow and the called workflow. If the target service supports the `job_workflow_ref` claim or equivalent workflow information, bind to the approved reusable workflow. Avoid trusting only the caller repository if the caller can invoke an arbitrary reusable workflow or modify the referenced workflow.

## 6. Pull Requests, Forks, and Special Contexts

Pull requests often contain contributor-controlled code. Even when the pull request creator has an account in the organization, the revision still needs review per policy before running with release credentials.

Contexts to distinguish:

| Context | Risk | Trust rules to consider |
|---|---|---|
| Pull request from fork | Code and parameters controlled outside the repository | Do not grant publish/deploy roles; run in isolated runner with low privileges |
| Internal pull request | Contributor has an account, but code is not necessarily reviewed | Do not use membership as the sole condition for granting credentials |
| Push to protected branch | Code passed some policies, yet may still have bugs or malicious behavior | Check exact branch/ref, workflow, and gates before granting role |
| Release tag | Tag may be created or moved by privileged principals | Restrict tag creators, protect tags, and verify commit SHA |
| Workflow dispatch | Initiator can select inputs or ref | Allowlist refs/inputs and require environment protection for high privileges |
| Schedule | Workflow runs automatically per current configuration | Define fixed ref, protect workflow, and review permissions periodically |
| Called workflow | Caller can pass inputs or invoke other workflows | Check workflow identity and permissions passed to callee |

Do not grant OIDC permissions to jobs running pull request code if the job does not need to access external services. If a job has `id-token: write`, any step in that job may attempt to request a token via the platform's mechanism. Therefore, keep OIDC-enabled jobs small, do not run untrusted scripts or actions in the same job, and pin external actions by commit SHA.

## 7. Restricting Role Permissions After Trust Policy Passes

The trust policy decides only who receives credentials. The role policy decides what those credentials can do. Both must be tight.

For example, a publish role only needs to write images to `registry/payments-api/releases`. It does not need permission to delete all images in the registry, manage users, read production secrets, or deploy clusters. A staging deploy role only needs to update one application's staging namespace; it does not need production access or cluster-wide admin privileges.

| Workload | Appropriate role | Permissions to avoid |
|---|---|---|
| Build | Read dependencies and write temporary build outputs | Writing to release registry or deploying |
| Publish | Write artifacts to designated namespace | Deleting other artifacts, registry admin, or reading production secrets |
| Sign/attest | Sign identified digest/provenance | Reading raw signing keys or signing arbitrary artifacts |
| Deploy staging | Read digest and update staging | Production permissions or global cloud admin privileges |
| Deploy production | Read approved artifacts and update specific resources | Writing source, changing trust policies, or granting roles to other workloads |

Restrict both actions and resources. A `write` policy across an entire account or project can be overly broad even if granted to only one workflow. Use specific ARNs, resource IDs, repositories, namespaces, or objects when supported by the service. Avoid `*` wildcards in role permissions unless there is a clear technical reason, evaluated scope, and compensating controls.

If multiple stages are required, create separate roles for publish, sign, and deploy. Separating roles helps audits track which credential performed which operation and limits a compromised job from altering both artifacts and the target environment.

## 8. Conceptual Trust Policy Examples

An overly broad policy might look like this:

```yaml
federation:
  issuer: https://ci.example/oidc
  audience: cloud
  subject: "repo:acme/*"
  role:
    permissions:
      - "*"
```

This illustrates a risky configuration, not a valid policy for a specific provider. It accepts many repositories and binds to a role with unrestricted permissions. Short-lived tokens do not fix the fact that every workload matching the subject scope can receive excessive privileges.

A tighter model should express specific intent:

```yaml
federation:
  issuer: https://ci.example/oidc
  audience: artifact-publisher
  subject:
    repository_id: "REPOSITORY_ID_FOR_PAYMENTS_API"
    ref: "refs/tags/v*"
    workflow: ".github/workflows/release.yml"
    environment: "release"
  role:
    permissions:
      - action: "artifact:write"
        resource: "registry/payments-api/releases"
    session_duration: short
```

This is also conceptual YAML, not a standard schema. Claims and condition syntax vary across GitHub, GitLab, cloud providers, and registries. Map conditions to actual claims emitted by the issuer and evaluable by the target service. If the issuer lacks a required claim, add controls at the workflow/repository/environment level or pick another suitable identity federation pattern.

A real policy must check simultaneously:

1. Exact issuer and valid signature.
2. Correct audience for the target service.
3. Correct repository/owner or immutable ID.
4. Protected ref/tag and right event type.
5. Approved version or source of workflow/reusable workflow.
6. Correct environment with protection rules met.
7. Role has permissions only on needed resources.
8. Session has a short lifetime suited to task duration.

## 9. GitHub Actions Example Using OIDC with Separate Jobs

The workflow snippet below illustrates restricting OIDC permissions to the release job. `PINNED_COMMIT_SHA` values are placeholders; replace them with full vetted SHAs before use. Cloud trust policies and environment protection must be configured separately.

```yaml
name: release-with-federation

on:
  push:
    tags:
      - "v*"

permissions: {}

jobs:
  verify:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@PINNED_COMMIT_SHA
        with:
          persist-credentials: false
      - run: ./ci/test-and-build.sh
      - run: ./ci/verify-release-inputs.sh

  publish:
    needs: verify
    runs-on: ubuntu-24.04
    environment: release
    permissions:
      contents: read
      id-token: write
      packages: write
    steps:
      - uses: actions/checkout@PINNED_COMMIT_SHA
        with:
          persist-credentials: false
      - run: ./ci/verify-artifact-digest-and-provenance.sh
      - run: ./ci/exchange-oidc-and-publish.sh
```

Points to note:

- The workflow is triggered only by tags matching the `v*` convention; tag creation and modification permissions must be protected on the repository.
- `permissions: {}` sets default permissions to none; the `verify` job only reads repository contents.
- Only the `publish` job has `id-token: write`, so test/build jobs without OIDC needs do not receive token request permissions.
- `environment: release` only references the environment. Required reviewers and allowed tags/branches must be configured on the platform.
- The publish job must verify artifact digest and provenance before writing to the registry.
- The cloud trust policy must check the appropriate issuer, audience, subject, repository/ref/workflow/environment and grant a role that writes only to the release namespace.
- `packages: write` is a GitHub package permission; external cloud/registry permissions must still be restricted separately.

In real systems, avoid checking out and running scripts from a different revision in the publish job if those scripts are not in the verified revision. If the publish job must retrieve artifacts from the verify job, download artifacts by run ID and verify digest, commit SHA, and provenance before use. Do not use artifact name as sole proof.

## 10. Attacks That Short-Lived Tokens Cannot Stop

### Untrusted workflows receiving valid tokens

If a trust policy accepts any workflow in a repository, someone able to edit or trigger another workflow can make that job receive the role. The token is validly signed by the issuer, yet the workload is not the intended release workflow. Binding workflow/ref/environment and protecting workflow files narrows this path.

### Compromised dependencies or actions in an OIDC-enabled job

A malicious action or dependency running in a job granted `id-token: write` can request an OIDC token and use it while the job is running. Pinning actions, locking dependencies, minimizing steps in OIDC-enabled jobs, and separating privileged jobs reduce this likelihood.

### Credentials stolen during the session window

Malicious code can grab temporary credentials immediately after the job exchanges the token and use them before expiration. Shorter sessions narrow the window, while the role must limit actions and resources to reduce impact even if credentials are used.

### Confused deputy across multiple services

If multiple services accept the same audience or the same overly broad subject, a token issued for one purpose can be used on another service. Separating audiences and trust policies per service, and verifying tokens at the right endpoint, helps prevent one service from becoming an unintended privilege-granting intermediary.

### Modified tags or branches

A trust policy may allow `refs/tags/v*`, but if an inappropriate principal can create or move tags, an out-of-process commit can satisfy the condition. Protect tags, restrict creators, and verify tags point to reviewed commits. When possible, record the revision SHA in provenance and do not rely on tag names as content identifiers.

### Overly broad role permissions

Even when only a trusted workflow receives the token, the role might hold account admin, registry deletion, or multi-app deployment permissions. Constrain roles by action and resource; do not rely on workflow trustworthiness to justify global permissions.

## 11. Evaluating and Testing Trust Policies

Trust policies must be tested as part of security configuration. Reading YAML or IAM policies by eye is insufficient without verifying actual claims and effective permissions.

Testing workflow should include:

1. List workflows requiring federation and the target services they access.
2. Identify issuer, subject, audience, and claims genuinely emitted by the issuer.
3. Capture token claims in a safe test environment; do not write full tokens or secrets to logs.
4. Write policies with exact conditions; use equality whenever possible and narrow wildcards only when necessary.
5. Test valid cases: right repository, ref, workflow, environment, and audience must be accepted.
6. Test invalid cases: other repositories, other branches, pull requests from forks, other workflows, other audiences, and unprotected environments must be rejected.
7. Test role policies after token acceptance: only intended actions and resources are permitted.
8. Check session lifetimes, revocability, and target service logs.
9. Record policy version, reviewers, test results, and owner.

A policy test suite should include both positive and negative cases. If you only test that the release workflow receives the role, the team might miss that an experimental branch also receives the role. Negative cases detect overly broad wildcards and unbound claims.

## 12. Monitoring Federated Credential Usage

After issuing credentials, monitor how they are used. Cloud or registry audit logs should correlate principal/role sessions with OIDC claims or session tags if supported by the platform.

Record at minimum:

- Issuer, audience, subject, and claims used in trust decisions.
- Corresponding repository ID/name, ref, workflow, and environment.
- Run ID, job ID, and timestamp of token request/credential exchange.
- Granted role, session duration, and applied permission policy.
- Resource, action, outcome, and source address per service capability.
- Affected artifact digest, registry, or environment.

Do not log full JWTs, access keys, session secrets, or credentials. Tokens can contain internal details and are themselves bearer credentials while valid. When investigating, use event IDs, role session names, run IDs, and filtered claim metadata.

Set alerts for situations such as a role used from an unexpected repository/ref, abnormal spikes in role assumptions, deletion or admin actions outside task scope, sessions created from a new workflow, or release credentials used to deploy to a mismatched environment.

## 13. Responding When a Trust Policy Is Too Broad or Credentials Are Abused

When discovering a policy accepts inappropriate workloads or credentials are used abnormally:

1. Identify affected issuer, subject, audience, role, and resources.
2. Temporarily narrow or disable the risky trust binding if needed to prevent new credential issuance.
3. Revoke active sessions/credentials as supported by the provider; do not merely wait for the OIDC token to expire if a role session was issued separately.
4. Inspect audit logs for related role assumptions, publishes, tag edits, or deployments.
5. Check artifacts by digest, provenance, and environments that received artifacts.
6. Identify the workflow, action, dependency, or account that created the token acquisition path.
7. Update trust and role policies; re-test both valid and invalid cases.
8. Rotate static credentials that may have been accessed and review related secrets.
9. Record timeline, responders, impact scope, and audit evidence.

Narrowing a trust policy can disrupt pipelines if current conditions are shared by multiple workflows. Before making broad changes, identify legitimate workloads, craft targeted policies, and test within a controlled scope. During an active incident, prioritize blocking unintended credential issuance, then restore legitimate workloads one by one under tight policies.

## 14. Common Configuration Mistakes

| Mistake | Why it is dangerous | Remediation |
|---|---|---|
| Checking only issuer | Every workflow from the issuer becomes a candidate | Also verify audience, subject, and claims |
| Subject accepts any repository | Another pipeline can obtain the role unexpectedly | Restrict specific repository/owner or ID |
| Subject accepts any branch | Experimental branches can obtain release credentials | Bind ref/tag and protect release sources |
| Accepting shared audience | Tokens can be used at unintended services | Use dedicated audiences and verify at target service |
| Not binding workflow | New or modified workflows can request the role | Restrict workflow/reusable workflow and protect config files |
| Granting OIDC to jobs running PR code | Untrusted code can grab tokens | Separate PR jobs from OIDC jobs; avoid unnecessary token grants |
| Role has `*` permissions | Valid tokens can alter many resources | Restrict specific actions and resources |
| Relying solely on token lifetime | Dangerous actions can occur within the session | Combine tight trust policy, narrow role, and monitoring |
| Not testing denied cases | Wildcards or wrong claims go undetected | Test policies with invalid repository/ref/workflow/audience |
| Not correlating CI and cloud logs | Hard to trace which workflow assumed the role | Bind run ID, subject, role session, and artifact digest |

## 15. Identity Federation Design Checklist

- [ ] Exact issuer, token signature, and lifetime are verified.
- [ ] Audience is restricted per target service.
- [ ] Subject and claims identify a specific repository/workload.
- [ ] Ref, branch/tag, and event are restricted by task.
- [ ] Workflow or reusable workflow is bound when supported by the platform.
- [ ] Environment claim and protected environment are configured for release/production permissions.
- [ ] Workflow files, release scripts, and trust policies are protected by appropriate reviews.
- [ ] Jobs running untrusted code lack permission to request OIDC tokens.
- [ ] Role policy permits only necessary actions and resources.
- [ ] Publish, sign, staging deploy, and production deploy use separate roles when needed.
- [ ] Session duration is appropriately short, yet never treated as the sole control.
- [ ] Positive and negative tests exist for trust policies.
- [ ] Audit logs correlate claims, run ID, role session, artifact digest, and actions.
- [ ] Procedures exist to narrow trust, revoke sessions, and investigate when credentials are abused.

Short-lived tokens limit only how long credentials can be used. Trust policies decide which workloads can receive credentials; role policies decide what those credentials can do. Only when policies accept the exact required issuer, audience, repository, ref, workflow, and environment, while roles are scoped by resource, does identity federation reduce long-lived key risks without opening a broad permission path across the entire pipeline.
