# The Role of Issuer, Audience, Subject, and Related Claims

In `DEVSECOPS_PIPELINE_SECURITY`, workload identity federation allows CI/CD jobs to prove their identity to clouds, registries, or external services without storing long-lived access keys. The CI platform issues an OIDC token to the workload; the target system verifies the token and applies a trust policy to decide whether to issue credentials. This decision depends on multiple fields in the token, especially **issuer (`iss`)**, **audience (`aud`)**, **subject (`sub`)**, and claims describing the repository, workflow, ref, event, or environment.

These fields answer different questions. Issuer tells who issued the token. Audience tells which service the token is intended for. Subject identifies the workload or execution context. Additional claims describe attributes that policies can use to restrict permissions. If fields are checked incompletely or mismatched, a job outside the intended scope can obtain an identity with publish or deploy privileges.

## 1. How Does OIDC Federation Work in a Pipeline?

A common flow consists of the following steps:

1. A job runs in the CI platform and requests an OIDC token via the platform-provided mechanism.
2. The platform issues a signed token containing issuer, audience, subject, lifetime, and workload claims.
3. The job sends the token to a security token service, cloud IAM, or federation-capable service.
4. The target system verifies the signature, lifetime, issuer, audience, and trust policy conditions.
5. If the token satisfies the policy, the system issues short-lived credentials or a session bound to a role/service account.
6. The job uses that credential for the exact granted action, such as writing a package or deploying a service.

```mermaid
sequenceDiagram
    participant Job as CI job
    participant CI as CI identity provider
    participant STS as Cloud / registry STS
    participant API as Target resource
    Job->>CI: Request OIDC token for specific audience
    CI-->>Job: Signed JWT with claims
    Job->>STS: Send JWT to exchange for credential
    STS->>STS: Verify signature, iss, aud, sub, exp, and trust policy
    alt Valid claims and policy allows
        STS-->>Job: Short-lived credential with restricted role
        Job->>API: Perform permitted action
        API-->>Job: Result and audit event
    else Invalid token or policy
        STS-->>Job: Deny credential issuance
    end
```

OIDC tokens are typically signed JWTs. Being able to read the payload or Base64-decode it does not prove the token is valid. The target system must verify the signature using the appropriate public key and check required claims before trusting the content. In real deployments, use the provider's official federation/SDK mechanism instead of writing a custom JWT verifier unless there is a special need and maintenance capability.

## 2. Four Information Groups to Understand

| Field | Question answered | Usage in trust policy |
|---|---|---|
| `iss` – issuer | Who issued the token? | Only accept registered OIDC issuers with trusted URL/identifier. |
| `aud` – audience | Which service was the token issued for? | Require the exact audience for the intended STS, cloud provider, or target service. |
| `sub` – subject | Which workload or context is requesting access? | Bind to repository, workflow, ref, or environment per the provider's subject format. |
| Other claims | What additional workload attributes does the token provide? | Restrict organization/repository, workflow, branch/tag, event, environment, run, or supported attributes. |

Claims do not create permissions on their own. They are data signed by the issuer; the trust policy or identity mapping rules must decide which claims are required and which role is granted. Having a `repository=...` claim in the token does not mean the job automatically gets read access only to that repository. The target system must enforce claims in authentication and authorization conditions.

## 3. Issuer (`iss`): Identifying the Token Source

The issuer identifies the OIDC provider that issued the token. Trust configuration on the target system must register the exact issuer and verify tokens are signed by the public keys published by that issuer. A trusted issuer must have an appropriate discovery/JWKS endpoint, accessed over TLS and managed under key update procedures.

Points to verify:

- **Exact match:** compare the issuer against the registered value, including scheme, hostname, and path if present. Do not use loose string matching or accept arbitrary issuers from a caller-supplied claim.
- **Metadata source:** fetch OIDC discovery documents and JWKS from the issuer's official endpoint. Do not trust arbitrary public key URLs taken from token headers.
- **Signature:** verify signatures using the key matching `kid` and algorithms permitted by policy. Reject tokens lacking valid signatures or using unapproved algorithms.
- **Key rotation:** support updating JWKS per the issuer's mechanism, handle caching reasonably, and do not accept old keys indefinitely.
- **Timing:** check `exp`, `nbf`, and `iat` with clock skew bounded by policy.
- **TLS and DNS:** ensure metadata/key endpoints are fetched from authentic sources, avoiding configurations pointing to spoofed or stale endpoints.

Never simply decode a token and trust the `iss` claim. A claim is trustworthy only after the signature is verified with keys belonging to the configured issuer. Also avoid accepting a shared issuer across many systems without additional conditions distinguishing workloads from individual organizations or repositories.

## 4. Audience (`aud`): Binding the Token to the Right Service

Audience specifies the intended recipient of the token. If a token is issued for a specific STS or registry service, the target system must require that exact audience value. This helps prevent a token issued for one service from being used on another service that does not share the same trust context.

Configuration principles:

- Use specific audiences per service or trust relationship when supported by the platform.
- Match the exact audience value per the issuer and receiving service contract; do not accept broad wildcards without an evaluated reason.
- If a token has multiple audiences, verify array handling rules and related claims like `azp` per the provider's standard/agreement.
- Do not use audience as the sole proof of permission. A token with the right audience still needs issuer, subject, lifetime, and other claims to satisfy policy.
- Avoid reusing a generic audience across multiple roles with different privilege levels if doing so increases confusion risk across services.

For example, a verify job may request a token for an artifact-reading service, while a publish job requests a token intended for the release registry. Separate audiences reduce the chance of using a token from one flow on another service, but must be combined with subject and role policies to differentiate the permissions of the two jobs.

## 5. Subject (`sub`): Identifying the Specific Workload

Subject is a key claim for identifying which workload is requesting credentials. The structure of `sub` depends on the CI platform. It may represent repository, branch/ref, environment, workflow, or a combination of attributes. There is no single universal `sub` format across all providers.

When designing a trust policy, identify the exact subject issued for each event and job type. Situations to distinguish include:

- Jobs from protected branches versus jobs from experimental branches.
- Internal pull requests versus pull requests from forks.
- Check workflows versus publish workflows.
- Jobs running in a release environment versus production deploy jobs.
- Official repositories versus experimental or mirror repositories.
- Reviewed workflows in trusted branches versus workflows modifiable by contributors.

### Avoiding overly broad subjects

Patterns like `repo:*`, organization-wide wildcards, or conditions checking only branch names can allow many unintended workloads to assume roles. Subjects should be restricted by repository and the necessary workflow/ref/environment context. If the provider supports immutable identifiers such as repository ID or organization ID, consider using them to reduce risk when repository names or owners change.

### Environment-based subjects

Some platforms change the subject structure when a job uses an environment. If the trust policy expects a branch-containing subject while the actual token represents an environment, the condition may not behave as expected or might be broadened excessively as a quick fix. Obtain sample tokens from each job type in a test environment, inspect actual verified claims, and configure policies per the provider's official format.

### Do not rely solely on actor

A claim about who triggered the workflow can be useful for auditing, but it does not necessarily identify the executing source code or workflow. Someone permitted to open a pull request should not automatically have publish permissions merely because the actor claim is a valid account. Also bind repository, workflow, ref, event, and environment.

## 6. Common Additional Claims

Claim names and availability vary by platform. The examples below are groups of attributes that may appear, not a mandatory standard list.

| Claim group | Example attributes | How to apply |
|---|---|---|
| Repository | Repository name/ID, owner/organization, visibility | Restrict tokens to official repositories and owning organization. |
| Source revision | Ref, branch, tag, commit SHA | Allow only release refs or accepted commits. |
| Event | Push, pull request, release, workflow dispatch | Distinguish event sources; exclude PR contexts not permitted to receive publish permissions. |
| Workflow | Workflow name/path, reusable workflow identity, workflow ref | Restrict tokens to reviewed and managed release workflows. |
| Environment | Environment name or deployment target | Bind staging/production roles to corresponding environment protections. |
| Run/job | Run ID, job ID, attempt, or execution context | Aid traceability and link tokens to specific runs if supported by provider. |
| Actor | Person or bot initiating the event | Supplement audit trails; do not use alone to decide release permissions. |
| Timing/token | `iat`, `nbf`, `exp`, `jti` | Enforce lifetimes, effective times, and support replay control when tracking exists. |

Custom claims should only be used if the issuer guarantees they are emitted from a trusted context and the target system verifies the signature. Do not self-inject workflow-supplied claims and treat them as independent proof. If a job can set an `environment=production` variable itself, that value does not prove the job actually passed production protections.

## 7. Timing and Token Identifier Claims

Besides `iss`, `aud`, and `sub`, several standard claims help check token validity:

- `exp`: token expiration time. The target system must reject expired tokens.
- `nbf`: token not-before time. Tokens before this time must not be accepted.
- `iat`: token issued-at time. Can be used to detect overly old tokens or clock skew.
- `jti`: token identifier if provided by the issuer. Can support detecting repeated use when the system stores/checks used IDs.
- `azp`: authorized party in some OIDC contexts, especially with multiple audiences; apply per provider standards and documentation.

Not every issuer provides every claim, and usage can differ by flow. Do not assume that having `jti` automatically makes a token replay-proof; replay detection requires state tracking or appropriate token/credential limits. For bearer tokens, anyone obtaining a still-valid token can attempt to use it within the scope accepted by the receiving system.

## 8. Mapping Claims to Roles and Permissions

Token validation only answers whether the token came from a valid issuer and which workload it represents. The next authorization step maps verified attributes to a role/service account with specific permissions.

A trust policy can be expressed conceptually as:

```text
allow role_publish only when:
    token.signature_is_valid
    AND token.iss == approved_ci_issuer
    AND token.aud == registry_sts_audience
    AND token.sub == approved_release_workload_subject
    AND token.repository_id == approved_repository_id
    AND token.ref is an approved protected release ref
    AND token.workflow_identity == approved_publish_workflow
    AND token.environment == "release"
    AND token.exp is in the future

role_publish permissions:
    write only to the designated package repository
    no production deployment permissions
```

This is illustrative logic, not a provider's IAM syntax. Implement equivalent conditions following the exact way the provider maps claims and handles wildcards, data types, strings, or lists. Critical conditions should be enforced at the target system/STS, where jobs cannot bypass them by modifying scripts.

Create separate roles for different tasks:

| Role | Suggested claim conditions | Permissions |
|---|---|---|
| Verify/read | Permitted repository, check workflow, valid event | Read source or artifacts; no release writes. |
| Publish | Official repository, publish workflow, protected ref, release environment, and registry audience | Write only designated packages/repositories; no deploy. |
| Deploy staging | Staging deployment workflow, staging environment, and released artifact | Deploy to specific staging resources. |
| Deploy production | Production workflow, protected environment, valid ref/release, and required approval | Deploy exact production service; not full account administration. |

Do not use a single shared role and rely on scripts to self-restrict actions. If credentials have broad permissions, code inside the job can bypass internal checks and call APIs directly. Permissions must be constrained at the provider.

## 9. Simulated Trust Policy Example

The following example illustrates conditions required when a release job requests a registry write role. Field names are descriptive only; replace them with the actual claims and syntax of the CI platform and cloud provider.

```yaml
federation:
  issuer: "https://ci.example.invalid/oidc"
  audience: "registry-publish-service"
  subject: "repository:team/service:workflow:release:environment:release"
  conditions:
    repository_id: "repo-id-approved"
    ref_type: "tag"
    ref_pattern: "v*"
    workflow_identity: "release-workflow"
    event_type: "release"
    environment: "release"

role:
  name: service-package-publisher
  permissions:
    - action: package:write
      resource: registry/team/service
```

In the example, the token must originate from the registered issuer and audience, carry the right subject, and satisfy additional conditions on repository, ref, workflow, event, and environment. The role only has permission to write the designated package. In practice, not every issuer provides claims with the names or structure shown in the example; inspect sample tokens and official documentation. The `v*` pattern must also be constrained by real tag rules, avoiding acceptance of test tags or spoofed names.

## 10. Common Configuration Mistakes

### Accepting overly broad issuers or skipping signature verification

If a system only reads the payload and trusts `iss`, a forged token can claim any desired issuer. Verify signatures using the registered issuer's JWKS and validate claims after verification. Do not fetch keys from a source specified by an untrusted token.

### Using a shared audience across multiple services

An overly generic audience weakens the ability to distinguish tokens intended for registries, cloud APIs, or other environments. Use specific audiences and verify them strictly on the receiving side; combine with subject and role policies.

### Overly broad subject wildcards

A trust policy allowing all repositories or all workflows in an organization can grant roles to check jobs or unreviewed branches. Narrow the subject, add repository/workflow/ref/environment conditions, and use immutable IDs whenever possible.

### Checking only branch without checking workflow

Another workflow in the same branch can request the token if the policy only restricts ref. For publish privileges, bind workflow identity or environment and protect workflow files from unauthorized modification.

### Trusting job-supplied claims

Values from inputs, outputs, or environment variables are not issuer-signed claims. Never let a job self-declare repository, environment, or release status to satisfy a trust policy. Use only claims emitted and verified by the issuer.

### Misusing tokens or storing tokens long-term

OIDC tokens are bearer credentials. Do not write tokens to logs, artifacts, caches, or shared workspaces. Request the necessary audience, exchange the token right before the action, keep lifetimes short, and do not pass tokens between jobs.

### Failing to update policies when workflows change

When renaming a workflow, transferring a repository, changing refs, or moving to a new environment, old trust policies may stop matching. Avoid fixing this by opening organization-wide wildcards; update conditions with review, testing, and audit.

## 11. Trust Policy Verification Process

Perform checks in a test environment before granting release permissions:

1. **Collect sample tokens for each context.** Generate tokens from verify, publish, staging, production, and pull request/fork jobs if supported by the platform. Do not put raw tokens into logs or docs; extract only verified claims in a secure environment.
2. **Verify issuer and metadata.** Check issuer, discovery document, JWKS, signature, `kid`, algorithm, and key rotation mechanism.
3. **Check audience.** Confirm tokens carry the exact audience for the receiving service; test tokens with different audiences and multiple audiences if applicable.
4. **Compare subjects.** Record the `sub` structure for each event/ref/environment; identify which fields change when moving from pull requests to releases.
5. **Verify additional claims.** Confirm repository ID, workflow identity, ref, event, environment, and claims used by policy are actually issued by the issuer.
6. **Verify role mapping.** Confirm each claim combination assumes only the needed role; a verify job cannot exchange for a publish or production role.
7. **Test denied cases.** Use wrong issuer, wrong audience, different subject, disallowed ref, different workflow, expired token, and missing claims to verify STS rejects them.
8. **Check audit.** Confirm logs record mapped subject/role, timestamps, resources, and decisions without storing secret tokens.
9. **Review periodically.** Check for wildcards, non-existent repositories, renamed workflows, over-privileged roles, and unowned trust relationships.

Do not test only the happy path. A trust policy is valuable only when out-of-scope workloads are consistently rejected.

## 12. Negative Testing and Edge Cases

| Scenario | Expected result |
|---|---|
| Token has `iss` different from registered issuer | Reject before issuing credentials. |
| Invalid signature or `kid` absent from JWKS | Reject; do not trust decoded payload. |
| `aud` does not match target service | Reject token. |
| `sub` belongs to another repository/workflow | Deny publish/deploy role. |
| Token comes from an unpermitted pull request/fork | Do not grant privileged role. |
| Ref is not an accepted protected branch/tag | Deny publish role. |
| Environment is wrong or has not passed approval | Do not grant production role. |
| Token is expired or before `nbf` | Reject token. |
| Required claim is missing or wrong type | Reject per fail-closed principle. |
| Token has unexpected multiple audiences | Reject or handle per explicit provider rules; do not arbitrarily pick a convenient audience. |
| Another workflow in the same repository requests the publish role | Reject if workflow identity is not in the allowlist. |
| Repository renamed or owner transferred | Re-verify ID and trust policy before allowing. |
| Token reused outside context or validity window | Reject upon expiration/audience mismatch; monitor replay per system capabilities. |

## 13. Auditing and Safe Operations

To investigate a credential issuance, correlate events across CI, the identity provider, and target resources. Fields to store include:

- Repository/organization ID, workflow identity, event, ref, and commit SHA.
- Issuer, subject, audience, and policy claims used; store only necessary fields, not raw JWTs.
- Token issue time, expiry, `jti` if present, and validation outcome.
- Trust policy/role version, matched conditions, and granted permissions.
- Job/run ID, runner identity, actor, and environment.
- Accessed API/resource, action, artifact digest, and outcome.
- Denial events, revocations, trust policy changes, and approved exceptions.

Do not write raw OIDC tokens to console logs, artifacts, or tickets because tokens may still be valid and are bearer credentials. When investigating, use issuer/STS audit logs and record verified claims per data protection policies. Alert when an unusual subject requests a publish role, wrong audiences repeat, a new workflow appears in a trust relationship, or a production role is used outside expected deployment windows.

## 14. Implementation Checklist

- [ ] Issuer is registered accurately; token signatures are verified with keys from a trusted issuer.
- [ ] Discovery/JWKS is fetched from official endpoints over TLS with key rotation procedures.
- [ ] Audience is specific to the target service and matched per rules.
- [ ] Subject restricts exact required repository, workflow, ref, or environment.
- [ ] Additional claims are trusted only when issued by the issuer and signature-verified.
- [ ] Trust policy avoids broad wildcards or relying solely on actor/branch name.
- [ ] Timing claims `exp`, `nbf`, `iat` are checked; `jti` is used within system capabilities.
- [ ] Role mapping is enforced at STS/provider and grants only least privilege for specific resources.
- [ ] Verify, publish, staging, and production have appropriate, separated trust relationships/roles.
- [ ] Tokens are short-lived, carry the right audience, and are not written to logs, caches, workspaces, or artifacts.
- [ ] Tested tokens with wrong issuer, audience, subject, ref, workflow, environment, signature, and lifetime; system rejects them.
- [ ] Audit records authentication decision, role, resource, and action without storing raw tokens.
- [ ] Owners and review processes exist when repository, workflow, ref, environment, or trust policy changes.

Issuer identifies the token source, audience binds the token to the receiving service, subject identifies the workload, and additional claims describe context so policies can restrict permissions. When these fields are verified via valid signatures and mapped to least-privilege roles on the target system, pipelines can use short-lived identities without storing long-lived keys or granting release privileges to every job.
