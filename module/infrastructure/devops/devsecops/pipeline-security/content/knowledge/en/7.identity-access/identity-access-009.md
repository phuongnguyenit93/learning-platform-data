# Reviewing Permissions of Integrations, Apps, and Deploy Keys

## Objectives and Scope

CI/CD pipelines commonly connect to numerous external and internal systems: source code management platforms, registries, clouds, secret managers, ticketing systems, security scanners, artifact signing services, and deployment environments. Each connection may use an application, service account, OAuth token, installation token, SSH deploy key, or other credential. If granted permissions are overly broad, persist too long, or lack an accountable owner, a compromised integration can become an entry point into multiple repositories, artifacts, and production environments.

This lesson belongs to the **DEVSECOPS_PIPELINE_SECURITY** module and focuses on **reviewing permissions of integrations, apps, and deploy keys**. Content includes inventorying machine identities, analyzing effective permissions, reviewing scopes and resource boundaries, evaluating OAuth/GitHub Apps and service accounts, controlling deploy keys, managing credentials, auditing, revoking, and recertifying permissions across the lifecycle.

The objective is to ensure every integration holds only the permissions required for its approved function, accesses only the exact resources, operates only for the needed duration, and leaves auditable evidence. The fact that an app is installed or a key connects successfully does not prove its permissions match its intended purpose.

After studying this lesson, learners can:

- Inventory integrations, apps, service accounts, tokens, and deploy keys used by pipelines.
- Distinguish identity, credential, scope, permission, role, and resource scope.
- Evaluate direct and effective permissions when integrations invoke other services.
- Review OAuth apps, source-control platform installed apps, and service accounts.
- Assess read/write permissions, repository scope, webhook permissions, and deployment permissions of deploy keys.
- Design processes for granting, approving, rotating, revoking, and recertifying permissions.
- Verify effective permissions via audits, access tests, and runtime evidence.
- Handle ownerless credentials, unused permissions, and integrations showing signs of compromise.

## 1. Understanding integration identity and permission models

### 1.1. Machine identities in pipelines

Not all pipeline activities are executed directly by human users. Many operations run under machine identities:

- Applications installed on an organization or repository.
- Service accounts used to publish packages or deploy.
- OAuth clients representing an integrated application.
- Short-lived tokens issued to a single job.
- SSH deploy keys allowing repository checkout or access.
- Workload identities/OIDC allowing jobs to exchange tokens for cloud credentials.
- Runner identities or managed identities accessing infrastructure resources.

Machine identities require both a business owner and a technical owner. Owners must know which system the integration serves, who approved its permissions, who monitors its activity, and who can revoke it when needed.

Do not use personal user accounts as long-term integration identities when the platform provides suitable app or service identities. Credentials tied to individuals may persist after role changes or departures, and make it harder for audits to distinguish automated operations from human actions.

### 1.2. Distinguishing concepts

Commonly confused concepts:

| Concept | Meaning | Example |
|---|---|---|
| Principal / identity | Authenticated entity | GitHub App, service account, workload |
| Credential | Artifact used to prove identity | Token, private key, certificate |
| Scope | Group of actions or APIs a credential can request | `contents read`, `package write` |
| Permission | Right on a type of resource or operation | Read repository, create deployment |
| Role | Set of permissions assigned by role | Release operator, registry writer |
| Resource scope | Boundary of objects permitted for access | One repository, one project, one namespace |
| Audience | Target service intended to receive the token | Registry API or cloud STS |
| Delegation | Permissions exercised through another component | Pipeline calling a publish service |
| Lifetime | Duration a credential remains valid | Short-lived job token, long-lived SSH key |

A token with a narrow scope granted organization-wide can still carry a large blast radius. Conversely, a broad role applied solely to experimental resources may carry smaller impact. Evaluate actions, resources, identity, context, and lifetime together.

### 1.3. Effective permissions are more than declared permissions

An integration's effective permissions encompass all actions it can perform directly or cause another component to perform on its behalf. For example:

1. An app holds repository read permission.
2. The app invokes an internal workflow.
3. The workflow uses a service account holding registry write permission.
4. The service account publishes an artifact according to parameters sent by the app.

The app may lack direct registry write permission, yet still be able to trigger publishing if the workflow fails to verify caller and artifact origin.

When reviewing, trace call chains all the way to the final target resource. Do not conclude read-only purely from one displayed permission if the integration can invoke APIs or services operating under different identities.

### 1.4. Least privilege principles

Every permission must correspond to a concrete need:

- **Principal:** which integration needs the permission?
- **Action:** read, write, create, delete, sign, or deploy?
- **Resource:** which repository, package, project, or environment?
- **Context:** which workflow, branch, event, and approval?
- **Time:** how long does the permission last?
- **Owner:** who is accountable?
- **Evidence:** what evidence confirms the permission is used as intended?

Never grant administrative permissions merely to bypass a permission error. When encountering an access denial, pinpoint the exact rejected operation and grant only the minimal required permission.

## 2. Inventorying integrations and credentials

### 2.1. Components to inventory

Inspect pipeline configurations, source code management platforms, cloud IAM, registries, and secret managers:

| Type | Examples | Information to record |
|---|---|---|
| Installed application | GitHub App or equivalent SCM app | Owner, installation, repository access, permissions, event subscriptions |
| OAuth application | App using OAuth authorization | Client owner, redirect URIs, scopes, grants, and token lifecycle |
| Service account | Publish or deploy account | Roles, resources, credentials, owner, and last activity |
| Personal access token | User token used in automation | Account owner, scopes, expiration, and usage locations |
| Deploy key | SSH public key attached to repository | Repository, read/write, fingerprint, and creation date |
| Workload identity | Job OIDC principal | Issuer, subject, audience, and trust conditions |
| API key | Credential calling internal services | Service, scope, expiration, and storage location |
| Certificate | Client or signing certificate | Subject, issuer, key usage, expiration, and rotation owner |
| Runner identity | Execution host identity | Role, network access, and permitted resources |

Inventory both active credentials and stored credentials that may no longer be used. A key absent from current workflows may still retain access at a repository or cloud account.

### 2.2. Data sources for inventorying

Combine multiple sources:

- Lists of installed applications and installation permissions.
- OAuth app grants and lists of issued tokens.
- Repository settings and deploy keys.
- Organization/team memberships and service accounts.
- Cloud IAM role bindings and workload identity trust policies.
- Secret manager metadata, owners, and update timestamps.
- Registry access policies and audit logs.
- Workflow, action, and environment variable configurations.
- Authentication and API activity logs.

Never assume a single source holds complete data. For example, repository settings may show a deploy key attached to a repository, yet not show which secret manager holds the private key or which workflows still use it.

### 2.3. Required fields

Each inventory record should contain:

- Integration name and type.
- Principal or application ID.
- Business owner and technical owner.
- Purpose and dependent systems.
- Accessed repositories, organizations, projects, or environments.
- Current permissions and scopes.
- Credential type and secret reference storage location.
- Issuance date, expiration date, or next review date.
- Last used timestamp and audit source.
- Rotation and revocation procedures.
- Criticality and impact upon compromise.
- Status: active, pending review, deprecated, revoked.

Never record token values, private keys, or secrets in the inventory. Record only identifiers, fingerprints, or safe references to the secret manager.

### 2.4. Identifying owner and purpose

An integration without an owner is access debt. Never keep an app or key merely because it might still be needed.

Owners must answer:

- Which pipelines or services does the integration serve?
- Do any other consumers use it?
- Which permissions are mandatory and why?
- Can it be replaced by OIDC or short-lived tokens?
- Who approves new permissions?
- Who receives alerts when credentials near expiration?
- Who holds authority to revoke during an incident?
- When the component is retired, where is the deprovisioning procedure?

If owner or purpose cannot be identified, move the integration to an investigation state and restrict permissions under governance processes. For permissions capable of affecting production, evaluate risk before continuing to maintain them.

## 3. Evaluating integrated application permissions

### 3.1. Applications installed on source-control platforms

Installed apps can receive permissions at the organization or repository level. When reviewing, check:

- Which organization owns the app?
- Who has permission to administer app settings?
- On which repositories is the app installed?
- Does it have access to all repositories or only a selected list?
- For which resource types are read/write permissions granted?
- Which events does the app subscribe to?
- How long do installation tokens remain valid?
- Where is the private key or token-signing credential stored?
- Can the installation be revoked without impacting other integrations?

Prefer installing apps on exact required repositories rather than organization-wide. If the platform supports granular permissions per resource type, grant only what is used. For example, an app that only reads commit statuses should not have permissions to write repository content or create releases.

### 3.2. Reviewing permissions by function

Do not evaluate permissions by name alone. Cross-check each permission against actual operations:

| Need | Potentially required permission | Review questions |
|---|---|---|
| Code checkout | Repository contents read | Does it need access to all repositories? |
| Post check status | Commit/status checks write | Can it be restricted to posting statuses only on installed repositories? |
| Create pull requests | Pull requests write | Does the app need to modify content or merge? |
| Publish packages | Packages write | Can it be restricted to a namespace or registry? |
| Create deployment records | Deployments write | Is it permitted to trigger actual deployments? |
| Read metadata | Metadata read | Can repository installation scope be restricted? |

Permission names and scopes vary across platforms. Consult the provider's official permission matrix to verify which APIs and actions each permission includes.

### 3.3. Read and write permissions must be distinguished

Write permissions generally carry higher impact than read permissions. Carefully review:

- Writing repository content.
- Modifying workflows or branch protections.
- Creating/deleting tags and releases.
- Writing packages or container images.
- Creating deployments or altering environments.
- Managing secrets, variables, or keys.
- Administering apps and installation permissions.

Never grant write permissions just because a read operation failed. Identify the exact required endpoint and verify whether a specific read permission suffices.

### 3.4. Controlling event subscriptions

Apps may receive webhooks or events from repositories. Broad subscriptions increase processed data volume and can create unintended workflow trigger paths.

Review:

- Which event types are actually required?
- Can installation or repository scope be narrowed?
- Do payloads contain sensitive data?
- Do webhooks verify signatures and prevent replay?
- Are request sizes and rates bounded?
- Do consumers deduplicate events?
- Can the app emit new events and trigger itself?

Never subscribe to all events "just in case." Every subscription requires a purpose and owner.

### 3.5. OAuth applications and delegated access

OAuth typically represents authority delegated by a user or organization to an application. Verify:

- Client ID and application owner.
- Are redirect URIs strictly constrained?
- Which scopes are requested?
- Is the grant user-owned or organization-owned?
- Are refresh tokens issued?
- What lifetimes and revocation mechanisms govern access tokens and refresh tokens?
- Does the app use PKCE or appropriate authorization flow protections?
- Are tokens saved in logs, URLs, browser storage, or CI variables?

Never request broader scopes than the function requires. If an app only reads build status, avoid requesting repository write permissions. When scopes change, require re-review and re-approval; never treat old consent as perpetual approval for new permissions.

### 3.6. Personal access tokens in automation

Personal access tokens (PATs) are tied to human user accounts and can inherit the account's privilege scope alongside granted scopes. They are a risky choice as long-lived pipeline credentials.

If a PAT is currently in use:

- Identify the owning account and purpose.
- Check token type, scopes, resource owner, and expiration.
- Identify accessed repositories or organizations.
- Check storage locations and consuming workflows.
- Set the shortest viable expiration date.
- Plan migration to an app identity or workload identity if possible.
- Monitor audits and revoke when the owner changes roles.

Never create an administrator's PAT to quickly work around a pipeline permission failure. That token can carry far broader authority than the operation requires.

## 4. Evaluating service accounts and workload identities

### 4.1. Service accounts

Service accounts typically execute automated actions against clouds, registries, or internal systems. When reviewing, check:

- Is the account a dedicated identity for the workload?
- Are roles assigned at the organization, project, resource group, or resource level?
- Are there administrative or wildcard permissions?
- Can roles be split by build, publish, sign, and deploy?
- Are credentials static or issued short-lived?
- Are interactive logins or unnecessary privileges enabled?
- Do audit logs identify the actual workload using the account?

Create separate service accounts per function or trust boundary. Avoid one shared account across all repositories and environments, as an incident in one job can impact the entire system.

### 4.2. Separating identities by pipeline stage

A common design:

| Stage | Identity | Appropriate permissions |
|---|---|---|
| Pull request testing | Low-privilege job identity | Read code and write limited check results |
| Build | Builder identity | Read dependencies, write candidate artifacts |
| Publish | Release identity | Write to exact release package/namespace |
| Sign | Signing workload | Sign digests meeting policy |
| Deploy staging | Staging deploy identity | Deploy into staging |
| Deploy production | Production deploy identity | Deploy to production after approval |

Separating identities shrinks the impact when one job is compromised. Never use production credentials in jobs running code from untrusted pull requests.

### 4.3. Workload identity and OIDC

OIDC lets workloads obtain tokens containing claims about execution origin, then exchange them for target-system credentials. This reduces the need to store long-lived keys, but is safe only when trust policies constrain the exact workload.

Review:

- Does the issuer match the trusted CI provider?
- Is the audience dedicated to the token-receiving service?
- Does the subject bind the exact repository or project?
- Are workflow identity or workflow path constrained?
- Are ref, branch, tag, or environment included in trust conditions?
- Are tokens short-lived and properly validated?
- Does the target role have the exact scope and resources?
- Could a token from a fork pull request obtain privileges?

Do not check only the issuer. If a trust policy accepts any workflow from a broad organization, a low-trust repository could obtain production service credentials.

### 4.4. Do not trust self-asserted caller claims

A service must not trust repository, branch, or environment fields sent in a JSON body if those fields are not bound to an authenticated token. Use signed claims and platform metadata, or verify independently via a trusted API.

For example, a deployment service must verify the token's subject and audience, then cross-check repository, workflow, and environment against policy. A `production` environment field in a request payload is merely requested data, not proof the caller is authorized to deploy to production.

## 5. Reviewing deploy keys and SSH credentials

### 5.1. What is a deploy key?

A deploy key is typically an SSH key pair attached to a specific repository or access scope so machines or automation can connect without an interactive user account. Some platforms support read-only deploy keys and some support write access.

Deploy keys can fit workloads needing access to individual repositories, yet they usually persist longer than short-lived job tokens. If a private key is exposed, others can exercise the key's permissions until it is revoked or disabled.

Do not confuse deploy keys with developers' personal SSH keys. Personal keys represent human users; deploy keys represent an integration or workload.

### 5.2. Reviewing repository scope

For each deploy key, identify:

- Attached repository or resource.
- Read-only or write permission.
- Which workflows or hosts use the private key.
- Who created and approved the key.
- Where the private key is stored.
- Has it been copied to other repositories?
- Last used timestamp and corresponding activity.
- Creation date, review date, and rotation plan.

Prefer separate keys per repository or workload as supported by the platform. Never reuse the same private key across multiple repositories, because when revocation becomes necessary, blast radius and investigation become difficult to determine.

### 5.3. Read-only and write permissions

If a pipeline only needs to check out or fetch code, the deploy key should be read-only. Write access is granted only when there is a specific requirement such as pushing an automation-generated change.

Before granting write, ask:

- Can a narrower-scoped API be used instead?
- Can pull requests be opened via an app instead of pushing directly?
- Does it need to write to protected branches?
- Can writing be restricted to one repository or ref?
- Is write permission needed on every run?
- Are review and audit mechanisms in place for pushed content?

If a workflow creates automated commits, consider using an app with explicit permissions and branch protection rather than a broad write deploy key. If an SSH key is mandatory, limit repository and permissions, and enforce target branch controls on the repository side.

### 5.4. Protecting private keys

Private keys must be stored in a secret manager or the CI platform's secret store. Never commit keys into repositories, images, artifacts, or logs.

- Expose keys only to jobs that need them.
- Never expose keys to untrusted pull request workflows.
- Minimize lifetime inside runners.
- Never write keys to shared workspaces.
- Use ephemeral runners whenever possible.
- Restrict filesystem permissions on key files.
- Disable SSH agent forwarding unless required.
- Verify the SSH server's host key rather than disabling host key checking.
- Track public key fingerprints and link them to inventory.

Masking values in logs does not prevent other processes on the same runner from reading keys. Isolate jobs and restrict OS-level access permissions.

### 5.5. Deploy key rotation and revocation

When rotating:

1. Generate a new key pair following approved procedures.
2. Register the new public key on the target repository.
3. Update the secret reference in the exact workflow.
4. Test connectivity and permissions with a safe, bounded operation.
5. Confirm pipelines no longer use the old key.
6. Revoke the old key on the repository.
7. Delete the old private key from the secret manager per policy.
8. Record timestamp, owner, and verification evidence.

Do not delete the old key before confirming the new key works if doing so could disrupt pipelines. However, when the old key shows signs of exposure, prioritize revocation and incident response; perform emergency cutover per runbook.

## 6. Evaluating credentials and storage locations

### 6.1. Prefer short-lived credentials

Preference order should typically prioritize:

1. Short-lived workload credentials issued per job identity.
2. Short-lived, narrowly scoped app tokens.
3. Managed, automatically rotated credentials.
4. Static secrets with clear expiration and rotation procedures.
5. Long-lived credentials only with approved technical justification.

Not every platform supports every option. Document the justification whenever static credentials must be used and set a re-evaluation date.

### 6.2. Application private keys

Installed apps may use private keys to sign or mint tokens. Private keys are high-impact assets because anyone holding the key can impersonate the app within all permissions granted to it.

Controls:

- Store keys in a secret manager or suitable HSM/KMS.
- Restrict who can read or use the key.
- Prefer signing inside a managed key service if available.
- Never place keys in source, images, or artifacts.
- Track creation, usage, and rotation timestamps.
- Revoke old keys after verifying new keys.
- Verify issued tokens carry appropriate scopes and lifetimes.

Never share the same private key across unrelated applications. Sharing breaks isolation and increases impact if the key is compromised.

### 6.3. Secret managers and secret references

Workflows should receive references to secrets per policy rather than picking arbitrary secret names. Review:

- Which environment or repository owns the secret?
- Which principals can read it?
- Is it inherited by child jobs?
- Can it be accessed from forks or pull requests?
- Is it exported into logs or artifacts?
- Does it have rotation and expiration?
- Is access audited?

Secret scope must match trust boundaries. A production secret should not reside at the organization level if only one deployment workflow needs it, unless platform and policies enforce strict access scoping.

### 6.4. Preventing credentials in outputs

Never pass tokens or private keys via:

- Standard workflow outputs.
- Artifacts or caches.
- Command-line arguments.
- URLs or query strings.
- Logs and test reports.
- Environments of unrelated jobs.
- Committed or published configuration files.

If a credential is needed across steps, use a secret manager or mint a fresh token at the receiving step. Never store long-lived credentials in outputs merely for convenience.

## 7. Identifying excessive and anomalous permissions

### 7.1. Comparing granted permissions against used permissions

An integration can retain broad permissions while using only a small subset. Compare:

- Declared permissions.
- Granted resource scope.
- Actual APIs or actions appearing in audits.
- Consuming workflows and repositories.
- Timestamp of most recent activity.
- Operations failing due to missing permissions.
- Permitted actions with no business need.

Do not automatically remove permissions solely because logs show no activity over a short window; a release operation may run only monthly. Confirm with owners and business cadence before reducing permissions.

### 7.2. Indicators of overly broad permissions

- An app is installed organization-wide though used by only one repository.
- PAT belongs to an administrator account.
- Deploy key has write access while the pipeline only checks out code.
- Service account holds owner or administrator privileges.
- One credential is used across multiple repositories and environments.
- Test workflows hold production secrets.
- Tokens lack expiration or rotation schedules.
- Apps subscribe to unrelated events.
- Permissions lack an owner or purpose.
- Inactive integrations still retain active permissions.

### 7.3. Indicators of compromise or misuse

- API calls from unexpected repositories or IPs.
- Tokens used outside workflow execution windows.
- New permissions granted without a request.
- Deploy key used to push to unexpected branches.
- App creating anomalous releases or deployments.
- Private keys or tokens appearing in logs or artifacts.
- Sudden spikes in access frequency.
- A service account calling resources outside its declared scope.
- Credentials continuing to operate after owner or workflow deletion.

When severe indicators appear, do not wait for the periodic review cycle. Revoke or restrict credentials per incident response procedures and preserve necessary audit records.

## 8. Processes for granting, reviewing, and recertifying permissions

### 8.1. Permission requests

A new integration request must state:

- System and business purpose.
- Intended principal or application.
- Repositories, projects, and environments requiring access.
- Exact actions to be performed.
- Proposed permissions and scopes.
- Credential type and lifetime.
- Technical owner and business owner.
- Secret storage and auditing method.
- Revocation and incident handling plan.
- Tests demonstrating least privilege.

Approvers must understand the impact if the credential is exposed. For package write, artifact signing, or production deployment rights, require review by the resource owner and security team per policy.

### 8.2. Risk-based approvals

Tiers can be structured as:

| Tier | Example | Appropriate review |
|---|---|---|
| Low | Read metadata of one repository | Repository owner or platform owner |
| Medium | Read contents of multiple repositories or write check statuses | SCM platform owner and service owner |
| High | Write packages, create releases, or modify workflows | Platform owner, release owner, and AppSec |
| Critical | Organization admin, read production secrets, sign, or deploy production | Security/IAM owner, resource owner, and separation-of-duties approval |

Specific tiers must align with the organization's governance model. Do not use this table to replace official permission matrices or existing approval workflows.

### 8.3. Periodic reviews

Set review cadences based on risk level and rate of change. During each review, owners confirm:

- Is the integration still needed?
- Are owner and consumers still accurate?
- Are permissions still minimal?
- Can resource scope be narrowed?
- Are credential lifetime and rotation appropriate?
- Can it migrate to workload identity?
- Is auditing functioning?
- Are there unnecessary bypass or admin rights?
- Have dependent workflows, runners, or services changed?

A review is valid only when it yields an explicit decision: retain, reduce, rotate, migrate, suspend, or revoke. Record reviewer, timestamp, evidence, and next review date.

### 8.4. When owners change or integrations are retired

When a team or individual changes roles:

1. Designate a new owner.
2. Hand over purpose, permissions, and consumers.
3. Verify secret manager access permissions.
4. Rotate credentials if continuous control cannot be proven.
5. Update inventory and incident contacts.
6. Revoke the former owner's access once no longer needed.

When an integration is retired:

- Stop calling workflows or triggers.
- Revoke installations, tokens, OAuth grants, or deploy keys.
- Remove unneeded role bindings and secret references.
- Verify credentials no longer work.
- Retain audit records per retention policy.
- Update inventory status and retirement rationale.

Deleting a secret from storage without revoking permissions at the target system does not guarantee the credential is disabled.

## 9. Auditing and permission evidence

### 9.1. Audit data to retain

For every sensitive operation, record:

- Principal and integration type.
- Application ID, service account, or key fingerprint.
- Initiating caller/workflow/repository.
- Accessed action and resource.
- Used permission or role.
- Token audience, subject, or scope needed for investigation; never log token values.
- Timestamp, source, and request/correlation ID.
- Allow/deny outcome and reason.
- Permission changes, approver, and timestamp.
- Rotation, revocation, and verification outcomes.

Never log private keys, access tokens, refresh tokens, or secrets into audit logs.

### 9.2. Verifying effective permissions

Cross-check three layers:

1. **Configuration:** permissions, scopes, role bindings, installations, and repository access.
2. **Runtime:** token claims, principal, audience, runner identity, and credentials received by the process.
3. **Outcome:** actual operations permitted or denied, and on which resources.

If configuration specifies read-only while the runtime token holds write access, investigate sources of inherited permissions. If the token holds the right scope yet the API still permits accessing unexpected resources, inspect resource policies and intermediate service privileges.

### 9.3. Negative access testing

Execute in a sandbox or test resources:

- App attempts to read a repository where it is not installed.
- Read-only deploy key attempts to push.
- Staging service account attempts to deploy to production.
- Token with wrong audience calls the target service.
- Pull request workflow attempts to read production secrets.
- App lacking package write attempts to publish.
- Expired or revoked credential attempts access.
- Valid principal requests an out-of-scope resource.

Passing means the operation is denied, produces no side effects, and emits an appropriate audit event. Never test by intentionally altering or deleting production data.

## 10. Rotation, revocation, and incident response

### 10.1. Rotation by credential type

| Credential | Rotation approach to consider |
|---|---|
| OAuth access token | Revoke and reissue per grant, scope, and policy |
| OAuth refresh token | Rotate/revoke via provider mechanism |
| App private key | Add new key, verify operation, then revoke old key |
| Installation/job token | Prefer automated short-lived issuance without long-term storage |
| PAT | Replace with app/workload identity where possible; if retained, set expiration and owner |
| SSH deploy key | Generate new key pair, update public key and secret, verify, then remove old key |
| API key | Create new credential, migrate consumers, revoke old credential |
| Certificate | Issue new certificate, deploy, verify chain, and revoke old certificate when appropriate |

No single rotation process fits all credentials. Understand provider overlap, expiration, and revocation behaviors. Retain evidence that consumers migrated to the new credential before revoking the old one, except during emergency revocation.

### 10.2. When a credential is exposed

When a token, key, or certificate may have been exposed:

1. Identify the credential identifier, principal, and resource scope.
2. Revoke the credential or disable associated permissions per runbook.
3. Stop workflows and runners that could continue using the credential.
4. Rotate dependent credentials if exposure risk exists.
5. Inspect audits from the earliest possible exposure time.
6. Identify affected repositories, packages, artifacts, and environments.
7. Verify related commits, releases, signatures, and deployments.
8. Restore resources and permissions to a verified state.
9. Update inventory, owners, and preventive controls.
10. Document discovery, revocation, and verification timestamps.

Do not merely delete secrets from logs or repositories. Credentials may have been copied; revocation at the issuing system is essential.

### 10.3. Containing blast radius

If a credential is shared across multiple consumers, revoking it can disrupt multiple pipelines. This is why dedicated credentials per repository, workload, or environment are critical.

During an incident:

- Identify which consumers actually use the credential.
- Temporarily lock abused resources or permissions.
- Provision narrowly scoped replacement credentials for legitimate consumers.
- Prioritize protecting production and signing authority.
- Monitor for old credential usage attempts post-revocation.
- Verify no active copies remain on runners, caches, or build hosts.

## 11. Risk – Control – Evidence Matrix

| Risk | Control | Verification method | Passing evidence |
|---|---|---|---|
| App accesses entire organization | Restrict installation by repository | Check resource access and test unlisted repository | Out-of-scope requests denied |
| Overly broad OAuth scopes | Minimal scopes and grant reviews | Compare scopes against actual required APIs | Only approved scopes remain |
| Admin PAT used in CI | Migrate to app/workload identity | Inspect credential owner and workflows | No over-privileged personal PATs remain |
| Service account has admin privileges | Least-privilege role per resource | Attempt out-of-task action | Action denied |
| Deploy key has unnecessary write access | Switch to read-only | Attempt push in a test repository | Push denied |
| Private key shared across repositories | Separate keys per workload/repository | Cross-check fingerprints and inventory | Each key has clear scope and owner |
| Overly broad OIDC trust policy | Bind issuer, audience, subject, and environment | Use token from out-of-scope workflow | Fails to obtain credentials |
| Ownerless credential | Inventory and recertification | Audit records missing owners | Owner assigned or credential revoked |
| Exposed credential | Revocation, rotation, and audit | Attempt access with revoked credential | Access denied |
| Permissions persist after retirement | Decommission checklist | Check installations, roles, and keys post-retirement | No active permissions remain |

## 12. Common mistakes

**Using one broad PAT across multiple workflows.** One exposed credential can affect multiple repositories and environments. Separate identities and permissions by workload.

**Installing apps organization-wide by default.** Blast radius exceeds need. Select only required repositories and re-evaluate when consumers change.

**Assuming read-only is completely safe.** Read access can expose proprietary source code, configurations, and sensitive metadata. Resource limits and auditing remain necessary.

**Granting write access as a quick fix for pipeline errors.** Write access can permit modifying workflows, releases, or artifacts. Identify exact APIs and actions before granting.

**Using write deploy keys when only checkout is needed.** Long-lived private keys can be copied. Use read-only keys or short-lived credentials where appropriate.

**Sharing private keys across multiple repositories.** Difficult to revoke and investigate per consumer. Use separate keys and manage fingerprints.

**Checking only the OIDC issuer.** Tokens from other workflows in the same organization could be accepted unintentionally. Constrain subject, audience, repository, workflow, and environment.

**Failing to check inherited permissions.** Organization- or project-level roles can expand a service account's privileges. Cross-check configuration and runtime permissions.

**Only deleting secrets during decommission.** Credentials may remain valid on target systems. Revoke tokens, keys, installations, and role bindings.

**Not recording the caller of actions executed by a service account.** Audits show only the service identity and lose track of the initiating workflow. Preserve caller context and correlation IDs.

**Skipping permission recertification.** Old integrations keep privileges even after functions or owners change. Establish review cycles and decide to retain, reduce, rotate, or revoke.

## 13. Self-check checklist

Before approving or continuing to maintain an integration, app, or deploy key, confirm:

- [ ] Complete inventory exists for apps, OAuth grants, service accounts, tokens, deploy keys, and workload identities.
- [ ] Every principal has a clear business owner, technical owner, and purpose.
- [ ] Permissions are matched against actual required actions.
- [ ] Resource scope is constrained by repository, project, package, and environment.
- [ ] Read/write permissions and administrative permissions are separated.
- [ ] Event subscriptions include only necessary events.
- [ ] OAuth redirect URIs, scopes, grants, and refresh tokens are reviewed.
- [ ] Personal PATs are eliminated or have owners, expirations, and migration plans.
- [ ] Service accounts are separated by build, publish, sign, and deploy where appropriate.
- [ ] OIDC trust policies restrict issuer, audience, subject, workflow, and environment.
- [ ] Deploy keys have repository scope, read/write status, and fingerprints recorded.
- [ ] Private keys are stored securely and never appear in logs, images, or artifacts.
- [ ] Credentials have lifetimes, rotation procedures, and revocation procedures.
- [ ] Secret references are granted only to jobs that need them.
- [ ] Effective permissions across intermediate services have been analyzed.
- [ ] Audits link principal, caller, action, and resource.
- [ ] Valid access and out-of-scope cases have been tested in a sandbox.
- [ ] Retired integrations have been revoked in both the secret store and target systems.
- [ ] Permission recertification schedules and owner-change procedures exist.

## Conclusion

Reviewing permissions of integrations, apps, and deploy keys requires evaluating identity, credentials, permissions, resource scope, context, and lifetime together. Installed apps, OAuth grants, service accounts, and deploy keys can all become access paths into source code, registries, or release environments if permissions go unconstrained. Owner-backed inventories, permission reviews, workload identities, short-lived credentials, rotation, and auditing maintain least privilege across the integration lifecycle. Every grant, change, or revocation requires justification, an approver, and runtime evidence so pipelines can trace who requested an action, which identity executed it, and which resources were affected.
