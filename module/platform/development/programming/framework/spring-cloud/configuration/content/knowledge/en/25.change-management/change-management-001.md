# Configuration Key Ownership and Pull Request Review Process

In a system using Spring Cloud Config, a small change in a configuration file can affect multiple applications, multiple replicas, or an entire production environment. For example, editing `application.yml` can impact every client that inherits shared configuration; editing `orders-service-prod.yml` affects a narrower scope. Therefore, configuration needs **clear owners** and must be reviewed through a traceable process.

Configuration key ownership defines the team responsible for the meaning, impact scope, and lifecycle of a property. A pull request (PR) provides a place to propose, discuss, validate, and approve changes before merging into the branch that Config Server uses. Combining ownership with PR review helps prevent unaccountable changes, unintended overrides, and unverified configuration releases.

## 1. Why is configuration ownership needed?

In a centralized configuration repository, there are typically several types of properties:

- Shared platform properties such as default timeouts, logging, tracing, and internal endpoints.
- Application-specific properties such as payment endpoints, retry policies, or business limits.
- Environment-specific properties such as database hosts, broker clusters, feature flags, and resource limits.
- Security properties such as secret reference names, truststore paths, or authentication modes.

Without a defined owner, one team might change a key without understanding how other consumers use it. A change intended for a single service can override shared configuration, break precedence order, or prevent an environment from starting up.

Ownership establishes three concrete responsibilities:

1. **Explain meaning:** the owner knows what behavior the property controls, along with its units and valid values.
2. **Assess impact:** the owner knows which applications, profiles, environments, and resources depend on the property.
3. **Take responsibility for changes:** the owner reviews proposals, confirms the rollout plan, and supports rollback when needed.

The owner is not necessarily the only person allowed to edit the file. It is the team responsible for domain expertise and approval within the assigned scope.

## 2. Defining ownership scope

Permissions should be assigned by operationally meaningful scopes rather than handing the entire repository to a single team. A reference matrix:

| Configuration scope | Primary owner | Collaborating reviewers |
|---|---|---|
| Platform configuration in `application.yml` | Platform team | Security and affected application teams |
| `orders-service*.yml` | Orders team | Platform when changing infrastructure or shared standards |
| `payments-service*.yml` | Payments team | Security and Finance/Compliance if payment-related |
| Database, broker, service discovery | Infrastructure/SRE | Owners of applications using the resource |
| TLS, truststore, secret references, and authentication | Security team | Platform and application owners |
| Production profile | Application owner and production operator | Security/SRE based on risk level |

Roles can be distinguished as follows:

- **Property owner:** responsible for a key or group of keys, including description, valid values, and consumers.
- **File/context owner:** responsible for configuration documents for an application/profile.
- **Platform owner:** manages shared conventions, precedence order, backends, and compatibility.
- **Security owner:** reviews changes related to secrets, identity, TLS, and access permissions.
- **Release operator:** executes the release, refresh/restart, and verifies results in the target environment.

One person may hold multiple roles in a small team, but high-risk production decisions should have an independent reviewer to reduce errors from self-reviewing one's own changes.

## 3. Designing the repository for easy ownership enforcement

Git typically assigns ownership by file path, not by individual YAML keys. Therefore, how the repository is organized directly affects the ability to request the right review group.

Example structure:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── orders-service.yml
├── orders-service-prod.yml
├── payments-service.yml
├── payments-service-prod.yml
├── infrastructure/
│   ├── database.yml
│   └── messaging.yml
└── security/
    ├── tls.yml
    └── identity.yml
```

With this layout, the platform team can own shared files, each application team can own its own files, the infrastructure team can own the infrastructure group, and the security team can own security documents.

If multiple teams edit different keys within one large file, CODEOWNERS can only assign reviewers by file/path; it does not understand which team a YAML key belongs to. When independent ownership is needed, consider splitting files or splitting contexts so that responsibility boundaries align with review boundaries.

Do not split files too finely if doing so makes configuration hard to find, obscures precedence, or creates unnecessary contexts. You need to balance clear ownership, readability, and Config Server's configuration loading rules.

## 4. Using CODEOWNERS to require the right reviewers

Many Git platforms support a `CODEOWNERS` file to assign reviewers or teams by path. For example, on GitHub, the file can be placed at `.github/CODEOWNERS`:

```text
# Shared configuration managed by Platform
/application.yml                 @my-org/platform-config
/application-prod.yml            @my-org/platform-config

# Application-specific configuration
/orders-service*.yml             @my-org/orders-team
/payments-service*.yml            @my-org/payments-team

# Infrastructure and security
/infrastructure/                  @my-org/platform-sre
/security/                        @my-org/security-team
```

Organization and team names in the example should be replaced with actual teams in your Git hosting platform. CODEOWNERS syntax and file location may differ across GitHub, GitLab, Bitbucket, and self-managed platforms.

CODEOWNERS automatically suggests or requests reviews from owners by path, but it must be combined with branch protection/rulesets to require code owner approval before merging. Creating a CODEOWNERS file without enabling branch protection policies may not be enough to prevent merges without approval.

For shared configuration, the platform owner needs to review impact on application teams as well. For service-specific files, the application owner holds primary responsibility; changes involving TLS, secrets, or infrastructure endpoints still require additional specialist reviewers.

## 5. Key-level ownership when a file has multiple responsibilities

CODEOWNERS does not assign reviewers by individual key inside YAML. If a file contains multiple property groups:

```yaml
app:
  payment:
    timeout: 3s
    endpoint: https://payments.internal

logging:
  level:
    root: INFO

security:
  token-audience: orders-api
```

then the file owner typically receives a review request for the entire change, even if the PR only modifies `app.payment.timeout`. To make key-level ownership clearer, you can:

- Split property groups into separate files if Config Server can still load and combine them properly.
- Separate application-specific and shared configuration into different contexts.
- Maintain a documentation catalog of key owners, consumers, data types, valid values, and sensitivity levels.
- Use CI to inspect changes in sensitive paths/keys and require additional reviewers according to policy.

Example tabular ownership catalog in operational documentation:

| Key | Owner | Consumer | Classification | Change rule |
|---|---|---|---|---|
| `app.payment.timeout` | Payments team | Payment client | Runtime tuning | Verify units and latency |
| `spring.datasource.url` | Orders + DBA | DataSource at startup | Infrastructure | Requires rollout/restart |
| `server.port` | Platform/SRE | Embedded server | Startup-only | Check port and readiness |
| `security.oauth2.resourceserver.jwt.issuer-uri` | Security | JWT decoder | Security | Mandatory security review |

A catalog helps reviewers know who needs to be involved and which checks must run. If the catalog is stored in the same repository, assign an owner and review it as part of configuration changes.

## 6. Standard pull request workflow

A configuration PR can go through the following steps:

1. **Create a branch:** the author creates a branch from an approved baseline.
2. **Make edits:** modify only the necessary files/keys, keeping the diff small and clearly scoped.
3. **Describe impact:** state the affected application, profile, label, environment, consumers, and reason for the change.
4. **Automated checks:** run YAML/properties validation, schema or policy checks, secret scanning, and naming convention checks.
5. **Expert review:** CODEOWNERS or designated reviewers verify semantics, precedence, security, and rollback.
6. **Approval:** obtain the required number of approvals and required checks under branch protection.
7. **Merge:** merge into the branch/tag used by Config Server according to the release strategy.
8. **Release:** refresh or restart clients as appropriate for the property type.
9. **Verify:** check that Config Server returns the expected version/property source and that clients actually apply the new value.
10. **Record:** log the PR, commit, approvers, release timestamp, and outcome.

```mermaid
flowchart TD
    A[Create config branch] --> B[Edit files and describe impact]
    B --> C[Automated validation]
    C --> D{Checks pass?}
    D -->|No| B
    D -->|Yes| E[CODEOWNER and specialist review]
    E --> F{Approvals complete?}
    F -->|No| B
    F -->|Yes| G[Merge approved change]
    G --> H[Refresh or restart clients]
    H --> I[Verify runtime and record release]
```

## 7. Required content in a PR

A configuration PR should help reviewers answer: what is changing, why it is needed, who is affected, how to verify it, and how to roll back.

Recommended information:

- **Goal:** the operational issue or product requirement driving the change.
- **Scope:** affected applications, profiles, label/branch, and environments.
- **Changed keys:** list of properties added, modified, or removed.
- **Owner:** the team responsible for the property/file and required reviewers.
- **Impact:** consumers, dependencies, precedence, and whether the change requires refresh or restart.
- **Checks:** validations executed, test results, and relevant evidence.
- **Security:** whether secret references, identity, TLS, or access permissions change; confirmation that no plaintext is included in the diff.
- **Rollout:** release method, timing, and success verification criteria.
- **Rollback:** the commit/revision to revert to and rollback trigger conditions.

Example PR description:

```markdown
## Goal
Reduce payment API call timeout from 5s to 3s based on latency measurements.

## Scope
- Application: payments-service
- Profile: staging, prod
- Files: payments-service-staging.yml, payments-service-prod.yml

## Impact
- Only changes app.payment.timeout.
- Does not change endpoint or credentials.
- Refreshable if the consumer reads the property dynamically; verify the actual bean.

## Checks
- YAML validation: PASS
- Config contract check: PASS
- Staging smoke test: pending after merge

## Rollback
Revert this commit if timeout error rate or payment failures increase.
```

Do not include real secrets, tokens, passwords, or decrypted plaintext in PR descriptions, screenshots, comments, or CI artifacts.

## 8. Automated validation layers before review

CI helps catch syntax and convention errors before reviewers have to inspect them manually. A configuration pipeline may include:

| Check | Purpose |
|---|---|
| YAML/properties syntax | Detect indentation errors, quoting issues, duplicate keys, or invalid syntax. |
| Schema/contract validation | Verify data types, required keys, enums, and value bounds. |
| Naming/context validation | Check application/profile/file naming and paths used by Config Server. |
| Secret scanning | Detect accidentally committed tokens, passwords, private keys, or credentials. |
| Policy checks | Block risky changes such as broad wildcards, debug enabled in production, or disallowed endpoints. |
| Diff/impact report | List applications/profiles potentially affected by shared files and changed keys. |
| Config integration test | Start or query a test Config Server to verify the Environment response. |

For example, a pipeline can run YAML lint, a secret scanner, and custom validation scripts. CI should never print secret values or dump the entire Environment to logs. When encrypted configuration needs verification, validate markers/format and access permissions without outputting plaintext.

Automated checks do not replace expert review. A schema can confirm that `server.port` is an integer, but a reviewer still needs to recognize that changing a production port requires a rollout and routing/probe updates.

## 9. Reviewing precedence order and impact scope

Config Server can combine shared, application-specific, and profile-specific configuration. A PR must verify where the key is declared and which property source wins.

Example:

```text
application.yml
application-prod.yml
orders-service.yml
orders-service-prod.yml
```

If a PR changes `app.payment.timeout` in `application-prod.yml`, every application that uses that key in the `prod` profile may be affected. If it is changed in `orders-service-prod.yml`, the scope is narrower. However, a service-specific file can still be overridden by another source or a higher-priority property source; verify the Environment response.

Reviewers should ask:

1. Is this key in a shared context or a service-specific context?
2. Which applications/profiles inherit the value?
3. Does a key with the same name exist in another context or in the local environment?
4. Does the change alter precedence or introduce duplicate keys?
5. Does the deployed label/branch include this commit?
6. Which clients need a refresh, and which clients must restart?

For changes to `application.yml`, list the affected application groups and consider rolling out in batches. Do not rely solely on filenames to determine scope if the repository uses search paths or a composite backend.

## 10. Reviewing sensitive changes and secrets

A configuration PR needs additional review when changes involve:

- Database URLs, usernames, credential references, or access permissions.
- OAuth issuers, audiences, client identities, and authorization scopes.
- TLS certificates, truststores, hostnames, or cipher policies.
- Secret paths, Vault roles, Consul ACLs, or ZooKeeper ACLs.
- Internal endpoints, network routes, brokers, and service discovery.
- CORS, authentication, authorization, or security-impacting feature flags.

Never commit plaintext secrets. If using `{cipher}` in Spring Cloud Config, the review should verify that the ciphertext was created with the right key/keystore and that Config Server can decrypt it; do not ask reviewers to paste plaintext into the PR. If using Vault/a secret manager, only update the necessary reference/path and policy—do not put tokens or secret values into Git.

Secret scanning should run on both diffs and the full repository per policy. If a secret has already been committed, removing it in a later commit does not make the old credential safe again; you must revoke/rotate the secret and handle Git history according to the incident response process.

## 11. Branch protection and merge requirements

Branches containing production configuration should be protected. Common conditions include:

- Block direct pushes and force pushes on branches tracked by Config Server.
- Require PRs/MRs so every change has a diff and review history.
- Require CODEOWNER approval for protected paths.
- Require at least one independent reviewer; increase the count for high-risk changes.
- Require CI checks to pass before merging.
- Dismiss stale approvals when new commits are pushed, if supported by the platform.
- Restrict who can bypass rules and audit every bypass.
- Use signed commits/tags or release approvals if organizational policy requires it.

On GitHub, these rules are typically configured via branch protection rules or repository rulesets. GitLab and other platforms have equivalent mechanisms, though option names may differ. Verify that the branch actually read by Config Server is also the branch being protected.

## 12. Distinguishing merge from configuration release

Merging a PR updates the content on the branch, but clients may not have received the new configuration yet. Determine separately:

- Which branch, tag, or commit Config Server is reading.
- Whether the Git backend has fetched the new commit.
- Whether clients need a refresh, a Bus event, or a restart.
- Whether to roll out in batches to avoid all instances changing at once.
- How to confirm that all required clients are using the new revision.

For production, you can use immutable tags/release labels or a controlled release branch. Recording the commit SHA alongside the label provides more accurate traceability than simply noting "PR merged". If Config Server tracks a moving branch like `main`, record the actual commit returned by the server at release time.

Runtime changes can use refresh or Spring Cloud Bus if the beans support it. Startup-only changes such as `server.port`, bean creation conditions, or connection pool selection usually require a restart/rolling deployment. The PR must explicitly state the post-merge action.

## 13. Rollback and handling emergency changes

Configuration rollback must be prepared before merging. Common approaches:

- Revert the PR to create a reverse commit, preserving review history.
- Restore a known-good configuration revision/tag.
- Switch Config Server back to the previous label/commit if the process allows it.
- Trigger a refresh or restart so clients actually reload the rolled-back configuration.

Do not simply revert Git and assume clients automatically return to the old value. Verify that Config Server reads the rollback revision and that clients have fetched/applied it.

For emergency changes, review time may be shortened, but you must still record the approver, reason, scope, minimum checks, and post-incident review. If branch protection must be bypassed, audit the bypass and plan a follow-up PR/review after service recovery.

## 14. Audit and ownership lifecycle

Ownership must be updated as teams, services, or architectures evolve. A periodic process should:

1. Verify that file/property owners are still active and have backups.
2. Confirm that CODEOWNERS matches current teams.
3. Review service accounts and merge/bypass permissions.
4. Check for PRs merged without approvals or CI checks.
5. Review the property catalog, consumers, and sensitivity levels.
6. Remove permissions for individuals/workloads no longer responsible.
7. Record release commits, labels, approvers, and rollout results.

Audits should capture necessary metadata without storing plaintext secrets. For high-impact changes, store the PR link, commit SHA, refresh/restart timestamp, affected applications/profiles, and health check results.

## 15. Reviewer checklist

Before approving a configuration PR, reviewers can check:

- [ ] Goal and application/profile/label scope are clearly stated.
- [ ] File/property owners have reviewed the change.
- [ ] Security/infrastructure reviewers are included if the change falls within their scope.
- [ ] Diff contains only necessary keys; no unintended changes.
- [ ] YAML/properties are valid and schema/contract checks passed.
- [ ] No plaintext secrets, tokens, passwords, or private keys are present.
- [ ] New values have valid types, units, and bounds.
- [ ] Precedence and consumers using shared configuration have been evaluated.
- [ ] Refresh/restart impact is clearly documented.
- [ ] CI, secret scanning, and policy checks passed.
- [ ] Rollout, verification criteria, and rollback plan are prepared.
- [ ] Branch protection and approval policies are satisfied.

## 16. Summary

- Ownership defines the team responsible for the meaning, impact, and lifecycle of a configuration property/file.
- Git ownership is usually tied to paths; for key-level ownership, split files/contexts or maintain a dedicated catalog and policy checks.
- CODEOWNERS assigns reviewers by path; branch protection is needed to enforce approval before merging.
- PRs should describe the goal, application/profile/label, consumers, precedence, security, checks, rollout, and rollback.
- CI should validate syntax, schema, naming, secret scanning, policies, and Config Server responses without exposing secrets.
- Reviews must evaluate shared files, production profiles, labels, and sources that might override values.
- Merging does not mean clients have applied the configuration; refresh/Bus or restart is required depending on the property type.
- Branch protection, auditing, and periodic ownership reviews keep configuration changes accountable and traceable.
