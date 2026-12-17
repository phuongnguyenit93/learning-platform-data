# API Tokens, Organizations, and Bucket Permissions in InfluxDB 2.x

## Objective and Scope

InfluxDB OSS 2.x uses API tokens to authenticate requests and determine exactly which resources a request is permitted to act upon. An organization defines the workspace; a bucket is where time-series data belonging to an organization is stored. When issuing a token, you must specify the right organization, the right bucket, and the exact read/write actions the application actually needs.

This lesson focuses on **InfluxDB OSS 2.x** with the `/api/v2` API, the `influx` CLI, and the TSM model. Some operations on InfluxDB Cloud (TSM) differ, especially creating organizations and Operator tokens. Do not apply OSS examples verbatim to Cloud or InfluxDB 3.

After this lesson, you will be able to:

- Distinguish user, organization member, organization owner, bucket, and authorization.
- Understand the scope of Operator tokens, All Access tokens, and Read/Write tokens.
- Create read-only or write-only tokens for one or more specific buckets.
- Use the CLI and HTTP API to create, inspect, deactivate, and delete tokens.
- Understand why membership permissions in the UI do not equate to API token permissions.
- Manage token lifecycles, service accounts, and security changes introduced in InfluxDB 2.9.

## 1. Security Model: User, Organization, Bucket, and Authorization

### 1.1. Objects with Different Roles

| Object | Role | Example |
|---|---|---|
| User | Login identity in InfluxDB; can belong to one or more organizations | `telegraf-prod`, `grafana-reader` |
| Organization | Workspace grouping users, buckets, and resources like dashboards, tasks, and checks | `factory-prod` |
| Organization owner | Member with permissions to administer the organization and manage members | Platform operations team |
| Organization member | User added to an organization; member role applies primarily in the UI | Engineer viewing dashboards |
| Bucket | Storage area for time-series data, belonging to exactly one organization with its own retention | `machine-metrics` |
| Authorization | Record containing permissions and the API token used to authenticate requests | Token with write-only access to `machine-metrics` |

An organization is a workspace for a group of users. Dashboards, tasks, buckets, and other resources are created in the context of that organization. Each bucket belongs to one organization; a bucket also has a retention period defining how long data is kept.

### 1.2. Permission Check Flow

When a client sends a request to InfluxDB, the token is used for authentication. InfluxDB checks the authorization attached to the token and determines the action/resource requested.

```mermaid
flowchart TD
    A["Client: Telegraf / Grafana / application"] --> B["HTTP request + API token"]
    B --> C["InfluxDB OSS 2.x"]
    C --> D{"Token valid and active?"}
    D -- "No" --> E["Reject request"]
    D -- "Yes" --> F["Read authorization permissions"]
    F --> G{"Correct organization, resource, and action?"}
    G -- "No" --> E
    G -- "Yes" --> H["Execute read or write"]
```

A token does not just prove the client knows a secret. The token also restricts what the request is allowed to do. A token that only has write permission on bucket `machine-metrics` will not automatically have permission to read that bucket, read the `audit` bucket, create new buckets, or administer the organization.

### 1.3. Organization Is the Resource Ownership Scope

Organization ID (`orgID`) is an important identifier when creating authorizations via the API. A token is created for an organization; permissions inside the token specify the resource types or resource IDs that the token is allowed to read/write.

Do not confuse organizations with buckets:

- An organization contains and manages multiple buckets.
- A bucket stores time-series data and has a retention period.
- A token can be scoped to a single bucket using the bucket ID.
- A token with permissions in organization A does not implicitly have permissions in organization B.

InfluxDB OSS Operator tokens are an instance-wide exception: the token has permissions across all organizations. Do not use this token in Telegraf, Grafana, or business applications.

### 1.4. Bucket Retention Is Not a Permission

The retention period specifies how long old data is kept in a bucket. This is a data lifecycle policy, independent of read/write permissions:

| Setting | Meaning |
|---|---|
| `30d` | Retain data for 30 days |
| `72h` | Retain data for 72 hours |
| `0` | Infinite retention in InfluxDB OSS 2.x |

A token with `write` permission cannot change retention merely because it can write data. Creating/updating buckets requires the corresponding bucket management permission.

## 2. Three API Token Types in InfluxDB OSS 2.x

### 2.1. Operator Token

An Operator token grants read/write permissions on all resources across all organizations in an InfluxDB OSS instance. This token is typically created during initial setup and used for instance-level administration.

Characteristics:

- Broadest scope in OSS 2.x.
- Can administer multiple organizations and resources.
- The most sensitive credential among common token types.
- If compromised, an attacker can access multiple organizations.

Reserve Operator tokens strictly for bootstrapping, administration, and controlled recovery procedures. Do not place this token in Telegraf configs, regular application environment variables, dashboard data sources, or daily CI pipelines.

### 2.2. All Access Token

An All Access token grants read/write permissions on all resources within **a single organization**. This token is useful for organization administrators or administrative processes scoped to a single workspace.

An All Access token is not the default choice for ingest/query applications. If a Telegraf agent only writes to one bucket, grant `write` to that bucket instead of organization-wide permissions.

### 2.3. Read/Write Token

A Read/Write token allows granting separate `read`, `write`, or both actions on one or more buckets.

Examples:

| Component | Required Permission |
|---|---|
| Telegraf only sending metrics | `write` to the metrics bucket |
| Grafana only reading data | `read` on the buckets queried by the dashboard |
| Aggregation app reading and writing results | `read` on source bucket, `write` on destination bucket |
| Data verification script | `read` on the buckets to inspect |

Read/Write tokens are the right choice for service accounts because their scope can be narrowed by bucket and action.

### 2.4. Quick Comparison

| Token | Scope | Used For |
|---|---|---|
| Operator | All organizations and resources in the OSS instance | Instance administration, bootstrap |
| All Access | All resources within one organization | Organization administration |
| Read/Write | One or more buckets, by read/write action | Telegraf, Grafana, applications, and integrations |

`--operator` is a flag for InfluxDB OSS. InfluxDB Cloud (TSM) does not follow this model for creating multi-organization Operator tokens.

## 3. Distinguishing Organization Member Permissions from API Token Permissions

### 3.1. Membership Does Not Replace Token Permissions

In InfluxDB OSS, owner/member are roles associated with an organization and are used in the UI context. The API documentation clearly distinguishes membership permissions from API token permissions:

- An Owner can manage the organization, delete the organization, and manage member permissions.
- A Member is a user belonging to the organization.
- Member roles are used in the UI.
- API requests are authorized according to the permissions in the token's authorization.

Therefore, adding a user as a member does not mean every API token of that user has permission to read/write every bucket. Conversely, broad UI privileges should not be used as an excuse to issue broad tokens to applications.

### 3.2. Tokens Can Be Scoped to a User

An authorization can include `userID` to specify the user to whom the token is scoped. If no user scope is specified, the authorization is bound to the user creating the token. InfluxDB specifies that a token stops working when the user who created it is deleted.

For long-running integrations, create dedicated service users, for example:

- `telegraf-prod`: write-only metrics token.
- `grafana-prod`: read-only dashboard data token.
- `rollup-worker`: token reading source bucket and writing result bucket.

Separating users and tokens by workload helps with inventory, revocation, and incident investigation. InfluxDB documentation also recommends using a generic user to create/manage tokens for writing data.

### 3.3. Creating a Service User in OSS

Creating a user in OSS 2.x requires an Operator token. The CLI can attach the new user to a specified organization:

```bash
influx user create \
  --host "$INFLUX_HOST" \
  --org "factory-prod" \
  --name "telegraf-prod" \
  --password "$SERVICE_USER_PASSWORD" \
  --token "$OPERATOR_TOKEN"
```

`SERVICE_USER_PASSWORD` is the user's own secret; do not place real passwords directly in documentation, committed scripts, or shared command history. Ingest applications typically use API tokens and do not need to log in with username/password on every write.

If a user already exists and needs to be added to an organization, use `influx org members add` with the user ID. Grant owner only when the user genuinely needs to administer the organization; a service account does not need the owner role to write metrics.

### 3.4. Deleting a User Is Not the Sole Token Revocation Process

When offboarding a user or replacing an integration:

1. List authorizations attached to the user.
2. Deactivate or delete tokens that are no longer needed.
3. Update applications to a new token if the workload remains active.
4. Only then remove the user or membership according to the administrative process.

Do not rely on deleting a user as the sole method to revoke tokens; token revocation should be deliberate and verified.

## 4. Designing Bucket Permissions by Least Privilege

### 4.1. Grant Only the Action the Application Needs

`read` and `write` are two separate actions:

| Action | Capability |
|---|---|
| `read` | Read granted data/resources |
| `write` | Write or perform write operations on granted resources |

A Telegraf output that only writes data usually needs only `write`. A Grafana data source that only queries data usually needs only `read`. Do not grant both if one is unnecessary.

### 4.2. Grant Only the Necessary Buckets

For example, organization `factory-prod` has:

| Bucket | Purpose | Retention |
|---|---|---|
| `machine-metrics` | Machine metrics | 30 days |
| `environment` | Temperature/humidity | 90 days |
| `audit-events` | Audit events | 365 days |

Telegraf on production line A only sends metrics to `machine-metrics`. Telegraf's token does not need permissions on `environment` or `audit-events`.

A token can contain multiple permission entries if a workload needs multiple buckets. List each bucket and action explicitly; do not switch to all-buckets permissions just for configuration convenience.

### 4.3. Bucket ID vs. Bucket Name

CLI flags `--read-bucket` and `--write-bucket` accept a **bucket ID**, not a bucket name. Bucket names help operators identify them; IDs are the resource identifiers used to scope permissions.

Retrieve IDs via:

```bash
influx bucket list \
  --host "$INFLUX_HOST" \
  --org "factory-prod" \
  --token "$OPERATOR_TOKEN"
```

Record bucket IDs in internal management configuration alongside the organization/bucket names, but do not put tokens in the inventory. When a bucket is deleted and recreated, the new bucket gets a different ID; verify and reissue token scopes if workloads are moved to the new bucket.

### 4.4. Distinguishing Specific Bucket Permissions from Organization-Wide Bucket Permissions

The flag names look similar, but their scopes differ:

| Flag | Scope |
|---|---|
| `--read-bucket <ID>` | Read permission for a specific bucket |
| `--write-bucket <ID>` | Write permission for a specific bucket |
| `--read-buckets` | Read permission for all buckets in the organization |
| `--write-buckets` | Permission to create and update buckets in the organization |

An application writing time-series data to a bucket typically needs `--write-bucket <ID>`, not `--write-buckets`. Bucket management is a control-plane permission, distinct from writing points to a bucket.

Similarly, `--read-buckets` has a broader scope than `--read-bucket <ID>`. A data source querying a single bucket should use a bucket-specific permission; grant permission to read all organization buckets only when the workload genuinely requires access to all that data.

## 5. Creating API Tokens with the `influx` CLI

### 5.1. Identify Host, Organization, and Bucket

The examples below assume InfluxDB OSS 2.x is running at `https://influx.example.internal:8086`. Substitute host, organization, and bucket ID for your environment.

List organizations:

```bash
influx org list \
  --host "$INFLUX_HOST" \
  --token "$OPERATOR_TOKEN"
```

List buckets in an organization:

```bash
influx bucket list \
  --host "$INFLUX_HOST" \
  --org "factory-prod" \
  --token "$OPERATOR_TOKEN"
```

Save the necessary organization ID and bucket ID. In scripts, place them in environment variables or secret configuration; do not hard-code production values if the repository is shared.

### 5.2. Creating a Write-Only Token for Telegraf

Example for service user `telegraf-prod` allowed to write only to bucket `machine-metrics`:

```bash
influx auth create \
  --host "$INFLUX_HOST" \
  --org "factory-prod" \
  --token "$OPERATOR_TOKEN" \
  --user "telegraf-prod" \
  --write-bucket "$MACHINE_METRICS_BUCKET_ID" \
  --description "telegraf:factory-prod:machine-metrics:write"
```

The returned token is the secret Telegraf uses. Save the token in a secret manager or controlled vault; do not put the raw token in committed configuration files.

### 5.3. Creating a Read-Only Token for Grafana

Data source that only needs to query bucket `machine-metrics`:

```bash
influx auth create \
  --host "$INFLUX_HOST" \
  --org "factory-prod" \
  --token "$OPERATOR_TOKEN" \
  --user "grafana-reader" \
  --read-bucket "$MACHINE_METRICS_BUCKET_ID" \
  --description "grafana:factory-prod:machine-metrics:read"
```

This token has no `write` permission. If the dashboard also needs to read bucket `environment`, add another `--read-bucket` with that bucket's ID.

### 5.4. Creating a Token with Read and Write on the Same Bucket

A data processing service may read raw data and write results to the same bucket:

```bash
influx auth create \
  --host "$INFLUX_HOST" \
  --org "factory-prod" \
  --token "$OPERATOR_TOKEN" \
  --read-bucket "$MACHINE_METRICS_BUCKET_ID" \
  --write-bucket "$MACHINE_METRICS_BUCKET_ID" \
  --description "rollup-worker:machine-metrics:read-write"
```

If the service reads from a source bucket and writes to a destination bucket, grant `--read-bucket` for the source ID and `--write-bucket` for the destination ID. Do not grant write permission on the source bucket if the logic does not need to modify or append data there.

### 5.5. When to Use All Access or Operator

All Access token:

```bash
influx auth create \
  --host "$INFLUX_HOST" \
  --org "factory-prod" \
  --token "$OPERATOR_TOKEN" \
  --all-access \
  --description "org-admin:factory-prod"
```

Operator token (InfluxDB OSS only):

```bash
influx auth create \
  --host "$INFLUX_HOST" \
  --token "$OPERATOR_TOKEN" \
  --operator \
  --description "instance-operator"
```

These two examples illustrate administrative privileges, not application configuration templates. Creating Operator/All Access tokens via the CLI requires `influx` CLI version 2.5.0 or higher to avoid a documented issue in CLI 2.4.

### 5.6. Saving and Inspecting Tokens

List tokens:

```bash
influx auth list \
  --host "$INFLUX_HOST" \
  --org "factory-prod" \
  --user "telegraf-prod" \
  --token "$OPERATOR_TOKEN"
```

Record administrative fields such as authorization ID, description, user, organization, status, and permissions. The authorization ID is used to disable or delete the token; it is not the secret token value.

The token value is typically provided only upon authorization creation. Save it immediately in a secret store. Do not assume having the authorization ID lets you recover the token value later.

## 6. Creating Authorizations via the HTTP API

### 6.1. Permission Structure

Endpoint to create an authorization:

```http
POST /api/v2/authorizations
```

Important request body fields:

| Field | Meaning |
|---|---|
| `orgID` | Organization owning the authorization |
| `userID` | User the token is scoped to; optional depending on use case |
| `description` | Description of the token's purpose |
| `permissions` | List of at least one permission |
| `permissions[].action` | `read` or `write` |
| `permissions[].resource.type` | Resource type, e.g., `buckets` |
| `permissions[].resource.id` | ID of the specific resource |
| `status` | `active` or `inactive`; defaults to active |

Inside a permission, `resource.type` applies the permission to all resources of that type. When only one bucket is needed, provide `resource.id` to restrict it to that exact bucket.

### 6.2. Creating a Write-Only Token for One Bucket

Example creating a token for the Telegraf service user:

```bash
curl --request POST \
  "$INFLUX_HOST/api/v2/authorizations" \
  --header "Authorization: Token $OPERATOR_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "description": "telegraf:factory-prod:machine-metrics:write",
    "orgID": "'"$ORG_ID"'",
    "userID": "'"$TELEGRAF_USER_ID"'",
    "status": "active",
    "permissions": [
      {
        "action": "write",
        "resource": {
          "type": "buckets",
          "id": "'"$MACHINE_METRICS_BUCKET_ID"'",
          "orgID": "'"$ORG_ID"'"
        }
      }
    ]
  }'
```

The response contains the authorization ID and the new token value. Handle the response only in a trusted environment; do not log the full response in CI logs or HTTP proxy logs because it may contain secrets.

### 6.3. Creating a Read and Write Token

To grant both actions on the same bucket, add two permission entries:

```json
{
  "orgID": "ORG_ID",
  "userID": "SERVICE_USER_ID",
  "description": "rollup:machine-metrics:read-write",
  "status": "active",
  "permissions": [
    {
      "action": "read",
      "resource": {
        "type": "buckets",
        "id": "MACHINE_METRICS_BUCKET_ID",
        "orgID": "ORG_ID"
      }
    },
    {
      "action": "write",
      "resource": {
        "type": "buckets",
        "id": "MACHINE_METRICS_BUCKET_ID",
        "orgID": "ORG_ID"
      }
    }
  ]
}
```

This is an illustrative JSON body; replace placeholder IDs with real IDs. Do not use a bucket name instead of a bucket ID in `resource.id`.

### 6.4. Permissions Required to Create Tokens

Requests to create an authorization require:

- `write-authorizations`.
- `write-user` for the user to whom the authorization is scoped.

Therefore, a token with only write permission on a bucket cannot create other tokens. This is by security design: ingest permission does not imply credential management permission.

### 6.5. Listing Authorizations and Protecting Responses

API:

```http
GET /api/v2/authorizations
```

Reading authorizations requires `read-authorizations` and `read-user` for the scoped user. You can filter by `orgID`, `org`, `userID`, or `user`.

InfluxDB OSS API documentation warns that responses from the list authorizations endpoint may contain API token values in plaintext. Therefore:

- Restrict the `read-authorizations` permission.
- Do not call this endpoint from regular business applications.
- Do not log full JSON responses.
- Do not paste outputs into tickets, chats, or unprotected monitoring systems.

Starting in InfluxDB OSS 2.9, token hashing protects tokens stored on disk; that does not make exporting or logging secrets from API responses safe.

## 7. Using Tokens in Requests

### 7.1. Sending Data to a Bucket

Example writing line protocol to `machine-metrics`:

```bash
curl --request POST \
  "$INFLUX_HOST/api/v2/write?org=factory-prod&bucket=machine-metrics&precision=s" \
  --header "Authorization: Token $TELEGRAF_WRITE_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-raw 'machine,site=line-a temperature=72.5,pressure=1.8 1765000000'
```

A successful request returns `204 No Content`. The token only needs `write` permission on the specified bucket. If the token lacks read permission, queries with the same token must still be rejected.

### 7.2. Querying Data with Flux

Example querying the last 15 minutes:

```bash
curl --request POST \
  "$INFLUX_HOST/api/v2/query?org=factory-prod" \
  --header "Authorization: Token $GRAFANA_READ_TOKEN" \
  --header "Content-Type: application/vnd.flux" \
  --header "Accept: application/csv" \
  --data 'from(bucket: "machine-metrics")
    |> range(start: -15m)
    |> filter(fn: (r) => r._measurement == "machine")'
```

The token needs `read` permission on the bucket. The query endpoint requires the organization to establish context; the token's permissions are still checked independently.

### 7.3. Organization and Bucket in the URL Do Not Grant Permissions

Specifying `org=factory-prod` and `bucket=machine-metrics` in the URL only designates the target resource. It does not grant permissions to the token. The token must still hold the appropriate permissions for that bucket.

Similarly, renaming a bucket or guessing a bucket ID does not bypass permission checks.

## 8. Deactivating, Reactivating, and Deleting Tokens

### 8.1. Temporary Deactivation

When a token is suspected of compromise, or an integration must be paused for investigation, set the authorization to `inactive`:

```bash
influx auth inactive \
  --host "$INFLUX_HOST" \
  --id "$AUTH_ID" \
  --token "$OPERATOR_TOKEN"
```

Inactive tokens are rejected by InfluxDB. They can be reactivated once verified safe:

```bash
influx auth active \
  --host "$INFLUX_HOST" \
  --id "$AUTH_ID" \
  --token "$OPERATOR_TOKEN"
```

### 8.2. Deleting Unused Tokens

```bash
influx auth delete \
  --host "$INFLUX_HOST" \
  --id "$AUTH_ID" \
  --token "$OPERATOR_TOKEN"
```

Deleting an authorization revokes the token. Delete only after identifying which workloads use the token and migrating them to a replacement credential if needed.

### 8.3. Deactivating via HTTP API

Set status to inactive:

```bash
curl --request PATCH \
  "$INFLUX_HOST/api/v2/authorizations/$AUTH_ID" \
  --header "Authorization: Token $OPERATOR_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"status":"inactive"}'
```

Delete authorization:

```bash
curl --request DELETE \
  "$INFLUX_HOST/api/v2/authorizations/$AUTH_ID" \
  --header "Authorization: Token $OPERATOR_TOKEN"
```

`PATCH` only updates the description or `active`/`inactive` status; this endpoint does not change read/write permissions. `DELETE` revokes the authorization.

### 8.4. Permissions Cannot Be Modified After Creation

InfluxDB does not allow changing the read/write permissions of an already created token. If a token needs new permissions or needs its scope narrowed:

1. Create a new token with the exact permission set.
2. Update the secret in the application/Telegraf/Grafana.
3. Verify requests using the new token.
4. Deactivate the old token.
5. Monitor authentication errors during the transition.
6. Delete the old token after confirming no clients still use it.

This is a controlled rotation process that avoids disrupting all ingest/query traffic when changing tokens.

## 9. Token Hashing in InfluxDB OSS 2.9+

### 9.1. Behavior by Version

| InfluxDB OSS Version | Token Hashing |
|---|---|
| 2.7 and earlier | Not supported |
| 2.8.x | Supported, disabled by default |
| 2.9.0 and later | Enabled by default |

Token hashing stores tokens as hashes on disk. If an attacker only obtains a copy of the metadata/database files, they cannot directly use the hashed token strings to authenticate.

### 9.2. What to Do Before Upgrading to 2.9+

When `influxd` 2.9.0 starts with default token hashing:

1. Existing unhashed tokens are converted to hashes.
2. Original token strings cannot be recovered from the hashes.
3. Newly created tokens with hashing enabled are also stored as hashes.
4. Clients holding plaintext tokens continue authenticating normally.

Before the first startup on 2.9.0, inventory and securely store all tokens still in use, especially the Operator token. Do not assume token strings can be retrieved from the database after upgrading.

### 9.3. If a Token Is Lost

With hashing enabled, hashes cannot be decrypted to recover old tokens. Create a replacement token with the same permission scope, update clients, and revoke the old authorization. If the Operator token is lost, follow the InfluxDB OSS authentication recovery procedure; do not attempt to extract plaintext from the hash.

If there is any chance of needing to downgrade to InfluxDB 2.7 or earlier, carefully read the downgrade/token hashing documentation before enabling hashing. Downgrading after tokens have been hashed can lose tokens stored in metadata.

## 10. Secure Token Operations

### 10.1. Storing Secrets

- Store tokens in a secret manager/password vault.
- Restrict which humans and services can read secrets.
- Use HTTPS/TLS for API requests outside local test environments.
- Do not place tokens in URLs, query strings, source code, Docker images, or configuration files committed to Git.
- Do not enable HTTP debug in production if output may contain `Authorization` headers.
- Restrict read permissions on CLI config files because they may contain tokens.

The CLI allows taking credentials from flags, environment variables, or the active config. The precedence order is command-line flag, environment variable, then CLI config. In automation, prefer secret injection or a secret manager; avoid recording tokens directly in shell history or process logs.

### 10.2. Using Description Conventions

The description should answer who owns the token, which workload uses it, which organization/bucket it targets, and which actions are granted.

Examples:

```text
telegraf:factory-prod:machine-metrics:write
grafana:factory-prod:machine-metrics:read
rollup:factory-prod:machine-metrics:read-write
```

Do not put the token value in the description. Description is inventory metadata, not a place to store secrets.

### 10.3. Scheduled and Incident Rotation

Schedule reviews for:

- Tokens without an owner or description.
- Tokens belonging to departed employees or decommissioned services.
- Tokens with `all-access`/`operator` permissions used in applications.
- Tokens with both read and write permissions when the workload only needs one action.
- Tokens accessing more buckets than the workload's scope requires.
- Tokens unused for a long time or lacking a rotation process.

When token exposure is suspected, deactivate the authorization first, then issue a replacement token and investigate logs. Do not wait for the regular rotation cycle to handle a leaked token.

### 10.4. Distinguishing Data-Write Tokens from Bucket-Admin Tokens

`--write-bucket <ID>` grants write access to a specific bucket. `--write-buckets` is the permission to create/update organization buckets. A Telegraf agent that only writes metrics does not need permission to create, change retention on, or delete buckets.

Separate resource-administration credentials from workload runtime credentials to limit blast radius if a service token is compromised.

## 11. Common Error Matrix

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `401 Unauthorized` | Missing header, invalid token, inactive token, or insufficient permission | Check `Authorization: Token` header, authorization status, and bucket scope |
| `403 Forbidden` | Request denied by permission/resource or endpoint requires admin privileges | Compare action, resource type, bucket ID, and org ID |
| Query works, write fails | Token only has `read` | Create a token with `write` for the target bucket |
| Write works, query fails | Token only has `write` | Grant `read` if the workload genuinely needs to query |
| Bucket A works, bucket B fails | Token is scoped only to bucket A | Check bucket IDs in the permission list |
| Cannot list/read buckets | Missing appropriate bucket read permission or using wrong organization | Check `--read-bucket` for a specific bucket, `--read-buckets` if all buckets are needed, org, and current token |
| Cannot create authorization | Current token lacks `write-authorizations` or `write-user` | Use appropriate admin credential and target the right user scope |
| Token stops working after offboarding | Owning user was deleted or token was set inactive | Check user and authorization status |
| Cannot retrieve old token value | Token is displayed only at creation or is hashed on disk | Create a replacement token; do not attempt to recover from hash |
| CLI token has overly broad permissions | Unnecessarily used `--all-access`, `--operator`, `--read-buckets`, or `--write-buckets` | Create a new token scoped by specific bucket ID and action |

When debugging, verify in order: host/port, whether the token is sent, whether the token is still active, whether the organization is right, whether the bucket ID is right, and whether the permission has the right action. Avoid retrying with an Operator token in production just to "confirm" the error, as that masks the workload's scoping issue.

## 12. Hands-On Exercises

### Exercise A — Telegraf Writing to One Bucket Only

Organization `factory-prod` has buckets `machine-metrics` and `audit-events`. Telegraf only sends machine metrics. What permissions should the token have?

**Answer:** One `write` permission on the bucket ID of `machine-metrics`. No read needed, no permissions on `audit-events`, and no `write-buckets`.

### Exercise B — Read-Only Dashboard

Grafana queries two buckets `machine-metrics` and `environment`, without writing data.

**Answer:** Two `read` permissions, each bound to the corresponding bucket ID. Do not grant `write`.

### Exercise C — Adding a New Bucket for an Application

An application currently has a token that writes only to `machine-metrics`. Later the team creates bucket `environment` and wants the application to write to the new bucket as well.

**Answer:** Existing tokens cannot have permissions edited. Create a new token with `write` for both buckets, update the application's secret, verify writes succeed, then deactivate/delete the old token.

### Exercise D — Upgrading to 2.9

A server is preparing to upgrade from 2.8 to 2.9. Why is it necessary to inventory tokens before starting the new version?

**Answer:** 2.9 enables token hashing by default. Existing plaintext tokens are hashed on first startup and original strings cannot be recovered. Active tokens—especially the Operator token—must be saved before upgrading.

### Exercise E — Service User Deleted

A user created a write token. After deleting that user, Telegraf using that token can no longer write.

**Answer:** A token stops working when the user who created it is deleted. Use a generic service user, create a replacement token, update the workload, and only then offboard the user according to procedure.

## 13. Pre-Production Token Issuance Checklist

- [ ] Verified the exact product and version: InfluxDB OSS 2.x.
- [ ] Identified the organization and organization ID.
- [ ] Identified bucket name, bucket ID, and retention period.
- [ ] Determined whether the workload needs `read`, `write`, or both.
- [ ] Created a dedicated service user when the token serves a long-running integration.
- [ ] Scoped the authorization to the right organization/user.
- [ ] Granted permissions by bucket ID rather than organization-wide wherever possible.
- [ ] Distinguished `--write-bucket` from `--write-buckets`.
- [ ] No Operator or All Access tokens are used in business applications.
- [ ] Stored the token in a secret manager and avoided logging/committing it in source.
- [ ] Tested valid requests with the new token.
- [ ] Tested accessing an out-of-scope bucket and confirmed it is rejected.
- [ ] Recorded a description with owner/workload/org/bucket/action.
- [ ] Recorded the authorization ID for status management and revocation.
- [ ] Established a rotation and offboarding process.
- [ ] Checked token hashing if running or preparing to upgrade to 2.9+.

## 14. Official Documentation for Reference

1. [Manage API tokens — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/security/tokens/) — token types, permissions, and token hashing.
2. [Security and access endpoints — InfluxDB OSS v2 API](https://docs.influxdata.com/influxdb/v2/api/security-and-access-endpoints/) — creating/listing/updating/deleting authorizations and permission schema.
3. [influx auth create](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/auth/create/) — flags to create Operator, All Access, and bucket-specific tokens.
4. [influx auth list](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/auth/list/) — listing tokens by user/organization.
5. [influx auth delete](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/auth/delete/) — deleting authorizations.
6. [Update a token](https://docs.influxdata.com/influxdb/v2/admin/tokens/update-tokens/) — enabling/disabling tokens via UI, CLI, and API.
7. [Manage organizations](https://docs.influxdata.com/influxdb/v2/organizations/) — organizations, users, buckets, and members.
8. [Organizations API](https://docs.influxdata.com/influxdb/v2/api/organizations/) — organization and membership endpoints.
9. [Manage buckets](https://docs.influxdata.com/influxdb/v2/admin/buckets/) — bucket ownership and retention.
10. [Buckets API](https://docs.influxdata.com/influxdb/v2/api/buckets/) — listing/creating buckets and required API permissions.
11. [Create a user](https://docs.influxdata.com/influxdb/v2/users/create-user/) — creating users in InfluxDB OSS 2.x.
12. [InfluxDB OSS v2 release notes](https://docs.influxdata.com/influxdb/v2/reference/release-notes/influxdb/) — token hashing changes starting in 2.9.0.

**Takeaway:** Organization defines the workspace and resource ownership; bucket defines where data is stored; authorization defines which resources a token can read/write. Use Operator tokens for instance administration, All Access for administering one organization, and Read/Write tokens for workloads per bucket. When permissions change, create a new token, migrate clients, and revoke the old token. Before upgrading to InfluxDB OSS 2.9+, securely store required tokens because default token hashing makes old token strings unrecoverable once hashed.
