# Exporters for Databases or Middleware and Least-Privilege Access

## 1. Why Use an Exporter and Why Enforce Access Control?

PostgreSQL, MySQL, Redis, RabbitMQ, and Kafka each expose operational telemetry differently: statistics views, administrative commands, APIs, or JMX. Prometheus does not natively speak all of those protocols. An **exporter** acts as an adapter: it connects to the monitored system, reads authorized statistics, converts them into metrics, and serves a Prometheus-compatible endpoint, typically `/metrics`.

For example, a checkout service backed by PostgreSQL:

~~~mermaid
flowchart LR
    DB[("PostgreSQL :5432")] -->|"Stats SQL, monitoring account"| EX["postgres_exporter :9187"]
    PR["Prometheus :9090"] -->|"HTTP GET /metrics"| EX
    EX -->|"Exposition: pg_* and pg_up"| PR
    PR --> TS[("TSDB / WAL / blocks")]
    TS --> PQ["PromQL / recording & alerting rules"]
    GF["Grafana"] -->|"HTTP API query"| PQ
    PQ -->|"Time series"| GF
    PQ -->|"Alerts when rule firing"| AM["Alertmanager"]
~~~

**There are two connections with distinct security boundaries:**

1. **Exporter → PostgreSQL:** uses a database account and permissions to read statistics. This is where **least privilege** is required so a compromised exporter never becomes a database administrator account.
2. **Prometheus → Exporter:** uses HTTP/HTTPS to scrape the metrics endpoint. This is where network boundaries, authentication, and TLS are enforced where appropriate to avoid leaking infrastructure details or inviting abuse.

An exporter **should never** require a superuser account, write/modify permissions on application data, or full system admin rights merely to measure throughput, connections, memory, latency, and queue depth.

This lesson belongs to the **Exporter** chapter in the `OBSERVABILITY_METRICS_PROMETHEUS` module. Its material connects directly to scraping, discovery/relabeling, label design, PromQL, recording/alerting rules, TSDB storage, Grafana, and performance/cardinality control. No extra academic prerequisites apply.

After this lesson, you will be able to:

- Distinguish database/middleware exporters from in-application instrumentation.
- Choose the appropriate exporter or built-in metrics endpoint for each technology.
- Design a dedicated monitoring account, least-privilege grants, secret provisioning/rotation, and network policies.
- Deploy a PostgreSQL exporter example with Prometheus and verify it using `up` and `pg_up`.
- Separate **Prometheus failing to scrape the exporter** from **the exporter failing to reach the source system**.
- Avoid collecting sensitive data, high-cardinality labels, and expensive statistics queries that burden the source.
- Write practical queries, alerts, and incident troubleshooting steps.

## 2. Choosing an Exporter or Built-In Endpoint by System Type

| System | Common collection approach | Typical port/identifier | Core metric groups |
| --- | --- | --- | --- |
| **PostgreSQL** | Prometheus Community `postgres_exporter` reading stats views/functions | Exporter HTTP typically on `:9187/metrics` | Connections, transactions, deadlocks, activity, database statistics |
| **MySQL/MariaDB** | `mysqld_exporter` reading status and metadata via a dedicated user | Exporter HTTP typically on `:9104/metrics` | Threads, queries, InnoDB, replication, errors |
| **Redis/Valkey** | `redis_exporter` issuing server monitoring commands | Exporter HTTP typically on `:9121/metrics` | Memory, connections, commands, persistence, replication, latency |
| **RabbitMQ** | Built-in `rabbitmq_prometheus` plugin inside the broker | Default endpoint `:15692/metrics` | Queue totals, ready/unacked messages, connections, node/broker state |
| **Kafka** | JMX exporter for broker/JVM; suitable exporter/collector for consumer groups/lag | Deployment-dependent; no single standard port across setups | Broker health, partitions, throughput, replica state, consumer lag |
| **Other middleware** | Dedicated exporter or native Prometheus endpoint | Product- and version-dependent | Queue depth, errors, throughput, saturation |

**Not every product needs a separate exporter process.** RabbitMQ ships an integrated Prometheus plugin; Kafka can use JMX Exporter to expose broker JVM MBeans. Choose the solution matching your version, runtime platform, and allowed access paths.

**Do not assume metric names are uniform across exporters.** For instance, PostgreSQL exporter typically exposes `pg_up` while Redis exporter exposes `redis_up`. Metric names, collectors, or labels can change between exporter releases; inspect `/metrics`, release notes, and dashboards against the exact version you deploy.

### 2.1. Instrumentation, Exporter, and Agent Differ

- **Direct instrumentation:** the application updates Counters, Gauges, and Histograms itself; a client library serves `/metrics`.
- **Exporter:** reads state from software that is not directly instrumented or exposes a separate stats interface, converting it into metrics.
- **Agent/collector:** may receive, process, and ship telemetry under a different architecture; it is not automatically an exporter and may not expose a Prometheus HTTP endpoint.

In all three cases, Prometheus can query data only when **data sources/targets and access permissions** are configured properly. This lesson focuses on exporters connecting to databases and middleware.

## 3. Least-Privilege Model: Two Accounts and Two Network Segments

### 3.1. Permissions an Exporter Actually Needs

An exporter account should hold only privileges **sufficient to read selected metrics**:

1. Authenticate to the database/broker from an authorized address or workload identity.
2. Read the required system views/statistics or run necessary monitoring commands.
3. Have zero write/update/delete rights on business data, user creation rights, config modification rights, or arbitrary command execution—unless a specific collector genuinely requires it and the risk is approved.
4. Never reuse application, admin, superuser, or CI credentials.
5. Have a clear owner, lifecycle, network boundary, revocation mechanism, and audit trail.

**Least privilege depends on enabled collectors**—there is no universal `GRANT` statement for every system. Read-only statistics access can still disclose operational details or SQL statement text; "read-only" does not mean "non-sensitive."

| Target | Recommended permissions | Permissions to avoid |
| --- | --- | --- |
| Exporter → PostgreSQL | `CONNECT` and grants on required stats views | `SUPERUSER`, `CREATEDB`, `CREATEROLE`, DML/DDL on app data |
| Exporter → MySQL | Status/metadata read grants matching enabled collectors and version | `ALL PRIVILEGES`, DML/DDL, global database privileges |
| Exporter → Redis | ACL user limited to required monitoring commands | `+@all`/`+@admin`, `MONITOR`, unrestricted key scanning/reading |
| Exporter/metrics endpoint → RabbitMQ | Read-only permitted aggregate metrics; restrict network if plugin exposes internally | Management administrator account just for metrics |
| Kafka metrics exporter | Read metadata/groups/topics under measurement; scoped broker/JMX access | Full cluster admin principal when unnecessary |
| Prometheus → Exporter | HTTP scrape endpoint only, with TLS/auth as needed | Direct database access or broad admin API access |

### 3.2. Segmenting Both Connection Hops

~~~text
Network A: database/private subnet
  postgres:5432  ← only authorized apps and exporters

Network B: observability/internal
  postgres-exporter:9187 ← only Prometheus and authorized operators
  prometheus:9090        ← only Grafana and authorized API clients

Never expose database/admin APIs or /metrics to the Internet just because a lab works.
~~~

Each hop is protected independently: PostgreSQL authenticates database clients; the exporter endpoint can enforce network controls or TLS/auth; Prometheus's HTTP API has its own policy. **Adding Basic Auth on the Prometheus scrape job does not restrict the exporter account's permissions inside PostgreSQL.**

## 4. PostgreSQL: Using a Dedicated Monitoring User

### 4.1. PostgreSQL Prerequisites and Grants

Prometheus Community `postgres_exporter` typically reads statistics such as `pg_stat_database`, `pg_stat_activity`, and related views. PostgreSQL provides helpful predefined roles:

- `pg_read_all_stats`: read statistics and certain monitoring data restricted from ordinary users.
- `pg_read_all_settings`: read configuration settings normally visible only to superusers; therefore potentially sensitive.
- `pg_stat_scan_tables`: invoke monitoring functions that may take locks when scanning tables; weigh the cost carefully.
- `pg_monitor`: monitoring role **combining** all three roles above, making it **broader** than `pg_read_all_stats`.

**A common grant pattern—though not strictly minimal—for PostgreSQL 10+:**

~~~sql
-- Run with an authorized admin account
-- on test PostgreSQL or following your organization's change process.
CREATE ROLE prometheus_exporter LOGIN;
GRANT CONNECT ON DATABASE postgres TO prometheus_exporter;
GRANT pg_monitor TO prometheus_exporter;
~~~

This does **not** grant `SUPERUSER`, write access to application data, or `CREATEROLE`. However, `pg_monitor` exposes fairly broad visibility, including settings and activity; it should not be described as "harmless data-only read access."

When strictly minimal privileges are desired, **try `pg_read_all_stats` first** and add only permissions proven necessary by approved collectors. Requirements vary across PostgreSQL versions, extensions (such as `pg_stat_statements`), and application schemas. If a privilege error occurs, disable unneeded collectors or add **targeted** grants instead of switching to superuser.

### 4.2. Setting Passwords Safely

In `psql`, set the password interactively:

~~~text
\password prometheus_exporter
~~~

Interactive password entry keeps secrets out of SQL scripts and shell history. In production, use your organization's approved identity/secret provisioning, rotation, and auditing workflow. Never copy real passwords into lessons, tickets, ConfigMaps, or repositories.

After creating the role, verify it with an authorized account:

~~~sql
SELECT rolname, rolcanlogin, rolsuper, rolcreaterole, rolcreatedb
FROM pg_roles
WHERE rolname = 'prometheus_exporter';
~~~

Expect login enabled, **not** superuser, and no role/database creation privileges. Inspect memberships via `pg_roles`/`pg_auth_members` or organizational admin tooling; never print password hashes.

### 4.3. Do Not Overlook `pg_hba.conf` and TLS

Creating the role is not enough: PostgreSQL also enforces `pg_hba.conf`, authentication methods, and potentially TLS. Connections can fail when:

- The exporter client IP is outside permitted networks/hosts.
- Database name, username, password, or auth method mismatches.
- The server certificate is not trusted by the exporter's CA.
- Hostname does not match certificate SANs under `sslmode=verify-full`.
- The server hits connection limits or fails to respond in time.

In real environments, prefer TLS with identity verification, source IP restrictions, and short-lived credentials/identities where supported. **Never downgrade `sslmode` just to silence authentication errors.** In a fully isolated lab you may use `sslmode=disable` to focus on exporter configuration, clearly noting it is not production-safe.

## 5. Middleware Exporters: Restricting Commands and Scope

### 5.1. Redis/Valkey Exporter

`redis_exporter` collects statistics from Redis/Valkey. With Redis ACLs enabled, create **a dedicated monitoring user** instead of using `default` or an admin user. Required permissions depend on enabled collectors and the commands they invoke.

Questions to review:

- Which `INFO`, `PING`, `SLOWLOG`, `LATENCY`, or `CONFIG GET` commands does the exporter actually need?
- Do you truly need key-level metrics? Key scanning, reading key values, listing clients, or exposing client ports can spike load, leak data, and blow up cardinality.
- Can you restrict ACL command categories or specific commands/subcommands so neither `+@all` nor config-mutating commands are granted?
- Is Redis configured with TLS, certificate validation, and network restrictions?

The exporter supports `redis://` for plaintext endpoints and `rediss://` when Redis uses TLS. User/password settings and **password files** are exporter-specific options. **Important:** `--redis.password-file` in `oliver006/redis_exporter` reads a JSON file mapping URIs to passwords for multi-target modes; **it is not a single-line plaintext password file** like some other exporters. Always follow docs for your deployed exporter version.

Disable "export key values" features unless explicitly required; metrics containing key values can leak customer data. Narrow ACLs may cause per-group collection failures; inspect (redacted) exporter logs and collection status metrics.

### 5.2. RabbitMQ: Built-In Metrics Plugin

RabbitMQ includes the `rabbitmq_prometheus` plugin; once enabled, the HTTP metrics endpoint typically listens on `:15692/metrics`. This differs from giving an external exporter admin credentials to poll RabbitMQ's Management API per queue.

~~~bash
# Illustrative command only on an authorized RabbitMQ node.
rabbitmq-plugins enable rabbitmq_prometheus
~~~

Enabling the endpoint does not finish security hardening. Restrict network access to port `15692` to Prometheus, select appropriate metric granularity, evaluate overhead with large numbers of queues/vhosts, and protect the endpoint via network controls, TLS, or a reverse proxy.

Avoid emitting dynamic per-queue labels across huge queue counts when dashboards only need aggregate message totals. Enabling per-object/per-queue modes expands series count; weigh operational value against broker load.

### 5.3. Kafka: Separating Broker Metrics from Consumer Lag

Kafka exposes telemetry from several sources:

- **Broker/JVM metrics:** usually via JMX and JMX Exporter or a compatible observability layer.
- **Topics, partitions, consumer groups, and lag:** may require an exporter reading metadata/group offsets or monitoring tools speaking the Kafka protocol.
- **Client-side metrics:** can be instrumented inside producer/consumer applications.

An exporter reading consumer lag does not need cluster admin rights. Identify **which topics and consumer groups require measurement** and grant ACLs strictly matching the API requests used. Never assume one principal should read every topic/group, and never grant superuser just to populate a dashboard.

Kafka clusters can have thousands of partitions and consumer groups: `topic`, `partition`, `group`, and `broker` labels can drive high cardinality. Actively tune granularity in the exporter and recording rules instead of preserving every dimension by default.

### 5.4. MySQL/MariaDB: Status Privileges Are Not Application Data Privileges

`mysqld_exporter` requires privileges to read status and metadata (varying by collectors, MySQL/MariaDB version, and monitored objects). Older guides often suggest broad grants like `PROCESS`, `REPLICATION CLIENT`, and `SELECT`; **never copy that grant block blindly** when only limited metrics are needed.

Evaluate:

1. Which collectors are enabled, and do you truly need table-level stats, replication, InnoDB, or performance schema?
2. Which grants allow viewing data or SQL statements belonging to other users?
3. Can grants be scoped to specific schemas/tables/views or performance metadata instead of table contents?
4. Even a read-only user can observe sensitive details; enforce network segmentation, TLS, and log controls.

Follow the docs for your **exact exporter and database version**, test in staging, and only then promote required grants to production.

## 6. Securing Both Connections and Storing Credentials

### 6.1. Exporter → Database/Middleware

This leg typically uses a password, token, mTLS, or IAM identity. Exporter credentials should:

- Grant access strictly to the **target source**, never shared across unrelated databases.
- Be mounted from a secret store or file readable only by the exporter OS user or workload identity, following least privilege.
- Support expiration/rotation and independent revocation separate from application credentials.
- Never appear in metric labels, query strings, dashboards, shell history, container args, or Git.
- Enforce proper TLS validation (CA, DNS SANs, and client certs where required).

### 6.2. Prometheus → Exporter

This is the HTTP scrape leg. Prometheus supports `scheme: https`, `tls_config`, `basic_auth.password_file`, or `authorization.credentials_file` when supported by the exporter or proxy:

~~~yaml
scrape_configs:
  - job_name: secure-postgres-exporter
    scheme: https
    static_configs:
      - targets: ["postgres-exporter.internal.example:9187"]
    basic_auth:
      username: metrics_scraper
      password_file: /etc/prometheus/secrets/scrape-password
    tls_config:
      ca_file: /etc/prometheus/pki/exporter-ca.crt
      server_name: postgres-exporter.internal.example
      insecure_skip_verify: false
~~~

This is a **conditional configuration**, valid only when the remote endpoint actually serves HTTPS and Basic Auth (natively or via reverse proxy). `basic_auth` in Prometheus **does not** turn on authentication inside the exporter. Many exporters serve unauthenticated HTTP by default; production setups must protect them with network policies, TLS/auth, or an authenticating proxy.

### 6.3. Secrets and Operating System Permissions

For containers and Kubernetes:

- Separate non-secret config (ConfigMaps) from secrets/passwords/private keys.
- Mount secret files with permissions readable by the **actual UID running the exporter**, rather than leaving `0400` owned by root when the process runs non-root.
- Mount secrets read-only and verify parent directory traversal permissions.
- Never run `chmod 777` to "fix" permission errors.
- Avoid putting passwords inside `DATA_SOURCE_NAME` connection strings when a password-file option exists, as full DSNs can leak via process metadata or logs.
- Never confuse base64 encoding in Kubernetes Secrets with encryption; encryption-at-rest and RBAC must be configured separately.

Updating a secret file on a volume **does not guarantee** every exporter reloads it automatically. Check each exporter's reload/restart behavior, token handling, and TLS sessions, and design overlapping rotation windows where supported.

## 7. Lab: PostgreSQL Exporter with a Dedicated User and Prometheus

This lab demonstrates a **dedicated monitoring account**, an exporter reading its password from a file, and Prometheus scraping only the exporter. You can run it locally via Docker Compose. Create the files below **in your own separate lab directory**; never create files inside the lesson module directory.

**Lab security limitation:** PostgreSQL runs without TLS on an internal Docker network to keep focus on the core pattern. Use dummy data and bind Prometheus API strictly to `127.0.0.1`. Never deploy this verbatim in production. The example postgres admin password below is a lab-only placeholder; replace it with safely provisioned secrets in real deployments.

### 7.1. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: postgres-exporter
    static_configs:
      - targets: ["postgres-exporter:9187"]
        labels:
          service: checkout-db
          environment: lab
~~~

Prometheus scrapes `http://postgres-exporter:9187/metrics` over the Compose network. The **exporter** connects to PostgreSQL; Prometheus never needs database usernames or passwords.

### 7.2. File `compose.yaml`

~~~yaml
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_USER: postgres
      POSTGRES_DB: postgres
      POSTGRES_PASSWORD: "LAB_ONLY_CHANGE_ME"
    volumes:
      - postgres-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d postgres"]
      interval: 5s
      timeout: 3s
      retries: 15

  postgres-exporter:
    image: quay.io/prometheuscommunity/postgres-exporter:v0.21.0
    command:
      - "--datasource.uri=postgres:5432/postgres?sslmode=disable"
      - "--datasource.pass-file=/run/secrets/pg_monitor_password"
    environment:
      DATA_SOURCE_USER: prometheus_exporter
    volumes:
      - ./secrets/pg_monitor_password:/run/secrets/pg_monitor_password:ro
    depends_on:
      postgres:
        condition: service_healthy

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - postgres-exporter

volumes:
  postgres-data:
  prometheus-data:
~~~

**Why two different credentials?** `POSTGRES_PASSWORD` on `postgres` is the admin password **strictly for lab bootstrap**. `postgres-exporter` does not use that admin password: it reads the password for **user `prometheus_exporter`** from the separate `pg_monitor_password` mount. In real deployments, never hardcode any literal passwords in Compose; inject them via a secret manager and pin tested versions/digests.

Here `--datasource.uri` holds **only the database address and connection parameters**, without username/password; `DATA_SOURCE_USER` specifies the user; `--datasource.pass-file` points to the secret file inside the exporter container. This syntax matches `postgres_exporter` 0.21.x. Older environment variables like `DATA_SOURCE_URI` or `DATA_SOURCE_PASS_FILE` have been deprecated in recent branches; verify against your exporter version's docs.

### 7.3. Prepare the Exporter Password and Create the Role

Before starting Compose, create a `secrets` directory and `secrets/pg_monitor_password` containing **only the monitoring user's password**, without extra whitespace or unintended newlines. Use a secure editor, secret manager, or interactive prompt; never use real production secrets.

A Bash example on Linux/macOS to enter the secret without saving it to shell history:

~~~bash
mkdir -p secrets
umask 077
read -r -s -p "Exporter role password (lab): " MONITOR_PASSWORD
printf '\n'
printf '%s' "$MONITOR_PASSWORD" > secrets/pg_monitor_password
unset MONITOR_PASSWORD
~~~

In PowerShell, reading a `SecureString` and writing the secret file must handle platform encoding properly; learners may use a local editor in the lab to create the file. Never commit the `secrets` directory, never upload file contents, and verify the file is mounted and readable by the container user.

Start the database first:

~~~bash
docker compose up -d postgres
docker compose ps
docker compose exec postgres psql -U postgres -d postgres
~~~

At the `psql` prompt, grant permissions using the lab admin user:

~~~sql
CREATE ROLE prometheus_exporter LOGIN;
GRANT CONNECT ON DATABASE postgres TO prometheus_exporter;
GRANT pg_monitor TO prometheus_exporter;
~~~

Then inside `psql`, run:

~~~text
\password prometheus_exporter
~~~

Enter **the exact password saved in `secrets/pg_monitor_password`** when prompted. Exit with `\q`. Never put passwords inside `CREATE ROLE ... PASSWORD '...'` strings in documentation or pass real passwords in command-line arguments.

`GRANT pg_monitor` is a common lab choice for `postgres_exporter`, **not a claim of absolute minimal privilege for every collector**. In production, audit grants/collectors against policy; try narrower roles first and add verified grants only as needed.

### 7.4. Start the Exporter and Prometheus

~~~bash
docker compose up -d postgres-exporter prometheus
docker compose ps
docker compose logs --tail=60 postgres-exporter
docker compose logs --tail=60 prometheus
~~~

Validate Prometheus configuration:

~~~bash
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

If the role was created **after** the exporter's first startup, wait for a new scrape cycle and inspect logs/metrics. Not every exporter boots cleanly if the secret file is missing; always **create the secret file before starting the exporter**.

### 7.5. Verify from Outside In

Open on your machine:

~~~text
http://127.0.0.1:9090/targets
http://127.0.0.1:9090/
~~~

| Check | Query or action | Meaning |
| --- | --- | --- |
| Exporter reachable | `up{job="postgres-exporter"}` | `1` when Prometheus scrapes the exporter endpoint successfully |
| Exporter reaches PostgreSQL | `pg_up{job="postgres-exporter"}` | `1` when the exporter connects and collects stats from PostgreSQL; `0` when it fails |
| Prometheus self-scrape | `up{job="prometheus"}` | Independently confirms Prometheus scrapes itself |
| Scrape duration | `scrape_duration_seconds{job="postgres-exporter"}` | Spots rising scrape times approaching timeout |
| Scraped sample count | `scrape_samples_scraped{job="postgres-exporter"}` | Checks sample count emitted by the endpoint |
| DB metric | `pg_stat_database_numbackends` or name seen on `/metrics` | Observes active backend connections per database |

Examples:

~~~promql
up{job="postgres-exporter"}

pg_up{job="postgres-exporter"}

pg_stat_database_numbackends{job="postgres-exporter",datname="postgres"}

sum by (service, environment) (
  rate(pg_stat_database_xact_commit{job="postgres-exporter"}[5m])
)
~~~

Querying `pg_stat_database_xact_commit` rate requires multiple samples across scrapes. Metric and label names can vary by collector and version, so if a raw query returns empty, inspect the exporter's `/metrics` and version docs rather than guessing.

**Two distinct states often confused:**

| `up` | `pg_up` | Interpretation |
| ---: | ---: | --- |
| 1 | 1 | Prometheus scrapes the exporter and the exporter reaches the DB |
| 1 | 0 | Exporter HTTP is up, yet cannot connect to the DB or query stats |
| 0 | Likely no new sample | Prometheus cannot scrape the exporter; do not conclude the database is down |
| No series | No series | Target not discovered, job not loaded, dropped by relabeling, or samples became stale |

An exporter can return HTTP 200 containing `pg_up 0`, so **relying only on `up=1` is insufficient**. Conversely, `up=0` does not prove the database is dead because the failure may lie on the network or exporter endpoint.

### 7.6. Verifying the Endpoint from the Right Network

In Compose, the exporter intentionally does not publish port `9187` to the host to limit its attack surface. If you want to test HTTP from the Prometheus container, `prom/prometheus` may omit `curl`. Instead of replacing a production image just to debug, use Prometheus Targets/API or an authorized temporary tool on the lab network.

In real environments, never open database or metrics ports to the Internet for a "quick check." Test only from authorized network locations, inspect HTTP status and approved metrics, and avoid dumping full payloads containing sensitive labels.

### 7.7. Tear Down the Lab

~~~bash
docker compose down
~~~

By default this does not delete named volumes. With an existing volume, PostgreSQL already bootstrapped on the first run **will not reapply** a changed `POSTGRES_PASSWORD` just because Compose changed; password changes must follow PostgreSQL's mechanism and stay synced with the exporter secret. Never delete volumes holding data you need to preserve.

## 8. PromQL, Recording Rules, Alerting, and Grafana

### 8.1. Building Meaningful Panels

Examples using common PostgreSQL metrics:

~~~promql
# Backend connections per database, by instance/database.
pg_stat_database_numbackends{job="postgres-exporter"}

# Transaction commit rate per instance/database, when the metric is present.
sum by (service, instance) (
  rate(pg_stat_database_xact_commit{job="postgres-exporter"}[5m])
)

# DB collector health, kept separate from HTTP scrape health.
pg_up{job="postgres-exporter"}
~~~

`pg_stat_database_numbackends` is a connection count (Gauge); do not apply `rate()` as if it were a Counter. `pg_stat_database_xact_commit` is a Counter from database stats; use `rate()` or `increase()` when measuring transaction rate or count over a window. With multiple exporters, preserve distinguishing `instance` and `datname` labels before running `sum()` so distinct sources are never merged accidentally.

Grafana points to the **Prometheus HTTP API**, never directly to PostgreSQL through the exporter. When Grafana and Prometheus share a Compose network, the data source URL is usually `http://prometheus:9090`. Dashboards should display only necessary aggregated dimensions—never usernames, raw SQL text, or sensitive fields.

### 8.2. Recording Rule Aggregating Statistics

~~~yaml
groups:
  - name: database-traffic
    interval: 30s
    rules:
      - record: service:postgres_xact_commit:rate5m
        expr: |
          sum by (service, environment) (
            rate(pg_stat_database_xact_commit{job="postgres-exporter"}[5m])
          )
~~~

This rule produces a new series representing transactions committed per second. It lets multiple dashboards share one query, yet does not replace checking exporter sources or DB permissions. Never use recording rules to hide sensitive data already ingested; raw series remain in TSDB.

### 8.3. Separating Two Alert Types

~~~yaml
groups:
  - name: exporter-health
    rules:
      - alert: PostgresExporterUnreachable
        expr: up{job="postgres-exporter"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus cannot scrape postgres_exporter at {{ $labels.instance }}"
          description: "Check exporter process, DNS, network, metrics endpoint, and scrape config."

      - alert: PostgresExporterCannotReadDatabase
        expr: pg_up{job="postgres-exporter"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "postgres_exporter cannot read PostgreSQL at {{ $labels.instance }}"
          description: "Check role grants, password, DB network, pg_hba, and TLS."
~~~

These two alerts have **different root causes and different remediation paths**. If the exporter disappears entirely, `pg_up` becomes stale/absent; the second alert does not replace the first. If a target vanishes from discovery or Prometheus itself stops, neither condition suffices; also monitor expected target counts and external Prometheus health.

Alertmanager receives and routes alerts; it **does not connect to PostgreSQL** to verify anything. Never put DB passwords, user-specific queries, or unnecessary sensitive addresses into alert annotations.

## 9. Cardinality, Collection Cost, and Source Impact

### 9.1. Choosing the Right Granularity

Exporters can emit metrics per database, table, index, queue, topic, partition, consumer group, or Redis key. Those labels multiply series counts quickly:

~~~text
Kafka example:
  12 brokers × 100 topics × 20 partitions
  = 24,000 theoretical series combinations for one metric carrying all three dimensions.

Scraped every 15 seconds:
  24,000 × 4 ≈ 96,000 samples/minute for that metric alone,
  assuming every combination exists and is emitted continuously.
~~~

This is an illustrative calculation, not a claim every Kafka exporter always emits all three dimensions. Adding consumer groups, clusters, or regions multiplies combinations even faster.

Never use metrics to store:

- Redis key names/values containing customer data.
- SQL query text, usernames, or connection strings containing secrets.
- RabbitMQ message payloads or queue names carrying private transaction IDs.
- Kafka message keys, customer identifiers, or unactionable topic/partition dimensions.

Many exporters include flags for advanced collectors or key-level/queue-level metrics. Enable them only after measuring cardinality, query latency, and security exposure. Using `metric_relabel_configs` to drop samples **after scraping** cuts TSDB ingestion, yet **does not reduce the work the exporter already executed against the database or broker**.

### 9.2. Preventing Exporter-Induced Load Spikes

In PostgreSQL, certain stats views/functions incur CPU, I/O, or locking costs; MySQL performance schema queries, Redis `SCAN`, RabbitMQ per-queue metrics, and Kafka metadata scans can similarly tax systems. To keep observability from harming the observed system:

1. Enable only the most valuable collectors first; never enable every collector just because it exists.
2. Choose `scrape_interval` based on operational value, DB/broker load, and collection duration.
3. Set `scrape_timeout` **shorter than** `scrape_interval` and bound collector/DB query timeouts.
4. Monitor `scrape_duration_seconds`, `scrape_samples_scraped`, exporter connection count, resources, and errors.
5. When scaling targets, avoid one exporter querying dozens of sources serially; evaluate multi-target designs or bounded per-instance deployment.
6. Maintain a rollback plan whenever enabling a new collector raises query time or cardinality.

If scrape timeout is too short, a slow exporter causes Prometheus to mark `up=0` even while the database is healthy. If too long, collection queries burden the source and tie up resources. Measure empirically and balance carefully.

### 9.3. Labels and Recording Rules

`service`, `environment`, `cluster`, `instance`, and `datname` labels from discovery/target relabeling should remain stable. Never embed deployment timestamps or random IDs in labels unnecessarily. PromQL `sum by(service)` aggregates query output only—it does not delete underlying labels in TSDB. Recording rules reduce repeated query cost, at the expense of new series and evaluation/storage overhead.

## 10. Troubleshooting Along the Data Path

| Symptom | Diagnostic question | Remediation |
| --- | --- | --- |
| Exporter missing from `/targets` | Is the job loaded and discovery finding targets? | Verify `prometheus.yml`, `promtool check config`, discovery/relabeling |
| `up=0` | Can Prometheus connect to the exporter over HTTP? | Check DNS, port, network, TLS/auth, timeout, `lastError` |
| `up=1` yet `pg_up=0` | Can the exporter connect to DB and read stats? | Check DB network, `pg_hba`, role, password, CA, collector privileges |
| `pg_up=1` yet a metric is missing | Is the collector enabled/authorized? Did metric name change across versions? | Inspect `/metrics`, collector docs, label selectors |
| Exporter crashes on startup | Bad secret mount/flag or file read permissions? | Check redacted logs, container mount paths, UID/GID |
| `permission denied` | OS file permission or DB ACL? | Distinguish file read errors from SQL/ACL errors; fix at the right layer |
| PostgreSQL `password authentication failed` | Role password or secret rotation mismatch? | Update role password and secret file in sync; never log plaintext |
| PostgreSQL `no pg_hba.conf entry` | Client source address/auth method not allowed? | Review `pg_hba.conf` and network rules narrowly |
| `x509` / hostname mismatch | CA, server cert, or target hostname mismatch? | Supply valid CA/matching hostname; never disable TLS verify in production |
| RabbitMQ metrics vanish after upgrade | Did plugin/endpoint or scrape config change? | Check `rabbitmq_prometheus`, port `15692`, plugin/versions |
| Redis exporter drops some metrics | ACL missing commands or collector disabled? | Review exact Redis ACL/flags; avoid granting `+@all` |
| Kafka lag metrics explode series | Did topic/partition/group labels grow? | Tune collector/retention, recording rules, and scoped ACLs |
| Grafana `No data` | Does Prometheus have raw metrics? | Check `up`, exporter-specific health, labels, time range, data source |
| TSDB RAM/CPU grows | Did samples/labels/cardinality rise after adding exporter? | Inspect `prometheus_tsdb_head_series`, `scrape_samples_scraped`, collectors |
| Alert silent while DB is down | Did the target vanish or fail rule evaluation? | Check `pg_up`, `up`, `/rules`, expected targets, external monitoring |

### 10.1. Seven-Step Runbook

1. **Is Prometheus alive/ready?** Check `/-/healthy`, `/-/ready`, and `/targets`.
2. **Is the exporter in the target list?** If not, inspect discovery and relabeling.
3. **Did HTTP scrape succeed?** Check `up{job="postgres-exporter"}` and `lastError`.
4. **Did the exporter reach its source?** Check `pg_up` (or equivalent exporter health metric) and redacted logs.
5. **Permissions and secrets?** Verify user, database/ACL, secret mounts, network, TLS, and rotation; never escalate privileges blindly.
6. **Which metric is missing?** Query the raw metric, check enabled collectors, exporter version, and `metric_relabel_configs`.
7. **Dashboards/rules?** Check PromQL, `group-by`, Grafana data source, recording/alerting rules, time range, and series counts.

Investigate at **the first failing stage**—never tweak Grafana before confirming the exporter has data. Never grant `GRANT ALL`, disable TLS verification, or print passwords as a shortcut.

## 11. Rotation, Backup, Auditing, and Access Limits

### 11.1. Credential Rotation Workflow

1. Inventory exporters, DB/broker identities, secret mounts, owners, endpoints, and dependencies.
2. Provision a new credential for the **dedicated account**; where supported, allow a brief dual-valid overlap window.
3. Update the secret store and mounts; verify the exporter process actually picks up the new secret (reload or controlled restart per version).
4. Verify exporter-specific health and `up` over multiple scrape cycles.
5. Revoke the old credential, audit logs, and confirm no clients still use it.
6. Check alerts/dashboards and failure counters, recording the rotation timestamp.

Updating a secret file on disk **does not mean** the running process reloaded it. If an exporter reads secrets only at startup, schedule a controlled restart.

### 11.2. Keep Sensitive Data Out of Telemetry

Even a monitoring account can encounter sensitive metadata: SQL statements, customer-identifying database names, consumer group names, Redis key patterns, or RabbitMQ queue names. Never copy raw sensitive strings into Prometheus labels, HELP text, exemplars, or alert annotations.

Whenever collecting an identifying dimension, audit cardinality and who has query access to Prometheus, Grafana, remote write, and backups. Prometheus TSDB stores **metric name + all labels**, so removing a label from a Grafana legend does not erase it from storage.

## 12. Exercises and Self-Check Questions

**Exercise 1 — Architecture.** Diagram both legs: PostgreSQL exporter → PostgreSQL and Prometheus → exporter. What identity does each leg use, and why should secrets never be shared across them?

**Exercise 2 — Dedicated role.** In test PostgreSQL, create `prometheus_exporter`, grant only approved monitoring rights, verify `rolsuper=false`, and test reading required stats. Record which collectors truly need `pg_monitor` beyond `pg_read_all_stats`.

**Exercise 3 — Failure isolation.** Prometheus reports `up{job="postgres-exporter"}=1` while `pg_up=0`. List at least five possible causes and where to check each.

**Exercise 4 — Network.** Why should you avoid publishing `postgres:5432` or `postgres-exporter:9187` on all host interfaces just so Grafana can display metrics?

**Exercise 5 — Password file.** Explain why `postgres_exporter`'s password file in the lab is a mounted plaintext file, whereas Redis exporter's password file can require a JSON mapping format.

**Exercise 6 — Redis ACL.** Group the Redis permissions an exporter needs for memory/connections, risky commands not to grant by default, and key-level metrics that risk data leakage.

**Exercise 7 — RabbitMQ.** RabbitMQ includes `rabbitmq_prometheus`; why are network policies/controls still required on port 15692, and what problem can per-queue metrics cause?

**Exercise 8 — Kafka.** An exporter emits a metric across 12 brokers × 100 topics × 20 partitions. Compute theoretical series count and samples/minute at a 15s scrape interval when all combinations exist.

**Exercise 9 — PromQL.** Why use `rate(pg_stat_database_xact_commit[5m])` for commits/second rather than `rate(pg_stat_database_numbackends[5m])`?

**Exercise 10 — Security review.** Propose a checklist covering users/roles, transport TLS, ACL/network, secret rotation, exporter collectors, and labels.

**Exercise 11 — Alerts.** Write two separate alert expressions for exporter HTTP DOWN and exporter failing to connect to the database. Why cannot one alert replace both?

**Exercise 12 — Prometheus limitations.** If an exporter target disappears from service discovery or Prometheus itself stops, why can `up == 0` alone miss the loss of monitoring?

**Reference answers:** (1) Two independent connections and identities. (2) Monitoring accounts must never gain DML/DDL/superuser; `pg_monitor` itself remains fairly broad. (3) Wrong password, network, `pg_hba`, TLS, database name, role, collector. (4) Grafana queries Prometheus and needs no public DB/exporter exposure. (5) Each project defines its own credential schema; never guess from flag names. (6) Allowlist commands and avoid broad key export/`SCAN`. (7) Endpoints/labels leak topology and inflate series count. (8) `12 × 100 × 20 = 24,000` combinations; `24,000 × 4 = 96,000` samples/minute. (9) Commits are a Counter, connections are a Gauge. (10) Separate identities, least privilege, TLS, secrets, and data governance. (11) `up=0` is Prometheus→exporter failure; `pg_up=0` is exporter→DB failure. (12) Series can disappear and Prometheus cannot evaluate rules when down itself.

## 13. Pre-Production Operations Checklist

- [ ] Selected the right exporter or built-in metrics endpoint for the running product/version.
- [ ] Dedicated exporter account/identity provisioned; no admin/superuser or app credentials reused.
- [ ] Permissions audited per collector; no habitual `GRANT ALL`.
- [ ] Database/broker allows connections strictly from authorized exporter addresses or workload identities.
- [ ] Prometheus reaches only the exporter's HTTP/HTTPS endpoint; both authentication hops remain independent.
- [ ] Secrets/tokens/private keys reside in a secret store or protected mount—never in Git, logs, metric labels, or CLI args.
- [ ] TLS CA/hostname verified; certificate validation never disabled in production.
- [ ] HTTP metrics endpoint, Prometheus API, and Grafana restricted to authorized users/services.
- [ ] Both `up` and exporter-specific health like `pg_up` verified; team knows how to separate failures.
- [ ] `scrape_interval`, timeouts, and collectors avoid overloading the database/broker.
- [ ] Evaluated label cardinality/churn, sensitive metadata, recording/alerting rules, and downstream remote write.
- [ ] Runbook, rotation/revocation, auditing, rollback, and external monitoring for Prometheus outages are in place.

## 14. Official Documentation and Project Sources

- [Prometheus Community postgres_exporter](https://github.com/prometheus-community/postgres_exporter) — version configuration, datasources, collectors, and database grants.
- [PostgreSQL predefined roles](https://www.postgresql.org/docs/current/predefined-roles.html) — details on `pg_monitor`, `pg_read_all_stats`, `pg_read_all_settings`, and `pg_stat_scan_tables`.
- [Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `scrape_configs`, TLS/auth, discovery/relabeling, and remote write.
- [Redis/Valkey exporter](https://github.com/oliver006/redis_exporter) — Redis ACLs, password files, TLS, and collectors.
- [RabbitMQ monitoring](https://www.rabbitmq.com/docs/monitoring) — Prometheus plugin and metrics endpoint.
- [Prometheus best practices: naming](https://prometheus.io/docs/practices/naming/) — metric naming, labels, and cardinality.

**Conclusion:** an exporter is an **observability bridge**, not an administrative account. Solid deployments grant strictly scoped read-only statistics access at the source, protect exporter↔database and Prometheus↔exporter hops independently, and govern secrets, networking, TLS, collectors, and cardinality intentionally. When issues arise, trace **target discovery → `up` → exporter-specific health → DB grants/connectivity → raw metrics → PromQL/Grafana**, rather than escalating privileges or disabling security to get data at any cost.