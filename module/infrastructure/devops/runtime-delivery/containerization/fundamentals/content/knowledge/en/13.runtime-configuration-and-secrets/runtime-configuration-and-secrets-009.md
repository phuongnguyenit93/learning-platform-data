# Rotating or Replacing Secrets and Knowing When to Recreate Containers

Secrets such as database passwords, API tokens, private keys, and certificates can expire, become compromised, or require replacement under security policies. When rotating a secret, updating the source file does not automatically make the containerized application use the new value. The outcome depends on how the secret is supplied to the container, when the application reads the secret, and whether the platform supports live updates.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study images, runtimes, configuration, and the container lifecycle. This lesson explains how to rotate secrets safely, distinguishes restarting from recreating, identifies when applications can reload without creating a new container, and shows how to verify the rotation process.

## 1. Distinguishing Secrets, Configuration, and Images

An image contains the application along with its runtime and dependencies. When creating a container, Docker attaches runtime configuration—such as environment variables, mounts, networks, and user settings—to the container configuration. Secrets are sensitive data supplied to the application through one of these mechanisms:

- Environment variables.
- Bind-mounted or volume-mounted files.
- Docker secrets in Swarm.
- Secret managers or external platforms provisioning dynamic files/credentials.

Secrets should never be packaged into images or written into Dockerfiles. One image can be used across multiple environments; each environment supplies its own secrets at deployment time.

| Secret Delivery Mechanism | Where the App Reads It | What to Do When Value Changes |
|---|---|---|
| Environment variable at container creation | Process environment | Create a new container to receive the new value; restarting the old container keeps the old environment |
| File via bind mount | File path inside container | Depends on mount behavior and application re-reading; may require reload, restart, or recreate |
| File via Docker Compose secret (file source) | Typically under `/run/secrets/<name>` | Update source file and recreate container to guarantee new container receives updated mount/content |
| Docker Swarm secret | File in `/run/secrets/` | Create a new secret object and update the service; Swarm replaces tasks/containers |
| Secret agent/volume driver | Path provided by agent/driver | Follow platform refresh and reload mechanisms; verify new file reached the container |

The key point is that **replacing the secret source**, **delivering the new secret into the container**, and **having the application use the new secret** are three separate steps. Verify all three.

## 2. How Restart Differs from Recreate

Restarting stops and starts the exact same container again. Recreating removes or replaces the old container and creates a new container from the image and current configuration.

~~~mermaid
flowchart TD
    A[Replace secret at source] --> B{Secret delivery mechanism}
    B -->|Environment variable| C[Container config retains old value]
    C --> D[Recreate container]
    B -->|File mount updated| E[Check file inside container]
    E --> F{Can app reload on its own?}
    F -->|Yes| G[Trigger reload and verify]
    F -->|No| H[Restart or recreate per mount/config]
    B -->|Swarm secret| I[Create new secret object]
    I --> J[Update service]
    J --> K[Swarm replaces tasks/containers]
~~~

### 2.1. Restart

~~~bash
docker restart payments-api
~~~

This command restarts an existing container. It preserves the configuration recorded when the container was created, including environment variables, command, image reference, and mount definitions. If the container was created with `DB_PASSWORD=old-value`, editing the `env_file` on the host and running `docker restart` does not make Docker re-read that file.

Restarting can be useful when:

- The application reads secrets from a file that has been updated through a mount reflecting the new contents.
- The application reads configuration only at startup and needs a restart to load the new file.
- The process needs to restart after a dependency state change.

However, restarting does not alter environment configuration or mount definitions stored on the container.

### 2.2. Recreate

Creating a new container causes Docker to apply updated runtime configuration. With the Docker CLI, you can stop and remove the old container, then recreate it using updated run commands or deployment scripts:

~~~bash
docker stop payments-api
docker rm payments-api
docker run -d --name payments-api \
  --env-file ./config/production.env \
  --mount type=bind,src=/opt/payments/secrets,dst=/run/secrets,readonly \
  registry.example.com/team/payments-api:2.4.0
~~~

This example illustrates recreating a container; preserve all network, port, volume, resource limit, restart policy, and user options required by the actual workload. If the old container mounted a named volume, removing the container does not automatically remove the named volume. Do not use `docker rm -v` unless you have confirmed volume data can be deleted.

With Compose, the usual command is:

~~~bash
docker compose up -d --force-recreate payments-api
~~~

Compose recreates the service container according to the current configuration. Running only `docker compose restart payments-api` restarts the container while keeping environment variables resolved from when it was previously created.

## 3. Environment Variables Do Not Change Automatically in Running Containers

Environment variables are passed to the process when the container is created. Example:

~~~bash
docker run -d --name api \
  -e DB_USER=payments \
  -e DB_PASSWORD=old-value \
  example/api:1.0
~~~

Changing `DB_PASSWORD` in a config file or external terminal does not update the running process. Running `docker exec api sh` opens a child process; exporting variables inside that shell does not change the environment of PID 1 or the running application process.

Docker does not provide a `docker update` command to alter environment variables of an existing container. You must create a new container with the new values:

~~~bash
docker stop api
docker rm api
docker run -d --name api \
  --env-file ./config/api.env \
  example/api:1.0
~~~

If using Compose:

~~~bash
docker compose --env-file ./config/production.env up -d --force-recreate api
~~~

Note: `--env-file` on the Compose CLI provides variables for interpolation within the Compose file; service-level `env_file:` or `environment:` determines the environment injected into the container. Either way, to apply new environment values to an existing container, you must recreate the container.

Environment variables can appear in `docker inspect` and management tools authorized to read container config. Therefore, for sensitive secrets, file mounts or a secret manager are usually preferable. Never put real secrets into shell commands that may be saved in history or CI logs.

## 4. Replacing Secrets Mounted as Files

Applications can read passwords from files rather than environment variables. For example, an application uses a non-sensitive variable to specify the path:

~~~text
DB_PASSWORD_FILE=/run/secrets/db_password
~~~

The process opens `/run/secrets/db_password` to read credentials. This keeps the secret out of the application's environment, though file access permissions, the Docker host, and management tools still must be protected.

### 4.1. Bind Mounting a Secret Directory

You can mount a directory on the host into the container in read-only mode:

~~~bash
docker run -d --name api \
  --mount type=bind,src=/opt/payments/secrets,dst=/run/secrets,readonly \
  -e DB_PASSWORD_FILE=/run/secrets/db_password \
  example/api:1.0
~~~

The host has the file:

~~~text
/opt/payments/secrets/
└── db_password
~~~

When the application opens `/run/secrets/db_password`, it reads contents mounted from the host. Read-only here prevents the container from writing via the mount; it does not prevent administrators or a secret management system from updating the source file on the host.

### 4.2. Updating the File and Having the Application Re-Read It

If the application reads the password only at startup, updating the file on the host is not enough. You must trigger a reload mechanism supported by the application or restart/recreate the container so the application reopens the file.

If the application holds an open file descriptor, that descriptor may keep referencing the old contents after the file on the host is replaced. If the application caches credentials in memory, a new file does not automatically update that cache either. Verify the application's reload behavior rather than checking only that the file changed.

### 4.3. Caution When Mounting a Single File

Directly bind-mounting a single host file onto a single file path inside the container can keep pointing to the old inode if a rotation tool replaces the file via atomic rename. In that case, the host path points to the new file while the existing mount inside the container may still see the old file.

A more controllable approach is mounting the secret directory and replacing files inside that directory. The application must reopen the path after the file is replaced. If the application supports reloading, send the reload signal or call the reload endpoint after confirming the new file is in place.

Example replacing a file via a temporary file and rename on the same host filesystem:

~~~bash
install -m 0400 /secure/input/db_password.new /opt/payments/secrets/.db_password.next
mv -f /opt/payments/secrets/.db_password.next /opt/payments/secrets/db_password
~~~

The commands above only illustrate updating a source file inside a mounted directory; verify owner, group, ACLs, filesystem, and secret policies for your environment. Never write secrets to the terminal or print file contents. If the application cannot reload or fails to read the new file, recreating the container is the clearer option.

## 5. Docker Compose Secrets and Recreating Containers

Compose can declare secrets from source files:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Inside the container, the application reads the secret at `/run/secrets/db_password`. With Compose running without Swarm, file-backed secrets are implemented using the platform's mount mechanisms; owner/mode options may have limitations depending on the implementation and OS.

When replacing the source file, to guarantee the container is recreated with the current state:

~~~bash
docker compose up -d --force-recreate api
~~~

After recreating, verify:

- The new container was created and is running.
- The secret file exists at the expected path.
- File permissions allow the application user to read it.
- The application loaded the new credential and connects to dependencies.
- Logs do not contain secret contents.

Do not use `docker compose restart` as a way to update environment or mount definitions. Restarting merely restarts the existing container.

Compose file-backed secrets are not identical to Docker Swarm secrets. Do not assume Compose source files share the immutability, distribution, and lifecycle management properties of Swarm secret objects.

## 6. Rotating Docker Swarm Secrets

Docker Swarm secrets are immutable objects once created. You do not edit the contents of an existing secret; when a value needs changing, create a new secret with a new name/version and update services using that secret.

Create the new secret version:

~~~bash
docker secret create db_password_v2 ./secure/db_password_v2.txt
~~~

Check secret metadata:

~~~bash
docker secret ls
docker secret inspect db_password_v2
~~~

Inspect commands show metadata, not secret contents. Protect Docker manager access and input files; never print secrets to logs.

Update the service to use the new secret while keeping the path the application reads:

~~~bash
docker service update \
  --secret-rm db_password_v1 \
  --secret-add source=db_password_v2,target=db_password \
  --update-parallelism 1 \
  --update-delay 10s \
  payments_api
~~~

The application continues reading `/run/secrets/db_password`, yet new tasks receive contents from the `db_password_v2` secret object. Service updates replace tasks according to update policy; new containers are created to apply the new secret reference.

Monitor rollout status:

~~~bash
docker service ps payments_api
docker service inspect payments_api
~~~

Delete the old secret only after no service references it and you have confirmed rollback is unnecessary:

~~~bash
docker secret rm db_password_v1
~~~

If a service still references the old secret, Swarm refuses the deletion. Keeping the old secret during the transition window can support rollback, provided the old credential on the target system also remains valid during that window.

## 7. Safe Rotation with Minimal Disruption

Do not revoke old credentials before all consumers have switched to the new credential. If a database allows only one password at a time, changing the password can break connections for containers not yet recreated.

A safe workflow typically includes an overlap period:

~~~mermaid
flowchart TD
    A[Inventory consumers using old secret] --> B[Create new credential in target system]
    B --> C[Publish new secret version]
    C --> D[Deploy/recreate consumers incrementally]
    D --> E[Verify connectivity with new credential]
    E --> F{All consumers switched?}
    F -->|No| D
    F -->|Yes| G[Revoke old credential]
    G --> H[Remove old secret object/file]
    H --> I[Record and close rotation]
~~~

Execution steps:

1. Inventory all workloads using the credential: APIs, workers, cron jobs, migration jobs, operational tools, and backup tasks.
2. Create the new credential on the database or target service. If the system supports two simultaneous credentials, keep the old credential active during cutover.
3. Save the new credential in a secret manager or protected source file.
4. Create a new secret object/version if required by the platform.
5. Update workloads in batches or via rolling update to limit how many instances are replaced simultaneously.
6. Verify new applications connect successfully and no longer use the old credential.
7. Monitor authentication errors, connection pools, retries, and health checks.
8. Revoke the old credential once all consumers have transitioned.
9. Remove the old secret from the platform once rollback is no longer needed and audit trails are complete.

If the target system does not support two simultaneous credentials, plan tighter coordination: stop or drain workloads, swap the credential, update the secret, and recreate/restart in strict order. A maintenance window may be required to prevent consumers from using the old value after the target service changes its password.

## 8. When Do You Need Reload, Restart, or Recreate?

The decision depends on the configuration source and the application's reload capability:

| Change | Is Restart/Reload Enough? | Is Recreate Required? |
|---|---|---|
| Environment variable passed at container creation | Restart does not re-read new value | Yes, a new container is required |
| Host `env_file` changed | Restart does not re-read file to update environment | Yes, a new container is required |
| Image or command/entrypoint changed | Restart still uses the old container's image and command | Yes, a new container is required |
| Mount definition or secret reference changed | Restart does not alter mount configuration | Yes, a new container is required |
| File content inside mounted directory changed; app supports reload | Reload alone may suffice | Not necessarily |
| File content changed; app reads only at startup | Restarting process/container to re-read may suffice if mount sees new file | Recreate if mount/config changed or to guarantee fresh container config |
| New Swarm secret object attached to service | Service update replaces tasks to apply new secret | New tasks/containers are created by Swarm |
| Credential refreshed by agent and app auto-reloads | May not need restart if supported and verified | Not necessarily |

A practical rule of thumb:

- **Reload** when the application has an official mechanism to re-read configuration/credentials from the new source and confirm post-reload state.
- **Restart** when the configuration file is already readable from the current container but the process loads it only at startup.
- **Recreate** when changing environment variables, image, command, mount definitions, secret references, or configuration attributes locked at container creation time.

If unsure whether a mounted file updates properly, verify the file inside the container and test in staging. Recreating reapplies mounts and container configuration, though you still must verify the application uses the new credential.

## 9. Rolling Recreate to Minimize Downtime

Recreating a single standalone container can cause a brief outage between stopping the old container and the new container becoming ready. For services with multiple replicas, replace them incrementally:

- Configure proper health/readiness checks so traffic flows only once the application connects to dependencies.
- Start new containers with the new secret before removing old instances if the architecture permits.
- Use rolling updates in Swarm or your orchestration platform.
- Limit update parallelism and monitor for errors during the watch window.
- Revoke the old credential only after all instances have transitioned.

Example Swarm update options on a service:

~~~bash
docker service update \
  --update-parallelism 1 \
  --update-delay 15s \
  --update-failure-action rollback \
  payments_api
~~~

These are example rollout options; the service must have sufficient replicas, health checks, and resources to maintain availability during updates. With only one replica, updates can still cause interruption depending on configuration and application state.

With Docker Compose on a single host, `--force-recreate` replaces service containers per Compose configuration, but does not automatically provide rolling updates like an orchestrator. Scaling multiple replicas, using a reverse proxy/load balancer, and a separate deployment workflow may be necessary; never assume a single-container recreate is zero-downtime.

## 10. Verifying the Application Uses the New Secret

Never print secrets to compare them. Verify via operational signals:

- Application authenticates successfully with the database/API.
- New connections are established after the rotation timestamp.
- Authentication errors such as HTTP 401/403 or database auth failures stop occurring.
- Health/readiness checks and smoke tests pass.
- Secret version or reference is recorded in release metadata without recording secret values.
- Background workers, cron jobs, and side processes have also transitioned.
- Target system records the new credential in use if suitable audit logs exist.

Inspect the new container:

~~~bash
docker inspect --format '{{.Id}} {{.Created}} {{.Image}}' payments-api
docker inspect --format '{{json .Mounts}}' payments-api
docker logs --since 10m payments-api
~~~

These commands report container identity, creation time, and mounts. Review logs under sensitive-data redaction policies. Never output full `docker inspect` if configuration contains secrets in environment variables.

With Swarm, inspect tasks:

~~~bash
docker service ps payments_api
docker service logs --since 10m payments_api
~~~

If the application provides a configuration status endpoint, return only the secret name/version or loaded status—never return credential contents.

## 11. Rolling Back When a New Secret Fails

Rollback must account for both the secret in the container and the credential on the target system:

1. Halt the rollout if authentication errors or health check failures occur.
2. Keep the old credential active during the verification phase if policy allows.
3. Switch workloads back to the old secret version or fallback credential.
4. Recreate/redeploy workloads so all instances use the chosen version.
5. Verify connectivity and monitor for errors.
6. Perform root-cause analysis: wrong content, wrong file permissions, wrong path, caching, rotation order, or premature credential revocation.

With Swarm, you can update the service back to the old secret if the old secret object still exists:

~~~bash
docker service update \
  --secret-rm db_password_v2 \
  --secret-add source=db_password_v1,target=db_password \
  payments_api
~~~

If the old credential was already revoked on the database, remounting the old secret will not restore connectivity. Therefore, revoke old credentials only after the rollout finishes and all consumers are verified.

Rollback does not mean keeping a compromised secret active indefinitely. If rotation occurred due to suspected compromise, prioritize revoking the exposed credential and recover using a newly issued, verified credential.

## 12. Protecting Secrets Throughout Rotation

- Do not commit real secrets to Git or shared config files.
- Avoid passing secrets via command-line arguments whenever possible, as they can leak in shell history, process listings, or CI logs.
- Never print secrets using `cat`, `echo`, debug logs, or pipeline output.
- Restrict file read permissions and Docker/Swarm administrative access.
- Use read-only mount paths for applications that only need read access.
- Give each workload only the secrets it needs; avoid sharing one broad credential across many services.
- Record version, creation time, consumers, and rotation status rather than recording contents.
- Securely delete temporary files and secret copies once finished.
- Ensure backups, snapshots, and logs do not retain old credentials beyond policy.

Environment variables are convenient, yet readable via container metadata by anyone with Docker privileges. File mounts are also not automatically secure if host paths, backups, or filesystem permissions are exposed. Secret security requires controlling the source, transit, access permissions, consuming processes, and revocation lifecycle.

## 13. Hands-On: Replacing a Secret File and Recreating with Compose

Suppose a Compose service declares a file-sourced secret:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Test workflow:

1. Create `./secrets/db_password.txt` with a test credential and restricted permissions.
2. Run `docker compose up -d api`.
3. Confirm the application starts and connects successfully.
4. Issue a new test credential version on the test database or mock service.
5. Update the source file over a secure channel without printing contents.
6. Run `docker compose up -d --force-recreate api`.
7. Confirm the container has a new creation timestamp, the secret file is readable, and the application connects using the new credential.
8. Only after testing succeeds, revoke the old credential.

You can check the container creation timestamp:

~~~bash
docker inspect --format '{{.Created}}' "$(docker compose ps -q api)"
~~~

If the application can reload files safely, test the reload workflow separately in a test environment and compare it with recreate. Document how the application reopens files, which signals it needs, and how to verify the new credential is active.

## 14. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Edited env file, yet app still uses old password | Container retains environment from creation time | Recreate container with new configuration |
| Ran `docker restart`, yet secret env did not change | Restart merely restarts the same container | Use recreate or Compose `up --force-recreate` |
| Host file updated, yet app still authenticates with old credential | App caches secret or holds old file descriptor | Check mount, reopen file, and trigger reload/restart |
| Source file replaced, yet file inside container unchanged | Single-file mount still points to old inode or backend did not refresh | Mount a directory, verify contents via app, or recreate |
| New Compose secret on host, yet container did not receive it | Container not recreated or secret source is wrong | Check Compose config and recreate service |
| Swarm reports secret cannot be modified | Swarm secrets are immutable | Create new versioned secret object and update service |
| Some replicas connect while others fail | Rotation incomplete across consumers or uneven rollout | Check individual tasks/containers and secret versions |
| Rolled back to old secret mount, yet connection still fails | Old credential already revoked on target system | Restore valid credential per target system workflow |
| New container cannot read secret | Mismatched UID/GID or file mode | Check owner, group, permissions, and container user |

## 15. Checklist for Completing a Rotation

- [ ] Identified all services, workers, and jobs using the old secret.
- [ ] Identified whether the secret is supplied via environment, file mount, Compose, or Swarm.
- [ ] Determined whether the application reads secrets at startup or supports reload.
- [ ] Created the new credential and maintained overlap if the system allows.
- [ ] Updated the secret source/object and granted it to the right consumers.
- [ ] Recreated/redeployed when environment, mounts, or secret references changed.
- [ ] Verified all instances use the new secret without printing secret values.
- [ ] Checked health, new connections, logs, and audit records.
- [ ] Revoked the old credential once no consumers remain.
- [ ] Removed old secret objects/files when rollback is no longer needed.
- [ ] Logged version, timestamp, operator/automation identity, and rotation outcome.

## 16. Key Takeaways

- Environment variables are locked at container creation; editing source files and restarting does not update the old environment.
- Recreating creates a new container with the current image, environment, mounts, and secret references.
- File mounts can update without recreating, yet the application must re-read them; open file descriptors or caches can still retain old values.
- Mounting the secret directory avoids certain inode issues during atomic rename updates; verify on the actual platform.
- Compose file-backed secrets and Docker Swarm secrets have different implementation mechanisms.
- Swarm secrets are immutable: create a new version, update the service, and let Swarm replace tasks.
- Safe rotation creates the new credential, transitions all consumers, verifies, and only then revokes the old credential.
- Use reload when supported and verified by the app; restart when re-reading files at startup; recreate when changing environment, image, command, mounts, or secret references.
- Rolling updates can reduce downtime with multiple replicas and proper health checks; recreating a single standalone container does not guarantee zero downtime.
- Never print, commit, or put secrets into images; verify rotation via version, health, and connectivity rather than displaying values.

Secret rotation is a configuration change with a lifecycle. By understanding how secrets are supplied, how applications reload them, and when container configuration is locked in, operators can choose accurately between reload, restart, and recreate while minimizing downtime and preventing old credentials from lingering in use.
