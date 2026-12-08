# Secret Management, Configuration Read Permissions, and Avoiding Log Leaks

A program typically needs to read configuration to know its listening port, service addresses, resource limits, and operating mode. It may also need secrets such as database passwords, API tokens, private keys, or credentials to connect to other services. If all of this data is placed in a single broadly readable file or printed into logs on error, a minor configuration mistake can turn into a security incident.

Secure configuration management must answer three questions: which data is genuinely secret, which process is allowed to read it, and where the data can appear during runtime. This lesson covers classifying configuration, restricting OS read permissions, distributing and rotating secrets, and designing logs that support investigation without exposing credentials.

## 1. Distinguishing Ordinary Configuration from Secrets

Configuration describes how a component behaves. A secret is data that an unauthorized party could use to access resources, impersonate identities, or decrypt information.

Examples:

| Data | Typical Classification | Reason |
|---|---|---|
| HTTP listening port | Configuration | Knowing this value alone grants no access rights |
| Worker count or memory limit | Configuration | Controls behavior and resources |
| Internal endpoint address | Sensitivity varies by environment | Can reveal infrastructure topology even though not a credential |
| Database password | Secret | Can grant access to data |
| API token or session signing key | Secret | Can allow calling APIs or forging sessions |
| TLS or SSH private key | Secret | Can be used to impersonate servers or identities |
| Data encryption key | Secret | Can decrypt protected data |

Not every value in a config file needs protection like a password. However, config files can contain both kinds of data, so each field must be classified and its authorized readers identified.

A useful rule of thumb is that **non-secret configuration can be managed alongside the application; secrets require separate provisioning, access control, auditing, and rotation mechanisms**. If a single file holds both config and secrets, consider separating them so read permissions can be scoped more tightly.

### 1.1. Threat Model

Before choosing how to store secrets, clarify what needs protection and against whom:

- Should unprivileged local users be prevented from reading secrets?
- Should other processes running under different service accounts be blocked from accessing them?
- Can anyone with access to logs, backups, or container images extract secrets?
- What can an attacker read if they hijack control of the very process that uses the secret?
- Can operators view secret values in the deployment system, or only provisioning status?

File permissions can stop unrelated accounts from reading contents. They cannot protect a secret from the very process granted read access if that process is compromised. Combine file permissions, process isolation, network controls, monitoring, and lifecycle management.

## 2. Configuration Read Permissions in the Operating System

### 2.1. File Permissions on Linux

Linux uses ownership and mode bits for basic access control. Each file has:

- **Owner:** the user account owning the file.
- **Group:** the group owning the file.
- **Other:** all remaining accounts.
- **Read (r):** read file contents.
- **Write (w):** modify file contents; metadata actions like changing owner or mode also depend on ownership and appropriate capabilities.
- **Execute (x):** execute a file; for directories, this means search/traverse, allowing passing through the directory to access items inside if other permission conditions hold.

The three permission groups are commonly expressed as three octal digits:

| Value | Permissions | Meaning |
|---|---|---|
| 7 | `rwx` | Read, write, and execute/search |
| 6 | `rw-` | Read and write |
| 5 | `r-x` | Read and execute/search |
| 4 | `r--` | Read only |
| 0 | `---` | No permissions |

Example:

    -rw-r-----  root  myapp  /etc/myapp/credentials/db-password
    drwxr-x---  root  myapp  /etc/myapp/credentials

In this example, the file belongs to **root:myapp** with mode **0640**. Root can read and write; members of group **myapp** can read; other accounts have no access. The directory has mode **0750**, allowing root to manage it and group **myapp** to traverse it to reach the file. The group needs search permission on every parent directory in the path.

File read permission alone is insufficient if the user lacks traverse permission on a parent directory. Conversely, a directory may allow traversal while the file inside still denies reads. When diagnosing permission errors, inspect the entire path.

### 2.2. Principle of Least Privilege

A service should run under a dedicated account, such as **myapp**, with only the groups and permissions needed for its work. Do not run every service as **root** merely to avoid config read-permission errors.

Example layout:

    /etc/myapp/
      app.conf
      credentials/
        db-password
        api-token

Policies to apply:

- Config directory managed by root, modifiable only by admin accounts.
- Non-secret config files readable only by needed accounts.
- Credentials directory traversable only by root and the service group.
- Secret files readable only by the service account or service group.
- Application account cannot overwrite secret files unless needed.
- Logs and temporary data have separate permissions, never sharing the credentials directory.

Example preparing directory and file on Linux:

    sudo install -d -o root -g myapp -m 0750 /etc/myapp/credentials
    sudo install -o root -g myapp -m 0640 /dev/null /etc/myapp/credentials/db-password

The second command creates an empty file with the specified owner, group, and mode. A secret provisioning tool must write contents via an appropriate mechanism. Never pass secret values directly on the command line or into shell history.

If the application runs as **myapp** and belongs to group **myapp**, it can read the file in this example. If only one process needs to read the secret, set the owner to the service account and mode `0600` to narrow access further.

### 2.3. Umask and Default Permissions

When a process creates a file, the final mode depends on the mode requested by the application and the process's **umask**. **umask** masks out bits from the requested mode; it never grants extra permissions on its own.

Example:

    umask 077

With this umask, a new file requested at mode 0666 typically gets effective permissions 0600; a new directory requested at mode 0777 typically gets effective permissions 0700. Applications can request different modes, so verify permissions after creation.

Do not assume every application inherits the desired umask. Configure umask in the service manager or launch environment and verify the actual resulting mode.

### 2.4. ACLs and Extended Permissions

Mode bits distinguish only owner, group, and other. POSIX Access Control Lists (ACLs) allow granting rights to specific users or groups without changing the primary owning group.

Check example:

    getfacl -p /etc/myapp/credentials/db-password

Example granting read access to a specific operations account:

    sudo setfacl -m u:deploy-reader:r-- /etc/myapp/credentials/db-password

ACLs provide granular control, yet complicate auditing. Always inspect the ACL mask as well because the mask caps effective permissions of named user and group entries. When revoking access, remove the corresponding entry and re-read the ACL to confirm.

Avoid accumulating temporary ACLs without owners and expiration dates. Each added permission is another access path to manage.

### 2.5. Checking Effective Permissions

The following commands inspect metadata and paths without printing secret contents:

    stat -c '%A %U:%G %n' /etc/myapp/credentials/db-password
    namei -l /etc/myapp/credentials/db-password
    getfacl -p /etc/myapp/credentials/db-password

- **stat** reports mode, owner, group, and filename.
- **namei -l** displays permissions on every component along the path.
- **getfacl** reports ACLs and the mask if present.

Check which groups a service account belongs to with **id myapp**. Do not use **cat**, **head**, **grep**, or debug commands that print secret contents just to verify the file exists. If a value needs verification, use a controlled validation check that does not echo the value to terminals or logs.

### 2.6. Read Permissions on Windows

Windows uses Access Control Lists (ACLs) attached to an object's security descriptor. An ACL can grant or deny permissions to specific users, groups, or service identities.

For secret files, typically restrict permissions to:

- The exact service account needing read access.
- **SYSTEM** if the service manager or OS needs management access.
- Approved administrative groups for operations and recovery.

Example checking ACLs:

    icacls C:\ProgramData\MyApp\credentials\db-password

During deployment, inspect permissions inherited from parent directories. A file with a tight ACL sitting inside a directory where others can replace or rename files can still be attacked via object replacement. Protect both the directory and the file, and verify the actual service identity used by the process.

## 3. Storing and Distributing Secrets

### 3.1. Keep Secrets Out of Source Code

Do not hardcode passwords, API tokens, or private keys in source code. Such data can persist in:

- Git history and older commits.
- Pull requests, patches, and repository clones.
- Container images or installation packages.
- CI/CD build logs, artifacts, and caches.
- Developer workstation backups.

Deleting a secret line in a new commit does not remove the value from history. If a secret was committed to a repository or artifact potentially accessible to others, treat it as compromised: revoke or rotate the value, and then clean history and copies per organizational policy.

**.env** files can be handy in local development, yet should not be treated as safe by default. If used, exclude secret-bearing files from version control, restrict read permissions, and keep them out of images or release bundles.

### 3.2. Secret Managers and Key Stores

A secret manager stores secrets centrally and controls delivery to applications. For example, a system might use a cloud provider's secret management service, Vault, or an internal secret store.

A secret manager typically supports:

- Authenticating applications via workload identity or machine identity.
- Granting read permissions per secret, environment, or application group.
- Versioning and change history.
- Recording audit events when secrets are read, created, or revoked.
- Rotating secrets and updating consumers.
- Integrating with KMS or HSM to protect encryption keys.

Not every secret manager automatically secures the entire lifecycle. Verify how workloads authenticate, access policies, encryption at rest and in transit, backup policies, auditing, and recovery procedures.

### 3.3. Encryption at Rest and in Transit

Secrets should be protected while moving over networks and while stored on media:

- **Encryption in transit:** use authenticated, encrypted protocols such as properly configured TLS when fetching secrets from remote services.
- **Encryption at rest:** encrypt data stored on disk, in backups, or in secret stores.
- **Key separation:** keys used to encrypt secrets must be managed separately from the encrypted data. If both key and ciphertext leak together, encryption loses effectiveness.
- **Access control:** encryption alone does not replace read permissions. An application permitted to decrypt can still expose plaintext via logs or memory dumps.

A KMS (Key Management Service) helps manage encryption keys and govern cryptographic operations. An HSM (Hardware Security Module) can keep keys inside protected hardware and perform operations without exporting private keys to the application. Selection depends on security needs, cost, and platform.

### 3.4. Delivering Secrets to Processes

There are several ways to pass secrets into an application. Evaluate which interfaces might expose them.

**Environment variables** are convenient for configuration, yet values are inherited by child processes and can appear in diagnostics or crash dumps. On Linux, readability of **/proc/<pid>/environ** depends on permissions, procfs settings, and kernel access controls. Therefore, environment variables should not be treated as a secret store with absolute isolation guarantees.

**Command-line arguments** can show up in process listings or monitoring tools. Avoid passing passwords via **--password=...** or placing tokens directly after a command name.

**Dedicated credential files** allow applying owner, group, ACLs, and modes. Applications read the file at startup or on demand, though paths, parent directories, and file lifetimes must be protected.

**File descriptors or IPC channels** can reduce exposure via filenames or command lines. Protect sender/receiver processes, descriptor permissions, and data lifetimes.

With systemd, a service can use **LoadCredential=** to supply dedicated credentials via a systemd-managed credentials directory. The service reads the corresponding file under the path indicated by the **CREDENTIALS_DIRECTORY** variable. Configuration example:

    [Service]
    User=myapp
    Group=myapp
    LoadCredential=db-password:/etc/credstore/db-password

This mechanism delivers credentials to the specific unit without embedding values directly in the unit file. **LoadCredential=** does not automatically mean the source file is encrypted at rest. When encrypted storage is needed, consider **LoadCredentialEncrypted=** on supporting systemd versions and platforms, while managing decryption keys properly.

### 3.5. Keep Secrets Out of Deployment Tooling

CI/CD pipelines may need secrets to log into registries, deploy applications, or run tests. Ensure you:

- Use the CI/CD secret store with access scoped per repository, environment, or job.
- Grant secrets only to jobs that need them, not every step.
- Never print secret variables in scripts or enable shell trace modes while handling secrets.
- Never pass secrets via command-line flags if the tool supports stdin, file descriptors, or safer credential stores.
- Never store secrets in job artifacts, caches, logs, or job outputs.
- Revoke runner or job credentials upon completion if they are ephemeral.

CI/CD log masking can hide registered strings, yet is not a complete security barrier. Encoding, transforming, or splitting values can defeat masking. The best design keeps secrets out of output from the start.

## 4. The Secret Lifecycle

Secrets must be managed from creation through revocation. A basic lifecycle includes:

1. **Provision:** generate credentials from a reliable source with appropriate entropy and length.
2. **Store:** place in a secret manager, key store, or permission-restricted file.
3. **Deliver:** authenticate the workload and deliver only the needed secret to the right process.
4. **Use:** bound scope, lifetime, and where the secret resides.
5. **Audit:** log who or which workload accessed what, when, and which action, without logging the secret value.
6. **Rotate:** replace secrets on schedule or upon risk signals.
7. **Revoke:** invalidate old credentials and unneeded copies.
8. **Destroy:** purge data and versions per retention, backup, and legal policies.

### 4.1. Rotating Without Causing Downtime

An application may not re-read a secret immediately when changed. If a credential changes on the server before clients update, connections fail. Rotation must coordinate both issuer and consumer.

A common rollout pattern:

1. Generate a new credential in the secret manager or authentication system.
2. Allow both new and old credentials to remain valid during a transition window if the service supports it.
3. Update the secret version or distribute the new credential to applications.
4. Perform a controlled reload or restart so consumers begin using the new value.
5. Verify authentication and application health via metrics, health checks, and audit events.
6. Revoke the old credential after confirming no consumers still use it.

Not every protocol supports two simultaneous credentials. When a transition window is impossible, plan maintenance windows, deployment ordering, or explicit rollback steps.

### 4.2. Responding When a Secret Is Suspected Exposed

When a secret is discovered in logs, repositories, tickets, or artifacts:

- Identify the secret type, permission scope, and accessible resources.
- Revoke or rotate the secret; never merely delete the log line or file containing the value.
- Check audit logs for anomalous usage.
- Locate copies in centralized logs, backups, caches, CI artifacts, and developer machines.
- Delete or restrict access to copies per data retention procedures.
- Trace how the value was written out and fix the data path to prevent recurrence.

If the secret grants access to critical data or services, prioritize revoking access and assessing impact before cleaning up copies.

## 5. Avoiding Secret Leaks via Logs

### 5.1. Why Logs Easily Expose Secrets

Logs are often shipped to centralized systems, retained longer than process lifetimes, and shared across operations teams. A seemingly harmless debug line can be copied into dashboards, alerting systems, tickets, or analytics tools.

Data that must not be logged directly:

- Passwords, API tokens, access tokens, and refresh tokens.
- HTTP **Authorization** headers, cookies, and session identifiers.
- Private keys, seeds, recovery codes, and credential contents.
- Connection strings containing username/password.
- Request/response bodies containing sensitive data.
- Query parameters holding tokens or access codes.
- Headers or payloads containing authentication material.

Stack trace logs can also leak secrets if exception messages include URLs with credentials, queries containing sensitive values, or fully serialized objects.

### 5.2. Log Field Allowlists

A safer approach defines upfront which fields may be logged. Example:

    {
      "timestamp": "2026-11-29T10:15:30Z",
      "level": "ERROR",
      "service": "payment-api",
      "request_id": "req-7f21",
      "operation": "database_authentication",
      "result": "failed",
      "error_code": "AUTH_REJECTED"
    }

This log shows which service failed, which operation failed, and which request to investigate. It does not need username/password or the full connection string.

Key principles:

- Prefer a log field allowlist instead of logging entire objects and trying to scrub sensitive fields afterward.
- Use credential-free correlation IDs to link logs across components.
- Log standardized error codes instead of raw input payloads.
- Do not log raw requests/responses in production without explicit need and controls.
- Restrict log read permissions, retention periods, and export capabilities.
- Apply redaction before data leaves the process or reaches the log sink.

### 5.3. Redaction and Masking

Redaction removes sensitive fields; masking replaces values with partial placeholders. For example, replace the `Authorization` header with **[REDACTED]** before logging.

Do not rely solely on regex searches like **password=** because secrets can appear inside JSON, URLs, exceptions, headers, nested objects, or other formats. Filtering must rely on schema and field classification.

Partial masking can still leak information if values have low entropy or predictable structure. For tokens and private keys, it is best to log no portion of the value at all. When correlation is needed, use a random ID or a keyed HMAC with a securely managed key rather than an unkeyed hash of a guessable value.

### 5.4. Logs, Traces, and Metrics Can All Leak

OpenTelemetry attributes, span events, baggage, metric labels, and exception metadata often flow into the same observability backends as logs. Anti-leak rules must therefore apply across all three telemetry types:

- **Logs:** events with messages and context.
- **Traces:** request span chains, which may hold URLs, headers, or custom attributes.
- **Metrics:** labels that can inadvertently contain user IDs, emails, tokens, or input strings.

Never put secrets, session IDs, or personal data into metric labels. High-cardinality values also inflate storage and query costs. Use labels with bounded value sets such as **operation**, **status**, or **error_code**.

### 5.5. Do Not Turn Logs into Copies of Config Files

Debug conveniences like dumping the entire configuration on startup can expose secrets from config files. Instead, log selected status details:

- Active profile or environment name.
- Configuration version.
- Secret reference name or version ID, not the secret value.
- Whether credentials have been loaded.
- Connection or authentication outcome.
- Update timestamp and reload result.

If inspecting config is needed, build a helper that outputs a scrubbed view with sensitive fields removed and test that helper as part of the application.

## 6. Secrets in Memory and Process Lifetimes

When an application needs to authenticate, the secret must eventually exist in usable form in process memory. File permissions and encryption at rest do not stop a process already permitted to read the secret from accessing that value.

Principles to reduce risk:

- Read secrets only when needed; avoid copying them across many objects or global variables.
- Limit how long secrets remain in memory if architecture allows.
- Never include values in exceptions, assertion messages, debug dumps, or crash reports.
- Restrict debugger and core dump access on service hosts.
- Never share service accounts across unrelated applications.
- Where possible, use signing or decryption APIs from KMS/HSM so the application never exports private keys.
- Design controlled credential reloads to swap secrets without logging them.

In some runtimes, strings are immutable or memory is managed by a garbage collector, so applications cannot guarantee immediate erasure of all copies. Overwriting a buffer reduces the lifetime of application-controlled copies, yet is not an absolute guarantee if the runtime or libraries made extra copies.

## 7. Access Control on Logs and Operational Configuration

Protecting contents at write time is not enough. Systems must govern who can read, edit, export, and delete logs or configurations.

For logs:

- Separate operations groups needing log visibility from groups administering the secret store.
- Apply role-based access control by service, environment, and sensitivity.
- Protect centralized logs with encryption and access auditing.
- Limit retention periods to purpose and compliance needs.
- Control downloading, sharing, and exporting logs into tickets or external tools.

For configuration:

- Only deployment pipelines or admin accounts may modify production configurations.
- Applications need only read permissions on config at runtime unless updates are required.
- Separate read rights for ordinary configuration from read rights for secrets.
- Check inherited permissions, ACLs, symlinks, and parent directories.
- Record config versions and authors to support rollback and investigation.

A file with mode 0640 can still be exposed if the owning group contains too many users or a parent directory lets others replace the file. Inspect permissions along the entire path and against the real process identity.

## 8. Practical Scenario: A Service Connecting to a Database

Suppose the **orders-api** service connects to PostgreSQL. Configuration includes hostname, port, database name, username, and password.

A risky implementation puts the full connection string in an environment variable, passes it via launch arguments, and logs the entire config on startup. On authentication failure, an exception may write the connection string into logs. The value can show up in process listings, crash dumps, CI logs, and observability systems.

A tighter design can work as follows:

1. Store hostname, port, and database name in ordinary configuration.
2. Store the password as a secret in a secret manager or permission-restricted credential file.
3. Run **orders-api** under a dedicated service account.
4. Grant read permission for that exact secret to that workload identity or service account.
5. Read the credential via secret API, systemd credential, or permissioned file.
6. Establish the connection without logging passwords or connection strings.
7. When authentication fails, log **operation=database_authentication**, **result=failed**, and a standardized error code.
8. Track secret versions and rotate with an appropriate transition window.
9. Revoke the old credential after confirming all instances use the new value.

Safe log example:

    {
      "service": "orders-api",
      "operation": "database_authentication",
      "result": "failed",
      "error_code": "AUTH_REJECTED",
      "secret_version": "db-password-v12"
    }

**secret_version** is a version identifier, not the secret content. Still, log this metadata only if it does not reveal sensitive infrastructure details under organizational policy.

## 9. Deployment Checklist

Before putting a service into production, verify:

1. Have configuration fields been classified into secrets versus ordinary configuration?
2. Have secrets been kept out of repositories, images, artifacts, and shell history?
3. Does each service have its own account or workload identity?
4. Do secret files have tightly restricted owner, group, mode, and ACLs?
5. Do parent directories have appropriate traversal and modification permissions?
6. Does the application really need write permission on secrets, or only read?
7. Do secrets stay out of `argv`, environment, exceptions, debug output, and crash dumps?
8. Do logs, traces, and metrics apply allowlists or redaction for sensitive fields?
9. Is log read access restricted and audited?
10. Are rotation, revocation, and secret-exposure incident procedures in place?
11. Are tests in place confirming secret values do not appear in logs or artifacts?
12. Is there a backup and recovery plan for the secret store that protects encryption keys?

## 10. Self-Check Questions

1. Why must a database password be managed differently from a listening port number?
2. What does mode 0640 permit for owner, group, and other?
3. Why does execute permission on a directory mean something different from execute permission on a file?
4. How does umask affect newly created file permissions?
5. Why can environment variables and command-line arguments leak secrets?
6. Which steps in the secret lifecycle must a secret manager control?
7. Why does encryption at rest not replace read permission controls?
8. When rotating a password, why must update ordering be coordinated between server and consumers?
9. Why should full requests or connection strings not be logged when authentication fails?
10. In what ways can logs, traces, and metrics leak data?
11. When a token is suspected leaked, why is deleting log lines insufficient to resolve the incident?
12. How can you verify read permissions on a secret file without printing its contents?

Good secret management is the outcome of multiple controls working together: accurate data classification, least-privilege permissions, controlled delivery, bounded lifetime usage, rotation and revocation, and keeping sensitive values out of logs and telemetry. When these layers are designed together, applications remain diagnosable and operable without turning observability systems into a secret leak source.
