# Distinguishing Identity Tokens from Operation Permissions on the Target System

In a CI/CD pipeline, a job may need to access a registry, artifact repository, secret manager, or cloud to build and deploy software. Modern platforms commonly use identity federation so a job can prove it originates from a specific repository, workflow, branch, or environment and then receive short-lived credentials. This mechanism reduces the storage of long-lived access keys in pipeline configurations, but it is only secure when identity tokens are clearly distinguished from the operation permissions granted by the target system.

A token can prove that an issuer attested to an identity and certain attributes of a run. That does not automatically allow the job to read a registry, create a release, or deploy to production. The target system must verify the token against a trust policy, map the authenticated identity to a principal or role, and then apply permission policies on specific resources and actions. Merging these steps into a single decision—"the token is valid so it should be allowed to do everything"—lets a compromised job use a valid identity to exceed its intended task.

## 1. Authentication and Authorization Answer Two Different Questions

Authentication answers: **who or which workload is requesting access?** Authorization answers: **which actions is that identity allowed to perform on which resources, under what conditions?** The two steps are related but do not replace each other.

In a pipeline, an identity token may carry attributes such as issuer, subject, audience, repository, workflow, ref, environment, and lifetime. Those attributes help the target system identify the source of the request. After verifying the token, the target system must still decide whether the corresponding identity is permitted to perform the operation.

For example, a valid token may prove that a request came from the `release.yml` workflow in an approved repository. The target system may map that workflow to the `release-builder` principal. This principal is permitted to write packages to a project's release registry, but not to modify IAM policies, read production data, or deploy to all environments. Successful token authentication completes only the identification and identity-mapping step; specific permissions are still determined by the target system's policies.

| Concept | Question answered | CI/CD example |
|---|---|---|
| Authentication | Who or which workload is the request from? | Token confirms the job belongs to the designated repository and workflow |
| Federation trust | Which issuers and identity types are accepted? | Cloud accepts tokens from the configured CI issuer with a matching audience |
| Principal mapping | Which principal does the authenticated identity correspond to? | Claims are mapped to the `artifact-publisher` role |
| Authorization | What can the principal do on which resources? | Role is allowed to write images to a specific repository |
| Resource policy | Which principals and conditions does the target resource accept? | Registry allows only the release role to write to a protected namespace |
| Audit | Who requested, using which identity, and what operation occurred? | Logs correlate run ID, subject, role, artifact digest, and API action |

Do not treat the fact that a user or workflow can obtain a token as proof that they are allowed to perform any operation with that token. Nor should a narrow permission policy be considered sufficient if the trust policy allows any repository or workflow to assume the privileged principal.

## 2. Distinguishing Common Token Types

The word "token" is often used generically for many types of credentials. Determine the purpose and recipient of each type before issuing or passing tokens between jobs.

| Token/credential type | Primary purpose | What must be verified |
|---|---|---|
| OIDC ID token | Assertion confirming identity and claims for a relying party | Issuer, signature, audience, subject, lifetime, and claims per trust policy |
| OAuth access token | Allows a client to call a resource server/API within granted scope | Audience/resource, represented scopes or permissions, lifetime, and API-side policy |
| CI identity federation token | Proves job context to exchange for credentials on a target system | Issuer source, repository, workflow, ref, event, environment, and exchange conditions |
| Cloud/STS temporary credential | Accesses resources using a granted role or principal | Principal, effective policy, session context, lifetime, and revocability |
| API key or long-lived credential | Authenticates an application or technical account | Owner, permissions bound to the key, storage location, lifecycle, rotation, and revocation |

OIDC ID tokens and OAuth access tokens cannot be used interchangeably just because both may be encoded as JWTs. An ID token is issued for a recipient to authenticate a subject's identity within a specific audience context. An access token is issued for a resource server to accept API requests. An API must not accept an ID token merely because the token has a valid signature; it must verify the exact token type and audience that the API requires.

An access token can be an opaque string or a JWT. With opaque tokens, the resource server usually needs introspection or a verification mechanism specified by the provider. With JWTs, the resource server can verify the signature and claims locally, but still needs to verify issuer, audience, lifetime, and permission policies. The JWT format itself does not prove the token is trusted or authorizes an operation.

A token may contain a `scope` or `roles` claim, but the meaning of those claims depends on the contract between the issuer and the resource server. Do not arbitrarily interpret a claim as access permission. The target system must have explicit policies on how claims are used to make authorization decisions.

## 3. Components in an Identity Federation Flow

Identity federation allows a system to trust identities issued by another system without storing long-lived credentials of the target system in the pipeline. In CI/CD, the issuer is typically the CI platform; the relying party or security token service (STS) belongs to the cloud or target service.

```mermaid
sequenceDiagram
    participant Job as CI job
    participant Issuer as CI OIDC issuer
    participant STS as Federation / STS
    participant IAM as IAM and resource policy
    participant API as Registry or cloud API
    Job->>Issuer: Request ID token for specific audience
    Issuer-->>Job: Token with job subject and claims
    Job->>STS: Send token to exchange for credential
    STS->>STS: Verify issuer, signature, audience, expiration, and claims
    STS->>IAM: Map subject to principal/role per trust policy
    IAM-->>STS: Determine session permissions and resource conditions
    STS-->>Job: Temporary credential for authenticated principal
    Job->>API: Call API using temporary credential
    API->>IAM: Check permissions on action and resource
    IAM-->>API: Allow or deny
    API-->>Job: Operation result
```

This flow has independent decisions:

1. **Issuer issues the token:** the issuer grants a token only to jobs meeting the CI platform's conditions.
2. **Relying party verifies the token:** STS verifies the token was issued by a trusted issuer and is intended for the right audience.
3. **Trust policy accepts the identity:** claims are matched against conditions such as repository, workflow, ref, or environment.
4. **Principal is determined:** the authenticated identity is mapped to a role or service principal.
5. **Permission policy determines permissions:** the policy specifies permitted actions, resources, and conditions.
6. **Resource server enforces checks:** the target API or service applies effective permissions before executing the operation.

Some platforms combine multiple steps into the same service or name them differently. However, in design, keep a clear boundary between accepting an identity and granting operation permissions.

## 4. Identity Claims Are Not a Default Permission List

Claims are attributes inserted into a token by the issuer. They describe the subject or token issuance context; not every claim is a permission. Common claims include:

| Claim | General meaning | Usage in federation |
|---|---|---|
| `iss` | Issuer that issued the token | Only accept configured issuers and verify metadata/keys from the right source |
| `sub` | Subject, the entity the token refers to | Map job or workload identity per the platform's subject format |
| `aud` | Audience, intended recipient of the token | Block tokens issued for one service from being used on another |
| `exp` | Expiration time | Reject expired tokens |
| `iat` | Token issued-at time | Verify token freshness and apply reasonable time limits |
| `nbf` | Token not-before time if present | Do not accept the token before its effective time |
| `repository` | Source repository if provided by the issuer | Restrict workloads permitted to federate identity |
| `ref` | Source branch, tag, or ref | Bind permissions to protected refs or release refs |
| `workflow` or workflow reference | Executing workflow if provided by the issuer | Allow only approved workflows to assume sensitive principals |
| `environment` | Job environment bound to the token if provided by the issuer | Bind deployment identity to protected environments |
| `event_name` | Trigger event type if provided by the issuer | Distinguish pull requests, pushes, releases, or other triggers |

Claim names, data types, and semantics can vary by issuer. A system must not assume that identically named claims across providers carry the same meaning. Consult the issuer's documentation, sample tokens in a safe environment, and the relying party's verification policies.

Claims like `repository` or `ref` help identify context. They do not automatically grant registry write permissions. Write permissions exist only when the trust policy accepts the identity, a principal is mapped, and the permission policy allows that action on the specific resource.

## 5. Audience Binds the Token to the Right Recipient

Audience identifies the intended recipient of a token. This is an essential check to prevent a token issued for one service from being used on another. For example, a token intended for cloud STS should not be accepted as a token to call a source code management API, unless the issuer and both parties have explicitly defined that purpose.

The relying party must verify `aud` matches the configured value, not merely check that the claim exists. If accepting multiple audiences, the list must be restricted and each audience must have a clear purpose. Do not use generic audiences like `api` across multiple systems with different privilege levels if doing so allows a token to be replayed against another service.

Audience is not scope. Audience answers who the token is for; scope or permissions answer what the token/client is allowed to do within the API contract. A token with the right audience may still lack required permissions, and a token with broad scopes must still be rejected if the audience does not match.

## 6. Trust Policy and Permission Policy Must Be Designed Separately

The trust policy determines **who is allowed to assume or use an identity/role**. The permission policy determines **what the principal assuming that identity is allowed to do**. Both policies must work together, but they address two different risk layers.

For example, a trust policy may allow only tokens from a CI issuer, repository `team/service-api`, an approved release workflow, and a protected release ref to assume the `release-publisher` role. That role's permission policy allows only writing images to the `prod/service-api` registry and reading artifact metadata. The role has no permission to delete repositories, modify IAM policies, or access production clusters.

| Policy | Controls | Review question |
|---|---|---|
| Trust policy | Issuer, audience, subject, claims, exchange conditions | Which workflows/repositories can assume this principal? |
| Principal mapping | Which claims map to a role/service identity | Could two different workloads accidentally share a principal? |
| Permission policy | Actions, resources, conditions, and session scope | What can the principal do after receiving credentials? |
| Resource policy | Permissions granted or denied on the resource itself | Does the resource accept unintended principals? |
| Boundary/organization policy | Maximum limits or rules applied across multiple accounts | Is there a policy layer bounding effective permissions? |

Do not modify the trust policy to solve an operation permission requirement, or expand the permission policy to let a new workflow federate identity. If a new workflow needs to assume a role, update the trust policy with specific conditions. If an already-authorized workflow needs an additional operation, adjust the permission policy for the necessary resources and actions.

## 7. Building Sufficiently Narrow Trust Policies for CI Workloads

An overly broad trust policy can allow many repositories or workflows to assume the same role. A condition like "issuer belongs to my organization" is usually insufficient if multiple projects have different trust levels. Similarly, a subject with a broad wildcard may accidentally accept pull requests or experimental branches.

When designing a trust policy, consider attributes that the issuer genuinely guarantees:

- Exact issuer with signing keys managed via trusted metadata/JWKS.
- Audience dedicated to the token-receiving service.
- Subject or repository ID to identify the exact workload/repository.
- Workflow reference or workflow identity if provided by the platform.
- Protected ref or controlled release tag per rules.
- Protected environment if the token is bound to an environment.
- Event type when needing to distinguish pull request code from merged code.
- Token lifetime and session conditions suited to the task.

Do not rely on repository names or branch names when more stable identifiers are available. Names can change, be reused, or contain confusing characters; a repository ID or issuer-guaranteed subject may be more appropriate. However, not all issuers provide identical IDs or workflow claims, so rely on the actual contract.

Trust policy logic example:

```text
ACCEPT_FEDERATED_IDENTITY when:
  issuer       == approved_ci_issuer
  audience     == cloud_sts_audience
  repository   == team/service-api
  workflow     == .ci/workflows/release.yml
  ref          == refs/tags/release-approved-pattern
  environment  == production
```

This is pseudocode describing conditions, not a specific provider's policy syntax. The `ref` condition must be implemented with an exact pattern and corresponding tag protection mechanism; matching a tag name prefix without protecting tag creation rights is insufficient. If the platform does not issue workflow or environment claims, use provider-supported alternatives rather than fabricating claims from user data.

## 8. Effective Permissions on the Target System

After federation accepts a token, the target system typically creates a principal or session. Effective permissions can be the combined result of multiple policy layers: permissions attached to the role, resource policies, session conditions, boundaries, organization policies, and deny rules. Therefore, seeing a role in configuration is not enough to know its exact actual permissions.

When evaluating permissions, determine:

1. Which principal or role is created from the token?
2. Does the session attach any lifetime, session tags, or conditions?
3. Which API actions does the permission policy allow?
4. Which resources are in scope, by specific ARN/ID/namespace?
5. Does a resource policy grant additional permissions or deny permissions?
6. Do organization policies, permission boundaries, or deny rules limit permissions?
7. Does the target API check additional resource state, environment, or approval conditions?

Avoid wildcard permissions on actions and resources for roles used in pipelines. For example, an image publishing job usually only needs write access to a specific repository or namespace. It does not need registry-wide administrative permissions. A job deploying a service should only have permission to update that service's resources in the designated environment.

## 9. Scoped Access Tokens Still Require Resource-Server Authorization Checks

In OAuth, scope usually describes the access range granted to a client across an API or group of APIs. For instance, a `packages:write` scope may allow a client to request package write operations. However, the scope does not necessarily identify which package, which project, or which environment may be written to. The resource server may need to additionally check principal, tenant, repository, ownership, resource policy, and business state.

Some systems use role or permission claims instead of scopes; some combine both. Regardless of representation, the resource server must enforce meaningful policies for specific resources. Do not assume that a token with a `deploy` scope means it can deploy every application and every environment.

For example, an access token with an `artifact:write` scope may allow calling the upload endpoint. The API still needs to verify which project and package namespace the token belongs to, and whether the caller has permission to write that package. If a token was only issued to write staging artifacts, the API must not extrapolate permission to the production registry.

## 10. Exchanging Federated Tokens for Short-Lived Credentials

A common pattern is for a job to obtain an OIDC token from CI and present it to STS or a federation service to exchange for short-lived credentials. The returned credentials represent the role or principal accepted by the trust policy. The job uses these credentials to call the target API.

Short-lived credentials reduce the time window during which a stolen token can be used, but they do not make the credentials harmless. If the role has broad administrative privileges, an attacker can cause major impact while the credential remains valid. Therefore, combine short lifetimes, narrow permissions, isolated runners, token protection, and activity monitoring.

Operational principles:

- Request the token immediately before the needed operation; do not fetch it early and store it in the workspace.
- Request only the audience required by the target service.
- Do not write tokens or temporary credentials to logs, artifacts, caches, or shared configuration files.
- Keep credentials in memory or the runner's temporary secret mechanism if possible.
- Choose the shortest session duration required by the task within provider limits.
- Do not pass credentials from producer to consumer; let each job obtain its own identity.
- Revoke or invalidate sessions when supported and upon incident detection.
- Do not treat expiration as a substitute for least privilege and abuse detection.

## 11. Do Not Confuse a Valid Token with an Approved Action

A token typically proves a workload or login session. It does not replace human approval or release conditions. A workflow may obtain a valid token yet still not be allowed to deploy to production if security gates have not passed or the environment has not been approved.

For example, an OIDC token can prove a job is running in a release workflow on a protected ref. However, the deployment policy must still verify that the artifact digest has been scanned, signatures and provenance are valid, the change has been approved, and an authorized approver has approved the production environment. Approvals must bind to a specific artifact or release to prevent a job from swapping artifacts after approval.

Separate the following concepts in your design:

- **Identity:** which workload is requesting the operation?
- **Permissions:** which APIs on which resources can that workload call?
- **Conditions:** do branch state, artifact, gates, and environment meet policy?
- **Approval:** who approved the sensitive action and which object was approved?

Do not use a claim like `environment=production` as the sole proof that a human approved a deployment. That claim can indicate the job is associated with an environment according to the issuer, whereas approval must be enforced by environment protection mechanisms or an independent approval system.

## 12. Common Configuration Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Accepting any subject from the CI issuer | Multiple repositories or workflows can assume the role | Restrict subject/repository/workflow/ref to permitted workloads |
| Ignoring audience | Tokens issued for another service can be misused | Verify exact audience on the relying party |
| Using overly broad wildcards in trust policy | Experimental branches or pull requests can assume sensitive principals | Use exact conditions and test disallowed cases |
| Using actor as the sole condition | Event initiator may differ from the code and workflow executing | Bind source, workflow, ref, and environment; treat actor only as an auxiliary signal |
| Merging trust policy and permission policy | Hard to tell who can assume the role and what the role can do | Separate authentication trust from operation authorization |
| Role has `*` permissions on broad resources | Abused valid tokens cause major impact | Limit actions and resources; use boundaries/denies where appropriate |
| Using an ID token to call APIs directly | API receives wrong token type or audience | Use purpose-built access tokens/credentials and designated resource servers |
| Sharing tokens across jobs | Lower-trust jobs can steal credentials of privileged jobs | Each job obtains its own credentials per trust policy |
| Long-lived credentials stored in CI secrets | Leaks persist longer and are harder to trace | Use federation and short-lived credentials where feasible |
| Assuming token expiration is secure enough | Overly broad permissions still cause damage during validity window | Combine narrow permissions, short lifetimes, monitoring, and revocation |

## 13. Design Example: Build Job and Deploy Job Using Two Different Principals

A pipeline can separate the build identity and the deploy identity. The build job runs on an accepted commit, reads code and dependencies, produces artifacts, SBOM, and provenance, and writes to a build registry. The deploy job reads only verified artifacts and assumes a principal authorized to deploy one application to a specific environment.

```yaml
jobs:
  build:
    identity: ci-build-federation
    token_audience: build-registry
    trust_conditions:
      repository: team/service-api
      workflow: .ci/workflows/build.yml
      ref: protected-branch
    permissions:
      source: read
      registry: write:team/service-api-build
    steps:
      - checkout_verified_commit
      - build_artifact
      - generate_sbom_and_provenance
      - publish_immutable_digest

  deploy:
    identity: ci-production-deploy-federation
    token_audience: production-deployer
    trust_conditions:
      repository: team/service-api
      workflow: .ci/workflows/release.yml
      ref: protected-release-tag
      environment: production
    permissions:
      registry: read:team/service-api-release
      deploy: update:production/service-api
    approval: required
    steps:
      - verify_artifact_signature_and_provenance
      - evaluate_security_gate
      - obtain_short_lived_deploy_credential
      - deploy_exact_approved_digest
      - record_deployment_evidence
```

This is platform-independent pseudocode, not an as-is runnable configuration. Trust conditions must be implemented using actual claims issued by the issuer and the cloud/provider's mechanisms. The permissions in the example must also be mapped to specific actions and resources on the target system.

Using two principals reduces impact if the build job is compromised: the build identity has no permission to deploy to production. The deploy identity has separate permissions and is granted only when the workflow, ref, and environment match. Approvals and artifact verification are still performed before the deployment operation.

## 14. Inspecting Tokens and Diagnosing Access Errors

When a federation or API request is denied, distinguish authentication errors from authorization errors. This helps fix the right configuration layer and avoids unnecessarily broadening permissions.

| Common outcome | Layer to inspect | Example root cause |
|---|---|---|
| Token not issued | CI issuer or token request permission | Job is not permitted to request OIDC tokens or workflow config is incorrect |
| STS rejects token | Token verification and trust policy | Issuer/audience/subject mismatch, invalid signature, or invalid lifetime |
| Exchange succeeds but API returns 403 | Permission/resource policy | Role lacks required action or resource policy denies it |
| API returns 401 | Authentication at resource server | Access token has wrong audience, expired, wrong issuer, or invalid credential |
| Only one resource is denied | Resource scope and policy conditions | Role can write to build namespace but not release namespace |
| Succeeds on a different branch | Claims and trust conditions by ref/event | Policy only accepts protected branches or release workflows |

Do not fix a 403 error by granting `Administrator` or account-wide wildcards. First identify the specific API, action, and resource denied; then check policy evaluation and which condition failed to match. For STS errors, inspect token claims in a secure environment, check audience and subject format; do not print the full token or paste tokens into public decoding services.

Merely decoding a JWT payload does not mean the signature was verified. Tools that display claims can aid investigation, but trust decisions must be performed by libraries or services that verify signatures, issuers, audiences, and lifetimes. Do not use decoded payload contents as the basis for granting permissions.

## 15. Protecting Tokens in Runners and Credential Lifecycle

Identity federation tokens are usually bearer credentials: anyone who obtains the token and uses it within its validity period can attempt to exercise its granted permissions. Therefore, jobs must protect tokens similarly to secrets, even though tokens are issued automatically and are short-lived.

Measures to enforce:

- Request tokens only in jobs needing federation; do not enable OIDC permissions for every job by default.
- Do not put tokens into command-line arguments, logs, artifacts, or shared outputs.
- Avoid storing tokens in workspaces or caches; if temporary file storage is unavoidable, set tight file permissions and securely delete after use.
- Restrict runner network access and avoid executing untrusted code in the same job that receives tokens.
- Do not share runners between jobs with different trust levels if they can access each other's processes or filesystems.
- Keep token and credential lifetimes short, yet sufficient for the required operation.
- Review issuance/exchange logs and revoke credentials or disable trust mappings when compromise is suspected.
- Inspect libraries and actions that request tokens; grant permissions only to reviewed components.

Do not assume short-lived tokens are automatically revoked when a job ends. Some tokens or credentials remain valid until expiration unless the provider supports session revocation or invalidation. Designs must rely on the actual behavior of the issuer and STS.

## 16. Auditing Identities and Effective Permissions

An audit trail must show which workload received a token, which principal it exchanged into, and what actions that principal performed. Logging only "OIDC login succeeded" is insufficient to trace a deployment.

Fields to correlate:

- Repository ID/name, workflow identity/revision, run ID, and attempt.
- Event type, ref, commit SHA, and environment.
- Verified issuer, audience, subject, or session identifier; do not store raw tokens intact.
- Granted principal/role and session lifetime.
- Applied trust/permission policy or configuration version if provided by the system.
- API action, resource ID, allow/deny result, and timestamp.
- Artifact digest, provenance, security gates, and related approvals.
- Initiating actor and approver of sensitive operations.

Logs must be protected from modification by the job being audited and stored in a location with restricted access. Do not write bearer tokens, private keys, or secrets to audit logs. During incidents, use subject, session ID, role, and run ID to link events across CI, STS, IAM, and target services.

Periodically review both sides: does the trust policy still restrict to the right repositories/workflows; does the permission policy still match needed actions and resources? Old workflows, archived repositories, or unused branches may remain in trust conditions and become unnecessary paths to assume identities.

## 17. Review Checklist When Configuring Identity Federation

Before allowing a job to receive credentials from a target system, confirm:

- [ ] Identified the token type and its purpose: ID token, access token, or temporary credential.
- [ ] Issuer is trusted and signatures are verified with keys/metadata from the right source.
- [ ] Audience matches the relying party or resource server exactly.
- [ ] Subject and claims are verified against the issuer's actual contract.
- [ ] Trust policy restricts repository, workflow, ref, event, or environment according to risk level.
- [ ] Neither actor nor branch name alone is used as the sole basis for granting a principal.
- [ ] Trust policy is separated from permission policy.
- [ ] Principals are clearly mapped and have owners.
- [ ] Effective permissions are constrained by action, resource, and conditions; unnecessary wildcards are avoided.
- [ ] Build, sign, and deploy jobs use separate identities when privilege levels differ.
- [ ] Credentials are short-lived, not passed via artifacts/caches/outputs, and do not appear in logs.
- [ ] Production approvals and security gates are checked independently of identity tokens.
- [ ] Audit correlates run, subject, principal, API action, artifact digest, and environment.
- [ ] Procedures exist to review, revoke, and respond when a trust policy or credential is compromised.

## 18. Implementation Principles

Use identity federation tokens to prove the source and context of a workload, then let the target system decide operation permissions according to its own policies. Verify issuer, audience, subject, lifetime, and claims genuinely guaranteed by the platform. Map identities to explicit principals, then constrain principals by specific actions, resources, and conditions.

A valid token does not mean every operation is permitted; a scoped token also does not replace resource-level permission checks. Separate trust policies from permission policies, separate build identities from deploy identities, issue short-lived credentials, and record the event chain from the job to the target API. This design enables pipelines to use federation while maintaining least privilege, auditability, and bounded impact if a job is compromised.
