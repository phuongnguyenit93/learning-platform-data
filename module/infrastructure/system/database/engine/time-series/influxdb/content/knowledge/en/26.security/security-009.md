# Preventing Token and Sensitive Data Leaks in Logs and Dashboards

> **Chapter:** Security  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Protecting credentials and observability data across InfluxDB 1.x, 2.x, 3 Core/Enterprise, Telegraf, and Grafana. This lesson focuses on tokens, authorization, TLS, secret stores, access/query logs, dashboard access, and incident response when secrets are exposed.

## 1. Security Objectives and Threat Model

A time-series system typically collects data from many servers, applications, sensors, and industrial equipment. Data passes through several components before appearing on a dashboard:

~~~mermaid
flowchart LR
    A["Devices / applications"] --> B["Telegraf / SDK"]
    B --> C["InfluxDB"]
    C --> D["Grafana datasource"]
    D --> E["Dashboard / Alert"]
    B --> F["Application logs"]
    C --> G["Server / access / query logs"]
    D --> H["Grafana logs / exports"]
    F --> I["Log platform"]
    G --> I
    H --> I
~~~

Each hop can expose two classes of information:

- **Authentication credentials:** API tokens, operator tokens, usernames/passwords, client private keys, webhook secrets, cookies, session tokens.
- **Sensitive data:** person names, emails, locations, asset IDs, device IDs linkable to individuals, internal IP addresses, production states, process parameters, operational data, or customer information.

Common leak paths:

1. Tokens committed to Git, config files, Docker images, or deployment scripts.
2. Tokens appearing in command-line arguments, shell history, environment dumps, or debug logs.
3. HTTP access logs recording URLs with query strings containing passwords/tokens or query texts holding private data.
4. Applications logging full request headers, client configs, or objects containing token fields.
5. Grafana storing tokens in `jsonData`, dashboard variables, annotations, or query text.
6. Users with dashboard view rights also being able to query the data source directly.
7. Dashboard exports, CSVs, screenshots, alert notifications, or shared links containing data beyond their original scope.
8. Backups, log archives, or secret files having overly broad read permissions.

The goal is not merely masking tokens in the UI. You must limit permissions inside InfluxDB, supply secrets securely per workload, protect transport, minimize collected sensitive data, and control who can query or export data.

## 2. Classify Data Before Designing

Identify data categories before choosing tags, fields, logs, or dashboards.

| Category | Examples | Handling |
| --- | --- | --- |
| Authentication secrets | API tokens, passwords, private keys, webhook keys | Never write into measurements, tags, fields, queries, dashboards, or logs |
| Direct identifiers | Full names, emails, phone numbers, customer IDs | Do not collect unless needed operationally; if needed, separate business stores and use surrogate IDs |
| Re-identifiable data | IPs, locations, serial numbers, device IDs tied to individuals | Assess linkability, restrict readers, and cap retention |
| Internal operational data | Hostnames, sites, production lines, machine states | Scope permissions by team and environment |
| Aggregated metrics | Average CPU, error rates, per-minute temperatures | Generally suited for broader dashboard sharing if devoid of sensitive identifiers |
| Technical metadata | Query text, stack traces, request IDs | Strip credentials and sensitive payloads before logging |

Never assume a value is harmless just because it is not a person's name. For instance, `sensor_id` may map to a patient record or home address. Even a random device ID can be personal data if another system maps it to an owner.

### 2.1. Data Minimization Principles

Before writing a field or tag, ask:

- Is this data needed for operations, alerting, or analysis?
- Can it be replaced with a pseudonymous ID or aggregated group?
- Is full precision needed, or are time buckets/rounded values enough?
- Who needs raw data? Who needs only aggregated numbers?
- Is the retention period aligned with the purpose?
- Will this data be exported to logs, dashboards, alerts, or other BI systems?

Never use InfluxDB as a secret store. Both tags and fields can be queried; fields are not a safe place to hide tokens merely because they are not indexed like tags.

## 3. How Authorization Differs Across InfluxDB Generations

Authentication and permission models change across generations. Never copy token-creation approaches blindly across versions.

| Version | Primary Mechanism | Permission Granting | Security Notes |
| --- | --- | --- | --- |
| InfluxDB 1.x | Username/password, HTTP authentication | `READ`/`WRITE`/`ALL` per database; admin has broad privileges | Auth protects only HTTP API; other input protocols are unauthenticated |
| InfluxDB 2.x | API tokens | Operator, All Access, Read/Write per bucket | Token hashing enabled by default starting in 2.9.0 |
| InfluxDB 3 Core | Token authorization | Operator and named admin tokens, both with full permissions | Does not have Enterprise's database resource tokens |
| InfluxDB 3 Enterprise | Admin tokens and resource tokens | Database token read/write; system token read-only | Tokens can be scoped to database/system resources |

With InfluxDB 3 Core, pay special attention: current Core docs describe operator tokens and named admin tokens; both have system-wide administrative privileges. Database tokens and system tokens are InfluxDB 3 Enterprise resource tokens. If a Core deployment needs to split per-database read/write privileges across workloads with different trust levels, do not assume you can issue scoped tokens like Enterprise.

## 4. InfluxDB 1.x: Enabling HTTP Authentication and Scoping Permissions per Database

InfluxDB 1.x uses accounts and passwords. If HTTP authentication is disabled, every HTTP request can access data without credentials.

In the configuration file, inspect the HTTP section:

~~~toml
[http]
  enabled = true
  bind-address = ":8086"
  auth-enabled = true
  https-enabled = true
  https-certificate = "/etc/ssl/influxdb/influxdb.pem"
  write-tracing = false
  pprof-enabled = true
  pprof-auth-enabled = true
  ping-auth-enabled = true
~~~

Meaning:

- `auth-enabled = true` requires credentials for the HTTP API.
- `https-enabled = true` enables HTTPS; certificates must be valid and securely managed.
- If profiling is enabled, protect profiling endpoints with authentication.
- Do not enable `write-tracing` in production without a clear diagnostic need.

Create separate accounts per workload rather than using admin:

~~~sql
CREATE USER "telegraf_writer" WITH PASSWORD 'REPLACE_FROM_SECRET_STORE';
GRANT WRITE ON "telemetry" TO "telegraf_writer";

CREATE USER "grafana_reader" WITH PASSWORD 'REPLACE_FROM_SECRET_STORE';
GRANT READ ON "telemetry" TO "grafana_reader";
~~~

This illustrates InfluxDB 1.x; passwords must be supplied at deployment time from a secret store, never committed as sample strings in repositories.

`READ`/`WRITE` permissions are granted per database. Admin accounts have broad rights across all databases and administrative actions. Never use admin accounts in Telegraf, Grafana, or applications that only need to write/read data.

### 4.1. Important Limitation of Authentication in 1.x

InfluxDB 1.x documents authentication at the HTTP request scope. Certain service endpoints/input plugin protocols like Graphite or collectd are not protected by the same HTTP authentication mechanism. If enabling those listeners:

- Bind only to required private interfaces/networks.
- Use firewalls or network policies to restrict connection sources.
- Disable unused listeners.
- Never expose unauthenticated ingestion endpoints to the Internet or user networks.
- If authentication is needed for non-HTTP protocols, place a suitable gateway/proxy layer in front of the listener.

HTTP authentication does not replace network segmentation.

## 5. InfluxDB 2.x: Per-Bucket Tokens and Token Hashing

InfluxDB 2.x uses API tokens to authenticate requests. Tokens are tied to users/organizations and permissions on resources.

Common types:

- **Operator token:** broad administrative rights across all organizations.
- **All Access token:** read/write all resources within a single organization.
- **Read/Write token:** read-only, write-only, or both on selected buckets.

Example creating a write token for one bucket:

~~~bash
influx auth create \
  --org factory-ops \
  --write-bucket BUCKET_ID \
  --description "telegraf-writer"
~~~

Read token for Grafana:

~~~bash
influx auth create \
  --org factory-ops \
  --read-bucket BUCKET_ID \
  --description "grafana-reader"
~~~

Replace `BUCKET_ID` with the real bucket ID. Save the token immediately when returned; tokens are displayed to the creator only at issuance. Never store tokens in committed shell scripts.

### 5.1. Token Hashing Starting in InfluxDB OSS 2.9.0

InfluxDB OSS 2.9.0 and later enable on-disk token hashing by default. Old tokens are converted to hashes on first startup with hashing enabled; original token strings cannot be retrieved from the database after conversion.

| InfluxDB OSS 2.x Version | Token Hashing |
| --- | --- |
| 2.9.0 and later | Enabled by default |
| 2.8.x | Supported, disabled by default |
| 2.7 and earlier | Not supported |

Before the first startup on 2.9.0:
- Confirm which tokens every workload needs.
- Store active tokens in a secret manager.
- Ensure the operator token required for restore/backup is also managed.
- Review recovery runbooks and token replacement procedures.

Once tokens are hashed, if a token string is lost, create a replacement token and update clients. Do not attempt to recover plaintext from database files. Disabling hashing after tokens are hashed does not revert existing tokens back to plaintext.

## 6. InfluxDB 3 Core and Enterprise: Do Not Confuse Admin Tokens with Database Tokens

InfluxDB 3 Core enables token authorization by default. The first token is the operator token named `_admin`; named admin tokens also carry full permissions.

Admin tokens:
- Can manage other tokens.
- Have permissions over server actions and APIs.
- Are unsuitable for handing to a dashboard viewer or an agent that only needs to write telemetry.
- Must be protected as system administration credentials.

Core supports operator tokens and named admin tokens. Named admin tokens can have expirations and be revoked; the operator token has a dedicated regeneration workflow. The token string is shown only upon creation.

InfluxDB 3 Enterprise adds resource tokens:

- **Database token:** `read`, `write`, or both permissions on specific databases.
- **System token:** read permission on certain system information endpoints such as `health`, `metrics`, or `ping`.

Example creating a database write-only token in Enterprise:

~~~bash
influxdb3 create token \
  --permission "db:telemetry:write" \
  --name "telegraf-telemetry-writer" \
  --expiry 90d
~~~

Read-only token example:

~~~bash
influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "grafana-telemetry-reader" \
  --expiry 90d
~~~

This syntax applies to Enterprise resource tokens. Do not use these commands as if InfluxDB 3 Core had database tokens. In Core, only admin tokens are documented; if a service or data source uses a Core token, that credential carries far broader permissions than routine read/write tasks.

### 6.1. Never Disable Authentication to "Make Grafana Access Easier"

InfluxDB 3 Core's `--without-auth` option disables authentication for all server actions, CLI commands, and HTTP APIs. Requests then require no token.

Use unauthenticated mode only in isolated local environments containing no real data and no untrusted network connectivity. Never use it as a fix for token errors, data source errors, or Grafana configuration issues.

## 7. Issuing Task-Specific Tokens and Credential Lifecycle

Every workload should have a separate identity:

| Workload | Required Permissions | Should Not Grant |
| --- | --- | --- |
| Telegraf writer | `WRITE` to target bucket/database | Operator, admin, unnecessary data read access |
| Grafana data source | `READ` on dataset dashboard displays | `WRITE`, admin tokens |
| Query application | `READ` on target bucket/database | Organization-wide/server-wide privileges |
| Administrative job | Admin privileges needed for that specific task | Shared credentials with runtime applications |
| Health checker | Only needed health/metrics call rights | Shared writer/admin tokens when a system token exists |

Best practices:

1. Name tokens by workload, environment, permission, and owner.
2. Grant exact minimum resources and actions.
3. Set expirations if supported by the version/edition and automation can rotate them.
4. Record token ID/name, creation date, expiration date, and usage location; never record plaintext tokens.
5. Separate tokens across dev, test, staging, and production.
6. Never share one token across Telegraf, Grafana, and multiple applications.
7. Check everywhere a token is used before revoking it.
8. Establish workflows to issue new tokens, update clients, verify, and revoke old tokens.

Never paste tokens into tickets, chat, email, screenshots, or guides. When requesting support, share token name/ID, error timestamp, status code, and request ID; never send the secret.

## 8. Transmitting Tokens Safely via HTTP and TLS

For modern APIs, prefer sending tokens in the HTTP `Authorization` header:

- InfluxDB 2.x: `Authorization: Token ...`
- InfluxDB 3 Core API: `Authorization: Bearer ...`
- InfluxDB 3 v2-compatibility endpoint: can use `Authorization: Token ...`
- InfluxDB 1.x: Basic authentication via header where appropriate.

Illustrative header example:

~~~http
POST /api/v3/query_sql HTTP/1.1
Host: influxdb.example.internal:8181
Authorization: Bearer <TOKEN_FROM_SECRET_STORE>
Content-Type: application/json
~~~

Never put tokens or passwords in URL query strings. URLs are frequently recorded in:
- InfluxDB HTTP access logs.
- Reverse proxies, ingresses, load balancers.
- Browser history, shared links, and monitoring.
- APM spans or exceptions that log the request URL.

InfluxDB 3 supports query-string authentication for v1 API compatibility, but that capability does not make query strings a safe place to pass credentials. Use the `Authorization` header instead.

### 8.1. Enabling TLS

For InfluxDB 3 Core, configure certificate and private key:

~~~bash
influxdb3 serve \
  --tls-cert /etc/influxdb3/tls/server.crt \
  --tls-key /etc/influxdb3/tls/server.key \
  --tls-minimum-version tls-1.2
~~~

InfluxDB 3 Core supports minimum `tls-1.2` or `tls-1.3`; documented default is TLS 1.2. The private key must have ownership and permissions restricting read access strictly to the service account and authorized administrators.

When TLS terminates at a reverse proxy:
- Protect the client-to-proxy leg with TLS.
- If proxy and InfluxDB span hosts/networks outside the same trust boundary, protect the proxy-to-InfluxDB leg as well.
- Never trust identity headers from arbitrary clients; the proxy must strip forged headers and set trusted headers itself.
- Never write `Authorization` headers to access logs.
- Open InfluxDB ports only to the proxy and authorized workloads.

Never enable certificate-verification bypass in production. If using a private CA, install the CA into client trust stores rather than turning off TLS checks.

## 9. Storing Tokens in Applications and SDKs

Spring Boot, Java, Python, or Go applications should retrieve secrets from a secret manager, secret mount, or runtime environment supplied by the deployment platform.

Principles:
- Never hard-code tokens in source code or test fixtures.
- Never place tokens in committed `application.yaml` files.
- Avoid passing tokens as command-line arguments whenever possible.
- Never print entire configuration objects.
- Never log request headers, HTTP client options, or exceptions containing `Authorization`.
- Never serialize tokens into JSON events or message queues.
- Never instantiate a new client with an admin token per request.

With the InfluxDB 3 CLI, use the `INFLUXDB3_AUTH_TOKEN` environment variable so the CLI picks up the token automatically:

~~~bash
# INFLUXDB3_AUTH_TOKEN is injected by the service environment/secret manager.
influxdb3 query --database telemetry \
  "SELECT * FROM sensor_readings LIMIT 10"
~~~

The variable value must be supplied by a secret manager or service environment. Avoid typing raw tokens after `--token` because commands can appear in shell history or process listings.

### 9.1. Avoiding Indirect Credential Logging

Some mistakes do not print the token directly yet still expose secrets:

~~~java
// Do not do this:
log.info("Influx configuration: {}", properties);
log.debug("Request headers: {}", request.headers());
log.error("Influx request failed: {}", fullRequestUrl, exception);
~~~

Log non-sensitive metadata instead:

~~~java
log.info(
    "Influx write failed: database={}, operation={}, status={}, requestId={}",
    databaseName,
    "write",
    statusCode,
    requestId
);
~~~

Do not log token prefixes/suffixes without an approved auditing requirement. Token name or token ID is usually enough to identify which credential to inspect without exposing secret substrings.

## 10. Using Telegraf Secret Stores Instead of Writing Tokens in `telegraf.conf`

Telegraf supports secret store plugins to pull credentials from OS keyrings, Docker secrets, systemd credentials, encrypted files, HTTP secret stores, or HashiCorp Vault depending on plugin and version.

Secret references have the syntax:

~~~text
@{store_id:secret_name}
~~~

Example using OS keyring:

~~~toml
[[secretstores.os]]
  id = "local_secrets"

[[inputs.mem]]

[[outputs.influxdb_v3]]
  urls = ["https://influxdb.example.internal:8181"]
  token = "@{local_secrets:influxdb_writer}"
  database = "telemetry"
~~~

The value of `influxdb_writer` is managed in the secret store, avoiding real tokens in the TOML file. Telegraf resolves the secret at runtime and protects it in memory.

Not every option of every plugin supports secret references. Use the `@{...}` syntax only on options documented by the plugin as secret-capable; otherwise Telegraf can report a configuration error.

### 10.1. Common Secret Stores

| Secret Store | Minimum Documented Telegraf Version | Secret Source |
| --- | --- | --- |
| OS keyring | 1.25.0+ | Windows Credential Manager, Linux kernel keyring, macOS Keychain |
| JOSE | 1.25.0+ | Encrypted secret file |
| Docker | 1.27.0+ | Docker secrets mounted at `/run/secrets` |
| HTTP | 1.27.0+ | Secret service over HTTP |
| OAuth2 | 1.28.0+ | OAuth2 service supporting client credentials |
| systemd | 1.29.0+ | systemd credentials |
| HashiCorp Vault | 1.37.0+ | Vault API |

Docker secrets example:
- Create the secret in Docker/Swarm.
- Mount the secret into the Telegraf container.
- Configure the Docker secret store plugin.
- Reference the secret in the output plugin.
- Restrict read access on `/run/secrets` to required containers.

systemd credentials example:
- Provision the credential to the service via systemd.
- Allow only the Telegraf service to read the credential at runtime.
- Configure the systemd secret store with its own ID.
- Never place tokens in `ExecStart=` or command-line arguments.

### 10.2. Using Environment Variables When No Secret Store Exists

Telegraf supports environment variable substitution in TOML syntax:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["${INFLUX_HOST}"]
  token = "${INFLUX_TOKEN:?INFLUX_TOKEN must be set}"
  database = "telemetry"
~~~

Environment variables must be passed to the Telegraf process by systemd, the container orchestrator, or secret injection. Never store token values in committed files.

Environment variables are better than hard-coding, yet can still be read by anyone with process access, container diagnostics, or environment dumps. For production, prefer a dedicated secret store where possible.

### 10.3. Memory Locking

Telegraf locks memory pages holding secrets to reduce the chance of swapping to disk. The OS must permit sufficient locked memory; Telegraf documentation recommends checking the `ulimit -l` limit.

If Telegraf warns that the locked-memory limit is too low:
- Count the secret stores/secrets in use.
- Raise the limit for the service account per deployment requirements.
- Do not grant unnecessary memory-lock privileges to other processes.
- Re-check for warnings on service startup.

## 11. Configuring Grafana Data Sources: Secrets Must Reside in `secureJsonData`

Grafana data sources have two critical configuration blocks:

- `jsonData`: regular settings such as URL, database, organization, query language.
- `secureJsonData`: passwords, tokens, API keys, and secrets that Grafana encrypts before storing.

Never place tokens in `jsonData`, dashboard JSON, or panel queries. Grafana documentation warns that users with Viewer rights can read `jsonData` in plaintext; `secureJsonData` is sent to the server and encrypted when stored.

InfluxDB 3 SQL provisioning example:

~~~yaml
apiVersion: 1

datasources:
  - name: InfluxDB-v3
    type: influxdb
    access: proxy
    url: https://influxdb.example.internal:8181
    jsonData:
      version: SQL
      dbName: telemetry
      httpMode: POST
      insecureGrpc: false
    secureJsonData:
      token: $INFLUX_GRAFANA_TOKEN
~~~

`INFLUX_GRAFANA_TOKEN` must be supplied to Grafana by a secret manager or deployment environment. The provisioning file contains only the variable reference, never the plaintext token.

InfluxDB 2.x Flux example:

~~~yaml
apiVersion: 1

datasources:
  - name: InfluxDB-v2
    type: influxdb
    access: proxy
    url: https://influxdb-v2.example.internal:8086
    jsonData:
      version: Flux
      organization: factory-ops
      defaultBucket: telemetry
    secureJsonData:
      token: $INFLUX_GRAFANA_TOKEN
~~~

For InfluxDB 1.x or InfluxQL compatibility, passwords or `Authorization` header values must likewise go into `secureJsonData`, never `jsonData`.

### 11.1. Protecting Provisioning Files

Grafana encrypts secure fields in its database after provisioning, yet provisioning files remain files on disk. Therefore:

- Never write plaintext tokens into provisioning YAML.
- Use environment variables or secret injection.
- Restrict file and directory permissions on provisioning folders.
- Never print environments when debugging containers.
- Never upload provisioning files containing secrets to tickets.
- Never commit rendered files after secret substitution has occurred.
- When rotating tokens, update the secret source and provisioning through a controlled deployment workflow.

Never use dashboard variables in place of data source tokens. Dashboard variables are UI/query data, not a secret store.

## 12. Dashboard Permissions Do Not Automatically Restrict Data Source Queries

This is a very common misconfiguration.

Folder permissions in Grafana control who can view/edit dashboards, alert rules, and resources inside folders. However, data source query permissions are a separate layer.

By default, users within the same Grafana organization can query organization data sources, including Viewers. In Grafana Enterprise and Grafana Cloud, you can configure data source permissions to restrict query, edit, and admin rights. This data source permissions feature is not available in Grafana OSS.

Therefore:
- Do not assume Viewers can run only queries embedded in dashboards.
- Do not treat folder permissions as row-level security for InfluxDB.
- Do not treat hiding panels or dashboard variables as data protection.
- Enforce permissions in InfluxDB using appropriate tokens and database/bucket permissions.
- If data must be separated by user group, use separate data sources/tokens, appropriate data source permissions, or separate Grafana instances/organizations along trust boundaries.

### 12.1. The Database Field in Grafana Is Not a Security Boundary

The `dbName`/Database field of an InfluxDB data source sets the default database for queries. It does not automatically prevent queries from targeting another database if the InfluxDB token has access to that database.

Actual permissions must be enforced at InfluxDB:
- InfluxDB 1.x: `READ`/`WRITE` grants per database.
- InfluxDB 2.x: token scope per bucket.
- InfluxDB 3 Enterprise: database resource token per action.
- InfluxDB 3 Core: admin tokens have full permissions; never expose a Core data source carrying an admin token to users outside the same trust boundary.

For InfluxDB 3 Core, if a Grafana data source requires a token, current Core tokens are admin tokens. Any user able to execute queries through that data source can exercise the broad permissions that token carries. Do not expose this data source to untrusted Viewer groups; consider InfluxDB 3 Enterprise resource tokens or an intermediary proxy/service architecture returning only constrained data.

## 13. Designing Dashboards That Do Not Expose Data Beyond Intended Scope

Anyone with dashboard view permissions can see panel values, legends, tooltips, annotations, and sometimes export data as CSV/JSON. Therefore, include in dashboards only the fields needed for operational decisions.

Instead of displaying direct identifiers:

~~~sql
-- Do not include customer names/emails on dashboards unless required
SELECT
    time,
    customer_email,
    device_serial,
    temperature_c
FROM sensor_readings
~~~

Prefer pseudonymous or aggregated data:

~~~sql
SELECT
    date_bin(INTERVAL '5 minutes', time) AS time,
    site_code,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY 1, site_code
ORDER BY time
~~~

The second example returns only time buckets, site codes, and average temperatures. Exact SQL syntax should be verified against the running InfluxDB 3 engine/version.

Design principles:

- Never put passwords, tokens, API keys, cookies, or session IDs into tags/fields.
- Minimize PII in measurements and tags; use pseudonymous IDs when linkage is required.
- Do not display raw payloads when the dashboard only needs counts/averages/percentiles.
- Do not place customer names, emails, phone numbers, or addresses in legends/annotations.
- Never pass sensitive data via query strings on dashboard URLs.
- Constrain dashboard variables to permitted value lists; never treat variables as access control.
- Name panels and alerts without revealing confidential details.
- Review data in CSV exports, screenshots, and notifications before sharing.
- Never embed screenshots of dashboards containing production details in public docs.

Hiding a panel does not protect data if users still have permission to query the data source. To protect data, restrict access at the source or expose only a data source backed by filtered projections.

## 14. Protecting Dashboard JSON, Variables, and Alert Annotations

Dashboard JSON can contain:
- SQL/Flux/InfluxQL queries.
- Data source UIDs and database/bucket names.
- Variable queries and variable values.
- Panel links, drilldown links, and annotations.
- Alert rule expressions or operational descriptions.

Before exporting a dashboard or committing JSON to Git:
1. Scan for strings resembling tokens, passwords, URLs with userinfo, and private keys.
2. Check query literals for emails, phone numbers, personal IDs, or customer details.
3. Remove static variables containing secrets or sensitive values.
4. Check panel links and URLs for sensitive query parameters.
5. Check annotations and runbook URLs for access tokens.
6. Verify referenced provisioning files do not contain plaintext secrets.

Alert annotations are often sent over email, Slack, webhooks, or incident platforms. Never put tokens, sensitive payloads, or unnecessary PII in summaries/descriptions. Alerts can be forwarded, archived, or viewed on responders' personal devices.

## 15. What Information Can Logs Expose?

Logs support troubleshooting and operations, yet are also a data store requiring protection.

| Log Source | Potentially Exposed Information | Control |
| --- | --- | --- |
| InfluxDB HTTP access log | URL, database, query text, user, request ID | Never put credentials in URLs; restrict access log access |
| Reverse proxy / ingress | Request path, query string, headers if logged | Redact `Authorization`/`Cookie` and sensitive query params |
| Application logs | Request payloads, exceptions, config objects, headers | Allowlist fields; never log tokens/payloads by default |
| Telegraf logs | Plugin errors, config parsing, debug details | Never dump resolved configs; restrict debug |
| Grafana logs | Data source errors, query diagnostics, user context | Never log secure fields or unneeded response data |
| APM / tracing | URLs, attributes, span tags, exception metadata | Redact headers, query values, PII |
| Shell / CI logs | Commands, environment, expanded variables | Never echo secrets; disable shell tracing when injecting secrets |

Do not assume servers automatically redact every secret in every place. Inspect each log source, reverse proxy, collector, and APM agent.

## 16. InfluxDB 1.x: Access Logs Can Contain URLs and Queries

InfluxDB 1.x documentation notes that HTTP access logs record request method, request URI, database, query text, response code, and request ID. For example, `GET /query` can log the entire query string.

One InfluxDB 1.x `POST` log example shows password field `p` in the body replaced with `[REDACTED]`. Do not infer that every proxy, `GET` URL, custom log, or plugin uses the same redaction behavior.

Safe practices:

- Prefer `POST` for queries rather than placing long queries in `GET` URLs where appropriate.
- Never pass `u`/`p` in URLs.
- Use Basic `Authorization` headers over HTTPS.
- Audit reverse proxy and load balancer access logs.
- Never log the `Authorization` header.
- Restrict log read permissions because query text can reveal internal details.
- Protect log files, rotate them, and enforce appropriate retention.
- If access logs ship to a centralized system, apply redaction before indexing.

The fact that password `p` is redacted in one log format does not guarantee URLs, queries, bodies, or logs in other components are clean.

## 17. InfluxDB 3: Protecting Tokens and Query Diagnostics

InfluxDB 3 Core supports header-based authentication schemes such as `Bearer` and `Token`, alongside query-string authentication for v1 API compatibility. Never use query-string authentication in production when the `Authorization` header can be used.

InfluxDB 3 Core log levels:
- `error`: errors.
- `warn`: warnings and errors.
- `info`: informational messages, warnings, and errors; default.
- `debug`: more detailed diagnostic information.
- `trace`: very verbose, can generate high log volume.

In production:
- Use `info` or a level aligned with operational policy.
- Enable `debug`/`trace` only temporarily and scoped to the component under investigation.
- Record who enabled verbose logging, when it was enabled, and when it was turned off.
- Inspect query diagnostics and log systems before sharing.
- Never place secrets or personal data in SQL literals, request URLs, or error messages.

InfluxDB 3 Core caps the number of entries in the query log; the current documented default is 1000 entries. Starting in 3.11, `--query-log-size` was renamed to `--query-log-max-entries`; the old name remains a deprecated alias. Query logs and log archives remain operational data requiring access control and retention limits.

## 18. Logging in Applications, Telegraf, and Centralized Platforms

### 18.1. Allowlist-Based Logging

Fields safe to log:
- Timestamp and log level.
- Service name, environment, and operation.
- Configured database/bucket (if non-sensitive).
- HTTP status code, duration, and request/correlation ID.
- Token name/ID for traceability, never the token secret.
- Error class and technical details stripped of credentials.

Never log:
- `Authorization` headers or `Cookie`s.
- Passwords, API tokens, private keys, connection strings with credentials.
- Full config objects.
- Full request/response bodies unless required.
- Sensor data or payloads with PII outside processing scope.
- Exception strings if a library embeds URLs containing secrets into messages.

### 18.2. Redaction at Log Collectors

When using Fluent Bit, Vector, OpenTelemetry Collector, Splunk, or Elasticsearch pipelines:
- Redact keys named `authorization`, `token`, `password`, `secret`, `api_key`, `cookie`.
- Strip or mask sensitive query parameters like `p`, `password`, `token`, `api_key`.
- Normalize user/email/phone fields into pseudonymous identifiers if correlation is needed.
- Never store request bodies by default.
- Write tests with fake values to confirm redaction works.
- Check both raw pre-transform logs and post-transform logs; protect both.

Redaction is a risk-reduction layer, not an excuse to deliberately write secrets to logs. Proper design means never logging secrets from the application in the first place.

### 18.3. Limiting Debug Mode in Telegraf

When enabling debug to troubleshoot plugins:
- Enable on a single test instance if possible.
- Never paste raw debug output into public tickets.
- Check whether plugin logs print URLs, usernames, or response bodies.
- Never run `env`, `printenv`, `set`, or dump resolved configs in CI logs.
- Disable debug once finished and verify log levels return to production settings.

## 19. Access Controls on Logs, Backups, and Artifacts

Logs and backups can hold the same sensitive data as the database. Apply matching controls:

- Allow only necessary operations/security teams to read logs.
- Use TLS and encryption at rest for log archives and backups.
- Separate log read access from InfluxDB admin privileges if required by organizational policy.
- Bound retention to purpose, regulations, and organizational policy.
- Rotate logs; purge temporary exports and artifacts per procedure.
- Protect backups, snapshots, dashboard exports, provisioning files, and CI artifacts.
- Inspect dump files before attaching them to incidents or sending them to third parties.
- Never use real production data in demo environments without approval.

Deleting data from a dashboard does not remove downloaded CSVs, screenshots, log archives, or old backups.

## 20. Token Rotation Procedure

When a token approaches expiration or needs replacement:

1. Identify token name/ID, owner, permissions, and all consuming workloads.
2. Create a new token with equivalent or narrower permissions.
3. Store the new token in the secret store.
4. Update Telegraf, Grafana, SDKs, or services in a controlled rollout.
5. Verify the new workloads authenticate and hold only needed permissions.
6. Monitor for 401/403 errors, write/read success, and dashboards.
7. Revoke the old token after confirming no workloads remain on it.
8. Record rotation timestamp, operator, and new token ID; never record plaintext.

In InfluxDB 2.x, existing token permissions cannot be edited directly; create a new token with the right scope and revoke the old one. In InfluxDB 3 Core, named admin tokens can be managed with expirations; operator tokens have a dedicated regeneration workflow. In Enterprise, database/system resource tokens can be created with required permissions and lifetimes.

Never revoke the old token before workloads migrate to the new token, except during a compromise requiring emergency containment.

## 21. Incident Response When Tokens or Sensitive Data Leak

If a token is discovered in Git, logs, dashboard exports, or tickets:

**Step 1 — Containment**
- Identify token name/ID, token type, permissions, and InfluxDB version.
- Identify applications, agents, dashboards, or pipelines using the token.
- Preserve necessary request IDs, timestamps, and logs without copying the plaintext secret again.

**Step 2 — Neutralize Risk**
- Revoke or regenerate the token according to version capabilities.
- If it is an operator/admin token, treat it as a system-wide administrative incident.
- Issue a replacement credential via the secret store.
- Update workloads and verify permissions.

**Step 3 — Investigation**
- Inspect access logs, proxy logs, Grafana audit/logs, and CI artifacts.
- Determine when the secret appeared, who had read access, and whether anomalous requests occurred.
- Check queries, writes, token creations/deletions, and config changes during the relevant window.
- Never conclude "not abused" merely because no authentication errors appeared.

**Step 4 — Purge Copies**
- Remove or scrub the secret from accessible files, dashboards, tickets, and artifacts.
- Clean Git history per repository procedures if the secret was committed.
- Assess old logs/backups; never destroy forensic evidence improperly.
- Update secret scanning rules to catch the same exposure pattern.

**Step 5 — Prevent Recurrence**
- Narrow token scopes.
- Reduce log/dashboard read access.
- Add redaction tests.
- Document rotation runbooks and credential ownership.
- Record lessons learned and remediation deadlines for remaining copies.

## 22. Example Secure Architecture for a Telemetry Pipeline

Typical architecture for InfluxDB 2.x or InfluxDB 3 Enterprise:

~~~mermaid
flowchart TD
    A["Sensor / Host"] --> B["Telegraf"]
    B -->|Write token: WRITE only| C["InfluxDB"]
    D["Grafana server"] -->|Read token: READ only| C
    C --> E["Time-series data"]
    D --> F["Dashboard"]
    G["Secret manager"] --> B
    G --> D
    H["Operator"] -->|Separate admin credential| C
    B --> I["Logs: no tokens"]
    D --> I
    C --> I
    I --> J["Log platform with RBAC, redaction, retention"]
~~~

Trust boundaries:

- Telegraf needs no data read permission if it only writes.
- Grafana needs no data write permission if it only renders dashboards.
- Administrative operators use separate credentials, never shared with runtime workloads.
- Secret manager is the source of tokens; never keep tokens in dashboards or repositories.
- The log platform receives only filtered data and restricts readers.
- Dashboards display only minimized data tailored to the viewer group.

If using InfluxDB 3 Core, full-privilege admin tokens are an architectural constraint to consider. Do not expose a data source holding that token to lower-trust user groups. If per-database read-only tokens are needed, use an edition supporting resource tokens or design an intermediary service/proxy enforcing scoped permissions and filtered data.

## 23. Pre-Production Verification Checklist

| Item | Question | Passing Criterion |
| --- | --- | --- |
| Version | Identified InfluxDB 1.x, 2.x, 3 Core, or Enterprise? | Using the right auth/token model |
| Auth | Is HTTP/API authentication enabled? | No unintended unauthenticated data endpoints |
| Network | Is InfluxDB open only to required clients? | Proper firewall/private network rules |
| TLS | Do client-server and proxy paths use valid TLS? | Certificate verification not bypassed |
| Token scope | Do tokens follow least privilege? | Writers lack admin; readers lack write |
| Core limitation | Using InfluxDB 3 Core with admin tokens? | That data source is not exposed to untrusted user groups |
| Rotation | Have owners, expirations, and runbooks? | Can rotate without unplanned downtime |
| Telegraf | Are tokens in a secret store? | Not hard-coded in `telegraf.conf` |
| Grafana | Are tokens in `secureJsonData`? | Not in `jsonData`/dashboards |
| Grafana access | Can Viewers query data sources directly? | Assessed and restricted for exact edition/architecture |
| Database field | Confused `dbName` with an authorization boundary? | Real permissions enforced at InfluxDB |
| Dashboard | Any PII or excess data? | Using appropriate aggregates/pseudonymization |
| Query/variable | Any secrets in SQL literals, variables, or URLs? | No credentials in queries/dashboards |
| Access log | Are URLs, query strings, and headers controlled? | Passwords/tokens never saved |
| App logs | Logging full requests/configs/payloads? | Using allowlists and redaction |
| Debug | Is `debug`/`trace` left on long-term? | Disabled after diagnostics |
| Log platform | Who can read logs and backups? | RBAC, encryption, retention enforced |
| Export | Do CSV/JSON/screenshots contain sensitive data? | Review process before sharing |
| Incident | Have a leak revoke/rotate runbook? | Identified owners and dependent workloads |

## 24. Practice Exercises with Answers

**Exercise 1 — Token for Telegraf.** Telegraf only writes telemetry to one InfluxDB 2.x bucket. What token type should be issued?

**Answer:** A Read/Write token with `WRITE` permission only on the target bucket; never issue an operator or All Access token.

**Exercise 2 — Token hashing.** After InfluxDB OSS 2.9.0 starts with default token hashing, can old plaintext tokens be retrieved from the database?

**Answer:** No. Tokens are converted to hashes and plaintext cannot be recovered; tokens must be saved prior to upgrading or replaced with new tokens.

**Exercise 3 — InfluxDB 3 Core.** Can you create a database read-only token using Enterprise's resource token syntax on Core?

**Answer:** No. Current InfluxDB 3 Core documentation covers full-privilege operator and named admin tokens; database/system resource tokens belong to Enterprise.

**Exercise 4 — Grafana secrets.** Should the InfluxDB token go in `jsonData` or `secureJsonData`?

**Answer:** `secureJsonData`, because Grafana encrypts secrets before storing them and does not return saved secrets to the browser like normal configuration fields.

**Exercise 5 — Dashboard permissions.** A Viewer only has View permission on one folder. Does that guarantee they can query only panels inside that folder?

**Answer:** No. Viewers can query organization data sources by default. You must enforce data source permissions (Enterprise/Cloud) and permissions inside InfluxDB.

**Exercise 6 — Database field.** Does `dbName: telemetry` in a Grafana data source block queries to other databases?

**Answer:** No. It is only the default database. Authorization must be enforced via tokens/user permissions inside InfluxDB.

**Exercise 7 — Access logs.** Why must passwords/tokens not be passed in query strings?

**Answer:** URLs can appear in InfluxDB access logs, reverse proxies, load balancers, browser history, or monitoring. Use `Authorization` headers over TLS.

**Exercise 8 — Telegraf secret store.** What is the syntax for referencing secrets in Telegraf?

**Answer:** `@{store_id:secret_name}`, used only on plugin options supporting secret references.

**Exercise 9 — Query debug.** When enabling `debug`/`trace` in InfluxDB 3 for troubleshooting, what must be done?

**Answer:** Scope to specific components and duration, restrict read access to logs/query diagnostics, keep secrets/PII out of queries, and disable verbose logging once finished.

**Exercise 10 — Compromised token.** A writer token was committed to Git. Is deleting that line in a new commit enough?

**Answer:** No. You must revoke/rotate the token, update workloads, investigate exposure scope, scrub Git history and log/artifact copies, and verify the new permissions.

## 25. Official Documentation for Reference

1. [InfluxDB 1.x — Authentication and authorization](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/) — enabling HTTP authentication, user types, `READ`/`WRITE`, and protocol limitations.
2. [InfluxDB 1.x — Log and trace](https://docs.influxdata.com/influxdb/v1/administration/logs/) — HTTP access logs, request URI/query, password redaction in log bodies, and log locations.
3. [InfluxDB 2.x — Manage API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/) — operator, All Access, Read/Write tokens, and token hashing.
4. [InfluxDB 2.x — Create an API token](https://docs.influxdata.com/influxdb/v2/admin/tokens/create-token/) — per-bucket token scoping and token visibility timing.
5. [InfluxDB 3 Core — Manage tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/) — CLI/API authentication and compatibility authentication.
6. [InfluxDB 3 Core — Manage admin tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/) — operator and named admin tokens.
7. [InfluxDB 3 Enterprise — Manage resource tokens](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/) — database/system tokens and permission scopes.
8. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/) — TLS, authentication, log levels, and query log settings.
9. [Telegraf — Use secrets in configurations](https://docs.influxdata.com/telegraf/v1/configuration/secrets/) — secret reference syntax and secret stores.
10. [Telegraf — Secret Store Plugins](https://docs.influxdata.com/telegraf/v1/secretstore-plugins/) — OS keyring, Docker, systemd, Vault, and secret plugins.
11. [Grafana — Configure the InfluxDB data source](https://grafana.com/docs/grafana/latest/datasources/influxdb/configure/) — tokens, secure provisioning, and notes that the database field does not restrict access.
12. [Grafana — Provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/) — environment variables and `secureJsonData`.
13. [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/) — query/edit/admin permissions and Enterprise/Cloud differences.
14. [Grafana — Folder access control](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/folder-access-control/) — folder permissions and dashboard/alert resource inheritance.
15. [Grafana — Add authentication for data source plugins](https://grafana.com/developers/plugin-tools/how-to-guides/data-source-plugins/add-authentication-for-data-source-plugins) — distinguishing `jsonData` from `secureJsonData`.

> **Core principles:** never write secrets into data, queries, dashboards, or logs; issue tokens matching the exact version and least privilege; use secret stores and TLS; protect data source query rights independently from dashboard view rights; treat logs, exports, and backups as sensitive data requiring the same governance as the primary database.
