# Bind Mounting Host Directories and Choosing Safe Paths

Bind mounts allow you to attach an existing file or directory on the host machine to a path inside a container. The application in the container reads and writes directly against the data at the host's source path, so changes can appear immediately on both sides. This mechanism is useful during application development, sharing configuration, accessing input data, or writing results to a host directory. However, bind mounts also grant the container access to a portion of the host filesystem; choosing the wrong path or granting overly broad write permissions can corrupt data or expose sensitive information.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles. This lesson explains how bind mounts work, how to choose safe source paths, how to distinguish `--mount` and `-v` syntax, manage permissions, configure Docker Compose, and handle differences across Docker Engine, Docker Desktop, and remote daemons.

## 1. What is a bind mount?

A bind mount attaches a specific path on the host to a path inside the container. The host path is called the **source**, and the path inside the container is called the **target** or **destination**.

~~~text
Host machine
+-------------------------------------+
| /srv/app-data                       |
|   uploads/                          |
|   reports/                          |
|   config.yml                        |
+------------------|------------------+
                   |
                   | bind mount
                   v
Container
+-------------------------------------+
| /app/data                           |
|   uploads/                          |
|   reports/                          |
|   config.yml                        |
|                                     |
| Application reads/writes /app/data  |
+-------------------------------------+
~~~

For example, the `/srv/app-data` directory on the host is attached to `/app/data` inside the container. When the application creates `/app/data/result.json`, the file actually appears at `/srv/app-data/result.json` on the host.

Characteristics of a bind mount:

- The source is a specific path on the host filesystem.
- Data is not copied into the container's writable layer.
- Changes from the host and container are reflected on the same data.
- Data at the source persists when the container is removed.
- The container can modify or delete host data if the mount is writable and the container user is permitted by the host filesystem.
- The mount can be read-write or read-only.

A bind mount differs from a Docker volume. Volumes are managed by Docker within Docker's storage area and have a lifecycle independent of a specific project path. Bind mounts are suitable when you need direct access to an existing directory or file on the host, such as source code, configuration, or data exchanged with external tools.

## 2. Distinguishing source path and target path

In a Docker command, the order of the two paths is very important:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/app-data,target=/app/data \
  alpine:3.20 \
  ls -la /app/data
~~~

- **source=/srv/app-data** is the path on the host accessible to the Docker daemon.
- **target=/app/data** is the path inside the container.
- **type=bind** instructs Docker to attach the source path directly to the target path.

The target is typically an absolute path inside the container. Choose the target according to the application's structure, such as `/app/data` for data, `/app/config` for configuration, or `/workspace` for source code.

Do not use the same host directory for multiple unrelated types of data. Separating configuration, input data, output results, and logs helps limit access permissions and reduces the risk of one process accidentally overwriting another's data.

## 3. Using --mount to declare bind mounts explicitly

Docker supports explicit mount syntax:

~~~text
--mount type=bind,source=HOST_PATH,target=CONTAINER_PATH
~~~

Example attaching a data directory:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/app-data,target=/app/data \
  my-app:1.0
~~~

Attaching a configuration directory read-only:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/app-config,target=/app/config,readonly \
  my-app:1.0
~~~

Attaching a single configuration file:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/app-config/app.yml,target=/etc/my-app/app.yml,readonly \
  my-app:1.0
~~~

Advantages of `--mount`:

- Explicitly states mount type, source, and target.
- Easy to read when commands have many options.
- Fails with an error if the source path does not exist, catching path mistakes early.
- Can declare attributes such as `readonly` and bind propagation.

With bind mounts, Docker does not automatically create a missing source path when using `--mount`. Create the directory or file on the host before running the container. This behavior helps avoid accidentally attaching an empty directory due to a misspelled path name.

## 4. Using -v syntax and understanding the difference when source does not exist

Short syntax:

~~~text
-v HOST_PATH:CONTAINER_PATH[:OPTIONS]
~~~

Example:

~~~bash
docker run --rm \
  -v /srv/app-data:/app/data \
  my-app:1.0
~~~

Attaching read-only:

~~~bash
docker run --rm \
  -v /srv/app-config:/app/config:ro \
  my-app:1.0
~~~

An important difference is how nonexistent source paths are handled:

| Case | --mount type=bind | -v |
|---|---|---|
| Source path exists | Attaches source to target | Attaches source to target |
| Source path does not exist | Fails with error | Typically creates a directory on the host at the source path |
| Read-only attribute | Uses `readonly` | Uses `:ro` suffix |
| Syntax readability | Explicit, easy to extend | Concise, but easy to confuse order and separators |

The following example can create an unintended directory:

~~~bash
docker run --rm \
  -v /srv/app-confgi:/app/config \
  my-app:1.0
~~~

If the path `/srv/app-confgi` is mistyped, Docker can create a new directory instead of raising an error. The application may start with an empty configuration or write data to the wrong location. For important paths, verify the source beforehand and prefer `--mount` so errors are caught immediately.

## 5. Choosing safe host paths

The source path should be chosen deliberately. Create a dedicated directory for the application or project, for example:

~~~text
/srv/my-app/
  config/
  data/
  exports/
  logs/
~~~

Selection principles:

1. Use absolute paths to avoid depending on the working directory of the shell or tool running Docker.
2. Use dedicated directories for the exact application and exact purpose.
3. Only mount the necessary subdirectory; do not mount the entire filesystem or home directory without a clear reason.
4. Confirm the source path exists and is the right type (file/directory) before running.
5. Check symlinks and canonical paths to ensure the actual path remains within the permitted data area.
6. Choose read-only if the container only needs to read.
7. Do not mount files containing credentials, SSH private keys, Docker configs, or personal data into a container unless the application genuinely requires them.
8. Do not use a shared directory with broad write permissions for multiple unrelated applications.

On Linux, you can canonicalize and verify paths:

~~~bash
mkdir -p /srv/my-app/data
realpath /srv/my-app/data
test -d /srv/my-app/data
~~~

If a source path is constructed from variables or input data, do not arbitrarily concatenate strings and mount them. Validate the path after canonicalization and confirm it falls inside the permitted root directory. Simply checking whether a string starts with a prefix is insufficient to prevent path traversal or symlinks pointing outside the data area.

Avoid broad source paths such as `/`, `/etc`, `/var/run`, `/root`, or entire user home directories. Mounting these areas can expose system configuration, credentials, or administrative sockets, or allow the container to modify the host.

## 6. Relative paths and absolute paths

Relative paths depend on the working directory at the time the Docker CLI is invoked. Example:

~~~bash
docker run --rm \
  --mount type=bind,source=./data,target=/app/data \
  my-app:1.0
~~~

For reproducible commands, convert the source to an absolute path:

~~~bash
SOURCE_PATH="$(cd ./data && pwd)"
docker run --rm \
  --mount "type=bind,source=$SOURCE_PATH,target=/app/data" \
  my-app:1.0
~~~

The example above is for POSIX-style shells and assumes the `data` directory already exists. In scripts, validate the `SOURCE_PATH` variable before using it, especially when paths are passed from parameters or pipelines.

Paths containing spaces must be quoted so the shell passes them as a single argument:

~~~bash
SOURCE_PATH="/srv/my app/data"
docker run --rm \
  --mount "type=bind,source=$SOURCE_PATH,target=/app/data" \
  my-app:1.0
~~~

Do not omit quotes when the source path contains whitespace. Also note that the mount syntax uses commas to separate attributes; avoid path names containing commas inside mount strings unless a supported escaping mechanism is available.

## 7. Choosing the right source type: file vs. directory

A bind mount can attach a single file or a directory. The source type must match how the application uses the target.

Attaching a directory:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/app-data,target=/app/data \
  my-app:1.0
~~~

Attaching a file:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/app-config/app.yml,target=/app/config.yml,readonly \
  my-app:1.0
~~~

If the application expects a configuration file but the source path is accidentally a directory, or vice versa, the container may fail to start or fail to read data as intended. Check with `test -f` or `test -d` on the host before running.

For file mounts, the source file must exist. Using `--mount` lets Docker fail if the file is missing rather than silently creating a directory of the same name as `-v` can do with a nonexistent source.

## 8. Mounts obscure existing contents in the image

When bind mounting onto a target that already has contents in the image, the contents at the target are obscured while the mount is active. Docker does not merge the two directories.

For example, the image contains:

~~~text
/app/
  config/
    defaults.yml
  public/
    index.html
~~~

If an empty host directory is attached to `/app/config`, `defaults.yml` in the image will no longer be visible at that path while the container runs:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/empty-config,target=/app/config \
  my-app:1.0
~~~

This can cause the application to report missing configuration even though the file was packaged in the image. Inspect source contents before mounting and choose targets dedicated to external data, such as `/app/runtime-config` or `/data`.

When the container is removed or run again without that bind mount, the original image contents reappear. A bind mount does not delete image contents; it only obscures contents at the target within the container's namespace.

## 9. Read/write permissions on bind mounts

Bind mounts are read-write by default. If a process in the container has write permissions on the source path, it can create, modify, or delete host files.

For configuration that only needs to be read, use read-only:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/app-config,target=/app/config,readonly \
  my-app:1.0
~~~

A read-only mount prevents container processes from writing through that mount. It does not make the entire container filesystem read-only, nor does it prevent host processes from modifying the source path.

If you need to lock down the container's root filesystem, Docker has a separate option such as `--read-only`; that is a different policy from the `readonly` attribute of a bind mount. The application may need tmpfs or separate volumes for temporary directories and runtime data.

Do not grant write permissions just because an application might need to write logs. Identify exactly which directory needs writes, separate it from configuration and source code, and mount it writable separately.

## 10. UID/GID and file ownership on the host

On Linux, file access is checked based on UID, GID, and filesystem permissions. The UID inside the container may differ from the UID of the user who owns the directory on the host. Common outcomes are the application being able to read but not write, or created files belonging to an unexpected UID.

Check permissions on the host:

~~~bash
id
ls -ld /srv/my-app/data
stat -c '%u:%g %a %n' /srv/my-app/data
~~~

Run the container using a UID/GID matching the host directory:

~~~bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  --mount type=bind,source=/srv/my-app/data,target=/app/data \
  my-app:1.0
~~~

This is an example for Linux when the current user has appropriate permissions on the directory. In practice, an application may need a dedicated UID; create ownership and permissions according to host policy rather than always running containers as root.

Some environments use rootless Docker or user namespace remapping. In those cases, UID/GID inside the container are mapped to different UID/GIDs on the host. Do not assume UID 0 inside the container always corresponds to host root or has full access to every source path.

On macOS and Windows with Docker Desktop, the host filesystem is shared through a virtualization layer; ownership rules and performance may differ from native Linux Engine. Test read/write on the actual deployment platform and avoid fixing permission errors by setting `777` permissions on sensitive directories.

## 11. Read-only bind mounts and protective configuration

For configuration files, public certificates, or input data that must not be modified, use read-only:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/my-app/config,target=/etc/my-app,readonly \
  my-app:1.0
~~~

For output data, mount only the exact directory needing writes:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/my-app/exports,target=/app/exports \
  my-app:1.0
~~~

If the application needs both configuration and data, split them into two mounts:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/my-app/config,target=/etc/my-app,readonly \
  --mount type=bind,source=/srv/my-app/data,target=/var/lib/my-app \
  my-app:1.0
~~~

This approach limits the writable area and clarifies which data needs to be backed up. Avoid mounting all of `/srv/my-app` to a single target if the container only needs to read config and write data.

## 12. Bind mounts in Docker Compose

Compose supports declaring bind mounts in short or long syntax. The long syntax is easier to read and allows configuring additional attributes.

Example:

~~~yaml
services:
  app:
    image: my-app:1.0
    volumes:
      - type: bind
        source: ./config
        target: /etc/my-app
        read_only: true
        bind:
          create_host_path: false
      - type: bind
        source: ./data
        target: /var/lib/my-app
        bind:
          create_host_path: false
~~~

Meaning:

- **source:** path on the host.
- **target:** location inside the container.
- **read_only:** allows read-only access to the mount.
- **create_host_path: false:** requires the source path to exist, preventing accidental directory creation when the path is wrong.

Relative paths in Compose are resolved relative to the root directory of the Compose project, typically based on the location of the first Compose file used to configure the project. When using multiple Compose files or running from another directory, verify that paths are resolved by Compose as intended.

Check the rendered configuration:

~~~bash
docker compose config
~~~

Then create or update containers:

~~~bash
docker compose up -d
~~~

Do not hardcode arbitrary host paths in Compose files shared across machines if each environment has a different filesystem layout. You can use environment variables for the root path, but validate values and avoid allowing untrusted users to control the source path.

## 13. Bind mounts on Docker Desktop and remote Docker daemons

The Docker CLI sends requests to the Docker daemon. With Docker Engine running directly on Linux, source paths are interpreted on the host running the daemon. With Docker Desktop, the daemon typically runs inside a virtualized Linux environment and Desktop provides a mechanism to share paths from the user's machine.

Therefore:

- On Docker Desktop, the source path must belong to a filesystem area shared by Desktop under the current settings.
- On a remote Docker Engine, the source path must exist on the machine running the daemon, not merely on the machine where the terminal is open.
- When using a Docker context pointing to a remote host, bind mounting does not automatically upload local directories to the server.
- If the remote daemon lacks that path, the mount command will fail or reference the wrong data on the remote host.

Example when the Docker CLI is using a remote context:

~~~bash
docker context show
docker context ls
~~~

Check the context before mounting to determine which host actually receives the request. If you need to move files from your local machine to a remote host, use a dedicated sync or artifact deployment process; bind mounts do not replace file transfer.

## 14. Paths on Windows and PowerShell

On Windows, host paths typically use drive letters, e.g., `C:\work\project\data`. Docker Desktop supports sharing Windows paths into Linux containers according to Desktop settings.

In PowerShell, resolve the path first:

~~~powershell
$sourcePath = (Resolve-Path .\data).Path
docker run --rm --mount "type=bind,source=$sourcePath,target=/app/data" alpine:3.20 ls -la /app/data
~~~

`Resolve-Path` requires the path to exist. If the directory does not exist yet, create it first:

~~~powershell
New-Item -ItemType Directory -Force -Path .\data | Out-Null
$sourcePath = (Resolve-Path .\data).Path
~~~

Paths with spaces must be placed inside a quoted string so PowerShell passes them correctly as a single argument. With Docker Desktop, check whether the drive/directory is shared and whether the account has access.

On Windows, `-v` syntax can be confusing because the colon in a drive letter is also the delimiter in volume syntax. Using `--mount` with explicit source and target is generally easier to read.

## 15. Bind mounts and SELinux

On Linux hosts with SELinux enabled in enforcing mode, standard Unix permissions alone may not be enough for a container to access a source path. The SELinux label of the host directory must also permit container access.

Docker supports relabeling options in `-v` syntax on compatible environments:

~~~bash
docker run --rm \
  -v /srv/my-app/data:/app/data:Z \
  my-app:1.0
~~~

Two common suffixes:

- **z:** applies a label allowing multiple containers to share the content under appropriate policy.
- **Z:** applies a private label for the container, not meant for sharing across multiple containers.

Relabeling can alter SELinux labels on the host's source path. Only use it when you understand the impact and the directory is permitted to be relabeled; do not apply it indiscriminately to system directories or data managed by other services.

If you encounter permission errors on a host with SELinux enabled, check audit logs and labels before disabling SELinux or opening filesystem permissions too broadly. Exact handling depends on the OS policy and Docker version.

## 16. Bind propagation when nested mounts are needed

Normally bind mounts use private propagation. If a workload needs to see new mounts created inside a mount point or needs to share mount events between the host and container, you may need to configure bind propagation.

Common modes include:

- **private:** does not propagate mount events to the other side.
- **rprivate:** recursive private for submounts.
- **shared:** allows propagating mount events between peer mounts.
- **rshared:** recursive shared.
- **slave/rslave:** receives events from the master side without propagating them back the same way.

Example syntax with `-v`:

~~~bash
docker run --rm \
  -v /mnt/host-mounts:/mnt/host-mounts:rshared \
  mount-aware-app:1.0
~~~

Bind propagation is an advanced topic, usually tied to mount management systems, storage plugins, or workloads needing to mount filesystems inside a container. Do not enable `shared`/`rshared` just to fix ordinary read/write errors. Use the narrowest propagation that satisfies requirements and verify on a Linux host because support varies by platform.

## 17. Risks of mounting sensitive paths

Bind mounts can extend a container's reach into the host. Some examples require special caution:

| Source Path | Risk |
|---|---|
| Entire `/` filesystem | Container can read or modify many host areas if permissions allow |
| User home directory | Can expose SSH keys, cloud credentials, browser data, or personal files |
| `/etc` | Can expose or modify system configuration |
| `/var/run/docker.sock` | Can allow controlling the Docker daemon and creating highly privileged containers |
| Directory containing secrets | Credentials can be read or copied into logs/images |
| Shared data directory | A buggy container can modify or delete another application's data |

Do not mount the Docker socket into a container unless the application genuinely requires daemon control and the risk has been accepted. Access to the Docker daemon is generally equivalent to very high administrative privileges on the host.

Apply the principle of least privilege:

1. Only mount the exact directory or file needed.
2. Prefer read-only.
3. Run the application with a non-privileged UID/GID when possible.
4. Do not mount a directory containing more secrets than needed.
5. Separate source paths by application and environment.
6. Restrict host filesystem access of the account running Docker.
7. Inspect mount configurations before running production containers.

## 18. Backups and data lifecycle

Bind mounts are not managed by Docker like volumes. The host filesystem is the underlying storage; removing a container does not automatically delete the source path. However, an application inside the container can delete or overwrite data at the source if the mount is writable.

Before using a bind mount for important data:

- Identify who owns the directory and who is permitted to write.
- Set up backups and retention at the host or storage system level.
- Test recovery capability, not just whether backups ran.
- Do not use the same directory as a source for multiple environments if data needs isolation.
- Consider volumes or dedicated storage if you need lifecycle and backup management through Docker tooling.

Containers can be recreated while bind mount data remains on the host. This is an advantage when redeploying applications, but it also means removing a container is not a data deletion operation. If data needs to be cleaned up, do so separately according to storage policy and verify the exact source path before deleting.

## 19. Troubleshooting bind mount errors

When a mount does not behave as expected, check in order:

1. Is the Docker CLI connected to the right daemon/context?
2. Does the source path exist on the machine running the daemon?
3. Is the source a file or directory, matching the application's expectations?
4. Is the target path inside the container correct?
5. Is the source obscured by a symlink or another path?
6. Is the mount unexpectedly read-only?
7. Does the process UID/GID have read/write permissions?
8. Is SELinux or a host security mechanism blocking access?
9. Is Docker Desktop sharing the source path?
10. Is the application writing to the right target path?

Inspection commands:

~~~bash
docker inspect --format '{{json .Mounts}}' my-container
docker exec my-container id
docker exec my-container ls -ld /app/data
~~~

On a Linux host:

~~~bash
realpath /srv/my-app/data
stat -c '%u:%g %a %n' /srv/my-app/data
findmnt /srv/my-app/data
~~~

Common errors:

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `bind source path does not exist` | Source path not created yet or wrong path | Create the right path, resolve it, and use `--mount` |
| Application sees an empty directory | Mount obscures image contents or source is empty | Check source contents and target |
| Permission denied | UID/GID, mode, ACL, or SELinux disallows access | Check container user and host permissions |
| Created files belong to an unfamiliar UID | Container runs under a different UID than host | Configure matching UID/GID or ownership |
| Wrong directory mounted | Wrong working directory or path variable | Use absolute paths and check `realpath` |
| Local files missing on remote daemon | Source is looked up on the remote host | Sync files to the daemon host or use artifacts |
| Docker Desktop reports path sharing error | Directory/drive not shared yet | Check file sharing settings and host permissions |
| Read-only filesystem | Mount is declared `readonly` | Determine if mount needs writes; only remove `readonly` with reason |
| SELinux blocks access | Incompatible label | Check audit logs and relabel within appropriate scope |

## 20. Practicing safe bind mounts

### Step 1: Create a dedicated data directory on the host

Linux/macOS:

~~~bash
mkdir -p "$PWD/lab-data"
printf '%s\n' 'created on host' > "$PWD/lab-data/input.txt"
SOURCE_PATH="$(cd "$PWD/lab-data" && pwd)"
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force -Path .\lab-data | Out-Null
Set-Content -Path .\lab-data\input.txt -Value "created on host"
$sourcePath = (Resolve-Path .\lab-data).Path
~~~

### Step 2: Attach the directory to a container

Linux/macOS:

~~~bash
docker run --rm \
  --mount "type=bind,source=$SOURCE_PATH,target=/data" \
  alpine:3.20 \
  ls -la /data
~~~

PowerShell:

~~~powershell
docker run --rm --mount "type=bind,source=$sourcePath,target=/data" alpine:3.20 ls -la /data
~~~

### Step 3: Verify changes from the container

~~~bash
docker run --rm \
  --mount "type=bind,source=$SOURCE_PATH,target=/data" \
  alpine:3.20 \
  sh -c 'echo written-from-container > /data/output.txt'
~~~

Check on the host:

~~~bash
cat "$SOURCE_PATH/output.txt"
~~~

`output.txt` appears on the host because the container wrote directly into the mounted source path.

### Step 4: Test read-only

~~~bash
docker run --rm \
  --mount "type=bind,source=$SOURCE_PATH,target=/data,readonly" \
  alpine:3.20 \
  sh -c 'cat /data/input.txt; touch /data/should-fail.txt'
~~~

The `touch` command should fail because the mount is read-only. If an application does not need to write to the source, read-only limits the container's impact.

### Step 5: Verify data and clean up

Check files on the host, then remove the lab directory when no longer needed:

~~~bash
rm -rf "$SOURCE_PATH"
~~~

Only run the delete command after confirming `SOURCE_PATH` points to the exact lab directory just created. Do not substitute an unverified value for the path variable.

## 21. Checklist before using bind mounts in production

Before deploying, confirm:

- The source path is an absolute path and exists on the host running the Docker daemon.
- The path has been canonicalized and falls within the permitted data area.
- The source matches the required type (file or directory).
- Only the smallest necessary data area is mounted.
- The target path does not accidentally obscure mandatory files in the image.
- The mount is read-only if the application only needs to read.
- UID/GID and permissions match the user running inside the container.
- SELinux labels and Docker Desktop file sharing are properly configured if required by the platform.
- Full host filesystems, home directories, secret directories, or the Docker socket are not mounted arbitrarily.
- Compose uses explicit source paths and appropriate `create_host_path` settings.
- The Docker context/remote daemon has been confirmed.
- Data has backups and a restore procedure.
- Write and delete permissions on the source are restricted to application needs.
- Mount configurations are inspected and stored in reproducible deployment workflows.

## Conclusion

A bind mount directly connects a file or directory on the host to a target inside a container. It is suitable for sharing source code, configuration, and input/output data, while also allowing the container to affect the host filesystem according to granted permissions. Use verified absolute paths, prefer `--mount` to catch missing source paths, choose read-only when possible, manage UID/GID, and mount only the exact directories needed. When using Compose, Docker Desktop, or a remote daemon, always identify which machine owns the source path and how the platform shares filesystems. Narrow path selection, least privilege, and clear backups keep bind mounts safe, inspectable, and operable long-term.
