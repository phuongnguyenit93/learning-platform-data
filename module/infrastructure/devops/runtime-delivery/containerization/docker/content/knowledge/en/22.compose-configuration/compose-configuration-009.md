# Distinguishing Compose Secrets From Encrypted Secret Management

## Objectives and Context

In the **Compose Configuration** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, Docker applications do not receive only ordinary settings such as service names, ports, or log levels. They also require sensitive data: database passwords, API tokens, private keys, signing keys, and credentials to fetch data or call external systems. Managing these values involves **Docker Engine, images, containers, filesystems, BuildKit, and Docker Compose**, directly impacting supply-chain security and operations.

Docker Compose supports the `secrets:` section to **declare secret sources and grant access per service**. This is an important feature, yet a common misconception must be avoided: **calling data a `secret` in Compose does not mean Compose automatically encrypts secret files on disk, creates a centralized secret vault, or rotates credentials automatically**.

This lesson clarifies the boundary between **delivering secrets into containers** (*secret delivery*) and **encrypted secret lifecycle management** (*encrypted secret management*). Initial examples use Docker Compose V2 on a Docker Engine running **Linux containers**. When referring to Docker Swarm, BuildKit, or cloud platforms, the lesson separates each mechanism rather than lumping them into one feature.

### Learning Outcomes

After this lesson, you can:

1. Distinguish **secrets**, non-sensitive configuration, environment variables, Compose `secrets`, Docker Swarm secrets, BuildKit build secrets, and external secret managers.
2. Explain why `services.<service>.secrets` must grant access **explicitly** even after top-level `secrets` declares a source.
3. Properly write Compose files using `file:` and `environment:` as secret sources, accessing contents via `/run/secrets/<name>` inside Linux containers.
4. Describe the **file bind mount** mechanism of standalone/local Compose and its limitations regarding encryption at rest, file permissions, UID/GID, rotation, and backups.
5. Compare with **Docker Swarm secrets**: transmitted via mTLS, stored in the encrypted Raft log, and delivered to tasks via an in-memory filesystem on Linux.
6. Evaluate **secret managers/KMS/Vault/encrypted Git secrets** by encryption, ACL/IAM, auditing, versioning, rotation, recovery, and workload delivery methods.
7. Distinguish secrets used **during image builds** (`RUN --mount=type=secret`) from secrets used **at container runtime** (`services.*.secrets`).
8. Practice provisioning a **dummy, non-real** secret to one Compose service and verifying another service does not receive that mount.
9. Design a **provision → deploy → read → rotate → revoke → audit** lifecycle without putting secrets into image layers, Git, Dockerfiles, or logs.
10. Troubleshoot missing secrets, wrong paths, permission errors, wrong images, stale mounts, and confusion between `docker compose` and `docker stack deploy`.

> **Key message:** Compose secrets primarily address **how an application receives secrets and which services get the secret file**. Encryption at rest, encryption-key management, centralized access control, and rotation do not appear automatically simply by writing `secrets:` in `compose.yaml`.

## 1. First, What Must Secrets Be Protected From?

A **secret** is information whose unauthorized disclosure could cause harm. Examples: database connection passwords, OAuth client secrets, repository/registry tokens, TLS private keys, paid API keys, or application encryption keys. Conversely, port `8080`, public hostnames, or log level `info` are typically **configuration**, and do not necessarily require handling as secrets.

### 1.1. Four States Requiring Protection

| Stage | Examples of where secrets appear | Risks | Appropriate controls |
| --- | --- | --- | --- |
| **At rest** | Host files, backups, CI runner disks, secret stores | Unauthorized file reads, lost disks, leaked backups | Storage encryption, filesystem permissions, KMS, encrypted backups |
| **In transit** | From secret store to workload/daemon, over APIs or networks | Eavesdropping, endpoint spoofing | TLS/mTLS, IAM/workload identity, peer authentication |
| **In use** | Mounted files, process memory, command lines, environment | Compromised process/host, debug dumps | Least privilege, isolation, restricted permissions, redaction |
| **Lifecycle** | Creation, updates, rotation, revocation, deletion, audit logging | Exposed/expired secrets still valid, lack of accountability | Versioning, TTLs, rotation, revocation, access logs |

A solution having **encryption at rest** does not equal absolute safety: when an application actually uses a secret, it still needs the **decrypted plaintext** in memory or a readable file. If a host administrator, Docker daemon, or process permitted to read that file is compromised, disk encryption alone does not block access once the system is unlocked.

### 1.2. Distinguishing Protection Layers

- **File packaging:** placing secrets at a file path rather than passing them directly in environment variables or command lines.
- **Per-service authorization:** only declared services see the Compose-provisioned secret file.
- **File permissions/ownership:** the kernel governs which processes inside the container or on the host can read the source.
- **Encryption at rest:** values stored on disk/backups are protected with encryption and dedicated keys.
- **Encryption in transit:** data is protected while moving across networks.
- **Secret manager:** can add identity, policies, versioning, auditing, rotation, dynamic credentials, and revocation.

**Never infer a stronger protection layer from a weaker one.** For example, a read-only mount at `/run/secrets/db_password` restricts writes through the mount, not proof that `./secrets/db_password.txt` on the host is encrypted.

### 1.3. Secret Lifecycle Diagram

```mermaid
flowchart LR
    A["Issuer / Secret manager"] --> B["Identity & read<br/>access control"]
    B --> C["Deliver plaintext<br/>to authorized workload"]
    C --> D["Container process<br/>reads secret"]
    A --> E["Rotation / versioning"]
    E --> C
    B --> F["Audit / revoke"]
    C -. "Avoid storing in<br/>images/logs/Git" .-> G["Build & runtime artifacts"]
```

When selecting technology, identify **assets to protect, trusted operators, when decryption occurs, and who can observe plaintext**. No mechanism lets a process use a secret while having zero access to plaintext at the moment of use.

## 2. Four Mechanisms Commonly Lumped Together as "Docker Secrets"

| Mechanism | Primary role | Data source and usage | Automatic encryption at rest? |
| --- | --- | --- | --- |
| `environment:` / `env_file:` in Compose | Pass configuration to processes/containers | Environment variables | **No**; not a secret store |
| `secrets:` in **standalone/local Docker Compose** | Deliver secret files per service | Typically from host files or env vars; mounted at `/run/secrets/...` | **Not guaranteed by Compose** merely by declaring `secrets:` |
| **Docker Swarm secrets** | Manage secrets for Swarm services | Docker secret objects, service/task grants, stored in encrypted Raft log, mounted via in-memory FS on Linux | **Yes**, with Swarm's specific encryption and limits |
| **External encrypted secret manager** | Centralized secret governance | Vault/cloud secrets/KMS or encrypted Git secrets with decryption/delivery workflow | **Depends on product and config**, not built into Compose |
| **BuildKit secret mount** | Supply temporary secrets **during image builds** | `RUN --mount=type=secret`, Compose `build.secrets` | Does not become a runtime secret; designed to avoid writing secrets into images when used properly |

Notice that **"Docker secrets"** can refer either to Docker Engine's **Swarm** mechanism or to the **`secrets` syntax in the Compose Specification**. Both overlap in how apps read files, yet **differ in management location, storage, and security guarantees**.

### 2.1. `environment`/`env_file` Are Not Secret Vaults

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_PASSWORD: "demo-only"
```

`demo-only` is purely illustrative, and `example/api:1.0` is a placeholder image. When real values are put in `environment`, they can show up in **container configuration, inspection, debug output, process environments**, or logs if printed by apps/CI. `.env` or `env_file` does not encrypt values; they merely provide variables to Compose or processes.

The difference does not make file secrets immune to leaks. It **reduces certain exposure paths via environment/config metadata** and scopes which service receives the mount, while plaintext must still be protected at source and runtime.

### 2.2. Compose Secrets Are Primarily a Delivery Model

For local Docker Compose Linux containers, Docker Docs describe delivering each secret as a **read-only single-file bind mount** into authorized containers. Files at `/run/secrets/...` are accessed via filesystem permissions. The host source file must still be protected as sensitive data.

Having Docker Compose attach a mount only to authorized services **does not mean** it created host encryption, KMS keys, file-access auditing, token expiry, or rotation workflows.

### 2.3. Swarm and External Managers Have Different Scopes

Docker Swarm secret objects are managed inside the swarm and delivered to Swarm services; never call a local Compose file an "encrypted Swarm secret." External managers can be specialized services offering IAM/KMS/auditing/rotation, yet still require an **integration mechanism** to deliver plaintext to applications. A Compose file by itself does not become a Vault or cloud Secrets Manager client.

## 3. Declaring Compose Secrets Properly at Two Levels

A Compose file delivering secrets to services requires **two steps**:

1. Declare the secret source under top-level `secrets:`.
2. Grant access per service via `services.<service>.secrets:`.

Declaring step 1 alone **does not automatically grant** the secret to every service in the project. Unlisted services continue running without receiving that secret mount.

### 3.1. `file:` Source and Short Syntax

Suppose the host has `./secrets/db_password.txt` provisioned securely and **not committed to Git**:

```yaml
services:
  database:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data

secrets:
  db_password:
    file: ./secrets/db_password.txt

volumes:
  pgdata: {}
```

This section illustrates how the **Docker Official PostgreSQL image** supports the `POSTGRES_PASSWORD_FILE` convention: the environment variable holds only the **path to the file**, not the password itself. Inside the Linux `database` container, the app/entrypoint reads the value from `/run/secrets/db_password`. Do not assume every image understands the `_FILE` suffix: it is a **convention supported by certain images**, so verify against the image in use.

Observe:

```text
Host (Docker daemon)
./secrets/db_password.txt   -- read-only mount -->   Container database
                                                  /run/secrets/db_password
```

If the directory containing the Compose file is the project directory, relative paths resolve according to active Compose file/project directory rules. With multiple `-f` files and a remote daemon, verify **which host resolves the source path**, rather than assuming a laptop path is transferred to the remote daemon.

PostgreSQL production note: changing `POSTGRES_PASSWORD_FILE` contents **does not automatically change the password of an existing database user**. Image initialization variables generally apply only when the database data directory is uninitialized. Rotation requires **updating credentials in both the DB and clients** alongside updating the secret source, not just replacing the file.

### 3.2. `environment:` Source: Variable Name, Not Token String in YAML

Docker Compose also supports sourcing secrets from an **environment variable of the process running Compose**:

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - api_token

secrets:
  api_token:
    environment: API_TOKEN
```

In the configuration above, `API_TOKEN` is the **environment variable name**, not the secret value. Docker Compose retrieves the source value from the variable supplied on the client side; the application inside the container reads `/run/secrets/api_token` if granted. `example/api:1.0` is an illustrative image; it **must be programmed to read the file** or have an appropriate entrypoint.

Bash shell example using a **dummy value**:

```bash
# Demo only: this value is not a real credential.
export API_TOKEN='demo-token-not-sensitive'
docker compose -f compose.yaml config
```

Never store real API tokens directly inside Compose files, scripts committed to repositories, or command arguments likely to enter shell history. A CI secret store can supply a temporary environment to a job, yet that **only shifts where the secret comes from** and does not prove the entire CI runner, shell, logs, and storage are secure.

**Compatibility:** `secrets.<name>.environment` is supported by Docker Compose, yet is not supported the same way when deploying via `docker stack deploy`; see the Swarm comparison in section 6. Always verify your actual version/CLI.

### 3.3. Long Syntax: Renaming the Secret File Inside the Container

When an application expects a specific file path:

```yaml
services:
  worker:
    image: example/worker:1.0
    secrets:
      - source: service_api_token
        target: worker_token

secrets:
  service_api_token:
    file: ./secrets/worker_token.txt
```

`target: worker_token` places the file at `/run/secrets/worker_token` for Linux containers per Compose semantics. `source` is the secret key in the Compose model; `target` is the filename seen by the service. Specifying `secrets: [service_api_token]` alone defaults to `/run/secrets/service_api_token`.

Do not confuse the **container target** with the host source path. Changing `target` does not create/encrypt a new copy of the secret and does not automatically alter read permissions of the source file.

### 3.4. Choosing Another Absolute Path

The Compose Specification also permits specifying a custom **target path** where supported by the platform:

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - source: api_token
        target: /etc/myapp/secrets/api-token

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

Before using a custom path, ensure the parent directory/path is compatible inside the image, the runtime user has permissions, and it does not shadow important files. The `/run/secrets/<name>` path is usually simpler, easier to review, and more compatible with tooling.

### 3.5. `uid`, `gid`, and `mode` Attributes Have Implementation Limits

Long syntax for service secrets can describe ownership and permissions:

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - source: api_token
        target: api_token
        uid: "10001"
        gid: "10001"
        mode: 0o400

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

**Especially important warning for local Docker Compose:** When the source is `file:`, Compose uses a bind mount for the source file; per Docker Docs, **`uid`, `gid`, and `mode` are not enforced as intended and may be ignored**. Never claim that `uid: "10001"` guarantees the file becomes owned by UID 10001 in all local Compose deployments.

With `environment:` sources, support for these attributes varies and depends on the Docker Compose implementation/version. In the Compose Specification, the default `mode` can be `0444` (readable by all users **inside the container** per Unix permissions), and write permissions are not granted on secret mounts. A secret being mounted read-only **does not** mean only root can read it. Inspect the **actual mode and UID/GID inside the container** and assess whether other processes in the same container can read it.

If an application runs non-root and the host source file has mode `0600` owned by a different UID, trying to read it may return `Permission denied`. The proper fix is choosing a secret delivery mechanism supporting workload identity/ownership or managing source file permissions per policy; **never default to `chmod 777` or running the app as root** to bypass the error.

### 3.6. Secrets Not Granted to a Service Do Not Appear Automatically

```yaml
services:
  api:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    secrets:
      - api_token

  metrics:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    # No secrets: api_token

secrets:
  api_token:
    file: ./secrets/demo_token.txt
```

`api` receives the mount; `metrics` does not. This implements **per-service least privilege** in Compose. Yet if both containers share another bind mount pointing to the same host secret directory, or hold elevated Docker daemon/host privileges, the ungranted service may still have other access paths. **Do not treat Compose `secrets` declarations as a complete security sandbox.**

## 4. Where Does a Local Secret File Actually Live?

With Docker Compose running Linux containers on a standard Docker Engine, Docker Docs describe secrets as provisioned via a read-only **single-file bind mount**. At runtime:

```mermaid
flowchart LR
    H["Host source<br/>./secrets/api-token.txt<br/>plaintext if stored as regular file"] --> M["Compose / Docker Engine<br/>read-only bind mount"]
    M --> A["Container api<br/>/run/secrets/api_token"]
    B["Container metrics<br/>not granted secret"] -. "No such mount<br/>per Compose model" .-> M
```

This creates several operational properties:

- **The host source** lives outside the image and container writable layer, and can remain after `docker compose down`.
- Secret files **do not need** to be baked into images with `COPY`; doing so increases the risk of storing plaintext in image layers/build cache/registries.
- The mount is **read-only** via Compose; containers cannot alter the contents through that mount, yet **the host or another privileged process** can still modify or read the source file.
- If the host file **does not exist**, configuration/mounting may fail; never let Compose silently create or use an empty file thinking credentials are valid.
- When changing the host source file, a running container **is not guaranteed hot-reload of the secret** in the way an application expects; read/reopen behavior, atomic-rename inodes, and mount mechanics all affect it.
- `docker compose down` is not a secure deletion command for host secret source files. Revoking tokens at the credential issuer is a separate action.

### 4.1. Why `/run/secrets` Does Not Automatically Mean RAM-Only Storage

In Swarm on Linux, Docker secrets are mounted from an **in-memory filesystem** for tasks. In local Compose with `file:` sources, `/run/secrets/...` is just the **default mount destination path**, while the source file can still sit on an ordinary host filesystem. **A directory name does not dictate encryption or physical storage location.**

If the host source file sits on an encrypted filesystem or administrator-configured tmpfs, data can inherit those storage properties. However, that is **protection from the host/storage layer**, not an automatic guarantee from declaring a Compose secret.

### 4.2. `docker inspect` Is Useful, Yet Should Not Be Published Wholesale

```bash
docker compose -p compose09_lab ps -q reader
docker inspect <container-id> --format '{{json .Mounts}}'
```

`<container-id>` is a placeholder for the real ID. With local Compose, `inspect` helps check mount `Type`, `Source`, `Destination`, and `RW`, though source paths can expose sensitive host directory layouts. **Never post raw `docker inspect`, debug logs, or screenshots to public channels** without reviewing contents first.

In terms of security, `.Mounts[].RW=false` only proves the mount is read-only; it does not answer "is the host source encrypted with KMS?" or "who can read the file on the host?"

### 4.3. Platform Scope

Per Docker Docs, **Compose secrets via file mounts** are supported for Linux containers; Windows containers have limitations regarding single-file bind mounts. Docker Swarm secrets on Windows use a different delivery mechanism and lack the same in-memory filesystem guarantee as Linux. Therefore, do not take Linux `/run/secrets/...` examples and claim they work verbatim on Windows containers.

## 5. At-Rest, In-Transit, In-Use: How Far Does Local Compose Protect?

When evaluating "are Compose secrets encrypted?", you cannot answer with a simple **yes/no** without specifying the **backend and data path**. With local Compose on Linux, a source file may be created, stored on the host, bind-mounted into a container, read by an app, and also appear in backups or app-generated logs. Each hop has its own protection model.

### 5.1. Encryption at Rest of the Source File

A file such as:

```text
./secrets/db_password.txt
```

created by an editor or CI tool and saved on the host disk **is not automatically encrypted by Compose**. If the file sits on a plaintext filesystem, it remains plaintext to anyone permitted to read host files. True at-rest encryption requires mechanisms like **full-disk encryption, encrypted volumes, filesystem encryption, or an encrypted secret store**, with corresponding key, boot, backup, and recovery management.

Even when a disk is encrypted at rest, a running system typically has the volume unlocked: privileged host users or the Docker daemon can access the secret. **Encryption at rest mitigates a specific threat model** and does not replace least privilege and host hardening.

### 5.2. Encryption *In Transit*

With local Compose, a file bind mount does not imply a dedicated encrypted secret-transport protocol managed by Docker Compose between a **secret manager and the workload**. When sourced from a host file shared via mount, data is read through the filesystem. If the Docker daemon is remote or another system pushes secrets from a vault to the host, determine **who transmits over the network, over which channel, where TLS/mTLS terminates, and how identity is authenticated**.

In Docker Swarm, Docker Docs describe a specific mechanism: when adding a secret, the manager receives it over the swarm's mTLS connection and stores it in an encrypted Raft log. **Do not extrapolate that guarantee to `docker compose up` on a standalone daemon.**

### 5.3. While *In Use*

An application connecting to a DB with a password must ultimately be able to use that credential. A process permitted to read `/run/secrets/db_password` can read the plaintext into memory. If the application logs passwords, produces core dumps, prints stack traces containing secrets, or converts secrets into environment variables inherited by child processes, the data can still leak.

Therefore:

- Runtime processes should run as unprivileged users per image capabilities, reading only granted secrets.
- Never `echo`/`cat` real secrets to terminals, CI logs, health logs, or metrics.
- Never expose debug endpoints returning environment variables, config files, or request headers containing tokens.
- Assess `/proc` read permissions, core dumps, container capabilities, host access, and debugging tools.
- Scope tokens by service/action/TTL; if one secret leaks, blast radius is limited.

### 5.4. Backups, Replication, and "Losing the Source File"

If a Compose file references `./secrets/api-token.txt`, backing up only the Compose YAML **cannot restore the secret**. Conversely, backing up the entire project directory can **accidentally copy plaintext secrets** onto less-controlled storage.

Establish clear policies:

1. Which system is the authoritative source of the secret and who owns it?
2. Do backups hold plaintext, ciphertext, or only metadata/secret references?
3. Who may decrypt/restore? Are decryption keys stored separately?
4. When migrating hosts, how are secrets provisioned securely?
5. After revocation, how are backups holding old versions managed under retention policies?

**Never** store real secrets in Git just for restore convenience. If an organization needs sensitive configurations in GitOps, use **encrypted secrets** with clear key management, review, and decryption workflows.

### 5.5. True/False Comparison Table

| Claim | Assessment | Explanation |
| --- | --- | --- |
| "Compose mounts secrets as files, so the app can avoid passwords in environment variables" | **True, when app supports reading files** | App must use the path or `_FILE` convention |
| "Having `secrets:` automatically encrypts the host source file" | **False** | Local Compose provides no host-source encryption guarantee |
| "Only services granted the secret receive the Compose secret mount" | **True per model** | Does not automatically eliminate other host access paths |
| "`RW=false` proves the source is KMS-protected" | **False** | Read-only mount differs from encryption |
| "`/run/secrets/` always lives on tmpfs" | **False across all backends** | Swarm Linux differs from local Compose bind mounts |
| "Swarm secrets use encrypted Raft and mTLS" | **True within Swarm scope** | Requires real Swarm services/secrets |
| "Rotating a password in a store automatically updates the database and clients" | **False** | Still requires credential sync/versioning/reload/DB update |
| "KMS can protect keys to decrypt a secret source" | **Possible, if properly integrated** | Compose does not call KMS automatically from `secrets: file:` |

## 6. Docker Swarm Secrets: Encrypted Mechanism, Yet Not Local Compose

Docker Swarm is an orchestration mode with managers, workers, services, and tasks. **Swarm secrets** are created/managed via the Docker Engine Swarm API and assigned to authorized **services**. Docker Docs describe these properties:

- Secrets are managed by Swarm managers.
- Communication to managers uses **mutual TLS** between Swarm components.
- Secrets are stored in an **at-rest encrypted Raft log**, replicated across managers per Swarm design.
- For authorized tasks on Linux, secrets are mounted in an **in-memory filesystem**, typically at `/run/secrets/<name>`.
- When a task stops, the decrypted secret mount is unmounted from the task environment per Swarm mechanics.

These are **specific guarantees of the Swarm backend**. That does not mean Swarm manager owners or host root can be omitted from the threat model. Swarm managers and decryption keys must be protected; **autolock** can help protect decryption keys across daemon restarts, with operational trade-offs around unlocking/recovery.

### 6.1. Swarm Secret Lifecycle Illustration (Not Lab Commands)

```text
Secret source (created by operator)
      |
      v
Docker Swarm manager -- mTLS / policy / encrypted Raft log
      |
      v
Swarm service granted secret
      |
      v
Running task on Linux: in-memory secret mount
      |
      v
Application reads /run/secrets/<name>
```

Administrative commands:

```bash
# Only to recognize Docker Swarm syntax.
# DO NOT run on shared machines not configured for Swarm.
docker secret ls
docker secret inspect <swarm-secret-name>
docker service inspect <swarm-service-name>
```

`<swarm-secret-name>` and `<swarm-service-name>` are placeholders. Never run `docker swarm init`, `docker secret create`, `docker service update`, or rotation operations on production clusters for this lesson. `docker secret inspect` shows metadata, **not a dump of plaintext secrets**.

### 6.2. `docker compose up` Differs From `docker stack deploy`

| Aspect | `docker compose up` | `docker stack deploy` in Swarm |
| --- | --- | --- |
| Primary environment | Docker Compose application on Engine backend | Swarm stacks/services |
| Execution entities | Containers per Compose project | Swarm services/tasks |
| `file:` source for Compose secrets | Local Compose provides via file bind mount | Swarm creates secret objects from files on deploy per CLI capabilities |
| `environment:` source on top-level Compose secret | Supported by Docker Compose | **Not supported** by `docker stack deploy` with the same syntax |
| Storage encryption | Not guaranteed for local source files | Swarm encrypted Raft log for secret objects |
| Delivery to tasks | Compose attaches single-file mount to container | Swarm manager delivers secret to authorized tasks |
| Secret rotation | Needs workflow to update source and recreate/reload | Typically creates new secret version and updates services |

**Compatibility:** A Compose file valid under `docker compose` **is not automatically** fully supported by `docker stack deploy`, especially newer Compose fields and `secrets.environment`. Check CLI/Swarm version documentation; never switch deployment modes merely by swapping commands without re-verifying configuration.

### 6.3. Swarm Encryption Does Not Solve Everything

Even when Swarm encrypts secrets in the Raft log and uses mTLS:

- Authorized processes can still read plaintext.
- High-privilege containers/hosts remain part of the attack surface to defend.
- Applications can still log secrets or leak them in payloads or image artifacts.
- Overly broad grants or failure to revoke expired secrets remain risks.
- Rotating credentials for external systems (databases, SaaS APIs) still requires coordination with applications.

Thus **Swarm encrypted secrets** are one useful defense layer; production systems still require auditing, least privilege, key backups, identity, and incident response.

## 7. Encrypted Secret Managers: Compose Is a Consumer, Not a Vault

A dedicated secret manager can provide: **encryption at rest, key management, workload-level IAM/ACL controls, secret versioning, access auditing, TTL/rotation, and sometimes dynamic credentials**. Example solution groups:

- **HashiCorp Vault** or internal vault systems: policies, auth methods, dynamic leases, and configurable audit devices.
- **Cloud secret services** such as AWS Secrets Manager, Google Cloud Secret Manager, Azure Key Vault: encrypted storage, IAM, auditing, and service-specific APIs/versioning.
- **KMS**: manages and applies encryption keys; can encrypt/decrypt other data. **KMS is not automatically a secret manager holding all passwords**, unless a solution builds storage and lifecycle management on top.
- **Encrypted configuration in Git** such as SOPS or equivalent GitOps workflows: **ciphertext is committed**; decrypted at deployment time by an identity authorized to use the key. Docs/Git hold no plaintext, yet runtime and memory still require protection.
- **Kubernetes Secrets + envelope encryption/CSI/external secrets**: behavior depends on enabling encryption at rest, RBAC, kubelet/node access, and integrated plugins. Never assume Kubernetes Secrets are KMS-encrypted by default without inspecting cluster configuration.

There is no single formula. Choose solutions based on where applications run, host compromise risks, audit/compliance requirements, rotation frequency, uptime, SLAs, and operational budget.

### 7.1. Two Integration Patterns With Compose

**Pattern A — Provision Files Before Running Compose:**

```mermaid
flowchart LR
  STORE["Encrypted secret store"] -->|"IAM/TLS, authorized client"| JOB["Trusted deployment agent"]
  JOB -->|"Creates temp file with strict ACL"| HOST["Host source /run/private/..."]
  HOST -->|"Compose file secret"| CON["Container /run/secrets/token"]
```

A deployment agent fetches secrets over an authenticated API, writes files into a protected host path (possibly tmpfs/an encrypted volume), sets minimal permissions, then runs `docker compose up`. Afterward it applies deletion/cleanup, revocation, and rotation policies. **Plaintext still exists temporarily on the host and inside the container**; permissions on both must be governed.

**Pattern B — Runtime Integration With Workload Identity:**

```mermaid
flowchart LR
  APP["Container app"] -->|"Workload identity / mTLS"| VAULT["External secret manager"]
  VAULT -->|"Secret/short-lived credential"| APP
  AUDIT["Audit / policy / revoke"] --> VAULT
```

The application or a trusted sidecar/agent accesses the secret manager at runtime, optionally caching in memory, refreshing per TTL, and revoking when done. This avoids exposing plaintext to Compose files, yet the app/agent must **bootstrap trust (identity)** and handle network outages, token refreshes, and secret expiration.

**Do not invent secret-manager plugin syntax inside Compose `secrets:` assuming Compose integrates natively with that service.** An actual component or deployment pipeline must fetch/decrypt/provision the secret.

### 7.2. Envelope Encryption and KMS

A common pattern:

1. Secret data is encrypted using a **data encryption key (DEK)**.
2. The DEK is protected by a **key encryption key (KEK)** inside a KMS or HSM.
3. Only authorized identities can call decrypt/unwrap to obtain plaintext.
4. Auditing and KEK/DEK rotation policies exist alongside designed backup/recovery.

This separates permission to store **ciphertext** from permission to use the **decryption key**, though decrypting at deploy time still produces temporary plaintext. Never put KEKs directly into Compose files or all containers' environments.

### 7.3. Evaluating Capabilities per Product

| Requirement | Verification questions |
| --- | --- |
| Encryption at rest | Where is data/ciphertext stored, which key is used, who can decrypt? |
| Secure transit | Do APIs enforce TLS/mTLS, certificate validation, and workload identity? |
| IAM/least privilege | Can service A read service B's secrets? |
| Auditing | Are read/modify/revoke events logged, with retention and anomaly alerts? |
| Rotation | Are APIs/versioning, dual-credential windows, and app reloads supported? |
| TTL/dynamic secrets | Can secrets auto-expire/revoke, and how does the app renew them? |
| Disaster recovery | Are key backups, secret versions, and restores tested regularly? |
| Bootstrap trust | How does a workload obtain initial permission to call the secret manager? |
| Availability | If the secret store is unreachable, should startup/runtime fail-open or fail-closed? |
| Multi-environment | Do dev/staging/prod have separate principals and scopes? |

A secret manager is not "automatically secure" if workloads get tokens with `list/read` across all secrets or if CI prints plaintext to logs. **Policies and operations** determine actual protection.

## 8. Compose Runtime Secrets Differ From BuildKit Build Secrets

Docker has **two separate stages**:

1. **Build time:** Dockerfile/BuildKit constructs the image. It may need a token to download a private dependency.
2. **Runtime:** The container starts. The application may need a DB password or API token to perform work.

Compose supports both `services.<service>.build.secrets` **for builds** and `services.<service>.secrets` **for runtime**. Despite similar names, **they do not substitute for one another**.

### 8.1. Why Not Use `ARG`, `ENV`, or `COPY` to Stuff Tokens Into Images?

**Anti-pattern:**

```dockerfile
# Never use with real secrets!
ARG PRIVATE_TOKEN
RUN echo "$PRIVATE_TOKEN" > /tmp/token
ENV PRIVATE_TOKEN=$PRIVATE_TOKEN
```

Build args and environment variables can persist in image metadata/history/provenance, caches, or image layers depending on usage. `RUN echo` writes files into a layer, worsening exposure; deleting the file in a subsequent layer **does not guarantee** the token vanishes from earlier layers/cache. `COPY secrets.txt /app/secrets.txt` likewise bakes plaintext into build artifacts pushed to registries.

The preferred option with BuildKit is a secret mount on the **specific `RUN` step that needs it**, without putting tokens into build args or layer outputs:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22
RUN --mount=type=secret,id=package_token,required=true \
    sh -c 'test -s /run/secrets/package_token && echo "build secret accessible"'
```

The demo command does not print the secret; it only checks that the file is non-empty. In real builds, the step uses the credential to access an artifact repository **without writing the value to output/layers/logs**. `RUN --mount=type=secret` supplies the secret temporarily during that execution step; it **does not grant** that token to production containers and cannot stop a malicious build script from exfiltrating the secret over the network.

### 8.2. Providing Build Secrets via Compose

Example `compose.yaml`:

```yaml
services:
  builder-demo:
    build:
      context: .
      secrets:
        - package_token
    image: local/builder-demo:dev

secrets:
  package_token:
    environment: PACKAGE_TOKEN
```

When CLI/Engine supports Compose build secrets:

```bash
# Dummy value for learning; never put real tokens in shell history.
export PACKAGE_TOKEN='demo-non-sensitive-build-token'
docker compose build builder-demo
```

The Dockerfile in the build context must declare `RUN --mount=type=secret,id=package_token`; declaring `build.secrets` alone does not automatically expose the secret to every `RUN` instruction or mount it at runtime. In this example there is **no** `services.builder-demo.secrets`, so containers started from the image receive no runtime secret via Compose.

### 8.3. Distinguishing Build-Time From Runtime

| Aspect | BuildKit build secret | Compose runtime secret |
| --- | --- | --- |
| Grant declaration | `services.app.build.secrets` and `RUN --mount` | `services.app.secrets` |
| Timing | When BuildKit executes the build step needing the secret | When Compose creates/runs the container |
| Consumer | Build step | Runtime process |
| Default mount | `/run/secrets/<id>` during build step | `/run/secrets/<name>` inside container |
| Intended persistence | Never baked into image/layers when used properly | Never baked into image; mounted at runtime |
| Source encryption | Depends on host/CI/manager holding the secret | Depends on host/manager/backend source |
| Risks | Untrusted build scripts can exfiltrate; caches/logs | Runtime/host compromise, permissions, logs |

**Additional note:** Registry credentials used to **pull base images or push output images** have their own authentication mechanisms between the Docker client/BuildKit/registry. Never reuse a full-permission registry push token as a DB password, package token, and runtime app secret.

## 9. Hands-On Lab A — Dummy File Secret, Verifying Service Scopes

Objective: observe a **Compose secret mount** firsthand and prove `services.reader.secrets` differs from ungranted `services.observer`. This exercise uses **dummy values only**, requires no real secret manager, runs no destructive code, and inspects no unauthorized data.

### 9.1. Prerequisites and Boundaries

- Docker Engine running **Linux containers**, Docker Compose V2, and ability to pull `busybox:1.36`.
- Docker context pointing to your **local/test daemon**, not a production/shared daemon.
- Use a **new** directory `compose09-lab/` and an **unused** project name `compose09_lab`.
- Never commit `./secrets/` to Git. Never replace demo values with company passwords, real tokens, or private keys.
- Shell commands below use **Bash on Linux**; on PowerShell/Windows, adjust file creation and permissions accordingly and ensure the Engine runs Linux containers.

Before running:

```bash
docker version
docker compose version
docker context show
docker compose ls --all
docker ps -a --filter label=com.docker.compose.project=compose09_lab
```

If that project name already exists, pick another name and use it consistently across all commands. Never delete someone else's containers just because names match the example.

### 9.2. Prepare the Source File With **Non-Sensitive** Values

Create a new directory `compose09-lab/`, `cd` into it, then run:

```bash
umask 077
mkdir -p ./secrets
printf 'demo-only-not-a-real-credential-v1\n' > ./secrets/demo_token.txt
chmod 600 ./secrets/demo_token.txt

test -s ./secrets/demo_token.txt
ls -l ./secrets/demo_token.txt
```

In the lab, printing metadata with `ls -l` suffices; there is no need to `cat` the contents. This file **is plaintext demo data on the host**, though set to mode `0600` to restrict ordinary Linux users. `chmod 600` **is not** encryption at rest; privileged/root users can still read the file, and backups can copy plaintext.

In real projects, add `/secrets/` or corresponding paths to `.gitignore` **and** enforce pre-commit/secret-scanning controls. `.gitignore` only stops Git from adding untracked files; it **does not purge previously committed secrets** from Git history.

### 9.3. Create `compose.yaml`

```yaml
name: compose09_default

services:
  reader:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    secrets:
      - demo_token

  observer:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    # demo_token is NOT granted to this service.

secrets:
  demo_token:
    file: ./secrets/demo_token.txt
```

Compose key `demo_token` points to the host file, and **only `reader` is granted** access. The top-level project name is overridden by `-p compose09_lab` in the lab, reinforcing project name precedence. No `ports`, `volumes`, or secret manager is needed to verify basic mounting.

### 9.4. Inspect Configuration Before Running

```bash
docker compose -p compose09_lab -f compose.yaml config
docker compose -p compose09_lab -f compose.yaml config --services
```

Expected output lists both `reader` and `observer`; the top-level secret section shows the file source. **Never post raw `docker compose config` output to public issues/CI logs**, because in real projects it can contain sensitive environments/paths/secret references. A successful `config` does not prove the secret file is encrypted.

### 9.5. Start Both Services

```bash
docker compose -p compose09_lab -f compose.yaml up -d
docker compose -p compose09_lab -f compose.yaml ps
```

Expected: two containers running BusyBox `sleep`. If Compose reports missing source file or permissions, check relative paths and Docker client/daemon read permissions. Never disable firewalls or enable `--privileged` to work around filesystem issues.

### 9.6. Verify `reader` Can Read the File Without Printing Its Value

```bash
docker compose -p compose09_lab -f compose.yaml \
  exec -T reader sh -c \
  'test -r /run/secrets/demo_token && test -s /run/secrets/demo_token && echo "PASS: secret file exists and is readable"'
```

With the BusyBox image and sample config, expected output is:

```text
PASS: secret file exists and is readable
```

Never run `cat /run/secrets/demo_token` in production, as contents can be captured in terminal/session recordings. Although the demo file holds only a dummy value, building the habit of **testing conditions rather than displaying secrets** is crucial.

### 9.7. Verify `observer` Lacks the Granted Mount

```bash
docker compose -p compose09_lab -f compose.yaml \
  exec -T observer sh -c \
  'if test -e /run/secrets/demo_token; then echo "UNEXPECTED: secret path exists"; exit 1; else echo "PASS: no Compose secret mount"; fi'
```

Expected from `observer`:

```text
PASS: no Compose secret mount
```

This proves mount-grant scoping **within the running model**, not that `observer` is isolated from all other host data sources. In real apps, also restrict bind mounts, Docker sockets, and excessive privileges.

### 9.8. Inspect Mount Metadata

```bash
reader_id="$(docker compose -p compose09_lab -f compose.yaml ps -q reader)"
test -n "$reader_id"
docker inspect "$reader_id" --format '{{json .Mounts}}'
```

On local Compose/Linux, output typically shows the host source file, destination `/run/secrets/demo_token`, and read-only status. `RW=false` describes **disallowing writes through the mount**, not that the host source is encrypted. Never send unreviewed `inspect` JSON to public channels, as it can expose host paths.

### 9.9. Testing a Non-Root User Against a `0600` Source File

In the lab, BusyBox defaults to root inside the container. To see why a non-root app can hit `Permission denied`, run a read-only check:

```bash
# Uses only the demo file inside the lesson's Compose project.
docker compose -p compose09_lab -f compose.yaml \
  run --rm --user 10001:10001 reader \
  sh -c 'if test -r /run/secrets/demo_token; then echo readable; else echo permission-check-failed; fi'
```

Results **depend** on host source ownership/permissions, user namespaces, Docker Desktop/OS, and Compose implementation. When a non-root process cannot read, fix permissions/mounts properly—never run `chmod 777`, carelessly `chown` sensitive host files, or run production containers as root just to pass a probe.

### 9.10. Clean Up Within Scope Without Deleting Host Sources Unintentionally

```bash
docker compose -p compose09_lab -f compose.yaml ps -a
docker compose -p compose09_lab -f compose.yaml down

# Source file may still remain on host:
test -f ./secrets/demo_token.txt
```

The lab creates no named volumes, so `down -v` is unnecessary. **Never** run `docker system prune`, `docker volume prune`, or delete all of `./secrets` in a shared working directory. If you want to delete the **dummy** file you created after the lab, double-check the exact path and follow your cleanup steps:

```bash
# Guidance only, commented out because deletion is irreversible:
# rm -- ./secrets/demo_token.txt
```

Never assume `docker compose down` revokes a real API key. If a secret was issued by a third party, revocation/expiration must be performed **at the credential provider**.

## 10. Hands-On Lab B — Updating a Source File Does Not Mean the App Rotated

**Rotation** means replacing an old credential with a new one, ensuring the system actually switches to the new version, and disabling the old credential once safe. Editing a file's contents does not complete those steps automatically.

### 10.1. Observe Source File Changes in the Lab

If you cleaned up the Compose project in section 9.10, restart it while keeping `compose.yaml` and the **dummy** `./secrets/demo_token.txt`:

```bash
# Inside compose09-lab/; do not run if project name is used by someone else.
docker compose -p compose09_lab -f compose.yaml up -d

# Change only the non-sensitive demo value on the host:
printf 'demo-only-not-a-real-credential-v2\n' > ./secrets/demo_token.txt

# Recreate the granted service for an easily verifiable state:
docker compose -p compose09_lab -f compose.yaml \
  up -d --no-deps --force-recreate reader
```

`--force-recreate` actively recreates `reader` and mounts it per current configuration. In-place overwrites **at the same file** can sometimes be observed when a running container re-reads the file; yet when a secret manager replaces a file via **atomic rename**, an earlier bind-mounted file can remain pointing at the old inode. **Do not expect hot rotation across all source types and applications.**

Verify **only with the lab's dummy string**:

```bash
docker compose -p compose09_lab -f compose.yaml \
  exec -T reader sh -c \
  'if grep -qx "demo-only-not-a-real-credential-v2" /run/secrets/demo_token; then echo "PASS: demo v2 visible"; else echo "FAIL: demo v2 missing"; exit 1; fi'
```

With **real credentials**, never embed literal secrets in `grep` command lines, CI scripts, or logs. Verify rotation via **non-sensitive version metadata**, application connection/auth success, server-side audits, or backend-provided checks without printing secrets.

After verifying:

```bash
docker compose -p compose09_lab -f compose.yaml down
```

The dummy file on the host remains under the host's lifecycle; it does not disappear automatically when Compose removes containers.

### 10.2. What Real Rotation Looks Like

In a production system, define:

1. **Create next version:** generate new credential at the backend/issuer; never record plaintext in Git.
2. **Grant least privilege:** scope the new version minimally for the right service/environment.
3. **Stage delivery:** secret store/agent securely delivers the new version to target hosts/workloads.
4. **Apply change:** app reloads supported files, or containers undergo controlled recreate/rolling update.
5. **Verify:** test connectivity and business operations with the new credential; watch auth errors/health/metrics.
6. **Revoke old:** disable the old version only after confirming consumers migrated; some systems need a bounded overlap window.
7. **Audit and cleanup:** record who acted, timestamps, and version IDs; clean up old copies on hosts, CI jobs, and backups per retention policy.

Revoking the old version too early breaks running old app instances. Leaving both valid indefinitely keeps leaked tokens live. Plan a **rotation window**, rollback plan, metrics/alerting, and clients capable of reconnecting.

### 10.3. Changing a File Does Not Change a Database Password

For PostgreSQL or similar systems:

```text
1. Secret manager issues new password.
2. Database user password is updated via DB procedure.
3. Application receives new secret and opens new connections.
4. Old connections/pools drain gradually if needed.
5. Verify successful transactions, then revoke old credential.
```

Editing `db_password.txt` without updating the **real password inside the database** usually causes new connections to fail authentication. Some databases support dual concurrent credentials/roles for cutover; others do not, requiring planned migrations/maintenance windows. `POSTGRES_PASSWORD_FILE` is not an API to change passwords for existing roles.

### 10.4. Secret TTLs and Why Runtime Integration Matters

When secrets rotate every few minutes/hours, pipelines writing static host files and recreating every container become cumbersome. A secret agent or SDK using workload identity, short-TTL tokens, and timed refresh can fit better. Yet such systems must handle temporary manager unavailability, keep plaintext out of logs, and apply bounded retries/backoff.

**Critical test:** revoke the old version at the issuer and verify the app stops accepting it. Deleting a local file without revoking the backend credential does not prove an incident is resolved.

## 11. CI/CD, Git, and Supply-Chain Security

Build/deploy pipelines can leak secrets **before Compose even runs**. For example, CI running `echo "$TOKEN"`, passing secrets via `docker build --build-arg`, uploading debug artifacts/logs, or bundling `./secrets/` into the build context. Safe runtime secret delivery cannot save a token baked into a built image.

### 11.1. Designing a Lower-Risk Path

```mermaid
flowchart TB
    G["Git: Compose file + Dockerfile<br/>NO plaintext secrets"] --> CI["CI/CD job with workload identity"]
    CI --> STORE["Secret manager/KMS<br/>encrypted storage + IAM/audit"]
    STORE -->|"TLS + scoped delivery"| D["Trusted deploy process"]
    D -->|"Restricted temp file<br/>or runtime agent"| C["Compose container"]
    CI --> BUILD["BuildKit: secret mounts at build"]
    BUILD --> REG["Registry: image free of credentials"]
    REG --> C
```

Items to review:

- Never commit plaintext secrets, private keys, sensitive `.env` files, or CI tokens.
- `.dockerignore` excludes secret files/dirs from the build context; **yet `.dockerignore` does not encrypt or erase secrets from Git**.
- Avoid `ARG`/`ENV` for build secrets; use scoped BuildKit secret/SSH mounts.
- Never give one token registry push, DB admin, and secret manager admin rights for a single CI job.
- CI can obtain **temporary credentials** via OIDC/workload identity when supported; prefer short lifetimes and narrow policies.
- Avoid `set -x`/shell tracing when handling secrets; enforce CI log redaction.
- Inspect build artifacts, SBOM/provenance, image history, layers, and caches as authorized before publishing.
- Enforce cleanup of temporary plaintext secret files on runners/hosts rather than assuming job completion erases all copies.

### 11.2. `secrets:` Does Not Exclude Secrets From the Build Context

Suppose the Dockerfile has:

```dockerfile
FROM alpine:3.22
COPY . /app
```

If the build context contains `./secrets/db_password.txt` without a matching `.dockerignore`, `COPY .` can **bake the file into the image**, even if the same Compose file declares runtime `secrets:`. Therefore:

```text
Runtime Compose secrets  ≠  Docker build context exclusion
```

Use `.dockerignore`, keep build contexts narrow, keep plaintext secrets out of the source tree, and inspect artifacts. Use **BuildKit secret mounts** for credentials needed only during a build command.

### 11.3. Storing Encrypted Secrets in Configuration Files in Git

A GitOps workflow can store ciphertext:

```text
Git repository:
  compose.yaml
  encrypted/secrets.enc.yaml      # encrypted ciphertext
  policy/...

Deployment:
  authorized identity -> decrypt in protected environment
  -> deliver temporary plaintext to workload -> audit / cleanup
```

SOPS/KMS or similar solutions allow reviewable ciphertext in Git. Yet you must still answer **who holds keys, who can decrypt, key rotation, CI identity, decryption timing, where plaintext lands, and how to revoke**. If CI decrypts and prints to stdout or saves plaintext artifacts, the risk returns.

Never put fake data shaped like `ENC[AES256_GCM,...]` and pretend it is safe: **ciphertext must actually be generated by a real encryption tool** with proper key governance.

### 11.4. CI Runners and Hosts Are Part of the Trust Boundary

A Docker socket on a rootful daemon grants vast privileges to any process permitted to control Docker Engine. If an untrusted Pull Request runner gets access to a Docker host holding production secrets, build code can attempt to read host files, inspect other containers, or call the Docker API. Isolating runners/daemons and restricting file mounts and credentials are essential alongside declaring `secrets` in Compose.

For multi-environment deployments, prefer **giving each environment its own identity and secret namespace**. A development host secret file must never be reused for production; a read-only token should never be swapped for an admin token merely to bypass a permission error.

## 12. External Secrets and Out-of-Compose Resource Management

The Compose Specification allows declaring references to secrets managed by an **external platform**:

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - shared_credential

secrets:
  shared_credential:
    external: true
    name: organization_api_credential
```

This is an **external reference model example**, not a promise that local Docker Compose automatically fetches secrets from AWS/GCP/Azure/Vault. The platform/CLI must provide a **compatible secret object or integration**, and `organization_api_credential` must already exist with suitable permissions. Otherwise, deployment can fail.

`name:` here specifies the **external resource name**, not the plaintext value; never put passwords/tokens into `name`. `external: true` generally stops Compose from creating or managing that resource's lifecycle. Secrets are granted only to the intended service via `services.api.secrets`, not to every service in the project.

### 12.1. Do Not Confuse External References With Encryption

If the external platform is genuinely a Swarm secret object, the data carries Swarm's guarantees. If the platform is a custom setup mounting host files, security depends on that mechanism. The keyword `external` alone **does not confirm encryption at rest**, and `name:` is not a decryption key.

Before picking an external source, ask:

1. Does this resource live in Swarm, a cloud secret store, K8s, or somewhere else?
2. Does the active Docker Compose CLI/backend **support retrieving** that resource?
3. Who is allowed to read/rotate/delete it? Is auditing enabled?
4. Does runtime receive the secret via API, file, memory mount, or environment?
5. If storage/secret manager is unavailable, how should the service fail?

### 12.2. Comparing Compose `configs` With `secrets`

Compose also has top-level `configs:` and `services.*.configs`. They fit **non-sensitive configuration** such as server config files, public feature flags, or app settings. Although both can be delivered as file mounts, the two carry **different usage intent and permission scopes**.

| Data | Typical choice |
| --- | --- |
| `LOG_LEVEL=info` | `environment:` or ordinary config |
| Public config file (`nginx.conf`) | `configs:` or read-only bind mount as required |
| DB password/API token | `secrets:` + appropriate backend/secret manager |
| TLS private key | Secret management with very narrow permissions, controlled rotation |
| Build-time package token | BuildKit `--mount=type=secret`, not runtime env/image layers |

Do not place passwords into `configs:` merely because file mounts are readable; equally, do not put harmless public configs into KMS if doing so adds unnecessary operational overhead.

## 13. Troubleshooting When Compose Secrets Fail or Are Insecure

| Symptom | Priority hypothesis | Verification / fix |
| --- | --- | --- |
| `service ... refers to undefined secret` | Service declares `secrets` without matching top-level entry/exact name | `docker compose config`, compare exact secret keys |
| `file ... not found` or mount error | `file:` source missing, misresolved path | Check host file, `-f`/project directory, Docker context |
| Container lacks `/run/secrets/token` | Service not granted secret, target renamed/pathed, stale container | `docker compose config`, `.Mounts`, recreate right project |
| `Permission denied` reading secret | Non-root UID/GID, source file mode/ACL, SELinux/userns | Inspect actual permissions, file metadata, and runtime user |
| Set `uid/gid/mode`, yet permissions unchanged | Local Compose file-based secrets use bind mounts and ignore fields | Check `file:`/`environment:` source, version, and suitable mechanism |
| `environment: API_TOKEN` lacks value | Source variable absent in Compose process | Check CI/host env safely without printing token |
| `POSTGRES_PASSWORD_FILE` ignored in custom image | Image lacks `_FILE` convention support or wrong path | Check image docs, entrypoint, and app file-reading logic |
| Database still demands old password | Updated source file without updating DB credential | Perform synchronized backend + app rotation |
| App misses new version after host file edit | Bind-mounted file holds old inode, app caches, not reloaded | Check update method, controlled recreate/reload |
| `docker compose config` shows secret, yet app fails to read | Top-level declaration does not auto-grant to services | Check `services.<service>.secrets` |
| `external secret not found` | Resource missing in current platform/backend or wrong name | Check backend/CLI, lifecycle, and owner |
| `docker stack deploy` rejects `environment:` secret | Difference between local Compose and Swarm stack deploy | Use `file`/`external` sources per Swarm docs |
| `docker secret ls` misses local Compose secret | Local Compose does not create Swarm secret objects | Distinguish deployment modes; do not assume data loss |
| Secret file shows `RW=false`, scanner still flags plaintext host | Read-only mount is not encryption at rest | Assess host source/backup encryption, secret manager |
| `docker compose down` leaves secret on host | Source file has independent lifecycle | Clean safely, rotate/revoke at issuer |
| CI logs contain API token | Debug `set -x`, echo, config dump, app output | Revoke token, stop log leak, fix pipeline |
| Image scan detects password | Token written to layers via `COPY`/`ARG`/`ENV`/`RUN` | Rebuild from clean source, rotate secret, audit registry/cache |
| Two services see secret though only one was granted | Shared bind mount/host access/extra privileges, or misconfigured YAML | Inspect `.Mounts`, check access paths and Docker socket |
| Secret manager temporarily unreachable | Workload identity/network/TLS, provider outage, or expired TTL | Check provider audit/metrics, bounded retry/backoff, fail policy |
| Windows container fails single-file secret mount | Implementation/OS limitation | Verify platform, pick compatible delivery mechanism |

### 13.1. Low-Impact Diagnostic Sequence

```bash
# 1. Verify exact Docker daemon and Compose version.
docker context show
docker version
docker compose version

# 2. Check project/model; output may contain sensitive paths/metadata.
docker compose -p compose09_lab -f compose.yaml config

# 3. Check services in the right project.
docker compose -p compose09_lab -f compose.yaml ps

# 4. Inspect mounts of an authorized container.
reader_id="$(docker compose -p compose09_lab -f compose.yaml ps -q reader)"
if [ -n "$reader_id" ]; then
  docker inspect "$reader_id" --format '{{json .Mounts}}'
fi
```

This example uses the `compose09_lab` lab; never run against other projects without changing names appropriately. Never run `docker compose down -v` to "refresh a secret" or `docker system prune` without knowing exact resource scopes.

### 13.2. Checking Container Permissions Without Printing Secrets

```bash
# While reader in the lab is running.
docker compose -p compose09_lab -f compose.yaml \
  exec -T reader sh -c '
    id
    ls -ld /run/secrets
    if test -r /run/secrets/demo_token; then
      echo "readable"
    else
      echo "not readable"
    fi
  '
```

`ls -l /run/secrets` reveals filenames, modes, and owners, not plaintext contents. In production, **filenames** themselves can disclose internal information; weigh carefully before sharing logs. Never replace `test -r` with `cat` just to show someone proof.

### 13.3. Root-Cause Investigation Workflow

```mermaid
flowchart TD
    A["Service missing secret or auth fails"] --> B["Compose config: file/env/external source"]
    B --> C{"Secret source exists<br/>on right backend?"}
    C -- "No" --> D["Provision from secret store<br/>under authorized identity"]
    C -- "Yes" --> E{"Service declares<br/>secrets grant?"}
    E -- "No" --> F["Fix services.<name>.secrets"]
    E -- "Yes" --> G["Container inspect .Mounts<br/>check path + RW"]
    G --> H{"Process has permission<br/>to read file?"}
    H -- "No" --> I["Check UID/GID/mode,<br/>SELinux, userns"]
    H -- "Yes" --> J{"App actually uses<br/>the new secret?"}
    J -- "No" --> K["Check _FILE, reload,<br/>version, and backend rotation"]
    J -- "Yes" --> L["Check IAM, TLS,<br/>issuer/audit, and dependencies"]
    D --> M["Retest in test repo/project<br/>without printing secret"]
    F --> M
    I --> M
    K --> M
    L --> M
```

An app failing DB authentication can be caused by **mis-rotated passwords, un-updated DB accounts, missing permissions, wrong DNS, expired certificates, or backend outages**. Never jump to assuming `secrets:` is broken and print passwords to logs. Inspect **non-sensitive version IDs and audit metadata**.

### 13.4. When a Secret Exposure Is Suspected

`docker compose down` or `rm` **does not invalidate a leaked credential**. Response typically requires:

1. Containing current exposure: freeze affected pipelines/hosts or narrow token permissions immediately.
2. **Revoking/rotating at the issuing system** (DB/registry/API/secret manager).
3. Reviewing audit logs for access, actions taken, secret scope, and exposure window.
4. Issuing a new version with narrower scope/shorter TTL and rolling it out to consumers cleanly.
5. Scrubbing plaintext from Git/artifacts/logs/caches per policy, recognizing backups/history may retain older versions.
6. Verifying workloads function with the new secret and clients holding the old secret are rejected.

Do not erase all logs and evidence during investigation; preserve necessary forensic records per incident response policy. Especially if a private key/token landed in public Git history or a pushed image, **deleting a line in a new commit is never enough**; rotation and exposure assessment are mandatory.

## 14. Choosing a Mechanism by Environment and Threat Model

### 14.1. Practical Decision Table

| Scenario | Reasonable approach | What must be added |
| --- | --- | --- |
| Local lab/POC, **dummy** values | Compose `secrets: file:` | Never commit files; clean up within scope |
| Dev with real but narrowly scoped credentials | Temporary file/var provisioned by vault or dev secret tooling | Host permissions, TTL, keep out of Git/logs |
| CI building private dependencies | BuildKit `RUN --mount=type=secret` | CI identity, no echo, inspect image/cache |
| Single production host running standalone Compose | Secret manager/provisioner → protected file → Compose mount, or runtime agent | At-rest encryption at source, IAM, auditing, rotation, reload |
| Docker Swarm services | Swarm secrets + policy/rotation | Manager security, autolock where needed, auditing, and lifecycle |
| Multi-cloud deployments | Provider secret manager, workload identity, short-lived secrets | TLS, IAM, HA, cross-account restrictions |
| GitOps needing review of sensitive configs | Encrypted secrets with SOPS/KMS and secure decryption | Key governance, recipient policy, secret scanner |
| Workloads needing dynamic/short-TTL credentials | Vault/cloud short-lived credentials, agent/SDK | Renew/revoke, availability, caching, retry/backoff |
| Strict compliance/audit requirements | Central manager with versioning and access auditing | Separation of duties, restore and rotation drills |

There is no evidence that **every** production app must adopt one specific vendor secret manager. For low-risk, small models, encrypted host storage + IAM + strict secret provisioning may suffice; for many services, multiple environments, and frequent rotation, a central manager/identity-based delivery lowers risk and manual toil. Base decisions on **threat model, scale, SLAs, audit requirements, and operational capacity**.

### 14.2. Least Privilege Across Roles

| Identity | Reasonable access | What to avoid |
| --- | --- | --- |
| Local developer | Read provisioned **dev/test** secrets | Using production passwords on laptops |
| CI build worker | Obtain temporary token needed for build | Permission to read all secrets or baking tokens into images |
| CI release/deploy | Read/provision secrets only for approved release environment | Using DB admin credentials across the entire pipeline |
| Runtime API | Read only that service's secrets, exact action and TTL | `list/read` permissions across the entire vault |
| Secret operator | Rotate/create under separation of duties/auditing | One admin token shared across all automation |
| Auditor | Read metadata/audit logs | Default permission to read plaintext secrets |

With a rootful Docker Engine, anyone controlling the Docker daemon can gain broad host access. Scoping Compose `secrets` per service **does not replace** Docker socket permissions and runner/host segmentation.

### 14.3. Secret Delivery Audit Checklist

| Audit question | Evidence to look for |
| --- | --- |
| Where are secrets generated? | Secret manager/issuer or host source with clear owner |
| Is encryption at rest enabled? | Storage/KMS config, key ownership, backup encryption |
| Is encryption in transit enabled? | TLS/mTLS settings, endpoint identity, trust chain |
| Does Compose use `file`, `environment`, or `external`? | Reviewed effective Compose model under control |
| Which services are granted access? | `services.<name>.secrets`, `.Mounts`, application access tests |
| Can non-root read the file? | Runtime UID/GID/ACL and checks without printing plaintext |
| Did any secret enter the image? | Dockerfile, `.dockerignore`, image artifacts/cache review |
| Who can rotate/revoke? | IAM/ACL and separation of duties |
| How long are temporary copies kept? | CI workspace, host, tmpfs, backup retention |
| Are secret reads audited/logged? | Provider audit policy, event monitoring |
| Can the app reload/renew? | Real rotation drills, rolling rollout tests |
| What if the secret manager disconnects? | Startup/availability policy, bounded retries, alerts |
| Are backups/restores viable? | Secret/key restore drills without exposing plaintext |
| Is Docker socket/host access restricted? | Daemon permissions, runner isolation, no `--privileged` |

**A checklist item earns "PASS" only with evidence**, never because YAML contains `secrets:` or `docker compose config` succeeded. Verification must cover **source → delivery → runtime → revoke/recovery**.

## 15. Practice Exercises and Self-Assessment

### Exercise A — Spot the False Claims

A developer claims:

> "Just moving the password from `environment:` to `secrets: file:` makes Docker Compose encrypt the data, manage keys, and automatically rotate it when the password expires."

Point out **at least four errors or missing conditions**. Explain the differences between:

- A file mounted read-only into one service.
- Whether the host source file is encrypted at rest.
- Whether the application reloads when the file changes.
- Whether the backend/issuer password is rotated.
- Whether reads/decryptions on the server are audited.

**Reference answer:** Local Compose supports file delivery and service grants; encryption/rotation/revocation/auditing require separate mechanisms or operational workflows.

### Exercise B — Which Services Are Granted Access?

Given Compose:

```yaml
services:
  api:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    secrets: [billing_key]

  worker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]

secrets:
  billing_key:
    file: ./secrets/billing_key.txt
```

Answer:

1. At which path does `api` see the secret by default on a Linux container?
2. Does `worker` automatically see this secret via a Compose secret mount?
3. Does Docker Compose encrypt the host source file at runtime?
4. Does `docker compose down` delete the host source file and revoke the backend credential?
5. If both services also mount `/host/secrets` via another bind mount, how must your least-privilege conclusion change?

### Exercise C — Secret Sourced From Environment

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - service_token

secrets:
  service_token:
    environment: SERVICE_TOKEN
```

Explain:

- Where must `SERVICE_TOKEN` be supplied when Compose runs?
- Which default runtime path does local Docker Compose create?
- Why must the CI runner/shell/secret provider still be controlled?
- Why should you not assume the exact same config runs verbatim under `docker stack deploy`?
- If the image reads only the `SERVICE_TOKEN` environment variable and never reads files, what happens?

### Exercise D — UID/GID and `file:` in Local Compose

An application runs as `USER 10001:10001`. Host file `./secrets/key.pem` is owned by UID 0, mode `0600`. Compose:

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    secrets:
      - source: key
        target: key.pem
        uid: "10001"
        gid: "10001"
        mode: 0o400

secrets:
  key:
    file: ./secrets/key.pem
```

The application hits `Permission denied`. Explain why setting `uid`, `gid`, and `mode` in YAML **does not guarantee effective permissions** for local Compose file-based secrets. Propose how to inspect UID/ACL/source permissions and choose a different delivery mechanism if needed. Why should you avoid `chmod 777` or forcing `user: root` in production?

### Exercise E — Build Secret Confused With Runtime Secret

A team needs a token to pull private packages during build and a DB password at runtime:

```yaml
services:
  api:
    build:
      context: .
      secrets:
        - package_token
    secrets:
      - db_password

secrets:
  package_token:
    environment: PACKAGE_TOKEN
  db_password:
    file: ./secrets/db_password.txt
```

Clearly describe the consumer, timing, and file path of each secret. Write an illustrative `RUN --mount=type=secret,id=package_token,required=true` that does not log the value. If the image uses `COPY . /app`, what extra measure is required to avoid accidentally baking `db_password.txt` into the image?

### Exercise F — Compare Standalone Compose, Swarm, and Vault

Fill in the comparison table:

| Question | Local Compose file secret | Docker Swarm secret | Vault/cloud secret manager |
| --- | --- | --- | --- |
| Where does the secret sit before the app runs? | ? | ? | ? |
| Is encryption at rest guaranteed by that mechanism? | ? | ? | ? |
| Who grants read access? | ? | ? | ? |
| How does the app read plaintext? | ? | ? | ? |
| When rotating, what must the client do? | ? | ? | ? |
| Are separate IAM/auditing/backup keys needed? | ? | ? | ? |

**Hint:** In Swarm, the encrypted Raft log is a specific built-in mechanism; secret managers provide encryption depending on IAM/KMS configuration; local Compose simply mounts the source file per the Compose model.

### Exercise G — Failed Rotation

Incident: `db_password.txt` was updated with a new value and the Compose container was recreated, yet the application cannot connect to the database. The operator wants to disable TLS or print the secret into logs to debug.

Propose a verification sequence:

1. Is the source/file path/mount readable and showing the right version ID?
2. Did the backend database actually change the password for that account?
3. Does the app actually read the file at startup; does it support the `_FILE` convention?
4. Is a connection pool/long-lived session/cache still holding the old credential?
5. Are network/DNS/TLS and DB role privileges working?
6. Is a planned overlap window/rollback/old-credential revocation needed?

Why is it **unnecessary** to print plaintext passwords or disable TLS to answer these questions?

### Exercise H — Secret Manager in CI/CD

A GitHub/GitLab/similar CI pipeline builds an image, pushes to a registry, and deploys Compose onto a VM. Secrets are currently stored in a `.env` committed to Git.

Redesign:

- **Build secret** (private package token) delivered at build time via BuildKit secret mount.
- **Registry credentials** scoped strictly to pull/push on that repository per job; never reused as a DB password.
- **Runtime secrets** (DB/API) fetched from a secret manager via deployment identity, never written in plaintext to Git.
- Temporary files on the VM protected with cleanup/rotation workflows; or an app agent fetching directly from the secret manager via workload identity.
- CI logs, Docker images, build caches, and audit trails contain no plaintext.
- Revocation/credential rotation plan if the runner or VM is compromised.

Distinguish controls for **encryption at rest**, **TLS in transit**, and **least privilege at runtime**.

### Exercise I — Do Not Confuse `external: true` With Vault Integration

```yaml
secrets:
  db_password:
    external: true
    name: corporate_database_secret
```

An operator says: "Just add this snippet and Compose automatically calls Azure Key Vault/Vault to fetch the secret." Explain the missing pieces: compatible backend/platform, secret object or plugin, workload identity, API authentication, decryption authority, secret lifecycle, and a service actually receiving a grant.

### Exercise J — Investigating a Secret Leak Incident

The team discovers a private API token was written into a Docker image layer and CI logs, even though Compose also declared `secrets: file:`. Analyze why Compose secrets **cannot undo an incident that already happened at the build stage**, and outline a plan:

1. Revoke the leaked token and stop the pipeline from publishing further artifacts.
2. Identify affected image tags/digests, registry visibility, and caches/logs/backups containing the secret.
3. Rebuild a clean image using `.dockerignore` and BuildKit secrets.
4. Issue new credentials with tighter scope/TTL; update runtime delivery.
5. Verify, audit, and monitor for abuse.

Never erase forensic traces or imply that editing Compose YAML alone removes a token from a registry image.

### Self-Assessment Criteria

| Competency | Evidence of mastery |
| --- | --- |
| Identify secrets | Distinguish secrets from non-sensitive config |
| Understand Compose syntax | Write top-level `secrets` and service grants |
| Read exact paths | Know `/run/secrets/<name>` and long-syntax `target` |
| Understand file sources | Know read-only bind mounts differ from encryption at rest |
| Understand permissions | Recognize limits of `uid/gid/mode` for `file:` in local Compose |
| Understand Swarm | Distinguish encrypted Raft/mTLS/in-memory mounts on Linux |
| Understand external managers | Explain IAM/KMS/TTL/auditing/rotation and bootstrap identity |
| Separate build/runtime | Never put credentials in `ARG`/`ENV`/image layers |
| Practice safely | Never log plaintext, never commit files, use demo values only |
| Know rotation | Create, deliver, update backend, verify, revoke, audit |
| Troubleshoot | Inspect config/mounts/permissions/versions without printing secrets |
| Choose technology | Justify approach based on threat model |

## 16. Conclusion

**Docker Compose secrets** declare secret sources and restrict **which services receive the secret file**, typically at `/run/secrets/<name>` on Linux containers. For **standalone/local Compose**, file-based secrets are delivered via read-only bind mounts; **there is no guarantee that host source files are automatically encrypted at rest**. `readonly`, `uid`, `gid`, `mode`, and a directory named "secrets" do not replace encryption, key management, or auditing.

**Docker Swarm secrets** are a distinct mechanism featuring an encrypted Raft log, mTLS, and in-memory secret mounts for Linux tasks. **External secret managers** can add encryption, IAM, versioning, short-lived credentials, rotation, and auditing, yet still require deliberate integration to deliver plaintext to workloads or let apps fetch directly using workload identity. **BuildKit secret mounts** serve the build step and do not automatically become runtime secrets.

When designing trustworthy Docker systems, start from the **threat model and secret lifecycle**: generation → protected storage → delivery to the right service/identity → safe usage → rotation/revocation → auditing/backup/recovery. Verify in practice not only via `docker compose config` but also via file/mount permissions, image/build artifacts, network identities, and application recovery after credential rotation.

## References

- [Docker Docs — Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/): providing secrets from `file`/`environment`, `/run/secrets`, Linux limits, runtime vs. build-time.
- [Docker Docs — Compose file: secrets (top-level)](https://docs.docker.com/reference/compose-file/secrets/): file/environment/external sources, naming, and access scope.
- [Docker Docs — Compose services: secrets](https://docs.docker.com/reference/compose-file/services/#secrets): short/long syntax, `source`, `target`, `uid`, `gid`, `mode`, and file-based mount limits.
- [Docker Docs — Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/): secret mount support scope and permission notes for `file:` sources.
- [Docker Docs — Manage sensitive data with Docker secrets](https://docs.docker.com/engine/swarm/secrets/): Swarm encrypted Raft log, mTLS, in-memory task mounts, rotation, and Windows differences.
- [Docker Docs — Lock your swarm](https://docs.docker.com/engine/swarm/swarm_manager_locking/): Swarm autolock, decryption keys, and manager operations.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): BuildKit `RUN --mount=type=secret`, credential scopes, and keeping secrets out of images.
- [Docker Docs — Compose Build Specification](https://docs.docker.com/reference/compose-file/build/): `build.secrets` and separating build-time from runtime.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `ARG`, `ENV`, secret mounts, and image build semantics.
- [Docker Docs — Compose configs](https://docs.docker.com/reference/compose-file/configs/): non-sensitive file configurations vs. secrets.
- [Docker Docs — Compose environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): `environment`, `env_file`, and data scope.
- [Docker Docs — Docker object labels](https://docs.docker.com/engine/manage-resources/labels/): metadata/runtime inspection controls.
- [HashiCorp Vault documentation](https://developer.hashicorp.com/vault/docs): auth methods, policies, secrets engines, leases, and auditing.
- [AWS Secrets Manager User Guide](https://docs.aws.amazon.com/secretsmanager/latest/userguide/intro.html): secret storage, IAM, versions, and rotation.
- [Google Cloud Secret Manager documentation](https://cloud.google.com/secret-manager/docs/overview): managing secret versions, IAM, and auditing.
- [Azure Key Vault documentation](https://learn.microsoft.com/en-us/azure/key-vault/general/overview): keys, secrets, certificates, and access policies.
- [SOPS project documentation](https://github.com/getsops/sops): workflow for encrypting configuration files before committing to Git.
