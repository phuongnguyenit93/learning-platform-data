# Backing Up Essential Configuration Without Uncontrolled Copying of Secrets

In the **Backups and Recovery** chapter of the **DEVOPS_DOCKER_COMPOSE** module, a stack is typically described by Compose files, services, networks, volumes, environment variables, healthchecks, and secrets. When a host fails, a release needs a rollback, or a CI environment must be recreated, we do not just need database data: we also need **the right configuration and deployment inputs**. However, blindly copying the Compose directory into a backup repository can inadvertently carry along passwords, API tokens, private keys, or customer data.

This lesson addresses two goals that must be achieved together:

1. **Recoverability:** identify and preserve enough Compose base/override files, runtime configs, scripts, build inputs, image versions, resource references, and runbooks to recreate the stack.
2. **Secret boundaries:** never leak secret values when taking backups, exporting `docker compose config`, archiving whole directories, or uploading CI artifacts. Secrets are **restored from a separate managed vault or rotated in a controlled manner**.

We will practice on a **Python HTTP + Redis** stack featuring Compose `configs`, file-backed `secrets`, a named volume, healthchecks, networks, and a localhost port override. The configuration copy is built **by allowlist**, checked via entry listing and checksums, and restored into a different project. The lesson also clearly distinguishes **configuration backups**, **data backups**, and **secret/key recovery**; these three tasks cannot substitute for one another.

> **Limitation:** This is a learning guide in an isolated environment, not direct instructions for backing up a live user-facing database. Do not use production tokens or data in the lab. In real systems, store copies per security policy, ensure consistent database backup/restore, and drill using authorized data.

## 1. Exactly What to Back Up, and Why?

A Compose project can run smoothly for months yet fail to rebuild because:

- `compose.prod.yaml` is lost or no one remembers the `-f` ordering used.
- Only `compose.yaml` was saved, missing the `Dockerfile`, dependency lockfiles, or migration scripts.
- Nginx files, config JSON, healthcheck scripts, or host bind-mounted configs were missed.
- A `latest` image tag was overwritten and nobody knows the tested release digest.
- The project name, external networks, volume mappings, and required host parameters were not recorded.
- Registry credentials to pull images or access to the secret manager are missing.
- Hostnames/ports/credentials changed without updating recovery documentation.
- An archive exists, yet restore was never tested; only during an incident is a missing file discovered.
- Running `tar -czf backup.tar.gz .` accidentally swept in secrets and database dump files.

**Configuration backup is preserving the inputs needed to rebuild the model**, not unconditionally snapshotting every byte at runtime. It must suffice to **redefine the system** without granting credential read access to everyone permitted to read configuration.

### Three Data Streams That Must Be Protected Separately

```mermaid
flowchart TB
    SRC["Git + Compose + non-secret configs + image digest manifest"] --> C["Reviewed config bundle"]
    S["Vault/KMS/secret manager: passwords, tokens, keys"] --> K["Restore/re-issue secrets per permissions"]
    D["DB/Redis/uploads: runtime data"] --> B["Consistent data backup"]
    C --> R["Recovery host/project"]
    K --> R
    B --> R
    R --> V["config → start → health → business and data checks"]
```

Even when all three backup types are stored on the same platform, **read permissions, encryption, retention, restore methods, and approvers** should be segregated by risk. Never assume an archive of the entire Docker data root is a safe or consistent solution.

## 2. Classifying Assets Before Selecting Files

| Group | Examples | Appropriate Handling |
|---|---|---|
| **Declarative non-secret config** | `compose.yaml`, overrides, Dockerfiles, scripts, credential-free Nginx configs, healthchecks, runbooks | Version control; allowlisted backup; review before release. |
| **Non-secret input parameters** | `APP_ENV`, `HOST_PORT`, feature flags, shareable image repositories | Can be stored with configuration after inspecting every value. |
| **Secrets/identity** | DB passwords, registry tokens, webhook secrets, TLS/SSH private keys, encryption keys, Docker CLI auth | Secret manager/vault or separately encrypted, access-controlled backup; never copied into general bundles. |
| **Runtime data** | PostgreSQL data/WAL, Redis AOF/RDB, user uploads, customer files, queue state | Back up/restore separately using consistent methods, with defined RPO/RTO targets. |
| **Recovery metadata** | Git commits, image digests, Compose file order, project name, external dependencies, data backup IDs, secret references | Store in manifests/runbooks while still classifying internal infrastructure details. |

**Do not trust filenames.** `config.yaml` can still hold a password; `app.json` can hold a private key; a `.env` file can mix harmless ports with sensitive tokens. You must inspect **contents**, not just extensions.

### Why a Volume Is Not Equivalent to a Backup

Named volumes let data survive routine `docker compose down` or container recreation, but:

- A volume on the same host can be lost if the disk or host fails.
- A bad migration can corrupt data inside the volume.
- `down --volumes` can delete project named volumes.
- Uncoordinated copying of an actively writing database can produce an inconsistent copy.
- Redis AOF has its own fsync policy and data-loss window, offering no guarantee for every job or transaction.
- Image/container layers do not replace backups of customer data.

Configuration in Git and named volumes on the host are both useful, yet **each protects only part of the system**. Real databases require snapshots or application-level backups along with restore verification.

## 3. What Belongs in a Configuration Backup

A suitable recovery bundle may include:

1. **Compose models:** base, environment overrides, profiles, `-f` ordering, and referenced configuration files.
2. **Build inputs:** Dockerfiles, dependency manifests/lockfiles, init/migration scripts if rebuilding is part of the DR plan.
3. **Runtime configs:** non-secret app JSON/TOML/YAML files, reverse proxy configs, required templates, health/smoke scripts.
4. **Safe interpolation parameters:** non-secret `--env-file`s, required variables, and where they are supplied.
5. **Service catalog:** service names, networks, port bindings, volume mounts, external resources, and OS/cgroup requirements.
6. **Release artifacts:** registries, image digests, commit/source references, platforms, and test/provenance results.
7. **Secret references:** secret IDs/names in the vault, which service needs them, owners, and restore/rotation steps; **never secret values**.
8. **Data references:** DB backup IDs, timestamps, storage locations, restore methods, schema compatibility, and backup consistency.
9. **Runbooks:** recovery order, healthchecks, smoke tests, rollback, and security verification steps.
10. **Copy policies:** download/edit permissions, encryption, retention, drill schedule, and auditing.

If code/build artifacts already reside in Git and a registry with managed redundancy, you do not strictly need to copy everything into one tar file. The goal is **avoiding a single point of failure** during a disaster, not making uncontrolled copies of everything.

### A Manifest Must Never Become a Secret Store

A safe secret entry looks like:

```yaml
# Illustrative metadata example, not a file to create in the lab.
release:
  source_commit: approved-commit-id
  image_digest: verified-sha256-reference
compose:
  files:
    - compose.yaml
    - overlays/local.yaml
  interpolation_file: env/release.env
secrets:
  admin_token:
    location: vault-reference-not-value
    owner: operations-role
    recovery_action: restore-or-rotate-by-approved-operator
data:
  redis_backup: separate-backup-reference
  consistency: verified-in-restore-drill
```

The strings above are placeholders, **not real digests or secrets**. A manifest can still expose internal infrastructure details (registry names, vault paths, database hostnames), so enforce access controls; it simply must never store passwords.

## 4. Ways Secrets Are Accidentally Leaked During Backups

### 4.1. Copying the Whole Directory

Consider this example layout:

```text
sample-stack/
├── compose.yaml
├── compose.prod.yaml
├── app/
├── .env
├── private/
│   ├── db_password.txt
│   └── signing_key.pem
├── export/
│   └── customers.sql
└── .git/
```

The command below is an **anti-pattern** and should never be used to blindly back up configuration:

```bash
tar -czf stack-everything.tar.gz .
```

The archive can include private keys, passwords, customer data, and Git history. Once uploaded to CI, object storage, or shared over chat, anyone authorized to download the copy gains access they **should never have**.

### 4.2. Misunderstanding `.gitignore`

`.gitignore` only affects untracked files in Git. It **does not filter files copied by `tar` or `cp`**. Furthermore, if a file was ever committed, adding an ignore rule does not erase old values from Git history, clones, forks, or CI caches.

Use both layers:

- `.gitignore` to reduce the risk of accidentally committing new secret source files.
- A **dedicated backup allowlist** plus content inspection to avoid capturing unapproved files.

When discovering a previously committed or exposed secret, perform **rotation/revocation, Git history/copy cleanup, and auditing** per policy—do not just delete the file from the working tree.

### 4.3. Exporting `docker compose config` or `inspect`

`docker compose config` outputs the final interpolated model, which is very useful for debugging. In real projects, however, it can print environment values, labels, paths, or credentials that were improperly placed in YAML. Similarly, `docker inspect` exposes container environment variables and metadata.

Do not assume:

```bash
docker compose config > configuration-backup.yaml
```

produces a clean copy. If someone placed `DB_PASSWORD` directly under `environment`, that command copies the password straight into the backup file. **Backing up reviewed source inputs** alongside the necessary manifest controls scope much better.

### 4.4. Docker Client Config

Docker login can store or reference auth in `~/.docker/config.json` or a credential helper. Without a protected credential helper, auth data may sit in Base64, which is **not secure encryption**. Never copy all of `~/.docker` into a bundle just “so we can log in to the registry later.”

Instead, store **the registry hostname/repository/digest** and a procedure to issue a properly scoped token from CI/the secret manager during recovery.

### 4.5. Env Files Mixed with Secrets

CLI `--env-file ./env/release.env` differs from `env_file` inside a service:

| Mechanism | Where Used | Risk During Backup |
|---|---|---|
| `--env-file` or `.env` | Compose CLI interpolation `${VAR}` | Can contain tokens even if intended only for ports/images. |
| `env_file:` under a service | Supplies runtime variables to containers | Commonly holds credentials or private endpoints. |
| `environment:` | Sets runtime environment in YAML | Secret values can leak via `config`/inspect/logs. |
| `configs:` from file | Mounts configuration into services | **Not a secret store**; contents must be reviewed. |
| `secrets:` from file | Mounts secrets into declared services | Host source files still need protection; never copy into general bundles. |

**The field name `configs` does not prove a file is non-sensitive.** An app config containing a password must still be treated as a secret, even if declared under `configs`.

## 5. Allowlist: Selective Backups

A straightforward solution is creating `backup-allowlist.txt` listing **only approved paths**:

```text
compose.yaml
overlays/local.yaml
env/release.env
config/app.json
app/server.py
backup-allowlist.txt
.gitignore
```

Then `tar -T backup-allowlist.txt` archives only those items. Do not add `private/`, `.env` containing credentials, data dump folders, the entire `.git` directory, or the Docker data root.

**An allowlist is not an absolute safety guarantee on its own.** An approved file could still contain a secret because someone recently added a value to it. A symlink inside the allowlist could point somewhere unintended. Before releasing a backup, review files, run secret scanning, and validate paths/sources per policy; never trust an allowlist modified by an untrusted pull request.

### Comparing Allowlists and Denylists

| Strategy | How It Works | Risks |
|---|---|---|
| Denylist/exclude `private/`, `*.key` | Copies nearly everything except banned patterns. | A new secret type or unusually named file still gets copied. |
| Explicit file allowlist | Copies only what was approved. | Can omit a file needed for restore, so recovery drills are mandatory. |
| Versioned repo/tags + recovery manifest | Retrieves deterministic sources and runtime references. | Depends on availability and permissions of the repo, registry, and secret store. |

Strong backups combine **allowlists + versioned sources + manifests + restore drills**. Do not just run an archive command and assume you have a recovery plan.

## 6. Lab: Python HTTP + Redis with Separated Configs and Secrets

This lab demonstrates a **non-sensitive** configuration mounted via Compose `configs`, an **admin token** file mounted via `secrets`, and Redis using a named volume. The web service publishes a port only on `127.0.0.1` via a local override. A smoke test using profile `test` checks HTTP and Redis **without needing access to the secret**.

### 6.1. Directory Tree

```text
config-safe-lab/
├── compose.yaml
├── overlays/
│   └── local.yaml
├── env/
│   └── release.env
├── config/
│   └── app.json
├── app/
│   └── server.py
├── private/
│   └── admin_token.txt       # NOT in the config bundle
├── backup-allowlist.txt
└── .gitignore
```

Create directories and files using an editor. The archive commands below assume **Bash on Linux/macOS with `tar`, `grep`, `sha256sum`, and `openssl`**; on Windows/PowerShell, apply equivalent syntax. Python runs inside containers, so no host Python installation is required.

### 6.2. Two Non-Secret Configuration Files

Create `config/app.json`:

```json
{
  "label": "config-safe-lab-v1",
  "feature_enabled": true
}
```

Create `env/release.env`:

```dotenv
APP_ENV=local
HOST_PORT=8098
```

The JSON file holds only demo parameters; the env file supplies only the environment label and port. **Do not add passwords or tokens to these two files** and continue treating them as safe; every change must be reviewed.

### 6.3. Generate a Separate Demo Token

At the root of `config-safe-lab`:

```bash
mkdir -p private
umask 077
openssl rand -hex 32 > private/admin_token.txt
```

This is a random token **for testing only**; do not print it to the terminal or logs. `umask 077` sets restrictive file permissions on typical Unix hosts. Docker Desktop, file sharing, or rootless engines can affect file readability inside containers; inspect exact permissions rather than opening permissions host-wide.

In production, secrets should come from a proper secret manager/vault with auditing and rotation. Generating a token in the lab **does not mean** you can regenerate an original encryption key to read data encrypted with an older key.

### 6.4. Write Python `app/server.py`

```python
import hmac
import json
import os
import signal
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


PORT = int(os.environ.get("PORT", "8000"))
ENV_NAME = os.environ.get("APP_ENV", "local")
REDIS_HOST = os.environ.get("REDIS_HOST", "cache")
CONFIG_FILE = os.environ.get("CONFIG_FILE", "/etc/app.json")
TOKEN_FILE = os.environ.get("ADMIN_TOKEN_FILE", "/run/secrets/admin_token")

with open(CONFIG_FILE, encoding="utf-8") as stream:
    SETTINGS = json.load(stream)

with open(TOKEN_FILE, encoding="utf-8") as stream:
    ADMIN_TOKEN = stream.read().strip()

if not ADMIN_TOKEN:
    raise SystemExit("Admin token missing or empty")


def redis_command(*args):
    packet = f"*{len(args)}\r\n".encode()
    for value in args:
        raw = str(value).encode()
        packet += f"${len(raw)}\r\n".encode() + raw + b"\r\n"

    with socket.create_connection((REDIS_HOST, 6379), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(packet)
        with conn.makefile("rb") as reply:
            line = reply.readline().strip()

    if line.startswith(b"+"):
        return line[1:].decode()
    if line.startswith(b":"):
        return int(line[1:])
    raise RuntimeError("Redis error or invalid response")


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        route = self.path.split("?", 1)[0]
        if route == "/health":
            try:
                ok = redis_command("PING") == "PONG"
            except (OSError, RuntimeError):
                ok = False
            self.respond(200 if ok else 503, {"ready": ok})
            return

        if route == "/status":
            self.respond(
                200,
                {"environment": ENV_NAME, "label": SETTINGS["label"]},
            )
            return

        if route == "/counter":
            try:
                value = redis_command("INCR", "lab:counter")
                self.respond(200, {"counter": value})
            except (OSError, RuntimeError):
                self.respond(503, {"error": "redis_unavailable"})
            return

        if route == "/admin":
            supplied = self.headers.get("X-Admin-Token", "")
            if not hmac.compare_digest(supplied, ADMIN_TOKEN):
                self.respond(403, {"error": "forbidden"})
                return
            self.respond(200, {"admin": True, "label": SETTINGS["label"]})
            return

        self.respond(404, {"error": "not_found"})


def main():
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)

    def stop(signum, frame):
        print(f"[web] signal={signum}, stopping", flush=True)
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    print("[web] started; token not printed", flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
```

The code exposes four endpoints:

- `/health` tests Redis connectivity.
- `/status` returns the environment and **non-secret** config label.
- `/counter` increments a key in Redis, distinguishing runtime data from configuration.
- `/admin` returns demo data only if the request carries a valid token header; otherwise returns 403.

**Do not put this HTTP server into production.** It lacks TLS, rate limiting, user authorization models, brute-force protection, and a hardened web server. Secrets are read from a mounted file and never printed. `hmac.compare_digest` only handles string comparison, not the missing security layers.

### 6.5. Complete `compose.yaml` File

```yaml
name: config-safe-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - backend_net

  web:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "server.py"]
    environment:
      APP_ENV: ${APP_ENV:-local}
      PORT: "8000"
      REDIS_HOST: cache
      CONFIG_FILE: /etc/app.json
      ADMIN_TOKEN_FILE: /run/secrets/admin_token
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    configs:
      - source: app_settings
        target: /etc/app.json
    secrets:
      - admin_token
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
    stop_grace_period: 10s
    networks:
      - frontend_net
      - backend_net

  smoke:
    image: python:3.12-alpine
    profiles: ["test"]
    command:
      - python
      - -c
      - |
        import json
        import urllib.request
        for path in ("/health", "/status", "/counter"):
            with urllib.request.urlopen(
                "http://web:8000" + path, timeout=3
            ) as result:
                assert result.status == 200
                payload = json.load(result)
            print("SMOKE_OK", path, payload)
    depends_on:
      web:
        condition: service_healthy
    networks:
      - frontend_net

configs:
  app_settings:
    file: ./config/app.json

secrets:
  admin_token:
    file: ./private/admin_token.txt

volumes:
  redis_data:

networks:
  frontend_net:
  backend_net:
    internal: true
```

Key distinctions:

| Component | Included in Configuration Bundle? | Why |
|---|---|---|
| `compose.yaml` | **Yes**, after review. | Defines services, networks, healthchecks, mounts, and secret references. |
| `config/app.json` | **Yes**, because the lab contains only non-sensitive values. | Recreates application runtime configuration. |
| `env/release.env` | **Yes**, after review. | Supplies interpolation for `APP_ENV` and `HOST_PORT`. |
| `app/server.py` | **Yes** in the lab. | Bind-mounted code into the container; without it `web` cannot run. |
| `private/admin_token.txt` | **No** in the general bundle. | It is a secret value; must be provisioned separately. |
| `redis_data` | **No** in the config bundle. | It is runtime data; needs separate data backups if preservation is required. |

`configs.app_settings` **does not encrypt the JSON**. `secrets.admin_token` is granted to `web` and **not granted to `smoke`**. Redis AOF in the named volume supports configured persistence, but is not a backup if the host fails.

### 6.6. Publish `web` Only on Localhost During Practice

Create `overlays/local.yaml`:

```yaml
services:
  web:
    ports:
      - "127.0.0.1:${HOST_PORT:-8098}:8000"
```

`web` defines no `ports` in base. The local override adds a Docker host loopback mapping. If using a remote Docker Engine, `127.0.0.1` in the binding refers to the machine running the Engine, not necessarily the CLI user's laptop.

### 6.7. `backup-allowlist.txt` and `.gitignore`

Create `backup-allowlist.txt`:

```text
compose.yaml
overlays/local.yaml
env/release.env
config/app.json
app/server.py
backup-allowlist.txt
.gitignore
```

Create `.gitignore`:

```gitignore
private/
.env
.env.*
*.pem
*.key
*.tar.gz
__pycache__/
*.pyc
```

**Do not add `private/` to the allowlist.** `.gitignore` is kept in the archive to restore Git workflow protections, but it does not control which files `tar` selects.

## 7. Running the Lab and Verifying Secrets Are Not Logged

### 7.1. Check Compose Before Starting

From `config-safe-lab`, after creating all files and the token:

```bash
docker compose version
docker context show
docker compose --env-file ./env/release.env \
  -f compose.yaml -f overlays/local.yaml \
  config --quiet

docker compose --env-file ./env/release.env \
  -f compose.yaml -f overlays/local.yaml \
  up -d

docker compose --env-file ./env/release.env \
  -f compose.yaml -f overlays/local.yaml \
  ps --all
```

If missing secret or config files are reported, fix the source/permissions before starting. Do not work around it by pasting tokens into `environment` or logs. File-backed Compose secrets on Docker Desktop/rootless have backend-dependent access behavior; ensure `web` can read the file without opening host permissions to everyone.

### 7.2. Call the API from the Docker Host

```bash
curl -i http://127.0.0.1:8098/health
curl -i http://127.0.0.1:8098/status
curl -i http://127.0.0.1:8098/counter
curl -i http://127.0.0.1:8098/admin
```

Once `web` and Redis are healthy:

- `/health` returns 200 and `ready=true`.
- `/status` returns `environment=local` and `label=config-safe-lab-v1`.
- `/counter` increments an integer stored in Redis.
- `/admin` without a token header **returns 403**; this is intended behavior.

To test the token **without printing its value** or passing the plaintext token in `curl` command arguments, run Python inside the `web` container:

```bash
docker compose --env-file ./env/release.env \
  -f compose.yaml -f overlays/local.yaml \
  exec -T web python -c 'import urllib.request; token=open("/run/secrets/admin_token").read().strip(); req=urllib.request.Request("http://127.0.0.1:8000/admin",headers={"X-Admin-Token":token}); print(urllib.request.urlopen(req,timeout=3).status)'
```

Expected output is `200`, showing only the HTTP status. **Never grant `docker exec` access on production containers to anyone unauthorized to read secrets**; principals with `exec` access can inspect process/container data extensively.

### 7.3. One-Off Smoke Test

```bash
docker compose --env-file ./env/release.env \
  -f compose.yaml -f overlays/local.yaml \
  --profile test run --rm smoke
```

Expected output includes three `SMOKE_OK` lines. `smoke` calls only HTTP endpoints requiring no token and has no secret mounted. Passing smoke **does not** prove backups, application security, or data restorability.

## 8. Creating an Allowlisted Copy Instead of Archiving the Whole Directory

At the root of `config-safe-lab`, run:

```bash
tar -czf ../config-snapshot-lab.tar.gz -T backup-allowlist.txt
tar -tzf ../config-snapshot-lab.tar.gz
```

The archive is placed in the parent directory and contains only files declared in `backup-allowlist.txt`. If an input file is missing, `tar` will error; treat that as an **incomplete backup**, never ignore it.

**Safety prerequisites before creating a real archive:** inspect regular files vs. symlinks, read permissions, paths, contents, sizes, and allowlist integrity. If an untrusted pull request can modify `backup-allowlist.txt`, it could intentionally pull secrets into the archive; never run backups with production privileges from untrusted PR modifications.

### 8.1. Check for Forbidden Entries in the Lab

```bash
if tar -tzf ../config-snapshot-lab.tar.gz |
   grep -E '(^|/)private(/|$)|(^|/)\.env$|\.pem$|\.key$'
then
  echo "BACKUP_FAIL: sensitive path present" >&2
  exit 1
else
  echo "BACKUP_PATH_CHECK_PASS"
fi
```

Normal output is `BACKUP_PATH_CHECK_PASS`. This command only checks **entry names**; it does not prove `config/app.json` or `compose.yaml` contains no hardcoded tokens. Real projects must add **content secret scanning** and authorized human review; secrets can hide inside harmlessly named files.

A non-zero exit code from `grep` because no pattern matched is handled intentionally by the `else` branch, so it does not indicate a backup script failure.

### 8.2. Generate and Verify Checksums

```bash
(
  cd ..
  sha256sum config-snapshot-lab.tar.gz > config-snapshot-lab.tar.gz.sha256
  sha256sum -c config-snapshot-lab.tar.gz.sha256
)
```

Checksums detect file changes relative to a reference value; they **do not encrypt contents**. If an attacker can alter **both the archive and the checksum** in the same storage location, they can compute a new checksum too; use trusted checksum sources, signatures/immutability, or access controls commensurate with risk.

Do not post the archive to a public bucket, chat, or email simply because `private/` was excluded. Configuration copies can still contain internal hostnames, paths, registry names, or references requiring protection.

## 9. Restore Drill: Recover into a New Project

Being able to read an archive does not guarantee the stack will come back up. You must **restore on an isolated host or project**, supply a fresh lab secret, and observe fresh Redis data.

### 9.1. Verify Before Extracting

From the root of `config-safe-lab`:

```bash
(
  cd ..
  sha256sum -c config-snapshot-lab.tar.gz.sha256
)
```

If an archive comes from an external source, check **the entry list, path traversal, symlinks, and signature authenticity** before extracting. This lesson assumes the archive was built from an allowlist you just reviewed; never extract untrusted archives into directories holding important data.

### 9.2. Extract into a New Directory

```bash
mkdir -p ../config-restore-lab
tar -xzf ../config-snapshot-lab.tar.gz -C ../config-restore-lab
cd ../config-restore-lab
```

The new directory holds `compose.yaml`, `overlays/local.yaml`, `env/release.env`, `config/app.json`, `app/server.py`, `backup-allowlist.txt`, and `.gitignore`. It does **not** contain `private/admin_token.txt` or data from the original Redis volume.

### 9.3. Provision a Separate Token for the Lab

```bash
mkdir -p private
umask 077
openssl rand -hex 32 > private/admin_token.txt
```

In this lab, the token only guards a demo endpoint and is not used to encrypt or identify existing data, so generating a new one works. **In production**, do not apply this mechanically:

- Database passwords must match **existing** DB accounts; changing a password file does not change already-created database accounts.
- Integration API tokens must be registered and rotated properly with partners/clients.
- Old data encryption keys may have to be **restored intact from key escrow / secret manager**.
- Signing keys may require keeping older versions while previously signed tokens/objects remain valid.
- TLS certificates must be issued with the proper identity/trust chain, under audited procedures and clear accountability.

### 9.4. Avoid Project and Host Port Collisions

The original project is likely publishing `127.0.0.1:8098`. On Bash, override the port only for the Compose command and set a new project `config-restore-lab`:

```bash
HOST_PORT=8099 docker compose \
  --env-file ./env/release.env \
  -p config-restore-lab \
  -f compose.yaml -f overlays/local.yaml \
  config --quiet

HOST_PORT=8099 docker compose \
  --env-file ./env/release.env \
  -p config-restore-lab \
  -f compose.yaml -f overlays/local.yaml \
  up -d
```

Environment variables assigned ahead of the command take precedence over `HOST_PORT=8098` in the Compose env file. On PowerShell, temporary assignment syntax differs from Bash. Project names isolate containers, networks, and default named volumes, yet **do not namespace host ports** or CPU/RAM.

### 9.5. Verify Behavior After Restore

```bash
HOST_PORT=8099 docker compose \
  --env-file ./env/release.env \
  -p config-restore-lab \
  -f compose.yaml -f overlays/local.yaml \
  ps --all

curl -i http://127.0.0.1:8099/health
curl -i http://127.0.0.1:8099/status
curl -i http://127.0.0.1:8099/admin
curl -i http://127.0.0.1:8099/counter
```

Expected:

- `/status` still shows label `config-safe-lab-v1` from the restored config.
- `/admin` without a token returns 403; you can test the new token using the internal command from Section 7.
- The new project's Redis does not automatically contain keys from the original volume. On a brand-new volume, the first `/counter` call typically returns 1.
- If you previously ran this restore project, the volume may already hold data; do not delete volumes just to force a demo output.

**Conclusion:** the archive restores **configuration and code**, whereas secrets and runtime data follow separate recovery lifecycles. Only once matching secrets, images, schemas, and data are restored can the system return to its original business functionality.

### 9.6. Clean Up Only the Restored Project

```bash
HOST_PORT=8099 docker compose \
  --env-file ./env/release.env \
  -p config-restore-lab \
  -f compose.yaml -f overlays/local.yaml \
  --profile test down
```

`down` preserves the Redis named volume by default. When **test** data needs deletion after authorization, verify the project/volume and retention first; never pass `--volumes` on projects holding important data.

## 10. Secret Recovery: When to Rotate vs. When to Keep the Original Key?

The type of secret determines its recovery path:

| Secret | Can It Be Re-Issued? | Conditions |
|---|---|---|
| Short-lived API token | Usually rotatable/re-issuable | Revoke old token, update consumers, audit. |
| Initialized DB password | Changeable, not merely by editing a file | Must alter DB account credentials and update all clients. |
| TLS private key/certificate | Re-issuable per PKI policy | Valid hostname/identity, trust chain, deployment, and revocation as needed. |
| SSH deploy key | Re-issuable if permitted | Update authorized keys/CI and remove old key permissions. |
| Encryption key decrypting stored data | **Cannot arbitrarily regenerate** to read old data | Must restore exact key/version or run a re-encryption plan. |
| Signing key verifying old tokens | Evaluate lifetime of signed objects | May need to keep old keys by key ID/rotation policy. |
| Root credentials of vault/secret store | Requires specialized DR procedure | Separation of duties, backup/recovery material, and auditing. |

Therefore, “do not copy secrets into the config bundle” **does not mean skipping secret backups**. You need a **separate, stronger recovery plan** enabling authorized principals to restore exact keys or execute rotation.

### Least-Privilege Separation

Someone permitted to read configuration for debugging does not automatically need:

- Access to production DB passwords.
- Access to encryption or signing keys.
- Permission to restore customer data.
- Permission to push to the production image registry.
- Control over Docker daemons on other hosts.

When secret backups must exist as encrypted files, **decryption keys must never sit next to the archive with uncontrolled read/write access**. Use a key manager/escrow and auditing policies—never assume renaming an extension to `.enc` is sufficient.

## 11. Distinguishing Configuration Recovery from Data Recovery

| After Restoring Only the Config Bundle | What Is Present / What Is Missing |
|---|---|
| Compose models, overrides, code, config JSON | Reconstructible if sources and paths are intact. |
| Excluded secret files | **Missing**; must be provisioned separately. |
| Exact runtime image version | May require registry pull; source backup does not prove the digest still exists. |
| Original Redis named volume | **Absent** in the new restore project; requires data backup to recover old values. |
| PostgreSQL schema/data | Requires consistent backup, restore, and app-compatible migrations. |
| DNS/TLS/firewall/external networks | May require independent infrastructure docs and provisioning. |
| Host OS/Docker Engine/cgroups/storage | Must provision compatible capacity, versions, and permissions. |
| Secret/registry management | Depends on vault, CI identities, repositories, and access policies. |

**RTO** is the service recovery time target; **RPO** is the acceptable data loss upon recovery. Complete configuration backups reduce the time to rebuild the stack, but **do not determine database RPO**. You still need data backup schedules, restore tests, and evidence of protected data timestamps.

Do not `tar` an open database directory without understanding the database's consistency model. PostgreSQL, MySQL, and Redis have different backup/restore mechanisms; seeing a volume mount in Compose is not proof that all records are flushed and recoverable.

## 12. Image Digests and Release Reproducibility

A `compose.yaml` file might contain:

```yaml
services:
  web:
    image: registry.example.com/team/web:latest
```

However, a mutable tag can point to a different image over time. A config backup referencing `latest` can restore the **wrong application code** even though the YAML did not change.

To reduce risk:

1. Build on a trusted pipeline from reviewed commits.
2. Test the built image, not just source code in a different runtime.
3. Publish the image and record the **actual digest**, platform, and provenance metadata.
4. Ensure registry retention/immutability or back up image artifacts per policy.
5. On restore, pull by exact digest and run smoke/integration tests.
6. Never store registry tokens in the archive: document the **token issuance workflow** and required registry permissions.

If the application must rebuild from source after an incident, the backup must include Dockerfiles, lockfiles, build scripts, or retrievable repo references. Never treat a local Docker build cache as a reliable recovery artifact on a new host.

## 13. Backup Storage: Encryption, Permissions, and Integrity

A config bundle with secret values removed can still expose internal information: registry names, service topologies, IPs, hostnames, secret reference IDs, and reverse proxy files. Therefore:

- Store on storage with **ACLs/least privilege** and auditing.
- Encrypt in transit and at rest commensurate with classification.
- Set retention and protection against unauthorized deletion/modification as required.
- Separate trusted sources for checksums/signatures from locations where an attacker could alter both archive and metadata.
- Use immutable backups or write locks where ransomware or operator error is in scope.
- Place at least one copy in a failure domain independent of the primary host if host-loss survival is needed.
- Document ownership, approvers, and restore drill cadence.

`sha256sum` detects bit differences **when the reference hash is trusted**; it does not replace authentication/signatures, encrypt secrets, or prove the archive's contents are safe.

### Avoiding CI Artifact Leaks

Many CI providers allow broader artifact download retention/permissions than the Git repo or vault. Never automatically upload backups as artifacts on every pull request. An untrusted PR could modify the allowlist/script to pack secrets into the archive—especially dangerous on runners holding production tokens. Lock down secret read/write permissions, protect backup job branches, and review packaged files.

## 14. Verification and Troubleshooting Guide

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Archive includes `private/admin_token.txt` | Bad allowlist, whole-project tar, or abused path. | Do not distribute; trace source; rotate secret if exposed. |
| `.gitignore` ignores secrets yet `tar` copied them | `tar` does not use `.gitignore`. | Use an allowlist and content scanning. |
| Restore missing `/run/secrets/admin_token` | Secrets not provisioned after extraction. | Fetch via secret manager / issue new lab token; never scrape from logs. |
| `config/app.json` contains a token | `configs` files are not encrypted secrets. | Reclassify, move secret to separate channel, handle exposure. |
| App returns 403 on `/admin` | Missing/wrong token header or rotated token. | Check auth flow with authorization; never print credentials. |
| Web healthy yet Redis data differs from source | Config backup excludes named volumes. | Restore data per separate data runbook. |
| Image pull fails | Missing registry access, lost tag/digest, or expired auth. | Issue proper permissions from vault/CI; verify artifact retention. |
| `docker compose config` leaks secrets in logs | Secrets placed in `environment`, CI dumped config. | Revoke/rotate, scrub logs, switch to secret store. |
| Git history still has deleted secret | File was previously tracked/committed. | Clean history/copies and revoke/rotate. |
| Checksum passes yet archive was tampered | Both archive and checksum were modified. | Use signatures/trusted manifests and storage protections. |
| Same-host restore hits port conflict | Two projects publish `127.0.0.1:8098`. | Use a new project and different `HOST_PORT`. |
| App starts yet mount misses source files | Allowlist omitted files, wrong base path, or permissions. | Check Compose file order, mount sources, and permissions. |
| New DB password file fails to log in | Old DB account did not auto-update to match new file. | Run proper DB recovery/rotation workflow. |
| Encrypted data unreadable with new key | Original key required and not recovered. | Key escrow/version/re-encryption plan. |
| Lab cleanup lost Redis data | Used `down --volumes` or wrong project. | Use default `down`; verify before removing volumes. |
| Backup exists yet restore misses a service | Never drilled restore; manifest missed dependencies. | Update allowlist/runbook via review and re-test restore. |

### Sequence When a Restore Fails

1. Verify archive origin and checksum/signature from a trusted source.
2. Inspect the entry list, checking paths and missing files.
3. Check Docker context, Compose CLI, `-f`, `--env-file`, and project name.
4. Provision secrets per permissions **without printing values**, identifying which secrets must retain original keys.
5. Pull exact image/digest and prepare external networks/storage dependencies.
6. Restore DB/volume data separately; verify schema and app version compatibility.
7. Run `docker compose config --quiet`, `ps --all`, and read sanitized logs.
8. Run health/smoke checks and verify business flows and data; reopen traffic only once gates pass.
9. Document gaps in the allowlist/manifest and re-drill per policy.

## 15. What Steps Belong in a Real Recovery Runbook?

```mermaid
flowchart TD
    I["Approved incident response or drill"] --> A["Fetch archive and verify source/signature/checksum"]
    A --> P["Extract in isolated workspace"]
    P --> H["Prepare host/Engine, networks, registry, storage"]
    H --> S["Provision/restore secrets from separate vault"]
    S --> D{"Data requires recovery?"}
    D -->|"Yes"| DB["Consistent data restore + schema validation"]
    D -->|"No, lab only"| E["Create fresh data volume"]
    DB --> E2["Pull exact digest / build from trusted source"]
    E --> E2
    E2 --> U["Start dependencies, web/workers, await health"]
    U --> T["Smoke/integration tests, verify permissions and data"]
    T --> G{"RTO/RPO and acceptance gates met?"}
    G -->|"Yes"| O["Open traffic, monitor, record audit"]
    G -->|"No"| R["Keep isolated, remediate/re-restore"]
```

Alongside technical steps, record **accountable owners**, go/no-go criteria, communication channels, backup IDs, recovery intervals, and evidence collection methods. No single startup/migration order fits every database: sometimes the DB container must come up first to accept a restore, while apps must wait until schemas and data are ready.

### Backup Plans Differ from Restore Plans

A green backup schedule does not prove it **restores accurately**. Periodically test on a different host/project:

- Retrieve artifacts assuming the primary host is gone.
- Obtain image digests and secret store access under approved permissions.
- Stand up proper ports/networks/volumes without touching production.
- Restore data and reconcile counts and business invariants.
- Run smoke tests, migration compatibility checks, and auth tests.
- Measure actual restore time against RTO and retained data against RPO.

Never test backup/restore using destructive operations on production just to “prove” the procedure.

## 16. Safe Configuration Backup Checklist

| Question | Requirement |
|---|---|
| Is there a list of files to back up? | Explicit allowlist containing only reviewed files. |
| Are all Compose base/override files and ordering captured? | Manifest records exact `-f` flags and profiles. |
| Are build inputs protected? | Source commit/Dockerfile/lockfiles or retrievable artifact digests. |
| Do env/config files contain secrets? | Contents classified and scanned for secrets. |
| Were `private/`, `.env`, `~/.docker`, or DB dumps included? | **No** in the general config bundle; each belongs in its own protected tier. |
| How will secrets be provisioned/restored? | Secret manager/rotation/escrow with accountable owner. |
| Can old encryption keys still decrypt historical data? | Key versioning/escrow plan; never randomly regenerate keys. |
| Where are DB/Redis data backed up? | Separate consistent copy with explicit timestamp, RPO, and restore path. |
| Are symlinks / path traversals checked? | Source and archive entries reviewed. |
| Does the archive have proper encryption/ACL/retention? | Access controls, auditing, and trusted storage. |
| Do checksums/signatures come from a trusted source? | Prevent attackers from undetectably altering both backup and checksum. |
| Can CI/PRs create or download backups? | Trusted branches and least privilege; never expose prod secrets to untrusted PRs. |
| Can the backup restore on another host? | Rehearsed config + secrets + data + smoke in an isolated environment. |
| If a secret exposure is suspected, what is the response? | Halt distribution, investigate, revoke/rotate, and scrub copies/logs. |

## 17. Exercises and Self-Check Questions

**Exercise 1 — Classification.** Given `compose.yaml`, `config/app.json`, `private/admin_token.txt`, `Dockerfile`, `dump.sql`, `release.env`, and `~/.docker/config.json`, classify them and explain why filenames alone cannot determine sensitivity.

**Exercise 2 — `tar` Risk.** Why is `tar -czf all.tar.gz .` usually inappropriate for backing up configuration? Does `.gitignore` filter what `tar` archives?

**Exercise 3 — Compose Environments.** Distinguish `--env-file`, service `env_file`, `environment`, `configs`, and `secrets`. When must a “config” file be treated as a secret?

**Exercise 4 — Allowlist.** Write a `backup-allowlist.txt` sufficient to rebuild the lab without containing tokens or Redis data. Why is content scanning still needed on allowlisted files?

**Exercise 5 — Startup Secrets.** If `private/admin_token.txt` is missing or empty, how does `web` behave? Why should you never auto-provision a token by printing a fixed string to logs?

**Exercise 6 — Testing `/admin`.** When calling `/admin` without a token header, what does the API return? How can you test authorization without printing the plaintext token in the terminal?

**Exercise 7 — Archive Inspection.** What evidence does `tar -tzf` provide? Can symlinks or secret contents inside harmlessly named files bypass path-only checks?

**Exercise 8 — Checksums.** What does `sha256sum -c` solve? If someone can modify both the archive and the checksum, what additional measure do you add?

**Exercise 9 — Restore Isolation.** Why use `-p config-restore-lab` and host port `8099` instead of overwriting the old project running on `8098`?

**Exercise 10 — Data vs. Config.** When restoring only the config bundle to a new project, why doesn't the Redis counter keep its old value? What backup must be added to meet RPO?

**Exercise 11 — Rotating Tokens.** Why can the lab's demo token be regenerated? For a production integration token, which people/systems must be coordinated?

**Exercise 12 — Encryption Keys.** Will data encrypted with K1 automatically decrypt with a newly generated K2? Why are escrow/key versions and restore tests required?

**Exercise 13 — Git History.** A secret was committed and then deleted. Why is adding `private/` to `.gitignore` insufficient? What is the incident response sequence?

**Exercise 14 — CI Artifacts.** Why shouldn't a backup job triggered from a fork pull request have read access to production secrets? How could it abuse the allowlist or script?

**Exercise 15 — Image Digests.** What risk does `image: web:latest` carry when restoring months later? Which tested image metadata must you preserve?

**Exercise 16 — Segregation of Duties.** Should someone permitted to download the config bundle be able to read the DB password or database dump? Propose a three-stream permission model.

**Exercise 17 — Missing File on Restore.** If a new host reports a missing healthcheck script or reverse proxy config, how do you fix the allowlist under review instead of archiving the whole disk for speed?

**Exercise 18 — Runbook.** Write an ordered sequence covering archive verification, secret provisioning, database restore, digest pull, service start, smoke tests, and go/no-go decision.

**Exercise 19 — Incident Response.** A config archive accidentally included a registry token and was uploaded to public storage. Propose emergency steps, revocation/rotation, auditing, and recurrence prevention.

**Exercise 20 — RTO/RPO.** A team backs up configuration only after each release. Can they deduce DB RPO = 0? What drills are needed to prove recoverability?

### Clean Up the Lab Project

From the `config-safe-lab` **root directory**:

```bash
docker compose --env-file ./env/release.env \
  -f compose.yaml -f overlays/local.yaml \
  --profile test down
```

`down` stops/removes the project's containers and networks by default while **preserving named volume `redis_data`**. `private/admin_token.txt` remains on the host; revoking/deleting lab tokens per workspace policy is a separate decision.

Never use `down --volumes` to “delete secrets” or work around backup mistakes; that flag can wipe Redis data. For test archives and checksums in the parent directory, delete them only once drill evidence is no longer needed and exact filenames are verified.

## 18. Key Takeaways

- **Back up configuration via an allowlist and versioned sources—never blindly compress the entire project.** Preserve Compose files, runtime configs, build inputs, and manifests needed to rebuild.
- **Secrets do not belong in shared config bundles.** Store references and re-issuance/recovery procedures from a secret manager; secret values, private keys, and Docker auth require separate protection layers.
- **`.gitignore` neither filters `tar` nor erases Git history.** Inspect paths, contents, symlinks, CI artifacts, and logs.
- **`--env-file`, service `env_file`, `environment`, `configs`, and `secrets` are distinct.** A file labeled “config” can still contain secrets.
- **Named volumes are not consistent data backups.** Config backups can recreate services, but do not automatically restore Redis/PostgreSQL records or satisfy RPO.
- **Not every secret may be regenerated.** API tokens can be rotated with clients; old encryption keys may need to be restored intact to read historical data.
- **Checksums neither encrypt nor authenticate provenance.** Use access-controlled storage, trusted integrity verification, retention, and restore drills.
- **Restore into an isolated project/host** to prove configuration, secret provisioning, image/version, data, and health/smoke checks before touching real environments.
