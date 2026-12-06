# Providing Configs or Secrets and Recognizing the Limits of Local Compose

In the **Running Multi-Container Applications with Docker Compose** chapter, this lesson walks through declaring `configs` and `secrets`, granting them to the right services, and reading data from mounted files inside containers. It also contrasts local Compose running on a single Docker Engine against config/secret distribution mechanisms in Docker Swarm or a full orchestration platform.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while distinguishing containers from virtual machines. Learners practice building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. Managing configuration and sensitive data is part of container operations: data must be delivered to the right place with least privilege and within the actual security limits of the platform.

## 1. Distinguishing Configuration and Secrets

Applications routinely require configuration data at runtime. It falls into two categories:

- **Config:** non-sensitive configuration data, such as application config files, feature-flag lists, reverse proxy configs, or public certificates.
- **Secret:** data that can grant access or expose sensitive information, such as database passwords, API tokens, private keys, signing keys, or external service credentials.

Classify data by the impact of exposure, not solely by filename. A YAML file can be a secret if it embeds passwords; a public certificate is typically not a secret, whereas its accompanying private key is.

Compose provides two top-level blocks: `configs` and `secrets`. Each service must explicitly declare which resources are granted to it. Data is then made available inside the container as a file, enabling the application to read configuration or secrets from a deterministic path.

| Criterion | `configs` | `secrets` |
|---|---|---|
| Purpose | Provide non-secret configuration data | Provide sensitive data |
| Examples | `application.yml`, Nginx config | Database passwords, API tokens, private keys |
| How apps consume them | File mounted inside container | File mounted inside container |
| Access scope | Granted only to services needing the config | Granted only to services needing the secret; stricter controls |
| Protection needs | Integrity, versioning, and read permissions | Source security, distribution, access control, rotation, and audit |

Do not use `configs` to bypass secret management procedures. If a file contains authentication credentials or private keys, treat the entire file as a secret.

## 2. Syntax for Declaring `configs` and `secrets`

Both blocks are declared at the top level of the Compose file, alongside `services`, `networks`, and `volumes`.

Minimal example:

```yaml
services:
  api:
    image: example/orders-api:1.0
    configs:
      - app-config
    secrets:
      - db-password

configs:
  app-config:
    file: ./config/application.yml

secrets:
  db-password:
    file: ./secrets/db-password.txt
```

Three main steps:

1. Declare the data source under top-level `configs` or `secrets`.
2. Grant the resource name inside the target service's configuration.
3. Configure the application to read the file at the mounted path inside the container.

The names `app-config` and `db-password` are logical names in the Compose model. They do not have to match the source filenames. When `target` is omitted, the resource name is typically used as the target filename under the default mount directory.

## 3. Providing Configs to Services

### 3.1. Config from a Host File

Example config file `./config/application.yml`:

```yaml
server:
  port: 8080

logging:
  level:
    root: INFO
```

Declare and attach the config:

```yaml
services:
  api:
    image: example/orders-api:1.0
    configs:
      - source: app-config
        target: /etc/orders/application.yml
        mode: 0444

configs:
  app-config:
    file: ./config/application.yml
```

Compose takes the contents of the source file and supplies them to service `api` at `/etc/orders/application.yml`. `target` defines the path inside the container. `mode` expresses intended read permissions per the Compose Specification; exact enforcement of ownership/mode attributes depends on the config source and implementation.

### 3.2. Granting the Same Config to Multiple Services

A non-sensitive config can be granted to multiple services:

```yaml
services:
  api:
    image: example/orders-api:1.0
    configs:
      - source: shared-ca-bundle
        target: /etc/ssl/certs/company-ca.pem

  worker:
    image: example/orders-worker:1.0
    configs:
      - source: shared-ca-bundle
        target: /etc/ssl/certs/company-ca.pem

configs:
  shared-ca-bundle:
    file: ./config/company-ca.pem
```

A service receives a config only when listed in its own `configs` section. This avoids exposing every configuration file to every container.

### 3.3. Using Long Syntax

Long syntax lets you specify `source`, `target`, `uid`, `gid`, and `mode`:

```yaml
services:
  api:
    configs:
      - source: app-config
        target: /etc/orders/application.yml
        uid: "10001"
        gid: "10001"
        mode: 0440
```

These attributes help when the platform supports managing config file ownership and permissions. For file-backed configs in local Compose, implementations may use direct bind mounts, in which case `uid`, `gid`, or `mode` might not be applied as expected. Verify source file permissions on the host and test your Compose version's behavior.

## 4. Providing Secrets to Services

### 4.1. Secret from a Host File

Suppose the application needs a database password. Create `./secrets/db-password.txt` populated via a secret manager or your team's secure workflow. Never write real values in Compose files or documentation.

Declare the secret:

```yaml
services:
  api:
    image: example/orders-api:1.0
    secrets:
      - source: db-password
        target: db-password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db-password

secrets:
  db-password:
    file: ./secrets/db-password.txt
```

Compose supplies the `db-password` secret to service `api` as a file. For secrets without an explicit `target`, the default path is typically `/run/secrets/<secret_name>`. The application must support reading the password from the path specified by `DB_PASSWORD_FILE`, or use a configuration layer that loads file contents into the connection library.

The example passes only the file path via environment variable; the password value itself is not placed directly in an environment variable.

### 4.2. Granting Secrets Only to Services That Need Them

If only the database needs an initialization password, grant the secret only to the database service. If the API also authenticates to the database using that credential, grant it to the API per actual need:

```yaml
services:
  api:
    image: example/orders-api:1.0
    secrets:
      - db-password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db-password

  db:
    image: postgres:16
    secrets:
      - db-password
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db-password

secrets:
  db-password:
    file: ./secrets/db-password.txt
```

Official PostgreSQL images support `POSTGRES_PASSWORD_FILE` in matching versions. Your API application must likewise be written to read the file. Docker does not automatically convert a secret file into a `DB_PASSWORD` variable.

### 4.3. Setting `target` and Permissions

You can customize the secret path inside the container:

```yaml
services:
  api:
    secrets:
      - source: signing-key
        target: /run/credentials/signing-key.pem
        uid: "10001"
        gid: "10001"
        mode: 0400

secrets:
  signing-key:
    file: ./secrets/signing-key.pem
```

In the Compose Specification, `target` defines the destination path, while `uid`, `gid`, and `mode` specify desired permissions. However, when local Compose implements file-backed secrets via bind mounts, those attributes may not take effect because bind mounts preserve ownership and permissions from the host file. Never assume `mode: 0400` is always enforced; verify inside the container and protect the host source file.

## 5. Reading Configs and Secrets from Files in Applications

Applications must be configured to read from the mounted paths. Some official images support `_FILE` variables, which is a convention of those images rather than automatic Docker behavior.

For instance, a Java application can read the path:

```yaml
services:
  api:
    image: example/orders-api:1.0
    secrets:
      - db-password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db-password
```

In Java, reading the file content:

```java
import java.nio.file.Files;
import java.nio.file.Path;

String passwordFile = System.getenv("DB_PASSWORD_FILE");
String dbPassword = Files.readString(Path.of(passwordFile)).strip();
```

In production code, handle unset path variables, missing files, permission errors, and empty files. Never log secret contents when handling errors.

With Spring Boot, you can map the secret path to a property and read the file inside a configuration component, or use the config tree support available in matching Spring Boot versions. Keep properties holding file paths distinct from properties holding secret values.

## 6. Security Limits of Local Compose

This is the central takeaway of the lesson. Using `secrets` syntax in a Compose file does not automatically mean secrets are stored and distributed securely the way Docker Swarm secrets are.

When running `docker compose up` locally against a single Docker Engine, file-backed configs and secrets are typically mounted into containers from source files on the host. Docker Compose does not establish an encrypted cluster-wide secret control plane like Swarm. Source files remain on disk on the host, governed by host filesystem permissions, ACLs, user accounts, and backup policies.

Limits to recognize:

- Source secret files are not automatically encrypted merely because they are declared in `secrets`.
- Users or processes with read permissions on the host source file can still read the secret.
- The Docker daemon and host administrators can control containers and mounts.
- For file-backed sources, `uid`, `gid`, and `mode` may not be enforced by local Compose the way true secret objects are.
- Local Compose provides no multi-node secret distribution, task authorization, or encrypted Raft store like Swarm.
- Editing the source file does not guarantee running applications automatically pick up the new secret; recreating containers or application reload support is typically required.
- Backups, snapshots, file syncing, and pipeline logs can inadvertently copy or leak secrets.

Accordingly, Compose secrets in local environments standardize how secrets are declared and mounted into containers, without replacing a secret manager or production platform's secret architecture.

## 7. Comparing Local Compose with Docker Swarm

Docker Swarm implements a cluster service model. Secrets and configs are created as Swarm objects, distributed by managers to authorized tasks, and lifecycle-managed alongside services.

| Aspect | Local Docker Compose | Docker Swarm Services |
|---|---|---|
| Scope | Single Docker Engine/host controlled by Compose | Cluster of manager and worker nodes |
| File-backed secrets | Typically bind-mounts host source files into containers | Secret objects created and distributed by Swarm |
| Protection at rest | Depends on host filesystem, ACLs, and host security | Secrets encrypted in Swarm Raft logs and in transit between nodes per Swarm design |
| Authorization scope | Services within the Compose project declaring the mount | Only services/tasks explicitly granted the secret receive it |
| Mount on Linux tasks | Usually host-source file mounts | Mounted in an in-memory temporary filesystem inside task containers |
| Multi-node management | No cluster scheduler or cross-node secret distribution | Swarm schedules tasks and delivers secrets to nodes running authorized tasks |
| Updating secrets | Update source file and redeploy/reload per workflow | Secret objects are immutable; create a new secret and update the service |

Swarm secrets are not the only production option. Kubernetes Secrets pair with RBAC, encryption at rest, and external secret providers; cloud platforms offer dedicated secret managers. Choose mechanisms matching your real platform and configure protections accordingly.

## 8. Swarm Secret and Config Example

In Swarm, secrets and configs are created via cluster admin commands. Example creating a secret from a file:

```bash
docker secret create db_password ./secrets/db-password.txt
```

Creating a non-sensitive config:

```bash
docker config create orders_config ./config/application.yml
```

Then granting them to a Swarm service:

```bash
docker service create \
  --name orders-api \
  --secret db_password \
  --config source=orders_config,target=/etc/orders/application.yml \
  --env DB_PASSWORD_FILE=/run/secrets/db_password \
  registry.example.com/platform/orders-api:1.0
```

The service receives only the designated secrets/configs. Secrets mount under `/run/secrets/` by default name; configs mount at the declared target. When rotating a secret, create a new object with a new name/version and update the service to switch to it. Once no tasks reference the old secret, revoke the old object per procedure.

`docker secret` and `docker config` manage Swarm objects; they require Docker Engine to be in Swarm mode and proper manager privileges. They do not create secret objects for an ordinary local Compose project.

## 9. Sample Compose File Using `configs` and `secrets`

The example below defines an API and database. The config file holds non-secret settings; the secret file holds the password. Only services needing each item are granted mounts.

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api:1.0
    configs:
      - source: orders-app-config
        target: /etc/orders/application.yml
    secrets:
      - source: db-password
        target: db-password
    environment:
      APP_CONFIG_FILE: /etc/orders/application.yml
      DB_PASSWORD_FILE: /run/secrets/db-password
    networks:
      - backend

  db:
    image: postgres:16
    secrets:
      - db-password
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD_FILE: /run/secrets/db-password
    volumes:
      - db-data:/var/lib/postgresql/data
    networks:
      - backend

configs:
  orders-app-config:
    file: ./config/application.yml

secrets:
  db-password:
    file: ./secrets/db-password.txt

networks:
  backend:
    driver: bridge

volumes:
  db-data:
```

In this example:

- `orders-app-config` is a non-secret config mounted for the API at `/etc/orders/application.yml`.
- `db-password` is a secret file granted to both API and database.
- The API receives the secret path via `DB_PASSWORD_FILE`; the application must read that file.
- The PostgreSQL image uses `POSTGRES_PASSWORD_FILE` per its built-in support.
- `db-data` persists database data independently of containers.
- `backend` provides an internal network for both services.

This illustrates how local Compose declares and mounts file-backed configs and secrets. It does not imply that source files are encrypted inside a Compose secret store. In production, replace local files with a secret manager or an orchestration platform with controlled distribution.

## 10. Protecting Source Files and Repositories

With local Compose, securing host source files is critical because they remain on disk.

### 10.1. Never Commit Secrets

Add local secret directories to `.gitignore`:

```gitignore
secrets/
*.secret
.env
.env.*
```

Keep secrets out of build contexts unless specifically required by the Dockerfile. Add matching paths to `.dockerignore` to prevent accidentally sending secrets to the builder.

`.gitignore` only keeps Git from tracking untracked files; it does not scrub previously committed secrets from repository history. If a secret has ever been committed or shared, rotate/revoke the credential and remediate repository history per security procedures.

### 10.2. Restricting File Permissions on Linux

Example creating a secret file readable only by its owner:

```bash
install -d -m 0700 ./secrets
install -m 0600 /secure/source/db-password.txt ./secrets/db-password.txt
```

These commands illustrate creating the directory and file with restricted permissions. Ownership should belong to the account running Docker Compose or an authorized provisioning account. Do not grant read access to other users unnecessarily.

On Windows and Docker Desktop, use NTFS ACLs to restrict which accounts can read the source file. Permissions inside Linux containers and host file access may pass through a filesystem sharing translation layer; verify actual behavior on your runtime platform.

### 10.3. Protecting Backups and Logs

Secret files can end up in project directory backups, disk snapshots, cloud sync folders, or CI artifacts. Verify whether those locations are encrypted and access-restricted. Never print secret contents, enable shell tracing on commands holding sensitive values, or share `docker compose config` output if it interpolated secrets.

## 11. Limits of Local Compose and Platform Selection

Local Compose is great for development, integration testing, and running multi-container apps on a single Docker Engine. However, do not mistake it for a full cluster orchestrator.

| Need | Local Compose | When Another Platform Is Needed |
|---|---|---|
| Running multiple services on one host | Suitable | Not strictly necessary |
| Mounting config/secret files into containers | Can use file-backed configs/secrets | Need a secret manager when centralized control or auditing is required |
| Encrypting secrets in a control plane and distributing across nodes | Does not provide Swarm's secret store model | Use Swarm, Kubernetes, or a fitting orchestrator/secret manager |
| Automated cluster scheduling and rescheduling | Lacks a cluster scheduler | Use an orchestrator |
| Rolling updates and multi-node replica management | Not a cluster orchestration feature of local Compose | Use Swarm/Kubernetes or equivalent |
| Service discovery in a local project | Has DNS across services on shared networks | For clusters, use orchestrator service discovery |
| Centralized secret rotation | Requires coordinating files, deploys, and apps manually | Use a secret manager/provider integrated with the platform |

Compose can remain a strong local development tool even when production runs Kubernetes or Swarm. What matters is understanding which behaviors come from the Compose model versus features specific to the Docker Engine or target orchestrator.

## 12. Updating Configs and Secrets

With file-backed configs/secrets in local Compose, changing the file on the host does not guarantee running applications reload the updated content. Mount behavior, file caching, and reload support depend on the implementation and application.

A safe update sequence generally involves:

1. Creating a new config or secret version in the management source.
2. Validating contents, formatting, owner, and permissions.
3. Redeploying or recreating services to mount the new version if needed.
4. Verifying the application reads the file and operates cleanly.
5. Revoking or removing the old version once no consumers still use it.

In Swarm, existing secret objects are immutable; create a new secret with a new name/version and update the service to adopt it. With a secret manager, use the versioning and rotation workflow supported by your provider.

Never overwrite a database password without coordinating the update across the database and all consuming applications. A rotation procedure needs a transition window so old and new apps do not end up with mismatched credentials.

## 13. Validating Configuration and Diagnostics

Validate the Compose model prior to deployment:

```bash
docker compose config
docker compose config --services
```

`docker compose config` output can contain interpolated values, including sensitive data if misconfigured. View it only in trusted environments and never save output to public logs.

After startup:

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=100 api
```

Check mounts inside the container:

```bash
docker compose exec api ls -l /run/secrets
docker compose exec api ls -l /etc/orders
```

Do not use `cat` to print secrets to terminals or logs unnecessarily. You can verify file existence, owner, mode, and size without exposing contents.

Common issues:

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Service cannot find secret | Secret missing from top level or not granted to service | Check `secrets` at both levels and the `source` name |
| Secret file missing | Wrong `file` path or missing host source file | Verify path relative to Compose project and read permissions |
| App reports empty password | App reads wrong path or lacks `_FILE` support | Verify target mount path and app file-reading logic |
| Secret file has broader permissions than expected | Local Compose uses bind mount and ignores Swarm-style `mode` | Protect source file with host permissions/ACLs and inspect inside container |
| Config does not update after editing file | App caches content or container was not recreated | Use supported reload mechanism or redeploy the service |
| Secret appears in Git | File was tracked or committed before `.gitignore` was added | Rotate secret, remove from workflow, and scrub repo history |
| `docker secret create` fails | Docker Engine is not in Swarm mode or not run on a manager | Check Swarm state and manager access; distinguish from local Compose |
| `docker compose config` prints secret | Sensitive value was interpolated directly into the model | Do not share output; switch secret to a file/provider and tighten access |

## 14. Hands-On: Granting a Config and Secret to an API

### 14.1. Prepare Configuration Files

Create `config/application.yml` with non-sensitive settings:

```yaml
server:
  port: 8080

logging:
  level:
    root: INFO
```

Create `secrets/db-password.txt` via a secure workflow on your lab machine. Never commit real passwords to source control.

### 14.2. Declare the Compose File

```yaml
services:
  api:
    image: example/orders-api:1.0
    configs:
      - source: app-config
        target: /etc/orders/application.yml
    secrets:
      - db-password
    environment:
      APP_CONFIG_FILE: /etc/orders/application.yml
      DB_PASSWORD_FILE: /run/secrets/db-password

configs:
  app-config:
    file: ./config/application.yml

secrets:
  db-password:
    file: ./secrets/db-password.txt
```

The application must support reading configuration from `APP_CONFIG_FILE` and the secret from `DB_PASSWORD_FILE`. Compose only mounts the files; it does not alter application code to read them.

### 14.3. Validate and Run

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=100 api
```

Check file presence without printing secret contents:

```bash
docker compose exec api test -r /run/secrets/db-password
docker compose exec api test -r /etc/orders/application.yml
```

If `test` exits with `0`, the file exists and the invoked process can read it. That alone does not prove the application parsed the expected value; verify filtered application logs and actual connectivity.

### 14.4. Clean Up

```bash
docker compose down
```

This stops and removes containers and networks created by the project, while leaving host config/secret source files untouched by default. Delete lab files per security policy once no longer needed. If a file ever held active credentials, deleting the file does not replace rotating or revoking those credentials.

## 15. Safe Operational Principles

- Use `configs` for non-secret data and `secrets` for sensitive data.
- Grant configs and secrets only to services that actually require them.
- Prefer mounting secrets as files and reading from file paths in applications.
- Never place secrets in Dockerfile `ENV`, `ARG`, committed Compose YAML, or image layers.
- For local Compose, protect source files using host ACLs/permissions; never assume automatic encryption.
- Understand limitations on `uid`, `gid`, and `mode` when file-backed sources use bind mounts.
- Never share interpolated `docker compose config` output if it contains secrets.
- Use a secret manager or orchestrator secret distribution when centralized control, auditing, rotation, and multi-node delivery are needed.
- Version configs/secrets and coordinate consumer updates during rotation.
- Verify that the application actually reads the file and never prints secret contents to logs.

## 16. Conclusion

Compose `configs` and `secrets` provide a way to declare data at the project level and supply files to individual services. Configs suit non-sensitive settings; secrets are for passwords, tokens, and private keys. Applications must read the files at the declared targets, while Compose creates mounts according to the platform's implementation.

With local Compose, file-backed configs and secrets typically rely on host files and bind mounts. The `secrets` syntax standardizes service configuration but does not create an encrypted, cluster-distributed secret store like Docker Swarm. Protect source files, restrict access permissions, verify mount behavior, and adopt a dedicated secret manager or orchestrator when production demands distribution, auditing, rotation, and centralized security.
