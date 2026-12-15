# Source repository

## Learning objectives

After this lesson, you can:

- Identify the components of a source repository and the entry points in a source code management system.
- Map repository hosting, Git endpoints, branches, tags, forks, mirrors, submodules, LFS, and integrations.
- Assess risks from visibility, membership, tokens, SSH keys, deploy keys, service accounts, and administrative permissions.
- Design protections for branches, tags, pull requests/merge requests, and review workflows.
- Identify secrets, sensitive data, and malicious code that may exist in Git history, objects, releases, or forks.
- Control webhooks, Git applications, OAuth integrations, bots, packages, and artifacts linked to a repository.
- Protect the integrity of commits, tags, releases, and source provenance.
- Monitor access, permission changes, force pushes, secret exposure, and anomalous activity.
- Test source repositories within an approved scope using read-only methods and verifiable evidence.

## 1. What is a source repository?

A **source repository** is a place for storing, versioning, and collaborating on source code and software-related resources. A repository may reside on a cloud platform such as GitHub, GitLab, Bitbucket, or Azure Repos, or on a self-managed Git server.

A repository typically contains:
- Source code, scripts, configurations, and build files.
- Git history including commits, trees, blobs, tags, and refs.
- Branches used for development and release.
- Pull requests or merge requests along with review discussions.
- Build, test, lint, and deployment configuration files.
- Dependency manifests, lockfiles, and package metadata.
- Documentation, issues, release notes, and attachments.
- CODEOWNERS, policies, and repository configurations.
- Git submodules, Git LFS pointers, and linked content.
- CI/CD workflows or integration configurations with other systems.

A repository is not just the directory containing current files. Git history, forks, mirrors, caches, local clones, and artifacts generated from the repository can also contain sensitive data or malicious code.

## 2. Why is a source repository part of the attack surface?

The source repository is the root of trust in the software development process. Anyone with permission to modify source code or alter the review process can affect the software that is built and released.

Risk does not come only from reading source code. A principal with write access can:
- Modify application logic or inject malicious code.
- Modify dependencies, lockfiles, or build scripts.
- Modify workflows to exfiltrate secrets or alter artifacts.
- Alter branch protection or CODEOWNERS.
- Delete or rewrite history to conceal activity.
- Modify tags or releases to point to different commits.
- Add webhooks, apps, or deploy keys with overly broad permissions.
- Introduce sensitive data into commits, issues, releases, or packages.
- Create paths from untrusted forks or submodules into the main repository.

### 2.1. Assets to inventory

- Repositories and the projects/groups/organizations containing them.
- Git HTTPS/SSH endpoints and APIs.
- Branches, tags, releases, and protected refs.
- Users, teams, bots, service accounts, and external collaborators.
- SSH keys, personal access tokens, app tokens, and deploy keys.
- Pull requests/merge requests and approval rules.
- CODEOWNERS, branch rules, and repository rulesets.
- Managed forks, mirrors, archives, and clones.
- Submodules, Git LFS, and dependency sources.
- Webhooks, Git Apps, OAuth apps, and integrations.
- Package registries, release assets, and build artifacts.
- CI workflows, runner permissions, and deployment environments.
- Secret scanning, audit logs, and backups.

### 2.2. Minimum inventory

| Field | Content |
|---|---|
| Repository ID | Stable identifier of the repository |
| Name/URL | Name and canonical URL |
| Platform | Git hosting or self-hosted server |
| Owner | Organization, group, project, and responsible team |
| Visibility | Private, internal, or public |
| Purpose/classification | Purpose and sensitivity level |
| Default branch | Default branch |
| Protected refs | Branches/tags with protection rules |
| Members | Users, teams, bots, and external collaborators |
| Write/admin access | Principals with write or administrative permissions |
| Authentication | SSO, MFA, SSH, tokens, and app identities |
| Integrations | Webhooks, apps, bots, and CI connections |
| Forks/mirrors | Forks, mirrors, and managed copies |
| Secrets policy | Scanning, push protection, and rotation |
| Integrity | Commit/tag signing and release provenance |
| Audit/backup | Logs, retention, and recoverability |
| Review | Owner, evidence, exceptions, and review date |

The inventory needs to link repositories with the applications, owners, deployment pipelines, package registries, and production services that use that source.

## 3. Architecture and trust boundaries

A typical source flow starts from a developer workstation, goes through Git hosting and review, and is then checked out, built, tested, and packaged into artifacts by the CI system.

~~~mermaid
flowchart LR
    A[Developer workstation] --> B[SSH / HTTPS identity]
    B --> C[Git hosting and repository]
    C --> D[Branch and tag policy]
    D --> E[Pull request review]
    E --> F[Protected merge]
    F --> G[CI checkout and build]
    G --> H[Artifact / package registry]
    H --> I[Release and deployment]
    C --> J[Webhooks / Git Apps]
    C --> K[Forks / mirrors / LFS]
    C --> L[Audit and backup]
~~~

The diagram is a conceptual model. Some organizations use self-hosted Git, multi-region mirrors, merge queues, or dedicated build services. It is necessary to determine what the source of truth is and where permissions exist to modify source or releases.

### 3.1. Trust boundaries

- Developer workstations and credentials stored on machines.
- Git hosting UI, API, SSH, and HTTPS endpoints.
- Main repositories and protected branches/tags.
- Forks of employees, partners, or public contributors.
- Pull requests from untrusted branches or repositories.
- Bots, apps, webhooks, and integrations.
- CI runners, build services, and deployment environments.
- Package registries and artifact stores.
- Mirrors, backups, clones, and Git LFS storage.
- Organization identity providers and audit systems.

### 3.2. Mapping questions

- Which repository is the source of truth?
- Who has read, write, merge, and admin permissions?
- Which branches or tags can release to production?
- Are there public forks or external mirrors?
- Which workflows do pull requests from forks execute?
- Which apps or bots have access to the repository?
- Under what context can workflows read secrets?
- Where are submodules and dependencies fetched from?
- Are release artifacts linked to specific commits?
- Where are audit logs stored, and who can delete them?

## 4. Repository hosting and visibility

Visibility determines who can discover or access a repository. Naming and semantics differ across platforms.

Common levels:
- **Private:** only authorized principals can access.
- **Internal:** users belonging to the enterprise or organization can access according to policy.
- **Public:** anyone can view public content.

### 4.1. Public repositories

A public repository may be intentional for open source, SDKs, or documentation. Current content and the entire history must be reviewed before making a repository public.

Risks:
- Secrets or internal data become public.
- Internal hostnames, topology, and endpoints are exposed.
- Configuration files or samples contain real data.
- Issues, discussions, release assets, or packages expose non-source information.
- Untrusted contributors submit pull requests with malicious content.

### 4.2. Private does not mean safe

A private repository can still be exposed through:
- Stolen tokens or SSH keys.
- External collaborators who no longer need access.
- Installed apps with overly broad permissions.
- Private forks retained after an employee leaves the organization.
- Mirrors or backups lacking equivalent access controls.
- Downloaded archives, clones, or artifacts stored elsewhere.

### 4.3. Internal visibility

Internal repositories can be useful for sharing within an enterprise, but every employee should not be granted read access by default. Classify source code by sensitivity, intellectual property, and the likelihood of containing secrets.

### 4.4. Changing visibility

Changing a repository from private to public is a high-impact change. Before changing:
- Scan current files and the entire history.
- Check issues, discussions, releases, packages, and attachments.
- Confirm the license, owner, and publication authorization.
- Review related forks, mirrors, and artifacts.
- Obtain approval and record audit logs.
- Re-verify after the change.

## 5. Identity and repository access permissions

Repository access must be granted based on actual roles and duties. Role names vary by platform, but typically include read, triage, write, maintain, and admin permission groups.

### 5.1. Human identities

Each developer and operator uses an individual identity tied to the organization's identity provider. Avoid shared accounts because actions cannot be reliably traced.

### 5.2. Teams and groups

Prefer granting permissions through teams/groups with owners and lifecycle processes. Review membership when changing teams, changing projects, or offboarding.

### 5.3. External collaborators

Partners, contractors, and external contributors require:
- An internal owner.
- Specific repositories and permissions.
- Access expiration or a review schedule.
- MFA/SSO according to policy.
- A revocation process when contracts end.

### 5.4. Bots and machine identities

Bots, service accounts, and automation require dedicated identities, clear purposes, and rotatable credentials. Do not use a developer's personal account for long-term automation.

### 5.5. Admin permissions

Admins can change visibility, members, branch rules, webhooks, apps, secrets, and repository settings. Limit the number of admins, use privileged access workflows, and audit changes.

### 5.6. Least privilege

Separate permissions:
- Read source.
- Push branches.
- Approve reviews.
- Merge protected branches.
- Create/release tags.
- Manage webhooks/apps.
- Manage secrets and environments.
- Change repository settings.
- Delete or transfer repositories.

Do not grant admin permissions just because a user needs to merge code or view CI status.

## 6. Authentication: SSO, MFA, SSH, and HTTPS

Git hosting platforms typically support multiple authentication methods.

### 6.1. SSO and MFA

Use SSO through an identity provider and require MFA per policy. For enterprise environments, synchronize provisioning/deprovisioning and control sessions. Verify that local accounts or account recovery paths cannot bypass SSO.

### 6.2. SSH keys

SSH keys allow developers or automation to authenticate Git operations. Requirements:
- Use separate keys per device or workload.
- Prefer organization-approved key algorithms and key lengths.
- Protect private keys with an OS keystore or hardware-backed keys where appropriate.
- Do not share private keys.
- Revoke keys when devices are lost or roles change.
- Monitor unused keys and keys without clear owners.

### 6.3. HTTPS tokens

Personal access tokens (PATs), OAuth tokens, or app tokens can grant access over HTTPS/API. Limit scope, repository selection, expiry, and owner. Prefer short-lived tokens or app-issued tokens when supported by the platform.

### 6.4. Credential helpers

Credential helpers can store tokens in the OS keychain or secret store. Avoid storing plaintext tokens in configuration files, scripts, terminal history, or logs.

### 6.5. SSH agent forwarding

Agent forwarding is convenient for accessing multiple hosts, but it can allow intermediate hosts to use the agent during the connection. Enable it only when needed, trust the intermediate host, and limit the session.

### 6.6. Token rotation and revocation

When a token is suspected of exposure:
- Revoke the token.
- Identify the repositories and API scopes.
- Check audit logs and operation history.
- Rotate downstream secrets if the token accessed them.
- Create a new token with a narrow scope and clear expiry.
- Verify that automation is no longer using the old token.

## 7. Personal access tokens, deploy keys, and app permissions

### 7.1. Personal access tokens

PATs are tied to a user and can inherit the user's permissions within the granted scope. Broad or long-lived tokens increase the blast radius upon exposure.

Use fine-grained tokens if supported by the platform; restrict repositories, permissions, and expiry. Do not store PATs in source code or workflow files.

### 7.2. Deploy keys

Deploy keys are typically tied to a single repository and used to clone or push from automation. Check:
- Whether it is read-only or read/write.
- Which repository it is attached to.
- Owner and purpose.
- Where the private key is stored.
- Whether it can be rotated and revoked.
- Whether the key is shared across multiple projects.

Do not grant write access if a job only needs to check out source code.

### 7.3. Git Apps and OAuth Apps

Apps can be installed at the organization or repository level and request read/write permissions. Review requested permissions, installed repositories, webhook subscriptions, token expiry, and app owners.

Remove apps that no longer have an owner or use case. Verify effective permissions after changes.

### 7.4. Machine users

If a platform requires machine users, use dedicated identities with clear owners, MFA/SSO where possible, and credential rotation. Do not give a machine account organization-wide admin permissions if it only needs a single repository.

### 7.5. Permission reviews

Review permissions periodically and after events:
- An employee leaves the organization.
- Team or project changes.
- A partner contract ends.
- An app or bot is replaced.
- A token becomes inactive.
- A repository changes owner or visibility.

## 8. Branches, tags, and protected refs

Branches and tags are references to commits. A branch or tag can determine which source is built and released.

### 8.1. Default branch

Protect the default branch with reviews, status checks, and restrictions on force pushes/deletions. Disallow direct pushes if the process requires pull requests.

### 8.2. Protected branches and rulesets

Common rules:
- Require pull requests/merge requests.
- Require approvals from qualified reviewers.
- Require status checks.
- Dismiss stale approvals when code changes.
- Require review from CODEOWNERS.
- Require signed commits if required by policy.
- Block force pushes and branch deletions.
- Restrict who can push or merge.
- Require linear history or merge queues where appropriate.

Verify that rules actually apply to critical branches and check which principals can bypass them.

### 8.3. Tag protection

Release tags can be used to build production artifacts. Protect tag patterns, restrict creating/deleting/moving tags, and record the release source commit.

### 8.4. Force pushes

Force pushes can rewrite branch history, lose review trails, or alter approved source code. Allow exceptions only with an owner, justification, and audit trail.

### 8.5. Branch deletion

Do not delete release branches or branches used as evidence before confirming retention and traceability. Feature branches can be cleaned up after merging according to policy.

### 8.6. Bypass lists

Admins or bots may be able to bypass branch rules depending on the platform. Bypasses must be strictly limited, audited, and reviewed. Rules are meaningless if too many principals can bypass them.

## 9. Pull requests, merge requests, and code review

Pull requests/merge requests are the boundary for bringing changes from contributors into the main repository.

Risks:
- Reviewers approve, but code changes afterward.
- Self-approval or non-independent reviewers.
- CODEOWNERS missing critical paths.
- Bots auto-approve or merge outside policy.
- Pull requests from forks trigger high-privilege workflows.
- Large diffs, binaries, or generated files conceal changes.
- Reviews miss dependency or workflow modifications.

### 9.1. Independent review

Require reviewers appropriate for the code area. Separate authors from approvers for sensitive changes. For privileged permissions, deployment, authentication, or cryptography, require specialized owners.

### 9.2. Stale approvals

When new commits are pushed after approval, previous approvals may no longer represent the final code. Configure stale approval dismissal or require re-approval.

### 9.3. CODEOWNERS

CODEOWNERS defines owners by path to support reviews. Protect the CODEOWNERS file itself and check rule matching order per platform behavior. Do not allow contributors to remove owners from sensitive paths without independent review.

Example CODEOWNERS content:

~~~text
# Example ownership rules
* @platform-maintainers
/security/ @security-team
/.github/ @developer-platform
/deploy/ @release-engineering
~~~

Team names in the example are illustrative only. Use syntax and team slugs compatible with the actual Git hosting platform.

### 9.4. Status checks

Status checks must be bound to specific commits and trusted sources. Check the check name, provider, branch context, and how skipped or non-running checks are handled.

### 9.5. Reviewing workflows and generated code

Review workflow files, dependency manifests, lockfiles, build scripts, Dockerfiles, Terraform, policies, and generated code. These files can alter pipeline permissions or behavior without changing business code.

## 10. Git object model and source history

Git stores data as objects:
- **Blob:** file content.
- **Tree:** directory structure and references to blobs/trees.
- **Commit:** tree snapshot along with metadata and parent commits.
- **Tag:** reference that can contain metadata or a signature.
- **Ref:** a name pointing to a commit, such as a branch or tag.

Git history is not an absolutely immutable backup. Branches can be force-pushed, tags can be moved, and unreferenced objects can be cleaned up by garbage collection.

### 10.1. Secrets in history

Deleting a secret file from the current branch does not remove blobs from older commits. Secrets may still reside in:
- Old commits.
- Other branches or tags.
- Reflogs or dangling objects.
- Forks and mirrors.
- Local clones.
- Pull request diffs or caches.
- CI logs and artifacts.

If a secret has been committed, it must be treated as potentially compromised: revoke/rotate first, then remediate history and copies per incident procedures.

### 10.2. History rewrites

Rebase, filter-repo, or force push can remove content from referenced history, but cannot guarantee removal of all external copies. Identify forks, clones, caches, backups, artifacts, and retention.

### 10.3. Commit metadata

Commit author, committer, email, timestamp, and message can disclose personal information or internal structure. Check email policies, internal names, and data that should not be public.

### 10.4. Dangling objects

Git objects may no longer be referenced by branches or tags while still existing in the object database. History investigations require understanding the object lifecycle and not assuming unreferenced objects are deleted.

## 11. Secret scanning and data protection in source

Secrets frequently appear because developers accidentally commit configuration files or logs. Examples:
- API keys, cloud access keys, and PATs.
- Private keys and certificate private material.
- Database passwords and connection strings.
- Signing keys and deployment credentials.
- OAuth client secrets, webhook secrets, and tokens.
- Test data containing personal information.
- Backups, dumps, logs, or export files.

### 11.1. Prevention

- Use secret managers and environment injection.
- Provide sample configs without real credentials.
- Use `.gitignore` for local files.
- Enable secret scanning and push protection where available.
- Add pre-commit or pre-push checks as a supporting layer.
- Review new files, binaries, and generated output.
- Use separate credentials for development and production.

### 11.2. `.gitignore` is not a data removal control

`.gitignore` only affects untracked files or files handled in an appropriate state. It does not automatically remove already-committed files from history. Verify whether a file is currently tracked by Git.

### 11.3. Secret scanning

Scan the working tree, commit history, branches, tags, and related content as supported by the tool. Configure output redaction so the scanner does not print full secrets into CI logs.

### 11.4. Push protection

Push protection can block certain recognized secrets before they enter the repository. Exceptions require approval, justification, and auditing; do not create broad allowlists to bypass checks.

### 11.5. Responding to secret detection

1. Identify the secret type, owner, and target system.
2. Revoke or rotate the secret immediately based on risk severity.
3. Identify the commits, branches, tags, forks, and exposure window.
4. Check audit logs and credential usage.
5. Remediate history and copies per procedure.
6. Rotate downstream credentials if needed.
7. Add scanning, push protection, and training.

Do not simply delete the secret line or rewrite history and consider the incident closed.

## 12. Configuration files, build scripts, and developer tooling

Source repositories often contain files that can alter how code is built or executed.

Locations to review:
- Dockerfiles and container build contexts.
- Makefiles, shell scripts, and build wrappers.
- Maven/Gradle/npm/pnpm/yarn configurations.
- GitHub Actions, GitLab CI, or pipeline definitions.
- Terraform, Helm charts, and Kubernetes manifests.
- `.gitconfig`, `.gitattributes`, and `.gitmodules`.
- Editor configs, devcontainers, and task runners.
- Package manager hooks and lifecycle scripts.
- Test fixtures, migrations, and database seeds.

### 12.1. Build scripts

Build scripts can execute commands on developer workstations or CI runners. Review commands, downloaded tools, plugins, shell expansions, network fetches, and permissions.

### 12.2. Package lifecycle scripts

Some package managers run scripts during install/build. Modified dependencies or scripts can execute code in environments holding credentials. Pin dependencies and review high-privilege scripts.

### 12.3. Developer environments

Devcontainers, IDE tasks, plugin manifests, or bootstrap scripts can execute commands automatically. Do not run configurations from untrusted repositories on machines holding production credentials.

### 12.4. Git hooks

Client-side Git hooks are generally not transferred via normal clones, but templates, `core.hooksPath`, or tooling can install hooks. Self-hosted servers may have server-side hooks. Review hook sources and do not run untrusted scripts.

## 13. Forks, mirrors, and clones

Forks and mirrors create additional copies of source code, sometimes outside the control of the original repository owner.

### 13.1. Forks

Forks may belong to another user, organization, or namespace. Risks include:
- Private source copied to a location with weaker policies.
- Forks persisting after a user leaves the organization.
- Pull requests from forks containing untrusted code or workflows.
- Secrets added to forks and left unscanned.
- Forks syncing slowly, containing outdated code or dependencies.

### 13.2. Mirrors

Mirrors serve availability, migration, or CI needs. Protect synchronization credentials, destination permissions, sync direction, and update schedules. Avoid mirrors having write-back permissions to the source of truth outside the standard process.

### 13.3. Local clones

Clones can contain the entire Git history and objects. Developer machines require disk encryption, screen locks, endpoint protection, and wipe procedures when devices are decommissioned or lost.

### 13.4. Archives and bundles

Git archives, bundles, and source zips can contain source or metadata needing protection. Control storage locations, retention periods, and sharing permissions.

### 13.5. Deleting repositories and forks

Deleting the original repository does not guarantee deletion of all forks, clones, packages, artifacts, or caches. Offboarding and data lifecycle processes are needed for every copy.

## 14. Git submodules and external source references

Submodules allow a repository to reference another repository at a specific commit. The `.gitmodules` file contains URLs and paths.

Risks:
- Submodule URLs point to repositories no longer under control.
- Contributors change URLs to malicious sources.
- Parent repository credentials are used for submodules.
- CI automatically checks out submodules over untrusted networks.
- Submodules point to unreviewed or non-existent commits.
- Recursive submodules expand the dependency graph.

Controls:
- Allowlist source hosts and repositories.
- Review `.gitmodules` changes.
- Pin specific commits and verify ownership.
- Restrict credentials used during checkout.
- Do not automatically grant broad tokens to external submodules.
- Inspect recursive submodules and dependency provenance.

## 15. Git LFS and large files

Git Large File Storage (LFS) stores pointers in the Git repository and file content in an LFS server or object storage.

Risks:
- Large binary files are not scanned like text source.
- LFS endpoints have different access policies than the Git host.
- LFS credentials are exposed or shared.
- Old files persist after pointers are deleted.
- Artifacts contain sensitive models, datasets, certificates, or dumps.
- Clones can download large files causing resource exhaustion.

Requirements:
- Control LFS endpoints and authentication.
- Scan files by type and classification.
- Enforce size limits, quotas, and retention.
- Review pointer files alongside actual objects.
- Protect LFS storage and backups.
- Verify data deletion per policy, not just pointer deletion.

## 16. Webhooks and repository integrations

Webhooks send repository events to external services. Git Apps or OAuth integrations can read, write, or manage repositories via APIs.

Risks:
- Webhook URLs point to endpoints without active owners.
- Weak or unverified webhook secrets.
- Forged or replayed events.
- Apps having broader permissions than the use case requires.
- Integration tokens not rotated.
- Webhook payloads containing sensitive source metadata or branch names.
- Webhook receiver endpoints vulnerable to SSRF or injection.
- Bots having permissions to merge or alter branch rules.

### 16.1. Protecting webhooks

- Use HTTPS.
- Verify signatures/HMACs using platform mechanisms.
- Use dedicated, sufficiently strong, rotatable secrets.
- Validate timestamps/event IDs and prevent replays if supported.
- Authenticate the source using trusted platform mechanisms.
- Subscribe only to necessary events.
- Restrict egress and destinations.
- Do not trust payloads before verifying the signature.

### 16.2. App permissions

Review app installations, repository selection, requested permissions, token lifecycles, and webhook subscriptions. Prefer read-only permissions when an integration does not need write access.

### 16.3. OAuth integrations

Restrict scopes, redirect URIs, and token lifetimes. Review refresh tokens, consent, app owners, and revocation processes.

### 16.4. Bots and automation

Bots can create PRs, label, comment, or merge. Limit permissions, restrict branches, and control event sources that trigger bots. Do not allow bots to execute commands from untrusted comments with high privileges.

## 17. Package registries, release assets, and linked artifacts

Repositories can link to package registries or release assets. Source and artifacts require bidirectional traceability.

Items to verify:
- Who has permission to publish packages.
- Package names/namespaces and ownership.
- Whether tags/versions can be overwritten.
- Whether release assets have hashes and provenance.
- Whether public/private package visibility matches classification.
- Whether dependency registry mirrors have trust policies.
- Whether artifacts contain secrets, debug symbols, or source maps.
- Whether repository deletion affects package lifecycles.

### 17.1. Package namespaces

Reclaiming a package name or namespace after deleting or renaming a repository can create dependency confusion or package substitution risks. Control namespace ownership and decommissioning procedures.

### 17.2. Immutable releases

For production releases, store the commit SHA, tag, artifact digest, and build provenance. Do not rely solely on mutable tags.

### 17.3. Artifact retention

Artifacts can contain source maps, binaries, debug files, build logs, or test data. Apply classification, access control, retention, and deletion policies.

## 18. Commit signing, tag signing, and source integrity

Signatures help verify that commit/tag content was signed by the corresponding key or identity. A signature does not prove the code is safe or that the signer is authorized to approve changes.

### 18.1. Signed commits

GPG, SSH signing, or platform-supported mechanisms may be used. Verify:
- Keys belong to the rightful developer or automation identity.
- Keys are protected and have a lifecycle.
- Signing policies are enforced on protected branches if required.
- Revocation and rotation are handled.
- Bot signing keys are not shared.

### 18.2. Signed tags

Release tags can be signed to verify release references. Protect tag creation permissions and verify signatures before building/deploying.

### 18.3. A verified badge is not an approval

A verified signature only verifies the key/identity relationship according to trust configuration. Independent review, status checks, and separate release approvals are still required.

### 18.4. Source provenance

Store metadata linking:
- Repository canonical URL.
- Commit SHA.
- Tag and signature.
- Builder identity.
- Build workflow/version.
- Dependencies/materials.
- Artifact digest.
- Attestation/provenance.

## 19. CI workflows and source trust boundaries

CI workflows are typically stored in the same repository. Modifying a workflow can change the permissions code receives during the build process.

Risks:
- Pull requests from forks trigger workflows.
- Workflows use tokens with broad write permissions.
- Secrets are provided to jobs that do not need them.
- Actions/plugins are referenced by mutable tags.
- Scripts download tools from unverified URLs.
- Workflows can modify branches, releases, or packages.
- Self-hosted runners retain credentials after jobs.
- Caches or artifacts are shared across different trust domains.

### 19.1. Fork pull requests

Do not grant production secrets or write tokens to untrusted code from forks. Separate validation jobs that do not need secrets from deployment/release jobs. Review differences between trigger events per platform.

### 19.2. Workflow permissions

Grant minimal token permissions per job. Read-only checkouts should be the default when write access is unnecessary. Separate permissions for package publishing, releasing, and deployment.

### 19.3. Pinning actions and dependencies

Pin critical actions/plugins to immutable commits or digests when supported by the platform. Review the source, publisher, permissions, and update process.

### 19.4. Environment protection

Production environments require approvals, branch/tag restrictions, secret scoping, and auditing. Do not allow workflows from untrusted branches to deploy to production.

### 19.5. Self-hosted runners

Runners may have access to internal networks and host credentials. Separate runners by trust level, use ephemeral runners when appropriate, and clean up workspaces/caches after jobs.

## 20. Secrets, configurations, and policies in repositories

Beyond source code, repositories may contain configurations that determine deployment security.

Files to review:
- Environment samples and configuration templates.
- Kubernetes manifests, Helm charts, and Kustomize overlays.
- Terraform, CloudFormation, and policy files.
- Dockerfiles, compose files, and container entrypoints.
- CI workflows and release scripts.
- Database migrations and seed data.
- Certificate chains, public keys, and private keys.
- Test fixtures, snapshots, and mock responses.

### 20.1. Secret references

Prefer references to a secret manager over real values. Ensure sample configs do not copy production credentials.

### 20.2. Policy changes

Changes to IAM, network policies, admission policies, or deployment roles require review by appropriate owners. CODEOWNERS and branch protection should cover sensitive directories.

### 20.3. Configuration drift

Compare configurations in source against running configurations. A repository may be clean while deployment drift or out-of-band secrets still create risk.

## 21. Audit logs and repository monitoring

Audit logs help determine who accessed, modified, or administered a repository.

### 21.1. Events to collect

- Login, SSO, MFA, and session events.
- Clone, fetch, and API access if logged by the platform.
- Member/team permission changes.
- Repository visibility changes, transfers, or deletions.
- Branch/tag creation, deletion, and force pushes.
- Pull request approvals, merges, and bypasses.
- Ruleset, CODEOWNERS, and security setting changes.
- Token, deploy key, SSH key, and app installations.
- Webhook creation/update/deletion and delivery failures.
- Secret scanning alerts and push protection bypasses.
- Release/package publications or overwrites.
- Workflow permission and environment changes.

### 21.2. Anomalous signals

- New principal granted admin or write access.
- Private repository changed to public.
- Branch protection disabled or bypassed.
- Force push to a release branch.
- Production tag deleted or moved.
- New token with broad scope or no expiry.
- New app installed across many repositories.
- Sudden spike in clones or downloads.
- Secret scanning detects credentials.
- Webhook destination changed.
- Release published from an unexpected commit.
- Workflow changes token permissions or secret scopes.

### 21.3. Audit protection

Ship audit logs to a centralized system with separate retention and access controls. Repository admins should not be able to delete centralized trails. Synchronize time and store correlation IDs.

### 21.4. Alerts and response owners

Every alert needs an owner, severity, evidence, and a runbook. For example, public visibility changes or branch protection removals require high-priority alerts.

## 22. Backup, retention, and data lifecycle

Git hosting may provide backups or replication, but backups should not be assumed to cover all related data.

Verify:
- Git objects and refs.
- Issues, pull requests, reviews, and comments.
- Wikis, releases, and attachments.
- LFS objects.
- Repository settings and rulesets.
- Webhooks, app installations, and secret configurations.
- Audit logs.
- Package registries and artifacts.
- Forks, mirrors, and external clones.

### 22.1. Backup security

Backups require encryption, access control, retention, and restore testing. Separate backup permissions from repository admin permissions where possible.

### 22.2. Restore

Restoration must verify branches/tags, commit integrity, permissions, hooks, rulesets, webhooks, and integrations. Restoring source without security settings can inadvertently expose the repository.

### 22.3. Deletion and legal holds

Define retention periods for repositories, forks, packages, artifacts, and backups. Delete according to policy and preserve evidence during incidents or legal holds.

### 22.4. Offboarding

When an employee leaves the organization:
- Revoke user access and sessions.
- Revoke SSH keys, PATs, and user-managed app tokens.
- Review forks and mirrors.
- Transfer ownership of repositories and automation.
- Verify tokens are no longer used in pipelines.

## 23. Managing self-hosted repositories

Self-hosted Git servers add attack surface at the infrastructure, operating system, and operational service layers.

Items to inspect:
- OS and package patches.
- Git hosting application version.
- Reverse proxy, TLS, and certificates.
- SSH/HTTPS listeners.
- Database and object storage backends.
- Admin console and APIs.
- Backup, replication, and disaster recovery.
- Runners/workers and job execution.
- LDAP/SSO/SCIM integrations.
- Audit logs and log forwarding.
- File permissions, repository storage paths, and service accounts.

### 23.1. SSH shells and Git services

Separate administrative shell access from Git operation permissions. Git users should not have host shell access beyond operational requirements.

### 23.2. Storage paths

Repository storage contains Git objects and may hold data from multiple projects. Protect file permissions, encryption, backups, and service identities.

### 23.3. Admin APIs

Restrict network access, authentication, and roles. Disable unused administrative endpoints and monitor configuration changes.

### 23.4. Patch and vulnerability management

Track security advisories for the Git hosting platform, Git, SSH servers, reverse proxies, databases, and dependencies. Maintain backup plans before upgrades and test restores.

## 24. Change and exception management

Repository changes can impact source integrity and production releases.

Changes requiring review:
- Visibility, owners, and members.
- Branch/tag protection and bypass lists.
- CODEOWNERS and approval rules.
- SSH keys, tokens, deploy keys, and app permissions.
- Webhooks and integrations.
- Workflows, secrets, and environment permissions.
- Submodules, LFS, and package registries.
- Release tags and signing policies.
- Backup/retention and repository deletions.

Exceptions require:
- Business justification.
- Owner and approver.
- Specific repository/ref/resource.
- Relaxed permissions or rules.
- Expiration date.
- Evidence of compensating controls.
- Review schedule and revocation conditions.

Do not allow permanent exceptions solely because legacy automation depends on broad permissions.

## 25. Source repository incident response

When unauthorized repository access, source tampering, or secret exposure is suspected:

### Step 1: Scope the incident

Record the repository ID, platform, owner, branch/tag, principal, commit SHA, timestamp, and related alerts.

### Step 2: Preserve evidence

Collect audit logs, member/permission snapshots, branch rules, PR reviews, commit/tag signatures, webhook/app configs, and release history. Store evidence in a location with independent access controls.

### Step 3: Containment

Per the incident commander:
- Revoke suspected exposed tokens, SSH keys, deploy keys, or app credentials.
- Disable compromised principals or integrations.
- Block merges or releases until source integrity is verified.
- Lock sensitive branches/tags if needed.
- Restrict visibility or network access per procedure.
- Preserve repositories, forks, and audit evidence.

### Step 4: Assess source changes

Compare commits, trees, and tags against a trusted baseline. Check workflows, dependencies, build scripts, submodules, LFS, and release assets. Determine whether the code was built or deployed.

### Step 5: Assess secret exposure

Identify secrets in the current tree, history, forks, clones, logs, artifacts, and packages. Revoke/rotate secrets before handling history.

### Step 6: Restore integrity

Restore branches/tags from trusted commits per procedure. Verify signatures, reviews, and status checks. Do not force push or rewrite history before preserving evidence and assessing impacts on clones/forks.

### Step 7: Recover and monitor

Restore least-privilege permissions, rulesets, webhooks, and verified apps. Inspect artifacts/releases and deployments. Monitor related principals, branches, and tokens.

### Step 8: Lessons learned

Update inventories, access reviews, branch protections, secret scanning, app permissions, and alerts. Add tests to prevent recurrence.

## 26. Controlled source repository testing workflow

### Step 1: Confirm scope

Document the platform, organization/group, repository, branch/tag, test principals, allowed permissions, and prohibited operations. Do not test out-of-scope repositories.

### Step 2: Collect read-only metadata

Gather visibility, owner, default branch, members, teams, protected refs, apps, webhooks, forks, and release metadata. Do not export tokens or secrets.

### Step 3: Verify permissions

Use approved test principals to confirm read/write/admin access. Check direct permissions, teams/groups, apps, and bots.

### Step 4: Verify branch protection

Confirm release branches require PRs, approvals, status checks, and block force pushes/deletions. Check bypass principals and tag protection.

### Step 5: Verify review workflows

Review CODEOWNERS, stale approvals, self-approvals, status check sources, and merge permissions. Use pull request fixtures if end-to-end verification is needed.

### Step 6: Check for secrets

Run secret scanners in redacted mode on working trees/history within the approved scope. Do not introduce real test secrets into production repositories.

### Step 7: Check integrations

Review apps, webhooks, OAuth, deploy keys, submodules, and LFS. Verify owners, permissions, destinations, and expiries.

### Step 8: Check integrity

Verify commit/tag signatures, release source SHAs, and artifact digests. Do not modify production tags for testing.

### Step 9: Check auditing

Perform approved read-only actions or test events to confirm audit logs record actor, resource, action, and timestamp.

### Step 10: Document evidence

Record the repository, test principal, ref, policy, results, and timestamp. Mask tokens, private keys, secrets, and sensitive data.

## 27. Example read-only Git inspection commands

The following commands illustrate inspecting local repository state. Run them in an authorized working copy and review outputs before saving reports.

View branch and working tree status:

~~~bash
git status --short --branch
~~~

List local and remote branches:

~~~bash
git branch --all --verbose --no-abbrev
~~~

View recent commit history:

~~~bash
git log --all --oneline --decorate --graph -n 50
~~~

List remote names without printing URLs:

~~~bash
git remote
~~~

List files currently tracked by Git:

~~~bash
git ls-files
~~~

Verify Git object database structure:

~~~bash
git fsck --full --no-reflogs
~~~

These commands do not modify the repository. However, branch names, commit messages, paths, and object metadata can still be sensitive. Do not use `git remote -v` or print full configs into tickets if URLs might contain credentials. Do not run `clean`, `reset`, `filter-repo`, `gc`, `push --force`, or `delete` during inventory steps.

### 27.1. Inspecting the repository platform

Use the platform's UI or read-only API to retrieve:
- Repository visibility and owner.
- Branch/tag protections.
- Collaborator/team permissions.
- App installations and webhooks.
- Secret scanning status.
- Release and package metadata.
- Audit logs.

Use read-only tokens with narrow scopes. Do not record tokens on the command line or in shell history.

## 28. Practical example: protecting a payment service repository

A team develops a payment service in enterprise Git hosting. The repository contains API source, migrations, CI workflows, deployment manifests, and dependency lockfiles. CI builds container images and publishes them to a registry.

Assessment process:

1. **Mapping:** identify the source-of-truth repository, owner, release branches, CI workflows, registry, and deployment environments.
2. **Visibility:** private repository; external collaborators have owners and expiries.
3. **Identity:** developers use SSO/MFA; release bots have dedicated machine identities.
4. **Access:** regular developers have write access only; admins are restricted; PATs have narrow scopes and expiries.
5. **Branches:** `main` and release branches are protected, requiring PRs, CODEOWNERS, and status checks.
6. **Review:** changes to payment authorization, workflows, dependencies, and deployment require respective owners.
7. **Secrets:** no signing keys or registry passwords stored in source; secret manager and short-lived credentials are used.
8. **Workflow:** pull requests from forks do not receive production secrets; release jobs run only from protected refs.
9. **Integrity:** release tags are protected and signed; artifact digests link to commit SHAs.
10. **Dependencies:** lockfiles are reviewed, package sources are allowlisted, and dependency scanning is enabled.
11. **Integrations:** webhook signatures are verified; apps only have necessary repository permissions.
12. **Monitoring:** alerts for branch protection changes, force pushes, new tokens, app installations, and secret alerts.
13. **Recovery:** backups include Git objects, LFS, and repository metadata; restores are tested.
14. **Testing:** fixture principals cannot push directly to protected branches or publish releases.

The desired outcome is that only reviewed changes enter release branches, credentials stay out of source code, and artifacts trace back to trusted commits.

## 29. Sample source repository inventory

Illustrative metadata example:

~~~yaml
repository_id: PAYMENTS-SERVICE-001
platform: enterprise-git-host
owner: payments-platform
visibility: private
classification: confidential
source_of_truth: true
default_branch: main
protected_refs:
  branches:
    - main
    - release/*
  tags:
    - v*
access:
  sso_required: true
  mfa_required: true
  direct_admins: restricted
  external_collaborators: owner_and_expiry_required
  machine_identities: dedicated
branch_policy:
  pull_request_required: true
  approvals_required: 2
  codeowners_required: true
  stale_approval_dismissal: enabled
  status_checks_required: true
  force_push: prohibited
  deletion: restricted
integrations:
  apps_allowlisted: true
  webhooks_signed: true
  deploy_keys_reviewed: true
  submodules_allowlisted: true
  lfs_access_controlled: true
secrets:
  scanning: enabled
  push_protection: enabled
  secret_manager_used: true
integrity:
  commit_signing: required_for_release
  tag_signing: required
  artifact_digest_recorded: true
audit:
  permission_changes: monitored
  ref_changes: monitored
  app_changes: monitored
  retention: approved-policy
backup:
  git_objects: protected
  lfs_objects: protected
  metadata: included
  restore_tested: true
review:
  owner: payments-platform
  date: "2027-05-01"
~~~

Values are illustrative only. Real inventories must reflect verified platforms, rules, identities, branches, and integrations.

## 30. Common mistakes

**Assuming private repositories cannot leak:** tokens, forks, mirrors, apps, and clones can expose source externally.

**Checking only current files:** secrets or sensitive data can remain in Git history and unreferenced objects.

**Deleting secrets only in a new commit:** committed credentials must be revoked/rotated; history rewrites do not delete all copies.

**Granting admin to every maintainer:** admins can change visibility, permissions, webhooks, and security settings.

**Not protecting tags:** release tags can be moved to point to different commits.

**Not protecting CODEOWNERS:** contributors can alter reviewer rules for sensitive code.

**Accepting stale approvals after code changes:** reviewers may not have seen the final commit.

**Allowing fork PRs to read secrets:** untrusted code can exfiltrate workflow credentials.

**Using long-lived, broad-scope PATs:** exposed tokens have a large blast radius and are difficult to rotate.

**Using write deploy keys when only read is needed:** automation credentials hold excessive privileges.

**Trusting commit signatures as proof of safe code:** signatures verify signers/keys and do not replace reviews and policies.

**Not controlling submodules:** external sources can change or lose ownership.

**Ignoring Git LFS:** large file contents can hold secrets even when pointers in the repository are clean.

**Not protecting webhooks:** endpoints can receive forged events or apps can hold overly broad permissions.

**Not verifying release artifacts:** packages or binaries may not correspond to reviewed commits.

**Not protecting backups and forks:** deleting the original repository does not delete other copies.

## 31. Source repository review checklist

- [ ] Repository has a clear owner, purpose, classification, and source of truth.
- [ ] Visibility aligns with data sensitivity and intellectual property.
- [ ] SSO/MFA is enforced per policy.
- [ ] Users, teams, external collaborators, and machine identities are reviewed.
- [ ] Admin, write, merge, and release permissions are separated.
- [ ] SSH keys, PATs, deploy keys, and app tokens have owners, scopes, and expiries.
- [ ] Default and release branches are protected.
- [ ] Production tags have protection and signing policies.
- [ ] Force pushes, deletions, and bypass lists are restricted.
- [ ] Pull requests require independent review and trusted status checks.
- [ ] Stale approvals are handled after code changes.
- [ ] CODEOWNERS covers workflow, security, build, and deployment files.
- [ ] Workflows from forks do not receive production secrets or broad write permissions.
- [ ] Secret scanning covers working trees and history per policy.
- [ ] Push protection and secret managers are used where appropriate.
- [ ] Committed secrets are revoked/rotated before rewriting history.
- [ ] Submodules and Git LFS endpoints have owners and access policies.
- [ ] Forks, mirrors, archives, and clones are managed.
- [ ] Webhook signatures, app permissions, and OAuth scopes are reviewed.
- [ ] Packages/release assets have provenance and digests.
- [ ] Commit/tag signing is verified per policy.
- [ ] Self-hosted Git servers and storage are patched/hardened.
- [ ] Audit logs record permission, visibility, ref, integration, and release changes.
- [ ] Alerts exist for public visibility, force pushes, tag movement, and app/token changes.
- [ ] Backups include Git objects, LFS, and repository metadata.
- [ ] Restores and offboarding are tested.
- [ ] Incident response procedures exist for repository compromise and secret exposure.
- [ ] Owners, exception expiries, and review schedules are up to date.

## 32. Conclusion

The source repository is the root of trust for software development and release. Its attack surface spans Git hosting, visibility, identities, tokens, SSH, branches/tags, pull requests, history, secrets, submodules, LFS, webhooks, apps, workflows, packages, artifacts, mirrors, and backups.

Secure design requires least-privilege permissions, branch and tag protection, independent reviews, integration controls, full-history secret scanning, and source-to-artifact integrity verification. When credentials or secrets are exposed, revoke/rotate them and assess all copies before remediating history. Audits and inventories must cover main repositories as well as forks, mirrors, LFS, packages, and CI integrations to detect unexpected changes.

## Key terms to remember

- **Source repository:** a system for storing and versioning source code.
- **Git object:** a Git data unit such as a blob, tree, commit, or tag.
- **Ref:** a reference to a commit, such as a branch or tag.
- **Default branch:** the primary default branch of a repository.
- **Protected branch:** a branch with rules restricting modifications.
- **Protected tag:** a tag with restricted creation, modification, or deletion permissions.
- **Pull request/merge request:** a request to review and merge changes.
- **CODEOWNERS:** a file defining owners/reviewers by file path.
- **PAT:** Personal Access Token, a token bound to a user.
- **Deploy key:** an SSH key attached to a repository for automation.
- **Fork:** a repository copy under a different namespace.
- **Mirror:** a synchronized copy across Git servers.
- **Git LFS:** a mechanism for storing large files outside the regular Git object database.
- **Submodule:** a repository referenced from within another repository.
- **Webhook:** a mechanism for sending repository events to external endpoints.
- **Commit signing:** signing commits to verify the signer and content.
- **Provenance:** information about the origin and creation process of an artifact.
- **Secret scanning:** detecting credentials or sensitive data in source.
- **Push protection:** a control preventing secrets from being pushed to a repository.
- **Least privilege:** granting only the minimum permissions necessary.
