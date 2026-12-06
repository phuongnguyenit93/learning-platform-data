# Rotating credentials and verifying impact on dependent features

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** SCM Integration  
> **Objective:** Operate Backstage integrations with GitHub, GitLab, Bitbucket, and other source code management systems; build a controlled credential rotation procedure, verify dependent features, and minimize disruption to the Software Catalog, Software Templates, TechDocs, and DevOps plugins.

## 1. Why is planned credential rotation needed?

Backstage needs SCM access to read metadata files, browse repositories, sync Users/Groups, create new repositories, open pull requests, and fetch source code to build TechDocs. These operations can rely on several kinds of credentials: Personal Access Tokens (PATs), GitHub App private keys, OAuth client secrets, GitLab tokens, Bitbucket API tokens, webhook secrets, or user-granted tokens obtained through sign-in flows.

Credentials can expire, be revoked, undergo permission changes, be leaked, or require scheduled replacement under security policies. Replacing a credential without knowing which features depend on it can break repository reading, halt Catalog updates, prevent templates from creating projects, break TechDocs builds, or stop webhooks from verifying deliveries.

Credential rotation therefore requires answering four questions:

1. **Which credential** is expiring, being replaced, or needs revocation?
2. **Who and which components** are currently using that credential?
3. **Where must changes happen** so the backend receives the new credential?
4. **How do we verify** all dependent features continue working before revoking the old credential?

Not all SCM credentials share the same lifecycle. Static tokens, GitHub App private keys, OAuth client secrets, user tokens, and webhook secrets require different transition procedures.

## 2. Classifying credentials in SCM integrations

Before rotating, classify credentials by purpose. Environment variable names alone are insufficient to determine where a credential is used; inspect its configuration and consumers.

| Credential type | Purpose | Typical config location | Lifecycle |
| --- | --- | --- | --- |
| SCM integration token | Backend reading or writing repositories, depending on scope | `integrations` in `app-config` | Static token; replace value and reload backend |
| GitHub App private key | Signs JWTs to obtain installation tokens | GitHub App integration | Long-lived key; can generate a new key and switch before revoking old key |
| GitHub App ID / Client ID | Identifies the application | GitHub App integration | Usually stable; changes when switching Apps or environments |
| GitHub App Client Secret | App's OAuth flow | GitHub App integration or auth provider depending on flow | Can rotate independently from private key |
| OAuth client secret | Backend authenticating with an OAuth provider | `auth.providers` in `app-config` | Used for sign-in flows; not a repository-reading token |
| SCM user token | SCM actions performed on behalf of the user | `ScmAuthApi` / auth provider | Tied to user, consent, and session |
| Webhook secret | Verifies webhook signatures from SCM | `events.modules` or webhook receiver | Must coordinate changes on both SCM and receiver sides |
| CI/CD deploy token | Pipelines or plugins calling SCM/CI | Secret manager / runtime config | Per-workload with dedicated scope |

### 2.1. Distinguishing integration tokens from OAuth sign-in secrets

A Backstage application may contain both blocks below:

~~~yaml
auth:
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}

integrations:
  github:
    - host: github.com
      token: ${GITHUB_INTEGRATION_TOKEN}
~~~

The two credentials serve different purposes:

- `AUTH_GITHUB_CLIENT_ID` and `AUTH_GITHUB_CLIENT_SECRET` serve user authentication via the GitHub OAuth provider.
- `GITHUB_INTEGRATION_TOKEN` serves the backend GitHub integration, such as reading files or calling APIs per integration configuration.

Replacing an integration PAT does not automatically rotate the OAuth client secret. Conversely, rotating the OAuth client secret does not supply a new integration token. Reusing variable names or sharing a single credential across multiple flows makes incident investigation and rotation harder.

### 2.2. Distinguishing server credentials from user credentials

Backstage can use backend integration credentials or prompt users to grant their own credentials for an SCM action.

- **Server-side integration credential:** belongs to the Backstage workload, typically stored in a secret manager or runtime environment.
- **User-provided SCM credential:** granted during user authentication flows and used on the user's behalf for supported operations.
- **Backstage identity token:** identifies the user when calling internal Backstage APIs; it is not a GitHub PAT or GitLab token.

Rotating a server-side PAT does not refresh individual users' OAuth tokens. Likewise, a user signing in again does not replace the GitHub App private key used by the backend.

## 3. Backstage features that can depend on SCM credentials

Integration configurations at the root of `app-config` are commonly consumed by many core features and plugins. Consequently, a credential change can impact more features than an operator initially expects.

~~~mermaid
flowchart TD
  SCM["GitHub / GitLab / Bitbucket"]
  Cred["SCM credential<br/>token / App / OAuth"]
  Integration["Backstage SCM Integration"]
  Catalog["Software Catalog<br/>locations, discovery"]
  Import["Catalog Import"]
  Scaffold["Software Templates<br/>fetch / publish actions"]
  Docs["TechDocs<br/>source read / build"]
  Plugins["Custom plugins<br/>URL Reader / API clients"]
  Events["Webhook Events<br/>push / repository"]

  SCM --> Cred
  Cred --> Integration
  Integration --> Catalog
  Integration --> Import
  Integration --> Scaffold
  Integration --> Docs
  Integration --> Plugins
  SCM --> Events
~~~

The impact map must be verified against each organization's actual configuration:

| Feature | Typical SCM operations | Symptoms when credential fails |
| --- | --- | --- |
| Catalog locations | Read `catalog-info.yaml` and referenced repository files | Entities fail to refresh, processing errors, or unreadable URLs |
| GitHub discovery provider | Browse organizations/repositories and find descriptors by path | New repositories/entities not discovered; sync failures |
| Organization provider | Read users, groups, and memberships from organization | Identities or memberships stop updating |
| Catalog Import | Search repositories, read descriptors, and register locations | Cannot browse repos, preview, or import |
| Software Templates | Read skeletons and publish repositories/PRs | Fetch fails, repository creation or push/PR rejected |
| TechDocs | Read sources in SCM to build/publish documentation | Builds cannot fetch docs; updated docs fail to publish |
| Custom plugins / URL Reader | Read files or trees from repositories | Plugins return errors accessing private repositories |
| SCM auth UI | Obtain user tokens via OAuth/`ScmAuthApi` | Users cannot grant access or act on their behalf |
| Webhook Events | Verify and ingest push/repository events | Events rejected or Catalog misses event-driven updates |

Not every feature uses the exact same token. One plugin may use an integration token; another may use user OAuth; a provider may use a GitHub App. When building an inventory, identify actual consumers rather than guessing from product names.

## 4. Inventory before rotating

Do not start by editing secrets. Compile a list of credentials and dependencies first.

### 4.1. Inventory template

| Field to record | Example |
| --- | --- |
| Credential ID | `github-catalog-read-prod` |
| SCM host | `github.com` |
| Credential type | GitHub App / PAT / OAuth / webhook secret |
| Secret source | Vault path or CI/CD secret name |
| Config variable | `GITHUB_CATALOG_TOKEN` |
| Owner | Platform Engineering |
| Scope/permissions | Read repository contents |
| Consumers | Catalog, URL Reader, TechDocs |
| Environment | `production` |
| Expiration / rotation date | Tracked date from secret manager/provider |
| Last verified | Timestamp of most recent test |
| Rollback credential | Previous valid credential during transition window |
| Rotation status | `planned` / `prepared` / `deployed` / `verified` / `revoked` |

Never record secret values inside the inventory. Store only IDs, reference paths, owners, and governance metadata.

### 4.2. Finding credential consumers

Inspect relevant configuration areas and source code:

- `integrations.github`, `integrations.gitlab`, `integrations.bitbucketCloud`, or `integrations.bitbucketServer`;
- `auth.providers.github`/`gitlab`/`bitbucket` if SCM login is enabled;
- `events.modules.github` or webhook receiver configs;
- `scaffolder` and publish/fetch actions;
- Catalog providers/discovery;
- TechDocs builder/publisher;
- environment variables and secret references in CI/CD;
- custom plugins calling URL Reader, SCM APIs, or standalone API clients.

Search for configuration variables across repositories using code search tools, but never print secret values to terminals or logs. Record only variable names, referencing config files, and consumers.

### 4.3. Determining current permission scope

A credential that reads repositories does not necessarily have permission to create repositories or write workflows. Map permissions by task:

| Task | Permissions to evaluate |
| --- | --- |
| Read `catalog-info.yaml` from private repository | Read contents/repository |
| Discover repositories in organization | Read organization/repository metadata |
| Sync Users/Groups | Read organization members and profiles per provider |
| Create repository from template | Create repository and write contents |
| Create pull request | Pull request write |
| Write GitHub Actions workflows | Workflows write when templates generate workflows |
| Read TechDocs sources | Read repository contents |
| Receive webhooks | Secret used to verify signatures and event subscription config |

Never grant write permissions to a token used solely for Catalog reads. If one token currently serves multiple consumers with differing permission levels, consider splitting credentials by plugin or workload before rotating.

## 5. SCM integration configuration by provider

### 5.1. GitHub with Personal Access Token

Example GitHub read token configuration:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_INTEGRATION_TOKEN}
~~~

For GitHub Enterprise, matching `apiBaseUrl` and `rawBaseUrl` may be needed:

~~~yaml
integrations:
  github:
    - host: ghe.example.internal
      apiBaseUrl: https://ghe.example.internal/api/v3
      rawBaseUrl: https://ghe.example.internal/raw
      token: ${GHE_INTEGRATION_TOKEN}
~~~

PATs can be quick to deploy in a lab, yet still require minimum scopes, clear expiration, owners, and rotation procedures. Scopes should reflect features in use; reading components, reading organizational data, and publishing templates have different requirements.

When using fine-grained PATs, check repository access, organization approval, and exact per-operation permissions. Do not mechanically map classic PAT scope names onto fine-grained PATs.

### 5.2. GitHub App

For GitHub organizations, GitHub Apps are often well suited to server-side integrations because permissions are scoped per App installation with a clearer authorization model. Backstage can use App credentials as input for its credential provider.

Example integration configuration:

~~~yaml
integrations:
  github:
    - host: github.com
      apps:
        - appId: ${GITHUB_APP_ID}
          clientId: ${GITHUB_APP_CLIENT_ID}
          clientSecret: ${GITHUB_APP_CLIENT_SECRET}
          privateKey: ${GITHUB_APP_PRIVATE_KEY}
          webhookSecret: ${GITHUB_APP_WEBHOOK_SECRET}
~~~

A GitHub App uses its private key to sign a JWT and exchange it for short-lived installation access tokens. The credential provider fetches, caches, and refreshes tokens across their lifecycle.

Distinguish:

- App ID identifies the GitHub App.
- Client ID/Client Secret serve the App's OAuth flow.
- Private key signs JWTs to obtain installation tokens.
- Installation token is the repository-access credential issued per installation and App permissions.
- Webhook secret verifies webhook payloads.

Replacing a private key does not rotate the webhook secret. Changing the webhook secret does not rotate installation tokens. Manage them as separate credentials.

### 5.3. GitLab

Integration example:

~~~yaml
integrations:
  gitlab:
    - host: gitlab.com
      token: ${GITLAB_INTEGRATION_TOKEN}
~~~

For self-managed GitLab, declare the host and API base URL matching the actual instance.

GitLab tokens require appropriate scopes. Backstage integration docs specify required scopes depending on flows; some cases use `api`, `read_repository`, and `write_repository`. Determine minimum permissions based on the Catalog, discovery, and Scaffolder operations enabled by your organization.

### 5.4. Bitbucket Cloud

Example using an API token:

~~~yaml
integrations:
  bitbucketCloud:
    - username: ${BITBUCKET_USERNAME}
      token: ${BITBUCKET_API_TOKEN}
~~~

Current Backstage documentation recommends API tokens for Bitbucket Cloud configurations. App Passwords are a legacy mechanism; recent Backstage releases have shifted support along the App Password deprecation path. When rotating or upgrading, check your integration package version and prefer API tokens or appropriate OAuth client credentials.

Do not confuse a Bitbucket Cloud API token with an Atlassian Account API key; the two credential types are not interchangeable in this integration.

## 6. Rotating static PATs/tokens using the overlap model

This is the standard workflow when replacing a GitHub PAT or GitLab/Bitbucket token.

### 6.1. Prepare the new credential

1. Identify the owner and scopes of the current token.
2. Create a new token with the exact host, repository access, and required permissions.
3. Set expiration per organizational policy.
4. Store the new token in your secret manager or CI/CD secret store.
5. Keep the old token active during testing if there is no sign of compromise.
6. Record a non-sensitive fingerprint/identifier if supported by the provider; never record the raw token.

### 6.2. Switch configuration

Repository configuration should keep placeholders:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_INTEGRATION_TOKEN}
~~~

Update the value of secret `GITHUB_INTEGRATION_TOKEN` in the runtime environment. If using a secret manager, update the version or alias referenced by the workload. If using protected CI/CD variables, update the exact environment and job scope.

Never edit `app-config` to hardcode a real token string and commit it. Never expose tokens in frontend bundles, template parameters, task outputs, or logs.

### 6.3. Reload the backend

Static configured credentials are read at backend startup. After a secret changes externally, restart/redeploy the backend so the process picks up the new value, unless your application has a verified dynamic reload mechanism.

For multi-replica deployments:

1. Update the secret in the management source.
2. Execute a rolling restart or platform rollout.
3. Monitor each replica to verify it received the new version.
4. Confirm health/readiness and integration logs.
5. Test live requests against the SCM.

Do not restart only the frontend. Integration credentials are typically consumed by the backend.

### 6.4. Verify before revoking the old token

Run tests across dependent consumers:

- Read a file in a public repository and a file in a private repository.
- Refresh a Catalog entity sourced from Git.
- Run discovery or organization sync if configured.
- Preview and import a repository in Catalog Import.
- Run a test template to fetch a skeleton and publish to a lab repository.
- Build TechDocs from a private repository.
- Test custom plugins reading files/trees via URL Reader.
- Monitor 401, 403, 404, 429 errors, and rate limits.
- Confirm no requests still use the old token if the provider supports auditing.

Once critical checks PASS and logs show no remaining usage of the old credential, revoke the old token. If the old credential was exposed, prioritize revocation per incident response procedures and shorten or skip overlap; assess potential disruption during incident handling.

## 7. Rotating a GitHub App private key

A GitHub App uses a long-lived private key to generate JWTs and obtain short-lived installation tokens. Replacing the private key requires clear transition steps.

~~~mermaid
sequenceDiagram
  participant Ops as Operator
  participant GH as GitHub App
  participant Secret as Secret Manager
  participant BS as Backstage Backend
  participant Repo as GitHub Repository

  Ops->>GH: Generate new private key
  GH-->>Ops: Download new key
  Ops->>Secret: Store new key under new version
  Ops->>BS: Update secret reference / rollout
  BS->>GH: Sign JWT with new key
  GH-->>BS: Issue installation token
  BS->>Repo: Read or write per App permissions
  Repo-->>BS: Success response
  Ops->>GH: Revoke old private key
~~~

Recommended procedure:

1. Identify the App, organization installations, and current permissions.
2. Generate a new private key in GitHub App settings.
3. Store the new key in the secret manager, restricting who can read it.
4. Update the variable or secret reference used by Backstage.
5. Restart/redeploy the backend so the new config is loaded.
6. Verify the backend obtains installation tokens and reads permitted repositories.
7. Test features using the GitHub App: Catalog discovery, URL Reader, Scaffolder publish, and related plugins.
8. Revoke the old private key after confirming the transition.

If multiple Apps exist across multiple organizations, verify the right App is selected for the URL and organization. Having a new key does not ensure the App is installed in the organization or holds sufficient permissions for target repositories.

### 7.1. Installation tokens and private keys have different lifecycles

Installation tokens are generated from App credentials and are short-lived. The credential provider may cache and refresh tokens across their lifetime. Operators should never manually copy short-lived installation tokens into `app-config` as long-lived static tokens.

When a private key changes, already-issued tokens may remain valid until expiry or revocation per the provider's mechanism. However, the backend must be updated so subsequent token issuances use the new key. Do not wait until cached tokens expire before verifying.

### 7.2. Permissions to review

If an App only reads sources, it typically only needs corresponding contents and metadata read permissions. If an App publishes templates, it may need write contents, pull requests, administration to create repositories, workflows if writing GitHub Actions, or other permissions depending on actions.

Never expand App-wide permissions just to fix an uninvestigated 403 error. Check repository installations, organization approvals, permission change approvals, and the exact action first.

## 8. Rotating webhook secrets

Webhook secrets verify requests sent from an SCM to the Backstage Events backend. They are independent of PATs and GitHub App private keys.

Example configuration:

~~~yaml
events:
  modules:
    github:
      webhookSecret: ${GITHUB_WEBHOOK_SECRET}
~~~

If the secret in the GitHub webhook and the backend secret mismatch, payload signature verification fails and events may be rejected.

Change procedure:

1. Identify the webhook endpoint, event types, and secret source.
2. Prepare the new secret.
3. Schedule a coordinated cutover window between the SCM webhook configuration and backend.
4. Update the secret on both sides synchronously.
5. Restart/redeploy the backend if configs are loaded at startup.
6. Trigger a test delivery from the SCM and inspect the response.
7. Confirm push/repository events are received and processed.
8. Monitor failed deliveries, invalid signatures, and event backlogs.

Do not assume built-in receivers accept two webhook secrets simultaneously. Use dual-secret overlap only if a custom receiver has been explicitly designed, tested, and time-bounded for it. Otherwise, perform a coordinated cutover with a fallback plan to restore the old secret.

Webhook events can provide fast updates for Catalog discovery. When webhooks fail, Catalog may still update via polling/scheduled refresh if configured, though sync latency will differ. Check both webhook deliveries and periodic sync schedules.

## 9. Rotating OAuth client secrets and user-provided SCM credentials

### 9.1. Sign-in provider OAuth client secrets

Example:

~~~yaml
auth:
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
~~~

This credential serves OAuth user login. When rotating:

1. Generate or issue a new client secret on the OAuth App/provider.
2. Update the secret in the secret manager.
3. Reload the auth backend per your application's procedure.
4. Test sign-in, callback, and sign-in resolvers.
5. Verify new sessions work.
6. Revoke the old secret per provider policy.

Note that existing sessions may have independent lifecycles. Rotating a client secret does not necessarily terminate all active sessions. If user sessions/tokens are suspected compromised, execute separate session or token revocation procedures.

### 9.2. SCM user credentials and ScmAuthApi

`ScmAuthApi` provides a generic SCM authentication mechanism for frontend plugins. It can be used by Catalog Import and Scaffolder to obtain user credentials for the corresponding host.

This credential is not a server integration PAT. When a user's permissions expire or they revoke consent, operations requiring user credentials can fail even while backend integrations continue operating normally.

If enabled:

~~~yaml
scaffolder:
  requireScmUserCredentials: true
~~~

Backstage requires supported SCM actions to use credentials provided by the signed-in user. This shifts Scaffolder's dependencies: certain publish/fetch actions require user tokens instead of relying on backend integration credentials. Custom actions that do not accept user tokens are not automatically covered by this option.

After modifying OAuth providers or SCM user token flows, verify:

- Can users grant access for the right host?
- Does `ScmAuthApi` pick the right provider for repository URLs?
- Do tokens hold sufficient scopes/permissions for the operations?
- Are tokens passed safely to the right actions without appearing in frontend logs or task outputs?
- Do users with revoked consent receive clear error messages?

## 10. Backstage Connections Service and static configuration

Applications using the Connections Service can declare connections by host and auth method, for example:

~~~yaml
connections:
  - type: github
    title: GitHub production
    host: github.com
    auth:
      - method: token
        title: Catalog read token
        token: ${GITHUB_CATALOG_TOKEN}
        match:
          plugins:
            - catalog
~~~

The Connections Service supports host-based connection selection and restricting credentials per plugin via `match.plugins`. For instance, Catalog can see only a read-only token while Scaffolder uses another credential.

Keep in mind:

- The Connections Service manages static configurations and selects matching credentials.
- It does not automatically validate whether a token is expired.
- It does not automatically swap static tokens when an external secret changes.
- It does not automatically refresh/cache dynamic credentials.
- If a token is updated in the environment or secret manager, the running backend must be restarted to pick up the new value.
- For GitHub Apps, App config is bootstrap data; a dedicated credential provider fetches, caches, and refreshes installation tokens.

The Connections framework is marked experimental in Backstage documentation at the time of writing. Check your project version and matching docs before migrating from legacy `integrations` to the Connections Service. Do not declare both configs simultaneously for the same provider assuming per-host merging; precedence rules depend on config types and framework version.

## 11. Post-rotation impact verification by feature

Do not test a single API request and conclude the entire integration works. Verify each consumer per the table below.

| Test group | Scenario | Expected outcome |
| --- | --- | --- |
| SCM URL Reader | Read `README` or `catalog-info.yaml` in private repo | Backend reads content successfully |
| Catalog locations | Refresh an entity sourced from SCM | Entity updates with no new processing errors |
| Discovery provider | Trigger sync or wait for discovery cycle | New/updated repositories continue to be discovered |
| Organization provider | Sync Users/Groups/memberships | Organizational data continues updating |
| Catalog Import | Search repos and preview entity | Users can import per their permissions |
| Scaffolder fetch | Fetch skeleton from private repo | Fetch task succeeds |
| Scaffolder publish | Create repo or pull request in lab | Repository/PR created per granted permissions |
| TechDocs | Build docs from private repo | Source read and artifacts published |
| Webhook | Send push/repository test delivery | Receiver verifies and processes event |
| SCM user auth | User grants credential and executes action | OAuth/`ScmAuthApi` returns matching credential |
| Custom plugins | Read files/trees or call SCM API | No unexpected 401/403 errors |
| Rate limits | Load-test discovery/multi-repo reads | No abnormal rate limiting caused by new scopes or credentials |

### 11.1. Status code analysis

| Code/status | Common causes | How to investigate |
| --- | --- | --- |
| `401 Unauthorized` | Wrong, expired, revoked token, or wrong host | Check secret version, credential type, and host |
| `403 Forbidden` | Valid token but missing scope/permission, App not installed, or approval incomplete | Check scopes, repository access, org policies, and App permissions |
| `404 Not Found` | Repository/path missing or provider hides resources caller cannot access | Check URL, branch, path, and access permissions |
| `429 Too Many Requests` | Provider rate limit or quota | Check rate limit headers, caching, and discovery/retry frequency |
| Webhook signature invalid | Secret mismatch between SCM and receiver | Check secret versions on both sides and payload signature |
| Timeout / network error | DNS, proxy, TLS, firewall, or provider outage | Check connectivity from backend and network logs |
| Scaffolder action failed | Credential lacks write access or action requires user token | Check action, auth mode, scopes, and redacted task logs |

Never log `Authorization` headers or tokens for diagnostics. Correlate using request IDs, provider request IDs, credential reference names, secret versions, and timestamps.

## 12. Overall rotation workflow with rollback

~~~mermaid
flowchart TD
  A["Inventory credentials<br/>and consumers"] --> B["Create new credential<br/>minimum scope"]
  B --> C["Store new secret version"]
  C --> D["Update runtime reference"]
  D --> E["Restart / rollout backend"]
  E --> F["Smoke test every consumer"]
  F --> G{"All checks PASS?"}
  G -->|"No"| H["Rollback secret reference<br/>and re-rollout"]
  H --> I["Investigate root cause<br/>keep old credential"]
  G -->|"Yes"| J["Monitor logs / metrics"]
  J --> K["Revoke old credential"]
  K --> L["Update inventory<br/>and rotation evidence"]
~~~

### 12.1. Before changing

- Confirm credential owner, expiry, and scopes.
- Verify the old credential is still working and not suspected compromised.
- Identify consumers and a low-impact maintenance window.
- Prepare the new secret and rollback reference.
- Prepare tests for Catalog, Scaffolder, TechDocs, webhooks, and relevant plugins.

### 12.2. During the change

- Update the secret manager; never edit source code with secret values.
- Deploy the backend with the new secret version.
- Verify every replica loaded the right version.
- Run smoke tests immediately after rollout.
- Monitor provider errors, Catalog processing, Scaffolder tasks, and TechDocs builds.

### 12.3. During rollback

If the new credential fails and the old credential remains safe:

1. Restore the secret reference to the old version.
2. Restart/redeploy the backend.
3. Verify consumers recover.
4. Keep the new credential unused for investigation.
5. Investigate the failure cause: scope, host, permissions, format, App installation, or webhook mismatch.

If the old credential was compromised, never roll back to it merely to restore service. Use a newly fixed credential or another emergency procedure; prioritize revoking the compromised credential.

### 12.4. After completion

- Revoke the old token/private key/client secret at the provider.
- Delete unneeded copies from secret stores, CI variables, and local machines per policy.
- Check Git history, logs, build artifacts, and task outputs if the credential was ever exposed.
- Update the inventory, owner, expiry, and next rotation date.
- Save smoke test evidence and rollout results.
- Monitor at least one full discovery/TechDocs/Scaffolder cycle matching operational schedules.

## 13. Hands-on lab: rotating a GitHub integration token without disrupting Catalog

### Objective

Replace a GitHub token used to read private repositories. Verify Catalog, TechDocs, and Scaffolder after the backend picks up the new credential.

### Step 1 — Preparation

1. Create a private repository in a lab organization with `catalog-info.yaml` and a `docs` directory.
2. Create an old PAT with appropriate read-only permissions.
3. Store the old PAT in the secret manager under reference `GITHUB_INTEGRATION_TOKEN`.
4. Configure Backstage `integrations.github` using the corresponding environment variable.
5. Confirm Catalog reads the component and TechDocs reads the source.

### Step 2 — Inventory consumers

Record:

- host: `github.com`;
- secret reference: `GITHUB_INTEGRATION_TOKEN`;
- consumers: Catalog URL Reader, TechDocs, and repository-reading plugins;
- scope: read-only for the lab repository;
- owner: Platform Engineering;
- rollback version: currently active secret version.

If Scaffolder publish actions also use this credential, record required write permissions separately and evaluate whether to split tokens.

### Step 3 — Create new token

- Create a new PAT with the same repository scope and required permissions.
- Store it as a new version in the secret manager.
- Never write the token to files or logs.
- Check repository access and organization approvals.

### Step 4 — Switch backend

- Update the alias/secret reference for `GITHUB_INTEGRATION_TOKEN` to the new version.
- Perform a rolling restart of the backend.
- Confirm all replicas run with the new configuration.
- Inspect logs to confirm no configuration or authentication errors.

### Step 5 — Verify consumers

- Refresh the Catalog entity sourced from the private repository.
- Run the discovery provider if enabled.
- Build TechDocs for the component.
- Read files using URL Reader plugins or related features.
- If Scaffolder is enabled, run fetch and publish against a test repository.
- If webhooks are configured, send a test event and inspect the receiver.

### Step 6 — Revoke old token

Only after all required tests PASS:

- Revoke the old PAT.
- Query the Catalog again and confirm no new errors.
- Trigger one more TechDocs build or Scaffolder task if earlier cycles did not cover them.
- Update the inventory and save rotation results.

### Completion criteria

| Criterion | Evidence |
| --- | --- |
| New token has proper scopes | Permissions/repository access verified |
| Backend receives new version | Rollout complete across all replicas |
| Catalog operates | Entity refresh/discovery succeeds |
| TechDocs operates | Build reads private sources |
| Scaffolder operates | Fetch/publish works per credential mode |
| Webhooks operate | Test delivery verified if configured |
| Old token revoked | Provider confirms old token is inactive |
| No secret leakage | Logs, bundles, and task outputs contain no tokens |

## 14. Common mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Revoking old token before deploying new token | Catalog, TechDocs, or templates may break | Use overlap when old credential remains safe |
| Checking only the Catalog UI | Misses Scaffolder publish, TechDocs, and custom plugins | Verify against consumer inventory |
| Confusing OAuth client secret with integration token | Rotates wrong credential; error persists | Classify by auth flow and consumer |
| Rotating private key but forgetting backend rollout | Backend keeps using old config/key | Restart/redeploy and confirm every replica |
| Confusing installation token with App private key | Attempts to configure short-lived token as long-lived static secret | Use credential provider for App tokens |
| Changing webhook secret on one side only | Events rejected by signature validation | Perform synchronized cutover and send test delivery |
| Granting overly broad scopes to fix 403 | Expands blast radius if credential leaks | Determine minimum permissions per action |
| Assuming secret manager changes auto-apply in backend | Process retains stale static config | Verify reload mechanism; restart when needed |
| Sharing read and write tokens across all plugins | Hard to audit and expands blast radius | Separate credentials and scope by plugin/workload |
| Failing to check Enterprise hosts | Wrong credential selected or URL reader unreachable | Check `host`, `apiBaseUrl`, and `rawBaseUrl` |
| Overlooking user tokens | User OAuth consent expires while service token stays healthy | Check `ScmAuthApi` and user sign-in separately |

## 15. SCM credential governance checklist

- [ ] Maintain an inventory of all SCM and webhook credentials.
- [ ] Each credential has an owner, consumers, secret reference, scope, and expiry.
- [ ] Distinguish integration tokens, App private keys, OAuth client secrets, user tokens, and webhook secrets.
- [ ] Store credentials in a secret manager or secure runtime mechanism.
- [ ] Never commit secrets to `app-config`, templates, source code, or example files.
- [ ] Separate read and write tokens by need.
- [ ] Provision credentials only to plugins/workloads that require them.
- [ ] Maintain overlap, rollback, and revocation plans.
- [ ] Confirm backend loads the new version after secret changes.
- [ ] Verify Catalog, discovery, Catalog Import, Scaffolder, TechDocs, and custom plugins per actual configuration.
- [ ] Test webhooks after rotating webhook secrets.
- [ ] Verify user-provided SCM credentials separately from server integration tokens.
- [ ] Confirm logs contain no tokens, private keys, client secrets, or `Authorization` headers.
- [ ] Maintain an audit trail and next rotation schedule.
- [ ] Maintain an emergency procedure for compromised credentials without rolling back to a compromised credential.

## References

- [Backstage — Integrations](https://backstage.io/docs/integrations/): configuring SCM integrations at root `app-config` and providers.
- [Backstage — GitHub Locations](https://backstage.io/docs/integrations/github/locations/): tokens, hosts, API URLs, and scopes by task.
- [Backstage — GitHub Apps](https://backstage.io/docs/integrations/github/github-apps/): App ID, private key, installations, and permissions.
- [Backstage — GitHub Discovery](https://backstage.io/docs/integrations/github/discovery/): discovery provider and webhook events.
- [Backstage — GitLab Locations](https://backstage.io/docs/integrations/gitlab/locations/): configuring GitLab tokens and APIs.
- [Backstage — Bitbucket Cloud Locations](https://backstage.io/docs/integrations/bitbucketCloud/locations/): API tokens and OAuth credentials.
- [Backstage — URL Reader Service](https://backstage.io/docs/backend-system/core-services/url-reader/): backend reading files/trees via SCM integrations.
- [Backstage — ScmAuthApi](https://backstage.io/api/stable/interfaces/_backstage_integration-react.ScmAuthApi.html): obtaining credentials for SCM resources.
- [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/): SCM publish actions and `requireScmUserCredentials`.
- [Backstage — Connection Concepts](https://backstage.io/docs/backend-system/core-services/connections/concepts/): connection selection, plugin scoping, and credential lifecycle boundaries.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle governance.

> **Version note:** Integration configs, Connections Service, `ScmAuthApi`, and Scaffolder actions may vary by Backstage version. Examples use common integration configs; the Connections framework has experimental status in current documentation. Verify your pinned repository packages and version documentation before executing production rotations.
