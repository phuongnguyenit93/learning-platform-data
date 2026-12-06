# Secret Rotation, Access Revocation, and Incident Response Drills

## Lesson Objectives

After this lesson, you will be able to:

- Identify the types of secrets and credentials used by Backstage.
- Build an inventory showing where each secret is used across plugins, providers, pipelines, and environments.
- Store secrets in a secret manager or runtime environment, keeping them out of Git, the frontend, and logs.
- Rotate tokens, OAuth client secrets, integration credentials, and signing keys through a controlled process.
- Revoke privileges for users, service accounts, plugins, and integrated systems when no longer needed or upon signs of compromise.
- Understand the limitations of revoking Backstage offline sessions and the lifetime of already-issued access tokens.
- Distinguish Backstage user authentication, permission policies, and service-to-service authentication.
- Coordinate containment, eradication, recovery, and lessons learned when a secret leaks.
- Run tabletop exercises and technical drills for DEVOPS_BACKSTAGE.

## 1. Why Manage the Secret Lifecycle?

DEVOPS_BACKSTAGE connects the Software Catalog, Software Templates, TechDocs, Git providers, CI/CD, monitoring, incident management, and internal services. These integrations need credentials to authenticate with target systems. If a broadly privileged token leaks, someone could read repositories, create or modify resources, run workflows, access operational data, or invoke APIs on Backstage's behalf.

Secret management consists of four continuous activities:

1. **Creation and provisioning:** issue a dedicated credential for a single purpose, grant least privilege, and deliver it to the exact workload.
2. **Rotation:** replace the old credential with a new one before expiration or on a governance schedule.
3. **Revocation:** disable credentials or access rights when no longer needed or upon signs of compromise.
4. **Expiration and auditing:** track expiration dates, usage history, owners, and all modifications.

Scheduled rotation shortens the window during which a stolen credential remains usable. When signs of compromise appear, revocation must take priority based on risk; never wait for the next scheduled rotation window.

## 2. Understanding Backstage Security Boundaries

Backstage has distinct component categories and credentials. Before rotating a secret, know which flow that credential protects and who can use it.

### 2.1. Common Credential Categories

| Category | Examples in DEVOPS_BACKSTAGE | Where managed |
| --- | --- | --- |
| OAuth/OIDC client secret | Client secret used by the Auth plugin to exchange tokens with the identity provider. | Identity provider and backend secret manager. |
| SCM integration credential | GitHub PAT, GitHub App private key, GitLab token, or Bitbucket credential. | Git provider and secret manager. |
| External access token | Token for CI/CD or webhooks calling the Backstage backend. | Caller's secret manager and `backend.auth.externalAccess` config. |
| Backend service credential | Credential used by a backend plugin to call internal system APIs. | Auth Service or secret manager depending on integration mechanism. |
| Static plugin signing key | Private key for plugin-to-plugin auth in specialized architectures. | Secret manager and `backend.auth.pluginKeyStore` config. |
| Infrastructure credential | Database password, object storage key, Kubernetes credential. | Infrastructure secret manager or workload identity. |
| User refresh token | Offline session stored by Auth backend to issue new access tokens. | Auth backend database and revocation flow. |
| Backstage signing key | Key used by Auth backend to sign user tokens. | Auth plugin key management mechanism. |

Never consolidate all credentials into one shared token. For example, a token meant only for Catalog reads must not have permission to create repositories or run workflows. Production, staging, and development credentials should also be separated.

### 2.2. Backstage Tokens and External Secrets Are Different

The Backstage Auth plugin issues short-lived user tokens. Signing keys for the Auth plugin rotate continuously and are unique per installation. Operators do not need to manually copy signing keys across installations or schedule manual rotation for this default mechanism.

Backend plugins also use a service-to-service token signing mechanism. Under the default setup, each plugin publishes a public key so destination plugins can verify tokens. If a static key store is deployed in specialized architectures, operators must manage rotation manually per key configuration.

OAuth client secrets, GitHub tokens, external access tokens, and database credentials belong to external systems or deployment configs. They have independent lifecycles and require corresponding rotation/revocation procedures.

### 2.3. Authentication Does Not Replace Authorization

Authentication answers who a user or service is. Authorization decides what that identity may do and on which resources.

The Backstage Threat Model notes that signed-in users can typically access broad information and operations. When granular permissions are required, organizations must enable and configure the Permission Framework, and backend plugins must enforce the permissions they declare.

Therefore, access revocation must inspect all of these simultaneously:

- Accounts and groups in the identity provider.
- User/Group entities and ownership in the Catalog.
- Backstage sessions and tokens.
- Permission policies and resource rights.
- Credentials/service accounts on target systems.

Merely hiding a button on the frontend or removing a link in the Catalog does not revoke API access.

## 3. Building an Inventory and Managing Secret Storage

### 3.1. Creating a Secret Inventory

Every secret needs a minimal record:

| Field | Information to record |
| --- | --- |
| Secret ID | Identifier containing no secret value. |
| Purpose | What the credential is used for. |
| Owner | Responsible team or service. |
| Consumer | Which backend plugin, deployment, workflow, or system uses it. |
| Provider | GitHub, GitLab, OIDC provider, database, cloud, or internal API. |
| Scope | Repositories, organizations, APIs, environments, or granted permissions. |
| Storage | Secret manager, Kubernetes Secret, workload identity, or runtime source. |
| Created/rotated/expiry | Creation timestamp, last rotation date, and expiration date. |
| Rotation procedure | How to mint the new credential, update consumers, and revoke the old one. |
| Dependencies | Workloads that must be updated together. |
| Incident contact | Group notified if the credential leaks. |

Never store secret values in inventories, tickets, wikis, or spreadsheets. Record only secret IDs, secret manager paths, and operational metadata.

### 3.2. Storing Secrets Outside Source Control

Backstage configures integrations via YAML, yet sensitive values must be loaded from environment variables or a secret manager. Example:

```yaml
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
```

Environment variables in this example are provided to the backend process via Kubernetes Secrets, Vault, a cloud secret manager, or an equivalent mechanism. The YAML file holds only variable reference names; never commit real values.

Rules:

- Never put secrets in committed `app-config.yaml`, `catalog-info.yaml`, TechDocs, frontend config, or source code.
- Never put secrets in URL query strings, Catalog annotations, logs, error messages, or telemetry attributes.
- Never reuse the same token across multiple plugins or environments.
- Restrict which users and workloads can read the secret manager.
- Enable audit logging for read, update, delete, and create operations on secrets.
- Set expirations when supported by providers and monitor upcoming expirations.

Backstage can load configuration from files and environment variables. However, config changes for some providers/integrations are not hot-reloaded; the backend must restart to load new credentials.

### 3.3. Prefer Narrowly Scoped, Short-Lived Credentials

For GitHub organizations, GitHub Apps usually offer cleaner permission models and higher rate limits than a bot account paired with a broad PAT. Grant only permissions actually needed—for instance, reading repositories requires only `Contents` read-only and `Metadata` read-only. Template publishing tasks require corresponding write permissions.

When PATs must still be used:

- Issue separate tokens per consumer.
- Pick the narrowest fine-grained scope/repository access.
- Set an expiration.
- Document the owner and workflow responsible for rotation.
- Immediately revoke the old token after verifying consumers switched to the new token.

For CI/CD calling Backstage, create a separate external access entry for each caller or workload. Configure `accessRestrictions` to restrict target plugins and enforce permissions when endpoints integrate the Permission Framework.

Example:

```yaml
backend:
  auth:
    externalAccess:
      - type: static
        options:
          token: ${RUNBOOKS_CI_TOKEN}
          subject: runbooks-ci-publisher
        accessRestrictions:
          - plugin: events
```

If `accessRestrictions` is omitted, a static access entry can access functionality across all plugins. Never share one global admin token across all pipelines.

## 4. Safe Secret Rotation Procedures

### 4.1. Scheduled Rotation vs. Emergency Rotation

Scheduled rotation replaces credentials prior to expiration or on an approved cadence. Emergency rotation is triggered when:

- A token appears in Git, logs, tickets, screenshots, or frontend bundles.
- Anomalous logins or API calls occur.
- A highly privileged employee departs or a device is lost.
- A secret manager, CI runner, build artifact, or server shows signs of compromise.
- A provider notifies that a credential was exposed or revoked.

In emergency rotation, prioritize invalidating the exposed credential and limiting blast radius. Brief downtime may be acceptable if the provider does not support two active credentials simultaneously.

### 4.2. Rotation Sequence with Overlap

When a provider allows two credentials to remain valid simultaneously during transition, follow this order:

1. Identify secret ID, consumers, privileges, and owner.
2. Create the new credential with minimal required scope.
3. Store the new credential in the secret manager and update runtime references.
4. Deploy/restart the backend or workloads needing the new credential.
5. Verify all replicas and consumers are using the new credential.
6. Check API calls, integration lookups, scheduled tasks, and auth error logs.
7. Revoke the old credential at the provider.
8. Verify the old credential no longer works and audit logs record the revocation.
9. Update the inventory, rotation date, and runbook.

Never revoke the old credential immediately after updating only one pod. When running multiple replicas, confirm every replica loaded the new value.

### 4.3. When Providers Do Not Support Overlap

Some providers allow only one active client secret or private key at a time. In that case:

- Pick a change window with on-call coverage and rollback readiness.
- Stage the new value in the secret manager.
- Identify exact backends/plugins requiring restarts.
- Update credentials at the provider and runtime in the provider's required sequence.
- Verify callback URLs, scopes, app installations, and endpoints after the swap.
- Have a recovery plan ready if the new credential fails.

Never assume every OAuth provider supports two concurrent client secrets. Verify overlap support, grace periods, and revocation mechanics for that specific provider.

### 4.4. Updating Backstage After Changing Credentials

Backstage Connections Service manages endpoint configurations and static credentials. It does not automatically check whether tokens remain valid, refresh static tokens, or reload secret values changed outside the running process.

When rotating static credentials in `connections` or `integrations`:

1. Update the environment's configuration source.
2. Update the referenced secret.
3. Restart the backend so the service loads and re-checks all connections.
4. Test a lookup against the provider via the consuming plugin.

If multiple configuration files declare a `connections` array, the array in the higher-precedence source replaces the entire lower-precedence array. Retain the full list of needed connections in override files.

On Kubernetes, updating a Secret mounted as environment variables does not automatically change the environment of already-running processes. Roll out/restart pods so the backend receives the new value.

### 4.5. Rotating GitHub App Credentials

GitHub Apps separate the application's private key from short-lived installation access tokens:

- The private key is a long-lived credential requiring storage and rotation in a secret manager.
- Installation tokens are issued per app installation with short lifetimes; credential providers can mint fresh ones as needed.
- To rotate the private key, add a new key via GitHub App workflows, update the backend, confirm fresh installation tokens succeed, then delete the old key.
- If the app is compromised, revoke keys, uninstall the app, or narrow app permissions depending on incident scope.

Do not confuse a GitHub App's private key with an installation token. Deleting a short-lived expired token leaves an exposed private key able to mint new tokens.

## 5. Revoking Privileges and Credentials

### 5.1. Revoking User Access

When an employee leaves, changes teams, or an account shows signs of takeover:

1. Disable the account or login session at the identity provider.
2. Revoke sessions at the identity provider if supported.
3. Remove the user from privileged groups/roles.
4. Update User/Group entities and memberships in the Catalog from authoritative organizational sources.
5. Revoke Backstage offline sessions if enabled.
6. Check permissions in the Permission Framework and target systems.
7. Revoke personal PATs, SSH keys, API keys, or tokens in Git providers/cloud/CI if owned by the user.
8. Audit recent activity of that identity and any service credentials the user could access.

Removing a User entity from the Catalog can cause the Auth backend to deny session refreshes when tokens refresh, unless `dangerouslyDisableCatalogPresenceCheck` is enabled. However, do not treat this as instant revocation for all existing access tokens.

### 5.2. Revoking All Offline Sessions of a User

Backstage provides the endpoint:

```http
POST /api/auth/v1/offline-sessions/revoke
Content-Type: application/json

{
  "userEntityRef": "user:default/example.user"
}
```

This endpoint accepts only service credentials. The service calling it must enforce its own authorization—for example, allowing only an authenticated admin service to execute this operation. Each revocation is recorded as an audit event; the response includes the count of revoked sessions.

Offline access is disabled by default. When `auth.experimentalRefreshToken.enabled` is turned on, refresh tokens are managed as sessions in the Auth backend database. Users/clients can revoke their own refresh tokens via `/api/auth/v1/revoke`; admin services can revoke all offline sessions for a user via the endpoint above.

**Important limitation:** revoking sessions prevents clients from minting new access tokens. Already-issued access tokens remain valid until expiration. To shrink this window, configure an appropriate `auth.backstageTokenExpiration` lifetime and simultaneously disable the account at the identity provider.

### 5.3. Revoking CI/CD External Access Tokens

When a token in `backend.auth.externalAccess` leaks:

- Identify subject, caller, target plugin, and granted privileges.
- Revoke the token in the secret/caller management system.
- Mint a new token with the narrowest required scope.
- Update the pipeline secret and Backstage configuration.
- Restart the backend to load the new static token.
- Remove the old entry from `externalAccess`.
- Verify requests using the old token are rejected and the new token reaches only permitted plugins.

With static access tokens, omitting `accessRestrictions` lets callers access every plugin. After an incident, audit all restrictions rather than swapping only the token value.

### 5.4. Revoking Service-to-Service Credentials

Under default configuration, Backstage automatically generates and publishes signing keys for each backend plugin; keys rotate continuously. Custom static keys are unnecessary unless specialized architecture dictates otherwise.

If a system uses `backend.auth.pluginKeyStore.type: static`, the key array supports ordered rotation:

- The first entry signs new tokens.
- Subsequent entries remain valid for verifying tokens signed with old keys.
- Prepend the new key pair at the front of the list and keep old public keys during transition.
- Deploy the identical key set config across all backend nodes.
- Once old tokens expire and all nodes use the new key, remove old public keys from verification. Old private keys are no longer required for verification.

Do not delete old public keys the instant a new key is added, as sibling nodes may still receive tokens signed with the old key.

### 5.5. Revoking Plugin and Service Account Privileges

Backstage plugins running on the same host or sharing databases generally lack security isolation from one another. When a plugin is suspected of compromise:

- Halt deployments or disable the plugin per operational procedures.
- Audit database, cache, filesystem, network, and secret access reachable by the plugin.
- Revoke external credentials used by the plugin.
- Evaluate moving the plugin to a dedicated service/database if real security boundaries are needed.
- Inspect packages, dependencies, build artifacts, and release origins.

Never assume removing a plugin from navigation revokes its privileges. Backend plugins remain active and handle requests as long as their packages stay registered in the backend.

## 6. Controlling Authorization in Backstage

### 6.1. Enable the Permission Framework

Authentication verifies identity; the Permission Framework governs actions. Backstage supports policies based on RBAC, ABAC, or custom logic. Policies return `ALLOW`/`DENY`; backend plugins enforce permissions on endpoints and resources.

Example configuration enabling the permission framework:

```yaml
permission:
  enabled: true
```

Audit the workspace's default policy. Some starter templates initialize an allow-all policy for development; this is not a production policy. Replace it with an appropriate policy, confirm each plugin integrates permissions, and test backend APIs directly.

### 6.2. Principles When Revoking Access

- Revoke group memberships at the identity source first, then verify synchronization into the Catalog.
- Check whether policies read memberships from the Catalog or claims from the identity provider.
- Revoke privileges at target providers; Backstage permissions do not revoke GitHub/Cloud roles.
- Verify API routes, Scaffolder tasks, Catalog mutations, and plugin endpoints.
- Apply deny-by-default to sensitive actions where supported by policies and plugins.
- Never use one admin-privileged service token to serve all frontend requests.

### 6.3. Auditing Sign-In Resolvers and Identity Mapping

Sign-in resolvers determine which external identities map to Backstage users. Misconfigured or overly permissive resolvers can allow unauthorized accounts to sign in as another internal user.

Enable only needed providers and minimal resolvers. When changing emails, usernames, or group mappings, verify identifier stability and ensure no account can impersonate another user via user-editable metadata.

## 7. Incident Response Procedure for Leaked Secrets

The procedure below provides concrete operational steps for credential incidents. It maps onto NIST CSF 2.0: Govern, Identify, and Protect support readiness; Detect, Respond, and Recover form active response; Improvement uses drill and incident findings to update controls.

### 7.1. Triage and Confirmation

When a potential secret leak is detected, record:

- Secret ID and credential type; never copy the secret value into tickets.
- Detection source: Git scan, CI logs, alert, provider audit, or user report.
- Earliest possible exposure timestamp and detection timestamp.
- Affected consumers, scopes, privileges, and resources.
- Whether the credential may have been used by another caller.
- Log/audit sources requiring preservation.

Assess severity based on the secret's privileges and evidence of use. A read-only token for a public repository carries a different impact than an organization-admin token able to create repositories or touch production.

### 7.2. Containment

The immediate priority is stopping the exposed credential from enabling further unauthorized access:

1. Revoke or disable the credential at the provider.
2. Disable the user/service account or app installation if needed.
3. Block callers or restrict target plugins/APIs.
4. Pause pipelines, scheduled tasks, or integrations that might keep using the credential.
5. Preserve audit logs, access logs, CI logs, and relevant metadata; run in parallel with revocation when possible and never delay containment waiting to collect every piece of evidence.
6. Notify the incident commander, platform owner, security, and target system owners.

If a credential holds broad rights or shows anomalous usage, containment may need to occur before full investigation finishes.

### 7.3. Eradication and Rotation

- Mint a new credential from a trusted provider with least privilege.
- Update the secret manager and consumers.
- Remove the secret from current files/configs, build artifacts, CI variables, and accessible storage.
- Search for copies in Git history, forks, logs, caches, artifacts, and backups.
- Remediate Git history via a dedicated rewrite process if required; rewriting history never substitutes for credential revocation.
- Check whether plugins, workflows, or packages were tampered with to harvest the new secret.

Never pass the new secret through the same channel that leaked the old one. Never send tokens in public chat or paste them into logs for quick testing.

### 7.4. Recovery

- Restore integrations using the new credential.
- Run smoke tests from Backstage to providers.
- Confirm every backend replica received the updated configuration.
- Re-run interrupted jobs with verified inputs.
- Verify Catalog sync, Scaffolder, TechDocs, Search, and relevant DevOps plugins.
- Monitor `401`/`403` errors, anomalous requests, and any activity from the old credential.
- Reopen permissions or pipelines only after owner and incident commander sign-off.

### 7.5. Lessons Learned

After the incident is contained:

- Identify root cause and the secret's leak path.
- Measure time from detection to revocation and recovery.
- Identify which audit logs existed or were missing and which alerts failed to fire.
- Update the secret inventory, rotation schedule, and runbooks.
- Add secret scanning across pull requests, CI, and repository history.
- Tighten scopes, expirations, access restrictions, and ownership.
- Record corrective action items with assigned owners and due dates.

## 8. Incident Response Drills

### 8.1. Drill Objectives

Drills test more than technical commands. The team must demonstrate it can detect, decide, revoke, rotate, recover, and notify the right stakeholders within acceptable timeframes.

Roles:

| Role | Responsibility |
| --- | --- |
| Incident commander | Coordinates, sets severity, and prioritizes containment. |
| Security responder | Assesses credential, investigates audits, and verifies revocation. |
| Backstage operator | Updates configs, secrets, rollouts, and verifies plugins. |
| Provider owner | Revokes credentials at Git/IdP/cloud/CI providers. |
| Service owner | Assesses impact on plugins, pipelines, and services. |
| Scribe | Records timeline, decisions, evidence, and action items. |

### 8.2. Scenario A: GitHub Token Committed to Repository

**Situation:** Secret scanning detects a GitHub integration token in a commit inside the Backstage config repository.

Team actions required:

1. Determine whether the token belongs to a GitHub user, PAT, or GitHub App.
2. Locate repositories, workflows, and plugins using the token.
3. Revoke the token on GitHub and audit API activity since suspected exposure.
4. Create a new credential with minimal scope.
5. Update the secret manager, roll out the backend, and test GitHub integration.
6. Clean copies from Git history, forks, logs, and artifacts.
7. Verify the old token is rejected and the new token holds no excess rights.

**Facilitation prompts:** Who holds authority to revoke the token? Is a GitHub App or replacement token available? How do we verify all replicas loaded the new secret? Do any workflows use the same token without appearing in the inventory?

### 8.3. Scenario B: Operator Account Compromised

**Situation:** Anomalous sign-in alerts fire for an operator account holding Backstage admin and secret manager access.

Team actions required:

1. Disable the account and revoke sessions at the identity provider.
2. Revoke Backstage offline sessions if enabled.
3. Inspect remaining lifetimes of issued access tokens and recent API calls.
4. Strip admin rights/group memberships and verify Catalog/permission policies.
5. Identify which secrets the account could read; rotate potentially accessed credentials.
6. Audit changes to configs, plugins, permission policies, secret manager, and deployments during the relevant timeframe.
7. Restore privileges to a clean account via standard access re-provisioning.

**Facilitation prompts:** Who can call the offline-session revocation endpoint? Is that endpoint exposed to regular users? How does the team handle already-issued access tokens before expiration?

### 8.4. Scenario C: Overly Broad CI Token Leaked

**Situation:** A pipeline token calling Backstage is discovered in build logs. The token is declared in `backend.auth.externalAccess` without `accessRestrictions`.

Team actions required:

1. Identify the token's subject, pipeline, and effective privileges.
2. Disable the token in the CI secret store and revoke its entry in Backstage.
3. Inspect audit logs across all plugins reachable by the token.
4. Mint a new token with a dedicated subject and restrictions targeting only required plugins/permissions.
5. Update the CI secret, Backstage config, and restart the backend.
6. Verify the old token is rejected and the new token fails against plugins outside the allowlist.
7. Add log masking and secret scanning to logs/pipelines.

### 8.5. Post-Drill Evaluation

| Metric | How measured |
| --- | --- |
| Time to detect | From simulated secret leak to alert creation. |
| Time to revoke | From incident confirmation to provider confirming credential invalidation. |
| Time to rotate | From starting new credential issuance until all consumers use the new credential. |
| Coverage | Percentage of consumers, replicas, and target systems accurately identified. |
| Blast radius | Number of plugins, repositories, resources, and environments reachable. |
| Audit completeness | Ability to determine who used the secret, when, from where, and what actions ran. |
| Recovery time | Time to restore core functionality after containment. |

Set target times aligned with organizational risk appetite. Document gaps in detection, approvals, or permissions that slowed revocation.

## 9. Routine Audits and Monitoring

### 9.1. Secret Inventory Checks

- [ ] Every production credential has an owner and consumer.
- [ ] Expiration dates or rotation policies exist.
- [ ] Secrets hold least-privilege scope.
- [ ] No orphan credentials or unused consumers exist.
- [ ] Revocation runbooks and incident contacts exist.
- [ ] Audit evidence exists for create, read, update, and revoke operations.

### 9.2. Backstage Checks

- [ ] Only necessary auth providers are enabled.
- [ ] Sign-in resolvers map identities stably and reject unauthorized users.
- [ ] Permission Framework is enabled and non-dev policies are no longer allow-all.
- [ ] Sensitive plugin endpoints enforce permissions on the backend.
- [ ] Static external access entries include `accessRestrictions`.
- [ ] `backend.auth.dangerouslyDisableDefaultAuthPolicy` is not enabled in production.
- [ ] No secrets reside in frontend bundles or broadly shared proxy headers.
- [ ] Git integrations use GitHub Apps or narrowly scoped, expiring tokens.
- [ ] Backend config changes roll out under change control.
- [ ] Secret scanning runs across Git, CI logs, and artifacts.

### 9.3. Recommended Alerts

- Secrets approaching expiration without a rotation plan.
- Requests continuing to use a revoked credential.
- Anomalous bursts of `401`/`403` from a subject/service account.
- New tokens minted or scopes expanded outside change windows.
- Changes to permission policies, auth providers, or `externalAccess`.
- Secrets read by workloads or principals outside the inventory.
- New plugins installed or dependencies receiving security advisories.

Never log secret values for investigative convenience. Audit logs should capture secret ID, caller, action, resource, timestamp, outcome, and correlation ID.

## 10. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Backend still uses old token after secret manager update | Process has not reloaded environment/config. | Roll out/restart backend and verify every replica. |
| GitHub integration returns `401` after rotation | New token invalid, expired, or issued for wrong host. | Check provider, host, scope, and secret reference. |
| GitHub integration returns `403` | Token valid yet lacks repository/org permission. | Grant minimal required permissions and verify app installation. |
| OAuth sign-in fails after rotating client secret | Provider config not restarted or new secret mismatches client ID. | Check auth provider config and restart backend. |
| Some replicas fail verifying old plugin tokens | Static key set inconsistent or old public key removed too early. | Deploy identical key array across nodes; retain old public key through transition. |
| User still calls API after offline session revocation | Already-issued access token has not expired yet. | Disable user at IdP, check token expiry, and shorten lifetime appropriately. |
| Offline-session revoke returns `401` | Request lacks service credentials. | Call from an authorized backend service with service credentials. |
| Offline-session revoke returns `403` | Valid caller yet wrapper endpoint denies admin execution. | Check caller service authorization and audit logs. |
| CI token still calls other plugins | External access entry lacks `accessRestrictions` or restriction too broad. | Revoke token and restrict by plugin/permission. |
| User deleted from Catalog yet session still works | Session has not refreshed or presence check disabled. | Check config and revoke offline sessions; let existing access tokens expire per TTL. |
| User left group yet retains privileges | Group membership or permission policy out of sync. | Check identity resolver, Catalog provider, policies, and target provider permissions. |
| Secret appears in logs | Logger writes sensitive headers, config, or URLs. | Stop log propagation, rotate credential, and add redaction. |
| Secret deleted from Git yet still in use | Credential never revoked or copies exist in forks/artifacts. | Revoke at provider; locate all copies and inspect audits. |
| Integration breaks after updating connections | Config array overwritten by higher-priority file or incompatible auth method. | Inspect full connection list, consumers, and restart backend. |

## 11. Hands-On Exercise: Rotation and Revocation Drill for DEVOPS_BACKSTAGE

### Prompt

DEVOPS_BACKSTAGE has three simulated credentials:

- A GitHub integration token with read-only access to the runbook repository.
- A CI external access token restricted to calling only the `events` plugin.
- An operator's user offline session.

Practice rotation and revocation in a lab environment using test tokens—never use production credentials.

### Step 1. Prepare Inventory

- Record secret ID, owner, consumer, scope, and storage location.
- Identify which provider holds revocation authority.
- Document steps to update config and restart the backend.
- Identify who is authorized to approve and perform the operation.

### Step 2. Rotate the GitHub Integration Token

- Create a new test token with read-only access to the runbook repository.
- Place the token into the secret manager/environment variable.
- Update config references.
- Restart the backend and verify repository reading.
- Revoke the old token and confirm the old token is rejected.

### Step 3. Scope Down CI External Access

- Create a dedicated test static token.
- Declare a recognizable `subject`.
- Restrict access to the `events` plugin.
- Call a permitted endpoint and a disallowed endpoint.
- Confirm out-of-restriction endpoints return a denial error.
- Revoke the token and verify the old token no longer works.

### Step 4. Revoke Offline Sessions

- Use a test user holding an offline session.
- Call the admin service endpoint to revoke all sessions for the user.
- Check `revokedCount` and audit events.
- Confirm the refresh token can no longer mint new access tokens.
- Observe the remaining lifetime of previously issued access tokens.

### Step 5. Run Incident Drill

- Simulate a secret leaked in logs.
- Record detection timestamp.
- Revoke the credential at the provider.
- Mint a new credential, update runtime, and verify.
- Document timeline, actors, and evidence.
- Conduct a review to spot gaps in inventory, alerts, and admin permissions.

### Completion Criteria

- [ ] Inventory documented for all three test credentials.
- [ ] New GitHub token holds minimal scope and backend loaded it.
- [ ] Old GitHub token revoked at the provider.
- [ ] CI token calls only the `events` plugin.
- [ ] Old CI token is rejected after revocation.
- [ ] Test user's offline sessions are revoked.
- [ ] Team understands already-issued access tokens stay valid until expiry.
- [ ] No secrets appear in Git, logs, or frontend.
- [ ] Audit evidence and timeline captured for all operations.
- [ ] Action items and owners assigned post-drill.

### Self-Check Questions

**1. How does rotation differ from revocation?**

Rotation replaces an active credential with a new one. Revocation invalidates an old credential so it can no longer grant access.

**2. Why inventory secrets before rotating?**

To know consumers, owners, scopes, and dependencies—preventing missed replicas or pipelines still using the old credential.

**3. Why create the new credential before revoking the old one during scheduled rotation?**

When the provider supports overlap, this allows updating and testing consumers before revoking the old credential, minimizing disruption. For exposed credentials, emergency revocation takes priority.

**4. Does Backstage automatically rotate all integration secrets?**

No. Default Auth signing keys rotate continuously; integration tokens, OAuth client secrets, external access tokens, and database credentials follow separate procedures at providers/secret managers.

**5. Why is updating a token in the secret manager insufficient?**

The backend may still hold the old value in process memory. Reload/restart per configuration mechanics and verify all replicas.

**6. Does revoking offline sessions immediately invalidate existing access tokens?**

No. It prevents refresh tokens from minting new access tokens; already-issued access tokens remain valid until expiration.

**7. Why do static external access tokens require `accessRestrictions`?**

Without restrictions, the token can invoke any functionality across any plugin. Restrictions contain blast radius if the token leaks.

**8. Must operators manually rotate default plugin-to-plugin signing keys?**

No. Backstage's default mechanism manages and continuously rotates keys automatically. Only static key stores in specialized architectures require manual operator rotation.

**9. Does the Permission Framework replace revoking GitHub tokens?**

No. The Permission Framework governs actions inside Backstage; GitHub credentials must be revoked on GitHub.

**10. Why run drills rather than merely writing runbooks?**

Drills prove responders can locate the exact secret, revoke it in the right place, update consumers, verify permissions, and recover within target timelines.

## References

- [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/): trust boundaries, operator responsibilities, authentication, permissions, plugin isolation, and secret handling.
- [Backstage — Offline Access](https://backstage.io/docs/auth/offline-access/): refresh sessions, session revocation, audit events, and access token lifetimes.
- [Backstage — Service-to-Service Auth](https://backstage.io/docs/auth/service-to-service-auth/): plugin signing keys, static key rotation, external static tokens, and `accessRestrictions`.
- [Backstage — Authentication](https://backstage.io/docs/auth/): user identities, sign-in providers, and delegated access.
- [Backstage — GitHub Apps](https://backstage.io/docs/integrations/github/github-apps/): permission model and GitHub App integration.
- [Backstage — Connections](https://backstage.io/docs/backend-system/core-services/connections/configuring-connections/): updating credentials, restarting backend, and connection configuration.
- [Backstage — Permission Overview](https://backstage.io/docs/permissions/overview/): authorization in Backstage.
- [Backstage — Permission Concepts](https://backstage.io/docs/permissions/concepts/): policy decisions, enforcement, and resource permissions.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle, rotation, revocation, auditing, and incident response.
- [NIST — SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final): incident response recommendations aligned with Cybersecurity Framework 2.0.

## Conclusion

Secret rotation and access revocation in DEVOPS_BACKSTAGE rely on an accurate inventory of credentials, owners, consumers, and access scopes. Secrets belong outside source control, with least-privilege scopes, verified rollout updates, and revocation at the issuing provider. Backstage automatically rotates default Auth signing keys and supports offline session revocation, yet already-issued access tokens remain valid until expiration. The Permission Framework governs actions within the portal; it does not replace revoking credentials at Git, CI, cloud, or identity providers. Regular drills enable teams to validate detection, revocation, rotation, and recovery times before real incidents occur.
