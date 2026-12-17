# Restricting Trust Relationships by Organization, Repository, and Environment

Identity federation allows workloads in a CI/CD pipeline to prove their identity to an external system and receive access without storing a long-lived access key in the repository or runner. A common example is a CI job obtaining an OIDC token from the platform, using that token to authenticate with a cloud provider, and receiving temporary session credentials.

Identity federation is secure only when the authorization system verifies the exact workload. If a trust policy only checks that a token comes from a familiar issuer, every repository or workflow served by that issuer may have a chance to obtain permissions. Trust relationships must be restricted by organization, repository, workflow, ref, deployment environment, and intended purpose. A pull request check job must not receive the same cloud permissions as a production deploy job merely because both run on the same CI/CD platform.

This lesson focuses on designing and validating trust relationships for pipelines. The goal is to determine exactly which workload is allowed to receive which identity, from which repository and context, with which audience and permissions; while ensuring that changes to repositories, workflows, or environments do not accidentally expand the trust scope.

## 1. How Does Identity Federation Work?

In the federation model, a workload does not necessarily hold a long-lived secret to log in to a cloud or target service. Instead, the CI/CD platform issues a signed identity token. The workload passes the token to the target system's identity provider or security service. The recipient verifies the token and matches claims against a trust policy. If all conditions pass, the system issues temporary credentials with permissions defined by a role or policy.

A general flow:

~~~mermaid
sequenceDiagram
    participant W as CI Workload
    participant C as CI OIDC Issuer
    participant I as Cloud Identity Provider
    participant R as Cloud Role / Policy
    participant S as Cloud Service
    W->>C: Request OIDC token
    C-->>W: Token with issuer, subject, audience, and claims
    W->>I: Send token for identity exchange
    I->>I: Verify signature, issuer, expiration, and audience
    I->>R: Evaluate trust policy and claims
    R-->>I: Allow or deny
    I-->>W: Temporary credential if allowed
    W->>S: Call API per role permissions
    S-->>W: Task result
~~~

Key components:

- **Workload:** the job or workflow running in the CI/CD platform.
- **Issuer:** the system issuing OIDC tokens, typically the CI/CD platform.
- **Subject (sub):** the claim identifying the workload context; exact structure varies by issuer and configuration.
- **Audience (aud):** identifies the service or intended recipient of the token.
- **Claims:** other attributes such as repository, organization, branch/ref, workflow, environment, actor, or run context.
- **Identity provider:** configuration on the receiving side to trust an issuer and verify tokens against metadata/public keys.
- **Trust policy:** conditions determining which tokens are allowed to assume a target role or identity.
- **Role/session:** temporary identity and permissions granted after the trust policy approves.

Federation separates proving identity from granting permissions. A token can prove which repository or workflow a job came from, but final access permissions are still determined by the target system's role and policy. Therefore, both the trust policy and the permission policy must be restricted.

## 2. Distinguishing Token Verification from Trust Decisions

A federation configuration typically has distinct control layers:

| Layer | Question | Control example |
|---|---|---|
| Token verification | Is the token authentic, still valid, and issued by an accepted issuer? | Signature, issuer URL, key ID, lifetime, audience |
| Trust relationship | Is the specific workload permitted to assume this identity or role? | Organization ID, repository, workflow, ref, environment, subject |
| Authorization | After assuming the role, what is the workload permitted to do? | Permission to read a bucket, write a registry, deploy a cluster |

Verifying only signature and issuer is insufficient. An issuer may serve thousands of repositories and multiple organizations. If the trust policy allows any token from that issuer, the trust boundary is broader than the role's purpose.

Similarly, a tight trust policy cannot compensate for an overly broad permission policy. A workflow allowed to assume a role solely to download artifacts must not have administrative permissions across the entire cloud account. Evaluate independently:

1. **Who can assume the role?** Trust policy.
2. **What can the role do?** Permission policy.
3. **In what context and for how long is the role assumed?** Claim conditions, TTL, and session policy.

## 3. Restricting Trust by Organization

An organization is a critical administrative boundary. A CI/CD platform may serve multiple organizations or tenants; therefore, a trust policy should identify the exact organization owning the repository, not merely check the issuer name.

Attributes that can be used:

- Immutable Organization ID or tenant ID if provided by the issuer.
- Organization name when matching is needed and the system guarantees uniqueness.
- Repositories belonging to an approved organization.
- Identity governance policies and organization membership permissions.
- Condition that the repository must belong to the current organization, not an external fork.
- Allowlist of organizations or tenants permitted to assume the role.

Prefer immutable identifiers whenever possible. Organization names can change; a stable ID helps avoid name changes breaking mappings or causing unintended grants. If the platform provides only names, establish a process to control renames, ownership transfers, and trust policy updates.

Do not use broad organization wildcards if a role serves only one group of repositories. If multiple organizations need the same service, specify each organization explicitly or create separate roles per administrative domain. This enables revoking one organization's permissions without affecting other workloads.

## 4. Restricting Trust by Repository

A repository is a critical execution boundary because workflows, build scripts, dependencies, and application code are typically managed there. The trust policy should specify the exact repository permitted to assume the role.

Factors to consider:

| Attribute | Role in trust policy | Safe usage |
|---|---|---|
| Repository ID | Repository identifier | Prefer immutable ID if provided by the issuer |
| Repository name | Human-readable repository name | Use for management and cross-referencing; monitor renames/transfers |
| Organization ID | Organization owning the repository | Combine with repository ID to define the administrative domain |
| Source repository | Source of pull request/fork | Reject or use a separate role for code outside the organization |
| Repository visibility | Public/private/internal | Auxiliary signal only; does not replace identity verification |
| Repository owner | Owning organization or account | Verify the exact owner; avoid checking only repo name |

If a role is only for the release-service repository, do not use a condition like repo:* or a wildcard covering every repository in the organization. If multiple repositories truly need the role, use a controlled allowlist and evaluate whether roles should be split by service or environment.

Consider repository ownership changes. When a repository is transferred to another organization, forked, or renamed, claims may change depending on the issuer. Verify platform behavior and update the trust policy intentionally. Never let a former repository continue assuming a role after leaving the intended administrative domain.

## 5. Restricting by Workflow and Workflow Definition Source

The same repository can contain multiple workflows with different trust levels and permissions. Pull request check workflows, dependency scans, package publishing, and production deployments should not automatically assume the same role.

If the issuer provides claims about workflow path, workflow identity, reusable workflow, or workflow revision, use them to restrict trust. Conditions may include:

- Permitted workflow path.
- Repository containing the workflow definition.
- Commit or ref of reusable workflows.
- Approved reusable workflow identity.
- Workflow must run from a protected branch.
- Workflow must not come from a fork or external source outside the organization.
- Job/environment conditions if included in the token by the platform.

A workflow reviewed today may change tomorrow. If a claim identifies only the workflow name without binding its source or revision, anyone with permission to edit that file can add a step to obtain credentials. Therefore, workflow modification permissions must be protected via review, CODEOWNERS, or equivalent mechanisms; reusable workflows should be pinned to a version or commit where supported by the platform.

Do not assume every issuer includes workflow path or commit in tokens the same way. Inspect actual claims and platform documentation. If a required claim is unavailable, add boundaries via repository, branch protection, environment approval, or by separating roles and workflows.

## 6. Restricting by Branch, Ref, and Review State

Branches and refs distinguish code under development from code permitted for release. Trust policies should restrict sensitive roles to protected refs, such as release branches or controlled release tags.

Common conditions:

- Accept only protected main or release branches.
- Accept only tags following release conventions and protected by rulesets.
- Reject refs from forks or branches outside the allowlist.
- Bind commits to review processes and security gates.
- Verify the exact event SHA, not merely the branch name.
- Do not grant production roles to workflows from unmerged pull requests.
- Evaluate force pushes, tag replacements, and ref deletions per policy.

Branch names are mutable data. A ref claim indicates ref context, but does not by itself prove the commit was reviewed or branch protection was enforced. Trust policies should be combined with repository protection rules and pipeline gates.

For tags, verify who or which workflow is allowed to create tags, the target commit, and release immutability. Do not grant a signing or deploy role merely because a tag starts with v. Tag name is a routing condition; identity and approval evidence are the basis for trust.

## 7. Restricting by Environment

An environment in CI/CD represents a deployment domain or resource tier with varying sensitivity levels, such as development, staging, and production. An environment claim helps the target system distinguish production deploy jobs from check or staging jobs.

A good policy typically:

- Uses a separate environment for each deployment tier.
- Allows only protected branches/tags to deploy to sensitive environments.
- Requires approval for production per organizational policy.
- Restricts individuals or groups allowed to approve.
- Grants separate cloud roles per environment.
- Binds trust policies to the environment claim when supported by the issuer.
- Prevents pull request jobs or experimental workflows from arbitrarily selecting the production environment.
- Records actor, approver, ref, commit, artifact digest, and deployment result.

An environment claim does not itself prove valid approval occurred. It is only useful if the platform guarantees the claim is issued after environment protection conditions have been met. Verify execution order and how the issuer generates tokens. If a token is issued before approval, a trust policy relying solely on environment may not protect as intended.

A production role should only be granted to a reviewed deploy workflow, running from a protected ref, and bound to the production environment. A staging role may have different permissions and must not inherit all production permissions.

## 8. Audience: Restricting Token Recipients

Audience (aud) identifies the intended recipient of a token. Trust policies must require the exact audience expected by the target service, avoiding accepting tokens issued for another service.

For example, a token used to exchange with a cloud provider should have an audience intended for the corresponding identity provider or service. Do not accept wildcards or broad audience lists without a clear need.

Principles:

- Use dedicated audiences per service or purpose when supported by the architecture.
- Verify audience on the receiving side, not only in the workflow.
- Do not share the same audience across unrelated services if doing so allows tokens to be replayed in the wrong place.
- Record the requested audience and actual audience during testing.
- Consider multi-hop token exchanges or federations; each party must verify the audience of the next step.
- Reject tokens missing an audience or carrying an audience outside the allowlist.

Audience does not replace subject or repository claims. A token with the right audience can still come from an unauthorized repository. Trust policies must combine audience with issuer and workload conditions.

## 9. Subject and Claims: Precisely Identifying the Workload

sub is typically the token's subject claim. Subject structure is determined by the issuer and may contain organization, repository, ref, environment, or other context. Trust policies must understand the exact subject format in use.

Do not write policies assuming subject always has the same structure across platforms or configurations. For example, an issuer may generate a subject based on repository and branch; when a job uses an environment, the subject may change to include the environment instead of the ref. A subject template change can cause valid tokens to be rejected or a policy to accidentally become broad if fixed using wildcards.

Follow these steps:

1. Obtain a sample token from a test workflow with no sensitive permissions.
2. Decode the header and payload to inspect claims; do not treat decoding as signature verification.
3. Compare issuer, audience, subject, organization, repository, ref, workflow, and environment.
4. Check issuer documentation to understand which claims are stable and which can change.
5. Build an exact allowlist and test it.
6. Record the claim configuration version and change approvers.
7. Re-test after changing workflows, reusable workflows, environments, or OIDC settings.

Do not put real tokens with sensitive permissions into tickets or documentation. Use test tokens, strip signatures and sensitive values from records, and keep only the claims needed for analysis.

## 10. Designing Trust Policies on the Allowlist Principle

A trust policy should describe the exact workloads permitted to assume a role. Start from an allowlist and default-deny. Avoid broad wildcard conditions followed by trying to add exceptions.

A policy typically needs to combine:

- Specific issuer.
- Exact audience.
- Approved organization or tenant.
- Specific repository or list of repositories.
- Permitted workflow identity.
- Protected branch/ref or tag.
- Approved environment.
- Secondary conditions on actor or event if provided by the issuer and needed by the organization.

Conceptual policy logic example:

~~~text
ALLOW token IF
  issuer == trusted_ci_issuer
  AND audience == cloud_identity_exchange
  AND organization_id == approved_org_id
  AND repository_id == approved_repository_id
  AND workflow_identity == approved_release_workflow
  AND ref == protected_release_ref
  AND environment == production
ELSE DENY
~~~

This is a logical description, not syntax for direct use on a specific provider. Syntax, claim names, and matching rules must follow the identity provider's documentation.

Do not use wildcards for fields that define trust boundaries such as organization, repository, workflow, or environment without justification. If a pattern must be used, constrain the pattern to a group with clear governance boundaries and test out-of-scope cases.

## 11. Separating Roles by Purpose and Environment

One way to reduce impact is not sharing a single role across all pipeline stages. You can separate:

| Role | Permitted workload | Suggested permissions |
|---|---|---|
| CI read | Code check workflows on permitted repositories | Read artifacts or dependencies, read required metadata |
| Build publish candidate | Build workflows from protected branches | Write artifacts to a dedicated candidate area |
| Release signer | Reviewed and approved release workflows | Call signing service for exact artifact/repository |
| Registry publisher | Release publish jobs | Write designated packages or repositories in the registry |
| Staging deploy | Staging deploy workflows | Update staging resources |
| Production deploy | Approved production deploy workflows | Deploy exact service and production environment |

Each role should have its own trust policy. A CI read role should not be assumable by a production workflow merely because it is the same repository; nor should a production role accept every workflow in the repository.

A role's permission policy must restrict resources and actions. If a job only needs to download artifacts, grant read permission to the exact object or package. If a job needs to deploy a service, avoid granting admin permissions across the entire subscription or cloud account. When possible, use session policies or resource-level policies to narrow permissions further.

## 12. Example: Trust Policy for a GitHub Actions Pipeline and Cloud

Suppose an organization has the payments-service repository, a reviewed release workflow in .github/workflows/release.yml, and a production environment. The job may only assume the production deploy role when running from a protected release branch and passing approval.

A design set of conditions may include:

| Claim or condition | Accepted value |
|---|---|
| Issuer | Official GitHub OIDC issuer |
| Audience | Audience intended for the cloud identity provider |
| Organization | Approved organization ID or name |
| Repository | payments-service belonging to that organization |
| Workflow | Reviewed release workflow |
| Ref | Protected release branch or tag |
| Environment | production |
| Event/source | Not a pull request from a fork or untrusted ref |

Process:

1. An authorized person creates a release from a merged and reviewed commit.
2. The release workflow runs in the approved repository.
3. The deploy job requests an OIDC token with the cloud audience.
4. The cloud identity provider verifies signature, issuer, audience, and claims.
5. The trust policy checks organization, repository, workflow, ref, and environment.
6. If passed, the cloud issues short-lived session credentials bound to the production role.
7. The permission policy limits the role to required production services and resources.
8. The job deploys the artifact by verified digest and records audit logs.

With GitHub Actions, actual claims and subjects depend on issuer configuration and the use of environments or reusable workflows. Obtain a test token, inspect actual claims, and check current GitHub documentation before writing specific conditions. The table above describes policy goals, not fixed claim names or subject strings for every configuration.

## 13. Changes That Can Cause Trust Relationship Drift

Trust policies must be reviewed when changes occur in any of the following components:

- A repository is renamed, transferred to another organization, or changes ownership.
- An organization changes ID, tenant, or governance structure.
- A workflow is renamed, moved, split, or merged.
- A reusable workflow moves to another repository or changes revision.
- Default branch, release branch, or tag rulesets change.
- An environment is renamed, changes approvals, or changes branch restrictions.
- The issuer changes claims, subject template, audience, or signing keys.
- A cloud role is attached to a new permission policy.
- A new repository is added to an allowlist or a wildcard is expanded.
- The system migrates from one CI/CD platform to another.

Every change should go through review. If a trust policy no longer matches a new token, do not fix it by opening an organization-wide wildcard. Identify which claim changed and update the narrowest condition possible.

When a repository is transferred out of a trusted organization, revoke permissions and verify tokens from that repository can no longer assume the role. When a production workflow is moved, confirm the new workflow has the same review, branch protection, and environment approval controls before updating the allowlist.

## 14. Testing Trust Policies with Both Valid and Invalid Cases

A trust policy is not considered secure merely because a valid workflow receives credentials. You must prove out-of-scope workloads are rejected.

Suggested test matrix:

| Case | Expected result |
|---|---|
| Approved repository, right release workflow, protected ref, production environment | Granted production role if approvals and gates pass |
| Another repository in the same organization | Denied |
| Repository with the same name but belonging to another organization | Denied |
| External fork | Denied |
| Feature branch or unpermitted ref | Denied production role |
| Unmerged pull request | Does not receive publish/deploy role |
| Check workflow instead of release workflow | Denied release/deploy role |
| Reusable workflow from an unapproved source | Denied |
| Staging environment requesting production role | Denied |
| Wrong audience | Denied |
| Wrong issuer | Denied |
| Expired token or invalid signature | Denied |
| Repository transferred out of permitted organization | Denied |
| Missing required claim | Denied |

Beyond logic testing, verify the actual permissions of the session after issuance. A role with a tight trust policy may still have overly broad permissions attached. Test both permitted operations and operations that must be denied—for example, a staging role cannot modify production resources or an artifact-read role cannot overwrite packages.

## 15. Monitoring and Auditing Identity Federation

Auditing must enable tracing a cloud session or resource action back to the workload that received the identity. Fields to record:

- Issuer and audience.
- Subject and claims used for the decision.
- Organization and repository ID/name.
- Workflow identity, revision, and run ID.
- Ref, commit SHA, event type, and environment.
- Granted role or principal.
- Token issuance time and session lifetime.
- Resource, API, and action performed.
- Trust policy allow/deny result.
- Approver or approval policy if applicable.
- Correlation ID to link logs across CI/CD, identity provider, and cloud.

Do not write raw tokens, private keys, or secrets to audit logs. System-provided fingerprints, token IDs, or session IDs can be logged if safe. Logs must be stored in a privilege domain where the audited workflow or role cannot arbitrarily modify or delete them.

Alerts should focus on trust policy modifications, adding repositories to allowlists, expanding audiences, using new wildcards, creating sessions from unusual branches, production roles assumed outside release schedules, or a workflow unexpectedly calling sensitive APIs. Monitor denial events too, because repeated denials can indicate misconfiguration or out-of-scope access attempts.

## 16. Safe Trust Relationship Change Process

When needing to add a repository, workflow, or environment to a trust policy, follow an auditable process:

1. **Request:** the owning team states the task, resources, permissions, and reason federation is needed.
2. **Identify workload:** record organization, repository, workflow, ref, environment, and issuer.
3. **Inspect actual claims:** use a test workflow without sensitive permissions to check tokens.
4. **Design allowlist:** choose the narrowest conditions and separate roles by environment/purpose.
5. **Review permissions:** verify the role has only required resource and action permissions.
6. **Negative testing:** verify out-of-scope repositories, refs, workflows, audiences, and environments are all rejected.
7. **Approval:** repository owner, cloud/security, and trust policy administrator approve per process.
8. **Deploy:** update the policy via versioned, reviewed, and audited changes.
9. **Post-deployment verification:** confirm valid workloads assume the right role and out-of-scope cases remain rejected.
10. **Periodic review:** remove repositories, workflows, or environments that no longer need permissions.

For changes that can expand production permissions, use independent approval and a rollback plan. Do not allow the same workflow to both modify a trust policy and grant itself new permissions without external control.

## 17. Common Mistakes

- **Trusting only the issuer:** accepting every repository or organization on the same CI/CD platform.
- **Using overly broad wildcards:** allowing unintended repositories or workflows to assume the role.
- **Checking only repository name:** ignoring organization, repository ID, or ownership changes.
- **Checking only branch:** failing to bind workflow, environment, or pull request source.
- **Treating environment claim as approval:** failing to verify tokens are issued after environment protection conditions pass.
- **Using the same role for every stage:** check jobs can obtain publish or deploy permissions.
- **Unnecessarily shared audience:** tokens can be accepted by the wrong service.
- **Trusting subject without checking format:** subject template changes can make policies break or become overly broad.
- **Testing only the happy path:** failing to prove out-of-allowlist workloads are rejected.
- **Neglecting permission policy:** tight trust policy while the role still holds excessive admin privileges.
- **Not updating after repository transfer:** a repository that left the organization still retains a trust relationship.
- **Not correlating audits:** unable to trace cloud actions back to workflow and commit.

## 18. Completion Criteria for a Federation Design Cycle

A trust relationship can be considered well-founded for use when:

1. Issuer and audience are accurately identified and verified with actual tokens.
2. Organization and repository are constrained by stable identifiers or equivalent change-control rules.
3. Workflows are clearly identified and protected by edit controls.
4. Ref/branch/tag and review state match the role's purpose.
5. Production environments are protected and approvals are verified at the right time.
6. Trust policies use allowlists and default-deny; wildcards have clear justification and scope.
7. The role's permission policy grants only required permissions.
8. Session credentials have appropriate TTLs and are not persisted in runners or artifacts.
9. Positive and negative tests prove the right workloads are allowed and out-of-scope workloads are denied.
10. Audit correlates claims, workflow run, commit, role, and resource actions.
11. Review processes exist when repositories, workflows, environments, or issuers change.
12. Owners and review schedules exist for trust relationships.

If an issuer does not provide a required claim to distinguish repositories or environments, document the limitation and add controls at another layer, such as separating roles, repositories, workflows, or environments. Do not assume a claim exists merely because that field name appears in another platform's documentation.

## 19. Reference Frameworks and Documentation

The following documents support designing identity federation and trust policies:

- **OpenID Connect Core:** defines claims and authentication mechanisms based on OpenID Connect.
- **OpenID Connect Discovery:** how issuers publish metadata and related endpoints.
- **RFC 7519 – JSON Web Token (JWT):** claim structure and token representation.
- **RFC 7523 – JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants:** using JWTs in OAuth flows.
- **GitHub Actions – OpenID Connect:** how workflows obtain OIDC tokens and configure trust with cloud providers.
- **AWS IAM – Configuring a role for OIDC federation:** trust policy conditions for OIDC providers and roles.
- **Microsoft Entra Workload ID Federation:** federated identity credential model and subject/audience/issuer conditions.
- **Google Cloud Workload Identity Federation:** how to map attributes and restrict principals per provider.
- **NIST SP 800-207, Zero Trust Architecture:** principles of explicit verification and context-based authorization.

Claim names, subject templates, and token issuance behavior vary by issuer and configuration. Consult current platform documentation, inspect test tokens, and verify policies on the target system. The goal is creating trust relationships with narrow scope, least privilege, and sufficient evidence to audit every identity grant.
