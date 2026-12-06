# How Secrets Differ from Regular Configuration

An application needs many pieces of information to operate: network ports, service names, logging modes, database addresses, API keys, and connection passwords. These values are often grouped under the umbrella term "configuration," yet they do not carry the same level of sensitivity. An HTTP port or log level can appear openly in a configuration file; a database password or private signing key must be strictly protected.

Within the deployment lifecycle of **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, distinguishing regular configuration from secrets is a vital step toward delivering the right data into the right environment. Artifacts should contain the program and necessary non-secret resources. Environment-varying values are provided at runtime. Secrets are managed through dedicated mechanisms featuring access control, access logging, and support for revocation or rotation.

## 1. Configuration and Secrets Address Two Different Needs

**Regular configuration** describes how an application should behave in an environment. For example:

- The port on which a service listens.
- Logging level and log format.
- Queue names or database names.
- Connection limits, timeouts, and batch sizes.
- Feature flags or processing modes.
- Endpoint addresses of supporting services.

**Secrets** are information that must be strictly controlled because unauthorized parties who obtain or use them could access resources, impersonate identities, decrypt data, or perform privileged actions. Examples include:

- Passwords and connection strings containing authentication credentials.
- API tokens, access tokens, and refresh tokens.
- Private keys of asymmetric key pairs.
- Encryption keys or signing keys.
- Credentials for service accounts, database accounts, or cloud accounts.
- Recovery codes or single-use authentication credentials.

The core distinction lies in security requirements. Regular configuration generally requires correctness, integrity, and controlled changeability. Secrets additionally require confidentiality: only authorized identities may read or use the value. Secrets also require integrity; if replaced by an attacker's value, the application might connect to a rogue system or sign data with the wrong key.

Not every configuration value is harmless. Internal hostnames, network topologies, bucket names, or administrative service addresses can reveal system architecture. Some values that are not credentials still require restricted distribution. Organizations should therefore classify data by impact if exposed, altered, or lost, rather than relying solely on field names.

| Data Category | Examples | Appropriate Controls |
|---|---|---|
| Low-sensitivity configuration | HTTP port, log level, timeout limits | Version control, change review, per-environment checks |
| Internal configuration | Internal hostnames, admin endpoints, topology | Restrict viewers on a need-to-know basis |
| Authentication secrets | Passwords, API tokens, credentials | Secret manager, least-privilege access, auditing, and rotation |
| Cryptographic keys | Private keys, encryption keys, signing keys | KMS or HSM when appropriate, usage restrictions, key lifecycle management |

## 2. Why Secrets Should Not Be Stored Alongside Regular Configuration

A configuration file may be stored in a repository, reviewed via pull requests, and distributed broadly across environments. That works well for values requiring change control and history review. If a password or token is placed in the same file, everyone and every system with repository read access can reach that secret.

Once a secret is committed, deleting the line containing the password in a new commit does not remove the secret from Git history, clones, caches, logs, or previously created artifacts. Removing content from the current branch only modifies the current state; exposed credentials must be revoked or rotated.

Putting secrets into artifacts also creates long-lived risks. Images may be copied across registries, caches, deployment hosts, and backups. If a password is written into an image layer, deleting the file in a subsequent layer does not necessarily eliminate the data from earlier layers. Anyone authorized to pull the image can inspect its layers and recover the value.

Common places where secrets leak accidentally:

- Source code, sample configuration files filled with real values, and commit history.
- Dockerfiles, build arguments, build scripts, or shell commands.
- CI/CD logs, test outputs, and error reports.
- URLs containing username/password or tokens in query strings.
- Error messages, exceptions, traces, and crash dumps.
- Shell history, terminal transcripts, and temporary files.
- Environment variables or process information readable by other users on the host.
- Backup files, configuration exports, or customer support records.

Processes must therefore prevent secrets from appearing in locations with broad access or long retention. When a secret must traverse a channel, restrict recipients, lifetime, and logging capability.

## 3. Where Should Secrets Be Stored?

A **secret manager** is a dedicated service for managing sensitive values. It typically provides an API for reading secrets, identity-based access control, encryption at rest and in transit, audit logs, secret versioning, and rotation mechanisms. Some systems also support generating ephemeral credentials rather than storing long-lived passwords.

Common options include:

- Cloud provider secret managers.
- Vault or self-hosted secret management services.
- Key Management Service (KMS) for managing encryption keys and cryptographic operations.
- Hardware Security Module (HSM) when keys require protection in dedicated hardware.
- Credential stores integrated with deployment platforms or CI/CD systems.

Choose storage based on the identity model, deployment environment, audit requirements, resilience, and application integration method. Avoid creating fragmented secret stores when the organization already operates a centrally governed platform.

A sound secret store should uphold these principles:

1. **Encryption at rest and in transit:** use platform-supported encryption; protect root encryption keys via KMS or equivalent mechanisms when needed.
2. **Least privilege:** each workload may read only the exact secrets it needs, in the specific environment and time window required.
3. **Workload identity authentication:** prefer service identities or identity federation rather than embedding a long-lived credential to fetch other credentials.
4. **Auditing:** record identity, timestamp, and read, modify, delete, or rotation operations; never write secret values into audit logs.
5. **Lifecycle management:** support creation, updating, versioning, rotation, revocation, and deletion per policy.
6. **Resilience:** maintain backup, recovery, and incident access-testing procedures.

Data encryption does not replace access control. If every workload shares a single key or a single account permitted to read all secrets, the blast radius of a compromised credential remains severe.

## 4. Supplying Configuration to Applications at Runtime

Low-sensitivity configuration can be managed in repositories per environment or supplied by a configuration management system. The application receives these values at startup or through supported configuration update mechanisms.

For example, a configuration file can contain regular values and only reference secrets:

~~~yaml
service:
  name: order-api
  port: 8080
  log_level: INFO

database:
  host: db.internal.example
  name: orders
  username_secret_ref: production/orders/db-username
  password_secret_ref: production/orders/db-password
~~~

Fields suffixed with **`secret_ref`** are identifiers used by the application or runtime to look up values in the secret store. They are not actual usernames or passwords. Reference names should also be governed if they expose sensitive internal information.

Separating references from values lets teams review configuration changes without granting secret-read access to every reviewer. Changing a reference name still requires testing because a broken reference can prevent the application from starting.

## 5. Delivering Secrets to Workloads

An application can use a secret only when the runtime supplies that value through a controlled mechanism. Common approaches include:

### Direct Access via Secret Manager API

The application authenticates using its workload identity and calls the API to fetch the secret. This allows picking up new versions without repackaging images and can leverage short-lived credentials. The application must handle timeouts, authentication errors, rate limits, caching, and secret rotation.

### Mounting Secrets as Files

The platform or an agent retrieves the secret from the secret manager and mounts it as a file readable only by the intended process or container. This often suits certificates, keys, or libraries that support reading credentials from files. File permissions, directory permissions, ownership, and post-rotation content updates must be controlled.

### Providing via Environment Variables

Some platforms can inject secrets into a process's environment variables. This integrates easily with many applications, but its limitations must be understood: environment variables can surface in process info, dumps, debug logs, or diagnostic tools if host permissions are not tightly controlled. Therefore, for high-value secrets or workloads on shared infrastructure, prefer workload identity, APIs, or appropriately permissioned file mounts.

No single delivery method fits every application. Decisions should weigh runtime capabilities, hot-reload requirements, secret type, and threat model. Regardless of method, secrets should exist only within the required scope and duration.

## 6. Never Put Secrets into the Build Process

Builds typically run on CI runners and produce artifacts that are stored, scanned, copied, and deployed across multiple environments. If a production secret is introduced during build time, it can persist in image layers, caches, logs, or intermediate artifacts.

For example, a Dockerfile should package only code and required runtime resources:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/order-api.jar app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "app.jar"]
~~~

The application receives configuration and secrets at runtime via the runtime environment. The Dockerfile contains no passwords, tokens, or private keys. Do not use build arguments as a way to pass long-lived secrets into images; build arguments and build metadata can be persisted or observed depending on tooling.

If a build step needs authentication to download private dependencies, use the platform's dedicated build-secret mechanism, granting read-only permissions scoped strictly to the step that needs it. Do not write credentials into files included in the build context or final layers. Once the build finishes, temporary credentials must expire or be revoked according to policy.

Pipelines should clearly separate:

- **Build identity:** permissions required to fetch source code and dependencies.
- **Publish identity:** permissions to push artifacts to the designated repository.
- **Deploy identity:** permissions to deploy to the target environment.
- **Runtime identity:** permissions the running application needs to call services or read secrets.

Do not use a single broadly privileged admin account across all steps. If a runner or workload is compromised, separating identities limits the permissions an attacker can exploit.

## 7. Using Workload Identities and Short-Lived Credentials

Long-lived credentials can remain valid for months or years. If exposed, they provide an extended window of unauthorized access until discovered and revoked. Short-lived credentials narrow the timeframe in which a credential can be abused.

For workloads running on cloud or platforms supporting identity federation, applications can use workload identity to obtain short-lived tokens. Tokens are issued with specific audience, scope, lifetime, and policies. For example, a service needing only to read a database connection secret can be granted read access solely to that one secret in production.

In CI/CD, federation mechanisms such as OIDC allow a runner to prove a workflow's identity to a cloud provider and receive temporary credentials. This avoids storing long-lived access keys in pipeline secret variables. Trust policies must restrict which repositories, branches, environments, or workflows may assume permissions.

Short-lived credentials are not automatically safe if the granted permissions are overly broad. Restrict scope, lifetime, target audience, and issuance conditions, while monitoring token issuance and resource access.

## 8. Distinguishing ConfigMap and Secret in Kubernetes

In Kubernetes, a ConfigMap is used to supply non-secret configuration data to Pods. A Secret is designed to store sensitive data such as tokens or passwords. However, placing data in a Secret object does not automatically make it secure.

Key points to understand:

- Data in Kubernetes Secrets is typically represented in Base64 in manifests or API views. Base64 is only an encoding format, not security encryption.
- Encryption at rest must be configured for Secret data in the control plane datastore following the version and platform guidelines in use.
- RBAC must restrict which identities can read, create, or modify Secrets. Permission to read or create Pods in a namespace can also create an indirect path to Secrets mounted into those Pods.
- Do not commit manifests containing decoded secret values or content reversible back to real secrets into a repository.
- Consider audit logs, node access permissions, datastore backups, and observability tools that might capture sensitive data.

Example of a Pod referencing a separately created and managed Secret:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: order-api
spec:
  containers:
    - name: app
      image: registry.example.com/order-api@sha256:VERIFIED_DIGEST
      env:
        - name: DB_PASSWORD
          valueFrom:
            secretKeyRef:
              name: order-db-credentials
              key: password
~~~

This YAML snippet only illustrates how to reference a Secret; it neither creates the Secret nor contains password values. In real environments, evaluate whether environment variables are appropriate or whether mounting secrets as files or integrating an external secret manager is preferable.

## 9. Rotation, Revocation, and Updating Secrets

**Rotation** replaces an active secret with a new value on a schedule or in response to an incident. Rotation shortens the lifetime of older credentials and supports security policy compliance.

A rotation process must coordinate both the credential issuer and the application side:

1. Create a new credential with equivalent or narrower permissions than the old credential.
2. Store the new version in the secret manager.
3. Update the application or runtime to pick up the new value.
4. Verify connectivity and application behavior using the new credential.
5. Confirm no workload still depends on the old credential.
6. Revoke the old credential and record the rotation outcome.

If the target system supports two active credentials briefly, a transition window can prevent downtime. For example, create a new database user, gradually update instances, verify connectivity, and then disable the old user. For certain signing or encryption keys, plan compatibility and the ability to verify data created under the prior key.

Not every secret can be rotated without restarting the application. Some libraries read credentials only at startup; some platforms update mounted files without the application automatically reloading them. Know when the application reads secrets, how long it caches them, and how it reloads. When a restart is required, rollouts must ensure new instances are healthy before replacing old instances.

**Revocation** differs from rotation. Rotation replaces an active value with a new one; revocation renders the old credential unusable. When a token is discovered to be compromised, immediate revocation may be necessary even if it causes disruption, followed by deploying a replacement credential and restoring service.

## 10. Responding When a Secret Is Exposed

When a secret is suspected of being exposed, deleting the value from a screen or creating a new commit is insufficient. The team must determine what permissions that secret grants, where it applies, and for what time window.

A basic response workflow:

1. **Contain impact:** identify the secret type, affected systems, and granted permissions. If unauthorized use is possible, revoke or disable the credential per incident procedure.
2. **Replace:** generate a new value, update the secret manager, and transition workloads to the new credential.
3. **Investigate:** review audit logs, access history, pipelines, repositories, registries, and target systems across the relevant timeframe.
4. **Scrub exposure sources:** remove the secret from logs, artifacts, or repositories via a controlled process; handle accessible copies and caches.
5. **Verify:** confirm the old credential is disabled, the new credential works, and no anomalous access remains.
6. **Improve:** identify the root cause and add checks to prevent secrets from being committed, packaged, or logged again.

If a secret resides in Git history, rewriting repository history may be necessary in coordination with everyone using the repository. However, rewriting history does not replace revoking the credential because clones and copies may still exist.

## 11. Example: Configuring an Ordering Service in Staging and Production

An order API service runs in two environments. Both use the same artifact, while database names, log levels, and credentials differ.

| Property | Staging | Production |
|---|---|---|
| Artifact | Same tested digest | Same tested digest |
| Database host | Staging host | Production host |
| Database name | `orders_staging` | `orders` |
| Log level | `DEBUG` for testing window | `INFO` |
| Database credential | Staging-scoped secret | Production-scoped secret |
| Runtime identity | Permission to read staging secret | Permission to read production secret |

During deployment, the pipeline uses the same verified artifact and supplies environment-appropriate configuration. Staging workloads lack permission to read production secrets. Production workloads do not need staging passwords. Separating identities and secret scopes reduces the risk that a compromised test environment can be leveraged to access live data.

If the production database password needs rotation, the team creates a new credential, updates the production secret, and rolls out workloads in waves. After verifying every instance connects using the new credential, the team revokes the old credential. The artifact does not need to be rebuilt merely because a secret value changed.

## 12. Configuration and Secret Management Checklist

Before and during application operations, teams can verify:

- [ ] Regular configuration and secrets are classified by impact if exposed or altered.
- [ ] Repositories and artifacts contain no real credentials or private keys.
- [ ] Secrets are stored in an approved secret manager or dedicated system.
- [ ] Data is encrypted at rest and in transit according to policy.
- [ ] Every workload has its own identity and can read only required secrets.
- [ ] CI/CD credentials are separated across build, publish, and deploy; short-lived tokens are preferred.
- [ ] Logs, traces, crash dumps, and pipeline reports are controlled to prevent secret logging.
- [ ] Secret delivery methods match application capabilities and runtime permissions.
- [ ] Rotation, revocation, and credential lifetimes have clear owners or automated processes.
- [ ] An incident procedure exists for exposed secrets, including verifying old credentials are disabled.

Good deployment configuration lets teams change application behavior per environment without rebuilding artifacts. Secrets require a dedicated lifecycle: issued to the right identity, scoped strictly to what is needed, rotatable and revocable, with all critical access auditable. Properly separating these two categories of data makes pipelines easier to review, artifacts less risky, and production operations clearly controllable.
