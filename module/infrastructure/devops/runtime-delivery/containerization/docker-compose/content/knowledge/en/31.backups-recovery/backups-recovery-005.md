# Restoring Data into an Isolated Environment for Verification

## 1. The Problem: “Having a Backup File” Does Not Prove “Recoverability”

A team operates a multi-container application with **Docker Compose**: an API serves requests, PostgreSQL holds transactional data, Redis caches reads, and a worker processes queues. A nightly job created `labdb.dump`; the backup dashboard showed green. Yet when an accidental table drop occurred, the team discovered the dump file was unreadable, lacked a schema, lacked restore privileges, or forced them to test recovery directly against the live user-facing database.

To prevent this, run a **restore drill** in an **isolated target environment** before relying on any backup:

1. Clearly identify the backup file, provenance, timestamp, PostgreSQL version, and data scope.
2. Create a separate recovery environment sharing no data, credentials, or endpoints with source.
3. Inspect the dump file/metadata and restore into a new target database.
4. Run structural, constraint, data, and application startup checks.
5. Record results, recovery duration, limitations, and failure handling.
6. Clean up only the drill resources, **leaving source data untouched**.

This lesson belongs to the **Backups and Recovery** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The focus is not merely running `pg_restore`, but **proving a backup is usable within controlled Compose boundaries**—covering projects, networks, named volumes, secrets, healthchecks, permissions, and verification procedures.

> **Rule:** Never test restores against production, never point restore tools at the source database, never run `--clean`/`dropdb` recklessly, and never delete named volumes to “start over.” A backup earns trust only after it has been **successfully restored in isolation and verified against real data criteria**.

## 2. Concepts: Backup, Restore, Recovery, and Verification

| Concept | Question Answered | Example |
|---|---|---|
| **Backup** | Was a data copy created and stored? | `pg_dump -Fc` exports a logical archive |
| **Restore** | Can data be recreated from the copy into a target? | `pg_restore` into a fresh target DB |
| **Recovery** | Can the system return to its target serving state? | DB + schema + roles + application + connections working |
| **Verification** | Is there evidence that data and behavior are accurate? | Row counts, sums, constraints, smoke tests |
| **Restore drill** | Is the recovery procedure repeatable and timed? | Periodic CI/test run recording duration and results |
| **Isolation** | Could the test restore affect source/production? | Separate project/Engine/network/credentials/data |

A **successful backup** only proves the tool created an artifact at a point in time. `pg_restore` exiting with code 0 is just **the first step**. You still need to verify data, schemas, permissions, versions, and the application-to-DB path.

### 2.1. Define RPO and RTO Before the Drill

- **RPO (Recovery Point Objective):** the maximum acceptable data loss, usually expressed as the age of the recovery point. For instance, a 1-hour RPO requires a recovery mechanism close enough to the incident, not merely last night's dump.
- **RTO (Recovery Time Objective):** the maximum time allowed for the service to return to a defined operating level after an incident.
- **Restore duration:** the time from starting target provisioning until data is loaded; this is only **one portion** of RTO.
- **Verification duration:** the time to verify data, schemas, permissions, and the application; this must be included in the drill.

Hypothetical example: a dump finishes at 02:00 and an incident hits at 11:00; without WAL/PITR or interim backups, you cannot claim a 1-hour RPO just because the dump is intact. If restore takes 15 minutes but the app needs 45 minutes to verify and reopen traffic, you cannot advertise a 15-minute RTO.

**The lab below is a drill using synthetic data**, not a real SLA measurement. Learners may time themselves; never treat example numbers as production commitments.

### 2.2. Choosing the Right Verification Depth

```mermaid
flowchart TD
    B["Backup received"]
    Meta["Provenance, checksum,<br/>PostgreSQL version, scope"]
    Iso["Isolated target environment:<br/>Engine/project/network/volume/secret"]
    Load["Restore with pg_restore<br/>into empty DB"]
    SQL["Schema, row counts, totals,<br/>constraints, sequences"]
    App["App smoke test, logs,<br/>integrations disabled"]
    Report["PASS/FAIL report,<br/>measured RPO/RTO"]
    B --> Meta --> Iso --> Load --> SQL --> App --> Report
```

Running `pg_restore --list` only confirms the **archive table of contents** can be read—it does **not** confirm all data restored or that the application works. Conversely, an HTTP 200 after restore **does not** prove every row and constraint is valid.

## 3. What Does “Isolated Environment” Mean in Docker Compose?

### 3.1. Three Technical Boundaries in the Lab

Two projects are created from the same `compose.yaml` using different `-p` flags:

```text
Test Docker Engine (same machine or lab VM)
│
├── Compose project: dr-source
│   ├── db (postgres:17-alpine)
│   ├── network: dr-source_isolated (internal)
│   ├── volume: dr-source_db_data
│   └── secret source: secrets/source_password.txt
│
└── Compose project: dr-verify
    ├── db (postgres:17-alpine)
    ├── network: dr-verify_isolated (internal)
    ├── volume: dr-verify_db_data
    └── secret source: secrets/recovery_password.txt

Host CLI workspace
└── backups/labdb.dump  (binary archive, with checksum)
```

The **project name** lets Compose isolate container, network, and named volume names per project. An **`internal: true` network** restricts outbound connectivity through that Compose network. **Omitting `ports`** prevents PostgreSQL from publishing a host port.

Additionally, the secret files for source and target are **two separate files**. Restore tools operate on the **target `dr-verify` container**, never connecting to any production endpoint.

### 3.2. Separate Projects Are Not an Absolute Security Boundary

| Mechanism | What It Helps With | What It Does Not Guarantee |
|---|---|---|
| `-p dr-source` / `-p dr-verify` | Separates names and Compose-created resources | Does not prevent a user with Docker Engine access from controlling both |
| Named volume without fixed `name` | Each project gets its own DB storage | Does not protect if an operator explicitly mounts the other volume |
| `internal: true` network | Prevents external connectivity over that network per Docker's model | Does not replace firewalls, host hardening, or Engine access controls |
| No `ports` declared | Does not expose DB port directly on host | Does not stop containers on the same network from reaching DB |
| Separate secret sources | Avoids reusing source credentials on target | Does not manage rotation, ACLs, or daemon inspect rights |
| Separate image/tag | Pins compatible versions during drills | Does not guarantee image security or required extensions |

**For production backups holding sensitive data, stronger isolation typically means a separate Docker Engine, VM, VPC, or infrastructure account**, blocked network egress, least-privilege credentials, audited access, limited retention, and policy-compliant data masking/anonymization.

Do not interpret two projects on **the same Engine** as a true “air gap.” Anyone with Docker daemon privileges generally wields powerful control over containers, networks, and volumes.

### 3.3. Configurations That Break Isolation

Options to avoid or carefully evaluate in a recovery environment:

```yaml
# ANTI-PATTERN: do not put this in the lab.
services:
  db:
    container_name: shared-db
    network_mode: host
    ports:
      - "5432:5432"
    volumes:
      - /production/pgdata:/var/lib/postgresql/data
```

Issues:

- Fixed `container_name` collides across projects.
- `network_mode: host` uses the host network, breaking project network isolation.
- `ports: "5432:5432"` exposes the DB on the host.
- Bind-mounting `/production/pgdata` writes directly into source data.
- `external: true` or `name: shared-volume` on volumes/networks can silently share resources.

During a recovery drill, inspect the **resolved Compose model** and actual mounts before running restore—never rely solely on reading the base YAML.

## 4. Understand the Backup Type Before Choosing Restore Tools

### 4.1. Logical PostgreSQL Dumps

Relevant tools:

| Tool | Output / Target | Role |
|---|---|---|
| `pg_dump -Fc` | Custom-format archive file | Exports one database as a consistent snapshot with a TOC, for `pg_restore` |
| `pg_restore -l` | Archive table of contents | Lists object entries; does not execute a restore |
| `pg_restore -d targetdb` | Target database | Rebuilds schema and data from the archive |
| `psql -f script.sql` | Target database | Runs SQL scripts, used with plain SQL dumps or verification |
| `pg_dumpall --globals-only` | SQL script | Backs up global objects like roles/tablespaces when needed |
| Base backup + WAL | Physical/WAL dataset | Instance recovery / PITR, distinct from a single-DB logical dump |

This lab uses **PostgreSQL 17** on both source and target alongside a `-Fc` logical archive. This eliminates a whole class of version-compatibility issues.

### 4.2. What a Single-DB Logical Dump Does Not Cover

`pg_dump` is **not** a backup of the entire Docker Compose project. Depending on your system, you still need:

- Roles, global privileges, tablespaces, and cluster configuration.
- Other databases on the same instance.
- Uploaded files, object storage, and data outside PostgreSQL.
- Redis persistence, queue messages, cache/session state, or external services.
- Images, Compose files, environment variables, secret references, and migration versions.
- WAL/PITR if RPO demands recovering close to an incident timestamp.
- Encryption keys, certificates, and rotation procedures.
- Backup metadata: provenance, UTC timestamp, checksum, retention.

You cannot take a single dump and claim the whole stack is backed up and restorable as-is.

### 4.3. Do Not Arbitrarily Copy Live PGDATA as a Backup

An operation like:

```bash
# ANTI-PATTERN — do not use to back up an active PostgreSQL:
docker cp some-running-db:/var/lib/postgresql/data ./pgdata-copy
```

does not automatically create a consistent snapshot of a writing database. Physical backups require PostgreSQL/storage-supported tools, snapshots, quiescing, and WAL workflows. This lesson uses `pg_dump` and verifies with `pg_restore`.

### 4.4. Mind `pg_dump`/`pg_restore` Versions and Extensions

- Use dump/restore clients compatible with both source and target PostgreSQL versions.
- Do not assume a dump from a **newer** PostgreSQL version can restore into an **older** server without adjustments.
- Extensions, collations, encodings, locales, and host OSes can change behavior even when SQL restore reports no errors.
- Custom archives let you inspect the TOC and choose objects to restore; SQL/app verification is still mandatory.
- If changing major versions during a drill, add tests for migrations, index/extension behavior, and query compatibility.

In the lab, use the same `postgres:17-alpine` image tag on both projects to focus on isolation and verification mechanics.

## 5. Evidence Layers of a Trustworthy Restore Drill

### 5.1. Acceptance Criteria Table

| Layer | Check | Sample PASS Condition |
|---|---|---|
| File | Artifact exists, reasonable size, checksum recorded | File SHA-256 verified against manifest |
| Format | `pg_restore --list` reads the archive | Exit code 0; expected TABLE and TABLE DATA entries present |
| Target | Context/project/volume/secret/network isolated | `dr-verify` does not use `dr-source` volumes |
| Restore | `pg_restore` returns 0 on fresh target DB | Zero SQL errors; transaction committed |
| Schema | Tables, primary keys, unique/check constraints, indexes | Catalog queries and purposeful insert tests pass |
| Data | Record counts, key sets, and totals | Match baseline recorded by source at backup time |
| Sequences | Next IDs do not collide | Rollback-wrapped insert test succeeds |
| Permissions | App role reads/writes within proper scope | Do not rely on lab superuser in production |
| Application | Health/readiness and sample read flows | Passes in an environment **with side effects disabled** |
| Isolation | No real outbound emails/webhooks/payments/queues | Egress controlled; side-effect jobs disabled |
| Timing | Measure restore + verify against targets | Actual numbers recorded, not estimates |
| Outcome | PASS/FAIL report and reviewer sign-off | Traceable artifacts and runbook |

In the lab, we execute the layers provable with SQL, checksums, Docker Inspect, and Compose. Testing production app permissions and side-effect blocks requires a separate runbook.

### 5.2. Baselines Must Anchor to the Backup Point

If source continues accepting writes after the dump is taken, **current source row counts** will legitimately differ from the dump. Rely on:

- Fixed baseline data created before backup in the lab.
- Timestamps/snapshots and manifests for real backups.
- Business tests aligned to that timestamp.
- Acceptance criteria tied to RPO, rather than forcing the backup to equal **live** source data.

Never conclude a restore is broken simply because production kept receiving orders after the backup timestamp.

## 6. Safety Procedure Before Starting a Restore

### 6.1. Six-Question Preflight

1. **What is the source?** DB name, Engine, project, version, and which data is authorized for backup?
2. **What is the target?** New Engine/project/DB, which volume, which secret, and is it genuinely separated from source?
3. **Where is the artifact?** Authorized read access, checksum/provenance present, uncorrupted?
4. **Is the data sensitive?** Authorized for test/DR workspace, with destruction/anonymization policy in place?
5. **Are commands destructive?** Any `--clean`, `--create`, `dropdb`, `down -v`, or external mounts?
6. **What defines PASS?** Which data, schema, and application smoke assertions must succeed?

### 6.2. Separating Source Read Permissions from Target Write Permissions

A sound production pattern:

```mermaid
flowchart LR
    Prod["Production source<br/>read-only backup account"]
    Artifact["Backup repository<br/>checksum + encryption"]
    Staging["DR isolated Engine<br/>new restore account/DB"]
    Verify["SQL verification + app smoke<br/>network egress disabled"]
    Report["Report + RTO/RPO measurement"]
    Prod -->|"audited backup"| Artifact
    Artifact -->|"approved artifact"| Staging
    Staging --> Verify
    Verify --> Report
```

Source and target must have distinct permissions. For simplicity in the lab, `pg_dump` and `pg_restore` run over the database container's local Unix socket as `labuser`, which is **not** a production permission model. In real deployments, create a restricted backup account and a separate restore account; avoid superuser, check owners/ACLs, and trust the archive before executing it.

### 6.3. Default to a New Target—Never Overwrite-Restore

To prevent scope accidents:

- Create a **brand-new, empty** target database/cluster.
- Do not use `--clean` in the lab.
- Do not use `--create` with drop/create DB behavior on unverified environments.
- Use `--single-transaction --exit-on-error` for small restores when appropriate.
- Check whether target `psql` already lists tables before restoring.
- **Never run a “test” restore on source** and rely on rollback as a safety net.

For large datasets, `--single-transaction` can hold many locks and consume heavy resources; design chunking/transactions/validation specifically rather than blindly copying lab flags.

## 7. Self-Contained Lab: Back Up and Restore into an Isolated Project

### 7.1. Lab Scope

The lab uses a demo database containing three **synthetic** orders with no personal data. We will:

1. Start `dr-source`, seed three records, and verify source.
2. Create a custom-format dump with `pg_dump -Fc` **inside the source container**.
3. Copy the binary file to the host using `docker cp` and record its checksum.
4. Create a **separate project** `dr-verify` with a different password and different named volume.
5. Copy the archive into the **target** container, list its TOC, and restore into the empty DB.
6. Run an assertion-driven SQL script, confirming constraints and that source is untouched.
7. Clean up `dr-verify` safely while preserving `dr-source` and the backup.

One `compose.yaml` is controlled via `-p` and `--env-file`:

```text
restore-validation-lab/
├── compose.yaml
├── .gitignore
├── config/
│   ├── source.env
│   └── recovery.env
├── secrets/
│   ├── source_password.txt       # local only
│   └── recovery_password.txt     # local only
├── sql/
│   ├── seed.sql
│   └── verify.sql
└── backups/
    └── labdb.dump               # created later, binary artifact
```

**Never run this lab against a production Docker context.** Practice only on a test Engine with adequate permissions, memory, and disk. Never swap `backups` for a directory holding sensitive production backups without authorization.

### 7.2. Create the Workspace and Demo Password Files

On Bash/Zsh (at the root of `restore-validation-lab`):

```bash
mkdir -p config secrets sql backups
printf '%s' 'source-lab-only-password' > secrets/source_password.txt
printf '%s' 'recovery-lab-only-password' > secrets/recovery_password.txt
```

On Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path config, secrets, sql, backups
Set-Content -Path secrets/source_password.txt -Value 'source-lab-only-password' -Encoding Ascii -NoNewline
Set-Content -Path secrets/recovery_password.txt -Value 'recovery-lab-only-password' -Encoding Ascii -NoNewline
```

Having two different passwords demonstrates that **projects do not need to share credentials**. Values are strictly for practice; never reuse them in real environments.

**About file permissions:** check host source file permissions, especially with rootless Docker Engine or Linux hosts with mismatched UID/GID. For file-backed Compose secrets, owner/mode attributes are subject to bind-mount constraints. Do not `chmod 777` secrets and never commit them to Git.

### 7.3. `config/source.env`

```dotenv
# File contains only the secret path for the SOURCE run.
DB_PASSWORD_SOURCE=./secrets/source_password.txt
```

### 7.4. `config/recovery.env`

```dotenv
# File contains only the secret path for the RECOVERY run.
DB_PASSWORD_SOURCE=./secrets/recovery_password.txt
```

`--env-file` supplies values for **Compose interpolation**, here just a path. It does **not** automatically inject all variables from the file into container environments. The actual secret is mounted via `secrets:`.

### 7.5. `.gitignore`

```gitignore
secrets/
backups/
.env
.env.*
*.dump
*.backup
*.log
```

In real repositories, `.gitignore` does not erase history of a previously committed secret or backup. If sensitive data is exposed, follow incident response and rotation rather than merely adding ignore patterns.

### 7.6. `compose.yaml` — Database Using Only an Internal Network

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: labdb
      POSTGRES_USER: labuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
      - type: bind
        source: ./sql
        target: /lab/sql
        read_only: true
        bind:
          create_host_path: false
    networks:
      - isolated
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2'
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

networks:
  isolated:
    internal: true

volumes:
  db_data: {}

secrets:
  db_password:
    file: "${DB_PASSWORD_SOURCE:?Choose the environment-specific secret source}"
```

**Observe the design constraints:**

| Part | Constraint |
|---|---|
| No top-level `name` | CLI `-p` determines the project explicitly |
| No `container_name` | Avoids colliding on a fixed container name across projects |
| No `ports` | Does not publish port 5432 on the host |
| `networks.isolated.internal: true` | Container network restricts external connectivity |
| `volumes.db_data: {}` | Compose creates separate project-scoped named volumes |
| `POSTGRES_PASSWORD_FILE` | PostgreSQL reads the password from the secret file |
| Interpolated `db_password.file` | Each run selects its own secret source via `--env-file` |
| Read-only `./sql` bind | Holds sample seed/verify SQL only; never mounts host DB data |
| `pg_isready` | Checks DB connection readiness at startup; does not replace business SQL tests |

**Important:** a separate project **does not stop** someone with Docker Engine privileges from controlling both databases. Never run additional containers with `network_mode: host`, `privileged: true`, external networks, or `docker.sock` mounts that bypass network isolation.

### 7.7. `sql/seed.sql` — Dummy Data with Expected Output

```sql
\set ON_ERROR_STOP on

BEGIN;

CREATE TABLE IF NOT EXISTS public.orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_code TEXT NOT NULL UNIQUE,
    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO public.orders (order_code, amount_cents)
VALUES
    ('ORD-001', 1250),
    ('ORD-002', 4999),
    ('ORD-003', 1499)
ON CONFLICT (order_code) DO NOTHING;

COMMIT;

SELECT COUNT(*) AS row_count,
       SUM(amount_cents) AS total_cents
FROM public.orders;
```

Expected output for the initial seed:

```text
row_count = 3
total_cents = 7748
```

`ON CONFLICT DO NOTHING` prevents re-running the script on the **demo source** from inserting duplicate `order_code` records. It does not replace real schema migrations/versioning.

### 7.8. `sql/verify.sql` — Verification That Exits Non-Zero on Failure

Instead of merely printing numbers and asking you to eyeball them, the verification script actively calls **`RAISE EXCEPTION`** on mismatch:

```sql
\set ON_ERROR_STOP on

DO $verify$
DECLARE
    v_count BIGINT;
    v_total BIGINT;
    v_fingerprint TEXT;
BEGIN
    SELECT COUNT(*),
           COALESCE(SUM(amount_cents), 0),
           STRING_AGG(
               order_code || ':' || amount_cents::TEXT,
               ',' ORDER BY order_code
           )
      INTO v_count, v_total, v_fingerprint
      FROM public.orders;

    IF v_count <> 3 OR v_total <> 7748 THEN
        RAISE EXCEPTION
            'data mismatch: count %, total %', v_count, v_total;
    END IF;

    IF v_fingerprint IS DISTINCT FROM
       'ORD-001:1250,ORD-002:4999,ORD-003:1499' THEN
        RAISE EXCEPTION
            'logical fingerprint mismatch: %', v_fingerprint;
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint c
        JOIN pg_class t ON t.oid = c.conrelid
        WHERE t.relname = 'orders'
          AND c.contype = 'p'
    ) THEN
        RAISE EXCEPTION 'orders primary key missing';
    END IF;

    RAISE NOTICE
        'VERIFY PASS: rows %, total %, fingerprint %',
        v_count, v_total, v_fingerprint;
END
$verify$;
```

`-v ON_ERROR_STOP=1` with `psql` ensures any SQL error exits non-zero, making it suitable to fail CI.

**Limitation:** checking three synthetic records is deterministic, yet **does not represent production data**. In real systems, build assertions from business invariants, key tables/volumes, source reconciliation at backup time, constraints/indexes/sequences, and privileges. Never print fingerprints containing personal data into public logs.

## 8. Step 1 — Preflight: Identify the Exact Engine, Project, and Secrets

### 8.1. Check Docker Context Before Modifying State

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml config --quiet
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml config --quiet
```

On PowerShell, use the equivalent single-line commands:

```powershell
docker compose -p dr-source --env-file ./config/source.env -f compose.yaml config --quiet
docker compose -p dr-verify --env-file ./config/recovery.env -f compose.yaml config --quiet
```

`config --quiet` validates syntax, interpolation, and the model, but **does not** guarantee a restore will avoid production if you are on the wrong Docker context or mount external volumes. Check secret sources, networks, and volumes in the model; **never share raw `config` output publicly** if it contains sensitive values or secrets.

### 8.2. Manual Check Before Critical Commands

Before running `up`, `pg_dump`, and `pg_restore`, confirm:

```text
Docker Engine: test, not production
Working directory: restore-validation-lab
Source project: dr-source
Recovery project: dr-verify
Source secret path: ./secrets/source_password.txt
Recovery secret path: ./secrets/recovery_password.txt
DB name: labdb
DB service name: db
Host DB port: NONE
Named volumes: expected project-scoped names
Network: internal: true
```

If unsure of any item above, **stop state-changing commands** and re-verify. This warning is especially important for `docker cp` and `pg_restore`, which handle artifacts that may contain sensitive data.

## 9. Step 2 — Initialize the Source Database and Seed Data

### 9.1. Start Source Project

On Bash/Zsh:

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml up -d --wait --wait-timeout 120 db
```

On PowerShell:

```powershell
docker compose -p dr-source --env-file ./config/source.env -f compose.yaml up -d --wait --wait-timeout 120 db
```

`--wait` requires a supporting Docker Compose version; on older CLIs, omit `--wait --wait-timeout 120` and watch `docker compose ps` until the DB is healthy.

### 9.2. Run Seed from the Read-Only Mounted SQL File

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml exec -T db \
  psql -U labuser -d labdb -v ON_ERROR_STOP=1 -f /lab/sql/seed.sql
```

PowerShell:

```powershell
docker compose -p dr-source --env-file ./config/source.env -f compose.yaml exec -T db psql -U labuser -d labdb -v ON_ERROR_STOP=1 -f /lab/sql/seed.sql
```

`psql` executes **inside the DB container** over a Unix-domain socket under the official image's local lab configuration. It does **not** expose PostgreSQL on the host. Production systems must use controlled authentication and role models rather than treating this as an out-of-lab grant pattern.

### 9.3. Verify Source Before Backup

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml exec -T db \
  psql -U labuser -d labdb -v ON_ERROR_STOP=1 -f /lab/sql/verify.sql
```

The test must emit a `NOTICE` `VERIFY PASS` and exit 0. If it fails, **do not take a backup only to try restoring it**: fix the seed/test on the demo source first.

Check source status:

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml ps
```

Inspect bounded logs if needed:

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml logs --tail=50 db
```

## 10. Step 3 — Create a Custom Archive Without Corrupting Binary Bytes

### 10.1. Dump to a Temporary File Inside the DB Container

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml exec -T db \
  pg_dump -U labuser -d labdb -Fc -f /tmp/labdb.dump
```

- `-Fc`: custom-format archive for `pg_restore`.
- `-f /tmp/labdb.dump`: writes directly to a file inside the demo container, **not** streaming binary bytes over stdout.
- `pg_dump` uses a database-consistent snapshot per PostgreSQL semantics; it does not include cluster globals or external storage.
- `/tmp` here is **temporary** container storage. Recreating the container can lose this file, so copy it to backup storage before proceeding.

### 10.2. Inspect the Archive TOC at Source

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml exec -T db \
  pg_restore --list /tmp/labdb.dump
```

You should see entries for table `public.orders`, TABLE DATA, and constraints/sequences. Listing the TOC confirms expected archive structure, though it **does not prove every data byte and permission will restore**.

If `pg_dump` or `pg_restore --list` exits non-zero, **stop** and resolve the root cause. Do not copy a broken file to recovery and try `--clean`.

### 10.3. Copy the Binary from the Docker Container to Host via `docker cp`

**Bash/Zsh:**

```bash
source_id="$(docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml ps -q db)"

# Confirm source_id is non-empty before copying.
printf 'Source container id: %s\n' "$source_id"

docker cp "${source_id}:/tmp/labdb.dump" ./backups/labdb.dump
```

**PowerShell:**

```powershell
$sourceId = docker compose -p dr-source --env-file ./config/source.env -f compose.yaml ps -q db
Write-Output "Source container id: $sourceId"
docker cp "${sourceId}:/tmp/labdb.dump" "./backups/labdb.dump"
```

Use the actual container ID returned; if the variable is empty, **do not run `docker cp`**.

**Why not use `pg_dump -Fc > backup.dump` as the primary step?** In some environments—notably Windows PowerShell 5.1—redirecting binary output through PowerShell can alter encoding/bytes and corrupt the archive. `docker cp` transfers the binary file directly via the Docker API without passing through a text pipeline.

Once copied and verified, you can remove the temporary file **inside the demo source container** if no longer needed:

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml exec -T db rm -f /tmp/labdb.dump
```

**Do not** delete `./backups/labdb.dump` just because you cleaned `/tmp` inside the container. In production, send backups to storage with **encryption, access controls, retention, and off-site copies**.

### 10.4. Verify Checksum and Record Manifest

On Linux/macOS Bash:

```bash
sha256sum ./backups/labdb.dump
```

On PowerShell:

```powershell
Get-FileHash -Path ./backups/labdb.dump -Algorithm SHA256
```

Record the output in the drill report or protected manifest, for example:

```text
artifact: backups/labdb.dump
format: pg_dump custom (-Fc)
source_project: dr-source
source_database: labdb
postgres_major: 17
backup_completed_utc: <actual measured timestamp>
sha256: <value from SHA-256 tool>
size_bytes: <actual file size>
dump_exit_code: 0
catalog_check: pg_restore --list exit 0
data_classification: synthetic
operator: <operator>
```

This is a **template to populate with real measurements**, not pre-measured results. Hashes detect file corruption/tampering in storage or transit; they **do not** prove SQL contents are valid or free of sensitive data.

**Rule:** when receiving a backup from someone else, compare its checksum against a manifest from a trusted source. Hashing a file and confirming “it matches itself” proves neither provenance nor transit integrity.

## 11. Step 4 — Initialize the Recovery Project with a New Volume

### 11.1. Start the Separate Target

**Bash/Zsh:**

```bash
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml up -d --wait --wait-timeout 120 db
```

**PowerShell:**

```powershell
docker compose -p dr-verify --env-file ./config/recovery.env -f compose.yaml up -d --wait --wait-timeout 120 db
```

Both source and recovery use service name `db` inside their respective projects, yet Compose creates **distinct** containers, networks, and volumes. The recovery password differs from source and the DB exposes no host port.

### 11.2. Compare Both Projects Explicitly Before Restore

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml ps

docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml ps
```

Capture container IDs to avoid copying to the wrong container:

**Bash/Zsh:**

```bash
source_id="$(docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml ps -q db)"
target_id="$(docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml ps -q db)"
printf 'source=%s\ntarget=%s\n' "$source_id" "$target_id"
```

**PowerShell:**

```powershell
$sourceId = docker compose -p dr-source --env-file ./config/source.env -f compose.yaml ps -q db
$targetId = docker compose -p dr-verify --env-file ./config/recovery.env -f compose.yaml ps -q db
Write-Output "source=$sourceId"
Write-Output "target=$targetId"
```

If both IDs match, either is empty, or you cannot confirm the right Engine/project, **do not restore**. That indicates a target selection error.

### 11.3. Verify Volume and Network Isolation

```bash
docker volume ls --filter label=com.docker.compose.project=dr-source
docker volume ls --filter label=com.docker.compose.project=dr-verify

docker network ls --filter label=com.docker.compose.project=dr-source
docker network ls --filter label=com.docker.compose.project=dr-verify
```

Typical names:

```text
dr-source_db_data       dr-source_isolated
dr-verify_db_data       dr-verify_isolated
```

Actual names are generated by Compose/Engine and may vary by version or configuration. What matters is that they **do not share the same volume/network resource ID** and have no accidental `external: true` or fixed `name:`.

To inspect target mounts:

**Bash/Zsh:**

```bash
docker inspect "$target_id" --format '{{json .Mounts}}'
```

**PowerShell:**

```powershell
docker inspect $targetId --format '{{json .Mounts}}'
```

Docker Inspect can reveal sensitive mount paths and metadata. Never paste raw inspect JSON into public documentation when working with production backups.

### 11.4. Confirm the Recovery Database Is Empty

```bash
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml exec -T db \
  psql -U labuser -d labdb -tAc \
  "SELECT COUNT(*) FROM pg_catalog.pg_tables WHERE schemaname='public';"
```

Expected result is `0` because `dr-verify` uses a freshly created volume with an empty `labdb` database.

If non-zero, **do not proceed with restore** until you verify whether it is valid data that must be protected. Never run `dropdb`/`--clean` reflexively. Create a **brand-new named** recovery project/volume after confirming it will not impact existing data.

## 12. Step 5 — Transfer the Artifact and Restore Only into Target

### 12.1. Copy the Archive to the Target Container Without Touching Source

**Bash/Zsh:**

```bash
# target_id was verified in the previous step.
docker cp ./backups/labdb.dump "${target_id}:/tmp/labdb.dump"
```

**PowerShell:**

```powershell
docker cp "./backups/labdb.dump" "${targetId}:/tmp/labdb.dump"
```

Never pass the source ID as the target argument. The temporary file resides in `/tmp` of container `dr-verify`; it is not the database volume.

### 12.2. List the Archive TOC Inside the Target Container

```bash
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml exec -T db \
  pg_restore --list /tmp/labdb.dump
```

If this command fails, do not attempt restore. Compare the host artifact's checksum against the received copy. On `postgres:17-alpine`, BusyBox typically provides `sha256sum`:

```bash
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml exec -T db \
  sha256sum /tmp/labdb.dump
```

Compare the hash **inside target** with the hash recorded on the host. If they differ, check artifact transfer, permissions, and paths; never accept a file simply because `pg_restore --list` read a few entries.

### 12.3. Restore into `labdb` of the Recovery Project

```bash
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml exec -T db \
  pg_restore \
    --no-owner \
    --no-privileges \
    --exit-on-error \
    --single-transaction \
    --dbname=labdb \
    --username=labuser \
    /tmp/labdb.dump
```

On **PowerShell**, write the entire command on one line:

```powershell
docker compose -p dr-verify --env-file ./config/recovery.env -f compose.yaml exec -T db pg_restore --no-owner --no-privileges --exit-on-error --single-transaction --dbname=labdb --username=labuser /tmp/labdb.dump
```

Key flags:

- `pg_restore` executes the custom archive contents against **database `labdb` inside `dr-verify`**.
- `--no-owner`: skips applying source ownership.
- `--no-privileges`: skips applying GRANT/REVOKE statements from source.
- `--exit-on-error`: refuses to continue silently when an SQL statement fails.
- `--single-transaction`: for compatible archives/operations in the lab, either commits the entire restore or rolls back on error. This flag implies `--exit-on-error`.
- **Do not** use `--clean`: target was created empty, so there is no reason to drop existing objects.
- **Do not** use `--create`: do not switch target databases beyond verified `labdb`.
- **Do not** combine `--jobs` with `--single-transaction`, as PostgreSQL forbids combining them.

**Important:** `--no-owner`/`--no-privileges` **do not make a backup harmless**. Dumps from untrusted sources can contain functions or SQL with side effects that execute code on restore. Only restore authorized archives onto isolated targets with egress disabled and without production superuser privileges.

### 12.4. Do Not Overwrite-Retry If the First Restore Fails

If `pg_restore` returns non-zero:

1. Preserve logs, exit codes, and the list of errors.
2. Check the archive checksum, PostgreSQL/extension compatibility, permissions, and target emptiness.
3. Do not add `--clean` just to “make the errors go away.”
4. If the target was modified by other actions, create a **fresh** DR project/volume.
5. Re-run only after the root cause is fixed and the target is confirmed empty/clean.

Specifically: never restore onto `dr-source` to “test whether the file works.” That can overwrite source data.

## 13. Step 6 — Verify Data and Structure After Restore

### 13.1. Run `verify.sql` on Recovery

**Bash/Zsh:**

```bash
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml exec -T db \
  psql -U labuser -d labdb -v ON_ERROR_STOP=1 -f /lab/sql/verify.sql
```

**PowerShell:**

```powershell
docker compose -p dr-verify --env-file ./config/recovery.env -f compose.yaml exec -T db psql -U labuser -d labdb -v ON_ERROR_STOP=1 -f /lab/sql/verify.sql
```

Expected:

```text
NOTICE: VERIFY PASS: rows 3, total 7748, fingerprint ORD-001:1250,ORD-002:4999,ORD-003:1499
```

If count, total, fingerprint, or primary key mismatches, the script raises an SQL error and `psql` exits non-zero. In CI, treat that result as **FAIL**, rather than merely grepping for “3 rows” in logs.

### 13.2. Verify Sequences Do Not Collide Without Altering Target Data

You can run an insert test **inside a rolled-back transaction** on the recovery DB:

```bash
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml exec -T db \
  psql -U labuser -d labdb -v ON_ERROR_STOP=1 \
  -c "BEGIN; INSERT INTO public.orders (order_code, amount_cents) VALUES ('VERIFY-TRANSIENT', 100); ROLLBACK;"
```

This verifies the table, constraints, and sequence allow inserting new rows under lab rules, then rolls back the row. **Note that PostgreSQL sequences do not roll back allocated sequence values**, so the sequence advances by one; this is why you never run such a test on source or production databases to “cross-check.”

For strict read-only checks, you can inspect `pg_get_serial_sequence`, `max(id)`, and sequence/constraint catalog metadata, though **read queries do not fully substitute for an insert smoke test** in write-authorized test environments.

### 13.3. Verify Source Data Was Untouched

After restore, re-run verification on **dr-source**:

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml exec -T db \
  psql -U labuser -d labdb -v ON_ERROR_STOP=1 -f /lab/sql/verify.sql
```

Nothing in the lab modifies source during the restore phase; re-verifying source and confirming distinct IDs/volumes provides required evidence for the drill report.

**Do not** verify independence merely by running `docker compose ps`: a container being `Up` does not prove tables and rows are intact.

### 13.4. Separate Checks Across Every Layer

```mermaid
flowchart TD
    Archive["Archive SHA-256 + TOC"]
    DB["pg_restore exit 0"]
    Schema["Tables, constraints, sequences"]
    Data["3 rows, sum=7748,<br/>fingerprint matches"]
    Source["Source unmodified"]
    App["Isolated application smoke test"]
    Exit["PASS/FAIL report"]
    Archive --> DB --> Schema --> Data --> Source --> App --> Exit
```

**A backup that passes at the DB layer yet fails at the app layer** still requires remediation. For instance, a newer app version might expect a missing column, lack an extension, lack role privileges, have incompatible migrations, or send emails/webhooks to production.

Because this lab does not run a full business app, **only claim DB logic/metadata were verified**, not that the entire application meets production RTO.

## 14. Step 7 — File a Repeatable Recovery Report

Sample technical report template:

```text
DR exercise id: dr-postgres-demo-001
Operator: <enter operator>
Executed at UTC: <enter actual timestamp>

SOURCE:
  Compose project: dr-source
  Docker context/Engine: <verified value>
  DB service: db
  Postgres major: 17
  DB name: labdb
  Source logical data baseline: 3 rows, 7748 cents

BACKUP:
  File: backups/labdb.dump
  Format: pg_dump custom (-Fc)
  Created UTC: <actual timestamp>
  SHA-256: <actual hash>
  Size bytes: <actual size>
  Catalog readable: PASS/FAIL

RESTORE TARGET:
  Compose project: dr-verify
  Docker context/Engine: <verified value>
  Network: internal, separate project
  DB volume ID/name: <actual value>
  Target password source: DIFFERENT FROM SOURCE
  Host port exposure: NONE
  Target empty before restore: PASS/FAIL

VERIFICATION:
  pg_restore exit code: <actual code>
  verify.sql assertions: PASS/FAIL
  Source verified unchanged: PASS/FAIL
  App smoke tests: NOT IN THIS LAB / actual result
  Isolation and side effect review: PASS/FAIL
  Restore duration: <actual measurement>
  Verification duration: <actual measurement>
  RPO/RTO assessment: <based on SLA and artifact age>
  Overall: PASS/FAIL

EVIDENCE:
  Backup manifest/hash location: <protected path>
  Logs/CI run: <authorized ID>
  Known limitations: <extensions, roles, external files...>
  Owner/sign-off: <approver>
```

Never fill in `PASS` without actually running the checks. Data classification and report viewing rights must be controlled; even table names, customer identifiers, or hostnames can be sensitive.

### 14.1. Measure with a Real Clock, Do Not Guess

During CI or manual drills, record:

- When target preparation began.
- When target became healthy.
- `pg_restore` start/end timestamps and exit code.
- When SQL/app verification completed.
- When the environment could serve synthetic requests if an app is present.
- Total duration and bottlenecks (image pulls, disk I/O, extension installs, SQL verification, manual approvals).

Timings from a few-kilobyte lab **do not extrapolate linearly** to multi-terabyte databases or multiple external services. In production, test at representative size, load, and complexity.

## 15. Verify Isolation by Behavior, Not Just by Name

### 15.1. No Host Port Does Not Mean Every Connection Path Is Blocked

Omitting `ports` means PostgreSQL is not published to the host by this Compose service. However:

- Containers on the same network can still connect to the DB.
- A Docker Engine administrator can `exec` into the DB.
- Another privileged container can attach networks or mounts per its privileges.
- External/host services still have separate boundaries that must be managed.

An `internal: true` network limits external connectivity through that network; it **does not replace** firewalls, VPC isolation, egress policies, least privilege, and auditing for production restores.

### 15.2. Two Projects on the Same Docker Engine Share Physical Resources

`dr-source` and `dr-verify` consume the same CPU, RAM, disk I/O, and disk space of the Docker host/VM. Heavy restores can slow down source even though they **never write to source's volume**.

For production, run restore drills on a separate Engine/VM to avoid contending on I/O, cgroup memory, disk, and network. If forced to share a test host, apply resource quotas and schedule windows carefully.

### 15.3. Distinguish Network/Volume Names from IDs

Do not look solely at the string `dr-source_db_data`; with `external` or `name` settings, two services can mount the same differently named volume.

Check:

- Does the Compose model specify `external: true`, `name:`, or hardcoded bind mounts?
- `docker inspect <containerID> .Mounts`: what is the mount source?
- `docker volume inspect`: do labels, name, driver, and mountpoint match expectations?
- `docker network inspect`: which containers are attached?
- Are both projects' Docker contexts pointing where intended?

If both share a volume ID or raw PGDATA path, **halt recovery** and redesign the isolated target.

### 15.4. Credentials and Data Masking

Even though `dr-verify` uses a different password in the lab, the **dump contents** still reflect source data. If the dump comes from production, it may hold:

- Emails, phone numbers, addresses, or PII.
- Payment tokens, sessions, or API keys mistakenly stored in the DB.
- Contractually or legally regulated business data.
- Callback/webhook endpoints stored in data tables.
- Records capable of triggering jobs as soon as the app starts.

A safe solution requires **source data approval**, masking/anonymization policies, and egress isolation **before** allowing apps/workers to start against restored data. Masking after restore does not make the staging repository safe if unauthorized users or outbound paths already exist.

## 16. Common Pitfalls in Restore Drills

| Symptom | Possible Cause | Check / Action |
|---|---|---|
| `config --quiet` reports missing `DB_PASSWORD_SOURCE` | Forgot `--env-file` or wrong key | Pass the right secret source file for the project |
| Recovery project uses source volume | Wrong `-p`, `external`/named volume, or PGDATA bind | Halt restore, inspect Mounts, create a fresh target |
| `docker compose ps` shows only one DB | Wrong project/context or recovery not started | Run `ps -a` on both `dr-source` and `dr-verify` |
| Recovery DB fails to become healthy | Image pull, password file, init/volume permissions | Inspect DB/healthcheck logs, secret source, Engine |
| `pg_isready` healthy yet `psql` fails | Probe does not verify app credentials/queries | Run real `psql` and check DB/roles |
| `pg_dump` exits non-zero | Permissions, disk, DB connection, version mismatch | Keep stderr, fix source/tool, never copy partial files |
| `pg_restore --list` fails | Corrupt archive, wrong format, altered bytes | Check checksum, provenance, format/client version |
| Binary dump corrupted after PowerShell redirection | Text pipeline encoding (especially Windows PowerShell 5.1) | Use `pg_dump -f` inside container + `docker cp` |
| Copy to target fails | Wrong container ID, target stopped, low disk | Verify `target_id`, disk space, and artifact |
| `pg_restore` reports `relation already exists` | Target non-empty or previously restored | Do not pass `--clean`; use a fresh DR DB/project |
| `pg_restore` reports missing role | Archive contains owner/ACL roles absent on target | Use `--no-owner --no-privileges` when appropriate; design separate roles |
| Missing extension | Target lacks extension or matching version | Prepare compatible image/extensions and approve pre-restore |
| Restore succeeds yet verify FAILS | Missing data, wrong backup timestamp/schema, bad expectations | Check manifest, baseline, and SQL assertions |
| Source has more rows than backup | Writes occurred after snapshot point | Compare against backup timestamp/RPO, not live source |
| Insert test leaves sequence gap | Sequences do not roll back | Run only on recovery; document side effect |
| Restored API sends real webhooks | Egress/feature flags left unblocked | Stop apps/workers, isolate Engine/network, mask and disable outbound |
| `down -v` lost data | Removed named volumes | Use plain `down` when keeping data; follow backup/restore policy |
| Slow restore impacts source | Both projects share host CPU/I/O | Move DR drills to a separate Engine/VM |
| Checksum matches yet data is wrong | File intact, but backup scope or creation was flawed | SQL/app verification and backup policy |
| Missing RTO proof | Timed only `pg_restore` | Measure provisioning, permissions, app smoke, approvals |
| Docker logs vanish after cleanup | Container removed without log retention | Collect logs/manifests before cleanup |
| PostgreSQL data raw-copied while running | Inconsistent physical copy | Use logical dumps or standard physical backup/WAL |

### 16.1. Least-Destructive Diagnostic Commands

```bash
docker context show
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml ps -a
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml ps -a
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml logs --tail=100 db
docker volume ls --filter label=com.docker.compose.project=dr-verify
docker network ls --filter label=com.docker.compose.project=dr-verify
```

If `pg_restore` fails, **do not** immediately run destructive commands such as `docker volume rm`, `docker compose down -v`, or `pg_restore --clean`. Inspect the failure before modifying the environment.

## 17. Safely Handling Failures During Drills

### 17.1. When the Backup Is Corrupt

Suppose transferring the archive through a text tool broke the checksum:

1. **Do not** restore that file.
2. Compare SHA-256 against the source manifest.
3. Run `pg_restore --list` only to assess format/readability—never as a checksum replacement.
4. Re-fetch the archive from the trusted source/backup repository.
5. Record FAIL in the drill report if no valid backup is obtainable within the RTO target.

Never edit production archives directly or relax `pg_restore` flags to ignore errors.

### 17.2. When the Target Already Contains Data

If querying `dr-verify` public table count returns non-zero before restore:

1. Verify you selected the right project and volume.
2. Check whether it is an earlier restore whose evidence must be preserved.
3. To run a fresh test, use a **newly named DR project** after confirming no external resources are shared.
4. Never pass `--clean` to wipe objects out of impatience.

In CI jobs, failing the pipeline when the target is non-empty is far safer than uncontrolled database wiping.

### 17.3. When `verify.sql` Reports Data Mismatch

Do not edit `verify.sql` to force a “fake PASS.” Investigate:

- Was the backup taken before or after seed/migrations?
- Did test data change during the dump?
- Did restore skip tables or filter schemas/data?
- Were `pg_restore` errors ignored due to missing `--exit-on-error`?
- Does the query baseline match the snapshot timestamp?
- Was the wrong project/DB/role targeted?

Fix the procedure or test **against approved requirements**, never lower acceptance criteria after seeing a failure.

## 18. Cleaning Up Target Without Touching Source

### 18.1. Recovery Project Cleanup

Once results and required evidence are saved:

```bash
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml down
```

This stops and removes containers/networks belonging to `dr-verify`; named volume `dr-verify_db_data` is normally preserved.

Verify source:

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml ps
```

Source `dr-source` and backup artifacts in `./backups` are unaffected by running `down` on the recovery project.

### 18.2. Recovery Data Can Be Sensitive — Plan Retention and Deletion

`down` keeps named volumes, so it is **not a method for scrubbing sensitive data**. In production-grade DR tests, establish a policy to purge temporary copies on schedule after verifying project/volume identity and obtaining approvals if needed.

However, **never make `down -v` the default cleanup command in tutorials** because operators might point at the wrong Engine, project, or volume holding needed data. When lab volumes must be removed, verify volume IDs, backups/evidence, and scope first, and have an authorized principal run it.

### 18.3. Do Not Equate Cleanup with Rollback

Application rollback is not deleting the database. If recovery fails, `down -v` merely destroys the target copy you may need for debugging without fixing the source backup. Separate three actions:

- **Stop DR processes** on failure.
- **Preserve evidence** per retention and access rules.
- **Delete temporary data** once approved, targeting the exact verified volume.

In all cases, never delete `dr-source` volumes just to “clean up the recovery environment.”

## 19. From Lab to Recurring Drills and CI

### 19.1. Why Drill Repeatedly?

One successful restore today does not guarantee tomorrow's backup is complete. Changes that can break recovery include:

- Upgraded PostgreSQL major versions or extensions.
- Changed dump formats, compression, encryption, or repositories.
- Schema/migrations introducing new tables or roles.
- Data growth pushing restore duration beyond RTO.
- Modified secret files, roles, permissions, or images.
- Forgotten dependencies outside the DB such as object storage, queues, or credentials.
- CI jobs pruning the wrong volumes or failing to retain logs.

Drill frequency depends on data criticality and organizational policy. Recurring tests must use **fresh isolated targets and fail-fast automated checks**, never running against production.

### 19.2. A Minimal DR Verification Pipeline

```mermaid
flowchart TD
    Trigger["Approved Cron/CI"]
    Fetch["Fetch backup + manifest<br/>from trusted store"]
    Check["Check SHA256, version,<br/>data classification policy"]
    New["Provision empty isolated<br/>Engine/project target"]
    Restore["pg_restore --exit-on-error"]
    Assert["SQL constraints + counts<br/>safe app smoke test"]
    Log["Record RPO/RTO/evidence<br/>PASS/FAIL"]
    Clean["Cleanup per retention<br/>without touching source"]
    Trigger --> Fetch --> Check --> New --> Restore --> Assert --> Log --> Clean
```

CI must separate backup-read and restore-write credentials. Artifacts may need **decryption in an authorized environment** followed by policy-compliant plaintext cleanup. With physical/PITR snapshots, tooling differs while acceptance logic stays the same: accurate data, working service, within RTO, and zero side effects.

### 19.3. Quality Criteria for the Runbook Itself

- Commands explicitly specify the Docker context/Engine and project.
- No production passwords or tokens appear in YAML, logs, or examples.
- No hardcoded external volumes or host PGDATA bind mounts.
- Pre-restore checks verify the target is **empty and distinct from source**.
- Checksum and format validation run before import.
- SQL/app assertions return meaningful exit codes.
- Log and timing collection is built in.
- Safe cleanup and retention policies are defined.
- Escalation and fallback steps exist when backup or restore FAILS.
- Drill schedule aligns with SLAs and named accountable owners.

## 20. Checklist Before and After Every Restore Drill

### Before Accepting a Backup

1. Verify backup origin, timestamp, checksum, and data classification.
2. Define target RPO/RTO to evaluate—never promise unmeasured numbers.
3. Know whether the archive is a logical dump, snapshot, or WAL/PITR.
4. Verify PostgreSQL version and extension compatibility.
5. Ensure authorization for handling sensitive data is approved.

### Before Restoring

6. Confirm the test Docker context/Engine; never point at production.
7. Confirm DR `-p` project **differs from source**.
8. Verify volumes, networks, and secrets are not shared or `external`.
9. Do not publish PostgreSQL host ports; block outbound side effects.
10. Ensure target is fresh and empty; inspect mounts before import.
11. Verify archive SHA-256 against the source manifest.
12. Run `pg_restore --list`, without treating it as full verification.
13. Never run `--clean`, `dropdb`, or `down -v` recklessly.
14. Record source/target IDs and exact executed commands.

### After Restoring

15. Check `pg_restore` exit code; do not ignore SQL errors.
16. Verify schema, constraints, row counts, totals, and fingerprint.
17. Where appropriate, run a controlled rollback-wrapped insert/read test on target.
18. Verify the app starts without emitting external side effects.
19. Confirm the source DB was untouched.
20. Record timings, versions, limitations, and PASS/FAIL.
21. Store evidence securely without printing secrets/PII.
22. Clean up only the DR project and handle volumes per retention—never delete source.
23. Repeat drills on schedule and after major/schema changes.

## 21. Self-Check Exercises

### Q1 — Does having a dump mean recovery works?

A backup job exited 0 and `labdb.dump` exists. Is that enough to confirm the recovery plan?

**Answer:** No. You must verify checksums/provenance, restore to an isolated target, assert data/schemas/roles, and smoke-test the application against RPO/RTO.

### Q2 — Is using the same service name across two projects dangerous?

Both `dr-source` and `dr-verify` have a `db` service. Do they automatically share containers and named volumes?

**Answer:** Not if the model avoids hardcoding shared resources. Compose project names isolate containers, networks, and volumes per project. Still, inspect `external`/`name`/bind mounts and the actual Engine.

### Q3 — Why isn't an internal network an air gap?

The recovery network sets `internal: true`. Can it be treated as an absolute production-security boundary?

**Answer:** No. It restricts external connectivity on that network, but Docker Engine administrators and the host still wield broad control. Sensitive data requires separate Engines/VMs/VPCs and access/egress controls.

### Q4 — Is `pg_restore --list` enough?

`pg_restore --list` displays the expected tables. Does that prove every record restores intact?

**Answer:** No. It only reads the archive TOC; you must actually restore, run data/schema assertions, and check SQL errors.

### Q5 — Why use `docker cp` instead of piping binary data?

A Windows PowerShell 5.1 user ran `pg_dump -Fc > backup.dump`, and `pg_restore` then reported an invalid archive. What is the likely cause?

**Answer:** Legacy PowerShell can alter bytes when redirecting native output through its text pipeline. Use `pg_dump -f` inside the container and `docker cp` to preserve binary integrity.

### Q6 — Does a single-DB dump include instance-wide roles?

Does `pg_dump -Fc -d labdb` guarantee all PostgreSQL roles and global settings are included?

**Answer:** No. Single-DB `pg_dump` does not replace `pg_dumpall --globals-only` or cluster backups. Inventory the exact scope and plan global-object recovery.

### Q7 — Should we copy a running PGDATA directory?

You want to `docker cp` `/var/lib/postgresql/data` from an active DB and treat it as a consistent physical backup. Is that valid?

**Answer:** No. Use PostgreSQL/storage-supported physical backups/snapshots/WAL, or logical `pg_dump` depending on goals.

### Q8 — Target already has tables; should we pass `--clean`?

The recovery DB has table `orders`, and `pg_restore` reports a duplicate error. Is adding `--clean` the fastest safe fix?

**Answer:** No. First verify you chose the right target and volume. Use a fresh empty DR project/DB rather than dropping unverified objects.

### Q9 — OOM during a large restore

A 200 GB restore hits OOM under strict memory/disk limits. Should you increase RAM on the production DB to run drills on the same host?

**Answer:** Not reflexively. Move DR tests to a dedicated Engine, size memory/disk/I/O, tune restore strategy/compression/parallelism, and set proper cgroup limits. Never let drills impact source.

### Q10 — Why don't checksums replace SQL assertions?

The target's SHA-256 matches the source manifest. Does that guarantee monetary totals in the DB meet business rules?

**Answer:** No. Hashes prove bytes transferred/stored match a trusted manifest, not that the archive holds valid data/scope or that the app works.

### Q11 — Source has 10,100 rows; backup has 10,000

Live source processed 100 more orders after the snapshot timestamp. Restore yields 10,000 orders. Is the restore broken?

**Answer:** No. Compare counts against the **backup timestamp/RPO** and its baseline, not live source later.

### Q12 — Sequences do not roll back

You insert a test row inside `BEGIN ... ROLLBACK` on the recovery DB. The row disappears, yet the sequence incremented. Is that abnormal?

**Answer:** No. PostgreSQL sequence allocations do not roll back with transactions. Run such tests only on isolated targets, never as a “check” on source.

### Q13 — Why avoid restoring production dumps onto a dev laptop?

A dump contains emails, tokens, and customer data. Should you copy it straight onto a personal laptop just to test restore?

**Answer:** Not without authorization and data controls. Use an approved environment with encryption, access controls, masking/anonymization, egress isolation, and retention.

### Q14 — Backup succeeds, then the app sends webhooks

After restoring into `dr-verify`, the test app fires real emails/webhooks to production endpoints. Does this satisfy isolation?

**Answer:** No. Disable external side effects, use mock endpoints or network egress policies, segregate credentials, and verify before starting the app.

### Q15 — Why use `--no-owner`/`--no-privileges`?

You restore a source dump containing roles absent on target. What do these two flags do?

**Answer:** `--no-owner` skips source ownership; `--no-privileges` skips source GRANT/REVOKE. They help load data under an authorized target role, without making an archive inherently safe or recreating full app roles.

### Q16 — Does cleaning up `dr-verify` stop source?

You run `docker compose -p dr-verify ... down`. Under the lab model, does that stop `dr-source`?

**Answer:** No. The command targets the recovery project and leaves source intact; still verify the Engine/project and ensure no external resources are shared.

### Q17 — Does `down` delete restored data?

You run `docker compose ... down` and see DR containers disappear. Is the named volume guaranteed deleted?

**Answer:** No. `down` normally keeps named volumes; purging sensitive data requires explicit retention and deleting the verified volume ID when authorized. `down -v` can delete volumes and is not used by default.

### Q18 — 30-minute RTO target

A restore job takes 18 minutes, and the app needs 20 more minutes for migrations and verification, excluding approvals/traffic cutover. Does this prove a 30-minute RTO?

**Answer:** No. RTO includes everything until the service reaches its defined recovery level, not just `pg_restore` time. Total steps already take at least 38 minutes.

---

## References

- [Docker Docs — Project names and Compose resource isolation](https://docs.docker.com/compose/how-tos/project-name/)
- [Docker Docs — Compose networks: internal, external, and name](https://docs.docker.com/reference/compose-file/networks/)
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Volumes: persistent data and lifecycles](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — docker compose up and --wait](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — docker cp preserving files via Docker API](https://docs.docker.com/reference/cli/docker/container/cp/)
- [Docker Docs — docker compose exec](https://docs.docker.com/reference/cli/docker/compose/exec/)
- [PostgreSQL Docs — pg_dump, custom archives, and consistency](https://www.postgresql.org/docs/17/app-pgdump.html)
- [PostgreSQL Docs — pg_restore: --list, --single-transaction, --no-owner, --no-acl](https://www.postgresql.org/docs/17/app-pgrestore.html)
- [PostgreSQL Docs — psql and ON_ERROR_STOP](https://www.postgresql.org/docs/17/app-psql.html)
- [PostgreSQL Docs — pg_dumpall for global objects](https://www.postgresql.org/docs/17/app-pg-dumpall.html)
- [PostgreSQL Docs — Continuous archiving and point-in-time recovery (PITR)](https://www.postgresql.org/docs/17/continuous-archiving.html)
- [PostgreSQL Docs — SQL functions, constraints, and transactions](https://www.postgresql.org/docs/17/sql.html)

**Remember:** to prove a Docker Compose backup is genuinely usable, **test restoring it into an isolated environment** with a distinct project, Engine, volume, network, and credentials. For PostgreSQL, use `pg_dump -Fc` to build the archive, `docker cp` to preserve binary bytes across shells, verify SHA-256 and TOC, and run `pg_restore --no-owner --no-privileges --exit-on-error --single-transaction` into a **fresh, empty** target DB. Never treat exit code 0 as enough: verify schema, constraints, data, application readiness, and that source remained untouched, recording measured RPO/RTO and the drill report. For production data, enforce approvals, protect sensitive fields, and block side effects, because **a Compose project and internal network are not an absolute security air gap**. Never use `--clean` or `down -v` to fix a wrong target.
