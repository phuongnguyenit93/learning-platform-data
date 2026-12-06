# Comparing Secret Mechanisms Between Direct Containers and Compose

## Context and Objectives

Containerized applications commonly need sensitive information to connect to databases, authenticate with APIs, sign tokens, or access external services. This data can include passwords, access tokens, private keys, certificates, or credentials. Putting them directly into an image or Dockerfile allows values to persist in image layers, build metadata, command history, or registries longer than intended.

When running a container directly, operators typically pass environment variables or mount files from the host. With Docker Compose, secrets can be declared at the project level and granted only to services that need them. In Docker Swarm, secrets are separately managed resources supplied to services through Swarm's control plane. These mechanisms differ in storage, distribution, permissioning, and lifecycle.

An important distinction is that declaring secrets in Compose does not automatically provide the same protection level as a Swarm secret. When running `docker compose up` on a single host, file-sourced secrets are usually implemented as read-only bind mounts from the host into the container. Swarm secrets are managed by Swarm and distributed to tasks via a dedicated mechanism. Identify the exact deployment mode before evaluating data protection guarantees.

This lesson belongs to the **Runtime Configuration and Sensitive Information Management** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle.

After this lesson, learners can:

- Distinguish environment variables, bind-mounted secret files, Compose secrets, and Swarm secrets.
- Supply secrets to directly run containers using read-only file mounts.
- Understand the security limits of `-e` and `--env-file` options.
- Declare secrets in Compose and grant them only to services that need them.
- Distinguish `docker compose up` from service deployments on Docker Swarm.
- Use Docker Swarm secrets via `docker secret` and `docker service`.
- Recognize differences in secret mechanisms across Podman and Compose providers.
- Manage file permissions, UID/GID, mount paths, and secret read permissions.
- Design workflows for provisioning, rotating, revoking, and backing up secrets.
- Keep secrets out of images, source control, command history, and logs.

## What Is a Secret and What Must Be Protected?

A secret is data that an unauthorized person could use to access resources or impersonate an identity. Examples:

- Database passwords.
- API keys or OAuth client secrets.
- Registry or cloud service access tokens.
- TLS or SSH private keys.
- Certificates and client authentication data.
- Encryption keys used to protect application data.

A secret mechanism must address multiple stages:

1. **Storage source:** where is the secret held before the container runs?
2. **Provisioning:** only authorized workloads or services receive the secret.
3. **Inside the container:** does the application read the secret via a file or an environment variable?
4. **Access permissions:** which user is allowed to read the file or value?
5. **Observability and logging:** can the secret leak via inspect, process listings, logs, or crash dumps?
6. **Lifecycle:** how is the secret refreshed, rotated, revoked, and deleted?

No single secret-passing method fits every environment. Distinguish the capabilities of the container engine, Compose implementation, and orchestration platform in use.

## Ways to Pass Secrets When Running Containers Directly

### Passing via Environment Variables

You can pass a variable when creating a container:

    docker run -d \
      --name api \
      -e DB_PASSWORD="example-value" \
      my-api:1.0

Or use an environment file:

    docker run -d \
      --name api \
      --env-file ./app.env \
      my-api:1.0

This approach is simple and supported by many frameworks. The application can read `DB_PASSWORD` from the environment without changing its initialization logic.

However, environment variables are not a dedicated secret vault:

- Values can appear in container configuration returned by `docker inspect`.
- Processes can expose environments via `/proc` or diagnostic tools, depending on permissions and OS.
- Values can be written to logs if the application prints the entire environment.
- `app.env` remains a file containing secrets on the host; protect read permissions and do not commit to source control.
- Values can appear in shell history if typed directly on the command line.
- CI/CD tools can store commands or environment variables in logs if misconfigured.

`--env-file` makes managing multiple variables convenient, but does not encrypt the file and does not create a secret permission model. It is an environment-loading mechanism, not a secret manager.

If using environment variables, retrieve values from the platform's secret store, restrict who can inspect containers, avoid printing the environment, and set proper logging policies.

### Mounting a Secret File from the Host

Another approach is storing the secret in a host file and mounting the file into the container read-only:

    docker run -d \
      --name api \
      --mount type=bind,source=/srv/app-secrets/db_password,target=/run/secrets/db_password,readonly \
      my-api:1.0

The application reads contents from the path:

    /run/secrets/db_password

Advantages:

- Values do not need to appear in the process environment.
- Individual files can be granted per container.
- Host file permissions can restrict who can read them.
- `readonly` mounts prevent the application from overwriting the secret file through that mount.
- Secrets do not need to be packaged inside the image.

Limitations to understand:

- Source files still exist on the host and must be protected.
- Users with host administrative privileges or Docker daemon control can access the data.
- Bind mounts depend on host paths and how the host shares filesystems with Docker Desktop.
- Ensure the container process's UID/GID has read permission after accounting for user namespaces and mapping.
- If file contents are replaced by replacing the inode, observed change behavior may differ from overwriting the existing file; establish an appropriate restart/recreate or reload workflow.

Using `--mount` clearly expresses `source`, `target`, and read-only mode. `source` must exist and be the exact file to mount. Avoid mounting an entire directory containing multiple secrets when the container needs only one or two values.

### Checking Read Permissions Inside the Container

Suppose the application runs with UID 10001:

    docker run -d \
      --name api \
      --user 10001:10001 \
      --mount type=bind,source=/srv/app-secrets/db_password,target=/run/secrets/db_password,readonly \
      my-api:1.0

The source file needs owner, group, and mode allowing the corresponding UID/GID to read it. For instance, if the host file is readable only by its owner yet that owner ID does not map to UID 10001 inside the container, the application may receive `Permission denied`.

Verify:

    docker exec api id
    docker exec api ls -l /run/secrets
    docker exec api sh -c 'test -r /run/secrets/db_password'

Do not print secret contents to the terminal just to verify. Test read permissions using `test -r`, or let the application perform a test authentication operation without logging the secret.

### Limitations of Direct Containers with Docker

Docker Engine does not provide the same secret resource interface for standalone `docker run` commands as Docker Swarm provides for services. For directly run containers, common patterns are mounting host files or passing environment variables. To use Swarm secrets, the workload must be deployed as a Swarm service.

Do not confuse `RUN --mount=type=secret` in a BuildKit Dockerfile with runtime secrets. Build secrets exist only during a single build step to serve the build process; they are not automatically carried into containers after the image is created.

## Docker Compose Secrets

### Project-Level Secret Declarations

Compose lets you declare secrets at the top level and grant them to individual services. Example:

    services:
      api:
        image: my-api:1.0
        secrets:
          - db_password
        environment:
          DB_PASSWORD_FILE: /run/secrets/db_password

    secrets:
      db_password:
        file: ./secrets/db_password.txt

In the example, the secret is named `db_password`. Service `api` is granted this secret. By default convention, the secret file appears in the container at:

    /run/secrets/db_password

The `DB_PASSWORD_FILE` variable passes only the file path to the application. The application must support reading the corresponding secret file. Many official images follow the `*_FILE` variable convention, though this is an application/image convention rather than automatic behavior for all software.

Compose does not automatically grant every top-level secret to all services. Only services listing the secret under `secrets` receive that secret mount.

### File Sources in Local Compose

When running:

    docker compose up -d

with Docker Compose on a single host, file-declared secrets are usually implemented as read-only file mounts from the host into the container. This mechanism is convenient for organizing project-level configuration, yet the source file remains on the host.

Therefore, protect:

- Files inside the `secrets/` directory.
- Read permissions of the user running Docker Compose.
- Backups and synchronization of the secret directory.
- Access permissions for the repository and CI runners.
- Logs from Compose and the application.
- Workflows for replacing files and recreating/restarting services.

Local Compose secrets help declare secrets per service with standardized paths, but do not automatically encrypt source files on the host or provide Swarm's full distributed secret management features.

### Granting Secrets per Service

Suppose the API application needs the database password, while the web frontend does not:

    services:
      web:
        image: my-web:1.0
        ports:
          - "8080:80"

      api:
        image: my-api:1.0
        secrets:
          - db_password
        environment:
          DB_PASSWORD_FILE: /run/secrets/db_password

      database:
        image: postgres:16
        secrets:
          - db_password
        environment:
          POSTGRES_PASSWORD_FILE: /run/secrets/db_password

    secrets:
      db_password:
        file: ./secrets/db_password.txt

In this example, only `api` and `database` are granted the secret. `web` does not receive that file mount. Service-level declarations reduce the scope of workloads able to read credentials.

Verify that the database image genuinely supports `POSTGRES_PASSWORD_FILE`. If an image or application does not support it, use an appropriate entrypoint or configuration to read the file; declaring a secret alone does not make software read it.

### Setting Targets and Access Permissions

You can specify a target within a service:

    services:
      api:
        image: my-api:1.0
        secrets:
          - source: db_password
            target: database_password

    secrets:
      db_password:
        file: ./secrets/db_password.txt

The secret is mounted at the chosen target, defaulting under `/run/secrets/`. The exact path must align with application configuration.

The Compose Specification includes `uid`, `gid`, and `mode` attributes for secrets. However, with local Docker Compose when the source is a file, bind-mount implementation may prevent these attributes from applying as expected across all platforms. Verify the implementation and host source file permissions; do not rely solely on `mode` in YAML to guarantee access controls.

### Environment-Sourced Secrets

The Compose Specification also defines secret sources taken from environment variables in the Compose execution environment in supporting implementations:

    secrets:
      api_token:
        environment: API_TOKEN

    services:
      api:
        image: my-api:1.0
        secrets:
          - api_token

The secret is still provided to the service via the secret mount mechanism supported by the implementation. The source value still must be managed securely in the Compose process's environment. Never put literal tokens in YAML files or commit `.env` files containing real values.

Support for `environment` secret sources depends on the Compose version/provider. Confirm via documentation and actual configuration testing before using in pipelines.

## Local Docker Compose vs. Docker Swarm Secrets

This is the most critical distinction when comparing the two deployment approaches.

| Criterion | Local Docker Compose (`docker compose up`) | Docker Swarm Service Secret |
|---|---|---|
| Deployment target | Containers managed by Compose on an engine/host | Services and tasks in Swarm |
| Declaration | Top-level `secrets`; service selects secret | `docker secret create`; service references secret |
| File source | Usually bind-mounts a file from the host | Secret is loaded into Swarm manager |
| Distribution | Depends on host and file source | Swarm distributes to nodes running tasks via control plane |
| Storage | Source file remains on the host | Secret managed in Swarm; data in Raft log is encrypted |
| Inside container | Read-only secret file per Compose implementation | File under `/run/secrets` inside the task |
| Authorization scope | Services declaring the secret in Compose | Services configured to use the secret |
| Revocation/update | Replace file and update container per Compose workflow | Immutable secret object; create new secret and update service |
| Scope | Typically a single host/project | Multiple nodes in Swarm |

Docker Swarm secrets are designed for managing sensitive data for services. Secrets are encrypted in the Raft log and transmitted over Swarm's secure channel; on Linux, secrets are mounted into tasks in an in-memory filesystem. Still protect managers, nodes, backups, and control plane access because users with sufficient administrative privileges can still grant or read secrets.

Local Compose secrets share similar syntax, yet should not be assumed to offer the same encryption/storage guarantees. When using `docker compose up`, treat source files as sensitive data on the host and manage file permissions, backups, CI, and host security accordingly.

### Creating a Swarm Secret

Create a secret from a file:

    docker secret create db_password ./secrets/db_password.txt

Or read from standard input:

    printf '%s' "$DB_PASSWORD" | docker secret create db_password -

Secret names in Swarm must be unique within the cluster. Secret contents are managed by Swarm; a secret object cannot be edited in place after creation.

Check list and metadata:

    docker secret ls
    docker secret inspect db_password

Inspect displays metadata and does not return the secret value. This is intentional to prevent exposing contents via inspect commands.

### Granting Secrets to a Swarm Service

Example creating a service:

    docker service create \
      --name api \
      --secret db_password \
      my-api:1.0

By default, the secret is mounted at `/run/secrets/db_password`. You can customize target and permissions via service secret options:

    docker service create \
      --name api \
      --secret source=db_password,target=database_password,mode=0400 \
      my-api:1.0

The application reads the file at the specified target. File permissions must match the user running the process inside the container and the service configuration.

### Updating Secrets in Swarm

Swarm secrets are immutable. Do not edit the contents of an existing secret object. The typical rotation workflow is:

1. Create a new secret with a new name/version.
2. Update the service to reference the new secret.
3. Wait for new tasks to run and verify the application connects successfully.
4. Confirm old tasks no longer need the old secret.
5. Delete the old secret once no service references it and retention policies permit.

Example:

    docker secret create db_password_v2 ./secrets/db_password_v2.txt

    docker service update \
      --secret-rm db_password \
      --secret-add source=db_password_v2,target=db_password \
      api

The filename inside the container can remain stable as `db_password` even though the Swarm object name changed to `db_password_v2`. This lets the application keep the same path during secret rotation.

Do not delete the old secret before the service has switched over successfully. If a service still references the secret, the engine will reject the deletion or the rollout will not reach the desired state.

## Direct Comparison: Standalone Containers and Compose

### Same Application Reading Secrets from a File

A portable design across environments is having the application read secrets from a file. When running directly, mount the host file:

    docker run -d \
      --name api \
      --mount type=bind,source=/srv/app-secrets/db_password,target=/run/secrets/db_password,readonly \
      -e DB_PASSWORD_FILE=/run/secrets/db_password \
      my-api:1.0

When using local Compose:

    services:
      api:
        image: my-api:1.0
        secrets:
          - db_password
        environment:
          DB_PASSWORD_FILE: /run/secrets/db_password

    secrets:
      db_password:
        file: ./secrets/db_password

When using Swarm:

    docker service create \
      --name api \
      --secret source=db_password,target=db_password \
      -e DB_PASSWORD_FILE=/run/secrets/db_password \
      my-api:1.0

The application keeps the exact same path and file-reading logic. The difference lies in how the secret is created, stored, distributed, and permissioned at the deployment layer.

### Scenario Selection Table

| Scenario | Suitable Approach to Consider |
|---|---|
| A single test container on a developer machine | Bind-mount an individual file read-only; use dummy secrets for lab environments |
| Standalone container on a host with managed secret files | Bind-mount file read-only and enforce host permissions |
| Multiple services in a local Compose project | Compose secrets, declaring file sources and granting per service |
| Service deployment on Docker Swarm | Swarm secrets via `docker secret` and `docker service` |
| Secrets needed from a cloud secret manager | Use platform-supported integrations/agents or provisioning workflows |
| Credential rotation required | Create new version, update workload, verify, then revoke old version |

Do not use a `.env` file holding long-lived credentials and treat it as equivalent to a secret manager. `.env` suits local configuration and interpolation, yet the file still must be protected as sensitive data.

## Podman Secrets and Compose Providers

Podman has its own secret management commands:

    podman secret create db_password ./secrets/db_password.txt
    podman secret ls
    podman secret inspect db_password

Secrets can be granted to containers:

    podman run -d \
      --name api \
      --secret db_password \
      my-api:1.0

By default configuration, secrets are typically placed into the container as files at `/run/secrets/`. Podman supports options for target, UID/GID, mode, and mount type depending on version. Check `podman run --help` and documentation for your installed version before relying on a specific option.

Podman secrets have their own lifecycle and storage backend; do not assume the same at-rest protection guarantees as Swarm secrets. Check the driver, rootless/rootful storage, and how the operating system protects secret data.

The `podman compose` command wraps an external Compose provider such as `docker-compose` or `podman-compose`. Secret support and implementation behavior can depend on the provider, version, and backend. Verify the actual implementation instead of assuming every Compose secrets config behaves identically to Docker Compose.

## Access Permissions, Users, and Filesystem

### Running Non-Root

Applications should run with a non-privileged user whenever possible. Secret files must be readable by the application's UID/GID without expanding permissions to unrelated users.

Example Dockerfile:

    FROM alpine:3.20
    RUN addgroup -S -g 10001 app \
      && adduser -S -D -H -u 10001 -G app app
    USER 10001:10001
    CMD ["/app/server"]

If a secret mount has a mode readable only by `root`, a process running as UID 10001 may not be able to access it. Design ownership/mode to fit the engine and secret source, while avoiding broad permissions like `0644` on password files.

### Read-Only Mounts

When an application only needs to read a secret, mount it in read-only mode. This restricts the application from modifying secret contents via the mount, though it does not prevent the process from reading and transmitting contents externally if compromised.

Read-only does not replace authentication, network policies, or process privilege restrictions.

### Never Write Secrets to Logs

Common mistakes causing secret leaks:

- Printing the entire environment at startup.
- Logging request headers containing `Authorization`.
- Printing secret file contents on misconfiguration.
- Including secrets in exception messages.
- Writing secrets into crash dumps or diagnostic bundles.
- Passing secrets as process arguments when monitoring tools can read command lines.

Log the secret name, loaded status, or sanitized error codes; never log actual values.

## Do Not Put Runtime Secrets in Images

Do not write secrets in a Dockerfile:

    ENV DB_PASSWORD=real-password

Do not copy secret files into the image:

    COPY secrets/db_password /run/secrets/db_password

Do not pass secrets via ordinary build arguments:

    ARG DB_PASSWORD

These practices can leave secrets in image history, layers, build metadata, caches, or registries. Deleting a file in a later layer does not erase content stored in earlier layers.

If a build step needs credentials to fetch private dependencies, use a BuildKit secret mount:

    # syntax=docker/dockerfile:1
    RUN --mount=type=secret,id=npm_token \
        NPM_TOKEN="$(cat /run/secrets/npm_token)" npm ci

Build secrets are supplied only during the build step and do not automatically appear in the final image unless the Dockerfile explicitly writes them into output. This is a build-time mechanism; runtime secrets must be supplied separately when running containers.

## Lifecycle Management and Secret Rotation

### Creation and Distribution

A secret management workflow should:

1. Generate secrets using a random source or credential-issuing system.
2. Store them in a secret manager or protected vault.
3. Grant least privilege to people or pipelines needing to deploy.
4. Transmit secrets to hosts/engines over protected channels.
5. Grant them only to services that need them.
6. Verify the application reads the secret without printing contents to logs.

### Rotating Secrets for Direct Containers

With bind-mounted files, you can update the source file via an atomic replacement workflow or create a new versioned file and update the mount. However, the application may hold credentials in memory or connection pools. Replacing the file does not necessarily make the application reload the value automatically.

A safe workflow:

- Issue the new credential on the target system.
- Update the source file or switch the mount to the new file.
- Restart/recreate the container or signal the application to reload as supported.
- Confirm new connections succeed.
- Revoke the old credential once no clients are using it.

With environment variables, changing a value normally requires creating a new container with the new environment. Editing the `--env-file` on the host does not automatically update a running container's environment.

### Rotating Secrets in Compose

With file-backed Compose secrets, updating the source file does not guarantee every process inside the container will re-read the value automatically. Depending on how it is mounted, replacing the file or inode may not be seen by the container as expected. Use a service recreate/redeploy workflow and verify paths, file permissions, and application state.

You can version secret sources:

    secrets:
      db_password_v2:
        file: ./secrets/db_password_v2.txt

    services:
      api:
        image: my-api:1.0
        secrets:
          - db_password_v2
        environment:
          DB_PASSWORD_FILE: /run/secrets/db_password_v2

After a successful rollout, remove references to the old secret from configuration and retire the old file per policy.

### Deletion and Revocation

Deleting a file from a project directory does not automatically erase copies that were backed up, cached, synced, or saved in CI systems. Revoking the credential on the target system is essential to prevent old values from continuing to work.

For Swarm, create a new secret and update the service because secret objects are immutable. Delete the old secret only after confirming no service references it and the rollout is complete.

## Hands-On Lab: Same Application, Two Ways to Supply Secrets

The goal is running the same demo application that reads a password from a file, first via `docker run` with a bind mount, and then via Compose secrets. Use a dummy secret in the lab; never use production passwords.

### Step 1: Create a Dummy Secret File

Create the directory:

    mkdir -p secrets
    printf '%s' 'lab-only-password' > secrets/db_password.txt

Restrict file permissions on Linux:

    chmod 600 secrets/db_password.txt

The directory and file must be placed where the Docker daemon and command-running user have appropriate access. Never commit this file to Git. Add the `secrets/` folder to your project's `.gitignore`.

### Step 2: Prepare the File-Reading Application

The demo application needs to read the path in `DB_PASSWORD_FILE`. Pseudocode:

    secret_path = getenv("DB_PASSWORD_FILE")
    password = read_file(secret_path)
    connect_database(password)

Never log the `password` variable or file contents. If the application lacks `_FILE` support, configure code or an entrypoint to read the file and pass the value to the database client in memory.

### Step 3: Run Directly Using a Bind Mount

    docker run --rm \
      --name secret-direct \
      --mount type=bind,source="$PWD/secrets/db_password.txt",target=/run/secrets/db_password,readonly \
      -e DB_PASSWORD_FILE=/run/secrets/db_password \
      my-api:1.0

The application reads the secret from the mounted file. Check logs to confirm only that the file was read or connection succeeded; do not print the password.

If the process runs non-root and cannot read the file, check host file permissions, container UID/GID, and Docker Desktop/rootless mapping.

### Step 4: Declare Compose Secret

Create `compose.yaml`:

    services:
      api:
        image: my-api:1.0
        secrets:
          - db_password
        environment:
          DB_PASSWORD_FILE: /run/secrets/db_password

    secrets:
      db_password:
        file: ./secrets/db_password.txt

Run:

    docker compose config
    docker compose up -d
    docker compose ps
    docker compose logs api

The `config` command verifies the resolved Compose structure. Do not put secret values into YAML or command interpolation. Confirm the `api` service receives the secret and the application reads the right path.

### Step 5: Verify Mount Without Printing Secret

    docker compose exec api sh -c 'test -r /run/secrets/db_password'

You can inspect mount configuration via container metadata. Never run `cat /run/secrets/db_password` in shared logs or recorded terminals if the content is a real credential.

### Step 6: Test Service Permission Boundaries

Add a `web` service that does not declare `secrets`. Verify the `web` container does not have `/run/secrets/db_password`. This demonstrates that secrets are granted only to services that list them.

### Step 7: Clean Up the Lab

    docker compose down

Do not add `-v` if the project has volumes containing data you need to keep. Delete the dummy secret file when no longer needed:

    rm -f secrets/db_password.txt

Deleting a lab file does not replace real credential revocation workflows on target systems.

## Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `--env-file` is a secret manager | It is an environment-loading file; both file and values still must be protected |
| Environment variables are safer than files | Environments can leak via inspect, process diagnostics, or logs |
| Docker Compose secrets are always encrypted like Swarm secrets | Local Compose file sources are usually implemented via host bind mounts |
| Top-level secret declarations grant access to all services | Each service must explicitly list the secrets it needs |
| `EXPOSE` or `secrets` automatically makes the app read credentials | The application must read the exact path or configuration variable |
| Read-only secret mounts prevent the app from leaking secrets | Read-only only prevents writes via mount; the process can still read and transmit data |
| Editing a secret file on the host always updates running processes | Apps can hold values in memory; follow a reload/restart workflow |
| Deleting a secret file revokes the credential | Revoke or rotate the credential on the target system and check for copies |
| BuildKit secrets are runtime secrets | Build secrets exist only during build steps; runtime needs separate provisioning |
| Podman Compose always behaves like Docker Compose | Providers and backends can differ; check versions and implementation |

## Key Takeaways

When running containers directly, common ways to pass secrets are environment variables or bind-mounting host files. Environment variables are convenient, yet can leak through inspect, process diagnostics, and logs. Read-only mounted files let applications read secrets from a path without packaging values into images, though source files and host permissions must still be protected.

Docker Compose allows declaring secrets at the top level and granting them individually per service. With local `docker compose up`, file sources are typically mounted from the host into `/run/secrets`; Compose syntax does not automatically provide Docker Swarm's at-rest protection. Swarm secrets are managed via `docker secret`, granted to services, and distributed securely across the cluster; secret objects are immutable, so new versions must be created during rotation.

Using a consistent application interface that reads secrets from files makes switching between direct run, Compose, and Swarm easier. Manage UID/GID permissions, read-only mounts, logs, backups, rotation, and revocation at every layer. Keep runtime secrets out of Dockerfiles, image layers, source control, and command history; supply sensitive data only to services that need it and verify the application loaded the secret without revealing its contents.
