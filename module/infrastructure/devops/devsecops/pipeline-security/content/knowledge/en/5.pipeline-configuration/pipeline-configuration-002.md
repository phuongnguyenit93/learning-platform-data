# Separate Public Configuration from Credentials and Sensitive Data

CI/CD pipelines require many types of data to operate: environment names, feature flags, service addresses, build parameters, access tokens, signing keys, connection details, and test data. These values do not share the same sensitivity level. If everything is placed into configuration files, environment variables, or workflow parameters without classification, secrets may be committed to the repository, printed in logs, packaged into images, or stored in artifacts. Conversely, hiding ordinary configuration in a secret store makes review, build reproducibility, and auditing harder.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, it is necessary to clearly distinguish between **non-secret configuration**, **authentication credentials (secrets/credentials)**, and **sensitive data**. Each category requires an appropriate storage location, access control, lifecycle, and mechanism for injection into jobs. The goal is to ensure pipelines have sufficient operational information while allowing only authorized processes to use sensitive data for the necessary duration.

## 1. Distinguishing the three data categories

### 1.1. Non-secret configuration

Non-secret configuration describes how an application or pipeline behaves without allowing readers to directly authenticate, decrypt, or gain unauthorized access to resources. Examples:

- Environment names such as `development`, `staging`, `production`.
- Feature flags, execution modes, timeouts, retry counts, and resource limits.
- Runtime versions, job names, service names, and non-sensitive build parameters.
- Configuration file paths, queue names, bucket names, or registry names when classification policy permits public visibility in the repository.
- Check configurations, quality thresholds, and security gate definitions.

These values can usually be versioned alongside source code for review, comparison, and reproducibility. However, a non-password value can still be contextually sensitive. Internal hostnames, network topologies, administrative endpoints, or details of unreleased environments can help adversaries map the system. Apply the organization's data classification policy before treating any configuration as public.

### 1.2. Credentials and secrets

Secrets are data that can grant permissions, prove identity, or help decrypt protected data. Examples:

- Passwords, API keys, access tokens, refresh tokens, and session cookies.
- SSH private keys, artifact signing keys, encryption keys, and certificate private keys.
- Database, registry, cloud, cluster, and service account credentials.
- CI-issued tokens with permissions to write to repositories, publish packages, or deploy.
- Credentials used to connect to VPNs, authenticated proxies, or administrative services.

Secrets must be stored in an organization-approved secret manager or credential store. Do not place real secrets into versioned configuration files, source code, Dockerfiles, command-line arguments, URLs, logs, reports, or artifacts. Do not treat renaming a variable to `*_SECRET` as a security measure; the value must still be stored and transmitted through controlled channels.

### 1.3. Non-credential sensitive data

Sensitive data may not grant access directly but still causes harm if disclosed or modified. Examples include personal data, customer data, production data, database dumps, logs containing identifiers, unpublished vulnerability reports, internal security configurations, and release metadata. Classify by impact level, restrict read access, encrypt at rest and in transit, and set retention periods.

| Category | Examples | Appropriate storage | Primary controls |
|---|---|---|---|
| Non-secret configuration | Feature flags, timeouts, tool versions, build parameters | Repository, reviewed configuration files, regular pipeline variables | Change review, integrity checks, and write access control |
| Secrets/credentials | Tokens, passwords, private keys, API keys | Secret manager, CI credential store, or key management system | Least privilege, short lifetimes, auditing, rotation, and revocation |
| Sensitive data | Customer data, private logs, security reports | Approved data stores, encrypted storage, or record management systems | Classification, access restriction, encryption, masking, and retention |

A single file may contain multiple data categories. In that case, separate sensitive fields from the file or apply protection controls matching the highest sensitivity level of the stored content.

## 2. Identifying data across the pipeline lifecycle

Classification should be performed from configuration creation until artifacts and logs are deleted. Catalog each stage:

1. **Repository:** YAML/JSON/TOML files, `.env`, lockfiles, scripts, workflows, manifests, and template files.
2. **Workflow orchestration:** manual inputs, repository/organization-level variables, event contexts, and reusable workflow parameters.
3. **Runner:** environment variables, temporary files, workspaces, caches, process arguments, shell history, and credential helpers.
4. **Build/test:** dependencies, package hooks, fixture data, test configuration, service access tokens, and downloaded data.
5. **Packaging:** Docker build context, image layers, binaries, archives, SBOMs, provenance, logs, and reports.
6. **Release/deployment:** registry/cloud credentials, environment parameters, runtime secrets, manifests, and approval records.
7. **Operations and archival:** deployment logs, telemetry, crash dumps, backups, old artifacts, and archival copies.

At each stage, answer: where does the data come from, who creates it, who reads it, which process uses it, where is it written, how long can it persist, and how is it deleted/revoked. A secret can be safe in a secret manager yet become exposed when passed into a shell command or written to a file included in an artifact.

## 3. Storing non-secret configuration in the repository

Putting non-secret configuration in the repository provides change history, reviewability, and reproducibility. Use a clear structure, separate configuration by environment, and avoid duplicating the same value across multiple locations.

Example structure:

```text
config/
  defaults.yaml
  development.yaml
  staging.yaml
  production.yaml
.env.example
.gitignore
```

Example `config/staging.yaml`:

```yaml
app:
  environment: staging
  log_level: info
  request_timeout_seconds: 15
  retry_limit: 2

features:
  new_checkout: false

services:
  catalog_url: https://catalog.staging.example.invalid
  database_secret_ref: secret://staging/catalog/database
```

URLs and references in the example illustrate structure only. In real systems, classify endpoints and resource names according to organizational policy. The `database_secret_ref` field is merely a reference telling the application or pipeline where to retrieve the secret from an authorized store; it does not contain credentials.

The `.env.example` file can list variable names and non-sensitive sample values:

```dotenv
APP_ENV=development
LOG_LEVEL=debug
REQUEST_TIMEOUT_SECONDS=15
DATABASE_URL=
DATABASE_PASSWORD=
```

Do not populate passwords, tokens, or connection URLs containing embedded credentials into template files. Developer-machine `.env` files must be excluded from version control via `.gitignore`, though ignore rules do not remove a file that was previously committed. If a secret was ever committed, treat it as compromised and perform revocation/rotation.

## 4. Storing and managing secrets

Secrets must have an approved storage source and an accountable owner. Cloud secret managers, key management systems, or built-in CI credential stores may be used. Regardless of the tool chosen, verify access controls, auditing, encryption, lifetimes, rotation, revocation capabilities, and the mechanism used to deliver secrets to workloads.

### 4.1. Secret scoping

Storage scope should be as narrow as possible:

- Repository-level secrets are usable only by workflows of that repository.
- Environment-level secrets are granted only when a job runs in that specific environment and satisfies protection requirements.
- Organization-level secrets are reserved for cases where multiple repositories genuinely need shared access under clear governance policies.
- Secrets for individual applications or workloads are separated so they can be revoked without impacting other integrations.

Do not copy a production credential to development, staging, and multiple repositories merely for convenience. Use separate identities and credentials per environment to limit blast radius if one environment is compromised.

### 4.2. Issuing short-lived credentials

Prefer workload identity/OIDC or equivalent mechanisms so jobs prove their origin and receive temporary credentials. Target system policies should bind issuer, audience, repository, workflow, branch or environment, and granted permissions. Avoid giving every job in the same organization the same broad cloud role.

If long-lived tokens are unavoidable, document the owner, purpose, scope, creation date, expiration, rotation schedule, and revocation procedure. Set pre-expiration reminders, audit usage, and delete credentials that are no longer needed. Never store tokens in regular configuration variables or in files downloaded from the repository.

### 4.3. Encryption and access control

Secrets must be protected at rest and in transit. Use secret manager encryption, TLS for connections, and read permissions restricted by workload. Encryption at rest is insufficient if any job can decrypt; identity and access policies remain the primary control. Encryption keys should be managed separately and key usage must be audited.

Do not treat Base64 as encryption. Base64 merely represents data in another format and can be decoded without a key. A Kubernetes Secret stored in Base64 is not automatically secure either; configure encryption at rest for the datastore, RBAC, read restrictions, and transport protection.

## 5. Passing secrets to jobs in a controlled manner

Secrets should only be injected into steps that actually need them. Avoid defining secrets at the workflow level when many jobs do not require them. Use the platform's secret injection mechanism or retrieve temporary credentials directly from the secret manager via workload identity.

Conceptual CI configuration example:

```yaml
jobs:
  validate:
    permissions:
      source: read
    steps:
      - run: run-tests

  publish:
    needs: validate
    environment: staging
    permissions:
      source: read
      artifact: write
    secrets:
      registry_token: ${{ secrets.STAGING_REGISTRY_TOKEN }}
    steps:
      - run: publish-artifact
```

This is an illustrative example; syntax and secret-passing mechanisms depend on the platform. The security intent is that the `validate` job does not need registry credentials and therefore does not receive that secret; only the publish job responsible for writing artifacts receives the corresponding access. On platforms supporting OIDC, static tokens can be replaced with short-lived credentials issued per job identity.

When using secrets in scripts:

- Do not concatenate secrets directly into command strings or URLs that may appear in process logs.
- Avoid enabling debug mode, shell tracing, or dumping the entire environment in jobs that handle secrets.
- Do not pass secrets via command-line arguments if the operating system or tools expose process lists.
- Prefer reading from environment variables or temporary files with restricted permissions, depending on tool requirements.
- Delete temporary files and credential helpers after use; ensure workspaces are not shared with jobs of different trust levels.
- Do not allow processes handling untrusted code to run in the same job or privilege scope as sensitive secrets.

Log masking is a supplemental safeguard. Masking mechanisms may fail to recognize secrets that are encoded, split, transformed, or printed in a different format. The primary control is restricting where secrets are issued and which processes can read them.

## 6. Keeping secrets out of Docker images and artifacts

Docker builds and packaging systems can inadvertently store secrets in build contexts, layers, history, caches, or files copied into images. Do not place credentials in a Dockerfile via `ENV` or `ARG` instructions expecting them to disappear after the build. Do not commit `.env` files into the build context.

Key principles:

- Exclude `.env`, private keys, credential files, and sensitive data from the build context using `.dockerignore` or an equivalent mechanism.
- Do not write secrets into layers via `COPY`, `RUN`, `ENV`, or packaged configuration files.
- Use supported build engine secret mount mechanisms to provide secrets strictly during the step that needs them; verify secrets are not written to layers/caches or logs.
- Keep base images and dependencies pinned by digest when appropriate; inspect image contents before release.
- Include only non-secret runtime configuration in the image; inject secrets when the workload starts from a secret manager or orchestrator.
- Scan images, archives, packages, and artifacts to detect accidentally packaged credentials or sensitive data.

Example `.dockerignore`:

```text
.env
.env.*
!.env.example
*.pem
*.key
secrets/
credentials/
```

The ignore list must match the actual directory structure. If the build context is created from another directory or files are downloaded during the job, inspect those paths as well. `.dockerignore` reduces the risk of sending unintended files into the build context but does not replace secret scanning or post-build image inspection.

## 7. Separating build-time and runtime configuration

Build-time configuration affects compilation or packaging; runtime configuration affects the application while running. Distinguish these two groups to avoid baking runtime secrets into immutable artifacts.

| Type | Examples | Management approach |
|---|---|---|
| Non-secret build-time | Compiler version, target platform, optimization flags, source revision | Version-control or record in provenance for build reproducibility |
| Build-time secrets | Tokens to fetch private dependencies, signing credentials during release | Issue temporarily to the exact step using secret mounts or workload identity; never store in layers |
| Non-secret runtime | Log level, feature flags, public endpoints, timeouts | Store in reviewed and version-controlled environment configurations |
| Runtime secrets | Database passwords, API tokens, service private keys | Inject at runtime from secret manager, scoped per service account and rotated independently |
| Sensitive runtime data | Customer data, uploaded files, private logs | Store in protected data stores, never package into images |

An artifact should be promotable across development, staging, and production without rebuilding just to embed separate credentials or endpoints. Environment configuration is supplied at deployment time while the artifact digest remains unchanged. If a configuration change affects logic or release integrity, it must be reviewed, versioned, and linked to the deployment.

## 8. Controlling sensitive data in tests, logs, and artifacts

Test jobs often require representative data but do not necessarily need real production data. Prefer synthetic fixtures, anonymized data, or approved datasets. Do not copy production databases onto runners for testing convenience without protective controls, approvals, and access restrictions.

Logs and reports must be treated as outputs that may contain sensitive data. Avoid logging authentication headers, connection strings, request bodies with personal data, environment variables, or full configuration files. Apply masking at the source, read access controls on logs, retention limits, and deletion procedures. For unpublished vulnerability reports, restrict readership and do not attach them to public artifacts.

Artifacts must be inspected before publishing:

- Scan for secrets and sensitive data in files, archives, image layers, and metadata.
- Check packaged contents for unexpected `.env` files, private keys, credential helpers, dumps, or logs.
- Verify registry read/write permissions and ensure released artifacts are referenced by immutable digest.
- Store SBOMs, provenance, and scan results per policy; avoid including secrets in these evidence documents.
- Control artifact retention periods and secure deletion procedures for sensitive data.

## 9. Secret detection and preventing recurrence

Secret scanning should be applied across multiple layers:

1. **Pre-commit:** hooks or tools on developer machines help detect credentials in changes.
2. **Pull request:** scan diffs and new files to block secrets before merging.
3. **Repository history:** inspect commit history when necessary, as secrets may remain in older commits after being removed from the current branch.
4. **Pipeline and artifacts:** scan logs, images, packages, archives, SBOMs, and reports prior to publishing.
5. **Secret store and audit:** monitor credential creation, reads, modifications, rotation, and revocation.

Do not rely on a single tool. Every tool can have false positives, miss certain formats, or fail to detect transformed secrets. Findings must have assigned responders, verification workflows, and remediation deadlines. When a secret is detected in a repository, removing it from the current file is not enough: revoke or rotate the credential and inspect history, forks, caches, logs, and artifacts that may have contained that value.

## 10. Managing environment-specific configuration and changes

Development, staging, and production configurations should maintain consistent structure with environment-specific values. Do not copy credentials across environments. Use stable secret reference names so the application knows which credential to fetch, while the actual secret is supplied from the corresponding management system.

Non-secret configuration changes can still alter security behavior. Examples: disabling TLS verification, enabling debug mode, changing endpoints, elevating service account permissions, lowering security gate thresholds, or changing source registries. Therefore:

- Store configurations in the repository and require reviews proportionate to impact.
- Use code owners for security configurations, administrative endpoints, policies, and deployment manifests.
- Validate schemas, allowed values, and policies before applying.
- Compare intended configuration against actual configuration in the target environment.
- Record configuration revisions, approvers, timestamps, and associated deployments.
- Restrict permission to change production configurations; enforce approvals when needed.

Do not store sensitive values in plaintext merely because the configuration file is encrypted in the repository. When using encrypted configuration files, manage decryption keys separately, restrict which users and jobs can decrypt, audit usage, and ensure plaintext is never written to logs or artifacts.

## 11. Rotation, revocation, and incident response for exposure

Secrets have a lifecycle: creation, issuance, usage, rotation, expiration, and revocation. Establish rotation procedures before incidents occur. For automated credentials, use short-lived credentials to reduce manual rotation needs; for long-lived keys, define owners, rotation schedules, and non-disruptive key rollover procedures.

When secret or sensitive data exposure is suspected:

1. Identify the data type, origin, repositories/jobs/runners/artifacts that may have contained it, and timeframe.
2. Revoke or rotate affected credentials immediately based on risk; invalidate affected tokens/sessions.
3. Inspect audit logs to determine which identities read or used the credential, which resources were accessed, and resulting actions.
4. Search for exposed values in Git history, forks, logs, caches, images, packages, artifacts, and backups per incident response procedures.
5. Delete or restrict access to unnecessary copies; coordinate with data owners if personal or customer data is involved.
6. Rebuild artifacts from verified sources if images/packages might contain secrets; verify digests and provenance before re-releasing.
7. Identify root causes, strengthen secret scanning, adjust permission scopes, and update guidelines to prevent recurrence.

Deleting a commit from the current branch does not guarantee the secret has vanished from history, clones, forks, caches, or artifacts. Any credential that appeared where unauthorized parties could read it must be considered compromised until revoked or replaced.

## 12. Example of a secure configuration and secret flow

The diagram below illustrates how non-secret configuration travels with source code, while credentials are issued from a secret manager to jobs that need them. Artifacts carry only verified application code and metadata; runtime secrets are supplied at deployment or workload startup.

```mermaid
flowchart TD
    A[Repository: code + non-secret config] --> B[CI validation]
    B --> C[Build job]
    D[Secret manager] -. short-lived credential .-> C
    C --> E[Scan package / image]
    E --> F[Artifact + digest + provenance]
    F --> G[Artifact registry]
    G --> H[Deploy job]
    I[Environment approval] -.-> H
    D -. runtime secret reference .-> H
    H --> J[Runtime workload]
    K[Environment config] --> H
```

In real systems, verify that build jobs receive dependency-fetching or signing credentials only when truly needed, deploy jobs receive deployment permissions only for the target environment, and runtime workloads read only secrets assigned to their service account. Dashed lines in the diagram represent permission or secret issuance; they must be audited independently from the artifact flow.

## 13. Checklist for separating configuration and sensitive data

- [ ] Non-secret configuration, secrets/credentials, and sensitive data are classified.
- [ ] Versioned configuration files contain no passwords, tokens, private keys, or connection strings with credentials.
- [ ] `.env`, key files, and local credentials are excluded from commits and build contexts; sample files contain placeholders only.
- [ ] Secrets are stored in an approved secret manager or credential store with an owner and restricted read access.
- [ ] Secrets are separated by repository, workload, and environment; jobs receive only needed values.
- [ ] Workload identity/OIDC and short-lived credentials are preferred; long-lived tokens have owners, expiry, rotation, and revocation procedures.
- [ ] Secrets are not printed to logs, passed via exposed arguments, or written to workspaces/caches/artifacts.
- [ ] Dockerfiles/image builds do not package secrets into layers, history, or build contexts.
- [ ] Build-time and runtime configurations are separated; runtime secrets are injected at runtime.
- [ ] Tests use synthetic/anonymized data where appropriate; logs and reports have access controls and retention limits.
- [ ] Secret scanning runs pre-commit/pre-merge and on artifacts; findings have assigned owners for remediation.
- [ ] Artifacts are scanned for content, identified by digest, and store provenance free of secrets.
- [ ] Environment configurations and policy changes undergo review, schema validation, and auditing.
- [ ] Processes exist for rotation, revocation, investigation, and cleanup of exposed secret copies in history/logs/artifacts.

## 14. Records to retain for auditing

For each pipeline and environment, retain verifiable records:

1. **Configuration inventory:** file/variable names, data classification, repository or storage system, owner, and review process.
2. **Secret inventory:** reference names, secret manager, authorized workloads, scope, lifetime, rotation, and revocation method. Never record actual secret values in audit records.
3. **Data flow map:** which job receives a secret or sensitive data, through which channel, where it is used, and where it may be persisted.
4. **Control evidence:** secret scan results, audit logs, access policies, artifact scan results, digests, and provenance.
5. **Exceptions and remediation:** justification, scope, approver, expiration, mitigating actions, and completion status.

Re-evaluate whenever new configuration variables, secrets, runners, integrations, dependencies, environments, or release steps are added. Separating non-secret configuration from credentials and sensitive data makes changes transparent for review, reduces leakage risk, and keeps artifacts verifiable from source to runtime environments.
