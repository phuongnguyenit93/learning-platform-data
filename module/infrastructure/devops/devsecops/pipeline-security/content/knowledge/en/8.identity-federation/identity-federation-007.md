# Restricting Which Jobs Can Request Tokens and Which Services Can Accept Them

OIDC federation allows a CI/CD job to prove workload identity to a cloud provider or target service without storing long-lived access keys in the repository. This mechanism reduces static secrets, yet is secure only when both sides are controlled: which job is allowed to request a token and which service accepts that token. If any job can request tokens, or if a service only verifies that a token comes from a familiar issuer without restricting repository, workflow, and audience, unvetted code can receive unintended permissions.

Within **DEVSECOPS_PIPELINE_SECURITY**, federation must be designed as a two-way trust contract. CI issues a signed token with claims describing the workload; the target service verifies signature, issuer, audience, subject, and additional conditions; only then does it map the valid identity to narrow permissions. A valid token does not by itself prove that source code is safe, artifacts are trustworthy, or a user approved deployment. Those conditions must still be checked by separate branch policies, environment gates, provenance, and security gates.

## 1. Two Security Questions to Answer

Federation has two independent control points:

1. **Who is allowed to request a token?** This is a question about workflow/job permissions at the CI provider. Only jobs needing access to the target service should be granted permission to request OIDC tokens. Code running in a job with that permission must be treated as capable of requesting tokens.
2. **Which service accepts the token?** This is a question about trust policies and authorization on the receiving side. The service accepts tokens only from a specific issuer, for the exact audience, repository, workflow, ref, environment, and permitted purpose.

~~~mermaid
flowchart LR
    A["Workflow / Job"] --> B{"Is job permitted to request OIDC?"}
    B -->|No| C["No workload token"]
    B -->|Yes| D["OIDC issuer issues token"]
    D --> E["Receiving service / Identity provider"]
    E --> F{"Verify signature, issuer, audience, subject, and claims"}
    F -->|Fails| G["Deny"]
    F -->|Passes| H["Apply authorization policy"]
    H --> I["Short-lived credential / Narrow permissions"]
~~~

Controlling only one side is insufficient. A job permitted to request tokens but properly rejected by the service has no resource permissions. Conversely, an overly broad service-side trust policy can allow different jobs to assume the same role if they can obtain tokens from the accepted issuer.

## 2. What Is an OIDC Token and What Does It Prove?

An OIDC ID token is typically a signed JSON Web Token (JWT). The token contains claims issued by the issuer, such as:

- iss: issuer that issued the token.
- sub: subject, identifying the principal or workload context per the issuer's convention.
- aud: audience, identifying the service or service group allowed to receive the token.
- iat, nbf, exp: issued-at time, not-before time, and expiration time.
- CI-provider-specific claims, e.g., repository, project, ref, workflow, environment, event, or run.

A signed token proves that the issuer emitted those claims and the content has not been altered after signing, provided the signature is verified properly. The token does not prove that checked-out code was reviewed, scripts are non-malicious, dependencies are safe, or artifacts passed security gates. The target service must combine workload identity with appropriate release policies.

Distinguish three concepts:

- **OIDC token:** proof of workload identity issued by the CI issuer.
- **Federation/token exchange:** the process where the receiving service verifies the OIDC token and maps the valid workload to a local principal or credential.
- **Resource access credential:** short-lived token or credentials issued after exchange, with specific permissions on a registry, cloud resource, or API.

Do not treat an OIDC token as a universal access key for every service. Audience must restrict to the exact recipient; post-exchange credentials must have narrow scope and appropriate lifetime.

## 3. Granting Token Request Permissions Only to Needed Jobs

In GitHub Actions, the id-token: write permission lets a job request an OIDC token from GitHub Actions' issuer. This permission does not automatically grant cloud or registry write permissions; the target service must still verify the token and apply its trust policy. However, any code running in a job with this permission can attempt to request a token, making this a job-level security boundary.

Configuration principles:

- Set default workflow permissions to minimum, typically granting no OIDC permissions.
- Declare id-token: write only in jobs that truly require federation.
- Do not grant this permission to jobs running pull requests from forks or unvetted code.
- Separate test, build, publish, signing, and deploy jobs if they require different privilege levels.
- Do not run untrusted scripts, tests, package hooks, or local actions in the same job permitted to request tokens.
- Pin third-party actions and reusable workflows by full reviewed commit SHA.

You cannot use step boundaries to isolate code within the same job. If an earlier step runs untrusted code, it can leave background processes, modify files, or alter the environment to affect subsequent steps. Therefore, jobs with id-token: write should execute only controlled logic from trusted sources.

### 3.1. Example of separating test job and deploy job

The example below illustrates a test job that only reads source and a deploy job that has permission to request OIDC tokens. Actions in the example are placeholders; replace them with actions vetted by the organization and pinned by full SHA.

~~~yaml
name: verify-and-deploy

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    if: github.event_name == 'pull_request' || github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          persist-credentials: false
      - name: Run tests
        run: ./ci/test.sh

  deploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: test
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Exchange workload identity for deployment access
        uses: organization/security-actions/deploy-by-digest@<reviewed-full-commit-SHA>
        with:
          audience: https://deploy.example.internal
          artifact-digest: <verified-artifact-digest>
~~~

Key points:

- The test job lacks id-token: write, so it cannot request OIDC tokens under job permissions.
- The deploy job runs only on push to the designated branch and after the test job succeeds.
- The production environment must be configured with appropriate protections, reviewers, and branch restrictions.
- The deploy action must be independently managed, revision-pinned, and self-verify artifact digest/provenance before changing the environment.
- Do not feed pull request code into the deploy job. If promoting artifacts built in another job, verify source workflow, commit, and digest before use.

YAML if conditions do not replace branch protection. If users can edit workflows or push directly to the branch, this condition is insufficient to protect production.

## 4. Determining Which Services Are Permitted to Accept Tokens

Receiving services must have explicit trust policies. Never configure "accept every token signed by the CI issuer." One issuer can emit tokens for many different repositories, branches, workflows, and users.

A trust policy should specify:

| Condition | Question | Restriction example |
|---|---|---|
| Issuer (iss) | Which system issued the token? | Only configured official OIDC issuer |
| Audience (aud) | Which service is the token for? | Dedicated audience for deployment service or cloud provider |
| Subject (sub) | Which principal or workload context is permitted? | Designated repository, branch, environment, or subject template |
| Repository identity | Which repository/project is the token from? | Registered repository ID and owner ID |
| Ref/event | Which branch, tag, or event did the code come from? | Only protected release branch and valid push event |
| Workflow identity | Which workflow requested the token? | Approved workflow path/revision or reusable workflow |
| Environment | Does the job belong to a protected environment? | Production environment with approval policy |
| Lifetime | During what window is the token valid? | Valid exp, nbf, iat and short lifetime |

Specific claims and their usability in trust policies depend on the CI provider and receiving service. Consult provider documentation, inspect sample tokens in a test environment, and verify actual claims before deploying. Do not assume all issuers emit the same claim names or the same sub structure.

### 4.1. Restricting audience

Audience prevents a token issued for one service from being misused at another. The receiving service must compare aud against the expected value, following the exact data type and rules of the issuer. If a token contains multiple audiences, accept only when policy permits that exact set of audiences.

Avoid generic audiences shared across services with differing privilege levels. A token issued for a deployment API should not be accepted at a registry or signing service without justification and dedicated policy. If supported by services, use separate audiences per recipient or functional group.

### 4.2. Restricting subject and repository source

sub is usually an important claim for identifying workloads. With GitHub Actions, the default subject can carry repository and ref, environment, or pull request context; exact format varies by event type and can be customized via subject templates.

Common default format examples:

~~~text
repo:ORGANIZATION/REPOSITORY:ref:refs/heads/main
repo:ORGANIZATION/REPOSITORY:environment:production
repo:ORGANIZATION/REPOSITORY:pull_request
~~~

These are illustrative examples, not an exhaustive list for all configurations. Services must use actual subject values from verified issuers. Avoid overly broad wildcards like accepting every repository in an organization or every ref. When supported, add repository ID and owner ID conditions to reduce reliance on mutable names.

### 4.3. Restricting workflow and reusable workflow

Restricting only repository and branch can be insufficient. One repository can contain multiple workflows: test workflow, release workflow, and deploy workflow. If a service grants the production role to any workflow on the main branch, another workflow can receive the same permissions outside its intended purpose.

When the issuer provides appropriate claims, restrict workflow path/revision or reusable workflow identity. With GitHub Actions, claims like workflow_ref, workflow_sha, job_workflow_ref, or job_workflow_sha can help identify the caller workflow and reusable workflow; actual availability and values must be verified against the token/configuration in use.

Pin reusable workflows and external actions by full SHA. If the trust policy permits only workflows managed under repository policy, ensure jobs cannot invoke alternative workflows or pass unchecked inputs to alter privileged behavior.

### 4.4. Restricting event, ref, and environment

A token from a push to a release branch can carry a different trust level than a token from pull_request. The receiving service must distinguish events and refs when the issuer provides those claims. Do not grant production privileges to tokens from pull requests, experimental branches, or unprotected tags.

An environment claim can prove a job is running in an environment declared by the CI provider. However, an environment name alone does not prove approval occurred. Environment protection must be configured at the CI provider and approval events recorded separately. The receiving service should require the exact environment claim while relying on CI policies and approval evidence per organizational design.

## 5. Verifying Tokens on the Receiving Service Side

Before accepting a token, the service or identity provider must execute a complete verification process. Never merely decode a JWT and read claims; decoding does not verify signatures.

Key steps:

1. **Identify permitted issuer:** compare iss against the exact configured issuer URL; do not accept issuers supplied by the request itself.
2. **Fetch trusted verification keys:** use OIDC discovery metadata and the configured issuer's JWKS endpoint; handle key rotation per metadata.
3. **Verify signature:** check the signature using the appropriate key and allowed algorithms; reject insecure algorithms or none.
4. **Check audience:** confirm the token was issued for the exact receiving service.
5. **Check timing:** verify exp, nbf, iat per policy and small clock skew; reject expired or not-yet-valid tokens.
6. **Check subject and claims:** verify repository/project, ref, event, workflow, environment, and mandatory conditions.
7. **Apply authorization:** map the valid identity to a role with least privilege on the exact resources.
8. **Record audit event:** store principal, necessary claims, decision, role, resource, and correlation metadata; do not store the intact token.

If a required claim is missing or malformed, deny by default. Do not infer claims from headers, query parameters, or client-supplied inputs. Values used for trust decisions must come from verified tokens or internal policies.

## 6. Trust Policy Model on the Service Side

The example below is a simulated policy to illustrate conditions. It is not direct syntax for AWS IAM, Azure federated credentials, Google Cloud Workload Identity Federation, or a specific provider. In actual configuration, translate equivalent conditions into the receiving platform's format.

~~~yaml
trusted_issuer: https://token.actions.githubusercontent.com
accepted_audience:
  - https://deploy.example.internal

required_claims:
  repository_id: <approved-repository-id>
  repository_owner_id: <approved-owner-id>
  ref: refs/heads/main
  event_name: push
  workflow_ref: organization/application/.github/workflows/deploy.yml@refs/heads/main
  environment: production

authorization:
  principal: application-production-deployer
  allowed_actions:
    - deploy:production-service
  credential_ttl: short
~~~

Placeholder values must be replaced with real IDs and claims. If the provider does not emit a specific claim or the receiving service cannot evaluate it, do not pretend the policy protects that condition; choose an equivalent control at the CI provider or identity layer.

Do not map every valid token to the same role. For example, a test token might be accepted by a service that only reads artifact metadata, whereas a production deploy token needs tighter subject, workflow, environment, and approval policies.

## 7. Separating Receiving Services and Permissions by Purpose

Each service should accept audiences and workload identities matching its function. A design might separate:

| Receiving service | Suggested audience | Permitted workload | Post-federation permissions |
|---|---|---|---|
| Artifact metadata service | Dedicated audience for metadata | Approved check job | Read metadata or provenance |
| Package registry | Dedicated audience for publish | Publish job on protected branch/tag | Write exact package namespace |
| Signing service | Dedicated audience for signing | Signing job that passed gates | Request signing of verified digest |
| Staging deployment | Audience for staging | Staging deploy workflow | Update staging resources |
| Production deployment | Audience for production | Production deploy workflow in protected environment | Deploy approved artifact digest |

Separating audiences does not replace role scope, yet it reduces the risk of tokens being used on the wrong service. The receiving service should also verify action and resource in requests; a valid token for deployment does not mean the principal is permitted to delete or administer all resources.

## 8. Common Risks When Configuring Federation

**Granting id-token: write at workflow level.** Every job can inherit the permission unless restricted. Grant it only on the exact job needing federation.

**Jobs with OIDC permission running pull request code.** Scripts, dependency hooks, or untrusted actions can request tokens. Separate jobs and runners; do not place unvetted code in jobs with token permissions.

**Trust policy checking only issuer.** Many repositories and workflows can share an issuer. Restrict audience, subject, repository ID, ref, event, and workflow.

**Shared audience across multiple services.** Tokens can be accepted by services outside their original purpose. Use specific audiences and verify strictly on the receiving side.

**Overly broad subject wildcards.** Allowing any branch or any repository defeats the trust boundary. Use narrow conditions and prefer stable IDs when supported by the provider.

**Trusting environment name without protecting environment.** A job can declare the same name without review. Combine environment protection and approval auditing.

**Not checking workflow claims.** Another workflow in the same repository can obtain production permissions. Restrict workflow or reusable workflow identity when possible.

**Only decoding JWT.** Claims can be forged without verifying signature, issuer, audience, and lifetime. Use maintained OIDC verification libraries or services.

**Logging tokens for debugging.** Bearer tokens can be reused during their validity window. Log only necessary claims and verification outcomes; protect logs.

## 9. Detecting and Responding When Tokens Are Abused

Monitor signals:

- Test or pull request jobs requesting OIDC tokens without business need.
- Token exchanges coming from repositories, branches, workflows, or environments outside the allowlist.
- One workload subject requesting unusual multiple audiences or roles.
- Tokens used from runners, network addresses, or timestamps inconsistent with the run.
- Post-exchange credentials accessing resources outside expected scope.
- Trust policy, subject template, audience, or role mapping modified out-of-band.
- A shared service account appearing in activity unrelated to registered runs/jobs.

When suspected:

1. Pause the job/workflow and block the involved workload subject or trust binding.
2. Revoke post-exchange credentials; reduce lifetimes or temporarily disable roles if needed.
3. Inspect audit logs of the CI issuer, identity provider, cloud, registry, and target services.
4. Identify run ID, attempt, job, workflow revision, source SHA, and accessed resources.
5. Inspect changes to trust policies, artifacts, packages, and deployment environments.
6. Fix job conditions and trust policies; issue new credentials after verifying trusted sources.
7. Re-enable federation function by function and monitor subsequent exchanges.

Do not just rotate keys if the problem is an overly broad trust policy. If every job in the repository is still allowed to assume the production role, new tokens will continue to be abusable.

## 10. Two-Sided Federation Checklist

**At CI provider — job requesting token**

- [ ] Default OIDC permissions are disabled or not broadly granted at workflow level.
- [ ] Only jobs needing federation have id-token: write or equivalent permission.
- [ ] Jobs with tokens do not run code from pull requests or unvetted dependencies.
- [ ] Workflows and actions are protected, reviewed, and revision-pinned.
- [ ] Jobs run on runners matching trust level and use credentials only for the needed duration.
- [ ] Production environment has protection and approval policies.

**At receiving service — token accepted**

- [ ] Issuer is statically configured and signatures are verified with keys from trusted metadata/JWKS.
- [ ] Audience is verified accurately and dedicated to the receiving service.
- [ ] Subject, repository/project ID, owner ID, and ref are restricted per policy.
- [ ] Event, workflow/reusable workflow, and environment are checked when claims are available.
- [ ] exp, nbf, iat, and token lifetime are verified.
- [ ] Missing required claims or invalid tokens are denied by default.
- [ ] Post-federation principal has permissions only on exact resources and actions.
- [ ] Short-lived credentials; bearer tokens are not written to logs or artifacts.
- [ ] Audit logs record principal, decision, role, resource, and run correlation.

## Conclusion

Secure federation requires restricting both which jobs are permitted to request tokens and which services are permitted to accept tokens. At the CI provider, OIDC permissions must be granted solely to trusted jobs and never shared with unvetted code. On the receiving side, signature, issuer, audience, subject, repository, ref, workflow, environment, and lifetime must be verified before mapping to a narrow role. When both sides enforce policies, record audit metadata, and link token exchanges with runs/jobs and artifact digests, pipelines can use short-lived credentials while maintaining control over the origin and permission scope of every access.
