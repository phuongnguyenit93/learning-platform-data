# Mapping Identities to Least-Privilege Roles

In the **DEVSECOPS_PIPELINE_SECURITY** module, identity federation allows a pipeline workload to prove its identity to another service provider without storing a long-lived access key in the repository. However, successful authentication indicates only that the caller met identity conditions. The target system must still decide what that workload is allowed to do and on which resources.

Mapping identities to roles is the step that turns verified user or workload attributes into concrete permissions. If every workflow in the same organization is mapped to an admin role, federation merely swaps how credentials are obtained without reducing risk. A secure configuration must bind issuer, audience, repository, workflow, ref, environment, and appropriate claims; then map the workload precisely to a role holding only the permissions needed for the task.

## Learning Objectives

After this lesson, learners can:

- Distinguish identity authentication, federation, and authorization decisions.
- Identify trusted claims for mapping workloads to roles in SCM, registries, and clouds.
- Design least-privilege roles by task, resource, and environment.
- Write tightly conditioned mapping rules, avoiding overly broad wildcards and claims.
- Test both allowed and denied cases while retaining evidence of identities and effective permissions.
- Manage the lifecycle of trust relationships, role mappings, and exceptions when workflows or repositories change.

## 1. Separating Authentication from Authorization

Three concepts must be distinguished:

1. **Authentication:** verifying who the caller is. With federation, the workload usually presents a signed token issued by an identity provider.
2. **Identity federation:** the target system trusts a specific identity provider and accepts tokens when issuer, audience, signature, lifetime, and other conditions are valid.
3. **Authorization:** mapping the verified identity to a role or policy defining permitted actions on specific resources.

A valid OIDC token does not mean the workload is allowed to read all repositories, write all packages, or deploy to production. The token only supplies claims for the target system to evaluate. The assumed role and its attached policies determine actual permissions.

| Layer | Question | CI/CD example |
|---|---|---|
| Identity provider | Who issues proof of identity? | CI platform issues an OIDC token for a workflow run. |
| Federation trust | Does the target system accept this issuer/audience and token? | Cloud IAM trusts the CI platform's issuer and accepts only the audience meant for that service. |
| Claim validation | Which repository, workflow, ref, and environment does the token represent? | Release workflow of the `service-api` repository, running from a protected ref. |
| Role mapping | Which role does the verified identity receive? | The `package-publisher-service-api` role. |
| Resource policy | What can that role do on which resources? | Allowed only to write packages in the `service-api` namespace. |

Do not merge all layers into one generic condition such as "token from a valid organization." If the trust policy is too broad, any workflow satisfying the generic condition can assume a sensitive role.

## 2. Claims Commonly Used When Mapping Workloads

OIDC tokens have standard claims and provider-specific claims. Claim names and subject generation depend on platform, event, configuration, and version. Read the provider's current token schema and documentation before building policies; do not infer claim structures merely from the workflow display name in the UI.

| Claim/attribute | Meaning | Usage when authorizing |
|---|---|---|
| `iss` (issuer) | Provider issuing the token | Trust only the exact configured issuer. |
| `aud` (audience) | Service or purpose for which the token was issued | Require audience matching the federation endpoint; avoid accepting arbitrary audiences. |
| `sub` (subject) | Subject identity per the issuer's convention | Bind exact repository, workflow, ref, or environment per platform subject structure. |
| Repository identity | Source organization and repository | Use stable identifiers or IDs when supported by the platform; do not rely only on mutable repository names. |
| Ref / branch / tag | Revision or reference triggering the workflow | Limit to protected branches/tags and verify actual ref. |
| Workflow identity | Executing workflow or reusable workflow | Allow only managed and approved release workflows. |
| Environment | Environment requested by the job | Use as an additional condition for staging/production roles. |
| Actor / initiator | User or app triggering the run | Useful for secondary controls; do not use actor alone to prove code safety. |
| Run / job identity | Run or job identifier | Aid auditing, prevent cross-run confusion, and correlate evidence. |

Claims are valid only when the issuer is trusted and claim generation cannot be arbitrarily forged by the caller. For example, a workflow must not be allowed to declare `environment=production` in input data and use that string as proof; environment must come from a claim confirmed by the CI platform per protected configuration.

### Preferring stable and verifiable attributes

Repository names, branch names, workflow names, and environment names can change. If the platform provides immutable IDs or tightly bound subject claims, prefer them. If names must be used, establish a process to update trust policies upon renames and verify old names cannot be reused to obtain unintended permissions.

With GitHub Actions, `sub` structure can depend on trigger and environment; subject formats can be customized at the organization or repository level. Therefore, inspect actual tokens from a test workflow and configure trust conditions per the exact template in use. Do not copy a sample subject string from another project without verifying it.

## 3. Designing Roles by Task

Roles should describe a specific task, a resource scope, and a minimal set of actions. Avoid generic roles like `ci-admin`, `pipeline-full-access`, or `release-all` when they can be split into narrower roles.

Examples of common roles:

| Role | Task | Permissions to include | Permissions to exclude by default |
|---|---|---|---|
| `source-reader` | Check out and inspect source | Read specific repository | Write source, publish, deploy, bypass. |
| `source-pr-writer` | Bot creating branches or pull requests | Read and write working branches in assigned repository | Bypass branch protection, publish, deploy production. |
| `scan-result-writer` | Post scan results | Write scan results or specific checks | Write source, package admin, deploy. |
| `package-publisher` | Publish verified packages | Write one permitted package/namespace | Write source, delete other packages, deploy production. |
| `artifact-reader` | Read artifacts for verification or deployment | Read designated digest/package | Write packages, administer registry. |
| `deploy-staging` | Deploy to staging | Update staging resources in scope | Access production, write source, publish. |
| `deploy-production` | Deploy to production | Modify designated production workloads | Write source, write packages, administer entire cloud account. |
| `signing-requester` | Request artifact signing | Submit digests to signing service per policy | Direct access to private keys or signing arbitrary data. |

Roles can be further subdivided by repository, namespace, project, or service. A publisher for `service-api` should not have write permissions to package `billing-api`. A staging deployer should not receive the production role simply because two workflows share a YAML file.

### Separating roles by action and resource

When defining a role, explicitly document:

- Permitted subjects allowed to assume the role.
- Specific actions: read, write, upload, sign, deploy, delete, or approve.
- Resources and scope: repository, package, namespace, cluster, project, or environment.
- Timing, branch/ref, workflow, and approval conditions.
- Audit logging method and role owner.
- Review date and revocation conditions.

If a role holds wildcard permissions such as `*` across an entire account or registry, there must be clear justification and compensating controls. For routine pipelines, resource-specific scoped roles significantly reduce impact if a token is stolen.

## 4. Mapping Claims to Roles

Role mapping is the ruleset deciding which role an authenticated identity receives. A mapping should have explicit positive conditions and rules excluding unpermitted contexts.

Conceptual mapping logic example:

| Identity source | Required conditions | Granted role |
|---|---|---|
| Pull request check workflow | Right issuer/audience; right repository; PR event; no production environment; approved validation workflow | `source-reader` |
| Automated PR-creating workflow | Right repository; approved bot workflow; ref in working branch; limited write scope | `source-pr-writer` |
| Publish workflow | Right repository; right release workflow; ref/commit meets release policy; security gates passed | `package-publisher` |
| Staging deploy workflow | Right repository and deploy workflow; staging environment; verified artifact digest | `deploy-staging` |
| Production deploy workflow | Right repository and release workflow; production environment; completed approval; valid provenance | `deploy-production` |

Never map a single isolated claim like `repository_owner` or `actor` to a sensitive role. Many different repositories or workflows can share the same owner or actor. Combine multiple independent attributes, especially for publish, signing, and production deploy roles.

### Conceptual policy mapping example

The YAML snippet below illustrates how to express policy intent. This is not generic executable syntax for AWS IAM, Azure, Google Cloud, or a specific CI platform; translate it into trust policies and role policies per the provider's schema:

```yaml
federation:
  issuer: https://token.actions.example
  audience: cloud-deploy-service

role_mappings:
  - role: source-reader
    when:
      repository_id: "repo-id-service-api"
      workflow_ref: ".github/workflows/validate.yml"
      event_type: pull_request
    permissions:
      - repository:contents:read

  - role: package-publisher
    when:
      repository_id: "repo-id-service-api"
      workflow_ref: ".github/workflows/release.yml"
      ref: "refs/heads/main"
      environment: release
      security_gate: passed
    permissions:
      - package:service-api:write

  - role: deploy-production
    when:
      repository_id: "repo-id-service-api"
      workflow_ref: ".github/workflows/deploy.yml"
      environment: production
      approval: approved
      provenance: verified
    permissions:
      - deployment:service-api:production
```

In real policies, not every claim in the example is emitted directly by the identity provider. `security_gate`, `approval`, and `provenance` may need to be checked by a policy system or independent workflow gate rather than trusted as self-declared claims. Do not allow a job to create environment variables like `approval=approved` or `security_gate=passed` and use them as authorization proof.

## 5. Constraining Federation Trust Policies

A trust policy defines which issuers are trusted and which conditions permit a token to assume a role. Design on the default-deny principle:

- Register only exact issuers; verify signatures via the issuer's metadata/JWKS per provider mechanisms.
- Require the exact audience for the target service.
- Restrict subject/repository/workflow/ref/environment per role needs.
- Avoid wildcards for organization, repository, branch, or workflow without approved justification.
- Reject expired tokens, invalid timestamps, or tokens missing required claims.
- Do not allow production roles to be assumed from pull request workflows or unprotected refs.
- Separate trust relationships for staging, production, package publish, and signing when permissions or conditions differ.
- Review policies when renaming repositories, workflows, branches, reusable workflows, or changing subject claim configurations.

### Caution with wildcards and overly broad conditions

Patterns like `repo:org/*`, `ref:refs/heads/*`, or accepting any audience can let experimental repositories or unreviewed branches assume sensitive roles. A wildcard is occasionally needed for a large workload group, yet must have sufficiently strong other constraints, such as repository ID lists, workflow identities, and resource scopes. Evaluate conditions conjunctively: if one condition is broad, the remaining conditions must be tight enough to leave no unintended entry paths.

Do not use the `main` branch name as the sole proof for production. Protect the branch, control who has push/bypass permissions, verify workflows, and bind security gate outcomes to the commit SHA. A correctly named ref can still point to unacceptable content if ref governance is weak.

### Subject claims and environments

When a workflow requests a protected environment, the issuer may represent the environment in the subject or a dedicated claim. This helps bind the production role to the right environment. However, ensure the environment has configured required reviewers, branch/tag restrictions, and secret policies. A workflow self-declaring an environment name in inputs does not replace platform verification.

## 6. Mapping Roles Across CI/CD Stages

A pipeline often needs multiple roles. Do not grant a powerful role upfront and hope steps use only a fraction of its permissions. Instead, each job receives the exact identity and role needed during its execution.

| Stage | Identity/role | Role assumption conditions | Evidence to retain |
|---|---|---|---|
| Pull request validation | `source-reader` | Right repository and validation workflow; read-only token; isolated runner | Event, repository ID, head/base SHA, workflow identity, and check result. |
| Build/test | `source-reader` or workload needing no extra SCM permissions | Defined revision; trusted dependency sources per policy | Commit SHA, builder, dependencies, and run ID. |
| PR-creating bot | `source-pr-writer` | Reviewed bot workflow; repository/ref in allowlist | Created branch/PR, actor, commit, and used permissions. |
| Package publish | `package-publisher` | Release workflow, valid commit, gates passed, and verified artifact digest | Package/version/digest, provenance, signer, and publish identity. |
| Deploy staging | `deploy-staging` | Verified artifact; staging environment permitted | Digest, environment, workload identity, and deployment result. |
| Deploy production | `deploy-production` | Valid workflow/ref, production approval, provenance and security gates passed | Approver, claims, digest, deployment target, and result. |

A build job may not need federation if it only reads source with a CI-platform-issued token. If it needs cloud access to download private dependencies, create a read-only role scoped to the exact registry/package. Never use publish or deploy roles as credentials for downloading dependencies.

## 7. GitHub Actions Example with Separated Role Mappings

The example below illustrates how jobs receive separate OIDC permissions by task. Cloud-side trust policies must bind the corresponding repository, workflow, ref, and environment; this example does not replace IAM configuration on the target side.

```yaml
permissions: {}

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Run validation
        run: ./scripts/validate.sh

  publish:
    needs: [build, security_gate]
    if: ${{ github.ref == 'refs/heads/main' }}
    runs-on: ubuntu-latest
    permissions:
      id-token: write
    steps:
      - name: Request package publisher identity
        run: ./trusted-tools/federate-and-publish

  deploy_production:
    needs: [publish, verify_provenance]
    environment: production
    runs-on: ubuntu-latest
    permissions:
      id-token: write
    steps:
      - name: Request production deploy identity
        run: ./trusted-tools/federate-and-deploy
```

The `federate-and-publish` and `federate-and-deploy` tools are placeholders for tools managed by the organization. In real implementations, they must receive the right audience, verify artifact digests, and use corresponding role mappings. The `publish` and `deploy_production` jobs do not need `contents: write` or `packages: write` if they only call external services via federation. If the publisher needs to read artifacts, grant package/artifact read permissions via a separate mechanism.

`id-token: write` only permits a job to request OIDC tokens from the platform. It does not automatically grant cloud permissions. Cloud-side trust policies and role policies decide which tokens are accepted and which actions are permitted. The production deploy job also requires environment protection configured on the CI platform and independent approval conditions.

### Do not trust gate results self-declared by the same workflow

If role mapping depends on security gate status, obtain the result from checks/statuses or a policy engine with an authoritative source. Do not let the publish job produce an output `security_gate=passed` and treat that output as unforgeable proof. Gate outcomes should be bound to commit SHA and workflow identity, signed, or queried from an independently managed source per system design.

## 8. Preventing Privilege Escalation via Claims and Workflows

Attackers may seek ways to make an untrusted workflow assume a strong role by altering ref, workflow file, reusable workflow, event input, or how the platform builds claims. Common mistakes include:

- Checking only repository owner without checking specific repository.
- Accepting every workflow in a repository, including workflows modified by pull requests.
- Using wildcards for all branches or tags.
- Using the actor claim as the sole condition for publish/deploy roles.
- Granting production roles to subjects without distinguishing pull requests from pushes/releases.
- Trusting environment names or approval flags from job-generated payloads.
- Allowing a workflow permission to edit its own trust policy or role mapping.
- Using reusable workflows from mutable refs in jobs receiving secrets or high privileges.
- Failing to check who has permissions to bypass branch protection or alter approved workflows.

Mitigations:

1. Protect repositories containing shared workflows and mapping policies with independent reviews.
2. Pin critical reusable workflows and actions by full commit SHA.
3. Bind roles to specific workflow/ref/repository, not merely owner or branch name.
4. Separate pull request check workflows from privileged publish/deploy workflows.
5. Inspect actual subject claims for each event type; use different policies for PR, push, release, and dispatch.
6. Restrict permissions to modify environments, required reviewers, trust policies, and cloud IAM.
7. Alert when a new identity assumes a sensitive role or a role mapping is expanded.

## 9. Testing Role Mappings and Effective Permissions

Role mappings must be tested like security policies. A test confirming only that a valid workflow receives the role is insufficient; you must prove similar but unpermitted contexts are rejected.

### Positive and negative testing matrix

| Scenario | Expected result |
|---|---|
| Approved release workflow, right repository/ref/environment, and provenance passes | Receives corresponding publisher or deploy role per policy. |
| Test workflow from same repository requests publisher role | Denied due to workflow identity mismatch. |
| Pull request from fork requests production role | Denied; job holds only restricted check permissions. |
| Token has right issuer but wrong audience | Rejected by federation endpoint. |
| Token has right repository owner but different repository | Denied due to repository identity mismatch. |
| Ref is an unprotected branch or invalid tag | Does not receive release/production role. |
| Production environment has not received approval | Does not receive production deploy role. |
| Expired token or invalid signature | Rejected before role mapping. |
| Required claim is missing or has unrecognized value | Denied by default with reason recorded. |
| Deleted workflow/repository still has lingering trust rule | Drift detected; delete or narrow trust rule. |

### Verifying actual permissions after assuming a role

After federation succeeds, test permitted and unpermitted actions against test resources:

- Reader role can read needed repositories/packages but cannot write.
- Publisher role can write the exact namespace but cannot delete other packages or modify repositories.
- Staging deploy role can deploy to staging but cannot access production.
- Production deploy role can modify only assigned services/environments, not administer the entire account.
- Jobs not mapped to a role cannot request credentials by altering inputs or branch names.

Do not test by intentionally writing or deleting production data. Use sandboxes, test resources, and revocable credentials. Record request IDs, sanitized checked claims, assumed roles, policy decisions, and denial results.

## 10. Managing the Lifecycle of Role Mappings and Trust Relationships

Role mappings change when repositories are renamed, workflows move, branch policies change, new environments are created, or release responsibilities shift. If trust policies are not updated, they can retain permissions for old workloads or accidentally grant permissions to new workloads bearing the same name.

Management processes should include:

1. **Proposal:** document issuer, audience, claims, repository/workflow, role, resource scope, and justification.
2. **Assessment:** identify who can generate tokens satisfying conditions; check wildcards, inherited permissions, and escalation paths.
3. **Independent approval:** target service owner and security team review sensitive roles.
4. **Deployment:** update trust and role policies via IaC or reviewed procedures.
5. **Testing:** run positive/negative matrices in a test environment.
6. **Monitoring:** track role assumptions, claims, resource actions, denials, and policy changes.
7. **Periodic review:** confirm repositories/workflows still exist, owners remain valid, and permissions are still needed.
8. **Revocation:** delete unused mappings and trust relationships; inspect active credentials/sessions per provider capability.

When an old workflow is replaced, avoid letting both the old and new workflows assume the production role for an extended period. Run them in parallel only during a short, time-bound, logged transition window, then remove the old mapping and verify no further assumptions occur from the old subject.

## 11. Auditing and Monitoring Role Assumptions

Each time a workload assumes a role, sufficient evidence must exist to answer: which identity assumed the role, based on which claims, what the role allows, and which actions the workload performed.

Information to record:

- Verified issuer, audience, subject, and repository/workflow/ref/environment identifiers.
- Token ID or request ID if provided by the provider; do not log raw tokens.
- Assumed role, policy version, and resource scope.
- Session start/end times or credential lifetime.
- Actual actions on repositories, registries, signing services, or cloud resources.
- Allow/deny outcome, denial reason, and relevant policy conditions.
- Actor or workflow trigger, run ID, commit SHA, and approval reference.
- Changes to trust policies, role policies, environment protections, and mappings.

Send audits to a store independent of the repositories and accounts permitted to assume roles. Restrict log edit/delete permissions; synchronize clocks across CI, identity provider, and target services. Never log tokens, private keys, or secrets. For claims that may hold sensitive data, store only required fields or minimized versions per policy.

### Alerts to configure

- A new repository or workflow begins assuming a publish/deploy role.
- A production role is assumed from a ref, workflow, or environment outside the allowlist.
- Sudden spikes in role assumptions or assumptions coming from unusual runners/workflows.
- A trust policy is broadened with wildcards or changes audience/subject.
- A role is granted broader permissions than baseline.
- An old workflow continues assuming a role past the transition date.
- Multiple federation denials due to invalid claims, potentially signaling misconfiguration or privilege probing.

## 12. Common Mapping Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| One role shared across all workflows in the organization | Experimental workflows can obtain production permissions | Split roles by repository, workflow, and task. |
| Checking only issuer | Any workload from that issuer may be treated as valid | Check audience, subject, and required claims. |
| Audience wildcard | Tokens issued for another service can be accepted | Use exact audiences per target service. |
| Overly broad subject wildcard | Untrusted branches/forks/workflows can assume the role | Bind repository ID, workflow, ref, and environment. |
| Role has `*` permissions | Compromised tokens cause wide-ranging impact | Restrict actions and resources; split roles by task. |
| Using only branch name | Ref may be mutable or unprotected | Check branch policies, commit SHA, workflow, and approval. |
| Trusting job-created `approved=true` output | Untrusted code can self-declare gate passage | Obtain approvals/gates from independent sources bound to revision. |
| Not deleting old trust policies | Retired workflows or repositories still assume roles | Review mappings across lifecycle and revoke after transitions. |
| Not auditing role assumptions | Hard to determine who received credentials and what they did | Log role assumptions and actions at target services. |

## 13. Identity-to-Role Mapping Checklist

- [ ] Separated authentication, federation trust, claim validation, role mapping, and resource authorization.
- [ ] Issuer and audience are accurately defined; tokens undergo signature, lifetime, and mandatory claim verification.
- [ ] Subject/repository/workflow/ref/environment are bound according to role needs.
- [ ] Owner, actor, branch name, or environment string alone is never used as proof for sensitive permissions.
- [ ] Roles are designed by task, action, and resource scope; shared admin roles are avoided.
- [ ] Source read, source write, package publish, signing, and deploy permissions are separated.
- [ ] Production roles require protected workflows/refs/environments and approvals.
- [ ] PR/fork workflows cannot assume publish or production deploy roles.
- [ ] Policies lack overly broad wildcards; exceptions have justification, owner, and expiration.
- [ ] Claims used for security gates/provenance come from independent authoritative sources, not self-declared outputs.
- [ ] Positive and negative tests exist for each critical mapping.
- [ ] Actual permissions after assuming a role are verified on test resources.
- [ ] Trust policies, role mappings, and role policies are managed via review/audit.
- [ ] Stale mappings are revoked when repositories, workflows, refs, or tasks change.
- [ ] Audits store identity, necessary claims, role, resource, action, and outcome without storing raw tokens.

If an item fails, document the mapping, claims, role, resources, possible attack path, owner, and remediation. Prioritize mappings allowing publish, signing, or production deployment.

## Conclusion

Identity federation is secure only when tokens are verified for the right issuer and audience, claims accurately reflect repository/workflow/ref/environment, and identities map to least-privilege roles on required resources. Separate source-read, source-write, package-publish, signing, and deploy roles; test both allowed and denied cases; and review trust relationships whenever workflows or responsibilities change. When every role assumption and subsequent action is audited, the organization can prove which workload is permitted to do what and limit blast radius if a workflow is compromised.
