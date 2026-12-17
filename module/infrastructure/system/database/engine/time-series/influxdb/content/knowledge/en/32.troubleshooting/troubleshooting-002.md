# Errors 401, 403, Wrong Token Scope, and Missing Resources

> **Chapter:** Troubleshooting  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Diagnosing InfluxDB authentication and authorization errors; distinguishing invalid credentials, insufficient permissions, wrong token scope, missing resources, and routing errors. Examples cover InfluxDB 1.x, OSS 2.x, 3 Core, and 3 Enterprise.

## 1. Four Concepts to Separate

When a client receives HTTP 401, 403, or 404, do not start by creating a new token or granting admin permissions. First determine whether the server is rejecting the identity, rejecting the action, failing to find the resource, or failing to recognize the endpoint.

**Authentication** answers: does the request prove a valid identity? For example, are the username/password or API token correct, still valid, and sent using the right scheme?

**Authorization** answers: is the authenticated identity allowed to perform this action? A token might be able to read data but not write; a user might query database A but not access database B.

**Token scope** restricts a token to specific resources and actions. Scope typically includes organization, bucket/database, read/write permissions, or access to system endpoints.

**Resource existence** determines whether the name or ID in the request points to a real resource. For example, an organization, bucket, database, or endpoint may have been deleted, misspelled, or not exist on the instance the client is connecting to.

A request succeeds only when all required conditions are met:

~~~text
Successful request
  = right server and endpoint
  + right authentication mechanism
  + valid credentials
  + sufficient permissions for the action
  + target resource exists
  + valid request for the API/version
~~~

401/403/404 errors are clues to narrow the investigation scope. Not all InfluxDB generations map permission errors to the same HTTP status; you must read the response body and the API documentation for the specific endpoint.

## 2. Distinguish HTTP 401, 403, and 404

| Code | General meaning | Common causes | First checks |
| --- | --- | --- | --- |
| 401 Unauthorized | Request has not been successfully authenticated for the endpoint | Missing header, wrong scheme, wrong/expired/revoked token, wrong username/password | Authorization header, secret used by client, token status |
| 403 Forbidden | Server recognized credentials but does not permit the action | Missing READ/WRITE, token lacks database or system endpoint permission | Permission, resource scope, role |
| 404 Not Found | Requested route or resource does not exist per the API | Wrong path, wrong host/port, nonexistent organization/bucket/database, wrong ID | URL, API version, resource name/ID |

### 2.1. 401 Does Not Always Mean Just a Wrong Token

In InfluxDB 1.x, requests without credentials or with wrong credentials return 401. In OSS 2.x, general response code docs describe 401 as missing or invalid credentials; however, some write endpoints also document 401 when a token lacks permission to write to an organization/bucket. InfluxDB 3 Core's write API can also return 401 when the header is missing/invalid or the token lacks write permission to the database.

Therefore, if a token looks right but still receives 401:
- Verify the header and scheme first.
- Verify the token is still active/valid.
- Check permissions for the exact resource and action.
- Read the `message`, `code`, or `err` fields in the response body.
- Check the specific API documentation rather than inferring from the status code alone.

### 2.2. 403 Is Usually a Permission Error, but Check Where It Originated

In InfluxDB 1.x, an authenticated user lacking database permissions may receive 403. InfluxDB OSS 2.x describes 403 as credentials lacking permission on the resource. InfluxDB 3 Enterprise clearly uses 403 when a database token is used to call system endpoints like `/health` or `/ping`.

However, 403 can also be returned by a reverse proxy, API gateway, WAF, or SSO layer. If the response is gateway HTML rather than InfluxDB JSON, investigate the proxy layer.

### 2.3. 404 Does Not Necessarily Mean the Database Was Deleted

404 can happen due to:
- Wrong organization, bucket, or database name or ID.
- The client sent the request to the wrong instance, environment, or cluster.
- Using an endpoint that does not belong to the running version.
- A reverse proxy failing to forward that path or route.
- Using the wrong HTTP method.
- Endpoint-specific rules: for example, HEAD `/ping` on InfluxDB 3 Core/Enterprise returns 404 whereas GET `/ping` is supported.

Do not confuse a query returning 0 rows with a missing-resource error. A valid query can return an empty result because the time range has no data points; that is not an authentication error.

## 3. Authentication Differences Across InfluxDB Generations

| Product | Common auth method | Authorization model | Diagnostic notes |
| --- | --- | --- | --- |
| InfluxDB OSS/Enterprise 1.x | Basic username/password; query parameters; v2-compatible API has Token scheme | Admin or non-admin users with READ/WRITE/ALL per database | 401 if credentials missing/wrong; 403 if authenticated user lacks permission |
| InfluxDB OSS 2.x | Authorization: Token API_TOKEN | Token tied to organization and resource permissions, typically buckets | 401/403 depending on endpoint; check org, bucket, and read/write |
| InfluxDB 3 Core | Bearer for native API; Token for v1/v2 compatibility API; Basic/query auth for v1 compatibility | Core docs describe operator token and named admin tokens with full admin permissions | Do not assume Enterprise resource token syntax applies |
| InfluxDB 3 Enterprise | Bearer for native API; Token for v1/v2 compatibility API | Admin tokens, database resource tokens, and system resource tokens | Database tokens do not automatically have permission to call /health, /ping, or /metrics |

Do not copy InfluxDB 2.x token examples verbatim to the InfluxDB 3 native API. Nor should you apply Enterprise's `db:...` syntax to Core if the deployment is running Core.

## 4. InfluxDB 1.x: Username, Password, and Per-Database Permissions

### 4.1. Check Whether Authentication Is Enabled

In InfluxDB 1.x, authentication is disabled by default. When disabled, the server accepts requests without checking credentials; sent credentials are ignored. When enabled, every HTTP request requires valid credentials.

Configuration resides in the `[http]` section:

~~~toml
[http]
  enabled = true
  bind-address = ":8086"
  auth-enabled = true
~~~

After enabling authentication, at least one admin user is required. If no admin user exists yet, InfluxDB 1.x follows specific bootstrap rules and does not enforce authentication the same way as when an admin user exists.

If the environment has auth enabled but the client still sends an InfluxDB 2.x style token, the request may not be interpreted properly. Check the API version and how the client sends credentials.

### 4.2. How to Send Credentials

Basic authentication:

~~~bash
curl -i \
  --user "$INFLUX_USER:$INFLUX_PASSWORD" \
  "http://localhost:8086/query?q=SHOW+DATABASES"
~~~

Query-string authentication uses `u` and `p` parameters:

~~~text
/query?u=username&p=password&q=SHOW+DATABASES
~~~

Do not use query-string authentication in production because URLs can be recorded in access logs, proxy logs, browser history, or monitoring systems.

For v2-compatible endpoints in InfluxDB 1.8+, you can use the header:

~~~http
Authorization: Token username:password
~~~

The value after `Token` is the InfluxDB 1.x username and password separated by a colon. This is not an InfluxDB OSS 2.x API token.

### 4.3. Check READ/WRITE Permissions

Non-admin users are granted permissions per database:
- READ: read database data.
- WRITE: write database data.
- ALL: both read and write.

New users do not automatically have permissions on databases. Admins can check:

~~~sql
SHOW GRANTS FOR "telegraf_writer"
~~~

Grant write permission to Telegraf:

~~~sql
GRANT WRITE ON "telemetry" TO "telegraf_writer"
~~~

Grant read permission to a dashboard:

~~~sql
GRANT READ ON "telemetry" TO "dashboard_reader"
~~~

If a user needs both read and write:

~~~sql
GRANT ALL ON "telemetry" TO "service_user"
~~~

Do not grant ALL PRIVILEGES to Telegraf or dashboards just to resolve an error. Telegraf usually only needs WRITE; dashboard apps usually only need READ.

If you get 403, check whether the actual database in the request is `telemetry`. WRITE permission on `telemetry` does not grant permission to write to `telemetry_archive`.

### 4.4. InfluxDB 1.x Checklist

1. Verify the correct host, port, and database.
2. Check `[http].auth-enabled`.
3. Verify the client uses Basic or a compatible mechanism matching the endpoint.
4. Verify username/password have no extra newlines or whitespace when injecting secrets.
5. Use `SHOW GRANTS FOR` to inspect permissions.
6. Verify the database exists with `SHOW DATABASES`.
7. Grant the exact READ or WRITE permission on the needed database.
8. Check Telegraf username and password in the output plugin if using `outputs.influxdb`.

## 5. InfluxDB OSS 2.x: API Tokens and Organization/Bucket Scope

### 5.1. Authentication Header

InfluxDB OSS 2.x uses API tokens in the `Authorization` header with the `Token` scheme:

~~~bash
curl -i \
  --header "Authorization: Token $INFLUX_TOKEN" \
  "http://localhost:8086/api/v2/buckets"
~~~

Do not switch `Token` to `Bearer` out of habit from other OAuth APIs. Use the exact scheme documented for InfluxDB OSS 2.x and its client libraries.

### 5.2. Tokens Have Resource-Based Permissions

OSS 2.x tokens can grant read or write permissions to specific resources within an organization:
- Reading bucket A does not imply reading bucket B.
- Writing to bucket A does not imply writing to bucket B.
- A token belonging to one organization does not automatically grant permissions in another organization.
- All Access tokens have read/write permissions across all resources in an organization.
- Operator tokens have broader administrative scope and should not be used as routine application credentials.

For example, a token with write permission only on the `telemetry` bucket can write there successfully, but will be rejected if the client is reconfigured to target the `archive` bucket.

### 5.3. Inspect and Create Properly Scoped Tokens

Use an operator/admin token to inspect authorizations and resources. Do not use a low-privilege application token to call admin APIs and conclude a bucket does not exist.

Example creating a token with read and write permissions only on a specified bucket:

~~~bash
influx auth create \
  --org "factory-ops" \
  --read-bucket "$TELEMETRY_BUCKET_ID" \
  --write-bucket "$TELEMETRY_BUCKET_ID" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  --description "Telemetry service read-write"
~~~

Replace `TELEMETRY_BUCKET_ID` with the real bucket ID. If the application only writes, omit `--read-bucket`; if it only reads, omit `--write-bucket`.

Authorization permissions cannot be edited directly after a token is created. If the scope is wrong, create a new token with accurate permissions, update the client's secret, verify operation, and then revoke the old token. Tokens also stop working if the user who created them is deleted; consider token ownership in governance workflows.

### 5.4. Check Whether the API Returns 401 or 403

General OSS 2.x response code documentation describes:
- 401: missing or invalid credentials.
- 403: credentials lack permission on the resource.
- 404: requested resource does not exist.

However, documentation for some write endpoints states 401 is also returned when a token lacks permission to write to the organization/bucket. Therefore, for write requests, do not rely on 401 alone to conclude the token is wrong. Read the JSON response body and check bucket permissions.

### 5.5. Verify Organization and Bucket

With appropriate administrative privileges, verify:
- Are the organization name and ID correct?
- Are the bucket name and ID correct?
- Which organization does the bucket belong to?
- In which organization was the token created?
- Does the request send the right org/orgID and bucket/bucket ID?
- Was the bucket deleted or renamed in the client configuration?

The 2.x API can return 404 with specific messages like organization name or organization ID not found. If the bucket name is right but the ID in the configuration is stale, update the ID from the current resource instead of granting broader permissions.

### 5.6. Inactive or Revoked Tokens

Authorizations have an active or inactive status. Inactive tokens are rejected. During investigation:
- Verify the token belongs to the right instance and organization.
- Check whether the token is still active.
- Check whether the token was deleted/revoked.
- Check expiry if the system manages token lifecycles.
- Verify the new secret was deployed to all Telegraf agents, applications, and workers.

The token value is shown only when the authorization is created. Do not attempt to retrieve plaintext tokens from internal databases or logs. If a token is lost, create a replacement token and distribute it via a secret manager.

## 6. InfluxDB 3 Core: Tokens for Native API and Compatibility API

### 6.1. Authentication Scheme by Endpoint

For the native API, use Bearer:

~~~http
Authorization: Bearer AUTH_TOKEN
~~~

For v1/v2 compatibility endpoints:
- `Token` scheme works for the v1/v2 compatibility API.
- Basic authentication uses the password as the token; username is ignored.
- Query-string authentication uses parameter `p` as the token for `/write` and `/query` compatibility.

Native query example:

~~~bash
curl --get "http://localhost:8181/api/v3/query_influxql" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "q=SELECT COUNT(*) FROM sensor_readings" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
~~~

v1-compatible write example using Basic auth where password is the token:

~~~bash
curl "http://localhost:8181/write?db=telemetry&precision=s" \
  --user ":$INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensor,room=lab temperature=22.5 1730000000'
~~~

Do not pass tokens in query strings when an Authorization header can be used. Query strings are easily recorded in access logs.

### 6.2. Distinguish Core Tokens from Enterprise Resource Tokens

InfluxDB 3 Core documentation describes the `_admin` operator token and named admin tokens. Admin tokens have full administrative permissions on the instance. The operator token cannot be deleted and can be regenerated; named admin tokens can have an expiry and are managed separately.

Do not run Enterprise commands for creating database/system resource tokens against Core if the deployment is running Core. Because Core admin tokens have very broad scope, store them in a secret manager, limit access, and do not put them into Telegraf/Grafana if admin permissions are not required.

If Core returns 401:
- Check whether authentication is enabled on the server.
- Check whether `Authorization` uses the right scheme for the endpoint.
- Check whether the token belongs to the right instance.
- Check whether the token was regenerated/revoked or expired (for named tokens).
- For the write API, note Core documentation states 401 can appear even when the token lacks permission to write to the database.

### 6.3. 404 in InfluxDB 3 Core

The Core write API can return 404 when a requested resource such as a database or organization does not exist. The response body includes the resource type and resource name to assist diagnosis.

A special case: HEAD `/ping` returns 404; use GET `/ping` to retrieve version/build information. Thus, if a health monitor or load balancer uses HEAD and gets 404, check the method before concluding the server lacks the endpoint.

## 7. InfluxDB 3 Enterprise: Database Tokens and System Tokens

InfluxDB 3 Enterprise uses an ABAC model and fine-grained resource tokens. A token can have permissions on one database and not another; read permission does not automatically include write.

### 7.1. Create Properly Scoped Database Tokens

Example token that only writes to database `telemetry`:

~~~bash
influxdb3 create token \
  --permission "db:telemetry:write" \
  --name "telegraf-telemetry-writer"
~~~

Read-only token:

~~~bash
influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "grafana-telemetry-reader"
~~~

Read-and-write token:

~~~bash
influxdb3 create token \
  --permission "db:telemetry:read,write" \
  --name "telemetry-service"
~~~

Token creation commands must be run by an identity with token management permissions. The raw token is displayed only upon creation; store it immediately in a secret manager and do not paste it into tickets, chats, or logs.

### 7.2. A Database Token Is Not a System Token

This is a common cause of health checks returning 403 even while data queries succeed.

A database token such as:

~~~text
db:telemetry:read
~~~

has permission to read the `telemetry` database, but does not inherently allow calling system endpoints `/health`, `/ping`, or `/metrics`.

Create a dedicated system token for the health endpoint:

~~~bash
influxdb3 create token \
  --permission "system:health:read" \
  --name "load-balancer-health"
~~~

If ping/version information is needed:

~~~bash
influxdb3 create token \
  --permission "system:ping:read" \
  --name "monitoring-ping"
~~~

A database token calling `/health` or `/ping` may receive 403 per Enterprise documentation. This is a system resource permission denial, not a broken database token or an inaccessible database.

### 7.3. Distinguish 401 and 403 on Enterprise 3

- 401: missing or unauthenticated token for the endpoint.
- 403: valid token, but lacks permission for the requested resource/action.
- 404: resource does not exist or endpoint/method is unsupported on the specific route.

Examples:
- Deleted or mistyped token → verify authentication, typically receives 401.
- Token `db:telemetry:read` calls `/health` → 403 due to missing `system:health:read`.
- Token has permissions on `telemetry` but the request writes to `archive` → missing database scope; exact status depends on the API endpoint, so read the response body and verify token permissions.
- Database `archive` has not been created yet → write endpoint may return 404 resource not found.

Do not resolve 403 by switching every client to an admin token. Grant the exact permission on the exact database or system resource.

## 8. Quick Diagnostic Decision Tree

~~~mermaid
flowchart TD
    A["Receive HTTP 401 / 403 / 404"] --> B["Inspect response headers and body"]
    B --> C{"Response returned by InfluxDB?"}
    C -->|No| D["Check proxy, gateway, WAF, SSO, and routes"]
    C -->|Yes| E{"Status code?"}
    E -->|401| F["Check auth scheme, token/password, expiry, revocation"]
    F --> G["Check scope if write endpoint can return 401 for missing permissions"]
    E -->|403| H["Credentials valid? Check action, database/bucket, and system scope"]
    E -->|404| I["Check method, path, host, API version, and resource name/ID"]
    G --> J["Retry with verified least-privilege permissions"]
    H --> J
    I --> K["Verify resource using appropriate admin identity"]
    D --> L["Compare proxied request vs direct backend request"]
    K --> J
    L --> J
~~~

## 9. Step-by-Step Investigation Workflow

### Step 1 — Record the Exact Request

Collect:
- InfluxDB version, edition, and endpoint address.
- HTTP method, host, port, and path.
- Database/bucket/organization sent in the path, query string, or body.
- HTTP status, response body, `Content-Type`, `WWW-Authenticate`, and request ID if present.
- Which client issued the request: Telegraf, Grafana, SDK, CLI, proxy, or health monitor.

Redact tokens, passwords, and sensitive query data before sharing logs. Do not enable verbose HTTP logging in production if the logger records `Authorization` headers.

### Step 2 — Identify Which Layer Returned the Response

Use `curl -i` to inspect status, headers, and body. Avoid `curl -v` unless credential logging is controlled.

Compare:
1. Request through the public/reverse-proxy endpoint.
2. Request directly to the InfluxDB backend within a trusted network.

If the backend returns 200 while the proxy returns 401/403/404, investigate:
- Whether the `Authorization` header is forwarded.
- Whether the proxy rewrites the path or query string.
- Whether the gateway requires separate SSO/API keys.
- Whether a WAF blocks the method or path.
- Whether the proxy routes to a different instance by mistake.

If both return the error, continue checking auth, scope, and resources inside InfluxDB.

### Step 3 — Verify Scheme and Header

Cross-check the endpoint against the scheme:

| Endpoint/client | Header/method |
| --- | --- |
| InfluxDB 1.x HTTP API | Basic username/password or query parameters `u`, `p`; avoid query parameters in production |
| InfluxDB 1.8+ v2-compatible API | `Authorization: Token username:password` |
| InfluxDB OSS 2.x | `Authorization: Token API_TOKEN` |
| InfluxDB 3 native API | `Authorization: Bearer AUTH_TOKEN` |
| InfluxDB 3 v1/v2 compatibility | `Token`/Basic/query auth scheme per compatibility endpoint |

Check common misconfigurations:
- Client sending `Bearer` to an OSS 2.x endpoint expecting `Token`.
- Client sending `Token` to the InfluxDB 3 native API instead of `Bearer`.
- Telegraf still using an old token after a secret rotation.
- Header stripped or modified by a proxy.
- Token containing quotes, extra whitespace, or newlines when read from a file.
- Environment variable not loaded by the service account.
- Staging token sent to production or vice versa.

### Step 4 — Verify Token and Credential Lifecycle

For user/password:
- Verify the user exists and is not disabled.
- Verify the password used is current.
- Check secret store, systemd environment, Windows service environment, or container secret mounts.
- If the password changed recently, update all relevant clients.

For API tokens:
- Verify the token belongs to the right server/organization/instance.
- Check that the token is active and not revoked.
- Check expiry if the token has a lifetime.
- Verify the token was not replaced in a deployment while the client kept the old value.
- If the raw token is lost or suspected compromised, create a new token and revoke the old one per policy.

Never send literal tokens in chat or issue trackers. You may compare token names, IDs, creation timestamps, expiries, and approved fingerprints; do not place raw tokens in logs for searching.

### Step 5 — Verify Permissions and Scope

Verify specifically:
- Is the action read, write, or admin?
- Is the resource a database, bucket, organization, or system endpoint?
- Is the resource ID/name in the request correct?
- Does the token have permission on that resource?
- Is the token restricted to a different organization?
- Which token is the application actually using, not just the one the operator assumes it uses?

With InfluxDB 1.x, use `SHOW GRANTS FOR user`.

With OSS 2.x, inspect authorizations and resources using an appropriate admin identity. A read-only token cannot act as a writer; a bucket A token does not grant access to bucket B.

With Enterprise 3, inspect the permission list in `db:NAME:read,write` and `system:RESOURCE:read` format. Do not confuse database resource tokens with system tokens.

### Step 6 — Verify Resource Existence

Use an identity with appropriate inventory permissions to check:
- Correct organization name and ID.
- Correct bucket name and ID.
- Correct database name.
- Resource has not been deleted or renamed.
- Whether the request is targeting a different cluster/region.

If the request uses an ID, match the ID against the current resource rather than comparing display names alone. If using a database name, check spelling, underscores, casing, and special characters.

### Step 7 — Check Endpoint and HTTP Method

If receiving 404:
- Check server version and API endpoint.
- Check GET/POST/HEAD method.
- Check whether the path is rewritten by a proxy.
- Check whether the compatibility API is supported by client/server.
- With InfluxDB 3 Core/Enterprise, use GET for `/ping`; HEAD returns 404.
- If using InfluxDB 3 Cloud, `/health` is unsupported and returns 404; use `/ping` per Cloud docs.

Do not immediately create a new database/bucket upon seeing 404. First verify the request is not pointing to the wrong environment or endpoint.

### Step 8 — Retest with Least Privilege

After identifying the root cause:
1. Create or adjust the right credential per policy.
2. Update the secret on the right client.
3. Run a small test request.
4. Confirm read/write succeeds only on permitted resources.
5. Confirm out-of-scope resources remain denied.
6. Revoke the old credential if no longer used.
7. Document token name, owner, permissions, and verification date; do not record the raw token.

## 10. Safe Verification Commands

### 10.1. InfluxDB 1.x: Verify Login and Databases

Check the database list using Basic auth:

~~~bash
curl -i \
  --user "$INFLUX_USER:$INFLUX_PASSWORD" \
  "http://localhost:8086/query?q=SHOW+DATABASES"
~~~

Then use InfluxQL in the CLI with an admin user to inspect permissions:

~~~sql
SHOW USERS
SHOW GRANTS FOR "telegraf_writer"
SHOW DATABASES
~~~

If `SHOW DATABASES` only displays databases the user has access to, do not conclude other databases were deleted. Use an admin identity to verify inventory.

### 10.2. InfluxDB OSS 2.x: Check Buckets via API

With an admin token or a token with read access to the needed resources:

~~~bash
curl -i \
  --header "Authorization: Token $INFLUX_OPERATOR_TOKEN" \
  "http://localhost:8086/api/v2/buckets?orgID=$INFLUX_ORG_ID"
~~~

To test writes in a test environment, use a test bucket and dedicated probe data:

~~~bash
curl -i --request POST \
  "http://localhost:8086/api/v2/write?org=$INFLUX_ORG&bucket=auth_probe&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'auth_probe,source=diagnostic value=1i 1730000000000000000'
~~~

A 204 response indicates the write was accepted. Do not run probe write commands against production buckets without authorization; expire test data using a separate retention policy.

### 10.3. InfluxDB 3 Core: Verify Native API

Example SQL query against an existing database:

~~~bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "q=SHOW TABLES" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/json"
~~~

If it returns 401, check the token and native API scheme. If it returns 404, read the message to identify which database/resource was not found; also verify the method/path and server instance.

### 10.4. InfluxDB 3 Enterprise: Verify System Scope

A database token does not have sufficient permissions for the health endpoint. Use a system token:

~~~bash
curl -i "http://localhost:8181/health" \
  --header "Authorization: Bearer $INFLUX_SYSTEM_HEALTH_TOKEN"
~~~

If a database token returns 403 on `/health`, that may be expected behavior under the permission model. Create a token with `system:health:read` instead of giving an admin token to the load balancer.

## 11. Common Client-Specific Errors

| Client | Symptom | Common cause | Fix |
| --- | --- | --- | --- |
| Telegraf → InfluxDB 1.x | 401 | Wrong username/password or mismatched auth mode | Check `outputs.influxdb` and user |
| Telegraf → InfluxDB 1.x | 403 | User lacks WRITE on target database | `GRANT WRITE` on the right database |
| Telegraf → InfluxDB 2.x | 401 | Missing/wrong token header; token may lack write permission depending on endpoint | Check `Authorization: Token`, bucket, and permissions |
| Telegraf → InfluxDB 3 Enterprise | 403 or auth error | Database token lacks write on database | Create resource token `db:database:write` |
| Grafana → InfluxDB 2.x | 401/403 | Read token missing bucket or wrong organization | Grant READ on the right bucket and check org |
| Grafana → InfluxDB 3 Enterprise | 403 | Token for wrong database or write-only | Grant `db:database:read` |
| Load balancer → InfluxDB 3 Enterprise | 403 on `/health` | Using database token instead of system token | Grant `system:health:read` |
| Client via reverse proxy | 401/403/404 while direct backend works | Header stripped, path rewritten, or gateway policy | Fix proxy forwarding and routes |
| API resource lookup | 404 | Wrong organization/bucket/database ID or name | Verify resource with admin identity |
| InfluxDB 3 health probe | 404 | Using HEAD `/ping` | Use GET `/ping` |

## 12. Error Codes Easily Confused with Auth Errors

Not every HTTP error should be handled by swapping tokens.

| Code | Common meaning | Action |
| --- | --- | --- |
| 400 | Invalid payload, query parameter, or Line Protocol | Check body, precision, field names, and syntax |
| 404 | Endpoint/resource does not exist | Check route, method, API version, and resource |
| 413 | Request body exceeds limit | Check batch size and proxy body limit |
| 422 | Well-formed body, but semantically invalid | Read validation error details |
| 429 | Rate limit | Throttle rate, backoff, and respect `Retry-After` if present |
| 500 | Internal server error | Check server logs and request ID |
| 503 | Server temporarily unavailable | Check health, capacity, maintenance, and `Retry-After` |

With InfluxDB 3 Core, the write API uses 204 when ingest succeeds, 400 when some or all points are rejected due to payload/schema/retention, 401 for auth or write permissions, 404 when a resource like a database is not found, and 503 when the server temporarily cannot accept writes.

## 13. Security Practices for Tokens and Permissions

- Do not log raw tokens, passwords, or `Authorization` headers.
- Do not pass tokens in query strings when the endpoint supports the `Authorization` header.
- Do not use operator/admin tokens for Telegraf, Grafana, or apps that only need data read/write.
- Create separate tokens per workload: writer, reader, health monitor, and automation.
- Set expiry where policy requires; track rotation schedules before tokens expire.
- When a token is suspected compromised, create a replacement token, update clients, verify, then revoke the old token.
- Keep secrets in a secret manager or restricted secret mount.
- Validate TLS certificates and hostnames; do not disable TLS verification to silence connection errors.
- Inspect audit logs and permission change histories after detecting anomalous access.
- Periodically test both allowed requests and requests that should be denied to detect overly broad scopes.

## 14. Real-World Scenario: Telegraf Writes in Test but Fails in Production

A Telegraf agent writes metrics successfully to `telemetry_test`, but production returns 401.

Investigation steps:
1. Compare URL, host, port, and API path between both environments.
2. Verify which token production is using via its secret reference, without printing the token to logs.
3. Check whether the token belongs to the production organization.
4. Check whether the production bucket has the right ID/name.
5. Verify the token has WRITE on the production bucket.
6. Check whether the authorization is still active.
7. Check whether the production proxy forwards `Authorization`.
8. Create a writer token scoped to production if needed.
9. Update the secret mount and restart/reload Telegraf per procedure.
10. Send a small batch, verify the response code, and confirm points were written.

Do not grant an All Access or Operator token to Telegraf just to make the request succeed. Scope issues must be fixed at the scope level.

## 15. Real-World Scenario: Grafana Queries Work but Health Monitor Gets 403

An InfluxDB 3 Enterprise deployment uses database token `db:telemetry:read` for Grafana. Dashboard queries succeed, but the health monitor calling `/health` receives 403.

This matches the permission model:
- Grafana has read permission on the `telemetry` database.
- `/health` is a system endpoint.
- The database token lacks `system:health:read` permission.

Resolution:
1. Keep Grafana's token scoped to `db:telemetry:read`.
2. Create a separate `system:health:read` token for the health monitor.
3. Store the health token in a separate secret manager entry.
4. Update the probe to use the system token.
5. Verify `/health` returns 200.
6. Confirm Grafana's token still cannot access system endpoints.

The desired outcome is that each workload holds only the permissions it needs.

## 16. Practice Exercises with Answers

**Exercise 1 — 401 on InfluxDB 1.x.** A request sends no username/password when `auth-enabled=true` and an admin user already exists. What should be checked?

**Answer:** Verify the client sends Basic or an auth mechanism supported by the endpoint; check the username/password and server auth configuration.

**Exercise 2 — 403 on InfluxDB 1.x.** A user can log in, but writing to database `archive` fails. Which permission needs checking?

**Answer:** Run `SHOW GRANTS FOR user`; the user needs WRITE or ALL on database `archive`.

**Exercise 3 — OSS 2.x token.** A token has READ on bucket `telemetry`, and Telegraf uses it to write. Why does it fail?

**Answer:** READ does not include WRITE. Create a token with write on the right bucket; do not grant All Access unless necessary.

**Exercise 4 — 401 on OSS 2.x write API.** A token appears valid, yet the API returns 401. Can you conclude the token is wrong?

**Answer:** No. Some write endpoints document 401 even when the token lacks permission to write to the organization/bucket. Check the header, token status, organization, bucket, and response body.

**Exercise 5 — 403 on Enterprise 3 /health.** Database token `db:telemetry:read` calls `/health` and receives 403. How do you fix it?

**Answer:** Create a system token with `system:health:read` for the health monitor. Do not switch Grafana to an admin token.

**Exercise 6 — 404 on InfluxDB 3 write.** The response body reports database `archive` does not exist. What should you do?

**Answer:** Use an appropriate admin identity to verify the database on the right instance; check the name/ID, environment, and client configuration. Only create the database if that is the intended change.

**Exercise 7 — 404 on /ping.** A load balancer uses HEAD and reports the InfluxDB 3 Core backend does not exist. Why?

**Answer:** The `/ping` endpoint requires GET; HEAD returns 404. Change the probe to GET.

**Exercise 8 — Proxy returns 401.** Calling the backend directly with the same credentials succeeds, but calling via proxy fails. Which layer needs checking?

**Answer:** Check `Authorization` forwarding, path/query rewrites, gateway auth, and upstream routing. Compare status/body/headers between the two responses.

**Exercise 9 — Expired token.** An application starts failing after a token's expiration date. Should you issue a long-lived admin token?

**Answer:** No. Create a new token with appropriate scope and expiry, update the secret, verify the app, and revoke the old token.

**Exercise 10 — Query returns empty.** The query API returns 200 with zero rows. Is this a 404 or a token error?

**Answer:** Not necessarily. Check time range, database/bucket, measurement/table, tag filters, and timestamps. A valid query may simply match no points.

## 17. Production Checklist

| Item | Question | Passing criteria |
| --- | --- | --- |
| Version | Have the exact InfluxDB version and edition been identified? | Correct auth scheme/API used |
| Endpoint | Are host, port, path, and method accurate? | Not routing to the wrong instance |
| Authentication | Are credentials valid and active? | No 401 due to stale secrets |
| Scheme | Is Basic, Token, or Bearer matching the endpoint? | Header sent properly |
| Scope | Does the token match the right organization/database/bucket? | No resource scope mismatch |
| Action | Are READ or WRITE permissions properly assigned? | No missing permissions |
| System access | Does the health token have system endpoint permissions? | No database token used as system token |
| Resource | Does the organization/bucket/database exist? | Verified by appropriate admin identity |
| Proxy | Are Authorization and URI preserved? | Backend/proxy give consistent results |
| Status body | Were JSON message/code/err read? | No guessing from status alone |
| Secret handling | Were tokens/passwords kept out of logs and shares? | Raw secrets protected |
| Rotation | Is there a process to rotate tokens and revoke old ones? | Zero application downtime |
| Least privilege | Does the token have minimal permissions? | Writers lack admin, readers lack write |
| Verification | Were both allowed and out-of-scope requests tested? | Both allow and deny behave properly |
| Monitoring | Are spikes in 401/403/404 alerted? | Secret/config drift detected |
| Runbook | Is there an owner and resolution procedure? | Repeatable during incidents |

## 18. Official Documentation for Reference

1. [InfluxDB 1.x — Authentication and authorization](https://docs.influxdata.com/influxdb/v1/query_language/authentication_and_authorization/) — `auth-enabled`, user types, READ/WRITE/ALL permissions, and HTTP 401/403.
2. [InfluxDB 1.x — Authentication API](https://docs.influxdata.com/influxdb/v1/api/authentication/) — Basic, query-string, and Token schemes for v2-compatible endpoints.
3. [InfluxDB OSS 2.x — Response codes](https://docs.influxdata.com/influxdb/v2/api/response-codes/) — meanings of HTTP 401, 403, 404, and common statuses.
4. [InfluxDB OSS 2.x — Security and access endpoints](https://docs.influxdata.com/influxdb/v2/api/security-and-access-endpoints/) — authorizations, permissions, token status, and resource errors.
5. [InfluxDB OSS 2.x — Manage API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/) — token scope, bucket permissions, and token hashing.
6. [InfluxDB 3 Core — Authentication](https://docs.influxdata.com/influxdb3/core/api/authentication/) — Bearer, Token, Basic, and query-string authentication.
7. [InfluxDB 3 Core — Manage admin tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/) — operator token and named admin tokens.
8. [InfluxDB 3 Core — Troubleshoot write errors](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/) — HTTP 401, 404, and 503 for the write API.
9. [InfluxDB 3 Enterprise — Authentication and authorization](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/authentication/) — ABAC, database tokens, and system tokens.
10. [InfluxDB 3 Enterprise — Create resource tokens](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/create/) — database scope, system scope, and 403 errors when database tokens call /health or /ping.
11. [InfluxDB 3 Enterprise — Server information](https://docs.influxdata.com/influxdb3/enterprise/api/server-information/) — permissions for /health, /ping, and HEAD /ping returning 404.
12. [InfluxDB 3 Cloud — Server information](https://docs.influxdata.com/influxdb3/cloud/api/server-information/) — /health is unsupported; use GET /ping to check reachability and version.

> **Diagnostic principle:** Verify the right server and endpoint first; then inspect scheme/credentials, permissions on the right resource, and resource existence. 401, 403, and 404 differ across generations and endpoints. Use the response body alongside version-specific documentation to select the fix, keep tokens scoped to least privilege, and never replace every credential with an admin token to mask misconfigurations.
