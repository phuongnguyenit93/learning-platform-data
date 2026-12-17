# Admin Tokens, Resource Tokens, and Version-Based Permission Models in InfluxDB 3

> **Chapter: Security.** This lesson belongs to the DATABASE_ENGINE_TIME_SERIES_INFLUXDB module, helping learners organize and query time-series data for metrics, sensors, and events. This lesson focuses on authentication and authorization in InfluxDB 3: system-wide admin tokens, resource tokens scoped to a database or system endpoint, and RBAC for signed-in users in InfluxDB 3 Enterprise. The focus is on distinguishing Core and Enterprise capabilities by version, granting appropriate permissions per workload, protecting tokens, rotating, and revoking without disrupting ingest.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish authentication and authorization.
2. Explain the ABAC model and how InfluxDB 3 evaluates tokens, actions, and resources.
3. Distinguish operator tokens, named admin tokens, and resource tokens.
4. Clearly explain why InfluxDB 3 Core supports only admin tokens, while resource tokens are an Enterprise feature.
5. Create time-limited named admin tokens for administrative tasks.
6. Create read-only or write-only database tokens for a specific database.
7. Create read-only system tokens for the health, metrics, or ping endpoints.
8. Use the CLI and HTTP API v3 to issue, list, rotate, and revoke tokens.
9. Distinguish API tokens from user accounts and the Admin, Auditor, and Member roles.
10. Explain the RBAC preview milestone in Enterprise 3.10 and GA in Enterprise 3.12.
11. Identify the limitation where a resource token's permissions can be broader than the token creator's role.
12. Establish least-privilege, secret-management, and permission-testing workflows in production.

## 2. Authentication and Authorization in InfluxDB 3

**Authentication** answers the question "which credential did the request come from?". **Authorization** answers "which actions is that credential allowed to perform on which resource?".

In InfluxDB 3, tokens are the standard subject used for API and CLI access. The server verifies the token, then checks the token's permissions against the resource the request is accessing. A token can authenticate validly yet still be denied for lacking the appropriate permission.

Examples:

- A valid token has only **read** on database **telemetry**; requests writing data to that database must be rejected.
- A token has permissions only on database **metrics**; queries to database **billing** are not allowed.
- A token with permission to read database data does not implicitly gain permission to read the **/metrics** or **/health** endpoints.
- An admin token has system-wide permissions, so if leaked its blast radius is very large.

### 2.1. The ABAC Model

InfluxDB 3 describes authorization using an Attribute-Based Access Control (ABAC) model. Main components:

| Component | Meaning in InfluxDB 3 |
|---|---|
| Subject | Authenticated token or user identity |
| Resource | Database or system information endpoint |
| Action | Operations such as read, write, create, describe, delete |
| Permission | Set of actions granted on a specific resource |
| Context | Additional context that the authorization mechanism can evaluate |
| Authorization decision | Decision to allow or deny a request |

For API tokens, the server compares the permissions in the token against the request's resource and action. For signed-in users in Enterprise, RBAC adds roles to govern user session permissions.

Do not confuse ABAC token authorization with RBAC user authorization. They are related, but have different targets and lifecycles.

### 2.2. Three Credential Layers to Distinguish

| Credential | Used For | Permission Scope |
|---|---|---|
| Operator/admin token | Server administration, CLI, API | System-wide |
| Resource token | Applications, Telegraf, dashboards, monitoring | Only granted resources and actions; Enterprise |
| User session/JWT | Users signing in via password or SSO; Enterprise | Based on roles assigned to the user |

A metrics-ingestion application typically needs a write resource token on the target database. Operators can sign in with individual accounts carrying an appropriate role. Admin tokens should be reserved for necessary administrative tasks.

## 3. Differences by Edition and Version

This is the most critical boundary when designing security for InfluxDB 3.

| Edition / Version | Admin Token | Resource Token | User Authentication and RBAC |
|---|---|---|---|
| InfluxDB 3 Core | Yes | Not supported | No Enterprise multi-user login model |
| InfluxDB 3 Enterprise 3.0+ | Yes | Database and system resource tokens | User auth/RBAC not present in early releases |
| Enterprise 3.10 | Yes | Yes | Multi-user auth and RBAC in preview, disabled by default |
| Enterprise 3.12+ | Yes | Yes | User authentication and RBAC GA, still opt-in |

Key points to remember:

- **Core:** supports admin tokens. Admin tokens have full permissions; Core does not support per-database/system resource tokens.
- **Enterprise:** supports admin tokens and resource tokens with fine-grained permissions.
- **Enterprise 3.10:** user authentication and RBAC were introduced as preview.
- **Enterprise 3.12:** user authentication and RBAC became GA. The feature remains disabled by default unless configured.
- Existing API token workflows do not automatically become user sessions and are not replaced by RBAC when user authentication is enabled.

Enterprise is a superset of Core; Core updates are rolled into Enterprise. However, resource tokens and user RBAC are capabilities that must be checked against the exact edition/version—do not infer them solely from the generic name "InfluxDB 3".

### 3.1. Differences from InfluxDB 1.x and 2.x

| Generation | Familiar Credential Model | Difference When Moving to 3.x |
|---|---|---|
| InfluxDB 1.x | Username/password and database grants | Do not apply the 1.x user/grant model as-is to infer 3.x resource tokens |
| InfluxDB 2.x | API tokens bound to organization and bucket permissions | v2 tokens are not identical to Enterprise 3's `db:...` permission syntax |
| InfluxDB 3 Core | Admin tokens | No database-scoped resource tokens |
| InfluxDB 3 Enterprise | Admin and resource tokens; optional user RBAC | Permissions bind to database/system resources and actions |

InfluxDB 3 provides v1/v2 compatibility endpoints, so certain legacy client credential methods still work. That does not mean the internal permission model has reverted to InfluxDB 1.x or 2.x.

## 4. Operator Tokens and Named Admin Tokens

Admin tokens grant system-wide permissions. InfluxDB 3 has two forms of admin tokens.

### 4.1. Operator Token `_admin`

The operator token is the first admin token created on an instance.

Characteristics:

- Default name is **_admin**.
- Full administrative permissions across the server and resources.
- Does not expire.
- Cannot be edited or deleted through regular token management commands.
- Can be regenerated via a supported procedure; the old token is invalidated.
- Should not be used directly in applications, Telegraf, or dashboards.

The operator token is the root initialization and administration credential. Keep it in a secret manager with tightly restricted access. Do not place this token in application config files or routine CI jobs.

### 4.2. Named Admin Tokens

Named admin tokens are created by administrators to identify specific administrative tasks or groups.

Characteristics:

- Full permissions like any admin token.
- Has a distinct name for easy inventorying.
- Can have an expiration set.
- Can be created, edited, and deleted.
- Cannot modify or delete the `_admin` operator token.

A named admin token still has system-wide permissions. Naming it "dashboard-readonly" does not make the token read-only. To restrict by database/action, you need resource tokens on Enterprise.

Example of creating a named admin token with a 30-day expiration:

```bash
influxdb3 create token --admin \
  --token OPERATOR_TOKEN \
  --name "temporary-maintenance-admin" \
  --expiry 30d
```

Replace `OPERATOR_TOKEN` with the actual secret in the runtime environment. Do not write real tokens in documentation, committed scripts, or CI logs.

### 4.3. Creating the Operator Token for the First Time

On a new instance, create the first admin token via the CLI:

```bash
influxdb3 create token --admin
```

The returned token is the secret used to authenticate subsequent CLI and API commands. Save it immediately in a secret manager. Without an admin token, provisioning credentials for applications and operating the server will be impacted.

### 4.4. Tokens Are Displayed Only Upon Creation

InfluxDB returns the raw token string when creating a token. The server stores metadata/hashes for authentication and does not re-display the raw secret in list views.

Therefore:

1. Create the token.
2. Copy the token immediately when the result is returned.
3. Store it in a secret manager.
4. Associate the token name with its workload and owner.
5. Verify the application can use the token.
6. If the secret is lost, revoke the old token and create a new one; do not attempt to read the secret back from the database.

## 5. Resource Tokens in InfluxDB 3 Enterprise

Resource tokens are created by administrative users with permissions scoped to specific resources. This feature is available only in InfluxDB 3 Enterprise.

There are two main groups of resource tokens:

| Type | Resource Type | Purpose |
|---|---|---|
| Database token | `db` | Read, write, or perform granted actions on databases |
| System token | `system` | Read system information from permitted endpoints |

One token can hold multiple permissions. Each permission specifies the resource type, resource names, and list of actions.

### 5.1. Permission Syntax

CLI syntax:

```text
RESOURCE_TYPE:RESOURCE_NAMES:ACTIONS
```

Where:

- `RESOURCE_TYPE`: resource type, such as `db` or `system`.
- `RESOURCE_NAMES`: one or more resource names, comma-separated; asterisk is a wildcard.
- `ACTIONS`: granted actions, comma-separated.

Examples:

| Permission | Meaning |
|---|---|
| `db:telemetry:read` | Read the `telemetry` database |
| `db:telemetry:write` | Write to the `telemetry` database |
| `db:telemetry:read,write` | Read and write the `telemetry` database |
| `db:metrics,events:read` | Read both the `metrics` and `events` databases |
| `db:*:read` | Read all databases |
| `system:health:read` | Read the system health endpoint |
| `system:metrics:read` | Read the system metrics endpoint |
| `system:ping:read` | Read the system ping endpoint |

Documented database actions include `read`, `write`, `create`, `describe`, and `delete`. Grant only the actions required by the workload. System tokens are read-only.

### 5.2. Database Tokens

Database tokens attach permissions to one or more databases. For example, a Telegraf service that only needs to write to `telemetry`:

```bash
influxdb3 create token \
  --permission "db:telemetry:write" \
  --name "telegraf-telemetry-writer" \
  --expiry 90d
```

A dashboard that only needs to read data:

```bash
influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "grafana-telemetry-reader" \
  --expiry 90d
```

An application that both queries and ingests:

```bash
influxdb3 create token \
  --permission "db:telemetry:read,write" \
  --name "telemetry-service-rw" \
  --expiry 30d
```

If an application needs to write to `telemetry` and only read `reference_data`, grant two separate permissions on the same token:

```bash
influxdb3 create token \
  --permission "db:telemetry:write" \
  --permission "db:reference_data:read" \
  --name "ingestion-with-reference-lookup" \
  --expiry 30d
```

Separating permissions per database reduces impact if one workload's credential is compromised. Do not use `db:*:read,write` for an agent that only needs to write to a single database.

### 5.3. System Tokens

System tokens are used by monitoring services that need to read system information. Documented resource names include:

| System Resource | Endpoint | Data |
|---|---|---|
| `health` | `/health` | Server health status |
| `metrics` | `/metrics` | Metrics for monitoring |
| `ping` | `/ping` | Server responsiveness check |

Example of creating a metrics-read-only token:

```bash
influxdb3 create token \
  --permission "system:metrics:read" \
  --name "prometheus-metrics-scraper" \
  --expiry 30d
```

Example of creating a health-read-only token:

```bash
influxdb3 create token \
  --permission "system:health:read" \
  --name "load-balancer-health-probe" \
  --expiry 30d
```

Do not use a database token to call `/health` or `/ping`. A token with only `db:telemetry:read` can receive HTTP 403 at system endpoints. If a health probe mistakenly uses a database token, the probe may report the server unavailable even though database queries still work.

## 6. Creating Resource Tokens via the HTTP API

Enterprise provides the endpoint:

```text
POST /api/v3/enterprise/configure/token
```

Example of creating a read-only database token:

```bash
curl --request POST \
  "https://influx.example.internal:8181/api/v3/enterprise/configure/token" \
  --header "Authorization: Bearer ADMIN_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data '{
    "token_name": "grafana-telemetry-reader",
    "permissions": [
      {
        "resource_type": "db",
        "resource_names": ["telemetry"],
        "actions": ["read"]
      }
    ],
    "expiry_secs": 7776000
  }'
```

In the example:

- `token_name` is a unique name for administration.
- `resource_type` is `db`.
- `resource_names` specifies the database.
- `actions` contains only `read`.
- `expiry_secs` is the duration in seconds; 7,776,000 seconds equals 90 days.

Example request body to create a system token reading metrics:

```json
{
  "token_name": "prometheus-metrics-scraper",
  "permissions": [
    {
      "resource_type": "system",
      "resource_names": ["metrics"],
      "actions": ["read"]
    }
  ],
  "expiry_secs": 2592000
}
```

This request body is sent to the same `/api/v3/enterprise/configure/token` endpoint, with an admin token as the `Authorization: Bearer` header.

Do not send requests containing tokens over unencrypted HTTP across untrusted networks. Use HTTPS and verify TLS certificates. In documentation or examples, keep placeholders like `ADMIN_TOKEN`; do not substitute real secrets.

## 7. CLI and HTTP API Authentication

### 7.1. Using Tokens with the CLI

Tokens can be passed directly with `--token`:

```bash
influxdb3 query \
  --token AUTH_TOKEN \
  --database telemetry \
  "SELECT * FROM temperature LIMIT 10"
```

Or configured via an environment variable:

```bash
export INFLUXDB3_AUTH_TOKEN="AUTH_TOKEN"

influxdb3 query \
  --database telemetry \
  "SELECT * FROM temperature LIMIT 10"
```

`INFLUXDB3_AUTH_TOKEN` lets the CLI supply the token automatically to subsequent commands. In production, inject the value from a secret manager or orchestrator secret store. Do not put real tokens in shell history, committed `.env` files, or logs.

### 7.2. Using Tokens with the Native HTTP API v3

Endpoints requiring authentication use the header:

```text
Authorization: Bearer AUTH_TOKEN
```

SQL query example:

```bash
curl -G \
  "https://influx.example.internal:8181/api/v3/query_sql" \
  --header "Authorization: Bearer AUTH_TOKEN" \
  --header "Accept: application/json" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "q=SELECT * FROM temperature LIMIT 10"
```

A valid token can still receive 403 if it lacks permission for the database or action. Do not handle all 401/403 errors by retrying indefinitely; retries cannot supply missing permissions.

### 7.3. InfluxDB v1 and v2 Compatibility Endpoints

InfluxDB 3 supports several compatibility endpoints so legacy clients continue operating. Authentication schemes can differ from the native v3 API:

| API | Common Scheme |
|---|---|
| Native InfluxDB 3 HTTP API | `Authorization: Bearer` |
| InfluxDB v2-compatible `/api/v2/write` | `Authorization: Token` |
| InfluxDB v1-compatible `/write` | Basic auth; username is ignored, password holds token |

When using compatibility APIs, consult the documentation for the specific client and endpoint. Do not assume that tokens issued under the Enterprise resource token model automatically have the same scoping semantics as v2 API tokens bound to organizations/buckets.

Avoid passing tokens in the URL query string whenever possible because URLs frequently appear in access logs, proxy logs, browser history, and telemetry.

## 8. User RBAC in InfluxDB 3 Enterprise

Resource tokens fit applications and machines. RBAC fits human users who need to sign in with individual accounts.

InfluxDB 3 Enterprise provides user authentication and RBAC:

- Preview starting in Enterprise 3.10.
- GA starting in Enterprise 3.12.
- Disabled by default; the `--user-auth-type` option defaults to `none`.
- Can enable password authentication (`basic`), OAuth/OIDC (`oauth`), or both.
- Existing `apiv3_` API token workflows remain unchanged when user authentication is enabled.

### 8.1. Enabling User Authentication

Password authentication configuration example:

```bash
influxdb3 serve \
  --user-auth-type basic \
  --jwt-key-id influx-prod-key-01 \
  --jwt-private-key /etc/influxdb3/keys/jwt-private.pem
```

Password authentication requires a JWT signing key ID and private key. Protect the private key as a system-level secret; do not place it in shared directories or repositories.

OAuth/OIDC configuration example:

```bash
influxdb3 serve \
  --user-auth-type oauth \
  --oauth-issuer https://identity.example.com \
  --oauth-audience influxdb-prod \
  --oauth-client-id influxdb-explorer
```

The issuer, audience, and client ID values must match the identity provider configuration. If using both password and OAuth, configure `--user-auth-type basic,oauth`.

### 8.2. Distinguishing `user-auth-type none` from `without-auth`

These two settings are not synonymous:

| Setting | Meaning |
|---|---|
| `--user-auth-type none` | Disables multi-user sign-in; API token authentication still operates |
| `--without-auth` | Disables all authentication |
| `--user-auth-type basic` | Enables username/password sign-in |
| `--user-auth-type oauth` | Enables OAuth/OIDC |
| `--user-auth-type basic,oauth` | Allows both password and OAuth |

Do not use `--without-auth` as a way to "turn off the login screen" in production. This option disables token checks as well, potentially leaving APIs requiring no credentials.

### 8.3. Three Built-In Roles

Enterprise has three built-in roles:

| Role | Main Permissions | Notable Limitations |
|---|---|---|
| Admin | Full permissions; manage users, roles, and tokens | Grant only to required administrators |
| Auditor | List/describe databases; read metadata for tokens, users, and roles | Cannot query or write data |
| Member | Query/write data, create databases; create/read/delete tokens; read users/roles | Cannot delete databases or manage users, roles, and admin tokens |

`Auditor` and `Member` do not have access to system endpoints such as `/health`, `/metrics`, `/ping`, `/ready` and cannot query the `_internal` database. If a workload needs system metrics, use an appropriate system resource token rather than widening user roles.

Role names do not replace checking actual permissions. For instance, `Auditor` does not mean the user can read every row of data; this role focuses on viewing metadata and describing databases.

### 8.4. Custom Roles

Custom role authoring is disabled by default via:

```text
--rbac-authoring-disabled
```

To create or edit custom roles, explicitly enable the corresponding configuration:

```bash
influxdb3 serve \
  --user-auth-type basic \
  --rbac-authoring-disabled=false \
  --jwt-key-id influx-prod-key-01 \
  --jwt-private-key /etc/influxdb3/keys/jwt-private.pem
```

Enable role authoring only when governance, permission review, and audit processes are in place. Built-in roles cannot be edited or deleted.

### 8.5. User RBAC and API Tokens Are Two Separate Paths

Signed-in users obtain a session/JWT to operate according to their role. Applications and automation continue using `apiv3_` API tokens or resource tokens depending on the edition.

Do not share user passwords with Telegraf, Grafana, or service accounts. Creating dedicated tokens per workload lets you revoke one client without forcing a human user to change their password.

## 9. Authorization Limitations You Need to Know

### 9.1. Core Has No Resource Tokens

In InfluxDB 3 Core, admin tokens hold all permissions. Core does not support creating a token that only reads a single database or only writes a single database.

This has direct consequences:

- An application holding a Core admin token can execute any administrative action the token permits.
- You cannot use `--permission "db:telemetry:write"` to create a resource token in Core.
- Core admin tokens should not be distributed to untrusted clients, browser dashboards, or multiple independent services.
- If you need database-scoped tokens, dedicated system tokens, or user RBAC, evaluate InfluxDB 3 Enterprise.

If forced to run Core, keep the token inside a trusted backend, place an API gateway/proxy between clients and InfluxDB, restrict networking, and allow the proxy to perform only controlled operations. A proxy does not turn a Core token into a narrowly scoped token; if the proxy is compromised, the admin secret can still be exposed.

### 9.2. Token Scope Can Exceed Role Scope in Enterprise

Enterprise RBAC documentation highlights an important limitation: a user with permission to create tokens, such as `Admin` or `Member`, can create a database resource token with a broader scope than the user's own role. The server restricts non-admin users from creating tokens with system-resource permissions, but does not guarantee that database token scopes are always bounded by the creator's role.

For example, a `Member` restricted to certain databases could create a token with broader database permissions if their token-creation permission allows it. Therefore:

- Restrict which users are allowed to create tokens.
- Inspect each token's permissions after issuance.
- Monitor `influxdb3 show tokens` and token metadata.
- Require a review process before issuing `db:*` tokens.
- Revoke tokens that are no longer needed.
- Do not assume an RBAC role automatically bounds every resource token a user creates.

### 9.3. Authorization Bug in Older Versions

In Enterprise prior to 3.8.4, an authorization bug allowed a token with database read or write permission to send requests to delete a database. Enterprise 3.8.4 fixed this by evaluating both the HTTP method and request path.

If operating an Enterprise version older than 3.8.4, upgrade to a patched release before relying on database-scoped read/write tokens for workload isolation. Do not treat read/write tokens on affected versions as a reliable security boundary.

### 9.4. JWT Changes When Upgrading to Enterprise 3.12

Enterprise 3.12 requires access JWTs issued to users signing in with username/password to include an `aud` claim matching the cluster's catalog UUID. Access tokens issued before the upgrade may be rejected after upgrading.

After upgrading:

- Refresh tokens to obtain a new valid access token, or sign in again.
- If the CLI rejects commands, run `influxdb3 auth login`.
- `apiv3_` API tokens are unaffected by this JWT audience change.

Do not mistake post-upgrade user-session JWT errors for revoked resource tokens or API tokens.

## 10. Inventorying and Revoking Tokens

### 10.1. Listing Tokens

Use the CLI:

```bash
influxdb3 show tokens
```

This command helps inventory token names, types, and metadata. Raw secret strings are not shown again.

You can query metadata in the `_internal` system database via `system.tokens` if the current credential has appropriate permissions. Do not expose hashes or sensitive metadata on public dashboards.

### 10.2. Revoking Named Admin or Resource Tokens

Use the command:

```bash
influxdb3 delete token \
  --token-name "grafana-telemetry-reader" \
  --token ADMIN_TOKEN
```

Deleting a token removes access for all clients using that token. Before revoking, identify the workload, owner, and cutover time to a new credential.

You cannot delete the `_admin` operator token through the normal token deletion procedure. To rotate the operator token, use the regenerate procedure.

### 10.3. Regenerating the Operator Token

Example:

```bash
influxdb3 create token --admin \
  --token OPERATOR_TOKEN \
  --regenerate
```

Regenerating invalidates the old operator token and returns a new one. Before running it:

1. List scripts, automation, and administrators currently using the operator token.
2. Prepare the secret store and an update plan.
3. Regenerate the token.
4. Store the new secret immediately when returned by the CLI/API.
5. Update clients and automation.
6. Verify access with the new token.
7. Confirm the old token no longer works.

Do not regenerate the operator token during active operations without a credential-replacement plan, as every client using the old token will be interrupted.

### 10.4. Recovering a Lost Operator Token

Enterprise has a dedicated recovery procedure using `admin-token-recovery-http-bind`. The recovery endpoint can allow regenerating the token without the old credential. This is an emergency mechanism, not a permanent management endpoint.

Enable recovery only when needed, restrict the bind address to loopback or a trusted management network, perform the regeneration, and let the server automatically stop the recovery endpoint. Do not expose the recovery port to the Internet or user networks.

## 11. Safe Zero-Downtime Rotation Process for Applications

For resource tokens that can be created in parallel, use an overlap process:

1. Identify the old token, owner, database, and current actions.
2. Create a new token with the same or narrower required permissions.
3. Store the new token in the secret manager.
4. Update a canary/single application instance.
5. Confirm queries/writes work with the new token.
6. Update remaining instances.
7. Monitor 401/403 errors and traffic using the old token.
8. Revoke the old token once no clients remain on it.
9. Record creation date, expiry, owner, and rotation reason.

For compromised tokens, shorten the overlap: revoke as soon as possible once a replacement credential is deployed and verified. If the compromised credential is an operator token, assess potential access across all resources and execute incident response accordingly.

## 12. Designing Permissions by Real-World Workload

A time-series system typically has multiple client types. Do not issue one shared token for all of them.

| Workload | Recommended Starting Permission | Token Type |
|---|---|---|
| Telegraf writing metrics to `telegraf` | `db:telegraf:write` | Database resource token |
| Grafana reading metrics | `db:metrics:read` | Database resource token |
| Aggregation job reading `raw`, writing `rollup` | `db:raw:read` and `db:rollup:write` | One token with multiple permissions or split tokens by responsibility |
| Prometheus scraping server metrics | `system:metrics:read` | System resource token |
| Load balancer health probe | `system:health:read` | System resource token |
| Database administrator | Role or admin token depending on process | User RBAC or named admin |
| Automation modifying tokens and server settings | Admin token | Named admin with expiry if needed |

If a service needs read and write permissions on two databases, grant those exact two resources/actions. Do not grant `db:*:read,write` just to avoid configuration errors.

### 12.1. Separating Read and Write Tokens

Some architectures separate read and write tokens even within the same service:

- Writer token has only `write`.
- Reader token has only `read`.
- Health scraper uses a system token.
- Admin credentials live in a separate administrative pipeline.

Splitting tokens makes logs and audits clearly identify which workload performed an operation. If only a service's write token is leaked, an attacker does not automatically gain read access to the entire database when the token lacks `read`.

### 12.2. `describe` and `create` Permissions

There are more actions than `read`/`write`. Some administrative or automation tasks require `describe`, `create`, or `delete`. Grant these actions only when the application genuinely requires them:

- `describe`: read resource descriptions or list tasks requiring metadata.
- `create`: create resources according to supported permissions.
- `delete`: delete resources; review carefully as it can cause loss of access or data.

Do not add `delete` to a Telegraf or dashboard token simply to use one token for all activities.

## 13. Protecting Tokens in Applications and Infrastructure

### 13.1. Storing Secrets

- Use a secret manager, Kubernetes Secrets with encryption at rest, or the platform's secret mechanism.
- Restrict which humans and workloads can read secrets.
- Do not commit tokens to Git, Docker images, or public configuration files.
- Do not log the `Authorization` header.
- Do not print tokens in exceptions, telemetry, or debug commands.
- Do not place tokens in URL query strings when the `Authorization` header can be used.
- Do not reuse the same token across production, staging, and development.

### 13.2. Protecting Transit

- Use HTTPS/TLS between clients and InfluxDB.
- Verify certificates; do not use options that disable TLS verification in production.
- Restrict HTTP API ports with firewalls/security groups.
- Do not expose administrative APIs to the Internet without appropriate protection layers.
- Use private networks or a service mesh for internal traffic when possible.
- Reverse proxies must preserve the `Authorization` header and must not write this header to access logs.

### 13.3. Protecting Token Files and Operator Keys

If using a preconfigured/offline admin token file:

- Place the file outside the web root and shared directories.
- Restrict read permissions to the required service account.
- Do not embed the file in image layers or public artifacts.
- Back up secrets under a separate policy, encrypted and access-controlled.
- Remove temporary copies after bootstrapping if no longer needed.
- Check file permissions and startup logs to ensure the server loaded the token properly.

### 13.4. Do Not Disable Authentication in Production

InfluxDB 3 enables token authentication by default. The `without-auth` option disables authentication; the server then stops requiring tokens for protected APIs.

Do not use `without-auth` to work around 401/403 errors or for testing convenience. Fix the token, permissions, or client configuration. If an unauthenticated test environment is needed, isolate the network and never use production data or credentials.

## 14. Diagnosing Authentication and Authorization Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| HTTP 401 | Missing token, wrong token, expired token, or revoked token | Check header, secret store, expiry, and token metadata |
| HTTP 403 | Valid token, but lacks matching action/resource | Check `db`, `system`, action permissions, and database name |
| Querying database A succeeds, B fails | Token only has scope for A | Check `resource_names` |
| Write succeeds, query denied | Token has only `write` | Grant `read` separately if business logic requires it |
| `/health` returns 403 | Used a database token instead of a system token | Grant `system:health:read` |
| `/metrics` returns 403 | Token lacks system metrics permission | Use `system:metrics:read` |
| Core rejects `--permission` | Core does not support resource tokens | Use an admin token or evaluate Enterprise |
| User login not working | `user-auth-type` is `none` or missing JWT/OAuth config | Check `serve` options and identity provider |
| Old user JWT rejected after 3.12 upgrade | `aud` claim does not match catalog UUID | Refresh token or sign in again |
| Member creates overly broad token | Token scope is not always bounded by role scope | Audit token metadata and restrict token-creation permission |
| Read/write token can delete database on older Enterprise | Authorization bug prior to 3.8.4 | Upgrade to a patched release |

When debugging, first identify whether the credential is an admin token, resource token, or user JWT. Do not swap in an admin token in production just to "see if it works"; that hides permission bugs and increases risk.

## 15. End-to-End Practice: Telegraf Writes, Grafana Reads

Goal: Telegraf writes metrics to the `telemetry` database; Grafana only reads that database.

### Step 1 — Check Edition and Version

Confirm the server is InfluxDB 3 Enterprise with resource tokens. If it is Core, database-scoped tokens cannot be created.

Verify the Enterprise version includes the 3.8.4+ authorization fix. For modern deployments, run a supported branch with the organization's latest security updates.

### Step 2 — Create the Writer Token

```bash
influxdb3 create token \
  --permission "db:telemetry:write" \
  --name "telegraf-telemetry-writer" \
  --expiry 90d
```

Save the returned token in the secret store. Telegraf uses this token to write to the `telemetry` database.

### Step 3 — Create the Reader Token

```bash
influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "grafana-telemetry-reader" \
  --expiry 90d
```

Store a separate token for Grafana. Do not reuse the writer token.

### Step 4 — Verify Permissions

Use the writer token to test writing a point to `telemetry`. Then test querying with the same token. Because the token has only `write`, the query must be rejected.

Use the reader token to query data. Then test writing a point with the reader token; the write operation must be rejected.

### Step 5 — Configure Telegraf and Grafana

- Inject the writer token into Telegraf via the secret store.
- Inject the reader token into the Grafana data source.
- Ensure tokens do not appear in dashboard JSON or logs.
- Use TLS and restrict network paths between clients and InfluxDB.

### Step 6 — Test Rotation

Create a new token for each workload, update a canary, verify writes/queries, then revoke the old tokens. Check logs and metrics to confirm no clients are still using old credentials.

## 16. System Token Practice for Monitoring

A Prometheus scraper needs to read `/metrics` without reading business database data.

Create a system token:

```bash
influxdb3 create token \
  --permission "system:metrics:read" \
  --name "prometheus-influxdb-metrics" \
  --expiry 30d
```

A health probe needs a different token:

```bash
influxdb3 create token \
  --permission "system:health:read" \
  --name "influxdb-health-probe" \
  --expiry 30d
```

Verify:

- The metrics token can read `/metrics`.
- The health token can read `/health`.
- The metrics token cannot query databases without `db` permissions.
- A database read token cannot be used in place of a system token.
- An expired or revoked token causes the probe to report an authentication error rather than silently succeeding.

## 17. Practice Exercises with Solutions

### Exercise 1 — Does Core Create Database Resource Tokens?

**Answer:** No. InfluxDB 3 Core supports only admin tokens; database/system resource tokens are an Enterprise feature.

### Exercise 2 — How Does an Operator Token Differ from a Named Admin Token?

**Answer:** The `_admin` operator token is the first admin token, does not expire, and cannot be deleted/edited via normal procedures; named admin tokens are created by administrators, have a name, and can have an expiration set, be edited, or be deleted. Both have full permissions.

### Exercise 3 — Telegraf Needs Only to Write Telemetry

Which permission is appropriate?

**Answer:** `db:telemetry:write`. Do not grant `read` or wildcards if the agent only writes.

### Exercise 4 — Grafana Only Reads Metrics

**Answer:** Use a database resource token `db:metrics:read` on Enterprise.

### Exercise 5 — Database Read Token Calling `/health` Gets 403

Why?

**Answer:** Database tokens do not have system resource permissions. Issue a system token `system:health:read` for the health probe.

### Exercise 6 — Can a System Token Write Data?

**Answer:** No. System resource tokens support only the `read` action.

### Exercise 7 — Does `user-auth-type none` Disable API Tokens?

**Answer:** No. It disables multi-user sign-in; API token authentication remains a separate workflow. `without-auth` is what disables all authentication.

### Exercise 8 — How Do Enterprise 3.10 and 3.12 Differ?

**Answer:** User authentication/RBAC was preview in 3.10 and GA starting in 3.12. The feature remains opt-in, defaulting to `user-auth-type none`.

### Exercise 9 — Member Creating a Token Broader Than Their Role

Can this happen?

**Answer:** Yes. Enterprise documentation notes that token scope can exceed role scope at the database level. You must inspect token permissions and restrict who can create tokens.

### Exercise 10 — Compromised Token

Basic handling procedure?

**Answer:** Identify the workload and scope, create a narrowly scoped replacement credential, update clients, verify, revoke the compromised token, inspect logs, and document the incident. If an operator token was exposed, assess the entire system and rotate via the emergency administrative procedure.

## 18. Production Security Checklist

- [ ] Correctly identified InfluxDB 3 Core vs. Enterprise.
- [ ] Verified the Enterprise version has the 3.8.4+ authorization fix.
- [ ] Did not assume Core has database-scoped resource tokens.
- [ ] Operator token `_admin` is reserved for bootstrapping and administration.
- [ ] Named admin tokens have clear names, owners, and expirations.
- [ ] Each application has its own resource token on Enterprise.
- [ ] Writers have only `write`; readers have only `read` if business logic permits.
- [ ] System monitoring uses dedicated system tokens.
- [ ] Database tokens are not reused for `/health`, `/metrics`, or `/ping`.
- [ ] Wildcards are not granted when a workload needs only one database.
- [ ] Understood the `read`, `write`, `create`, `describe`, and `delete` permission actions.
- [ ] Tokens are stored in a secret manager, not committed or logged.
- [ ] HTTPS/TLS is used and network access to the HTTP API is restricted.
- [ ] `without-auth` is not used in production.
- [ ] User RBAC is enabled on Enterprise only when user/role processes exist.
- [ ] Understood that `user-auth-type none` differs from `without-auth`.
- [ ] Custom role authoring is enabled only with a review process.
- [ ] Checked role scope vs. token scope limitations.
- [ ] Checked JWT audience requirements when upgrading Enterprise to 3.12.
- [ ] Maintain a token inventory with name, owner, scope, creation date, and expiry.
- [ ] Have a rotation schedule and revocation procedure.
- [ ] Tested that valid tokens lacking permissions are denied.
- [ ] Tested expired and revoked tokens.
- [ ] Have a contingency plan if the operator token is compromised or lost.

## 19. Version Scope and Compatibility Notes

| Milestone | Security Change to Remember |
|---|---|
| InfluxDB 3.0 Core | Admin tokens are Core's primary token model |
| InfluxDB 3.0 Enterprise | Supports database-level and system-level resource permissions |
| InfluxDB 3.1 Core | Named admin tokens with expiration; supports regenerating the operator token and token improvements |
| Enterprise 3.8.4 | Fixed authorization bug allowing read/write tokens to delete databases |
| Enterprise 3.10 | User authentication and multi-user RBAC in preview, disabled by default |
| Enterprise 3.12 | User authentication and RBAC GA; still opt-in; password JWT requires `aud` claim matching catalog UUID |
| Core 3.x | Does not support resource tokens; admin tokens have full permissions |

Endpoints, token options, and role behavior can change across releases. Before deploying, consult documentation for the exact edition and version, check release notes, and run negative authorization tests.

## 20. Conclusion

InfluxDB 3 security depends on edition and version. Core uses admin tokens with full permissions and therefore does not provide database-scoped boundaries via resource tokens. Enterprise adds database/system resource tokens to grant permissions by resource and action; this is the appropriate choice for Telegraf, Grafana, aggregation jobs, and monitoring services.

Enterprise also offers user authentication and RBAC for individual logins: preview since 3.10, GA since 3.12, and disabled by default. RBAC roles do not replace resource tokens for machines, and token scope can exceed role scope in certain cases. Therefore, verify your edition, keep the operator token restricted to administration, issue tokens by least privilege, protect secrets, plan rotations/revocations, and test both allowed and disallowed requests.

## Official InfluxData References

1. InfluxDB 3 Core — Authentication and authorization, ABAC model and admin token permissions: https://docs.influxdata.com/influxdb3/core/reference/internals/authentication/
2. InfluxDB 3 Core — Manage admin tokens, operator token, named admin tokens, and regeneration: https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/
3. InfluxDB 3 Core — Create an admin token, secret returned only upon creation and named admin expiry: https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/create/
4. InfluxDB 3 Enterprise — Authentication and authorization, ABAC and resource tokens: https://docs.influxdata.com/influxdb3/enterprise/reference/internals/authentication/
5. InfluxDB 3 Enterprise — Manage resource tokens, database tokens, and system tokens: https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/
6. InfluxDB 3 Enterprise — Create a resource token, permission syntax, actions, and system endpoints: https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/create/
7. InfluxDB 3 Enterprise — Manage admin tokens, operator and named admin tokens: https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/admin/
8. InfluxDB 3 Enterprise — Role-based access control, Admin/Auditor/Member, and token-scope limitation: https://docs.influxdata.com/influxdb3/enterprise/reference/internals/rbac/
9. InfluxDB 3 Enterprise — Manage users and authentication, password/OAuth and user roles: https://docs.influxdata.com/influxdb3/enterprise/admin/security/manage-users/
10. InfluxDB 3 Enterprise — Release notes, Enterprise 3.10 preview and 3.12 GA RBAC: https://docs.influxdata.com/influxdb3/enterprise/release-notes/
11. InfluxDB 3 Enterprise — Delete token CLI: https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/delete/token/
12. InfluxDB 3 Enterprise — Auth token API, create and delete token endpoints: https://docs.influxdata.com/influxdb3/enterprise/api/auth-token/
13. InfluxDB 3 Explorer — Manage tokens, token visibility and deletion: https://docs.influxdata.com/influxdb3/explorer/manage-tokens/
