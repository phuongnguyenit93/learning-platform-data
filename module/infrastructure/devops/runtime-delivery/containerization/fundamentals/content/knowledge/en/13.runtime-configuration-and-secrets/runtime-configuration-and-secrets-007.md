# Supplying Secrets at Runtime via Mounted Files with Least-Privilege Access

In the **Runtime Configuration and Sensitive Information Management** chapter, this lesson explains how to provide secrets to containers at runtime using files mounted into the container filesystem. The application reads the secret from a defined path, while the operator controls which container receives the file, where the file appears, which process has read permission, and how the secret is rotated.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle. Managing secrets via mounted files separates sensitive data from images and public configuration while restricting access scope under the principle of least privilege.

## Learning Objectives

After this lesson, learners can:

- Distinguish secrets from ordinary runtime configuration.
- Explain why secrets should be supplied at runtime rather than packaged into images.
- Mount a secret file into the right container at the right path.
- Restrict read permissions using owner, group, mode, and process identity.
- Use Docker Compose secrets, Docker Swarm secrets, or Podman secrets as supported by the environment.
- Distinguish runtime secret mounts from BuildKit build secrets.
- Verify that an application reads a secret from a file without printing its value to logs.
- Establish workflows to provision, rotate, revoke, and audit secrets.
- Recognize the security limits of bind mounts and risks from hosts, daemons, or privileged processes.

## 1. What Is a Secret and Why Supply It at Runtime?

A secret is sensitive data that an application needs to authenticate or protect an operation. Examples:

- Database connection passwords.
- API tokens for calling external services.
- Private keys or client certificates.
- Credentials for accessing a message broker.
- Access tokens for package registries or object storage.
- Encryption keys used by an application feature.

Secrets differ from ordinary configuration in sensitivity. Values such as ports, log levels, or service names can typically be stored in deployment configuration. Passwords, tokens, and private keys require tighter control because anyone obtaining them can impersonate an identity or access data.

An unsafe way to supply secrets is writing them directly in a Dockerfile:

~~~dockerfile
ENV DB_PASSWORD=example-password
~~~

This value can become part of the image's metadata and be inherited by containers. Similarly, passing secrets via build arguments, command lines, labels, or committed configuration files can expose values through history, inspect, logs, or source control systems.

Supplying secrets at runtime allows using the same image across multiple environments. Each environment attaches its appropriate secret to the container at deployment time:

~~~text
Immutable image
    |
    +-- test environment       --> test secret
    |
    +-- staging environment    --> staging secret
    |
    +-- production environment --> production secret
~~~

As a result, the image does not need to contain passwords for each environment. Changing secrets can also be performed through deployment workflows without rebuilding the image.

## 2. The Mounted Secret File Model

The runtime or orchestration platform supplies a file inside the container's filesystem. The application reads the file at a fixed path, such as `/run/secrets/db_password`.

~~~mermaid
flowchart LR
    A["Secret manager or protected source file"] --> B["Runtime / orchestrator"]
    B --> C["Mount read-only into container A"]
    B -. "Not granted" .-> D["Container B"]
    C --> E["Application reads /run/secrets/db_password"]
    E --> F["Connect to database"]
~~~

Security decisions to define upfront:

1. **Secret source:** does the secret come from a secret manager, an orchestrator secret object, or a protected host file?
2. **Grant scope:** which container or service genuinely needs the secret?
3. **Target path:** which file path does the application read the secret from?
4. **Access permissions:** which UID, GID, and mode allow the required process to read it?
5. **Write permission:** does the container need to modify the secret? Normally the answer is no.
6. **Lifecycle:** who creates, updates, rotates, and revokes the secret?
7. **Verification:** how do you confirm the secret is mounted properly without printing its contents?

Mounting a single file usually limits scope better than mounting an entire directory containing multiple credentials. If a container needs only the database password, grant only that password file; do not mount the host's entire secret directory.

## 3. Principle of Least Privilege for Secret Files

The principle of least privilege requires every component to receive only the permissions and data necessary to perform its task.

For secret files, apply these principles:

- Mount the secret only into the container/service that needs it.
- Mount at a specific, stable, controllable path.
- Use read-only mode so processes inside the container cannot modify the secret source.
- Choose UID/GID and file mode sufficient for the application to read, without granting broad access to all users.
- Run the application as a non-privileged user if the image and application support it.
- Do not mount an entire directory of multiple secrets when only one file is needed.
- Do not place secrets in environment variables, command arguments, labels, image layers, or logs.
- Restrict access to source files on the host and administrative permissions on the Docker/Podman daemon.
- Revoke secrets when the workload no longer needs them or when credentials are compromised.

Examples of common permission modes on Linux:

| Mode | Meaning | Notes |
|---|---|---|
| `0400` | Owner can read | Strict choice when owner is the application UID |
| `0440` | Owner and group can read | Useful when the process belongs to a dedicated group |
| `0444` | All users can read | Usually broader than necessary |
| `0600` | Owner can read and write | Source file may need write access for management, but container mount should be read-only |
| `0644` | Owner writes, all users read | Unsuitable for secrets that must remain confidential |

Mode is not the only protection layer. Consider owner, group, parent directory permissions, user namespaces, rootless mode, SELinux/AppArmor, and host administrative privileges.

## 4. Preparing a Secure Source File on a Linux Host

With direct bind mounts, the source file must exist on the host before creating the container. Place the file outside the source repository and build context directory, in a location with restricted access permissions.

Example creating a dedicated directory:

~~~bash
sudo install -d -o root -g app-secrets -m 0750 /srv/app-secrets
~~~

Suppose the application runs inside the container as UID 10001 and GID 10001. You can set appropriate owner/group according to host and runtime user mapping:

~~~bash
sudo install -o 10001 -g 10001 -m 0400 \
  /secure/input/db_password \
  /srv/app-secrets/db_password
~~~

The `install` command creates a copy with the specified owner, group, and mode. The path `/secure/input/db_password` is only an example; the real source must come from a secret manager or an organization-approved credential provisioning workflow.

If UIDs inside the container are mapped via user namespaces or a rootless runtime, the UID visible on the host may differ from the UID inside the container. Check the actual mapping before choosing the owner. Do not assume container UID 10001 is always host UID 10001.

Verify metadata without printing secret contents:

~~~bash
sudo stat -c '%A %a %U:%G %n' /srv/app-secrets/db_password
~~~

Expected output shows a tight mode such as `400` and the configured owner/group. Also, parent directories need execute/search permissions so the runtime can traverse the path. Do not grant broad read permissions on parent directories just to work around mount errors.

Do not use `cat`, `echo`, or commands that print secret values to terminals, CI logs, or shared output. If file verification is needed, inspect only metadata, size, or checksums under an approved workflow; checksums should also be treated as potentially sensitive information if the secret has low entropy.

## 5. Mounting Secrets with Docker Bind Mounts at Runtime

Docker can bind-mount a single file from the host into the container. Use `--mount` with the `readonly` option so the container only has read access:

~~~bash
docker run -d \
  --name orders-api \
  --user 10001:10001 \
  --mount type=bind,source=/srv/app-secrets/db_password,target=/run/secrets/db_password,readonly \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  orders-api:2.4.1
~~~

Explanation:

- `--user 10001:10001`: runs the container process with the chosen UID/GID.
- `type=bind`: uses a source file on the host.
- `source`: path to the source file on the host.
- `target`: file path the application reads inside the container.
- `readonly`: prevents the container from writing to the source via the mount.
- `--read-only`: sets the container's root filesystem to read-only.
- `--tmpfs /tmp`: provides a writable temporary area if the application needs it.

This example applies to Docker Engine on Linux. With Docker Desktop, remote daemons, or Windows/macOS environments, `source` paths are interpreted in the daemon's environment and the platform's filesystem-sharing mechanism. Verify that the daemon can access the exact source file.

Docker `--mount` requires `source` to exist; if `source` is wrong or inaccessible, container creation can fail. Using absolute paths avoids dependence on the working directory.

### Why Mount Individual Files?

If you mount all of `/srv/app-secrets` to `/run/secrets`, the container can see every file in that directory. Mounting `db_password` individually reduces the scope of supplied data. If the application also needs an API token, supply a separate mount with matching permissions.

### What Does a Read-Only Mount Protect Against?

A read-only mount prevents processes inside the container from writing or altering content through that mount. It does not prevent a process allowed to read the secret from copying the value into memory, sending it over the network, or writing it to logs. Read permissions and application behavior remain vital parts of the protection model.

## 6. Ensuring UID, GID, and Mode Match the Process

A mount can succeed while the application still receives `Permission denied`. The usual cause is that the user running inside the container lacks permission to read the file.

Example:

- File has owner UID 10001, mode `0400`.
- Application runs as UID 10002.
- No matching group permission exists.

In this situation, the application cannot read the file. Do not immediately fix it by changing the mode to `0444`. Verify the actual user and choose one of these options:

1. Set the owner to the process's UID.
2. Assign a dedicated group and set mode `0440`.
3. Use a secret mount mechanism that allows specifying UID/GID/mode.
4. Adjust user mapping to match rootless/user namespaces.

Check the container's user:

~~~bash
docker inspect --format '{{.Config.User}}' orders-api
docker exec orders-api id
~~~

Check mount permissions from inside the container without printing the secret:

~~~bash
docker exec orders-api stat -c '%A %a %u:%g %n' /run/secrets/db_password
docker exec orders-api test -r /run/secrets/db_password
~~~

`test -r` returns exit code `0` if the current user can read the file. Do not use `cat` to verify, as it exposes the value in terminals or logs.

If SELinux is enabled, bind mounts may be denied even when Unix modes look right. Check audit logs and SELinux labels; use only relabel options compliant with host policy. Do not disable SELinux as a default fix.

## 7. How Does the Application Read Secrets from Files?

A runtime mount only places the file into the filesystem. The application must know the path and actively read its contents.

Some images and applications support a `_FILE` environment variable convention, such as `DB_PASSWORD_FILE=/run/secrets/db_password`. This is a convention implemented by the application or entrypoint, not automatic Docker behavior. Check image documentation or startup code.

Example shell entrypoint checking the file and passing its path to the process:

~~~sh
#!/bin/sh
set -eu

secret_file=/run/secrets/db_password

if [ ! -r "$secret_file" ]; then
  echo "Required database secret file is unavailable or unreadable" >&2
  exit 1
fi

exec /app/orders-api --password-file "$secret_file"
~~~

This example requires the application to support the `--password-file` option. The application receives the path and opens the file itself, rather than the entrypoint reading the secret and putting its value into command arguments or the environment.

Common configuration pattern:

~~~text
DB_PASSWORD_FILE=/run/secrets/db_password
~~~

The application opens the file, reads contents into needed memory, closes the file, and never writes the value to logs. If a database library accepts passwords only as strings, the application may have to hold the string in memory; minimize its lifetime and avoid unnecessary copies.

Conceptual Java example:

~~~java
Path secretPath = Path.of("/run/secrets/db_password");
String databasePassword = Files.readString(secretPath).stripTrailing();

DataSource dataSource = createDataSource(databasePassword);
~~~

Example code must be integrated with the application's configuration and error-handling mechanisms. Never log `databasePassword`, never include it in exception messages, and never save it into temporary files.

### Handling Trailing Newlines

Secret files are often created by tools that may append a trailing newline. The application must know whether the credential format permits trailing newlines. Do not blindly trim all whitespace if passwords can legitimately contain spaces. Standardize the format during secret creation and handle exactly one trailing newline if the workflow requires it.

## 8. Supplying Secrets with Docker Compose Secrets

Docker Compose supports declaring secrets at the project level and granting them only to services that need them.

Example:

~~~yaml
services:
  orders-api:
    image: orders-api:2.4.1
    user: "10001:10001"
    secrets:
      - db_password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password

secrets:
  db_password:
    file: /srv/app-secrets/db_password
~~~

By default, Compose mounts granted secrets into the service at `/run/secrets/<secret_name>`, unless a different `target` is declared. The `orders-api` service receives `db_password`; other services not declaring this secret do not receive that mount from Compose.

Long syntax can be used:

~~~yaml
services:
  orders-api:
    image: orders-api:2.4.1
    secrets:
      - source: db_password
        target: db_password
        mode: 0400

secrets:
  db_password:
    file: /srv/app-secrets/db_password
~~~

Note an implementation difference: for file-sourced secrets in local Compose, Compose usually implements them via bind mounts. The `uid`, `gid`, and `mode` attributes of long syntax are not applied like an independent secret object in all cases; Compose documentation notes this limitation for file-backed secrets. Therefore, set proper owner/mode on the host source file and inspect actual permissions inside the container. Do not rely solely on `mode: 0400` in YAML to conclude permissions were applied.

Run Compose:

~~~bash
docker compose up -d
docker compose ps
docker compose exec orders-api test -r /run/secrets/db_password
~~~

Do not use debug output that might expand variables containing secrets if your configuration file accidentally places secrets directly in the environment. With file-backed secrets, Compose needs to read the source file and bind-mount it; the permissions of the user running the Docker daemon and host filesystem permissions still matter.

### Separating Configuration from Secret Values

The Compose file should describe only the secret name and protected source path. Never write real values in YAML:

~~~yaml
secrets:
  db_password:
    file: /srv/app-secrets/production-password
~~~

The example path above must be protected from commits and exist only in the deployment environment. `.gitignore` helps prevent accidental commits but does not replace filesystem permissions, secret managers, or provisioning workflows.

## 9. Docker Swarm Secrets

Docker Swarm has secret objects managed by Swarm and granted only to declared services. This is Swarm's built-in runtime secrets mechanism, distinct from manual file bind mounts in standalone Docker.

Create a secret:

~~~bash
docker secret create db_password /srv/app-secrets/db_password
~~~

List secrets:

~~~bash
docker secret ls
~~~

Inspecting metadata does not display secret contents:

~~~bash
docker secret inspect db_password
~~~

Grant a secret to a service with target, UID, GID, and mode:

~~~bash
docker service create \
  --name orders-api \
  --secret source=db_password,target=db_password,uid=10001,gid=10001,mode=0400 \
  orders-api:2.4.1
~~~

Inside the task's container, the secret appears as a file at `/run/secrets/db_password` per the selected target. The secret is granted only to the declared service. Swarm manages distributing secrets to nodes running tasks; secrets are protected in transit and stored in Swarm's managed state using the platform's encryption mechanism. Inside the container, secrets are supplied via an in-memory filesystem instead of being baked into image layers.

Management operations:

~~~bash
docker service inspect orders-api
docker service update --secret-add db_password orders-api
docker service update --secret-rm db_password orders-api
docker secret rm db_password
~~~

You cannot remove a secret currently used by a service until the service no longer references it. When rotating, typically create a new secret with a new name/version, update the service, verify the rollout, and only then remove the old secret.

Swarm secrets apply when workloads are deployed as Swarm services. You cannot run `docker secret create` and expect to mount that secret into a standalone container with `docker run`; you need the service model or another bind mount/secret manager mechanism.

## 10. Supplying Secrets with Podman Secrets

Podman has a secret management mechanism for containers. Create a secret object from a source file:

~~~bash
podman secret create db_password /srv/app-secrets/db_password
~~~

List metadata:

~~~bash
podman secret ls
podman secret inspect db_password
~~~

Run a container and mount the secret:

~~~bash
podman run -d \
  --name orders-api \
  --user 10001:10001 \
  --secret db_password,type=mount,target=/run/secrets/db_password,uid=10001,gid=10001,mode=0400 \
  orders-api:2.4.1
~~~

Detailed syntax and options can vary by Podman version. Check `podman run --help` and documentation for your exact version before putting them into pipelines. Some configurations may default the target to `/run/secrets/<name>` if unspecified.

Podman supports both rootful and rootless modes. With rootless, account for user namespaces and how the runtime maps UID/GID. Do not assume host permissions and permissions visible inside the container are identical. Additionally, protection of secret data in Podman's storage depends on version and backend; do not infer that every Podman configuration shares the same encryption model as Docker Swarm or a dedicated secret manager.

After creating a new secret object, verify the mount with metadata and a read test:

~~~bash
podman exec orders-api id
podman exec orders-api stat -c '%A %a %u:%g %n' /run/secrets/db_password
podman exec orders-api test -r /run/secrets/db_password
~~~

## 11. Runtime Secret Mounts Differ from BuildKit Build Secrets

Build secrets and runtime secrets serve two different stages.

| Mechanism | Timing | Purpose | Lifecycle |
|---|---|---|---|
| BuildKit `RUN --mount=type=secret` | During image build | Lets a build step access credentials, e.g., downloading private dependencies | Exists only during the build step per mount mechanism |
| Runtime secret file mount | While container runs | Lets the application access passwords/tokens/certificates | Exists per container/service configuration |
| Environment variables | While container runs | Application configuration; suitable for non-sensitive values | Placed into the process environment |
| Secret manager integration | At deploy or runtime | Centralized issuance, rotation, and secret control | Follows secret manager and runtime policies |

BuildKit example:

~~~dockerfile
# syntax=docker/dockerfile:1.7
RUN --mount=type=secret,id=package_token \
    ./download-private-dependencies.sh
~~~

Build command:

~~~bash
docker buildx build \
  --secret id=package_token,src=/secure/package-token \
  -t orders-api:2.4.1 \
  .
~~~

This secret serves the build step. It does not automatically appear inside containers running from the image. If the runtime application needs a database password, supply a separate runtime secret via Compose, Swarm, Podman, or bind mount.

## 12. Why Not Pass Secrets via Environment Variables or Command Line?

Environment variables are convenient but can leak via `docker inspect`, process monitoring tools, crash dumps, debug endpoints, or logs if the application prints the entire environment. Visibility depends on user permissions and platform, but this is not the best default channel for high-value secrets.

Command lines carry risks as well:

~~~bash
docker run orders-api:2.4.1 --db-password "actual-secret"
~~~

Values can appear in shell history, process listings, audit logs, or telemetry. Do not pass secrets directly via command arguments.

A better approach is passing a file path:

~~~bash
docker run \
  --mount type=bind,source=/srv/app-secrets/db_password,target=/run/secrets/db_password,readonly \
  orders-api:2.4.1
~~~

The application knows the fixed path and reads it when needed. Do not automatically convert file contents into environment variables if the application can read the file directly.

Mounted files do not make secrets completely un-leakable. Processes with read permission can still copy or send contents out. Control application behavior, container access, logging, network egress, and host administrative privileges.

## 13. Security Limits and Trust Boundaries

Read-only mounts and tight modes reduce accidental modification or unauthorized reads, but do not protect secrets from every actor.

Limits to understand:

- Anyone with `root` on the host or Docker daemon administrative privileges can generally access mounted data or control containers.
- A `root` process inside the container can read secrets if the mount permits it and no additional controls block access.
- Other processes inside the same container can read the secret if they run as the same user or have matching permissions.
- Secrets can be written by the application to logs, temporary files, crash dumps, or sent to unintended endpoints.
- Host file bind mounts depend on filesystem permissions, SELinux labels, user namespaces, and daemon context.
- Read-only blocks writes via the mount; it does not block reading or copying data.
- Privileged containers or containers with overly broad capabilities can weaken isolation boundaries.

Therefore, protecting secrets requires multiple layers:

1. Restrict which identities can create, read, and update secrets.
2. Grant separate secrets per service and environment.
3. Mount read-only, at the exact target, with proper owner/mode.
4. Run containers as non-privileged users with restricted capabilities.
5. Use a read-only root filesystem if the application supports it.
6. Restrict logging, debugging, and crash dumps.
7. Restrict network egress and access to sensitive services.
8. Protect hosts, daemons, secret managers, and pipelines.

## 14. Secret Rotation

Secrets often have expiration dates or must be replaced when staff leave, tokens are suspected of exposure, or policies require periodic rotation. Rotation requires coordination between the credential issuer, runtime mount, and application.

A general workflow:

~~~mermaid
flowchart TD
    A["Create new credential on target system"] --> B["Store new secret version"]
    B --> C["Grant new secret to workload"]
    C --> D["Rollout / restart or reload application"]
    D --> E["Verify authentication with new credential"]
    E --> F{"Operating stably?"}
    F -->|No| G["Keep old credential and investigate"]
    F -->|Yes| H["Revoke old credential"]
    H --> I["Remove old secret version"]
~~~

### With Host File Bind Mounts

You can update the source file through a protected workflow, then recreate the container or use an application-supported reload mechanism. Do not assume overwriting a file always causes every running process to read the new version. On Linux, replacing a file via atomic rename can leave an existing file bind mount pointing to the old inode; thus, recreating the container after changing the source is usually clearer unless a verified reload mechanism exists.

### With Docker Swarm

Swarm secret objects are typically managed as immutable artifacts. Create a new secret with a new name/version, update the service to mount the new secret, wait for the rollout to stabilize, verify the application, and then remove the old secret reference and delete the old object once unused.

### With Podman

Create a new secret object and recreate the container or service with the new configuration. Verify the new container reads the right secret, then delete the old object when no workload references it. Lifecycle details depend on version and deployment setup.

### Avoiding Service Disruption

If the target system supports two simultaneous credentials, you can issue the new credential, deploy the application using the new credential, confirm success, and then revoke the old credential. If only one credential is allowed at a time, coordinate a maintenance window or controlled cutover mechanism.

## 15. Secret Auditing and Operations

A secret management workflow should answer:

- Who created the secret?
- Who is authorized to read or grant the secret to workloads?
- Which services/containers currently have the secret mounted?
- Which environment does the secret belong to?
- When was the secret created or rotated?
- Has the credential on the target system been revoked?
- Do old workloads still hold mounts or copies in memory/temp files?

Store non-sensitive metadata such as secret ID, owner, purpose, environment, version, creation date, and expiration date. Never store secret values in tickets, logs, or operational docs.

Audit logs should record creation, updates, grants, usage, or revocation per platform capabilities. Never log secret contents. For compliance-bound systems, integrate the runtime with a dedicated secret manager for centralized identity, rotation, auditing, and policy management.

## 16. Troubleshooting Common Errors

### Container Cannot Find the Secret File

Check the target path, source path, and whether the service declared the secret:

~~~bash
docker inspect orders-api
docker exec orders-api ls -l /run/secrets
~~~

With Compose, check that the service declares `secrets` and the top-level secret has a valid source. With Swarm, check the service spec and secret attachment. With Podman, check the `--secret` option.

### Permission Denied When the Application Reads the File

Check the process UID/GID and file owner/mode:

~~~bash
docker exec orders-api id
docker exec orders-api stat -c '%A %a %u:%g %n' /run/secrets/db_password
docker exec orders-api test -r /run/secrets/db_password
~~~

Check host parent directories, user namespaces, SELinux labels, and rootless mappings as well. Avoid switching mode to `0444` before identifying the root cause.

### Application Reads the File but Authentication Fails

Check secret format, trailing newlines, encoding, secret version, and whether the credential is still valid on the target system. Do not print passwords to logs to compare. Use version metadata or safe authentication tests.

### New Secret Is Not Picked Up by the Application

The container may still hold the old mount or the process may have cached the old secret in memory. Determine the application's reload mechanism. If reload is not supported, recreate/roll out the container after updating the mount.

### Bind Mount Works on One Host but Fails on Another

Check daemon context, source paths on the host running the daemon, Docker Desktop file sharing, SELinux, user namespaces, and filesystem permissions. A path visible from a client terminal is not necessarily accessible by the daemon.

### Secret Accidentally Appears in Logs

Stop logging the value, restrict log access permissions, scope the exposure, and rotate the credential. Delete logs per retention and incident response procedures; deleting logs does not replace revoking the secret.

### Cannot Delete a Secret Object

With Swarm or secret-managing runtimes, the object may still be referenced by a service/container. Update the workload to remove the secret first, confirm rollout, and then delete the object.

## 17. Example Deployment Following Least Privilege

Suppose service `orders-api` needs to read a database password. A deployment design might include:

- Image `orders-api:2.4.1` contains no credentials.
- Process runs with UID/GID `10001:10001`.
- Source file sits outside the repository at `/srv/app-secrets/db_password`.
- Source file is readable only by the required UID/GID.
- Runtime mounts only that file at `/run/secrets/db_password`.
- Mount is read-only.
- Container root filesystem is read-only if supported by the application.
- Application reads the file and does not log its content.
- Only service `orders-api` receives the secret.
- Rotation is performed via new versions and verified rollouts.

Standalone Docker example on Linux:

~~~bash
docker run -d \
  --name orders-api \
  --user 10001:10001 \
  --read-only \
  --mount type=bind,source=/srv/app-secrets/db_password,target=/run/secrets/db_password,readonly \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  -e DB_PASSWORD_FILE=/run/secrets/db_password \
  orders-api:2.4.1
~~~

In this example, `DB_PASSWORD_FILE` holds only the path, not the password value. The application must support reading this path variable. Otherwise, configure the entrypoint or application to read the path directly.

After running, verify metadata and read permissions:

~~~bash
docker exec orders-api id
docker exec orders-api stat -c '%A %a %u:%g %n' /run/secrets/db_password
docker exec orders-api test -r /run/secrets/db_password
docker logs --tail 50 orders-api
~~~

Do not run commands that print the file contents. Check logs to ensure the application does not record credentials or sensitive configuration.

## 18. Pre-Deployment Checklist

- [ ] Image contains no secrets in Dockerfile, layers, labels, or metadata.
- [ ] Secrets are supplied at runtime from a protected source.
- [ ] Only containers/services that need the secret receive it.
- [ ] Each secret is mounted at a specific target.
- [ ] Mount is read-only if the application does not need write access.
- [ ] UID/GID and mode allow the exact process to read.
- [ ] Host parent directories do not have overly broad permissions.
- [ ] User namespaces, rootless mapping, and SELinux are accounted for.
- [ ] Secrets are not passed via command line or logs.
- [ ] Application reads the file directly if possible.
- [ ] Rotation, rollout, and old-credential revocation procedures exist.
- [ ] Metadata/auditing is present without storing secret values.
- [ ] Hosts, daemons, CI identities, and secret managers are protected.
- [ ] Read permissions have been verified without printing secret contents.

## Common Misconceptions

### Read-Only Mount Means the Secret Cannot Be Leaked

Read-only only blocks writes through the mount. A process with read permissions can still copy, log, or transmit data externally.

### Secret Files Are Automatically Used by the Application

The runtime only mounts the file. The application or entrypoint must read the right path and process its contents.

### Just Running chmod 0400 Lets Any Container Read It

Mode `0400` grants read access only to the owner. UID/GID, user namespaces, rootless mapping, and parent directory permissions determine whether the process can access it.

### Docker Compose Secrets Always Have the Same File Permissions as Swarm Secrets

Local file-backed Compose secrets are usually implemented via bind mounts; some UID/GID/mode attributes are not applied like Swarm secret objects. Check permissions on the source file and inside the container.

### Docker Swarm Secrets Work Directly with docker run

Swarm secrets are granted to Swarm services. Standalone containers require other suitable mechanisms such as bind mounts, Compose, or secret manager integration.

### BuildKit Secrets Are Runtime Secrets

BuildKit secrets serve only build steps. Applications running from the image need separate runtime secrets.

### Changing the Source File Always Updates the Application Immediately

The application may have already loaded the secret into memory, and replacing a file via atomic rename may not update the inode currently bind-mounted. Use a reload or container recreate workflow.

### Secrets in a Private Registry or Private Image Are Already Safe

Registry access control does not replace secret management. Keep runtime credentials out of images; restrict mount permissions and protect hosts/runtimes.

## Self-Check

1. Why should secrets be supplied at runtime instead of packaged in a Docker image?
2. What does a read-only bind mount protect against, and what does it not protect against?
3. Why is mounting an individual secret file usually better than mounting an entire directory?
4. How do UID, GID, mode, and parent directory permissions affect reading secrets?
5. How do file-backed Docker Compose secrets differ from Swarm secrets?
6. Why does `mode: 0400` in Compose not always alter permissions of the source file?
7. How does Docker Swarm grant secrets to services, and why can they not be used directly with `docker run`?
8. What must be considered regarding UID/GID mapping in rootless Podman?
9. How do runtime secret mounts differ from BuildKit build secrets?
10. Why is having the application read a file directly usually better than converting secrets into environment variables?
11. Describe a rotation workflow so workloads transition to new credentials while keeping rollback under control.
12. Design a least-privilege approach for supplying a database password to a service and explain how to verify it without printing the secret.

By granting the right secret only to the right workload, mounting it at a specific path with minimum read permissions, and maintaining a clear rotation workflow, learners can decouple credentials from images and reduce the risk of exposing sensitive data across the container lifecycle.
