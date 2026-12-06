# Inventorying Data to Preserve Across Volumes, Bind Mounts, and External Services

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Backups and Recovery  
> **Lesson:** Inventorying Data to Preserve Across Volumes, Bind Mounts, and External Services

## Learning Objectives

After this lesson, you will be able to:

1. Create a **data map** for a multi-container Docker Compose application: what data is generated, where it resides, who writes/reads it, and what happens when containers, hosts, or projects change.
2. Distinguish **named volumes, anonymous volumes, external volumes, bind mounts, tmpfs, and writable container layers** from data services residing outside Compose.
3. Cross-check `docker compose config` against `docker container inspect .Mounts` and `docker volume inspect` to confirm actual resource names, mount sources/targets, and the Docker Engine in use.
4. Classify **non-reconstructible** data (business records, uploaded files) versus **reconstructible** data (caches, temporary files) without inferring from directory names.
5. Build a data inventory with owner, sensitivity level, source of truth, RPO, RTO, consistency level, retention, backup destination, and restore test evidence.
6. Identify datasets that do not appear in `volumes:`: managed databases, object storage, message queues, SaaS, secret managers/KMS, and registries.
7. Explain why named volume persistence is not a backup, and why tarring a raw PostgreSQL volume while the DB is writing does not automatically produce a consistent backup.
8. Practice a PostgreSQL 17 + Python API stack with a **named DB volume, bind-mounted uploads, read-only bind-mounted config, tmpfs**, file-backed secret, and healthchecks.
9. Create an SQL marker and uploaded file, test recreate to observe what persists and what is lost, and export a logical `pg_dump` without confusing local artifacts with offsite backups.
10. Write a runbook for host replacement, project renaming, and test restores without accidentally deleting data via `down -v`.

## 1. Inventory Comes Before Backup

The question “**which volume should we back up?**” is usually too narrow. A Compose application might store PostgreSQL in a named volume, uploaded files via a bind mount, object files in a cloud bucket, unprocessed messages in a managed queue, and encryption keys in a secret manager.

Backing up only a single named volume can produce an **unusable** recovery result:

- The DB has a record with `attachment_id=42`, but the original contract file is lost.
- The uploaded files remain, but the DB/schema/roles are gone so the application cannot find them.
- The backup is encrypted, but the encryption key/KMS is lost.
- Orders written to the DB are restored, but the event backlog outside Compose is gone, creating state drift across systems.
- A local dump sits on the same disk, and both the data and the dump are lost when the host fails.
- Nobody knows which account has permissions to retrieve a copy from the provider and restore it into an isolated environment.

**Data inventorying** is the process of identifying the **source of truth, storage location, owner, and recovery requirements** before choosing a backup technique. This is part of the `DEVOPS_DOCKER_COMPOSE` module, combining services, networks, volumes, environment variables, secrets, healthchecks, and reproducible dev/test environments.

~~~mermaid
flowchart LR
    A["Services and data write paths"] --> B["Data inventory"]
    B --> C["Preserve or reconstruct?"]
    C --> D["RPO / RTO / consistency"]
    D --> E["Backup strategy"]
    E --> F["Copy in separate failure domain"]
    F --> G["Restore drill + business reconciliation"]
~~~

**A successfully created backup file is not yet proof of recoverability.** You must verify the restore, business data, access permissions, and recovery time against targets.

## 2. Classifying Data by Value, Not by Directory Name

| Dataset | Examples | Initial Classification | What to Verify |
| --- | --- | --- | --- |
| Business records | Orders, invoices, user data | **Must preserve** | Which DB is the source of truth? |
| User uploads | Images, documents, reports | **Must preserve** | Bind mount, volume, or object storage? |
| Configuration | Policies, Nginx config, migrations | Preserve/reconstruct via Git/IaC | Are runtime changes made outside Git? |
| Credentials / keys | DB passwords, signing keys, KMS keys | Must **restore access** | Owner, rotation, escrow; do not store raw values in the manifest |
| Durable queue/DLQ | Unacked messages, failed jobs | Can be critical | Durability, retention, replay/idempotency |
| Cache | HTTP cache rebuilt from DB | Usually reconstructible | Rebuild cost/time? |
| Temporary files | Scratch, extracted archives | Usually disposable | Does it contain uncommitted work? |
| Logs/audit | Evidence, event history | Depends on goals and regulations | Retention, external sink, retrievability |
| Images/artifacts | Builds and packages | Reconstructible if source/registry remains | Digest, provenance, registry lifecycle |
| Metrics/traces | Observability data | Depends on incidents/SLO | Any audit/incident retention requirements? |

Do not assume a directory named `cache` is worthless. It may hold unsynchronized sessions or unprocessed jobs. Likewise, do not back up `/tmp` indefinitely if the data is purely derived files that can be regenerated.

### Questions for the Business Owner

1. If the dataset is completely lost, can the organization reconstruct it from another source?
2. How long does reconstruction take, and what credentials, quota, or bandwidth does it require?
3. Are there records already confirmed with customers or third parties?
4. Does the application write to one place and sync to another, or can both accept writes?
5. Is there sensitive data, retention/deletion requirements, or geographic residency rules that must be complied with?
6. What is the rate of change, and how can data accuracy be re-verified?

Classification is a **business + technical** decision. Output from a Compose parser only describes mounts; it cannot answer these questions on its own.

## 3. Map of Where Data Can Reside

~~~mermaid
flowchart TD
    S["Service writes data"] --> W{"Write target"}
    W --> V["Docker volume"]
    W --> B["Host bind mount"]
    W --> T["tmpfs"]
    W --> L["Container writable layer"]
    W --> X["External API/service"]
    V --> Q["Named / anonymous / external?"]
    B --> H["Host path / filesystem / ACL"]
    T --> E["Ephemeral; any uncommitted state?"]
    L --> R["Move state to preserve to durable store"]
    X --> O["Provider / tenant / account / region / export"]
~~~

**Four easily overlooked points:**

- A Docker image can declare `VOLUME` and create an anonymous volume even if Compose YAML does not explicitly list it.
- A container's writable layer can hold files that are lost on recreate.
- A bind mount has its **source path on the host running the Engine**, not necessarily on the laptop running the Docker CLI.
- Data sent to cloud/SaaS via SDK/HTTP/TCP **does not appear** under `volumes:` in Compose.

## 4. Named Volumes: Logical Key Differs from Actual Docker Volume Name

Example:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - pg_data:/var/lib/postgresql/data

volumes:
  pg_data: {}
~~~

- `pg_data` is the logical name in Compose.
- `/var/lib/postgresql/data` is the data mount path appropriate for **PostgreSQL 17** in this lab; verify the layout when changing major images.
- Docker Engine typically creates the resource with a project prefix, for example `inventory_data_lab_pg_data`.
- Recreating the container with the same volume retains data; restarting a container is **not** a backup test.
- `docker compose down` normally preserves named volumes, whereas `down -v` can remove them.

### Inspecting Both the Compose Model and Runtime

~~~bash
docker context show
docker compose config
docker volume ls --filter "label=com.docker.compose.project=inventory_data_lab"
docker volume inspect inventory_data_lab_pg_data
~~~

`docker volume inspect` reports the name, driver, mountpoint, and labels when supported. Note:

- `Mountpoint` on Docker Desktop may reside **inside a VM**, not directly on the laptop's host path.
- With a remote Docker Engine, the volume is on the **remote host**.
- Non-local volume drivers may store data on another backend.
- Do not directly access or delete `/var/lib/docker/volumes` without understanding the driver/runtime.

### A Named Volume Is Not a Recovery Copy

If the volume and the dump file sit on the same Docker host disk, a host disk failure can destroy **both**. You need a copy in a different failure domain, with encryption, retention, and a restore procedure.

### Volumes with a Fixed `name:`

~~~yaml
volumes:
  pg_data:
    name: shared_postgres_data
~~~

When setting a fixed Docker volume name, isolation by project name changes. Two Compose projects can point to the same volume. **Never run two PostgreSQL server writers on the same data directory**: that is neither replication nor HA. The inventory must record the **actual Docker volume name and owner**, not just the logical key.

## 5. Anonymous Volumes and External Volumes

### 5.1. Anonymous Volumes

~~~yaml
services:
  worker:
    image: example/worker:lab
    volumes:
      - /var/lib/worker-state
~~~

The image is an illustrative placeholder and not part of the runnable lab below. Docker can create an anonymous volume with an Engine-generated name. When a container is removed/recreated in certain workflows, the old volume may not be automatically reattached; `--renew-anon-volumes` also actively replaces anonymous volumes as supported by the Compose command.

If `/var/lib/worker-state` holds important data, assign a **named volume with clear ownership** and a backup procedure. Do not rely on container reattach luck.

### 5.2. Dockerfile `VOLUME` Can Create Mounts Undeclared in Compose

An image with `VOLUME /path` can cause Docker to create an anonymous volume if no other mount covers that path. Therefore, you must inspect **runtime mounts**:

~~~bash
docker container inspect CONTAINER_ID --format '{{json .Mounts}}'
~~~

Do not assume every real mount is visible from the YAML file alone.

### 5.3. External Volumes

~~~yaml
volumes:
  shared_assets:
    external: true
    name: approved_shared_assets
~~~

An external volume already exists and is managed by an owner outside the Compose project. Compose does not create or remove it by default during the project lifecycle; `down -v` is not expected to remove external volumes. However, another owner or automation **can** delete it.

The inventory must record the external volume name, driver, physical location, list of writers, backup owner, retention, and restore permissions. If multiple services write to it concurrently, a consistency strategy is required.

## 6. Bind Mounts: Check Both Source Path and Target

~~~yaml
services:
  api:
    volumes:
      - type: bind
        source: ./uploads
        target: /srv/uploads
        read_only: false
        bind:
          create_host_path: false
~~~

| Field | What to Verify |
| --- | --- |
| `source` | The **resolved** host path per Compose, its filesystem, and its owner |
| `target` | Where the application actually reads/writes inside the container |
| `read_only` | Whether the container can write or only read |
| `bind.create_host_path` | Whether it prevents accidentally creating an empty source directory on a wrong path |
| UID/GID/ACL | Which container processes and host users are allowed to modify files |
| Concurrent writers | Whether any container or host process other than the API writes here |
| Backup workflow | Does snapshot/copy require quiescing or consistency checks? |

### File Binds Differ from Directory Binds

~~~yaml
volumes:
  - ./config/app.json:/etc/inventory/app.json:ro
  - ./uploads:/srv/uploads:rw
~~~

- `app.json` can be reconstructed from Git/IaC if the active version is recorded.
- `uploads` contains user-generated files and may be the source of truth.
- Both are bind mounts, yet they **do not share the same data retention and backup policy**.

### OS Permissions and Paths

On Linux, UID/GID, groups, and ACLs govern permissions; with SELinux, labels/policies must be considered. Docker Desktop/WSL has different file-sharing mechanisms and permission mappings. **Do not blindly run `chmod -R 777`** just so a container can write.

With a remote Docker context, the source path belongs to a filesystem accessible to the Docker daemon/runtime on the **remote Engine**, not a local folder on your laptop. That is why the inventory has an `engine_host`/`filesystem` column.

### Merging Multiple Compose Files

When multiple `-f` flags are passed, relative paths and merges follow Compose and project directory rules. Read `docker compose ... config` after interpolation, then cross-check `docker inspect .Mounts.Source` so you do not back up the wrong folder that happens to look “similarly named.”

## 7. `tmpfs` and Writable Container Layers Are Not Persistence

### 7.1. `tmpfs`

~~~yaml
services:
  api:
    tmpfs:
      - /tmp
~~~

Data on `tmpfs` is designed to be short-lived and does not persist across container recreation. If a user submits an uncommitted file to `/tmp` and thinks it is “saved,” that is an application design flaw.

### 7.2. Writable Layer

If the API writes `/app/state.json` without a covering mount, the file may survive a restart of the same container, but is lost when the container is removed or recreated. **Do not treat passing a restart as a persistence test.**

### 7.3. A Cache Can Become Critical State

| Case | Recommended Decision |
| --- | --- |
| CDN cache reconstructible from DB/object store | No separate backup needed if rebuild is acceptable |
| Temp resized images with complete originals | Can be discarded if the pipeline can regenerate them |
| In-memory queue holding uncommitted tasks | Must protect according to durability/ack semantics |
| Sessions in Redis as the sole source | Needs persistence/restore policy or a different design |
| CI build cache | Usually disposable, depending on warmup cost |
| Audit logs for legal compliance | Separate retention/protection; do not call them “temporary logs” |

The inventory must have an owner confirm which data **can be regenerated** and from which source.

## 8. Secrets and Configs: Restoring Access Without Recording Secret Values

~~~yaml
services:
  db:
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

The inventory should store:

~~~text
secret_id: db_password
consumer: db and authorized backup client
source: secret provider / managed source path
owner: database/platform
recovery: re-grant access, rotate, audit
~~~

**Do not record raw passwords/keys** in the inventory, shared spreadsheets, or CI logs. KMS/encryption keys can be just as critical as backup data: without the key, an encrypted copy may be unreadable.

`POSTGRES_PASSWORD_FILE` only holds **a path to a file**; it does not mean the password has been backed up. With the PostgreSQL Official Image, the password from the file is used during **initial cluster initialization**; changing the file after the volume already contains a cluster does not automatically change the DB role's password.

Read-only config files can be reconstructed via Git/IaC, but you still need the version/commit/digest, environment, owner, and any configuration data residing outside the repo. Do not overlook certificate private keys, registry credentials, external IdP apps, and secret manager policies.

## 9. Services Outside Compose: The Most Commonly Missed Part

A service may have no writable volume yet still store data in:

- Managed PostgreSQL/MySQL, cloud databases.
- Object storage buckets, cloud file shares, CDN origins.
- Durable message brokers, Kafka topics, dead-letter queues.
- Identity providers, customer management SaaS, payment/reporting services.
- Monitoring/logging SaaS holding audit/history data.
- Secret managers/KMS, DNS providers, certificate managers, registries/artifact repositories.
- Search/analytics services or workflow engines.

**The output of `docker volume ls` will not tell you about this data.** You must review the architecture, managed endpoint/secret references, SDK integrations, and interview owners. Do not assume every `S3_BUCKET` variable corresponds to a real bucket until verified.

### Shared-Responsibility Questions

| Question | Why It Matters |
| --- | --- |
| Which provider/tenant/account/region? | Establishes data residency, ownership, and DR |
| Which data is authoritative? | Avoid restoring from a stale replica |
| What backups does the provider keep, and what is the retention? | Provider internal backups might not support self-service customer restores |
| Who has permission to export and restore? | Prepare before an incident occurs |
| Is point-in-time restore available? | Recovery from accidental deletion or ransomware |
| Where is the encryption/KMS key? | Ability to decrypt |
| Does versioning/replication propagate deletes? | Replication is not always a backup |
| Are snapshots cross-account/cross-region? | Reduces shared failure domain |
| What are the API quotas, export formats, and costs? | Calculating realistic RTO |
| Have restore drills and checksums/assertions been run? | Do not blindly trust a “backup enabled” label |

### Managed DB

Record the cluster ID, engine version, backup/PITR configuration, encryption key reference, account/region, roles, schema migrations, and actual measured time to test restoring into a separate instance.

### Object Storage

Record the bucket/prefix, versioning, lifecycle, access owner, replication policy, checksums/object versions, and export/restore capability. **Versioning/replication is helpful, but does not automatically equal an immutable independent backup**; accidental deletes can propagate depending on policy.

### Queues and Event Streams

Record durability, retention, ack/commit offsets, DLQs, schema registries, replay capability, and idempotency. Do not “back up” a queue by tarring a Docker volume if an external broker has its own recovery API/protocol.

### SaaS / Third-Party Data

Distinguish organization-owned data, contractually accessed data, integration metadata, and valid export rights. The inventory must not become a vector for leaking PII or credentials.

## 10. RPO, RTO, and Consistency Levels Must Be Confirmed

### RPO (Recovery Point Objective)

RPO is the **maximum acceptable data loss measured in time** for a failure scenario. For example, a 15-minute RPO means the recovery design must target at most 15 minutes of data loss; you cannot simply say “daily backup” and assume it meets the goal.

### RTO (Recovery Time Objective)

RTO is the **maximum target time to restore a service or function** after an incident. It includes locating artifacts, decrypting, provisioning networks/hosts, restoring DBs/files, provisioning credentials, testing, and safely reopening traffic. Extracting an archive in 10 minutes does not mean RTO is 10 minutes.

### Consistency

| Copy Type | Guarantees / Caveats |
| --- | --- |
| File-by-file copy while app is writing | Can copy partial files or files from inconsistent logical points |
| Crash-consistent filesystem snapshot | Resembles power loss state; not automatically application-consistent |
| PostgreSQL `pg_dump` | Logical snapshot consistent within the database scope per the tool |
| PostgreSQL physical backup + WAL | Supports physical recovery / PITR when following proper procedure |
| Cross-system checkpoint | Requires DB/file/object version mapping and reconciliation |

Do not call a `tar` of a live PostgreSQL data directory a **consistent backup** merely because `tar` exited with code 0. You must use PostgreSQL-supported mechanisms or properly coordinated snapshots.

### RPO/RTO Are Owner-Approved Targets

Do not treat numbers in examples as real SLOs. Each dataset/environment may have different retention, point-in-time recovery, and recovery time requirements.

## 11. Data Inventory Manifest: Recommended Fields

| Field | Illustrative Example |
| --- | --- |
| `dataset_id` | `orders-db` |
| `business_owner` / `technical_owner` | `order-team` / `db-platform` |
| `environment` | `prod` |
| `storage_type` | `named-volume`, `bind`, `external-managed-db` |
| `logical_location` | `db:/var/lib/postgresql/data` |
| `actual_location` | `inventory_data_lab_pg_data` |
| `engine_or_provider` | `engine-01 / provider account + region` |
| `writers/readers` | `db`, `api`, import worker |
| `source_of_truth` | Primary DB / object store / derived |
| `data_classification` | Business, PII, public, ephemeral |
| `consistency_method` | `pg_dump`/PITR/quiesce/snapshot |
| `backup_owner` | Platform team |
| `backup_destination` | Encrypted off-host copy |
| `RPO/RTO` | Owner-approved targets |
| `retention` | Per policy and legal requirements |
| `key_reference` | KMS/secret ID, **no value** |
| `restore_proof` | Drill timestamp, ID, and status |
| `dependency_order` | DB → API → ingress |

### Illustrative Matrix for the Lab

| Dataset | Physical Store | Preserve or Reconstruct? | Notes |
| --- | --- | --- | --- |
| `postgres-primary` | Named volume `pg_data` | **Preserve** | Database SQL/physical backup |
| `user-uploads` | Bind `./uploads` | **Preserve** | Coordinate with DB references if any |
| `app-config` | Read-only bind `./config/app.json` | Reconstruct from versioned source | Record commit/version |
| `api-scratch` | tmpfs `/tmp` | Reconstruct | Must not hold sole state |
| `db-password` | File-backed secret | Preserve via secret provider + rotation | Do not record raw password |
| `external-object-store` | Bucket **if app actually uses one** | Requires provider owner confirmation | Do not assume the lab backs up cloud storage |

**Do not store sensitive data directly in the manifest.** Use resource IDs/references with proper access controls, and keep raw secrets in the secret provider.

## 12. Practical Six-Step Inventory Process

### Step 1 — Lock Down the Environment Boundary

Record the Docker context, Compose project name, list of `-f` files, profiles, image versions/digests, service names, where the Engine runs, and the owner. Do not modify production while thinking you are in dev.

### Step 2 — Inspect the Final Model

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --format json
~~~

`config` handles interpolation and merging; it is evidence of the intended configuration, **not the runtime data location**. Do not publish full JSON as a public CI artifact because it may expose sensitive env vars or host paths.

### Step 3 — Inspect Resources in the Project

~~~bash
docker compose ps -a
docker compose ps -q
docker volume ls --filter "label=com.docker.compose.project=inventory_data_lab"
docker network ls --filter "label=com.docker.compose.project=inventory_data_lab"
~~~

External volumes and bind host folders may not appear in a volume label filter. Do not conclude “no data” from an empty filter result.

### Step 4 — Inspect Runtime Mounts

Bash:

~~~bash
DB_CID="$(docker compose ps -q db)"
API_CID="$(docker compose ps -q api)"
docker container inspect "$DB_CID" --format '{{json .Mounts}}'
docker container inspect "$API_CID" --format '{{json .Mounts}}'
~~~

PowerShell:

~~~powershell
$dbCid = docker compose ps -q db
$apiCid = docker compose ps -q api
docker container inspect $dbCid --format '{{json .Mounts}}'
docker container inspect $apiCid --format '{{json .Mounts}}'
~~~

Cross-check `Type`, `Name`, `Source`, `Destination`, `RW`, and driver. For `tmpfs`, depending on the Engine, you may also need `.HostConfig.Tmpfs`. Container IDs can change after recreation; fetch fresh IDs from `ps -q`.

### Step 5 — Search for Data Outside Mounts

Ask the app owner about writable layers, files in `/tmp`, scheduled jobs, SaaS/API/managed databases, buckets, DLQs, search indexes, registries, and config/IdP/secrets. Check for writers outside Compose and bidirectional sync systems.

### Step 6 — Confirm Owners and Recovery Targets

An automated list of mounts is **not** a complete inventory without business meaning, owners, RPO/RTO, backup/restore tests, and access permissions. Obtain sign-off from accountable owners and update on releases.

## 13. Lab: PostgreSQL Named Volume, Uploads Bind, Read-Only Config, and `tmpfs`

The lab creates datastores with **different lifecycles** to cross-check against the inventory. It does not connect to real buckets or SaaS; external systems are entered into a register and assigned to owners for verification, rather than assuming “cloud is backed up” just from running Docker.

| Service | Dataset | Storage Location | Lesson |
| --- | --- | --- | --- |
| `db` | PostgreSQL 17 | Named volume `pg_data` | DB data persists across recreate |
| `api` | Uploaded text files | Bind `./uploads:/srv/uploads` | Host path needs separate backup |
| `api` | `app.json` | Read-only bind | Config can be reconstructed from source |
| `api` | Scratch marker | tmpfs `/tmp` | Does not survive recreate |
| `db-client` | SQL marker | Written via network `db:5432` | Verifies the DB actually holds the record |
| `pg-backup` | Logical dump | Bind `./backups:/backup` | Local dump **is not an offsite backup** |

### 13.1. Directory Structure

~~~text
inventory-lab/
├── compose.yaml
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── app.py
├── config/
│   └── app.json
├── uploads/
├── backups/
├── scripts/
│   └── inventory_model.py
└── secrets/
    └── db_password.txt
~~~

### 13.2. Preparation on Bash/Zsh

~~~bash
mkdir -p inventory-lab/api inventory-lab/config
mkdir -p inventory-lab/uploads inventory-lab/backups
mkdir -p inventory-lab/scripts inventory-lab/secrets
cd inventory-lab

umask 077
printf '%s' 'lab-only-change-this-password' > secrets/db_password.txt

# Lab-only file-backed secret: directory 0700, file 0644.
chmod 0700 secrets
chmod 0644 secrets/db_password.txt

# Native Linux: API can write to the host user's uploads directory.
export APP_UID="$(id -u)"
export APP_GID="$(id -g)"
~~~

Why is the secret file `0644` in this demo? Local Docker Compose can mount a secret from a host file; if the process reading the secret runs as non-root with a different UID from the owner of a `0600` file, it may get `Permission denied`. The `0700` host folder protects source traversal under DAC, but `0644` on the file **is not a production best practice** because once mounted into the container, other UIDs could read it. Real production needs a secret provider or verified group/ACL/UID mapping.

### 13.3. Preparation with Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force inventory-lab\api | Out-Null
New-Item -ItemType Directory -Force inventory-lab\config | Out-Null
New-Item -ItemType Directory -Force inventory-lab\uploads | Out-Null
New-Item -ItemType Directory -Force inventory-lab\backups | Out-Null
New-Item -ItemType Directory -Force inventory-lab\scripts | Out-Null
New-Item -ItemType Directory -Force inventory-lab\secrets | Out-Null
Set-Location inventory-lab

[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'lab-only-change-this-password',
  (New-Object System.Text.UTF8Encoding($false))
)

$env:APP_UID = '1000'
$env:APP_GID = '1000'
~~~

Windows and Docker Desktop have different NTFS ACL and file-sharing semantics than native Linux. If uploads cannot be written, check permissions inside the container and on the host; do not grant `Everyone:FullControl` for real data.

File `.gitignore`:

~~~gitignore
secrets/
uploads/
backups/
.env
__pycache__/
*.pyc
~~~

File `config/app.json`:

~~~json
{
  "application": "inventory-demo",
  "retentionHint": "lab-only",
  "uploadFormat": "UTF-8 text"
}
~~~

This config contains no credentials and can be stored in Git as part of the build/release artifact. Do not commit real uploaded data or database dumps.

### 13.4. API Dockerfile and `.dockerignore`

`api/Dockerfile`:

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
RUN mkdir -p /etc/inventory
COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
~~~

`api/.dockerignore`:

~~~dockerignore
.git
.env
secrets/
uploads/
backups/
__pycache__/
*.pyc
~~~

The image runs as non-root by default, while Compose lets you override runtime `user` with `APP_UID`/`APP_GID` to match the host bind folder on Linux. Never bake data files or secrets into the image.

### 13.5. Python API `api/app.py`

~~~python
import json
import os
import re
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

UPLOADS = Path("/srv/uploads")
CONFIG = json.loads(Path("/etc/inventory/app.json").read_text("utf-8"))
SCRATCH = Path("/tmp/inventory-scratch.txt")
DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = int(os.getenv("DB_PORT", "5432"))


def safe_name(raw):
    name = unquote(raw)
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", name):
        return name
    return None


def db_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, payload):
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/live":
            return self.reply(200, {"live": True})
        if path == "/ready":
            db_ok = db_tcp_ready()
            writable = os.access(UPLOADS, os.W_OK)
            return self.reply(
                200 if db_ok and writable else 503,
                {"ready": db_ok and writable,
                 "dbTcpReachable": db_ok,
                 "uploadsWritable": writable},
            )
        if path == "/status":
            files = sorted(p.name for p in UPLOADS.iterdir() if p.is_file())
            return self.reply(
                200,
                {"configName": CONFIG.get("application"),
                 "uploads": files,
                 "scratchExists": SCRATCH.exists()},
            )
        if path.startswith("/files/"):
            name = safe_name(path[len("/files/"):])
            if name is None:
                return self.reply(400, {"error": "bad filename"})
            target = UPLOADS / name
            if not target.is_file():
                return self.reply(404, {"error": "missing"})
            return self.reply(
                200, {"name": name, "content": target.read_text("utf-8")}
            )
        return self.reply(404, {"error": "not found"})

    def do_POST(self):
        path = urlsplit(self.path).path
        if path == "/scratch":
            SCRATCH.write_text("temporary marker", encoding="utf-8")
            return self.reply(200, {"scratchCreated": True})
        if not path.startswith("/files/"):
            return self.reply(404, {"error": "not found"})
        name = safe_name(path[len("/files/"):])
        if name is None:
            return self.reply(400, {"error": "bad filename"})
        try:
            length = int(self.headers.get("Content-Length", "-1"))
        except ValueError:
            length = -1
        if length < 0 or length > 65536:
            return self.reply(413, {"error": "size not allowed"})
        data = self.rfile.read(length)
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            return self.reply(400, {"error": "UTF-8 text only"})
        (UPLOADS / name).write_bytes(data)
        return self.reply(201, {"stored": name, "bytes": length})


if __name__ == "__main__":
    print("Inventory lab API listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

This API is **for local demo use only**: it lacks auth, TLS, antivirus, real quotas, atomic uploads, symlink defenses, multi-tenant isolation, and auditing. It probes PostgreSQL over TCP in readiness **without using an SQL driver**; SQL is tested by `db-client`. Therefore `/ready` does not prove credentials or schema are valid.

### 13.6. Complete `compose.yaml` File

~~~yaml
name: inventory_data_lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: inventory-api:dev
    user: "${APP_UID:-1000}:${APP_GID:-1000}"
    read_only: true
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    ports:
      - "127.0.0.1:${APP_PORT:-8091}:8000"
    volumes:
      - type: bind
        source: ./uploads
        target: /srv/uploads
        read_only: false
        bind:
          create_host_path: false
      - type: bind
        source: ./config/app.json
        target: /etc/inventory/app.json
        read_only: true
        bind:
          create_host_path: false
    tmpfs:
      - /tmp
    networks:
      - frontend
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  db-client:
    profiles: ["tools"]
    image: postgres:17-alpine
    restart: "no"
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        psql -X -v ON_ERROR_STOP=1 -h db -U app -d appdb \
          -c "CREATE TABLE IF NOT EXISTS inventory_marker (name text PRIMARY KEY, value text NOT NULL);"
        psql -X -v ON_ERROR_STOP=1 -h db -U app -d appdb \
          -c "INSERT INTO inventory_marker (name,value) VALUES ('backup-lab','retained') ON CONFLICT (name) DO UPDATE SET value=EXCLUDED.value;"
        result="$$(psql -X -At -v ON_ERROR_STOP=1 -h db -U app -d appdb \
          -c "SELECT value FROM inventory_marker WHERE name='backup-lab';")"
        test "$$result" = "retained"
        echo "PASS database marker retained"
    secrets:
      - db_password
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

  pg-backup:
    profiles: ["tools"]
    image: postgres:17-alpine
    user: "${APP_UID:-1000}:${APP_GID:-1000}"
    restart: "no"
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        umask 077
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        pg_dump -h db -U app -d appdb -Fc -f /backup/appdb-lab.dump
        test -s /backup/appdb-lab.dump
        echo "PASS pg_dump artifact created"
    volumes:
      - type: bind
        source: ./backups
        target: /backup
        read_only: false
        bind:
          create_host_path: false
    secrets:
      - db_password
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

### 13.7. Configuration Explanation

- `db` uses a named volume at the target appropriate for PostgreSQL 17. Never scale a DB by sharing one data directory across multiple PostgreSQL writers.
- `api` has **two networks**: `frontend` for the host-published port and `backend` to probe DB TCP. `db` is only on `backend`.
- `./uploads` is a **writable** bind directory, whereas `./config/app.json` is a **read-only** bind file.
- `tmpfs: /tmp` does not preserve files across recreate.
- `pg-backup` adds the `./backups` bind and **does not run by default** during `up -d` due to the `tools` profile.
- The DB secret is granted only to the DB/tools that need it; do not print the password to the terminal.
- `backend.internal: true` does not replace PostgreSQL auth or firewalling between peers on the same network.
- Docker healthchecks and `depends_on.condition: service_healthy` help the lab wait for DB/API, but SQL tests remain necessary.

## 14. Creating Records and Verifying the Correct Storage Sources

### 14.1. Build and Start the Core Stack

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose build api
docker compose up -d --wait --wait-timeout 90 db api
docker compose ps -a
~~~

With older Compose plugins that do not support `--wait`, run `up -d`, then poll `/ready` with a deadline and check DB health/logs. If `uploadsWritable=false`, inspect:

~~~bash
docker compose exec api id
docker compose exec api ls -ld /srv/uploads
~~~

Fix ownership/ACLs according to the platform; do not `chmod 777` for real data.

### 14.2. Write an Upload to the Bind Mount

Bash:

~~~bash
curl -fsS -X POST --data-binary 'business-file-proof' \
  http://127.0.0.1:8091/files/order-001.txt
curl -fsS http://127.0.0.1:8091/files/order-001.txt
ls -l uploads
~~~

PowerShell:

~~~powershell
Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8091/files/order-001.txt `
  -Body 'business-file-proof' `
  -ContentType 'text/plain; charset=utf-8'

Invoke-RestMethod http://127.0.0.1:8091/files/order-001.txt
Get-ChildItem .\uploads
~~~

Expected JSON:

~~~json
{"name":"order-001.txt","content":"business-file-proof"}
~~~

The data appears in the host `uploads/` folder: that is the **bind source**, not a file sitting only in the writable layer.

### 14.3. Create an SQL Marker via the Secret-Enabled PostgreSQL Client

~~~bash
docker compose --profile tools run --rm --no-deps db-client
~~~

Expected:

~~~text
PASS database marker retained
~~~

`db-client` executes SQL over `db:5432` and verifies the result, rather than only probing TCP. `--no-deps` is appropriate because `db` was already started and waited on.

### 14.4. Create Temporary Data in `tmpfs`

~~~bash
curl -fsS -X POST http://127.0.0.1:8091/scratch
curl -fsS http://127.0.0.1:8091/status
~~~

Expected: `scratchExists=true`.

## 15. Cross-Checking the Compose Model Against Actual Mounts and Volumes

### 15.1. Actual Volume Name

~~~bash
docker volume ls --filter "label=com.docker.compose.project=inventory_data_lab"
docker volume inspect inventory_data_lab_pg_data
~~~

`inventory_data_lab_pg_data` is an example when using the default project. If you use `-p` or a Compose volume `name`, retrieve the **actual name** from Docker.

### 15.2. Inspect DB Mounts

Bash:

~~~bash
DB_CID="$(docker compose ps -q db)"
docker container inspect "$DB_CID" --format '{{json .Mounts}}'
~~~

PowerShell:

~~~powershell
$dbCid = docker compose ps -q db
docker container inspect $dbCid --format '{{json .Mounts}}'
~~~

Look for `Type=volume`, `Name`, `Destination=/var/lib/postgresql/data`; secret mount at `/run/secrets/db_password`. Do not read secret contents.

### 15.3. Inspect API Mounts and `tmpfs`

Bash:

~~~bash
API_CID="$(docker compose ps -q api)"
docker container inspect "$API_CID" --format '{{json .Mounts}}'
docker container inspect "$API_CID" --format '{{json .HostConfig.Tmpfs}}'
~~~

PowerShell:

~~~powershell
$apiCid = docker compose ps -q api
docker container inspect $apiCid --format '{{json .Mounts}}'
docker container inspect $apiCid --format '{{json .HostConfig.Tmpfs}}'
~~~

Expected key entries:

~~~text
bind source = <absolute host path>/uploads
bind target = /srv/uploads
RW = true

bind source = <absolute host path>/config/app.json
bind target = /etc/inventory/app.json
RW = false

tmpfs target = /tmp
~~~

Some Engine versions represent `tmpfs` inside `.Mounts` or another config field; check both. Do not hardcode a laptop source path if the Engine is remote or inside a VM.

### 15.4. Host Permissions and Filesystem

Linux:

~~~bash
stat -c '%a %u:%g %n' uploads config/app.json
~~~

macOS:

~~~bash
stat -f '%Sp %Su:%Sg %N' uploads config/app.json
~~~

Windows PowerShell:

~~~powershell
Get-Item .\uploads, .\config\app.json | Select-Object FullName, Attributes
icacls .\uploads
~~~

The inventory must record owner, filesystem, and snapshot/restore permissions on the **host that actually holds the data**.

## 16. Extracting Metadata by Script, Followed by Mandatory Manual Review

### 16.1. File `scripts/inventory_model.py`

~~~python
#!/usr/bin/env python3
"""Read resolved Compose JSON on stdin; never print secret values."""
import json
import sys

try:
    model = json.load(sys.stdin)
except (ValueError, OSError) as exc:
    print(f"ERROR invalid JSON: {exc}", file=sys.stderr)
    sys.exit(2)

services = model.get("services")
if not isinstance(services, dict):
    print("ERROR services mapping missing", file=sys.stderr)
    sys.exit(2)

print("SERVICE | TYPE | SOURCE/KEY | TARGET | ACCESS")

for name, cfg in sorted(services.items()):
    for m in cfg.get("volumes") or []:
        if isinstance(m, dict):
            kind = m.get("type", "unknown")
            source = m.get("source", "")
            target = m.get("target", "")
            access = "RO" if m.get("read_only", False) else "RW"
        else:
            kind = "unnormalized"
            source, target, access = str(m), "review", "review"
        print(f"{name} | {kind} | {source} | {target} | {access}")

    for m in cfg.get("tmpfs") or []:
        target = m.get("target", "") if isinstance(m, dict) else str(m)
        print(f"{name} | tmpfs | - | {target} | ephemeral")

    for s in cfg.get("secrets") or []:
        key = s if isinstance(s, str) else s.get("source", "")
        print(f"{name} | secret | {key} | /run/secrets | scoped")

for key, cfg in sorted((model.get("volumes") or {}).items()):
    cfg = cfg or {}
    print(
        f"VOLUME | {key} | external={bool(cfg.get('external'))} | "
        f"name={cfg.get('name', 'project-scoped')}"
    )

print("MANUAL REVIEW REQUIRED: external stores and business ownership.")
~~~

### 16.2. Run from the Host

Bash/Zsh:

~~~bash
set -o pipefail
docker compose config --format json | python3 scripts/inventory_model.py
~~~

PowerShell:

~~~powershell
docker compose config --format json | py -3 scripts/inventory_model.py
if ($LASTEXITCODE -ne 0) {
    throw "Inventory parser failed"
}
~~~

In PowerShell 5.1 CI, verify **both producer and consumer exit codes** of a native pipeline. Do not send full output to public logs when sensitive paths or env vars are present.

The script can identify `pg_data`, bind sources, and secret names **in the model**, but it does not know:
- Whether the data is PII or a business record.
- Which managed DB, object storage, or SaaS the app calls.
- Data in writable layers or image-declared anonymous volumes.
- Whether backups are consistent, encrypted, or restorable.
- Who has access to providers and keys.

Therefore, always combine **runtime inspect + owner interviews + external dependency register**.

## 17. Recreate to Prove What Persists and What Is Lost

Only perform this on a dedicated lab project; never run against a production database serving users.

### 17.1. Record the Baseline

~~~bash
curl -fsS http://127.0.0.1:8091/status
curl -fsS http://127.0.0.1:8091/files/order-001.txt
docker compose exec -T db psql -U app -d appdb -At \
  -c "SELECT value FROM inventory_marker WHERE name='backup-lab';"
~~~

Expected: upload contains text `business-file-proof`, DB marker is `retained`, scratch is `true`.

### 17.2. Recreate the API

~~~bash
docker compose up -d --force-recreate api
docker compose ps -a
curl -fsS http://127.0.0.1:8091/status
curl -fsS http://127.0.0.1:8091/files/order-001.txt
~~~

Expected: uploaded file and config remain due to host binds; `scratchExists=false` because `tmpfs` is ephemeral.

### 17.3. Recreate the DB

~~~bash
docker compose up -d --force-recreate db
docker compose up -d --wait --wait-timeout 90 db api
docker compose exec -T db psql -U app -d appdb -At \
  -c "SELECT value FROM inventory_marker WHERE name='backup-lab';"
~~~

Expected `retained` because named volume `pg_data` reattaches properly. **This is a persistence test, not a disaster recovery test.**

### 17.4. Project Name Change Pitfall

~~~bash
docker compose -p inventory_other_project up -d
~~~

Compose may create a different named volume based on the project name. The new DB may appear empty even though the old volume has not been deleted. Cross-check `docker volume ls`, `.Mounts.Name`, and ownership before concluding data was lost.

### 17.5. `down` vs. `down -v`

~~~bash
docker compose down
~~~

Typically removes project containers and networks, **preserving named volumes** and host bind sources.

~~~bash
docker compose down -v
~~~

Can delete declared named volumes and anonymous volumes associated with containers in project scope; external volumes per Compose semantics are not removed. This command **does not delete host bind source files** simply because they are mounted, nor does it create a backup for them. Do not use `down -v` as a way to fix DNS, port, or healthcheck errors.

## 18. Logical PostgreSQL Backup, Checksums, and Restore Tests

### 18.1. Export a Local Dump

~~~bash
docker compose --profile tools run --rm --no-deps pg-backup
~~~

Expected `PASS pg_dump artifact created`; the artifact is saved at `./backups/appdb-lab.dump`.

`pg_dump -Fc` creates a custom-format **logical backup** of a single database with PostgreSQL snapshot consistency. It does not automatically include cluster-wide roles, global configs, WAL archives, or uploads. If cluster globals are needed, add a procedure such as `pg_dumpall --globals-only`. If PITR is needed, you need a verified physical base backup + WAL archiving/recovery.

### 18.2. Check the Artifact

Bash:

~~~bash
ls -lh backups/appdb-lab.dump
~~~

PowerShell:

~~~powershell
Get-Item .\backups\appdb-lab.dump | Select-Object FullName, Length
~~~

**PowerShell 5.1 binary redirection warning:** Do not write `pg_dump -Fc > dump` from native stdout in PowerShell 5.1 unless binary-safe behavior is verified. The lab uses `pg_dump -f /backup/appdb-lab.dump` writing directly via a bind mount.

The file in `./backups` still sits on the same host as the named volume and uploads. If the host disk dies, **both the source and the dump can be lost together**; you need an off-host copy, encryption, retention, permissions, and post-copy checksum verification.

### 18.3. Why Raw Tar of Live PGDATA Is Insufficient

~~~bash
# DO NOT call this a consistent PostgreSQL backup while the DB is writing:
tar -czf unsafe-data.tar.gz /var/lib/docker/volumes/.../_data
~~~

PostgreSQL files can change while `tar` is reading, leaving WAL, control files, and data files out of a valid snapshot. Physical backups must follow PostgreSQL-supported mechanisms (for example `pg_basebackup` + WAL, or a properly coordinated snapshot) and **be tested via restore**.

### 18.4. A Restore Drill Beats Checking File Size

1. Stand up a **separate PostgreSQL target** on a test project/volume; never overwrite primary.
2. Provision matching roles, extensions, keys, and permissions.
3. Run `pg_restore` with logs and exit code checks; do not ignore errors.
4. Run SQL assertions, verify schema version, and check sample rows.
5. Reconcile upload/object references if required by the application.
6. Measure actual duration to evaluate RTO; record the backup timestamp for RPO.
7. Collect results and clean up the exact test project when done.

Checksums/sizes only prove the artifact exists and bytes may not have changed; they **do not prove business recovery succeeds**.

## 19. File Uploads and DB: Why Cross-System Consistency Matters

Suppose a real application writes to two places:

~~~text
Database row:
  attachment_id = 123
  object_key = uploads/order-001.txt

File/object:
  uploads/order-001.txt
~~~

An SQL backup at time T1 and a file copy at time T2 **do not automatically form an atomic checkpoint**. After restore, there may be a row pointing to a non-existent file, or a file with no corresponding row.

### 19.1. Capturing Bind Folders Requires Understanding Writers

An example **applicable only in the lab when writes are stopped**:

~~~bash
tar -czf backups/uploads-lab.tar.gz uploads
~~~

PowerShell:

~~~powershell
Compress-Archive -Path .\uploads\* `
  -DestinationPath .\backups\uploads-lab.zip -Force
~~~

`Compress-Archive` and plain `tar` do not create an application snapshot, do not automatically preserve all ACLs/metadata completely, and can read files being modified mid-copy. In real systems, you need to quiesce writers, use coordinated filesystem snapshots, backup agents, or proper object storage backups.

### 19.2. Ways to Reduce DB ↔ Object Drift

- Store the object version ID/checksum in the DB if the storage supports it.
- Use `upload_pending` → `uploaded` → `committed` states instead of treating file and DB transactions as one atomic action.
- Have an outbox/event log or reconciliation job to detect orphaned or missing references.
- Record the consistent checkpoint timestamp and the scope of paused write permissions.
- When restoring, check counts, IDs, checksums, and a business sample—not just DB service health.
- Design deletion/retention across DB rows, object versions, and backups.

Docker Compose **does not provide an atomic snapshot button** across a PostgreSQL named volume, host bind files, and external cloud object storage. Coordination must follow business semantics.

### 19.3. Backing Up Data Does Not Waive Security Requirements

Uploaded files can contain PII, sensitive documents, and contractually governed data. Backups require encryption, ACLs, auditing, retention, access revocation, and deletion policies per applicable regulations. Do not use real production data in CI restore drills without appropriate authorization and policies.

## 20. Failure Scenario Matrix: What to Back Up to Avoid Losing the System

| Scenario | Data at Risk | Required Inventory / Copies | Verification |
| --- | --- | --- | --- |
| API container recreated | Writable layer, `tmpfs` | Image, upload bind, source config | Files persist, scratch lost as expected |
| DB container recreated | Wrong mount name/target | `pg_data` actual volume name | SQL marker persists |
| Changed `-p` project | Empty new named volume | Logical/physical volume mapping | Inspect `.Mounts.Name` |
| Docker host disk lost | Volume, bind, local dump all lost | Off-host copies and recovery keys | Restore on new Engine |
| Table/rows accidentally dropped | Incorrect SQL data | Point-in-time backup / PITR | Recover to isolated target |
| Bucket accidentally deleted | Objects outside Compose | Provider restore/versioning/independent copy | Object checksum/retrieval |
| Managed DB region outage | DB unreachable | DR instance/snapshot/cross-region | Timed recovery drill |
| Ransomware/account compromise | Multiple copies in same account destroyed | Immutable/cross-account copy, separated permissions | Restore without trusting source account |
| KMS/secret provider lost | Cannot decrypt or connect | Key lifecycle and recovery procedure | Decryption/auth validation |
| Queue backlog lost | Unacked jobs | Broker retention, DLQ, replay strategy | Consumer idempotency test |
| CI accidentally deletes DB | `down -v` on wrong project | Project/Engine ownership + backup | Restore test data |
| SaaS provider outage or tenant deletion | Data outside Docker | Export/contract/access/recovery plan | Provider export/import drill |

### 20.1. Replication Does Not Replace Backups

A database replica or bucket replication can replicate **accidental deletions or corrupted writes**. Time-stamped backups, immutable copies, and separated permissions address different failure modes than replication. You must know which copy is the source of truth, which direction sync flows, and whether restoring risks overwriting newer data.

### 20.2. Do Not Keep Backups in the Same Failure Domain

A `./backups/` folder next to `./uploads/` on the same host is convenient for a lab, but insufficient if the host loses a disk. Backups must be stored **somewhere reachable when the primary source is gone**, with separate decryption keys/owners or segregated permissions per your threat model. The 3-2-1 rule can serve as a reference, but you must evaluate consistency, RPO/RTO, and restore accessibility specifically.

## 21. Runbook Before Changing Images, Volumes, Hosts, and During Recovery

### 21.1. Before the Change

1. Confirm the **Docker context**, Compose project, `-f`/profile files, and image digests.
2. Run `docker compose config --quiet` and inspect resolved mount paths in the model.
3. Capture runtime mounts and actual volume names; compare against the manifest.
4. Identify `PGDATA`/database engine major version and any data directory changes on upgrade.
5. Ask whether any external service/job outside Compose writes to the same filesystem/database.
6. Verify the latest backup, retention, encryption keys, and restore permissions.
7. Check consistency across the database, uploads, and external stores per business semantics.
8. Record the snapshot timestamp, RPO point, and maintenance/quiesce window if needed.
9. Have an appropriate rollback plan (not merely rolling back an image when schema/data changed).
10. Obtain owner approval commensurate with risk before proceeding.

### 21.2. During the Change

- Do not run `down -v`, `docker volume rm`, `prune`, or broad `chown` without authorization and backups.
- Never allow two PostgreSQL processes to write to the same data directory.
- If data must be moved, use integrity-checked copy/snapshot with explicit source → target mapping.
- Avoid exposing raw secrets via command lines, logs, or `docker inspect` output.
- Mark traffic state and record an event timeline to assist rollback debugging.
- Stop writers properly when an application-consistent snapshot is needed.

### 21.3. After the Change

- Verify actual mounts via `docker inspect` (volume names, bind `Source`, RW/RO).
- Run healthchecks, SQL authentication assertions, and HTTP business tests.
- Reconcile uploaded files/objects, sample IDs, versions, and record counts where useful.
- Confirm queue/worker replay and that jobs do not duplicate unexpectedly.
- Record backup IDs, operator, timestamp, restore proof, and owner/resource changes.
- Update the manifest and alerts if new datasets were added.

### 21.4. An Illustrative Recovery Order

~~~text
Engine / network / IAM / secret and key access
                       │
                       ▼
Managed dependencies + external object/queue services
                       │
                       ▼
DB + schema/migrations + file/object stores
                       │
                       ▼
Reconciliation DB records ↔ objects/events
                       │
                       ▼
API + workers + healthchecks
                       │
                       ▼
Ingress / gradual traffic enablement
                       │
                       ▼
Post-restore monitoring + audit evidence
~~~

This is an example; different business applications have different dependency graphs. Do not run ad-hoc migrations on a restored DB if schema versions and rollback plans have not been verified.

## 22. CI and Automation: Inventory Test Data Too

### 22.1. Project Name Does Not Isolate Every Resource

~~~bash
docker compose -p inventory_ci_42 config --quiet
docker compose -p inventory_ci_42 up -d --build --wait --wait-timeout 90
~~~

`-p` usually namespaces named volumes and networks. However, if jobs share host published port `8091`, they still conflict. Two projects can also accidentally share `./uploads` if they bind-mount the same workspace source, an external volume, or a secret path.

In parallel CI, you need **separate workspaces or CI overrides** with isolated upload folders and volumes/test data, ownership-scoped cleanup permissions, and protection against attaching production volumes.

### 22.2. Conditions for Using `down -v`

Only consider:

~~~bash
docker compose -p inventory_ci_42 down -v
~~~

if it is an **isolated ephemeral job**, the project/Engine/context is verified, the volumes contain only fixture/test data, and there is no shared state. For important dev/prod DBs, never run this command merely because the pipeline happens to have a cleanup step.

### 22.3. Blocking Uninventoried Mount Changes

A CI guard can:

- Diff `docker compose config --format json` before and after a PR.
- Flag new mounts, changed `source` paths, added `external: true`, or changed DB data paths.
- Require owner/retention metadata whenever a writable volume appears.
- Require confirmation when adding config variables pointing to a managed DB or bucket.
- Block raw DB passwords in Compose YAML and the build context.
- Check backup job freshness and restore drill schedules.
- Prevent `down -v` from running on non-CI contexts/namespaces.

Automated guards **cannot** understand the business meaning of data or hidden external SaaS calls in code; owner review remains required.

### 22.4. CI Artifacts and Logs

Backup dumps may contain PII or secret-like data. Do not upload backup artifacts to public locations or with infinite retention. Use synthetic data for restore tests, apply appropriate encryption/ACL/retention, and filter logs. When exporting the inventory, print dataset references/metadata—never log raw secrets or the full environment.

## 23. Troubleshooting: Errors Caused by Incomplete Inventorying

| Symptom | Possible Cause | Evidence to Inspect |
| --- | --- | --- |
| DB “empty” after project name change | Compose using a new named volume | `docker volume ls`, `.Mounts.Name` |
| Uploads vanish after recreate | App wrote to writable layer instead of bind target | `.Mounts.Source`, host directory |
| DB intact but file references broken | DB and file backups taken at different logical points | Reconciliation, object versions |
| Volume missing from label filter | External volume, different project, or missing label | Volume list/inspect without relying on one filter |
| Bind source path differs from expectation | Relative path, Compose merge, or different context | `docker compose config`, `.Mounts.Source` |
| Cannot open Mountpoint on Docker Desktop | Volume resides inside Engine VM | `docker volume inspect`, Docker context |
| Anonymous volume not reattached | No stable name | Runtime `.Mounts`; switch to named volume |
| DB healthy but SQL auth fails | `pg_isready` did not verify credentials/schema | Authenticated `psql`, DB logs |
| Raw tar of DB cannot be restored | Backup not application-consistent | Backup method, PostgreSQL WAL/control logs |
| Custom dump exists but restore fails | Global roles/extensions/permissions/version or corrupt dump | `pg_restore` logs, isolated drill |
| Local backup lost with host | Shared disk failure domain | Off-host encrypted copy |
| External object store lacks backup | Backed up only Compose volumes | Provider owner/retention/export |
| SaaS data missing from manifest | Did not interview app/provider owner | External dependency register |
| Secret file changed but DB login fails | PostgreSQL role password does not auto-update from file | DB-specific role rotation |
| CI jobs corrupt each other's data | Shared bind path, global volume, or context | Project/path mapping |
| `down -v` caused DB loss | Deleted project named volumes | Command audit, restore artifact |
| RPO/RTO missed | Backup interval, permissions, or restore time misaligned | Job history, timed restore drill |
| Have data dump but lost KMS key | Missing key lifecycle | Key reference, recovery procedure |
| SQL restore passes but app fails | Missing uploads/config/queue/external integrations | HTTP/business tests, dependency map |

### Safe Diagnostic Sequence

~~~text
1. Which dataset is missing or unusable?
                  │
                  ▼
2. Named/anonymous/external volume, bind, layer, tmpfs, or SaaS?
                  │
                  ▼
3. Docker context, project, -f model, and actual mounts
                  │
                  ▼
4. Check physical source, owner, writers, consistency
                  │
                  ▼
5. Check backup artifact, timestamp, checksum, and keys
                  │
                  ▼
6. Restore to isolated target; SQL/file/object tests
                  │
                  ▼
7. RCA + update manifest and runbook
~~~

Do not attempt to reattach a PostgreSQL volume of unknown origin to two DB writers to “test whether data is there.”

## 24. Inventory Completion Checklist

| Question | Passing Evidence |
| --- | --- |
| Correct Compose context/project/file list? | Explicitly recorded in manifest |
| Effective Compose model reviewed? | `config` with version/metadata |
| Cross-checked runtime mounts? | `docker container inspect .Mounts` |
| Actual name recorded for named volumes? | Yes; not just logical key |
| Anonymous volumes / Dockerfile `VOLUME` audited? | Yes |
| External volumes have owner and driver? | Yes |
| Bind sources resolved per host/Engine? | Yes |
| Distinguished bind file/dir and RO/RW? | Yes |
| Any data written to container writable layer? | If yes, migration plan exists |
| `tmpfs`/cache confirmed reconstructible? | Confirmed by app owner |
| Any data in managed DB/bucket/queue/SaaS? | External register exists |
| Which data is the source of truth? | Explicitly recorded |
| Secrets/keys have a recovery owner? | Yes, without raw values |
| App config/image/schema versions managed? | Yes |
| Data class/retention/PII approved? | Yes |
| Database backup has proper consistency? | Appropriate tool/method used |
| File uploads coordinated with DB references? | Manifest/checkpoint/reconciliation exists |
| RPO/RTO confirmed by business owner? | Yes |
| Critical copies stored in separate failure domain? | Yes |
| Backup encryption/ACL/retention in place? | Yes |
| Backup freshness/alerts monitored? | Yes |
| Independent restore drill has logs/assertions? | Yes |
| Restore permissions and key access rehearsed? | Yes |
| CI cleanup never touches production volumes? | Yes |
| Data inventory versioned and signed off by owner? | Yes |

## 25. Self-Check Questions and Practical Exercises

**Exercise 1 — Scope.** Why is backing up all Docker named volumes not necessarily enough to recover an application that has uploads and object storage outside Compose?

**Exercise 2 — Classification.** Compare named, anonymous, external volumes, bind mounts, `tmpfs`, and writable layers in terms of persistence, ownership, reattachment, and data deletion.

**Exercise 3 — Resource Names.** How does `pg_data` in YAML differ from `inventory_data_lab_pg_data` in Docker Engine? What does changing `-p` affect?

**Exercise 4 — Anonymous.** An image defines `VOLUME /var/lib/work`, but Compose declares no mount. Why can data live outside the writable layer, and how do you inspect it?

**Exercise 5 — Bind Paths.** If the Docker context is remote, where does `./uploads` actually reside? How do you verify it against `.Mounts.Source`?

**Exercise 6 — Configs.** Why can a read-only bind file be recovered via Git, whereas user upload files usually require separate data backups?

**Exercise 7 — `tmpfs`.** Why does `/tmp` lose data after a recreate? Name an exception where a temp file holds uncommitted state that cannot be discarded.

**Exercise 8 — Secrets.** What information should the inventory record about KMS keys or DB passwords without exposing values?

**Exercise 9 — External.** List the fields that should be recorded for a bucket, managed DB, and queue outside Compose.

**Exercise 10 — Shared Responsibility.** Is a provider saying “backup enabled” sufficient? Ask about restore permissions, retention, PITR, cross-region, data export, and drills.

**Exercise 11 — RPO/RTO.** Explain a 15-minute RPO and 2-hour RTO using a Docker host loss scenario. Why does a daily dump fail a 15-minute RPO?

**Exercise 12 — Build the Lab.** Prepare the Compose file, API, config/secret, run `up --wait`, and observe the DB/API healthchecks.

**Exercise 13 — Uploads.** Write `order-001.txt` via HTTP and verify the file on the host. What does this evidence prove about the bind source?

**Exercise 14 — SQL Marker.** Run `db-client`, verify the `retained` marker, and check the named volume attached to `db`.

**Exercise 15 — Scratch.** Create the scratch marker, then recreate `api`. Compare `/status` output with the uploaded file.

**Exercise 16 — DB Recreate.** Recreate PostgreSQL and verify the marker remains. Why is this a persistence test and not a backup test?

**Exercise 17 — Runtime Inspect.** Capture `.Mounts` for API/DB, note Type/Name/Source/Destination/RW, and compare with the Compose model.

**Exercise 18 — Model Parser.** Run `inventory_model.py` and list the data sources the script cannot detect.

**Exercise 19 — Logical Backup.** Run `pg-backup` to create a custom-format file. Compare it with a raw `tar` of live PGDATA.

**Exercise 20 — PowerShell.** Why should you avoid redirecting binary stdout from `pg_dump -Fc` via `>` in PowerShell 5.1? How does the lab use `pg_dump -f` instead?

**Exercise 21 — Restore Test.** Design an isolated DB restore with `pg_restore`, SQL assertions, and role/extension/schema checks; why are file size and checksums insufficient?

**Exercise 22 — Cross-System Consistency.** A DB row contains the object key of a cloud file. Design how to use object versions, checkpoints, and post-restore reconciliation.

**Exercise 23 — CI.** Two jobs have different project names but share bind source `./uploads`. When will they still overwrite each other's data?

**Exercise 24 — Cleanup.** Analyze the impact of `down -v` on named, anonymous, external volumes, and bind paths. Why should it not be used to fix DNS errors?

**Exercise 25 — Host Disaster.** The DB volume, upload bind, and local dump sit on the same disk. What additional measures are needed to survive losing that disk?

**Exercise 26 — External Register.** Write three inventory rows for a managed DB, object bucket, and queue with owner, resource ID, backup/export, RPO/RTO, and restore proof.

**Exercise 27 — Writable Layer.** You discover an app writing `/app/state.json` to the container layer. Propose a migration to a persistent store and a recreate test.

**Exercise 28 — Runbook.** Build a checklist before upgrading a PostgreSQL major version or moving Docker Engines, including mounts, volume names, PGDATA, secrets, backup/restore, and rollback.

**Exercise 29 — Security.** Why should raw credentials, PII, or full environment dumps never be written into the data inventory or CI logs?

**Exercise 30 — Sign-off.** Who needs to review the inventory before production: app owner, DBA, storage, security, compliance, SRE? What does each party confirm?

**Completion criteria:** You can build an inventory from **Compose model + runtime mounts + external dependency review**, distinguish data to **preserve vs. reconstruct**, specify owners and RPO/RTO/consistency, demonstrate DB/upload persistence and `tmpfs` ephemerality, and understand why a **restore drill with business assertions** is the ultimate proof of a backup strategy.

## Conclusion

Data inventorying is the first step toward reliably backing up and recovering a Docker Compose application. **Named volumes** preserve PostgreSQL across container recreation but do not automatically create offsite backups; **bind mounts** place uploads/configs on a host path that must be verified; **`tmpfs`** and writable layers have different lifecycles; meanwhile, managed databases, object storage, queues, SaaS, and secret managers may hold critical state **that never appears in the Docker volume list**. An inventory must combine data from `docker compose config`, runtime `docker inspect`, host paths, and owner confirmation, clearly recording the source of truth, backup method/consistency, RPO/RTO, retention, encryption key references, and restore proof. **A dump file on the same host is not full DR; a raw copy of a writing DB does not guarantee consistency; a volume surviving recreate does not prove recovery when the host dies.** Data protection succeeds when you know exactly what must be kept, who is accountable, and that you can restore and reconcile business state in an isolated environment.
