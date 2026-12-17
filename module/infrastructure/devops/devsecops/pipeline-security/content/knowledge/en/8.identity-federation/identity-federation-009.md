# Preventing Identities of Untrusted Flows from Receiving Special Privileges

Identity federation allows a CI/CD job to prove its identity to a cloud provider or external service and exchange an OIDC token for temporary credentials. This mechanism reduces the need to store long-lived access keys in repository secrets. However, short-lived credentials can still be very powerful. If a trust policy accepts identities from pull requests, unprotected branches, or untrusted workflows, an unsafe execution flow can obtain the exact access privileges meant only for release jobs.

In the **Identity Federation** section of the `DEVSECOPS_PIPELINE_SECURITY` module, a direct requirement is **preventing identities of untrusted flows from receiving special privileges**. The module scope covers securing the entire pipeline from source code and workflow definitions to runners, dependencies, secrets, and released artifacts. Therefore, trust policies must bind identity to the exact approved repository, event, ref, workflow, or environment; jobs may request tokens only when needed; and target-system roles must be granted only least privilege.

## 1. How Does Identity Federation in CI/CD Work?

With OpenID Connect (OIDC), the CI platform acts as an identity provider (IdP). When a job is permitted to request a token, the platform issues a signed JWT. The JWT contains issuer, audience, and claims describing the run context. The cloud provider or target service verifies signature, issuer, audience, and trust conditions, and can then issue temporary credentials for the designated role.

Basic flow:

```mermaid
sequenceDiagram
    participant J as CI job
    participant I as CI OIDC provider
    participant C as Cloud identity service
    participant R as Cloud role
    J->>I: Request OIDC token
    I-->>J: JWT with issuer, audience, and claims
    J->>C: Send JWT to exchange for credential
    C->>C: Verify signature and trust policy
    C->>R: Determine role permitted to assume
    R-->>J: Temporary credential per role permissions
    J->>R: Call API within granted scope
```

Four control layers must be distinguished:

- **Issuer (`iss`):** identifies which IdP issued the token. The provider must trust the exact issuer and check the IdP's signing keys/metadata.
- **Audience (`aud`):** identifies which service the token was issued for. Trust policies must require the exact audience for the token-receiving service, preventing tokens issued for another purpose from being reused.
- **Subject (`sub`):** identifies the subject or workload context per the IdP's format. This is often the key condition for restricting repository, ref, or environment.
- **Additional claims:** may describe repository ID, owner, event, workflow, ref, environment, reusable workflow, or runner. Use only claims that the provider genuinely receives and supports as policy conditions.

An OIDC token does not create access permissions by itself. Actual permissions come from the role or service account the trust policy permits the job to assume. Hence, you must protect **token request permissions**, **token exchange conditions**, and **post-exchange role permissions** simultaneously.

## 2. What Constitutes an Untrusted Flow?

A flow is considered untrusted when its code, configuration, or controlling data can originate from unauthorized persons or has not undergone sufficient review. Common cases include:

- Pull requests from forks or external contributors.
- Pull requests on internal branches whose changes are unreviewed, especially when modifying workflows, build scripts, or actions.
- Experimental branches, personal branches, or tags that unauthorized users can create.
- Workflows triggered by events with user-controlled payloads.
- Privileged workflows calling unpinned and uninspected reusable workflows or actions.
- Workflows running after another workflow and downloading artifacts from an untrusted run.
- Shared self-hosted runners alongside jobs with internal network access or sensitive credentials.

You cannot rely solely on the initiator's name or the fact that a workflow resides in the main repository to conclude a run is trustworthy. A job running in an internal repository can still execute code supplied by a fork. A workflow triggered from a protected branch can still download and execute scripts or artifacts produced by another workflow.

Trust boundaries must be defined based on **code source, trigger event, ref, workflow revision, runner, input artifacts, and ability to modify configurations**. If any input can be controlled by an untrusted contributor, the job must not receive an identity with special privileges unless an independent verification layer and explicit policy allow it.

## 3. Configuration Patterns That Can Mistakenly Grant Privileged Identities

| Configuration mistake | Why it is dangerous | Required control |
|---|---|---|
| Trust policy checks overly broad repository name | Any branch, tag, or event type in the repository can match | Exact matching on subject/ref/environment and needed claims |
| Accepting wildcards like `repo:ORG/REPO:*` | Can accept pull request contexts or unprotected branches | Use exact conditions; use wildcards only with documented justification and proven scope |
| Pull request check job has `id-token: write` | Pull request code can request OIDC tokens | Grant token permission only to dedicated deploy jobs |
| Production environment lacks branch restrictions | Workflows from unintended refs can request approval or access the environment | Required reviewers and deployment branch/tag rules |
| Privileged workflow executes pull request code | Untrusted code runs in the target repository's privileged context | Never check out/execute PR code in privileged workflows |
| Workflow after `workflow_run` trusts artifacts from prior run | Artifacts could be created by an untrusted workflow or commit | Verify run ID, repository, head SHA, artifact source, digest, and content before use |
| Unpinned reusable workflows or actions | Execution content can change without caller changing | Pin commit SHAs and review shared workflow changes |
| Cloud role has broad administrative privileges | Abused valid tokens cause major impact | Task-specific roles, small resource scope, and short-lived sessions |

### Example of GitHub Actions subjects

GitHub Actions generates subject (`sub`) based on execution context. Common default formats include:

- Job running on a branch: `repo:ORG/REPO:ref:refs/heads/BRANCH`
- Job running on a tag: `repo:ORG/REPO:ref:refs/tags/TAG`
- Job bound to an environment: `repo:ORG/REPO:environment:ENVIRONMENT`
- Pull request event: `repo:ORG/REPO:pull_request`

The actual format can change if an organization configures a custom subject claim template. Always inspect the tokens/claims actually issued by the IdP and the provider's documentation before writing trust policies.

Easily overlooked point: when a job uses a GitHub Environment, the default subject contains the environment name instead of the branch ref. Therefore, a trust policy matching `repo:ORG/REPO:environment:production` must be accompanied by the environment's branch/tag deployment rules, required reviewers, and workflow protection. If you only check this subject while the environment allows all branches, the branch boundary is unprotected.

## 4. Designing Trust Policies Around Approved Identities

Trust policies should restrict as specifically as possible using attributes supported by the provider:

1. **Exact issuer:** trust only the configured official IdP.
2. **Exact audience:** accept only tokens intended for the token-receiving service.
3. **Repository or repository ID:** restrict to the exact repository and owning organization. If the provider supports stable ID claims, use them to reduce reliance on repository names.
4. **Ref or environment:** accept only protected branches/tags or environments with approvals and deployment rules.
5. **Workflow identity:** if the provider supports workflow or reusable workflow claims, restrict which release workflows may request the role.
6. **Events:** exclude pull requests and inappropriate events when the provider supports claim conditions for them.
7. **Role permissions:** after authenticating identity, the role still holds only required permissions on specific resources.

Not every provider supports all claims or allows using every claim in trust policies. For example, a service might support only `aud` and `sub` for GitHub OIDC. Do not add conditions based on claims unsupported by the provider and assume the policy protects them. If branch control is needed when subject contains only environment, configure branch rules on the environment itself and protect edit permissions for that configuration.

### Example AWS trust policy for production environment

The JSON below illustrates a trust policy accepting only tokens with the AWS STS audience and the exact production environment subject in a specific repository. Replace `ORG`, `REPO`, and the account ID with real values. The OIDC provider `token.actions.githubusercontent.com` must be registered in the AWS account.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:ORG/REPO:environment:production"
        }
      }
    }
  ]
}
```

This policy only authenticates which identity is permitted to assume the role. It does **not** restrict AWS actions after the role is assumed. Attach a separate permission policy to the role, permitting only necessary deploy actions on the exact resources. Additionally, the `production` environment in GitHub must restrict permitted deploy branches/tags and enable required reviewers. An environment-based subject does not itself prove the branch is `main`.

With providers supporting dedicated workflow/ref claims, you can additionally bind the release workflow, repository ID, or ref per provider documentation. With AWS, do not assume every custom GitHub claim can be used as an IAM condition key; design based on claims AWS genuinely supports.

## 5. Granting `id-token: write` Only to Jobs Needing Identity Federation

In GitHub Actions, `id-token: write` lets a job request OIDC tokens from GitHub. This permission does not automatically grant repository write permissions or cloud permissions, yet if the trust policy allows it, the job can exchange the token for external credentials. Hence, jobs running untrusted code should not receive this scope.

Example separating check and deploy jobs:

```yaml
name: release

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Run tests
        run: ./ci/test.sh

      - name: Build candidate
        run: ./ci/build.sh

      - name: Upload candidate
        uses: actions/upload-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: candidate
          path: dist/

  deploy:
    if: ${{ github.event_name == 'push' && github.ref == 'refs/heads/main' }}
    needs: verify
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Download candidate
        uses: actions/download-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: candidate
          path: dist/

      - name: Verify artifact provenance
        run: ./ci/verify-provenance.sh dist/

      - name: Obtain cloud credentials and deploy
        run: ./ci/deploy-with-oidc.sh dist/
```

Configuration points alongside the workflow:

- The `verify` job has no `id-token: write`, receives no production secrets, and holds only repository read access.
- The `deploy` job runs only after `verify` succeeds and on pushes to `main`. The `if` condition is an auxiliary control, not a replacement for branch protection or trust policies.
- The `production` environment must have required reviewers and deployment branch rules allowing only approved branches/tags. Permissions to edit environment protections must also be controlled.
- The cloud trust policy must match the expected issuer, audience, and subject/environment. The cloud role has permissions only to deploy the target service.
- Artifacts must undergo digest and provenance verification before deployment. Do not implicitly trust an artifact merely because it was downloaded from the same workflow run; verify repository, run, commit, and creation source.
- Actions must be pinned to reviewed full commit SHAs. Placeholder SHAs in the example must be replaced before use.

If a job needs to upload SARIF reports, write packages, or create releases, grant the exact scope for that job. Do not grant `id-token: write` merely because the workflow has another deploy job.

## 6. Protecting Triggers and Privileged Workflows

Trust policies cannot compensate for a workflow allowed to execute untrusted code in a privileged context. Design triggers and cross-workflow data paths carefully.

**Pull requests:** Jobs running code from pull requests, especially forks, should have only read access and receive no secrets or OIDC. If testing from forks is required, run in isolated runners and treat output artifacts as untrusted data until verified.

**`pull_request_target`:** This event runs workflows in the context of the target repository and may hold higher permissions/secrets than ordinary pull requests. Never check out and execute code, scripts, or actions supplied by the pull request in that workflow. If automated labeling or metadata responses are needed, treat event data as untrusted input and do not grant privileged cloud identities.

**`workflow_run`:** A workflow triggered after another workflow can run with elevated privileges. Never download and execute artifacts, scripts, or repository state produced by an untrusted source workflow. Verify repository, workflow identity, run ID, head SHA, artifact digest, and contents before consumption. Never use artifacts as a channel to pass executable code into privileged jobs.

**`workflow_dispatch`:** Restrict who can trigger and which branches are allowed to run. Inputs are caller-supplied data; validate and verify them before use in commands or policies.

**Reusable workflows:** Pin reusable workflows to reviewed commit SHAs; inspect caller, passed permissions, and forwarded secrets. A called workflow cannot escalate beyond permissions granted by the caller, yet the caller can grant overly broad permissions. If the provider supports workflow identity claims, include approved reusable workflows in the trust policy.

**Tags and releases:** Allow release tags to be created only by authorized users/groups, protect tag rules, and verify tags point to reviewed commits. Do not treat every tag as a trusted source merely because its name resembles a release version.

## 7. Preventing OIDC Token Leaks and Abuse

An OIDC token is a bearer token during its validity window: any party obtaining the token and satisfying exchange conditions can attempt to use it. Temporary credentials reduce exposure duration, but do not eliminate risk if tokens are logged or exfiltrated.

Controls to apply:

- Request tokens immediately before the step needing access to the target service; do not create tokens early and leave them in the workspace.
- Do not print JWTs, access tokens, credential responses, or sensitive environment variables to logs.
- Do not store tokens in caches, artifacts, build files, or step outputs.
- Restrict runner network egress if the job only needs to call specific services.
- Use short-lived session credentials and cap session durations per provider capabilities.
- Grant separate roles for staging and production; avoid using one shared admin role.
- Inspect credential issuance logs and cloud API activity to detect tokens used outside expected workflows or timeframes.
- Revoke relevant roles/trust relationships or credentials when misconfigurations are detected; identify accessed artifacts and resources.

Do not pass OIDC tokens to third-party actions if the action does not need to call the target system. When using an action to obtain credentials, review the action's code and source, pin its SHA, and restrict job permissions.

## 8. Auditing Federated Identities

An auditable deployment must link evidence from CI to the cloud:

| Evidence | Question to answer |
|---|---|
| Repository, repository ID, and source revision | Which code was tested and released? |
| Event, ref, workflow file, and workflow revision | What triggered the job and which workflow executed? |
| Job identity and verified OIDC claims | Which identity requested the token and why was it accepted? |
| Issuer and audience | Which IdP did the token come from and which service was it for? |
| Role/service account and session ID | Which permissions were temporary credentials exchanged into? |
| Environment approval | Who or which policy permitted deployment? |
| Artifact digest and provenance | Which artifact was verified and deployed? |
| Cloud API audit log | Which actions did the credentials perform on which resources? |

CI logs and cloud logs should share correlating details like workflow run ID, session name, role ARN/service account, artifact digest, and deployment ID. Avoid logging entire tokens or secrets to create links; use non-sensitive metadata and session identifiers.

When investigating a job that assumed unintended privileges, determine which claims caused the trust policy to match, which trigger and workflow revision ran, who could edit related configurations, which APIs the credentials called, and which artifacts were impacted. Then revoke or narrow permissions, fix trust policies, protect environments/branches, and reassess deployments during the affected period.

## 9. Trust Policy and Workflow Review Checklist

- **Issuer:** Does the provider trust only the expected OIDC issuer?
- **Audience:** Is the audience matched strictly to the token-receiving service?
- **Subject:** Does the subject restrict to the exact permitted repository and branch, tag, or environment?
- **Repository identity:** If supported, does the policy check repository ID/owner ID to avoid relying on mutable names?
- **Workflow:** Is the workflow or reusable workflow permitted to request the role reviewed and pinned to a trusted revision?
- **Event:** Are pull requests, forks, uncontrolled workflow dispatches, and untrusted triggers excluded?
- **Environment:** Does production have required reviewers and deployment branch/tag rules?
- **Job permission:** Do only jobs needing federation have `id-token: write`?
- **Role:** Does the role have only necessary permissions on exact resources and an appropriate session lifetime?
- **Artifact:** Are digest/provenance verified before deploy; are artifacts from untrusted workflows never executed directly?
- **Runners and secrets:** Do privileged jobs run on appropriate runners without receiving unnecessary data/secrets?
- **Audit:** Can claims, role sessions, cloud APIs, artifacts, and approvals of a deployment be traced?

A security gate should deny release if subject/audience do not match exactly, the workflow is not on the trusted list, the environment is unapproved, the role exceeds needed scope, or the artifact lacks valid provenance. Exceptions must have an owner, justification, scope, and expiration; never let a job bypass trust policies itself.

## Conclusion

Identity federation enables CI/CD to access external systems with short-lived credentials, yet its safety depends on ensuring only the right workloads can receive credentials. Bind issuer, audience, subject, and provider-supported claims; protect branches, workflows, and environments; grant `id-token: write` only to release jobs; restrict roles; and verify artifacts before deployment. Thus, untrusted flows cannot leverage a repository's general identity to obtain special privileges.
