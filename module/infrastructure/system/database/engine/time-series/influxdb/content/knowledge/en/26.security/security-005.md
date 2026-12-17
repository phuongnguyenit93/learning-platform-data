# Applying Least Privilege for Writers, Readers, and Administrators

> **Chapter:** Security  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Designing separate identities and permissions for write workloads (Telegraf/applications), read workloads (Grafana/reporting), and administrators. This lesson distinguishes permission models across InfluxDB 1.x, 2.x, 3 Core, and 3 Enterprise; focusing on permission scoping, granting/revoking, credential protection, and practical permission testing.

## 1. What Does Least Privilege Mean in InfluxDB?

Least privilege is the principle of granting an identity only the exact actions and resources needed to accomplish its job. A metrics collector process that only needs to write to one database or bucket does not need permission to read all data, drop databases, create users, or modify tokens. A dashboard that only queries does not need write permission. Administrators need management permissions, but should not embed those accounts in Telegraf, Grafana, or application code.

InfluxDB stores time-series metrics, sensor readings, and events. Common workloads have clear responsibility boundaries:

- **Writer:** Telegraf, gateways, backend applications, or ingestion jobs. Primary duty is sending points into a designated storage area.
- **Reader:** Grafana, dashboards, notebooks, reports, and analytics services. Primary duty is reading required data.
- **Administrator:** creating databases/buckets, users, tokens, configuring retention, operational policies, and handling security incidents.

Do not share one common identity across all three groups. If the same token is embedded in Telegraf, Grafana, and administrative scripts, when it leaks it is very hard to determine which workload caused the incident and impossible to revoke one application's access without disrupting the others.

### 1.1. Distinguishing Authentication and Authorization

- **Authentication:** identifies which identity the request comes from. For example: username/password in InfluxDB 1.x or API token in InfluxDB 2.x/3.x.
- **Authorization:** decides which actions that identity is permitted to perform on which resources. For example: reading bucket `telemetry`, writing bucket `telemetry`, creating a database, or managing users.

Having valid authentication credentials does not mean being permitted to do everything. A reader can authenticate successfully while write requests are still rejected. This is the expected behavior of a least-privilege system.

### 1.2. Target Permission Model

| Identity | Task to Perform | Required Permissions | Permissions to Avoid |
|---|---|---|---|
| Telegraf writer | Write metrics into assigned telemetry area | Write on the exact database/bucket | Read, delete, create database, manage users/tokens |
| Application writer | Write application events or metrics | Write on the exact database/bucket | Unnecessary data read permissions and admin privileges |
| Grafana reader | Query metrics to render dashboards | Read on the exact database/bucket | Write, delete, create tokens, manage users |
| Analyst reader | Query data for analysis | Read on approved data scope | Write or administration |
| Administrator | Manage identities, permissions, settings, and data lifecycle | Administrative permissions matching duties | Do not use admin tokens as workload credentials |

Each token or user should represent one workload or a group of workloads sharing a lifecycle. Avoid generic names like **service-token**; use names traceable back to owner, environment, application, and purpose, such as **telegraf-plant-a-prod-write**.

## 2. Permissions Change Across InfluxDB Generations

InfluxDB 1.x, 2.x, and 3.x do not share the same permission model. Identify the exact product, version, and edition before copying permission-granting commands.

| Generation | Primary Mechanism | Read/Write Scope | Administrative Roles |
|---|---|---|---|
| InfluxDB 1.x OSS | Username/password and privileges | Per database: `READ`, `WRITE`, `ALL` | Admin has read/write on all databases and system management |
| InfluxDB 2.x OSS | API tokens bound to organization and permissions | Per bucket: `read`, `write`, or both | Operator and All Access tokens have broad scopes; scoped tokens for workloads |
| InfluxDB 3 Core | Token-based authorization, ABAC model | Current Core docs describe full-privilege operator/named admin tokens | Admin tokens have full server permissions |
| InfluxDB 3 Enterprise | Database/system resource tokens and optional multi-user RBAC | Tokens can be read-only or write-only for selected databases | RBAC has `Admin`, `Auditor`, `Member`; resource tokens and user roles are two separate layers |

**Important note on InfluxDB 3:** resource tokens with the **--permission** option and user RBAC are documented capabilities for InfluxDB 3 Enterprise; InfluxDB 3 Cloud docs also include database tokens. Current InfluxDB 3 Core documentation describes operator tokens and named admin tokens, both of which are full-privilege administrative tokens. Do not apply Enterprise/Cloud resource token creation commands to Core unless your running Core version explicitly publishes support.

## 3. InfluxDB 1.x: READ and WRITE per Database

### 3.1. Enable Authentication Before Granting Permissions

In InfluxDB 1.x OSS, HTTP authentication is disabled by default. When authentication is off, submitted credentials are ignored and users have full permissions. Create an admin user first, then enable **auth-enabled** in the **[http]** section and restart the server.

Configuration example:

~~~toml
[http]
  enabled = true
  bind-address = ":8086"
  auth-enabled = true
~~~

Do not expose the endpoint publicly before enabling authentication. If the server is exposed to the network without authentication, any client able to reach the HTTP endpoint can read or write data.

InfluxDB 1.x applies authentication only at the HTTP request scope. InfluxData documentation notes that service endpoints/plugins such as Graphite or collectd are not authenticated by the same mechanism. Therefore, enabling `auth-enabled` does not replace firewalls, network segmentation, or disabling unneeded listeners.

### 3.2. Create an Admin and Two Separate Users

The examples below run in the InfluxQL shell as an admin user. Substitute database and user names for your real environment; never use example passwords in production.

~~~sql
CREATE USER "influx-admin" WITH PASSWORD 'REPLACE_WITH_SECRET' WITH ALL PRIVILEGES;

CREATE USER "telegraf-writer" WITH PASSWORD 'REPLACE_WITH_WRITER_SECRET';
GRANT WRITE ON "telemetry" TO "telegraf-writer";

CREATE USER "grafana-reader" WITH PASSWORD 'REPLACE_WITH_READER_SECRET';
GRANT READ ON "telemetry" TO "grafana-reader";

SHOW GRANTS FOR "telegraf-writer";
SHOW GRANTS FOR "grafana-reader";
~~~

Expected result:

- **telegraf-writer** has `WRITE` on database `telemetry`.
- **grafana-reader** has `READ` on database `telemetry`.
- Only **influx-admin** has `ALL PRIVILEGES` for administrative tasks.

Do not grant `ALL` to a writer just because the application needs to write. `ALL` includes both `READ` and `WRITE`, whereas a writer normally does not need to read data.

### 3.3. Revoking or Adjusting Permissions

If Telegraf no longer needs to write to the database:

~~~sql
REVOKE WRITE ON "telemetry" FROM "telegraf-writer";
SHOW GRANTS FOR "telegraf-writer";
~~~

If a reader needs read permission revoked:

~~~sql
REVOKE READ ON "telemetry" FROM "grafana-reader";
~~~

If an account is no longer used, an admin can drop the user:

~~~sql
DROP USER "grafana-reader";
~~~

`REVOKE` is appropriate when keeping the identity while removing one privilege. `DROP USER` is appropriate when the identity has reached end of life. After changing permissions, re-test both permitted requests and requests that must be rejected.

### 3.4. Configuring Telegraf with a WRITE-Only User

With Telegraf's `influxdb` output plugin for InfluxDB 1.x:

~~~toml
[[outputs.influxdb]]
  urls = ["https://influx.example.internal:8086"]
  database = "telemetry"
  username = "telegraf-writer"
  password = "$INFLUX_WRITER_PASSWORD"
~~~

Telegraf only needs `WRITE` on the declared database. Do not use an admin user to run collection agents.

### 3.5. Limitations of the 1.x Model

`READ`/`WRITE` permissions are granted per database, not down to individual measurements, tags, or fields. If two application groups require separate data scopes, consider separate databases or an additional access-control service/proxy layer.

InfluxDB 1.x authentication is a basic control layer, not a complete security boundary for environments with strict compliance requirements. Combine HTTPS, bind address restrictions, firewalls, network segmentation, and controls on input/output service endpoints.

## 4. InfluxDB 2.x: Tokens by Organization and Bucket

### 4.1. Distinguishing Operator, All Access, and Read/Write Tokens

InfluxDB 2.x uses API tokens. A token specifies which actions a client is permitted to perform on resources inside an organization.

| Token | Scope | Usage |
|---|---|---|
| Operator token | Read/write permissions across all organizations and operator actions | System-level initialization/administration; protect strictly |
| All Access token | All read/write resources within a single organization | Data administration tasks within an organization |
| Read/Write token | Read, write, or both on specific buckets | Credentials for Telegraf, Grafana, and applications |

Operator tokens must not be embedded in Telegraf or Grafana. All Access tokens are also too broad if a workload only needs one bucket. Using Read/Write tokens on exact buckets is the right choice for writers and readers.

### 4.2. Creating a Write-Only Token for Telegraf

Obtain the bucket ID of bucket `telemetry` in organization `ops`, then use an administrative token to create a write-only token on that bucket:

~~~bash
influx auth create \
  --org ops \
  --write-bucket BUCKET_ID \
  --description "telegraf-plant-a-prod-writer"
~~~

The token is displayed upon creation. Save the token to a secret manager or vault immediately. Do not place real tokens in Git, Docker images, public configuration files, or logs.

### 4.3. Creating a Read-Only Token for Grafana

Create a separate token with only `read` permission on the buckets the dashboard needs to query:

~~~bash
influx auth create \
  --org ops \
  --read-bucket BUCKET_ID \
  --description "grafana-prod-reader"
~~~

If the dashboard needs multiple buckets, add only the buckets actually needed. Do not use an All Access token simply to solve a missing-permission query error.

### 4.4. Distinguishing Token Permissions from User Roles

In InfluxDB 2.x, tokens have their own permission list. The user creating the token should not be treated as a reason to hand that token to every application. A token is linked to the user who created it; when that user is deleted, the token stops working.

Important rules:

- The raw token value is shown only when the token is created.
- You cannot modify the read/write permissions of an already created token; you must create a new token with the exact permissions.
- Deleting the creating user can cause the token to stop working.
- Token hashing is enabled by default starting in InfluxDB OSS 2.9.0; hash-at-rest protects tokens if stored data is copied, but does not replace protecting plaintext tokens on clients.

Create dedicated service users with clear ownership to manage workload tokens, rather than using individual employee accounts. When an employee changes teams or leaves the company, service token lifecycles should not depend on that personal account.

### 4.5. Configuring Telegraf and Grafana

Telegraf uses the write-only token:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal:8086"]
  token = "$INFLUX_TELEGRAF_WRITE_TOKEN"
  organization = "ops"
  bucket = "telemetry"
~~~

Grafana uses the read-only token in its data source configuration, stored in Grafana's secure data/secret store:

~~~text
Organization: ops
Bucket: telemetry
Token: INFLUX_GRAFANA_READ_TOKEN
Query permission: read only
~~~

Do not reuse Telegraf's token for Grafana. If a write token leaks, an attacker can pollute data; if a read token leaks, exposure is limited to data the reader is permitted to access.

### 4.6. Bucket Permissions Are Not Measurement-Level Permissions

InfluxDB 2.x Read/Write tokens are scoped by bucket and granted resources. They are not row-level or field-level security mechanisms for individual measurements/tags. If two applications require stronger data isolation, separate buckets or organize data along clear access boundaries.

Filters in Flux such as a condition on measurement `cpu` only narrow query results via query logic; they do not replace authorization. A client with bucket read permission can still attempt to query other measurements in that bucket.

## 5. InfluxDB 3 Core: Full-Privilege Admin Tokens

### 5.1. Authentication Is Enabled by Default

InfluxDB 3 Core uses tokens for CLI/API authentication and authorization. Authorization is enabled by default; requests require a valid token. Avoid starting production with the `without-auth` option, as that disables authentication for all server actions and HTTP APIs.

The first token created is the operator token named `_admin`. This token has full administrative permissions, does not expire, and cannot be edited/deleted via normal procedures; it can be regenerated via CLI. Named admin tokens also have full permissions, but can have a name, expiry, and deletion under administrative lifecycle management.

Example creating the operator token:

```bash
influxdb3 create token --admin
```

Example creating a named admin token with an expiration:

~~~bash
influxdb3 create token \
  --admin \
  --token "$INFLUXDB3_OPERATOR_TOKEN" \
  --name "platform-admin-breakglass" \
  --expiry 30d
~~~

Admin tokens are solely for administrative tasks. Do not attach this token to Telegraf, Grafana, web apps, or routine ingestion pipelines.

### 5.2. Do Not Confuse Core with Enterprise Resource Tokens

Current InfluxDB 3 Core documentation describes operator tokens and named admin tokens for administration; admin tokens have server-wide permissions. Commands creating tokens with per-database `--permission` options are documented for InfluxDB 3 Enterprise (and corresponding Cloud docs), and should not be assumed available on Core.

This creates an important limitation for least privilege: if a Core deployment only has full-privilege admin tokens, using the same token type for both writer and reader does not create a read-only/write-only boundary. Do not solve this by handing admin tokens to each application.

If you need multiple application identities with separate per-database read/write permissions, evaluate InfluxDB 3 Enterprise resource tokens or an isolated deployment architecture matching security requirements. You can separate instances/network boundaries per workload, restrict endpoint access, and place an authorizing service layer in front of Core; however, that proxy layer must be tested as a true security boundary.

### 5.3. Protecting the Operator Token

- Keep the operator token in a secret manager with tightly restricted access.
- Use it only for bootstrapping and system administration.
- Create dedicated named admin tokens for time-bounded administrative tasks when appropriate.
- Do not place tokens in shell history, issue trackers, logs, or committed config files.
- Prepare a procedure to regenerate the operator token and update secrets in dependent management systems.
- Do not expose Core endpoints to the public Internet just because tokens exist; TLS, firewalls, and network segmentation are still required.

## 6. InfluxDB 3 Enterprise: Resource Tokens and RBAC

### 6.1. Resource Tokens for Writers and Readers

InfluxDB 3 Enterprise supports resource tokens with specific permissions on databases or system resources. Database tokens can be read-only, write-only, or both. Use token names indicating the workload and database.

Token writing only to database `telemetry`:

~~~bash
influxdb3 create token \
  --permission "db:telemetry:write" \
  --name "telegraf-telemetry-writer" \
  --expiry 90d
~~~

Token reading only database `telemetry`:

~~~bash
influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "grafana-telemetry-reader" \
  --expiry 90d
~~~

Permissions can be granted across multiple databases using a comma-separated list, but do so only when the workload truly needs them. Avoid `db:*:read,write` wildcards for application tokens because they erase database boundaries.

Resource tokens support expiry; if omitted, a token remains valid until revoked. Choose an expiry matching the workload lifecycle and rotation schedule, not so short as to cause unexpected ingest interruptions.

### 6.2. Resource Tokens and User Roles Are Two Separate Layers

- **Resource token:** credential for workloads/APIs, granted permissions on specific databases or system resources.
- **User role/RBAC:** permissions for humans signing in interactively via multi-user authentication.
- **Admin token:** token with system-wide permissions.

Multi-user authentication and RBAC in InfluxDB 3 Enterprise 3.12 are generally available yet still opt-in. You must enable the `user-auth-type` option with `basic`, `oauth`, or both. OAuth/OIDC fits organizations wanting a centralized identity provider; basic sign-in requires configuring an RSA key pair for signing JWTs.

User RBAC complements API tokens and does not replace tokens for Telegraf or applications. A workload should still use a resource token scoped to the exact database/action.

### 6.3. Understanding the Three Built-In Roles Correctly

| Role | Documented Permissions | Is It a Data Reader? |
|---|---|---|
| Admin | Full resource permissions; manage users, roles, and tokens | Yes, but too broad for dashboards |
| Auditor | List/describe databases and read token/user/role metadata; cannot query or write data | No |
| Member | Query and write data, create databases; create/read/delete tokens; read users/roles; cannot delete databases or manage users/roles/admin tokens | Not read-only; has both query and write |

The `Auditor` name is easily misunderstood. In InfluxDB 3 Enterprise, this role cannot read time-series data. If you need an interactive user that only reads data, use a custom role with appropriate permissions if your organization has enabled and governs custom role authoring, or use a read-only resource token for read workloads.

Custom role authoring is disabled by default in RBAC configuration. Enable it only when role governance and permission review processes exist; do not open authoring privileges to regular users.

### 6.4. Warning About Token-Creation Permissions Exceeding Role Scope

InfluxDB 3 Enterprise documentation notes an important limitation: a user with permission to create resource tokens (such as `Member`) can create a token with broader database permissions than that role's own database permissions. In other words, token-creation permission can become a path to escalate privileges beyond the user's scope.

Therefore:

- Grant resource token creation permission only to genuinely trusted individuals.
- Restrict token management privileges; do not grant them merely because a user needs to query data.
- Inspect each token's permissions after creation.
- Prefer workflows where admins or delegated service owners create scoped tokens for workloads.
- Periodically review wildcard tokens and long-expiry tokens.

### 6.5. Tokens for Health and System Endpoints

Enterprise supports system resource tokens for system information endpoints. For example, a health probe only needs permission to read health:

~~~bash
influxdb3 create token \
  --permission "system:health:read" \
  --name "kubernetes-health-probe" \
  --expiry 30d
~~~

Do not grant `system:*:read` if the probe only needs `/health`. The metrics, ping, ready, and health endpoints can expose operational details; grant only what is strictly needed.

## 7. Permission Selection Table by Workload

| Workload | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Enterprise |
|---|---|---|---|
| Telegraf writing telemetry | User `WRITE` on database | Write token on bucket | Resource token `db:telemetry:write` |
| Grafana reading telemetry | User `READ` on database | Read token on bucket | Resource token `db:telemetry:read` |
| Backfill job | `WRITE`; add `READ` if job needs reconciliation reads | Read/write token on target bucket | Token `db:telemetry:read,write` |
| Health probe | Depends on endpoint/service; do not assume HTTP auth protects all plugins | Appropriate endpoint permission per deployment | System token `system:health:read` if needed |
| Database/user administration | Admin user | Appropriate admin token in organization | Admin role/admin token |
| Operations dashboard | `READ`, not `WRITE` | Read-only token | Read-only resource token or appropriate user role |

With InfluxDB 3 Core, do not fill the Enterprise column with a full-privilege admin token and call it least privilege. If Core does not provide scoped tokens in your deployed release, address trust boundaries via architecture and supplementary access controls, or choose an edition supporting resource tokens.

## 8. Protecting Credentials and Transit

### 8.1. Use TLS/HTTPS

Tokens or passwords sent over unencrypted HTTP can be read in transit. Use HTTPS with certificates trusted by clients; never disable certificate verification in production.

InfluxDB 2.x has guides for configuring server TLS and connecting Telegraf over HTTPS. InfluxDB 3 Core supports configuring TLS certificate/key and minimum TLS version. With a reverse proxy, protect both the client-to-proxy and proxy-to-InfluxDB legs according to your network model.

### 8.2. Store Secrets in the Right Place

- Use a secret manager, vault, Kubernetes Secrets, or the platform secret store.
- Scope secret read access to the workload's service account.
- Do not commit tokens/passwords to Git or shared example files.
- Do not pass secrets in command-line arguments if the environment logs process lists or shell history.
- Do not log `Authorization` headers, passwords, raw tokens, or rendered config files.
- Restrict read permissions on secret files on hosts/containers; never make them world-readable.
- Maintain a process for rotating secrets and updating clients synchronously.

In Telegraf examples, environment variables only illustrate how to inject secrets. In production, ensure the Telegraf process actually receives those variables from a secret store and does not print expanded configurations to logs.

### 8.3. Network Segmentation

Authentication does not replace network controls. Allow only required clients to reach InfluxDB ports. Never expose database endpoints directly to the Internet without an appropriate security architecture.

- Bind only to required interfaces.
- Use firewalls/security groups allowing only Telegraf/Grafana source IPs or subnets.
- Separate management networks from ingest networks where possible.
- Restrict unused plugins and service endpoints.
- For InfluxDB 1.x, separately audit Graphite, collectd, and non-HTTP endpoints because HTTP authentication does not automatically protect them.
- Restrict shell/container access and read permissions on data directories; anyone able to read database files or token files can bypass the API authorization layer.

## 9. Token Lifecycle: Creation, Distribution, Rotation, and Revocation

A token should not live forever simply because the application runs smoothly. Attach every token to an owner, purpose, resource scope, environment, creation date, and rotation schedule.

### 9.1. Create One Token per Workload

For example, a factory with two Telegraf agents and one Grafana data source:

- `telegraf-plant-a-prod-write`
- `telegraf-plant-b-prod-write`
- `grafana-ops-prod-read`

If one agent's token leaks, revoke only that agent's token. There is no need to replace tokens across every application.

### 9.2. Zero-Downtime Rotation

Safe rotation workflow:

1. Create a new credential with the same or narrower required scope.
2. Save the new secret to the secret manager.
3. Update one canary workload and verify writes/reads succeed.
4. Roll out across remaining replicas via rolling deployment.
5. Verify requests succeed with the new token and no clients still use the old token.
6. Revoke/delete the old token.
7. Record owner, rotation timestamp, and test results.

In InfluxDB 2.x, permissions of an existing token cannot be edited; create a new token with accurate permissions and migrate workloads to it. Revoke the old token only after verifying no clients remain on it.

### 9.3. When a Credential Leaks

- Identify the affected token/user, workload, bucket/database, and permissions.
- Revoke the token or password as soon as possible.
- Issue a replacement credential with least-privilege scope.
- Inspect access logs and anomalous data during the exposure window.
- Check for falsified writes, deleted data, or unauthorized queries.
- Update the secret store and verify all replicas.
- Check whether the token was reused in other environments.

Do not just change the secret on one machine while leaving the old token active. If the same token was shared across multiple workloads, find and update every place using it.

## 10. Testing Permissions with Both Permitted and Prohibited Actions

Do not conclude an identity is least-privilege just because one query succeeds. Verify both sides: necessary actions succeed and out-of-scope actions are denied.

### 10.1. Test Matrix

| Identity | Action | Expected Result |
|---|---|---|
| Telegraf writer | Write points to assigned bucket/database | Succeeds |
| Telegraf writer | Query data when granted only write | Denied |
| Telegraf writer | Create database or token | Denied |
| Grafana reader | Query data within granted scope | Succeeds |
| Grafana reader | Write points | Denied |
| Grafana reader | Delete database or create admin token | Denied |
| Administrator | Manage users/tokens/databases per duties | Succeeds |
| Request with no or wrong token | Call endpoint requiring authentication | Denied |

HTTP `401 Unauthorized` typically indicates missing or invalid credentials; `403 Forbidden` indicates an authenticated identity lacking permission for the action. Do not rely on status codes alone; log endpoint, token identity, resource, and action for diagnostics.

### 10.2. Testing InfluxDB 1.x

Use `telegraf-writer` to test writing to the granted database. Then test querying:

~~~bash
curl -u telegraf-writer:"$INFLUX_WRITER_PASSWORD" \
  -G "https://influx.example.internal:8086/query" \
  --data-urlencode 'db=telemetry' \
  --data-urlencode 'q=SHOW MEASUREMENTS'
~~~

The query request must be denied if the user only has `WRITE`. Inspect grants as admin:

~~~sql
SHOW GRANTS FOR "telegraf-writer";
SHOW GRANTS FOR "grafana-reader";
~~~

### 10.3. Testing InfluxDB 2.x

Use the write token to call the write endpoint or run a test Telegraf instance. Then use the same token to query the bucket; the query must be denied if the token only has `write`.

Use the read token to run queries from Grafana; attempting to write with the read token must be denied. Inspect the token list and permissions in the UI/CLI using a controlled admin account.

### 10.4. Testing InfluxDB 3 Enterprise

Create two resource tokens `db:telemetry:write` and `db:telemetry:read`. Verify:

- Writer can write to `telemetry`.
- Writer cannot query if it only has `write`.
- Reader can query `telemetry`.
- Reader cannot write.
- Neither can create/delete databases, manage users, or issue admin tokens.
- Expired or deleted tokens can no longer authenticate.

If using RBAC user sign-in, test user roles and workload resource tokens separately. Do not assume testing one layer proves the other.

### 10.5. Testing InfluxDB 3 Core

If running Core with full-privilege admin tokens, one passing write test and one passing query test do not prove the token is restricted. Current Core documentation describes full-privilege admin tokens; do not use an admin token in workloads and label writer/reader as least-privilege.

Where a reader/writer boundary is needed but a Core deployment lacks scoped tokens, document the design limitation explicitly and apply supplementary network/service boundaries or switch to an edition supporting resource tokens.

## 11. Common Permission Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using admin/operator token for Telegraf | Agent has privileges far beyond writing | Token/user with `WRITE` only on exact bucket/database |
| Sharing one token between Telegraf and Grafana | Cannot separate read/write or revoke per workload | Create separate tokens per workload |
| Granting `ALL` in InfluxDB 1.x to a writer | Writer gains unnecessary read access | Only `GRANT WRITE` |
| Using a 2.x All Access token for a dashboard | Dashboard can write to every bucket in the org | Read-only token on required buckets |
| Thinking 2.x tokens can edit permissions after creation | Cannot narrow old token scope | Create a new token with right permissions and revoke old one |
| Using a personal user's token for a service | Deleting the human user breaks the service token | Use a service user with clear ownership |
| Thinking 3 Enterprise `Auditor` is a data reader | `Auditor` cannot query time-series data | Use a read-only resource token or suitable custom role |
| Using `Member` as read-only | `Member` has both query and write | Resource token `db:...:read` or custom role |
| Using Enterprise `--permission` on Core | Command/feature not documented for current Core edition | Verify edition; Core docs describe full-privilege admin tokens |
| Letting untrusted users create tokens in 3 Enterprise | Tokens can be issued with broader database scope than role | Restrict create resource token permission and review permissions |
| Enabling auth without enabling TLS | Credentials can be sniffed on the network | HTTPS/TLS and certificate verification |
| Assuming 1.x HTTP auth protects Graphite/collectd | Some service endpoints do not use HTTP auth | Disable unneeded endpoints, restrict network, protect separately |
| Putting tokens in Git or logs | Credentials persist long-term and are hard to purge | Secret manager, log redaction, and rotation |
| Not testing prohibited actions | Excessive permissions go undetected | Positive and negative tests per identity |

## 12. Hands-On Exercise: Separating Writer, Reader, and Admin

### 12.1. Scenario

A factory monitoring system has:

- Telegraf collecting metrics into the `telemetry` area.
- Grafana reading data to render dashboards.
- Platform team managing databases, buckets, tokens, and users.
- Production and staging requiring separate credentials.

Objectives:

1. Telegraf writes only to the production `telemetry` area.
2. Grafana reads only the production `telemetry` area.
3. Admin manages resources with separate credentials.
4. Staging does not reuse production secrets.
5. Every token has a clear name, owner, and purpose.

### 12.2. Implementation with InfluxDB 2.x

Create two bucket-scoped tokens:

~~~bash
influx auth create \
  --org ops \
  --write-bucket PROD_TELEMETRY_BUCKET_ID \
  --description "telegraf-prod-writer"

influx auth create \
  --org ops \
  --read-bucket PROD_TELEMETRY_BUCKET_ID \
  --description "grafana-prod-reader"
~~~

Deliver the first token to Telegraf and the second to Grafana via the secret store. Create separate tokens for staging against staging buckets. Admin tokens must not be placed in data sources or agents.

### 12.3. Implementation with InfluxDB 3 Enterprise

Create corresponding resource tokens:

~~~bash
influxdb3 create token \
  --permission "db:telemetry:write" \
  --name "telegraf-prod-writer" \
  --expiry 90d

influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "grafana-prod-reader" \
  --expiry 90d
~~~

If interactive users are needed, enable multi-user authentication per approved Enterprise settings and assign appropriate roles. Do not assign `Member` to a dashboard just because it needs to read data; `Member` has both query and write. `Auditor` is not a time-series data reader role.

### 12.4. Acceptance Verification

- Writer writes successfully to the assigned production area.
- Writer is denied when attempting to query or perform admin tasks.
- Reader can query and is denied when writing.
- Production tokens do not work on staging unless granted.
- Admin tokens do not appear in Telegraf/Grafana configurations.
- Secrets do not appear in Git, logs, or test outputs.
- Each token has an accountable owner and next rotation date.

## 13. Periodic Governance Checklist

### Identities and Permissions

- [ ] Each workload has its own user/token or a dedicated identity for a workload group sharing a lifecycle.
- [ ] Writers have only `write` on required databases/buckets.
- [ ] Readers have only `read` on required databases/buckets.
- [ ] Admin is restricted to the authorized operations team.
- [ ] No operator/all-access tokens exist in Telegraf, Grafana, or applications.
- [ ] InfluxDB 3 Core and Enterprise are clearly distinguished.

### Credentials and Transit

- [ ] HTTPS/TLS is enabled and clients verify certificates.
- [ ] Tokens/passwords are stored in a secret manager.
- [ ] No secrets appear in Git, logs, images, or command history.
- [ ] Tokens have clear owner, purpose, environment, and resource scope.
- [ ] Have a rotation schedule and leak-revocation procedure.
- [ ] Read permissions on secret files and data directories are restricted.

### Testing and Review

- [ ] Have positive and negative tests for writer/reader actions.
- [ ] Verified expired or revoked tokens can no longer be used.
- [ ] Reviewed wildcard tokens, old tokens, and tokens with unclear owners.
- [ ] Reviewed user token-creation permissions in InfluxDB 3 Enterprise.
- [ ] Audited service endpoints/plugins not protected by 1.x HTTP auth.
- [ ] Explicitly documented limitations if InfluxDB 3 Core does not provide scoped tokens in the deployed release.

## 14. Exercises and Solutions

### Exercise 1 — Does Telegraf Need READ?

Telegraf only sends CPU, memory, and disk metrics to bucket `system_metrics`. What permission is sufficient?

**Answer:** `Write` on bucket `system_metrics`. Do not grant `read`, `all-access`, or admin privileges if the agent does not query data.

### Exercise 2 — Does Grafana Need WRITE?

Grafana only queries data to draw dashboards. What permission should be granted?

**Answer:** `Read` on the exact buckets/databases it needs to query. Do not grant `write`.

### Exercise 3 — InfluxDB 1.x GRANT ALL

A writer needs to write to database `telemetry`. Should you use `GRANT ALL ON telemetry`?

**Answer:** No. Use `GRANT WRITE ON telemetry`. `ALL` includes both `READ` and `WRITE`.

### Exercise 4 — InfluxDB 1.x `auth-enabled`

`auth-enabled = true` is set. Can you conclude all service endpoints require username/password?

**Answer:** No. Authentication applies at the HTTP request scope; 1.x docs note that Graphite/collectd and some service endpoints are not authenticated via this mechanism.

### Exercise 5 — InfluxDB 2.x Tokens

A dashboard needs to read bucket `telemetry`. Should you use Operator, All Access, or Read/Write token?

**Answer:** A Read/Write token with only `read` permission on bucket `telemetry`. Operator and All Access are broader than needed.

### Exercise 6 — Leaked 2.x Token

A write-only token was leaked. Can you edit that token into a read-only token?

**Answer:** No. Permissions of an already created token cannot be changed. Create a new token with the right permissions, migrate the workload, and revoke the old token.

### Exercise 7 — Deleting the User Who Created a Token

A service user created a token for Telegraf. If that user is deleted, does the token keep working?

**Answer:** No. Tokens are bound to the user who created them and stop working when that user is deleted.

### Exercise 8 — InfluxDB 3 Core

Can you run the command creating a token with permission `db:telemetry:read` on Core just because it appears in Enterprise documentation?

**Answer:** No. Verify edition/version. Current Core docs describe full-privilege admin tokens; resource token permissions are documented for Enterprise/Cloud.

### Exercise 9 — InfluxDB 3 Enterprise `Auditor`

A dashboard needs to query temperatures, and the user is assigned `Auditor`. Why does the query fail?

**Answer:** `Auditor` can read database/user/token/role metadata, but cannot query or write data. Use a read-only resource token or an appropriate custom role.

### Exercise 10 — InfluxDB 3 Enterprise `Member`

Should `Member` be granted to a read-only dashboard?

**Answer:** Not if least privilege is required. `Member` can query and write data, as well as create databases and tokens. Use a read-only resource token or a suitable custom role.

### Exercise 11 — Token Scope Exceeding Role

A `Member` is assigned to work only with database A, yet has permission to create resource tokens. What risk must be considered?

**Answer:** Enterprise documentation notes tokens can be created with a database scope broader than the creator's role. Restrict token-creation permissions and review permissions after creation.

### Exercise 12 — No TLS

A token is properly scoped, but the client sends it over unencrypted HTTP. What risk remains?

**Answer:** Credentials can be eavesdropped on the wire. HTTPS/TLS, certificate verification, and network segmentation are required.

### Exercise 13 — Sharing One Token Across Two Telegraf Agents

One agent is compromised. Why is a separate token per agent better?

**Answer:** You can revoke only the compromised agent's credential without disrupting the other agent. It also simplifies tracing ownership and token lifecycle.

### Exercise 14 — Testing Permissions

The writer succeeds in writing. Is that enough to confirm least privilege?

**Answer:** Not yet. You must also test prohibited operations—such as querying, creating tokens, or dropping databases—and confirm they are denied.

### Exercise 15 — All Access Token in InfluxDB 2.x

Is an All Access token the same as an Operator token?

**Answer:** No. All Access grants read/write across all resources in one organization; Operator has a broader scope across all organizations plus operator privileges.

### Self-Check Questions

1. **What is least privilege?** Granting only the actions and resources needed for the job.
2. **How does authentication differ from authorization?** Authentication establishes identity; authorization decides what that identity can do on which resources.
3. **What permission does a writer need?** `Write` on the exact assigned database/bucket.
4. **What permission does a reader need?** `Read` on the exact database/bucket permitted to query.
5. **Should admin be used in Telegraf?** No.
6. **At what scope does InfluxDB 1.x grant READ/WRITE?** Per database.
7. **What does ALL in InfluxDB 1.x include?** Both `READ` and `WRITE`.
8. **What is `SHOW GRANTS FOR user` used for?** Checking database permissions granted to a user.
9. **Does InfluxDB 1.x auth protect all plugins/service endpoints?** No; some endpoints like Graphite/collectd are not authenticated via HTTP auth.
10. **What resource are InfluxDB 2.x tokens scoped to?** Buckets within an organization.
11. **What is the scope of a 2.x Operator token?** All organizations and operator privileges; must be strictly protected.
12. **What is the scope of a 2.x All Access token?** Read/write all resources within a single organization.
13. **Can a 2.x Read/Write token be read-only or write-only?** Yes.
14. **Can a 2.x token change permissions after creation?** No; create a new token and revoke the old one.
15. **Is a 2.x token tied to the user who created it?** Yes; deleting the creator causes the token to stop working.
16. **From which InfluxDB OSS 2.x version is token hashing enabled by default?** 2.9.0.
17. **What permissions does an InfluxDB 3 Core operator token have?** Full server administrative permissions.
18. **Should Enterprise permission tokens be applied to Core?** Not if the Core version/edition does not document that feature.
19. **What is an InfluxDB 3 Enterprise resource token used for?** Granting specific read/write permissions for database or system resources.
20. **Can an InfluxDB 3 Enterprise `Auditor` query time-series data?** No.
21. **Can an InfluxDB 3 Enterprise `Member` write data?** Yes.
22. **What permissions does an InfluxDB 3 Enterprise `Admin` have?** Full resource permissions, including managing users, roles, and tokens.
23. **Is RBAC multi-user authentication enabled by default in 3 Enterprise?** No; it is an opt-in feature.
24. **What do token names and descriptions help with?** Identifying purpose and owner during lifecycle reviews.
25. **Why shouldn't tokens be shared between Grafana and Telegraf?** Both workloads need different permissions and independent revocation.
26. **What does HTTPS protect?** Encrypts transit and helps clients verify the server when using trusted certificates.
27. **How should a leaked token be handled?** Revoke it, create a replacement credential, update workloads, and review related activity.
28. **Why must prohibited operations be tested?** To uncover excessive permissions that passing positive tests alone cannot detect.
29. **Does a filter in Flux replace authorization?** No; filters only limit query results, not the token's access rights.
30. **When should databases/buckets be separated?** When workloads or user groups require independent access boundaries that current permissions cannot isolate finely enough.

## 15. Official References

- [InfluxDB 1.x OSS — Authentication and authorization](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/).
- [InfluxDB 2.x OSS — Manage API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/).
- [InfluxDB 2.x OSS — Create a token and scope permissions](https://docs.influxdata.com/influxdb/v2/admin/tokens/create-token/).
- [InfluxDB 2.x OSS — Manage security and authorization](https://docs.influxdata.com/influxdb/v2/admin/security/).
- [InfluxDB 2.x OSS — Enable TLS encryption](https://docs.influxdata.com/influxdb/v2/admin/security/enable-tls/).
- [InfluxDB 3 Core — Authentication and authorization](https://docs.influxdata.com/influxdb3/core/reference/internals/authentication/).
- [InfluxDB 3 Core — Manage tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/).
- [InfluxDB 3 Core — Manage admin tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/).
- [InfluxDB 3 Core — Security configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
- [InfluxDB 3 Enterprise — Manage users and authentication](https://docs.influxdata.com/influxdb3/enterprise/admin/security/manage-users/).
- [InfluxDB 3 Enterprise — Role-based access control](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/rbac/).
- [InfluxDB 3 Enterprise — Manage resource tokens](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/).
- [InfluxDB 3 Enterprise — Create resource tokens](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/create/).
- [InfluxDB 3 Enterprise — Token permission CLI reference](https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/create/token/permission/).
- [InfluxDB 3 Enterprise — Authentication and authorization](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/authentication/).

**Takeaway:** Writers need only write, readers need only read, and administrators manage resources and identities. InfluxDB 1.x scopes by database; 2.x uses tokens by bucket; 3 Enterprise supports per-database resource tokens and optional RBAC. Clearly distinguish InfluxDB 3 Core from Enterprise, protect tokens with a secret store and TLS, separate credentials per workload, and test both allowed and prohibited operations.
