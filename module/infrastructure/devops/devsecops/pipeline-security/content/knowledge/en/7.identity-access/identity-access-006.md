# Restricting Inherited Permissions When Calling Other Pipelines or Services

## Why inherited permissions can expand the blast radius

A CI/CD pipeline rarely operates in isolation. A workflow may call a reusable workflow, trigger a pipeline in another repository, send requests to a registry, invoke a security scanning service, retrieve information from a secret manager, or request deployment permissions from the cloud. Each invocation is a transfer of data and authority between components.

Risk arises when the called component automatically receives all permissions of the calling component. A job that only needs to compile code might inadvertently receive a package-write token; a shared reusable workflow might receive production secrets even though it only needs to read a repository; a downstream pipeline might be triggered using a credential with broader permissions than it needs. When multiple calls are chained together, initial permissions can propagate across multiple repositories, runners, services, and environments.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, every pipeline or service invocation must be treated as a delegation boundary. The caller must specify the intent and the permissions allowed to be delegated. The callee must verify the caller's identity, restrict permissions by task, and never assume all accompanying information or credentials are trustworthy. The objective is to prevent unintended privilege propagation, reduce the blast radius, and preserve evidence of who requested which action.

After this lesson, the reader will be able to:

- Distinguish human identities, workload identities, application identities, and resource access permissions.
- Identify ambient authority, inherited permissions, and confused deputy flaws in pipeline chains.
- Design caller/callee boundaries with input contracts, permission ceilings, and separate identities.
- Restrict tokens, secrets, roles, and scopes when calling reusable workflows, downstream pipelines, or external services.
- Use short-lived credentials and OIDC federation with issuer, audience, subject, and environment constraints.
- Distinguish delegating user permissions from workload permissions.
- Audit permission paths across pipelines and respond when credentials are exposed.

## 1. Identity and permission are two different concepts

Identity answers the question **who or which component is performing the action**. Permission answers the question **what that identity is allowed to do on which resource**. A pipeline may run under a GitHub App identity, service account, managed identity, cloud role, or build account. Each identity requires its own task-specific permissions.

| Identity type | Examples | Typically required permissions |
|---|---|---|
| User | Developer, reviewer, release manager, operator | Open pull requests, approve, trigger releases per role |
| Workload identity | Build job, deploy workflow, runner agent | Read code, write artifacts, deploy to the exact environment |
| Application identity | GitHub App, GitLab integration, CI service principal | Create checks, read repositories, or call granted APIs |
| Service identity | Registry client, secret manager client, scanner service | Access authorized APIs and resources |
| Resource identity | Cloud role, Kubernetes service account, database role | Execution permissions on target resources |

Do not assume that the person triggering a pipeline must automatically pass all their privileges to every job. Nor should you assume a job can use every privilege held by a runner or service account simply because a credential happens to exist in the environment.

Concepts to distinguish:

- **Principal:** an identity authenticated and assigned permissions by a system.
- **Permission:** an allowed operation, such as reading a repository, writing a package, or updating a deployment.
- **Scope:** the range of resources or operations a token/credential can access.
- **Audience:** the intended target service authorized to accept the token.
- **Claim:** an attribute about an identity or context, such as repository, branch, workflow, environment, or tenant.
- **Credential:** proof used to verify an identity, such as a token, certificate, key, or signed assertion.
- **Delegation:** a principal allowing another principal to perform a defined set of actions within an explicit scope.
- **Impersonation:** one component acting as another identity; must be tightly controlled because it can obscure the true actor.

A valid token does not guarantee appropriate permissions. Nor is a valid identity automatically allowed to perform every action supported by the target service. Decisions must rely on principal, audience, scope, claims, lifetime, and resource policies.

## 2. Where do inherited permissions appear?

Permissions can propagate through many mechanisms. Some are intentionally supported by platforms; others arise from convenient configurations or shared environments.

| Mechanism | How permissions are transferred | Risk |
|---|---|---|
| Direct token passing | Caller sends a bearer token to the callee | Callee can use every permission in the token, including unneeded ones |
| Secret inheritance | Child workflow or pipeline receives all caller/project secrets | Unrelated secrets exposed to untrusted code or jobs |
| Reusable workflow | Called workflow runs within the permission context granted by the caller | A shared workflow may receive overly broad permissions or be modified for abuse |
| Downstream pipeline | Pipeline A triggers pipeline B using a trigger token or service identity | Trigger token/creator permissions may exceed pipeline B's scope |
| Shared runner | Subsequent jobs can access credentials, workspaces, or agent state from prior jobs | Residual permissions cross job boundaries |
| Cloud role assumption | Job exchanges CI identity for a cloud role | Broad trust policies allow unintended branches/repositories/workflows to assume the role |
| Service connection | Pipeline uses a connection configured at the project/organization level | Multiple pipelines may share one over-privileged service principal |
| Environment variables/context | Tokens or credentials automatically appear in the job environment | Code running in the job can read credentials unnecessary for its task |
| Workflow outputs/artifacts | Data or parameters from another workflow are consumed | Data is tampered with or lacks origin verification |

A system might not have a feature explicitly named "inherit permissions" yet still exhibit permission inheritance through forwarded tokens, credentials mounted on runners, shared service connections, or default build account roles. Therefore, trace the effective permissions a process can actually exercise, not merely the configuration visible at the workflow level.

## 3. Ambient authority and confused deputy flaws

### Ambient authority

Ambient authority is authority already present in the environment that a component can exercise even when the current task does not request it. Examples:

- A runner holds an environment variable containing a repository write token.
- A build container has the container host control socket mounted.
- A test job runs under a service account authorized to read production secrets.
- A CI agent retains cloud credentials in a shared profile.
- A child workflow can read all repository secrets because the caller passes them via inheritance.
- A downstream pipeline can use a project-level service connection without specifying it in the invocation.

Ambient authority allows seemingly harmless code paths to perform privileged actions. A compromised installed dependency, test script, or build plugin can read credentials from the environment and exercise those privileges.

How to reduce ambient authority:

- Inject credentials only into the jobs that need them and only in the required steps.
- Use ephemeral runners; destroy workspaces, processes, and credentials after the job.
- Do not attach over-privileged service accounts to all runners.
- Separate build, artifact signing, and deployment jobs into distinct identities.
- Do not mount sockets, credential files, or sensitive directories when a job does not need them.
- Restrict network egress so job code cannot arbitrarily exfiltrate credentials.
- Inspect effective permissions from inside the job via the identities and APIs it can reach.

### Confused deputy

A confused deputy occurs when a higher-privileged component performs an action on behalf of a caller without verifying whether the caller is authorized to request that action. For example, a deployment workflow holding production privileges accepts inputs from a pull request pipeline and deploys a ref supplied by a contributor. The deployment workflow is the privileged deputy; the caller abuses it to perform actions beyond the caller's own privileges.

Another scenario is a build service holding a registry write token. An untrusted pipeline could call the build service and request publishing arbitrary packages. If the service checks only that the request is structurally valid without verifying repository, branch, approval, and release policy, it becomes a confused deputy.

To prevent this flaw, the callee must independently evaluate the caller's permissions and business conditions. Never treat caller authentication alone as sufficient to approve every action. The callee must know who is requesting, for which resource, what evidence proves intent, and what the caller's maximum permitted authority is.

## 4. Modeling delegation flows across pipelines

Trace permissions alongside data across every invocation. For example:

```mermaid
flowchart LR
    A[Developer / Pull request] --> B[CI pipeline A]
    B --> C[Reusable workflow B]
    C --> D[Artifact registry]
    B --> E[Scanner service]
    B --> F[Release pipeline C]
    F --> G[OIDC identity provider]
    G --> H[Cloud deploy role]
    H --> I[Production environment]
    J[Policy and approval] --> F
    K[Audit records] --> B
    K --> C
    K --> E
    K --> F
    K --> H
```

For each arrow, document:

1. Principal on the calling side and principal on the receiving side.
2. Credential or token used; who issues it and who verifies it.
3. Audience, scope, claims, and lifetime.
4. Data passed: ref, commit SHA, artifact digest, parameters, or reports.
5. Maximum permissions the caller is allowed to delegate.
6. Conditions the callee must independently verify before acting.
7. Which logs link the invocation to the actual action.

A diagram showing only jobs without identities and permissions omits the most critical part of the threat model. One pipeline calling another service is a delegation relationship, not merely a technical step.

## 5. Principles for restricting permissions when calling other components

Apply the following principles to reusable workflows, downstream pipelines, service APIs, and cloud roles.

### Attenuation along the call chain

A callee's permissions must never exceed the maximum permissions the caller is authorized to delegate. As a call chain lengthens, each step retains only the permissions required for the next task. If a caller only has permissions to read a repository and write staging artifacts, it must not be able to trigger a callee with production deploy permissions merely by passing a parameter.

### Do not pass credentials when only data is needed

If a callee only needs to know a commit SHA or artifact digest, pass that value as validated data. Do not pass the caller's token so the callee can look up data itself when a separate narrow read permission can be issued. Credentials and data serve different purposes; avoid using tokens as a convenient transport mechanism.

### Constrain audience and target resources

Tokens should be issued for the exact target service. A token meant for a registry must not be accepted by a deployment API. When a system supports distinct audiences, specify a concrete audience and verify it at the callee. Scope should restrict the specific repository, project, package, environment, or resource accessed.

### Short-lived and revocable credentials

Prefer short-lived tokens issued just before the action and expired afterward. Avoid long-lived PATs or service tokens shared across multiple workflows or persisted on runners. Maintain revocation, rotation, and usage monitoring procedures.

### Separate identities by task

Build, scan, sign, publish, and deploy typically require different permissions. Use separate workload identities to reduce blast radius. Never share a single service account across all jobs just to simplify configuration.

### Limit delegation hops

Every hop increases verification complexity. Keep call chains short and clearly owned; avoid pipeline A calling B, B calling C, C calling D while all reuse one initial token. When multiple steps are needed, re-authenticate at each boundary and log linked run IDs.

### Callee independent verification

Do not rely solely on the caller's policy. The callee must verify repository, workflow identity, ref, commit SHA, artifact digest, environment, and approval prior to sensitive actions. This protects against a misconfigured or compromised caller.

## 6. Distinguishing human permissions from workload permissions

A pipeline may be triggered by a user, yet jobs typically run under machine identities. Clearly decide whether a downstream action uses the caller's permissions or a workload's permissions.

| Model | Identity used at target service | When appropriate | Risks to control |
|---|---|---|---|
| User delegation / on-behalf-of | Service acts within permissions delegated by the user | Action must reflect user's authority and accountability | User token exposure; scope exceeding intent; broken audit linkage |
| Workload identity | Service identifies the job or service account | Automated tasks like build, scan, publish, or deploy | Broad trust policies; untrusted workloads obtaining roles |
| Shared service account | Multiple jobs share one principal | Only in small, tightly controlled scopes | Difficult attribution and large blast radius |
| Token exchange | Caller exchanges current token for a new token scoped to target audience/scope | Service chains requiring controlled permission transfer | Misconfigured issuer/audience/subject or allowing overly broad token exchange |

Do not put a developer's login session access token into a pipeline for convenient service access. That token may carry broad user privileges, outlive the job, and access personal data or resources outside build needs. When an action must tie to an approver, record the actor ID and approval event in audit records, and use a dedicated workload identity to execute the approved action.

## 7. Reusable workflows: caller and callee permissions

Reusable workflows standardize builds, scans, or deployments across multiple repositories. However, the called workflow can run with tokens and secrets passed by the caller. Treat a reusable workflow call as an API with a permission contract.

In GitHub Actions:

- The caller determines `GITHUB_TOKEN` permissions for the job calling the reusable workflow.
- A reusable workflow cannot elevate `GITHUB_TOKEN` permissions beyond what the caller granted; along a chain of reusable workflows, permissions can be preserved or reduced.
- Secrets can be passed explicitly by individual names declared in the called workflow.
- All-secret inheritance syntax such as `secrets: inherit` is convenient but can expose unrelated secrets to child workflows; use it only when trust boundaries and necessity have been evaluated.
- Called workflows should be pinned to a commit SHA or immutable revision wherever possible, as changes to a shared workflow can affect many repositories.
- The child workflow must still validate inputs, refs, artifacts, and environments; never assume the caller checked every condition.

Example where caller grants only read access to a testing workflow:

```yaml
jobs:
  test:
    uses: company/ci-library/.github/workflows/test.yml@<PINNED_COMMIT_SHA>
    permissions:
      contents: read
```

If a child workflow needs to write packages, create a separate release job after passing gates and grant only the required write permission to that job. Do not grant `packages: write` to the entire pipeline if most jobs only read code and run tests.

Example of selective secret passing:

```yaml
jobs:
  publish:
    uses: company/ci-library/.github/workflows/publish.yml@<PINNED_COMMIT_SHA>
    permissions:
      contents: read
      packages: write
    secrets:
      registry-token: explicitly-mapped-staging-credential
```

The called workflow must declare `registry-token` under `workflow_call.secrets`. The value `explicitly-mapped-staging-credential` is a placeholder representing a secret explicitly mapped by the caller, not an actual credential value. This example is only appropriate when the caller is authorized to publish to the staging registry and the callee does not forward the token to unnecessary jobs. For production, use environment protection and short-lived credentials instead of long-lived write tokens.

### Review checkpoints for reusable workflows

- Which repositories or branches can call the workflow?
- Can the caller pass arbitrary refs, environments, registries, or URLs?
- Are `GITHUB_TOKEN` permissions restricted at the job level?
- Which secrets are passed; which secrets are unnecessary?
- Does the workflow use secrets in steps executing code controlled by pull requests?
- Are dependent actions, tools, and reusable workflows pinned?
- Can the callee invoke other workflows or services with higher privileges?
- Are results and artifacts bound to the caller repository, commit SHA, and run ID?

## 8. Downstream pipelines and cross-repository pipelines

Downstream pipelines allow one repository to trigger another pipeline, such as an application pipeline invoking a deployment pipeline or a platform pipeline triggering multi-service checks. The primary risk is that the caller passes its own tokens, variables, refs, or privileges to the receiving pipeline.

A downstream invocation contract should define:

- Allowed caller repository/project and workflow identity.
- Target callee project/repository and allowed pipeline entrypoint.
- Allowed trigger types and actions.
- Input commit SHA or artifact digest.
- Input schema, valid values, and size limits.
- Identity the callee uses to access resources.
- Which credentials are minted fresh on the callee side; which credentials must never be forwarded.
- Approval, environment, and policy rules before deployment.
- How the caller's run ID is correlated with the callee's run ID.

Do not pass all environment variables from the parent pipeline to the child pipeline. Variables may contain tokens, secrets, internal endpoints, or environment metadata. Pass only an allowlisted set of inputs; retrieve required secrets from a secret manager using the callee's own identity.

### GitLab CI/CD

In GitLab, `CI_JOB_TOKEN` is a temporary token generated for a job that can access certain GitLab resources within supported scopes. Cross-project access can be restricted using job token allowlists and configured permissions. Review allowlists, the triggering user's permissions, and the endpoints the token can call.

Trigger tokens, pipeline triggers, and multi-project pipelines have different semantics regarding identity and permissions. Do not assume all downstream pipelines run with the same permissions or identity as the caller. Identify which token type is used, the token owner's permissions, the receiving project, forwarded variables, and how the downstream job authenticates. Do not store long-lived trigger tokens in variables readable by untrusted pipelines.

### Azure DevOps

In Azure DevOps, a job access token is issued to a job according to the authorization scope configured at the organization/project level. Service connections can grant pipelines access to clouds or external services. Restrict job authorization scope to the project where appropriate, restrict which pipelines may use service connections, and separate service principals by environment.

A downstream pipeline should not inherit permissions of all pipelines in a project by default. Check build service identities, pipeline resource permissions, service connection authorizations, and repository/artifact permissions. For production deployments, use environment approvals/checks and scoped identities.

### Jenkins

In Jenkins, credentials can be configured at the folder level or controller-wide. Downstream jobs may run on the same controller and access credentials if folder/job permissions permit. Use folder-scoped credentials, credential bindings strictly within the needed steps, and job-to-job authorization. Do not allow pull request jobs or jobs from untrusted branches to access release folder credentials. Separate agents and workspaces by trust level.

These platform examples illustrate a common principle: short-lived tokens do not guarantee narrow permissions. Examine scopes, allowlists, owners, project boundaries, and how permissions are inherited in practice.

## 9. Calling other services: OAuth, token exchange, and workload identity

When a pipeline calls a registry, scanner, secret manager, or cloud API, prefer workload identities over human user tokens. A workload identity can authenticate via OIDC or federation, then exchange for a short-lived token at the target service.

### OAuth client credentials

Client credentials fit when a workload calls an API using the application/workload's own permissions. The client identity is granted a defined set of scopes. Client secrets or private keys must be protected; where possible, use certificates or workload federation to minimize long-lived credentials.

### Delegated tokens and on-behalf-of

Delegated tokens represent a human user and are appropriate only when the target service must execute within the user's authority. CI/CD pipelines rarely need to carry a developer's login session. If you must prove who approved an action, record the actor ID and approval event, while the deploy job uses a separate workload identity.

### Token exchange

Token exchange allows a system to swap an incoming token for a new token with a different audience and scope. This is useful for narrowing tokens to target services, but you must verify:

- Is the incoming token's issuer in the trusted list?
- Is the incoming token's audience intended for the token exchange service?
- Does the subject match the authorized repository, workflow, or workload?
- Does the new token contain only the required scopes and audience?
- Is the new token short-lived and unable to be re-exchanged for broader permissions?
- Does the target service verify the new token's issuer, audience, expiry, and claims?

Do not forward the original token across multiple services when you can exchange it for a dedicated token per audience. A captured bearer token can be used by any party holding it during its validity window.

## 10. OIDC federation and restricting cloud permissions

OIDC federation allows CI to supply a signed identity token so a cloud provider can verify the workload without storing long-lived access keys in the repository. However, OIDC tokens are safe only when the trust policy tightly constrains which identities can exchange for roles.

In GitHub Actions, jobs need `id-token` permission to request an OIDC token. Grant this permission only to jobs needing federation. Cloud trust policies should bind issuer, audience, and subject or equivalent claims to repository, ref, workflow, and environment.

Conceptual trust policy example:

```yaml
federation:
  issuer: approved_ci_issuer
  audience: cloud_security_token_service
  subject_constraints:
    repository: company/service-api
    workflow: release-deploy
    ref: refs/heads/main
    environment: production
  role:
    permissions:
      - deploy_to_named_service
      - read_deployment_state
    expires_in: short_lived
```

This is an illustrative model, not the policy syntax of a specific cloud provider. Claim syntax and subject composition vary by platform. Consult provider documentation to confirm actual claims rather than assuming a claim always has the same name or structure.

### Common trust policy mistakes

- Accepting every repository in an organization when only one repository needs the role.
- Allowing any branch or any workflow to assume production privileges.
- Checking only repository without constraining workflow or ref.
- Using a shared audience across multiple services, allowing tokens to be replayed outside their intended purpose.
- Accepting overly broad subject wildcards.
- Allowing pull request jobs from forks to assume the same role as release jobs.
- Granting cloud administrator roles when deployment only requires updating a single application.
- Allowing long-lived tokens or reuse across multiple pipeline runs.

### Separating roles by environment

Create distinct roles for staging and production. A staging role may permit deploying test builds into a staging namespace; a production role must be granted only after approval, from a reviewed workflow, protected branch/tag, and gated artifact digest. Never use a single role capable of deploying to all environments just for configuration convenience.

## 11. Secret inheritance and passing credentials securely

Secret inheritance is often tempting because it reduces configuration lines, yet it blurs permission boundaries. When a child workflow receives all secrets, reviewers struggle to tell which secrets are actually required and which jobs can read them.

Apply these principles:

- Disable inheriting all secrets by default.
- Pass secrets explicitly by name and only to workflows that need them.
- Separate secrets by environment, repository, and task.
- Never place secrets in regular inputs or output artifacts.
- Do not pass secrets from parent pipelines to child pipelines just so the callee can call other services; have the callee fetch its own credentials via workload identity.
- Do not expose secrets to jobs executing code from forks or untrusted branches.
- Treat masking as an accidental leakage mitigation, not a defense against malicious code.
- Revoke/rotate secrets when a job, workflow, or callee is suspected of compromise.

If the target service supports OIDC or token exchange, prefer issuing tokens per workload instead of passing shared secrets. When secrets must be used, limit scope, lifetime, usage count, and accessible resources.

## 12. Example of a secure caller/callee design

The model below illustrates how a caller passes necessary data while the callee verifies permissions and obtains its own identity:

```mermaid
sequenceDiagram
    participant C as Caller pipeline
    participant P as Policy dispatcher
    participant W as Reusable workflow
    participant I as Identity provider
    participant S as Service or cloud API
    C->>P: Request + repo + SHA + artifact digest
    P->>P: Verify caller, ref, policy and approval
    P->>W: Invoke with allowlisted inputs
    W->>W: Validate inputs and required permissions
    W->>I: Request workload identity token
    I->>I: Validate issuer, audience, subject and claims
    I-->>W: Short-lived token for one audience
    W->>S: Call API with scoped token
    S->>S: Authorize principal, scope and resource
    S-->>W: Result
    W-->>C: Result + run ID + evidence reference
```

The caller does not send its production bearer token. The policy dispatcher verifies the caller and intent; the called workflow receives allowlisted inputs; the identity provider issues a fresh token for the exact audience; the target service verifies the token and resource permissions. Returned outputs include the run ID and evidence references, never credentials.

### What the invocation contract should specify

| Component | Specification |
|---|---|
| Caller | Allowed repository, workflow identity, branch/ref, and calling permissions |
| Input | Field list, types, lengths, valid values, and sources |
| Artifact | Immutable digest, provenance, and permitted storage locations |
| Approval | Approval group, environment, expiration, and conditions |
| Callee identity | Dedicated workload identity, audience, and scope |
| Maximum permissions | Set of actions and resources the callee can affect |
| Output | Run ID, result, artifact/report reference, and audit correlation ID |
| Retry | Idempotency key, duplicate handling, and final state |
| Audit | Caller, callee, token issuer, resource, action, timestamp, and policy version |

## 13. Controlling permissions when the callee calls downstream services

A called workflow may in turn invoke a scanner, registry, or deployment service. This is where permissions easily sprawl across multiple hops.

Each downstream call must:

1. Identify the target service and audience.
2. Authenticate the callee's workload identity.
3. Grant minimal scope for the exact resource.
4. Never forward the caller's token if the target service is not an intended audience of that token.
5. Record the parent run ID and child run ID relationship.
6. Verify returned results and bind them to an artifact digest or resource ID.
7. Discard or expire the token after the action.

Never let workflow A obtain a cloud token and pass it to workflow B, which then passes it to service C. If C requires distinct permissions, issue separate credentials to B or C via federation. Each hop needs its own identity and explainable permissions.

An exception may be a token exchange service designed for controlled delegation. In that case, the token exchange service must constrain subject, audience, scope, lifetime, and exchange count; the receiving service must verify the new token. Never treat token exchange as an arbitrary privilege-escalation mechanism.

## 14. Audit trail for the delegation chain

During an incident, you need to trace where permissions flowed from and to. A log stating only "pipeline succeeded" is insufficient to establish which identities and permissions were exercised.

Audit records should link:

caller repository/project → caller workflow/run ID → caller identity → callee repository/workflow/run ID → credential issuer → subject/audience/scope → target resource → action → approval → artifact digest → outcome

Never log access tokens, refresh tokens, private keys, or secrets. You may log token IDs, issuers, audiences, subjects, expirations, and non-sensitive fingerprints where supported by the system. Record granted permissions, issuance timestamp, purpose, and revocation.

Monitor for these signals:

- New workflows granted permission to call pipelines or service connections.
- Caller repositories or branches outside the allowlist.
- Tokens with audience, scope, or expiry deviating from baseline.
- A workload assuming a production role off-schedule or without approval.
- Downstream runs missing a parent run ID or trigger record.
- A service account used by multiple unrelated pipelines.
- Expansion of secret inheritance or service connection scope.
- Tokens used from anomalous runners or network addresses.
- A callee invoking downstream services absent from the dependency map.
- A pipeline deploying despite an artifact digest not matching a verified build.

## 15. Responding when permissions are inherited or misdelegated

When a child pipeline or service is found receiving permissions beyond its needs:

1. **Halt ongoing actions:** pause the risky workflow/caller or revoke downstream invocation permissions.
2. **Identify identities:** locate callers, callees, service accounts, Apps, roles, token issuers, and runners that used the credential.
3. **Determine permission scope:** inspect scopes, audiences, repositories, environments, service connections, and credential lifetimes.
4. **Revoke credentials:** revoke tokens, disable service connections, or rotate affected secrets/keys.
5. **Trace actions:** correlate parent/child run IDs, API audit logs, artifact digests, and deployment events to determine which resources were accessed or modified.
6. **Assess blast radius:** find every workflow or repository sharing the principal/secret/runner.
7. **Recover:** provision separate identities, narrow scopes, rerun from verified sources, and validate artifacts/deployments.
8. **Update policies:** fix caller/callee contracts, allowlists, trust policies, permission ceilings, and review procedures.

Do not merely swap tokens while ignoring root causes. If a callee gained broad access via an organization-level service connection, fix the authorization scope. If privileges stemmed from shared runners, isolate runners and inspect residual credentials. If a called workflow could escalate privileges because the caller did not restrict inputs, fix both caller and callee.

## 16. Implementation roadmap

Implement in sequence:

1. **Inventory call chains:** list reusable workflows, downstream pipelines, APIs, registries, scanners, cloud roles, and service connections.
2. **Map identities:** identify the principal at each hop, owner, issuer, audience, scope, expiry, and target resource.
3. **Measure effective permissions:** inspect what tokens/credentials can access from inside jobs; identify ambient authority and unnecessary secrets.
4. **Decouple caller/callee:** define input allowlists, maximum permissions the caller can delegate, and conditions the callee independently verifies.
5. **Reduce privileges:** replace shared service accounts with dedicated workload identities; eliminate token forwarding and unnecessary secret inheritance.
6. **Adopt federation:** use OIDC/token exchange with trust policies restricting repository, workflow, ref, environment, and audience.
7. **Separate environments:** separate staging/production roles, approvals, and per-application/resource deploy permissions.
8. **Audit and drill:** test unauthorized callers, wrong-audience tokens, modified workflows, callees requesting broad scopes, and revoked credentials.

Measure effectiveness with concrete questions: can a test pipeline read production secrets; can a reusable workflow write packages when the caller only needs read access; can a downstream pipeline use the caller's token to deploy; and can a cloud action be traced back to the exact workflow/run/approval?

## 17. Review checklist

- [ ] Inventoried all reusable workflows, downstream pipelines, and called services.
- [ ] Every hop has a clear caller, callee, owner, and workload identity.
- [ ] User tokens or broad bearer tokens are not passed when only data is needed.
- [ ] Tokens specify exact audiences, scopes, expiries, and target resources.
- [ ] Callee permissions never exceed the caller's permission ceiling and policy.
- [ ] Reusable workflows are pinned to immutable revisions and reviewed like dependencies.
- [ ] `GITHUB_TOKEN` declares minimal permissions at the job level.
- [ ] Secrets are passed explicitly by name; full inheritance is avoided unless justified.
- [ ] Untrusted jobs cannot access sensitive secrets, service connections, or privileged runners.
- [ ] Downstream pipelines enforce caller/project allowlists and input validation.
- [ ] GitLab job token allowlists/trigger tokens or Azure service connections/job scopes are restricted to need.
- [ ] Jenkins credentials are scoped by folder/job, and agents match trust levels.
- [ ] OIDC trust policies bind issuer, audience, subject, repository, workflow, ref, and environment.
- [ ] Staging and production roles are separated; production requires approval.
- [ ] Callees independently verify callers, artifact digests, provenance, and business conditions.
- [ ] Every run has parent/child correlation IDs and audit records.
- [ ] Credentials are revoked after actions or expire rapidly.
- [ ] Procedures exist to handle overly broad inherited permissions or exposed tokens.

## Conclusion

Inherited permissions when calling other pipelines or services represent a delegation boundary that must be explicitly designed. Callers must not pass all their permissions or secrets to callees; callees must not assume callers are authorized for every requested action. Each hop requires a distinct identity, constrained inputs, appropriate audience and scope, short-lived credentials, and policy enforcement at the target service.

When permissions attenuate along the call chain, tokens are not arbitrarily forwarded, workload identities are separated by task, and audit records link callers to callees, pipelines can coordinate across multiple services without creating an implicit privilege path to production.
