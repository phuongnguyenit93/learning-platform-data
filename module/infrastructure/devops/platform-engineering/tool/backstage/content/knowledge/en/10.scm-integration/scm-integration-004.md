# Selecting tokens or integration apps with appropriate permission scopes

## 1. Lesson objectives

In the **DEVOPS_BACKSTAGE** module, Backstage combines the **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** into a self-service developer experience. For the portal to read repositories, discover entities, display SCM details, or create new repositories from Software Templates, the backend must authenticate with Source Code Management (SCM) systems such as GitHub, GitLab, or Bitbucket.

Credentials used for SCM can be access tokens or credentials for an integration app. Choosing the wrong credential type or granting overly broad permissions can expose source code, enable out-of-scope repository creation/modification, or break the portal when the employee owning a token leaves the organization.

This lesson focuses on the question: **Should you use a token or an integration app, and what minimum permissions should be granted for each task?**

After this lesson, learners can:

- Distinguish Personal Access Tokens (PATs), project/group tokens, and GitHub Apps.
- Distinguish SCM integrations used by the backend from OAuth providers used for Backstage user sign-in.
- Select credentials based on Catalog reads, organization discovery, repository creation, and code publishing.
- Grant permissions following least privilege, store secrets securely, and manage credential lifecycles.
- Configure illustrative SCM integrations and verify that credentials operate within their intended scope.

## 2. First: what does Backstage need SCM access for?

Not every feature requires the same permissions. Identify the use case before creating a token or app:

| Use case | Backstage action | Typical permissions needed |
| --- | --- | --- |
| Read `catalog-info.yaml` | Read files in repository | Read repository contents/metadata |
| Catalog discovery | List repositories, read descriptors across multiple projects | Read contents and permission to list organization/repositories if required by provider |
| Display SCM details | Read repository metadata, commits, pull requests, or branches | Read-only permissions matching the endpoints called by the plugin |
| Software Templates | Create repository, write files, and initialize project | Repository creation, contents write, and extra permissions per template |
| Create pull request | Create branch/commit and pull request | Contents write, pull requests write |
| Create GitHub Actions workflow | Write files in `.github/workflows/` | Workflows write in addition to appropriate contents permission |
| Sync Users/Groups | Read member and team lists | Permission to read organization members/teams per provider |
| User login via SCM | Authenticate users and map identities | OAuth/OIDC provider and sign-in resolver configuration |

A token capable of creating repositories is unnecessary for a Catalog read-only task. Conversely, a read-only token cannot execute the publish step of Software Templates. Separating use cases prevents granting one administrative credential to every feature.

## 3. Distinguishing SCM integration and Backstage sign-in

These two configurations are often confused:

### SCM integration: backend accessing source control

SCM integrations are declared under the `integrations` key at the root of `app-config.yaml`. They provide host details and credentials for backend plugins or modules to access GitHub/GitLab/Bitbucket.

For instance, the Catalog backend reads descriptor files in repositories; the Scaffolder backend creates repositories and pushes template contents to SCM.

### Authentication provider: users signing into the portal

Authentication providers reside under `auth.providers`. They use OAuth/OIDC or an appropriate auth method so users can sign into Backstage. After login, sign-in resolvers map external identities to User entities in the Catalog.

~~~mermaid
flowchart LR
  User["Developer"] -->|"OAuth / OIDC"| Auth["Backstage Auth Provider"]
  Auth --> Session["Backstage user session"]
  Backend["Backstage Backend"] -->|"SCM integration credential"| SCM["GitHub / GitLab"]
  Catalog["Catalog Backend"] --> Backend
  Scaffolder["Scaffolder Backend"] --> Backend
  Session -. "identifies user" .-> Catalog
~~~

A PAT or GitHub App credential intended for the backend does not automatically function as a user login mechanism. Similarly, a user signing in successfully with GitHub OAuth does not mean the backend now has read access to every organizational repository.

## 4. Credential options

### 4.1. Personal Access Token (PAT)

A PAT is a token generated and tied to a user account. Backstage uses that token to call APIs or read repository contents within the granted permissions.

**Advantages:**

- Easy to create and suitable for testing or small integrations.
- Easy to configure in Backstage via environment variables.
- Can be scoped to specific repositories and permissions if the provider supports fine-grained tokens.

**Limitations:**

- Credential is tied to a user account lifecycle; when the account is locked, permissions change, or the token is revoked, the integration can break.
- Tokens may carry broader permissions than needed, especially with classic token types.
- Difficult to govern when multiple plugins or environments share one token.
- Tokens have expiration dates or rotation policies; expiring without renewal breaks ingestion/publishing.

PATs are suitable for development, testing, or limited tasks when a dedicated machine-to-machine app is not yet needed. For production environments, consider tokens tied to managed service accounts or the SCM's integration app mechanism.

### 4.2. Fine-grained PAT

Some SCMs provide tokens that can be scoped by:

- Resource owner or organization.
- Specific repositories allowed to be accessed.
- Read/write permission groups per resource.
- Expiration window.

With GitHub, fine-grained PATs can restrict resource owners, selected repositories, and repository permissions like Contents or Metadata. This is generally a narrower choice than classic PATs when supported by endpoints and Backstage plugins.

However, not every API or plugin fully supports fine-grained PATs; certain organization operations or specific endpoints may require different permissions. Verify actual endpoints and integration documentation for your Backstage version.

### 4.3. Classic PAT

Classic PATs typically grant permissions through broad scopes like `repo`, `read:org`, `read:user`, `user:email`, or `workflow` on GitHub. The `repo` scope can grant access to many private repositories accessible to the account, requiring caution when used for a portal backend.

Use classic PATs only when compatibility is needed for features not yet supporting fine-grained tokens or when required by vendor documentation. Document the reason, owner, repository scope, expiration, and replacement plan.

### 4.4. Project/Group access tokens

GitLab provides access tokens tied to projects or groups (depending on token type and instance configuration). These can be a better fit than personal tokens for automation:

- **Project access token:** scoped to a specific project and granted role/scopes.
- **Group access token:** applies to projects within a group; broader in scope than a project token.
- **Personal access token:** tied to a user; requires managing the user account lifecycle and personal permissions.

Choose the smallest scope sufficient for the task. A group token is not always safer than a project token; if the portal only reads a single repository, a project-scoped token is easier to constrain.

### 4.5. Integration apps: GitHub App and equivalents

A GitHub App has its own identity and is installed onto organizations or repositories. Backstage can use the app's credentials to generate installation access tokens when calling the GitHub API.

Configuration details typically include:

- App ID.
- Client ID and client secret (if needed by integration flows).
- Private key to sign JWTs / exchange for tokens.
- Webhook secret if handling webhooks.
- Installation and installed repository/organization scope.

**Advantages:**

- Has a machine-to-machine identity, independent of any single employee's account.
- Permissions can be scoped by resource type and installed repositories.
- Installation tokens are short-lived and reissued on demand.
- Allows separating a Catalog-reading app from a publishing app if the organization wants permission isolation.
- GitHub Apps generally offer rate limits and permission models better suited to organizational integrations than sharing a personal PAT.

**Limitations and considerations:**

- Requires creating, installing, and administering the app in the SCM organization.
- Permission changes require approval per the provider's workflow.
- Private keys and secrets must be protected as high-privilege credentials.
- Backstage config and plugins must support the corresponding GitHub App mechanism.
- Backstage's GitHub App guide focuses on organization-owned repositories; check caveats when working with personal repositories or GitHub Enterprise.

For GitLab, a similar model can use project/group access tokens or OAuth/integration apps depending on functionality. Do not assume permission concepts and token issuance work identically between GitHub and GitLab.

## 5. Comparing options to make a choice

| Criterion | Personal PAT | Fine-grained PAT / Project token | GitHub App / App integration |
| --- | --- | --- | --- |
| Identity | User | User or project/group depending on SCM | Application |
| Scope | Can be broad depending on token type | Can restrict repository/project and permissions | Installed per organization/repository and permission set |
| Lifecycle | Follows token and account expiration/revocation | Follows token policy | Long-lived app; installation tokens issued per session |
| Governance | Simple initially, hard to scale across consumers | Easier to constrain | Requires app creation/installation/approval workflows |
| Best suited for | Testing, small/limited tasks | Scoped automation | Organization-grade production integrations |
| Key risks | Tied to user, broad scopes, leaked tokens | Overly broad repository or scope selection | Loose management of private key, app permissions, or installations |

**Selection guidelines:**

- Local/personal development: use a scoped token, store locally, and never commit.
- Read-only Catalog across a few repositories: prefer a read-only GitHub App or repository-scoped fine-grained token if supported by plugins.
- Multi-repository discovery and org sync: prefer an app/integration with appropriate organization read permissions.
- Software Templates creating repositories and pull requests: use an app/service identity with write permissions matching only what templates actually require.
- Production with multiple teams: separate credentials by environment and purpose; avoid a single admin PAT shared across all plugins.

## 6. Determining minimum permissions by use case

Permissions must be derived from the specific actions Backstage performs. The table below is directional; exact permission names, scopes, and requirements depend on the SCM, plugin, endpoint, and version.

### 6.1. GitHub

| Use case | Typical GitHub App permissions | Possible PAT scopes/permissions |
| --- | --- | --- |
| Read descriptors in repository | Repository Contents: Read; Metadata: Read | Fine-grained: Contents Read, Metadata Read on selected repos; classic: `repo` |
| Discover org repositories | Contents: Read; Metadata: Read; plus appropriate org permissions | May need `repo`, `read:org`, `read:user`, `user:email` depending on provider |
| Sync teams/members | Organization Members: Read | `read:org`, `read:user`, `user:email` depending on feature |
| Create repository from template | Repository creation permission or equivalent required by endpoint; Contents: Read/Write | Fine-grained repo creation/Contents permissions; classic usually needs `repo` |
| Write files and create pull request | Contents: Read/Write; Pull requests: Read/Write | Appropriate repository write permissions; classic `repo` |
| Write workflows to `.github/workflows` | Workflows: Read/Write in addition to Contents | Classic PAT needs `workflow` plus appropriate repo scope |
| Manage Issues/Secrets/Variables/Environments | Add corresponding permission only if template actually touches them | Add only scopes/permissions needed by called endpoints |

For a GitHub App, repository and organization permissions are configured in the app settings. If only creating repositories, prefer **Repository creation** permission when supported by the endpoint and flow rather than granting broader Administration unnecessarily. Backstage's GitHub Apps documentation outlines default and additional permissions by use case; cross-reference with the plugins you use.

### 6.2. GitLab

GitLab provides scopes such as:

- `read_api`: read API within token scope.
- `read_repository`: read repositories.
- `write_repository`: read/write repositories over Git-over-HTTP.
- `api`: broader API access; evaluate carefully.

Current Backstage GitLab Locations documentation notes that integration tokens require at least `api`, `read_repository`, and `write_repository` for the configurations/consumers covered in that guide. This may exceed what a read-only task requires. Identify specific plugins/endpoints and verify token types and supported scopes for your Backstage version and GitLab instance; do not drop mandatory scopes blindly assuming the integration will still work.

### 6.3. Principle against speculative permissions

Never grant permissions just because "they might be needed later." Instead:

1. List the APIs/operations that the plugin or template actually calls.
2. Cross-reference minimum permissions from endpoint and plugin documentation.
3. Create the credential with a narrow scope.
4. Test the required read/write operations.
5. Expand permissions only when logs/API responses prove a permission is missing.
6. Document the reason, approver, and next review date.

## 7. Backstage configuration examples

### 7.1. GitHub integration with token

Root `app-config.yaml` example:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_READ_TOKEN}
    - host: ghe.example.net
      apiBaseUrl: https://ghe.example.net/api/v3
      rawBaseUrl: https://ghe.example.net/raw
      token: ${GHE_READ_TOKEN}
~~~

Backstage uses this configuration to access GitHub or GitHub Enterprise. For public GitHub, some providers can read public content without a token; adding a token provides configured quotas/read permissions. For GitHub Enterprise, set the exact API/raw base URLs matching your instance.

### 7.2. GitHub integration with GitHub App

Configuration example:

~~~yaml
integrations:
  github:
    - host: github.com
      apps:
        - appId: ${GITHUB_APP_ID}
          clientId: ${GITHUB_APP_CLIENT_ID}
          clientSecret: ${GITHUB_APP_CLIENT_SECRET}
          privateKey: ${GITHUB_APP_PRIVATE_KEY}
~~~

Environment variables must be provided from a secret manager or runtime secret mechanism. Do not store credential files containing private keys in Git. The app must be installed into the organization/repositories with matching permissions; creating the app alone does not install it or grant repository permissions.

### 7.3. GitLab integration with token

~~~yaml
integrations:
  gitlab:
    - host: gitlab.com
      token: ${GITLAB_READ_TOKEN}
    - host: gitlab.example.net
      apiBaseUrl: https://gitlab.example.net/api/v4
      token: ${GITLAB_INTERNAL_TOKEN}
~~~

For self-managed GitLab, verify the exact hostname, API base URL, and instance base URL if needed by plugins. The token must hold scopes and roles appropriate for the selected access token type.

### 7.4. Authentication provider is a separate configuration

GitHub sign-in configuration example (illustrating structure only, not backend SCM integration):

~~~yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
~~~

The OAuth app/GitHub App for sign-in has its own callback URL and resolver. Do not copy backend PATs into `auth.providers`; do not use an OAuth client secret in place of a backend repository-reading token.

## 8. Separating credentials by function and environment

A credential management structure might look like this:

| Credential | Intent | Permissions | Consumer |
| --- | --- | --- | --- |
| `GITHUB_CATALOG_READ` | Read descriptors and metadata | Read-only | Catalog backend/providers |
| `GITHUB_ORG_READ` | Read teams/members | Organization read | GitHub Org provider |
| `GITHUB_SCAFFOLDER_WRITE` | Create repositories and publish source | Write scoped to template operations | Scaffolder backend |
| `AUTH_GITHUB_CLIENT_SECRET` | User login | OAuth client credential | Auth backend |
| `GITLAB_CATALOG_READ` | Read GitLab sources | Read-only where supported by integration | Catalog backend |

The names above are suggested environment variable names. In production, you can use separate GitHub Apps per task group instead of multiple PATs. If one app holds both read and write permissions, restrict repository installations and review per-plugin permissions.

Separating credentials enables you to:

- Revoke publish permissions without stopping read-only Catalog operations.
- Rotate one token without updating every plugin.
- Identify which credential failed when an integration request is denied.
- Audit which user/app accessed or modified repositories.
- Limit blast radius when a secret is leaked.

You do not necessarily need a separate token for every plugin if your provider and architecture support a tightly scoped app. The goal is **separating along permission and risk boundaries**, not creating an unmanageable proliferation of secrets.

## 9. Storing, rotating, and revoking secrets

### 9.1. Secure secret storage

- Use a secret manager, properly encrypted/managed Kubernetes Secrets, or your deployment platform's secret store.
- Use environment variables to reference secrets in Backstage configuration.
- Restrict who can read secrets in CI/CD and runtime environments.
- Never commit tokens, private keys, client secrets, or credential files to repositories.
- Never print secrets into logs, error messages, traces, or build artifacts.
- Separate development, staging, and production secrets.

Example `.env.example` containing variable names only, with no values:

~~~dotenv
GITHUB_READ_TOKEN=
GITHUB_APP_ID=
GITHUB_APP_CLIENT_ID=
GITHUB_APP_CLIENT_SECRET=
GITHUB_APP_PRIVATE_KEY=
AUTH_GITHUB_CLIENT_ID=
AUTH_GITHUB_CLIENT_SECRET=
~~~

The real `.env` file must be ignored and kept out of Git. For production, supply variables from a secret manager rather than manually copying files.

### 9.2. Rotation

A rotation process should include:

1. Create a new credential with equivalent or narrower permissions.
2. Update the secret in the secret manager.
3. Deploy/reload the backend in the manner supported by your system.
4. Test the required read, discovery, and publish operations.
5. Revoke the old credential after confirming no consumers still use it.
6. Update the inventory, owner, and next rotation date.

Do not revoke the old credential before confirming all instances have switched to the new one, unless responding to a security incident.

### 9.3. Revoking upon secret exposure

If a token/private key is committed or exposed via logs:

- Revoke the token or rotate the key immediately per incident response procedures.
- Inspect SCM audit logs to identify abnormal activity.
- Update the secret across all environments/consumers.
- Clean Git history and artifacts per organizational policy; deleting a file in a new commit does not remove the secret from history.
- Re-evaluate granted permissions and narrow them down.

## 10. Verifying credentials and troubleshooting

Before enabling an integration in production, test every required operation with the corresponding credential:

| Check | Expected outcome |
| --- | --- |
| Read selected repository | Backend successfully reads descriptor files |
| List organizations/repositories (if discovery used) | Only sees granted scope |
| Read Groups/members (if Org provider used) | Provider retrieves necessary organizational data |
| Create repository (if template requires) | Creates only under permitted owners/organizations |
| Write source and workflows | Writes only intended files without touching out-of-scope repos |
| Create pull request | Creates PRs strictly per the designed template flow |
| Token expired/revoked | System reports clear errors without leaking credentials |

### Common error table

| Error | Possible cause | Resolution |
| --- | --- | --- |
| HTTP 401 Unauthorized | Wrong, expired, revoked token, or secret not injected | Check secret manager, expiration, and active backend credential |
| HTTP 403 Forbidden | Missing scope/permission, app not installed, or SSO not authorized | Compare endpoint permissions and installation/organization approval status |
| HTTP 404 on private repository | Credential lacks permission or wrong URL/host | Check repo access, base URL, and read permissions |
| Rate limit | Over-shared token or overly broad provider scanning | Use proper app/credentials, caching, reduce discovery frequency |
| Catalog cannot read descriptor | SCM integration does not match host or credential not applied to host | Check host, `apiBaseUrl`/`rawBaseUrl`, and integration config |
| Template repo creation fails | Missing create repository/contents/workflow/PR permissions | Check exact action and minimum required permissions |
| GitHub App cannot see repository | App not installed on organization/repo or installation scope omits repo | Install app and select the proper repository access |
| GitLab API returns scope error | Token lacks scope or insufficient role | Check token type, scope, membership, and endpoint |
| Login works but Catalog integration fails | Auth provider configured without SCM integration | Separately configure `integrations` for the backend |

Do not resolve a 403 error by immediately granting organization-wide Admin permissions. Identify the endpoint, required permission, and consumer first; expand only the missing permission.

## 11. Credential selection workflow for DEVOPS_BACKSTAGE

An applicable rollout workflow:

1. **List consumers:** Catalog, GitHub Org provider, Scaffolder, TechDocs publisher, and other SCM plugins.
2. **List operations:** read files, read metadata, list repositories, read teams, create repos, write files, create PRs or workflows.
3. **Select credential type:** GitHub App for long-term organizational integrations; fine-grained/project tokens for scoped tasks if supported by plugins; personal PATs only under strict controls.
4. **Define scope:** choose minimum organizations/repositories, permissions, and expiration.
5. **Provision and store secrets:** secret manager/runtime injection; never commit.
6. **Verify:** run every required use case with the chosen credential.
7. **Monitor:** audit logs, expiration, rate limits, 401/403 errors, and granted permissions.
8. **Review periodically:** revoke unneeded permissions, rotate secrets, and update inventory.

~~~mermaid
flowchart TD
  UseCase["Identify SCM use cases"]
  Ops["List APIs/operations"]
  Choose["Select token or app"]
  Scope["Restrict repos, scopes, and permissions"]
  Secret["Store credential in secret manager"]
  Verify["Test read/write by task"]
  Monitor["Audit, expiry, rate limits"]
  Review["Periodic review and rotation"]
  UseCase --> Ops --> Choose --> Scope --> Secret --> Verify --> Monitor --> Review
  Review --> Scope
~~~

## 12. Hands-on exercise

**Scenario:** The Developer Platform has three requirements:

- Catalog reads `catalog-info.yaml` from 200 repositories in a GitHub organization.
- GitHub Org provider syncs Users and Groups from the organization.
- Software Templates create new repositories, write source code, and create GitHub Actions workflow files.

**Tasks:**

1. Recommend a credential for each use case: PAT, fine-grained PAT, or GitHub App.
2. List the minimum permissions to check for reading repositories, reading organization members, creating repositories, writing contents, creating PRs, and creating workflows.
3. Determine which permissions can be shared and which should be separated.
4. Write an illustrative GitHub integration config using environment variables.
5. Distinguish `integrations.github` from `auth.providers.github`.
6. Design secret storage, rotation schedule, and ownership.
7. Describe how to handle a 403 returned by a GitHub App because it has not been installed in the organization.
8. Explain how to reduce permissions once a template no longer needs to create workflows or repositories.

**Completion criteria:** Each credential has an owner, use case, repository/organization scope, permissions, storage location, expiration, and revocation procedure. The Catalog-reading credential has no write permissions; publish permissions are granted strictly for required template tasks.

## 13. Pre-production checklist for SCM integration

- [ ] Distinguished SCM backend integration from authentication providers.
- [ ] Listed all actual plugins/consumers and operations.
- [ ] Selected tokens/apps matching organizational lifecycle and scope.
- [ ] Restricted repositories/organizations and permissions.
- [ ] Verified required endpoints instead of granting speculative permissions.
- [ ] Separated Catalog read, organization read, and publish permissions where appropriate.
- [ ] Installed GitHub App on the target organizations/repositories.
- [ ] Verified GitLab token scopes/roles are compatible with providers and instances.
- [ ] Stored credentials in a secret manager/runtime, not in Git.
- [ ] Defined owner, expiration, rotation, and revocation plans.
- [ ] Verified 401/403 handling, rate limits, host/base URLs, and access permissions.
- [ ] Set up audit logging and a periodic permission review schedule.

## 14. Key takeaways

Credential selection starts with **the tasks Backstage needs to perform**. Tokens can be simple but are often tied to users or carry broad scopes; fine-grained/project tokens narrow scope where supported; integration apps like GitHub Apps provide machine-to-machine identities and per-repository/organization permissions. Separate SCM integrations from user login, apply least privilege, protect secrets, and manage rotation. For DEVOPS_BACKSTAGE, this keeps Catalog reads stable while ensuring Software Templates have write access only for what self-service workflows strictly require.

## References

- [Backstage — Integrations](https://backstage.io/docs/integrations/)
- [Backstage — GitHub Locations](https://backstage.io/docs/integrations/github/locations/)
- [Backstage — GitHub Apps](https://backstage.io/docs/integrations/github/github-apps/)
- [Backstage — GitHub Organizational Data](https://backstage.io/docs/integrations/github/org/)
- [Backstage — GitLab Locations](https://backstage.io/docs/integrations/gitlab/locations/)
- [Backstage — GitHub Authentication Provider](https://backstage.io/docs/auth/github/provider/)
- [GitHub — Choosing permissions for a GitHub App](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/choosing-permissions-for-a-github-app)
- [GitHub — Fine-grained personal access token permissions](https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens)
- [GitLab — Access token scopes](https://docs.gitlab.com/security/tokens/access_token_scopes/)
