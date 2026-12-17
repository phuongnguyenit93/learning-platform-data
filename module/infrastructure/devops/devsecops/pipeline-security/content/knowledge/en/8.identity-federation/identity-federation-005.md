# Checking Branches, Tags, and Execution Context When Mapping Permissions

In the `DEVSECOPS_PIPELINE_SECURITY` module, identity federation allows CI/CD workflows to obtain short-lived credentials from clouds or external services without storing long-lived access keys in repositories. This mechanism is secure only when the target system verifies the exact workflow identity and maps that identity only to appropriate permissions.

An OIDC token can contain information about the organization, repository, branch or tag, workflow, event, environment, and run. This information helps the target system distinguish a build from a protected branch from a job running from a pull request or an unauthorized tag. If a trust policy checks only the repository or an overly broad `sub` string, multiple workflows in the same repository can assume the same role despite differing trust levels.

This lesson focuses on evaluating branches, tags, and execution context before mapping permissions. The goal is binding identity across multiple meaningful attributes, checking special execution paths, and ensuring permissions granted on the target system correspond to the right workflow, source revision, environment, and purpose.

## 1. Identity Federation in CI/CD Pipelines

With OIDC federation, a workflow requests the CI provider to issue a signed identity token. The job sends the token to the cloud identity provider or target service. The recipient verifies the signature, issuer, audience, and claims, then applies a trust policy to decide whether the token may be exchanged for a session or role.

```mermaid
sequenceDiagram
    participant W as CI workflow/job
    participant I as CI OIDC issuer
    participant C as Cloud identity provider
    participant R as Resource API
    W->>I: Request OIDC token
    I-->>W: Signed JWT with claims
    W->>C: Exchange token per audience/role
    C->>C: Check issuer, audience, subject, and policy
    alt Identity matches
        C-->>W: Short-lived session credential
        W->>R: Call API within role scope
        R-->>W: Permitted operation result
    else Identity does not match
        C-->>W: Deny credential issuance
    end
```

Components to distinguish:

- **Issuer (`iss`):** the system issuing the token. The recipient must trust the exact issuer and that issuer's signing keys.
- **Audience (`aud`):** the service or purpose for which the token is issued. Audience prevents a token meant for one service from being used on another.
- **Subject (`sub`):** the subject identifier per the issuer's convention. Subject may combine repository, ref, pull request, or environment depending on event and configuration.
- **Claims:** additional attributes such as repository, repository ID, owner, ref, ref type, event, workflow, and environment. Use only claims that the issuer actually emits and the recipient can verify.
- **Trust policy:** conditions determining which identities are permitted to exchange tokens for a role/session.
- **Role/session policy:** the permission set on resources after federation succeeds. Trust policy decides who receives permissions; role policy decides what the recipient can do.

Federation does not automatically make a workflow secure. If a job can execute untrusted code, suffers runner compromise, or receives overly broad permissions, it can still use a valid session to cause damage. Therefore, combine trust policies with least privilege, runner isolation, workflow review, artifact verification, and auditing.

## 2. Why Branches, Tags, and Context Must Be Checked

A repository can contain multiple execution flows with different trust levels:

- Pull requests from forks run code controlled by external contributors.
- Internal pull requests may still contain unreviewed code or come from a compromised account.
- Pushes to feature branches usually serve testing and should not hold production release permissions.
- Pushes to a protected default branch can be used to produce release candidates after required checks pass.
- Release tags can trigger publish/deploy but require controlling creators, immutability, and target commits.
- Manually triggered workflows may allow choosing a ref or inputs; the person clicking and the chosen ref must be verified.
- Scheduled workflows or called workflows may run in a different context than a regular push.

Checking only the repository is insufficient if the repository contains both test and deploy jobs. Checking only the branch name is also insufficient if tags or other events can trigger the workflow. Checking only the event is insufficient if the workflow can be reused by an untrusted caller.

A permission-granting decision should evaluate at least four dimensions:

1. **Code source:** repository, commit SHA, branch/tag, or pull request head/base.
2. **Trigger source:** event, actor, ref, and run conditions.
3. **Workflow identity:** approved workflow file, reusable workflow, job, or environment.
4. **Target usage:** audience, cloud account/project, role, namespace, or resource the job needs to access.

## 3. Reading and Evaluating Claims from OIDC Tokens

With GitHub Actions, an OIDC token may provide useful claims such as `repository`, `repository_id`, `repository_owner`, `repository_owner_id`, `ref`, `ref_type`, `sha`, `event_name`, `actor`, `actor_id`, `workflow`, `workflow_ref`, `workflow_sha`, `job_workflow_ref`, `job_workflow_sha`, `environment`, and `ref_protected`. The actual claim set can vary by event, workflow invocation method, subject configuration, and platform version.

Do not assume every claim is present in every token. Before writing a trust policy, capture a sample token in a safe test environment, inspect actual claim names and values, and check the issuer and cloud provider documentation. Do not print the full token to logs; a JWT can be used as a bearer credential until it expires.

| Claim/attribute | Meaning | Usage in policy |
|---|---|---|
| `iss` | Issuer issuing the token | Trust only the configured issuer; do not accept arbitrary issuers |
| `aud` | Token-receiving service | Require a dedicated audience for the role or service to access |
| `sub` | Subject per the issuer's format | Bind repository along with ref or environment per actual subject template |
| `repository` | owner/repository name | Use to restrict repository; consider stable IDs if supported by the provider |
| `repository_id` | Repository ID | Reduce risk of renames or repository transfers changing name semantics |
| `repository_owner_id` | Owner ID | Support stable organization/owner verification when display names change |
| `ref` | Run ref | Compare exact full ref, e.g., `refs/heads/main` or `refs/tags/v2.4.1` |
| `ref_type` | Ref type, typically branch or tag | Avoid confusing branches and tags with similar names |
| `sha` | Commit SHA of the run | Link the run to a defined source revision |
| `event_name` | Triggering event | Distinguish push, pull request, workflow dispatch, and other events |
| `workflow_ref` / `workflow_sha` | Workflow location and revision | Restrict to reviewed and pinned release workflows |
| `job_workflow_ref` | Reusable workflow executing the job, if any | Distinguish caller from central workflow with sensitive permissions |
| `environment` | Environment referenced by the job, if any | Restrict roles by environments with protection rules |
| `ref_protected` | Whether the ref has protection rules/rulesets per issuer | Auxiliary signal; does not replace specific ref checks and release policies |

Claims are trustworthy only when the token signature has been verified and claim values are bound in the trust policy. Do not use `actor` or `actor_id` alone to grant production permissions: the initiator's identity does not prove source, workflow, and artifact were controlled. Similarly, `sha` identifies a commit but does not itself prove the commit was reviewed or that the build produced the right artifact.

## 4. Understanding Subject Across Branches, Tags, Pull Requests, and Environments

`sub` format depends on the issuer and configuration. With GitHub Actions, default subjects typically take the following forms:

| Context | Common default subject form | Points to note |
|---|---|---|
| Branch push | `repo:ORG/REPO:ref:refs/heads/BRANCH` | Bind full branch ref; do not use broad prefixes |
| Tag push | `repo:ORG/REPO:ref:refs/tags/TAG` | Bind specific tag and control tag creation/movement capability |
| Pull request | `repo:ORG/REPO:pull_request` | Subject does not represent a protected release branch |
| Job with environment | `repo:ORG/REPO:environment:ENVIRONMENT` | Default subject emphasizes environment; does not inherently bind branch in this string alone |

The patterns above are common GitHub Actions formats, not a universal convention across all issuers. Subjects can be customized and some systems may change formats. Policies must be based on actual tokens and current configuration.

### Key point when using environments

When a job references an environment, GitHub Actions' default subject may contain the environment name instead of the ref. If a trust policy only checks `sub` like `...:environment:production`, the policy may identify the repository and environment without necessarily restricting allowed branches/tags. Check whether the cloud provider allows additional conditions on `ref`, `repository_id`, `workflow_ref`, or custom claims; if so, bind them in the trust policy.

If the provider supports only certain claims, design a custom subject or separate roles/environments in a way the provider can enforce. Do not assume an `if` expression in the workflow suffices to protect a cloud role: anyone editing the workflow can change the expression, whereas the cloud-side trust policy is the final decision layer.

### Do not confuse ref name with ref type

Branch `release/v2` and tag `release/v2` are two distinct refs. Compare exact `ref` and check `ref_type` if provided by the issuer. Do not use string conditions like `startsWith(ref, 'refs/tags/v')` as the sole condition for release permissions; it can accept unapproved tags or version-spoofed tags.

## 5. Mapping Permissions for Branches

Branches generally reflect source development and review state. Each branch group should have separate permissions.

| Branch group | Trust level | Appropriate permissions |
|---|---|---|
| Pull request/fork branches | Untrusted | Run lint/test in isolated runners; no secrets; read-only token |
| Feature branches | In development | Experimental build/test; write access to sandbox resources if needed |
| Release candidate branches | Reviewed per release process | Create candidate artifacts, provenance, and test packages; not automatically production-privileged |
| Protected default branch | Passed repository merge conditions | Trusted builds and can produce artifacts to promote after gates pass |
| Protected hotfix branches | Controlled emergency flow | Release permissions per dedicated policy, review, and enhanced auditing |

### Protecting branches at source control

Trust policies must accompany branch protection or rulesets:

- Require pull requests and independent reviews for default and release branches.
- Require mandatory status checks from security workflows; prevent contributors from forging statuses or bypassing checks.
- Restrict force-pushes, branch deletions, and ruleset bypasses; log permitted bypasses.
- Protect changes to workflows, build/deploy scripts, policies, dependency lockfiles, and runner configurations using CODEOWNERS or equivalent mechanisms.
- Review admin privileges because some admin accounts can bypass rules if policy permits.

### Mapping roles by branch

A build role may only read source and write artifacts to a candidate namespace. A staging deploy role may only access staging. A production role needs tighter conditions, such as repository ID, full ref, workflow identity, environment, and defined audience. Avoid using a single role for all branches and relying on scripts to select resources.

Trust policy logic example:

```yaml
trusted_workload:
  issuer: https://token.actions.githubusercontent.com
  audience: payments-release
  repository_id: "123456789"
  ref_type: branch
  ref: refs/heads/main
  event_name: push
  workflow_ref: company/payments-api/.github/workflows/release.yml@refs/heads/main
permissions:
  resources:
    - staging/payments-api
  actions:
    - publish-release-candidate
```

This is a neutral policy description, not AWS, Azure, Google Cloud, or GitHub syntax. Translate each condition to the claim keys and operators supported by the provider. `repository_id` and `workflow_ref` may be used only if the issuer emits those claims and the provider can evaluate them.

## 6. Mapping Permissions for Release Tags

Tags are often used to mark release versions. However, a tag name is just a label for a Git ref. If users can create, move, or delete tags arbitrarily, an attacker can trigger a release workflow on an unapproved commit.

### Controlling tags

- Use rulesets or tag protection to restrict who can create/delete release tags.
- Block force-updates or moving tags after release if supported by the platform.
- Define tag formats, such as `vMAJOR.MINOR.PATCH`, but do not treat regex as proof of trust.
- Check which commit a tag points to and whether that commit is in the history of a protected branch.
- If using annotated/signed tags, verify signatures against a trusted signer list and specific policy. Tag signatures do not replace tag creation permission checks or source revision checks.
- Correlate tag, commit SHA, artifact digest, provenance, and release records in audits.

### Checking ref and tag type

With GitHub Actions, a job triggered by a tag push usually has a ref shaped like `refs/tags/<name>` and `ref_type` equal to `tag`. Trust policies should compare the exact full ref or apply controlled versioning rules, while restricting repository, event, workflow, and audience. Do not use `github.ref_name` alone because it drops the distinction between `refs/heads/` and `refs/tags/`.

If a set of versioned tags must be allowed, define an exact grammar and check it at both source control and the release process. For example, the regex `^v[0-9]+\.[0-9]+\.[0-9]+$` only validates string shape; it does not prove the tag was created by an authorized person, points to an approved commit, or was not moved afterward.

### Separating tag creation permissions and deploy permissions

Release automation may be allowed to create tags after gates pass, but the tag-creation job does not necessarily need production deploy permissions. The deploy job should receive a separate identity, verify the tag/commit and artifact digest, and only then assume the role on the target environment. Separating these actions narrows the scope if one step is compromised.

## 7. Mapping Permissions by Event and Execution Context

Branches and tags do not describe the full context. The same ref can be run by different events; the same event can execute a workflow in different privilege contexts.

| Event/context | Characteristics | Identity handling guidance |
|---|---|---|
| `pull_request` from fork | Head source controlled externally | Do not grant publish/deploy roles; isolated runner, no secrets |
| Internal `pull_request` | Code is still unmerged and possibly unreviewed | Least privilege; grant only testing permissions if needed |
| `push` to feature branch | Source under development | Sandbox build/test role, no production |
| `push` to default branch | May have passed branch protection | Build/release candidate role subject to conditions and gates |
| Release tag `push` | Tag can trigger release workflow | Verify tag policy, commit, workflow, and provenance |
| `workflow_dispatch` | User can pick ref and inputs | Verify actor, actual ref, input allowlist, and approval |
| `schedule` | Runs automatically on schedule on workflow's default ref | Restrict workflow, ref, and audience; do not assume scheduled runs are inherently trusted |
| `workflow_call` | Workflow called by another workflow | Verify caller and reusable workflow identity; restrict secrets and permissions |
| `repository_dispatch` | Payload may be sent by an integration | Authenticate integration source, schema, and allowlist; do not trust self-declared actor in payload |
| `merge_group` | Runs checks for merge queue | Configure status checks and ref per platform semantics; do not grant release roles solely for this event |

### Pull requests and `pull_request_target`

`pull_request_target` runs in the context of the target repository and may have higher permissions/secrets than `pull_request`. If a workflow uses this event to respond to pull requests, never check out and execute scripts, actions, or dependencies supplied by the pull request in a privileged job. Pull request metadata remains untrusted data and must be passed safely.

### Workflow dispatch

Users can run workflows manually on a chosen ref. A user having permission to click the button does not prove that ref is permitted for release. Verify actor/identity, repository, full ref, environment, inputs, and approval. The cloud-side production role must reject tokens coming from refs or workflows outside the allowlist, even if the workflow has a flawed `if` condition.

### Reusable workflows

When workflow A calls reusable workflow B, determine which identity appears in the token: caller, running workflow, or reusable workflow. With GitHub Actions, `job_workflow_ref` and `job_workflow_sha` can help identify the reusable workflow in supported contexts. Inspect actual claims and bind the exact reviewed workflow; do not trust only the calling repository. Pin reusable workflows to commit SHAs or immutable refs and pass secrets explicitly.

## 8. Constraining Workflow Identity and Environment

One repository may contain testing workflows, provenance-generation workflows, and deployment workflows. If all three use the same role based solely on repository/ref, a lower-trust workflow can obtain the release workflow's privileges.

Also bind:

- Workflow path and workflow revision (`workflow_ref`, `workflow_sha`) if supported by issuer/provider.
- Reusable workflow identity (`job_workflow_ref`, `job_workflow_sha`) if a central workflow is the approved component.
- Specific environment, such as `staging` or `production`.
- Appropriate event, such as `push` or protected release tag.
- Specific ref or branch and protection status if claims are available.
- Dedicated audience per role type or service.

Environment protection must be configured on the CI platform, including allowed branches/tags, required reviewers, wait timers, or deployment rules where appropriate. Cloud trust policies must verify the environment claim if roles must be differentiated by environment. If the default subject switches to `environment:NAME`, ensure branch/ref is still bound in a claim the provider actually evaluates.

Do not set environment names from free-form input data. Use fixed values in the workflow and explicit mappings. A `production` string in an input must never automatically grant production privileges.

## 9. Designing Multi-Layer Trust Policies

A robust trust policy typically combines the following conditions:

1. Exact issuer, with signature and public key metadata verified per OIDC standards.
2. Dedicated audience for the target service/role.
3. Identified repository and owner; prefer stable IDs when supported by the provider.
4. Exact ref, including ref type and full ref; avoid unnecessary wildcards.
5. Permitted event and reviewed workflow identity.
6. Environment with protection rules when the role is bound to an environment.
7. Short token/session lifetime, narrow role scope, and resource policies restricting actions.

Pseudo-policy example for a production deploy role:

```yaml
federation:
  issuer: trusted-ci-issuer
  audience: payments-production-deploy
  subject:
    repository_id: "123456789"
    repository_owner_id: "987654321"
    ref_type: branch
    ref: refs/heads/main
    event_name: push
    workflow_ref: company/payments-api/.github/workflows/release.yml@refs/heads/main
    environment: production
session:
  duration: short-lived
  role: payments-production-deployer
permissions:
  resources:
    - production/payments-api
  actions:
    - deploy
    - read-deployment-status
```

The pseudo-policy above illustrates attributes to check. Do not copy verbatim into a specific provider. Verify which claims the provider supports in trust relationships, which can only be checked in the workflow, and which must be checked at the target API. If the provider supports only `aud` and `sub`, the subject must be configured strictly enough; do not assume every custom claim can be used as a condition.

### Avoiding broad wildcards

Conditions like `repo:company/*`, `refs/heads/*`, `refs/tags/v*`, or `environment:*` can grant roles to unintended repositories, branches, tags, or environments. If patterns are necessary, document the scope, constrain by owner/repository ID, and test lookalike strings to confirm there are no unintended paths.

### Separating roles by task

Typically maintain separate roles for:

- Build/test that do not need registry writes.
- Publishing artifacts to a specific namespace.
- Generating attestations/provenance for identified artifacts.
- Staging deployment.
- Production deployment.

Each role has its own audience, trust conditions, lifetime, and resource scope. Do not use a production role for convenience across every job in the repository.

## 10. Common Mistakes When Mapping Identities

| Configuration mistake | Risk | Remediation |
|---|---|---|
| Checking only repository | Any workflow in the repository can assume the same role | Bind ref, event, workflow, and environment |
| Checking only branch name | Confuses branch/tag or omits repository/event | Check full ref, ref type, repository ID, and event |
| Using overly broad branch wildcards | Experimental branches can assume release permissions | Allow only full refs or narrowly scoped patterns |
| Trusting environment subject without checking ref | Job in production environment from an unintended branch can match subject | Check ref claim separately or customize subject as supported by provider |
| Allowing any tag starting with `v` | Unapproved tags can request the release role | Tag protection, grammar, signer policy, commit, and provenance |
| Ignoring event | Pull request or manual dispatch can assume role from the same ref | Bind event and inspect token context |
| Trusting actor or labels | Metadata/actor does not prove source was approved | Use branch protection, approval records, and identity provider |
| Not binding reusable workflow | Caller can invoke a different workflow with sensitive privileges | Pin workflows, check workflow identity and caller |
| Using the same audience for every role | Tokens can be reused across services | Separate audiences and separate trust policies |
| Role has broad administrative privileges | Even valid tokens can cause large impact | Resource-level scope and minimal actions |
| Not inspecting actual tokens | Policy relies on absent claims or wrong formats | Capture test tokens, inspect claims, and verify with provider |

## 11. Testing Trust Policies Before Granting Real Permissions

Every policy needs tests for both allowed and denied cases. Use a sandbox account/project and non-sensitive roles before enabling production.

| Scenario | Expected result |
|---|---|
| Push from right repository, protected `main` branch, pinned release workflow | Can receive build/release role with right scope after gates pass |
| Push from feature branch | Does not receive production role |
| Pull request from fork | Does not receive publish/deploy role |
| Unmerged internal pull request | Receives only minimal testing permissions |
| Release tag matching format but created by unauthorized actor | Denied by tag protection and policy |
| Tag pointing to commit not in approved release history | Denied |
| Tag moved after release record creation | Digest/commit mismatch blocks release |
| Different workflow in the same repository requests production role | Denied if workflow identity does not match |
| Unpinned or unapproved reusable workflow | Denied |
| Job uses production environment but runs from unpermitted ref | Denied at trust policy or environment protection |
| Wrong audience | Identity provider rejects token exchange |
| Invalid issuer or signature | Token rejected |
| Repository renamed or owner transferred | Verify ID/owner ID and intentional policy handling |
| Manual dispatch on unpermitted ref | Does not receive release/production role |

### Testing procedure

1. Create a test workflow with read-only access to a sandbox resource.
2. Request tokens under each event/ref to evaluate; do not write JWTs to logs or artifacts.
3. Inspect `iss`, `aud`, `sub`, and required claims in a controlled environment.
4. Mutate one attribute at a time: repository, ref, event, workflow, environment, and audience.
5. Confirm valid tokens receive only the right role, while mismatched tokens are rejected.
6. Verify the role cannot read/write out-of-scope resources and sessions expire per config.
7. Record test results, policy version, and review date.

Do not test only that federation succeeds. Test what is denied. If a test with the wrong repository still assumes the role, the policy is overly broad even though legitimate workflows function normally.

## 12. Auditing and Incident Response for Federation

To trace a cloud action back to a pipeline, correlate logs across the issuer, identity provider, workflow, and target resources. Depending on the platform, store these fields:

- Repository ID, owner ID, repository name, and source revision.
- Event, ref, ref type, workflow identity, job/run ID, and attempt.
- Audience, subject, issuer, granted role/session, and expiration time.
- Initiator or authenticated actor, approval record, and environment.
- Artifact digest, provenance identity, deployment target, and operation outcome.
- Trust policy version or change record at the time of grant.

Do not store raw OIDC tokens as regular logs. If claims must be investigated, extract only necessary fields in a controlled environment and strip signatures/tokens after verification. Avoid logging secrets or session credentials.

When suspecting a broadened trust policy or misused token:

1. Revoke affected roles/sessions or disable federation relationships as supported by the provider.
2. Pause workflows or environments that can continue obtaining credentials.
3. Narrow the trust policy and inspect recent changes.
4. Query audit logs by repository, ref, workflow, audience, role, and time window.
5. Identify accessed resources, published artifacts, and deployed environments.
6. Revoke/rotate additional credentials if tokens were used to create long-lived secrets or keys.
7. Re-run negative tests before reopening releases.

Short-lived sessions reduce the window during which compromised credentials can be used, but do not eliminate the need for investigation. A session could have created resources, modified IAM configs, or published artifacts before expiring.

## 13. Permission Mapping Implementation Process

Follow this sequence:

1. **Inventory workloads:** list repositories, workflows, events, branches/tags, reusable workflows, environments, and target resources.
2. **Classify trust levels:** separate pull requests, development branches, protected branches, release tags, workflow dispatches, and production jobs.
3. **Collect sample tokens:** in a sandbox, verify actual claims per event/ref/environment; do not guess subject formats.
4. **Define roles and audiences:** create roles by task, resource, and environment; avoid organization-wide shared roles.
5. **Write trust policies:** bind issuer, audience, repository/owner, ref/type, event, workflow, and environment as supported by the provider.
6. **Configure source and environment protections:** branch rulesets, tag protection, CODEOWNERS, approvals, and runner isolation.
7. **Test allow/deny:** test wrong repository, ref, event, workflow, environment, and audience; also verify granted role permissions.
8. **Enable auditing and alerting:** record session, role, source revision, artifact digest, and deployment target.
9. **Review periodically:** check wildcards, ownership transfers, stale workflows, unused roles, policy drift, and expired exceptions.

Changes to branch naming, tag conventions, reusable workflows, environments, or claim customization can break federation or open unintended permissions. Review these changes like IAM changes and re-test trust policies before applying to production.

## 14. Checklist and Self-Assessment Questions

### Checklist before granting a role

- [ ] Issuer and token signatures are verified per trust configuration.
- [ ] Audience is restricted to a specific service or role.
- [ ] Repository and owner are identified; stable IDs are used if possible.
- [ ] Full ref and ref type are verified accurately.
- [ ] Permitted events are explicitly listed.
- [ ] Workflow/reusable workflow identity is bound when supported by the provider.
- [ ] Environment has appropriate protection rules and branch restrictions.
- [ ] Subject is verified in cases where jobs have environments.
- [ ] Tags have protection, creation/deletion rules, and links to approved commits.
- [ ] Role has permissions only on necessary resources and actions.
- [ ] Tokens/sessions are short-lived and auditable/revocable.
- [ ] Tests prove tokens with wrong repository/ref/event/audience are rejected.

### Self-assessment questions

1. Can two different workflows in the same repository assume the same cloud role? If yes, why is that acceptable?
2. How does the token's subject change when a job attaches a production environment?
3. Does the trust policy check branch/ref alongside environment, or does it look only at the environment name?
4. Can a syntactically valid tag created from an unreviewed commit receive the release role?
5. Can a pull request from a fork request an OIDC token that exchanges into a role with publish or deploy permissions?
6. Which claim identifies a reusable workflow, and is its version pinned?
7. If a repository is renamed or changes owner, could the policy accidentally trust a different repository?
8. Can you prove tokens with the wrong audience, event, ref, or workflow identity are rejected?
9. Do logs correlate cloud sessions with workflow runs, commits, artifact digests, and approvers?
10. If a policy is modified out-of-band, who detects it, who revokes sessions, and what is the recovery procedure?

Safe permission mapping requires proving the identity of the right workload in the right context, then restricting that workload's actions on specific resources. Branches, tags, and environments are important signals, but they hold value only when verified via signed claims, target-system policies, and corresponding source/release protection rules.
