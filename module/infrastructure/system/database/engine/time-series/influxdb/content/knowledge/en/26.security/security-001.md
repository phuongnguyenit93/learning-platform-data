# Distinguishing Authentication, Authorization, and Data Isolation

> **Chapter:** Security  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Understand the three core security layers of InfluxDB: identity authentication, resource action authorization, and data isolation between users/applications/tenants. This lesson compares InfluxDB 1.x, 2.x, 3 Core, and 3 Enterprise; clarifies users, tokens, organizations, buckets/databases, RBAC, row-level access limits, TLS, and network boundaries.

## 1. Three Non-Interchangeable Concepts

When an application sends a request to InfluxDB, the system must answer three independent questions:

1. **Authentication:** Who or which workload is the request coming from? For example: a Telegraf agent at plant A, a dashboard backend, or an on-call engineer.
2. **Authorization:** What is the authenticated identity allowed to do on which resource? For example: write only to database `factory_a`, read only bucket `telemetry`, and not create users or delete data.
3. **Data isolation:** Which tenant's, team's, or environment's data is separated from other data, and at what level? For example: customer A's application cannot read customer B's metrics.

A valid API token proves that the request carries a credential accepted by the server. That does not mean the token is allowed to read every database. Conversely, a query with the filter `tenant_id = 'tenant-a'` only filters results in query logic; it does not prove that the sender cannot remove the filter to read another tenant.

### 1.1. Request Verification Flow

~~~text
Client / Telegraf / Dashboard
          |
          v
     Authentication
   Token / User / JWT
          |
          v
     Authorization
  Resource + Action + Scope
          |
          v
   Data isolation boundary
 Organization / Bucket / Database
          |
          v
      InfluxDB data
~~~

TLS, firewalls, network policies, OS permissions, and backup encryption are additional layers of protection. They do not replace proper permission assignment inside the database.

## 2. How the Security Model Changes Across Generations

| Version | Authentication | Primary Authorization | Common Data Boundary |
| --- | --- | --- | --- |
| InfluxDB 1.x OSS | HTTP Basic/user-password when `auth-enabled` is enabled | Admin or READ/WRITE/ALL per database | Database and database permissions |
| InfluxDB 2.x OSS/Cloud TSM | API token; token bound to an organization | Token permissions per resource, especially bucket read/write | Organization and bucket |
| InfluxDB 3 Core | Token-based auth, enabled by default | Token-based ABAC; admin token has full permissions; resource tokens are not supported | Database is the data unit, but Core has no database-scoped resource tokens |
| InfluxDB 3 Enterprise | `apiv3_` token; optional Basic or OAuth/OIDC user login | ABAC/resource tokens; RBAC for multi-user auth | Database token, system token, user role, and instance boundary |

Do not apply the same permission scheme across all versions. `GRANT READ ON database` is InfluxDB 1.x syntax; bucket-scoped API tokens belong to InfluxDB 2.x; permission string `db:database:read,write` belongs to InfluxDB 3 Enterprise resource tokens.

## 3. Authentication: Identifying the Client or User

### 3.1. Human Identities and Workload Identities

Distinguish between:

- **Human identity:** operators, administrators, engineers, auditors. Use individual accounts and the login mechanism appropriate for the version.
- **Workload identity:** Telegraf agents, backend services, batch jobs, dashboard services, integrations. Use a separate token for each application or deployment group.

Do not share a single credential across all users and workloads. When an agent is compromised or staff leave a team, you can revoke the exact credential without disrupting the remaining systems.

### 3.2. Credentials Are Secrets

Tokens, passwords, JWT signing keys, TLS private keys, and OAuth client secrets must be managed as secrets:

- Provision them from a secret manager or the deployment platform's secret mechanism.
- Do not commit them to Git, Docker images, sample configuration files, or shared scripts.
- Do not log them to logs, URL query strings, metric labels, or error messages.
- Do not send them over uncontrolled chat or tickets.
- Restrict read permissions on secret files and use appropriate file permissions.
- Establish a rotation/revocation process and update dependent workloads.

Tokens are usually displayed only when created. Save them immediately to a secret store; do not rely on being able to view the raw token again later from the token list.

## 4. InfluxDB 1.x: User/Password and Per-Database Permissions

### 4.1. Authentication Must Be Explicitly Enabled

In InfluxDB 1.x OSS, HTTP authentication is configured in the `[http]` section with `auth-enabled = true`. When enabled, the server requires valid credentials for HTTP requests. However, if no admin user exists yet, the server does not enforce authentication as expected; create the first admin user via the bootstrap procedure before putting the endpoint into service.

Configuration example:

~~~toml
[http]
  enabled = true
  bind-address = ":8086"
  auth-enabled = true
  https-enabled = true
  https-certificate = "/etc/ssl/influxdb.pem"
~~~

Example of creating an admin user in InfluxQL:

~~~sql
CREATE USER admin WITH PASSWORD 'REPLACE_WITH_SECRET' WITH ALL PRIVILEGES
~~~

Do not use sample passwords in production. After creating the account, verify that requests without credentials are rejected and valid requests operate with the right permissions.

### 4.2. Per-Database Authorization

InfluxDB 1.x has two main user groups:

- **Admin:** has READ/WRITE on all databases and administrative privileges for users, databases, retention policies, and continuous queries.
- **Non-admin:** granted READ, WRITE, or ALL per database. A new user has no database permissions until an admin grants them.

Example of creating a read-only user for the `telemetry` database:

~~~sql
CREATE USER analyst WITH PASSWORD 'REPLACE_WITH_SECRET'
GRANT READ ON "telemetry" TO "analyst"
SHOW GRANTS FOR "analyst"
~~~

Example of creating a write-only service user:

~~~sql
CREATE USER telegraf_factory_a WITH PASSWORD 'REPLACE_WITH_SECRET'
GRANT WRITE ON "factory_a" TO "telegraf_factory_a"
~~~

Revoke permissions when a workload no longer needs them:

~~~sql
REVOKE WRITE ON "factory_a" FROM "telegraf_factory_a"
~~~

### 4.3. Security Limitations of InfluxDB 1.x

InfluxDB 1.x authentication applies only at the HTTP request scope. InfluxData documentation notes that input plugins/service endpoints such as Graphite or collectd are not automatically authenticated by the HTTP user/password mechanism. Therefore:

- Do not expose unauthenticated listeners to untrusted networks.
- Enable only the required input protocols.
- Place firewalls, security groups, or reverse proxies in front of secondary endpoints.
- Use TLS for the HTTP API and review each collector protocol individually.
- If strict isolation is required, consider a dedicated instance or an authenticating/authorizing gateway layer.

Database-level READ/WRITE is useful, but it is not row-level security. A user with READ on a database can query every series in that database; filtering by tag in a dashboard does not narrow actual permissions.

## 5. InfluxDB 2.x: Organization, Bucket, and API Token

### 5.1. Organization and Bucket Are Two Different Scopes

In InfluxDB 2.x:

- **Organization** is the management scope for users, buckets, tasks, and related resources.
- **Bucket** is where time-series data is stored, combining database and retention policy in the 2.x model.
- **API token** represents permissions granted on resources within an organization.

Organizations help structure resources and prevent accidental cross-team operations. Buckets are the critical scope for issuing read/write tokens. Having multiple organizations does not automatically protect data if the same person or token still holds permissions across those organizations.

### 5.2. Read/Write Tokens and All Access Tokens

| Token | Scope |
| --- | --- |
| Read/Write token | Read, write, or both permissions on selected buckets |
| All Access token | All resources within a single organization |

CLI example to create a write-only token for bucket `factory_a`:

~~~bash
influx auth create \
  --org "operations" \
  --write-bucket "BUCKET_ID_FACTORY_A"
~~~

Example of a bucket read-only token:

~~~bash
influx auth create \
  --org "operations" \
  --read-bucket "BUCKET_ID_FACTORY_A"
~~~

`BUCKET_ID_FACTORY_A` is the actual bucket ID within the organization. Do not grant `--all-access` to a Telegraf agent that only needs to write telemetry or a dashboard that only needs to read.

Creating a token via CLI/API requires a principal with permission to manage authorizations. Do not put that administrative credential into Telegraf's configuration; the newly created write/read token is the workload's credential.

### 5.3. Tokens Are Tied to User Permissions and Lifecycle

Operational points to remember:

- The token is shown to the creator immediately upon creation; store the raw token in a secret store.
- You cannot modify the read/write permission set of an already created token; create a new token with the right scope and replace the old one.
- A token can become invalid when the user who created it is deleted.
- Starting with InfluxDB OSS 2.9.0, token hashing is enabled by default. Tokens are stored as hashes on disk; once converted, old raw tokens cannot be recovered from the database file. Collect and store needed tokens before upgrading.

### 5.4. Isolation at the Bucket Level

If multiple applications/teams/tenants share a 2.x instance, you can separate buckets by purpose or tenant:

| Bucket | Principal | Permission |
| --- | --- | --- |
| `factory_a_raw` | Telegraf site A | Write |
| `factory_a_dashboard` | Dashboard site A | Read |
| `factory_b_raw` | Telegraf site B | Write |
| `factory_b_dashboard` | Dashboard site B | Read |

A token with permissions only on `factory_a_raw` must not be granted read access to site B's buckets. This establishes a bucket-level boundary. It does not create row-level policies inside a single bucket.

## 6. InfluxDB 3 Core: Token Authorization and Isolation Limits

### 6.1. Token Authentication Enabled by Default

InfluxDB 3 Core requires a token for CLI commands and HTTP APIs when the server runs with default authentication. Tokens are sent via the header:

~~~http
Authorization: Bearer AUTH_TOKEN
~~~

The CLI can receive the token via the `INFLUXDB3_AUTH_TOKEN` environment variable. Do not put raw tokens directly in command history if the environment is shared.

### 6.2. Operator Token and Named Admin Token

Core has admin tokens with full permissions:

- **Operator token `_admin`:** the first admin token generated by the server; cannot be edited/deleted through normal token operations, does not expire, and can be regenerated via CLI.
- **Named admin token:** an admin token created by an administrator; can have a name, expiration, edits, or deletion.

Example of creating a named admin token:

~~~bash
influxdb3 create token --admin --name "deployment-admin-90d" --expiry 90d
~~~

Do not use an admin token for Telegraf or regular query applications unless administrative privileges are required.

### 6.3. Core Does Not Support Resource Tokens

This is an essential limitation when designing multi-tenant systems: InfluxDB 3 Core has an ABAC model and token authentication, but **does not support resource tokens**. Admin tokens have full permissions; Core does not provide database-scoped resource tokens equivalent to Enterprise.

Therefore, do not assume that creating two databases `tenant_a` and `tenant_b` in the same Core instance will automatically yield two credentials that can only read/write their respective databases. When tenants require database-scoped credentials, evaluate InfluxDB 3 Enterprise or separate deployments/instances and enforce network/host controls according to the required isolation level.

### 6.4. Bootstrap Token Is a Sensitive Window

Before the first admin token is created, the token bootstrap endpoint can accept unauthenticated requests; Core also listens on a broad network interface by default if bind is not configured. Anyone who can reach the port during this window can claim the operator token.

Before opening the endpoint to the network:

1. Create the admin token on a trusted management network or configure a preconfigured admin token.
2. Keep the server bound to loopback or blocked by firewall during bootstrap.
3. Open the port only after confirming the token is set and stored securely.
4. Do not run `--without-auth` in production; this option disables authentication for all requests.

## 7. InfluxDB 3 Enterprise: Resource Tokens and RBAC

### 7.1. Two Credential Layers for Different Purposes

Enterprise supports:

- `apiv3_` tokens for API/CLI authentication and granting permissions on resources.
- Multi-user authentication so humans sign in with individual credentials, receive a JWT, and are governed via RBAC.

Multi-user authentication and RBAC became GA in InfluxDB 3 Enterprise 3.12, but are **disabled by default**. Enable them via `--user-auth-type` with `basic`, `oauth`, or `basic,oauth`. OAuth/OIDC requires configuring issuer, audience, and client ID; Basic sign-in requires configuring a properly formatted JWT signing key.

Enabling user authentication complements `apiv3_` tokens and does not replace tokens for automated workloads.

### 7.2. Database and System Resource Tokens

Enterprise has two groups of resource tokens:

- **Database token:** read/write or supported actions on specific databases.
- **System token:** read access to certain system endpoints such as health, metrics, or ping according to granted permissions.

Example of a database read-only token:

~~~bash
influxdb3 create token \
  --permission "db:factory_a:read" \
  --name "dashboard-factory-a" \
  --expiry 90d
~~~

Example of a database write-only token:

~~~bash
influxdb3 create token \
  --permission "db:factory_a:write" \
  --name "telegraf-factory-a" \
  --expiry 90d
~~~

Example of a token that reads data and the health endpoint:

~~~bash
influxdb3 create token \
  --permission "db:factory_a:read" \
  --permission "system:health:read" \
  --name "factory-a-monitor"
~~~

Commands that create resource tokens must be authenticated with an admin token that has token management permissions. This can be supplied via the `INFLUXDB3_AUTH_TOKEN` environment variable or the `--token` flag. The new raw token is returned only upon creation; save it immediately in a secret store and do not log it.

Permission strings follow the format `RESOURCE_TYPE:RESOURCE_NAMES:ACTIONS`. The wildcard `*` expands scope to all resources of that type; use it only with clear administrative justification. If `--expiry` is omitted, the token may remain valid without expiring until revoked.

Note: a database token does not implicitly have permission to call `/health` or `/ping`. Separate out a system token for health checks if needed.

### 7.3. Multi-User Authentication and Built-In Roles

When user authentication is enabled, Enterprise provides three built-in roles:

| Role | Main Permissions | Notes |
| --- | --- | --- |
| Admin | Full permissions, manage users/roles/tokens | Reserved for authorized administrators |
| Member | Query/write data, create databases, certain token operations | Cannot delete databases or manage users/roles/admin tokens |
| Auditor | List/describe databases and read token/user/role information | Cannot query or write data |

Role names should not be inferred from everyday meanings: `Auditor` does not have permission to read time-series data; `Member` does not have full administrative privileges. Check the exact permissions in the RBAC reference before assigning a role.

Custom role authoring is disabled by default via `--rbac-authoring-disabled`. Enable it only when role governance and permission review processes are ready.

### 7.4. Important Limitation When Creating Tokens

Enterprise documentation notes an RBAC limitation: a user with permission to create resource tokens (such as `Member` or `Admin`) can create a database token with a broader scope than the database permissions held by their own role. Therefore, the `Create` permission on `Resource tokens` is sensitive; grant it only to trusted individuals and audit created tokens.

RBAC and resource tokens control permissions on database/system resources. They are not row-level filters by tag or field.

## 8. Data Isolation: Choosing the Right Boundary

### 8.1. Do Not Use Tags as an Authorization Mechanism

Suppose a point has a `tenant_id` tag:

~~~text
temperature,tenant_id=tenant-a,site=plant-1 value=27.5
~~~

Dashboard queries often filter `tenant_id = 'tenant-a'`. This is a query-layer filter. If a credential has read access to the entire database/bucket, the client can remove the filter and query another tenant. Do not use `tenant_id`, `site`, `host`, or measurement names in place of access control.

### 8.2. Comparing Boundaries

| Boundary | Effect | Limitations |
| --- | --- | --- |
| Tag/measurement within the same bucket/database | Organizes and filters data | Not an access-control boundary |
| Separate bucket in InfluxDB 2.x | Allows issuing separate read/write tokens per bucket | Users/tokens with broad permissions can still access multiple buckets |
| Separate database in InfluxDB 3 Enterprise | Allows issuing separate database resource tokens | Must control who has permission to create tokens and databases |
| Separate database in InfluxDB 3 Core | Organizes data by database | Core has no resource tokens to restrict tokens per database |
| Separate instance/cluster | More independent deployment and permission boundary | Increases operational, backup, upgrade, and monitoring overhead |
| Separate tenant/account/cloud deployment | Higher administrative and infrastructure boundary | Depends on service/edition and provider configuration |

### 8.3. Choosing Isolation Level by Risk

- **Single team, same data sensitivity:** can share an instance, separating permissions by bucket/database and dedicated tokens.
- **Multiple applications in the same organization:** separate buckets/databases by domain or service, issue dedicated read/write tokens, and separate dashboard roles.
- **Multiple customers/tenants:** prefer separate buckets in 2.x or separate databases with resource tokens in Enterprise; evaluate Core separately because it lacks resource tokens.
- **Data with regulatory requirements or high cross-tenant risk:** consider separate instances/clusters or deployments, combined with network/host/storage isolation.

Do not create a bucket/database per tag or per sensor if doing so increases administrative complexity beyond its benefits. Choose boundaries based on tenant, retention, permissions, and data lifecycle.

## 9. Designing Principals and Tokens by Workload

A simple permission matrix for a sensor system:

| Principal | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Enterprise |
| --- | --- | --- | --- |
| Telegraf site A | WRITE database `factory_a` | Write token bucket `factory_a_raw` | Database token `db:factory_a:write` |
| Dashboard site A | READ database `factory_a` | Read token bucket `factory_a_raw` | Database token `db:factory_a:read` |
| Data analyst | READ required databases | Read token for approved buckets | Read token on approved databases |
| Platform admin | Admin user | Operator/All Access token | Admin role/admin token |
| Health monitor | Dedicated endpoint and network restriction | Appropriate endpoint token/permission | Dedicated system token |

With InfluxDB 3 Core, you cannot directly apply two separate database tokens as in the Enterprise column. If the workload requires per-database restrictions, you must choose another isolation architecture or an edition with resource tokens.

### 9.1. Separating Read and Write

A collection agent only needs write. A dashboard usually only needs read. Do not issue an all-access token for both just to simplify configuration. If a service both reads and writes, consider two separate credentials for independent auditing and revocation.

### 9.2. Meaningful Token Naming

Name tokens following a pattern:

~~~text
<environment>-<service>-<tenant>-<permission>-<expiry>
~~~

Examples:

- `prod-telegraf-factory-a-write-90d`
- `prod-dashboard-factory-a-read-90d`
- `staging-loadtest-readwrite-7d`

Token names are not secrets; do not put passwords, raw keys, or sensitive information into descriptions.

## 10. Protecting Transit and Network Boundaries

### 10.1. TLS for the API

Tokens are bearer credentials: anyone who obtains a token can exercise the permissions bound to it. If a token is sent over unencrypted HTTP, an eavesdropper on the network can capture the credential. Use HTTPS/TLS, verified certificates, and a trusted CA.

InfluxDB 2.x supports TLS certificate/key configuration and HTTPS. InfluxDB 3 Core/Enterprise support `--tls-cert`, `--tls-key`, and setting the minimum TLS version (TLS 1.2 or 1.3). Do not disable certificate validation as a quick fix for trust store errors.

### 10.2. Bind and Firewall

- Bind the API to the required interface; do not expose management listeners publicly unless required.
- Allow only identified Telegraf/backend/dashboard sources.
- Route administrative endpoints over a management network or VPN.
- Do not expose InfluxDB ports directly to the Internet without appropriate protection layers.
- Separate HTTP API, Flight/gRPC, or other ingest protocol ports according to your deployment firewall policy.

### 10.3. Host and Storage Hardening

Run the service under an unprivileged OS account, restrict permissions on data/config/log directories, and protect private keys and token files. With InfluxDB 3 Core installed via DEB/RPM, the default systemd unit includes sandboxing and runs under the `influxdb3` user; do not disable hardening directives without assessing the impact.

Encrypt disks/object storage and backups at the appropriate infrastructure layer. Direct read access to data/backup files can bypass the API authorization layer, so control OS users, storage IAM, snapshots, and backup copies.

## 11. Securing Telegraf and Integrations

Telegraf is typically a workload with write permissions. Output configurations must use a token/user with write access only to the intended bucket/database. Do not use an admin token for agents.

InfluxDB 2.x example:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal"]
  token = "$INFLUX_TOKEN"
  organization = "operations"
  bucket = "factory_a_raw"
~~~

InfluxDB 1.x environment example using the corresponding output and a user/password with WRITE permission on the database:

~~~toml
[[outputs.influxdb]]
  urls = ["https://influx.example.internal:8086"]
  database = "factory_a"
  username = "telegraf_factory_a"
  password = "$INFLUX_PASSWORD"
~~~

Output plugin names and options must match the installed Telegraf version. For InfluxDB 3, choose the output/plugin and auth scheme according to the v3 endpoint or compatibility API; do not assume a v1 username/password configuration will behave like an InfluxDB 1.x user account.

If Telegraf sends via Graphite, collectd, UDP, or another protocol listener, verify whether that listener has authentication. In InfluxDB 1.x, documentation warns that service endpoints/plugins are not automatically protected by HTTP authentication.

## 12. Token and Account Lifecycle Management

### 12.1. Create, Store, Rotate, and Revoke

Credential management procedures should include:

1. Identifying the service owner, environment, resource scope, and read/write actions.
2. Creating a new token with least privilege.
3. Saving the raw token immediately to the secret manager.
4. Delivering the token to the target workload via secret injection.
5. Verifying the workload is using the new token.
6. Revoking the old token once migration is complete.
7. Recording the timestamp, owner, resource, and reason for the change.

Do not delete an active token without a transition plan; revoking a token can immediately break collectors or dashboards.

### 12.2. Zero-Downtime Rotation

1. Create a new token with the same required scope.
2. Update the secret version for a canary instance.
3. Confirm writes/queries succeed with no 401/403 errors.
4. Roll out the new token to remaining instances.
5. Verify no requests are still using the old token.
6. Revoke the old token and update the inventory.

### 12.3. Inventory and Audit

Maintain a token inventory recording name, owner, token type, resource scope, action, creation date, expiration date, consuming system, and revocation procedure. Periodically check for orphaned tokens without owners or inactive tokens.

In InfluxDB 3, you can use the CLI `influxdb3 show tokens` and metadata in `system.tokens` (subject to permissions) to inventory tokens. Do not export raw tokens into reports; metadata and permission scopes are sufficient for routine audits.

## 13. Distinguishing Authentication Errors from Authorization Errors

| Outcome | Common Meaning | What to Check |
| --- | --- | --- |
| HTTP 401 Unauthorized | Missing token, invalid token, expired token, or malformed token | Auth header scheme, secret, token expiry, host |
| HTTP 403 Forbidden | Valid credential, but lacks permission on resource/action | Bucket/database scope, action, role, system endpoint |
| HTTP 404 Not Found | Wrong URL/resource or API unavailable in version/edition | Endpoint, server version, database/bucket name |
| Write succeeds but query is denied | Token has write only or lacks read | Token permissions and queried database |
| Query succeeds but write is denied | Token has read only or lacks write | Write scope, target database/bucket |
| Explorer/CLI works but Telegraf fails | Workload uses a different token/endpoint | Secret injection, output plugin, compatibility endpoint |

Do not fix HTTP 403 by immediately granting an admin token. Identify the missing resource and action, then grant the exact minimum permission needed.

## 14. Lab: Verifying Authentication, Authorization, and Isolation

Perform the lab using test databases/buckets—never production tokens or real customer data.

### Step 1 — Create Two Data Scopes

Create two buckets (2.x) or two databases (3.x Enterprise) named `factory_a` and `factory_b`. Write samples with `site`/`device` tags to each. Do not use a `tenant_id` tag as an authorization mechanism.

### Step 2 — Create a Dedicated Write Principal

Create a Telegraf principal/token with WRITE only on `factory_a`. Write data successfully to A, attempt to write to B, and verify it is rejected when the platform supports resource scoping.

### Step 3 — Create a Dedicated Read Principal

Create a dashboard principal with READ only on `factory_a`. Query A successfully; verify querying B is rejected. For InfluxDB 2.x, use a bucket-scoped read token. For InfluxDB 3 Enterprise, use a database resource token.

### Step 4 — Compare with InfluxDB 1.x

Enable `auth-enabled`, create a non-admin user, and grant `GRANT READ` or `GRANT WRITE` on database A. Use the same user to access database B and observe permissions. Verify that secondary protocol listeners are not assumed to have HTTP authentication.

### Step 5 — Verify Core Limitations

In a Core lab, confirm that authentication requires a token and that an admin token has full permissions. Check edition documentation to verify resource tokens are unsupported; do not simulate Enterprise database tokens using an admin token and conclude you have database isolation.

### Step 6 — Verify Enterprise RBAC

If Enterprise 3.12+ is available, enable multi-user authentication in the lab environment. Create `Admin`, `Member`, and `Auditor` users. Test query/write/manage-user/manage-token actions per role; note that `Auditor` does not read time-series data. Test granting permission to create resource tokens and examine the scope of tokens that can be created.

### Step 7 — Verify TLS

Connect over HTTPS with a valid certificate. Test requests with no token, an invalid token, and a valid token; record status codes. Do not use insecure mode in production configurations.

### Step 8 — Verify Rotation

Create a replacement token, update lab Telegraf, verify writes succeed, then revoke the old token. Confirm the old agent can no longer write.

### Step 9 — Report

Record the server version/edition, auth mode, principals, token types, resource scopes, read/write results per database/bucket, status codes, TLS setup, and credential revocation method.

## 15. Security Design Checklist

- [ ] Identified the InfluxDB version/edition and corresponding authn/authz model.
- [ ] Authentication is enabled; `--without-auth` is not used and 1.x endpoints are not exposed unauthenticated.
- [ ] Admin/operator tokens reside only in a secret store and are issued only to administrators.
- [ ] Telegraf, dashboards, services, and human users have distinct principals/credentials.
- [ ] Tokens only have read or write on the exact required bucket/database.
- [ ] Understood that InfluxDB 3 Core does not support resource tokens.
- [ ] For Enterprise, evaluated user authentication/RBAC and token-creation scope limitations.
- [ ] Tags, measurements, query filters, and dashboard variables are not treated as access control.
- [ ] Chose the appropriate tenant boundary: separate bucket, database, instance, or deployment.
- [ ] TLS is enabled and certificates are verified.
- [ ] Firewalls/bind addresses/network policies restrict endpoints and ingest protocols.
- [ ] Data files, backups, configs, tokens, and private keys are protected at the host/storage layer.
- [ ] Tokens have an owner, description, scope, expiry/rotation schedule, and revocation procedure.
- [ ] Audits do not contain raw tokens or secrets.
- [ ] Tested 401, 403, read-only, write-only, and cross-tenant access scenarios.
- [ ] Verified whether Telegraf protocol/plugin endpoints have separate authentication.

## 16. Official Documentation for Verification

1. [InfluxDB 1 OSS — Authentication and authorization](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/): enabling HTTP auth, user types, per-database READ/WRITE permissions, and service endpoint limits.
2. [InfluxDB OSS 2.x — Create API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/create-token/): creating tokens, selecting bucket read/write, All Access permissions, and token hashing.
3. [InfluxDB OSS 2.x — Manage security and authorization](https://docs.influxdata.com/influxdb/v2/security/): TLS, security features, and token management.
4. [InfluxDB 3 Core — Authentication and authorization](https://docs.influxdata.com/influxdb3/core/reference/internals/authentication/): ABAC, subject, resource, action, and permissions.
5. [InfluxDB 3 Core — Manage tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/): token authentication and API compatibility.
6. [InfluxDB 3 Core — Manage admin tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/): operator token and named admin tokens.
7. [InfluxDB 3 Core — Security setup](https://docs.influxdata.com/influxdb3/core/get-started/setup/): bootstrap token and avoiding exposing endpoints before creating an admin token.
8. [InfluxDB 3 Enterprise — Manage users and authentication](https://docs.influxdata.com/influxdb3/enterprise/admin/security/manage-users/): Basic/OAuth login, JWT, and user authentication.
9. [InfluxDB 3 Enterprise — RBAC](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/rbac/): Admin, Auditor, Member, custom roles, and token scope limitations.
10. [InfluxDB 3 Enterprise — Manage resource tokens](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/): database/system tokens and permission scopes.
11. [InfluxDB 3 Enterprise — Create a resource token](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/create/): `RESOURCE_TYPE:RESOURCE_NAMES:ACTIONS` syntax, expiry, and read/write tokens.
12. [InfluxDB 3 Enterprise — Security](https://docs.influxdata.com/influxdb3/enterprise/admin/security/): authentication, authorization, and host hardening.
13. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): TLS, `without-auth`, `disable-authz`, and token recovery endpoint.
14. [InfluxDB 3 Core — Security hardening](https://docs.influxdata.com/influxdb3/core/admin/security/): systemd sandbox, unprivileged user, filesystem, and network filtering.

**Key takeaway:** Authentication answers "who is calling"; authorization answers "what can they do on which resource"; data isolation answers "where is the tenant boundary and how strong is it". InfluxDB 1.x grants READ/WRITE per database; 2.x issues tokens per bucket within an organization; 3 Core requires tokens but only has admin tokens without resource tokens; 3 Enterprise adds database/system resource tokens and user RBAC when multi-user authentication is enabled. Tag filters are not a security boundary. Always combine least privilege, TLS, network isolation, secret lifecycle management, and the right data boundary.
