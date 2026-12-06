# Upgrading Compose CLI and Checking Feature Changes Before Applying

## Objectives and Context

In the **Maintenance and Upgrades** chapter of module **DEVOPS_DOCKER_COMPOSE**, Docker Compose is the tool used to declare and operate multi-container applications together: APIs, databases/caches, networks, named volumes, environment configuration, secrets, dependencies, healthchecks, and stack creation/stop/upgrade operations. Once an application is running stably, changing the **Compose CLI** version is itself an infrastructure change that must be controlled—even without changing a single line in `compose.yaml`.

Incidents that can occur after updating the tool include:

- A new Compose key is supported on a developer's machine, yet **an older CI runner** does not recognize it, or vice versa.
- Two CLI versions merging `-f compose.yaml -f compose.prod.yaml` produce an unexpected model; an old host port stays published because the `ports` sequence was **appended**.
- Containers are unexpectedly recreated during `up` due to changes in normalization or config diff detection; a restart can disrupt the API.
- CI scripts that parse table/progress output break when output formatting changes.
- Updating Docker Desktop upgrades Compose, Docker CLI/Engine, or Buildx together, so not every failure can be blamed on Compose alone.
- A feature in the Compose Specification may be documented online while **the specific installed CLI** does not support it yet.
- Changes to image tags/digests, environment, volumes, secrets, or project names get mixed in with the CLI upgrade, making root-cause analysis harder.

**Lesson goal:** upgrade the **Compose CLI deliberately**, compare release notes and feature gates, inspect the final model, run regression labs before applying to real projects, and prepare rollback without losing data.

After this lesson, you will be able to:

1. Distinguish Compose CLI/plugin, Docker CLI, Docker Engine/API, Buildx, Docker Desktop, Compose Specification, and legacy `docker-compose`.
2. Record the **exact Compose CLI being executed**, plugin path, Docker context/daemon, Buildx, and runner environment.
3. Identify features that require a **minimum CLI version**, rather than inferring behavior from the `version:` field in YAML.
4. Build a compatibility matrix and read release notes across CLI/schema/parser, network/volume, build, flags, API, logging, and security changes.
5. Install/upgrade from trusted sources, pin versions, verify checksums/supply chain, and avoid accidentally overriding user plugins.
6. Compare before/after models with `docker compose config --quiet`, `--format json`, `--hash` (when available), checking ports, mounts, secrets, dependencies, and services.
7. Understand the limits of `--dry-run`: it previews actions, not replaces runtime smoke tests or backups.
8. Complete a **Python API + Redis AOF + config + secret + healthcheck** lab with separate baseline and preview projects, using `!override` to demonstrate merge behavior changes.
9. Verify that volumes are preserved, Redis data persists, profile tools run accurately, secrets are never printed, the API is healthy/ready, and network service DNS works.
10. Organize canary rollouts, CI/dev→staging→production promotion, go/no-go criteria, post-deployment monitoring, and tool rollback.
11. Distinguish rolling back Compose CLI from rolling back images, application schemas, or databases.
12. Write a runbook for cases where CLI rejects YAML, plugins conflict, Docker context is wrong, `up` unexpectedly recreates containers, or CI output changes.

**Safety constraints:** Exercises **must not upgrade a real Docker Engine/host**, must never run `docker compose down --volumes` on projects with real data, and must never put production secrets into config comparisons. Operations modifying stacks run only on an authorized sandbox Docker host.

## 1. Distinguish Versions Before Deciding to Upgrade

The name "Docker Compose" can refer to several distinct components:

| Component | Identifying Command / Object | Role | What Does Upgrading This Affect? |
| --- | --- | --- | --- |
| **Compose CLI** (modern plugin) | `docker compose version` | Parses/normalizes Compose model; sends create/run/update container operations to Engine | Can change CLI flags, features, and how models map to Engine requests |
| **Docker CLI** | `docker --version` | Frontend calling Docker API and CLI plugins | Can affect plugin discovery, CLI options, API negotiation |
| **Docker Engine/daemon** | `docker version` (Server) | Manages actual containers/networks/volumes on the host | Can change runtime/storage/network/Engine API; **does not change automatically just by upgrading the Compose plugin** |
| **Buildx/BuildKit** | `docker buildx version` | Builds images, caching, multi-platform | Can affect `docker compose build` if changed simultaneously |
| **Docker Desktop** | Desktop version in UI | Bundles and manages Docker CLI/Engine VM/Compose/Buildx per platform | A Desktop upgrade **can upgrade multiple components at once** |
| **Compose Specification** | Attributes documented in the Compose file reference | Defines how the Compose model is interpreted | Docs may describe attributes an older CLI does not yet execute |
| **Legacy standalone** | `docker-compose version` | Hyphenated command, formerly common with Python V1 | Should not be treated as equivalent to `docker compose` or the modern plugin |
| **Application image and runtime** | `image: ...@sha256:...` or tag | Runs specific API/Postgres/Redis code | Changing images **is distinct from** upgrading Compose CLI |
| **Package/repository source** | `docker-compose-plugin`/Desktop/manual binary | Distribution channel for Compose binary | Update, pin/rollback, and operational permissions depend on source |

**Note on the term "V2":** `docker compose` is commonly called Compose V2 to distinguish it from standalone Python V1. Over time, the plugin itself can continue advancing to **new major versions**; always record the actual output of `docker compose version` instead of assuming it is always `v2.x`. Thresholds in documentation like "Requires Docker Compose 2.24.0" mark the historical version where a feature appeared; always review release notes for the full target version range.

### 1.1. Inventory Commands Before the Change Window

Run from the terminal that will perform the upgrade, recording output **that is reviewed and scrubbed of sensitive data**:

~~~bash
# 1. Which Docker daemon?
docker context show
docker version

# 2. Compose version invoked by Docker CLI:
docker compose version

# 3. Inspect client plugin path if exposed by CLI/daemon:
docker info --format '{{range .ClientInfo.Plugins}}{{if eq .Name "compose"}}{{.Path}}{{end}}{{end}}'

# 4. If building images:
docker buildx version

# 5. Does the legacy command exist? (command not found is normal)
docker-compose version
~~~

Not every system installs hyphenated `docker-compose`. **Never upgrade V1 and assume you updated the `docker compose` plugin.**

With multiple Docker contexts, `docker compose version` prints the local client version being executed, whereas the Server section of `docker version` reports the Engine in **the selected context**, which may be a remote host. Upgrading a plugin on a laptop does not automatically update plugins installed on CI runners or other operators' machines.

### 1.2. The `version:` Field in Compose YAML Does Not Pin the CLI

An older file might say:

~~~yaml
version: "3.8"
services:
  app:
    image: nginx:alpine
~~~

Under the modern Compose Specification, top-level `version` is **obsolete/informative**: Compose uses the tool's current schema to parse, rather than switching back to an older parser simply because you wrote `3.8`.

**Do not** use `version: "3.8"` as a compatibility lock. Pin the Compose CLI version in runners/images/managed installations, validate empirically, and check feature floors. If removing `version` to silence warnings, make it **a separate model change** rather than mixing it with a CLI upgrade while investigating regressions.

### 1.3. Why the Engine API Still Matters

The CLI is a client talking to the Engine API. A newer Compose feature can parse cleanly yet still fail if:

- The Engine is too old to accept the API field or runtime option.
- A new plugin and an old Docker CLI have compatibility issues.
- Buildx/BuildKit is too old for a build feature.
- A remote Engine has a different platform/architecture from the machine running the CLI.
- The Docker Desktop VM has different network/filesystem characteristics than native Linux.

Therefore, **`docker compose config --quiet` passing is not enough**: the next step must exercise `up`, healthchecks, networking, volumes/secrets, and real operations on an Engine equivalent to production.

## 2. Profile the Change Before Selecting a Target Version

A Compose CLI upgrade proposal should include at least:

~~~text
Change: Upgrade Compose CLI
Component scope: Compose CLI plugin only / Desktop bundle / tool image
Old Compose version:  (fill from actual version command)
New Compose version:  (fill approved target version)
Docker CLI/Engine:    (record both Client and Server)
Buildx:               (if affecting builds)
Architecture/OS:      Linux amd64/arm64, macOS, Windows, CI runner...
Docker context:       exact sandbox/staging/production host
Affected projects:    project name, -f list, profiles, env-file, images
Features required:    YAML keys/CLI flags and min version
Expected behavior:    parse, ports, volumes, networks, health, secrets, build, logs
Backup/rollback:      old binary/package, application/data safeguards
Acceptance:           model parity + smoke + no unintended recreate + monitoring
Owners/approvals:     ...
~~~

### 2.1. Read Release Notes Across the **Entire Version Span**

If current is A and target is B, review **all changes from A to B**, not just B's notes. Prioritize official sources:

- [Official Docker Compose release notes](https://docs.docker.com/compose/release-notes/).
- [GitHub Releases for docker/compose](https://github.com/docker/compose/releases) for tags, assets, SHA-256/checksums, breaking changes, regression fixes, and provenance when available.
- [Compose File Reference](https://docs.docker.com/reference/compose-file/) and per-field documentation.
- [Docker Engine release notes](https://docs.docker.com/engine/release-notes/) **only when** the change window also touches Engine.
- Release notes for Docker Desktop/Buildx if those tools also change.

**Never hardcode "latest version" in an upgrade pipeline.** The latest version when written may differ when run. Record the **approved version/tag/digest** in the change request and test that exact release.

### 2.2. Risk Matrix to Check

| Change Area | Examples | Mandatory Checks |
| --- | --- | --- |
| Parser/Compose Specification | New fields/tags, validation/unknown keys | `config --quiet` and expected model |
| Merge and interpolation | `-f` order, `!override`, `!reset`, shell env precedence | Compare ports, environment, configs/secrets/mount targets |
| Project identity | `-p`, `name:`, `COMPOSE_PROJECT_NAME` | Never accidentally create new projects/networks/volumes |
| Startup/dependency | `depends_on`, `service_healthy`, `restart` | Verify ordering and real readiness |
| Secrets/configs | File-backed secrets, service grants, permissions | Files mounted in right services, secrets never logged |
| Network/ports | Host bind IP, port uniqueness, DNS aliases | No unintended exposure, no host port conflicts |
| Volumes/mounts | Named/external/bind volumes, relative paths | Data preserved across recreate, no wrong storage |
| Image management | Pull policy, digest, Buildx cache | No image change during CLI-only upgrade |
| Service lifecycle | `up`/`down`/`restart`/`rm`/orphans | No unexpected removal/recreation |
| CLI flags/outputs | `--dry-run`, `--format`, logs/progress | CI scripts do not misparse output |
| Engine/API compatibility | Remote daemon/OS/version | Canary runtime on equivalent Engine |
| Security | Bug fixes or changed default behavior | Least privilege, socket access, CVEs, and supply chain |
| Performance | Parallel pulls/creates, build concurrency | Disk/CPU/memory/network stay within thresholds |

### 2.3. Feature Gates Are **CLI Version Requirements**, Not YAML Versions

Below are version milestones noted in the Docker Compose reference/Compose Specification. They help identify when a model requires a **minimum CLI level**; still verify on the actual target version and check notes for major changes.

| Attribute / Feature | Documented Milestone | Risk on Older CLIs |
| --- | --- | --- |
| `depends_on.<dep>.restart: true` | Docker Compose 2.17.0 | Restart dependency semantics missing as expected |
| `depends_on.<dep>.required: false` | Docker Compose 2.20.0 | Old CLI fails to recognize/apply optional dependency |
| `services.<name>.attach: false` | Docker Compose 2.20.0 | Different log handling or unrecognized field |
| `services.<name>.develop` | Docker Compose 2.22.0 | Dev/watch sync model unsupported |
| `env_file` long syntax `required: false` | Docker Compose 2.24.0 | Optional env file may be treated as mandatory |
| Merge tag `!override` | Docker Compose 2.24.4 | YAML tag rejected or sequence cannot be fully replaced |
| `env_file` long syntax `format: raw` | Docker Compose 2.30.0 | Strings with `$`/quotes parsed differently |
| Global `--dry-run` | Check `docker compose --help` on target version | Not all older versions share the exact flag or behavior |

**Optional dependency example:**

~~~yaml
services:
  web:
    image: nginx:alpine
    depends_on:
      optional_metrics:
        condition: service_started
        required: false
  optional_metrics:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles: [metrics]
~~~

On versions supporting `required: false`, omitting the optional metrics service need not block `web` from starting; older versions must be tested explicitly. This example illustrates schema only, not a complete production model.

**Raw env file example:**

~~~yaml
services:
  worker:
    image: alpine:3.21
    env_file:
      - path: ./demo.env
        format: raw
~~~

`format: raw` preserves values containing quotes/`$`; it is **not a secret encryption mechanism**. If contents include real credentials, injecting them into the environment still poses exposure risks via runtime/metadata.

### 2.4. `!override` and the "Accidentally Opened Another Port" Bug

Consider the base:

~~~yaml
services:
  api:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
~~~

If the override writes only:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:18443:80"
~~~

Per merge rules, `ports` items have a unique key matching the tuple `{ip,target,published,protocol}`. Because 18080 and 18443 differ, **both can remain** in the merged model.

To keep **only** the new port on supporting CLIs:

~~~yaml
services:
  api:
    ports: !override
      - "127.0.0.1:18443:80"
~~~

Thus upgrading to use `!override` is not merely "prettier syntax": it alters **the security posture of host ports**. Trust only the final configuration rendered by `docker compose config` and verified at runtime; never rely on eyeballing two YAML fragments.

**Note:** `!reset` clears a value to its default type, while `!override` completely replaces the value with the specified one; these are Compose-specific YAML tags, so a generic YAML linter unaware of those constructors may report errors even though modern Compose understands them. Configure CI tools/linters appropriately instead of blindly deleting tags.

## 3. Choose an Upgrade Channel Suited to the Environment

### 3.1. Linux Installing Compose Plugin via Docker Package Repository

On Debian/Ubuntu with the official Docker repository, Docker docs describe updating the plugin as:

~~~bash
sudo apt-get update
sudo apt-get install docker-compose-plugin
docker compose version
~~~

**This command selects the package version currently offered by the repository**, rather than pinning a version approved under change control. If a specific version is needed:

~~~bash
apt-cache madison docker-compose-plugin
~~~

Pick the exact available package version from the repository, check dependencies, and **apply the change on an approved host**. Template example (do not copy placeholder verbatim):

~~~bash
APPROVED_PKG_VERSION="REPLACE_WITH_EXACT_APT_PACKAGE_VERSION"
sudo apt-get install "docker-compose-plugin=$APPROVED_PKG_VERSION"
docker compose version
~~~

Do not assume a version string like `v2.24.4` is directly usable as an apt package version; Debian package versions often include suffixes/build metadata. Do not upgrade `docker-ce`/Engine or `containerd.io` solely to update the CLI unless compatibility/dependencies are reviewed and approved in the same change.

On RPM-based systems, use the managed Docker package source:

~~~bash
dnf list --showduplicates docker-compose-plugin
# Select the approved version and upgrade the package using your distro's tooling.
~~~

Package names, `dnf/yum` tooling, and repositories vary by distribution. On production hosts, use your organization's package management, fleet management, or standard base images rather than ad hoc manual steps.

### 3.2. Docker Desktop: Scope May Extend Beyond Compose

On macOS, Windows, and some Linux Desktop setups, Docker Desktop **bundles Compose**. Upgrading Desktop is usually not a standalone plugin binary update; it can alter Docker Engine inside the VM, Docker CLI, networking, filesystem sharing, and Buildx.

Before updating:

1. Record Docker Desktop version and Compose/Engine/Buildx Client+Server versions.
2. Check release notes and Desktop OS compatibility.
3. Assess impact on volumes, contexts, Kubernetes (if enabled), proxies, filesystem mounts, and VPNs.
4. Back up critical data; never assume a VM snapshot alone suffices for recovery.
5. Test on a sandbox machine or comparable CI runner.
6. Have support/rollback plans for that Desktop version; **do not** blindly downgrade an Engine data directory.

Under Docker Desktop, do not assume `apt-get install docker-compose-plugin` on the host will replace the CLI version distributed by Desktop.

### 3.3. Manual Plugin: Check Source, Hash, and Precedence

Docker docs allow manual installation of the Compose plugin, but **manual installs do not auto-update**. Common plugin paths:

~~~text
$HOME/.docker/cli-plugins/docker-compose
/usr/local/lib/docker/cli-plugins/docker-compose
/usr/local/libexec/docker/cli-plugins/docker-compose
... distro-specific package paths
~~~

A binary in a user-level CLI plugin directory can take precedence over the package plugin, causing `apt upgrade` to succeed while `docker compose version` still returns the old version. Inspect the active plugin path, check ownership/permissions, and remove conflicting sources **only after having a rollback plan**; never delete files by guesswork.

**Never run `curl ... | sh` or download binaries without verifying source/signature.** When installing side-by-side for testing, use an approved release tag, the matching OS/architecture asset, checksum or signature/provenance from the official source, and save the binary in a path **outside** active plugin directories.

Example procedure **strictly for a Linux x86_64 sandbox**—replace placeholders before running:

~~~bash
# Pin the approved release tag from your ticket/release lock.
RELEASE_TAG="vREPLACE_WITH_APPROVED_RELEASE"
ASSET="docker-compose-linux-x86_64"
mkdir -p tools

curl -fL --retry 3 \
  "https://github.com/docker/compose/releases/download/$RELEASE_TAG/$ASSET" \
  -o "tools/$ASSET"

curl -fL --retry 3 \
  "https://github.com/docker/compose/releases/download/$RELEASE_TAG/$ASSET.sha256" \
  -o "tools/$ASSET.sha256"

(cd tools && sha256sum -c "$ASSET.sha256")
chmod 0755 "tools/$ASSET"

# Do not overwrite the system plugin:
./tools/docker-compose-linux-x86_64 version
~~~

On Linux arm64, pick `docker-compose-linux-aarch64` instead of x86_64. On macOS/Windows, use platform-appropriate assets and verification methods. If checksum/signature verification fails, **stop**—do not `chmod` or execute the binary.

**Distinguish checksums from trust:** Hashes must be verified against a trusted release source; if an attacker replaces both binary and checksum on the distribution channel, local verification alone does not prove publisher identity. Enforce your organization's signing/provenance and software supply-chain policies.

### 3.4. Keep the Old Binary for Rollback, Not Just the Version Number

Before upgrading:

- Save the exact authorized old package/binary artifact (or old runner registry/image with digest), version, SHA, platform, and retrieval location.
- Record where the plugin was found, including any PATH/user-level plugin overrides.
- Record the tested compatible Docker Engine/CLI/Buildx versions.
- Ensure permissions and tested instructions to restore the old package/binary during the change window.
- Do not touch Docker Engine's data directory during a Compose CLI rollback.
- If Docker Desktop/Engine changed simultaneously, rollback is much more complex—that is a **different change scope** requiring its own plan.

## 4. Controlled Upgrade Workflow

~~~mermaid
flowchart TD
    I["Inventory CLI / Engine / contexts"] --> R["Review release notes + CVEs + feature floor"]
    R --> B["Fetch verified candidate binary/package"]
    B --> V["Static validation: config/merge/interpolation"]
    V --> D["Semantic model diff + dry-run"]
    D --> S["Sandbox runtime: network/volumes/secrets/health"]
    S --> C{"Gates PASS?"}
    C -->|"No"| X["Halt rollout, keep old version, diagnose"]
    C -->|"Yes"| T["CI + staging/canary"]
    T --> P["Approve production rollout"]
    P --> O["Post-upgrade observation + rollback readiness"]
~~~

### 4.1. Pre-Upgrade (Preflight)

- Right Docker context and host? Is it a remote Engine?
- Right project names and `-f` Compose file list in order?
- Are shell/CI variables `COMPOSE_FILE`, `COMPOSE_PROFILES`, `COMPOSE_PROJECT_NAME` overriding expectations?
- What data do `--env-file` files hold? Are secrets interpolated directly into `environment` where rendering config could expose them?
- Is the CLI loading the plugin from a package, Desktop, or a user-level override?
- Does the update also change Engine/Buildx/images at the same time?
- Do critical datasets have off-host backups and a tested restore plan?
- Are there database migrations or secret changes? If so, **separate the changes** or prepare a coordinated recovery matrix.
- Have stakeholders approved outage thresholds, rollback tests, and canary criteria?

### 4.2. Static Validation: Never Substitute "YAML Parses OK"

Example in a real project (only when secrets/output are controlled):

~~~bash
docker compose \
  -p review-project \
  -f compose.yaml -f compose.staging.yaml \
  --env-file env/staging.env \
  config --quiet

docker compose \
  -p review-project \
  -f compose.yaml -f compose.staging.yaml \
  --env-file env/staging.env \
  config --services
~~~

This is a **syntax pattern**; ensure the named files actually exist before running. `config --quiet` checks model/merge/interpolation, but **creates no containers** and **does not prove the app runs**.

For configs without real secrets, export JSON for comparison:

~~~bash
docker compose -p review-project \
  -f compose.yaml -f compose.staging.yaml \
  --env-file env/staging.env \
  config --format json > model-candidate.json
~~~

**Save `model-candidate.json` only in an area with appropriate permissions.** Compose config can include interpolated environments, secret paths, mount paths, or hostnames. Never commit or upload raw configs containing credentials to public artifacts.

### 4.3. Compare **Semantically**, Not Just Text Diffs

A newer CLI may change key ordering, formatting/normalization, progress output, or warning messages. A large text diff does not automatically mean the deployment changed.

Objects to compare:

| Category | What to Actually Compare |
| --- | --- |
| Project/service identity | Project name, service names, replica intent, profiles |
| Images | Tag/digest, pull/build policy, platform |
| Ports | Host IP, published port, target port, protocol, exposure |
| Network | Network aliases, service DNS, `internal`, external names |
| Mounts/volumes | Source/target, read-only, named vs external, volume names |
| Configs/secrets | Logical names, file sources/targets, service grants, permission intent |
| Environment | Only keys and permitted non-secret values |
| Health/dependencies | Probe command, interval/timeout/retries, `depends_on` conditions |
| Restart/resources | Policies, memory/CPU/PIDs, security opts |
| Orphans/lifecycle | Containers at risk of being removed/recreated |
| Tool output | Whether CI parsers use JSON or parse tables with `awk`/`grep` |

**Do not treat `docker compose config --hash` as a checksum of runtime data.** Hashes can help identify service config models, yet do not prove storage state or application compatibility; if hash calculation changes across versions, inspect semantic fields before deciding to recreate.

### 4.4. `--dry-run`: Forecasts Changes, Not a Runtime Test

On supporting CLIs, example command:

~~~bash
docker compose \
  -p review-project \
  -f compose.yaml \
  --dry-run up -d
~~~

Before running on older versions, check `docker compose --help` for the `--dry-run` flag. Per Docker CLI docs, dry-run previews planned operations without modifying the application stack; use it to spot expected pulls/builds/creates/starts/recreates.

It **does not** verify DB connectivity, secret permissions, runtime healthchecks, migrations, or persistent data. Moreover, it may connect to the Engine to read state. Do not run dry-run against a production Docker context without authorization or when project info is sensitive.

### 4.5. Canary and Production Rollout

A practical sequence:

1. **CI sandbox:** validation and smoke tests using the pinned candidate CLI.
2. **Dev/test:** test a real project structure without production data, using synthetic data.
3. **Staging:** matching topology and an Engine version close to production, plus a backup/restore dress rehearsal.
4. **Production canary:** swap the CLI on one **authorized runner/host** handling a small scope; never touch the whole fleet at once.
5. **Broader production:** within the change window, run identical pre/post verification scripts.
6. **Observe:** events, process restarts, unexpected recreations, port bindings, networking, resource IO, and business errors.
7. **Close the change:** record actual running version, artifact hashes, gate results, and keep/rollback decision.

A Compose project on **a single Docker host** does not inherently provide zero-downtime rolling updates. When a new CLI runs `up -d`, a single container can be recreated and drop connections. High SLAs require load balancers, multiple replicas/hosts, traffic draining, or appropriate maintenance windows.

## 5. Compatibility Verification Lab: Current CLI vs. Candidate CLI

This lab separates **changing the tool** from **changing the application image**, using:

- `cache`: Redis 7, `PING` healthcheck, AOF on a named volume.
- `app`: Python 3 HTTP server reading environment variables, a config file, and a secret file, connecting to Redis over service DNS.
- `inspector`: service under the `diagnostics` profile, verifying DNS and confirming it is **not** granted the app secret.
- `compose.yaml`: baseline model compatible with many Compose V2 releases.
- `compose.preview.yaml`: uses `ports: !override`, requiring a CLI that supports the tag, to **publish only the new port**.
- `env/lab.env`: non-secret interpolation values.
- Two projects: `compose-upgrade-base` and `compose-upgrade-preview`, sharing no networks or volumes.
- Two CLIs: the existing one via `docker compose` and the candidate invoked by **verified binary path**, without replacing the default binary.

**You do not need to actually upgrade the system plugin to do this lab.** If you do not have a verified candidate binary yet, run the steps with your current CLI and note that it tests **single-version** behavior rather than an A/B upgrade.

### 5.1. Prerequisites and Directory Structure

Requirements: Docker Engine/Desktop supporting Linux containers, current Docker Compose CLI, permission to run sandbox containers, approved internet/pull access or pre-cached images; TCP host ports **18661** and **18662** free. Python 3 on the host for generating the demo token and checking JSON, plus `curl` for HTTP smoke tests.

~~~text
compose-cli-upgrade-lab/
├── compose.yaml
├── compose.preview.yaml
├── app.py
├── env/
│   └── lab.env
├── config/
│   └── banner.txt
├── private/
│   └── lab_token
├── tools/
│   └── docker-compose-linux-x86_64    # optional, verified candidate
├── .audit/                             # JSON models from lab, do not commit
└── .gitignore
~~~

Shell paths below target Linux/macOS/WSL with a POSIX shell. On Windows PowerShell, adjust variables and paths for the platform. If running a remote Docker Engine, published `127.0.0.1` binds on the **Docker host**, not necessarily reachable from your laptop running the CLI.

Create subdirectories:

~~~bash
mkdir -p env config private tools .audit
chmod 700 private .audit
~~~

`.gitignore`:

~~~gitignore
private/
tools/
.audit/
.env.local
*.pem
*.key
~~~

**Never run the lab on a production Docker context.** Check:

~~~bash
docker context show
docker compose version
docker version
~~~

### 5.2. Create Non-Secret Configuration Inputs

`env/lab.env`:

~~~dotenv
LAB_FLAVOR=baseline
LAB_BASE_PORT=18661
LAB_PREVIEW_PORT=18662
~~~

`config/banner.txt`:

~~~text
COMPOSE_UPGRADE_COMPATIBILITY_LAB
~~~

Generate a dummy token on the lab machine without printing its contents:

~~~bash
python3 - <<'PY'
from pathlib import Path
import secrets

path = Path("private/lab_token")
path.parent.mkdir(parents=True, exist_ok=True)
if path.exists():
    raise SystemExit("Refusing to overwrite lab token")
path.write_text(secrets.token_urlsafe(32) + "\n", encoding="utf-8")
path.chmod(0o600)
print("Lab token created: [REDACTED]")
PY
~~~

The token file **contains no production credentials**. In local Compose, file-backed secrets are not a vault/KMS and the host source file still requires protection. The lab Python image uses the default user so it can read the secret source file; when running non-root in production, design ownership/ACLs/secret providers and verify actual permissions.

### 5.3. Write `app.py`

~~~python
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FLAVOR = os.environ["APP_FLAVOR"]
CACHE_HOST = os.environ["CACHE_HOST"]
BANNER = Path("/etc/lab-banner.txt").read_text(
    encoding="utf-8"
).strip()
LAB_TOKEN = Path("/run/secrets/lab_token").read_text(
    encoding="utf-8"
).strip()

if len(LAB_TOKEN) < 16:
    raise RuntimeError("Lab token file is missing or invalid")


def cache_ready():
    try:
        with socket.create_connection((CACHE_HOST, 6379), timeout=2) as conn:
            conn.settimeout(2)
            conn.sendall(b"*1\r\n$4\r\nPING\r\n")
            reply = conn.recv(64)
        return reply.startswith(b"+PONG")
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Never print headers, tokens, or request bodies.
        pass

    def send_text(self, code, value):
        payload = value.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == "/healthz":
            self.send_text(200, "alive\n")
            return

        if self.path == "/readyz":
            ready = cache_ready()
            self.send_text(
                200 if ready else 503,
                "ready\n" if ready else "cache-not-ready\n",
            )
            return

        if self.path == "/":
            self.send_text(
                200,
                f"flavor={FLAVOR}\n"
                f"banner={BANNER}\n"
                f"cache_ready={cache_ready()}\n"
                "secret_loaded=yes\n",
            )
            return

        self.send_text(404, "not-found\n")


print("Lab app started; secret is not logged", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

The app never prints the token to HTTP/logs; it only outputs a flag indicating the secret loaded. It lacks TLS/auth/rate limiting and is strictly for a loopback sandbox. `/readyz` checks `PING` over service DNS, whereas `/healthz` checks only that the HTTP process responds.

### 5.4. Create Baseline `compose.yaml`

~~~yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    networks:
      - private_app
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
    restart: "no"

  app:
    image: python:3.12-alpine
    command: ["python", "-u", "/opt/lab/app.py"]
    volumes:
      - ./app.py:/opt/lab/app.py:ro
    environment:
      APP_FLAVOR: ${LAB_FLAVOR:?LAB_FLAVOR is required}
      CACHE_HOST: cache
      PYTHONDONTWRITEBYTECODE: "1"
    configs:
      - source: app_banner
        target: /etc/lab-banner.txt
    secrets:
      - lab_token
    networks:
      - private_app
    ports:
      - "127.0.0.1:${LAB_BASE_PORT:?LAB_BASE_PORT is required}:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s
    restart: "no"

  inspector:
    image: python:3.12-alpine
    profiles: [diagnostics]
    networks:
      - private_app
    command:
      - python
      - -c
      - |
        import socket
        from pathlib import Path

        ip = socket.gethostbyname("cache")
        assert not Path("/run/secrets/lab_token").exists()
        print("cache_dns_resolved=yes")
        print("inspector_secret_present=no")
    restart: "no"

volumes:
  cache_data:

networks:
  private_app:

configs:
  app_banner:
    file: ./config/banner.txt

secrets:
  lab_token:
    file: ./private/lab_token
~~~

**Boundaries to verify:**

- `cache_data` is a logical volume. When two projects have different `-p` names, Compose creates distinct physical volume names unless you use `external: true` or a fixed `name:`.
- `private_app` is the project network; `app` locates `cache` via service-name DNS.
- `app` is granted config `app_banner` and secret `lab_token`; `inspector` is not granted the secret.
- `cache` does not publish the Redis port to the host; `app` publishes only on loopback.
- `depends_on.condition: service_healthy` governs Compose `up` orchestration; it does not guarantee the Engine restarts containers in dependency order after a host reboot.
- `restart: "no"` intentionally avoids automatic restarts masking exit states in the lab; production may pick another policy after assessment.
- No fixed `container_name` is set, preventing collisions between the two projects.
- No top-level `version:` key; the running CLI interprets the Compose Specification per its capabilities.

### 5.5. Create Override Using the Target Feature: `compose.preview.yaml`

~~~yaml
services:
  app:
    environment:
      APP_FLAVOR: preview
    ports: !override
      - "127.0.0.1:${LAB_PREVIEW_PORT:?LAB_PREVIEW_PORT is required}:8000"
~~~

**Expected merged outcome:**

- `APP_FLAVOR=preview` overrides the baseline value.
- **Only one** published port 18662 for preview, **with port 18661 absent** in the preview project.
- The cache service, named volume, config, secret, healthcheck, and dependency remain untouched.

A CLI that is too old may reject the `!override` YAML tag; that is proof the feature gate is unmet, **not a reason to delete the tag** and accidentally open an extra port.

### 5.6. Prepare the Candidate CLI **Without Overwriting the Running One**

If your organization provides a verified candidate binary, place it at:

~~~text
./tools/docker-compose-linux-x86_64
~~~

On Linux x86_64:

~~~bash
CANDIDATE="./tools/docker-compose-linux-x86_64"
"$CANDIDATE" version
docker compose version
~~~

Record both **candidate** and **current baseline** outputs. If you don't have a candidate yet, use the source + checksum procedure from Section 3.3 after choosing a real release tag. **Never run the placeholder download script `vREPLACE_WITH_APPROVED_RELEASE` verbatim.**

For ARM/Windows/macOS, binary names and invocations differ. Run the binary matching your OS/architecture; do not rename an x86_64 asset and try it on a different CPU.

Also check the shell session's Docker context/`DOCKER_HOST`/`DOCKER_CONTEXT`. A standalone new binary still talks to the current/remote Engine and operates on **the same daemon**; sitting in `tools/` does not create a "separate Engine sandbox".

### 5.7. Baseline CLI: Check Baseline Model **Without Creating Containers**

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml \
  --env-file env/lab.env \
  config --quiet

docker compose -p compose-upgrade-base \
  -f compose.yaml \
  --env-file env/lab.env \
  config --services

docker compose -p compose-upgrade-base \
  -f compose.yaml \
  --env-file env/lab.env \
  config --profiles
~~~

Expect `app`, `cache`, and profile `diagnostics` for `inspector`. `config --services` lists optional services in the model too, which does not mean `inspector` starts during a default `up -d`.

To record a JSON model **using only dummy lab data**:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml \
  --env-file env/lab.env \
  config --format json > .audit/base-current.json
~~~

**Do not export raw JSON into public artifact directories if a production model has interpolated secrets.** The lab uses a file-backed secret, so the JSON model contains the source path rather than the token value read in-process.

### 5.8. Candidate CLI: Check the Same Model Before Testing the New Tag

~~~bash
"$CANDIDATE" -p compose-upgrade-base \
  -f compose.yaml \
  --env-file env/lab.env \
  config --quiet

"$CANDIDATE" -p compose-upgrade-base \
  -f compose.yaml \
  --env-file env/lab.env \
  config --format json > .audit/base-candidate.json
~~~

Compare baseline and candidate models:

~~~bash
diff -u .audit/base-current.json .audit/base-candidate.json
~~~

`diff` returns exit code `1` if differences exist; **do not immediately assume the upgrade failed**. Read the semantic differences: images, ports, mounts, environment, secret grants, service names, healthchecks, networks, and volume sources. It may simply be key order or output normalization differences between versions.

To compare with sorted keys, use `jq -S` if installed:

~~~bash
jq -S . .audit/base-current.json > .audit/base-current.sorted.json
jq -S . .audit/base-candidate.json > .audit/base-candidate.sorted.json
diff -u .audit/base-current.sorted.json .audit/base-candidate.sorted.json
~~~

This compares JSON output, **not replacing** semantic model verification. If output contains real secret values, restrict file permissions and **never** store it in unprotected CI artifacts.

### 5.9. Candidate CLI: Validate `!override` and Export Preview Model

~~~bash
"$CANDIDATE" -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  config --quiet

"$CANDIDATE" -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  config --format json > .audit/preview-candidate.json
~~~

Use a host Python script to verify **exactly one published port** in the candidate JSON:

~~~bash
python3 - <<'PY'
import json
from pathlib import Path

base = json.loads(Path(".audit/base-candidate.json").read_text())
preview = json.loads(Path(".audit/preview-candidate.json").read_text())

def assert_one_port(model, expected):
    ports = model["services"]["app"]["ports"]
    assert len(ports) == 1, ports
    item = ports[0]
    assert str(item["published"]) == str(expected), item
    assert str(item["target"]) == "8000", item
    assert item.get("host_ip") == "127.0.0.1", item

assert_one_port(base, 18661)
assert_one_port(preview, 18662)
assert base["services"]["app"]["environment"]["APP_FLAVOR"] == "baseline"
assert preview["services"]["app"]["environment"]["APP_FLAVOR"] == "preview"

print("Semantic model gate PASS: ports and APP_FLAVOR")
PY
~~~

If the CLI output uses a different JSON schema than expected, **do not silently skip the gate**; adjust the parser based on the real schema and review the change. The goal is to prove port 18661 **does not leak** into preview after merge.

You can test the old CLI with the override too:

~~~bash
docker compose -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  config --quiet
~~~

If the baseline version **predates `!override` support**, failing to parse is the expected feature-gate result. If baseline already supports it, both pass—not an error, and not proof on its own that the candidate is superior.

### 5.10. Preview the Plan with `--dry-run`

Only when the candidate supports it in `--help`:

~~~bash
"$CANDIDATE" --help
"$CANDIDATE" -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  --dry-run up -d
~~~

Expect the CLI to describe planned actions without moving the application stack into a deployed state. Inspect planned pull/create/start steps, dependency health readiness, and ports/volumes/networks.

**Do not look at dry-run output and assume:**

- The secret file will definitely be readable when Python starts.
- Healthchecks succeed in real runtime.
- Redis data will survive a recreate.
- Future `docker compose up` runs will never drop requests.
- App image and Engine API are fully compatible under production load.

Dry-run is **one gate in the chain**, not the entire test suite.

### 5.11. Deploy Baseline Project with Current CLI

**Run only on a sandbox Docker Engine**:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml \
  --env-file env/lab.env \
  up -d
~~~

Check status/logs:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env ps --all

docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  logs --timestamps --tail=30 app cache
~~~

On the **Docker host**:

~~~bash
curl -i http://127.0.0.1:18661/healthz
curl -i http://127.0.0.1:18661/readyz
curl http://127.0.0.1:18661/
~~~

Expected:

~~~text
flavor=baseline
banner=COMPOSE_UPGRADE_COMPATIBILITY_LAB
cache_ready=True
secret_loaded=yes
~~~

Initially Redis may take a few seconds to become ready; wait for its healthcheck and retry. `cache_ready=True` comes from a Python boolean, not Docker health status.

If running from a laptop connected to a remote Docker Engine, `127.0.0.1:18661` is on the remote host; access it through an authorized channel (e.g., SSH tunnel) instead of opening the published port publicly.

### 5.12. Deploy Preview Project with Candidate CLI

~~~bash
"$CANDIDATE" -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  up -d
~~~

Check status:

~~~bash
"$CANDIDATE" -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  ps --all

"$CANDIDATE" -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  logs --timestamps --tail=30 app cache
~~~

Check HTTP on the Docker host:

~~~bash
curl -i http://127.0.0.1:18662/healthz
curl -i http://127.0.0.1:18662/readyz
curl http://127.0.0.1:18662/
~~~

Expected:

~~~text
flavor=preview
banner=COMPOSE_UPGRADE_COMPATIBILITY_LAB
cache_ready=True
secret_loaded=yes
~~~

**Important:** In the preview project, `ports: !override` ensures the `app` service publishes only port 18662 per the model. However, **the separate baseline project** may still be publishing port 18661 simultaneously. If you see 18661 listening on the host, verify the **container/project owner** before concluding preview accidentally kept the old port.

### 5.13. Prove Networks, Volumes, and Secrets Are Not Mixed Across Projects

Write a Redis key in baseline:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  exec cache redis-cli SET lesson:cli baseline
~~~

Read from baseline:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  exec cache redis-cli GET lesson:cli
~~~

Expect `baseline`.

Read the same key from preview:

~~~bash
"$CANDIDATE" -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  exec cache redis-cli GET lesson:cli
~~~

Expect `(nil)`. Because `-p` differs, the two stacks use separate default networks and volumes.

Filtered listing:

~~~bash
docker network ls --filter "label=com.docker.compose.project=compose-upgrade-base"
docker network ls --filter "label=com.docker.compose.project=compose-upgrade-preview"

docker volume ls --filter "label=com.docker.compose.project=compose-upgrade-base"
docker volume ls --filter "label=com.docker.compose.project=compose-upgrade-preview"
~~~

Note: distinct project names **do not** prevent sharing `external` volumes or high-privilege Docker daemon access. The lab uses no external volumes and no fixed physical names.

Verify the app secret file **exists without printing its value**:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  exec app python -c \
  "from pathlib import Path; print(Path('/run/secrets/lab_token').is_file())"
~~~

Expect `True`.

Run `inspector` from preview, which has no secret grant:

~~~bash
"$CANDIDATE" -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  run --rm --no-deps inspector
~~~

Expected:

~~~text
cache_dns_resolved=yes
inspector_secret_present=no
~~~

This proves service DNS works on the network and `inspector` **did not receive the secret file per service grants**. It **does not** prove someone with Docker Engine admin privileges cannot read the source file.

### 5.14. Verify Persistence Across stop/start

Stop **only baseline Redis**, without deleting volumes:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  stop cache
~~~

While Redis is stopped, baseline `GET /readyz` should return HTTP 503. This is not necessarily caused by a CLI upgrade: the app is alive while the cache dependency is unavailable.

Start it again:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  start cache
~~~

Once cache is ready, read the key:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  exec cache redis-cli GET lesson:cli
~~~

Expect `baseline` to still exist. Redis AOF on a named volume preserves data across **clean stops**, but does not guarantee every write is fsynced during sudden power loss. Production needs a backup/restore plan; never treat a named volume as an off-host backup.

### 5.15. Test the Candidate CLI Against **Containers Created by the Old Version**

This is a high-value test: change only the Compose CLI **without** changing the model or app image, and check whether it wants to recreate existing containers.

Record baseline app's ID:

~~~bash
BEFORE="$(docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env ps -q app)"
printf 'before=%s\n' "$BEFORE"
~~~

Run `config` with candidate on **the exact same project and file set**:

~~~bash
"$CANDIDATE" -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  config --quiet
~~~

Then use candidate's dry-run if supported:

~~~bash
"$CANDIDATE" -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  --dry-run up -d
~~~

**Gate:** If the candidate proposes recreating `app`/`cache` unexpectedly even though image/model did not intentionally change, do not apply it in production yet. Investigate service configs, image/platform, Compose labels, plugin behavior, and Engine version. In an isolated sandbox, you can run actual `up -d` to see why.

To verify in the sandbox whether the ID actually holds, **only when permitted to modify lab containers**:

~~~bash
"$CANDIDATE" -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  up -d --no-deps app

AFTER="$("$CANDIDATE" -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env ps -q app)"
printf 'after=%s\n' "$AFTER"
~~~

- If `BEFORE == AFTER` and health remains good, the app was not recreated in this tested case.
- If the ID changed, the app was recreated; this **could be a regression or an intended change**, so inspect events/logs/model diffs to find the real trigger.
- Never treat an identical ID as proof that no requests were disrupted; inspect metrics, health/ready, and user-visible behavior.

**Important:** `--no-deps` only controls `up`'s dependency handling; it does not guarantee client processes aren't restarted and is not a "no disruption" flag.

### 5.16. Clean Up Both Projects Precisely Without Touching Other Data

After the lab, to keep named volumes:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  down

"$CANDIDATE" -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  down
~~~

By default `down` removes containers and networks while **preserving named volumes**. Only for **completely disposable** lab data after confirming both projects should you run `down --volumes` to delete volumes.

Never run `docker system prune` or `docker volume prune` on a shared Engine just to "clean up after an upgrade". Both commands can affect other projects' resources and destroy unbacked-up data.

After cleanup, you may delete `.audit/` temporary files and the candidate binary **per your change evidence retention policy**. Never push JSON models containing paths/credentials or private tokens to Git.

## 6. Distinguish "Testing a CLI Feature" from "Testing a Full System Upgrade"

The lab produced several pieces of evidence, each with a specific scope:

| Check | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| `compose version` | Which binary version was invoked | That Engine matches or API supports every feature |
| `config --quiet` | Model parsed/resolved/merged successfully | That app processes/secret permissions/DB actually run |
| JSON model semantic gate | Merged ports, env, service grants match intent | That kernel networking or host ports bind properly in reality |
| `--dry-run up -d` | Planned Compose operations | All runtime paths and data integrity during recreation |
| `up -d` in sandbox | Pull/create/start and basic service lifecycle | Production load, latency, or complete failure recovery |
| Health/readiness | Current probe succeeds | 100% of business flows/downstreams are healthy |
| Redis GET after stop/start | Key in volume survives a clean stop | Durability under power loss or off-host backup |
| Inspector lacks secret | Secret file was not granted to that service | That host/Docker admins cannot read the source secret |
| Same container ID | Not recreated in that specific test | Zero downtime or absence of restarts/process glitches |
| Logs/metrics after canary | Short-term operational evidence | Compatibility across untested volumes/edge cases |
| Restore drill | Tested data/version can be restored | That every future backup will succeed |

A successful Compose CLI upgrade needs a **suite of evidence**: version + model parity + runtime smoke + operation-specific tests + observation + rollback readiness. Never make a single `docker compose config --quiet` returning 0 the sole criterion.

## 7. CI/CD Gate for a New Compose CLI

Organizations with multiple environments should turn verification into a **mandatory job** instead of relying on operators opening terminals and eyeballing output.

### 7.1. Environment Testing Matrix

| Axis | Cases to Select | Why |
| --- | --- | --- |
| Compose CLI | Running version, approved candidate | Measure compatibility delta |
| Docker Engine | Same version family as staging/production; remote Engine if used | Catch API/runtime incompatibilities |
| OS/architecture | Linux amd64, Linux arm64, Desktop/Windows per fleet | Binary/plugin paths and mount behaviors differ |
| Compose file combinations | Base, base+dev, base+test, base+staging, base+prod | Merge semantics depend on `-f` order |
| Profiles | Default, debug, migrations, backup, integration | Optional services might never have been tested |
| Env file/interpolation | Complete values, missing values, shell overrides | Catch source precedence/required variables |
| Feature gates | Models using new fields/tags and legacy models | Prevent parser from silently ignoring needed behavior |
| Service lifecycle | Up, start/stop, restart, recreate, down without deleting volumes | Spot operational differences |
| Storage | Named/bind/external volumes, data before/after recreate | Catch project/volume renames causing apparent data loss |
| Network | DNS, internal networks, published ports, loopback | Especially prevent unintended exposure |
| Secrets/configs | Granted only to needed services, real UID/mode | Prevent leaks or unreadable secrets |
| CI output | JSON, logs, and exit codes | Pipelines must not rely on free-form text formatting |

**You need not run every full combination if cost is prohibitive**, yet every deployment path touching production must have at least a representative test. For high-risk new features like port merging, require **explicit output tests**, not just `config --quiet`.

### 7.2. Block Merges When Runner CLIs Are Too Old

A pipeline can pin a runner image containing the approved Docker CLI/Compose plugin version. When adopting new features:

- Document the **minimum supported Compose release** in the repository docs.
- Ensure developer, CI, staging, and deploy runners all support it or fail fast before `up`.
- With `!override`, never "fall back" to an untagged override sequence if doing so exposes extra host ports.
- With `env_file.required:false`, verify missing optional files are actually skipped without breaking startup or silently pulling another `.env`.
- With `depends_on.required:false`, verify service graphs and warnings.
- With `env_file.format: raw`, test strings with `$`/quotes using test fixtures; avoid production values in test fixtures.

Minimal POSIX shell gate example (run inside a repo containing the lab files, not production):

~~~sh
#!/bin/sh
set -eu

: "${CANDIDATE_COMPOSE_BIN:?Provide verified candidate executable}"

"$CANDIDATE_COMPOSE_BIN" version
umask 077
mkdir -p .audit

"$CANDIDATE_COMPOSE_BIN" \
  -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  config --quiet

"$CANDIDATE_COMPOSE_BIN" \
  -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  config --format json > .audit/model-ci.json
~~~

**Note:** This gate writes JSON models into `.audit` with `umask 077`, without printing directly to stdout. Lab data is dummy; in production **never** print resolved environments/secret paths to public CI logs. Inspect only safe fields within an authorized workspace and purge per retention; do not automatically upload `.audit` to CI artifacts.

### 7.3. Halt the Pipeline When a Feature Gate Fails

Rather than automatically falling back to "try next version" when the parser rejects a file, choose one of three approved paths:

1. **Upgrade the runner CLI** to a tested release supporting the new field/tag.
2. **Keep the new feature out of the model** until fleet upgrades finish.
3. **Author an alternative model semantically equivalent** on the older CLI, tested for security and lifecycle—never just strip a tag or field to make YAML errors vanish.

`!override` is dangerous because "quick-fixing" by deleting the tag can **add published ports**, widening exposure. A parser accepting YAML does not prove **security semantics** are correct.

## 8. Runbook for Rolling Out Compose CLI on Authorized Hosts/Runners

### Phase A — Pre-Change-Window Preparation

1. Define **scope**: Compose CLI plugin only, or also Docker Desktop/Engine/Buildx?
2. Record **old version, approved new version**, OS/architecture, Docker context, package source, and binary path.
3. Record **Docker Engine Server version** and verify the app's minimum API requirements.
4. Freeze Compose file revisions, `-f` order, env files, profiles, image digests, and deployment flags.
5. Create **off-host backups** of databases/uploads and verify restore plans if recreation risk exists.
6. Capture current state: `docker compose ps --all`, logs, health, container IDs, volume/network names.
7. Run `config --quiet` and save a **semantic baseline** in an authorized location.
8. Review release notes/CVEs and compatibility matrix; highlight changes carrying security risk.
9. Stage the **old binary/package** artifact and tested rollback commands.
10. Assign owner, approver, stop/rollback triggers, and post-update observation window.

### Phase B — Test the Candidate

~~~bash
# Read-only: verify exact Docker context/Engine.
docker context show
docker version
docker compose version

# Verified standalone candidate (e.g., Linux x86_64 from lab).
./tools/docker-compose-linux-x86_64 version

# Validate model in sandbox without creating containers.
./tools/docker-compose-linux-x86_64 \
  -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  config --quiet
~~~

These are **lab** commands; on real projects substitute authorized paths and resources. Never switch Docker context to production simply because the candidate passed.

Gate order:

- `config` and semantic model diff.
- `--dry-run` where available, inspecting containers slated for recreate/pull/build.
- Sandbox `up` and HTTP/DB/cache/service DNS/healthchecks.
- `stop/start`, persistence, and confirmation that named volumes are intact.
- CI output and script compatibility tests.
- Staging/canary matching production.

### Phase C — Controlled Package/CLI Application

On Linux repository-managed hosts, use the package manager per version-pinning policy. For manual installs, verify asset hashes/signatures and plugin paths; for Docker Desktop, follow fleet update channels/policies and Desktop-specific backups.

**Upgrading the Compose plugin typically does not force removal or recreation of running containers**, since the Engine continues managing them. However, **the next `docker compose up` call** may detect config/image changes and recreate containers. Therefore:

- Never combine plugin upgrade, image tag change, database migration, and volume cleanup into one step.
- Never run `docker compose down` as a "switch CLI version" step.
- Never run `docker compose down --volumes` or `docker volume prune` to "clear cache".
- Never add `--remove-orphans` unless the containers to be removed are listed and approved.
- Never run `docker compose pull` during a "CLI only" change if fetching new images is out of scope.
- Never run `docker compose up --force-recreate` just to prove the new CLI works; that is a separate lifecycle change.

### Phase D — Postflight and Observation

Record:

~~~bash
docker compose version
docker context show
docker version
docker compose ls --all
docker compose ps --all
~~~

In the exact directory and project arguments:

~~~bash
docker compose -p approved-project \
  -f compose.yaml \
  config --quiet

docker compose -p approved-project \
  -f compose.yaml \
  ps --all

docker compose -p approved-project \
  -f compose.yaml \
  logs --timestamps --since 10m --tail=100
~~~

These commands are illustrative; use **the exact `-f` list, profiles, and `--env-file` used by real production**. Using the wrong project name during postflight can make the CLI miss services, leading an operator to think they must run `up` again.

Observe:

- Did any container IDs change unexpectedly?
- Do health/readiness and business endpoints pass?
- Are there `destroy/create` events or restart loops?
- Are host ports, bind IPs, and DNS routing accurate?
- Are named volumes/external volumes still mounted to the right sources?
- Are DB/readiness and secrets/credentials provisioned to the right services?
- Any impacts on build pipelines, pulls, logs, or Compose output parsers?
- Do CPU/RAM/I/O/disk deltas remain within thresholds?
- Are there new errors in Docker Engine daemon logs?

## 9. Rollback Plan If Regressions Occur

Rollback must **separate these cases**:

| Failure Level | Resolution | What Must Not Be Assumed |
| --- | --- | --- |
| New CLI parses/models wrongly before `up` | Halt rollout; re-run old binary/package in sandbox to confirm | No need to delete containers/volumes |
| CLI upgraded on host, containers still healthy | Restore approved old plugin package/binary, verify version/path, revalidate model | Plugin rollback **does not roll back** application images/configs |
| Already ran `up` and recreated/upgraded app/data | Separate application rollback/restore plan; check schema/data compatibility | Reverting Compose CLI **does not reverse** migrations, new data, or volume changes |
| Docker Desktop/Engine upgraded simultaneously | Use platform/vendor rollback/backup, check Engine data directory and VM | Never downgrade Engine storage/metadata by overwriting binaries |
| Secret mis-mounted or exposed | Revoke/rotate credentials, fix grants/targets, audit | CLI rollback alone does not scrub an exposed secret |
| Extra published port opened | Block exposure via approved firewall/proxy, fix merge, deploy clean model | `config --quiet` passing does not mean ports are safe |

### 9.1. Early Rollout Abort Triggers

Immediately halt further rollout if any of these occur:

- Candidate fails to parse a required model, or silently drops a mandatory field.
- Merged model has an **extra host port** or unplanned host bind IP change.
- A service gets extra secret/config grants or mounts the wrong volume.
- Candidate wants to recreate DB/cache/app outside approved scope.
- Health/readiness/smoke tests fail, crash loops appear, or authorization errors spike.
- Project/volume identity shifts making data appear "missing".
- Engine API incompatibility, Docker daemon errors, or Buildx failing to build standard images.
- Unable to retrieve the old binary or restore required state within RTO.
- Logs/monitoring lack visibility to decide whether to proceed.
- Change window expires or nobody remains on-call to observe.

### 9.2. Rolling Back a Package-Managed CLI Plugin

Exact steps depend on package repository and distro:

1. Look up the **pre-upgrade** package version recorded in the change request.
2. Verify that artifact/package is still available with trusted checksum/source.
3. Apply the old package version using the official package manager if vendor-supported.
4. Check the actual plugin path and `docker compose version` after rollback.
5. Run `config --quiet`/semantic diff and inspect container state **before calling `up`**.
6. Record the action in the change audit log.

**Never run `apt-get remove docker-compose-plugin` on a host to roll back** without verifying it won't strip the CLI needed by other deployments/CI jobs. And never delete a user-level override binary without confirming it isn't the only working version in use.

### 9.3. Rollback Is Not "Down Everything Then Up the Old Version"

An anti-pattern:

~~~bash
# DO NOT DO THIS in production just to roll back CLI:
docker compose down --volumes
docker compose up -d --build --force-recreate
~~~

That sequence can wipe database/uploads named volumes, build/pull different images, and recreate every container. It is not a CLI rollback procedure.

Tool rollback prioritizes restoring **executable/plugin selection** and evaluating the model, letting the Engine keep data/runtime undisturbed. If application/database restoration is needed, that must follow a separate change/incident procedure with backups and approvals.

## 10. Common Upgrade Incidents

| Symptom | Likely Cause | Check and Resolution |
| --- | --- | --- |
| `docker compose` still prints old version after package update | User-level plugin path overrides package binary | Check `docker info --format` plugin path, permissions/paths, fix per change |
| `docker-compose` and `docker compose` behave differently | Two distinct executables (legacy V1/plugin/standalone) | Record both versions, standardize CI invocation |
| CI runner accepts YAML while laptop fails | Mismatched Compose CLI feature floor | Pin minimum CLI version in runners/dev images |
| Parser reports unknown tag `!override` | Compose below support floor or generic YAML linter | Upgrade CLI/linter appropriately, never strip tag blindly |
| Merge publishes two ports simultaneously | Missing `!override` or expecting list replace when appending | Inspect canonical `config` ports, add semantic tests |
| `version: "3.8"` triggers obsolete warning | Top-level version no longer picks schema | Review and remove field in a separate safe change |
| `env_file.required:false` fails | Older CLI or wrong path | Verify min version and file resolution |
| `env_file.format: raw` alters variables unexpectedly | CLI lacks feature or parser formats differ | Test non-secret fixtures containing `$`/quotes |
| `config --quiet` passes yet `up` fails | Engine API/image/mount/secret/runtime differences | Test sandbox runtime, logs, Engine/Buildx versions |
| `--dry-run` is an unknown flag | Older/different CLI | Check `--help`, omit unsupported flags |
| Large `config --format json` diff | Key order, normalization, serializer changed | Compare semantic fields and sorted JSON |
| New project appears unexpectedly | Missing `-p` or changed `name`/working directory | Pin project name, check `docker compose ls --all` |
| Container ID changes unexpectedly | `up` recreated due to config/image/policy or CLI behavior | Check event timeline, config diff, image digest, labels |
| Named volume appears empty | Changed project name created a new physical volume | Check `docker volume ls` by project; never delete old volume |
| Cache/DB not ready | Startup race, differing healthcheck/dependency handling | Check logs, `service_healthy`, app retry/reconnect |
| New CLI fails builds | Buildx/BuildKit/Engine/architecture incompatibility | Check `docker buildx version`, builder info, CI build regression |
| Docker Desktop upgrade changes mounts | VM/filesystem sharing/OS behavior changed | Separate Desktop testing from plugin-only tests |
| Docker context points to production | User ran commands on a remote Engine | Run `docker context show` before any state-changing command |
| Inspector service sees secrets | Excessive grant or overly broad host mount | Review `services.<name>.secrets`/volumes, reduce privileges |
| Bind port shifts from loopback to `0.0.0.0` | Wrong model merge/interpolation | Compare `host_ip`/published and firewall rules |
| CI script parsing `ps` table breaks | CLI output format changed | Use `--format json` where supported, schema-checked parsers |
| New logs lose timestamp fields | Differing CLI flags/drivers/formats | Check `logs --timestamps` and retention |
| Plugin binary fails wrong architecture | Downloaded wrong linux x86_64/arm64 asset | Match release asset and checksum |
| Checksum mismatch | Corrupted binary or untrusted source | Stop, re-download from official source, verify signature |
| Client and Engine API mismatch | Docker CLI/Engine too old or remote daemon differs | Record Client/Server versions, test equivalent Engine |
| Unable to roll back old version | Old artifact/package not saved or Desktop changed Engine too | Stage rollback pre-rollout; never blindly downgrade data dir |
| `down --volumes` wipes DB data | Wrong cleanup run during change window | Restore from backup; remove destructive command from runbooks |
| API running yet readiness returns 503 | Dependency or credential failure | Check health/ready, logs, DNS, secret paths, DB/cache |
| `--remove-orphans` removes unintended service | Differing profiles/file sets across commands | List containers/orphans first, never auto-remove |
| Registry image changed during CLI upgrade | Floating tag or unguarded `pull` | Pin digests, separate image rollout from CLI rollout |

### 10.1. Least-Disruptive Diagnostic Approach

Before "quick-fixing" with `up --force-recreate`:

~~~bash
docker context show
docker version
docker compose version
docker buildx version
docker compose ls --all
docker compose ps --all
~~~

With the exact model/project (illustrative lab):

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env config --quiet

docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  config --services

docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  logs --timestamps --tail=100 app cache
~~~

Use `docker inspect` when container IDs, status, and actual mounts are needed, **extracting only required fields** and avoiding printing full environments/secrets. If forensics are needed, collect snapshots before `down`/`rm`, since removing containers destroys metadata needed for investigation.

## 11. Pre-Approval Checklist Before Adopting a New CLI

1. **Identify exact CLI executable path**, not just the `docker compose` command.
2. **Record current and candidate versions**, package/binary source, checksum, and OS architecture.
3. **Record Docker context/Engine Client+Server**; distinguish local CLI from remote daemon.
4. **Define change scope**: plugin-only vs Desktop/Engine/Buildx.
5. **Read release notes across the entire upgrade range**, not only the target version.
6. **List feature floors** of the current model, especially parser tags and long syntax.
7. **Do not rely on top-level `version:`** to pin parser behavior.
8. **Preserve exact `-f` order, `-p`, profiles, env files, and cwd** across all tests.
9. **Check interpolation precedence** so shell variables do not silently override targets.
10. **Verify `config --quiet` passes** for every deployable file/target combination.
11. **Diff JSON models semantically**, not just raw YAML text.
12. **Check published ports and host IPs** to prevent unintended exposure.
13. **Check secret/config service grants and mount targets** without printing secret values to logs.
14. **Check named/external volumes and project identity** to ensure storage never shifts.
15. **Verify networks/service DNS** across communicating services.
16. **Verify healthchecks/`depends_on`** in sandbox runtime.
17. **Check `--dry-run` if supported by CLI** and review proposed actions.
18. **Test Buildx/images** if the real pipeline uses `compose build/pull`.
19. **Run smoke tests** covering API, DB, cache, network, config, and secret mounts.
20. **Verify stop/start/data persistence**, never mistaking named volumes for backups.
21. **Do not add `--force-recreate` or `--remove-orphans`** unapproved.
22. **Never run `down --volumes` to switch CLI versions.**
23. **Stage the verified old CLI** and per-package/platform rollback procedures.
24. **Have backup/restore plans** for critical data if post-upgrade actions could recreate/migrate.
25. **Test CI parsers/logs and exit codes**, especially scripts parsing free-form output.
26. **Stage rollout** through CI/dev/staging/canary before production.
27. **Set clear go/no-go criteria**: features, model, uptime, errors, latency, resource usage.
28. **Assign post-change-window monitoring** and incident contact channels.
29. **Record outcomes**: binary SHA/version, project IDs, test results, diffs, and final decision.
30. **Enforce minimum CLI version in repository policy** to block models using features beyond runner support.

## 12. Self-Check Questions

**Q1.** Do `docker compose version` and `docker version` check the same thing?  
**A:** No. The first displays the Compose CLI; the second displays Docker CLI/Engine Client and Server.

**Q2.** Does upgrading the Compose plugin on a laptop automatically upgrade a remote Docker Engine?  
**A:** No. The plugin is a client; the daemon lives on its own host/context.

**Q3.** Is upgrading Docker Desktop guaranteed to be plugin-only?  
**A:** No. Desktop can update Compose, Engine, CLI, VM/networking, and Buildx simultaneously.

**Q4.** Is the hyphenated `docker-compose` command always legacy V1?  
**A:** Not necessarily, though it may point to a different executable. Inspect version/path rather than guessing from the command name.

**Q5.** Does writing `version: "3.8"` force newer CLIs to use schema 3.8?  
**A:** No. Top-level `version` is now informative/obsolete and does not pin the Compose CLI parser.

**Q6.** How do you verify whether a CLI understands `!override`?  
**A:** Check feature floors/release notes and run `config --quiet` on a file using the tag with the actual binary.

**Q7.** When an override adds port 18443 while base has 18080, why can both appear?  
**A:** `ports` merges by unique port key; two different published ports are both kept unless explicitly replaced with `!override`.

**Q8.** Is `!override` a standard YAML tag understood by every YAML linter?  
**A:** No. It is a Compose-specific tag; generic YAML parsers need appropriate support or configuration.

**Q9.** Does passing `config --quiet` prove secret files have the right permissions inside containers?  
**A:** No, runtime tests on the secret-granted service are needed.

**Q10.** Does `--dry-run up -d` replace runtime smoke tests?  
**A:** No. It previews operations without proving real app health/DB/network/secrets.

**Q11.** Why must JSON model comparisons examine semantic fields?  
**A:** Key ordering and normalization can vary between CLI versions without altering runtime intent.

**Q12.** Why check host IPs on ports in addition to port numbers?  
**A:** Binding `127.0.0.1` differs from `0.0.0.0` in exposure scope and security risk.

**Q13.** In the lab, do the base and preview projects share a named volume?  
**A:** Not under default project-scoped naming; they would only share if explicitly configured as `external` or given a fixed physical name.

**Q14.** Is the lab token granted to `inspector`?  
**A:** No. Only `app` declares `services.app.secrets`; `inspector` verifies the secret file is absent.

**Q15.** Why not print production `docker compose config` into CI logs?  
**A:** It may expose resolved environments, secret paths, and sensitive data.

**Q16.** If a candidate parser rejects a required field, should you drop that field to deploy?  
**A:** No. Upgrade to a compatible CLI, defer the feature, or design a reviewed semantically equivalent model.

**Q17.** Does upgrading the Compose CLI force all running containers to recreate?  
**A:** Not by default; containers are managed by the Engine. However, subsequent `up` commands can recreate based on model/behavior and must be tested.

**Q18.** Does `docker compose restart` apply new Compose YAML changes?  
**A:** No; to apply updated service configurations, run `up` with the exact model to recreate when appropriate.

**Q19.** Why avoid calling `docker compose pull` when the change scope is CLI-only?  
**A:** Pulling can swap images on mutable tags, introducing extra variables that complicate diagnosis.

**Q20.** Is `down --volumes` a CLI rollback step?  
**A:** No. It can delete named volume data and does not revert the CLI binary.

**Q21.** If `apt-get install docker-compose-plugin` succeeds yet `docker compose version` stays unchanged, what should you check?  
**A:** Plugin paths/overrides, actual package version, and Docker CLI plugin discovery.

**Q22.** Why stage the verified old binary/package before rollout?  
**A:** For fast CLI rollback with verified provenance, rather than hunting for an arbitrary old build during an incident.

**Q23.** If the CLI is rolled back while a DB migration stays at the new version, is the issue resolved?  
**A:** Not necessarily. Application/data rollback and schema compatibility are separate procedures.

**Q24.** Can `on-failure`, healthchecks, and startup order be fully verified with `config` alone?  
**A:** No. Model parsing checks only part of it; runtime lifecycle and dependency readiness must be tested.

**Q25.** If CI runners pin an old CLI while developers use a newer one, what is the risk?  
**A:** Developers may commit fields/tags that runners reject or interpret differently, breaking or corrupting deployments.

**Q26.** Why test Compose profiles too?  
**A:** Optional services may contain features/mounts/secrets never parsed or exercised in the default model.

**Q27.** Can a Docker Compose project gain zero-downtime rolling updates merely by upgrading the CLI?  
**A:** No. That requires topology, replicas, load balancing, traffic draining, and dedicated rollout orchestration.

**Q28.** After an upgrade, what do you compare to see whether the app was recreated?  
**A:** Container IDs, `destroy/create` events, config/image, timestamps, and deployment logs.

**Q29.** When a binary asset checksum fails, what is the right action?  
**A:** Stop, verify source/authentication mechanisms, and never install or execute an untrusted binary.

**Q30.** What should the exit criteria be for a Compose CLI change?  
**A:** Confirmed version/path, passing semantic model gates, passing runtime smoke tests, zero lifecycle/data/security regressions, stable monitoring, and ready rollback.

**Key takeaway:** **Upgrading the Compose CLI is more than running a package update command.** A safe change starts by inventorying the exact CLI/daemon/context, reading release notes and feature floors, pinning a verified candidate, comparing models semantically, testing in a sandbox project, checking data/secrets/networks/health, and rolling out with monitoring and rollback ready. **Never let a tool update silently turn into image replacement, database recreation, or deleted volumes.**

## References

- Docker Docs — [Overview of installing Docker Compose](https://docs.docker.com/compose/install/): Desktop, Linux CLI plugin, and legacy standalone.
- Docker Docs — [Install/update Compose plugin on Linux](https://docs.docker.com/compose/install/linux/): package repository, manual install, and version verification.
- Docker Docs — [Uninstall Compose](https://docs.docker.com/compose/install/uninstall/): plugin locations and identifying the installed executable.
- Docker Docs — [Compose release notes](https://docs.docker.com/compose/release-notes/) and [GitHub docker/compose releases](https://github.com/docker/compose/releases): version changes, release assets, and checksums.
- Docker Docs — [`docker compose` CLI reference](https://docs.docker.com/reference/cli/docker/compose/): `--dry-run`, `-f`, `-p`, profiles, and flags.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): interpolation, canonical model, `--quiet`, `--format json`, service hashes.
- Docker Docs — [Compose Specification](https://docs.docker.com/reference/compose-file/): current model structure.
- Docker Docs — [Version and name elements](https://docs.docker.com/reference/compose-file/version-and-name/): obsolete/informative top-level `version`.
- Docker Docs — [Compose merge rules](https://docs.docker.com/reference/compose-file/merge/): mappings, sequences, ports uniqueness, `!reset`, and `!override`.
- Docker Docs — [Multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/): `-f` order, relative paths, merging.
- Docker Docs — [Compose services](https://docs.docker.com/reference/compose-file/services/): `develop`, `attach`, runtime options.
- Docker Docs — [Compose container specification: env_file](https://docs.docker.com/reference/compose-file/container-spec/): optional `env_file.required` and `format: raw` with version floors.
- Docker Docs — [Compose workload specification: depends_on](https://docs.docker.com/reference/compose-file/workload-spec/): `restart: true`, `required: false`, and health dependencies.
- Docker Docs — [Environment variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): `--env-file` and precedence.
- Docker Docs — [Project names](https://docs.docker.com/compose/how-tos/project-name/): project identity and resource naming.
- Docker Docs — [Use profiles](https://docs.docker.com/compose/how-tos/profiles/): service profile selection and target behavior.
- Docker Docs — [Secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/): file-backed secrets and service-specific grants.
- Docker Docs — [Volumes in Compose](https://docs.docker.com/compose/how-tos/volumes/): named volumes and persistence.
- Docker Docs — [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/): create/recreate and lifecycle.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): impact on networks, volumes, and orphan resources.
- Docker Docs — [`docker compose events`](https://docs.docker.com/reference/cli/docker/compose/events/): `create/start/die/destroy` timeline.
- Docker Docs — [Docker Engine release notes](https://docs.docker.com/engine/release-notes/): read separately if upgrading Engine in the same change.
- Docker Docs — [Buildx](https://docs.docker.com/build/buildx/): build tooling and relationship with BuildKit.
