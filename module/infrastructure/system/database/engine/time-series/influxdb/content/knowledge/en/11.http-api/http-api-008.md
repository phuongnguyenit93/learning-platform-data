# Distinguishing Authentication, Authorization, and Non-Existent Resource Errors

> **Chapter:** HTTP API  
> **Scope:** Distinguish three root causes commonly conflated when calling InfluxDB over HTTP: **authentication**, **authorization**, and **non-existent or improperly resolved target resources**. This lesson focuses on response semantics, permission scopes across InfluxDB 1.x/2.x/3.x, and a controlled diagnostic workflow.
>
> **Objective:** When encountering 401, 403, or 404, form the right hypothesis, verify with appropriate evidence, and fix the right layer without over-granting permissions, creating resources by mistake, or retrying pointlessly.

## 1. Three Distinct Questions Behind a Failed Request

An HTTP request to InfluxDB typically passes through three logical checks:

1. **Who are you?** Does the server accept the credential and identify a principal/token? This is authentication.
2. **What are you allowed to do?** Does the authenticated principal have permission to perform the action on the specific resource? This is authorization.
3. **Where are you aiming?** Does the database, bucket, organization, retention policy, or endpoint exist and resolve cleanly within that instance/namespace? This is resource resolution.

~~~mermaid
flowchart TD
    A["Client sends HTTP request"] --> B["Identify endpoint and operation"]
    B --> C{"Credential accepted?"}
    C -->|No| D["401 Unauthorized"]
    C -->|Yes| E{"Permitted for action + resource?"}
    E -->|No| F["403 Forbidden or endpoint-specific auth error"]
    E -->|Yes| G{"Endpoint/resource resolved?"}
    G -->|No| H["404 Not Found or resource error in response"]
    G -->|Yes| I["Execute request"]
    I --> J["2xx if successful"]
    I --> K["400/409/422 if request or state invalid"]
~~~

The diagram illustrates **the layers to investigate**; it does not assert that every version executes lookups in this exact order. Endpoints may return different errors depending on implementation, version, and resource information-disclosure policies.

### 1.1. Authentication

Authentication answers: **is the credential valid for this endpoint?**

Examples:

- InfluxDB 1.x accepts username/password when HTTP authentication is enabled.
- InfluxDB 2.x accepts an API token in the `Authorization` header.
- InfluxDB 3 Core accepts a token, usually via `Bearer` on native APIs.
- Cloud Dedicated distinguishes database tokens from management tokens.

A token can be rejected because:

- No `Authorization` header was sent.
- Wrong scheme, e.g., endpoint expects `Token` while client sends `Basic`.
- Token was copied with missing characters, revoked, or belongs to a different cluster/instance.
- Newly created token has not finished propagating across the cluster.
- Client sent a different token type than the endpoint requires.

When authentication fails, the server cannot treat the request as an authorized operation of that principal.

### 1.2. Authorization

Authorization answers: **is the authenticated principal allowed to perform this action on this resource?**

Examples:

- Token has read permission on a bucket but lacks write permission on it.
- User has `READ` on a database but lacks `WRITE`.
- Database token can read database `sensors` but cannot access database `billing`.
- Database-scoped token cannot read system statistics endpoints requiring system permissions.
- Management token can administer the cluster but cannot substitute for a database token when reading/writing data.

Authorization always depends on at least three factors:

| Factor | Example |
| --- | --- |
| Principal | Collector user, API token `telegraf-prod` |
| Action | Read, write, create, delete, manage |
| Resource | Database `factory`, bucket `sensors_raw`, system endpoint |

A valid token does not imply the token holds all permissions.

### 1.3. Non-Existent or Unresolved Resource

Resource errors answer: **did the server find the exact object specified by the request?**

Examples:

- Database `factory` was never created or client mistyped it as `factroy`.
- Bucket `sensors_raw` does not exist in the specified organization.
- Organization ID belongs to another organization or does not exist.
- Database token was created for cluster A, yet the client sent the request to cluster B.
- Legacy application uses a database + retention policy pair, yet the DBRP mapping does not point to the intended bucket.
- Client calls an API path unsupported by that product; some cases return 404 even though the database actually exists.

Do not immediately create a new database/bucket upon seeing 404. First determine whether it is a **wrong resource name**, **wrong namespace**, **wrong mapping**, or **wrong endpoint**.

---

## 2. 401, 403, and 404: Standard Meanings and Interpretation Limits

| HTTP Status | Common Meaning | First Hypothesis |
| --- | --- | --- |
| **401 Unauthorized** | Credential missing, incorrect, or unaccepted | Check token, scheme, expiry/revocation, instance |
| **403 Forbidden** | Server recognized credential but denies operation | Check permissions for the exact action and resource |
| **404 Not Found** | Endpoint or resource not found | Check path, name/ID, namespace, cluster |
| **400 Bad Request** | Malformed request syntax or parameter | Check body, query parameters, headers |
| **422 Unprocessable Entity** | Valid syntax, but data/semantics rejected | Check schema, data types, business rules |
| **409 Conflict** | Current state conflicts with request | Check whether resource exists or concurrent operation collided |

**Do not treat this table as an absolute rule for every endpoint.** InfluxDB compatibility APIs and versions can return different status codes for the same underlying cause. Always read the response body and the docs for the called endpoint.

### 2.1. Why You Cannot Assume Every 401 Means a Bad Token

Some InfluxDB 2.x APIs document 401 for missing/invalid tokens, yet the write endpoint may also return 401 when a token lacks write permission for an organization/bucket. Therefore:

- A token may be recognized yet still lack sufficient permissions for that specific endpoint.
- Inspect both token scope and target resource.
- Do not rotate tokens repeatedly if the real issue is missing write permissions.

On InfluxDB 3 Core, release 3.10 changed the v2-compatible `/api/v2/write` endpoint response: a valid token lacking database write permission now receives 403 instead of 401 as before. Clients classifying errors by status must account for server version.

### 2.2. Why You Cannot Assume Every 404 Means a Missing Database

404 can occur because:

- Endpoint path is wrong or absent on that product.
- Database/bucket/organization does not exist.
- Supplied ID belongs to a different namespace.
- Resource was deleted or has not been created on the current cluster.
- Client uses a compatibility API without the required mapping.

Some v1 APIs even return errors inside the JSON body despite an HTTP 200 status. Hence inspect **status, content type, and body structure**, not just the numeric code.

---

## 3. InfluxDB 1.x: Users and Database-Level Permissions

InfluxDB 1.x uses a user/password model and database-level privileges.

### 3.1. Enabled vs. Disabled Authentication Affects Error Reading

When HTTP authentication is enabled, requests need valid credentials. If authentication is disabled on the server, unauthenticated requests may still succeed; you cannot use that outcome to prove a user holds specific permissions.

When authentication is enabled and an admin user exists, distinguish:

- **401:** missing credentials or incorrect username/password.
- **403:** authenticated user lacks permission to perform the action.
- **404:** e.g., writing to a non-existent database.

For 1.x deployments, verify the HTTP authentication configuration of that exact instance. Do not infer it solely from whether the CLI can connect.

### 3.2. `READ`, `WRITE`, and `ALL` Privileges

Non-admin users have three privilege levels per database:

| Privilege | Permits |
| --- | --- |
| READ | Query data in the database |
| WRITE | Write data to the database |
| ALL | Both READ and WRITE |

Admin granting privileges:

~~~sql
GRANT READ ON "factory" TO "dashboard_user";
GRANT WRITE ON "factory" TO "collector_user";
~~~

Two users can both log in successfully yet succeed on different requests:

| User | Request | Expected Outcome |
| --- | --- | --- |
| dashboard_user | Query database `factory` | Allowed |
| dashboard_user | POST write to `factory` | Rejected for lacking WRITE |
| collector_user | POST write to `factory` | Allowed |
| collector_user | Query `factory` | Rejected if lacking READ |

This illustrates **authentication succeeded, authorization insufficient**. Do not try resetting passwords when database privileges are the actual cause.

### 3.3. Checking Permissions and Resources via InfluxQL

Use an admin account to inspect granted permissions:

~~~sql
SHOW GRANTS FOR "dashboard_user";
SHOW GRANTS FOR "collector_user";
SHOW DATABASES;
SHOW RETENTION POLICIES ON "factory";
~~~

- `SHOW GRANTS` checks user permissions.
- `SHOW DATABASES` lists databases visible to that account per its permissions.
- `SHOW RETENTION POLICIES` confirms RPs inside the database.

A non-admin user may see only databases on which it holds `READ` and/or `WRITE`. Thus a user's listing is generally not an instance-wide catalog.

### 3.4. Database 404 and Retention Policy Errors May Differ

Example writing to a non-existent database:

~~~bash
curl -i --request POST \
  "http://localhost:8086/write?db=unknown_db" \
  --data-binary 'sensor value=1.0'
~~~

InfluxDB 1.x write API may return:

~~~text
HTTP/1.1 404 Not Found
{"error":"database not found: \"unknown_db\""}
~~~

In v1 API documentation, writing to a non-existent retention policy can return 500 with `retention policy not found`. This varies by endpoint/implementation, so do not assume every resource error yields 404.

The v1 Query API can also return HTTP 200 while `results` contains an error such as `database not found`. Example:

~~~json
{
  "results": [
    {
      "error": "database not found: unknown_db"
    }
  ]
}
~~~

Therefore, clients must read the JSON body even when the HTTP status is 200.

---

## 4. InfluxDB 2.x: API Tokens and Organization/Bucket Permissions

InfluxDB 2.x uses API tokens. Each token carries a specific permission set over resources.

### 4.1. Read and Write Are Independent Permissions

Example:

| Token | Permissions |
| --- | --- |
| telegraf-write | Write to bucket `sensors_raw` |
| grafana-read | Read bucket `sensors_raw` |
| etl-migrate | Read source bucket, write destination bucket |
| admin-token | Broad management permissions per granted authorization |

If Telegraf uses a READ-only token, write requests fail even though the token is a real InfluxDB token. If a dashboard uses a WRITE-only token, queries also fail.

### 4.2. Verifying the Active Token and Authorization

On InfluxDB OSS 2.x, API tokens can be listed via CLI/API by an appropriately authorized principal. Example:

~~~bash
influx auth list --org factory
~~~

Cross-check attributes:

- Description or ID of the authorization.
- Organization scope.
- Bucket resource ID.
- `read` or `write` action.
- Whether the token used by the client matches the inspected authorization.

Do not print plaintext tokens into logs to compare them. Compare using descriptions, authorization IDs, secret manager entries, and deployment configs.

### 4.3. Resource 404 in the Organization/Bucket Model

A write request targets a bucket inside an organization:

~~~text
POST /api/v2/write?org=factory&bucket=sensors_raw
Authorization: Token <API_TOKEN>
~~~

If the organization name/ID is wrong, or the bucket does not exist in that organization, the API can return 404 with a body stating the resource was not found.

Example message:

~~~json
{
  "code": "not found",
  "message": "bucket not found"
}
~~~

This is a resource resolution error. The token may be completely valid, yet the client targeted the wrong bucket name or wrong organization.

### 4.4. Caution with Write API Response Codes

General InfluxDB OSS 2.x response code documentation separates 401 missing/invalid credentials, 403 insufficient permission, and 404 missing resource. However, write endpoint docs may document 401 even when a token lacks permission to write to the organization/bucket.

Practical rules:

1. Read the JSON body, especially `code`, `message`, `op`.
2. Inspect the token's authorization.
3. Verify organization and bucket by exact ID/name.
4. Check whether the request traverses a compatibility API or proxy.
5. Check the documentation for the specific endpoint, not just general status tables.

### 4.5. v1 Compatibility and DBRP Mapping

If a legacy application calls `/write?db=legacy&rp=autogen`, InfluxDB 2.x can use a DBRP mapping to map the database/retention policy pair to a bucket.

An incorrect or missing mapping can route requests to the wrong resource even when the real bucket holds data. When using v1-compatible APIs:

- Check database name.
- Check retention policy name.
- Check DBRP mapping.
- Confirm the mapping's target bucket.
- Confirm token permissions on the target bucket.

Do not create a new bucket just to work around a misconfigured mapping.

---

## 5. InfluxDB 3 Core: ABAC and Resource-Scoped Tokens

InfluxDB 3 Core uses Attribute-Based Access Control (ABAC). Tokens represent principals; authorization evaluates actions against resources.

### 5.1. Admin Tokens, Database Tokens, and System Permissions

- **Admin token:** holds full privileges across supported operations in the instance.
- **Database/resource token:** holds only granted permissions on the corresponding database or resource.
- **System permission:** used for certain system info, health, or runtime endpoints.

For instance, a token with read permission on database `sensors` can query data in that database, yet may not be permitted to read a health endpoint requiring system permissions.

### 5.2. 403 Can Indicate a Valid Token with the Wrong Scope

Suppose a token only holds read permission on database `sensors`. This request can succeed:

~~~bash
curl "http://localhost:8181/api/v3/query_sql?db=sensors&q=SELECT%20*%20FROM%20sensor%20LIMIT%201" \
  --header "Authorization: Bearer $INFLUX_DATABASE_TOKEN"
~~~

Yet a health/system request may be denied:

~~~bash
curl "http://localhost:8181/ping" \
  --header "Authorization: Bearer $INFLUX_DATABASE_TOKEN"
~~~

If the endpoint requires `system:ping:read`, a database-scoped token can receive 403. That does not mean the token is broken; it lacks permission on a **system resource**. Use a token with appropriate system permissions for health probes, or design probes against permitted endpoints.

### 5.3. Database 404 vs. Database Permission 403

Core's native query API distinguishes:

- 401: unable to authenticate token.
- 403: authenticated token lacks query permission.
- 404: database does not exist.
- 400/422: invalid query or request.

For instance, targeting a non-existent `sensors_archive` database can return `404 Database not found`. If the database exists yet the token lacks read permission, the request can return 403.

### 5.4. Core Versions Can Change Compatibility Endpoint Statuses

In InfluxDB 3 Core **v3.10** release notes, the v2-compatible `/api/v2/write` endpoint changed behavior: a valid token lacking database write permission receives 403 instead of 401 as in prior versions.

This impacts clients whose retry logic inspects status codes:

- Do not assume every 401 is a bad token.
- Do not treat every 403 as permanent without checking scopes.
- Record server version alongside request IDs for comparison.
- Read release notes when upgrading Core/Enterprise.

Do not merge behaviors of native `/api/v3/write_lp` and compatibility `/api/v2/write` into one rigid status-code rule.

---

## 6. Cloud Dedicated and Clustered: Database Tokens vs. Management Tokens

A common mistake on InfluxDB Cloud Dedicated is using a cluster management token to access the Data API, or using a database token to manage the cluster.

### 6.1. Two Permission Planes

| Token | Purpose | Example Operations |
| --- | --- | --- |
| Database token | Read/write data inside one or more databases | Write Line Protocol, query InfluxQL/SQL |
| Management token | Administer account/cluster/databases/tokens and configuration | Create databases, issue database tokens, manage cluster |

A management token with broad administrative powers **does not substitute for a database token**. Cloud Dedicated documentation states explicitly that data read/write requests require a valid database token with matching permissions.

Examples:

- Telegraf: database token with WRITE on database `sensors`.
- Dashboard: database token with READ on database `sensors`.
- Provisioning job creating databases: management token.
- Automation issuing database tokens: management token via Management API.

### 6.2. Newly Created Tokens May Not Activate Immediately

Cloud Dedicated and Clustered can take a few seconds to a few minutes to activate and propagate database tokens. If a newly created token returns 401:

1. Confirm the token was copied completely and for the right cluster.
2. Check declared databases and permissions.
3. Wait for the documented propagation time.
4. Retry a small read/write request.
5. Only generate a replacement token if the old one is genuinely wrong or lost.

Avoid generating numerous new tokens right after one 401 during the propagation window.

### 6.3. Distinguishing 401 and 403 on the Data API

On Cloud Dedicated/Clustered, standard response conventions are:

- 401: missing or invalid token.
- 403: valid token lacking permission.
- 404: database or resource does not exist.

If the Management API returns 401, inspect the management token. If the Data API returns 401, inspect the database token. Both tokens may travel via `Bearer`, yet belong to **two separate permission systems**.

---

## 7. Diagnostic Matrix by Version

| Product/API | 401 | 403 | 404 |
| --- | --- | --- | --- |
| InfluxDB 1.x HTTP auth | Missing/invalid username-password | Authenticated user lacks READ/WRITE | Database does not exist; other endpoints may report errors in body |
| InfluxDB 2.x API | Missing/invalid token; write endpoint may use 401 for missing permission | General API response: missing resource permission | Organization/bucket not found |
| InfluxDB 3 Core native | Missing/invalid token | Token lacks database/system permission | Database does not exist |
| InfluxDB 3 Core v2-compatible write | Version-dependent | Since v3.10 valid token lacking write returns 403 | Target database not found |
| Cloud Serverless | Missing/invalid credential | Credential lacks resource permission | Resource does not exist |
| Cloud Dedicated/Clustered Data API | Missing/invalid database token | Valid token lacking permission | Database does not exist |
| Cloud Dedicated Management API | Missing/invalid management token | Lacks corresponding management permission | Account/cluster/management resource does not exist |

This table is a guide. Individual endpoints can have distinct response contracts, especially compatibility APIs and older versions.

---

## 8. Diagnostic Workflow: From Failing Request to Evidenced Root Cause

### Step 1 — Capture a Sanitized Request Record

Collect:

- Product, edition, and version.
- Host/cluster/region.
- HTTP method and endpoint path.
- Sent database/bucket/organization name.
- Authentication scheme (`Basic`, `Token`, `Bearer`).
- HTTP status and response body.
- Request ID/trace ID if returned by the server.
- Timestamp and client version.

**Never log tokens, passwords, full `Authorization` headers, or URLs containing credentials.** If verifying a token, use its token ID/description from the management system.

### Step 2 — Confirm the Right Server and API

A token valid on cluster A is rejected on cluster B. Confirm:

- Host and region are correct.
- Endpoint path is supported by the product.
- Client is not mixing up v1/v2/v3 requests.
- Reverse proxy is not routing paths to the wrong upstream.
- Data API and Management API are not confused.

An immediate 404 at the endpoint can indicate a wrong path rather than a missing database.

### Step 3 — Verify Credentials and Token Type

Cross-check:

- Does the header use the right scheme and format?
- Does the token belong to the target instance/cluster?
- Has the token been revoked or expired?
- Is a newly created token still propagating?
- Does the endpoint expect a database token, management token, or admin/system token?

Do not try another user's password/token just to see what works. Use the credential provisioned for the application.

### Step 4 — Check Permissions by Action and Resource

Build a table:

| Client | Action | Resource | Needed Permission |
| --- | --- | --- | --- |
| Telegraf | Write | Database `sensors` | WRITE |
| Grafana | Read | Database `sensors` | READ |
| Health probe | Read status | System ping | System permission |
| Provisioning job | Create database | Cluster management | Management/admin |

If only one action fails, compare its permissions with an action that works. For example, a token that reads data yet cannot write usually indicates missing `WRITE`, not a broken token.

### Step 5 — Verify Resource Existence in the Right Namespace

Use an approved administrative account/permission to verify:

- InfluxDB 1.x: database and RP.
- InfluxDB 2.x: organization, bucket, and DBRP mapping if using compatibility.
- InfluxDB 3 Core: database.
- Cloud Dedicated: cluster ID, database, and token permissions.
- Cloud Serverless: organization/bucket/namespace per service.

Checking solely with a restricted token may yield an incomplete list. An empty listing does not necessarily prove the resource does not exist.

### Step 6 — Read Response Body and Endpoint Type

Examples:

- v1 write: `database not found` body alongside 404.
- v1 query: HTTP 200 yet `results[].error` may report non-existent database.
- v2 API: JSON body with `code`, `message`, `op`.
- v3 Core: query/write responses carry error details; native and compatibility endpoints may differ.

Never discard the response body when clients only log HTTP 401.

### Step 7 — Apply Minimal Fix and Re-Verify

- Wrong token: fix secret/config or issue a new token via standard procedures.
- Missing permission: grant exact `READ`/`WRITE` or system permission on the required resource.
- Wrong resource: fix name/ID/mapping; only create a new resource when intentional.
- Wrong endpoint: update client/API path per product.
- Newly created token still syncing: wait per docs and retry.

After fixing, run a small request using the same client identity, host, and resource; record status and read/write verification.

---

## 9. Real-World Scenarios

### Scenario A — Telegraf Returns 401 Even Though Token Exists

Telegraf sends data to bucket `sensors_raw`. Token `telegraf-prod` only has `READ`.

**Diagnosis:**

1. Confirm the token is right and the request hits the right organization.
2. Inspect authorization: token has `READ` without `WRITE`.
3. Confirm bucket `sensors_raw` exists.
4. Grant minimal `WRITE` to the token or issue a dedicated write token.
5. Test with `--once` against a test bucket and read back the data.

No need to grant full admin access to Telegraf.

### Scenario B — Dashboard Receives 403 on InfluxDB 3 Core Health Endpoint

A dashboard uses a token to read database `sensors`. Data queries succeed, yet `/ping` returns 403.

**Cause:** The database token lacks system health/ping permission.

**Resolution:** Use a token with appropriate system permissions for health probes or separate health checks into an authorized monitoring mechanism. Do not promote the dashboard token to admin just to check health.

### Scenario C — Cloud Dedicated Used Management Token by Mistake

A job with a management token creates a database successfully, yet Telegraf uses the same token to write to the Data API and is rejected.

**Cause:** Management tokens and database tokens are two distinct credential types. Management tokens do not grant read/write access to databases over the Data API.

**Resolution:** Use the Management API/`influxctl` to create a database token with `WRITE` on the target database, store it in the secret store, and configure Telegraf to use the database token.

### Scenario D — InfluxDB 1.x Returns 404 `database not found`

The client writes to `factory_prod`, while the real database is named `factory-production`.

**Cause:** Wrong resource name.

**Resolution:** Verify the database name with an authorized account, fix the `db` config, then write a small test batch. Do not create `factory_prod` to mask a typo.

### Scenario E — InfluxDB 2.x Returns 404 Even Though Bucket Exists

Bucket `sensors_raw` exists in organization `factory`, yet the request sends the organization ID of `factory_test`.

**Cause:** Resource resolved in the wrong namespace.

**Resolution:** Verify org ID/name and bucket ID/name belong to the same organization; verify token scope on the right bucket.

### Scenario F — Newly Created Token on Cloud Dedicated Immediately Returns 401

A token was just created via the Management API. The first write request returns 401.

**Possible Cause:** The token has not finished activating/propagating across the cluster.

**Resolution:** Verify token creation response and permissions, wait a short documented interval, and retry. If it still fails, check cluster/database scope before creating a new token.

### Scenario G — Core v3.10 Switched v2 Write from 401 to 403

A client previously treated 401 as missing permissions, yet after upgrading the server to Core v3.10, a valid token lacking `WRITE` receives 403.

**Cause:** Response contract change on `/api/v2/write`.

**Resolution:** Update error classification logic per version/API endpoint. Clients should treat 401 as a credential issue and 403 as permission denial in the new version, while still reading the body and accounting for endpoint differences.

---

## 10. Retries and Error Handling: Do Not Turn Permission Errors into Write Loops

| Error Type | Auto-Retry? | Action |
| --- | --- | --- |
| 401 | Do not retry continuously | Check credential, scheme, token type |
| 403 | Do not retry continuously | Check permissions and action/resource |
| 404 | Do not retry continuously | Check endpoint and resource name/namespace |
| 400 | Do not retry same request | Fix body/parameters |
| 409 | Retry only if operation is idempotent and conflict may be transient | Inspect resource state |
| 413 | Do not retry same batch | Split into smaller payloads |
| 422 | Do not retry same request | Fix data/request semantics |
| 429 | Yes, with backoff | Slow down, honor `Retry-After` if present |
| 5xx/503 | Controlled retries | Exponential backoff, cap attempts, track request ID |

### 10.1. Do Not Blindly Retry Write Batches

Some endpoints can write part of a batch before returning an error. When the response indicates a partial write:

1. Save the response body and rejected line details.
2. Determine which lines were accepted.
3. Retry only the rejected lines after fixing the cause.
4. Do not resend the whole batch if duplicate semantics could alter existing data.

401/403/404 errors generally do not resolve on their own by resending the same request. Continuous retries only bloat logs and server load.

### 10.2. Do Not Fix Errors by Granting Broad Permissions

If a token merely lacks `WRITE` on one database, grant `WRITE` on that database. Avoid:

- Using an admin token for every Telegraf agent.
- Using a management token for the data plane.
- Granting `ALL` when only `READ` is needed.
- Granting wildcard access to all databases when an app only writes to one database.
- Sharing one token across dashboards, collectors, ETL, and provisioning.

Separating tokens by role limits blast radius if a token leaks and makes permission failures easier to diagnose.

---

## 11. Lab Exercise: Classifying Three Different Errors

Suppose you have a lab environment:

- Target database or bucket: `sensor_lab`.
- A read token: `sensor-read`.
- A write token: `sensor-write`.
- A non-existent database: `sensor_missing`.

### Step 1 — Verify the Token Can Read

Use `sensor-read` to query a database with `READ` permission granted. Record status and response body. If the request fails, verify the credential before testing other resources.

### Step 2 — Attempt Write Using a Read-Only Token

Send a lab point using token `sensor-read`:

~~~bash
curl --request POST \
  "https://<INFLUX_HOST>/api/v2/write?org=<ORG>&bucket=sensor_lab&precision=ns" \
  --header "Authorization: Token $SENSOR_READ_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'sensor,device_id=s01 temperature_c=24.5 1704067200000000000'
~~~

Observations to record: whether the token authenticated, whether the endpoint returned 401 or 403 per product/version, and what missing permission the body reports. Do not assume statuses must be identical across endpoints.

### Step 3 — Attempt Write to a Non-Existent Resource

Use a write token authorized on the lab database/bucket, replacing the resource name with `sensor_missing`. Record status and body.

Goal is comparing:

- Valid token lacking permission.
- Valid token with permission on resource A targeting non-existent resource B.

If the token lacks permission to list resources, ask an admin to verify the resource before concluding.

### Step 4 — Fill Out the Lab Report

| Test | Status | Body/Error | Conclusion |
| --- | --- | --- | --- |
| Query resource with READ granted | | | Authentication + READ |
| Write using READ-only token | | | Authorization |
| Write to non-existent resource | | | Resource resolution |
| Request wrong endpoint path | | | API routing/product mismatch |

**Completion Criterion:** You can explain which layer each error belongs to, cite evidence, and propose the minimal permission/resource fix needed.

---

## 12. Self-Check Questions

**Question 1.** A token is valid yet only has READ permission; the client sends a write. Is this authentication or authorization?  
**Answer:** Authorization. The token may have authenticated, yet lacks the `WRITE` action on the resource. Status codes can vary by endpoint/version.

**Question 2.** InfluxDB 1.x returns 403 for a logged-in user lacking WRITE on a database. Should you reset the password?  
**Answer:** No. Check `GRANTS` and grant `WRITE` if permitted by business requirements.

**Question 3.** An InfluxDB 2.x bucket exists, yet the request returns 404. What should be checked?  
**Answer:** Organization ID/name, which organization owns the bucket, token scope, cluster/region, and API path. A bucket in another organization is not the target the request specified.

**Question 4.** A Cloud Dedicated management token has full admin rights, yet Data API writes fail. Why?  
**Answer:** The Data API requires a database token; management tokens are for the Management API. The two tokens are not interchangeable.

**Question 5.** Core returns 403 when a database token calls `/ping`. Is the token broken?  
**Answer:** Not necessarily. Health endpoints can require system permissions; a database token only holds permissions on a database.

**Question 6.** An InfluxDB 1.x query returns HTTP 200, yet JSON contains `results[].error`. Did the query succeed?  
**Answer:** No. Read the body and classify the statement/resource error; HTTP 200 alone is insufficient.

**Question 7.** Right after creating a database token on Cloud Dedicated, the first request returns 401. What should you do?  
**Answer:** Check token and scope, wait for token propagation time, and retry. Documentation notes activation can take seconds to minutes.

**Question 8.** Upgrading Core from v3.9 to v3.10 changed v2-compatible writes from 401 to 403 when a valid token lacks WRITE. What should the client update?  
**Answer:** Update error classification by version/endpoint and avoid relying on 401/403 in isolation. Read response bodies and permission scopes.

---

## 13. Pre-Escalation Troubleshooting Checklist

### Authentication

- [ ] Confirmed right host, cluster, region, and product.
- [ ] Confirmed whether endpoint expects `Basic`, `Token`, or `Bearer` scheme.
- [ ] Credential was copied completely and belongs to the right instance.
- [ ] Token is not revoked/expired and has passed propagation time.
- [ ] Not using a management token in place of a database token or vice versa.

### Authorization

- [ ] Identified action as READ, WRITE, or management.
- [ ] Token/user holds permissions on the exact database, bucket, or system resource.
- [ ] Permissions verified via an authorized administrative principal.
- [ ] Did not grant admin or wildcard permissions just to test.
- [ ] Checked version/endpoint for specific status-code conventions.

### Resource and Endpoint

- [ ] Endpoint path is supported by the product.
- [ ] Database/bucket/organization name or ID is exact.
- [ ] Resource resides in the right organization, region, and cluster.
- [ ] If using v1 compatibility, DBRP mapping is correct.
- [ ] Distinguished path 404 from resource 404.
- [ ] Read the response body, even when HTTP status is 200.

### Operations

- [ ] Logs contain no tokens/passwords.
- [ ] Saved request ID, timestamp, version, endpoint, and status.
- [ ] Not retrying 401/403/404 continuously.
- [ ] Checked partial writes before retrying batches.
- [ ] Permission changes are minimally scoped and documented.

**Principle:** Authentication proves the request carries an accepted credential; authorization decides what that credential may do; resource resolution determines which target object the request addresses. Accurate diagnosis combines **HTTP status, response body, version, endpoint, principal, and resource scope**. A single 401/403/404 code alone is insufficient to pinpoint root cause across all InfluxDB products.

## Official References

1. [InfluxDB 1.x — Authentication and authorization](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/) — enabling authentication, READ/WRITE/ALL privileges, and HTTP errors.
2. [InfluxDB 1.x — Write API](https://docs.influxdata.com/influxdb/v1/api/write/) — 400/401/404/413 responses and non-existent database errors.
3. [InfluxDB 1.x — Write data guide](https://docs.influxdata.com/influxdb/v1/guides/writing_data/) — examples of missing databases, field type conflicts, and response bodies.
4. [InfluxDB 2.x — API response codes](https://docs.influxdata.com/influxdb/v2/api/response-codes/) — distinguishing 401, 403, 404, 422, and 429.
5. [InfluxDB 2.x — Security and access endpoints](https://docs.influxdata.com/influxdb/v2/api/security-and-access-endpoints/) — token authorization and API permission requirements.
6. [InfluxDB 2.x — API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/) — creating, managing, and scoping tokens.
7. [InfluxDB 3 Core — Authentication](https://docs.influxdata.com/influxdb3/core/api/authentication/) — Bearer/Token/Basic and compatibility authentication.
8. [InfluxDB 3 Core — Authentication and authorization internals](https://docs.influxdata.com/influxdb3/core/reference/internals/authentication/) — ABAC, principal, action, resource, and permissions.
9. [InfluxDB 3 Core — Manage tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/) — admin tokens, resource tokens, and authorization.
10. [InfluxDB 3 Core — Query API](https://docs.influxdata.com/influxdb3/core/api/query-data/) — 401/403/404 responses on native query endpoints.
11. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/) — v3.10 change of `/api/v2/write` from 401 to 403 when token lacks permission.
12. [InfluxDB Cloud Serverless — Response codes](https://docs.influxdata.com/influxdb3/cloud-serverless/api/response-codes/) — status codes for credentials, permissions, resources, and quotas.
13. [InfluxDB Cloud Dedicated — Data API authentication](https://docs.influxdata.com/influxdb3/cloud-dedicated/api/data-api/authentication/) — database tokens and authentication schemes.
14. [InfluxDB Cloud Dedicated — Security internals](https://docs.influxdata.com/influxdb3/cloud-dedicated/reference/internals/security/) — distinguishing database tokens from management tokens.
15. [InfluxDB Cloud Dedicated — Database tokens](https://docs.influxdata.com/influxdb3/cloud-dedicated/admin/tokens/database/) — database read/write permissions and token creation.
16. [InfluxDB Clustered — Write troubleshooting](https://docs.influxdata.com/influxdb3/clustered/write-data/troubleshoot/) — distinguishing 401, 403, 404, and partial writes.
