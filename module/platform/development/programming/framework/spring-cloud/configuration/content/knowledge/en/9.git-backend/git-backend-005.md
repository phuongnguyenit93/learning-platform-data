# Clone Directory, basedir, and Write Permissions in Containers

When Spring Cloud Config Server uses Git as its backend, the server needs a local clone of the configuration repository to read files by application, profile, and label. This clone is stored in the working directory defined by the `spring.cloud.config.server.git.basedir` property. Therefore, the directory location, read/write permissions, and container filesystem lifecycle directly affect Config Server's ability to fetch configuration.

The Git remote remains the source of truth. The local clone is a working copy/cache for the server to access the repository, not the sole place where configuration lives. When deploying with Docker or Kubernetes, ensure the Config Server process can create, update, and clean up the clone directory within the container's filesystem constraints.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain why Config Server needs to clone a Git repository and distinguish the remote repository from the local clone.
- Configure `basedir`, `clone-on-start`, `refresh-rate`, and `force-pull` according to operational needs.
- Design appropriate clone paths for Docker/Kubernetes and understand the effects of ephemeral filesystems.
- Grant proper read/write permissions to the user running Config Server without overly broad access.
- Diagnose clone, fetch, file-write, SSH credential, and directory permission errors.
- Operate multiple Config Server instances without causing conflicts on the clone directory.

## 2. Why does Config Server need a clone directory?

With a Git backend, Config Server accesses the configuration repository through a local clone. The basic flow includes:

1. The server receives a request from a Config Client, such as `GET /order-service/prod/main`.
2. The server determines which repository and label to read.
3. If no clone exists yet, the server clones the remote repository into the working directory.
4. The server reads the configuration files corresponding to the application and profile.
5. When updates are needed, the server fetches or synchronizes the repository according to the refresh policy.
6. The server returns an `Environment` containing property sources to the client.

```mermaid
flowchart TD
    Client[Config Client] -->|HTTP request| Server[Config Server]
    Server -->|Clone / fetch| Remote[(Git remote repository)]
    Server -->|Read config files| Clone[(Local clone in basedir)]
    Clone --> Server
    Server -->|Environment and property sources| Client
```

The Git remote is where the development team reviews, commits, tags, and manages history. The local clone is a working copy used by Config Server to read content. If the local clone is deleted, the server can re-clone from the remote as long as configuration and connectivity work. Therefore, losing the clone does not mean losing configuration committed to Git.

## 3. What is `basedir`?

`spring.cloud.config.server.git.basedir` specifies the root directory that the Git backend uses to store the local clone. If left unconfigured, Spring Cloud Config uses an OS temporary directory with a generated clone folder name for the repository. The default path can vary across runtime environments, so you should not rely on an implicit location inside containers.

Server configuration example:

```yaml
server:
  port: 8888

spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          basedir: /var/lib/config-server/git
          clone-on-start: true
```

In this example, Config Server uses `/var/lib/config-server/git` as the working area for the Git backend. The parent directory must exist or be creatable by the process, and the user running the application must have the required permissions.

Choose `basedir` according to these principles:

- Use an absolute path to avoid depending on the working directory when the container starts.
- Assign a dedicated directory for Config Server's clone data, avoiding sharing it with source code or other sensitive configuration files.
- Ensure the filesystem at that location is writable and has sufficient disk space.
- Avoid placing it inside a read-only directory of the image if the container runs with a read-only root filesystem.
- Never place plaintext credentials inside the clone directory or remote URL.
- If running multiple Config Server instances on the same host, each instance should have its own working directory or a verified isolation mechanism.

## 4. Distinguishing `basedir` from Git remote and `search-paths`

These three settings have distinct roles:

| Component | Meaning | Example |
| --- | --- | --- |
| `uri` | Git remote address for clone/fetch | `https://git.example.com/platform/config-repo.git` |
| `basedir` | Local directory storing the clone | `/var/lib/config-server/git` |
| `search-paths` | Directories inside the repository where Config Server looks for config files | `services`, `shared` |

Example repository structure:

```text
config-repo/
├── shared/
│   └── application.yml
├── services/
│   ├── order-service.yml
│   └── payment-service.yml
└── README.md
```

The server can declare:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          basedir: /var/lib/config-server/git
          search-paths:
            - shared
            - services
```

`basedir` is not where you declare directories containing YAML files inside the repository. It is the location where the clone is stored on the server's filesystem. `search-paths` is what specifies the directories inside the repository where the server searches for configuration.

## 5. Required filesystem permissions

The Config Server process needs appropriate permissions to perform Git operations on the clone. Depending on repository state and backend behavior, operations may include creating directories, writing objects and index files, updating refs, creating lock files, fetching data, and deleting old directories.

Typically, the user running the application needs:

- Traverse (`x`) permission on parent directories to reach the path.
- Read and write permissions on the `basedir` directory and clone subdirectories.
- Permission to create files/directories and delete or rename files when Git updates the clone.
- Read permission for separately mounted credentials or SSH keys if using SSH authentication.

Do not grant read-only permission to the clone directory. An existing clone still needs to be updated when Config Server fetches changes from the remote.

### Choosing owner and group

Run Config Server as a non-root user. The `basedir` directory should belong to the user or group used by the process. For example on Linux, if the application runs with UID `10001` and GID `10001`, the mounted directory must have permissions matching that UID/GID pair.

Illustrative commands on a Linux host or inside a Docker image:

```bash
mkdir -p /var/lib/config-server/git
chown -R 10001:10001 /var/lib/config-server
chmod 750 /var/lib/config-server
chmod 750 /var/lib/config-server/git
```

Replace the UID/GID and paths according to your actual image, user, and volume. Do not use `chmod -R 777` to resolve permission errors; that grants write access to all users and increases the risk of unintended data modification or disclosure.

If using a group to share permissions, ensure group ownership and directory permission bits allow the process to create new files. With multiple users in the same group, you may consider setgid on the directory so new files/directories inherit the appropriate group, after reviewing your environment's security policy.

## 6. Running Config Server in Docker

The filesystem inside a container is typically created from the image and may be replaced when the container is recreated. Do not assume cloned files written inside the container will persist after the container is removed or redeployed.

Example Dockerfile with a non-privileged user:

```dockerfile
FROM eclipse-temurin:21-jre

RUN mkdir -p /var/lib/config-server/git \
    && groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid 10001 app \
    && chown -R 10001:10001 /var/lib/config-server

WORKDIR /app
COPY target/config-server.jar /app/app.jar
USER 10001:10001

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

In the Dockerfile, the directory is created and permissions are granted before switching to the application user. When using a bind mount or volume, the mount can shadow the directory present in the image; therefore, you must verify the owner and mode of the directory on the host/volume after mounting.

Example running a container with a named volume:

```bash
docker volume create config-server-git

docker run --rm \
  -p 8888:8888 \
  -v config-server-git:/var/lib/config-server/git \
  -e SPRING_CLOUD_CONFIG_SERVER_GIT_URI=https://git.example.com/platform/config-repo.git \
  -e SPRING_CLOUD_CONFIG_SERVER_GIT_BASEDIR=/var/lib/config-server/git \
  config-server:latest
```

This is an example of mounts and environment variables; the actual image must have an appropriate user and volume permissions. With Docker Desktop or bind mounts from Windows, POSIX permissions may map differently from native Linux. Verify by running the container under the exact UID/GID and testing file creation inside the mounted directory.

### Read-only root filesystem

Some security-hardened environments run containers with a read-only root filesystem. This setup still works if `basedir` is mounted from a writable volume.

Example:

```bash
docker run --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  -v config-server-git:/var/lib/config-server/git \
  -p 8888:8888 \
  config-server:latest
```

In this example, `/var/lib/config-server/git` is a dedicated writable area for the Git clone. Other directories the application needs to write to, such as temp directories or logs if not written to stdout/stderr, must also be explicitly designed. Do not enable read-only root while leaving the Git backend using a `basedir` on the non-writable root filesystem.

## 7. Running Config Server in Kubernetes

In Kubernetes, the clone directory can be placed on an `emptyDir` or a PersistentVolume depending on your goals:

- **`emptyDir`:** creates temporary storage tied to the Pod lifecycle. When the Pod is deleted and recreated, the clone content is lost and Config Server must re-clone from Git.
- **PersistentVolumeClaim:** retains data across Pod lifecycles per storage policy. This can reduce re-clone time, though you must manage permissions, capacity, and multi-replica access.

Example using `emptyDir`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-server
spec:
  replicas: 1
  selector:
    matchLabels:
      app: config-server
  template:
    metadata:
      labels:
        app: config-server
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
      containers:
        - name: config-server
          image: example/config-server:latest
          ports:
            - containerPort: 8888
          env:
            - name: SPRING_CLOUD_CONFIG_SERVER_GIT_BASEDIR
              value: /var/lib/config-server/git
          volumeMounts:
            - name: git-work
              mountPath: /var/lib/config-server/git
      volumes:
        - name: git-work
          emptyDir: {}
```

This example illustrates a temporary clone area and security context. `fsGroup` can help volumes support group access, though how permissions apply depends on volume type and storage driver. If the volume does not receive expected permissions, adjust the storage class, ownership, or an init container per cluster policy; do not assume all volumes handle `fsGroup` identically.

If using `readOnlyRootFilesystem: true`, you still need to mount a writable volume at `basedir` and any other writable locations the application requires. Set `basedir` to match `mountPath` exactly so the Git backend does not write to another directory on the read-only filesystem.

## 8. Choosing an ephemeral or persistent filesystem

Because the Git remote is the source of truth, the local clone can generally be recreated. Whether to preserve the clone across restarts depends on clone duration, repository size, Git availability, and recovery objectives.

| Option | Advantages | Limitations |
| --- | --- | --- |
| Ephemeral directory inside container | Simple, fresh clone reflects remote on recreation | New Pod/container must re-clone; depends on network and credentials at startup |
| `emptyDir` in Kubernetes | Separates writable area from image, easy to use with read-only root filesystem | Data lost when Pod is deleted; not shared across Pods |
| Named volume/bind mount | Clone can survive container replacement | Requires managing ownership, backup/cleanup, and avoiding improper sharing |
| PersistentVolumeClaim | Can preserve clone across Pod lifecycles | Must handle permissions, performance, attach modes, and concurrent access |

Do not treat the clone as the sole backup of configuration. If the clone is corrupted or deleted, it must be recreatable from the remote and known labels. The Git remote should be protected, backed up, and have its history managed under its own policy.

## 9. Multiple replicas and the clone directory

When running multiple Config Server replicas, each instance can have its own clone. This allows each instance to fetch and serve requests independently without relying on a shared filesystem. In exchange, instances may update their caches at different times depending on refresh policies and Git connectivity.

Operational principles:

- Use a separate `basedir` per instance or per Pod.
- Avoid letting multiple independent Git/JGit processes operate on a shared working directory without verifying locking mechanisms and backend support.
- If a persistent volume is needed, prefer a dedicated volume per replica or design storage with verified concurrent access capabilities.
- Ensure all replicas use the same repository, credentials, default label, and refresh policy.
- Monitor differences in fetch timestamps and the commit revision each instance is serving.
- When releasing critical configuration, use immutable tags/commits to reduce the chance of replicas seeing mid-flight content changes.

Increasing the replica count does not automatically synchronize local clones instantaneously. The Git remote is the shared source, while each instance's cache may differ temporarily until a fetch occurs.

## 10. Controlling clone and fetch timing

Several Git backend properties directly affect the clone lifecycle:

| Property | Meaning | Common default |
| --- | --- | --- |
| `spring.cloud.config.server.git.clone-on-start` | Clones the repository immediately when Config Server starts | `false` |
| `spring.cloud.config.server.git.refresh-rate` | Minimum interval between fetches, in seconds | `0` |
| `spring.cloud.config.server.git.force-pull` | Forces pull/fetch to update local repository even if local clone has changes | `false` |
| `spring.cloud.config.server.git.basedir` | Directory storing the local clone | System-chosen temp directory |
| `spring.cloud.config.server.git.delete-untracked-branches` | Cleans up local branches no longer tracked on remote during sync | `false` |

### `clone-on-start`

When set to `true`, Config Server clones the repository during startup. This helps detect URI, credential, network, or `basedir` write permission errors early. On the other hand, the server may fail to start if the Git remote is temporarily unreachable.

When left `false`, cloning can be deferred until the first request. This lets the server application start faster, though repository errors may only surface when a Config Client requests configuration.

### `refresh-rate`

`refresh-rate` specifies the interval between fetches from the remote. A value of `0` means the server checks for updates on every request; a value greater than 0 reduces Git access frequency but may delay new configuration appearing on some instances.

Example:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          refresh-rate: 30
```

In this example, the server throttles fetching to roughly 30-second intervals. Weigh Git load, acceptable propagation delay, and replica count before choosing an interval.

### `force-pull`

If the local clone has unexpected modifications, Git may refuse to update to avoid overwriting local data. `force-pull: true` instructs the backend to forcibly update the clone from the remote in such cases. This property is useful when the local clone might be altered, though it can also discard uncommitted local changes.

In standard deployments, never edit files directly inside the clone directory. Treat the local clone as data managed by Config Server and do not use it as a place to edit configuration. Only enable `force-pull` when you fully understand its impact on local changes and want the local clone to always follow the remote.

### Cleaning up deleted branches

`delete-untracked-branches` helps clean up branches in the local clone when those branches are no longer tracked on the remote. This prevents stale leftover branches from continuing to resolve after a team deletes branches on the Git remote. Verify behavior against your running Spring Cloud Config version and evaluate your cache policy before enabling it.

## 11. Git authentication and credential read permissions

Write permission on `basedir` and read permission on credentials are two separate requirements. The process needs to write the clone, yet should only read the exact credentials needed to access the repository.

### HTTPS

For private HTTPS repositories, Config Server can be supplied with a username/password or token through proper configuration. Never embed tokens into the Git URL, because the URL can appear in logs, process metadata, or saved configuration files.

Reference configuration structure:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          username: ${CONFIG_GIT_USERNAME}
          password: ${CONFIG_GIT_TOKEN}
```

`CONFIG_GIT_USERNAME` and `CONFIG_GIT_TOKEN` must be supplied from a secret manager or platform secret mechanism. The account/token should have only the required repository read permissions.

### SSH

For SSH, mount the private key and `known_hosts` using the platform's security mechanism. The private key must be readable by the user running Config Server, without granting write permission to the application. Do not disable host key checking in production just to avoid connection errors; supply trusted host keys instead.

Example properties that may need configuration depending on version and backend:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: git@git.example.com:platform/config-repo.git
          ignore-local-ssh-settings: true
          private-key: ${CONFIG_GIT_PRIVATE_KEY}
          known-hosts-file: /run/secrets/git-known-hosts
```

Property names and how private keys are passed can vary by Spring Cloud Config version. Check the reference documentation for your exact release train. Never put real private keys into Git or documentation examples.

## 12. Inspecting the clone directory inside containers

When a container fails to clone the repository, check in order:

1. Determine the actual user/UID/GID of the Java process.
2. Confirm `basedir` is properly mounted into the container.
3. Check traverse permissions on all parent directories.
4. Verify the user can create, modify, rename, and delete files inside `basedir`.
5. Check that the filesystem is not mounted read-only and has available disk space.
6. Verify the container can resolve DNS and connect to the Git remote.
7. Check credentials, repository read permissions, and host keys if using SSH.
8. Inspect Git/JGit logs to distinguish authentication, network, ref/branch, and filesystem errors.

In Linux environments, you can run diagnostic commands inside the container or a debug pod:

```bash
id
printf 'JAVA_HOME=%s\n' "${JAVA_HOME:-<unset>}"
for name in SPRING_CLOUD_CONFIG_SERVER_GIT_URI SPRING_CLOUD_CONFIG_SERVER_GIT_BASEDIR SPRING_CLOUD_CONFIG_SERVER_GIT_USERNAME SPRING_CLOUD_CONFIG_SERVER_GIT_PASSWORD; do
  if printenv "$name" >/dev/null 2>&1; then printf '%s is set\n' "$name"; fi
done
ls -ld /var/lib/config-server /var/lib/config-server/git
probe="/var/lib/config-server/git/.write-check-$$"
: > "$probe" && rm -f "$probe"
df -h /var/lib/config-server/git
```

Creating a temporary file and running `rm` tests write/delete capability under the exact user running the application. Do not run this check as root if the application actually runs as another user, because the results will not reflect the process's real permissions.

Do not print secret values to the terminal or logs when checking environment variables. Only verify that the variable is set without printing credential contents.

## 13. Diagnosing common errors

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `Permission denied` during clone | User lacks write/traverse permissions on `basedir` or mismatched volume owner | Check UID/GID, mounts, and directory permissions |
| `Read-only file system` | `basedir` is on a read-only root filesystem or volume mounted at wrong path | Mount a writable volume and set `basedir` to the exact path |
| Initial clone succeeds but fetch fails | Insufficient permission to update files/locks, volume out of space, or local repo altered | Check subdirectory permissions, disk space, and JGit logs |
| Branch/label not found | Wrong label, branch not yet fetched, or old branch remains in clone | Check remote refs, request URL, and branch cleanup policy |
| Authentication failed | Token expired, missing scope, or SSH key unreadable | Check secret references, repo read permissions, and redacted auth logs |
| Host key verification failed | `known_hosts` missing or incorrect host key | Update trusted host key and file read permissions |
| Server fails to start during clone | `clone-on-start=true` and remote/network/credentials not ready | Check connectivity, credentials, URI, and `basedir` permissions |
| One replica returns new config, another returns old config | Local clones fetched at different times | Check `refresh-rate`, fetch logs, and each instance's label/commit |
| Slow re-cloning after every Pod replacement | Using ephemeral filesystem so clone must be recreated | Evaluate caching, image/network, `clone-on-start`, and volume persistence |

Use appropriate log levels to find the root cause, while avoiding verbose logging for long periods if logs could contain internal URLs or authentication info. When sharing logs for incident handling, scrub tokens, sensitive usernames, and secret data.

## 14. Safe deployment workflow

A deployment workflow for Config Server with a Git backend can include:

1. Create a non-root application user and define an explicit UID/GID.
2. Choose an absolute `basedir` dedicated to Config Server on a writable filesystem.
3. Mount a suitable volume if the container uses a read-only root filesystem or needs to retain the clone across container replacements.
4. Grant least-privilege permissions to the application user; grant separate read permissions for credentials and SSH host keys.
5. Configure `uri`, default label, `clone-on-start`, and `refresh-rate` per operational goals.
6. Start the server, confirm the clone succeeds, and verify configuration endpoints.
7. Test a new commit in the repository, wait the expected refresh interval, and confirm the server reads the new value.
8. Verify behavior after restarting the container/Pod to ensure the clone can be recreated or the volume reattaches cleanly.
9. With multiple replicas, check each instance or test repeatedly through the load balancer to verify consistency.
10. Document mount paths, ownership, UID/GID, labels, refresh policies, and troubleshooting steps in operational docs.

## 15. Pre-production Git backend checklist

- [ ] Git remote is the source of truth and is properly backed up with access control.
- [ ] `basedir` is configured with an absolute path dedicated to Config Server.
- [ ] The application user has permissions to create, update, and delete files in `basedir`.
- [ ] Containers with read-only root filesystems still have a writable volume at `basedir`.
- [ ] UID/GID and volume permissions have been verified under the exact process user.
- [ ] Credentials are supplied from a secret manager or platform security mechanism.
- [ ] SSH host keys are verified; host key checking is not disabled in production.
- [ ] `clone-on-start` and `refresh-rate` align with startup requirements and update latency tolerances.
- [ ] `force-pull` is enabled only when its impact on local changes is fully understood.
- [ ] Policies for cleaning up old branches and handling labels are defined.
- [ ] Each replica has its own clone area or a verified sharing mechanism.
- [ ] Clone, fetch, restart, permission errors, and recovery from the Git remote have been tested.

## 16. References

- [Spring Cloud Config — Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html)
- [Spring Cloud Config — Version Control Backend Filesystem Use](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/version-control-backend-filesystem-use.html)
- [Spring Cloud Config — Environment Repository](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html)
