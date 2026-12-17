# Keeping Secrets Out of Git, Runner Images, and Artifacts

CI/CD pipelines need credentials to download private dependencies, sign artifacts, push packages to registries, or deploy applications. These credentials are commonly referred to as secrets: tokens, passwords, API keys, private keys, certificates, connection strings, and other authentication details. If a secret appears in Git, a machine image, or a build artifact, it can outlive the job that used it, get copied across multiple systems, and become difficult to fully revoke.

Secure secret management requires controlling the entire lifecycle: storage location, job provisioning, lifetime, potential copy locations, leak detection, and revocation procedures. Git, runner images, and artifacts have different storage and distribution characteristics, yet the same principle applies: pass secrets only into the exact process needing them, for the required duration, via controlled channels; never package secrets into outputs that can be stored or shared.

## 1. Why Git, Images, and Artifacts Are Especially Dangerous Leak Locations

A secret may be introduced into a pipeline intentionally, yet inadvertently persisted afterward. A `.env` file committed and removed in a later commit still remains in Git history. A token added to an image during build can remain in an old layer even if deleted in a subsequent layer. Configuration files created in a workspace can get swept into an artifact because a packaging step uses wildcards. Logs masking a secret string may still expose encoded, split, or transformed values.

Locations requiring control include:

- **Git and repository history:** config files, scripts, commits, tags, branches, pull requests, forks, mirrors, and clones.
- **Machine images:** AMIs or VM images, runner container images, build images, disk snapshots, machine templates, and image layers.
- **Workspaces and caches:** working directories, home directories, package manager caches, build caches, temporary files, and shared volumes.
- **Artifacts:** binaries, packages, container images, archives, logs, test reports, crash dumps, SBOMs, manifests, and metadata.
- **Storage services:** artifact stores, registries, object storage, cache backends, backups, and internal distribution systems.
- **Observability tools:** centralized logs, traces, telemetry, error reports, and runner command transcripts.

A secret leaked in one place can propagate into many copies. For example, a committed config file can appear in forks, mirrors, and backups; a runner image cloned for many jobs can carry the same key; an artifact downloaded to personal machines can persist after access is revoked. Therefore, deleting a file from the current repository does not finish resolving a leak.

## 2. Distinguishing Secrets from Non-Sensitive Configuration

Not every configuration value is a secret. Public service URLs, environment names, feature flags, or project IDs may not need password-level protection. Conversely, a value not named "password" may still grant access, such as URLs with embedded credentials, tokens in query strings, private keys, or session cookies.

Classify based on access-granting capability and exposure impact:

| Data Group | Examples | Handling |
|---|---|---|
| Authentication secrets | Passwords, API tokens, access keys, refresh tokens | Store in secret manager; provision per job with short lifetime; keep out of Git/images/artifacts |
| Cryptographic keys | Private signing keys, SSH private keys, TLS private keys | Keep in KMS/HSM or signing service; restrict key export; audit signing operations |
| Certificates and connection configs | Client certificates, connection strings with credentials | Protect secret portions; provision temporary files with strict permissions if required by the application |
| Sensitive data | Dumps containing user data, logs with authentication info | Restrict access, minimize data, encrypt, and enforce retention limits |
| Non-sensitive config | Environment names, public endpoints, build flags | Manage via reviewed configuration; still verify integrity |

Marking a value as a "secret" in a CI UI does not guarantee it stays confidential across all steps. Once a secret enters shells, child processes, files, caches, or artifacts, those systems may store or distribute the value. Evaluate the entire path after the secret is provisioned.

## 3. Keeping Secrets Out of Git and Repository History

Do not commit secrets to repositories, including private repositories. Access permissions can expand over time; clones, forks, mirrors, backups, and downloads create additional hard-to-control copies. Git history retains old contents after files are deleted or edited, so fixing a new commit does not eliminate secrets previously introduced to the repository.

Preventive measures:

- Store secrets in a secret manager or managed credential store; in CI, reference secrets by name rather than writing values into config files.
- Add local secret files such as `.env`, private keys, and credential files to `.gitignore`, while providing template files containing only variable names or dummy values.
- Use secret scanning at pre-commit, pull request, and repository history levels; enable code hosting platform detection features where available.
- Protect branches, require reviews, and inspect changes to config files, workflows, scripts, and ignore files.
- Avoid putting secrets into test fixtures, documentation examples, snapshots, test logs, or default config files.
- Use mock credentials or test-environment-dedicated credentials instead of production secrets.
- Check tracked files, newly untracked files, and generated content before committing.

Example repository layout:

```text
service/
  .env.example       # Contains only variable names and illustrative values
  .gitignore         # Excludes local secret files from Git
  config/
    app.example.yml  # Contains no real credentials
  src/
  ci/
```

A `.gitignore` file is a supporting measure, not a security boundary. It does not automatically remove files already tracked by Git, does not prevent users from force-adding files, and does not scan for secrets inside other contents. Combine repository status checks, scanning, and review processes.

Example ignore contents:

```gitignore
.env
.env.*
!.env.example
*.pem
*.key
credentials.json
service-account*.json
```

Template lists must be tailored to the project. Do not mechanically ignore every `*.pem` file if the repository needs controlled public certificates; instead, clearly distinguish private keys, public certificates, and mock fixtures. The priority is keeping private keys and real credentials out of Git.

## 4. Detecting Secrets Before and After Commit

Secret scanning looks for credential-shaped strings or applies provider-specific detection rules. It can run at multiple points:

1. **On developer machines:** pre-commit hooks help prevent accidental secret additions.
2. **In pull requests:** scan diffs and added or modified files prior to merge.
3. **Across repositories:** periodically scan branches, tags, and history per tool capabilities.
4. **In artifacts and images:** scan files, layers, configurations, and metadata before release.
5. **Across log systems:** detect credential patterns in logs or telemetry, with appropriate masking mechanisms.

No tool catches every secret. Custom credentials, encoded values, split tokens, or strings inside binary formats can be missed. Thus, scanning must supplement strict limits on where secrets are permitted to appear. A clean scan result only indicates the tool detected no patterns within its scope.

When a tool detects a secret, triage whether it is a real credential, a mock fixture, or a non-sensitive string. For real credentials, prioritize immediate revocation or rotation; only then clean up history and copies. Never merely delete the string from a new file and continue using the old credential.

## 5. Why Not to Embed Secrets in Machine Images

Machine images standardize runner environments: OS, runtimes, compilers, agents, and build tools. If secrets are placed inside images for convenience, every machine spun up from that image can receive the same credential. Images can also be copied to registries, snapshots, backups, or caches. Anyone permitted to pull the image or inspect layers can extract the secret without even running a job.

Do not put the following data into base images or runner images:

- SSH private keys, cloud access keys, service account keys, and API tokens.
- `.env` files, credential helpers, package manager tokens, or config files containing passwords.
- Certificates with private keys or unprotected keystores containing keys.
- Registry login tokens, session cookies, or service account authentication info.
- Secrets copied into an image during build and deleted in a subsequent layer.

Base images should contain only non-secret software and configurations, reproducible and version-controlled. When a job needs to access a service, provision credentials at runtime via a secret manager or federation. Each job receives its own identity, and runners should be destroyed or cleaned after the job ends.

## 6. Secrets Can Persist in Layers Even After File Deletion

Container images are built from multiple layers. A `COPY` or `RUN` instruction can create a layer containing a secret; deleting the file in a later layer only records a new change and does not remove data from earlier layers. Anyone possessing the image can pull and inspect previous layers.

Insecure example:

```dockerfile
# Insecure: secret is written into an image layer
COPY deploy-token.txt /tmp/deploy-token.txt
RUN deploy-tool login --token-file /tmp/deploy-token.txt
RUN rm -f /tmp/deploy-token.txt
```

Deleting the file in the last instruction does not prove the token vanished from the image. The right approach is keeping tokens out of the build context and layers altogether. If a build requires a secret to download private dependencies, use the build engine's secret mount mechanism and verify the secret is not written to layers, caches, or logs.

Illustrative BuildKit example:

```dockerfile
# syntax=docker/dockerfile:1.7
FROM build-base:stable AS build
WORKDIR /src
COPY package-manifest.json package-lock.json ./
RUN --mount=type=secret,id=package_token \
    PACKAGE_TOKEN_FILE=/run/secrets/package_token \
    ./ci/install-private-dependencies.sh
COPY . .
RUN ./ci/build.sh
```

A secret mount provides the file to the build step only while the command runs; it does not automatically prevent scripts from copying or printing the secret. Scripts must read the secret from the mounted file, avoid echoing contents, and avoid writing credentials to package manager configs that persist in layers. Inspect build caches, logs, and outputs to confirm the secret was not inadvertently persisted.

## 7. Separating Build-Time Secrets from Runtime Secrets

Build-time secrets are needed only while creating artifacts, such as private package registry read tokens or dependency source access keys. Runtime secrets are needed only while the application runs, such as database connection credentials or service-calling keys. These two categories have different lifecycles and provisioning points.

| Type | Examples | Appropriate Provisioning | What to Avoid |
|---|---|---|---|
| Build-time | Package registry read token | Temporary secret mount or short-lived credential in build job | Writing into images, layers, build args, caches, or packaged config files |
| Signing | Package or container signing permissions | KMS/HSM or signing service with workload identity | Copying private keys into runner images or artifacts |
| Publish-time | Release registry write permissions | OIDC/workload identity or short-lived token for publish job | Sharing long-lived admin tokens across workflows |
| Deploy-time | Credentials to deploy to an environment | Federation per workflow and environment, scoped permissions | Embedding credentials into images or release packages |
| Runtime application | Application DB passwords, API credentials | Secret manager/runtime platform provisions to workload at startup | Putting production secrets into application artifacts or images |

One artifact may be deployed across multiple environments. If production secrets are packaged inside the artifact, the artifact carries those credentials everywhere it is downloaded or tested. Build artifacts free of runtime secrets; let target environments inject secrets at application startup via a secret manager or runtime configuration mechanism.

## 8. Provisioning Secrets to Jobs by Least Privilege

Jobs should only receive secrets needed for their specific tasks. Lint or unit test jobs typically do not need production credentials. Private dependency fetch jobs may need only read permissions on a single package namespace. Deploy jobs need permissions to update one application in one environment, not admin permissions across an entire cloud account.

Key principles:

- Declare secrets only in the job or step needing them; do not place all secrets at the workflow level.
- Use separate secrets per environment and purpose; avoid reusing one token across dev, staging, and production.
- Prefer OIDC/workload identity to obtain short-lived credentials where supported by providers.
- Constrain tokens by repository, workflow, ref, audience, and environment based on trusted claims.
- Do not grant secrets to pull requests from forks or jobs running untrusted code.
- Separate jobs running untrusted code from jobs holding secrets; do not share mutually readable workspaces or runners.
- Rotate and revoke credentials per lifecycle, personnel changes, incidents, and system policies.

If the CI platform has environment protection mechanisms, require approvals before jobs receive production secrets. Approvals must bind to specific environments and releases. An input variable like `DEPLOY_PROD=true` does not replace checking approvers or job permissions.

## 9. Retrieving Secrets from a Secret Manager at Runtime

A secret manager centralizes secret lifecycles and access permissions. Rather than storing values in Git or images, jobs authenticate to the secret manager using workload identities and retrieve only needed secrets. Short-lived credentials and policies by path, project, environment, or secret name can be applied.

Reference flow:

```mermaid
sequenceDiagram
    participant Job as CI job
    participant CI as CI identity issuer
    participant SM as Secret manager
    participant Target as Registry or target environment
    Job->>CI: Request token for secret manager audience
    CI-->>Job: Short-lived identity token
    Job->>SM: Authenticate and request secret per policy
    SM->>SM: Verify issuer, subject, workflow, and read permissions
    SM-->>Job: Scoped secret returned as allowed
    Job->>Target: Perform task requiring secret
    Job->>Job: Delete temporary references and finish job
```

The secret manager must authenticate both the workload and permissions to read specific secrets. Do not allow a token needing only registry read access to read all organizational secrets. Maintain audit logs showing which secret was accessed, by which principal, from which workflow/run, and when; logs must not contain secret values.

Pseudocode example:

```sh
set -eu

# Retrieve secret via verified workload identity.
# Keep value in a temporary file with restricted permissions if tool requires a file.
umask 077
secret_file="$(mktemp)"
trap 'rm -f "$secret_file"' EXIT

secret-manager read --name "package-read-token" > "$secret_file"
PACKAGE_TOKEN_FILE="$secret_file" ./ci/fetch-private-dependencies.sh
```

This is an illustrative example; exact secret manager authentication and temporary file handling must follow the actual platform. If libraries support receiving secrets via file descriptors or pipes, prefer those methods to avoid writing files. `trap` helps clean up when shells exit normally, yet is not a guaranteed secure-wipe mechanism across all filesystems or abrupt runner terminations. Ephemeral runners and workspace partitioning remain essential.

## 10. Keeping Secrets Out of Build Contexts, Caches, and Outputs

Build contexts are commonly sent to build daemons or services. If a context contains `.env`, key files, or credential directories, they can be transmitted even if the Dockerfile does not directly use them. Use `.dockerignore` or equivalent exclusions to omit sensitive files, and inspect the actual context.

Example `.dockerignore`:

```dockerignore
.git
.env
.env.*
!.env.example
*.pem
*.key
credentials.json
.ssh/
.aws/
```

Tailor this list to project structure; it does not replace artifact inspection. Build contexts can be assembled by other scripts or tools, so verify secret files are absent from the file set sent to the builder.

Caches can also store package manager config files, tokens, environment variables, or intermediate outputs. Do not cache directories containing secrets. If tools need to cache private dependencies, ensure caches store only downloaded package contents without retaining credentials; partition caches by repository and trust level, and restrict read/write access.

Do not place secrets into job outputs, artifact manifests, test reports, or environment variables exported to downstream jobs. Downstream jobs needing credentials must authenticate independently to the secret manager using their own identities. Do not use artifacts as a transport mechanism for secrets between jobs.

## 11. Preventing Secrets from Appearing in Logs and Reports

Logs are often retained long-term, indexed, and shared more broadly than workspaces. Secrets can appear due to enabled debug flags, printed environment variables, stack traces, error messages, HTTP request headers, or package manager tools printing URLs containing tokens.

Safe practices:

- Do not use `set -x`, verbose/debug modes, or dump entire environments in jobs holding secrets unless evaluated and appropriately redacted.
- Do not echo secrets, command lines containing secrets, or URLs with credentials.
- Do not pass tokens in process arguments if the OS or monitoring tools can expose command lines.
- Configure loggers to strip `Authorization` headers, cookies, and sensitive fields before writing.
- Avoid putting secrets in exception messages, test snapshots, reports, or traces.
- Use CI masking as an additional protective layer, not the sole control.
- Test logs and output artifacts using dummy secrets to verify no leaks occur.

Masking typically matches registered values. If a secret is Base64-encoded, URL-encoded, split into segments, or transformed, masking may fail to detect it. The safest approach is avoiding generating logs containing sensitive values altogether.

## 12. Inspecting Artifacts Before Publishing

Artifacts are outputs that can be stored, downloaded, signed, shared, or deployed. Before publishing, pipelines must specify explicitly which files are permitted in packages and which must be excluded. Do not use overly broad wildcards like packaging the entire workspace if the workspace may hold `.env`, temporary files, credentials, or debug logs.

Prefer an output file allowlist:

```text
release-package/
  bin/service
  config/app.example.yml
  docs/
  manifest.json
```

Do not package:

- `.env`, secret files, tokens, private keys, and credential helpers.
- Home directories, `.ssh`, `.aws`, `.config`, or runner cache directories.
- Temporary files, crash dumps, core dumps, or debug logs that may hold sensitive data.
- Test fixtures containing real credentials or production data.
- Internal configuration files not belonging to the release.

Before publishing, scan the file tree and archive contents; inspect filenames, file types, sizes, and metadata. For container images, scan all layers and image configurations, not just the final filesystem. For packages, inspect nested archives as workflows permit. If a secret is found, halt the release, quarantine the artifact, and investigate the source.

## 13. Controlling Secrets in Container Images and Metadata

Container images can expose secrets across multiple surfaces:

- Filesystem layers, including layers absent from the final filesystem.
- Dockerfile history or build commands containing values.
- Image environment variables and labels.
- Build arguments recorded in metadata or caches depending on the builder.
- Package manager config files or credential helpers.
- Build logs, provenance, or attestations if scripts pass secrets in parameters.

Do not pass secrets via `ARG` or `ENV` for use inside a Dockerfile. Those values can appear in metadata, history, configs, or persist inside the image. Use build-specific secret mounts, restrict access permissions, and ensure scripts do not copy values into layers. Runtime secrets should be provisioned at container startup from a secret manager or orchestration platform.

Image verification workflows should include:

1. Checking Dockerfiles/build definitions for `COPY` or `ADD` of credential files and sensitive arguments.
2. Scanning build contexts for secret files before building.
3. Scanning the final image and layers for credential patterns.
4. Inspecting image configs, environments, labels, and history.
5. Verifying build caches do not contain secrets recoverable by other jobs.
6. Recording image digests, scan results, and provenance; publish only when gates pass.

Do not rely on a single scanner. Some secrets use custom formats or reside inside binaries, nested archives, and encrypted data. Combine build processes that keep secrets out of contexts, Dockerfile policies, layer scanning, and access audits.

## 14. Artifacts, SBOMs, and Provenance Must Not Contain Credentials

SBOMs and provenance support tracing components and how artifacts were built. They should contain necessary metadata such as package names, versions, digests, source commits, workflows, and builder identities. Do not include tokens, private keys, passwords, secret contents, or URLs with credentials in descriptions, build parameters, annotations, or attached logs.

Before generating and storing attestations:

- Verify build parameters and environments contain no secrets.
- Strip headers, query parameters, or URLs with embedded credentials from metadata.
- Record only secret reference IDs or logical secret names if traceability is needed, never values.
- Inspect fields generated by custom scripts or tools.
- Protect signing keys in KMS/HSM or signing services; do not attach private keys to artifacts.
- Verify artifacts and attestations contain no credential files prior to release.

Artifact signatures do not guarantee artifacts are free of secrets. Signatures only prove the relationship to the signing key and signed content. Security gates require separate checks for secrets and package contents.

## 15. Responding When Secrets Reach Git, Images, or Artifacts

When a real secret is detected, prioritize curtailing the usability of the exposed credential. Deleting files or rewriting history is data cleanup; it does not revoke the permissions the credential represents.

Response procedures should:

1. Identify the secret type, owner, target system, permissions, and lifetime.
2. Revoke or rotate the credential immediately per system capabilities; create a replacement credential with a narrow scope.
3. Inspect access logs to determine whether the credential was used unexpectedly.
4. Identify all copies: Git history, forks, mirrors, clones, images, layers, snapshots, caches, artifact stores, backups, and logs.
5. Quarantine or revoke affected images/artifacts; block pipelines from continuing to deploy them.
6. Clean repositories or histories per organizational procedures once the credential is invalidated.
7. Rebuild images and artifacts from clean sources; verify new digests and provenance.
8. Review root cause and update scanning, packaging allowlists, secret injection, and job permissions.

If a private signing key is exposed, assess existing signatures and the trustworthiness of related artifacts. If a cloud token is exposed, review permission scopes and actions performed during its validity window. If a secret appeared in a runner image, replace the image, disable the old image, and identify runners created from it.

Do not place exposed secrets into tickets or investigation reports. Record credential type, ID, location, timestamp, digest, or appropriate fingerprint; store sensitive values only in access-restricted incident systems if truly necessary.

## 16. Roles and Responsibilities in the Secret Lifecycle

Secret management is a coordinated responsibility across development teams, CI/CD platform teams, security teams, and target system owners. Accountability is needed for each secret, storage location, provisioning policy, and rotation procedure.

| Role | Key Responsibilities |
|---|---|
| Application owner | Identify needed application secrets, least privilege, and lifetimes; coordinate rotation |
| CI/CD platform team | Configure secret manager integrations, runners, masking, job permissions, and artifact policies |
| Security team | Define standards, scanning, exceptions, monitoring, and response procedures |
| Cloud/registry owner | Restrict trust policies, permission policies, resource policies, and audits |
| Workflow reviewer | Inspect changes to triggers, secret scopes, build contexts, images, and publish steps |

Each secret should have a purpose, owner, target system, permission scope, storage location, authorized workflows, lifetime or rotation schedule, and revocation instructions. Unused secrets must be revoked rather than left sitting as ownerless backup credentials.

## 17. Pre-Build and Pre-Release Checklist

Before allowing pipelines to produce release images or artifacts, confirm:

- [ ] Repositories contain no real secrets in current files or scanned history per policy.
- [ ] Template files and docs use placeholders only; local secret files are ignored and untracked.
- [ ] Secrets are retrieved from a secret manager or federation within the jobs needing them.
- [ ] Untrusted jobs do not receive release secrets or production credentials.
- [ ] Runner images and build images contain no private keys, tokens, `.env` files, or credential helpers.
- [ ] Secrets are not passed via Docker build args, image ENVs, layers, caches, or build contexts.
- [ ] Build-time secrets and runtime secrets are separated.
- [ ] Workspaces, caches, and temporary files retain no credentials after jobs.
- [ ] Logs, traces, test reports, and crash dumps contain no secrets or authentication data.
- [ ] Artifacts are packaged via allowlists and scanned prior to publishing.
- [ ] Container images are inspected across layers, configs, history, and digests.
- [ ] SBOM/provenance contain only required metadata and no credentials.
- [ ] Artifacts are bound to immutable digests and secret check results.
- [ ] Revocation/rotation and copy-identification procedures exist if leaks are detected.

## 18. Implementation Principles

Do not store secrets in Git, runner images, application images, or artifacts. Git history, container layers, caches, and artifacts can retain data long after files are deleted or jobs end. Store secrets in dedicated management systems, provision them to jobs by identity and least privilege, prefer short-lived credentials, and keep build-time secrets separate from runtime secrets.

Before producing images or artifacts, inspect build contexts, layers, metadata, caches, logs, and packaged file lists. When a secret is exposed, revoke or rotate the credential first, then identify and address all copies. This approach protects both secret values and the artifact supply chain, from pipeline inputs through software release and deployment.
