# Protecting SCM Tokens, Signing Keys, Cloud Credentials, and Secrets in Configuration

## 1. Lesson Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage combines the **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** to build a self-service developer portal. The portal commonly connects to GitHub/GitLab, CI/CD systems, Kubernetes, and cloud providers. These integrations require tokens, private keys, webhook secrets, and cloud credentials. If those values are placed into Git, frontend bundles, logs, or container images, attackers can use them to read source code, modify repositories, publish forged artifacts, or access cloud infrastructure.

This lesson focuses on four categories of authentication material:

- **SCM tokens and GitHub App credentials:** allowing Backstage to read repositories, sync the Catalog, or publish projects from Software Templates.
- **Signing keys:** used to sign artifacts, container images, release manifests, or data requiring provenance proof.
- **Cloud credentials:** allowing the backend to access AWS, Azure, Google Cloud, or Kubernetes.
- **Secrets in configuration:** API keys, client secrets, webhook secrets, private keys, database passwords, and other sensitive values.

After this lesson, you will be able to:

1. Identify secrets and classify them by purpose, access scope, and impact level.
2. Remove secrets from source control and build artifacts.
3. Properly use a secret manager, environment injection, or mounted files with Backstage configuration.
4. Scope down SCM token permissions and prefer GitHub Apps when appropriate.
5. Protect signing keys using KMS/HSM or keyless signing workflows.
6. Use workload identity and short-lived credentials for cloud access.
7. Keep secrets in the backend, never exposing them in frontend config, Catalog metadata, or logs.
8. Design rotation, revocation, and incident response procedures when a secret is leaked.

## 2. What Is a Secret and Why Does Backstage Need to Protect It?

A secret is data that an unauthorized person or workload could use to impersonate an identity or bypass access controls. A secret often does not look like a traditional password. Tokens, private keys, certificate keys, webhook signing secrets, and cloud access keys are all sensitive credentials.

In Backstage, secrets can appear across multiple layers:

| Location | Example | Risk if exposed |
| --- | --- | --- |
| SCM integration | GitHub PAT, GitLab token, GitHub App private key | Reading or writing repositories, accessing organization |
| Authentication provider | OAuth client secret | Spoofing or tampering with authentication flows |
| Webhook | Webhook secret | Spoofing events from SCM/CI |
| Artifact signing | Private signing key | Signing forged artifacts or images |
| Cloud integration | AWS access key, service account key | Accessing cloud resources |
| Kubernetes | Kubeconfig, bearer token, service account token | Reading or modifying workloads/secrets in the cluster |
| Database | Password or connection string | Reading, modifying, or deleting Catalog/plugin data |
| Backend plugin | Internal system API key | Accessing data or performing actions on behalf of the plugin |

A secret can be copied and used outside the system that created it. Deleting a configuration line from a file does not revoke a credential; an exposed credential remains active until the provider revokes or expires it.

### 2.1. Impact Example

Suppose Backstage uses a GitHub token with repository write permissions so Software Templates can create projects:

1. The token is accidentally committed to `app-config.yaml`.
2. Someone with read access to the repository obtains the token.
3. The token is used from another machine to alter workflows or inject malicious code into the repository.
4. The pipeline trusts the repository and builds artifacts from the tampered code.

An SCM secret seemingly meant only for creating repositories can become an entry point into the software supply chain. Similarly, an exposed signing key lets attackers generate cryptographically valid signatures for forged artifacts; an exposed cloud key can extend the blast radius to production infrastructure.

## 3. Threat Model and Trust Boundaries

Before choosing how to store a secret, define:

- **Secret owner:** the team responsible for issuing, approving, rotating, and revoking the credential.
- **Secret consumer:** the backend plugin, worker, pipeline, or signing service that needs the credential.
- **Privilege:** which resources the credential can read, write, deploy, sign, or administer.
- **Exposure surface:** places the secret may pass through, such as environment, files, process memory, logs, traces, build artifacts, or the browser.
- **Lifetime:** how long the credential remains valid and whether it expires automatically.
- **Audit:** who retrieved the secret, when, from which workload, and what actions it performed.

A core principle is that secrets are granted only to components that genuinely need them. The Backstage frontend does not need to know a GitHub App private key or a cloud deploy credential. The browser should receive only public information required to render the UI and call protected APIs.

### 3.1. Risks Along the Secret Path

| Path | How secrets leak | Controls |
| --- | --- | --- |
| Source control | Commits, PRs, forks, or Git history | Secret scanning, pre-commit hooks, immediate revocation upon leak |
| Configuration | YAML committed or shared broadly | Secret manager, file mounts, environment references |
| Frontend | Wrong config visibility, bundle, or browser response | Backend-only visibility, never pass secrets to UI |
| Build/deploy | Docker layers, CI output, artifacts, or build args | Inject at runtime, never bake into images |
| Logs/traces | Logging config, headers, exceptions, or request bodies | Redaction, structured logging, test log output |
| Catalog/TechDocs | Annotations, entity YAML, or docs containing credentials | Store references/identifiers only, scan docs and metadata |
| Backup/support bundle | Backups, crash dumps, diagnostic archives | Encryption, access control, retention, and deletion procedures |

A secret manager reduces storage and distribution risks, but it does not automatically stop an application from logging secrets or sending them to the frontend. The entire path from issuance to revocation must be protected.

## 4. Managing Secrets in Backstage Configuration

Backstage stores default configuration in `app-config.yaml` and can use `app-config.local.yaml` for local overrides. Configuration files are usually stored in a repository, so only non-sensitive values or references to secrets should be committed. Add `app-config.local.yaml` and local credential files to `.gitignore`; if there is a separate build context, add them to `.dockerignore` to prevent packaging them into images.

Backstage supports:

- Environment variable substitution with `${VARIABLE_NAME}` syntax.
- `$env` to read an environment variable directly.
- `$file` to read the contents of a file.
- `$include` to load another configuration file.

Includes and environment substitutions are resolved when Backstage loads configuration at startup. Referenced environment variables must be present when the process starts; if missing, configuration values may fail to resolve properly. Changing environment variables or files after the process is running does not automatically update the active config; a restart/reload per the deployment mechanism is required.

### 4.1. Do Not Hard-Code Tokens in app-config.yaml

Avoid writing:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ghp_actual_personal_access_token
~~~

Instead, reference an environment variable:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

The backend deployment receives `GITHUB_TOKEN` from a secret manager or the environment's secret injection mechanism. Never store real values in the repository, committed `.env` files, Dockerfiles, build arguments, or container images.

Environment variables are a mechanism for passing secrets into a process, not a secret manager. Protect deployment manifests, process environment read permissions, shell history, diagnostic outputs, and CI/CD logs.

### 4.2. Reading Secrets from Mounted Files

If a secret manager or Vault Agent/External Secrets/CSI driver materializes files at runtime, Backstage can read them using `$file` or `$include`.

Example reading a PEM value:

~~~yaml
integrations:
  github:
    - host: github.com
      apps:
        - appId: 123456
          privateKey:
            $file: /run/secrets/github-app-private-key.pem
~~~

The example above illustrates reading a file for a single secret field. In a full GitHub App configuration, `clientSecret`, `webhookSecret`, and other credentials must also be provided through the secret store. Mounted files must have minimal read permissions for the user running Backstage; never place files inside image layers or publicly served directories.

`$include` can be used to separate a group of credentials from the main configuration file:

~~~yaml
integrations:
  github:
    - host: github.com
      apps:
        - $include: ./runtime-secrets/github-app.yaml
~~~

The included file must be provisioned by the deployment system and must not be committed to Git. `$include` paths are resolved relative to the source configuration file; verify working directories and mount paths inside containers.

### 4.3. Distinguishing Secret References from Secret Values

Safe to commit:

- Secret names in a secret manager.
- Environment variable names.
- Mount file paths.
- KMS key IDs or aliases.
- GitHub App names or cloud role names.
- Endpoint URLs containing no credentials.

Do not commit:

- Tokens or passwords.
- PEM private keys.
- Client secrets.
- Webhook signing secrets.
- Kubeconfigs containing credentials.
- JSON service account keys.
- Connection strings with usernames/passwords.

Example signing service config needing only a key reference:

~~~yaml
releaseSigning:
  provider: cloud-kms
  keyRef: projects/platform/locations/global/keyRings/releases/cryptoKeys/artifact-signing
~~~

This is an illustrative config for an internal plugin, not a built-in Backstage configuration key. `keyRef` identifies the key to use; the private key material remains inside KMS/HSM.

## 5. Config Schema and Secret Visibility

Backstage config schemas support visibility levels:

| Visibility | Meaning |
| --- | --- |
| `frontend` | Readable by both frontend and backend |
| `backend` | Readable only by backend; this is the default |
| `secret` | Readable only by backend and may be excluded from certain sensitive logs/contexts |

Marking secret fields in the schema helps Backstage handle sensitive configuration appropriately. It does not encrypt values in files, replace a secret manager, or revoke credentials automatically.

Example config interface for a plugin:

~~~ts
export interface Config {
  releaseSigning: {
    /**
     * Legacy signing key. Prefer a KMS key reference instead.
     * @visibility secret
     */
    privateKey?: string;

    /**
     * Identifier of the KMS key used by the signing service.
     */
    keyRef?: string;
  };
}
~~~

If a plugin needs a secret, explicitly declare its visibility as `secret`; if it is just non-sensitive backend configuration, use `backend`. Never mark a secret as `frontend` for convenience in React components. The frontend bundle and browser responses are public zones to any user who can access the application.

Check schemas and config documentation using the CLI:

~~~sh
yarn backstage-cli config:check
yarn backstage-cli config:docs
~~~

`config:check` helps detect invalid configuration against schemas; `config:docs` generates documentation for config keys in the workspace. Review the visibility of fields named `token`, `secret`, `privateKey`, `password`, `credential`, and `webhookSecret`.

## 6. Protecting SCM Tokens

SCM integration allows Backstage to read repositories, discover Catalog entities, load TechDocs, or publish projects from Software Templates. Credentials must be scoped accurately to each task.

### 6.1. Prefer GitHub Apps When Appropriate

A GitHub App is usually preferable to a shared organization Personal Access Token:

- Has a dedicated application identity, not tied to an employee's personal account.
- Can be restricted to installed repositories or organizations.
- Provides granular permissions by resource type and action.
- Backstage can generate/cache installation tokens according to the credential provider lifecycle.
- Reduces reliance on bot accounts or long-lived PATs.

GitHub App credentials may include:

- `appId`
- `clientId`
- `clientSecret`
- `privateKey`
- `webhookSecret` if webhooks are used

Sensitive values must come from a secret manager or runtime injection. Never commit credential files generated during GitHub App setup.

Example configuration referencing environment variables:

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
          allowedInstallationOwners:
            - my-business-shop
~~~

The organization name in `allowedInstallationOwners` is an example only. Configure the organization's actual installation owners and grant only required permissions in GitHub App settings.

### 6.2. When Personal Access Tokens Must Be Used

Some integrations or environments may not yet support GitHub Apps and require a PAT. In that case:

1. Use a managed machine/bot identity, not an engineer's personal PAT.
2. Choose the token type and minimal permissions for the task.
3. Separate repository-reading tokens from repository-creating or workflow-running tokens.
4. Restrict organizations/repositories if supported by the provider.
5. Set expirations and a rotation schedule.
6. Monitor audit logs, usage, and rate limits.
7. Revoke old tokens after verifying new tokens work.

GitHub scopes vary by need. Reading components from private repositories may require `repo`; reading organization data may require permissions such as `read:org`, `read:user`, or `user:email`; publishing templates may require repository write permissions and `workflow` if creating GitHub Actions workflows. These scopes can be quite broad with classic PATs, so evaluate GitHub App permissions before granting them.

### 6.3. Distinguishing Backend Integration Credentials from User Credentials

A backend integration credential typically represents the Backstage service or a GitHub App. Any request made with that credential carries the same application-level privileges.

A user credential represents the signed-in person and is used in delegated access flows. Never take a broad backend token and assume it equals a user's permissions. If an endpoint requires per-caller authorization, the plugin must use Backstage's auth/permission flows and enforce permissions on the backend.

### 6.4. Scoping SCM Credentials by Plugin

Do not give every plugin an organization-admin token if only one plugin needs that privilege. Separate:

- Source-reading tokens for Catalog ingestion.
- Repository-publishing credentials for Scaffolder.
- Webhook credentials for event verification.
- Bot credentials for specific automation.

If using the Backstage Connections framework, connections can be restricted to specific plugin consumers via `match.plugins` configuration. Current documentation marks Connections configuration as experimental; verify the Backstage version and stability level before adopting it in production. Plugin scoping controls which plugins receive static credentials; it does not grant permissions on GitHub or replace user authorization.

## 7. Protecting Signing Keys

Signing keys are high-value assets because signatures validate the origin and integrity of artifacts. If a private key leaks, attackers can sign forged images or releases to bypass downstream signature verification.

### 7.1. Distinguishing Private Keys and Public Keys

| Component | Shareable? | Purpose |
| --- | --- | --- |
| Private signing key | No | Create signatures |
| Public verification key | Yes | Verify signatures |
| Key ID/version | Yes | Identify the key used to sign or verify |
| Certificate/attestation | Yes, per policy | Bind identity and verification metadata |

Private keys must remain inside a controlled signing boundary. Public keys can be distributed to verification systems, provided recipients trust the authentic public key or certificate chain.

### 7.2. Prefer KMS or HSM

For signing keys affecting production:

- Create keys in an organization-approved cloud KMS or HSM.
- Set keys to non-exportable mode where supported.
- Grant `sign` permission strictly to the dedicated signing service; do not grant key management permissions to the Backstage runtime.
- Emit audit logs for signing operations, key versions, and calling principals.
- Restrict allowed data types/algorithms per policy.
- Keep verify permissions separate from sign permissions.
- Use separate keys by environment and purpose; do not share signing keys with TLS or GitHub Apps.

A Backstage plugin can send signing requests to a signing service using workload identity. The signing service calls KMS/HSM to perform the operation; private key material never enters `app-config.yaml`, the frontend, or Backstage process memory.

### 7.3. Keyless Signing

For artifact build workflows, keyless signing such as Sigstore Cosign can be used:

1. The CI workload obtains an OIDC identity token from a trusted provider.
2. The signing service verifies the issuer and identity claims.
3. An ephemeral signing key is bound to that identity.
4. The artifact is signed, and the signature bundle/certificate/transparency evidence is stored alongside the release.
5. Downstream verifies the signature and checks identity/issuer against policy.

Keyless does not mean skipping identity verification. Trust policies must restrict which repositories, workflows, branches, environments, or workloads are permitted to sign. Accepting any identity from an issuer allows an untrusted workflow to sign artifacts trusted downstream.

Example command illustrating blob signing with Sigstore:

~~~sh
cosign sign-blob --yes release-manifest.json --bundle release-manifest.sigstore.json
~~~

This command illustrates keyless signing in an environment configured with OIDC. For self-managed keys, Cosign also supports KMS and hardware tokens; avoid placing private key files in long-lived CI variables when KMS or keyless signing can be used.

### 7.4. Rotation and Verifying Legacy Signatures

Signing key rotation must preserve the ability to verify previously released artifacts:

1. Create a new key version and publish the corresponding public key/certificate.
2. Update the signing service to use the new key for new signatures.
3. Update verifiers to trust the new key during the transition window.
4. Retain the old public key to verify previously signed artifacts per retention policy.
5. Track signatures by key ID/version.
6. Revoke signing permission on the old key after transition completes.

If a key is compromised, assess the exposure window and artifacts signed with that key; certificates may need to be revoked, the key removed from trust policies, artifacts re-signed, and alerts sent to downstream consumers. Do not blindly delete historical public keys if valid previously released artifacts still need verification.

## 8. Protecting Cloud Credentials

The Backstage backend may need to access Kubernetes clusters, object storage, cloud APIs, or deployment services. Avoid storing long-lived access keys in `app-config.yaml` when the platform provides workload identity.

### 8.1. Prefer Workload Identity

Select the mechanism matching the runtime environment:

| Environment | Preferred mechanism |
| --- | --- |
| AWS workloads on EC2/ECS/EKS | IAM role bound to workload/Pod identity |
| AWS workloads outside AWS | OIDC federation or IAM Roles Anywhere where appropriate |
| Azure workloads | Managed Identity or Workload Identity |
| Google Cloud workloads on GCP | Attached service account / Workload Identity for GKE |
| Workloads outside GCP | Workload Identity Federation |
| CI/CD | OIDC federation from pipeline to cloud provider |

These mechanisms allow workloads to obtain short-lived credentials from verified identities rather than storing long-lived access keys or service account keys.

### 8.2. Constraining OIDC Trust Policies

When pipelines use OIDC:

- Trust only approved issuers.
- Restrict `audience` to the target cloud provider.
- Check claims such as repository, organization, branch, tag, workflow, environment, or subject.
- Prevent forked repositories or untrusted workflows from assuming production roles.
- Scope IAM roles by task and environment.
- Use short-lived tokens and audit token exchanges.

For example, GitHub Actions needs `id-token: write` to request an OIDC token. This permission allows the job to request the token; by itself it grants no write permissions to cloud resources. The cloud provider must still verify trust conditions and role policies before issuing an access token.

### 8.3. When Static Cloud Keys Are Unavoidable

Some legacy SDKs or systems may not yet support federation. When no alternative exists:

1. Create a dedicated service identity for Backstage or each plugin.
2. Grant access only to required resources and APIs.
3. Store keys in a secret manager.
4. Inject at runtime via environment or mounted files.
5. Set expirations, a rotation schedule, and an owner.
6. Enable audit logging for credential usage.
7. Maintain an emergency revocation procedure.
8. Plan a migration path to workload identity.

Do not use a cloud administrator key for a backend plugin that only needs to read cluster status or download objects. Separate read, deploy, and admin roles to minimize blast radius.

## 9. Kubernetes Credentials and Per-User Access

Backstage's Kubernetes plugin has two primary authentication models:

- **Server-side providers:** the Backstage backend uses a credential to access the cluster. Users signed in to the portal can view data that the server-side credential is permitted to read.
- **Client-side providers:** each user authenticates to the cluster with their own identity; access depends on the user's Kubernetes RBAC.

With a server-side identity, an overly broad service account allows multiple Backstage users to view the same scope of workloads. This is not per-user authorization.

When using server-side providers:

- Grant ClusterRoles/Roles with only `get`, `list`, `watch` on resources required for display if read-only observation is the goal.
- Restrict namespaces/clusters and avoid `create`, `update`, `delete`, `secrets` permissions unless required.
- Use separate credentials per cluster or trust boundary.
- Protect tokens/kubeconfigs via secret manager or workload identity.
- Carefully evaluate plugins that expose logs, `exec`, or sensitive resources.

When users require individual cluster permissions, choose a client-side provider and authenticate users through cluster-supported mechanisms. Never place personal kubeconfigs into Catalog entities or shared app configs.

## 10. Preventing Secret Leaks via Frontend, Catalog, and TechDocs

`app-config.yaml` is shared between frontend and backend. Only keys marked with frontend visibility are delivered to the frontend; secrets must stay on the backend.

Never place credentials in:

- React components or frontend plugin config.
- `app.extensions` or public config.
- Catalog entity annotations/labels.
- Software Template parameters written to output repositories.
- TechDocs pages, Markdown, code samples, or screenshots.
- URL query strings or HTTP responses.
- Error messages, stack traces, or structured logs.

Catalog annotations should store only non-sensitive identifiers or references, such as a secret name in a secret manager or a cloud role name. Never store secret values in annotations, because Catalog metadata can be read via APIs and viewed by many users.

### 10.1. Secret References in Entity Metadata

Safer example:

~~~yaml
metadata:
  annotations:
    platform.example.com/deploy-role: backstage-release-reader
    platform.example.com/secret-reference: secret://platform/release-insights/github-app
~~~

The annotations above are illustrative internal conventions. The backend plugin must verify the caller's permissions before resolving any secret reference; knowing a secret's name does not grant permission to read the secret.

### 10.2. Never Log Config or Request Headers

Avoid:

~~~ts
logger.info('Loaded app config', {
  githubToken: config.getString('integrations.github.0.token'),
});
~~~

Log non-sensitive metadata instead:

~~~ts
logger.info('GitHub integration configured', {
  host: 'github.com',
  authMethod: 'app',
});
~~~

Do not log `Authorization`, `Cookie`, `privateKey`, `clientSecret`, unredacted webhook payloads, or entire config objects. When debugging is needed, log the secret reference/key ID, provider, scope, expiry, and correlation ID—never the secret value.

## 11. Managing the Secret Lifecycle

Secrets require a lifecycle from creation to destruction:

~~~mermaid
flowchart LR
  A["Create<br/>owner + least privilege"] --> B["Store<br/>secret manager / KMS"]
  B --> C["Deliver<br/>runtime identity"]
  C --> D["Use<br/>audit + no logging"]
  D --> E["Rotate / renew"]
  E --> C
  D --> F["Revoke / expire"]
  F --> G["Remove old copies<br/>and verify"]
~~~

### 11.1. Secret Inventory

Never record secret values in the inventory. Store only governance metadata:

| Field | Example |
| --- | --- |
| Secret ID | `github-app-prod-private-key` |
| Purpose | GitHub App authentication |
| Owner | Platform Engineering |
| Consumer | Catalog backend |
| Scope | Read repositories in approved orgs |
| Storage | Vault / cloud secret manager |
| Delivery | Mounted file |
| Expiration/rotation | Per credential policy |
| Last rotated | Most recent rotation date |
| Emergency revoke | Provider console/API and on-call owner |

### 11.2. Scheduled Rotation

Scheduled rotation shortens the window during which a leaked credential remains usable. Exact intervals depend on credential type, automated rotation support, risk level, and organizational requirements; do not apply the same cycle to every secret.

Standard rotation workflow:

1. Create a new credential in the provider.
2. Grant minimal permissions and store it in the secret manager.
3. Update the reference/environment/file mount for Backstage.
4. Roll out or restart the backend per the active config loading mechanism.
5. Verify the integration works using the new credential.
6. Revoke the old credential.
7. Review audit logs and confirm no consumers still use the old credential.
8. Update the inventory and rotation record.

If the provider supports overlapping two credentials, keep the old credential briefly during transition to avoid downtime. For signing keys, update verifiers/trust stores before or at the exact moment the new key starts signing.

### 11.3. Emergency Rotation Upon Exposure

When a secret leak is detected:

1. **Contain:** identify the secret ID, credential type, privileges, and scope of potentially affected resources.
2. **Revoke:** immediately revoke the exposed credential per the incident process; do not wait for deployment to finish before revoking if active exploitation risk exists.
3. **Rotate:** create a new credential with minimal permissions and update consumers.
4. **Invalidate:** clear token caches/sessions if supported by the provider; restart workloads as needed to purge old values from memory.
5. **Investigate:** inspect audit logs, repository history, CI logs, artifacts, images, and outbound activity.
6. **Remove copies:** purge secrets from files, images, artifacts, and logs per retention policy; rewrite Git history if necessary, but never treat history rewriting as a substitute for revocation.
7. **Verify:** confirm the old credential no longer works and the new credential functions properly.
8. **Review:** update the incident report, root cause, and preventive measures.

Never merely delete a secret from the latest commit. If the token remains valid, anyone who copied it can continue using it.

## 12. Secret Scanning and CI/CD Controls

To prevent secrets from entering repositories or artifacts:

- Enable secret scanning on the SCM if supported by the provider.
- Use pre-commit scanners to catch secrets prior to committing.
- Run scanners in CI across diffs and repository history per policy.
- Scan container images, package artifacts, and deployment manifests.
- Block merges/releases when real secrets are detected.
- Never print secret values in scanner or pipeline logs.
- Maintain a reviewed false-positive suppression workflow; never disable scanning repository-wide.
- Scan TechDocs, Catalog YAML, and Software Template outputs as well.

Locations to check:

| Asset | Check for |
| --- | --- |
| Git repository | Tokens, private keys, `.env`, kubeconfigs, credential JSONs |
| Container image | ENV vars, layer files, copied configs, build artifacts |
| CI/CD logs | Shell traces, debug output, action inputs, exceptions |
| Helm/Kubernetes manifests | Literal Secrets, ConfigMaps accidentally holding credentials |
| Backstage config | Tokens, passwords, `privateKey`, `clientSecret` |
| TechDocs/Templates | Real sample credentials, tokens in screenshots or generated files |
| Backup/diagnostic bundle | Config dumps, crash dumps, environment snapshots |

## 13. Secure Implementation Example for DEVOPS_BACKSTAGE

Suppose the portal has three needs: reading GitHub repositories, signing release manifests, and reading Kubernetes workload status.

| Need | Identity | Credential storage | Permissions |
| --- | --- | --- | --- |
| Catalog reads SCM | GitHub App | Secret manager, runtime injection | Read-only on required repos/orgs |
| Publish repository | Separate GitHub App or isolated token | Secret manager | Create repos and workflows per template |
| Sign release | Signing service workload identity | KMS/HSM | Sign-only on release key |
| Read Kubernetes | Pod workload identity or client-side user auth | Cloud identity provider | Read-only on approved clusters/namespaces |

Workflow:

1. Platform creates a GitHub App with permissions strictly to read source for the Catalog.
2. App private key and client secret are stored in the secret manager, never committed.
3. Backend receives credentials via environment variables or mounted files at startup.
4. Config schema marks sensitive fields as `secret`; nothing is exposed via frontend.
5. Release pipeline acquires an OIDC token to call the signing service.
6. Signing service uses a KMS/HSM key and logs audit events tied to release identity.
7. Kubernetes integration uses workload identity and read-only RBAC, or client-side auth when per-user permissions are needed.
8. CI scans source, images, manifests, and TechDocs for secrets.
9. Rotation runbooks specify the owner, re-issuance steps, testing, and revocation for each credential.

This architecture separates SCM read rights, publish rights, signing rights, and cluster read rights. If one credential leaks, the impact is contained to the function that credential represents.

## 14. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Backstage reports missing `GITHUB_TOKEN` variable | Secret not injected into backend process or variable name mismatch | Check deployment secret mapping and restart backend |
| GitHub integration returns 401 | Token expired, revoked, or private key/App config invalid | Check credential status, App installation, and audit logs |
| GitHub returns 403 | Token lacks permission/scope or violates policy | Identify required API and grant minimal permissions |
| App config loads but secret appears on frontend | Config schema marked `frontend` or frontend fetches secret directly | Change visibility to `secret`/`backend`, inspect browser bundle and responses |
| GitHub App fails to mint installation token | App not installed on org/repo or wrong key/client secret | Check App ID, installation owner, private key, and permissions |
| Secret file not found in container | Wrong mount path or include path | Verify runtime mount and relative config path |
| Secret updated but backend still uses old value | Config is loaded at startup | Restart/roll out or use an explicitly designed refreshable secret provider |
| Cloud API returns AccessDenied | Workload identity trust or IAM role too narrow/wrong principal | Check OIDC claims, audience, role binding, and resource policy |
| All users see the same Kubernetes workloads | Backend is using a shared server-side identity | Review auth model; switch to client-side if user-specific access is needed |
| Signature verification fails after rotation | Verifier doesn't trust new public key/cert yet or wrong key ID | Update trust bundle and inspect signing metadata |
| Signing service rejects request | Caller lacks sign permission or key policy misconfigured | Check workload identity, KMS IAM, and audit logs |
| Scanner finds secret in Git history | Old secret remains in commit history | Revoke/rotate first, then remediate history and artifacts per incident policy |
| Secret written to logs | Debug output or exception contains config/headers | Disable sensitive logging, add redaction, handle log retention, and rotate credential |

### Investigation Procedure

1. Identify the secret ID and credential type; do not ask the reporter to send the secret value.
2. Check secret store, expiry, version, and access policy.
3. Verify the actual consumer: plugin, backend process, pipeline, or signing service.
4. Inspect redacted logs and provider audit logs.
5. Check config schema visibility and runtime injection.
6. Verify effective permissions in SCM/cloud/Kubernetes.
7. If secret exposure is suspected, revoke/rotate before continuing debugging.
8. Confirm the old credential no longer works and update the inventory.

## 15. Hands-On Exercise

**Scenario:** DEVOPS_BACKSTAGE uses a GitHub PAT with write permissions for both Catalog repository reading and Scaffolder project publishing. The backend also uses a JSON service account key to access Google Cloud, while the release pipeline stores a private signing key in a CI secret. During debugging, the entire app config was printed to logs.

**Requirements:**

1. Build an inventory for the PAT, Google service account key, signing key, and OAuth client secret.
2. Classify consumer, owner, privilege, storage, expiry, and revocation procedure.
3. Design a dedicated read-only GitHub App for the Catalog.
4. Create a separate publish credential for Scaffolder with minimal permissions.
5. Move secrets out of `app-config.yaml` into a secret manager and runtime injection.
6. Mark sensitive config fields with `@visibility secret`.
7. Replace the service account key with Workload Identity Federation if supported by the environment.
8. Move the private signing key to KMS/HSM or keyless signing.
9. Ensure frontend, Catalog annotations, and TechDocs contain no secret values.
10. Add secret scanning across Git, CI logs, container images, and template outputs.
11. Build a rotation runbook and practice revoking an old credential in staging.
12. Write an incident response plan for detecting a token committed to Git.

**Completion criteria:** No real credentials in repositories/images/logs/frontend; every credential has a clear owner and privilege scope; cloud access uses short-lived identities where possible; signing keys are protected by KMS/HSM or keyless flows; old tokens can be revoked with verified test evidence.

## 16. Pre-Production Checklist

- [ ] Secret inventory created storing references only, never secret values.
- [ ] No tokens, passwords, private keys, kubeconfigs, or service account JSONs committed.
- [ ] `app-config.yaml` contains only non-sensitive config or secret references.
- [ ] `app-config.local.yaml` and runtime secret files are excluded from version control.
- [ ] Secrets are provisioned via secret manager or workload identity.
- [ ] Config schemas mark secrets as `secret`, not `frontend`.
- [ ] `backstage-cli config:check` executed and config docs reviewed.
- [ ] GitHub Apps/PATs have least-privilege scopes per consumer.
- [ ] SCM read and publish credentials are separated when needed.
- [ ] GitHub App private keys and client secrets are protected separately.
- [ ] Signing private keys reside in KMS/HSM or keyless workflows where appropriate.
- [ ] Signing service holds sign-only permission on required keys.
- [ ] Public verification keys/trust policies have update and retention procedures.
- [ ] Cloud workloads use managed identity/OIDC federation where feasible.
- [ ] OIDC trust policies constrain issuer, audience, and workload claims.
- [ ] Kubernetes server-side credentials have minimal RBAC; shared identity semantics are understood.
- [ ] No secrets written to logs, traces, error responses, or diagnostic bundles.
- [ ] Catalog annotations, TechDocs, and Software Templates contain no secret values.
- [ ] Secret scanning runs on source, CI, images, and artifacts.
- [ ] Rotation schedule, owner, auditing, and emergency revocation procedures are in place.
- [ ] Rotation/revocation tested in staging.
- [ ] Incident runbook exists for leaked secrets.

## 17. Key Takeaways

Secrets are credentials representing real access privileges and must be managed from creation through revocation. Backstage supports referencing secrets via environment variables, `$env`, `$file`, and `$include`, but configuration is loaded at startup and these mechanisms do not replace a secret manager. Keep SCM tokens and GitHub App private keys on the backend; use GitHub Apps or minimally scoped tokens. Keep signing private keys in KMS/HSM or use keyless signing with OIDC identities. Use workload identity and short-lived cloud credentials instead of static access keys whenever possible. Never place secrets into the frontend, Catalog, TechDocs, build artifacts, or logs. Every credential needs an owner, least-privilege scope, auditing, rotation, and an emergency revocation process to protect the DEVOPS_BACKSTAGE supply chain.

## References

- [Backstage — Integrations](https://backstage.io/docs/integrations/)
- [Backstage — Writing Configuration Files](https://backstage.io/docs/conf/writing/)
- [Backstage — Defining Configuration for your Plugin](https://backstage.io/docs/conf/defining/)
- [Backstage — GitHub Locations and Token Scopes](https://backstage.io/docs/integrations/github/locations/)
- [Backstage — GitHub Apps](https://backstage.io/docs/next/integrations/github/github-apps/)
- [Backstage — Kubernetes Authentication](https://backstage.io/docs/features/kubernetes/authentication/)
- [Backstage — Auth Service](https://backstage.io/docs/next/backend-system/core-services/auth/)
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [OWASP — Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html)
- [Sigstore — Signing Blobs and Files](https://docs.sigstore.dev/cosign/signing/signing_with_blobs/)
- [Google Cloud — Workload Identity Federation](https://cloud.google.com/iam/docs/workload-identity-federation)
- [GitHub — Configuring OpenID Connect in Cloud Providers](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-cloud-providers)
