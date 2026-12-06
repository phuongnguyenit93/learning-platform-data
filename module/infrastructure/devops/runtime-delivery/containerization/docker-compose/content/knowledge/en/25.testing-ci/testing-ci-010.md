# Preventing Tests from Accidentally Touching Real Environment Data or Services

In Docker Compose, a test command can be syntactically valid yet hit the wrong system. For example, `docker compose run --rm tests` starts a test container successfully while `DATABASE_URL` points at a shared staging database; `docker compose down --volumes` runs against the wrong project and wipes a volume holding critical data; or a CI pipeline picks up the production Docker context and deploys a test stack onto a real daemon. Reporting `healthy` or exiting `0` never proves tests were **safely isolated**.

This mistake carries severe impact because tests often **actively write, modify, or delete data**: creating temporary tables, seeding fixtures, altering roles, purging queues, calling email APIs, or deleting object storage. If an endpoint, credential, or resource is accidentally shared, an apparently harmless test can destroy data or trigger real business side effects.

This lesson belongs to the **Testing and CI** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The goal is designing defense-in-depth protections so reproducible development/integration test stacks **never touch real environment resources**: verifying the Docker context/daemon, isolating Compose projects and named volumes, using internal networks, blocking outbound misconfiguration, supplying dedicated test credentials, verifying database identity before any write, restricting privileges, and scoping cleanup. You will practice on a local PostgreSQL Compose stack with a one-off `psql` smoke test container.

> **Safety rule:** Every create/delete command in this lesson is strictly for test projects you own. Never run them against a Docker daemon, volume, database, network, or account used by a real system. Hostnames, passwords, and sample data below are for lab use only. STEP 4 authors instructional content; no live Docker execution results are claimed.

## 1. "Test Isolation" Must Guard the Entire Path to the Target

A request from a test can traverse several layers:

```text
CI runner / developer laptop
     │ Docker CLI and DOCKER_HOST / DOCKER_CONTEXT variables
     ▼
Selected Docker daemon
     │
     ├── Compose project name (containers/networks/volumes)
     │       │
     │       ├── test runner container
     │       │       │ network / DNS / env / secrets
     │       │       ▼
     │       │    target database or service
     │       │       │
     │       │       ▼
     │       │    data, queue, API, storage
     │       │
     │       └── named volume / bind mount
     │
     └── OTHER projects on the same daemon
             (which may hold real data)
```

Risk must be blocked at **every layer**. A project name prefixed `qa-` is useless if the container still receives production's `DATABASE_URL`. A private network is useless if the test runner mounts the Docker socket or carries cloud credentials capable of deleting real resources. A database named `test_db` is unsafe if it lives on the production server and the test account holds broad privileges.

| Layer | Typical mistake | Required safeguard |
| --- | --- | --- |
| Docker endpoint | CLI points at a production daemon | Verify Docker context, endpoint, and daemon identity; prefer dedicated test runners/daemons |
| Compose project | Multiple jobs share `-p`, colliding on containers/volumes | Unique project name per job; never use production names |
| Network | Test reaches real service URLs/hostnames | Dedicated test network; never join external production networks; restrict egress |
| Storage | `external: true` or `volumes.name` matches a real volume | Test-project-owned named volumes; never share fixed external resources |
| Credentials | Loads `.env.production`, cloud tokens, or real DB passwords | Low-privilege test-only secrets; never grant production credentials to CI test jobs |
| App endpoints | `DATABASE_URL`, `REDIS_URL`, `S3_BUCKET` mispointed | Target allowlist, fail-closed guards, identity verification before writes |
| Test data | Runs `DROP`, `TRUNCATE`, or seeds against user data | Dedicated test schemas/DBs, reproducible fixtures; backups where relevant |
| Cleanup | `down -v`/prune targets the wrong project or daemon | Remove only job-owned resources after verifying scope |

**Defense in depth:** Each control mitigates one failure class; no single control replaces the rest. In particular, Docker Compose is a container orchestration tool and **does not automatically create a complete egress security sandbox**.

## 2. Identifying the Docker Context and Daemon Before Running

### `docker context show` Is Only the First Step

Before any `up`, `run`, or data-removal command, inspect:

```bash
docker context show
docker context inspect "$(docker context show)" \
  --format '{{json .Endpoints.docker.Host}}'
docker info --format '{{.Name}}'
docker compose version
```

These commands identify the **active context**, its configured endpoint, and the connected daemon's name. With Docker Desktop, Docker Engine may run inside a VM; in CI, the CLI may target a remote daemon or Docker-in-Docker. **Never infer from your laptop hostname or working directory that the Docker daemon is local.**

Also check override sources:

- `DOCKER_HOST` can redirect the Docker endpoint away from the default context depending on how the CLI is invoked.
- `DOCKER_CONTEXT` or `docker --context ...` switches contexts; CLI options and environment variables follow precedence rules.
- `docker compose --project-directory`, `COMPOSE_FILE`, and multiple `-f` flags can load a different Compose model than expected.
- `COMPOSE_PROJECT_NAME` or `-p` changes project resource identity; verify the **effective** value.

In reliable pipelines, runners should use a **dedicated test-only daemon**, without tokens capable of controlling production Docker hosts. Checking context/daemon names is a diagnostic signal, **not tamper-proof security verification**: contexts can be renamed, and a production endpoint could wear a `test`-like label. In sensitive environments, cross-check an approved daemon/endpoint identity and block production connectivity at the infrastructure level.

### A Simple Fail-Closed Guard for Bash CI

The snippet below **only checks preconditions before running** and writes no data:

```bash
set -eu

: "${EXPECTED_TEST_DOCKER_CONTEXT:?must set approved test context}"
: "${TEST_JOB_ID:?must set unique job id}"

if [ -n "${DOCKER_HOST:-}" ]; then
  echo "REFUSE: DOCKER_HOST override is not allowed in this job" >&2
  exit 21
fi

actual_context="$(docker context show)"
if [ "$actual_context" != "$EXPECTED_TEST_DOCKER_CONTEXT" ]; then
  echo "REFUSE: Docker context differs from approved test context" >&2
  exit 22
fi

case "$TEST_JOB_ID" in
  ''|*[!a-zA-Z0-9_-]*)
    echo "REFUSE: invalid TEST_JOB_ID" >&2
    exit 23
    ;;
esac

project="qa-${TEST_JOB_ID}"
echo "Approved test project: $project"
```

Meaning:

1. `EXPECTED_TEST_DOCKER_CONTEXT` must come from **trusted CI configuration**, never from pull-request author inputs.
2. `TEST_JOB_ID` is unique per job; the guard restricts characters and prefixes `qa-`. Never let arbitrary input rename the project to a production name.
3. Unintended `DOCKER_HOST` overrides are blocked because they redirect the CLI; depending on CI architecture, replace with an explicit endpoint allowlist if remote daemons are genuinely required.
4. This guard does not verify daemon identity at the infrastructure layer, nor stop HTTP calls in test code from hitting production URLs. Subsequent layers are still required.

**Important:** Never copy `production` into `EXPECTED_TEST_DOCKER_CONTEXT` just to make the script "pass." Whenever unsure whether the current daemon is a test host, **do not run any write/delete commands** until verified.

## 3. Compose Projects, Volumes, and Networks: Scoping Isolation Properly

### Project Names Isolate Managed Resources by Default

For example, each CI job uses:

```bash
docker compose -p qa-job-001 -f compose.test.yaml config --quiet
docker compose -p qa-job-001 -f compose.test.yaml up -d db
```

Under Compose's default resource naming, the project name prefixes project-managed containers, networks, and named volumes. Two projects `qa-job-001` and `qa-job-002` normally receive separate resources.

However, project names **do not** isolate resources when YAML declares:

```yaml
# ANTI-PATTERN: never use these fixed external sources in CI tests.
volumes:
  shared_data:
    external: true
    name: company-shared-db

networks:
  shared_net:
    external: true
    name: company-backbone
```

Both `external: true` resources live outside the project lifecycle. If they point to volumes or networks used by real environments, changing `-p` alone **cannot** protect the data.

Another source of accidental sharing is setting `volumes.some_data.name: company-shared-db` **without** a project prefix. Fixed names cause projects to collide or share one managed resource. Likewise, two projects can still share a host bind mount `/srv/company-data`, or connect to the same external database. Always review **actual mount sources and target hostnames**, not just project names.

### Dedicated Test Networks and Limiting Outbound Connections

When services only need to talk to each other in the lab:

```yaml
networks:
  isolated_test_net:
    internal: true
```

Attach only `db` and `smoke` to this network. Declare no `ports` for the database, avoid `network_mode: host`, join no external networks, and never mount the Docker socket. This cuts off accidental paths from test containers to external environments.

**Limitation to understand:** `internal: true` restricts outbound routing on **that network**, not system-wide egress. If a container joins a second network, holds host/socket access, or the pipeline runs host commands directly on the runner, paths to real resources still exist. Protecting production requires network ACLs/firewalls, DNS/egress allowlists, credential scoping, and isolated runners.

## 4. Preventing Production Values from Leaking via Env Vars and Secrets

A test service can accidentally read unintended values from the operator's environment:

```yaml
# ANTI-PATTERN: inherited values can be dangerous.
services:
  tests:
    image: alpine:3.20
    environment:
      DATABASE_URL: "${DATABASE_URL}"
```

If CI has a production `DATABASE_URL` exported, the test container inherits that exact dangerous URL. Even `env_file: .env` can pick up a file left behind by another job or workspace. Setting `profiles: [test]` does not stop this mistake.

To mitigate:

- **Never pass production URLs into test jobs.** Test configs must declare concrete internal hostnames/ports such as `PGHOST=db`, database `qa_sandbox`, role `qa_user`; avoid inheriting arbitrary endpoint variables from the shell.
- **Never reuse `.env.production` or production secrets** in test Compose files. Supply a dedicated, short-lived, least-privilege test password file.
- **Never share cloud credentials** between test and production. For email, payment, or object storage, use sandboxes, fake services, or allowlisted test endpoints.
- **Run `docker compose ... config --quiet` before `up`** to catch config errors; review the effective model with `config` in controlled environments. Full `config` output can expose env values and secret paths; never dump it directly into public CI logs.
- **Inspect override variables** like `COMPOSE_FILE`, `COMPOSE_PROJECT_NAME`, and `DOCKER_HOST`, and pass `-f`/`-p` explicitly for tests.

A pattern that avoids relying on caller-supplied URLs:

```yaml
environment:
  PGHOST: db
  PGPORT: "5432"
  PGDATABASE: qa_sandbox
  PGUSER: qa_user
```

Even with this pattern, verify the **actual connected database** via SQL before any write statement; DNS, external networks, or multi-file merges can still route traffic unexpectedly.

## 5. Lab: Local Test DB, One Smoke Job, and Zero Production Connectivity

This lab uses only:

1. `db`: PostgreSQL 16 inside the Compose project's own named volume.
2. `smoke`: one-off container running `psql`, reading a test secret, and executing assertions.
3. Network `isolated_test_net` set to `internal: true`, **no published DB host ports**, and no external networks/volumes.

Commands here target a **brand-new test database you own**. Although the lab avoids destructive wipes, SQL statements create tables and insert markers; never run on a production Docker context.

### Step 1 — Prepare the Lab Directory

```text
compose-qa-isolation/
├── compose.test.yaml
├── init/
│   └── 001-identity.sql
└── secrets/
    └── test_db_password.txt
```

From `compose-qa-isolation`, in Bash/Zsh or WSL2:

```bash
mkdir -p init secrets
printf 'qa-password-for-local-lab-only\n' > secrets/test_db_password.txt
```

In PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path '.\init', '.\secrets' | Out-Null
Set-Content -Path '.\secrets\test_db_password.txt' -Value 'qa-password-for-local-lab-only'
```

This password is **public and strictly for the lab**. Never use it on real database servers and never commit real credential files. In corporate repositories, CI should provision secret files dynamically via the job's secret mechanism and delete them with the test workspace, never reusing real environment passwords.

### Step 2 — Seed a Dedicated Identity Marker for the Test DB

Save `init/001-identity.sql`:

```sql
CREATE TABLE qa_identity (
    id INTEGER PRIMARY KEY,
    marker TEXT NOT NULL
);

INSERT INTO qa_identity (id, marker)
VALUES (1, 'compose-qa-sandbox-v1');
```

The official PostgreSQL image executes scripts in `/docker-entrypoint-initdb.d` when initializing a **fresh cluster**. The `qa_identity` table acts as an identity marker that the smoke test **reads and verifies before writing** to the database.

`compose-qa-sandbox-v1` is a simple illustrative value, **not a security certificate**: another database could copy the same string. In sensitive CI, inject a unique per-run/provisioned identifier from a controlled resource-creation workflow, and enforce daemon, network, database, role, and endpoint checks independently.

### Step 3 — Write `compose.test.yaml`

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: qa_user
      POSTGRES_DB: qa_sandbox
      POSTGRES_PASSWORD_FILE: /run/secrets/test_db_password
    secrets:
      - test_db_password
    networks:
      - isolated_test_net
    volumes:
      - test_pgdata:/var/lib/postgresql/data
      - type: bind
        source: ./init/001-identity.sql
        target: /docker-entrypoint-initdb.d/001-identity.sql
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U qa_user -d qa_sandbox"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 15s

  smoke:
    image: postgres:16-alpine
    profiles: ["test"]
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGDATABASE: qa_sandbox
      PGUSER: qa_user
    secrets:
      - test_db_password
    networks:
      - isolated_test_net
    depends_on:
      db:
        condition: service_healthy
    command:
      - sh
      - -ec
      - |
        export PGPASSWORD="$$(cat /run/secrets/test_db_password)"

        # READ-ONLY identity check before any writes.
        actual_db="$$(psql -X -At -v ON_ERROR_STOP=1 -c 'SELECT current_database()')"
        actual_user="$$(psql -X -At -v ON_ERROR_STOP=1 -c 'SELECT current_user')"
        if [ "$$actual_db" != "qa_sandbox" ] || [ "$$actual_user" != "qa_user" ]; then
          echo "REFUSE: unexpected database or account" >&2
          exit 31
        fi

        marker="$$(psql -X -At -v ON_ERROR_STOP=1 \
          -c 'SELECT marker FROM qa_identity WHERE id = 1')"
        if [ "$$marker" != "compose-qa-sandbox-v1" ]; then
          echo "REFUSE: test database marker mismatch" >&2
          exit 32
        fi

        # Write ONLY after confirming exact DB, role, and marker.
        psql -X -v ON_ERROR_STOP=1 <<'SQL'
        BEGIN;
        CREATE TABLE IF NOT EXISTS qa_actions (
            id INTEGER PRIMARY KEY,
            note TEXT NOT NULL
        );
        INSERT INTO qa_actions (id, note)
        VALUES (1, 'written-only-in-qa')
        ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note;
        COMMIT;
        SQL

        observed="$$(psql -X -At -v ON_ERROR_STOP=1 \
          -c 'SELECT note FROM qa_actions WHERE id = 1')"
        if [ "$$observed" != "written-only-in-qa" ]; then
          echo "FAIL: expected QA write is missing" >&2
          exit 33
        fi
        echo "PASS: correct QA database and transactional write"

networks:
  isolated_test_net:
    internal: true

volumes:
  test_pgdata: {}

secrets:
  test_db_password:
    file: ./secrets/test_db_password.txt
```

**Important safeguards in this template:**

- `db` is the **test project's own PostgreSQL container**, with no external `DATABASE_URL`, no published `5432` port, and attached only to the internal network.
- `smoke` runs as a one-off container with `profiles: [test]` so it does not start with default services. Targeting `run smoke` explicitly still works per Compose V2 explicit targeting rules.
- `PGHOST=db` forces the client onto internal service DNS. No external network or `prod-db.company...` hostname exists in config.
- Both services receive **only the test secret**. In local Compose, file-backed secrets are mounted into the container; keep host source files properly permissioned.
- `$$` in `command` tells **Compose to preserve literal `$`** for the in-container shell. Writing `$actual_db` makes Compose interpolate from the host before container startup—a dangerous bug when scripts contain guards.
- `PGPASSWORD` is loaded from the secret file into the test process's environment inside the container. This keeps the password out of CI CLI commands, though processes with sufficient container privileges can read environments; do not treat this as a complete production secret model.
- `psql -X -At -v ON_ERROR_STOP=1` returns clean unaligned values, skips `psqlrc`, and halts on SQL errors. `sh -e` plus distinct exit codes handle mismatches.
- `BEGIN ... COMMIT` writes test data only after all guards pass; `ON CONFLICT` lets the check rerun against the test volume without duplicate rows.

**Security note:** `qa_user` is created as the image's bootstrap superuser role inside the test cluster. In real systems, separate admin roles from least-privilege application roles—all the more reason to ensure the database exists strictly in an isolated test environment.

### Step 4 — Inspect the Model Before Creating Any Containers

From the directory containing `compose.test.yaml`:

```bash
docker context show
docker compose version
docker compose -p qa-local-001 -f compose.test.yaml config --quiet
docker compose -p qa-local-001 -f compose.test.yaml config --services
docker compose -p qa-local-001 -f compose.test.yaml config --profiles
```

Manually verify that the Docker context/endpoint is **authorized for the lab**, and the Compose file contains **none** of:

- `network_mode: host`, `external: true` on networks/volumes, or database host ports.
- Bind mounts to real data directories, the Docker socket, credential home directories, or cloud configs.
- Production database/queue/storage URLs in environment variables.
- Extra `-f` files outside the test set or unintended `COMPOSE_FILE` values.

`config --quiet` confirms only that Compose accepts the syntax/schema; **it does not check that the Docker endpoint is a test host or that hostnames are safe**. `config --services`/`config --profiles` list configured items, not running containers.

### Step 5 — Start the Local DB and Run the Smoke Job

After confirming the target daemon:

```bash
docker compose -p qa-local-001 -f compose.test.yaml up -d db
docker compose -p qa-local-001 -f compose.test.yaml ps -a

docker compose -p qa-local-001 -f compose.test.yaml run --rm -T smoke
```

Expected output on a **fresh** test volume:

```text
PASS: correct QA database and transactional write
```

On first DB creation, the entrypoint uses the test secret to bootstrap `qa_sandbox` and execute `001-identity.sql`. The healthcheck connects over TCP to `127.0.0.1` inside the DB container instead of mistaking temporary Unix-socket bootstrap listening for full readiness. `smoke` waits for `db` healthy before running.

`run --rm -T smoke` creates a **one-off container**. The test command's exit code determines the CLI exit code; `--rm` removes the one-off container upon completion **without deleting the named volume**. In CI, never append `|| true` after test commands, as it turns failing tests into false-green jobs.

### Step 6 — Verify from the Database and Identify Resources

```bash
docker compose -p qa-local-001 -f compose.test.yaml exec -T db \
  psql -U qa_user -d qa_sandbox \
  -c 'SELECT id, marker FROM qa_identity;'

docker compose -p qa-local-001 -f compose.test.yaml exec -T db \
  psql -U qa_user -d qa_sandbox \
  -c 'SELECT id, note FROM qa_actions;'

docker volume ls --filter label=com.docker.compose.project=qa-local-001
docker volume inspect qa-local-001_test_pgdata
```

Expect marker `compose-qa-sandbox-v1` and note `written-only-in-qa`. The volume is named per project, typically `qa-local-001_test_pgdata`. On Docker Desktop, named volume mountpoints live inside the VM rather than a directly editable host folder.

These checks verify **test effects inside the test database itself**. However, proving no real environment was touched also requires audit/network/CI-env logs and access-control boundaries: a single passing `SELECT` alone never proves all outbound paths are blocked.

### Step 7 — Rerun and Clean Up Only Owned Resources

```bash
docker compose -p qa-local-001 -f compose.test.yaml run --rm -T smoke
docker compose -p qa-local-001 -f compose.test.yaml down
docker volume inspect qa-local-001_test_pgdata
```

Rerunning uses `ON CONFLICT`, keeping one row with the expected note. Plain `down` removes containers and networks while **preserving named volumes**, useful when inspecting test outcomes.

If you truly want to remove **this lab's dedicated volume**, run only after verifying project `qa-local-001`, the daemon, and that the data may be discarded:

```bash
# ONLY for a verified disposable test project:
docker compose -p qa-local-001 -f compose.test.yaml down --volumes
```

Never run `down --volumes` or `docker volume prune` on a daemon holding data you do not own. For `external: true` resources, Compose `down --volumes` skips external volumes, yet a manual `docker volume rm` can still delete them if Engine permissions allow.

## 6. Verifying Database Identity **Before** Any SQL Write

A pattern offering stronger protection than `SELECT 1` is a **pre-write identity assertion**:

```text
1. Connect to an allowlisted hostname (internal db)
2. Read current_database(), current_user, server identity/marker
3. If any check fails → exit non-zero, DO NOT write
4. Only if all match → execute test INSERT/UPDATE/DELETE
5. Read back data and assert postconditions
```

When external server addresses exist, a database named `test` alone is **insufficient**. A real server might host a QA database named `test`, or a test account might hold privileges across production schemas. Verify:

| Signal | Example | Limitation |
| --- | --- | --- |
| Allowlisted hostname | `db` on private Compose network | DNS/aliases can be altered if external networks are joined |
| Exact database and role | `current_database() = qa_sandbox`, `current_user = qa_user` | Another server can share identical names |
| Provisioned marker | `qa_identity.marker` matches expected value | Markers can be copied; use job-unique values where risk is high |
| Exact server/daemon | Approved Docker context/endpoint | Context names can change; verify at infrastructure level |
| Restricted privileges | Test role lacks access to production | An overly broad role can bypass flawed guards |
| No production egress | Network ACLs or isolated runner | `internal: true` alone does not block every path |

**Never rely on a single control.** Even if a bug skips the script's guard, test credentials **must still lack permissions to modify production**. That is the core benefit of least privilege and isolated CI environments.

### Test Markers Differ from Business Seed Data

Markers must never be created by the code under test. If a test first `INSERT`s a marker into whichever database it connected to **and then checks that marker**, the guard is useless: it may have just written into production before noticing the wrong target. Provision markers **beforehand** via controlled test-environment setup, or compare against trusted infrastructure identifiers. The lab seeds its marker via init SQL inside the fresh test cluster to illustrate this.

## 7. Blocking Calls to Real APIs, Email, Payments, Queues, and Object Storage

Not every test talks only to PostgreSQL. Integration tests may trigger webhooks, send emails, charge payments, open tickets, or delete object storage. Those targets are commonly driven by environment variables:

```text
PAYMENT_API_URL
EMAIL_SMTP_HOST
WEBHOOK_BASE_URL
REDIS_URL
KAFKA_BOOTSTRAP_SERVERS
S3_BUCKET
AWS_PROFILE
KUBECONFIG
```

When tests run in a container with external internet/network access and accidentally receive production credentials, one request can cause real side effects even if the **test database is completely isolated**.

Safeguards:

1. **Fake/stub services:** replace payment/email providers with fake containers in Compose and assert requests against the fake instead of live services.
2. **Provider-supported sandbox accounts:** use sandbox endpoints and credentials scoped strictly to sandbox; never trust `sandbox` in a URL if the account also holds production rights.
3. **Network allowlists/egress denial:** block traffic from test runners to live addresses at the runner/cluster/firewall layer instead of trusting code conventions alone.
4. **Credential scoping:** test accounts must be denied access to production resources even if someone misconfigures a URL.
5. **Pre-action assertions:** check endpoints, tenant/account IDs, bucket/queue namespaces, and data markers before issuing side-effecting calls.
6. **Observability and auditing:** log request IDs, target destinations, and non-secret event categories, and alert if test identities ever appear in production.

For instance, instead of letting an empty `PAYMENT_API_URL` default to production, test mode should **refuse to start** without an approved sandbox endpoint. **Fail closed** beats silently falling back to production.

### Avoid Mounting the Docker Socket or Host Credentials into Test Containers

Never pass `/var/run/docker.sock`, `~/.aws`, `~/.kube`, or SSH agents into test runners unless strictly required. The Docker socket grants broad daemon control; cloud/Kubernetes credentials bypass Compose network boundaries. A container restricted by `internal: true` that still mounts the Docker socket can instruct the daemon to launch unisolated actions if permitted. Enforce this at the runner level rather than only editing YAML.

## 8. Separating Write-Capable Tests from Read-Only Tests

Not every check needs write or delete permissions. Separate privilege tiers:

| Test type | Granted privileges | Appropriate environment |
| --- | --- | --- |
| Offline unit tests | No Docker secrets or writable DB access | Standalone runner with zero production connectivity |
| Read-only smoke tests | Only safe `SELECT`/HTTP GET per contract | Test environment; if near production, requires explicit approval |
| Write-capable integration tests | Dedicated test DB/queue/storage with scoped writes | Test project/daemon and disposable data |
| Migration tests | DDL privileges inside a **separate test cluster** | Ephemeral DB with controlled fixtures/backups |
| Destructive/chaos tests | High privileges **strictly in disposable environments** | Isolated sandbox with clear cleanup ownership |

Putting `profiles: [test]` on a `tests` service does not shrink SQL privileges; `profiles` only decides **when the service runs**. Likewise, `depends_on` coordinates startup/health without granting permissions or validating target databases.

For write-capable tests, constrain:

- Allowed test schemas/tables, required DDL/DML privileges, and specific databases.
- Credential lifetimes and post-job rotation/revocation.
- Concurrency limits so two jobs never contend over the same DB/queue or overwrite keys.
- Explicit cleanup and recovery if tests abort mid-run.

The objective is ensuring that even if a test omits its guard, infrastructure-level credentials and networks make touching production **impossible or very hard**, rather than relying solely on test-author discipline.

## 9. CI: Fail-Closed Preflight, Testing, Evidence, and Safe Cleanup

A pipeline can follow this sequence:

```text
CI job on dedicated TEST runner/daemon
   │
   ├─ Verify context/endpoint/daemon identity
   ├─ Verify permissions and env/secret sources
   ├─ Pick unique project name; load ONLY compose.test.yaml
   ├─ docker compose config --quiet
   ├─ Inspect model: no external prod networks/volumes/host mounts
   ├─ docker compose up -d db
   ├─ docker compose run --rm -T smoke
   │       ├─ verify DB identity before SQL write
   │       └─ assert business result after write
   ├─ Collect logs/exit code on failure (no leaked credentials)
   └─ Clean up ONLY test-job-owned resources
```

### Bash Template with Guards and Trap

This example assumes the runner is approved as a **CI-test-only Docker daemon**, `EXPECTED_TEST_DOCKER_CONTEXT` and `TEST_JOB_ID` are supplied by trusted CI config, and the three lab files are present:

```bash
set -eu

: "${EXPECTED_TEST_DOCKER_CONTEXT:?missing approved context}"
: "${TEST_JOB_ID:?missing unique job id}"

if [ -n "${DOCKER_HOST:-}" ]; then
  echo "REFUSE: unexpected DOCKER_HOST" >&2
  exit 40
fi

if [ "$(docker context show)" != "$EXPECTED_TEST_DOCKER_CONTEXT" ]; then
  echo "REFUSE: wrong Docker context" >&2
  exit 41
fi

case "$TEST_JOB_ID" in
  ''|*[!a-zA-Z0-9_-]*)
    echo "REFUSE: invalid job id" >&2
    exit 42
    ;;
esac

project="qa-${TEST_JOB_ID}"
file="compose.test.yaml"

# Use only the test file; ignore untrusted shell file/profile overrides.
unset COMPOSE_FILE COMPOSE_PROFILES COMPOSE_PROJECT_NAME

cleanup() {
  rc=$?
  trap - EXIT
  # On a dedicated test daemon, this project belongs solely to the current job.
  docker compose -p "$project" -f "$file" ps -a || true
  docker compose -p "$project" -f "$file" logs --no-color --tail=60 db || true
  docker compose -p "$project" -f "$file" down --volumes --remove-orphans || true
  exit "$rc"
}
trap cleanup EXIT

docker compose -p "$project" -f "$file" config --quiet
docker compose -p "$project" -f "$file" up -d db
docker compose -p "$project" -f "$file" run --rm -T smoke
echo "PASS: isolated Compose CI smoke"
```

**Important limitations of this script:**

- It illustrates **protective ordering**, not a replacement for approving daemons/endpoints or reviewing Compose files. A matching context name pointed at a production endpoint remains dangerous.
- `unset COMPOSE_FILE ...` reduces accidental shell overrides of files/profiles/projects, while `-f` and `-p` are passed explicitly.
- `down --volumes --remove-orphans` inside `cleanup` is **acceptable only under the assumptions of a unique project name, job-owned test resources, and an isolated daemon**. Never copy this cleanup verbatim to a shared runner holding production data. Unless all assumptions are proven, **omit volume deletion and require controlled intervention**.
- Some CI systems do not finish traps on hard kills; pair with **label/job-scoped** TTL garbage collection managed by the test platform, never indiscriminate `docker system prune`.
- Redact logs to avoid leaking sensitive data; `docker compose logs` can contain anything the app printed.
- This script does not implement firewall-level network egress allowlists. Real CI must enforce those protections independently of test YAML.

### Handling Concurrent CI Jobs

When jobs share a daemon, a static `-p qa-test` causes container, volume, and network collisions. Every job needs a genuinely unique ID. Remember **different project names do not separate fixed host ports** like `127.0.0.1:8080:80`, shared external volumes, bind mounts, or external APIs. Avoid publishing host ports unnecessarily; put test clients inside the same Compose network for internal testing.

If tests must verify HTTP ingress through a gateway, attach a one-off HTTP client to the gateway's network and call `http://gateway:80`; this tests proxy → API → DB without binding host ports. If external host-port/TLS testing is required, use a dedicated test environment with its own address and port allocation rather than sharing production ports.

## 10. Inspecting Effective Compose Config to Catch Dangerous Paths

Before allowing a test file to run, review:

| Compose field/feature | Risk | Mandatory question |
| --- | --- | --- |
| `-f` / `COMPOSE_FILE` | Merges production or stray override files | Exactly which files are active, and in what order? |
| `-p` / `COMPOSE_PROJECT_NAME` | Targets a running project by mistake | Does the resolved project have a unique test ID? |
| `services.*.environment` | Inherits production URLs, tokens, or tenants | Does any variable point outside the test allowlist? |
| `env_file` / `.env` | Loads production configuration accidentally | Where do the files come from, who can edit them, and what resolves? |
| `secrets` / `configs` | Mounts real data into test containers | Do sources belong to test and reach only intended services? |
| `volumes` | Bind-mounts host data or fixed external volumes | Are sources, mount targets, and write permissions safe? |
| `networks` / `external` | Places test containers on networks with real services | Does the test project own the network; is egress restricted? |
| `network_mode: host` | Drops expected container network namespace isolation | Is there a genuine requirement for host networking? |
| `ports` | Publishes databases or test tools to the host | Are any ports unnecessary, too broadly bound, or colliding? |
| `depends_on` / `healthcheck` | Proves readiness only, not target identity | Does the test assert system identity before writing? |
| `profiles` | Accidentally enables powerful migration/debug tools | Are you targeting a specific test or activating a broad profile? |
| `container_name` / resource `name` | Bypasses project prefixing, risking collisions | Are any fixed names colliding with other containers/volumes? |

**Never treat `docker compose config` as approval to run a dangerous file just because YAML is valid.** The parser checks structure, not whether `DATABASE_URL` points to a sandbox. For complex configs, pair reviews with policy-as-code/OPA/CI rules blocking `external: true`, `network_mode: host`, Docker sockets, sensitive host bind mounts, privileged mode, and non-allowlisted endpoints.

Additionally, services can hardcode URLs inside application code absent from Compose YAML. You still need network egress policies, credential isolation, and runtime checks to control actual traffic paths.

## 11. Warning Signs and Safe Response When Tests May Have Touched Production

| Warning sign | Possible cause | Safe response |
| --- | --- | --- |
| Tests return production-like data despite `qa-*` project | Shared `DATABASE_URL`, secret, or external network | Halt all write jobs, inspect endpoints and credentials; do not wipe data to "clean up" |
| `docker compose down -v` reports deleting unexpected volumes | Wrong project/context or another job's resources | Stop automated cleanup, preserve logs, reconcile volumes/backups |
| CI smoke passes even though test DB container never started | Client hit another endpoint or test silently mocked | Inspect `PGHOST`, actual DB identity, and container DNS |
| DB marker mismatched and script halted before SQL | Proper fail-closed behavior; hit wrong DB or stale volume | Investigate `-p`, volumes, init SQL, and endpoint source; never write to "fix the marker" |
| Test job emailed real users | Production SMTP endpoint or token supplied | Stop job, revoke credentials/block target, notify ops, audit |
| Simulated payment triggered a live transaction | Live credentials or wrong endpoint | Halt immediately, trigger payment incident response, reconcile transactions |
| Test runner can read `/var/run/docker.sock` | Host/daemon socket mounted | Remove mount, restrict runner privileges, audit executed actions |
| Enabling profile `test` shows other containers running | Leftover containers or project name collision | Inspect `ps -a`/labels on exact daemon and project; avoid global `prune` |
| CI job fails and resources are not deleted | Trap skipped on timeout/kill or daemon error | Clean by test label/project after verifying ownership; keep needed logs |
| Test job spikes load on production DB/queue | Unrestricted network/credentials | Block access at infrastructure level rather than just renaming env vars |

If credible evidence shows tests **wrote to real data**:

1. **Immediately halt jobs that might keep writing**, avoiding knee-jerk delete/truncate/prune commands.
2. Record **timestamps, Docker context/daemon, Compose project, endpoint, role, request ID, job ID, and exact commands run**; never leak secrets into tickets.
3. Notify the system owners and follow incident response; inspect audit/database logs and blast radius.
4. Revoke or rotate any test credentials carrying production privileges; block dangerous egress/targets.
5. Assess modified data and use backups, transaction logs, or reconciliation for **controlled** recovery.
6. After preserving evidence, fix root causes with infrastructure barriers, policies, and test guards. Never assume renaming `compose.test.yaml` is enough.

**Never run ad-hoc SQL rollbacks or delete production rows before knowing exactly which transactions occurred.** Rushed fixes often cause greater data loss.

## 12. Review Process Before Allowing a Test to Write Data

A reviewer or pipeline should answer sequentially:

1. **Right execution host:** Is the Docker endpoint an approved test sandbox verified independently of just the context name?
2. **Right Compose model:** Does the command pass the exact `-f` set and job-unique `-p`? Are shell overrides blocked?
3. **Right storage/network resources:** Are volumes, bind sources, and networks owned by the test project? Any `external: true`, fixed names, or sensitive host mounts?
4. **Right credentials:** Are tests denied production passwords/keys/tokens—even those present on runner hosts or secret managers?
5. **Right target addresses:** Are DB/API/queue/storage endpoints verified allowlisted and production egress blocked?
6. **Right data:** Are schemas/DBs strictly for testing, with pre-provisioned markers to catch wrong targets before writes?
7. **Right privileges:** Is the test account confined to disposable environments with zero rights to alter production?
8. **Right assertions:** Do tests fail on wrong DB role/identity or business results without swallowing exit codes?
9. **Right cleanup:** Which resources will be deleted, and are they exclusively owned by this test job? Any backups/artifacts to keep?
10. **Right failure response:** If target verification fails, does the pipeline abort before writing, report clearly, and avoid "fixing" via volume deletion?

If any critical answer lacks proof, **do not run side-effecting tests yet**.

### Essential Safe-Testing Contract

```text
BEFORE WRITING:
  expected Docker endpoint == actual approved test endpoint
  Compose project == unique qa-<job-id>
  mounted storage/network == test-owned resources
  DB host / account / database / marker == known test identity
  credentials cannot authorize production writes

AFTER WRITING:
  SQL/API exit code == success
  observed business state == expected state
  no unexpected external side effect
  logs/audit are available without leaking secrets

ON CLEANUP:
  target project == job-owned project
  target volumes == disposable test volumes
  preserve evidence before deletion if failed
```

## 13. Checklist and Self-Check Questions

- [ ] I know unique project names **do not** automatically isolate external networks, external volumes, bind mounts, or cloud endpoints.
- [ ] I verify Docker context, endpoint, and daemon privileges **before** `up`/`run`/`down -v`.
- [ ] I pass `-p` and `-f` explicitly instead of relying on unverified `COMPOSE_PROJECT_NAME`/`COMPOSE_FILE` env vars.
- [ ] Each CI job has an independent project/volume/network with no fixed names matching production.
- [ ] No Docker socket or real SSH/cloud/Kubernetes credentials are granted to test containers without controlled justification.
- [ ] Test databases publish no unnecessary host ports; runtime networking follows least privilege.
- [ ] I understand `internal: true` **is not** an absolute egress boundary if other access paths exist.
- [ ] I never inject `DATABASE_URL` from `.env.production` or production secrets into test Compose files.
- [ ] Tests verify database/role/marker/endpoint **before** any SQL write statement.
- [ ] Test identity markers are pre-provisioned, never created on the fly against an unverified DB.
- [ ] Test credentials cannot write to production even if test code has bugs.
- [ ] Every test asserts both exit codes and post-operation state rather than treating `up -d` success as passing.
- [ ] `down --volumes` runs only after confirming the project and volumes are **authorized for deletion**.
- [ ] Logging/alerting triggers if test identities hit real endpoints, without logging secret values.
- [ ] An incident halt and response plan exists if tests are suspected of causing side effects in real environments.

**Question 1:** Two CI jobs use `-p qa-1` and `-p qa-2`, yet both declare `volumes.db.name: shared-prod-data`. Is the data guaranteed separate? **No.** A fixed volume name overrides project prefixing; verify actual resources and never share with production.

**Question 2:** A test runner sits on an `internal: true` network. Can you guarantee it can never reach production under any circumstances? **No.** The container might attach to another network or mount a socket/credentials, and scripts on the runner host itself can make outbound calls. Infrastructure network ACLs and privilege separation are required.

**Question 3:** `docker compose config --quiet` succeeds—is `DATABASE_URL` guaranteed safe? **No.** That command validates configuration syntax/structure, not whether a network/database target is a sandbox.

**Question 4:** Tests set `PGHOST=db` and `PGDATABASE=qa_sandbox`. Why still check `current_database()`, `current_user`, and a marker? **Because DNS, projects, and data can still be misconfigured**; verifying inside the database reduces the risk of writing to the wrong target.

**Question 5:** You plan to verify the test DB by creating table `qa_identity` and checking it exists. Is that a good pre-write guard? **No.** Creating the marker is already a write; you could write to production before discovering you hit the wrong target. Markers must be provisioned beforehand by trusted test setup.

**Question 6:** `docker compose run --rm smoke` succeeded—does that mean the task left no data behind? **No.** `--rm` deletes only the one-off container; DB transactions and changes in named volumes or external services remain.

**Question 7:** The pipeline wants to run `down --volumes` after tests. When is that acceptable? **Only after verifying the exact daemon/project, confirming the volumes belong to a disposable test job with no production/shared resources, and saving any needed artifacts/backups.**

**Question 8:** Tests accidentally sent real emails or live payments. Should you run cleanup immediately to erase traces? **No.** Stop further side effects, preserve logs/audits, notify responsible teams, and follow controlled incident response. Reflexively deleting containers/volumes destroys forensic evidence without reversing real transactions.

**Conclusion:** Preventing Docker Compose tests from touching real environment data or services requires **isolating daemons, projects, networks, volumes, endpoints, credentials, and write privileges simultaneously**. Naming a project `qa-*`, setting profile `test`, or adding healthchecks helps but **is not enough**. Always verify database identity **before writing**, enforce test credentials incapable of altering production, lock outbound connections to allowlists, and clean up only resources the job genuinely owns. When those boundaries are enforced and observed, integration tests become trustworthy in both accuracy and operational safety.
