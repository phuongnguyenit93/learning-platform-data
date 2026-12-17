# Users, Database Permissions, and Authentication in InfluxDB 1.x

> **Chapter:** Security. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson focuses on users, authentication, and database-level authorization in InfluxDB OSS 1.x, using InfluxQL administrative syntax. The goal is to create separate identities per application/agent, grant the exact read or write permissions needed on target databases, enable HTTP authentication, and verify permissions via CLI/API.

InfluxDB 1.x has a simple permission model: users are managed at the instance scope, while regular user permissions are granted per database. An admin user has administrative privileges across the entire instance; a non-admin user can be granted `READ`, `WRITE`, or `ALL` per database. This model is sufficient to separate Telegraf's write account from a dashboard's read account, but it does not provide fine-grained permissions down to individual measurements, fields, or tags. You must design appropriate database boundaries and combine authentication with TLS, network isolation, and controls on other listeners.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish authentication (verifying identity) from authorization (checking permissions).
2. Explain the default state when authentication is not yet enabled in InfluxDB 1.x.
3. Distinguish admin users from non-admin users.
4. Understand the meaning and scope of `READ`, `WRITE`, `ALL`, and `ALL PRIVILEGES`.
5. Create users, grant permissions, revoke permissions, inspect grants, change passwords, and drop users with InfluxQL.
6. Enable HTTP authentication via the `[http]` configuration and handle the initial admin bootstrap step.
7. Send requests using HTTP Basic Authentication, the CLI, and the v2-compatibility API endpoint.
8. Configure Telegraf to use a user with write-only permissions on the target database.
9. Verify `401 Unauthorized` and `403 Forbidden` responses.
10. Recognize the security limitations of InfluxDB 1.x and the additional controls that must be deployed.

## 2. Authentication and Authorization Are Two Different Steps

### 2.1. Authentication: Who Are You?

Authentication verifies the username/password or valid credentials of a request. In InfluxDB 1.x OSS, the built-in mechanism checks credentials at the HTTP request scope. When authentication is enabled, HTTP requests must carry valid credentials for an existing user.

For example, a database query request can carry HTTP Basic Authentication:

~~~http
GET /query?db=telemetry&q=SHOW%20MEASUREMENTS
Authorization: Basic <base64(username:password)>
~~~

Base64 is only an encoding representation for credentials in an HTTP header, not security encryption. Use HTTPS to protect credentials in transit.

### 2.2. Authorization: What Are You Allowed to Do?

After authenticating the user, InfluxDB checks the user's permissions for the specified operation and database.

Examples:
- User `dashboard_reader` with `READ` on `telemetry` is allowed to query data in that database.
- User `telegraf_writer` with `WRITE` on `telemetry` is allowed to send points to that database.
- A user without permissions on `billing_metrics` cannot read or write that database merely because they logged in successfully.

Successful authentication does not mean a user is allowed to perform every operation. Do not grant `ALL` simply to fix an uninvestigated query error.

## 3. Default State and Scope of Protection

### 3.1. Authentication Is Disabled by Default

In InfluxDB 1.x OSS, HTTP authentication defaults to `false`. When disabled, the server accepts requests without checking credentials; any supplied username/password is ignored. While authorization is disabled, every user effectively has full permissions.

This means adding `username` and `password` to Telegraf or a client does not by itself secure the instance. You must enable `auth-enabled` and verify that requests without credentials are rejected.

### 3.2. Permissions Are Enforced Only After Authentication Is Enabled

Authorization is enforced only when authentication is enabled. If it is not enabled in the configuration, `GRANT`/`REVOKE` statements do not create the expected protection boundary for HTTP requests.

### 3.3. Built-In Authentication Applies Only to HTTP

This is an important limitation of InfluxDB 1.x OSS. Built-in authentication checks HTTP requests; several input plugins and service listeners such as Graphite or collectd do not use this same HTTP authentication mechanism.

Therefore:
- Enable only the listeners/protocols that are actually needed.
- Restrict listeners using firewalls, security groups, or network policies.
- Do not expose Graphite, collectd, OpenTSDB, or UDP listeners to untrusted networks.
- If authentication, encryption, or additional auditing is required for those protocols, place them behind an appropriate gateway/proxy or use each protocol's own protection mechanism.

Do not treat `auth-enabled = true` as automatic protection for every port and protocol of the InfluxDB process.

## 4. Two User Types and the Database Permission Model

### 4.1. Admin User

An admin user has:
- `READ` and `WRITE` on all databases.
- Permission to run database administration operations such as `CREATE DATABASE`, `DROP DATABASE`, `DROP SERIES`, and `DROP MEASUREMENT`.
- Permission to manage retention policies and continuous queries.
- Permission to manage users and privileges, including `CREATE USER`, `SHOW USERS`, and `GRANT`/`REVOKE` administrative privileges.

Admin is an instance-administration account. Do not use an admin account as the default credential for Telegraf, dashboards, or business applications.

### 4.2. Non-Admin User

A non-admin user can receive one of three permissions per database:

| Permission | Meaning | Example Use Case |
| --- | --- | --- |
| `READ` | Read/query data in the database | Dashboards, reporting, query services |
| `WRITE` | Write points into the database | Telegraf, collectors, ingestion services |
| `ALL` | `READ` and `WRITE` on that database | Applications needing both read and write on the same database |

A newly created non-admin user has no permissions on any database until an admin grants specific permissions.

### 4.3. ALL Does Not Mean ALL PRIVILEGES

The two statements below have completely different scopes:

~~~sql
GRANT ALL ON "telemetry" TO "app_service";
~~~

Grants `READ` and `WRITE` on the `telemetry` database only.

~~~sql
GRANT ALL PRIVILEGES TO "app_service";
~~~

Grants the admin role to the user, including instance-wide administrative privileges.

This is a serious mistake if an operator thinks `ALL` only means "read and write a database." Always distinguish `ALL ON database` from `ALL PRIVILEGES` without a database.

### 4.4. Permissions Are Granted per Database, Not per Measurement

InfluxDB 1.x OSS InfluxQL authorization manages `READ`/`WRITE`/`ALL` at the database level. You cannot use `GRANT` to restrict a user to reading only measurement `cpu` while denying measurement `payments` in the same database.

If two datasets require different access permissions, consider separating databases into distinct boundaries—such as `platform_metrics` and `business_metrics`—and granting `READ`/`WRITE` per user per database. Database separation must be designed alongside retention policies, ingest pipelines, and query paths to avoid unintended operational complexity.

## 5. Enabling Authentication in InfluxDB 1.x

### 5.1. Create an Admin User Before Opening Access

Create at least one admin user with a strong password. This can be run via the CLI on an administrative machine:

~~~sql
CREATE USER "influx_admin" WITH PASSWORD '<strong-unique-password>' WITH ALL PRIVILEGES
~~~

When bootstrapping a new instance, there are two scenarios:
- While authentication is disabled, connect locally via CLI and create the admin user first, then enable authentication.
- If authentication is already enabled but the instance has no users yet, InfluxDB has a bootstrap exception: it does not enforce authentication yet and only accepts queries to create the first admin user. Once an admin user exists, authentication is enforced.

Do not leave this bootstrap phase reachable from public networks. Restrict listeners and firewalls before creating the first user.

### 5.2. Configuring influxdb.conf

In `influxdb.conf`, set `auth-enabled = true` in the `[http]` section:

~~~toml
[http]
  enabled = true
  bind-address = ":8086"
  auth-enabled = true

  # If pprof is enabled, protect the debug endpoints.
  pprof-enabled = true
  pprof-auth-enabled = true

  # Require credentials for ping/metrics/status endpoints.
  ping-auth-enabled = true

  # Enable HTTPS only when certificate/key are properly configured.
  https-enabled = true
  https-certificate = "/etc/ssl/influxdb.crt"
  https-private-key = "/etc/ssl/influxdb.key"
~~~

Key options:
- `auth-enabled`: enables user credential checking over HTTP/HTTPS; default is `false`.
- `https-enabled`: enables HTTPS; default is `false`.
- `https-certificate`, `https-private-key`: paths to the certificate and private key.
- `pprof-auth-enabled`: protects debug endpoints `/debug/pprof`, `/debug/requests`, `/debug/vars`; users need admin privileges to access them.
- `ping-auth-enabled`: protects `/ping`, `/metrics`, and the deprecated `/status` endpoint.

If `pprof-enabled = true`, enable `pprof-auth-enabled` to protect debug endpoints. Do not leave sensitive diagnostic endpoints publicly open just because they are not regular query/write endpoints.

### 5.3. Using Environment Variables

Configuration can be supplied via environment variables instead of the file:

~~~bash
INFLUXDB_HTTP_AUTH_ENABLED=true
INFLUXDB_HTTP_HTTPS_ENABLED=true
INFLUXDB_HTTP_PPROF_AUTH_ENABLED=true
INFLUXDB_HTTP_PING_AUTH_ENABLED=true
~~~

Environment variables use the `INFLUXDB_` prefix and override corresponding options in the configuration file. After changing configuration, restart InfluxDB to apply it.

### 5.4. Verifying After Restart

Once an admin user exists and auth is enabled:
1. Send a request without credentials: must return `401 Unauthorized`.
2. Send invalid credentials: must return `401 Unauthorized`.
3. Send valid credentials for a user without database permission: returns `403 Forbidden`.
4. Send valid credentials with proper permissions: query/write executes according to granted permissions.

Do not just verify that the server restarted successfully. Verify behavior with unauthenticated requests and with each user type.

## 6. Creating Users and Granting Permissions with InfluxQL

User management commands are executed through the Influx CLI or HTTP query API with an admin account.

### 6.1. Creating a Non-Admin User

Example of creating a dedicated account for writing telemetry:

~~~sql
CREATE USER "telegraf_writer" WITH PASSWORD '<unique-writer-password>'
~~~

Do not add `WITH ALL PRIVILEGES`; adding it makes the user an admin.

### 6.2. Granting READ

Create an account for dashboards:

~~~sql
CREATE USER "dashboard_reader" WITH PASSWORD '<unique-reader-password>';

GRANT READ ON "telemetry" TO "dashboard_reader";
~~~

This user can query `telemetry` but cannot write points or administer the database.

### 6.3. Granting WRITE

Grant write permission to Telegraf:

~~~sql
GRANT WRITE ON "telemetry" TO "telegraf_writer";
~~~

Telegraf only needs to write to the `telemetry` database; it does not need read permission if the pipeline does not run queries with this account.

### 6.4. Granting ALL for an Application That Reads and Writes

~~~sql
CREATE USER "api_service" WITH PASSWORD '<unique-service-password>';

GRANT ALL ON "telemetry" TO "api_service";
~~~

User `api_service` has `READ` and `WRITE` on `telemetry`, but does not become an admin and has no permissions on other databases.

### 6.5. Granting Admin Privileges to an Existing User

~~~sql
GRANT ALL PRIVILEGES TO "ops_admin";
~~~

This command grants instance-wide administrative privileges. Run it only for operational accounts with a genuine, controlled need.

### 6.6. Usernames and Passwords Have Specific Quoting Rules

- Usernames must be double-quoted if they start with a digit, are an InfluxQL keyword, or contain hyphens or special characters.
- Passwords must be single-quoted in InfluxQL statements.
- InfluxData recommends avoiding single quotes and backslashes in passwords; if they must be used, escape them consistently when creating the user and when sending credentials.
- Do not put real passwords in documentation, source code, or committed examples.

Using simple, stable usernames such as `telegraf_writer`, `dashboard_reader`, and `api_service` reduces quoting errors and simplifies auditing.

## 7. Viewing Grants, Revoking Permissions, and User Lifecycle

### 7.1. Listing Users

An admin can run:

~~~sql
SHOW USERS
~~~

The output contains the user column and admin status. Use it to verify which accounts have instance-wide administrative privileges.

### 7.2. Viewing Grants for a User

~~~sql
SHOW GRANTS FOR "telegraf_writer"
~~~

The output lists the user's databases and privileges. An example:

~~~text
database             privilege
telemetry            WRITE
~~~

Non-admin users can view the databases on which they hold `READ` and/or `WRITE`. They do not automatically see every database on the instance; therefore, interpret `SHOW GRANTS` output only within the scope of the user being inspected.

### 7.3. Revoking Database Permissions

Revoke `WRITE` from the Telegraf account:

~~~sql
REVOKE WRITE ON "telemetry" FROM "telegraf_writer"
~~~

Revoke all database permissions:

~~~sql
REVOKE ALL ON "telemetry" FROM "api_service"
~~~

If a user has `ALL` and only `WRITE` is revoked, the user still retains `READ`. Conversely, if `READ` is revoked, `WRITE` remains. To remove both permissions on a database, use `REVOKE ALL ON database FROM user`.

### 7.4. Revoking the Admin Role

~~~sql
REVOKE ALL PRIVILEGES FROM "ops_admin"
~~~

This operates on the instance-wide admin role, which differs from revoking `ALL` on a single database. After making changes, run `SHOW USERS` and `SHOW GRANTS` to confirm the actual state.

### 7.5. Changing Passwords

~~~sql
SET PASSWORD FOR "dashboard_reader" = '<new-unique-password>'
~~~

Update the corresponding secret in the dashboard/query service after changing the password. If multiple applications share one user, secret rotation requires coordination; that is why separate users should be created per workload.

### 7.6. Deleting a User

~~~sql
DROP USER "old_collector"
~~~

Before deleting:
- Confirm the user is no longer configured in Telegraf or applications.
- Confirm the user is not the sole admin.
- Record existing database grants for audit purposes.
- Delete or replace the old secret in the secret store.

Do not delete the last admin before creating and testing a backup admin.

## 8. Authenticating Requests via HTTP API and CLI

### 8.1. HTTP Basic Authentication

Basic Authentication sends username/password in the `Authorization` header. Query API example:

~~~bash
curl -G "https://influx.example:8086/query" \
  --user "$INFLUX_USER:$INFLUX_PASSWORD" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "q=SHOW MEASUREMENTS"
~~~

Write API example:

~~~bash
curl -XPOST "https://influx.example:8086/write?db=telemetry" \
  --user "$INFLUX_USER:$INFLUX_PASSWORD" \
  --data-binary 'cpu,host=api-01 usage_user=0.65'
~~~

Environment variables in the examples must be supplied from a secret manager or secure runtime environment. Use HTTPS; do not use HTTP URLs over untrusted networks because Basic Auth only Base64-encodes credentials.

### 8.2. Query String Authentication

InfluxDB 1.x also accepts username and password under the `u` and `p` parameters:

~~~text
/query?u=<username>&p=<password>&q=SHOW+DATABASES
~~~

Do not use this method in production if avoidable. Credentials in the URL can be recorded in access logs, proxy logs, browser history, tracing, or request observability systems. Prefer Basic Authentication over HTTPS.

### 8.3. Logging In with the Influx CLI

The CLI can be authenticated in three ways:
- Set `INFLUX_USERNAME` and `INFLUX_PASSWORD` in the environment and run `influx`.
- Use the `-username` and `-password` flags.
- Open the `influx` shell, run the `auth` command, and enter username/password at the prompt.

Example of interactive prompt entry:

~~~text
$ influx
Connected to http://localhost:8086
InfluxDB shell

> auth
username: dashboard_reader
password:
>
~~~

Do not use commands that echo passwords to the terminal or logs. Avoid passing passwords directly via command-line flags in multi-user environments because the command line may appear in process inspection or shell history.

### 8.4. Token Scheme on the InfluxDB 1.8+ v2-Compatible Endpoint

InfluxDB 1.8+ supports the v2-compatible endpoint `/api/v2/*` with the header:

~~~http
Authorization: Token <username>:<password>
~~~

Example:

~~~bash
curl -H "Authorization: Token $INFLUX_USER:$INFLUX_PASSWORD" \
  "https://influx.example:8086/api/v2/query"
~~~

This is a compatibility mechanism using InfluxDB 1.x username/password credentials in the `Token` header format. Do not confuse it with API tokens created and managed under the InfluxDB 2.x token model. For InfluxDB 1.x `/query` and `/write` endpoints, use the authentication methods supported by the v1 API documentation.

### 8.5. JWT Bearer for HTTP API

InfluxDB 1.x can also authenticate the HTTP API using JWT if `[http].shared-secret` is configured with a strong secret. The JWT contains the username and an `exp` (expiration) claim, signed with the shared secret and sent in the header:

~~~http
Authorization: Bearer <signed-jwt>
~~~

This applies only to the HTTP API, not regular CLI login. Tokens must be short-lived and issued by a trusted system. Protect the shared secret like a high-privilege credential; if the secret is leaked, anyone can forge valid tokens. Do not use self-signed JWTs with the default empty secret.

## 9. Integrating Telegraf with a WRITE-Only User

### 9.1. Granting Permissions for the Output Plugin

Telegraf's `outputs.influxdb` output plugin writes data to the database over HTTP. Create a dedicated user and grant only `WRITE`:

~~~sql
CREATE USER "telegraf_writer" WITH PASSWORD '<unique-telegraf-password>';

GRANT WRITE ON "telemetry" TO "telegraf_writer";
~~~

### 9.2. Output Configuration

In `telegraf.conf`:

~~~toml
[[outputs.influxdb]]
  urls = ["https://influx.example:8086"]
  database = "telemetry"
  username = "telegraf_writer"
  password = "<secret-injected-at-deploy-time>"
~~~

Store the password via a secret store or secure deployment mechanism; protect read permissions on the configuration file on the Telegraf host. Do not commit real passwords to Git.

### 9.3. Verifying Telegraf Permissions

- Telegraf sends points to the intended `telemetry` database.
- Write requests succeed with `telegraf_writer`.
- Queries using `telegraf_writer` must be rejected because the user only has `WRITE`.
- Writes to other ungranted databases must fail.
- When rotating the password, update the secret/config and restart/reload Telegraf per the agent's procedure.

If Telegraf needs to query to check or enrich data, evaluate the actual requirement and add `READ` on the exact database. Do not grant `ALL PRIVILEGES` just to resolve a missing-permission operation.

## 10. Designing Accounts by Workload

A common account division:

| Workload | Suggested User | Permission | Database |
| --- | --- | --- | --- |
| Telegraf collector | `telegraf_writer` | `WRITE` | `telemetry` |
| Dashboard | `dashboard_reader` | `READ` | `telemetry` |
| Read-only Query API | `metrics_api_reader` | `READ` | `platform_metrics` |
| Service that both reads and writes | `event_service` | `ALL` | `events` |
| Instance administration | `influx_admin` | Admin | Entire instance |

Operational principles:
1. One user per workload or group of workloads sharing the same secret lifecycle.
2. Grant permissions only on necessary databases.
3. `READ`-only for dashboards and query/reporting.
4. `WRITE`-only for collectors that only send data.
5. `ALL` only for applications that genuinely need both operations.
6. Admin is for operators; do not embed admin credentials in ingest containers or applications.
7. Rotate passwords when personnel, hosts, or secrets are at risk of exposure.
8. Revoke old users/grants once migration is complete.

The InfluxDB 1.x model has no measurement-level permissions. If two applications need different permissions on two sets of measurements currently sharing a database, revisit the database boundary or place an access-control service layer in front of InfluxDB.

## 11. Additional Protection Layers and InfluxDB 1.x Limitations

### 11.1. HTTPS and Network Boundary

Enable native HTTPS or terminate TLS at a trusted reverse proxy. If TLS terminates at a proxy, protect the proxy-to-InfluxDB connection with network isolation or internal TLS as well. Do not transmit Basic Auth over unencrypted HTTP across the network.

Restrict HTTP port `8086` to necessary clients. Set `bind-address` and firewall rules to match the topology; do not open the listener to every network just because an application needs access from one subnet.

### 11.2. Protecting Debug and Health Endpoints

If pprof is enabled, enable `pprof-auth-enabled`. If `/ping`, `/metrics`, and `/status` need protection, enable `ping-auth-enabled`. Check which endpoints must be public for load balancers/monitoring; if a public health probe is required, consider a reverse proxy exposing only a minimal health route rather than opening all debug endpoints.

### 11.3. Protecting Protocol Plugins

InfluxDB 1.x built-in authentication does not automatically authenticate every plugin listener. Disable unused plugins; restrict Graphite/collectd/OpenTSDB/UDP listeners using firewalls and network policies. If a protocol does not support suitable credentials, place an authenticating gateway or tunnel in front of the listener.

### 11.4. Do Not Treat Built-In Auth as Sufficient for All Compliance Requirements

InfluxData documentation recommends not relying solely on built-in authentication/authorization to protect data from malicious actors or satisfy advanced compliance requirements. For public endpoints or sensitive systems, add appropriate reverse proxies/gateways, TLS, firewalls, auditing, backups, and operational controls.

### 11.5. Distinguishing InfluxDB 1.x from the 2.x Token Model

InfluxDB 1.x uses username/password and per-database `READ`/`WRITE` permissions. InfluxDB 2.x uses organizations, buckets, and API tokens with a different permission model. Do not apply `influx auth create` commands or 2.x token permissions to InfluxDB 1.x OSS InfluxQL user management.

InfluxDB 1.8+ has its own compatibility endpoint and `Token` header as noted, but this does not turn 1.x user database privileges into the 2.x bucket-scoped API token model.

## 12. Testing and Troubleshooting Authentication/Authorization Errors

### 12.1. Distinguishing HTTP 401 and 403

| HTTP Status | Meaning | How to Check |
| --- | --- | --- |
| `401 Unauthorized` | Missing credentials or invalid username/password | Check `auth-enabled`, Basic Auth header, secret, and whether user exists |
| `403 Forbidden` | User authenticated but lacks permission for the operation | Check `SHOW GRANTS`, database, and `READ`/`WRITE` |
| `200 OK` | Request is valid and permitted | Verify response content and actual data |

### 12.2. 401 Investigation Checklist

1. Is `[http].auth-enabled` enabled on the right instance?
2. Was InfluxDB restarted after the configuration change?
3. Does the user exist in `SHOW USERS`?
4. Is the client sending the right credentials and the right scheme?
5. Is the password wrong due to quoting/escaping or a stale secret?
6. Is the request passing through a proxy that strips the `Authorization` header?
7. Is the instance still in the bootstrap state with no admin user yet?

### 12.3. 403 Investigation Checklist

1. Identify the user actually used by the HTTP request.
2. Run `SHOW GRANTS FOR "<username>"` as admin.
3. Verify the database name in the request is correct.
4. Determine whether the operation requires `READ` or `WRITE`.
5. Check whether the user was only granted permissions on a different database.
6. Grant the exact missing permission and retry; avoid granting admin as a quick fix.

### 12.4. Easily Misunderstood Scenarios

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Valid credentials, but unauthenticated requests still succeed | `auth-enabled` is `false`, so credentials are ignored; or client sends wrong scheme | Check configuration and actual request/headers |
| Enabled auth, but cannot log in on a new instance | First admin user not created yet | Perform local bootstrap, then verify auth enforcement |
| Telegraf receives 403 | User lacks `WRITE` on output database | `GRANT WRITE ON ... TO ...` |
| Dashboard receives 403 | User only has `WRITE` or lacks `READ` | Grant `READ` on the database the dashboard queries |
| User can read one database but cannot see others | Grants apply per database | Use `SHOW GRANTS` and verify boundaries |
| `GRANT ALL ON db` but cannot run `CREATE DATABASE` | `ALL` is only `READ` + `WRITE` on db | Use an admin user for administrative tasks |
| Auth enabled, but Graphite listener still accepts unauthenticated data | Plugin listener does not use HTTP authentication | Disable or restrict listener with firewall/gateway |
| CLI works, but HTTP app fails | CLI uses env/prompt credentials; app does not send header | Check client and proxy configuration |
| Changed password, but Telegraf still gets 401 | Secret in agent not updated | Update secret/config and restart/reload Telegraf |
| `/debug/pprof` endpoint not protected as expected | `pprof-auth-enabled` not enabled | Enable auth for pprof and verify `auth-enabled`/`pprof-enabled` |

## 13. Lab: Separating Telegraf and Dashboard Permissions

### 13.1. Objective

On InfluxDB 1.x OSS, create:
- Admin: `influx_admin`.
- Writer: `telegraf_writer`.
- Reader: `dashboard_reader`.
- Database: `telemetry`.

The writer only writes data; the reader only queries; the admin manages users/databases.

### 13.2. Create the Database and Users

Log in as admin in the Influx CLI:

~~~sql
CREATE DATABASE "telemetry";

CREATE USER "telegraf_writer" WITH PASSWORD '<writer-secret>';
CREATE USER "dashboard_reader" WITH PASSWORD '<reader-secret>';

GRANT WRITE ON "telemetry" TO "telegraf_writer";
GRANT READ ON "telemetry" TO "dashboard_reader";

SHOW USERS;
SHOW GRANTS FOR "telegraf_writer";
SHOW GRANTS FOR "dashboard_reader";
~~~

### 13.3. Enable Authentication and HTTPS

Ensure `[http]` has `auth-enabled = true`. If deploying native HTTPS, configure certificate/private key and enable `https-enabled`. Restart InfluxDB according to your system's operational procedure.

After enabling:
- No credentials must return 401.
- Invalid credentials must return 401.
- Writer querying the database must return 403.
- Reader writing points must return 403.
- Writer writing points to `telemetry` must succeed.
- Reader querying `telemetry` must succeed.

### 13.4. Test Requests

Writer sends a point:

~~~bash
curl -XPOST "https://influx.example:8086/write?db=telemetry" \
  --user "$INFLUX_WRITER:$INFLUX_WRITER_PASSWORD" \
  --data-binary 'temperature,site=factory-01 value=24.7'
~~~

Reader queries:

~~~bash
curl -G "https://influx.example:8086/query" \
  --user "$INFLUX_READER:$INFLUX_READER_PASSWORD" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "q=SELECT * FROM temperature"
~~~

Use secrets supplied via a secure environment; do not replace placeholders with real passwords in lesson files or commits.

### 13.5. Acceptance Criteria

- [ ] Authentication is enabled and restart is complete.
- [ ] Requests without credentials return 401.
- [ ] `SHOW USERS` shows the admin and two non-admin users.
- [ ] `SHOW GRANTS` confirms the writer has only `WRITE` on `telemetry`.
- [ ] `SHOW GRANTS` confirms the reader has only `READ` on `telemetry`.
- [ ] The writer can write points but cannot query the database.
- [ ] The reader can query points but cannot write.
- [ ] Users without permissions cannot access other databases.
- [ ] Telegraf uses the writer account, and the dashboard uses the reader account.
- [ ] HTTPS and firewall/listener policies have been verified.

## 14. Self-Check Exercises

### Exercise 1 — Authentication Default

If InfluxDB 1.x has `auth-enabled = false`, are requests with a username/password checked?

**Answer:** No. The server accepts requests without checking credentials; supplied login credentials are ignored.

### Exercise 2 — Admin vs. Non-Admin

How does an admin user differ from a non-admin user?

**Answer:** An admin has `READ`/`WRITE` on every database and instance administration privileges. A non-admin only has `READ`, `WRITE`, or `ALL` on each explicitly granted database.

### Exercise 3 — Meaning of ALL

Does `GRANT ALL ON "telemetry" TO "app"` make `app` an admin?

**Answer:** No. It only grants `READ` and `WRITE` on the `telemetry` database.

### Exercise 4 — ALL PRIVILEGES

Which command grants admin privileges to an existing user?

**Answer:** `GRANT ALL PRIVILEGES TO "username"`.

### Exercise 5 — Telegraf

What permissions does a Telegraf output that only writes to the `telemetry` database need?

**Answer:** `WRITE` on `telemetry`; `ALL PRIVILEGES` is not needed.

### Exercise 6 — Dashboard

What permission does a dashboard that only queries data need?

**Answer:** `READ` on the database containing the data to display.

### Exercise 7 — Revoking WRITE

A user has `ALL` on a database, and then an admin runs `REVOKE WRITE ON "telemetry" FROM "user"`. What permission does the user retain?

**Answer:** They retain `READ` on that database.

### Exercise 8 — HTTP Status

A user sends valid credentials, does not have `READ` permission on the database, and queries data. What is the expected HTTP status?

**Answer:** `403 Forbidden`. `401` is for missing or invalid credentials.

### Exercise 9 — Query String Credentials

Why should passwords not be placed in the URL query string?

**Answer:** URLs can be recorded in access logs, proxy logs, tracing, or browser history. Prefer Basic Authentication over HTTPS.

### Exercise 10 — Non-HTTP Listeners

Does `auth-enabled = true` automatically protect Graphite/collectd listeners?

**Answer:** No. InfluxDB 1.x built-in authentication applies at the HTTP request scope; plugin/service listeners require network restrictions or a separate protection layer.

### Exercise 11 — Admin Bootstrap

If auth is enabled when no users exist yet, why is it still possible to create the first admin?

**Answer:** InfluxDB has a bootstrap exception: when no users exist, it does not yet enforce authentication and only accepts queries creating the first admin user. Once an admin exists, authentication is enforced.

### Exercise 12 — Compatibility Token

Is the `Authorization: Token username:password` header on InfluxDB 1.8+ an InfluxDB 2.x API token?

**Answer:** No. It is a compatibility mechanism on `/api/v2/*` that uses InfluxDB 1.x username/password credentials.

## 15. Takeaways

- Authentication verifies the user; authorization checks permissions on the database and operation.
- InfluxDB 1.x OSS disables authentication by default; when disabled, sent credentials are ignored.
- Built-in authentication protects only HTTP requests; plugin listeners like Graphite/collectd need separate network protection.
- Admins have instance-wide privileges; non-admins have `READ`, `WRITE`, or `ALL` per database.
- `ALL ON database` is `READ` + `WRITE` on that database; `ALL PRIVILEGES` is the admin role.
- Use `CREATE USER`, `GRANT`, `REVOKE`, `SHOW USERS`, `SHOW GRANTS`, `SET PASSWORD`, and `DROP USER` to manage user lifecycles.
- Enable `[http].auth-enabled = true`, protect pprof/ping, and restart InfluxDB.
- Prefer Basic Authentication over HTTPS; avoid credentials in URLs.
- Create separate users for the Telegraf writer and dashboard reader.
- HTTP 401 is an authentication error; HTTP 403 is an authenticated user lacking permission.
- InfluxDB 1.x OSS InfluxQL permissions are at the database level, not measurement/field level.
- Combine built-in auth with TLS, firewalls, secret management, and proper auditing.

## Official References

1. [InfluxDB 1 OSS — Authentication and authorization: setup, user types, grants, revoke, password, and HTTP errors](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/)
2. [InfluxDB 1 OSS — Authentication API: Basic, query string, and Token compatibility authentication](https://docs.influxdata.com/influxdb/v1/api/authentication/)
3. [InfluxDB 1 OSS — Configure InfluxDB: HTTP auth, HTTPS, pprof, and ping settings](https://docs.influxdata.com/influxdb/v1/administration/config/)
4. [InfluxDB 1 OSS — Telegraf authentication: username/password in outputs.influxdb](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/#authenticate-telegraf-requests-to-influxdb)
5. [InfluxDB 1 OSS — InfluxQL user management and authorization reference](https://docs.influxdata.com/influxdb/v1/query_language/authentication_and_authorization/)

*Content focuses on InfluxDB OSS 1.x and the InfluxQL user/privilege model. InfluxDB Enterprise may provide additional user/role management mechanisms; consult the documentation for your exact edition if deploying Enterprise. Password examples are placeholders only. This lesson has not yet passed the STEP 6 NEW subject-matter Content QA review.*
