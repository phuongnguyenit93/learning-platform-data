# Providing Credentials Using the CI Platform's Secret Store

## 1. Objectives and Principles

CI/CD pipelines frequently need to access Sonatype Nexus Repository to download dependencies, publish packages, push container images, or download release artifacts. Jobs must have credentials matching the repository and granted permissions.

Credentials may be a username/password, token, user token, or a mechanism provided by an identity provider depending on the Nexus version and authentication realm. Regardless of type, the pipeline needs to retrieve secrets from a managed secret store, provide them only to the jobs that need them, and avoid writing secrets into source code, logs, caches, or artifacts.

This lesson guides providing credentials using the CI platform's secret store for Maven, npm, NuGet, Docker/OCI, and HTTP clients.

**Scope:** Examples use Nexus Repository 3 and common CI platforms. Secret names, interfaces, syntax, and credential mechanisms depend on the CI platform, Nexus version/edition, and authentication realm. Hostnames, repositories, and accounts are illustrative; do not use real credentials in examples.

## 2. Secret Store and Runtime Injection

Distinguish between:

| Concept | Role | Example |
| --- | --- | --- |
| Secret store | Store and manage credential lifecycle | CI secret manager, organization vault, cloud secret manager |
| Secret value | Protected authentication data | Password, access token, client secret |
| Runtime injection | Provide values to a running job | Masked environment variable, credential binding, temporary file, credential provider |

The secret store protects data at rest and manages access permissions. Runtime injection delivers values into the right process/job when needed. Do not leave long-lived copies in repositories, images, caches, or workspaces after a job.

```mermaid
flowchart TD
    A["Create dedicated identity in Nexus"] --> B["Assign minimum repository permissions"]
    B --> C["Store credential in CI secret manager"]
    C --> D["Authorize pipeline/job to read secret"]
    D --> E["Inject at runtime"]
    E --> F["Maven / npm / NuGet / Docker / HTTP"]
    F --> G["Nexus Repository"]
    E --> H["Redacted audit logs"]
    H --> I["Rotate / revoke / review"]
```

A secret manager does not automatically create Nexus permissions. Nexus still requires the right identity, authentication method, and role/privilege. Log masking does not replace least privilege and output controls.

## 3. Identifying Required Credentials

Do not create a single shared admin account for all pipelines. Identify the workflow and minimum required permissions.

| Workflow | Repository Access | Typical Permissions Required |
| --- | --- | --- |
| Build downloading Maven/npm/NuGet dependencies | Approved group/proxy endpoint | Required read/browse |
| CI publishing Maven release | Hosted Maven repository | Read dependencies and deploy to the right repository |
| CI publishing npm package | npm hosted repository | Publish package |
| CI pushing container image | Docker hosted/registry connector | Push to the right namespace; pull base image if needed |
| Release downloading Raw artifact | Specific Raw repository | Read |
| Release uploading Raw bundle | Raw hosted repository | Scoped upload/write |
| Admin automation | Repository/config administration | Grant only if the task truly requires it |

Separate credentials by environment, read/publish, repository format/team, pipeline identity, and interactive users vs. automated machines.

Illustrative account names:

```text
nexus-ci-maven-read
nexus-ci-maven-publish-payments
nexus-ci-npm-publish-ui
nexus-ci-docker-push-payments
nexus-release-raw-read
```

Real accounts need an owner, purpose, creation date, rotation/expiry, and revocation procedure.

## 4. Designing Permissions on Nexus

Before placing credentials into CI:
1. Create a dedicated service account or token identity according to Nexus/auth realm capabilities.
2. Assign a role with read or upload privileges on the exact repository.
3. Do not assign delete, manage repository, or administer security if not needed.
4. Check effective permissions, including direct roles, group mappings, and anonymous access.
5. Test both allowed and denied operations.
6. Record the owner and revocation procedure in the inventory.

For example: a build job downloading dependencies via `maven-all` needs read; a release job publishing `payment-api` only needs deploy to `maven-releases`. A credential that can delete any repository or alter users/roles creates a large blast radius.

Nexus may use user tokens, LDAP/SSO, or external identities depending on version/realm. Creation methods and scopes depend on documented features; do not assume all tokens have the same expiration or permissions.

## 5. Creating and Storing Secrets in CI

1. Create credentials in Nexus/identity provider per policy.
2. Place the username/token/password into the CI secret store or integrated vault.
3. Use descriptive names indicating purpose, environment, and scope; do not embed secrets in names.
4. Restrict which projects, repositories, environments, branches, or deployment contexts are allowed to read them.
5. Require approval for production secrets if supported by the platform.
6. Test masking/redaction using non-sensitive test values.
7. Record owner, expiry/rotation, and revocation plan.

Do not store secrets in workflow YAML, Dockerfiles, Maven POMs, committed `.npmrc`/`NuGet.Config`/`settings.xml` files, build artifacts, test reports, caches, image layers, tickets, chats, READMEs, shell history, or screenshots.

Secrets can be injected via environment variables, temporary files, or credential providers. Choose mechanisms that minimize exposure via process listings, diagnostic dumps, and workspaces.

## 6. Scoping Secret Access

Secrets are granted only to jobs that truly need them. Use project, environment, protected branch/tag, deployment approval, or reusable pipeline scoping mechanisms according to platform policy.

### 6.1. Untrusted Branches and Pull Requests

Do not grant production publish credentials to pipelines from forks or untrusted pull requests. Contributors can modify workflows/scripts to exfiltrate secrets if the job is granted access.

For PR pipelines:
- Run builds/tests without Nexus write credentials whenever possible.
- If private dependencies are needed, grant a limited read-only credential and only to approved PR sources.
- Do not run arbitrary scripts from forks in jobs with production secrets.
- Separate validation workflows from release/publish workflows.
- Grant publish credentials only after protected branches/tags, reviews, and approvals.
- Check reusable workflows and trigger permissions.

Masked variables do not prevent exfiltration: a job with permission to read a secret can send it over the network or encode it before printing.

### 6.2. Environments and Self-Hosted Runners

Production credentials should be tied to protected environments and approvals. Jobs that only download artifacts do not need publish credentials.

Self-managed runners can retain workspaces, caches, processes, or files after a job. Use ephemeral runners or verified cleanup. Do not share machines across different trust domains with sensitive credentials without isolation. Restrict the agent's OS account permissions and control network egress.

## 7. Secure Environment Variable Injection

Illustrative variable names:

```text
NEXUS_USERNAME
NEXUS_PASSWORD
NEXUS_TOKEN
NEXUS_MAVEN_READ_USER
NEXUS_MAVEN_READ_TOKEN
```

The CI platform maps secrets to step/job environment variables. Do not put literal values in YAML, do not echo secrets, do not dump the entire environment, and do not enable shell tracing (`set -x`) in steps with credentials. Limit variable scope to the exact step.

Some tools accept credentials via environment variables, while others require configuration files. Avoid placing tokens in command arguments where process lists, debug output, or CI audits might record them. Prefer stdin, credential providers, or temporary files with strict permissions.

### 7.1. Temporary Credential Files

When a client requires files such as Maven `settings.xml` or NuGet config:
- Generate from a template containing no secrets.
- Write using CI secret variables/credential bindings.
- Use a dedicated temporary directory readable only by the runner account.
- Do not upload the file as an artifact.
- Do not cache a workspace containing that file.
- Delete after the job, even if a step fails.
- Do not print file contents to logs.

On Linux, use `umask` to restrict permissions before writing. On Windows runners, set appropriate ACLs for the service account. Cleanup is an added layer; ephemeral workspaces and access control remain important.

## 8. Maven: Credentials via settings.xml

Maven matches repositories/servers with `<server><id>` in `settings.xml`. The project POM or mirror config defines the repository/mirror ID; the corresponding credentials live in runtime settings.

Template without secrets:

```xml
<settings>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_MAVEN_USER}</username>
      <password>${env.NEXUS_MAVEN_TOKEN}</password>
    </server>
  </servers>
</settings>
```

Environment placeholders in the example must be substituted according to the interpolation supported by the Maven version; verify with actual Maven settings and auth schemes. Nexus user tokens may have separate usernames/passwords; do not treat an arbitrary token as a password if the realm does not support it.

Place the runtime file in a dedicated location and invoke Maven with the settings option (usually `-s` or `--settings`). Ensure the server ID matches the repository/mirror ID Maven actually uses. Do not commit settings containing secrets.

### 8.1. Verifying Maven Credentials

- Verify effective settings/mirrors without printing secrets.
- Check that the server ID matches the repository/mirror ID exactly.
- Test resolving dependencies from Nexus using read credentials.
- Test deploying to hosted using publish credentials in a separate job.
- Confirm read credentials cannot deploy.
- Be careful with Maven debug (`-X`), as it can expose sensitive configurations/URLs.

## 9. npm: Token in Runtime .npmrc

npm registry auth is typically configured in `.npmrc`. Example template:

```text
registry=https://nexus.example.org/repository/npm-all/
//nexus.example.org/repository/npm-all/:_authToken=${NEXUS_NPM_TOKEN}
always-auth=true
```

The auth path must match the registry host/path that npm uses. Depending on npm version and Nexus authentication, `always-auth`, scope-specific registries, or different auth entries may be needed. Do not commit tokens into the project `.npmrc`.

Create the runtime `.npmrc` in a temporary workspace/job directory; ensure the file is not cached/uploaded. `NPM_CONFIG_USERCONFIG` can be used to point npm to a separate config if supported by the platform. Check the effective registry with `npm config get registry`; do not dump configs containing tokens.

### 9.1. Separating Install and Publish

- Install: read-only token and approved group/proxy registry.
- Publish: credential with publish permission to the npm hosted repository.
- Do not publish to a group/proxy unless product/documentation specifies a supported workflow.
- Check package scope/namespace to avoid dependency confusion.
- Use exact versions and lockfiles for releases.

Do not cache `.npmrc`, the home directory, or the workspace if the file contains tokens. Caching package content can be useful, but keep package data separate from credential configs.

## 10. NuGet: Credential Provider and NuGet.Config

NuGet can obtain credentials via a credential provider, environment/CI integration, or `NuGet.Config` depending on the feed/client. Prefer providers supported by Nexus/the feed and the CI platform.

Example `NuGet.Config` declaring only the source:

```xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="nexus" value="https://nexus.example.org/repository/nuget-all/v3/index.json" />
  </packageSources>
</configuration>
```

Supply credentials via an appropriate provider/secret mechanism. If generating a config containing credentials is unavoidable:
- Use a temporary file; do not commit it.
- Verify encryption/credential support of the OS and client.
- Do not assume encrypted configs work across different runners.
- Restrict file ACLs.
- Delete after the job and redact logs.

### 10.1. Restore and Push Use Separate Identities

Restore needs feed read. Push needs hosted repository write. Use separate accounts/secrets:
- `dotnet restore` from the group feed with read credentials.
- `dotnet nuget push` only in the publish workflow.
- Read credentials are denied when pushing.
- Publish credentials have no unnecessary admin/delete permissions.

Do not add out-of-policy public sources to bypass auth errors; check source mappings and Nexus group membership.

## 11. Docker/OCI: Registry Login via stdin

The Docker client supports passing passwords via stdin:

```bash
printf '%s' "$NEXUS_DOCKER_TOKEN" \
  | docker login registry.example.org \
      --username "$NEXUS_DOCKER_USER" \
      --password-stdin
```

`--password-stdin` avoids placing the password directly in `docker login` command arguments. The token still passes through the environment and pipe; restrict job permissions and do not enable shell tracing. Do not print the token to logs.

Docker credential helpers may store credentials in user configuration or a credential store. On ephemeral runners, use managed helpers/stores, limit lifetimes, and logout/delete configs per policy. Do not cache Docker config/credential stores alongside build caches if they contain auth material.

After push/pull, verify the image reference and digest. Registry login does not imply push permission to every namespace; Nexus roles and connector policies still govern permissions.

### 11.1. Registry Endpoints and Token Realms

Docker Registry auth challenges may point to a separate token realm. Verify the hostname, TLS, and endpoint allowlist per your Nexus deployment. If the token realm uses a different host, do not automatically send secrets to an unverified host.

## 12. HTTP/curl: Avoiding Credentials on the Command Line

Example download without auth:

```bash
curl --fail --show-error --location \
  --output artifact.tar.gz \
  "https://nexus.example.org/repository/raw-releases/tool/1.2.0/artifact.tar.gz"
```

For endpoints requiring authentication, avoid placing passwords/tokens in URLs or command arguments. Use CI credential mechanisms, temporary `.netrc` with restricted permissions, stdin, or organization-supported methods. Do not store `.netrc` in artifacts/caches.

Create `.netrc` files containing secrets only at runtime in a temporary directory with owner-only permissions on supported OSes, do not print them, and delete them after the job. On Windows, check ACLs instead of using Unix-style `chmod`.

Do not enable verbose tracing (`curl -v`/`trace-ascii`) with credentials without redaction; the `Authorization` header may appear. If diagnostics are needed, use a test account and filtered logs.

## 13. Log Masking Alone Is Not Enough to Protect Credentials

Masking hides certain intact values but does not guarantee coverage of all representations:
- Secrets can be encoded, split, transformed, or have newlines added.
- Tools can write credentials into error/debug logs or HTTP traces.
- Shell tracing prints expanded commands.
- Crash dumps/environment dumps can contain secrets.
- Temporary files can be uploaded via artifacts/caches.
- Malicious scripts can exfiltrate secrets over the network.

Controls must be combined:
1. Least privilege and narrow credential scope.
2. Job/branch/environment authorization.
3. Secret masking/redaction.
4. No logging of environments/configs/Authorization headers.
5. Ephemeral runners and workspace cleanup.
6. Network egress policies/allowlists where appropriate.
7. Reviewing workflows/scripts permitted to read secrets.
8. Auditing secret access and Nexus activity.

Do not use real secrets to test masking; use non-sensitive dummy sentinels.

## 14. Rotation, Expiration, and Revocation

Credentials need an owner and a review schedule. Rotation procedure:
1. Create a new credential with the same minimal scope as the old one.
2. Update the secret store with the new version.
3. Run a pipeline testing read/publish within the approved scope.
4. Confirm jobs use the new credential.
5. Revoke the old credential at Nexus/the identity provider.
6. Verify old pipelines, runners, or configs are no longer using it.
7. Record the timestamp, owner, secret reference version, and result.

Do not revoke an old credential before a transition plan is ready if doing so would disrupt releases. If a secret is exposed, prioritize revocation per incident policy and accept pipeline downtime for remediation.

Deleting a secret from CI does not invalidate the old credential. When compromise is suspected, revoke at the issuer, check audit logs, inspect runners/artifacts, and create a new secret.

## 15. Testing and Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| 401 Unauthorized | Wrong/expired secret, wrong realm or token format | Secret reference/version, credential type, account status |
| 403 Forbidden | Authenticated but missing privilege | Nexus role, repository, and action |
| Works locally, fails in CI | CI lacks user config/credential helper | Runtime injection and client config |
| Maven 401 | Server ID mismatch or settings not read | `-s` path, redacted effective settings, mirror ID |
| npm 401 | `.npmrc` auth path does not match registry | Registry URL, scoped auth entry, npm version |
| NuGet NU1301/401 | Wrong feed provider/config | Service index, provider, source name |
| Docker login 401 | Wrong registry host/realm/service/scope | Auth challenge, connector, token audience |
| Docker push 403 | Identity only has pull or wrong namespace | Nexus role and hosted repository |
| Credential leaked in logs | Debug/shell tracing/config dump | Disable tracing, redact, rotate if exposed |
| Another job reads secret | Broad project/branch/environment scope | CI permission model/protected variables |
| Secret fails to rotate | Runners/caches/old files still in use | Secret version, workspace, inventory |
| Fork pipeline reads secret | Wrong trust policy | Trigger permissions, protected environment |
| Secret file uploaded | Overly broad artifact/cache patterns | Exclude configs, cleanup, output inventory |

Runbook:
1. Record the job ID, pipeline, branch/ref, runner identity, and timestamp.
2. Identify the client, repository, and action.
3. Distinguish 401 authentication from 403 authorization; redact responses.
4. Check secret reference/version/expiry without printing the secret.
5. Confirm the exact runtime file/variable read by the client.
6. Check repository URL, mirror/server ID, registry host, or token realm.
7. Check Nexus role/privileges and effective identity.
8. Inspect CI/Nexus logs after redaction; look for signs of secret exposure.
9. If exposure is suspected, revoke at the issuer and rotate per the incident plan.
10. Re-run using a test identity/new credential with least privilege.

Do not resolve 403 by granting admin permissions or 401 by hardcoding passwords.

## 16. CI Credential Provisioning Acceptance Checklist

- [ ] Each pipeline has a dedicated identity/service account by function.
- [ ] Read and publish credentials are separated.
- [ ] Nexus roles have only the required privileges on target repositories.
- [ ] Secrets are stored in a secret manager, not in Git/config sources.
- [ ] Secret access is scoped by project, environment, and protected ref.
- [ ] Untrusted fork/PR pipelines do not receive publish secrets.
- [ ] Runtime injection provides secrets only to jobs/steps that need them.
- [ ] Maven server IDs match repository/mirror IDs.
- [ ] npm runtime `.npmrc` uses the right registry host/path.
- [ ] NuGet uses a credential provider/config suitable for the runner.
- [ ] Docker login uses `--password-stdin` and a controlled credential store.
- [ ] HTTP clients do not place tokens/passwords in URLs or logs.
- [ ] No echoing/dumping of secrets; shell tracing and verbose auth logs are controlled.
- [ ] Temporary secret files are not cached or uploaded as artifacts.
- [ ] Runner/workspace cleanup and egress fit the trust model.
- [ ] Expiry, rotation, revocation, owner, and audit are in place.
- [ ] Tested that read succeeds, scoped write succeeds, and out-of-scope write is denied.
- [ ] Runbook for handling 401/403/expiry/leaks and pipeline rollback is ready.

## 17. Conclusion

Providing credentials to CI securely starts with dedicated identities and minimal Nexus permissions. Secrets are stored in the CI platform's secret store or a managed vault, then injected only into the exact job at runtime. Maven, npm, NuGet, Docker, and HTTP each have different ways of accepting credentials; configuration files containing secrets must be created temporarily, restricted in permissions, and excluded from caches/artifacts.

Log masking is only one layer of defense. Protected branches/environments, runner isolation, never running untrusted code with production secrets, valid TLS, auditing, and rotation/revocation at the credential issuer are all required. Test both allowed and denied operations with actual identities. When permissions, secret scope, and lifecycle are managed together, pipelines can access Nexus without turning credentials into a cascading risk across the build and release chain.
