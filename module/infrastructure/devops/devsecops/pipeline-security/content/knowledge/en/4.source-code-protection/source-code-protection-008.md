# Restricting Machine Accounts, Access Keys, and Repository Integrations

The source code repository is a critical control point in the software supply chain. From a repository, users and automated systems can edit code, alter workflows, read configurations, create releases, or trigger deployments. Therefore, protecting a repository is not solely about managing human account permissions. Organizations must also control machine accounts, access keys, and apps or integrations installed into repositories or organizations.

Machine accounts and integrations are typically created to automate repetitive tasks such as syncing code, updating dependencies, running quality checks, creating releases, or deploying. They often operate continuously and hold broad access privileges. If their identities or keys are exposed, attackers can abuse legitimate permissions to read code, modify workflows, push commits, write tags, or alter repository settings. A compromised third-party app can also affect numerous repositories if installed organization-wide.

The objective of this lesson is to design access rights for non-human identities under least privilege, restrict installation scope, manage credential lifecycles, and maintain audit evidence. Every machine account, key, and integration must have an explicit owner, purpose, permission scope, expiration, and revocation procedure.

## 1. Distinguishing identity types and access mechanisms

Not every automated connection requires a separate user account. Choose a mechanism suited to the task and platform control capabilities.

| Identity or credential type | How it works | Suitable use cases | Control points |
|---|---|---|---|
| Machine account (machine user/bot user) | Dedicated user account used for automation | Legacy tools supporting only user logins or processes requiring a distinct repository identity | Membership, MFA, owner, login sessions, tokens, and interactive activity |
| Personal access token (PAT) | Token representing a user account | Simple integrations or scoped manual tasks when no better mechanism exists | Owner, scopes, allowed repositories, expiration, storage location, and revocation |
| Deploy key or SSH key | Key pair authenticating repository access over SSH | Build machines or systems needing to read a specific repository | Repository scope, read/write rights, private key, host key, and rotation workflow |
| Integrated app (GitHub App or equivalent) | Application identity installed on an organization or repository; issues tokens scoped to installation permissions | Automation needing explicit permissions, short-lived tokens, and identity decoupled from humans | App permissions, installation scope, private key or app auth, installation tokens, and webhooks |
| OAuth app or third-party app | User or admin authorizes app to access resources | Services acting on behalf of users or OAuth-based integrations | Scopes, authorizer, refresh tokens, org policy, and revocability |
| Workload identity/OIDC | Job proves identity to target provider to obtain short-lived credentials | CI/CD accessing cloud, registries, or secret managers | Trust policy, issuer, audience, subject, repository, ref, workflow, and environment |
| Webhook secret | Secret verifying webhook events originate from a valid source | Integrations receiving repository events | Payload signature, secret storage, rotation, and replay protection per platform capabilities |

A machine account is an identity that can be granted permissions like a user. An integrated app has its own identity and permissions, can typically be scoped at the repository level, and issues short-lived tokens. A PAT is a credential tied to a user account; if the user leaves the organization or changes roles, the token can become a hard-to-spot access point without an inventory.

When the platform supports app identities or workload identities, prioritize mechanisms allowing task-scoped, resource-scoped, and time-bound permissions. Retain machine accounts or long-lived tokens only when compatibility requirements are documented alongside compensating controls.

## 2. Establishing non-human identity management principles

Every automated identity able to access repositories must follow these principles:

1. **One identity per clear purpose.** Avoid sharing one bot or token across unrelated workflows. Separate identities allow attributing actions and revoking access without breaking other systems.
2. **Grant only necessary permissions.** A documentation-updating bot does not need repository admin rights; a code scanner typically only needs source read access and write access to a designated report target.
3. **Restrict resource scope.** Install apps or grant tokens only on specific repositories when tasks do not require the entire organization.
4. **Limit lifetime.** Prefer short-lived, per-session auto-issued tokens. Long-lived credentials must have expiration dates, rotation schedules, and owners.
5. **Do not use personal identities as long-term automation infrastructure.** An employee's PAT can break when they change roles or depart; actions are also harder to distinguish between human and machine.
6. **Protect credentials as secrets.** Never place private keys, PATs, app private keys, or webhook secrets in source code, logs, artifacts, or unnecessary environment variables.
7. **Record and monitor.** Every identity must appear in inventories, audit logs, and access review processes.
8. **Enable independent revocation.** Organizations must know where to revoke tokens, keys, app installations, or OAuth grants when tasks end or incidents occur.

The "one identity per purpose" principle does not necessarily mean creating a new account for every command. The goal is creating manageable permission boundaries. One app may cover a group of repositories if permissions and installation scopes match, but never use a single credential across flows with different trust levels like pull request checks and production deployments.

## 3. Inventorying machine accounts and owners

Machine accounts often outlive the people who created them. Without an inventory, organizations struggle to tell which accounts are still needed, which tokens are active, or which systems will break upon revocation.

Each machine account should have a record containing:

| Field | Required details |
|---|---|
| Name and identifier | Account name, platform ID, email, or principal |
| Purpose | Specific automated task and justification for a dedicated identity |
| Business owner | Team accountable for the automated workflow |
| Technical owner | Person or team managing configuration, credentials, and operations |
| Repository/scope | Authorized repositories, organizations, teams, or environments |
| Effective permissions | Read, write, create pull requests, manage workflows, publish, or deploy |
| Credentials | PATs, SSH keys, app credentials, or associated auth mechanisms |
| Lifecycle dates | Creation date, expiration date, last rotation, and review date |
| Dependencies | Pipelines, schedulers, integrations, or services currently using it |
| Audit | Log sources, event identities, and associated alerts |
| Status | Active, suspended, pending replacement, or revoked |

Do not use the "owner" field merely to list whoever created the account. The owner must be the team accountable for maintaining the task and handling incidents. If the responsible person leaves or switches teams, ownership must be transferred.

Review machine accounts periodically and upon events such as repository archival, pipeline replacement, operations team changes, or app retirement. Accounts lacking owners, valid activity, or business justification should be disabled after verifying dependencies.

## 4. Restricting machine account permissions

Machine account permissions should be described by actual actions, not merely role labels. An account with "write" access may modify code, create branches, or alter workflows depending on the platform. An admin account can alter members, branch protections, or install apps—carrying far greater blast radius than updating a single file.

Suggested mapping:

| Automated task | Typical minimum permissions | Permissions to avoid without justification |
|---|---|---|
| Read source for security scans | Contents read | Contents write, administration |
| Open PRs for dependency updates | Scoped contents read/write, pull request write | Administration, secrets write, environments write |
| Post check results | Checks or status write; source read | Contents write if code edits are unneeded |
| Create releases or tags | Contents or release write per platform | Repository administration, membership rights |
| Mirror synchronization | Contents read on source, contents write on target | Broad org access beyond target sync repositories |
| Artifact deployment | Access to designated target environment or registry | Source repository admin or org-wide publish rights |
| Webhook management | Webhook management only if truly needed | Full repository or organization administration |

Separate permissions across stages:

- Pull request check jobs only hold read access and required check-reporting permissions.
- Build jobs hold access to fetch source and dependencies, without production publish rights.
- Publish jobs hold write permissions strictly for designated repositories or packages.
- Deploy jobs use dedicated identities per target environment and receive permissions only after policy passes.
- Integration admin jobs require separate approvals and auditing, never reusing routine build job credentials.

When a platform exposes granular API or resource permissions, pick only the exact permissions needed. Never grant full scopes just to resolve a temporary authentication error. When a tool reports insufficient permissions, identify which API failed and add the narrowest possible permission.

## 5. Managing PATs and access tokens

PATs are convenient but easily become long-lived, user-bound, overly broad credentials. Control their creation, storage, usage, and revocation.

### 5.1 Choosing the right token type

Prefer narrowly scoped, short-lived tokens restricted by repository. If the platform supports fine-grained PATs, select specific repositories and specific permissions rather than account-wide broad-scope tokens. Classic tokens or repository-unbounded tokens should only be used with documented, approved compatibility needs.

Never use an employee's personal PAT as the default credential for production pipelines. If unavoidable, record the owner, replacement mechanism upon employee departure, expiration, permissions, and revocation procedure.

### 5.2 Storing and passing tokens securely

- Store tokens in a secret manager or CI/CD platform secret store.
- Expose secrets only to jobs and environments that require them.
- Never place tokens in remote URLs or command lines visible in process listings or logs.
- Avoid enabling shell tracing or debug output that prints environment variables.
- Do not write tokens into workspace configuration files that may be packaged or cached.
- Avoid passing tokens via outputs between jobs when a dedicated identity can be issued at the target job.
- Restrict outbound job network access to reduce exfiltration risks.
- Treat error logs and crash dumps as potential credential-exposure vectors.

Masking token strings in logs is not a sufficient safeguard. Malicious code can encode tokens, split data, or exfiltrate via another endpoint. Primary prevention is withholding tokens from untrusted code and minimizing token permissions, lifetime, and scope.

### 5.3 Rotation and revocation

Tokens must have expirations aligned with their purpose. When rotating, generate a new token, update the secret manager, verify tasks work with the new token, and then revoke the old token. For suspected compromised tokens, revoke immediately per incident response—never wait for scheduled rotation.

After revocation, check failing jobs, integrations still referencing the old credential, and audit logs for anomalous activity. Never issue a replacement token with broader permissions just to restore a pipeline quickly.

## 6. Managing SSH keys and deploy keys

SSH keys are commonly used for cloning, fetching, pushing, or syncing repositories. Distinguish private keys, public keys, and host keys:

- **Private key:** the secret proving identity. It must be stored in a secret manager or appropriate key protection hardware, restricted from unauthorized reads, and never committed to repositories.
- **Public key:** registered with the platform to identify key permissions. Sharing a public key does not expose the private key, yet you must inventory where keys are registered.
- **Host key:** verifies the SSH server the client connects to. Never disable host key checking or blindly trust any fingerprint received from an unverified connection.

Deploy keys are typically bound to a single repository. If a task only needs to clone, use read-only permissions. Write permissions should only be granted when the machine genuinely must push, accompanied by additional controls. If one system needs access to multiple repositories, consider an integrated app with per-repository permissions rather than reusing a single broad private key.

Required measures:

1. Generate separate keys per task or resource group sharing the same trust level.
2. Use cryptographic algorithms and key lengths approved by platform and organizational policy.
3. Set passphrases or use proper key management mechanisms where possible; for automated jobs, protect keys via a secret manager and limit job access.
4. Pin and verify server host keys; update fingerprints through trusted processes.
5. Track creation dates, registration locations, permissions, and last usage.
6. Rotate or revoke keys when owners, runners, repositories, or purposes change.
7. Check for private key copies in backups, workspaces, caches, and logs.

Avoid using one SSH key across multiple repositories when the platform supports separate deploy keys or scoped apps. If a shared key leaks, its blast radius is wider and revocation can disrupt multiple pipelines.

## 7. Installing and managing integrated repository apps

Apps installed in an organization or repository can read contents, receive events, post statuses, open pull requests, or modify resources depending on granted permissions. Installing an app means granting an external or internal identity resource access per its permissions and installation scope.

Before installing, answer:

- Which vendor developed the app and who provides support?
- What is the specific business purpose and task?
- Which API permissions and data does the app require?
- Can it be installed on select repositories instead of the whole organization?
- Does the app store source, metadata, logs, or secrets in external systems?
- What is the lifetime of issued tokens and how are they revoked?
- Which webhooks does the app receive and how does it verify signatures?
- Are audit logs available for installation, permission changes, access, and uninstallation?
- Who is the owner and who approves installation?

### 7.1 Installation scope

Prefer installing only on necessary repositories. If an app needs organization-wide or all-repository access, require justification and formal approval. Never select "all repositories" merely for configuration convenience.

For apps managing multiple repositories, segment by sensitivity level. Repositories holding release workflows, signing keys, critical source code, or production deployments need separate evaluation. An app with org-wide source read access increases intellectual property leakage risk; workflow write or admin permissions can create unauthorized release paths.

### 7.2 Evaluating permissions

Distinguish read from write permissions. Content read access can leak source code; content or workflow write access can alter build logic. Permissions to manage webhooks, secrets, environments, members, or branch protections can compromise security controls.

Grant only permissions needed for verified functionality. If an app requests broad admin rights when the task only needs reading source and creating check runs, evaluate alternatives or require vendor justification for why those rights are needed.

### 7.3 Managing installations and permission changes

New installations, adding repositories to scope, or elevating permissions must be reviewed and approved. When an app requests new permissions following an update, evaluate the change like a new access request—never auto-approve.

Retain installation state, repository lists, permissions, approvers, review dates, and relevant terms or security documentation versions. When uninstalling an app, verify related tokens and webhooks are disabled, external access is revoked, and vendor-stored data is handled per policy.

## 8. Protecting app credentials and installation tokens

An integrated app may use a private key or app authentication mechanism to generate installation tokens. App private keys are high-value assets because they allow the app to mint tokens carrying the permissions of granted installations.

Measures:

- Store private keys in a secret manager or suitable KMS/HSM; restrict which people and workloads can use them.
- Never embed private keys into source code, runner images, or committed config files.
- Separate keys across environments or apps when trust levels differ.
- Prefer minting short-lived installation tokens right before a task and retain them no longer than necessary.
- Scope tokens to specific repositories and permissions when supported by the platform.
- Avoid passing tokens across unrelated jobs or storing them in artifacts/caches.
- Log necessary metadata such as app ID, installation ID, repository, and timestamp; never log tokens or private keys.
- Rotate private keys per policy and upon suspected exposure; inspect runners or services still holding old keys.

Short-lived tokens shrink the abuse window if leaked, but do not make overly broad permissions safe. If a short-lived token can write workflows or access many repositories, it can still inflict severe damage while valid.

## 9. Protecting webhooks and repository events

Webhooks let platforms deliver events to integration services on pushes, pull requests, releases, or other changes. A webhook endpoint is a trust boundary: the service must not execute actions merely upon receiving an HTTP request structured like a repository event.

Required controls:

1. Verify signatures or payload authentication per platform docs using a securely stored secret.
2. Use constant-time signature comparisons against timing attacks if implementing cryptographic verification yourself.
3. Restrict accepted event types and repositories; ignore irrelevant events.
4. Check delivery IDs or replay protection mechanisms if provided by the platform.
5. Treat payloads as untrusted inputs; validate types, sizes, fields, and values before use.
6. Never execute commands, paths, or branch names taken from payloads directly without validation and proper encoding.
7. Apply rate limits, request size limits, and monitor verification failures.
8. Rotate webhook secrets upon suspected compromise and update receivers under controlled procedures.

A validly signed webhook only proves the payload came from a party holding the secret under that signing scheme; it does not prove event contents are safe to execute. For instance, a valid pull request can still contain malicious code. The receiving service must verify origin and process source code per pipeline trust policies.

## 10. Controlling third-party integrations and dependency chains

Apps installed on repositories may depend on other services, libraries, actions, or data-processing systems. Evaluation must cover both the vendor and how the integration is configured.

Before approving, review:

- Verifiable vendor origin, identity, and security track record.
- Access permissions for source, metadata, issues, pull requests, secrets, or environments.
- Stored data, processing locations, retention periods, and deletion capabilities.
- Authentication mechanisms, encryption in transit, and credential protection.
- Incident notification and access revocation procedures.
- Subcontractors or dependent services able to access data.
- App update mechanisms and how the organization is notified of permission changes.
- Log export capabilities and audit evidence availability.

Never assume a popular or widely installed app is safe for every repository. Assess actual permissions, shared data, and blast radius if the vendor's account were compromised. If an app is no longer used, uninstall it and revoke associated credentials instead of leaving permissions active indefinitely.

For actions or reusable workflows running inside pipelines, separately control origin, version, job permissions, and executed content. Installing a repository app and referencing an action in a workflow are two distinct mechanisms, yet both expand the attack surface.

## 11. Monitoring and auditing machine identity activity

Audit logs identify which identity read, modified, or configured a repository. For machine accounts and apps, logs should allow linking events to purpose and owner.

Events to track:

- Creation, deletion, renaming, locking, or unlocking of machine accounts.
- Creation, scope changes, usage, expiration, and revocation of PATs.
- Adding, editing, or removing SSH keys and deploy keys.
- Installing, uninstalling, changing repository scope, or modifying app permissions.
- Issuing and revoking installation tokens or OAuth grants when recorded by the platform.
- Changes to webhooks, secrets, endpoints, and subscribed event types.
- Code writes, workflow edits, tag/release creations, and branch protection changes.
- Logins, authentication failures, or activity from unusual locations or times if provided by the platform.

Centralize logs where machine identities and repository operators cannot arbitrarily alter or delete them. Logs need synchronized timestamps, restricted access, and appropriate retention. Never write token values, private keys, or webhook secrets to audit logs; record only identifiers, events, and metadata sufficient for investigation.

Alerts should focus on meaningful behavior—such as a read-only bot suddenly editing workflows, an app installed across all repositories, a PAT created with admin rights, a deploy key switched from read-only to write, or a webhook endpoint changed outside maintenance windows.

## 12. Provisioning, modifying, and revoking access

A standard process prevents stale credentials and unused integrations from persisting.

### New provisioning

1. Requesting team states the automated task, target repositories, and reason for a dedicated identity.
2. Repository or organization owner evaluates least-privilege permissions and installation scope.
3. Security or delegated role reviews risks for sensitive permissions such as workflow writes, secrets management, members, or deployments.
4. Create the identity and credentials in an approved system.
5. Store credentials in a secret manager and expose them only to the right job or service.
6. Test permissions: required operations succeed, out-of-scope operations are denied.
7. Document owner, expiration, dependencies, and approval evidence.

### Modifying permissions

Any request to expand repositories or permissions must be evaluated as a new access change. Identify which task requires extra privileges, whether narrower permissions exist, and impact on repositories where the app is installed. After changes, check audit logs and re-test both permitted and denied operations.

### Revocation

Revoke when tasks end, credentials expire, owners leave responsibility, apps are replaced, or compromise is suspected. Reference sequence:

1. Identify all repositories, jobs, runners, and services using the identity.
2. Pause or migrate tasks to a replacement identity if service continuity is needed.
3. Revoke corresponding PATs, SSH keys, app keys, installations, OAuth grants, or webhook secrets.
4. Check for credential copies in secret managers, workspaces, caches, and backups.
5. Review logs before and after revocation for anomalous activity.
6. Confirm previously granted APIs or actions are now denied.
7. Update inventories, dependencies, and ownership records.

When credential compromise is suspected, prioritize revoking or restricting permissions per response procedures. Preserve relevant audits and evidence before wiping runners or workspaces, provided doing so does not prolong exposure. Afterward, issue new credentials with minimal scope and investigate the root cause of the leak.

## 13. Example: replacing a personal PAT with a narrowly scoped repository app

A dependency update tool uses an employee's PAT to read and write across multiple repositories. That employee switches teams, yet the token remains in the secret manager. The tool needs to open pull requests updating manifests and lockfiles, without needing repository admin rights or production deployment permissions.

How to assess and remediate:

**Current state to verify**

- PAT belongs to an individual account and accesses multiple repositories.
- Token is exposed to the dependency update job.
- No clear credential owner exists beyond the original creator.
- No recent evidence verifies actual permission scope or usage.
- Job only needs to read source and create pull requests, yet token permissions exceed the task.

**New permission design**

- Use an integrated app with a dedicated identity for the update tool.
- Install the app only on managed repositories.
- Grant content read and pull request creation permissions per platform requirements.
- Withhold admin, secrets, environments, or package publish permissions.
- Mint short-lived installation tokens per run.
- Expose tokens only to the update job on an appropriate runner.
- Audit repository, app identity, and created pull requests.

**Migration**

1. Create the app and register minimal permissions.
2. Install on a test repository.
3. Run the job and verify it reads source and opens pull requests.
4. Attempt workflow writes, secret management, or publishing to confirm denial.
5. Roll out installation across repository groups after verification.
6. Revoke the old PAT and verify no remaining jobs depend on it.
7. Update inventories, owners, and review schedules.

The desired outcome is an automated task with a dedicated identity, bounded repository scope, short-lived tokens, and function-aligned permissions. This migration does not make bot-generated dependency updates automatically trustworthy; bot pull requests must still undergo review, tests, and security gates like any other change.

## 14. Periodic checks and management metrics

Machine identity permissions drift over time. Review on a schedule and on events, especially when adding repositories, changing CI/CD platforms, or switching integration vendors.

Metrics to track:

- Percentage of machine accounts and apps with confirmed owners.
- Count of long-lived PATs, non-expiring tokens, or broadly scoped tokens.
- Count of SSH keys missing owners or review dates.
- Percentage of apps installed solely on required repositories.
- Count of integrations holding admin or workflow-write permissions.
- Percentage of credentials stored in a secret manager with rotation workflows.
- Count of inactive or expired identities still holding active permissions.
- Time from detecting credential exposure to revocation.
- Percentage of machine identities with sufficient audit logs to trace owner and purpose.

Metrics must be interpreted in context. For instance, fewer PATs do not imply safer access if replaced by one org-wide app. A high percentage of owned apps does not prove least-privilege permissions. Inspect configuration patterns and test effective permissions.

Review cadence should match risk: identities with workflow write, admin, signing, or deploy privileges require more frequent review than single-repository read-only identities. Beyond scheduled reviews, review immediately upon incidents, vendor changes, permission updates, or task retirement.

## 15. Common mistakes

- **Using personal PATs for long-term automation:** creates dependencies on employee accounts and complicates lifecycle management.
- **Sharing one bot across all pipelines:** blurs accountability and widens blast radius if credentials leak.
- **Granting org-wide permissions to apps:** exposes more repositories than the task requires.
- **Granting write access because a tool throws permission errors:** failing to pinpoint exact APIs and minimum permissions before expanding.
- **Not setting token expirations:** credentials outlive their need and are hard to spot when forgotten.
- **Using one SSH key across multiple repositories:** increases impact and revocation complexity.
- **Disabling host key verification:** weakens verification of the connected SSH server.
- **Trusting webhooks solely because payload structure looks valid:** allows spoofed requests to trigger actions.
- **Failing to re-review permissions after app updates:** new permissions can unexpectedly expand access scope.
- **Failing to revoke permissions upon retirement:** leaves orphaned accounts, tokens, keys, and integrations.
- **Checking permissions only in the UI:** failing to verify effective permissions via APIs or actual actions.
- **Assuming short-lived tokens are automatically safe:** overlooking what broad actions a token can take while active.

## 16. Completion criteria for protecting machine accounts and integrations

A machine identity or integration can be considered fully governed when:

1. It has a clear purpose, business owner, and technical owner.
2. The selected identity type fits the task and platform.
3. Repository scope, permissions, and environments are bounded.
4. Credentials are securely stored, time-bound, and covered by rotation/revocation procedures.
5. Automated tasks receive no permissions beyond necessity.
6. Webhooks or input events are verified and handled as untrusted data.
7. Installation, permission changes, and usage are logged and monitored.
8. Procedures exist for owner handover, retirement, and credential compromise response.
9. Permissions are tested for both allowed and denied actions.

If evidence of effective permissions, ownership, or credential locations is missing, document the gap and schedule verification. Never assume an integration is safe merely because it has run smoothly for a long time.

## 17. Frameworks and reference documents

The following resources support designing and operating repository access controls:

- **GitHub Docs – About authentication to GitHub:** distinguishes authentication mechanisms and identity selection for automated access.
- **GitHub Docs – About permissions for GitHub Apps:** describes app permissions and how permissions apply per installation.
- **GitHub Docs – Managing deploy keys:** guidance on managing repository-bound deploy keys.
- **GitHub Docs – Managing personal access tokens:** guidance on managing and scoping PATs.
- **OWASP Secrets Management Cheat Sheet:** principles for storing, provisioning, rotating, and revoking secrets.
- **NIST SP 800-53 Rev. 5:** controls for account management, authentication, authorization, auditing, and monitoring.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** practices for protecting software development environments and processes.

References provide principles and platform-specific configuration guidance. When implementing, consult current vendor documentation, verify effective permissions, and audit within your organization. The ultimate goal is ensuring every automated identity holds only required permissions, on the exact repositories, for the right duration, with every action traceable.
