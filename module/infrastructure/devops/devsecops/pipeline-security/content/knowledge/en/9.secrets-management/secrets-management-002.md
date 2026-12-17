# Storing Secrets in Permission-Controlled and Audited Systems

In `DEVSECOPS_PIPELINE_SECURITY`, secrets such as access tokens, signing keys, database passwords, and registry credentials can grant pipelines permissions to read data or alter critical systems. If secrets are stored in source code, configuration files, runner images, caches, or logs, anyone or any job able to read those locations can obtain the credentials. Secrets must be stored in a secret management system with access control, encryption, and audit logging; the pipeline should only retrieve the exact secret needed when a job is authorized to perform the corresponding action.

A centralized secret store does not automatically make a pipeline secure. Protection effectiveness depends on the identities permitted to read, secret scoping, issuance timing, how secrets are passed into processes, and auditability. Good design limits **who can request a secret**, **which job receives it**, **which secrets can be accessed**, **how long credentials remain valid**, and **what evidence is recorded**.

## 1. What Is a Secret and What Needs Protection?

A secret is sensitive data that a human or workload can use to authenticate, sign, decrypt, or access resources. In CI/CD, secrets commonly appear across multiple stages: checking out private dependencies, accessing package registries, signing artifacts, publishing releases, deploying to the cloud, or connecting to test systems.

| Secret Group | Examples | Impact if Exposed |
|---|---|---|
| Source control | Repository access tokens, deploy keys, bot credentials | Reading private code, writing to branches, or altering workflows if permissions are too broad. |
| Dependencies and packages | Registry tokens, package repository credentials | Downloading private dependencies or pushing spoofed packages. |
| Build and signing | Artifact signing keys, certificates, passphrases | Forging signatures or undermining release trust. |
| Cloud and infrastructure | Access keys, service account keys, API tokens | Accessing cloud resources, altering configurations, or provisioning unexpected resources. |
| Deployment and operations | Kubernetes tokens, SSH keys, service passwords | Modifying workloads, accessing servers, or impacting production environments. |
| Data and services | Database passwords, API keys, webhook signing secrets | Reading/modifying data or spoofing requests to services. |

Not every configuration value is a secret. Environment names, public URLs, or feature flags can usually be managed as regular configuration. However, evaluate by abuse potential: an internal URL might reveal network topology; an account ID is not a credential yet may still be sensitive data. Classification policies must specify which data must be stored in a secret manager and which only requires configuration controls.

## 2. Why a Permission-Controlled and Audited Secret Store Is Needed

A secret store provides a place to store and distribute secrets with authentication, authorization, encryption, versioning, and access logging. Compared to placing credentials directly in repositories or pipeline files, this model separates secret contents from code and allows changing access permissions without modifying code.

These benefits are only achieved when properly configured:

- **Restricting readers:** only specific job identities or operations teams are allowed to access each secret.
- **Separating environments:** staging credentials cannot be used in place of production; per-application secrets are not broadly shared.
- **Reducing exposure window:** jobs fetch secrets right before use and terminate access upon completion.
- **Tracking usage:** audits record identity, secret identifier, action, and timestamp to investigate anomalous access.
- **Rotation and revocation:** secrets can be rotated, disabled, or versioned without hunting for every copy across repositories.
- **Centralized management:** ownership, classification, lifetimes, and incident response procedures can be applied consistently.

A secret store can still be abused if read roles are too broad, admin tokens leak, auditing is disabled, or pipelines print secrets to logs. Both the storage system, API-calling identities, transport paths, and receiving processes must be protected.

## 3. Storage and Access Architecture

A common model consists of a pipeline identity provider, a secret manager, and jobs running on runners. A job authenticates using a workload identity or short-lived credential; the secret manager evaluates policy and returns the secret or dynamic credential to the authorized job.

```mermaid
flowchart TD
    Job[CI job with workload identity] --> Auth[Identity provider / federation]
    Auth -->|Verified token| Vault[Secret manager]
    Policy[Access policy by job, repo, env] --> Vault
    Vault -->|Scoped secret| Job
    Job --> Use[Use in required step]
    Job -.-> Audit[Audit log without secret values]
    Vault -.-> Audit
    Admin[Secret owner / security admin] -->|Create, rotate, revoke| Vault
    Audit --> Monitor[Monitoring and alerting]
```

This flow must be protected at every point:

1. The CI platform issues an identity for the exact job and context; a job cannot self-declare another repository or environment to obtain permissions.
2. The secret manager verifies identity, audience, and policy before returning the secret.
3. Secrets are only read from namespaces/paths matching the application, repository, and environment.
4. Transport uses TLS; secrets are protected in memory and only appear in the processes that need them.
5. Audits log access events without logging secret contents, tokens, or request bodies containing secrets.
6. Job permissions expire when the token/lease expires or is revoked.

The system may be a dedicated secret manager, a cloud key/secret management service, or a CI platform's built-in secret store. For built-in CI secret stores, verify exact read permissions by repository/environment, fork pull request behavior, administrative permissions, and audit logs provided by the platform. Do not assume all products provide the same level of control.

## 4. Designing Secret Authorization

### Authorization by Workload Identity

Prefer dedicated workload identities per job or group of jobs with the same purpose. Avoid a shared token used across an entire workflow or all repositories. Secret read permissions should be granted on the secret manager side and bound to verified attributes such as issuer, subject, repository, workflow, ref, and environment.

### Least Privilege Scope

Grant read access only to the exact secret or group of secrets needed. A package publish job does not need to read the production database password; a pull request test job does not need to read release signing keys. Avoid `list all`, `read all`, or administrative permissions if a job only needs one value.

| Authorization Dimension | How to Restrict |
|---|---|
| Identity | Bind permissions to specific service accounts/workload identities; avoid using personal accounts as job-running identities. |
| Repository and workflow | Accept only approved repositories, workflows, or reusable workflows. |
| Environment | Separate dev, staging, and production secrets; production has dedicated policies and approvals. |
| Secret/path | Read only required names/paths; avoid whole-namespace read permissions. |
| Action | Distinguish read, create, update, rotate, delete, and administer. Jobs typically only need read. |
| Time | Use short-lived tokens/leases; revoke permissions or sessions when no longer needed. |
| Network and device | Where appropriate, restrict endpoints, private networks, or secret manager access conditions. |

### Separating Read Permissions from Administrative Permissions

People or systems authorized to create and rotate secrets do not necessarily need permission to read secret values. Where supported, separate metadata/version management permissions from secret value retrieval permissions. This reduces the number of principals able to view secret contents. Policy, audit, and secret manager configuration administration permissions should also be separated from pipeline permissions.

### Separating Secrets by Environment and Application

Do not use one credential across multiple applications or environments if separate credentials can be created. If a secret is exposed, the blast radius stays limited to the corresponding resource. Name and structure paths cleanly for management, but do not rely on naming for security; actual ACLs/policies determine who can read.

## 5. Provisioning Secrets at the Right Time and Step

Do not load all secrets at the start of a workflow and leave them accessible to every step. Retrieve secrets immediately before the step requiring them and limit scope per platform capabilities. Jobs processing untrusted code must not receive release secrets. If a job has multiple steps, consider splitting privileged steps into separate jobs to reduce the number of processes and components seeing the secret.

Practical principles:

- Do not declare secrets at the workflow level if only one job/step needs them.
- Do not pass secrets via job outputs, artifacts, caches, or shared files.
- Do not leave secrets in the workspace after work completes.
- Prefer passing via credential providers, file descriptors, stdin, or temporary files with restricted permissions if supported by the application.
- Avoid placing secrets in command-line arguments because process listings or diagnostic logs can expose values.
- Keep environment variables containing secrets to a minimum; child processes can inherit the environment and read those variables.
- Do not use secrets to construct scripts or interpolate into shell commands; sensitive data must also travel through secure data channels.
- Delete temporary files and revoke credentials/leases upon completion; on ephemeral runners, destroy the environment after the job.

CI secret masking is only a log-leakage mitigation measure. Masking may fail to recognize transformed, encoded, split, or differently formatted values. Do not deliberately print secrets to test masking, and do not treat masking as justification to allow logging sensitive data.

## 6. Storage and Encryption

Secret managers must protect data both at rest and in transit. Services typically encrypt data at rest using managed keys (KMS/HSM or equivalent) and use TLS in transit. For self-hosted systems, procedures are needed to protect encryption keys, backups, recovery, and verify access permissions to the storage backend.

Points to verify:

- Secrets are encrypted at rest; encryption keys have separate access permissions and lifecycles.
- Secret access APIs use TLS and verify server certificates.
- Backups, snapshots, replications, and exports are also encrypted and access-restricted.
- Secrets do not appear in logs, traces, crash dumps, metrics labels, or error messages.
- Backend database/object storage permissions are not broader than the secret manager's permissions.
- Mechanisms exist to detect policy tampering, key changes, and anomalous administrative access.

Encryption at rest does not protect a secret from an authorized job that is compromised. Once a secret is decrypted and delivered into a process, runner permissions, data transmission methods, and process lifecycle become critical controls.

## 7. Preferring Dynamic and Short-Lived Credentials

Where supported by services, generate dynamic credentials or short-lived tokens instead of storing a static password for months. For example, a secret manager can issue time-bounded database credentials, or CI can use OIDC to exchange tokens for temporary roles. Dynamic credentials reduce long-term storage needs and support automatic revocation.

| Approach | When Suitable | Points to Control |
|---|---|---|
| Workload identity/OIDC federation | Cloud APIs, registries, or services supporting federation | Issuer, audience, subject, workflow/ref/environment, and role permissions. |
| Dynamic secret/lease | Databases or services able to generate credentials on demand | TTL, lease permissions, revocation, and handling abnormal job termination. |
| Short-lived token | APIs or registries supporting time-bounded tokens | Scope, audience, expiration time, and revocability. |
| Managed static secret | Legacy systems not yet supporting dynamic credentials | Owner, storage, rotation schedule, permission limits, and access monitoring. |

Not every system supports dynamic credentials. For static secrets, record the owner, purpose, resources, creation date, version, rotation schedule, and revocation procedure. Static secrets with high privileges or production impact should be prioritized for replacement with short-lived mechanisms.

## 8. Audit Logging: Recording Access Without Exposing Secrets

Audit logs help answer who or which workload accessed a secret, when, with what action, and with what result. Logs must suffice for investigation yet strictly never record secret values or bearer tokens.

Useful fields include:

| Audit Field | Meaning |
|---|---|
| Timestamp | Request time, using a unified time standard. |
| Principal/workload identity | Authenticated identity, subject, or service account. |
| Repository/workflow/run/job | CI context that requested the secret if safely linkable. |
| Secret identifier/path | Identifier of the accessed secret; do not log the value. |
| Version/lease ID | Version or lease read/issued, containing no secret content. |
| Action | Read, create, update, rotate, revoke, delete, or policy change. |
| Decision/result | Allowed, denied, error, or expired; with non-sensitive error codes. |
| Source context | IP/network, runner identity, or environment where appropriate and permitted to collect. |
| Correlation ID | Links events to the workflow run and related systems. |

Audit logs should be shipped to a centralized system with restricted write access and tamper/delete resistance against jobs using secrets. Secret store administrators should not easily delete traces of their own access. Synchronize clocks and retain logs per investigative requirements.

Do not log request bodies, `Authorization` headers, JWTs, secret values, or command outputs that may contain credentials. For debugging, log identifiers, statuses, and correlation IDs. When a secret is placed in an environment variable, applications or logging libraries might inadvertently dump the entire environment; verify and disable environment dumping in error logs.

## 9. Monitoring and Alerting on Anomalous Access

Audits are only useful when reviewed and correlated with pipeline behavior. Signals to monitor include:

- A verify job or fork pull request attempting to access a production secret.
- An identity reading multiple unrelated secrets or reading namespaces outside its application.
- A secret accessed from an unauthorized runner, repository, workflow, ref, or environment.
- Sudden read spikes, access outside deployment windows, or repeated reads after job completion.
- Repeated denied accesses, policy modifications, or out-of-process credential creation.
- A secret read by a personal identity instead of the expected workload identity.
- A secret version changed or revoked without a corresponding ticket/approval.
- A static credential continuing to be used past its mandated rotation deadline.

Alerts should provide the principal, secret identifier, run ID, timestamp, and outcome for investigation. Avoid attaching secret values or tokens to alerts. Define baselines by job type and environment to reduce unnecessary alert noise.

## 10. Rotation, Revocation, and Leak Handling

Secret rotation replaces an old credential with a new one, updates consumers, and disables the old credential. Procedures must be designed upfront to prevent downtime and avoid keeping two versions privileged longer than necessary.

A typical rotation process includes:

1. Identify the secret, owner, consumers, permissions, resources, and current lifetime.
2. Create a new version in the secret manager or request a new credential from the provider.
3. Update jobs/applications to fetch the new version; test in a staging/test environment.
4. Cut consumers over to the new version and verify operations via logs/audits.
5. Revoke or disable the old credential once confirmed no legitimate consumers remain.
6. Update metadata, rotation timestamp, and verification evidence.

If a secret is suspected exposed, do not wait for the rotation schedule. Revoke or disable immediately based on impact severity, stop related jobs, identify where the secret may have appeared, review audits, and assess actions taken with that credential. Removing a secret from a new commit does not delete copies in Git history, logs, artifacts, or caches; each location must be addressed and exposed credentials treated as untrusted.

## 11. Example of Secure Secret Access in a Pipeline

The example below illustrates a conceptual flow. Field names and commands must be adapted to the actual secret manager, CI platform, and application.

```yaml
jobs:
  verify:
    permissions:
      repository: read
    secrets: none
    steps:
      - run: build-and-test

  publish:
    needs: [verify]
    environment: release
    identity: federated-publish-workload
    steps:
      - name: Fetch publish credential
        run: secret-client read --path apps/service/release/registry-token
      - name: Publish verified artifact
        run: publish-client --artifact-digest "$VERIFIED_DIGEST"
```

This is an illustrative diagram only; do not use a `secret-client read` command in a way that automatically prints the value to the console. In real deployments, the client must retrieve the secret into a secure channel used by the publish step without writing to stdout/logs, and the secret manager must verify workload identity before returning data. The verify job has no permission to read release paths; the publish job can only read the exact required secret after environment and gates pass.

An even better flow may need no static secrets: the publish job uses OIDC federation to obtain short-lived credentials from the registry or cloud. The secret store still manages other secrets, while the pipeline avoids storing long-lived access keys.

## 12. Common Implementation Mistakes

### Placing Secrets in Repositories or Configuration Files

Secrets in YAML, `.env`, Dockerfiles, scripts, or configuration files can end up in Git history, images, artifacts, or logs. Move secrets to a secret manager, revoke old credentials, and scan related history and builds. Add secret scanning and policies blocking new commits.

### Using One Shared Secret Across Multiple Jobs and Environments

Shared credentials allow every job with read access to access each other's resources. Separate secrets by application, environment, and task; create dedicated credentials with least privilege.

### Provisioning Secrets at the Workflow Level

When secrets are broadly declared, more steps than necessary gain access. Move them to the required job/step, isolate privileged jobs, and withhold secrets from untrusted pull requests/forks.

### Relying Solely on Masking

Masking does not protect secrets from other processes on the runner and may miss transformed formats. Never print secrets, never dump environments, restrict receiving processes, and use isolated runners.

### Audit Logs Containing Secret Values

Request/response logs or debug commands can log headers and bodies containing credentials. Design logs to retain metadata only, strip sensitive fields, and inspect pipeline, secret manager, proxy, and application logs.

### Overly Broad Secret Store Permissions

A role with permission to read an entire namespace increases impact when a job token leaks. Partition paths/roles by application and environment, test effective permissions, verify denied access cases, and review periodically.

### Rotating Without Revoking the Old Version

Old credentials remain valid and can be used concurrently. List consumers, monitor which version is in use, and revoke the old credential after a successful cutover.

## 13. Secret Store Review Process

When evaluating a secret management system, proceed in order:

1. **Inventory:** catalog secrets, types, owners, applications, environments, providers, versions, and lifetimes.
2. **Classify:** determine sensitivity levels, permissions represented, and impact if exposed.
3. **Inspect policies:** verify principals, paths, actions, environments, network, and lifetimes; eliminate unnecessary wildcard permissions.
4. **Inspect encryption:** verify TLS, encryption at rest, key management, and backup protection.
5. **Inspect CI integration:** verify which jobs can request secrets, how tokens are issued, and which channels deliver secrets into processes.
6. **Inspect audits:** confirm logs capture identity, secret identifier, action, timestamp, outcome, and correlation ID without secret values.
7. **Run negative access tests:** jobs with wrong repositories, environments, workflows, or roles must be denied.
8. **Inspect lifecycle:** verify rotation, revocation, lease expiration, break-glass, and incident handling.
9. **Periodic review:** remove unused secrets, ownerless accounts, over-privileged roles, and stale policies.

## 14. Implementation Checklist

- [ ] Secrets are stored in a secret manager or CI secret store with proper authorization and auditing.
- [ ] No secrets are stored in source code, version-controlled config files, images, caches, or artifacts.
- [ ] Read permissions are restricted by workload identity, repository, workflow, environment, path, and action.
- [ ] Read permissions are separated from create, modify, rotate, delete, and policy administration permissions.
- [ ] Jobs retrieve secrets right before the step needing them; untrusted jobs do not receive privileged secrets.
- [ ] Short-lived/dynamic credentials are preferred; static secrets have owners, lifetimes, and rotation schedules.
- [ ] Secrets are encrypted at rest, transmitted over TLS, and backups are protected.
- [ ] Secrets do not appear in command-line arguments, logs, traces, outputs, caches, or artifacts.
- [ ] Masking is secondary only; processes and runners receiving secrets are restricted/isolated.
- [ ] Audits log principal, secret identifier/version, action, time, outcome, and run ID without secret values.
- [ ] Audit logs are centralized, write-restricted, and monitored for anomalous access.
- [ ] Rotation, revocation, leak response procedures, and checks for consumers still using old credentials are in place.
- [ ] Wrong-repository/workflow/environment access has been tested and confirmed denied by the secret store.

Storing secrets in a permission-controlled and audited system helps govern who can use credentials and supports investigations when anomalies occur. Combining least privilege, just-in-time provisioning, short-lived credentials, value-free audit logs, and rotation workflows reduces the risk of a single CI/CD job exposing access across the entire pipeline.
