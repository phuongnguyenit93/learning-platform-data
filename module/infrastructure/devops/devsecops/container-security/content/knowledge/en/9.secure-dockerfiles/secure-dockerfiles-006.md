# Creating Non-Root Users and Applying USER at the Right Time

A container has no separate Linux kernel: its processes share the host kernel and undergo permission checks via UID/GID, Linux capabilities, namespaces, seccomp, AppArmor/SELinux, and runtime configuration. If an application process runs as **UID 0 (root) inside the container** when it only needs to read source code and serve HTTP, the organization has granted unnecessary privileges. A code-execution vulnerability in the application could allow an attacker to wield the exact identity and permissions held by that process.

In the **Secure Dockerfiles** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module, this lesson guides **creating unprivileged identities and placing the `USER` instruction at the proper stage** so images carry sensible default runtime privileges. This connects across image design, vulnerability scanning, SBOM, registries, Linux privilege limits, secrets, Pod/Kubernetes policies, and runtime monitoring: running non-root is a vital protective layer, yet **does not replace** verifying image provenance or host security.

> **Core Principle:** *Use root only when a build step genuinely requires it; prepare file and directory permissions ahead of time; drop to an unprivileged UID/GID before application execution steps and set that non-root identity as the final image default.* Verify the **actually running identity**, rather than trusting the Dockerfile alone.

Registry names and digests shown with `<...>` in examples are structural placeholders. Build or run images only in authorized environments using base images that cleared organizational policies for provenance, signatures/provenance, SBOMs, and vulnerability scanning. Having `USER 10001` does not prove an image is trustworthy or free of CVEs.

## Learning Objectives

After completing this lesson, learners can:

1. Explain **root inside a container**, numeric UID/GID, primary/supplementary groups, user namespaces, and their relationship to file permissions and capabilities.
2. Distinguish **users created in the image**, **`USER` in image config**, and the **effective runtime UID/GID set by the container runtime**.
3. Structure Dockerfiles as `FROM` → install packages/create directories and users → `COPY --chown`/set permissions → `USER` → execution commands, avoiding switching back to root after hardening.
4. Choose between usernames and numeric UID/GIDs, handle images lacking `/etc/passwd` or user-creation tools (distroless, `scratch`), and understand arbitrary UID requirements.
5. Configure file permissions, writable directories, volumes/Secrets, and runtime paths such as `/tmp`, `HOME`, logs, caches, and network ports.
6. Coordinate Dockerfile `USER` with `docker run --user` and Kubernetes `runAsUser`, `runAsGroup`, `runAsNonRoot`, `fsGroup`, capabilities, and `allowPrivilegeEscalation`.
7. Inspect runtime evidence, troubleshoot `permission denied` errors without loosening privileges indiscriminately, and enforce non-root checks in CI/CD.

## 1. Why Running as Root in a Container Is a Risk

### 1.1. UID 0 Is Contextual Privilege, Not Automatically “Host Root”

On Linux, UID 0 carries special semantics tied to permission checks; what an action can accomplish also depends on **Linux capabilities**, namespaces, LSMs, seccomp, mount flags, and kernel config. A container can run as UID 0 yet lack many capabilities, or root inside a **user namespace** can map to an unprivileged UID on the host. Therefore, both claims below are oversimplifications:

- “Root in a container always equals full host root.”
- “Root in a container is completely safe thanks to namespaces.”

What must be evaluated is **what the process can do with its actually granted privileges**. Running non-root cuts away a set of unnecessary capabilities, yet does not stop a process from reading secrets allowed by UID/GID/ACLs, using provisioned cloud tokens, or reaching network endpoints permitted by policy.

### 1.2. A Conditional Threat Scenario

Suppose an HTTP API on port 8080 suffers an input-handling flaw giving an external actor partial control of execution flow. If the process runs as root with a writable mount, it can alter files root can write within namespace/mount boundaries. If it runs as UID 10001 with write access restricted to one required data directory, many system modifications fail on file permissions; exact protection still depends on capabilities and surrounding controls.

| Component | If Privileges Are Too Broad | Desired Restriction |
| --- | --- | --- |
| UID/GID | Can access files unrelated to business logic | Run under dedicated UID/GID with minimal file permissions |
| Capabilities | Can perform privileged kernel operations | Drop all by default; add only proven necessities |
| Root filesystem | Program/config files can be modified | Read-only rootfs where compatible; immutable code/config |
| Volumes | Modify/delete data outside app scope | Mount only needed data with scoped ownership/ACLs |
| Secrets | Read/write identity tokens if overly mounted | Minimal Secret scope and ServiceAccount/RBAC |
| Host mounts/sockets | Host/runtime control paths exposed | Never mount Docker/CRI sockets or sensitive hostPaths |
| Network | Can exfiltrate to unintended endpoints | Egress policies and application API controls |

**Non-root objective:** shrink blast radius on application compromise and make unneeded operations fail per least privilege. Never use non-root as an excuse to skip CVE scanning, registry governance, or runtime monitoring.

### 1.3. Layered Enforcement Along the Execution Path

~~~mermaid
flowchart TD
    A["Base image from verified source"]
    B["Build: prepare packages and accounts"]
    C["Set owner/mode on code and data"]
    D["Final image non-root USER"]
    E["Runtime: Pod/Docker securityContext"]
    F["Effective process UID/GID and capabilities"]
    G["DAC/ACL + LSM + seccomp + mount checks"]
    H["Authorized application and resources"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

This diagram shows **permission decision layers**, not exact kernel hook sequencing. A `USER` instruction achieves its intended effect only if the image → runtime → process path is not overridden and resource permissions align.

## 2. UID/GID, Usernames, and File Permissions: Foundations for `USER`

### 2.1. The Kernel Evaluates Numeric IDs; Names Are Just Mapping Data

Linux stores UIDs/GIDs as **integers**. Names like `app` or `svc-orders` resolve through `/etc/passwd`, `/etc/group`, or appropriate NSS mechanisms. Illustrative passwd entry:

~~~text
app:x:10001:10001:App Service:/home/app:/usr/sbin/nologin
~~~

Fields specify username, UID 10001, primary GID 10001, home directory, and login shell per user database format. This line **grants no file access on its own**; access checks still evaluate UID/GID, modes/ACLs, mounts, and auxiliary controls.

A process can run as numeric UID 10001 even without a matching `/etc/passwd` entry if the runtime accepts numeric identities. However, libraries/frameworks calling `getpwuid()`, looking up `HOME`, or needing usernames may fail without a record or compatible environment variables.

### 2.2. File and Directory Modes Govern Allowed Operations

Example:

~~~text
drwxr-xr-x root root  /app
-r-xr-xr-x root root  /app/server
drwxr-x--- app  app   /var/lib/app
-rw------- app  app   /var/lib/app/state.json
~~~

Interpretation:

- Process UID 10001 does not need to own a binary to **execute** it when permissions/paths allow.
- Keeping code/executables root-owned and read/execute-only is stronger than letting the app user modify code.
- Directories need **execute/traverse** permission to resolve paths; directory write governs creating/deleting/renaming entries.
- Genuinely writable data directories should belong to the proper user/group or ACLs; `chmod 777` is unnecessary.

Learners must separate **owner of code** from **owner of mutable data paths**. Never run `chown -R 10001:10001 /` or grant the app ownership over system files.

### 2.3. Primary GID and Supplementary Groups

Processes hold real/effective UID, real/effective GID, and supplementary group lists. Group permissions on volumes or sockets can unlock access that UID alone lacks. Two processes sharing a UID but differing in supplementary groups may have different effective access.

In a Dockerfile, `USER user:group` specifies default user and group per builder/runtime semantics. When specifying an explicit group, never assume all supplementary groups defined for that user inside the image still apply; runtime/config may override them. Inspect `id`/`/proc/<pid>/status` and real platform configurations.

### 2.4. No Magic “Security Number” for UID/GID

UID 1000, 10001, or 65532 are all **non-root** as long as non-zero, yet no single integer is universally safest across environments. Best practices:

- Pick numeric IDs per organizational convention, avoiding collisions with special or other app IDs sharing volumes.
- With user namespace remapping, remember **container UIDs do not necessarily equal host UIDs**.
- If the platform injects arbitrary UIDs at runtime, images must accommodate unknown UIDs.
- Never judge non-root status solely by username; verify numeric UIDs.
- Never assign application processes groups granting access to admin sockets or sensitive volumes.

## 3. `USER` in Dockerfiles: When It Applies and What It Affects

### 3.1. Syntax and Scope

Dockerfiles accept forms:

~~~dockerfile
USER app
USER 10001
USER app:app
USER 10001:10001
~~~

These are **syntax options**, not four lines to combine. `USER` sets the **default user/group for subsequent `RUN` instructions in the stage** and the default runtime identity when containers start from the image, unless overridden at runtime. It does not retroactively change ownership of previously copied files, nor create user database entries automatically.

Notes:

- `USER app` requires resolving the user in applicable contexts; images lacking user databases may fail.
- `USER 10001:10001` uses numeric identity, fitting images lacking user-management tools.
- `USER` does not create `/home/app`, change `/app` permissions, or guarantee writable `/tmp` or `HOME`.
- A new `FROM` begins a new stage; user config from prior stages does not carry over automatically when starting from an independent base.

### 3.2. `USER` Affects `RUN`, Not Default Ownership of `COPY`

Error-prone example:

~~~dockerfile
# LOGIC ANTI-PATTERN, unsuitable as a final image.
FROM registry.example.test/approved/runtime@sha256:<DIGEST>
USER 10001:10001
RUN apt-get update && apt-get install -y curl
COPY app.py /app/app.py
~~~

In many distro images, package installation requires root so `RUN` after `USER` fails. Meanwhile, `COPY` by default still creates files owned by root (or builder defaults) even when `USER` is currently 10001; files do not automatically become owned by `USER`.

**Better sequence:** run root-required system steps → create users and directories → prepare ownership/permissions → switch to non-root `USER` → run only non-root-compatible steps.

### 3.3. `USER` After `CMD`/`ENTRYPOINT` Still Sets Image Config, Yet Hurts Readability

Dockerfiles evaluate instructions sequentially, and final image config reflects final property values. Although `CMD`/`ENTRYPOINT` are runtime metadata, the clean convention places `USER` **after root steps and immediately before `CMD`/`ENTRYPOINT`**. Reviewers scanning the end of the Dockerfile immediately see the default application runtime identity.

Switching to `USER root` near the end for a quick task and forgetting to switch back is a very common error. Every user switch needs justification, and you must verify the **final effective value in the final stage**.

### 3.4. Escalating to Root Only When Genuinely Needed

Example constraining build privileges:

~~~dockerfile
FROM registry.example.test/approved/debian-runtime@sha256:<DIGEST>

# System steps under root only if image permits and truly needed.
USER root
RUN groupadd --gid 10001 app && \
    useradd --uid 10001 --gid 10001 --create-home \
      --home-dir /home/app --shell /usr/sbin/nologin app

RUN install -d -m 0750 -o 10001 -g 10001 /var/lib/app
WORKDIR /app
COPY --chown=0:0 server /app/server

# Final image runs unprivileged.
USER 10001:10001
ENTRYPOINT ["/app/server"]
~~~

This is a **structural template**; base/digest and binary are hypothetical. `groupadd`, `useradd`, `install`, and `/usr/sbin/nologin` must exist in the chosen base. Execute permissions on `/app/server` must be checked and set if needed. Never reuse Debian user-creation flags verbatim on Alpine or distroless without checking syntax and availability.

### 3.5. Root Only at Build Time, Never at Runtime

Most web/API apps can be compiled by privileged tools in an isolated build environment, then packaged as non-root runtime images. **Build-time root** does not imply **runtime root**. Still, build pipelines carry distinct risks: install scripts, compilers, caches, Docker sockets, and secrets require controls; multi-stage builds do not prove builders are completely safe.

## 4. Creating Unprivileged Users in Images: Choices by Base

### 4.1. Why Create a User Instead of Simply Writing `USER 10001`?

Creating a user entry inside the image helps:

- Provide an explicit account name, primary group, and home directory.
- Support libraries calling user lookup and diagnostic/log tools displaying usernames.
- Establish directory ownership, non-login shells, and clear app file ownership.
- Improve Dockerfile readability when teams standardize fixed app users.

However, **not all images need or support creating accounts**. On distroless/`scratch`, runtime needs only numeric UID/GID and required files; shells or `useradd` may not exist.

### 4.2. Debian/Ubuntu-Derived Images with User-Management Tools

Example using `groupadd`/`useradd` typical on compatible Debian/Ubuntu bases:

~~~dockerfile
# Instruction snippet only; base must contain or install compatible tools.
RUN groupadd --gid 10001 app && \
    useradd --uid 10001 \
      --gid app \
      --home-dir /home/app \
      --create-home \
      --shell /usr/sbin/nologin \
      app
~~~

**Checks required:**

- Does UID/GID 10001 collide with an existing base account?
- Is `/home/app` truly needed? If not, skip creating it to reduce state and writable surface.
- Can the user write to required app/volume directories?
- Does `nologin` exist? This configures login shell behavior; it is **not** a mechanism stopping processes from executing commands.
- Does the base provide `groupadd`/`useradd`? Minimal images often omit them.

Never assume creating the user alone enforces non-root: the Dockerfile still needs `USER`, and runtime can override it.

### 4.3. Alpine/BusyBox Uses Different Tools and Flags

On Alpine images, `addgroup` and `adduser` carry different flags than Debian's shadow-utils. Common BusyBox toolchain example in compatible Alpine images:

~~~dockerfile
# Verify exact Alpine/BusyBox version before running.
RUN addgroup -S app && \
    adduser -S -D -H -u 10001 -G app app
~~~

Options vary by package and version. Flags like `-H` or `-D` mean different things across tools. Consult `--help` for your verified Alpine image's exact `adduser`/`addgroup` rather than copying commands across distros.

### 4.4. Services Do Not Need Interactive Shells

Services typically need neither login shells nor passwords. Using system accounts or `nologin` is good hygiene, yet containers launch applications via `ENTRYPOINT`; if an attacker achieves code execution inside that process, shell settings do not restrict the process's existing capabilities/permissions.

Never think “created user with nologin shell” prevents command execution. Real defense rests on UID/GID, capabilities, filesystem permissions, LSM, seccomp, admission, and application security.

## 5. Preparing File Permissions Before Dropping Privileges

### 5.1. Separating Read-Only Resources from Writable Data

Not every path inside an image belongs to the app user. Under non-root, **source code and executables should be non-writable** to the process, while required data directories receive scoped write access.

| Resource Type | Example Path | Desired Permissions | Rationale |
| --- | --- | --- | --- |
| Source code / executables | `/app/server`, `/app/src` | Root-owned, app read/execute only | Limits code tampering on process compromise |
| Public configs (non-secret) | `/etc/app/config.yaml` | App read, admin owner write only | Prevents unauthorized runtime config tampering |
| App state/data | `/var/lib/app` | App UID/GID write within tight scope | Only valid business data is writable |
| Temporary directory | `/tmp` or `/run/app` | Bounded writable / dedicated mount if needed | Supports temp files, local sockets, PID files |
| Cache | `/var/cache/app` or `$XDG_CACHE_HOME` | Writable only if genuinely required | Separates cache from code without broad permissions |
| Mounted secrets | `/var/run/secrets/...` | Readable by authorized process, non-writable | Prevents surplus secret access outside workload |
| Logs | stdout/stderr | No image log files needed | Supports log collectors and read-only rootfs |
| System binaries/certificates | `/usr/bin`, `/etc/ssl/certs` | Read-only to app user | Protects binaries and CA trust store from tampering |

**Never run `chown -R app:app /`.** It bloats layers/build time and lets the app process alter executables, system libraries, or CA stores. Grant write permissions **strictly to paths requiring writes**.

### 5.2. Creating Data Directories with Explicit Ownership

Example on a base with coreutils `install`:

~~~dockerfile
RUN install -d -m 0750 -o 10001 -g 10001 /var/lib/app && \
    install -d -m 0755 -o root -g root /app
~~~

`0750` allows owner read/write/traverse and group read/traverse, blocking others. Data in `/var/lib/app` is far more constrained than `0777`. Tighten further if group read is unneeded. Verify parent directories and mounts allow traversal.

Not all images include `install` or `-o`/`-g` flags; verify your base. Alternatives include `mkdir` + `chown`/`chmod` or builder-native flags.

### 5.3. Using `COPY --chown` to Set Ownership at Copy Time

Dockerfiles support specifying ownership during copies:

~~~dockerfile
# Executable protected against modification by unprivileged user.
COPY --chown=0:0 server /app/server

# Mutable data owned by the app user.
COPY --chown=10001:10001 initial-data/ /var/lib/app/
~~~

`COPY --chown` avoids a trailing `RUN chown -R` across large trees, reducing build layers/bloat and clarifying intent. Still, **ownership alone does not decide all access**: file modes, mount flags, ACLs, and LSMs apply too.

Assign owners by role:

- Immutable executables/configs: typically `root:root`, app read/execute only.
- Mutable app data/directories: owned by `app` or scoped group/ACL.
- Secrets: use runtime secret mounts and policies rather than `COPY`ing into images.

### 5.4. `COPY --chmod` and Its Limits

On supporting Dockerfile frontends/builders, `COPY --chmod` sets permission modes on copy:

~~~dockerfile
# Syntax example when BuildKit/frontend supports it.
COPY --chown=0:0 --chmod=0555 server /app/server
COPY --chown=0:0 --chmod=0444 config.yaml /etc/app/config.yaml
~~~

Never blindly apply `0555` to all files: executables need execute bits; config files usually do not. `chmod` does not govern whether the underlying filesystem/mount is writable; runtime `readOnlyRootFilesystem` is a separate control.

### 5.5. `WORKDIR` and Parent Directories

If `WORKDIR /app` references a missing path, the builder creates it. Declaring `WORKDIR` **does not guarantee the created directory belongs to the current user in all cases or is writable by the app**. Explicitly set ownership/modes if writes are required. In secure designs, `/app` code stays read-only while write paths live separately.

Example:

~~~dockerfile
WORKDIR /app
# App does not write to /app: place program files only.
COPY --chown=0:0 --chmod=0555 server /app/server
RUN install -d -m 0750 -o 10001 -g 10001 /var/lib/app
USER 10001:10001
ENTRYPOINT ["/app/server"]
~~~

If `WORKDIR` was created root-owned, that is **not a bug** when the app only reads/traverses it. Do not add `chown -R /app` unless writes are required and risk-assessed.

## 6. Placing `USER` at the Right Time: Complete Structural Python Dockerfile

### 6.1. Annotated Template

Suppose a Python API serves on port 8080, reads code/config under `/app`, and writes business state to `/var/lib/app`. The base image is platform-approved, digest-pinned, and ships user-management utilities.

~~~dockerfile
# TEMPLATE: replace with real, verified base source/digest.
FROM registry.example.test/approved/python-runtime:3.12@sha256:<BASE_DIGEST>

# 1. Root-required operations happen before dropping privileges.
USER root
RUN groupadd --gid 10001 app && \
    useradd --uid 10001 --gid 10001 \
      --home-dir /home/app --create-home \
      --shell /usr/sbin/nologin app

# 2. Create app and data directories with proper permissions.
WORKDIR /app
RUN install -d -m 0750 -o 10001 -g 10001 /var/lib/app

# 3. Copy dependency metadata first for controlled cache reuse.
COPY --chown=0:0 requirements.txt /app/requirements.txt
RUN python -m pip install --no-cache-dir -r /app/requirements.txt

# 4. Code owned by root; app user gets read/execute only.
COPY --chown=0:0 . /app/

# 5. Runtime config needing no high privileges.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/home/app

# 6. Subsequent RUNs and container default run non-root.
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "orders_api"]
~~~

**Not runnable verbatim:** registry/digest are templates, `orders_api` and `requirements.txt` must exist, and the base needs Python, pip, and user tools. This is a structural learning template, not a scanned or reproducible production image.

### 6.2. Why Place `USER` at Step 6?

| Step | Identity Needed | Reason |
| --- | --- | --- |
| Install packages or prep runtime | Root **only if required** | Some package managers write system directories |
| Create user/group | Root or equivalent build privilege | Writes user/group DB entries and home dir |
| Create state directories | Root before privilege drop | Sets owner/mode without letting runtime alter them |
| Install Python dependencies | May be root in image build per design | Writes to runtime site-packages app only reads |
| Copy application code | Protective ownership | Prevents runtime process from tampering with code |
| Run API | UID/GID 10001 | App needs no root to bind 8080 and serve requests |

If dependencies contain untrusted post-install scripts, installing as root also carries **build-environment risk**. Consider virtual environments owned by an unprivileged build user or multi-stage builds to limit script blast radius during build. Weigh toolchain, isolation, and package trust.

### 6.3. Details to Refine in Real Implementations

1. **Lock dependencies:** `requirements.txt` must pin/lock packages per policy, using approved indexes and hashes if required; a base digest alone does not lock `pip install`.
2. **Constrain build context:** `COPY . /app/` requires `.dockerignore` excluding `.env`, private keys, local caches, and unneeded files. Never bake secrets into layers.
3. **Code permissions:** copied files inherit context/Dockerfile modes; ensure readability for the app user and execute bits on required binaries.
4. **Caches and temps:** Python or libraries may write `__pycache__`, `~/.cache`, `/tmp`, or lock files. `PYTHONDONTWRITEBYTECODE` cuts bytecode writes without eliminating all writes.
5. **Home directory:** if runtime caches into `$HOME`, decide whether to allow it or redirect to a volume/cache mount. Under read-only rootfs, in-image homes are unwritable without an explicit mount.
6. **Logs:** emit to stdout/stderr rather than writing root-owned `/var/log` files.
7. **UID collisions:** if UID/GID 10001 already exists in the base, user creation fails; pick IDs from image inventories and environment standards.
8. **Runtime overrides:** image `USER` can be overridden by Docker/Kubernetes; always verify the actual running process.

### 6.4. Spotting Ordering Mistakes via Counter-Examples

Poor example:

~~~dockerfile
# ANTI-PATTERN: creates account without setting final USER.
FROM registry.example.test/approved/runtime@sha256:<DIGEST>
RUN groupadd -g 10001 app && useradd -u 10001 -g app app
COPY . /app
CMD ["/app/server"]
~~~

Here, **creating an account does not make `CMD` run under it**. If the base defaults to root and no `USER` follows, the app still runs as root.

Second example:

~~~dockerfile
# ANTI-PATTERN: USER set, then switched back to root.
USER 10001:10001
# ...
USER root
CMD ["/app/server"]
~~~

The trailing `USER root` undoes non-root hardening regardless of earlier user setup. Review rules must inspect the **effective `USER` at the end of the final stage**, not merely check whether `USER 10001` appears anywhere in the file.

## 7. Multi-Stage Builds: Builder May Be Root While Final Runtime Remains Non-Root

### 7.1. Two Stages Have Independent Privilege Lifecycles

Multi-stage builds keep toolchains/compilers in builder stages, copying only binaries/runtime artifacts into the final stage. This strips unneeded tools from the runtime image.

~~~dockerfile
# TEMPLATE: both digests require independent verification.
FROM registry.example.test/approved/go-builder@sha256:<BUILDER_DIGEST> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/server ./cmd/server

# Runtime image chosen independently, free of compiler.
FROM registry.example.test/approved/static-runtime@sha256:<RUNTIME_DIGEST> AS runtime
WORKDIR /app
COPY --from=build --chown=0:0 /out/server /app/server
USER 10001:10001
ENTRYPOINT ["/app/server"]
~~~

Template only; requires real source, digests, and compatible bases. Verify binary execute permissions, CGO, DNS, TLS CAs, target architecture, and runtime file permissions. **The builder base also needs verification** since the compiler affects final output even when omitted from runtime.

### 7.2. Builder Stage `USER` Does Not Transfer Across Independent Stages

If the builder sets `USER builduser`, a final stage starting with `FROM another-image` inherits the new base's default user and applies its own instructions. Therefore:

- Treat every `FROM` as a boundary needing user/permission review.
- Place final `USER` **inside the final stage**, never relying on the builder.
- Audit `COPY --from` sources; redefine ownership explicitly via `--chown`.
- If a final stage chains from a prior stage (`FROM build AS ...`), configs inherit per stage semantics; inspect explicitly.

### 7.3. Does Root in the Builder Pose Risk?

Yes. `RUN` instructions in the builder execute code from dependencies, repositories, or untrusted scripts. If the builder holds Docker sockets, cloud credentials, registry push tokens, or broad host privileges, impact can reach far beyond the final image.

Additional controls:

- Isolate CI runners/build sandboxes; never mount host runtime sockets into untrusted jobs.
- Segregate PR code from signing/release credentials.
- Verify builder bases, lock dependencies, restrict network egress.
- Use scoped secret mounts; keep secrets out of layers/`ARG`/`ENV`.
- Sign/attest final artifacts with provenance linking source, builder, and base digests.

### 7.4. Distinguish Build-Tool User from Runtime Process User

`RUN whoami` inside a builder reports identity **for that build step only**. It does not prove who runs `CMD` in the final stage. Conversely, `USER 10001` in final does not disclose what privileges earlier build scripts held.

Reviews need two separate questions:

1. **Build trust:** what privileges/capabilities/credentials did the builder and scripts hold?
2. **Runtime trust:** what effective UID/GID/capabilities do the final image and orchestrator enforce?

Each requires separate evidence.

## 8. Distroless, `scratch`, and Images Lacking User-Management Tools

### 8.1. Lacking `useradd` Does Not Mean Non-Root Is Impossible

Minimal/distroless images may omit shells, package managers, `adduser`, or `/etc/passwd` depending on variant. With `scratch`, the base is completely empty. To run non-root, use a **numeric identity**:

~~~dockerfile
# Final stage template with ultra-minimal runtime.
FROM registry.example.test/approved/minimal-runtime@sha256:<DIGEST>
COPY --chown=0:0 server /app/server
USER 10001:10001
ENTRYPOINT ["/app/server"]
~~~

Runtime images do not strictly need a named `app` entry for the kernel to run numeric UID/GID. Still, test user lookups, `HOME`, TLS CAs, dynamic libraries, timezones, file permissions, and runtime paths, as some apps fail without a user DB or minimal environment files.

### 8.2. `scratch` Template for Suitable Binaries

~~~dockerfile
# Builder base/digest must be verified.
FROM registry.example.test/approved/go-builder@sha256:<BUILDER_DIGEST> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -o /out/server ./cmd/server

FROM scratch AS runtime
COPY --from=build --chown=0:0 /out/server /server
USER 10001:10001
ENTRYPOINT ["/server"]
~~~

**Limitations of this example:** `CGO_ENABLED=0` avoids linking libc where applicable, yet does not guarantee every Go app runs cleanly, nor supplies CA bundles or timezone data. If outbound HTTPS is needed, decide on a trusted CA source, refresh lifecycle, and certificate verification tests — **never disable certificate validation** to make it run.

`FROM scratch` has no upstream publisher/base digest to pin; however, **builder base, compiler, dependencies, copied binary, and final digest** remain supply-chain inputs requiring verification.

### 8.3. `/etc/passwd` Records When Apps Truly Need Them

Some libraries require user lookups, homes, or usernames to write caches/logs. Options:

1. Choose a runtime base shipping a built-in non-root account.
2. Use numeric UID/GID and explicitly set `HOME`/cache paths if libraries skip NSS.
3. If user entries are strictly required, include a **minimal, controlled user database** with proper owner/mode and zero sensitive fields.
4. Pick another base if minimal-runtime maintenance/debugging cost outweighs benefits.

Never copy host/node `/etc/passwd` or `/etc/group` into images. Those files contain irrelevant account mappings varying by host and risk UID/GID mismatches. If copying from a builder, verify exactly which records were created, their UIDs/GIDs, and alignment with final.

### 8.4. Bases May Already Define a Default Non-Root User

Some minimal bases configure a non-root user (often a publisher-defined numeric UID). Never assume all bases default to root; inspect **actual image config** and publisher docs. If a base already uses non-root, adding `USER root` to modify packages may introduce unnecessary policy drift.

Ask before altering:

- What is the base's `Config.User`?
- Do home/cache/runtime files match that user?
- Is that UID/GID compatible with volumes and Pod security policies?
- Is there a strict reason to create a new user instead of reusing it?

### 8.5. Do Not Confuse “No Shell” with “No Privileges”

Distroless lacking `/bin/sh` hinders interactive debugging, yet the app process still issues syscalls and accesses networks, volumes, and secrets per granted permissions. A logic/RCE flaw can impact whatever resources the process can reach even without a shell.

Pair non-root design with logs, metrics, health checks, runtime telemetry, and authorized debug runbooks instead of re-adding shells to production or escalating Pod privileges to diagnose issues.

## 9. Image `USER` Differs from Actual Runtime Process Privileges

### 9.1. Three Identity Layers to Reconcile

| Layer | Where Declared | Meaning |
| --- | --- | --- |
| **Image account database** | `/etc/passwd`, `/etc/group` in image if present | Maps usernames/groups, home, shell; does not force what user a process runs as |
| **Image default user** | Last `USER` in final stage → `Config.User` | Default identity suggested by image at startup |
| **Runtime credentials** | Docker/Compose/Kubernetes/CRI and kernel | Real UID/GID/groups/capabilities of the running process |

For instance, an image specifies `USER 10001:10001`, yet an administrator starts it with `--user 0` or Pod `runAsUser: 0`. Here, **runtime overrides the image default** (subject to admission/runtime policy), and the process no longer runs as the image's default UID.

Conversely, an image with empty `Config.User` can still run non-root if Kubernetes sets `runAsUser: 10001`; even then, images should set safe defaults to avoid total reliance on runtime config.

### 9.2. Inspecting Image Config — Read-Only

On an authorized host with Docker Engine and the image in the local store, inspect `Config.User`:

~~~sh
# Replace IMAGE with an approved reference present in local image store.
docker image inspect IMAGE --format 'DefaultUser={{.Config.User}}'
~~~

**Limitation:** Docker CLI talks to a daemon that may run rootful with broad privileges. Use only in authorized environments; never add users to the `docker` group just to run labs. If lacking daemon access, ask infrastructure owners for filtered metadata or use an approved OCI inspector.

Output interpretation:

| `Config.User` | What Can Be Inferred | What Cannot Be Concluded |
| --- | --- | --- |
| `10001:10001` | Image suggests numeric non-root UID/GID | Whether runtime overrides it, or which files it can read/write |
| `app` | Image suggests account `app` | Resolved numeric UID, or whether Kubernetes can verify non-root |
| `root` or `0` | Image suggests root per config | How many capabilities, user namespaces, or runtime overrides apply |
| Empty | No explicit default user in inspected config | That process definitely runs root everywhere; runtime may set user |

Never treat `Config.User` as the sole measure of container security. **Inspect the running process** and surrounding policy layers.

### 9.3. Inspecting Processes via `/proc`

On Linux or inside an authorized lab container able to read procfs:

~~~sh
# Identity and supplementary groups of current shell.
id

# Identity of PID 1 (if procfs is mounted and readable).
grep -E '^(Name|Pid|Uid|Gid|Groups|Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp):' \
  /proc/1/status
~~~

Inspect **real/effective UID and GID** of the actual application process. `id` in a debug shell may differ from PID 1; `kubectl exec` spawns a new process with matching credentials without changing PID 1. Distroless/`scratch` may lack `id`/`grep`; use runtime metadata, node observability agents, or authorized debug mechanisms rather than switching the image to root for visibility.

### 9.4. Child Processes and Identity Transitions

Processes inherit credentials across child processes per kernel semantics unless execution triggers an identity/privilege transition. Setuid binaries, file capabilities, `no_new_privs`, user namespaces, LSMs, and runtime policies govern privilege elevation.

Launching with UID 10001 **does not guarantee all future subprocesses remain UID 10001** if software uses user-switching mechanisms or entrypoints escalate. Strip unneeded setuid binaries/file capabilities, enforce `allowPrivilegeEscalation: false` where suitable, and check live process states.

## 10. Docker and Compose Can Override `USER`

### 10.1. Docker CLI

Docker accepts `--user` or `-u` to override user/group at container launch:

~~~sh
# Syntax illustration; replace IMAGE with trusted lab image.
docker run --rm --network none --user 10001:10001 IMAGE id
~~~

Assumes the image includes `id`, the daemon is authorized, and the image permits running `id`. Never test against production hosts/daemons just to verify exercises. For images lacking `id`, use alternate inspection methods.

**Security implication:** engine-permitted runtime overrides alter image defaults. Daemon administrators and Pod creators must be governed; a secure Dockerfile cannot stop runtime admins from granting wider privileges if policy permits.

### 10.2. Docker Compose

Compose supports a service `user` field:

~~~yaml
services:
  api:
    image: registry.example.test/approved/orders-api@sha256:<FINAL_DIGEST>
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
~~~

Configuration template only; digest placeholder is invalid. `read_only` constrains the root filesystem within engine scope; `tmpfs` provides bounded temporary writes. If the app writes elsewhere, failures indicate needing scoped mounts rather than **dropping non-root/read-only by default**.

### 10.3. User Namespaces and Rootless Daemons Are Not `USER`

Docker rootless runs the daemon as an unprivileged user; user namespace remapping maps container UID 0 to an unprivileged host UID. Both differ from Dockerfile `USER`:

- `USER` selects the default identity of **processes inside the container**.
- User namespaces govern how container UIDs/GIDs map onto host UIDs/GIDs.
- Rootless mode changes privileges of the **daemon and runtime**.

They complement rather than replace one another. Rootless daemons still benefit from non-root images; non-root images can still cause harm if mounted with host admin sockets or broad cloud tokens.

## 11. Kubernetes: Aligning `USER` with `securityContext`

### 11.1. Pod Spec Expresses Runtime Intent

In Kubernetes, Pod/container `securityContext` specifies UID/GID and security constraints. The example below assumes the final image's binary/app works under UID 10001:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.test/approved/orders-api@sha256:<FINAL_DIGEST>
          ports:
            - containerPort: 8080
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: app-data
              mountPath: /var/lib/app
            - name: temporary
              mountPath: /tmp
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
      volumes:
        - name: app-data
          emptyDir: {}
        - name: temporary
          emptyDir:
            medium: Memory
            sizeLimit: 32Mi
~~~

Not directly deployable while `<FINAL_DIGEST>` remains a placeholder. `emptyDir` is bound to Pod lifecycle and is **not persistent storage**; stateful workloads require proper volumes. New volumes may need dedicated ownership/permissions; `runAsUser` **does not auto-chown** mounted volumes.

### 11.2. Role and Limits of Each Field

| Field | Role | Does Not Guarantee on Its Own |
| --- | --- | --- |
| `runAsNonRoot: true` | Requires non-root UID per Kubernetes checks when enforced | App succeeds; volume permissions and whole process are safe |
| `runAsUser: 10001` | Sets execution UID for container | Image holds matching account name or file access |
| `runAsGroup: 10001` | Sets primary GID | Supplementary groups lack unintended access |
| `fsGroup` | Grants group access and adjusts supported volume permissions | All CSIs/volumes get chowned or all DAC issues vanish |
| `allowPrivilegeEscalation: false` | Blocks privilege gain via exec (tied to no-new-privs where supported) | Revokes existing privileges or eliminates all exploits |
| `capabilities.drop: ["ALL"]` | Strips default capabilities | App cannot read legitimately mounted secrets |
| `readOnlyRootFilesystem: true` | Makes image rootfs read-only | `emptyDir`/PVC mounts become read-only automatically |
| `seccompProfile: RuntimeDefault` | Applies runtime default seccomp profile | All nodes share identical rules or block all risky syscalls |

### 11.3. `runAsNonRoot` When Images Use Named Users

Kubernetes may fail to resolve a numeric UID from a username in image config in some scenarios. If `runAsNonRoot: true` is set on an image specifying `app` without an explicit Pod `runAsUser`, kubelet/runtime may reject startup unable to verify non-root.

To avoid ambiguity:

- Set numeric `USER 10001:10001` in the final image where appropriate.
- Specify compatible `runAsUser` and `runAsNonRoot` in Pods/Deployments.
- Know base/runtime users and test startup on a real cluster.
- Never “fix” rejections by removing `runAsNonRoot` when the true cause is missing UID mapping or file permissions.

### 11.4. `SecurityContext` and Admission Must Work Together

Pod Security Standards (Restricted) enforce non-root, capability drops, and privilege limits per spec version. Namespaces might only apply `warn`/`audit` without `enforce`; never assume sample `securityContext` blocks violations everywhere.

Required controls:

- Admission policies rejecting root/privileged or unapproved exceptions.
- RBAC restricting who can edit `securityContext`, Pod templates, DaemonSets, and policies.
- Node/runtime verification of actual UID/GID/capabilities/LSM/seccomp.
- Runtime telemetry/alerts when workloads run as UID 0 outside allowlists.

Dockerfile `USER` sets a **safe default**; Kubernetes policies prevent deployments from accidentally or deliberately weakening that default.

## 12. Volumes, `fsGroup`, and Runtime Write Permissions

### 12.1. Why Can Volumes Still Fail After Image `chown`?

Mounting a volume at `/var/lib/app` **overlays and masks the underlying image path's contents and permissions**. Thus `RUN chown -R 10001:10001 /var/lib/app` in the Dockerfile does not ensure a PVC or bind mount at that path shares that ownership.

Example:

~~~text
Image filesystem:
  /var/lib/app       owner 10001:10001, mode 0750

Runtime volume mounted at /var/lib/app:
  /var/lib/app       owner 0:0, mode 0755

Process:
  UID 10001, GID 10001

Likely outcome:
  process can read or traverse the directory
  but CANNOT create /var/lib/app/state.db
~~~

This illustrates DAC behavior, omitting ACLs/LSMs/storage drivers. Never resolve with `chmod -R 777`. Inspect **volume source**, owner/mode/ACLs, UID/GID remapping, CSI support, and kubelet/runtime policy enforcement.

### 12.2. What Problem Does `fsGroup` Solve?

In Pod `securityContext`, `fsGroup` assigns a **supplemental group ID for accessing supported volumes**, which kubelet/runtime/drivers may use to adjust permissions depending on volume type and support. It differs from `runAsUser` and `runAsGroup`:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
~~~

The idea is setting group 2000 on data volumes so the process accesses them via group mode bits. Never **assume** every `hostPath`, NFS share, CSI driver, secret, or projected volume is chowned/chmodded identically. Some storage drivers manage permissions natively, support `fsGroupPolicy` or delegation, and disallow ownership overrides.

### 12.3. Key Limitations of `fsGroup`

| Scenario | What to Verify |
| --- | --- |
| Pre-populated PVC holding legacy data | Existing UID/GID and ACLs; recursive relabeling time if supported |
| Network filesystems like NFS | Root squash, server-side ownership/ACLs, chown permissions |
| CSI drivers | Whether fsGroup handling/delegation is supported and exact semantics |
| Volumes shared across Pods | Whether shared group leaks data across workloads |
| Secret/ConfigMap mounts | Dedicated read-only/mode semantics; never chown arbitrarily |
| `fsGroupChangePolicy` | Applies only to supported volumes/cases; not universal across mounts |
| Enforcing SELinux | Process/object labels must match; DAC groups alone fail |

Never assign one shared group across all workloads just to silence `permission denied`; that breaks data isolation. Scope groups per asset/namespace and threat model.

### 12.4. Docker Bind Mounts and Host Numeric UIDs

With Linux host bind mounts, write access follows numeric UID/GID visible to the kernel after user namespace mapping. Container UID 10001 does not automatically own a host directory owned by UID 1000. Under `userns-remap`/rootless, account for host UID/GID mappings and mount configuration.

Therefore, avoid:

- Passing `--user $(id -u):$(id -g)` from developer machines into production Dockerfiles as if cluster UIDs match.
- Running `chown -R` on production host directories without knowing existing owners.
- Running containers privileged or root merely to bypass volume permissions.
- Sharing identical group permissions on PVCs holding sensitive data.

Manage ownership at volume provisioning, filesystem ACLs, or storage interfaces while keeping process write rights minimal.

### 12.5. Difference Between In-Image Files and Newly Written Data

`COPY --chown` affects **build-time copied artifacts**; `USER` determines process credentials; `fsGroup`/volume permissions govern **external runtime storage**. These occur at three distinct moments, and sound designs align all three:

~~~mermaid
flowchart LR
    B["Build: COPY --chown and modes"]
    I["Image Config.User"]
    R["Runtime runAsUser/runAsGroup"]
    V["Mounted volume owner/mode/ACL"]
    L["LSM labels / mount flags"]
    A["Process access succeeds only if applicable checks allow"]
    B --> I --> R
    V --> A
    L --> A
    R --> A
~~~

## 13. Arbitrary UIDs: When Platforms Disallow Fixed UID 10001

### 13.1. What Is an Arbitrary UID?

Some platforms/security rules assign a container UID from an allowed namespace range at deployment time rather than honoring fixed image UIDs. This reduces dependence on author-chosen IDs, requiring applications not to rely on **only one specific UID** holding write access.

Example: image built with `USER 10001` and `/var/lib/app` owned by UID 10001; runtime assigns UID 101234. The process reads world-readable code yet cannot write to the data directory absent appropriate group/ACL/volume setup.

### 13.2. Designing Images for Arbitrary UIDs

Principles:

1. **Code and executables remain readable/executable** by valid runtime identities, without becoming writable.
2. Write paths rely on platform-approved **volumes, group policies, or ACLs**.
3. Apps never hard-code `/home/app` as writable; honor `HOME`/XDG variables or configurable state/temp directories.
4. Avoid creating `/etc/passwd` entries for every possible UID; test library behavior when `getpwuid` returns nothing.
5. If using dynamic user databases or NSS wrappers, assess dependencies, file permissions, operational overhead, and avoid unauthorized system writes.
6. Never assume supplementary groups/UID mappings match between local Docker and Kubernetes clusters.

### 13.3. Group-Write Considerations Over Fixed Owner-Write

Some platforms allow writable directories to use a **designated shared group** so arbitrary UIDs can write via group permissions. However, never treat group 0 or shared groups as universally safe across all clusters.

If multiple workloads share one group with write rights on sensitive paths, one Pod could access another's mounted data. Use shared-group patterns only per specific platform documentation alongside namespace/volume isolation and policy controls. **Never apply world-writable `0777`** as a shortcut.

### 13.4. Testing Compatibility

In an authorized lab environment, test the app under a different UID/GID than expected, verifying:

- App starts without root-level runtime `chown`.
- TLS/DNS/timezone and user lookups function cleanly.
- Nothing writes into `/app` or system paths.
- Temps/caches/logs write only to provisioned paths.
- Pod needs no `privileged`, `CAP_CHOWN`, or `CAP_DAC_OVERRIDE` to boot.
- Shared volume access respects tenant and data isolation.

If an app strictly requires a fixed UID, document that constraint in its compatibility matrix and evaluate target platform fit.

## 14. Operational Issues Exposed After Moving to Non-Root

### 14.1. Binding Privileged Low Ports

An HTTP service does not need to bind port 80 inside the container. On Linux, binding low ports can require special privileges like `CAP_NET_BIND_SERVICE` depending on kernel/user-namespace settings; container environments may tune `ip_unprivileged_port_start`.

**Preferred solution:** bind a high port (e.g., 8080) in the app, and expose 80/443 externally via Kubernetes Service/Ingress or reverse proxies.

~~~yaml
# Sample Service mapping service port 80 to container port 8080.
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: lab
spec:
  selector:
    app: orders-api
  ports:
    - port: 80
      targetPort: 8080
~~~

`EXPOSE 8080` in a Dockerfile is metadata only; it creates no firewall rule or Service. Never add `CAP_SYS_ADMIN` or run root just to serve standard HTTP ports.

### 14.2. `/tmp`, `/run`, and Read-Only Rootfs

Once `readOnlyRootFilesystem` is enabled, apps cannot write to image rootfs layers even if file modes permit. When temp files are required:

- Mount size-bounded `emptyDir`/tmpfs at `/tmp`.
- Mount a scoped runtime path like `/run/app` if Unix sockets/PID files are needed.
- Cap tmpfs size/memory to prevent resource exhaustion.
- Manage cleanup/lifecycle; avoid writing unneeded secrets to temp storage.

A `/tmp` write failure **does not prove UID 10001 is wrong** if rootfs is read-only. Diagnose both DAC and mount flags.

### 14.3. `HOME`, XDG, and Caches

Libraries often write `$HOME/.cache`, `$HOME/.config`, pip caches, matplotlib font caches, etc. Under non-root and read-only rootfs:

1. Check whether caching is actually needed.
2. If unneeded, disable via library config.
3. If needed, point `XDG_CACHE_HOME`/cache vars to a dedicated mounted volume.
4. Never let apps write into `/root` or `/usr/local/lib` just for cache.
5. Test startup and infrequently executed code paths, not just readiness probes.

Setting `HOME=/home/app` neither creates the directory nor grants write rights. Configure `COPY --chown`/`RUN install -d` or mounts properly.

### 14.4. Logging and Metrics

Some apps default to writing `/var/log/app.log`. In container runtimes, writing to **stdout/stderr** is standard. If file logs are mandatory for audit/business rules, mount dedicated log storage with retention, rotation, and tight read/write permissions.

Never revert to UID 0 just to write logs; that points to misconfigured container logging paths.

### 14.5. File Permissions When Unpacking/Copying Artifacts

`COPY` or archive extraction can create files with unexpected owners/modes. When pipelines copy archives built elsewhere, verify:

- Proper binaries hold execute bits.
- Modes lack world-writable or unneeded setuid/setgid bits.
- Parent directories permit process traversal.
- Code/configs stay immutable while state/cache use separate write paths.
- Symlinks do not point to sensitive files or escape mount boundaries.

**Never fix with `chmod -R 777`**. Inspect specific paths and grant minimal permissions needed to function.

### 14.6. Secret Volumes and Kubernetes ServiceAccounts

Non-root processes can read secrets if mount permissions permit. UID/GID does not restrict token scopes granted against APIs. During deployment:

- Mount only needed secrets rather than whole shared directories.
- Keep secrets read-only per volume/CSI semantics with tight file modes.
- Never bake secrets into Docker images via `COPY`/`RUN`.
- Disable `automountServiceAccountToken: false` if not calling the Kubernetes API.
- Constrain ServiceAccount/RBAC, token audiences/expiries, and network egress.

If a process cannot read a valid secret, adjust file permissions and secret volume projections—never escalate the entire Pod to root or grant cluster-admin rights.

## 15. Non-Root Still Requires Defense in Depth

### 15.1. Control Layers and Scopes

| Mechanism | What It Controls | What Must Not Be Assumed |
| --- | --- | --- |
| Dockerfile `USER` | Default identity for subsequent RUNs and container runtime | Does not block runtime overrides or set file/volume permissions automatically |
| Kubernetes `runAsNonRoot`/UID/GID | Enforces runtime identity per Pod config | Does not prevent apps from abusing provisioned tokens/secrets |
| Linux capabilities | Granular kernel privileges | Does not replace DAC/ACLs, seccomp, or MAC |
| Seccomp | Filters syscalls/arguments per profile | Does not inspect business logic or arbitrary file paths |
| AppArmor/SELinux | Mandatory access control via profiles/labels | Does not replace dependency, secret, or RBAC governance |
| Read-only rootfs | Blocks writes to image rootfs when enforced | Does not prevent writes to writable volumes |
| NetworkPolicy/egress | Restricts network paths via CNI/policy | Does not fix business-logic flaws or API authorization |
| Secrets/workload identity | Scopes credentials delivered to process | Does not automatically revoke access once tokens leak |
| Image scanning/SBOM/signatures | Validates components, CVEs, and artifact origin per policy | Does not prove processes actually run non-root |
| Runtime monitoring | Detects anomalous behavior/configs | Does not replace preventive execution controls |

### 15.2. Approval Rules for Special Privileges

If an app requests root or extra capabilities, require **proof of the exact technical operation** rather than granting blindly:

1. Which operation failed, on which file, syscall, socket, or volume?
2. Can design changes avoid the privilege (high ports, volume owners, dedicated sidecars/controllers)?
3. If `CAP_NET_BIND_SERVICE` is needed, can only that capability be added instead of full root?
4. Can privileged prep be isolated into a tightly scoped init task/job?
5. Who approves, when does the exception expire, and what are logging/removal criteria?

Even when a narrow privilege is justified, run with **minimal capabilities, enforcing seccomp and LSM**; never default to `--privileged`.

### 15.3. Docker Socket Is a Dangerous Exception

A process running as UID 10001 can still control a rootful Docker daemon if `/var/run/docker.sock` is mounted and accessible. Matching group names or numeric GIDs on that socket hand over massive infrastructure control. Non-root does not protect the host when runtime sockets are unnecessarily mounted.

**Rule:** never mount Docker/CRI/containerd sockets into standard app workloads; use app APIs, narrowly RBAC-scoped Kubernetes APIs, or isolated builders/agents for runtime management. Never mount sockets to troubleshoot `USER` errors.

## 16. Practice A — Verifying `USER` and File Permissions on a Lab Image

### 16.1. Purpose and Prerequisites

In an organization-managed Linux/Docker lab, learners receive an image that passed provenance checks alongside authorized lab daemon access. This exercise **does not require** privileged containers, sensitive host mounts, or adding users to the `docker` group in production.

Verification goals:

1. Does image config declare a default user?
2. Which numeric UID/GID does the process actually get on launch?
3. Can the process read/execute code without being able to overwrite it?
4. Can the process write to designated data and temp directories?
5. Under a read-only rootfs, does the app stay healthy or need bounded mounts?

### 16.2. Inspect Image Config Before Running

Once the image is in the local image store:

~~~sh
# IMAGE: approved name/digest, NOT an arbitrary public image.
IMAGE="registry.example.test/approved/orders-api@sha256:<FINAL_DIGEST>"

# Inspect only default user, working directory, and startup command.
docker image inspect "$IMAGE" \
  --format 'User={{.Config.User}} Workdir={{.Config.WorkingDir}}'

docker image inspect "$IMAGE" \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'
~~~

Sample output might look like:

~~~text
User=10001:10001 Workdir=/app
Entrypoint=["/app/server"] Cmd=[]
~~~

Output values are **hypothetical**. If `Config.User` is empty, check the base image and runtime policy; never automatically conclude Pods run as root. If `User` is a name, verify the resolved numeric UID from a trusted source.

### 16.3. Observing Process Identity Inside a Tool-Equipped Lab Container

For lab images containing a shell, `id`, and `grep`, after confirming trust and permission, run an isolated test **without network or host mounts**:

~~~sh
# OPTIONAL TEMPLATE: replace IMAGE with an authorized lab image.
docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  IMAGE \
  sh -c 'id; grep -E "^(Uid|Gid|Groups|CapEff|NoNewPrivs|Seccomp):" /proc/self/status'
~~~

This works only if the image includes `sh`, `id`, and `grep`, entrypoint allows command overrides, and the app needs no network. If `ENTRYPOINT` is fixed, passing `sh -c` becomes an **argument to the binary** instead of a shell; use an exercise-specific lab image or owner-approved inspection method. **Never add privileged/host mounts** to force execution.

For shell-less distroless/`scratch` images, rely on runtime metadata, node observability agents, or dedicated lab identity endpoints—never add debug shells to production images just for labs.

### 16.4. Testing Scoped Read and Write Paths

Inside an authorized lab container with shell and permission utilities, check expected paths:

~~~sh
# Run INSIDE the authorized lab container only, never on the host.
id
stat -c '%a %u:%g %n' /app /app/server /var/lib/app
test -r /app/server && echo "app can read binary"
test -x /app/server && echo "app can execute binary"
test -w /app/server && echo "WARN: app can write executable"
test -w /var/lib/app && echo "app can write state directory"
~~~

`test -w` depends on shell/runtime checks and **does not verify every real write constraint** (read-only mounts, ACLs, LSMs, etc., still apply). If testing file creation, write only inside **lab** temp/state directories, avoid production data, clean up created test files, and never alter host owners/modes.

### 16.5. Recording Verification Results

| Check | Evidence Source | Expected | Measured / Unverified |
| --- | --- | --- | --- |
| Image default user | `Config.User` | Numeric non-root or mapped user UID | ... |
| Process UID/GID | `id`/`/proc/.../status` | Non-zero UID, designed groups | ... |
| Capabilities | `CapEff`/`CapBnd`, runtime config | No unnecessary broad capabilities | ... |
| Code owner/mode | `stat /app/server` | Non-writable by app | ... |
| Data owner/mode | `stat /var/lib/app` | Writable for intended state | ... |
| Temp access | `/tmp`/tmpfs metadata | Writable within bounds | ... |
| Read-only rootfs | Runtime mount config and test | No writes into image rootfs | ... |
| No-new-privs/seccomp | `NoNewPrivs`/`Seccomp` | Compliant with runtime policy | ... |
| Startup/health | Logs/health endpoint | App healthy under non-root UID | ... |

**Passing standard:** distinguish **declared values**, **live runtime state**, and **functional success**; never record PASS without observation. If an image lacks a shell, collect equivalent runtime/agent evidence without loosening privileges.

## 17. Practice B — Reviewing and Remediating a Dockerfile for Least Privilege

### 17.1. A Flawed Dockerfile

Intentionally poor sample for learner analysis—**never use for release**:

~~~dockerfile
# ANTI-PATTERN: multiple privilege and supply-chain flaws.
FROM python:latest
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
RUN useradd -u 10001 app
RUN chmod -R 777 /app
CMD ["python", "main.py"]
~~~

Identify **at least eight issues**. Key hints:

1. `FROM python:latest` lacks digest pinning, publisher verification, and platform checks.
2. `COPY . .` can drag secrets/unneeded context artifacts into the image.
3. Unpinned dependencies allow `pip install` to shift packages across builds.
4. Creates user `app` without setting a final `USER`, likely leaving the process running as root.
5. `chmod -R 777 /app` makes files world-writable by any user, risking code tampering.
6. Omits explicit primary GID/home or scoped writable data directories.
7. App may write caches/temps/logs into root-owned paths or a read-only rootfs.
8. Unclear behavior under `runAsNonRoot`, seccomp/LSM/capabilities, and volume policies.
9. No final image config or runtime process verification.
10. Build/layers may retain disallowed packages/scripts/secrets.

### 17.2. Remediation Task

Rewrite the Dockerfile incorporating:

- Base image from an approved registry/repository, **verified digest-pinned** with documented platform.
- Account UID/GID or numeric UID matching base and runtime.
- Package installs/user creation placed **before `USER`** when root is needed.
- Code/configs non-writable by app processes.
- Separated state/cache/temp paths without `chmod 777`.
- Final `USER` placed before execution command; clean final owners/modes.
- Zero secrets baked into image; `.dockerignore` and dependency locks enforced.
- Checks for image config, process UID, and startup/health.

### 17.3. Structured Remediation Template

~~~dockerfile
# TEMPLATE: substitute approved artifact digest.
FROM registry.example.test/approved/python-runtime@sha256:<BASE_DIGEST>

USER root
RUN groupadd --gid 10001 app && \
    useradd --uid 10001 --gid 10001 --no-create-home \
      --shell /usr/sbin/nologin app
WORKDIR /app
RUN install -d -m 0750 -o 10001 -g 10001 /var/lib/app

COPY --chown=0:0 requirements.txt /app/requirements.txt
RUN python -m pip install --no-cache-dir -r /app/requirements.txt
COPY --chown=0:0 . /app/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "orders_api"]
~~~

This template still requires checking whether the base provides `groupadd`/`useradd`/`install`/`pip`, real app modules, hashed/locked dependencies, and `.dockerignore`; it does not resolve package CVEs, log routing, temp storage, or persistent mounts automatically. Grading values **analyzing permission boundaries**, not blindly pasting templates and declaring production secure.

### 17.4. Volume Permission Exercise

Suppose a Pod runs UID 10001, primary GID 10001, yet a mounted PVC has mode `0755` and owner `0:0`. The app fails to write `state.db`. Answer:

1. Why doesn't `RUN chown /var/lib/app` in the Dockerfile necessarily solve this?
2. What details must be checked across storage, mounts, ACLs, SELinux, and user namespaces?
3. If CSI supports `fsGroup`, what group should be assigned, and could that affect other Pods sharing the PVC?
4. Should the Pod escalate to root or `CAP_DAC_OVERRIDE`? Why or why not?
5. What real-world solution balances functionality with least privilege?

**Guided answer:** volume mounts overlay image permissions; fix permissions at volume provisioning/`fsGroup`/ACL/CSI level, minimize shared groups, and verify actual process access. Never prescribe a blind production `chown -R` across shared storage.

## 18. Diagnosing `permission denied` After Moving to Non-Root

### 18.1. One Error, Many Causes

`EACCES`/`EPERM` or “permission denied” can originate from DAC/ACLs, LSMs, seccomp, read-only mounts, capabilities, user namespace mapping, or even API/ServiceAccount authorization. Identify the **exact failing operation** and enforcement layer rather than blaming `USER` blindly.

~~~mermaid
flowchart TD
    A["App fails after switching to non-root"]
    B["Identify file, syscall, port, API, and timing"]
    C["Verify process UID/GID/Groups"]
    D{"Filesystem error?"}
    E["Inspect owner/mode/ACL, mount, volume, LSM labels"]
    F["Inspect low ports, capabilities, seccomp, API/RBAC"]
    G{"Is operation truly needed for business logic?"}
    H["Remove operation or fix path/functionality"]
    I["Grant minimal scoped exception on exact resource, re-test"]
    A --> B --> C --> D
    D -->|Yes| E --> G
    D -->|No or unclear| F --> G
    G -->|No| H
    G -->|Yes| I
~~~

### 18.2. Common Failure Matrix

| Symptom | Hypothesis | Safe Resolution |
| --- | --- | --- |
| `pip install` fails in build after `USER` | Writes to system site-packages as non-root | Install before `USER` or use virtualenv/appropriately privileged build stage |
| App fails startup on binary permissions | Missing execute bit or parent directory traverse right | Check owner/mode; apply tight `COPY --chmod`/`chmod` on exact file |
| Cannot write `/app/logs` | Root-owned/read-only code directory | Log to stdout or mount writable log path; never chown all code |
| Cannot write `/tmp` | Read-only rootfs or missing tmp mount | Mount bounded tmpfs/`emptyDir`; check modes |
| Cannot write PVC despite image chown | Volume overlays image path; CSI permissions differ | Check owner/ACL/`fsGroup`/SELinux/storage config |
| Library fails `getpwuid`/`HOME` | Numeric UID lacks passwd entry or home dir | Add minimal user DB/ENV/volume or select compatible base |
| Cannot bind port 80 | Low-port privilege/sysctl, capability check | Bind port 8080 and map via Service/Ingress |
| Cannot read ConfigMap/Secret | File mode/group, volume policy, LSM | Adjust secret projection/group as needed; avoid defaulting to root |
| Pod `runAsNonRoot` refuses startup | Image uses named user unresolvable to UID, or root UID | Set explicit numeric `runAsUser`, adjust image default, test |
| App works with `docker run --user 0` but fails non-root | Unprepared file/volume permissions or privileged operation | Identify needed operation, scope permissions; never retain root override |
| Startup script `chown` fails Operation not permitted | Entrypoint tries changing owners as non-root | Move provisioning to build/storage/init workflows |
| App fails only under seccomp/LSM | Missing syscall/MAC permission or file rule | Collect audit logs, test functions, add narrow owned rule |
| Works locally, fails in cluster | Different UID mapping, mounts, Pod Security, CSI, SELinux | Compare configs and runtime evidence instead of extrapolating local behavior |

### 18.3. Diagnostic Sequence

1. Record exact container, image digest, Pod/node or Docker daemon, timestamp, and failing operation.
2. Verify `Config.User` and Docker/Compose/Pod overrides.
3. Capture UID/GID/groups of the **application process**, not the investigator's shell.
4. For files: inspect parent paths, owner, mode, ACLs, mount source/read-only flags, SELinux/AppArmor contexts.
5. For volumes: inspect driver, `fsGroup`, user namespace mapping, shared access, and chown/chmod support.
6. For syscalls/sockets/ports: inspect capabilities, seccomp, LSM, sysctls, and resource policies.
7. Ask whether the operation is needed. If not, fix the app; if yes, grant narrow access on that exact resource.
8. Re-test startup, rare paths, load, shutdown, secret rotation, and recovery.
9. Record outcome and owner; never keep root/privileged/`chmod 777` as permanent fixes.

### 18.4. “Quick Fixes” to Avoid

~~~text
Not recommended:
  USER root             # to bypass all file write errors
  chmod -R 777 /app      # grants write access to every UID
  privileged: true      # expands runtime privileges broadly
  CAP_DAC_OVERRIDE      # bypasses DAC checks instead of fixing paths
  mount docker.sock     # exposes unrelated host administration paths
  dropping readOnlyRootFilesystem / seccomp / SELinux without analysis
~~~

`permission denied` is a **signal about privilege boundaries**. Sound engineering understands the boundary, validates legitimate needs, and opens the smallest necessary exception—rather than erasing the boundary.

## 19. Threat Scenarios When `USER` Is Misused

These scenarios are **conditional hypotheses**, not proof any specific container is compromised. Use them to select controls matched to assets, access paths, and actual privileges.

### 19.1. Scenario A — Creating a User but Forgetting `USER`

**Context:** an image includes account `app` (UID 10001), yet the Dockerfile's final stage omits `USER` over a root-default base. CI greps for `useradd` and marks it “hardened.”

- **Weakness:** having a user DB entry does not mean processes run under it.
- **Impact path:** if the app is exploited while running as UID 0, attackers gain whatever privileges root holds inside that namespace and mounts.
- **Evidence needed:** final `Config.User`, Pod/Compose overrides, and process `Uid/Gid`.
- **Mitigation:** declare `USER 10001:10001` in final stage, enforce runtime policies, and test live process identity instead of grepping `useradd`.

### 19.2. Scenario B — Valid `USER`, Yet Code Is Writable by App User

**Context:** image runs UID 10001, yet all of `/app` received `chown -R 10001` and writable mounts. The app supports file uploads or suffers path traversal.

- **Weakness:** the process can overwrite executables/scripts/configs wherever it holds write rights.
- **Conditional impact:** compromising the process enables modifying the application in-place or across subsequent runs depending on mounts/persistence.
- **Evidence:** `/app` owner/modes, rootfs mount flags, upload paths, entrypoint, and file execution behavior.
- **Mitigation:** keep code/config root-owned/read-only, isolate writable uploads/state/cache into tightly scoped paths/volumes, validate paths.

**Subtlety:** non-root does not equal immutable code. An unprivileged user still controls files it owns and can write.

### 19.3. Scenario C — Runtime Override Runs Root Despite Secure Dockerfile

**Context:** final image sets `USER 10001`, yet a manifest or Compose file adds `user: "0"` as a quick volume fix and leaves it after rollout.

- **Weakness:** live runtime identity diverges from the image default.
- **Consequence:** actions previously blocked by DAC may succeed depending on capabilities and namespaces, increasing exploit impact.
- **Evidence:** effective Pod/Compose spec, admission decisions, `Config.User`, process Uid/Gid, change tickets.
- **Mitigation:** fix volume permissions at source, enforce `runAsNonRoot`/admission, alert on non-allowlisted UID 0, expire exceptions.

### 19.4. Scenario D — Non-Root Holds Sensitive Group Privileges

**Context:** non-root process carries a supplementary GID matching the Docker/CRI socket group or shared secret directory; a hostPath/socket is mounted.

- **Weakness:** non-root UID still grants administrative/sensitive access via group membership.
- **Consequence:** container can reach admin daemons or read group-permitted secrets depending on runtime/LSM/ACLs.
- **Evidence:** `/proc/<pid>/status` Groups, socket owner/GID/mode, mounts, Pod `supplementalGroups`, and RBAC/admission.
- **Mitigation:** never mount admin sockets, never grant infra groups to apps, segregate volumes, scope ServiceAccounts; audit numeric GIDs, not just names.

### 19.5. Scenario E — Root Entrypoint Self-`chown`s Data at Startup

**Context:** an image entrypoint shell script starts as root to run `chown -R /data` before dropping privileges. Storage is a large PVC shared across Pods.

- **Weakness:** startup requires root, risks altering ownership of unrelated data, and slows boot linearly with file count.
- **Risk:** broad ownership changes corrupt isolation across workloads and open path-handling bugs in startup scripts.
- **Evidence:** entrypoint scripts, mount paths/sources, PID 1 startup user, PVC owner/ACLs, runtime constraints.
- **Mitigation:** provision ownership/ACLs via storage/CSI/`fsGroup`, avoid recursive startup chowns, launch directly as non-root.

### 19.6. Scenario F — Non-Root Image Holds Over-Privileged Credentials

**Context:** API runs as UID 10001 yet mounts a Kubernetes ServiceAccount token permitted to edit all namespace secrets alongside broad egress.

- **Weakness:** file/UID isolation does not restrict API server token permissions.
- **Consequence:** on app compromise, attackers abuse **legitimate token rights** regardless of non-root UID.
- **Evidence:** service account, RBAC bindings, token scopes, Secret mounts, network policies, audit logs.
- **Mitigation:** disable automount unless required, enforce least-privilege RBAC, separate service accounts per workload, short-lived credentials, monitoring.

### 19.7. Prioritizing Findings

| Finding | Indicative Review Priority | Why? |
| --- | --- | --- |
| Public app final image running UID 0 without justification | High | Expands available privileges across operations |
| Non-root app mounting rootful daemon socket | Critical | Non-root cannot stop host administration access |
| `/app` writable by runtime user receiving untrusted input | High | Raises risk of code/config modification |
| PVC owner mismatch stopping app startup | High operational priority | Causes outages; apply narrow fix without escalating privileges |
| Numeric UID lacking passwd entry while app runs cleanly | Context-dependent | Not an error if dependencies skip NSS |
| Image creates user account without final `USER` | High | Runtime defaults may fail reviewer expectations |

Actual severity depends on workload sensitivity, mounts, capabilities, LSM, secret/API scopes, and exploit conditions. Never conclude “container escaped” just from root, or “fully safe” just from non-root.

## 20. Automated Checks in CI/CD and Admission

### 20.1. Image Acceptance Criteria

Before signing/promoting a final image, pipelines can enforce:

| Control | Required Evidence | What Not to Do Alone |
| --- | --- | --- |
| Base provenance | Verified registry/repository/digest signer/provenance/scan | Trust image name or tag |
| User creation | Non-colliding UID/GID, base-valid account semantics | Grep for `useradd` string |
| Final `Config.User` | Policy-compliant numeric non-root UID/GID or explicit exception | Grep for any `USER` in builder |
| Runtime process | Live process test running expected UID/GID | Run `id` in builder stage |
| File owner/mode | Non-writable code/config, minimal write paths | Blanket `chown -R app:app /app` |
| Volumes | Test data/temp/secret paths on representative storage | Trust in-image permissions alone |
| Privilege controls | Capabilities, `no-new-privs`, seccomp/LSM, read-only rootfs | Set `USER` and skip runtime policy |
| Compatibility | Startup, health, DNS/TLS, load, shutdown, recovery | Only run `--version` |
| Supply chain | Locked dependencies, SBOM/CVE, final signature/provenance | Ship unverified images to production |
| Policy drift | Admission blocks unapproved `runAsUser: 0` | Assume all deployments follow image defaults |

### 20.2. Clear Pipeline Workflow

~~~mermaid
flowchart TD
    A["Review Dockerfile / source / dependencies"]
    B["Verify base digests / provenance / SBOM"]
    C["Build image in controlled builder"]
    D["Inspect final Config.User and permissions"]
    E["Run non-root smoke tests in lab"]
    F["Test read-only rootfs, volumes, caps/seccomp"]
    G{"Evidence PASS policy?"}
    H["Block + issue/exemption review"]
    I["Scan, attest, sign final image digest"]
    J["Admission: enforce runtime identity"]
    K["Monitor actual UID/GID post-deploy"]
    A --> B --> C --> D --> E --> F --> G
    G -->|No| H
    G -->|Yes| I --> J --> K
~~~

**Never allow untrusted code to self-certify:** pull-request scripts can print `PASS` without testing anything. Protected jobs/services must evaluate policies and emit signed evidence with segregated signing keys.

### 20.3. Static Linting Checks

Dockerfile linters/build checks catch some ordering, syntax, or policy flaws:

- Final stage missing non-root `USER` when required by policy.
- `USER root` appearing after non-root switch without switching back.
- Copying potentially sensitive files, `chmod 777`, or overly broad chowns.
- Unpinned base references or non-allowlisted registries.
- Mixing builder and final stage users, or `ARG` altering effective base.

However, **never treat `grep USER` as PASS**. Parse Dockerfiles with builder semantics covering new `FROM`s, `ARG`/`COPY --from`, build targets, and final image config; resolve usernames if user DBs are absent.

### 20.4. Inspecting Final Image Metadata

Simple check in authorized environments:

~~~sh
# Inspection template for existing image; does not replace runtime policy.
docker image inspect "IMAGE" --format '{{.Config.User}}'
~~~

This returns **only the image default**. CI still needs runtime tests on target platforms recorded against the final digest. Empty `Config.User` is not a default PASS; if accepted because Pods enforce `runAsUser`, record an explicit policy exception backed by deployment enforcement.

### 20.5. Non-Root Policy Pseudocode

~~~text
INPUT: final image digest, intended runtime spec, platform, policy

require image.publisher_and_digest_verified
require image.scan_and_sbom_policy_passed

default_user = inspect_final_image_config(image, platform).User
require default_user resolves to numeric non-root UID
       OR documented exception with enforced runtime UID

require code_and_config_are_not_writable_by_application_uid
require write_paths_are_scoped_and_have_compatible_permissions
require no_unnecessary_setuid_or_file_capabilities

run representative tests with:
    UID/GID from intended deployment policy
    read-only rootfs and required volumes
    minimal capabilities, seccomp and applicable LSM
    no host runtime socket and no extra secrets

require startup, health, data/write and shutdown tests pass
require effective UID/GID and capabilities match policy
require deployment admission rejects unauthorized UID 0

approve and sign final artifact digest, store evidence/owner/date
~~~

This is **pseudocode**, not a prebuilt API. Inspect file owners/modes via image filesystem inspection or compatible runtime checks. If a distroless image lacks a shell, do not mark “unable to run `id`” as failing; use runtime/agent observations and alternate evidence.

### 20.6. Governing Root Exceptions

Certain system agents, init tasks, or specialized workloads legitimately need elevated rights. Policies should demand:

1. Which operation cannot execute non-root?
2. Can privileged tasks move to an isolated component?
3. Are privileges bounded by node pools, ServiceAccounts, seccomp/LSM, networks, and mounts?
4. Were both functionality and blast radius tested?
5. Who approved, when does the exception expire, and what triggers removal?

Never rubber-stamp `privileged` for system workloads; conversely, avoid blanket bans without formal exception governance.

## 21. Common Misconceptions About `USER` and Non-Root Execution

| Misconception | Accurate Understanding |
| --- | --- |
| “Simply running `RUN useradd app` makes the app non-root.” | Creating an account does not set runtime identity; `USER` or runtime `securityContext` is required. |
| “Any `USER 10001` anywhere in the Dockerfile suffices.” | Verify the **final stage** and runtime overrides. |
| “`USER` chowns previously `COPY`d files.” | `USER` sets process identity; it does not retroactively alter file ownership. |
| “`COPY` after `USER app` automatically belongs to `app`.” | Copied files follow builder/`--chown` semantics, not `USER`. |
| “Non-root must own all code in `/app`.” | Code/config should generally stay root-owned/read-only to the app; only state paths need write rights. |
| “`chmod 777` is standard for non-root support.” | It over-exposes files; configure exact UID/GID/ACLs and target paths. |
| “UID 10001 is the only standard secure UID.” | Many non-root UIDs are valid; align with platform, volumes, namespaces, and policy. |
| “Having a username in `/etc/passwd` guarantees it runs as that user.” | Account databases and live process credentials are distinct. |
| “Images without `/etc/passwd` cannot run non-root.” | Numeric UID/GID runs without usernames; some libraries still expect NSS. |
| “Shell `nologin` stops apps from running commands.” | Shell config governs logins; it does not revoke code/process privileges. |
| “`USER app` is always better than `USER 10001`.” | Names aid readability, yet runtimes/Kubernetes may struggle to verify numeric identity; choose to fit needs. |
| “`USER` in builder transfers to final stage.” | New independent `FROM` stages carry fresh user configs; verify final. |
| “Build-time root means production runs root.” | Build and runtime are separate phases; final `USER` and runtime policy decide live identity. |
| “Non-root container means Docker daemon is rootless.” | Dockerfile `USER` differs from rootless daemons and `userns-remap`. |
| “Image `USER 10001` prevents overriding to root.” | Docker/Compose/Kubernetes can override users if permissions/admission allow. |
| “`runAsNonRoot` automatically fixes permission errors.” | It constrains identity; it does not chown images/PVCs or add missing rights. |
| “`fsGroup` chowns every Kubernetes volume.” | Depends on volume/CSI type, policy, and storage support. |
| “Chowning a path in Dockerfile fixes PVC ownership there.” | Volumes overlay image filesystems and bring independent ownership. |
| “Read-only rootfs means processes cannot write anywhere.” | Writable volumes/tmpfs mounts still accept writes. |
| “Non-root cannot bind any HTTP port.” | High ports like 8080 work normally; low ports depend on capabilities/sysctls and network design. |
| “Non-root stops all credential theft.” | Processes still read mounted secrets and abuse provisioned API tokens. |
| “Small/distroless image with `USER` needs no seccomp.” | Syscalls, capabilities, LSM, volumes, and API privileges still require control. |
| “Lacking a shell eliminates RCE risk.” | Applications still execute logic and access granted resources. |
| “Checking `docker image inspect .Config.User` proves runtime is non-root.” | Check runtime overrides and actual running process UID/GID. |
| “If non-root breaks the app, run production as root for stability.” | Diagnose exact file/volume/cache/port failures and grant narrow rights, using reviewed exceptions only when unavoidable. |

## 22. Review Questions with Explanations

**Q1. What does `USER` in a Dockerfile affect?**  
It sets the default identity for subsequent `RUN` commands in that build stage and the default container user/group on startup. Runtimes can override it, and `USER` neither creates accounts nor chowns files.

**Q2. Why doesn't `useradd app` alone prove an image runs non-root?**  
It creates only an account record. Without `USER app` or `USER <UID>`, a root-default base still launches runtime processes as root.

**Q3. Should `USER` precede or follow root package installation?**  
Perform root-required build steps first under controlled conditions, prepare owners/modes, then switch to non-root `USER` before runtime execution instructions. Separate build stages also cut root needs in runtime images.

**Q4. Why keep code root-owned while letting the app user read/execute it?**  
Processes do not need write rights on their own code to run. Keeping code non-writable limits tampering upon compromise while isolating mutable state into separate paths.

**Q5. Does `COPY --chown=10001:10001` make files executable?**  
No. Ownership and permission modes are distinct; ensure execute bits and directory traversal rights, using `COPY --chmod` where builders support it.

**Q6. What can happen with `USER 10001:10001` when `/etc/passwd` lacks an entry?**  
The kernel launches the process under numeric UID/GID, yet libraries performing username/home lookups may fail. Test and add minimal user DB entries/env configs only if needed.

**Q7. Why doesn't setting `USER` in a builder stage secure the final image?**  
Because `FROM` starts a new stage with its own base configuration. Final stages must declare `USER` and undergo `Config.User`/runtime identity verification.

**Q8. Can `USER 10001` be used on `scratch`?**  
Yes—numeric UID/GID works without user-management utilities. Still verify binaries, runtime files, CAs, timezones, user lookups, file permissions, and builder provenance.

**Q9. Why doesn't `WORKDIR /app` guarantee the app can write to `/app`?**  
`WORKDIR` sets working directory and may create it; owner/mode and mount flags decide write access. Often, apps **should not** write to code directories anyway.

**Q10. Why can build-time `chown /var/lib/app` fail when mounting a PVC?**  
Mounting a PVC overlays the image directory's contents and permissions. Volumes maintain independent owners/ACLs and CSI policies configured at provisioning/runtime.

**Q11. How does `fsGroup` differ from `runAsGroup`?**  
`runAsGroup` sets the process primary GID. `fsGroup` controls group access and permission adjustment on supported Kubernetes volumes via kubelet/CSI; it is not a universal chown mechanism.

**Q12. Does `runAsNonRoot: true` fix images configured with a named user `app`?**  
No. If the platform cannot resolve a numeric UID for the image user, startup can be rejected. Set explicit `runAsUser` when needed and align file/volume permissions.

**Q13. Why is port 8080 preferred over port 80 for non-root apps?**  
High ports avoid requiring low-port privileges on Linux across typical configurations. Services/Ingresses terminate external 80/443 and forward to container port 8080.

**Q14. If an app needs `/tmp` under read-only rootfs, should we disable non-root?**  
No. Provide a scoped tmpfs or volume with proper permissions, size limits, and mount path. Even UID root cannot write to a read-only mounted rootfs.

**Q15. An image sets `USER 10001`, yet Compose sets `user: "0"`. Who runs the process?**  
Runtime overrides image defaults if engine/policy allows. Observe the live effective process rather than relying solely on Dockerfile inspection.

**Q16. Is a non-root process safe if it belongs to a group with access to `docker.sock`?**  
No. With a rootful daemon socket mounted and group-accessible, non-root processes gain sweeping infrastructure control via daemon APIs.

**Q17. Why is `chmod -R 777 /app` dangerous?**  
It opens broad read/write/execute permissions across code and data to unintended users/processes; assign minimal permissions only on exact needed paths.

**Q18. Do `NoNewPrivs: 1` and `CapEff: 0` protect all secrets?**  
No. They curb kernel privilege escalation paths, yet never revoke an app's authorized access to mounted Secret volumes, tokens, or APIs. Scope credentials and network/API policies separately.

**Q19. Why are both `docker image inspect` and `/proc/1/status` needed when verifying non-root?**  
`image inspect` confirms the **artifact's default user**; `/proc/1/status` confirms the **live running process** in runtime. Runtime overrides, mounts, and capabilities require direct observation.

**Q20. An app currently uses root at startup to chown volumes. What is a better option?**  
Move ownership/ACL setup to storage provisioning, CSI/`fsGroup`, or a narrowly scoped prep step rather than running application entrypoints as root by default.

**Q21. How must Dockerfiles adapt if the platform assigns arbitrary UIDs?**  
Keep code/config readable/executable per policy, allow writes via scoped groups/ACLs/volumes, avoid hardcoding fixed-UID home/write paths, and test with no matching passwd entry.

**Q22. Why are SBOM/CVE scans and base verification still vital on non-root images?**  
UID/GID restricts only part of runtime privilege. Images can still harbor vulnerable libraries, malware, or unverified origins requiring supply-chain verification.

## 23. Checklist for Completing a Secure Non-Root Dockerfile

### 23.1. Before Writing `USER`

- [ ] **Image source:** base/runner/builder comes from an approved registry/repo, digest-pinned with policy-compliant signer/provenance/SBOM/CVE evidence.
- [ ] **Permission requirements:** identified exact files read, files written, ports opened, and Secrets/APIs/volumes accessed.
- [ ] **UID/GID:** selected unprivileged ID compatible with base, volumes, user namespaces, and runtime policy.
- [ ] **User database:** verified whether username, primary group, `HOME`, NSS, or numeric UID/GID suffices.
- [ ] **OS/base:** verified user-management tools exist and syntax fits Debian/Alpine/distroless.
- [ ] **Arbitrary UID:** verified whether cluster assigns unpredictable UIDs or allows fixed UIDs.

### 23.2. Inside the Dockerfile

- [ ] **Ordering:** root steps precede final non-root `USER`.
- [ ] **Never forget switching back:** final stage sets `USER <UID>:<GID>` (or policy-compliant default).
- [ ] **More than creating a user:** verify `Config.User`; creating an account is not the end goal.
- [ ] **Immutable code:** app cannot write executables/source/configs unnecessarily.
- [ ] **Separate write paths:** set owner/mode/ACL on exact data/cache/temp directories rather than blanket `chown -R`/`chmod 777`.
- [ ] **COPY semantics:** use `--chown`/`--chmod` explicitly; never infer ownership from `USER`.
- [ ] **Multi-stage:** inspect final stage `USER` separately; verify both builder and runtime bases.
- [ ] **Secrets:** zero tokens/keys baked into image layers, `ENV`, `ARG`, or logs.
- [ ] **Entrypoint:** avoid root shell scripts dropping privileges at runtime if build/provisioning setup suffices.
- [ ] **Ports:** prefer high ports avoiding special capabilities unless justified.

### 23.3. Before Promotion and Deployment

- [ ] **Image metadata:** final `Config.User` is non-root per policy or governed exception.
- [ ] **Runtime process:** app UID/GID/groups measured on target platform, not just via debug shell.
- [ ] **Filesystem:** code readable/executable yet non-writable; data/volumes writable only as required.
- [ ] **Read-only rootfs:** tested with scoped temp/state mounts and resource limits.
- [ ] **Kubernetes/Compose:** runtime does not override to root outside policy; `runAsNonRoot`/`runAsUser`/`runAsGroup` align.
- [ ] **Volumes:** `fsGroup`/CSI/ACLs/SELinux tested; never arbitrarily chown host data.
- [ ] **Capabilities/LSM/seccomp:** kernel/MAC settings meet baseline without privileged mode or runtime sockets.
- [ ] **Application:** startup, TLS/DNS, health, logging, shutdown, load, and failure modes tested.
- [ ] **Supply chain:** final image has SBOM/scans, provenance/signatures, and deploys by approved digest.
- [ ] **Audit:** recorded owner, timestamp, evidence, and monitoring for runtime UID 0/exceptions.
- [ ] **Recovery:** safe rollback plan, UID mismatch handling, and credential rotation without loosening privileges.

### 23.4. Decision Report Template

| Item | Sample Record | Status |
| --- | --- | --- |
| Final image | `registry.example.test/approved/orders-api@sha256:<FINAL_DIGEST>` | Unverified while placeholder remains |
| Image default user | `10001:10001` | Reconciled against final `Config.User` |
| Effective runtime UID/GID | `10001/10001` | Measured on real process |
| Code owner/mode | `root:root`, app read/execute only | Checked via `stat`/image filesystem |
| Writable directories | `/var/lib/app` and `/tmp` per policy | Tested on matching volumes/mounts |
| Pod securityContext | `runAsNonRoot`, `runAsUser`, `runAsGroup`, capabilities drop | Reconciled against effective spec |
| ServiceAccount/Secrets | Strictly required permissions only | Reviewed RBAC and mount scope |
| Test result | Startup/health/data/TLS/permissions | Logs/evidence attached |
| Exception | Owner, scope, expiry, compensating controls | None if unneeded |

This table is a **reporting framework**, not verification results for an actual deployment. Never enter PASS based on unexecuted sample code, unresolved image tags, or lacking visibility into live processes/volumes.

### Conclusion

**Creating unprivileged users and placing `USER` at the right moment** is a small syntax choice with major impact on container privilege architecture: it separates build setup that may need root from unprivileged app execution, protects code/configs from tampering, scopes writable paths, and establishes clear default identity for final images.

In DevSecOps, the full lifecycle is **verify base → prepare accounts and filesystem → set non-root `USER` in final stage → test runtime UID/GID and volumes → combine seccomp/capabilities/LSM/RBAC → monitor and update images**. The real value of `USER` is proven by **processes and resources actually running compliant with policy**, never by a single Dockerfile line alone.
