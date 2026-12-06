# Full Application Recovery Drill and Business Flow Verification

In the **Backups and Recovery** chapter, a backup only holds real value once the operations team has **proven they can restore a working application** from the preserved artifacts. Successfully downloading a dump file does not mean the API can authenticate to the database; a container reporting `healthy` does not mean orders read and write properly; restoring a named volume does not mean configs, images, secrets, and schema versions align. Especially in **Docker Compose**, persistent data, images, and configuration follow separate lifecycles. There is no `docker compose restore-all` command that brings everything back automatically.

This lesson guides a **full-application recovery drill** in the context of the **DEVOPS_DOCKER_COMPOSE** module: a multi-container stack with services, networks, volumes, environment variables, healthchecks, secrets, and dependencies. The goal is not a one-off drill just to see the database boot, but proving with **reproducible evidence** that users can complete an end-to-end business workflow on an isolated recovery environment.

The workflow is organized into five parts:

1. **Define what must be recovered:** images and release configs, databases, volumes/files, secret references, networks, dependent services, and critical business flows.
2. **Define RPO/RTO:** how much data loss is acceptable and how fast recovery must finish, separating targets from measured outcomes.
3. **Create verifiable backups:** consistent database dumps, image artifacts/digests, compatible configs, manifests, checksums, off-host storage, and secret access.
4. **Restore onto an independent test project/host:** never overwrite source containers/volumes, and never run destructive commands against real data.
5. **Run business tests:** read pre-backup data, create new transactions, confirm state, test idempotency, negative inputs, dependencies, and logs; record PASS/FAIL along with measured RPO/RTO.

The hands-on lab uses a **Python HTTP API + PostgreSQL**. The API implements a minimal order flow: create an order with a request ID, confirm the order, and read back the confirmed order. We back up PostgreSQL with `pg_dump -Fc`, preserve image/config and secret references, create a separate recovery Compose project, load data with `pg_restore`, and test both **pre-backup orders** and **processing new orders**. Operations touching backup files and databases in this lesson **must run only in a disposable lab**; real systems require approvals, backup validation, and dedicated data procedures.

> **A drill PASSES only with proof of accurate business flows on the recovered environment.** “Restore command exited 0,” “container running,” or “port reachable” are necessary conditions, not sufficient ones.

## 1. What Does “Full Application Recovery” Include?

On a Docker host, Compose assembles resources yet **does not back them up automatically**. Build an inventory separating what to recreate from what data must be restored.

| Component | Stack Example | How to Include in Recovery Plan? | Commonly Overlooked |
| --- | --- | --- | --- |
| **Images** | API image, PostgreSQL image | Registry digests with retention, or verified image archives | Tags can be overwritten; old images can be pruned. |
| **Compose model** | `compose.yaml`, `-f` order, profiles, project name | Git release commit and rendered/redacted config | Newer override files may change ports/volumes/env. |
| **Runtime config** | Endpoints, ports, flags, start commands, healthchecks | Versioned config snapshot, non-secret env files | Shell env and `--env-file` have precedence rules. |
| **Secrets** | DB passwords, TLS keys, API tokens | Separate encrypted, access-controlled secret manager/backup | Losing secret read access prevents the API from authenticating. |
| **Database** | PostgreSQL schema and order records | `pg_dump`/`pg_restore`, or physical/PITR backups | Single-DB dumps omit roles, extensions, or other DBs. |
| **Volumes/bind mounts** | Uploads, media, business files | Consistent backup matching data type and lifecycle | `pg_dump` excludes media files outside the database. |
| **Network/ingress** | Backend network, host ports, DNS, TLS/proxy | Recreate from Compose + host/network runbooks | Restoring on a new host entails different firewalls, DNS, and routing. |
| **External dependencies** | Mail, queues, S3, payment APIs | Integration plan and independent checks | Side effects outside Docker do not roll back automatically. |
| **Observability** | Logs, metrics, alerts, dashboards | Retention/log shipping, restore observability config | New containers report healthy while business errors go unseen. |
| **Test evidence** | Order IDs, test results, checksums | Controlled manifests/timestamps/reports | Writing “restored” without assertions. |

“Full recovery” **does not mean copying the raw Docker data root off a failed host**. The Docker data root contains Engine-managed internals not all portable across runtime versions or hosts. Usually the safer path is **recreating containers/networks from exact images and configs**, then **restoring state** using the proper method for each database and volume.

### Recoverability Differs from Availability

An application can auto-restart on process crashes yet still lack a recovery path if the host dies or a volume is accidentally deleted. Conversely, having complete backups does not guarantee meeting recovery-time goals. You need both **recoverability** and **timed/tested procedures**.

~~~mermaid
flowchart LR
    S["Source Compose project<br/>API + PostgreSQL"]
    B["Backup set<br/>DB + image + config + secret refs"]
    O["Independent storage<br/>encrypted + access-controlled"]
    R["Restore environment<br/>separate project/host"]
    H["Infra checks<br/>Compose + health + SQL"]
    T["Business tests<br/>read + write + confirm + negative"]
    E["Report<br/>RPO/RTO + PASS/FAIL"]
    S --> B --> O --> R --> H --> T --> E
    S -.->|"Never overwrite source"| R
~~~

## 2. Define RPO, RTO, and Scope Before Starting the Lab

### RPO: How Much Data Loss Is Acceptable?

**Recovery Point Objective (RPO)** is the **target maximum data age** on recovery, such as a 15-minute RPO. It is neither a Docker command nor a guarantee that running a dump every 15 minutes always meets RPO. You must factor in consistent snapshot timing, upload/replication lag, potential backup failures, and loss of the host/storage itself.

For instance, if a backup runs at 10:00, an incident hits at 10:12, and only the 10:00 backup is restored: changes between 10:00 and 10:12 **are absent from the snapshot**, unless WAL/PITR or another sync mechanism exists. Data loss in this scenario is roughly 12 minutes; if RPO was 5 minutes, it failed.

### RTO: How Long Does Actual Service Recovery Take?

**Recovery Time Objective (RTO)** is the maximum acceptable duration to **restore business functionality** after an incident. During drills, record explicit milestones:

- `t0`: start of executing the recovery procedure per scenario.
- `t_infra`: when containers/networks/DB are ready.
- `t_business`: when **business flows have PASSED**, not merely when containers report healthy.

\[
T_{\mathrm{restore,observed}} =
t_{\mathrm{business}} - t_0
\]

Measuring only from `pg_restore` start to finish omits time spent fetching artifacts, provisioning secrets, standing up environments, running migrations/verification, and executing tests.

### Target Confirmation Matrix

| Condition | Illustrative Lab Value | How Proven |
| --- | --- | --- |
| Source scope | One Compose project API + PostgreSQL | Inventory and Compose model. |
| Max data loss | Only data after lab snapshot may be unrecovered | Pre-/post-backup sentinel records. |
| Target RTO | Chosen upfront per host capability, e.g., 15 minutes | Record measured `t0`/`t_business`. |
| Verification unit | Create/confirm/read orders | HTTP + corresponding SQL queries. |
| Isolation | Project `recovery-drill`, separate host port, separate volume | `docker compose -p ... ps`/`docker volume ls`. |
| Impact on source | Never stop or overwrite source volumes during drill | Verify project/volume IDs before and after. |
| Lab boundary | One DB, no upload files outside DB | Explicitly note extensions needed for real systems. |

**Example RPO/RTO values are not operational commitments.** Targets must be approved by business owners based on data criticality and real resources. Drills should record missed targets honestly rather than inflating targets post-measurement.

## 3. A Good Backup Set Must Be Created and Verified as One Unit

Do not keep only `appdb.dump` and hope another environment guesses which image and secrets belong with it. Maintain a **backup manifest** describing:

~~~yaml
backup_set: drill-2026-11-30-001
application_release: local/recovery-api:1.0
compose_revision: REPLACE_WITH_ACTUAL_COMMIT
compose_project_source: recovery-source
postgres_major: "16"
database: appdb
logical_dump: appdb.dump
schema_version_expected: "1"
snapshot_time_utc: REPLACE_WITH_ACTUAL_UTC
consistency: one_database_pg_dump_snapshot
other_persistent_volumes: none_in_this_lab
secret_refs:
  - db-password-in-approved-secret-store
checksums:
  appdb.dump: REPLACE_WITH_ACTUAL_SHA256
restore_verified: false
~~~

This is a **manifest template**, not a pre-generated file. Never use placeholders as evidence. In real environments, store release commit, image digest, checksums, size, successful completion timestamp, tool versions, and authorized storage locations.

### Checks Before Declaring a Backup Successful

1. `pg_dump`/backup tool exits 0; output is non-empty.
2. Artifact has reasonable size and readable structure (e.g., `pg_restore --list` for custom dumps).
3. Checksums/hashes and tampering detection exist after transfer to storage.
4. Backup is **copied outside the source host's failure domain**; same-disk copies fail when the disk dies.
5. Secrets, configs, and images are **retrievable** in the recovery environment—not trapped solely in the source host's RAM or disk.
6. Access controls, encryption, and retention are verified; never put passwords or personal-data backups into Git or CI logs.
7. Most importantly: **restored onto a clean target** and passed data/business tests.

**Checksums do not replace digital signatures and access controls.** An attacker who can modify both the backup and the hash file can forge a new hash. Sensitive backups require integrity/authenticity and encryption per policy.

## 4. Differences Between Logical, Physical, and Volume Snapshot Backups

### `pg_dump`/`pg_restore`

The lab uses `pg_dump -Fc` to produce a **custom-format logical dump** of **one PostgreSQL database**, then `pg_restore` loads schemas and data. Benefits include relative portability, TOC inspection, and restoring into a fresh DB across compatible versions.

Limitations:

- Does not automatically back up all cluster databases, global roles/tablespaces, replication slots, WAL history, or external secrets.
- Does not automatically stay consistent with uploads, queues, S3 objects, or files on other volumes.
- Not PITR: a dump reflects one database consistency point, not point-in-time recovery afterward.
- Dump/restore times scale with data size; large databases may breach RTO.
- `pg_restore` can still fail due to extensions, privileges, versions, encodings, owners, or schema conflicts.

### Physical PostgreSQL Backups and WAL/PITR

Systems with tight RPO and large DBs often require `pg_basebackup` or physical backup tools with WAL archiving and Point-in-Time Recovery. This is a **dedicated PostgreSQL workflow** demanding backup chain configuration, cluster version matching, WAL retention, and real recovery tests. Never substitute tarring a running PostgreSQL volume.

### Raw Named Volume Copies

A command like:

~~~bash
# Do not use as a hot backup for an actively writing PostgreSQL:
docker run --rm -v some_db_volume:/data:ro alpine \
  tar -C /data -czf /tmp/pgdata.tar.gz .
~~~

**is insufficient to guarantee PostgreSQL consistency** while the database is active. Copying PGDATA files uncoordinated with WAL, checkpoints, and snapshot consistency can yield an unrestorable backup. Choose the right mechanism per data type: logical dumps, standard physical backups, or application-coordinated filesystem snapshots.

For **volumes holding media/uploads**, `tar`/snapshots may fit better when paired with quiescing or point-in-time consistency, though you must handle in-flight uploads, DB metadata, and cross-volume consistency. This lab has no upload volume, so **never pretend** `pg_dump` covers that data category.

## 5. Lab: Structure and Isolating Source from Restore

Project directory layout on your development machine:

~~~text
compose-recovery-lab/
├── compose.yaml
├── .env
├── restore.env
├── api/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
├── db/
│   └── init/
│       └── 001-schema.sql
├── secrets/
│   └── db_password.txt
└── backups/
    ├── appdb.dump              # generated during practice
    └── SHA256SUMS              # generated during practice
~~~

Commands follow **POSIX shell** on Linux/macOS/WSL. Docker Compose runs on Windows too, though PowerShell binary redirection and shell syntax differ; this lesson provides `docker cp` steps to avoid unsafe binary dump redirection. Do not run commands as administrator unnecessarily.

**Two environments on the same host are separated by project name and host port:**

| Component | Source | Restore Drill |
| --- | --- | --- |
| Compose project | `recovery-source` | `recovery-drill` |
| API host port | `127.0.0.1:18081` | `127.0.0.1:18082` |
| API image | `local/recovery-api:1.0` | **Exact same image version** |
| PostgreSQL image | `postgres:16-alpine` | Compatible major version |
| DB named volume | `recovery-source_db_data` | `recovery-drill_db_data` |
| Network | `recovery-source_backend` | `recovery-drill_backend` |
| Secret | Dedicated lab source file provisioned intentionally | Drill shares credential **solely because it is a lab** |
| Business tests | Create/confirm pre-backup order | Read old order and create/confirm new order |

For production drills, recover into an **isolated test host/VM/cluster** with anonymized or tightly controlled data. Two differently named projects on one Docker Engine give **technical separation sufficient for this lesson**, not an absolute security boundary: they still share the host, disk, daemon, and potentially source/secret files. Always follow organizational security and data-governance policies.

### 5.1. `.env` and `restore.env`

`.env` for source:

~~~dotenv
API_HOST_PORT=18081
~~~

`restore.env` for the drill target:

~~~dotenv
API_HOST_PORT=18082
~~~

Running `docker compose -p recovery-drill --env-file restore.env ...` makes Compose use that file to **interpolate** the port in YAML. Source runs with `-p recovery-source` and default `.env`. Neither file contains passwords.

**Watch out for shell environment variables:** if your terminal already exported `API_HOST_PORT=18081`, it can override `restore.env` and make both projects fight over the port. Before starting the drill, inspect `docker compose ... config` and clear or override conflicting shell variables safely.

### 5.2. API Dockerfile and Dependencies

`api/requirements.txt`:

~~~text
psycopg[binary]==3.2.3
~~~

`api/Dockerfile`:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
~~~

The Dockerfile reads `requirements.txt` directly so dependencies have a **single source of truth** in the lab. If library versions change, rebuild with a new tag/digest, test, and record the artifact in the release manifest; never ad-hoc rebuild a “close enough” image during recovery.

`EXPOSE 8000` is image metadata only; host ports publish only when Compose declares `ports`. This image/tag setup is an **educational example**, not supply-chain assurance: production should pin base image digests and enforce dependency/vulnerability scanning.

### 5.3. SQL Schema Created Once on Fresh PGDATA

`db/init/001-schema.sql`:

~~~sql
CREATE TABLE IF NOT EXISTS app_meta (
    key text PRIMARY KEY,
    value text NOT NULL
);

INSERT INTO app_meta (key, value)
VALUES ('schema_version', '1')
ON CONFLICT (key) DO NOTHING;

CREATE TABLE IF NOT EXISTS orders (
    id bigint GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    request_id text NOT NULL UNIQUE,
    amount_cents bigint NOT NULL CHECK (amount_cents > 0),
    status text NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'confirmed')),
    created_at timestamptz NOT NULL DEFAULT now(),
    confirmed_at timestamptz
);
~~~

This is a small drill schema, not a full e-commerce schema. Key constraints:

- Unique `request_id` to test **idempotency**, preventing duplicate orders on client retries.
- `amount_cents > 0` to verify negative amounts are rejected.
- `status` restricted to `pending` or `confirmed`, and repeated confirmation keeps the original confirmation timestamp.
- `app_meta.schema_version` verifies the restored environment holds the expected schema version.

**Official PostgreSQL image behavior:** scripts under `/docker-entrypoint-initdb.d` run only when PostgreSQL's data directory is **uninitialized**. Once source or restore has PGDATA, editing `001-schema.sql` **does not run a migration**. The lab keeps schemas compatible and intentionally passes `pg_restore --clean --if-exists` on the **isolated restore target**, never on the source database.

## 6. Python API: Verifiable Business Flows

The API reads the password from the Compose secret file, connects to PostgreSQL via `psycopg`, and exposes these endpoints:

| HTTP | Endpoint | Business Verification |
| --- | --- | --- |
| `GET` | `/health` | Runs SQL reading `schema_version`, not just TCP open. |
| `GET` | `/version` | Release and schema version. |
| `POST` | `/orders` | Creates an order by `request_id`; identical retries do not create a second order. |
| `GET` | `/orders/by-ref/<request_id>` | Reads back exact order, amount, and status. |
| `POST` | `/orders/by-ref/<request_id>/confirm` | Confirms order; repeated calls preserve confirmed state. |

`api/app.py`:

~~~python
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, unquote

import psycopg
from psycopg.rows import dict_row


DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))
DB_NAME = os.environ.get("DB_NAME", "appdb")
DB_USER = os.environ.get("DB_USER", "app")
PASSWORD_FILE = os.environ.get(
    "DB_PASSWORD_FILE", "/run/secrets/db_password"
)
APP_RELEASE = os.environ.get("APP_RELEASE", "unknown")
REF_RE = re.compile(r"[A-Za-z0-9_-]{1,64}")


def connect_db():
    with open(PASSWORD_FILE, "r", encoding="utf-8") as stream:
        password = stream.read().strip()
    return psycopg.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=password,
        connect_timeout=3,
        row_factory=dict_row,
    )


def schema_version():
    with connect_db() as conn:
        row = conn.execute(
            "SELECT value FROM app_meta WHERE key = %s",
            ("schema_version",),
        ).fetchone()
    if row is None:
        raise RuntimeError("schema_version missing")
    return row["value"]


def order_public(row):
    return {
        "request_id": row["request_id"],
        "amount_cents": row["amount_cents"],
        "status": row["status"],
        "confirmed": row["confirmed_at"] is not None,
    }


def validate_ref(value):
    return bool(REF_RE.fullmatch(value))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Avoid logging queries/headers/bodies or printing secrets.
        pass

    def respond(self, code, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def body_json(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("invalid content length") from exc
        if not 0 < length <= 4096:
            raise ValueError("body must be 1..4096 bytes")
        try:
            payload = json.loads(self.rfile.read(length))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("invalid JSON") from exc
        if not isinstance(payload, dict):
            raise ValueError("expected JSON object")
        return payload

    def do_GET(self):
        path = urlsplit(self.path).path
        try:
            if path == "/health":
                version = schema_version()
                self.respond(200, {
                    "status": "ok",
                    "schema_version": version,
                })
                return

            if path == "/version":
                self.respond(200, {
                    "release": APP_RELEASE,
                    "schema_version": schema_version(),
                })
                return

            prefix = "/orders/by-ref/"
            if path.startswith(prefix):
                ref = unquote(path[len(prefix):])
                if not validate_ref(ref):
                    self.respond(400, {"error": "invalid_request_id"})
                    return
                with connect_db() as conn:
                    row = conn.execute(
                        "SELECT request_id, amount_cents, status, "
                        "confirmed_at FROM orders WHERE request_id = %s",
                        (ref,),
                    ).fetchone()
                if row is None:
                    self.respond(404, {"error": "order_not_found"})
                else:
                    self.respond(200, order_public(row))
                return

            self.respond(404, {"error": "route_not_found"})
        except (psycopg.Error, OSError, RuntimeError):
            self.respond(503, {"error": "database_unavailable"})

    def do_POST(self):
        path = urlsplit(self.path).path
        try:
            if path == "/orders":
                body = self.body_json()
                ref = body.get("request_id")
                amount = body.get("amount_cents")
                if not isinstance(ref, str) or not validate_ref(ref):
                    raise ValueError("invalid request_id")
                if (
                    not isinstance(amount, int)
                    or isinstance(amount, bool)
                    or amount <= 0
                ):
                    raise ValueError("amount_cents must be positive integer")

                with connect_db() as conn:
                    existing = conn.execute(
                        "SELECT request_id, amount_cents, status, "
                        "confirmed_at FROM orders WHERE request_id = %s",
                        (ref,),
                    ).fetchone()
                    created = existing is None
                    if created:
                        conn.execute(
                            "INSERT INTO orders(request_id, amount_cents) "
                            "VALUES (%s, %s) ON CONFLICT DO NOTHING",
                            (ref, amount),
                        )
                    row = conn.execute(
                        "SELECT request_id, amount_cents, status, "
                        "confirmed_at FROM orders WHERE request_id = %s",
                        (ref,),
                    ).fetchone()
                    if row["amount_cents"] != amount:
                        self.respond(
                            409, {"error": "request_id_amount_conflict"}
                        )
                        return
                self.respond(201 if created else 200, order_public(row))
                return

            prefix = "/orders/by-ref/"
            suffix = "/confirm"
            if path.startswith(prefix) and path.endswith(suffix):
                ref = unquote(path[len(prefix):-len(suffix)])
                if not validate_ref(ref):
                    raise ValueError("invalid request_id")
                with connect_db() as conn:
                    row = conn.execute(
                        "UPDATE orders SET status = 'confirmed', "
                        "confirmed_at = COALESCE(confirmed_at, now()) "
                        "WHERE request_id = %s RETURNING "
                        "request_id, amount_cents, status, confirmed_at",
                        (ref,),
                    ).fetchone()
                if row is None:
                    self.respond(404, {"error": "order_not_found"})
                else:
                    self.respond(200, order_public(row))
                return

            self.respond(404, {"error": "route_not_found"})
        except ValueError as exc:
            self.respond(400, {"error": str(exc)})
        except (psycopg.Error, OSError, RuntimeError):
            self.respond(503, {"error": "database_unavailable"})


if __name__ == "__main__":
    print("API release=" + APP_RELEASE + " ready on port 8000",
          flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

### What Makes This Test Valuable?

- Clients send `request_id` instead of relying on auto-increment IDs that may differ across environments; after restore, locate the order by business reference.
- `POST /orders` with matching `request_id`/amount creates no duplicate row; matching reference with a different amount returns HTTP 409.
- `POST .../confirm` is idempotent without overwriting `confirmed_at`, thanks to `COALESCE`.
- `/health` runs an SQL query against `app_meta`, stronger than a TCP port check—yet **still does not replace create-and-confirm order tests**.
- Responses return selected fields without exposing passwords or raw SQL errors to clients.

**Academic limitations:** This sample API lacks user authentication, TLS, CSRF controls, authorization, production transaction/retry policies, and malicious-traffic protection. Bind only to host loopback in the lab. PostgreSQL uses high-privilege role `app` because official image `POSTGRES_USER` creates the lab's admin role; **production must separate DB owner/admin from a least-privilege app role** and manage secrets independently.

## 7. Complete Compose YAML and Healthchecks

`compose.yaml`:

~~~yaml
name: recovery-source

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "app"
      POSTGRES_DB: "appdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
      - ./db/init/001-schema.sql:/docker-entrypoint-initdb.d/001-schema.sql:ro
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    stop_grace_period: 20s

  api:
    image: local/recovery-api:1.0
    build:
      context: ./api
    init: true
    user: "10001:10001"
    environment:
      APP_RELEASE: "1.0"
      DB_HOST: "db"
      DB_NAME: "appdb"
      DB_USER: "app"
      DB_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    ports:
      - "127.0.0.1:${API_HOST_PORT:-18081}:8000"
    networks:
      - backend
    depends_on:
      db:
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
      start_period: 5s
    stop_grace_period: 15s

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Points to control:**

- `name: recovery-source` is the default project. Passing `-p recovery-drill` gives Compose a different project name, creating **distinct containers, networks, and named volumes**. Do not edit top-level `name` to “look like a restore” while forgetting to inspect runtime state.
- `ports` belongs only to `api`, bound to `127.0.0.1`; `db` does not publish port 5432 to the host.
- `db_data` stores PostgreSQL data. Mounting `001-schema.sql` read-only handles only initial PGDATA creation; **it is not a dump restore tool**.
- `api` and `db` share `backend`; API connects to Docker DNS `db`, not `localhost:5432`.
- `depends_on.service_healthy` orders startup per Compose CLI behavior, without fixing broken DB schemas.
- Secret `db_password` is granted to both API and DB because this example shares credentials for SQL; production requires a separate least-privilege role.
- `api` `healthcheck` probes `app_meta` via SQL. A good healthcheck pair **does not prove** complete backup/restore or that the `POST`→`confirm` flow works.

### Why Not Bind-Mount PGDATA to Host for Manual Copying?

Named volumes reduce dependency on a specific host path, yet **do not back up data automatically**. Back up using PostgreSQL tools. Never run `docker cp` on `/var/lib/postgresql/data` from a running DB as a consistent logical backup.

## 8. Start the Source System and Seed Business Data

### 8.1. Preflight Before Touching Resources

Inside `compose-recovery-lab`:

~~~bash
test -f compose.yaml
test -f api/Dockerfile
test -f api/app.py
test -f db/init/001-schema.sql
test -s secrets/db_password.txt
test -f .env
test -f restore.env
docker compose version
docker compose -p recovery-source config -q
docker compose -p recovery-drill --env-file restore.env config -q
~~~

In an interactive shell, `test` returns an error code without **halting subsequent lines**. In scripts/CI, use fail-fast checks explicitly. Never run `cat secrets/db_password.txt` to print passwords to terminals or logs. On PowerShell, `Test-Path` and `Get-Item` are more appropriate than POSIX `test`.

Inspect both rendered configs:

~~~bash
docker compose -p recovery-source config
docker compose -p recovery-drill --env-file restore.env config
~~~

Before proceeding, confirm **source host port is 18081 and restore host port is 18082**, project names differ, and both projects will get separate volumes. If shell environment overrides the port, fix it **before `up`** so the two services do not contend on ports.

### 8.2. Build the Image and Start Source

~~~bash
docker compose -p recovery-source build api
docker compose -p recovery-source up -d --wait db api
docker compose -p recovery-source ps -a
docker compose -p recovery-source logs --tail=50 db
docker compose -p recovery-source logs --tail=50 api
~~~

`--wait` is available in supporting Docker Compose CLIs; on older CLIs, run `up -d db api` and inspect `ps`/`logs` and `/health` separately. If the image fails to build/pull or secrets/mounts fail, fix those before attempting backups.

Call:

~~~bash
curl -fsS http://127.0.0.1:18081/health
curl -fsS http://127.0.0.1:18081/version
~~~

Expect `/version` to return the equivalent of:

~~~json
{"release": "1.0", "schema_version": "1"}
~~~

### 8.3. Create and Confirm a Pre-Backup Order

~~~bash
curl -i -X POST http://127.0.0.1:18081/orders \
  -H "Content-Type: application/json" \
  -d '{"request_id":"drill-before-001","amount_cents":12900}'

curl -i -X POST \
  http://127.0.0.1:18081/orders/by-ref/drill-before-001/confirm

curl -fsS \
  http://127.0.0.1:18081/orders/by-ref/drill-before-001
~~~

After confirmation, the response should show:

~~~json
{
  "request_id": "drill-before-001",
  "amount_cents": 12900,
  "status": "confirmed",
  "confirmed": true
}
~~~

This is the **pre-backup business sentinel**: an object with a stable ID and fields that must remain intact upon recovery. Record the result in your drill report. In production, sentinels must be safe (approved test tenants/permissions, controlled cleanup); **never fabricate fake orders in real customer accounts**.

### 8.4. Verify Data Directly in PostgreSQL

~~~bash
docker compose -p recovery-source exec -T db \
  psql -U app -d appdb -c \
  "SELECT request_id, amount_cents, status FROM orders ORDER BY id;"
~~~

If the API returns valid data while backend SQL lacks the row, investigate wrong project/DB connections, caching, or app behavior. A properly recovered app has **the same business truth** in both the API and the underlying store.

## 9. Controlled Logical Database Backup

In the lab, we use PostgreSQL `pg_dump -Fc` (custom format) so `pg_restore` can list/restore schemas and data using PostgreSQL's native archive format.

### 9.1. Create the Directory and Dump Inside the DB Container

POSIX shell:

~~~bash
mkdir -p backups

docker compose -p recovery-source exec -T db \
  pg_dump -U app -d appdb -Fc -f /tmp/appdb.dump
~~~

`-T` disables pseudo-TTY; in this example the dump writes to a binary file **inside the DB container**, avoiding host shell redirection. This is easy to follow in a small lab, **not recommended for large production DBs**: temp files in the writable layer can exhaust disk. Production should stream directly to off-host storage and handle checkpoints, retention, and failures properly.

If `pg_dump` exits non-zero, **do not** treat any leftover temp file as a valid backup. Stop and investigate permissions, disk capacity, and DB state.

### 9.2. Inspect Dump Structure Before Copying

~~~bash
docker compose -p recovery-source exec -T db \
  pg_restore --list /tmp/appdb.dump
~~~

Expect entries for `orders` and `app_meta` tables, keys/constraints, and table data. Listing objects **does not replace an actual test restore**, though it catches obviously empty or corrupted files.

### 9.3. Copy the Binary File to Host via `docker cp`

POSIX:

~~~bash
SOURCE_DB_ID="$(docker compose -p recovery-source ps -q db)"
docker cp "${SOURCE_DB_ID}:/tmp/appdb.dump" ./backups/appdb.dump
docker compose -p recovery-source exec -T db rm -f /tmp/appdb.dump
~~~

With PowerShell:

~~~powershell
$sourceDbId = docker compose -p recovery-source ps -q db
docker cp "${sourceDbId}:/tmp/appdb.dump" .\backups\appdb.dump
docker compose -p recovery-source exec -T db rm -f /tmp/appdb.dump
~~~

This preserves the **exact byte stream of the dump file**. On PowerShell 5.1, never assume `docker compose exec -T db pg_dump -Fc > file.dump` is binary-safe; shell redirection can alter output. `docker cp` is far safer for custom binary dumps in the lab.

**Delete the temp file inside the DB container only after `docker cp` succeeds and the host file is verified.** In interactive shells, subsequent lines still run if an earlier command fails; never copy-and-delete without checking exit codes in automation.

### 9.4. Checksums and Off-Host Copies

POSIX Linux:

~~~bash
test -s ./backups/appdb.dump
sha256sum ./backups/appdb.dump > ./backups/SHA256SUMS
sha256sum -c ./backups/SHA256SUMS
~~~

On macOS without `sha256sum`, use `shasum -a 256` with matching verification steps. PowerShell:

~~~powershell
(Get-Item .\backups\appdb.dump).Length
Get-FileHash .\backups\appdb.dump -Algorithm SHA256
~~~

A checksum detects file modification between creation and use; it **does not guarantee** the file contains complete schemas or records. Store the dump, hash, manifest, release image/config, and secret retrieval instructions in an **off-host vault** with encryption, ACLs, and retention. If the source host dies completely, backups stored only in `./backups` on the same disk die with it.

### 9.5. Preserve Image Artifacts and Release Configs

Locally built API images can be kept in a registry (**immutable digests** preferred) or exported as archives for offline labs:

~~~bash
docker image inspect local/recovery-api:1.0 --format '{{.Id}}'
docker image save --output ./backups/recovery-api-1.0.tar \
  local/recovery-api:1.0
~~~

`docker image save` creates an image archive; it **does not** include DB data, Compose files, app source, host secrets, or reverse proxy configs. Tar archives can be large; check disk space beforehand and keep copies off-host. To load on an authorized recovery Engine:

~~~bash
docker image load --input ./backups/recovery-api-1.0.tar
~~~

In a single-host lab the image already exists locally, so **you do not need to reload it just to create the second project**. To rehearse **real host-loss recovery**, use a separate host/VM and verify registry digests/archives rather than relying on local image cache.

Compose configs and `db/init/001-schema.sql` belong in Git release artifacts or checksummed snapshots. `secrets/db_password.txt` must be recovered via an authorized secret channel, **never** bundled plaintext into public archives.

## 10. Create an RPO Marker: Generate Data After the Backup Point

After `backups/appdb.dump` succeeds and the snapshot timestamp is recorded, create **another order on source only** to distinguish pre- and post-backup data:

~~~bash
curl -i -X POST http://127.0.0.1:18081/orders \
  -H "Content-Type: application/json" \
  -d '{"request_id":"drill-after-backup-001","amount_cents":5400}'

curl -fsS \
  http://127.0.0.1:18081/orders/by-ref/drill-after-backup-001
~~~

Expect source to return a record with amount `5400` and `status=pending`. Because this record **is absent from the previously completed `appdb.dump`**, restoring `appdb.dump` alone should show:

- `drill-before-001`: **present**, `confirmed`, amount `12900`.
- `drill-after-backup-001`: **absent** in the recovery environment; API returns 404.
- Source project still holds both records in its original DB.

This concretely illustrates the **RPO boundary**. `drill-after-backup-001` being absent on restore does not mean recovery failed; it shows the logical snapshot excludes changes after backup time. Real drills must state whether **this simulated data loss is acceptable to the business**.

**Never intentionally create post-backup transactions on production just to measure data loss.** Practice this only in a disposable lab. To assess production RPO, use metadata/LSNs/timestamps and controlled test environments rather than risking real transactions.

## 11. Prepare a Separate Recovery Environment

### 11.1. Confirm This Is Truly a Fresh Target

Before running any restore command capable of dropping DB objects, inspect projects and volumes:

~~~bash
docker compose -p recovery-source ps -a
docker compose -p recovery-drill --env-file restore.env ps -a

docker volume ls --filter "label=com.docker.compose.project=recovery-source"
docker volume ls --filter "label=com.docker.compose.project=recovery-drill"
~~~

If `recovery-drill` was used previously and contains data to keep, **do not overwrite**. Pick a new project name per lab procedure, e.g., `recovery-drill-002`, and pass **that exact new name in all subsequent commands**. Never blindly run `down --volumes` on an uninspected project.

### 11.2. Verify Recovery Prerequisites Are Ready

Minimum checklist:

- `backups/appdb.dump` exists, is non-empty, matches checksum, and `pg_restore --list` reads cleanly.
- Image `local/recovery-api:1.0` is inspectable on the recovery Engine; on another host, pull by exact digest or `docker image load` from a verified archive.
- Compatible PostgreSQL image (lab uses matching `postgres:16-alpine`); real extensions, roles, and tablespaces must be prepared separately.
- `compose.yaml`, `restore.env`, and schema init files match the release; CLI renders host port **18082** instead of 18081.
- `secrets/db_password.txt` is provisioned via a secure channel with proper permissions; **never** print plaintext.
- Target publishes no DB port to the host and sends no real emails, payments, or external side-effect calls.
- Tester recorded the RTO start time and has acceptance criteria based on business assertions.

Record start time (POSIX):

~~~bash
RESTORE_START_UTC="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
RESTORE_START_EPOCH="$(date +%s)"
printf 'restore started at %s\n' "$RESTORE_START_UTC"
~~~

In real RTO measurement, start the clock **at the defined incident/recovery trigger**, never skipping time to retrieve credentials, backups, or images. The snippet above measures only the **lab execution portion** once artifacts are already local.

### 11.3. Render Compose for Restore and Compare with Source

~~~bash
docker compose -p recovery-drill --env-file restore.env config -q
docker compose -p recovery-drill --env-file restore.env config
~~~

Check:

| Property | Expected on Restore |
| --- | --- |
| Project | `recovery-drill`, different from `recovery-source`. |
| API host port | `127.0.0.1:18082` → container port 8000. |
| API image | `local/recovery-api:1.0`, same version as source. |
| Database | `postgres:16-alpine` and DB `appdb`. |
| Network | `backend` scoped to the **new project**. |
| Named volume | `db_data` created under the **new project**, never pointing to source. |
| Secret | File-backed `db_password` granted to API and DB. |
| API healthcheck | SQL check against restored DB schema. |

If you see source's named volume or source's host port in the recovery config, **stop and fix before running**. `config -q` only proves syntax validity; it does not prevent accidentally targeting a global/external volume.

## 12. Start New PostgreSQL and Restore the Custom Dump

### 12.1. Start Only the Target Database First

~~~bash
docker compose -p recovery-drill --env-file restore.env \
  up -d --wait db

docker compose -p recovery-drill --env-file restore.env ps -a
docker compose -p recovery-drill --env-file restore.env \
  logs --tail=60 db
~~~

Keep the API stopped so no requests write during restore. The new DB creates fresh PGDATA, and the official PostgreSQL image runs `001-schema.sql` on initial DB creation. In the lab this is intentional; `pg_restore --clean --if-exists` replaces the dumped schema objects.

For large systems, design a **clean-target restore procedure** matching the dump type, roles/schemas, and migration tool. Never blindly run `--clean` against a database holding data to keep.

### 12.2. Verify Project and DB Identity Before Destructive Commands

~~~bash
docker compose -p recovery-drill --env-file restore.env \
  exec -T db psql -U app -d appdb -c "SELECT current_database(), current_user;"

docker volume ls \
  --filter "label=com.docker.compose.project=recovery-drill"
~~~

Do not skip this step. Accidentally passing `-p recovery-source` to the next restore command causes `--clean` to drop schemas/records on the live source. Production needs **guardrails/approvals** verifying target identity, host/project/DB allowlists, and backups before any write action.

### 12.3. Copy the Dump into the Target Database Container

POSIX shell:

~~~bash
RESTORE_DB_ID="$(
  docker compose -p recovery-drill --env-file restore.env ps -q db
)"
docker cp ./backups/appdb.dump "${RESTORE_DB_ID}:/tmp/appdb.dump"
~~~

PowerShell:

~~~powershell
$restoreDbId = docker compose -p recovery-drill --env-file restore.env ps -q db
docker cp .\backups\appdb.dump "${restoreDbId}:/tmp/appdb.dump"
~~~

**Never** pass the source container ID. You need the ID from **the recovery project**. Before running `pg_restore`, confirm the target file is readable:

~~~bash
docker compose -p recovery-drill --env-file restore.env \
  exec -T db pg_restore --list /tmp/appdb.dump
~~~

If missing or listing fails, stop and investigate checksums, copy, permissions, and disk space. Never proceed with an unverified dump.

### 12.4. Restore Schema and Data into the Exact Target Database

Use only on the lab's dedicated restore DB:

~~~bash
docker compose -p recovery-drill --env-file restore.env \
  exec -T db pg_restore \
    -U app \
    -d appdb \
    --clean \
    --if-exists \
    --no-owner \
    --no-privileges \
    --exit-on-error \
    /tmp/appdb.dump
~~~

Flags explained:

- `-d appdb` targets the **recovery container's DB** created by the PostgreSQL image.
- `--clean --if-exists` drops objects present in the archive before recreating them; this is **destructive on target** and must never touch source DB.
- `--no-owner --no-privileges` fits a single-admin-role `app` lab, avoiding source owner/grant mismatches. **Production must never skip SQL privileges blindly**: restore roles/grants per security design.
- `--exit-on-error` surfaces SQL/restore failures immediately instead of ignoring warnings and falsely reporting success.
- Custom dump archives carry schemas, table data, sequences, and constraints; verify PostgreSQL version/tool compatibility.

**Omit `--create`** because `appdb` was already created by the lab entrypoint. Workflows using `pg_restore --create` require selecting a maintenance DB/role and a different DB lifecycle; do not mix both patterns.

### 12.5. Verify via SQL Before Starting the API

~~~bash
docker compose -p recovery-drill --env-file restore.env \
  exec -T db psql -U app -d appdb -c \
  "SELECT key, value FROM app_meta ORDER BY key;"

docker compose -p recovery-drill --env-file restore.env \
  exec -T db psql -U app -d appdb -c \
  "SELECT request_id, amount_cents, status FROM orders ORDER BY id;"

docker compose -p recovery-drill --env-file restore.env \
  exec -T db psql -U app -d appdb -c \
  "SELECT count(*) AS restored_orders FROM orders;"
~~~

Expected:

- `app_meta` has `schema_version=1`.
- `drill-before-001` exists with amount `12900` and `status=confirmed`.
- `drill-after-backup-001` is **absent** since the dump ran before that request.
- No SQL/schema/ownership errors masked by an unchecked `psql` exit code.

Remove the temp file once restore is verified:

~~~bash
docker compose -p recovery-drill --env-file restore.env \
  exec -T db rm -f /tmp/appdb.dump
~~~

Delete only the **temp file inside the restore container**—**never** delete `./backups/appdb.dump` needed for verification. Retain artifacts per policy rather than relying solely on the copy pushed into the container.

### 12.6. Watch Out for SQL and Data Spanning Multiple Systems

A `pg_dump -Fc` of `appdb` captures a consistent snapshot of that database, not automatically message brokers, object storage, uploads, or other DBs. If an order references an invoice PDF in object storage that was not backed up at the same business point, a passing SQL restore still leaves missing attachments.

Production needs a **cross-store consistency procedure**: pause/quiesce writers, transactional outbox, coordinated snapshots, PITR, or architectural reconciliation. The lab uses a single DB state so learners can focus on business-flow verification.

## 13. Start the Full Recovered Application

First confirm the exact API image version is available:

~~~bash
docker image inspect local/recovery-api:1.0 --format '{{.Id}}'
~~~

On a separate recovery host, pull by recorded digest or `docker image load` from a verified archive. In the lab, pass **`--no-build`** so Compose does not accidentally build a modified API image from current source:

~~~bash
docker compose -p recovery-drill --env-file restore.env \
  up -d --no-build --wait api

docker compose -p recovery-drill --env-file restore.env ps -a
docker compose -p recovery-drill --env-file restore.env \
  logs --tail=60 api
~~~

`--no-build` is not signature/digest verification; it simply skips automatic Compose building in this command. **Verifying image ID/digest against the release record** remains essential. If the image is missing, never edit source and build a “similar version” just to pass tests; restore the exact artifact.

### Verify the Exact Image Running in the Container

Get the API container ID and inspect it:

~~~bash
RESTORE_API_ID="$(
  docker compose -p recovery-drill --env-file restore.env ps -q api
)"
docker container inspect --format '{{.Image}}' "$RESTORE_API_ID"
~~~

Compare against the image ID saved from source / the release record. Use `docker compose config` to verify networks, mounts, ports, and env, but **never paste full `docker inspect` output** into tickets: `Config.Env`, mounts, and secret paths can be sensitive.

### Check Health and Version Over Target Host Port

~~~bash
curl -fsS http://127.0.0.1:18082/health
curl -fsS http://127.0.0.1:18082/version
~~~

Expect `/health` to return `{"status":"ok","schema_version":"1"}` and `/version` to return release `1.0` / schema version `1`.

**This covers only the infrastructure and database layer.** Next, prove the API can **read old orders accurately, process new orders, confirm state, and reject duplicate/invalid requests**. Never stop the drill at `up --wait`.

## 14. Verify Business Flows Across Both HTTP and SQL

### 14.1. Read Back the Pre-Backup Confirmed Order

~~~bash
curl -i \
  http://127.0.0.1:18082/orders/by-ref/drill-before-001
~~~

Expect HTTP 200 and equivalent payload:

~~~json
{
  "request_id": "drill-before-001",
  "amount_cents": 12900,
  "status": "confirmed",
  "confirmed": true
}
~~~

This is a **data-preservation assertion**, not just a table-existence check. A wrong amount or unconfirmed status must be marked **FAIL** even if the API reports healthy.

### 14.2. Verify the Post-Backup RPO Boundary

~~~bash
curl -i \
  http://127.0.0.1:18082/orders/by-ref/drill-after-backup-001
~~~

Expect HTTP **404** because this record was created **after** the dump. Here 404 is **expected under the lab's snapshot boundary**, not a reason to “celebrate lost data” in production. If business RPO forbids losing that record, your current backup/PITR design **fails**.

### 14.3. Create and Confirm a New Transaction on the Recovered App

~~~bash
curl -i -X POST http://127.0.0.1:18082/orders \
  -H "Content-Type: application/json" \
  -d '{"request_id":"drill-after-restore-001","amount_cents":32100}'

curl -i -X POST \
  http://127.0.0.1:18082/orders/by-ref/drill-after-restore-001/confirm

curl -fsS \
  http://127.0.0.1:18082/orders/by-ref/drill-after-restore-001
~~~

Expect the new order with amount `32100` and `confirmed=true`. This tests at least **ingress → API → secret/DB connection → SQL write → SQL read → HTTP response**. That is what separates full stack recovery from merely loading a dump.

### 14.4. Test Idempotent Retries and Invalid Inputs

Retry the exact same `request_id` and amount:

~~~bash
curl -i -X POST http://127.0.0.1:18082/orders \
  -H "Content-Type: application/json" \
  -d '{"request_id":"drill-after-restore-001","amount_cents":32100}'
~~~

Expect HTTP 200 (existing record) with no duplicate order created.

Test the same `request_id` with a conflicting amount:

~~~bash
curl -i -X POST http://127.0.0.1:18082/orders \
  -H "Content-Type: application/json" \
  -d '{"request_id":"drill-after-restore-001","amount_cents":99999}'
~~~

Expect HTTP **409**, leaving the existing order's amount untouched.

Test an invalid negative amount:

~~~bash
curl -i -X POST http://127.0.0.1:18082/orders \
  -H "Content-Type: application/json" \
  -d '{"request_id":"drill-invalid-001","amount_cents":-7}'
~~~

Expect HTTP **400**. Proper recovery preserves **invalid-input rejection**, not just the happy path.

### 14.5. Cross-Check Actual Records in PostgreSQL

~~~bash
docker compose -p recovery-drill --env-file restore.env \
  exec -T db psql -U app -d appdb -c \
  "SELECT request_id, amount_cents, status FROM orders ORDER BY id;"

docker compose -p recovery-drill --env-file restore.env \
  exec -T db psql -U app -d appdb -c \
  "SELECT count(*) FROM orders WHERE request_id = 'drill-after-restore-001';"
~~~

Expect count **1**, confirming retries created no duplicate orders. Also confirm `drill-invalid-001` **is absent** from the DB.

**A single passing HTTP call could hit a cache, mock proxy, or wrong project.** Combine HTTP tests, direct SQL against the recovery project's DB container, network/volume identity checks, and image ID checks to prevent false PASS results.

## 15. Automating Business Assertions (Not Relying on Eyeballing JSON)

In recurring drills, eyeballing JSON makes it easy to miss wrong amounts or statuses. Write a script **running on the lab host** using only the Python standard library to hit the recovery API on loopback. Create `verify_restore.py` at the lab root if you want automation:

~~~python
import json
import os
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen


BASE = os.environ.get("DRILL_BASE", "http://127.0.0.1:18082")


def require(condition, message):
    if not condition:
        raise SystemExit("FAIL: " + message)


def request(method, path, payload=None):
    body = None
    headers = {}
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = Request(BASE + path, data=body, headers=headers, method=method)
    try:
        with urlopen(req, timeout=5) as response:
            status = response.status
            data = json.load(response)
    except HTTPError as err:
        status = err.code
        data = json.loads(err.read().decode("utf-8"))
    return status, data


def main():
    status, health = request("GET", "/health")
    require(status == 200, "API/DB health failed")
    require(health.get("schema_version") == "1", "wrong schema")

    status, version = request("GET", "/version")
    require(status == 200 and version.get("release") == "1.0",
            "wrong app release")

    status, before = request(
        "GET", "/orders/by-ref/drill-before-001"
    )
    require(status == 200, "pre-backup order missing")
    require(before.get("amount_cents") == 12900, "amount mismatch")
    require(before.get("status") == "confirmed", "status mismatch")
    require(before.get("confirmed") is True, "confirmation lost")

    status, after_backup = request(
        "GET", "/orders/by-ref/drill-after-backup-001"
    )
    require(status == 404, "unexpected post-backup record")

    payload = {
        "request_id": "drill-after-restore-001",
        "amount_cents": 32100,
    }
    status, created = request("POST", "/orders", payload)
    require(status in (200, 201), "new order creation failed")
    require(created.get("amount_cents") == 32100, "created wrong amount")

    status, repeated = request("POST", "/orders", payload)
    require(status == 200, "idempotent repeat failed")
    require(repeated.get("request_id") == payload["request_id"],
            "repeat returned wrong order")

    status, conflict = request("POST", "/orders", {
        "request_id": payload["request_id"],
        "amount_cents": 99999,
    })
    require(status == 409, "amount conflict not rejected")

    status, invalid = request("POST", "/orders", {
        "request_id": "drill-invalid-001",
        "amount_cents": -7,
    })
    require(status == 400, "invalid amount not rejected")

    confirm_path = "/orders/by-ref/drill-after-restore-001/confirm"
    for _ in range(2):
        status, confirmed = request("POST", confirm_path)
        require(status == 200, "confirmation failed")
        require(confirmed.get("status") == "confirmed",
                "not confirmed")
        require(confirmed.get("confirmed") is True,
                "confirmation flag missing")

    status, final = request(
        "GET", "/orders/by-ref/drill-after-restore-001"
    )
    require(status == 200, "new order not readable")
    require(final.get("amount_cents") == 32100, "read amount changed")
    require(final.get("status") == "confirmed", "read state changed")

    print("PASS: restore business flow and negative/idempotency tests")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("FAIL: unexpected verification error: "
              + type(exc).__name__, file=sys.stderr)
        raise SystemExit(1) from exc
~~~

The script uses a fixed `request_id` for the lab, safe to re-run if an earlier pass already created that exact order. In production, tests should run against a **test tenant**, generate unique per-drill `request_id`s, and clean up/reconcile appropriately. Never trigger real financial transactions or emails when testing recovery.

Run on a host with Python 3:

~~~bash
python3 verify_restore.py
~~~

On Windows with the Python Launcher, run `py -3 verify_restore.py`. No Python on host? You can run the equivalent `curl`/`psql` checks from Section 14, recording every assertion and piece of evidence. **Learners need not run this script if only studying theory; it illustrates repeatable CI/DR drill verification.**

### Why Automated Tests Still Need SQL Assertions

The script verifies API responses, yet **does not count DB rows directly**; you still need the SQL `count(*)=1` check from Section 14.5 to prove database-level idempotency. Stricter CI pipelines can use a read-only SQL test client and reconcile against the backup manifest.

## 16. Record RPO/RTO Results and PASS/FAIL Decision

A worthwhile drill ends with a **measured report**, not a feeling that “the stack came up.”

### 16.1. Stop the Clock Once Business Checks PASS

After the verification script and SQL checks succeed, record the end time (POSIX):

~~~bash
RESTORE_END_UTC="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
RESTORE_END_EPOCH="$(date +%s)"

printf 'restore business verified at %s\n' "$RESTORE_END_UTC"
printf 'elapsed seconds: %s\n' \
  "$((RESTORE_END_EPOCH - RESTORE_START_EPOCH))"
~~~

Note: `RESTORE_START_EPOCH` and `RESTORE_END_EPOCH` must exist in the **same shell session** or be stored/retrieved from controlled logs. If a new terminal loses the start variable, subtraction becomes meaningless. For cross-host DR drills, synchronize clocks and log start/finish events in an orchestrator with consistent timestamps.

Observed RTO must include fetching images/backups/secrets and traffic recovery steps defined in the scenario. If the lab only measures from when artifacts already sit locally on the same host, explicitly note **this narrow measurement scope** and do not claim it as full host-loss RTO.

### 16.2. Verification Criteria Table

| Check | PASS Condition | Notable FAIL Examples |
| --- | --- | --- |
| Image artifact | Matches approved release digest/ID and runs | Rebuilding a different image while claiming “same version.” |
| Compose model | Right project/network/ports/configs/secret refs | Restore uses source project/volume or old host port. |
| Backup integrity | Non-empty dump, matching checksum, readable `pg_restore --list` | Truncated file, metadata only, incomplete upload. |
| Database restore | Restore exits 0, right schema version, SQL reads records | Ignored extension/permission errors. |
| Read-after-restore | `drill-before-001` = 12900, `confirmed` | Empty tables; wrong amount/status. |
| Snapshot boundary | `drill-after-backup-001` absent **per lab backup point** | Missing pre-backup record or wrong snapshot expectations. |
| Write-after-restore | Create and confirm `drill-after-restore-001` | Read-only DB or app lost write privileges. |
| Idempotency | Retry same ref does not duplicate; different amount returns 409 | Two rows for one business request. |
| Negative input | Negative amount returns 400 and writes nothing to DB | API accepts invalid transaction. |
| Database truth | Recovery project SQL matches API | API returns mock/cache or reads wrong DB. |
| No source impact | Source containers and volumes untouched | Restore accidentally ran `--clean` on source DB. |
| RPO | Measured data loss within approved target | Snapshot older than allowed or unknown consistency point. |
| RTO | Duration until business PASS within target | Measured only up to container healthy. |
| Security | No secrets leaked; tests emit no real side effects | Dumps/credentials in logs or unencrypted storage. |

**Criteria must be locked before the drill.** Never downgrade “must retain pre-backup orders” to “DB merely started” to rubber-stamp a failed restore.

### 16.3. Drill Report Template

~~~text
DRILL_ID: drill-2026-11-30-001
SOURCE_PROJECT: recovery-source
RESTORE_PROJECT: recovery-drill
SOURCE_HOST: [redacted host identifier]
RESTORE_HOST: [test host, same lab host or independent]
RELEASE: local/recovery-api:1.0
IMAGE_DIGEST_OR_ID: [verified value]
COMPOSE_REVISION: [Git commit / artifact version]
POSTGRES_MAJOR: 16
DATABASE_BACKUP: appdb.dump
BACKUP_SHA256: [actual hash]
SNAPSHOT_POINT_UTC: [estimated/recorded consistency timestamp]
BACKUP_LOCATION: [encrypted off-failure-domain store]
SECRET_REFERENCE: [name/version, no plaintext]
RPO_TARGET: [minutes]
RPO_OBSERVED_OR_BOUND: [minutes, measurement method]
RTO_TARGET: [seconds/minutes]
RTO_START_UTC: [defined start point]
BUSINESS_VERIFIED_UTC: [business PASS point]
RTO_OBSERVED: [duration]
CHECKS:
  - compose/model isolation: PASS/FAIL
  - pg_restore and schema: PASS/FAIL
  - pre-backup order: PASS/FAIL
  - post-backup snapshot boundary: PASS/FAIL
  - create and confirm order: PASS/FAIL
  - idempotency and validation: PASS/FAIL
  - source not modified: PASS/FAIL
  - secrets and access controls: PASS/FAIL
OVERALL: PASS/FAIL
BLOCKERS: [specific description, no secrets]
FOLLOW_UP: [owner, action, deadline]
~~~

A good report also lists **untested conditions**, such as “total host loss not tested,” “PostgreSQL major version change not tested,” “no WAL PITR,” or “no external object storage.” **Never extrapolate a single-DB lab result into a recovery guarantee for every system.**

## 17. When Applications Have Multiple Volumes, Queues, and External Dependencies

The lab has one named volume holding PGDATA, so a logical dump suffices to demonstrate core state. Real apps usually span multiple state stores; calling it **full application** recovery requires a coverage table across all of them.

| State Type | Reference Backup/Restore Strategy | Post-Restore Business Test |
| --- | --- | --- |
| PostgreSQL | Logical dump or physical/WAL PITR per RPO/RTO | SQL + create/read/update/transaction workflows. |
| File uploads | Quiesced snapshot/tar, versioned object storage, checksums | Download file, match hash, confirm DB metadata link. |
| Redis cache | Rebuildable, or backed up if holding durable state | Cache miss does not break business logic; queues/sessions need dedicated plans. |
| Broker/queue | Broker-specific backup/replication/replay and offset strategy | Jobs neither lost nor duplicated beyond allowed tolerance. |
| Search index | Rebuild from database or snapshot search engine | Search queries and pagination meet requirements. |
| Object storage | Bucket versioning/replication/backup | Object keys/checksums and read permissions valid. |
| TLS/certificates | Secret manager and re-issuance workflow | HTTPS handshake, hostname, and cert validity pass. |
| Reverse proxy/DNS | IaC/config artifacts and ingress tests | Reachable via real URL, not just local port. |
| External payment/email | Cannot auto-“restore” side effects | Reconciliation, idempotency, and replay controls. |
| Observability | Off-host log/metric/trace retention | Alerts work; incidents and logs searchable post-restore. |

### Consistency Between DB and Files

Suppose the database holds:

~~~text
invoice_id = inv-001
storage_key = documents/inv-001.pdf
status = issued
~~~

If the SQL snapshot is from 10:00 while file storage snapshot stopped at 09:50, restore leaves an `issued` record whose PDF does not exist. Conversely, restoring newer files than the DB leaves orphaned objects. Define a **consistent recovery point** or reconciliation step—never treat two separate backups as atomic.

### Queue Recovery Limitations

Even with an accurate DB backup, a job that executed a payment yet failed to record `processed` before the crash can replay. Post-restore testing must therefore verify **at-least-once delivery, idempotency keys, outbox/inbox patterns, or reconciliation** whenever distributed workflows exist. Never use “queue container healthy” to conclude zero lost or duplicated tasks.

### Tests to Include in More Production-Like Environments

Beyond the lab's order flow, pick a **small high-value set of flows**:

- User sign-in or valid auth without leaking sessions/tokens.
- Order creation and sandbox payment test with idempotency.
- Downloading a pre-backup file and checking hash/permissions.
- Querying historical DB records via the API, not just direct SQL.
- Publishing a message and confirming the consumer handles it properly in business terms.
- Creating new post-restore data and reading it back through the public path.
- Testing that unauthorized roles are denied—never test only admin accounts.
- Verifying metrics/logging/alerting fire when simulated errors occur.

These checks must use **test fixtures**, controlled test accounts/tenants, and sandbox services—avoiding real emails, notifications, payments, or contract changes in production.

## 18. Safe Runbook for Periodic Recovery Drills

### Before the Drill

1. Lock **RPO/RTO targets, data scope, and failure scenario**: container loss, volume loss, host loss, or storage loss?
2. Identify source/target environment owners, Docker Engine access, backup access, and secret access.
3. Inventory image digests, Compose revisions, env/config files, named volumes, external dependencies, and backup chains.
4. Confirm backups reside **outside the failure domain**, with checksums/integrity, encryption, and retention.
5. Provision a recovery host/VM/project **distinct from source**; add guardrails against destructive commands hitting the wrong target.
6. Prepare sentinel data / test tenants and quantitative business test suites.
7. Allocate disk/CPU/RAM for image tars, temp dumps, restored databases, and tests.
8. Set up duration tracking and secure report storage.

### During the Drill

~~~mermaid
flowchart TD
    A["Verify scope, RPO/RTO,<br/>and authorization"]
    B["Inventory + hash backups,<br/>images/configs/secrets"]
    C{"Target isolated and empty?"}
    D["Stop: pick new project/host,<br/>do not overwrite"]
    E["Recreate project/network/DB"]
    F["Restore DB and related volumes<br/>using consistent strategy"]
    G["SQL/schema verification"]
    H{"DB and artifacts valid?"}
    I["Investigate; do not claim PASS"]
    J["Start API with exact<br/>release image/config"]
    K["Health + end-to-end<br/>business & negative tests"]
    L{"RPO/RTO and business flows met?"}
    M["PASS + evidence + follow-up"]
    N["FAIL + root cause + action"]
    A --> B --> C
    C -->|"No"| D
    C -->|"Yes"| E --> F --> G --> H
    H -->|"No"| I
    H -->|"Yes"| J --> K --> L
    L -->|"Yes"| M
    L -->|"No"| N
~~~

When failures occur, **preserve evidence** and classify whether the fault lies in backups, images, secrets, DB, permissions, schemas, application code, or networking. Never silently alter source data just “to make the restore pass.”

### After the Drill

- Record actual steps, command context, timings, and deviations from the runbook.
- Archive redacted SQL/HTTP/healthcheck outputs, checksums, and image IDs/digests with proper access controls.
- Record **observed RPO/RTO**; on FAIL, assign remediation owners and deadlines.
- Document any tests skipped due to missing permissions, environments, or data.
- Clean up the test project only after confirming the exact project and saving all evidence.
- Schedule the next drill whenever schemas, backup tools, Engine/Compose versions, secrets, or release architecture change.

**Practicing regularly** matters more than one “passing” drill two years ago. Every DB migration, app contract change, secret store shift, or new upload/volume pipeline introduces new failure points.

## 19. Common Errors and How to Diagnose Them

| Symptom | Likely Cause | Evidence and Remediation |
| --- | --- | --- |
| `pg_restore --list` cannot read dump | Corrupt/truncated file, wrong format, bad binary copy | Checksum, file size, `pg_dump` output; take fresh backup, discard corrupt file. |
| `pg_restore --exit-on-error` fails | Roles/extensions/owners/schemas/versions/permissions | Read SQL error, PostgreSQL logs, target DB identity. |
| Dump restores yet tables missing | Dumped wrong DB, object filters, backed up pre-schema | `pg_restore --list`, `schema_version`, source DB inventory. |
| API healthy yet pre-backup order missing | Reading wrong DB, restored wrong snapshot, mock cache | Direct SQL on exact target + business reference. |
| Source lost data after test restore | Accidentally ran `-p recovery-source` or overwrote source volume | Halt work, follow incident/backup workflow; add target guardrails. |
| Restore project collides on port 18081 | Shell env overrode `restore.env` or wrong file passed | Check `config`/`port`, env precedence, host bindings. |
| DB running yet API health returns 503 | Wrong secret, schema, credentials, `DB_USER`, DNS, or app image | Check sanitized logs, SQL roles, secret target, network. |
| API image tag matches yet code differs | Mutable tag or local rebuild | Compare digest/ID against release record; never ad-hoc rebuild. |
| PostgreSQL `app` role fails login | Password file mismatches initialized DB, missing secret | Verify secret ref, SQL roles, rotation policy. |
| `/health` PASSES yet `/orders` 500/503 | Role lacks write permissions, schema mismatch, logic bug | End-to-end write/read test, SQL privileges/logs. |
| Post-backup order absent on restore | Snapshot older than event — **expected in lab** | Calculate actual RPO; FAIL if beyond target. |
| Pre-backup order missing | Wrong snapshot or failed restore | Check artifact manifest and SQL assertions; FAIL. |
| Retry duplicates order | Missing unique constraint/idempotency or changed logic | SQL `COUNT(*)`, request ID, transactional design. |
| Order amount wrong after restore | Data corruption, serialization bug, wrong dataset | Compare pre-backup record, dump/checksum, direct SQL. |
| API reads work yet writes fail | Read-only role/volume/DB, disk full | Test POST+confirm and inspect PostgreSQL logs. |
| Image/DB restore cleanly yet uploads missing | File volume/object store omitted from backup | Inventory persistent state and verify cross-system consistency. |
| Docker Desktop restore very slow | VM disk/I/O, huge image tar, CPU/RAM limits | Time each RTO step, storage capacity, host/VM metrics. |
| Out of disk while running `pg_dump` to `/tmp` | Writable layer/host disk full | Use streaming/off-host backups, capacity checks, controlled cleanup. |
| `docker compose config -q` PASSES yet `db.ports` exposed | Valid syntax without security policy checks | Inspect final model, published ports, firewall/ingress. |
| `down --volumes` wiped PostgreSQL | Confused cleanup with recovery | Clean only verified labs; restore from backup if available. |
| Backup on same host lost on host failure | Shared failure domain | Copy off-host, encrypt, test on independent host/VM. |
| Lost secret credentials when changing hosts | Secret existed only on source disk/local shell | Secret manager, recovery access plan, tested rotation. |
| Reported RTO suspiciously short | Timed only `pg_restore` | Measure from chosen start through business PASS; document scope. |
| CI reports PASS despite assertion failure | Unchecked exit code or masked error during cleanup | Fail-fast, preserve original status and artifact/report. |
| Restored old DB backup with newer image | Schema/app/data compatibility unchecked | Release manifest and migration compatibility matrix. |

### Layered Diagnostic Flow: Which Layer Failed?

```text
1. BACKUP ARTIFACT
   checksum, format, image, config, secret refs
2. TARGET ISOLATION
   host/context, project name, volume, network, port
3. DATABASE
   pg_restore exit, schema, row counts, SQL permissions
4. APPLICATION
   image digest, env, DB secret, logs, healthcheck
5. BUSINESS FLOW
   read-after-restore, write, confirm, idempotency, negatives
6. OBJECTIVE
   measured RPO/RTO vs. targets and recovery scope
```

**Never misdiagnose a DB schema error as “Docker networking broken” simply because the API returned 503.** Read evidence in order from backup to data, application, and business flows.

## 20. Clean Up Drill Environment While Preserving Source and Evidence

Once the report is saved and passing/failing checks are recorded, stop the restore project:

~~~bash
docker compose -p recovery-drill --env-file restore.env down
docker compose -p recovery-source ps -a
docker volume ls --filter "label=com.docker.compose.project=recovery-drill"
docker volume ls --filter "label=com.docker.compose.project=recovery-source"
~~~

Normal `down` removes containers and networks of the **target project** while keeping named volume `db_data`. That helps if forensic debugging or re-running assertions on the restored data is still needed.

Only once `recovery-drill` is confirmed to be a **disposable temporary lab** should authorized personnel consider removing that specific project's volume. **Never delete volumes reflexively**, and never confuse `-p recovery-source` with `-p recovery-drill`. When multiple projects share an Engine, filter by labels/project IDs and review resource lists before any destructive operation.

**Do not delete `./backups/appdb.dump` right after the drill** if retention/audits require keeping it. At the same time, avoid leaving backups holding sensitive data on laptops or unencrypted shares. Handle backup files after the lab per data-governance policy and ownership.

### About Recovering on a Different Host

Drilling two projects on one host verifies many **configuration and data steps**, yet does not test:

- Complete loss of local image caches and local named volumes.
- Fetching images/secrets/backups from off-host stores over slow or degraded networks.
- Accessing registries and secret managers once the source host is gone.
- Mount permissions, filesystems, and Docker Engine/Compose versions on another host.
- Firewalls, DNS/TLS, ingress, and external callbacks at new addresses.
- Compute/disk capacity under production-equivalent load.

For serious DR requirements, **you must run drills on a separate host/VM** per organizational policy; never claim “host-loss recovery tested” based solely on two Compose projects on the same Engine.

## 21. Full Application Recovery Acceptance Checklist

~~~text
[ ] Scenario and RPO/RTO defined prior to execution.
[ ] Full inventory of images, configs, volumes, secrets, networks, and external state.
[ ] Verified release manifest/digest and config revision available.
[ ] Logical/physical backup matches data type and RPO/RTO.
[ ] Artifacts have checksums/integrity, encryption, ACLs, and retention.
[ ] At least one backup copy stored outside source host's failure domain.
[ ] Secret manager / restore credentials follow least privilege with a rotation plan.
[ ] Independent restore project/host; never touches source volumes/data.
[ ] Verified distinct host ports and proper network/volume names.
[ ] No real external side effects triggered during tests (email/payment).
[ ] pg_restore exited 0, schema version and SQL data verified.
[ ] API/container images match stored release artifacts.
[ ] Healthcheck and readiness PASS, without serving as final proof.
[ ] Pre-backup record reads back with exact ID/amount/status.
[ ] Post-backup snapshot boundary matches accepted RPO.
[ ] New transaction created and confirmed cleanly after restore.
[ ] Retry with same request_id creates no duplicate transaction.
[ ] Amount conflict and invalid input rejected properly.
[ ] Direct DB queries match API responses.
[ ] Tested uploads/queues/object storage if present in the real system.
[ ] RTO timed through business PASS from agreed start point.
[ ] Redacted logs/metrics and evidence collected.
[ ] PASS/FAIL report, blockers, owners, and follow-ups filed.
[ ] Cleanup never deleted source volumes or unintended backup artifacts.
[ ] Scheduled independent-host drill if host-loss DR confirmation is needed.
~~~

## 22. Practical Exercises

**Exercise 1 — Distinguishing Backup from Recovery.** Why are having `appdb.dump` and seeing a `healthy` container insufficient to declare full application recovery?

**Exercise 2 — Inventory.** For API + PostgreSQL + uploads + queue + reverse proxy, tabulate stateful components requiring backups alongside configs/images/secrets to preserve.

**Exercise 3 — RPO.** Consistent backup at 10:00, host lost at 10:12, only the 10:00 snapshot exists. What window of data can be lost? If RPO requires 5 minutes, does the plan pass?

**Exercise 4 — RTO.** A drill spends 6 minutes fetching artifacts, 12 minutes restoring DB, 2 minutes starting API, and 4 minutes running business tests. Why isn't RTO just 12 minutes?

**Exercise 5 — Build the Lab.** Create Compose, Dockerfile, SQL init, Python API, `.env`, `restore.env`, and secret. Run `config -q` for both source and restore to verify project/port/volume separation.

**Exercise 6 — Create Sentinel.** Create and confirm `drill-before-001` with amount `12900` on source. Verify both HTTP and SQL before taking a backup.

**Exercise 7 — Custom-Format Backup.** Use `pg_dump -Fc` inside the DB container, `pg_restore --list`, and `docker cp` to pull the dump to the host. Why shouldn't you copy PGDATA from a running database?

**Exercise 8 — Integrity Check.** Compute SHA-256 for the dump. What does the checksum prove, and what does it leave unverified regarding completeness, authenticity, and restorability?

**Exercise 9 — Off-Host Backups.** If `backups/appdb.dump` sits on the same drive as the source Docker host, what failure still wipes the backup? Propose appropriate encryption and replication/retention.

**Exercise 10 — Image Artifacts.** Distinguish local image tag, image ID, and registry digest. Why does restore require the exact release image instead of rebuilding current source arbitrarily?

**Exercise 11 — RPO Sentinel.** After backup, create `drill-after-backup-001` on source, then restore the dump to another project. Which record must exist vs. be absent? If the business cannot tolerate losing post-backup records, what must change?

**Exercise 12 — Target Guardrails.** `pg_restore --clean --if-exists` can destroy data if aimed at the wrong project. Design host/project/DB/volume checks preventing accidental impact on source.

**Exercise 13 — DB Restore.** Copy the dump into the restore DB with `docker cp`, run `pg_restore --exit-on-error`, and verify `schema_version=1` plus `orders` data via SQL.

**Exercise 14 — Start API After DB.** Why should the DB start and finish restoring before bringing up the API to accept writes? Does `depends_on.service_healthy` handle that on its own?

**Exercise 15 — Read Pre-Backup Data.** Verify the restore API returns `drill-before-001` confirmed with amount `12900`. Why is `SELECT count(*)` alone insufficient?

**Exercise 16 — Write New Data.** Create and confirm `drill-after-restore-001` on the restored stack. Which layers were verified once both HTTP and SQL match?

**Exercise 17 — Idempotency.** POST the same `request_id` and amount twice, then POST that `request_id` with a different amount. What HTTP codes and row counts are expected?

**Exercise 18 — Negative Tests.** With `amount_cents=-7`, what must the API return? Why is testing invalid-input rejection part of recovery validation?

**Exercise 19 — Verification Script.** Run `verify_restore.py` and check its exit code. Which assertions does the script omit, and what SQL/permission checks should be added?

**Exercise 20 — No Python on Host.** Design an equivalent test using `curl` and `psql` inside containers that still captures HTTP statuses, business fields, and SQL rows.

**Exercise 21 — Upload Volumes.** The database was backed up at 10:00 while upload files stopped at 09:50. Describe a scenario where a DB record points to a missing file and how to coordinate consistency.

**Exercise 22 — PostgreSQL Globals.** Why does `pg_dump -Fc -d appdb` omit all cluster roles, tablespaces, and other DBs? When must globals/cluster strategies be added?

**Exercise 23 — PITR.** When RPO is smaller than the full-dump interval, what does WAL archiving/PITR solve? Why must the backup chain and recovery timeline be tested?

**Exercise 24 — Secrets.** If the source host dies and the secret existed only in a local unbacked file, what happens to the restored API? How do you preserve restore capability without putting plaintext in Git?

**Exercise 25 — CI.** Design a pipeline restoring into an isolated test project/host: provision, restore, integration tests, save redacted logs/metrics, clean up, and exit FAIL on any assertion failure.

**Exercise 26 — Realistic RTO.** Why can a same-host drill with pre-cached images and local dumps yield a much lower RTO than true host loss? What extra steps must be tested?

**Exercise 27 — Side Effects.** If recovering a queue risks resending old emails or payments, what idempotency/reconciliation safeguards are needed before enabling real traffic?

**Exercise 28 — Host Security.** A team proposes mounting `/var/run/docker.sock` into the app so it can self-restore volumes. What risks arise? How should backup/restore privileges be separated?

**Exercise 29 — Disk Pressure.** A host is nearly full, and an operator wants to run `docker compose down --volumes` to free space before restoring. Explain the data-loss impact and safer diagnostics.

**Exercise 30 — Complete Runbook.** Write a drill plan specifying RPO/RTO targets, backup manifest, cross-host strategy, target guardrails, schema + business + negative checks, PASS/FAIL reporting, and post-drill actions.

**Completion criteria:** you fully identify images, configs, secrets, data, networks, and dependencies needing recovery; take consistent DB backups via DB tools instead of hot-tarring PGDATA; spin up an isolated restore environment separate from source; verify dumps via checksums and actual restores; assert **old orders, new orders, confirmation state, idempotency, and negative-input rejection**; scope RPO/RTO measurements accurately including post-snapshot gaps; and recognize why a same-host two-project lab does not fully replace a host-loss drill.

## Key Takeaways

**A full-application recovery drill in Docker Compose succeeds only when you can run the exact release and verify business workflows against restored data.** Preserve image digests, Compose/config revisions, secret references, database backups, and all required volume/file state in secure off-host storage. Restore into a separate project/host; double-check project names, volumes, and DBs before running `pg_restore --clean`. After loading data, never stop at `up --wait` or `/health`: read pre-backup orders accurately, create and confirm new orders, test idempotent retries and bad inputs, and reconcile against SQL. Measure **RPO from the snapshot point** and **RTO through business PASS** without hiding failed gates. For apps with queues, uploads, or external side effects, design dedicated consistency/replay checks. Never delete PostgreSQL named volumes or print secrets to logs just to turn a drill “green”; a trustworthy backup is one that is **restorable, verified, and stored in the right failure domain**.
