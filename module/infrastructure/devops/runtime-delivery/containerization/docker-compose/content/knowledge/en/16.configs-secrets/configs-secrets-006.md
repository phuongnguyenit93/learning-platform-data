# Distinguishing Compose Secrets from Centralized Encrypted and Rotating Secret Managers

> **Chapter:** Configs and secrets  
> **Module:** DEVOPS_DOCKER_COMPOSE — Declaring and operating multi-container applications with services, networks, volumes, environment variables, and healthchecks; creating reproducible development or integration testing stacks, handling dependencies, secrets, persistent data, and runtime failures.

An application run with Docker Compose often needs database passwords, API tokens, certificates, or credentials for an internal service. Seeing `secrets` configured in `compose.yaml`, you might assume the secrets are **encrypted**, **centrally stored**, **automatically rotated**, and **revoked** when no longer needed. That assumption is incorrect when running standard Compose via `docker compose up`.

**Compose secrets primarily solve the problem of delivering secrets to the right services as files when containers run.** They do not automatically turn source files into an encrypted store, build multi-user access policies, version credentials, or update database passwords. A **centralized secrets manager** addresses broader lifecycle governance and protection, yet still needs a **delivery mechanism** so applications can read values at runtime.

This lesson separates those two layers, avoids confusion with Docker Swarm secrets and BuildKit build secrets, and illustrates how to pair Compose with a secrets management system in development, CI, and deployment environments.

## 1. Objectives and Prerequisites

After this lesson, you will be able to:

1. Explain the role of root-level `secrets` and `services.<name>.secrets` in the Docker Compose model.
2. Identify **what Compose secrets do and do not do** regarding security at rest, in transit, on read, and on deletion.
3. Compare local Compose secrets with a **centralized encrypted/access-controlled secret manager**, and avoid equating them with **Docker Swarm secrets**.
4. Distinguish **runtime secrets**, **BuildKit build secrets**, `configs`, and `environment` variables.
5. Design a pattern to pull secrets from CI or a secret manager and pass them to Compose without embedding credentials in images, Git, or logs.
6. Understand a **controlled rotation/revocation workflow**: issue new secret, deliver to containers, verify app, revoke old secret, and handle incidents.
7. Run a lab using **dummy** secrets, verifying that only declared services receive mounts and that editing a source file does not automatically mean the app updates its credential.

**Prerequisites:** Running Docker Engine or Docker Desktop, working Docker Compose V2, and ability to run the `alpine:3.20` Linux container:

```bash
docker compose version
docker version
```

This lab uses no real credentials, calls no secret APIs, and requires no cloud account or external secrets manager. If the image is not cached yet, the first run may require registry connectivity.

## 2. Three Different Questions About a Secret

To evaluate any solution, separate three questions:

1. **Where is the secret stored and governed?** In a plaintext file on a developer machine, in a CI secret store, or in an encrypted service with access policies and auditing?
2. **How does the secret reach the application?** A mounted file inside the container, environment variables, a sidecar/agent writing a file, or an application SDK fetching over an API?
3. **How is the secret refreshed or revoked?** Who issues the new version, do containers need recreation, does the app support reload, and when is the old credential invalidated?

```text
Secret source governance                   Delivery                     Consumption

Local plaintext file ----+                +---------------------+    +-------------+
                         +-- Compose ---->| /run/secrets/...    |--->| Application |
CI secret store ---------+   (runtime)    | inside container    |    +-------------+
                         |                +---------------------+
                         |
Central secret manager --+
  | Encryption at rest
  | IAM/RBAC policies
  | Versioning / audit
  | Rotation workflows
  +----> CI / agent / app via API
                         |
                         +--> can materialize secret as a file for Compose
                              or app reads directly via SDK
```

A solution can be strong at **delivery** yet weak at **storage/governance**, or vice versa. For instance, a central secret manager does not guarantee an application uses a new token if the app reads credentials only once at startup; and Compose mounting a file into the right container does not encrypt the source file on the host.

### Terms to Understand Accurately

| Term | Meaning |
|---|---|
| **Secret** | Confidential information such as passwords, API tokens, private keys, client certificates |
| **Encryption at rest** | Encrypting stored data, usually paired with key management, backups, and access controls |
| **Encryption in transit** | Protecting data across network connections, e.g., TLS between client and secret manager |
| **KMS/HSM** | Systems managing/holding encryption keys; not inherently an application-facing secret delivery interface |
| **Rotation** | Replacing an old credential with a new one via a controlled workflow to reduce exposure windows |
| **Revocation** | Invalidating/disabling a credential so it can no longer be used |
| **Audit** | Recording who/which workload accessed or changed a secret and when, per policy |
| **Workload identity** | An identity for a service/job used to request secret access without hardcoding another long-lived password |

A good secret manager typically **supports** these capabilities; exact features and security still depend on configuration, granted permissions, and integration.

## 3. What Do Compose Secrets Actually Do?

### 3.1. Source Declaration at Root and Usage Grant on Services

Example:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

The two `secrets` blocks serve **different functions**:

- **Top-level `secrets.db_password`** describes a secret source Compose can read from `./secrets/db-password.txt` on the Compose side.
- **`services.api.secrets`** grants the `api` service permission to receive that secret when its container runs.
- Another service in the same project **does not automatically get the `db_password` mount** unless granted via its own `secrets` list.
- For Linux containers, the file normally appears at `/run/secrets/db_password`; the application must be configured to **read this file** rather than expecting a `DB_PASSWORD` variable.

If you declare at the top level and forget to grant to the service, the app will lack the secret file. If you grant a secret name to a service without a valid/existing source, deployment may fail.

### 3.2. Providing Secrets from the Compose Process Environment

The Compose Specification also describes using an **environment variable as a secret source**:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    secrets:
      - demo_token

secrets:
  demo_token:
    environment: "DEMO_SOURCE_TOKEN"
```

Here `DEMO_SOURCE_TOKEN` is the **name** of a variable in the Compose process's environment, not the token content. Compose must receive that variable's value from an appropriate source; support depends on your Compose version/implementation. Using environment as a **source** does not turn environment variables into an encrypted store: the value still exists in the shell or CI job environment and must be protected there.

**Recommendation:** In CI, use managed sources with restricted access and short lifetimes; never print the full environment or enable shell tracing `set -x` around credential-handling steps.

### 3.3. Secrets Are Mounted Per Service, Not Exported Globally

In local Docker Compose, secret files are usually implemented via read-only file mounts compatible with the Engine and platform. This is a **container delivery boundary**, not a mechanism giving "each app its own encrypted vault."

Do not equate:

- **Granted into a container:** the service has a mount to read.
- **Only the main process can read:** not guaranteed merely by the `secrets` keyword; also depends on user, mode, namespaces, `exec` privileges, and image setup.
- **No one on the host can read:** false if someone has read access to the source file or control over the Docker daemon.
- **Data is encrypted at rest:** not provided automatically by local Compose secrets.

### 3.4. Renaming or Changing Mount Destination

Compose supports long syntax for granting secrets:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    secrets:
      - source: db_password
        target: database_password

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

In a Linux container, the default path for that target becomes `/run/secrets/database_password` instead of the source name `db_password`. Use this when the application expects a specific filename, after verifying platform support.

The `uid`, `gid`, and `mode` attributes exist in the Compose Specification long syntax, yet with **file-sourced secrets in local Docker Compose**, attributes such as `uid`/`gid`/`mode` may **not be enforced as expected** due to bind-mount implementation. Never treat `mode: 0400` as a verified security control before checking actual mounted file permissions.

## 4. How Do Local Compose Secrets Differ from a Centralized Secret Manager?

| Criterion | Compose Secrets via `docker compose up` (Local) | Properly Configured Centralized Secret Manager |
|---|---|---|
| Primary goal | Deliver a secret to declared services as a runtime file | Manage, protect, issue, and govern secret lifecycles across workloads |
| Storage source | Host file or source environment variable (per config) | Dedicated service/store, normally encrypted at rest |
| **Encryption at rest** | **Does not automatically encrypt** source secret files | Typically provides encryption and key/KMS management per setup |
| **Transport protection** | Depends on CLI/daemon-to-container path, not a dedicated secret-manager protocol | Typically provides TLS APIs and authentication |
| **Access control** | Selects which service gets a mount; relies on host/daemon/container permissions | IAM/RBAC/role policies bound to workload identity, per secret/path/operation |
| **Audit** | No centralized audit log for each app read of the mounted file | Typically audits API reads, version/policy changes, and admin actions |
| **Versioning** | Source file can be overwritten manually; no built-in version ledger | Stores version metadata, active/previous states, staging labels |
| **Rotation** | **Does not automatically issue/update credentials** on target services | Supports rotation schedules, automated workflows, and revocation |
| **Dynamic credentials / TTL** | Does not generate leases or short-lived credentials | Many managers support dynamic credentials, TTLs, and expiration revocation |
| **App adopting new value** | Needs workflow to update source, mount, and app/recreate | Still requires client/agent refresh and application reload |
| **Scope** | Typically one Compose project/host, suitable for lab/dev | Spans environments, hosts, and teams under central policy |
| **Primary risks** | Source file leaks, Docker socket, config/logs/backups, mount permissions | Overly broad policies, compromised identity, client cache/logs, misconfigured keys/backups |

**Do not conclude "Compose is insecure, secret managers are always secure."** Compose solves one specific part of delivery. A misconfigured central store or an application logging tokens still causes leaks. Strong systems need both a **trusted source** and an **appropriate delivery channel**.

### 4.1. Examples of Centralized Secret Managers

Common systems include **HashiCorp Vault**, **AWS Secrets Manager**, **Azure Key Vault**, **Google Cloud Secret Manager**, or an internal secret store. Capabilities vary by service and setup:

- Some focus on static secret versioning and integration-driven rotation.
- Some issue dynamic/short-lived credentials for databases or PKI.
- Some combine KMS, policies, auditing, and workload identities.

Merely having "Secrets" in a service's name does not guarantee every objective: verify **encryption at rest**, key custody, access policies, audit retention, rotation schedules, delivery methods, and incident response.

## 5. Do Not Confuse Compose Secrets with Docker Swarm Secrets

Docker has mechanisms sharing the word `secret` that differ in how they operate.

| Context | Mechanism | What to Understand |
|---|---|---|
| **Local Docker Compose** | `docker compose up`, services receive secrets from file/env sources | Does not automatically provide encrypted storage, cluster distribution, or centralized rotation |
| **Docker Swarm services** | `docker secret`, `docker service`/`docker stack deploy` | Swarm manages secrets cluster-wide with dedicated Raft encryption and transport protection |
| **BuildKit build** | `build.secrets` + `RUN --mount=type=secret` | Secret is only for **image build** steps, never automatically present at container runtime |

For Swarm, Docker describes encrypting secret data in the Raft log and protecting cluster distribution; on Linux services, secrets are delivered to tasks via a dedicated runtime mechanism. **Those properties do not automatically apply when running the same Compose syntax via `docker compose up`.**

Nor are Swarm secrets automatically a full rotation system for external databases/APIs. You still must update services to new secrets, change credentials at the target, manage versions, and revoke old ones. Never stretch "Swarm encrypts secrets" into "writing `secrets:` in YAML encrypts source files on my laptop."

### 5.1. `external: true` Does Not Create a Vault

The Compose Specification allows secret resources to be declared as external:

```yaml
secrets:
  existing_secret:
    external: true
```

The general meaning is that **the secret is managed outside the project**, and Compose does not own its creation/deletion lifecycle. Yet support and lookup behavior for external secrets depend on the platform/implementation. Do not expect `docker compose up` on local Docker Engine to connect automatically to Vault/AWS/Azure or create an encrypted store just by adding `external: true`. Verify your specific backend and deployment command before using it.

## 6. Distinguishing `configs`, Runtime Secrets, and Build Secrets

### 6.1. `configs` Is for Non-Sensitive Configuration

Compose provides `configs` to deliver **configuration contents** as files to services. It fits app settings containing no passwords or tokens:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    configs:
      - app_settings

configs:
  app_settings:
    file: ./config/app-settings.yaml
```

In Linux containers, configs typically mount at `/app_settings` when no target is specified. `configs` is **not an alternative channel** to hide secrets: source configs may be plaintext files with standard runtime read permissions. Do not put passwords in `configs` just because its syntax resembles secret declarations.

### 6.2. Runtime Secrets and Build-Time Secrets Are Two Different Grants

```yaml
services:
  app:
    build:
      context: .
      secrets:
        - registry_token
    secrets:
      - database_password

secrets:
  registry_token:
    file: ./secrets/registry-token.txt
  database_password:
    file: ./secrets/db-password.txt
```

Interpretation:

- `build.secrets` grants `registry_token` to **image build steps** when the Dockerfile has a matching `RUN --mount=type=secret,id=registry_token`.
- `services.app.secrets` grants `database_password` to the **running container**.
- There is no automatic copying of build secrets to runtime secrets or vice versa.
- Never use `ARG` or `ENV` in a Dockerfile to carry passwords/tokens: values risk appearing in metadata, layers, logs, or build provenance.

In multi-service applications, this separation keeps image builds reproducible without embedding credentials while giving runtime containers only the secrets they need.

### 6.3. Why `environment`/`env_file` Are Usually Unsuitable for Credentials

Example **not to use for real secrets**:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      DB_PASSWORD: "DO-NOT-USE-REAL-PASSWORD"
```

Environment variables can appear in container inspection, process environments, debug tools, or application logs. `.env` / CLI `--env-file` for **Compose interpolation** are also not secret stores; values can be written into the Compose model via interpolation if placed in `environment`.

If an application supports reading secret files, prefer `*_FILE` paths or a `secret-file` config option (matching the app's interface). Never assume every image automatically understands `DB_PASSWORD_FILE`: use it only when documented by the application or implemented by you.

## 7. Security Boundaries of Local Compose

### 7.1. Host Source Files Remain a Risk Point

```text
Project directory:
  compose.yaml
  secrets/
    db-password.txt   <-- source file may be plaintext on host
          |
          v
docker compose up
          |
          v
Container api:
  /run/secrets/db_password  <-- mount granted to service
```

Compose does not encrypt `secrets/db-password.txt` on the host. This path can be read by authorized host users/backups/agents, copied into artifacts, or committed if Git workflows slip. Necessary actions:

- Set minimal source file read permissions per OS and runner; avoid world-readable files without reason.
- Exclude files from Git, build context archives, support bundles, and CI artifacts using `.gitignore`, `.dockerignore`, and pipeline policies.
- Never pull credential files into images via `COPY . .` or build commands that echo values.
- Never place secret files in host folders shared broadly with unnecessary processes or groups.
- Never reuse the same administrative credential across all environments and services.

`.gitignore` does not erase secrets already in Git history; `.dockerignore` does not stop host users from reading files. If a real secret was exposed, **rotate/revoke** it and scrub copies.

### 7.2. The Docker Daemon and Users with `exec` Privileges

A secret mounted into a container must be readable by the app process. Any actor with strong privileges over the Docker daemon or `exec`/inspect/management access to that container may be able to read files inside it. Therefore:

- Protect the Docker socket, remote API, CI runners, and host access.
- Do not place absolute trust in another service not declaring `secrets`; that is a **configuration grant boundary**, not a wall against a compromised daemon admin.
- Never run `cat /run/secrets/...` or `docker compose exec ... env` in public logs or tickets.
- Never enable shell tracing or verbose request headers on commands handling credentials.

Mount readability also depends on mode, user/UID/GID, platform support, and Compose implementation. Verify practically with existence/readability checks **without printing values**.

### 7.3. Host OS, Docker Desktop, and Remote Daemons

Under Docker Desktop, Linux containers run inside a virtualized Linux environment with file sharing. Secret sources may reside on macOS/Windows filesystems shared into the Engine; do not assume such mounts carry permission attributes identical to Docker Engine running natively on Linux.

With a Docker context pointing to a remote daemon, understand which backend transfers or mounts secret data, transport security, daemon privileges, and temporary file lifecycles. Do not assume a file on your laptop "automatically exists" on a remote server like a local bind source. Verify versions and implementation details when using remote builds/runtimes.

### 7.4. Runtime Secret Files Can Still Be Leaked by the Application

Using Compose secrets **does not stop** application code from:

- Printing the whole secret file into logs or HTTP responses.
- Copying secrets into caches, report files, dumps, backups, or other artifacts.
- Embedding passwords into database URLs and logging them on connection errors.
- Using an overly privileged or non-expiring credential.

These require application reviews, log redaction, least privilege, and incident response—not just editing Compose YAML.

## 8. What Additional Protections Does a Centralized Secret Manager Add?

### 8.1. Encryption at Rest and Key Management

A proper secret manager normally stores secret payloads **encrypted at rest**, managing keys via KMS/HSM or an equivalent design. Depending on the provider, it may use envelope encryption, provider-managed keys, or customer-controlled keys.

**Yet "encrypted at rest" does not protect a secret once the client receives plaintext.** The app must decrypt/read the credential to authenticate; during that window, the value can exist in memory, cache files, or network requests. Protecting key management and read permissions is just one part of a secure system.

### 8.2. Workload Identity and Scoped Permissions

Instead of issuing a static token able to read all secrets to every CI job, organizations can:

1. Authenticate workloads via an approved mechanism (such as runtime identity, OIDC federation, or a logged-in agent).
2. Enforce policies allowing a workload to read only the secrets needed for **the right environment**.
3. Separate actions: reading a secret differs from creating, editing, rotating, or revoking it.
4. Log audit events for API access and key/policy management.

Manager audit logs typically record **API retrieval calls**, not necessarily every time a process reads a **mounted plaintext copy** inside a container. Do not overstate monitoring visibility: an app re-reading a local file after a single fetch may emit no further manager audit events.

### 8.3. Versioning and Rollback

A central manager can store version metadata, current/previous states, or deployment labels. This supports controlled change tracking and policy-based rollbacks. However, rollback **is not always just selecting an old secret version**: a database password already changed or revoked on the backend may no longer work even if the manager retains the previous version.

### 8.4. Rotation, Short-Lived Credentials, and Revocation

Some managers issue dynamic credentials tied to a lease/TTL, or orchestrate static secret rotation with databases/APIs. Even so, completing rotation requires handling **both sides**:

```text
Manager creates new version
       |
       +-- Auth backend (DB/API) accepts new credential
       |
       +-- Agent/CI/app receives new credential
       |
       +-- App reloads/reconnects successfully
       |
       +-- Backend revokes old credential at the right time
       |
       +-- Manager/audit confirms lifecycle completed
```

If an application lacks reload support, you may need to recreate containers or deploy instances sequentially. Do not assume a manager can magically rewrite every mounted file or force a running process to switch active connections.

## 9. Architectures Combining Compose and a Secret Manager

Compose can still organize development or integration testing stacks while a secret manager acts as the **source of truth**. Three integration patterns are common:

### 9.1. Pattern A — CI/Launcher Fetches Secrets and Writes Temporary Files

```text
CI runner with workload identity
       |
       | TLS + auth with secret manager
       v
Receives job-scoped secret
       |
       | Writes to temp file with restricted permissions
       v
docker compose --env-file (file paths without secret values)
       |
       | Compose secrets.file points to temp secret file
       v
App service receives /run/secrets/api_token
       |
       +-- Job ends: cleans up temp files and credentials properly
```

Example Compose model receiving only a **path**:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    secrets:
      - api_token

secrets:
  api_token:
    file: "${API_TOKEN_FILE:?Must provide path to secure secret file}"
```

In CI, an authorized step sets `API_TOKEN_FILE` to the path of the temporary file fetched from the secret manager. **The env value is only a path**, containing no token; the path itself can still be sensitive in some systems and should not be logged needlessly.

The workflow typically needs:

- **Workload identity** or short-lived credentials to call the secret manager; no master tokens embedded in the repo.
- Source files created with minimal permissions; kept out of build contexts, artifacts, and logs.
- Secrets granted only to required services; never mount the same token into every container.
- Temporary file deletion, job cleanup, and lease revocation per policy; remember that **deleting a source file after mounting** behaves differently depending on mount type and management mechanism, so design file lifecycles carefully.
- If CLI and daemon sit on different hosts, verify how data is transferred and provisioned into runtime.

This is an **architectural pattern**, not a claim that a Compose `secrets` option calls the manager's API itself.

### 9.2. Pattern B — Agent/Sidecar Syncs Secrets to Files

An agent can authenticate to the manager and write files into a shared volume or path for the app. The app reads from that file per its own logic; when the agent updates contents, the app needs a **reload** mechanism or controlled restart.

In local Compose, if using this mechanism, design:

- Agent has read permission only for the required secrets; app only reads the file, with no manager admin access.
- Shared mount is restricted with proper read/write permissions; avoid world-readable files.
- Atomic file writes (matching filesystem semantics), how the app receives reload signals, and cases where a bind mount on **a specific single file** retains a reference to the old inode after replace/rename.
- How long the app continues using old credentials if the agent stops, when to fail closed, and alerting.

If using Compose `secrets.file` pointing to a source file replaced via rename, **do not assume** the container immediately sees the new content. Local Compose mounts can stay pinned to the prior file/inode. When reliable rotation is required, plan **container recreation** or deliver secrets through a mechanism with an explicit reload contract.

### 9.3. Pattern C — Application Reads Manager Directly via SDK/API

An application can authenticate using workload identity and call the manager API directly at runtime instead of Compose mounting files. Advantages: eliminates host file creation and can receive new versions via client logic. Yet it adds requirements:

- Prevent excessive API calls via sensible caching/TTL alongside a refresh strategy on version changes.
- Handle manager unavailability, rate limits, retries, startup ordering, and expired-secret behavior.
- Keep credentials in memory as securely as possible; never log responses or exceptions containing values.
- Ensure no new long-lived bootstrap token is placed into images/`environment` just to talk to the manager.

No single approach is automatically best everywhere. For short-lived CI jobs, Pattern A is often simpler; for long-running services needing automatic refresh, Patterns B/C may fit better if app and infrastructure are designed for them.

## 10. Rotation Is More Than Editing One File

Suppose API reads a PostgreSQL password from `/run/secrets/db_password` and connects to the `database` service. You change the source file from version A to B. What is **not yet guaranteed**:

- PostgreSQL already accepts password B.
- Local Compose already mounted content B into the running container.
- API has re-read file B; many apps read configs once at startup.
- Open connection pools have reconnected or switched to credential B.
- Credential A has been revoked and can no longer authenticate.

### 10.1. Sample Runbook for Controlled Rotation

1. **Prepare and classify:** identify which secret, consumers, environment, target service/DB/API, and credential privileges are involved. Avoid generic names like `prod_password` shared across unrelated backends.
2. **Check transition support:** does the backend support **dual credentials** concurrently or only one? If only one, plan an appropriate maintenance/cutover window.
3. **Issue new credential:** create version B via the manager or an approved process; assign least privilege and record metadata/audit. Never record value B in Git, tickets, or logs.
4. **Update authentication backend:** create the new user/key or configure the backend to accept B before cutting A, if supported.
5. **Deliver B to consumers:** sync the secret file/agent or switch the version fetched by the app, then **recreate/reload** apps as needed. With Compose file-sourced secrets, do not assume editing the file alone updates running processes.
6. **Verify functionality:** run a real authentication/data-read check **printing only pass/fail status**, no tokens. Inspect healthchecks and redacted logs.
7. **Cut A safely:** once all consumers have switched and a rollback plan is ready, revoke/disable A at the backend. Do not prolong the overlap window unnecessarily.
8. **Clean up and post-check:** remove temporary files, check CI artifacts/backups/logs; confirm active version and audit records. Monitor auth errors post-rotation.

### 10.2. Rotation and Rollback Can Conflict

If A is revoked right after creating B while an app still uses A, an outage can occur. If A stays valid too long, the attack surface grows. Good workflows balance this via sequential rollouts, meaningful healthchecks, and the shortest safe credential overlap window.

**Never print secret contents to "verify rotation."** A login test using credential B or a specific resource query checking exit status is far more useful; logs should contain only the result and a non-sensitive version identifier.

### 10.3. Distinguish Scheduled Rotation from Secret Exposure Response

Scheduled rotation follows a normal transition cycle. If there are signs a credential leaked via Git, images, `docker inspect`, CI logs, or monitoring, treat it as a **security incident**: emergency revocation, investigating unusual access, terminating active sessions, and scrubbing copies in backups/caches may be required. Never treat deleting a YAML line as sufficient.

## 11. Lab: Compose Secrets Are Per-Service Mounted Files

This hands-on lab **does not test central-manager encryption**—that is not a local Compose feature. We verify Compose's actual boundaries: declaring sources, granting access to specific services, mount paths, and behavior when updating source files.

All values are **dummies**; never use real passwords or tokens.

### 11.1. Create the Lab Directory

```text
compose-secret-boundary-lab/
  compose.yaml
  .gitignore
  secrets/
    demo-token.txt
```

On Linux/macOS/WSL Bash:

```bash
mkdir -p compose-secret-boundary-lab/secrets
cd compose-secret-boundary-lab
printf 'training-only-v1\n' > secrets/demo-token.txt
```

In PowerShell, create the equivalent directory with `New-Item -ItemType Directory -Force`, then use `Set-Content -Path secrets/demo-token.txt -Value 'training-only-v1'`. Never experiment on files holding production credentials.

`.gitignore` file:

```gitignore
secrets/
.env
.env.*
!.env.example
```

`.gitignore` prevents accidental commits of untracked files; it does not revoke previously committed files. In projects with a Dockerfile using `build.context: .`, also configure an appropriate `.dockerignore` to keep secrets out of the build context.

### 11.2. Create `compose.yaml`

```yaml
name: compose-secret-boundary-lab

services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    environment:
      APP_MODE: "lab"
      DEMO_TOKEN_FILE: "/run/secrets/demo_token"
    secrets:
      - demo_token
    healthcheck:
      test: ["CMD-SHELL", "test -r /run/secrets/demo_token && test -s /run/secrets/demo_token"]
      interval: 10s
      timeout: 3s
      retries: 3

  observer:
    image: alpine:3.20
    command: ["sleep", "3600"]
    # Not granted demo_token.

secrets:
  demo_token:
    file: ./secrets/demo-token.txt
```

Explanation:

- Top-level `secrets.demo_token.file` specifies the file source **outside the image**.
- `app.secrets` allows service `app` to receive the mount.
- `observer` is in the same project yet has no `secrets`, so Compose does not grant that mount.
- `DEMO_TOKEN_FILE` is merely a **public file path**, not the secret value. Applications only use this path if code supports it.
- The healthcheck verifies the file is readable and non-empty; it **does not validate the token** against any API.
- `sleep 3600` keeps the containers alive for inspection; after an hour the process may exit and require restarting the lab if practicing longer.

### 11.3. Start and Validate Configuration

```bash
docker compose config --quiet
docker compose up -d
docker compose ps
```

`docker compose config --quiet` helps validate the model, yet **is not a tool proving all secrets are protected**. In real Compose projects, `config`/`config --environment` can expose values accidentally passed via interpolated variables. Never paste raw output when real credentials exist.

### 11.4. Check Mounts Without Reading Contents

```bash
docker compose exec -T app sh -c '
  if [ ! -e /run/secrets/demo_token ]; then
    echo "app: missing"
  elif [ ! -r /run/secrets/demo_token ]; then
    echo "app: not-readable"
  elif [ ! -s /run/secrets/demo_token ]; then
    echo "app: empty"
  else
    echo "app: present-readable-nonempty"
  fi
'
```

Expected: `app: present-readable-nonempty`. Check `observer`:

```bash
docker compose exec -T observer sh -c '
  if [ -e /run/secrets/demo_token ]; then
    echo "observer: unexpected-secret-mount"
  else
    echo "observer: secret-not-mounted"
  fi
'
```

Expected: `observer: secret-not-mounted`. Both checks inspect only **status**, never `cat`ing files, printing tokens, or reading full `docker inspect` environment configs.

**Interpretation limit:** Results show Compose **did not directly grant the mount** to `observer`. They **do not prove** an actor controlling the Docker daemon or host file access cannot retrieve the secret another way.

### 11.5. Observe the Source File Change Lifecycle

With dummy data, you can replace `secrets/demo-token.txt` with the dummy string `training-only-v2` using an editor or:

```bash
printf 'training-only-v2\n' > secrets/demo-token.txt
```

After changing the file, do not conclude the app is using the new version just because the host file changed. Container file mounts behave differently depending on edit method (in-place write vs. rename replacement), runtime, and Docker Compose version; the app may also keep an in-memory copy.

To test a container recreation cycle with the current source:

```bash
docker compose up -d --force-recreate app
docker compose exec -T app sh -c 'test -r /run/secrets/demo_token && test -s /run/secrets/demo_token && echo "mounted-after-recreate"'
```

Expected: `mounted-after-recreate`. This only proves **the new mounted file exists and is readable**; to verify **real credential rotation**, run an application authentication test against the backend following security procedures without printing values.

In production, never run `--force-recreate` indiscriminately: it can interrupt requests/workers and requires coordinating dependencies, healthchecks, and data.

### 11.6. Clean Up the Lab

```bash
docker compose down
```

`down` removes project containers and networks; it **does not necessarily delete the source file** `secrets/demo-token.txt` on the host. You can remove the lab directory manually **after confirming** no real data or other project relies on it. Never assume deleting containers wipes all copies of a secret across the host, logs, or backups.

## 12. Typical Deployment Scenarios

### 12.1. Individual Development

A dummy source file or low-privilege development token kept out of Git and excluded from build contexts can be a simple choice. Compose file mounts avoid embedding values directly in YAML or environment variables.

If using real credentials (even for development), still protect source files and rotate if exposed. Never share a single production password across the whole team just to make `docker compose up` convenient.

### 12.2. CI Running Integration Tests

CI needs tokens to seed test data or connect to a dependent service. A better workflow is for the runner to authenticate to a secret manager with a scoped identity, fetch job-specific credentials, write temporary files (if the app only reads files), run Compose, and clean up/revoke per job lifecycle.

Avoid leaking secrets into job output via:

- `echo "TOKEN=..."`, `env`, or `printenv` across the entire environment.
- `docker compose config` with interpolated secret variables uploaded to artifacts/logs.
- Debug HTTP logs containing `Authorization` headers, URLs with credentials, or sensitive response bodies.
- Broad volumes/bind mounts sharing credential files with services that do not need them.

When multiple CI jobs share one Docker Engine, use distinct project names and isolate host paths and Docker daemon permissions. Secret configurations do not automatically resolve port, volume, or permission collisions between jobs.

### 12.3. Production or Multi-Team Environments

When requirements mandate **encryption at rest, IAM/RBAC policies, auditing, scheduled rotation, emergency revocation, and version tracking**, local Compose secrets **do not replace** a centralized manager. You may still use Compose to run the stack, yet credential sources and distribution workflows should integrate a proper management system.

If running Kubernetes, Swarm, or another container orchestration platform, the orchestrator's secret mechanism may differ from local Compose; verify encryption, key management, permissions, and rotation support on that specific platform. Do not assume from the `secrets` YAML field name that all orchestrators give identical guarantees.

## 13. Misconceptions to Correct

| Statement | Why Is It Wrong or Incomplete? | Right Approach |
|---|---|---|
| "Using `secrets:` means the host file is encrypted." | Local Compose does not encrypt source files automatically | Encrypt at rest on host/manager and control file/daemon access separately |
| "`docker compose up` uses Swarm's encrypted secrets mechanism." | Two different deployment modes | Check Docker Engine/Swarm/Compose commands and mode-specific docs |
| "Once out of `environment`, the secret cannot be read." | Processes read the mounted file; actors with daemon/host privileges also have access paths | Least privilege, Docker socket protection, permissions, application security |
| "Manager auto-rotates so the app immediately uses the new password." | Consumers must update, reload/reconnect, and backend must accept the new version | End-to-end rotation runbooks and functional healthchecks |
| "Just changing the host file updates the container's secret." | Bind-mounted files may retain old references; app may cache values | Verify new mounted file and reload/recreate process |
| "Every container file read appears in the manager's audit log." | Manager audits typically track API calls, not local file reads | Pair manager auditing with appropriate app/host telemetry |
| "`external: true` automatically connects to a cloud vault." | Requires real backend/integration; not accomplished by one YAML key | Configure sources/external providers per platform |
| "Mounting a secret in API automatically mounts it in worker." | Grants are per service | Grant `secrets` individually under least privilege |
| "Adding `mode: 0400` definitely locks the secret from other users." | Local file-sourced secrets have limits enforcing uid/gid/mode | Check actual permissions and host/daemon controls |
| "The secret is in the Compose file so Docker build can read it." | Runtime secrets differ from build secrets | Use `build.secrets`/BuildKit for builds and `services.secrets` for runtime |
| "Deleting the file from Git makes the old secret safe." | Git history, clones, backups, and logs may retain copies | Rotate/revoke and follow credential exposure incident procedures |
| "Passing healthcheck proves the password is valid." | `test -s` only checks the file is non-empty | Real authenticated functional checks without printing secrets |

## 14. Symptom-Based Diagnostic Workflow

| Symptom | Possible Cause | Safe Check |
|---|---|---|
| `/run/secrets/db_password` does not exist | Service not granted secret, wrong `target`, or Compose source error | Check `services.<name>.secrets`, source file, and container state |
| Secret file exists yet app reports missing `DB_PASSWORD` | App expects env var, Compose provided a file | Configure app to use `*_FILE` or proper file-reading logic |
| `permission denied` reading file | User/permission/mode/mount differs from expected | Test `test -r` as the exact app user; inspect host source and platform limits |
| Running container uses stale credential | Source changed yet app did not reload or mount did not update | Controlled recreate/reload and functional authentication test |
| Rotation breaks app connections | Backend revoked old credential before consumers switched | Use overlap/rollout/rollback plan or appropriate maintenance window |
| Secret accidentally inside image | `COPY . .`, `ARG`, `ENV`, or build context included credential | Fix build, use BuildKit secret mounts, rotate exposed credential |
| CI logs contain token | Env dump, command tracing, or HTTP logging | Stop logging, redact, revoke/rotate, and assess exposure scope |
| `external: true` reports not found/unsupported | Backend lacks resource or local implementation does not support it | Check deployment mode and external secret backend config |
| Audit missing file read events | App reads local file only; manager logs only API fetches | Understand audit boundaries; add telemetry if needed |
| `observer` container lacks mount yet host root user reads file | Compose grants do not replace host/daemon controls | Reduce privileges and protect source files / Docker API |
| Works in dev, fails on Desktop/remote CI | Source file unshared/unreachable by daemon, OS difference | Identify actual source location and mount behavior on target platform |
| Secret manager temporarily unavailable | Client/agent depends on API, cached lease expired | Clear retry/cache/renewal strategy and fail-safe behavior |

### Diagnostic Tree

```text
Application fails to authenticate?
  |
  +-- Was the secret file granted to the right service?
  |      |
  |      +-- No --> check top-level secrets / service grants / target
  |      |
  |      +-- Yes --> does the app read the file at the right path & permissions?
  |                    |
  |                    +-- No --> fix application, user, mount
  |                    |
  |                    +-- Yes --> is the credential still valid on the backend?
  |                                 |
  |                                 +-- No --> check version/rotation/revocation
  |                                 |
  |                                 +-- Yes --> check endpoint, policies, TLS,
  |                                              application logic bugs
  |
  +-- Never resolve by printing/copying secret values into logs
```

## 15. Security and Operations Checklist

- [ ] I distinguish **where secrets are stored** (host files, manager) from **delivery channels** (Compose mounts, agents, APIs).
- [ ] I understand local `docker compose up` **does not create a centralized encrypted secrets store** and do not equate it with Swarm.
- [ ] Source secrets are kept out of Git, build contexts, images, public CI artifacts, and logs; host files have minimal read permissions.
- [ ] Each service receives only the secrets it genuinely needs, never one overly broad token across the entire stack.
- [ ] Applications read the right secret file/target; I do not assume Compose automatically sets `DB_PASSWORD`.
- [ ] I distinguish `configs`, runtime `services.secrets`, and `build.secrets`.
- [ ] I do not blindly trust `uid`/`gid`/`mode` without testing on actual local Compose.
- [ ] I know actors with Docker daemon/host privileges can bypass per-service grant boundaries.
- [ ] Where encryption, auditing, versioning, and rotation are required, I select/configure a manager with proper identities and policies.
- [ ] I define the secret delivery channel from manager to app: CI-file, agent/sidecar, or SDK/API.
- [ ] I have a runbook to update consumers, verify backends, handle rollback/overlap if appropriate, and revoke old credentials.
- [ ] When source files change, I verify mount behavior, app caching, and recreate/reload needs.
- [ ] Healthchecks/monitoring emit only necessary status, never credentials; audit logs are not plaintext dumps.
- [ ] I have a credential leak response plan: revoke/rotate, locate copies, audit access, and conduct post-incident review.
- [ ] CI and production use distinct credentials with access controls, backups, retention, and cleanup.

**Self-Test Questions**

1. Why is declaring `secrets:` in `compose.yaml` and running `docker compose up` insufficient to conclude the secret is encrypted on the host?
2. How do the roles of top-level `secrets` and `services.api.secrets` differ?
3. Why can an `observer` service in the same project still not see a secret granted to `app`?
4. What is the key difference between local Compose secrets and Docker Swarm secrets?
5. When are `build.secrets` and `services.app.secrets` each supplied?
6. Does a secret manager with versioning/auto-rotation guarantee a running app uses the new credential immediately? Why or why not?
7. If a source file is replaced via rename, what risk arises with an existing bind-mounted secret file?
8. When tracking who reads a secret, does a manager's API audit log capture every read of a local file copy by the app?
9. A service has `DB_PASSWORD_FILE` pointing to `/run/secrets/db_password` yet still fails authentication: what is the next safe functional verification step?
10. In what scenarios should CI fetch secrets into temporary files, and when should the app/agent read the manager directly?

## Official References

- [Docker Compose — Use secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Compose file reference — Secrets](https://docs.docker.com/reference/compose-file/secrets/)
- [Compose file reference — Services: secrets](https://docs.docker.com/reference/compose-file/services/#secrets)
- [Compose file reference — Configs](https://docs.docker.com/reference/compose-file/configs/)
- [Compose file reference — Build secrets](https://docs.docker.com/reference/compose-file/build/#secrets)
- [Docker Build — Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker Engine — Manage sensitive data with Docker secrets (Swarm)](https://docs.docker.com/engine/swarm/secrets/)
- [Docker Compose — Environment variables and precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [HashiCorp Vault — Documentation](https://developer.hashicorp.com/vault/docs)
- [AWS Secrets Manager — Documentation](https://docs.aws.amazon.com/secretsmanager/)
- [Azure Key Vault — Documentation](https://learn.microsoft.com/en-us/azure/key-vault/)
- [Google Cloud Secret Manager — Documentation](https://cloud.google.com/secret-manager/docs)

**Key takeaway:** **Compose secrets deliver secrets to containers; they do not replace encrypted storage and centralized lifecycle governance.** A secure architecture protects files/identities at the source, grants the right secrets to the right services, avoids printing values in images/logs/env, and maintains a complete **rotation, reload, auth verification, and revocation** workflow. A secret manager can be the source of truth while Compose acts as a delivery channel—two complementary roles, not mutually exclusive.
