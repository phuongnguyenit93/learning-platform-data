# Setting File Permissions with COPY --chown and --chmod

## 1. Why Must File Permissions Be Designed at Image Build Time?

A Dockerfile may select a verified base image, run non-root, enable seccomp, and drop Linux capabilities. Yet if the application file lacks execute permissions, the program fails to start; if configuration files carry overly broad write permissions, an untrusted process can alter what the service loads into memory. **File ownership and permission bits are part of container security design**, not a last-minute arbitrary patch.

Consider this example:

~~~dockerfile
FROM alpine:3.20
WORKDIR /opt/app
COPY app.sh ./app.sh
USER 10001:10001
CMD ["./app.sh"]
~~~

The image builds cleanly, yet the script fails to run because the execute bit is missing. Fixing it via `RUN chmod -R 777 /opt/app` gets the program running while unnecessarily opening write and execute permissions.

Dockerfiles provide two useful flags on `COPY` for **Linux container builds**:

- **`--chown`**: specifies the owner UID and group GID for content copied into the image.
- **`--chmod`**: sets access permissions in octal mode as data is copied, avoiding a separate `RUN chmod` step for those files.

These two flags express intent right at packaging time: *who owns the application files, and which principal can read, write, or execute them*. Within the **Secure Dockerfiles** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module, they tie into protections spanning **image builds, SBOMs, registries, non-root/rootless workloads, Pod securityContexts, mounted secrets, monitoring, and incident response**.

**Core message:** set least-privilege permissions directly at `COPY`, verify with an unprivileged process, and distinguish in-image permissions from runtime volume permissions.

### Learning Objectives

After this lesson, you can:

1. Understand `COPY --chown` and `COPY --chmod` syntax, source files, and copy destinations.
2. Distinguish numeric vs. named UID/GID and how builders query `/etc/passwd` and `/etc/group`.
3. Select permission bits for configuration files, executables, directories, and writable data.
4. Combine both flags together and with multi-stage `COPY --from`.
5. Distinguish in-image owner/mode from process identity, rootless user namespaces, and bind mounts/PVCs.
6. Write secure Dockerfiles for non-root apps, including ultra-minimal final images.
7. Independently verify owner/mode, read, write, and execute permissions using dummy lab data.
8. Integrate permission checks into CI and diagnose `Permission denied` errors without enabling `privileged` or `chmod 777`.

## 2. Three-Layer Model: Image, Process, and Backing Filesystem

~~~mermaid
flowchart TD
    A["COPY --chown / --chmod"] --> B["Owner + mode of file in image"]
    C["USER / runAsUser / runAsGroup"] --> D["Process UID/GID"]
    U["Rootless / user namespace mapping"] --> D
    B --> E["Linux DAC + ACL"]
    D --> E
    V["Volume, bind mount, idmapped mount"] --> E
    E --> L["SELinux / AppArmor / mount flags"]
    L --> R{"Read / write / exec?"}
~~~

Distinguish clearly:

| Component | What It Determines | Example |
|---|---|---|
| `COPY --chown` | UID/GID stored in copied file metadata | `0:10001` |
| `COPY --chmod` | Mode bits of copied files | `0440` |
| `USER` | Default process UID/GID when container starts | `10001:10001` |
| Kubernetes `runAsUser/runAsGroup` | Runtime process identity; can override image `USER` | `10001` |
| User namespace | UID/GID mapping between namespace and host | Container UID 10001 may map to a host subordinate UID |
| Filesystem/ACL | Permissions per real UID, GID, and ACLs | Owner/group/other, POSIX ACL |
| Volume mount | Can overlay image paths, supplying external data | PVC mounted at `/data` |
| LSM/mount flags | Additional enforcement constraints | SELinux, AppArmor, `ro`, `noexec` |

Suppose a config file in an image has metadata:

~~~text
/opt/app/settings.toml
UID owner: 0
GID group: 10001
Mode:      0440

Application:
UID:       10001
GID:       10001
~~~

The application is not the owner yet can **read via group**; there is no write bit in the mode. If the file were owned by UID 10001 with mode `0644`, the app would hold write rights as owner. A **root-owned, group-readable** layout expresses “app may read, never modify” far more clearly.

This covers DAC only: access still depends on capabilities, supplementary groups, mounts, SELinux/AppArmor, and root filesystem flags.

### 2.1. In-Image Chown Does Not Fix Host Volume Permissions

Suppose an image sets `/data` to UID 10001, mode `0750`. When Kubernetes/PVC or Docker bind mounts another filesystem onto `/data`, **the backing volume's permissions** govern the live data the app sees; overlaid image metadata does not alter the volume.

### 2.2. Mode 0400 Does Not Protect Secrets Baked into Images

A private key copied via `COPY --chmod=0400` still resides inside the layer blob. Anyone authorized to pull/export the image can inspect layer blobs regardless of non-root processes being blocked at runtime. **Never `COPY` real credentials into images**. Use BuildKit secret mounts for build-time secrets and policy-compliant runtime secret delivery.

## 3. Syntax of `COPY --chown` and `--chmod`

### 3.1. Basic Pattern

~~~dockerfile
COPY --chown=10001:10001 --chmod=0644 app.conf /opt/app/app.conf
COPY --chown=10001:10001 --chmod=0755 start.sh /opt/app/start.sh
~~~

Meaning:

- `--chown=10001:10001` sets owner UID and group GID on copied entries.
- `--chmod=0644` grants owner read/write, group and others read-only.
- `--chmod=0755` adds execute bits for owner/group/others.
- `app.conf` and `start.sh` must exist in build context or the declared copy source; `.dockerignore` may exclude them.
- Destinations are paths inside the current build stage, not host paths.

Conceptual syntax forms:

~~~text
COPY [--chown=<user>:<group>] [--chmod=<octal>] <src> ... <dest>
COPY --from=<stage> [--chown=<user>:<group>] [--chmod=<octal>] <src> <dest>
~~~

Placeholders above describe syntax and are not shell commands. With modern Dockerfile frontends, `--from` can target stages, images, or named contexts per supported features.

### 3.2. Using User/Group Names

~~~dockerfile
FROM alpine:3.20
RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app
WORKDIR /opt/app
COPY --chown=app:app --chmod=0644 config.yaml ./config.yaml
USER app:app
~~~

When specifying `app:app`, the builder resolves names against account/group records **inside the target image's rootfs at the `COPY` step**, typically `/etc/passwd` and `/etc/group`. It **does not** look up developer workstation usernames. If names do not exist inside the image, the build can fail.

User creation must occur **before using those names** in the target image. Furthermore, base image updates can alter UID/GID entries or account names; projects requiring fixed IDs often use numeric IDs or create explicit accounts.

### 3.3. Using Numeric UID/GID

~~~dockerfile
COPY --chown=10001:10001 --chmod=0555 --from=build /out/service /service
USER 10001:10001
~~~

Numeric IDs skip name lookups. This is ideal when the final image is `scratch` or ultra-minimal distroless lacking complete account databases.

Some `--chown` forms accept `user` alone or `user:group`, named or numeric, applying defaults when group is omitted. For review clarity and zero ambiguity, **prefer specifying both UID and GID explicitly**.

### 3.4. Platform Limitations

- Dockerfile `--chown` and `--chmod` primarily serve **Linux container builds**; Windows container permissions/ACLs differ fundamentally.
- `--chmod` takes **octal** modes within supported Dockerfile frontends. Never assume symbolic syntax like `u=rw,g=r` from shell `chmod` is accepted.
- Do not infer from one builder's output that every Docker/Buildx/BuildKit version handles flags identically.
- `COPY` sets metadata only on copied objects; it does not adjust existing files in the base, host paths, PVCs, or directories outside the copy scope.

## 4. Octal Permissions: Read, Write, Execute, and Traverse

### 4.1. Three Groups: Owner/Group/Other

~~~text
             Owner      Group      Other
Permission   rwx        rwx        rwx
Bit value    4+2+1      4+2+1      4+2+1
~~~

- `r = 4`: read a file or list entry names in a directory.
- `w = 2`: modify file contents; on directories, create/delete/rename entries given matching permissions.
- `x = 1`: execute a file; on directories, **traverse/search** entries.

| Mode | Owner | Group | Other | Common Purpose |
|---|---|---|---|---|
| `0644` | rw | r | r | Non-executable public config files |
| `0640` | rw | r | none | Owner-writable, group-readable files |
| `0600` | rw | none | none | Files private to one owner |
| `0440` | r | r | none | Read-only config by permission bits |
| `0400` | r | none | none | Owner read-only |
| `0755` | rwx | rx | rx | Broadly accessible executables/directories |
| `0750` | rwx | rx | none | Group-traversable directories |
| `0700` | rwx | none | none | Owner-private directories |
| `0555` | rx | rx | rx | Executables without write bits |
| `0777` | rwx | rwx | rwx | Never a default fix for permission errors |

These modes describe standard DAC only, excluding ACLs, LSMs, filesystem mount flags, or root/capability powers.

### 4.2. Files and Directories Do Not Follow Identical Rules

A directory with mode `0644` permits listing filenames yet **lacks the traverse bit** to open files inside. Copying an entire directory tree with `--chmod=0644` can render directory entries untraversable by unprivileged processes depending on how the builder applies modes.

Easy-to-review state example:

~~~text
/opt/app/                  0755 directory
/opt/app/config/           0755 directory
/opt/app/config/app.toml   0440 file (owner 0, group 10001)
/opt/app/bin/              0755 directory
/opt/app/bin/start.sh      0550 file (owner 0, group 10001)
~~~

App UID/GID 10001 can traverse directories, read configs via group, and execute the script via group, without holding mode-level write rights to those files.

### 4.3. Permissions of Every Parent Directory Matter

To open `/opt/app/config/app.toml`, a process needs search/traverse rights across `/opt`, `/opt/app`, and `/opt/app/config`. Running `stat` on the target file alone is insufficient when diagnosing `Permission denied`.

~~~bash
stat -c '%u:%g %a %n' /opt/app/config/app.toml
namei -l /opt/app/config/app.toml
~~~

`namei` may be absent from minimal images; inspect in an approved debug environment. Never install privileged tools just to temporarily patch permission errors.

### 4.4. Why `0440` Alone Does Not Guarantee Immutability

A file owned by the app's UID can still have its mode altered via `chmod` by that owner if filesystem and policy permit, even without an initial write bit. When an app must read configs yet **must not alter them**, pair owner UID 0, app GID, mode `0440`, non-root execution, dropped capabilities, and read-only rootfs.

Even then, this does not stop containers holding host-level privileges or actors able to pull artifacts from registries.

## 5. Other Mechanisms Not Replaced by `COPY` Flags

| Mechanism | Effect | What `COPY` Flags Do Not Do |
|---|---|---|
| `USER` / `runAsUser` | Process identity | Does not automatically change ownership of all files |
| `umask` | Default mode on newly created files at runtime | Does not alter modes of previously `COPY`'d files |
| Supplementary groups | Can expand access via groups | `--chown` does not add processes to groups |
| POSIX ACLs | Extra permissions and ACL masks | `--chmod` does not replace complex PVC ACL policies |
| SELinux/AppArmor | Mandatory access checks | Correct owner/mode does not bypass LSM denials |
| `CAP_DAC_OVERRIDE`, `CAP_FOWNER` | Can affect DAC/chmod checks within valid scope | Must drop capabilities separately at runtime |
| Read-only rootfs | Blocks writes to root filesystem mount per policy | Read-only file mode does not equal an `ro` mount |
| User namespaces | Remaps UID/GID between container and host | In-image numeric IDs do not always match host numeric IDs |
| NFS/SMB/CSI backends | Server/driver-side permissions | `COPY` does not manage server-side ACLs/identities |

When a read fails, check **process UID/GID + mapping + directory traversal + mode/ACLs + LSM + mounts** before loosening permissions.

## 6. Designing Root-Owned, Group-Readable Configs for Non-Root Apps

Dockerfile example using dummy `settings.toml` and secret-free script:

~~~dockerfile
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app

RUN mkdir -p /opt/app/bin /opt/app/config \
 && chmod 0755 /opt/app /opt/app/bin /opt/app/config

COPY --chown=0:10001 --chmod=0440 config/settings.toml /opt/app/config/settings.toml
COPY --chown=0:10001 --chmod=0550 scripts/entrypoint.sh /opt/app/bin/entrypoint.sh

USER 10001:10001
WORKDIR /opt/app
ENTRYPOINT ["/opt/app/bin/entrypoint.sh"]
~~~

If `entrypoint.sh` has `#!/bin/sh`, Alpine provides that shell. On `scratch`, lacking a shell breaks script execution even with valid mode `0550`.

Design decisions:

- **Config:** UID 0 / GID 10001 / mode `0440`; app reads via group with zero write bits for group.
- **Entrypoint:** UID 0 / GID 10001 / mode `0550`; app executes via group.
- **Directories:** execute bit allows traversal, while granting the app no directory write rights here.
- **User:** UID/GID 10001, not UID 0.
- **Dynamic data:** never written under `/opt/app`, using dedicated scratch/volumes with scoped permissions instead.

For logs, prefer stdout/stderr. For databases/uploads/caches, provision separate writable mounts and check mount owners/modes at runtime. **Never escalate the app to root to resolve file permissions.**

## 7. Multi-Stage Builds and `COPY --from`

### 7.1. Setting Metadata When Transferring Output to Final Stage

~~~dockerfile
# ARCHITECTURE TEMPLATE - replace digests and build command with real values.
FROM example.registry/approved/compiler:release@sha256:<BUILDER_DIGEST> AS build
WORKDIR /src
COPY . .
RUN build-command --output /out/service

FROM example.registry/approved/runtime:release@sha256:<RUNTIME_DIGEST> AS final
COPY --from=build --chown=10001:10001 --chmod=0555 /out/service /usr/local/bin/service
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/service"]
~~~

Template **not runnable verbatim**. The point is that builder outputs may belong to root or other modes, while final files receive non-root-compatible owners/modes right at `COPY --from`.

If final uses `scratch`, the binary must match target architecture and be self-contained (or carry required CA/timezone files if needed).

### 7.2. Comparing with `RUN chown/chmod`

~~~dockerfile
# Approach A:
COPY service /service
RUN chown 10001:10001 /service && chmod 0555 /service
~~~

~~~dockerfile
# Approach B:
COPY --chown=10001:10001 --chmod=0555 service /service
~~~

Approach B states intent more clearly and avoids an extra `RUN`, potentially avoiding an extra filesystem diff/layer depending on builder. On some storage drivers, `RUN chown/chmod` can trigger metadata/file copy-up; measure empirically rather than assuming a fixed size savings.

**Limitation:** if source `service` contains secrets or private data, both approaches embed **that file's content** in the artifact. `COPY` flags do not sanitize contents.

### 7.3. The Builder Image Remains Part of the Supply Chain

Builder caches, compilers, remote downloads, and credentials can impact artifacts. Copying only the final binary shrinks runtime surface without proving the builder was trustworthy. Maintain provenance, SBOMs, build/final scans, secret controls, and registry policies.

## 8. Choosing Distinct Permissions for Directories, Files, and Binaries

### 8.1. Avoid Blanket `chmod` Across Whole Trees

~~~dockerfile
# RISK: every entry in the tree may receive unsuitable modes.
COPY --chown=10001:10001 --chmod=0644 assets/ /opt/app/assets/
~~~

`0644` lacks execute bits to traverse directories. If the builder applies this mode to copied directories, apps may fail opening files inside. When handling mixed trees:

1. Prepare directory trees with exact per-type owners/modes inside a builder stage.
2. When copying only a few files, separate `COPY` instructions for configs, scripts, and binaries.
3. Keep parent directories traversable while restricting write permissions.
4. Verify outputs via `stat` and test reading/executing as the production UID/GID.
5. Segregate writable data directories/volumes from application code.

### 8.2. Distinguish Execute Permission from Interpreter Availability

`COPY --chmod=0755 start.sh ...` does not guarantee execution. If the shebang calls `/bin/bash` while the final image has only `/bin/sh`, startup still fails. Likewise, ELF binaries may lack dynamic linkers/libs. Proper permissions are a **necessary condition**, not sufficient on their own.

### 8.3. Never Grant Execute Bits to Configs or Certificates

Configs need read; executables need execute. Slapping `0755` on every file “just to be safe” hinders audits and fails least privilege. Match modes to each file's role and document exceptions.

## 9. BuildKit and `--chmod` Values

### 9.1. Octal Modes

Common patterns:

~~~dockerfile
COPY --chmod=0644 public-config.yaml /opt/app/public-config.yaml
COPY --chmod=0440 private-settings.toml /opt/app/private-settings.toml
COPY --chmod=0755 tools/healthcheck.sh /usr/local/bin/healthcheck.sh
~~~

Permissions use **octal notation**. Never assume symbolic expressions like `--chmod=u=r,g=r,o=` work on current frontends.

### 9.2. `ARG` Interpolation from Supported Dockerfile Syntax

Docker documentation notes build-variable interpolation in `--chmod` starting with Dockerfile syntax 1.10:

~~~dockerfile
# syntax=docker/dockerfile:1.10
FROM alpine:3.20
ARG FILE_MODE=0644
COPY --chmod=$FILE_MODE public.txt /opt/app/public.txt
~~~

When using this feature, pin/govern the Dockerfile frontend and test your real builder. **Build `ARG`s are not secret storage**. Never let arbitrary callers pass `FILE_MODE=0777` without an allowlist policy.

### 9.3. Special Bits and Risks

Modes like `04755` set the setuid bit, introducing privilege risks where executables, filesystems, namespaces, and runtime policies allow. Never use special modes as shortcuts. Drop `CAP_SETUID`/`CAP_SETGID` and related powers where unneeded; apply `no-new-privileges` and `nosuid` mounts where suitable.

### 9.4. Source Code and Context Must Still Be Governed

`COPY --chmod` operates only on files received from context/stages. It cannot stop `COPY . .` from pulling `.env`, private keys, or local caches into images. Pair with `.dockerignore`, selective `COPY`, BuildKit secret mounts, layer/history inspection, and independent CI rules.

## 10. Common Mistakes to Recognize

| Symptom / Anti-Pattern | Why Wrong or Hazardous | Resolution |
|---|---|---|
| `COPY --chown=app:app` before user exists | Name lookup in target image fails | Create account first or use numeric IDs |
| `COPY --chmod=0644 scripts/start.sh` | Script lacks execute bit | Grant `0550`/`0755`; verify shebang |
| `COPY --chmod=0755 config.yaml` | Unneeded execute bit | Use `0440`, `0640`, or `0644` as needed |
| `COPY --chmod=0644 directory/` | Directories may lose traverse permission | Separate file/dir modes; test each path |
| `COPY --chown=10001:10001 --chmod=0644 config` | App is owner and can overwrite | Root-owned/group-readable config for immutability |
| `COPY secret.key` then `--chmod=0400` | Secret persists in image layer | Never bake secrets; use secret mounts |
| `RUN chmod -R 777 /app` | Overly broad write/execute access | Grant minimal permissions on exact entries |
| `USER root` to fix config read failure | Elevates entire app privileges | Fix group/owner/mode properly |
| Testing only under UID 0 | Masks production DAC errors | Test with real runtime UID/GID and negative cases |
| `COPY --chown` set, yet PVC fails permissions | PVC overlays image directory with storage owners | Check PVC/CSI/ACLs/`fsGroup` |
| Mode valid, yet `Permission denied` | ACLs, parent directory, LSM, or mount blocks it | Inspect full permission context |
| `--chmod` rejected by parser | Unsupported frontend/builder or invalid mode syntax | Check syntax directive and builder version |

Remediation commands must be **minimally scoped**. Never run `chmod 777`, `chown -R` on shared production volumes, disable SELinux, or switch to `privileged` just to force tests to pass.

## 11. Rootless, User Namespaces, and Actual Host Permissions

### 11.1. Three Distinct UIDs Can Coexist

1. **In-image UID:** e.g., file copied with `COPY --chown=10001:10001`.
2. **Container process UID:** e.g., `USER 10001:10001`, overridable at runtime.
3. **Host initial user namespace UID:** may be a subordinate UID under user namespace remapping.

**Hypothetical** example (varies across Docker/Podman setups):

~~~text
Host user running rootless engine: UID 1000
User namespace:
    container UID 0     -> host UID 1000
    container UID 10001 -> host UID 241072

OCI image file metadata: UID 10001 / GID 10001
Container process:       UID 10001 / GID 10001
Host backing store:      may use subordinate ID mappings
~~~

Thus, inspecting files directly inside a rootless engine's storage directory can show large numeric owners. That is not automatically a sign of compromise. Read actual mappings:

~~~bash
# Inside an authorized container/process:
id
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

**Note:** the outer column of `uid_map`/`gid_map` represents the immediate parent namespace; in nested namespaces, chain mappings to derive the host UID.

### 11.2. `COPY --chown` Does Not Make Apps Host Root

Using `--chown=0:0` sets file owner UID 0 **inside the image**. When a rootless container maps UID 0 to host UID 1000, the process does not gain root privileges in the initial user namespace.

Conversely, in rootful containers lacking user namespaces and holding elevated privileges, internal UID 0 is far riskier. Maintain non-root processes, dropped capabilities, seccomp/LSM, and mount controls even when image file owners are properly configured.

### 11.3. Changing Subordinate Ranges Can Alter Volume Ownership

Image files governed by mappings behave differently from host bind mounts/PVCs. Migrating a rootless workload to a host with different subordinate UID ranges can leave volume files with old numeric owners inaccessible to the new process. `COPY --chown` at build time **is not a filesystem ownership migration tool**.

Production data requires mapping inventories, backups, ACL/ownership migrations, or backend-supported idmapped mounts.

## 12. Kubernetes: Runtime Security Context and Volume Mounts

### 12.1. Image Default `USER` Can Be Overridden

Dockerfile:

~~~dockerfile
COPY --chown=0:10001 --chmod=0440 settings.toml /opt/app/settings.toml
USER 10001:10001
~~~

Pod security context:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 20002
  runAsGroup: 20002
~~~

When the Pod runs as UID/GID 20002, the root-owned/group-10001/mode-`0440` file becomes **unreadable** because the process is not in group 10001. This may be intentional isolation or a deployment mismatch depending on requirements. Never fix with `chmod 777`; align a **UID/GID contract** across image and manifests, factoring in supplementary groups if needed.

### 12.2. Pod Example for an Image Using UID 10001

~~~yaml
# TEMPLATE: deploy only after replacing image with an approved verified digest.
apiVersion: v1
kind: Pod
metadata:
  name: dockerfile-mode-lab
  namespace: image-permissions-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.org/approved/app@sha256:REPLACE_WITH_VERIFIED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "20m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
~~~

This sample defines no data volumes or secrets; the app must operate with a read-only root filesystem. If temp files are needed, mount bounded `emptyDir`/tmpfs or scoped volumes rather than making rootfs writable.

### 12.3. Kubernetes `fsGroup` Is a Separate Layer

`fsGroup` can adjust group permissions on supported volume types depending on kubelet/CSI driver and cluster. It is **not a switch that re-chowns files already inside OCI layers**.

Example:

~~~yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
~~~

If an in-image file has owner 0 / group 10001 / mode `0440`, verify whether the process holds group 10001. If a PVC carries distinct owners and ACLs, inspect `fsGroup` and the storage backend. These are **two independent permission objects**.

### 12.4. Secret Mounts Must Be Reviewed Independently

Never use:

~~~dockerfile
# UNSAFE:
COPY --chown=10001:10001 --chmod=0400 actual-database-password /opt/app/password
~~~

Mode `0400` does not hide the file from anyone allowed to pull the image. Deliver secrets via approved runtime mechanisms with minimal privileges, avoid logging values, and support rotation/reloading. Secret mounts can carry different owners/modes than in-image files; verify actual runtime files rather than guessing from the Dockerfile.

## 13. When to `chown` to the App vs. Keeping Root-Owned

### 13.1. Selection Matrix

| File Category | Example Owner/Group | Example Mode | Rationale |
|---|---|---|---|
| Immutable config | `0:10001` | `0440` | App reads via group; lacks ownership and write bits |
| App-executed script | `0:10001` | `0550` | App reads/executes via group; cannot modify script via DAC |
| Public README/license | `0:0` | `0644` | Non-sensitive, no execute needed |
| Binary run by app | `0:10001` | `0550` or `0555` | Execute rights scoped to intended principals |
| App-read template | `0:10001` | `0440` | Restricts runtime modification |
| App-updated files | App owner or valid group | `0600`/`0660` per context | **Usually inside writable volume**, not immutable image layers |
| Writable state directory | Valid app/group | `0700`/`0770` per sharing | Located in volume; check backing store and quotas |
| Real secrets | Excluded from image | N/A at build | Delivered via runtime secrets |

These are design examples, not rigid mandates for all apps. Environments with shared groups, ACLs, and multi-tenancy require targeted reviews.

### 13.2. Why Owner UID 0 on Config Files Helps

If the app process owns the file on a writable rootfs, it may run `chmod` to add write bits despite initial read-only modes. To curb compromised processes modifying configurations, assign file ownership to a different UID than the app, restrict groups, drop capabilities, and enable read-only rootfs where supported.

### 13.3. Do Not Overuse UID 0 in Images

Making a file owned by UID 0 **does not require** running the app as UID 0—they are independent properties. Still, platforms mandating all files belong to the app UID can adopt that model provided write rights are tightly constrained and risk-assessed.

### 13.4. Give Apps Dedicated Writable Directories

Never create mutable files inside `/opt/app` and `chmod 777` the whole code tree. Separate:

~~~text
/opt/app/          non-writable code/configs
/tmp/              scratch, governed by tmpfs/ephemeral policy
/var/lib/app/      writable volume/data with managed owner
~~~

If the app persists uploads or databases, configure volumes/PVCs, backups, encryption, and quotas; `COPY --chown` handles only files baked into the image.

## 14. Lab A — Building an Image and Verifying File Owners/Modes

**Goal:** build a lab image with root-owned/group-readable config and executable script; test under unprivileged UID/GID. All data consists of dummy markers, zero real credentials.

### 14.1. Safety Conditions

Execute on an authorized Docker Engine/BuildKit. Never switch to rootful Docker or `sudo` if the platform mandates rootless. `alpine:3.20` is illustrative; production requires pinning approved digests.

### 14.2. Create Dedicated Lab Directory

~~~bash
LAB_DIR="$(mktemp -d)"
chmod 700 "$LAB_DIR"
mkdir -p "$LAB_DIR/config" "$LAB_DIR/scripts"

cat > "$LAB_DIR/config/settings.toml" <<'EOF'
app_name = "permissions-lab"
environment = "demo"
EOF

cat > "$LAB_DIR/scripts/entrypoint.sh" <<'EOF'
#!/bin/sh
set -eu
id
stat -c '%u:%g %a %n' /opt/app/config/settings.toml
stat -c '%u:%g %a %n' /opt/app/bin/entrypoint.sh
cat /opt/app/config/settings.toml
echo "LAB_SUCCESS"
EOF
~~~

Never point `LAB_DIR` at `$HOME` or a real repo; stick strictly to the `mktemp` directory.

### 14.3. Lab Dockerfile

~~~bash
cat > "$LAB_DIR/Dockerfile" <<'DOCKERFILE'
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app \
 && mkdir -p /opt/app/bin /opt/app/config \
 && chmod 0755 /opt/app /opt/app/bin /opt/app/config

COPY --chown=0:10001 --chmod=0440 config/settings.toml /opt/app/config/settings.toml
COPY --chown=0:10001 --chmod=0550 scripts/entrypoint.sh /opt/app/bin/entrypoint.sh

USER 10001:10001
WORKDIR /opt/app
ENTRYPOINT ["/opt/app/bin/entrypoint.sh"]
DOCKERFILE
~~~

The config contains zero tokens. `ENTRYPOINT` uses shebang `#!/bin/sh` supported by Alpine. Script owner/group `0:10001` and mode `0550` allow app GID 10001 execution.

### 14.4. Build and Run

~~~bash
docker build -t local/copy-permissions-lab:dev "$LAB_DIR"

docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/copy-permissions-lab:dev
~~~

Expected observations:

- `id` prints UID/GID 10001.
- `settings.toml` shows UID 0, GID 10001, mode 440.
- `entrypoint.sh` shows UID 0, GID 10001, mode 550.
- App reads config and prints `LAB_SUCCESS`.
- Container runs without root user or writable rootfs.

`stat -c %a` usually omits leading zeros (showing `440` and `550`), which is identical in meaning.

### 14.5. Negative Test: Non-Group User Denied Read

Test with an unauthorized principal while keeping capabilities dropped:

~~~bash
docker run --rm --network none --cap-drop ALL \
  --security-opt no-new-privileges --user 20002:20002 \
  --entrypoint /bin/sh local/copy-permissions-lab:dev \
  -c 'if cat /opt/app/config/settings.toml >/dev/null 2>&1; then
        echo "FAIL: unauthorized user could read config"
        exit 1
      else
        echo "PASS: unauthorized user denied"
      fi'
~~~

If this outputs `FAIL`, check owner/group, ACLs, default capabilities, and runtime overrides. Never fix by making configs world-readable without explicit justification.

### 14.6. Negative Test: App Cannot Overwrite Config

~~~bash
docker run --rm --network none --cap-drop ALL \
  --security-opt no-new-privileges \
  --entrypoint /bin/sh local/copy-permissions-lab:dev \
  -c 'if printf "tamper\n" >> /opt/app/config/settings.toml 2>/dev/null; then
        echo "FAIL: app wrote readonly config"
        exit 1
      else
        echo "PASS: app write denied"
      fi'
~~~

Omitting `--read-only` here isolates **DAC file mode** blocking writes. The prior run with `--read-only` checked compatibility with read-only rootfs. Both test **distinct defense layers**.

### 14.7. Scoped Lab Cleanup

~~~bash
printf 'Lab directory: %s\n' "$LAB_DIR"
ls -la "$LAB_DIR"
docker image rm local/copy-permissions-lab:dev

# Only after verifying this is the lab directory containing only the above files:
rm -f -- "$LAB_DIR/Dockerfile"
rm -f -- "$LAB_DIR/config/settings.toml"
rm -f -- "$LAB_DIR/scripts/entrypoint.sh"
rmdir -- "$LAB_DIR/config" "$LAB_DIR/scripts" "$LAB_DIR"
~~~

Never run cleanup if `LAB_DIR` is unset or wrong. Never run `docker image prune -a` or `docker system prune` in shared environments.

## 15. Lab B — Numeric UID Succeeds, Nonexistent Named User Fails

**Goal:** demonstrate user/group names resolve inside the image at `COPY` time while numeric IDs need no name lookup. Expected build failure in this test is intentional, not a security flaw.

### 15.1. Isolated Context

~~~bash
NAME_LAB="$(mktemp -d)"
chmod 700 "$NAME_LAB"
printf 'lab-public-data\n' > "$NAME_LAB/message.txt"

cat > "$NAME_LAB/Dockerfile.numeric" <<'EOF'
FROM alpine:3.20
COPY --chown=10001:10001 --chmod=0640 message.txt /message.txt
USER 10001:10001
CMD ["sh", "-c", "id; stat -c '%u:%g %a' /message.txt; cat /message.txt"]
EOF

cat > "$NAME_LAB/Dockerfile.name" <<'EOF'
FROM alpine:3.20
COPY --chown=missing_account:missing_group --chmod=0640 message.txt /message.txt
CMD ["sh"]
EOF
~~~

### 15.2. Build and Compare

~~~bash
docker build -f "$NAME_LAB/Dockerfile.numeric" \
  -t local/numeric-owner-lab:dev "$NAME_LAB"
docker run --rm --network none --cap-drop ALL \
  local/numeric-owner-lab:dev

# Next step is expected to FAIL because the account name does not exist in the image:
docker build -f "$NAME_LAB/Dockerfile.name" \
  -t local/named-owner-lab:dev "$NAME_LAB"
~~~

When the builder encounters `missing_account` absent from the image's account DB, it cannot resolve UID/GID and fails the build. Exact exit codes/messages depend on builder version.

**Question:** what is the right fix? Create the account inside the image prior to `COPY` or use numeric IDs; never create accounts on the **developer host** to satisfy Dockerfile name lookups.

### 15.3. Cleanup

Only while `NAME_LAB` remains the verified temporary directory, remove the two Dockerfiles and `message.txt`, then `rmdir`. Remove the numeric lab image via `docker image rm local/numeric-owner-lab:dev`. Never delete unrelated similarly named images or directories.

## 16. Lab C — Directory Permissions Differ from File Permissions

**Goal:** distinguish missing directory traverse bits (`x`) from missing file read permissions.

### 16.1. Snippet for Analysis (No Sensitive Data)

~~~dockerfile
FROM alpine:3.20
RUN mkdir -p /opt/app
COPY --chown=10001:10001 --chmod=0644 assets/ /opt/app/assets/
USER 10001:10001
CMD ["sh", "-c", "cat /opt/app/assets/public.txt"]
~~~

If `--chmod=0644` is applied to copied directories, unprivileged processes cannot traverse `/opt/app/assets`. **Owning UID 10001 does not substitute for the directory execute bit.**

### 16.2. Fixed Example Separating Permissions

~~~dockerfile
FROM alpine:3.20
RUN mkdir -p /opt/app/assets \
 && chmod 0755 /opt/app /opt/app/assets

COPY --chown=0:10001 --chmod=0440 assets/public.txt /opt/app/assets/public.txt

USER 10001:10001
CMD ["sh", "-c", "cat /opt/app/assets/public.txt"]
~~~

With `assets/public.txt` in build context, app GID 10001 reads contents via group. Parent directories permit traversal, and the app holds no write permission on the file. Use dummy samples lacking real secrets.

### 16.3. Inspection Checklist

- `stat` on directories shows `x` permission for intended user/group.
- `stat` on files shows appropriate read/execute bits per file type.
- Process UID/GID matches defined contract.
- Negative tests verify unauthorized UID/GID cannot read/write.
- If access fails despite valid modes, check ACLs/LSM/mount flags rather than escalating privileges.

## 17. Lab D — Comparing `COPY` Metadata with Runtime Bind Mounts

**Goal:** observe that valid directory permissions inside the image do not alter host data mounted over them.

### 17.1. Two Separate States

~~~text
Image:
  /opt/app/data       owner 10001:10001, mode 0700

Host:
  /srv/application    different owner, mode 0700

Runtime:
  bind mount /srv/application -> /opt/app/data
~~~

At runtime, the mounted filesystem at `/opt/app/data` exposes the real owner/mode of the backing source and mappings. `COPY --chown` inside the image **does not alter the host backing directory**.

### 17.2. Lab-Directory-Only Example

~~~bash
MOUNT_LAB="$(mktemp -d)"
chmod 700 "$MOUNT_LAB"
printf 'fake-runtime-data\n' > "$MOUNT_LAB/message.txt"

# Run read-only; replace IMAGE_REF with an authorized lab image.
docker run --rm --network none --cap-drop ALL \
  --mount "type=bind,src=$MOUNT_LAB,dst=/mnt/lab,readonly" \
  IMAGE_REF \
  sh -c 'id; stat -c "%u:%g %a %n" /mnt/lab; cat /mnt/lab/message.txt'
~~~

Outcomes depend on actual process UID/GID, rootless mappings, ACLs, and LSMs. `Permission denied` may be a **valid outcome** of host permissions; never run `chmod 777` on the directory. Verify `MOUNT_LAB` before removing only lab files and the lab directory.

## 18. Testing Permissions in CI Without a Shell in the Final Image

### 18.1. Build-Time and Runtime Checks

Include at least:

1. **Build-time check:** owners/modes created as expected per Dockerfile and stage.
2. **Runtime functional test:** app UID/GID reads needed files and executes binaries/scripts.
3. **Negative access test:** unauthorized users/groups are denied.
4. **Read-only rootfs test:** app boots cleanly when rootfs is non-writable.
5. **Volume test:** when mounted, permissions verified against the real storage backend.

### 18.2. Verification Script on Shell-Equipped Lab Images

~~~bash
# Use a lab image containing /bin/sh and /usr/bin/stat or BusyBox stat.
docker run --rm --network none --cap-drop ALL \
  --security-opt no-new-privileges --user 10001:10001 \
  --entrypoint /bin/sh IMAGE_REF \
  -c 'set -eu
      id
      stat -c "%u:%g %a %n" /opt/app/config/settings.toml
      test -r /opt/app/config/settings.toml
      test ! -w /opt/app/config/settings.toml'
~~~

If `IMAGE_REF` is a shell-less final distroless/scratch image, **never force installing a shell**. Use a separate test stage with dedicated tooling, approved OCI image inspectors, or sandboxed image archive metadata inspection. Never swap the final production artifact for a debug build and claim identical verification if components differ.

### 18.3. Do Not Trust Dockerfile Source Alone

Seeing `COPY --chown` in a Dockerfile does not prove an artifact was built from that exact Dockerfile/commit without build args or alternative contexts altering it. CI evidence needs:

- Source commit, Dockerfile hash, or reference.
- Base digest, builder version/syntax.
- Final image manifest digest and platform.
- `stat` and positive/negative test outputs.
- Scan, SBOM/provenance, and signature results per policy.
- Deployed image digest/runtime identity when verifying production.

### 18.4. Test Multi-Platform Artifacts Individually

An image index can contain `amd64` and `arm64` manifests. Dockerfiles do not always produce identical outputs when sources/artifacts/platform dependencies vary. Verify file permissions inside each published platform artifact rather than relying solely on an `amd64` builder.

## 19. Layer-by-Layer `Permission denied` Diagnostics

~~~mermaid
flowchart TD
    A["App cannot read/write/execute file"] --> B{"Which error?"}
    B -->|"Permission denied"| C["id / uid_map / gid_map"]
    B -->|"Read-only file system"| RO["Inspect ro/rootfs mount"]
    B -->|"Exec format error"| EX["Architecture / binary format"]
    B -->|"No such file/interpreter"| NF["Path, COPY, shebang, shared libraries"]
    C --> D["stat owner:group:mode + directory traverse"]
    D --> E{"DAC/group valid?"}
    E -->|"No"| F["Fix --chown/--chmod on exact file or storage policy"]
    E -->|"Yes"| G["ACLs, LSM, mount flags, capabilities, backend"]
    RO --> H["Mount writable scratch/volume if needed by business logic"]
    EX --> T["Build/test on exact platform"]
    NF --> T
    F --> T
    G --> T
    H --> T
~~~

### 19.1. Evidence Collection Commands

~~~bash
# Inside a running container when tools exist:
id
cat /proc/self/uid_map
cat /proc/self/gid_map
stat -c '%u:%g %a %n' /opt/app/config/settings.toml
ls -ldn /opt /opt/app /opt/app/config
~~~

If host/PVC inspection is needed, collaborate with platform owners to review `namei`, `getfacl`, mountinfo, and SELinux/AppArmor logs. Never dump secret-bearing configs while debugging permissions.

### 19.2. Typical Failure Matrix

| Symptom | Likely Cause | Resolution |
|---|---|---|
| `COPY --chown=app:app` build fails | Image lacks user/group `app` | Create account in image or use numeric IDs |
| `COPY --chmod` rejected by parser | Unsupported syntax/frontend or invalid mode | Check Dockerfile syntax and builder docs |
| Script reports `Permission denied` | Missing execute bit on file/dir or `noexec` mount | Check `stat`/mounts; fix exact target |
| Script reports `not found` though file exists | Missing shebang interpreter or dynamic linker | Check shebang/libs and image family |
| App cannot read `0440` config | Wrong GID or untraversable parent dir | Align group and parent permissions |
| `0644` config gets modified | App owns file with write bit | Switch to root-owned/group-readable or read-only policy |
| App cannot write `/data` | Bind/PVC overlays image dir with different storage owner | Review mapping, CSI, ACLs/`fsGroup` |
| Mode and UID valid, yet denied | SELinux/AppArmor, read-only mount, ACLs | Check policy/AVC/volume flags |
| Files show huge numeric UIDs on host | Rootless subordinate ID mapping | Inspect `uid_map/gid_map`; never chown blindly |
| CI passes but Pod fails | Pod overrides UID/GID or mounts different volume | Compare test image vs. actual securityContext |
| Config leaked in image export | Real secret was `COPY`'d into layer | Revoke/rotate and rebuild cleanly; `chmod` alone fails |

## 20. Threat Model: Attack Paths Created by Wrong Owners/Modes

### 20.1. Assets and Adversaries

Assets to protect inside the final image:

- Application executables and libraries: protected from unauthorized runtime modification.
- Non-sensitive configs shaping behavior: endpoints, feature flags, certificate trust settings.
- Templates, SQL migrations, policies, and scripts consumed by the app.
- Managed files in writable data volumes where the app holds scoped write rights.
- Runtime credentials and secrets **excluded from the image**.
- Image digests, SBOMs, and provenance verifying what runs.

Adversaries include attackers exploiting RCE in a non-root app, co-located container/Pod components, principals authorized to pull artifacts, or actors able to edit Dockerfiles/CI pipelines.

### 20.2. Specific Scenarios

| Scenario | Condition | Consequence | Defense |
|---|---|---|---|
| App suffers RCE and alters config | Config owned by app UID with owner-write bit | Persistence or traffic redirection | Root-owned/group-readable, read-only rootfs, capability limits |
| App suffers RCE and writes startup script | Writable code directory | Altered logic runs on restart | Separate code/data, tight modes, immutable image, monitoring |
| Other user reads config | Mode `0644` despite internal data | Info leak to processes sharing filesystem | Tight group permissions; keep secrets out of images |
| Builder installs setuid binary | Pipeline ignores special mode review | Expanded privilege escalation surface | CI policy banning unneeded special bits |
| Chown assigns unexpected UID | Dockerfile relies on name altered by base update | Wrong principal gains access | Numeric ID contract or post-build name/ID checks |
| Username missing on scratch | `COPY --chown=app` lacks passwd | Build failure | Numeric UID:GID |
| `COPY` directory with file mode | Directory loses traverse bit | App crashes; SRE over-loosens rights | Separate dir/file modes with positive/negative tests |
| Pod uses different UID than image | `runAsUser` override, wrong group | Permission denied or forced broad rights | Image–manifest UID/GID contract |
| PVC overlays image directory | Volume owner differs from image metadata | App fails reads/writes | Proper storage identity/ACL/fsGroup |
| Rootless socket/user compromised | Attacker controls engine or host user | Data access matching that user's privileges | Separate accounts, protect sockets, minimal mounts |
| Secret `COPY`d then `chmod 0400` | Artifact retains secret in layer | Anyone pulling can extract blobs | BuildKit secret mounts, runtime secret stores, secret scans |

### 20.3. Why Least-Privilege File Permissions Shrink Blast Radius

If an attacker controls only app process UID 10001, while configs are UID 0/GID 10001/mode `0440` and executables are owner 0/mode `0550`, DAC blocks modifying app files unlike `0777`. Still, the attacker can:

- Read data the app legitimately reads.
- Exfiltrate over network unless egress is controlled.
- Abuse granted API tokens/secret mounts.
- Write to legitimate writable volumes, exhausting quotas or injecting bad data.
- Exploit kernel/runtime vulnerabilities if present.

**File permissions are one damage-limiting layer**—never a substitute for secure code, sandboxing, network policies, secret management, or vulnerability patching.

## 21. Policy as Code for File Ownership/Modes

### 21.1. Rules to Automate

- Final runtime image specifies a non-root process absent reviewed exceptions.
- Executables hold execute bits for intended UID/GID without app write rights unless needed.
- Immutable in-image configs lack app write permissions.
- No world-writable `o+w` files in application/config paths absent explicit exceptions.
- No unapproved setuid/setgid executables.
- Directories used by running processes carry traverse bits.
- Zero real secrets copied into images; scan Dockerfiles, build contexts, layers, and history.
- Test owner/mode on the **exact artifact digest** across all target architectures.
- Pod runtime UID/GID aligns with image or supplies matching supplementary groups.
- Writable data mounts evaluated independently of image `COPY`.

### 21.2. Pseudo-Policy Example

~~~yaml
# Governance policy illustration, not a standard CI/Kubernetes schema.
dockerfile_permissions_policy:
  runtime_user:
    require_non_root: true
    expected_uid: 10001
    expected_gid: 10001
  application_paths:
    - path: /opt/app/config/settings.toml
      expected_owner: 0
      expected_group: 10001
      expected_mode: "0440"
      required_read_by_uid: 10001
      forbid_write_by_uid: 10001
    - path: /opt/app/bin/entrypoint.sh
      expected_owner: 0
      expected_group: 10001
      expected_mode: "0550"
      required_execute_by_uid: 10001
      forbid_write_by_uid: 10001
  deny_world_writable: true
  deny_unapproved_setuid_setgid: true
  test_with_actual_runtime_identity: true
  test_directory_traversal: true
  verify_pod_security_context: true
  require_layer_secret_scan: true
~~~

To operationalize, convert pseudo-policies into concrete CI/admission/security-test rules with owners and test coverage. Modes like `0755` on public executables can be valid without app ownership. Never blindly ban UID 0 file ownership: many root-owned files are securely configured for non-root apps.

### 21.3. Lab Shell Verification Example

Using the Alpine image built in section 14:

~~~bash
docker run --rm --network none --cap-drop ALL \
  --security-opt no-new-privileges \
  --entrypoint /bin/sh local/copy-permissions-lab:dev \
  -c 'set -eu
      [ "$(id -u)" = 10001 ]
      [ "$(id -g)" = 10001 ]
      [ "$(stat -c %u:%g /opt/app/config/settings.toml)" = 0:10001 ]
      [ "$(stat -c %a /opt/app/config/settings.toml)" = 440 ]
      [ "$(stat -c %u:%g /opt/app/bin/entrypoint.sh)" = 0:10001 ]
      [ "$(stat -c %a /opt/app/bin/entrypoint.sh)" = 550 ]
      test -r /opt/app/config/settings.toml
      test -x /opt/app/bin/entrypoint.sh
      test ! -w /opt/app/config/settings.toml
      echo POLICY_PASS'
~~~

This deliberately relies on tools inside the lab image. For production final images lacking a shell or `stat`, use approved image inspection/test runners rather than embedding shells/debug tools into production to satisfy test scripts.

### 21.4. Limits of Positive/Negative Tests

`test ! -w` checks access under the running process and mount state, without proving broader-privileged attackers, other users holding supplementary groups, or compromised nodes are blocked. Therefore:

- Test permissions with the application principal.
- Test with an **unauthorized** principal.
- Test under production-like securityContexts, not just local Docker.
- Verify mount flags/LSM/capabilities as needed.
- Bind file metadata evidence to the signed/promoted image digest.

## 22. Pre-Merge Dockerfile Review Workflow

### 22.1. Tracing Intent to Artifact

Reviewers should walk through in order:

1. **Identify file classes:** executables, configs, templates, static assets, writable state.
2. **Identify process identity:** image `USER` and runtime `runAsUser/runAsGroup`.
3. **Identify copy sources:** build context, source stage, approved base, `.dockerignore`.
4. **Identify owner/group:** numeric IDs or named accounts created inside the image.
5. **Select per-item modes:** read, write, execute, directory traversal.
6. **Evaluate LSM/ACL/mounts:** live permissions can differ from image metadata.
7. **Verify with tests:** both allowed and denied actions.
8. **Verify released image:** scans, SBOM/provenance, artifact digest, runtime rollout.

### 22.2. Side-by-Side Comparison of Two Approaches

**Approach A:**

~~~dockerfile
FROM alpine:3.20
COPY . /app
RUN chmod -R 777 /app
USER 10001
CMD ["/app/start.sh"]
~~~

Items to block/review:

- `COPY .` may pull surplus/secret context files.
- `chmod -R 777` makes both code and configs world-writable/executable.
- `USER 10001` sets UID only; GID, file owners, and directory traversal go unverified.
- `start.sh` depends on valid shebang/interpreter.
- No read-only runtime, scan, or policy verification.

**Approach B:**

~~~dockerfile
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app \
 && mkdir -p /opt/app/config /opt/app/bin \
 && chmod 0755 /opt/app /opt/app/config /opt/app/bin

COPY --chown=0:10001 --chmod=0440 config/app.toml /opt/app/config/app.toml
COPY --chown=0:10001 --chmod=0550 bin/start.sh /opt/app/bin/start.sh

USER 10001:10001
WORKDIR /opt/app
ENTRYPOINT ["/opt/app/bin/start.sh"]
~~~

Approach B specifies explicit owners, groups, and modes per file without copying the whole context. It still needs `.dockerignore`, base digest review, script content checks, and mount policies. `app.toml` and `start.sh` must exist in context, and `app.toml` must hold no real secrets.

### 22.3. Test Data Must Not Be Production Data

When demonstrating permissions on a “sensitive” file, use dummy markers like `LAB_ONLY_CONFIG` rather than production tokens. Permission checks verify **metadata and access outcomes**, never printing secret contents to logs.

## 23. Applied Scenarios and Review Questions

### Scenario 1 — Dockerfile Uses Undeclared Username

Dockerfile has `COPY --chown=service:service app.conf /app.conf` before creating account `service`.

**Question:** Does the build error relate to host users?

**Hint:** No. Name lookups run against the target image; create the user first or use numeric UID/GID.

### Scenario 2 — Script Mode `0644`

Process runs non-root; `entrypoint.sh` has mode `0644`.

**Question:** Likely execution error and smallest fix?

**Hint:** Missing execute bit for the process. Set `--chmod=0550` if root-owned/group-app, or `0755` if needed by others; check shebang.

### Scenario 3 — Config Owned by App with Mode `0644`

App can overwrite config despite team labeling it “read-only.”

**Hint:** App owner UID holds the write bit. Switch to root-owned/group-readable mode `0440`, read-only rootfs, drop capabilities; evaluate real needs.

### Scenario 4 — Directory Mode `0644`

Team used `COPY --chmod=0644 templates/ /app/templates/` to “prevent writes.” App cannot read files inside.

**Hint:** Directories need traverse bits. Separate directory and file permissions, check builder output, and test runtime.

### Scenario 5 — PVC Overlays Directory

Image sets `/data` owner 10001 / mode `0700`, yet Pod `volumeMounts` binds a PVC at `/data` and the app cannot write.

**Hint:** PVC owner/mode governs; check CSI, `fsGroup`, ACLs, SELinux, userns. `COPY --chown` never fixes PVCs.

### Scenario 6 — Scratch and Named Accounts

Final stage uses `FROM scratch` and `COPY --chown=app:app`.

**Hint:** `scratch` lacks a default account DB; switch to numeric IDs or supply/govern an account DB before copying if genuinely required.

### Scenario 7 — Unexpected Host UID in Rootless Setup

Inside container, file owner is 10001, while host storage shows owner 241072.

**Hint:** Likely user namespace mapping. Inspect `uid_map`/`gid_map`; never `chown -R` host image storage.

### Scenario 8 — Testing Only in Root Containers

CI tests with `docker run --user root` and passes, yet Kubernetes `runAsUser: 10001` fails.

**Hint:** Test with exact runtime UID/GID, minimal privileges, and matching volumes/securityContext. Root masks permission bugs.

### Scenario 9 — `COPY`ing Secret with `0400`

Team claims a token is safe due to `COPY --chmod=0400 token /app/token`.

**Hint:** Contents persist in OCI layers; anyone able to pull can inspect blobs. Remove token from image, rotate if exposed.

### Scenario 10 — Build-Time `chmod` vs. Read-Only Rootfs

Config has mode `0440`, yet Pod runs root with broad capabilities and writable rootfs.

**Hint:** Mode bits alone are insufficient. Drop runtime privileges, enable read-only rootfs, verify admission, capabilities, and volume mounts.

### Scenario 11 — Multi-Stage Binary

Builder produces binary owned by root/mode `0755`; final stage runs UID 10001.

**Hint:** Use `COPY --from=build --chown=... --chmod=...` to set destination metadata; verify binary holds no secrets and has required runtime libs.

### Scenario 12 — Base Image Update

After updating base, username `app` resolves to a different UID; build succeeds yet filesystem ownership numbers shift.

**Hint:** Use numeric IDs or CI contract tests checking `id`/`stat`. Review base diffs, SBOMs, and runtime compatibility.

## 24. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| “`--chown` determines which user runs the app.” | `USER`/runtime securityContext sets process identity. |
| “`--chmod=0400` makes baked-in secrets safe.” | Anyone able to pull/export the image can read layer blobs. |
| “UID 0 file ownership forces the app to run as root.” | Group-readable modes allow non-root reads cleanly. |
| “`--chmod=0644` works for every file.” | Executables and directories need appropriate execute/traverse bits. |
| “Just `chmod 777` when an error occurs.” | Over-exposes access and hides root causes. |
| “Usernames always resolve from the host.” | Builders read the target image's account DB at the `COPY` step. |
| “UID 10001 inside always equals host UID 10001.” | User namespaces/rootless remap to subordinate IDs. |
| “Valid `/data` owner in image fixes PVC `/data`.” | Volumes bring independent ownership/policy and overlay image directories. |
| “`COPY --chmod` accepts all shell `chmod` syntax.” | Supports octal per Dockerfile frontend; check version before using extensions. |
| “`--chmod=0440` makes configs immutable everywhere.” | Owners can `chmod`; writable mounts, capabilities, and LSMs matter too. |
| “Multi-stage eliminates all builder risk.” | Intermediate caches, toolchains, and outputs still require control. |
| “Passing tests on one UID proves all principals are restricted.” | Run both positive and negative tests in matching runtime contexts. |

## 25. Security Checklist for `COPY` Flags

### Dockerfile and Image

- [ ] Classify files: configs, scripts, binaries, templates, static assets, state.
- [ ] Avoid `COPY . .` wherever selective source paths work.
- [ ] Maintain `.dockerignore` keeping credentials/local caches/backups out of build context.
- [ ] Specify explicit UID/GID; create named accounts before referencing by name.
- [ ] For minimal/`scratch` images, prefer numeric IDs avoiding passwd/group dependencies.
- [ ] Apply appropriate octal modes per file type; never use `0777` arbitrarily.
- [ ] Ensure directories grant traverse bits to intended principals.
- [ ] Omit execute bits on pure config files unless required.
- [ ] Protect immutable configs with owner/group/modes restricting app writes.
- [ ] Never `COPY` real secrets into images regardless of mode.
- [ ] In multi-stage builds, verify owner/mode and artifact contents in final stage.
- [ ] Use `COPY --chmod=$MODE` only when frontend supports it and CI validates modes.

### CI and Build Evidence

- [ ] Verify source commit, base digest, and Dockerfile frontend version.
- [ ] Inspect `stat` owner/group/mode inside the **built image**.
- [ ] Test non-root application reading/executing valid files.
- [ ] Test unauthorized principals being denied.
- [ ] Test read-only rootfs where architecture requires it.
- [ ] Cover every artifact across multi-platform releases.
- [ ] Scan image layers/history/secrets and emit SBOM/provenance as required.
- [ ] Never print raw secret contents while debugging permissions.
- [ ] Deploy the exact tested image digest.

### Runtime and Kubernetes

- [ ] Align `USER` and `runAsUser/runAsGroup` under a shared UID/GID contract.
- [ ] Drop excess capabilities, enforce no-new-privileges and appropriate seccomp/LSM.
- [ ] Distinguish in-image file permissions from PVC/host bind-mount permissions.
- [ ] Verify `fsGroup`, supplementary groups, ACLs, and storage drivers on volumes.
- [ ] Never disable SELinux/AppArmor or switch to `privileged` just to silence errors.
- [ ] Separate writable state from code/configs with backups/quotas where needed.
- [ ] Deliver secrets at runtime with least privilege and rotation.
- [ ] Maintain runbooks covering owner/mode/UID mapping/LSM/mount diagnostics and recovery.

## 26. References

Consult official documentation matching your active Docker/Kubernetes versions:

1. [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `COPY`, `--chown`, `--chmod`, `--from`, and syntax directives.
2. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): transferring artifacts between build and final stages.
3. [Docker — Building best practices](https://docs.docker.com/build/building/best-practices/): managing contexts, layers, caches, and minimal images.
4. [Docker — Build context](https://docs.docker.com/build/concepts/context/): `.dockerignore` and file sources.
5. [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts and SSH mounts instead of baking tokens.
6. [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/): engine/process privilege boundaries in user namespaces.
7. [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `runAsGroup`, `fsGroup`, capabilities, and volume permissions.
8. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Pod-level privilege restrictions.
9. [Linux man-pages — inode(7)](https://man7.org/linux/man-pages/man7/inode.7.html): file metadata and mode bits.
10. [Linux man-pages — chmod(2)](https://man7.org/linux/man-pages/man2/chmod.2.html): changing file modes and owner rules.
11. [Linux man-pages — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): UID/GID mappings and capability scoping.
12. [OCI Image Specification](https://github.com/opencontainers/image-spec): image filesystem layers and metadata.

## 27. Summary

**`COPY --chown` sets ownership of copied files; `COPY --chmod` sets their permission bits.** Together they express least privilege directly when creating filesystem layers, cutting extra `RUN chown/chmod` steps and discouraging `chmod 777` workarounds.

Three core principles:

1. **Know the process before granting permissions.** Identify the app UID/GID and Kubernetes securityContext, then set per-file owner/group/mode rather than guessing from `root` or host users.
2. **Separate immutable files from writable data.** Keep configs root-owned/group-readable, set matching modes on executables, ensure directory traverse bits, and place writable state on policy-governed volumes.
3. **Verify real artifacts and runtimes.** Run `stat`, positive/negative tests, read-only rootfs checks, and inspect bind/PVC and multi-stage outputs rather than treating Dockerfile text as sole proof.

Within **DEVSECOPS_CONTAINER_SECURITY**, file permissions are one link in the chain: **secure build → provenanced/SBOM'd image → controlled registry → non-root Pod and proper volumes → runtime monitoring/response**. The goal is not merely “container runs,” but **services reading, writing, and executing strictly what is authorized**, backed by verifiable evidence without trading away host security.
