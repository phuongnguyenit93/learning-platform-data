# Configs and Secrets

## Verifying Target Paths, Access Permissions, and Actual UID or GID Support

In Docker Compose, applications can receive configuration files via **configs** and sensitive data via **secrets**. Both are typically presented as files appearing at defined paths inside a container. However, declaring a **target**, or adding **uid**, **gid**, and **mode** in Compose YAML, **does not automatically prove** that the application process can open that file with the exact permissions you intended.

A classic failure: a container runs as a non-root user, the secret file is mounted at **/run/secrets/api_token**, Compose reports no configuration error, yet the application receives **Permission denied**. Another failure: Docker mounts the file successfully at **/etc/myapp/settings.ini** while the application tries to read **/etc/myapp/config.ini**, resulting in **No such file or directory**. Neither failure can be solved by changing network ports or restarting the container repeatedly; you must inspect the **exact path**, **actual read permissions**, and **process UID/GID**.

This lesson belongs to the **Configs and secrets** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module's overall goal is to declare and operate reproducible multi-container stacks using services, networks, volumes, environment variables, healthchecks, and dependencies, while handling persistent data, secrets, and runtime issues. Within this lesson, we focus on **how files reach the container and whether the process can actually read them**, especially when local Docker Compose uses host source files.

### 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **source**, **target**, resource name, and actual file paths on the host/container.
2. Read and write short/long syntax accurately for **configs** and **secrets**.
3. Predict default paths: secrets typically sit at **/run/secrets/<secret-name>**; configs on Linux default to **/<config-name>**, unless a custom target is declared.
4. Understand **UID**, **GID**, **mode**, and the filesystem conditions that allow a process to read a file.
5. Distinguish **what can be described in the Compose Specification** from **actual support in local Docker Compose**, especially for resources backed by host files.
6. Inspect **effective UID/GID**, owner, mode, existence, and **actual ability to open the file** from inside the container without disclosing secrets.
7. Troubleshoot missing files, permission denied, wrong targets, directory permissions, and incompatible host permissions.
8. Choose safe permission solutions instead of rushing to run every service as root or making secrets world-readable.

### 2. Three Configuration Layers to Distinguish

~~~mermaid
flowchart LR
    File["Source file on host<br/>./secrets/api_token.txt"] --> Resource["Compose resource<br/>secrets.api_token"]
    Resource --> Mount["Target path<br/>/run/secrets/api_token"]
    Mount --> Process{"Does process UID/GID<br/>have read permission?"}
    Process -->|"Yes"| Ready["Application uses secret"]
    Process -->|"No"| Denied["Permission denied"]
    App["App looks at another path"] --> Missing["No such file or directory"]
~~~

Configuration example:

~~~yaml
services:
  api:
    image: example/api:dev
    secrets:
      - source: api_token
        target: /run/secrets/api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

Here:

- **./secrets/api_token.txt** is the **host source file**; relative paths are resolved relative to the Compose file in standard configurations.
- **api_token** under top-level **secrets** is the **logical resource name** referenced by the service.
- **source: api_token** links the service to the declared resource.
- **target: /run/secrets/api_token** is the **destination path in the container filesystem**.
- **The application process** must open **/run/secrets/api_token** directly; it will not automatically find the host file at **./secrets/api_token.txt**.

**Right target yet unreadable** and **target differing from the path the app expects** are two different error classes. Check them separately.

### 3. Comparing Configs, Secrets, env_file, and Volumes

| Mechanism | Purpose | How App Receives Data | Operational Notes |
|---|---|---|---|
| **configs** | **Non-sensitive** config files, e.g., proxy settings or feature flags | File mounted at **target** | Verify path, read permissions, and how updates apply when source changes |
| **secrets** | Delivers **sensitive** data to granted services | File at **target**, typically **/run/secrets/...** | Never log contents; local source files still need protection |
| **env_file** | Loads runtime environment variables for a service | Variables in the process environment | Does not automatically become a secret file; can leak via inspect/logs |
| **environment** | Declares environment variables directly or via interpolation | Process environment | Unsuitable for printing or storing secrets in YAML |
| **volumes / bind mounts** | Persists data or mounts files/directories | Filesystem at mount point | Ownership/mode, data, and lifecycle require separate management |

**Configs are not secrets.** A file holding hostnames, timeouts, and public routes may suit configs. Passwords, tokens, and private keys should go through secrets mechanisms matching your environment and organizational policy.

**Secrets in local Docker Compose do not mean a centralized cryptographic vault.** When declaring **file: ./secrets/api_token.txt**, the data still exists as a source file on the host and is mounted into the container per Compose's implementation. Anyone with read access to the source file or control over the Docker Engine can have a path to access the data. Host permissions, secure backups, avoiding secret commits, auditing, and rotation workflows remain necessary.

### 4. Short Syntax and Default Paths

#### 4.1. Secrets: Default Path

~~~yaml
services:
  api:
    image: example/api:dev
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

On standard Linux containers, the service receives the file at:

~~~text
/run/secrets/api_token
~~~

The destination filename comes from the **secret resource name** when using short syntax. The application can receive the path via an environment variable holding only the **path**:

~~~yaml
environment:
  API_TOKEN_FILE: /run/secrets/api_token
~~~

The application must actively **read the file contents at that path**. Docker Compose does not automatically convert a secret into an environment variable containing the token.

#### 4.2. Configs: Default Path Differs from Secrets

~~~yaml
services:
  api:
    image: example/api:dev
    configs:
      - app_settings

configs:
  app_settings:
    file: ./config/app.ini
~~~

With Linux containers, short syntax for configs defaults to a path such as:

~~~text
/app_settings
~~~

**Do not mistake this for /run/secrets/app_settings.** The default path for configs differs from secrets. Because **/<config-name>** is rarely where an application expects its config, declaring an explicit target for configs makes documentation and deployment clearer.

In Windows container environments, default mount locations follow different conventions. The examples and lab below use **Linux containers**.

#### 4.3. Long Syntax: Target and Permission Metadata

~~~yaml
services:
  api:
    image: example/api:dev
    configs:
      - source: app_settings
        target: /etc/myapp/app.ini
        uid: "10001"
        gid: "10001"
        mode: 0440
    secrets:
      - source: api_token
        target: /run/secrets/api_token
        uid: "10001"
        gid: "10001"
        mode: 0440

configs:
  app_settings:
    file: ./config/app.ini

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

| Field | Meaning in Configuration Model | What Needs Verification |
|---|---|---|
| **source** | Resource name under top-level **configs** or **secrets** | Resource exists, exact name |
| **target** | Destination mount path inside container | App opens exact path, parent directory appropriate |
| **uid** | Desired owner UID of the granted file inside container | Is it supported and actually applied by the runtime/resource source? |
| **gid** | Desired group owner GID | Does the process's group have read permission? |
| **mode** | File permission bits expressed in octal, e.g., **0440** | What is the actual mode after mount? Is it constrained by mount behavior? |

**Important:** The fact that YAML can express **uid**, **gid**, and **mode** does not mean local Docker Compose will change ownership or mode on **file-backed configs/secrets**. On local deployments using bind mounts from host files, these attributes **are not fully implemented as a mechanism to remap UID/GID or chmod source files**. Measure the actual owner/mode inside the container and attempt to open the file as the application user. Never rely on the values written in YAML as sole proof.

**mode: 0440** expresses the intent "owner and group may read; no write access." Write bits on a secret are not a writable guarantee enforced by Compose; secrets must be treated as read-only data. With bind mounts, actual permissions and attributes are also affected by the source file, driver, host OS, and filesystem sharing mechanism.

### 5. UID, GID, Mode, and File Readability

On Linux systems:

- **UID (User ID):** numeric ID identifying the file's owner and the user a process runs under.
- **GID (Group ID):** numeric group ID; a process can have a primary group and supplementary groups.
- **Mode:** read/write/execute bits for owner, group, and others; displayed e.g. as **0644**, **0600**, **0440**.
- **Directory traversal:** to open a file at a path, the process must traverse parent directories with required access permissions. A file with read bits but untraversable parent directories can still fail to open.
- **ACLs, user namespaces, and filesystem backends:** can produce behavior different from checking only the three traditional UNIX permission bit groups.

Example modes (for regular files):

| Mode | Owner | Group | Others | Suitable Scenario |
|---|---|---|---|---|
| **0644** | Read/write | Read | Read | Non-sensitive config file in a controlled environment |
| **0600** | Read/write | None | None | Secret dedicated to the exact owner |
| **0640** | Read/write | Read | None | Secret for an explicitly authorized group |
| **0440** | Read | Read | None | Intended for files read-only by owner/group |
| **0400** | Read | None | None | Intended for files read-only by owner |

For example, **0640** does not guarantee the application user can read the file if it is **neither the owner** nor **a member of the owning group**. In Linux containers, declaring:

~~~yaml
user: "10001:10001"
~~~

typically makes the main process run with those effective UID/GID values. Yet if the mounted secret source file has **an owner UID other than 10001 and mode 0600**, the non-root process can hit **EACCES / Permission denied**. Adding **uid: "10001"** in YAML is not enough to change a file-backed file's owner in a local deployment that does not support remapping.

Conversely, a container running as root can read many files that a non-root process cannot. **Testing as root and concluding a non-root app will be able to read is a mistake.** With rootless Docker, user namespaces, and complex host permissions, even how root observes permissions must be verified in practice.

### 6. Distinguishing Target Errors from Permission Errors

Verification should be split into two independent steps:

1. **Is the file at the exact path the application expects?** Check path, existence, and object type (file vs. directory).
2. **Can the application user actually open and read the file?** Try opening the file using the real process's effective UID/GID.

| Result | Common Cause | Next Step |
|---|---|---|
| **FileNotFoundError / ENOENT** | Target differs from app path, resource not assigned to service, container not updated | Match **source/target**, path variables, and service config |
| **PermissionError / EACCES** | Owner/mode/ACL/namespace, or missing parent directory traversal permission | Check actual UID/GID, file/dir modes, file-backed source, and host policy |
| **IsADirectoryError** | Destination is a directory instead of a file, or mount source is the wrong type | Check source file, target path, and mount configuration |
| **Readable yet wrong contents** | Wrong file mounted, stale file, unrotated secret, or cached value in app | Verify source name, config version, and update workflow |
| **Root can read, appuser cannot** | Permissions do not match runtime user | Fix permissions/ownership at source or use a supported grant mechanism |
| **YAML valid yet app still fails** | Compose validates structure only; runtime paths/permissions are separate | Use an in-container probe, app logs, and check source data |

**In particular:** **docker compose config --quiet** validates the effective configuration, **not whether the process can open the secret**. Likewise, a healthcheck probing only an HTTP port may pass while an endpoint needing the secret still fails.

### 7. Lab: Inspecting Target Paths and Permissions as Root vs. Non-Root

We will build a self-contained lab with two services, **root_probe** and **app_probe**. Both are built from the same Python Dockerfile and receive **the same two resources**:

- **Config**: file **config/app.ini** mounted at **/etc/lesson/app.ini**.
- **Secret**: file **secrets/service_token.txt** mounted at **/run/secrets/service_token**.

The difference is that **root_probe runs as UID 0**, while **app_probe runs as UID/GID 10001**. Both print filesystem metadata and file-open test results **without printing the secret content**. That lets you directly observe whether declared metadata actually creates matching permissions on your Docker Engine.

#### 7.1. Prepare the Environment and Directory

You need a running Docker Engine and Docker Compose v2 plugin, ability to pull **python:3.12-slim**, a terminal, and an editor. The lab uses **Linux containers**, publishes no ports, and needs no inter-service network.

~~~bash
docker version
docker compose version
docker info
~~~

Create the directory:

~~~text
compose-permission-lab/
├── compose.yaml
├── .gitignore
├── config/
│   └── app.ini
├── secrets/
│   └── service_token.txt
└── probe/
    ├── Dockerfile
    └── probe.py
~~~

All subsequent **docker compose** commands are run from **compose-permission-lab**, where **compose.yaml** lives.

Create **config/app.ini**:

~~~ini
[app]
name = permission-lab
mode = local
log_level = info
~~~

Create **secrets/service_token.txt** (illustrative value only, not a real token):

~~~text
lab-only-token-not-for-production
~~~

Create **.gitignore**:

~~~gitignore
secrets/
.env
~~~

**Secret files must not be put into Git.** Having **.gitignore** is insufficient if a file was ever committed earlier; inspect repo history and follow credential rotation if a leak occurred. The lab config file is non-sensitive and may be tracked in version control per project policy.

On Linux/WSL with a filesystem supporting POSIX permissions, set up an easily observable case:

~~~bash
chmod 0644 ./config/app.ini
chmod 0600 ./secrets/service_token.txt
ls -l ./config/app.ini ./secrets/service_token.txt
~~~

**Never run chmod 0777 or chmod 0644 on a secret just to "quickly fix" Permission denied.** Those chmod commands above apply only to the **two created lab files**. On Windows with Docker Desktop, permission/owner representation of files shared into Linux containers can differ from a native Linux host; if results differ from native Linux, still rely on metadata/open-file measurements to draw conclusions for your runtime.

#### 7.2. Write a Non-Disclosing Inspection Program

Create **probe/probe.py**:

~~~python
import json
import os
import stat
import sys
import time
from pathlib import Path


TARGETS = {
    "config": Path("/etc/lesson/app.ini"),
    "secret": Path("/run/secrets/service_token"),
}


def inspect_file(label: str, path: Path) -> None:
    result = {
        "name": label,
        "target": str(path),
        "effective_uid": os.geteuid(),
        "effective_gid": os.getegid(),
        "exists": False,
        "readable": False,
    }

    try:
        metadata = path.stat()
        result["exists"] = True
        result["is_file"] = stat.S_ISREG(metadata.st_mode)
        result["owner_uid"] = metadata.st_uid
        result["owner_gid"] = metadata.st_gid
        result["mode"] = format(stat.S_IMODE(metadata.st_mode), "04o")
    except OSError as exc:
        result["stat_error"] = type(exc).__name__
        print(json.dumps(result), flush=True)
        return

    try:
        with path.open("rb") as stream:
            first_byte = stream.read(1)
        result["readable"] = True
        result["nonempty"] = bool(first_byte)
    except OSError as exc:
        result["open_error"] = type(exc).__name__

    # Do not print config or secret contents.
    print(json.dumps(result), flush=True)


def inspect_targets() -> None:
    print(
        json.dumps({
            "process_uid": os.geteuid(),
            "process_gid": os.getegid(),
            "groups": os.getgroups(),
        }),
        flush=True,
    )
    for label, path in TARGETS.items():
        inspect_file(label, path)


if __name__ == "__main__":
    inspect_targets()
    if "--once" not in sys.argv:
        while True:
            time.sleep(60)
~~~

Program behavior:

- Uses **os.geteuid**, **os.getegid**, and **os.getgroups** to identify process privileges.
- Uses **path.stat()** to observe the owner UID/GID and mode actually seen by the container.
- Uses **path.open("rb")** to read **one byte** to verify real access, **never logging that byte**.
- Reports **FileNotFoundError**, **PermissionError**, or other filesystem errors by exception name.
- Keeps the container alive unless **--once** is passed so we can run **docker compose exec**; **--once** prints once and exits.

**Never replace this check by logging the entire secret file or printing all environment variables.** In real operations, sensitive data can flow into log aggregation, issues, and observability systems.

Create **probe/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /opt/probe

# Pre-create parent directory for the config target.
RUN mkdir -p /etc/lesson

COPY probe.py /opt/probe/probe.py

CMD ["python", "-u", "/opt/probe/probe.py"]
~~~

We create **/etc/lesson** before mounting so the config destination path is clear. Do not try **RUN chown /run/secrets/service_token** in the Dockerfile: the secret file is mounted **only at container runtime**, so image build steps cannot change ownership of a runtime-granted file.

#### 7.3. Compose Declaration

Create **compose.yaml**:

~~~yaml
name: compose-permission-lab

services:
  root_probe:
    build:
      context: ./probe
    user: "0:0"
    configs:
      - source: app_config
        target: /etc/lesson/app.ini
        uid: "10001"
        gid: "10001"
        mode: 0440
    secrets:
      - source: service_token
        target: /run/secrets/service_token
        uid: "10001"
        gid: "10001"
        mode: 0440

  app_probe:
    build:
      context: ./probe
    user: "10001:10001"
    configs:
      - source: app_config
        target: /etc/lesson/app.ini
        uid: "10001"
        gid: "10001"
        mode: 0440
    secrets:
      - source: service_token
        target: /run/secrets/service_token
        uid: "10001"
        gid: "10001"
        mode: 0440

configs:
  app_config:
    file: ./config/app.ini

secrets:
  service_token:
    file: ./secrets/service_token.txt
~~~

There are only two source files under **config/** and **secrets/**; both the root and non-root services receive them at the same **target** inside each container's own filesystem namespace.

**Why specify uid/gid/mode = 10001/10001/0440?** To test the gap between **desired values in YAML** and **actual owner/mode**. In local Docker Compose, file-backed configs/secrets may be implemented via bind mounts and **do not apply UID/GID/mode as expected from long syntax**. This is an **experiment to observe**, not an example guaranteeing non-root can read the secret just by adding those three fields.

**Why do both services use the same resources?** For a controlled comparison: target locations match, while effective process UID/GID differ. Results can vary across Docker Engine, Docker Desktop, userns/rootless, and actual source file permissions. Trust **runtime tests**, not guesses from YAML.

#### 7.4. Run and Read Results

~~~bash
docker compose config --quiet
docker compose config --services
docker compose up -d --build
docker compose ps -a
docker compose logs --tail=30 root_probe app_probe
~~~

Expect **config --quiet** to succeed and **config --services** to list **root_probe** and **app_probe**. Both containers print metadata and file-read status, then stay alive in the **sleep** loop.

Verify directly:

~~~bash
docker compose exec -T root_probe python /opt/probe/probe.py --once
docker compose exec -T app_probe python /opt/probe/probe.py --once
~~~

Illustrative **example output shape** (not fixed UID/mode values across every environment):

~~~json
{
  "name": "secret",
  "target": "/run/secrets/service_token",
  "effective_uid": 10001,
  "effective_gid": 10001,
  "exists": true,
  "readable": false,
  "owner_uid": 1000,
  "owner_gid": 1000,
  "mode": "0600",
  "open_error": "PermissionError"
}
~~~

Exact results depend on the source file and how your Docker Engine mounts it. If the file creator had UID **10001**, or the host filesystem provides permissions differently, app_probe may be able to read it. **Being readable alone also does not prove Compose applied your declared uid/gid**; compare owner/mode before and after to verify your backend's actual behavior.

Questions to answer:

1. Do both services see **/etc/lesson/app.ini** and **/run/secrets/service_token**?
2. Does **effective_uid** of root_probe and app_probe differ as declared in **user**?
3. Are **owner_uid**, **owner_gid**, and **mode** of the mounted files equal to **10001, 10001, 0440** as desired?
4. Can app_probe **open()** both the config and the secret? If not, what is the error name?
5. Can root_probe read a file that app_probe cannot? If so, why can't you use root_probe's result to conclude app_probe will work?

### 8. Real-World Support for UID/GID/Mode: What You Can and Cannot Rely On

This is the core of the lesson. The **Compose Specification** lets you describe **uid**, **gid**, and **mode** in long syntax. Yet actual behavior depends on the resource type and backend:

| Context | Accurate Understanding | Needs Verification |
|---|---|---|
| **Local Docker Compose + file config:** **configs.app_config.file** | Compose may mount host files; UID/GID/mode requests are not fully enforced as metadata of a standalone config | In-container owner/mode and read test as actual user |
| **Local Docker Compose + file secret:** **secrets.service_token.file** | File-backed secrets typically rely on bind mounts; do not assume **uid/gid/mode** are remapped/chmodded per YAML | Source file, mount, effective UID/GID, read access |
| **Resources managed by a system supporting per-grant permissions** | A runtime/orchestrator may handle ownership/mode differently | Backend/version docs and runtime testing |
| **File source on Windows/macOS via Docker Desktop** | File-sharing/permission rules can differ from native Linux | stat/open results inside the Linux container, not guesses from host UI |
| **Rootless Docker or userns-remap** | In-container UIDs may map to different host UIDs | Owner/mapping, open permissions, and filesystem backend |

**Never assume:** "I added **uid: "10001"**, so the secret is definitely owned by 10001." With file-backed secrets in local Compose, that is not a reliable guarantee.

**Never assume:** "I added **mode: 0440**, so anyone in group 10001 can read it." If the actual GID differs or the host/backend handles permissions differently, the app can still get **Permission denied**.

**Never assume:** "docker compose config --quiet succeeded, so UID/GID and mode are enforced." That command validates configuration, not runtime filesystem checks.

**Never assume:** "Root can read it, so non-root can too." Permissions must be tested under the exact account running the application.

For both secrets and configs, read-only mounts restrict writes through the mount, yet **read-only does not mean readable**. A file can be read-only at the mount level while still lacking **read** permission for the application's UID.

### 9. Resolving Permission Denied Without Weakening Security

If **app_probe** or a real service reports **Permission denied**, pick a solution suited to the data type and platform:

**Step A — check right file, right service.** Confirm **source** points to the right resource; **target** matches the path the app reads; the service was granted the resource. If the source is on the host, check the source file and real access permissions.

**Step B — verify the runtime user.** Inspect **user:** under the service, Dockerfile **USER**, whether the entrypoint switches users on its own, supplementary groups, and **os.geteuid/getegid** inside the process.

**Step C — measure instead of guessing.** Use **stat**, **open()**, or a controlled check. Testing as root is typically only for distinguishing target errors from permission errors, **not a long-term operational fix**.

**Step D — grant least privilege via mechanisms actually supported.** On native Linux, if the source file and group are within your management scope, organize read access around an **actually verified UID/GID**; secret files should still remain minimally readable, such as owner-only or an authorized group. If your runtime supports native secret ownership, use that feature. In complex environments, consider a controlled init step reading the secret from its mount and placing it in temporary storage with proper owner/mode before dropping process privileges — designed carefully to avoid leaking secrets into image layers, logs, environment variables, or unintended storage.

**Step E — verify end-to-end.** After changes, recreate the service if needed to apply updated mount configs, test reading the file as the right user, and exercise the application feature that actually uses the secret.

**Shortcuts you should never take "to make it fast":**

- **chmod 777 secrets/service_token.txt** or making secrets publicly readable.
- Changing the whole application container to **root** without evaluating privilege risks.
- **COPYing the secret into Dockerfile** or putting tokens in **build.args** to dodge mount errors.
- Printing the raw secret via **cat**, **docker compose logs**, or an HTTP endpoint to verify it exists.
- Relying on UID/GID declared in Compose YAML without runtime verification.

If the source file was ever stored in Git or logs, fixing chmod will not make the token safe again. Handle exposure/rotation according to incident procedures.

### 10. Verifying a Wrong Target Path Through a Controlled Change

In the lab, **probe.py** looks for the config at:

~~~python
Path("/etc/lesson/app.ini")
~~~

Suppose you change **app_probe's target** in Compose:

~~~yaml
configs:
  - source: app_config
    target: /etc/lesson/settings.ini
    uid: "10001"
    gid: "10001"
    mode: 0440
~~~

without **changing probe.py**. After applying:

~~~bash
docker compose config --quiet
docker compose up -d --force-recreate app_probe
docker compose exec -T app_probe python /opt/probe/probe.py --once
~~~

Expect the program to report **/etc/lesson/app.ini** not found. Yet the config resource was actually mounted as **/etc/lesson/settings.ini**. This is a **target vs. application path mismatch**, not missing read permission on the right file.

There are two fixes:

1. Restore **target: /etc/lesson/app.ini** to match the current code; or
2. Update the application to use **/etc/lesson/settings.ini**, rebuild the image, and update the container.

Pick the option matching your runtime conventions. Never add **chmod** to fix **FileNotFoundError** when the application is opening the wrong path.

Similarly for secrets, if you change target to **/run/secrets/token_v2** while the app still opens **/run/secrets/service_token**, the system may start up while features needing the token fail. Always pass the **token path** as explicit configuration, such as **SERVICE_TOKEN_FILE=/run/secrets/service_token**, and check the file at that exact path at runtime.

**After the experiment, restore Compose to the original target** and run **docker compose up -d app_probe** to continue with a consistent configuration.

### 11. Changing Source Files, Runtime Updates, and Lifecycles

Sources for file-backed configs/secrets live on the host:

~~~yaml
configs:
  app_config:
    file: ./config/app.ini

secrets:
  service_token:
    file: ./secrets/service_token.txt
~~~

If the source file content changes, whether a container with an active mount sees the change depends on the mount mechanism, how the file was replaced, and how the application reads data. Some applications **read configs/secrets only at startup**, so even if file bytes changed, the process keeps using the previously loaded version. Also, atomic-rename replacements and file-sharing backends can affect inode/mount visibility.

**Safe update workflow**:

1. Generate/rotate the new value in a protected secret source.
2. Verify file permissions, source path, and distribution plan.
3. Reapply Compose config or recreate the service as required by the runtime.
4. Check **target**, owner/mode, and readability as the application user.
5. Verify actual application behavior uses the new value, not merely that the file exists.
6. Revoke the old token per policy once cutover is confirmed.

**docker compose restart** only restarts the existing container; it is not a mechanism guaranteeing fresh mounts or applying Compose YAML changes. For target/resource changes, **docker compose up -d** so Compose evaluates recreation is more appropriate. When you need to guarantee a fresh container in a lab, **--force-recreate** can be used, though avoid applying it blindly on systems serving traffic or holding state.

### 12. Reading Metadata and Permissions Without Exposing Secrets

Useful verification commands, depending on whether the container image includes the corresponding tools:

~~~bash
docker compose ps -a
docker compose logs --tail=30 app_probe
docker compose exec -T app_probe id
docker compose exec -T app_probe ls -l /etc/lesson/app.ini /run/secrets/service_token
~~~

**ls -l** shows metadata, yet **is not an actual file-open test**. The lab provides Python to check more accurately:

~~~bash
docker compose exec -T app_probe python /opt/probe/probe.py --once
~~~

To check existence alone without touching contents:

~~~bash
docker compose exec -T app_probe python -c "from pathlib import Path; p=Path('/run/secrets/service_token'); print(p.exists(), p.is_file())"
~~~

**exists=True** still does not prove readability. To verify readability, use a program that catches **PermissionError**, reads one byte, and **does not log that byte**.

Never paste **docker compose config** output into issues without reviewing it first: YAML can include source paths, interpolated variables, passwords accidentally placed in environment, or sensitive organizational details. Even metadata output needs review under security policy.

### 13. Real-World Scenario: Non-Root Service Needing a Secret at a Fixed Path

Suppose an HTTP API runs under least privilege:

~~~yaml
services:
  api:
    image: example/orders-api:1.0
    user: "10001:10001"
    environment:
      API_TOKEN_FILE: /run/secrets/orders_token
    secrets:
      - source: orders_token
        target: /run/secrets/orders_token
        uid: "10001"
        gid: "10001"
        mode: 0440

secrets:
  orders_token:
    file: ./secrets/orders_token.txt
~~~

This is a **syntax example**, not a self-running stack: you must substitute a real artifact for **image**, provision the secret file, and ensure the app reads **API_TOKEN_FILE**. **Checks needed before production use**:

- Does the container actually run as UID/GID **10001**, or does the entrypoint drop/change groups?
- Does **/run/secrets/orders_token** exist?
- Are runtime owner/mode as expected, or do they reflect the host file?
- Can effective user **10001** actually open the file?
- Does the app open the file at startup or re-read it when the token changes?
- If the token is unreadable, does the healthcheck accurately detect failure of the token-dependent capability?
- Is the source file protected, backed up/rotated, and excluded from Git/logs?

None of those questions are answered merely by the three **uid/gid/mode** lines. With local Compose file-backed resources, **actual support must be verified on the target deployment environment itself**.

### 14. Config Targets, Secret Targets, and Host Paths

Avoid four common confusions:

**Confusion 1 — using the host path inside application code.**

~~~yaml
secrets:
  orders_token:
    file: ./secrets/orders_token.txt
~~~

**./secrets/orders_token.txt** is on the **host**. The application inside the container does not automatically see the file at that path. It sees the file at the **target** granted by Compose, e.g., **/run/secrets/orders_token**.

**Confusion 2 — assuming configs also live under /run/secrets.** With config short syntax, Linux defaults may be **/<config-name>**. Choose **target: /etc/myapp/app.ini** if the application expects that path.

**Confusion 3 — declaring a top-level resource without granting it to the service.** Writing only:

~~~yaml
secrets:
  orders_token:
    file: ./secrets/orders_token.txt
~~~

without:

~~~yaml
services:
  api:
    image: example/orders-api:1.0
    secrets:
      - orders_token
~~~

does not grant the secret to **api** merely because the resource exists at the top level.

**Confusion 4 — pre-creating a file in the image and assuming it will not be shadowed.** When mounting a config/secret to a target matching a file already in the image, the mounted content is visible at that target at runtime and can shadow the packaged file. Choose intentional paths and avoid mounting over uncontrolled system or user locations.

### 15. Common Troubleshooting by Symptom

| Symptom | Possible Cause | Right Fix |
|---|---|---|
| **No such file or directory** when app reads secret | Wrong target, wrong app path, service not granted secret | Check **source**, **target**, app path, service name, and effective config |
| **Permission denied** for non-root app | Effective UID/GID/mode disallows opening file | Measure **geteuid/getegid/stat/open**; fix source permissions or use a supported secret grant mechanism |
| **Wrote uid/gid=10001 yet file still has different owner** | Local Compose file-backed mounts do not remap UID/GID as expected | Do not rely on YAML; inspect backend and pick a supported permission solution |
| **Set mode 0440 yet actual mode differs** | Permissions reflect source file/backend; config metadata not enforced as assumed | Inspect actual file; never fix with chmod 777 |
| **Root can open, non-root fails** | Permissions not granted to app user | Test with the exact user; apply least privilege |
| **docker compose config --quiet succeeds yet app fails** | Schema validation does not test runtime filesystem or permissions | Inspect mounts/paths and run an in-container probe |
| **Secret mounted yet app still uses old token** | App caches at startup or mount did not update as expected | Define rotation/recreate/reload workflow and verify app behavior |
| **Source config not found on host** | Wrong **file:** path or file missing/lacks permission | Check source file relative to Compose location, host permissions, and filename |
| **File appears as a directory** | Wrong mount source/target or pointing to a directory instead of a file | Check source object type and target before running |
| **Readable on Linux yet differs on Docker Desktop** | Different file-sharing, UID mapping, or permission rules | Verify on actual runtime; do not apply POSIX assumptions blindly |
| **Container starts yet secret-dependent endpoint fails** | Startup/healthcheck does not exercise the secret-dependent path | Design functional probes while preventing data leaks |
| **Secret exposed in CI logs** | Printing file contents, env output, or overly verbose debug logs | Stop logging values, revoke/rotate token, control logs/artifacts |
| **config/secret target cannot be mounted** | Target path conflict, missing permissions, read-only rootfs in image, or platform mount restriction | Check container creation error and image filesystem layout; pick a suitable path |

**Recommended troubleshooting sequence:**

1. Identify the **service**, **resource**, and **target path**.
2. Run **docker compose config --quiet**; verify that the resource is declared both at the top level and under the service.
3. Check whether the container is running with **docker compose ps -a** and inspect startup logs.
4. Under the exact runtime user, measure **UID/GID**, **stat** the target, and **attempt to open it for reading**.
5. If the file is missing, fix **target/source**; if permission is denied, fix the **permission-granting mechanism**; if the file is correct and readable yet the app fails, inspect application logic/rotation.
6. Re-verify after Compose applies the changes and record the verification method without disclosing the secret.

### 16. Platform Differences to Keep in Mind

**Standard Linux Docker Engine:** file-backed configs/secrets in local Compose may reflect the host file's ownership/permissions or how bind mounts are implemented. Changing UID/GID in YAML should not be assumed to have changed actual permissions.

**Rootless Docker / userns-remap:** UID/GID inside the container may map to different UID/GID values on the host. The owner displayed inside the container and the ability to open the file are affected by namespaces and host permissions. Do not blindly **chown** production source files to the container UID number without understanding the mapping.

**Docker Desktop on Windows/macOS:** host files may be shared into the Linux VM through a different filesystem backend, so stat/mode results do not necessarily match chmod on the host. Run the lab and verify at runtime instead of promising a fixed owner/mode across every machine.

**Runtimes/orchestrators other than local Docker Compose:** config/secret provisioning handled by a service manager may support uid/gid/mode differently. If the deployment environment differs from local Compose, read the documentation for that exact backend and run an equivalent test in the actual deployment environment.

**Local source files:** secret files still follow a host file lifecycle and are not automatically encrypted at rest or rotated. Having administrative access to Docker Engine is typically a strong privilege; restricting access to the Engine and host is an important part of the security model.

### 17. How Do Persistent Data, Networking, and Healthchecks Relate?

Although this lesson focuses on configuration files and secrets, a real stack may include PostgreSQL, Redis, an API, and a reverse proxy:

- A reverse proxy **config** can determine the upstream hostname/port. A wrong target prevents Nginx from loading its config; fixing DNS or publishing ports will not solve Nginx reading the wrong file.
- An API **secret** holds the DB password. If the file is mounted at the right path yet the API's UID lacks permission to open it, the API may start while DB-accessing endpoints fail; **depends_on: condition: service_healthy** for the DB will not fix the API's permissions.
- A database **volume** preserves data across container recreates, yet does not include a secret manager or reliable backup by default. Never run **docker compose down -v** to fix a secret **Permission denied** error.
- A **healthcheck** should measure functionality suited to its purpose. A check that only calls **/health** on the HTTP server may miss a token-reading failure on another endpoint; add appropriate integration tests or readiness checks without leaking secret data.
- **Networks** and aliases determine how services connect; they do not replace checking target paths and filesystem permissions.

For a stack to be reproducible, manage the **Compose schema**, **valid source paths on the host**, **image versions**, **runtime UID/GID**, and **secret provisioning workflow** as parts of the same deployment contract.

### 18. Practice Exercises

**Exercise A — Predict default targets.** For a Linux container, if a service declares:

~~~yaml
configs:
  - app_settings
secrets:
  - api_token
~~~

state the default paths of both resources. Suggested answer: the config is typically at **/app_settings**, and the secret is typically at **/run/secrets/api_token**. Do not confuse the two prefixes, and declare an explicit target when the application requires a stable path.

**Exercise B — Explain why uid/gid in YAML is not enough.** The lab declares **uid/gid: "10001"** and **mode: 0440** for the secret, yet **app_probe** cannot read it. List at least three hypotheses to check: actual owner/mode of the file-backed bind mount, actual process UID/GID, supplementary groups, host/namespace permissions, or target path. Identify the appropriate check using **os.stat** and **open()**.

**Exercise C — Distinguish a wrong target from wrong permissions.** Change the config target to **/etc/lesson/settings.ini** while keeping the probe opening **/etc/lesson/app.ini**. Predict the error type; compare it with the case where the target is right yet appuser is denied read access. Answer: the first case raises **FileNotFoundError** at the application path; the second raises **PermissionError** when opening the right path.

**Exercise D — Write configuration for an application.** A service needs a non-sensitive config at **/etc/orders/app.ini** and a token at **/run/secrets/orders_token**. Write the top-level resources, service long syntax, and an **ORDERS_TOKEN_FILE** variable holding the path. Explain why you still must verify read permissions for the application user.

**Exercise E — Critique a dangerous workaround.** When a non-root user cannot read a secret, a teammate suggests running **chmod 777** on the source file and committing the file to Git. State the consequences, how to detect leaks, and a least-privilege alternative.

**Exercise F — Verify the real application.** Suppose the probe reads the file successfully, yet the actual endpoint still reports authentication failed. List non-filesystem possibilities: the file holds the wrong credential, newlines or formatting characters, the database rotated its password, the app reads the wrong key, the token expired, or the app loads it only at startup. Do not print the token to check.

**Exercise G — Differences between local and CI.** The same Compose file works on one teammate's Linux machine yet fails on Docker Desktop. Explain why you should not draw conclusions from YAML alone, propose a runtime UID/GID/mode verification suite, and describe how to record results per platform.

**Exercise H — Tying into healthchecks.** An API has a healthcheck that only checks TCP 8000, while its core functionality must read **/run/secrets/api_token**. Why can the API report healthy yet still fail its business logic? Propose a safe integration test to confirm the token-using task without writing the secret to logs.

### 19. Pre-Deployment Stack Checklist

- [ ] I can distinguish host source files from container target paths.
- [ ] I know configs and secrets have different default paths on Linux.
- [ ] I declare resources at the top level **and** grant them to the right service.
- [ ] I do not use regular configs to store sensitive tokens/passwords.
- [ ] I do not put secrets into Dockerfiles, Git, build args, or logs.
- [ ] I have verified that the target is a file at the exact path the application reads.
- [ ] I know the application process's effective UID/GID and supplementary groups.
- [ ] I have observed the actual owner UID/GID/mode of the mounted file inside the container.
- [ ] I understand that file-backed configs/secrets in local Compose do not guarantee YAML-specified uid/gid/mode.
- [ ] I have tested **open()** as the application user, not only as root or by running **config --quiet**.
- [ ] I have evaluated host permissions, user namespaces, or Docker Desktop behavior when results differ from expectations.
- [ ] I do not use world-readable permissions or run the entire service as root as a default workaround.
- [ ] I know that changing source/target or rotating a secret may require reloading/recreating the application.
- [ ] I have confirmed that healthchecks/integration tests exercise the functional path needing the secret.
- [ ] I do not delete data volumes solely to troubleshoot secret/config errors.

At the end of the lab, if you no longer need the two probe containers:

~~~bash
docker compose down
~~~

This command cleans up only the lab project's containers and networks as configured; it **does not delete the two source files** in **config/** and **secrets/**. You must manage keeping or deleting those source files according to your project's security policy. The lab uses no named volumes; in real stacks, **do not add down -v** just to clear configurations, as you risk losing persistent data.

**Expected outcome:** You can verify exactly **where** configs/secrets are mounted, whether processes have **real read permissions**, and whether **uid/gid/mode** in YAML are supported as expected by your deployment environment. Instead of inferring from configuration, you use evidence from paths, metadata, effective UID/GID, and safe file-open tests to troubleshoot issues, protect secrets, and build reproducible Compose stacks.
