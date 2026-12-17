# Rotating, Revoking, Securely Storing, and Testing Expired Tokens

> **Chapter:** Security. **Scope:** Managing the lifecycle of API tokens used by applications, Telegraf, dashboards, and automation connecting to InfluxDB. This lesson focuses on creating replacement tokens, rolling rotations, deactivating/revoking, storing secrets, verifying expired tokens, and handling token leak incidents. Commands are distinguished across InfluxDB OSS 2.x, InfluxDB 3 Core, and InfluxDB 3 Enterprise/Cloud; never apply commands from one generation to another.

## 1. Tokens Are Access-Bearing Credentials

An InfluxDB API token both authenticates the client and determines which actions the client is allowed to perform. Anyone who obtains a token can exercise that token's exact permission scope until the token is deactivated, deleted, or expires according to the product's mechanism.

Tokens must be managed like service passwords:

- Do not commit tokens to Git, Docker images, source code, public config files, or operational docs.
- Do not send tokens via chat, email, issue trackers, or screenshots.
- Do not put tokens in URLs/query strings; URLs frequently appear in proxy logs, browser history, and telemetry.
- Do not print `Authorization` headers or raw tokens in logs.
- Transmit tokens only over HTTPS/TLS with server certificate verification enabled.
- Grant the minimum permission needed for one consumer and one specific resource.
- Each application, Telegraf agent, dashboard, or pipeline should have its own token for independent revocation.

A token is not a user identifier. A descriptive name like `telegraf-prod-east` helps operators recognize its purpose, but does not replace ownership, secret store access control, or change-control processes.

### Distinguishing Key Concepts

| Concept | Meaning |
|---|---|
| Token secret | Secret string sent by the client to authenticate |
| Token ID/name | Metadata used to list, describe, deactivate, or delete a token |
| Permission/scope | Set of actions and resources the token can access |
| Expiration | Time when the token automatically becomes invalid if the product supports TTL |
| Inactivation | Switching a token to a rejected state; can be reactivated if the product supports it |
| Revocation/deletion | Deleting or revoking a token; clients using it must be issued another token |
| Rotation | Creating a new secret, switching consumers to it, then deactivating/deleting the old secret |

**Rotation does not mean changing the token string in place on the server.** In InfluxDB OSS 2.x, an authorization's read/write permissions cannot be edited after creation. To change scope, you must create a new authorization with the right permissions and migrate clients to the new token.

## 2. How Token Mechanisms Change Across InfluxDB Generations

Before acting, identify the exact server, edition, and version. Do not rely on the name of the CLI installed on your workstation to infer the server's token type.

| Product | Token Types and Scope | Expiration / Revocation |
|---|---|---|
| InfluxDB OSS 2.x | Operator, All Access per organization, Read/Write per bucket | API tokens have `active`/`inactive` status; can be reactivated or deleted. The OSS 2.x authorization model does not provide per-token TTL, so external scheduled rotation is required |
| InfluxDB Cloud (TSM/v2) | v2-model API tokens, permissions by organization and bucket | Managed via Cloud token API/UI; do not infer TTL behavior from InfluxDB 3 mechanisms |
| InfluxDB 3 Core | Operator token `_admin` and named admin tokens; both have instance-wide admin privileges | Operator token does not expire and cannot be deleted; can be regenerated. Named admin tokens support expiry and deletion. Core has no resource/database tokens |
| InfluxDB 3 Enterprise | Admin tokens and resource tokens with fine-grained database/system permissions | Resource tokens support expiry; without expiry they stay valid until revoked. Operator token cannot be deleted |
| InfluxDB 3 Cloud | InfluxData-managed operator token, named admin tokens, and database/resource tokens | Database tokens can set an expiration date; named admin tokens can set expiry. Operator token is provider-managed |
| InfluxDB 1.x | Typically uses username/password and database/retention-policy grants; may have v1 compatibility auth when upgrading | Do not apply v2 `influx auth` commands when managing v1 users/auth |

### 2.1. InfluxDB OSS 2.x

Three important token types:

- **Operator token:** read/write permissions across all organizations on the instance. Use only for administration and break-glass access.
- **All Access token:** permissions on all resources within one organization.
- **Read/Write token:** specifies `read`, `write`, or both on one or more buckets.

A Telegraf token that only writes metrics usually needs only `write` permission on the target bucket. A dashboard that only reads data usually needs only bucket `read`. Do not use operator tokens or All Access tokens for routine ingest workloads.

The OSS 2.x authorization model has `active`/`inactive` status and permissions. OSS 2.x API/CLI documentation has no per-token expiry field or TTL option. Therefore, tokens do not expire automatically on a server-enforced schedule; organizations must track rotation dates in their secret/change management systems.

### 2.2. InfluxDB OSS 2.9.0 and Later: Token Hashing

InfluxDB OSS 2.9.0 enables on-disk token hashing by default:

- Existing tokens are converted to hashes the first time `influxd` starts with hashing enabled.
- New tokens are stored as hashes.
- Clients continue authenticating with the plaintext token they already hold; request behavior does not change.
- Once converted, the original token string cannot be recovered from the database file.

**Before the first startup on 2.9.0**, ensure active secrets remain saved in a secret manager, including the operator token required for certain restore operations. If a backup was created with hashing enabled, `influx restore --full` requires the operator token via `--operator-token`. Downgrading a database that has already run hashing to InfluxDB 2.7 or earlier can lose all stored tokens.

Token hashing protects tokens if InfluxDB internal data is copied. It does not protect plaintext tokens sitting in Telegraf configs, environment variables, CI logs, or compromised client hosts.

### 2.3. InfluxDB 3 Core

Core has two types of admin tokens:

- **Operator token `_admin`:** first admin token, full server permissions, never expires, cannot be edited or deleted. Can be regenerated via a command requiring the current operator token; this invalidates the old operator token.
- **Named admin token:** created by operators, also holds full admin permissions. Can have an expiry set on creation and can be deleted.

InfluxDB 3 Core **does not support resource/database tokens**. A named admin token is not a token scoped to read/write a single database. Do not issue named admin tokens to Telegraf, dashboards, or ingest applications just because the token name sounds specialized.

Keep the operator token in a break-glass vault with strict access controls. Normal regeneration requires the current token; if lost, InfluxDB 3 Core has a dedicated recovery server to regenerate it. Do not rotate the operator token like an everyday application secret.

### 2.4. InfluxDB 3 Enterprise and Cloud

These editions include resource/database tokens with specific permissions:

- `read` and/or `write` on selected databases.
- Can be granted across multiple databases or all databases if business requirements truly demand it.
- Can set `--expiry` at creation.
- The token secret is returned only upon creation; save it immediately in a secret store.

InfluxDB 3 Cloud distinguishes operator tokens, named admin tokens, and database tokens. The operator token is managed by InfluxData; customers do not retrieve or use it directly. Named admin tokens have instance-wide permissions; database tokens are for applications reading/writing data.

## 3. Standard Token Lifecycle

An auditable lifecycle should contain these stages:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Stored: save secret securely
    Stored --> Active: deploy to consumer
    Active --> Rotating: planned rotation
    Rotating --> NewActive: create and verify replacement
    NewActive --> OldInactive: switch consumers
    OldInactive --> Deleted: after observation period
    Active --> Revoked: leak or compromise
    NewActive --> Expired: TTL reached
    Expired --> Replaced: issue a new token
    Deleted --> [*]
    Revoked --> [*]
```

### 3.1. Creating a Token

When creating a token, record metadata:

- Name/description stating consumer, environment, owner, and purpose.
- Accessible organization and bucket/database.
- Granted read/write actions.
- Creator, creation timestamp, review/rotation date, or expiry.
- Reference name in the secret manager; never record the raw token in inventory.

Token secrets are usually displayed only once upon creation. If you miss or lose the secret string, create a new token and revoke the old one; do not try to extract the token from the database or logs.

### 3.2. Storing Secrets

Prefer a dedicated secret manager such as HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, Google Secret Manager, or your deployment platform's secret store. Scope secret read access by workload identity/service account and audit read, update, and delete operations.

If a small environment must use files:

- Place files outside the repository and image build context.
- Allow only the service account running the service to read them.
- Use minimal ACLs/permissions and encrypt disks/backups.
- Do not share one file across multiple environments.
- Maintain a secret rotation schedule and delete old copies.

Do not treat a `.env` file added to `.gitignore` as a secret manager. Files can still be copied into backups, shared workspaces, or build artifacts if excluded improperly.

### 3.3. Using Tokens

Clients send tokens in the HTTP `Authorization` header:

- InfluxDB v2: `Authorization: Token <token>` is standard; the API also supports Bearer on documented endpoints.
- InfluxDB 3 Core/Cloud: `Authorization: Bearer <token>` for the v3 API; v2-compatible endpoints can use `Authorization: Token`.

Use HTTPS only when tokens traverse a network. Enable certificate/hostname verification. Do not set `insecure_skip_verify = true` in production to bypass certificate errors; install the CA/certificate properly.

### 3.4. Rotation and Retirement

Safe rotation usually includes a brief overlap window:

1. Create a new token with the exact scope of the old token.
2. Save the new token in the secret manager.
3. Deploy the new token to each consumer.
4. Verify ingest/queries actually succeed.
5. Once all consumers have switched, inactivate or delete the old token.
6. Monitor for authentication errors and data gaps.
7. Delete the old token after the defined rollback window.

Do not revoke the old token before testing the new token, except during a leak requiring immediate containment. When rolling back, reactivate the old token only if it was not leaked and has not been deleted.

## 4. Storing Tokens Safely in Telegraf and Applications

### 4.1. Telegraf Writing to InfluxDB OSS 2.x

Create a token with write-only permission for Telegraf's bucket. In `telegraf.conf`, reference an environment variable instead of pasting the raw token:

```toml
[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "operations"
  bucket = "telegraf"
```

Telegraf substitutes `${INFLUX_TOKEN}` with the environment value before parsing configuration. The variable must be supplied to the exact process/service launching Telegraf; setting a variable in an admin terminal does not automatically inject it into a Windows Service, systemd service, or already running container.

Telegraf also supports secret stores. For plugin options supporting secrets, reference them as `@{store_id:secret_key}`. Secret stores avoid writing credentials into config files; secrets are resolved at runtime.

### 4.2. Telegraf Writing to InfluxDB 3 Core

Modern Telegraf can use the v3 output plugin:

```toml
[[outputs.influxdb_v3]]
  urls = ["https://influx3.example.internal:8181"]
  token = "${INFLUXDB3_AUTH_TOKEN}"
  database = "telemetry"
```

If running a v2-compatible workload or an older Telegraf version, the `influxdb_v2` plugin can write via the v2 compatibility API; for InfluxDB 3 Core, set `organization` to an empty string and `bucket` to the database name.

Permission note: InfluxDB 3 Core tokens are admin tokens. Core has no resource tokens to restrict writes to a single database. If the architecture requires an ingest credential narrowed to one database, use the resource token feature of InfluxDB 3 Enterprise/Cloud or re-evaluate deployment boundaries; do not assume a Core admin token is restricted by the database name in Telegraf's config.

### 4.3. Java Client

Java applications consume secrets injected from a secret manager at runtime:

```java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;

String url = System.getenv("INFLUX_URL");
String org = System.getenv("INFLUX_ORG");
String token = System.getenv("INFLUX_TOKEN");

if (url == null || org == null || token == null || token.isBlank()) {
    throw new IllegalStateException("InfluxDB connection secret is missing");
}

try (InfluxDBClient client = InfluxDBClientFactory.create(
        url, token.toCharArray(), org)) {
    // Use the client for the application's read/write operations.
}
```

The example above uses the Java Client for InfluxDB 2.x. Close the client on application shutdown. Do not log tokens in exception messages, committed application properties, actuator environment endpoints, or debug logs. For InfluxDB 3, choose the v3 client/API and its corresponding token mechanism.

### 4.4. Secrets Must Never Pass Through Logs or Command Lines

| Location | Risk | Handling |
|---|---|---|
| Git/source code | Token persists in commit history | Secret manager; if committed, revoke/rotate immediately |
| `telegraf.conf` | Anyone reading the file can grab the token | `${ENV}` or secret store |
| Docker image/layer | Token persists in pushed images | Inject secrets at runtime; rebuild image after removing |
| CI/CD logs | Token may be echoed or printed from command output | Mask secrets, disable shell tracing, never echo tokens |
| Shell history/process args | Token may remain in history or process listing | Use secret store/env injection; never put raw tokens in command arguments |
| URL/query string | Proxy/access logs can record the token | Use `Authorization` header only |
| HTTP debug trace | Headers may be dumped | Disable debug when credentials are present; redact `Authorization` |
| Tickets/chat/screenshots | Secret copied outside controlled systems | Share only token reference/ID, never the secret |

## 5. Rotating Tokens in InfluxDB OSS 2.x

### 5.1. Creating a Write-Only Token for Telegraf

Retrieve the bucket ID via the UI or `influx bucket list`. Use a service account permitted to create authorizations:

```bash
influx auth create \
  --org operations \
  --user telegraf_svc \
  --description "telegraf-prod-telemetry-write" \
  --write-bucket <TELEMETRY_BUCKET_ID>
```

The command returns the new token. Save it immediately in the secret manager under a versioned name, e.g., `influx/telegraf/prod/v2`. Do not grant `--all-access` or `--operator` to an agent that only writes metrics.

Read-only token for a dashboard:

```bash
influx auth create \
  --org operations \
  --user grafana_svc \
  --description "grafana-prod-telemetry-read" \
  --read-bucket <TELEMETRY_BUCKET_ID>
```

Actual required additional permissions may vary if the dashboard also reads tasks, dashboard metadata, or multiple buckets. Add permissions only for verified access errors; do not switch to All Access as a quick fix.

### 5.2. Inventory and Finding the Authorization ID

Use the UI at **Data (Load Data) → API Tokens** or the CLI:

```bash
influx auth list
```

Locate tokens by description, owner, scope, and status. Use `influx auth find --json` when cross-referencing authorization IDs; `active`, `inactive`, and `delete` operations use the ID rather than the token secret.

Do not send full token/API authorization outputs to logs or tickets. The `GET /api/v2/authorizations` API on OSS can return token values in plaintext; use it only when genuinely required, protect the output, and do not store it in centralized logging systems.

### 5.3. Temporary Deactivation

Obtain the authorization ID of the old token, then run:

```bash
influx auth inactive -i <AUTH_ID>
```

Inactive tokens are no longer accepted for authentication. They can be reactivated for rollback:

```bash
influx auth active -i <AUTH_ID>
```

Deactivation is useful when temporarily pausing a consumer, verifying which token is in use, or executing an overlapping rotation. If a token is leaked, prioritize immediate revocation and never reactivate a compromised token.

### 5.4. Deleting an Old Authorization

Once consumers have migrated and the observation period has ended:

```bash
influx auth delete -i <AUTH_ID>
```

Deletion is permanent. To restore consumer access, you must create a new token and deploy the new secret. Deleting an old token does not delete data already written to the bucket; a token is purely an access-control credential.

### 5.5. Deactivating via HTTP API

If automation uses the API, `PATCH` the authorization by ID:

```bash
curl --request PATCH \
  "https://influx.example.internal:8086/api/v2/authorizations/${AUTH_ID}" \
  --header "Authorization: Token ${INFLUX_ADMIN_TOKEN}" \
  --header "Content-Type: application/json" \
  --data '{"status":"inactive"}'
```

The credential in `INFLUX_ADMIN_TOKEN` must have `write: authorizations` permission. Do not use the token being revoked as the sole credential to revoke itself. The API also supports `DELETE /api/v2/authorizations/{authID}` to delete an authorization.

### 5.6. Rotation Workflow for OSS 2.x Without Native TTL

OSS 2.x does not expire tokens automatically by time in its authorization model. Establish an external policy, such as reviewing every 90 days or per internal requirements:

| Phase | Action |
|---|---|
| Before rotation day | Verify owner, consumer, scope, secret reference |
| Rotation day | Create new token with same scope, store in secret manager |
| Transition phase | Update Telegraf/Java/Grafana, restart or reload each consumer |
| After verification | Inactivate old token, monitor ingest/query errors |
| Rollback window ends | Delete old token, update inventory |

90 days is an example organizational policy, not a TTL enforced by InfluxDB OSS 2.x.

## 6. Rotating Tokens in InfluxDB 3 Core

### 6.1. Creating a Named Admin Token with Expiry

Named admin tokens have full admin privileges. Use them only for administrative tasks with a clear justification:

```bash
influxdb3 create token --admin \
  --token "$INFLUXDB3_OPERATOR_TOKEN" \
  --name "maintenance-admin-90d" \
  --expiry 90d
```

The CLI returns the raw token once. Store it immediately in the secret store. `--expiry 90d` sets a 90-day lifetime on the named admin token; omitting `--expiry` means the token does not expire automatically.

Do not issue named admin tokens to Telegraf or dashboards if the goal is only reading/writing data. Because Core does not support database/resource tokens, a named admin token still has server-wide administrative privileges.

### 6.2. Listing Token Metadata

```bash
influxdb3 show tokens
```

Use name, type, status, and expiry metadata to audit inventory. The command requires a valid admin token supplied via `INFLUXDB3_AUTH_TOKEN` or `--token`. Token secrets do not belong in inventory tables.

### 6.3. Deleting a Named Admin Token

```bash
influxdb3 delete token --token-name "maintenance-admin-90d"
```

The command requires a valid admin token via `INFLUXDB3_AUTH_TOKEN` or `--token`. Deleting a token prevents any clients using it from authenticating. It cannot be undone; another token must be created if access is needed again.

### 6.4. Regenerating the Operator Token

The `_admin` operator token does not expire and cannot be deleted/edited. It can be regenerated:

```bash
influxdb3 create token --admin \
  --regenerate \
  --token "$INFLUXDB3_OPERATOR_TOKEN"
```

Regenerating invalidates the old operator token. Before running:

1. Verify the current operator token is in the break-glass vault.
2. Identify everywhere the operator token is currently used.
3. Prepare to update secrets and restart administrative consumers.
4. Run regeneration during a monitored change window.
5. Save the new operator token immediately; test CLI/API with the new token.

The command requires the current operator token. If the operator token is lost, enable the recovery server only during a maintenance window and keep the endpoint on loopback/trusted network; the recovery endpoint requires no authentication and shuts down automatically after a successful regeneration:

```bash
# Terminal 1: start the recovery endpoint, bound to localhost by default.
influxdb3 serve --admin-token-recovery-http-bind

# Terminal 2: regenerate through the recovery endpoint. This request does not use the old token.
influxdb3 create token --admin --regenerate \
  --host http://127.0.0.1:8182
```

Do not expose the recovery port to user networks or the Internet. Do not run test regenerations in production just to "see if the token works".

## 7. Database Tokens in InfluxDB 3 Enterprise and Cloud

### 7.1. Creating a Database-Scoped Token

Example Telegraf token with write-only permission on the `telemetry` database in InfluxDB 3 Enterprise/Cloud:

```bash
influxdb3 create token \
  --permission "db:telemetry:write" \
  --name "telegraf-prod-telemetry" \
  --expiry 90d
```

Read-only dashboard token:

```bash
influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "dashboard-prod-telemetry" \
  --expiry 90d
```

The commands above illustrate `--permission` using Enterprise/Cloud resource token syntax. They are not commands for creating database tokens in InfluxDB 3 Core. The CLI requires an active admin credential via `INFLUXDB3_AUTH_TOKEN` or `--token`.

### 7.2. Setting Expiry and Revoking

- You can set `--expiry 90d`, `--expiry 1y`, or an appropriate duration.
- If expiry is omitted, resource tokens remain valid until revoked.
- In the InfluxDB 3 Cloud Admin UI, database tokens have an expiration date option; expiry can be disabled if policy permits.
- View token metadata using `influxdb3 show tokens` or the Tokens page in the Admin UI.
- Delete tokens via `influxdb3 delete token --token-name` or the Delete Token action in the UI.

When a token expires, create a new token and update consumers. Do not assume expired tokens can be reactivated.

### 7.3. Distinguishing Named Admin and Database Tokens

| Token | Permissions | Used For |
|---|---|---|
| Operator | System-wide privileges, provider-managed in Cloud | Never issued to applications |
| Named admin | Instance-wide admin privileges | Controlled administration, administrative automation |
| Database/resource token | Read/write per database/resource | Telegraf, data-writing apps, dashboards |

In Cloud, the operator token is managed by InfluxData; create named admin or database tokens via Admin UI/CLI/API according to account permissions. For database tokens, the secret appears only upon creation. If the dialog is closed or the secret is lost, create another token and delete the old one.

## 8. Testing Expired, Deactivated, or Mis-Scoped Tokens

### 8.1. Distinguishing Three States

| State | InfluxDB OSS 2.x | InfluxDB 3 |
|---|---|---|
| Inactive/revoked | Authorization set to `inactive`; can be reactivated if not yet deleted | Token deleted or status/expiry no longer valid depending on edition |
| Expired | No native TTL in OSS 2.x model; if organization sets rotation dates, expiration is an off-server policy | Named admin and resource/database tokens support expiry by type/edition |
| Wrong scope | Token is valid but lacks read/write permission on the resource | Resource token is valid but lacks database/action permission; Core named admin has no narrow scope |

Do not conclude every HTTP 401 is caused by expiration. Invalid tokens, inactive tokens, missing permissions, or malformed headers can all cause authentication/rejection errors; read the response body and check token metadata.

### 8.2. Testing an Inactive OSS 2.x Token in a Test Environment

Create a test token, note the authorization ID, then inactivate it:

```bash
influx auth inactive -i <TEST_AUTH_ID>
```

Send a read/write request to the appropriate resource using the test token. InfluxDB must reject the inactive token. After testing, reactivate it:

```bash
influx auth active -i <TEST_AUTH_ID>
```

Finally, delete the test token:

```bash
influx auth delete -i <TEST_AUTH_ID>
```

Perform this test only with a dedicated non-production token. Never inactivate a token actively serving production Telegraf or dashboards just to verify the mechanism.

### 8.3. Testing Expiry in InfluxDB 3

Create a test named admin/resource token with a short TTL in non-production, such as `--expiry 1m`. Verify:

1. Before expiry, the token accesses the right endpoint within its scope.
2. `show tokens` displays the corresponding metadata/expiry.
3. After expiry, requests are rejected.
4. Create a new token, redeploy, and verify operation.
5. Delete the test token if it still exists.

Do not wait for an operator token to expire: operator tokens do not expire. In InfluxDB 3 Cloud, you can enable Show Expired Tokens on the Tokens page to view expired tokens.

### 8.4. Testing Correct Scope

Test two cases separately:

- A Telegraf write-only token can write to the target bucket/database but cannot read data.
- A dashboard read-only token can read granted data but cannot write.

If a token can do more than this contract, its scope is too broad. Create a new token with least privilege and migrate the consumer; do not try to edit permissions on an existing OSS 2.x authorization.

## 9. Zero-Downtime Rotation Process

### 9.1. Before Starting

- List token name/ID, owner, consumer, scope, and secret reference.
- Identify every place using the token: Telegraf service, Java app, Grafana data source, scheduled tasks, CI/CD, backup scripts.
- Confirm a new token can be created with an independent administrative credential.
- Define overlap and rollback windows.
- Check health/ingest/query baselines to know the pre-change state.

### 9.2. Blue-Green Execution

```mermaid
flowchart TD
    A[Inventory old token] --> B[Create new token with same scope]
    B --> C[Store new secret]
    C --> D[Deploy canary]
    D --> E{Write/query test PASS?}
    E -->|No| F[Keep old token, fix new config]
    F --> D
    E -->|Yes| G[Switch all consumers]
    G --> H[Observe errors and data]
    H --> I[Inactivate old token]
    I --> J{Rollback window stable?}
    J -->|No| K[Reactivate old token if safe]
    K --> F
    J -->|Yes| L[Delete old token]
    L --> M[Update inventory]
```

**Do not delete the old token immediately after creating the new token.** Keep enough overlap to update every consumer and confirm telemetry is uninterrupted. Once the old token is inactive, any unmigrated consumer will begin reporting errors; watch Telegraf output errors, app logs, and dashboard query failures.

### 9.3. Post-Switch Verification Checklist

- Telegraf no longer reports authentication errors and ingested point counts keep rising.
- The Java service executes writes/queries against the right bucket.
- Grafana reads the required series.
- CI/CD and scheduled tasks no longer reference the old secret version.
- No new 401/permission errors appear in server/client logs.
- The old token is inactive or deleted.
- The old secret is deleted/disabled in the vault after the rollback window closes.
- Inventory records rotation date, owner, and new secret reference.

## 10. Handling Leaked or Suspected Compromised Tokens

This is an incident response procedure, not routine rotation:

1. Identify token ID/name, owner, scope, edition, and associated consumers. Never paste the raw token into a ticket.
2. Inactivate/delete the leaked token immediately on InfluxDB OSS 2.x; delete the leaked token in InfluxDB 3. If it is a Core operator token, execute the emergency regenerate procedure using the current operator token.
3. Create a replacement credential with least privilege and store it in the secret manager.
4. Update legitimate consumers, verify ingest/queries, and restore service.
5. Inspect access logs, proxy logs, Telegraf/app logs, CI logs, and audit trails covering the suspected exposure window.
6. Check for anomalies in data: writes to unexpected buckets, ingest spikes, deleted data, or inappropriate queries.
7. Rotate other secrets if the token leaked alongside configs, hosts, or pipelines.
8. Document root cause and update access permissions, log redaction, secret scanning, and rotation intervals.

If an OSS 2.x token is leaked, `influx auth inactive -i <AUTH_ID>` blocks further use; `delete` revokes it permanently. Never reactivate a compromised token just to recover quickly. Issue a new token for legitimate consumers.

## 11. Diagnosing Authentication Errors

| Symptom | Possible Cause | Check and Resolution |
|---|---|---|
| HTTP 401 | Token missing, wrong, expired, inactive, or wrong header | Check injected secret, Authorization scheme, status, and expiry |
| HTTP 401 on query/write | Token valid but lacks required permission (may return unauthorized depending on API/edition) | Check bucket/database scope and read/write actions |
| HTTP 403 | Proxy, gateway, or server reports insufficient permission | Check response body, resource permissions, and proxy policy |
| Telegraf reports empty token | Environment variable not received by the service | Check service/container environment, not just an interactive terminal |
| Works after restart then fails again | Old secret hard-coded in service config or deployment | Find all consumers and configuration precedence sources |
| API token disappears after upgrade | InfluxDB OSS 2.9+ hashed tokens and plaintext cannot be recovered | Fetch token from secret manager; if lost, create a new token |
| Newly created token does not work | Created in wrong organization, bucket/database, or permissions | Check metadata, owner, and resource ID |
| Token rejected after rotation | Consumer did not pick up new secret or was not restarted/reloaded | Check mounted secret version and process lifecycle |
| `influxdb3` CLI reports unauthorized | Using a v2 token, expired token, or regenerated Core operator token | Use the right v3 token and update the new secret |
| Core app token has overly broad permissions | Core only has operator/named admin tokens | Do not issue to normal workloads; consider Enterprise/Cloud resource tokens |
| TLS/certificate error | HTTPS URL with mismatched CA/hostname | Fix certificate trust and SAN; never disable TLS verification in production |

During investigations, do not enable HTTP debug or log headers containing tokens in production unless deterministic redaction is in place. If a token has already been logged, treat that log as a secret exposure and feed the token into the revocation workflow.

## 12. Lab: Rotating a Token for Telegraf on InfluxDB OSS 2.x

### Context

- InfluxDB OSS 2.x at `https://influx.example.internal:8086`.
- Organization `operations`.
- Bucket `telegraf`.
- Telegraf currently uses old token `telegraf-prod-v1`.
- The learner has authorization management permission and permission to update Telegraf's secret.

### Step 1 — Inspect the Current Token

Open **Data (Load Data) → API Tokens** or run:

```bash
influx auth list
```

Record description, owner, authorization ID, status, and bucket permissions. Do not copy the raw token into lab notes.

### Step 2 — Create the Replacement Token

Retrieve the bucket ID and create a write-only token on the bucket:

```bash
influx auth create \
  --org operations \
  --user telegraf_svc \
  --description "telegraf-prod-v2" \
  --write-bucket <TELEGRAF_BUCKET_ID>
```

Save the new token in the secret store under version `telegraf-prod-v2`. Do not write the token string into `telegraf.conf`.

### Step 3 — Update Telegraf Configuration

Keep the output plugin:

```toml
[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "operations"
  bucket = "telegraf"
```

Update the `INFLUX_TOKEN` value in the service's secret store/secret injection, then restart or reload Telegraf as deployed. Confirm the service process actually received the new version.

### Step 4 — Verify Data Writes

Confirm Telegraf logs have no unauthorized errors and point counts in the bucket keep increasing. If a staging environment is available, send a test metric to a dedicated measurement and query it using the tester's read-only token.

Do not use Telegraf's write-only token to query data; query failure confirms least privilege is working.

### Step 5 — Inactivate the Old Token

Once all Telegraf instances use the new token, run:

```bash
influx auth inactive -i <OLD_AUTH_ID>
```

Monitor logs further during the rollback window. If an older agent still uses token v1, it will fail to write; locate that agent and update its secret.

### Step 6 — Delete the Old Token

After confirming no consumers remain on token v1:

```bash
influx auth delete -i <OLD_AUTH_ID>
```

Delete the old secret version from the vault per retention policy. Update the inventory with the rotation timestamp and new token ID.

### Step 7 — Test an Inactive Token

In non-production, create a test token, inactivate it, and verify requests are rejected; then reactivate it and finally delete it. The goal is to understand the difference between reversible inactivation and irreversible deletion.

## 13. Production Checklist

- [ ] Correctly identified InfluxDB OSS 2.x, 3 Core, 3 Enterprise, or Cloud.
- [ ] Tokens have owner, description, consumer, resource scope, and secret reference.
- [ ] Operator tokens are not used for Telegraf, dashboards, or regular ingest apps.
- [ ] Read/write tokens hold only necessary permissions on buckets/databases.
- [ ] Each consumer has its own token; one token is not shared system-wide.
- [ ] Token secrets are stored only in a secret manager or controlled vault.
- [ ] Telegraf uses `${ENV}` or a secret store rather than raw tokens in `telegraf.conf`.
- [ ] Java/apps receive secrets via runtime injection, not hard-coding.
- [ ] HTTPS/TLS is enabled and certificates are verified.
- [ ] Tokens or `Authorization` headers are not written to logs, URLs, tickets, or CI artifacts.
- [ ] Maintain an inventory of authorization ID/name, owner, scope, status, and expiry/rotation date.
- [ ] For OSS 2.x, scheduled off-server rotation because tokens have no native TTL.
- [ ] For OSS 2.9+, captured necessary tokens before the first startup after the hashing upgrade.
- [ ] Backup/restore plans include the right operator token if token hashing is enabled.
- [ ] For InfluxDB 3 Core, the operator token is kept in a break-glass vault; named admin tokens are not issued to regular apps.
- [ ] For InfluxDB 3 Enterprise/Cloud, resource/database tokens and expiry are used per policy.
- [ ] Rotation includes overlap, canary, ingest/query checks, rollback window, and retirement step.
- [ ] Tested `inactive`, `active`, `delete`, and token expiry flows in non-production.
- [ ] Have a runbook for handling token leaks and verifying consumers post-revocation.

## 14. Takeaways and References

- Tokens are authorization-bearing credentials; anyone holding a token can perform actions in its scope until the token is deactivated, deleted, or expires.
- InfluxDB OSS 2.x has operator, All Access, and Read/Write tokens; Read/Write tokens should be scoped by bucket. Permissions cannot be edited after creation.
- OSS 2.x authorizations have `active`/`inactive` status but no per-token TTL in the API/CLI model; rotate on an external schedule.
- `influx auth inactive` temporarily disables, `influx auth active` re-enables, and `influx auth delete` permanently deletes an authorization.
- InfluxDB OSS 2.9.0+ hashes tokens on disk by default; after migration, plaintext cannot be recovered. Capture needed secrets before upgrading.
- InfluxDB 3 Core has only operator and named admin tokens; both have admin privileges. Operator does not expire/cannot be deleted; named admin supports expiry.
- InfluxDB 3 Enterprise/Cloud support database/resource tokens with per-database read/write permissions and expiry.
- InfluxDB 3 Cloud operator tokens are managed by InfluxData; database token secrets appear only upon creation.
- Telegraf supports `${...}` environment variables and `@{store_id:secret_key}` secret stores; keep tokens out of plaintext configuration files.
- Rotating via create → store → deploy → verify → inactivate/revoke → observe → delete minimizes disruption and preserves a rollback path.
- Token hashing protects secrets at rest on the server; it does not replace a secret manager, TLS, least privilege, or rotation.

Official documentation:

1. [InfluxDB OSS 2 — Manage API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/) — token types, permissions, token hashing, and lifecycle.
2. [InfluxDB OSS 2 — Create a token](https://docs.influxdata.com/influxdb/v2/admin/tokens/create-token/) — token shown only after creation, bucket scope, and CLI/API.
3. [InfluxDB OSS 2 — View tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/view-tokens/) — viewing token metadata and permissions.
4. [InfluxDB OSS 2 — Update a token](https://docs.influxdata.com/influxdb/v2/admin/tokens/update-tokens/) — enabling/disabling tokens via UI, CLI, and PATCH API.
5. [InfluxDB OSS 2 — Delete a token](https://docs.influxdata.com/influxdb/v2/admin/tokens/delete-token/) — deleting authorizations via CLI/API.
6. [InfluxDB OSS 2 — influx auth create](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/auth/create/) — flags to create tokens per bucket and organization.
7. [InfluxDB OSS 2 — influx auth inactive](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/auth/inactive/) — deactivating tokens.
8. [InfluxDB 3 Core — Manage tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/) — token provisioning and Core token management mechanisms.
9. [InfluxDB 3 Core — Manage admin tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/) — operator token, named admin, expiry, and regenerate.
10. [InfluxDB 3 Cloud — Manage tokens](https://docs.influxdata.com/influxdb3/cloud/admin/tokens/) — admin/database tokens, expiry, and storing secrets.
11. [InfluxDB 3 Cloud — Auth token API](https://docs.influxdata.com/influxdb3/cloud/api/auth-token/) — delete, named admin expiry, and resource tokens.
12. [InfluxDB 3 Enterprise — Create a resource token](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/create/) — per-database read/write permissions and expiry.
13. [Telegraf — InfluxDB v2 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/) — token configuration and secret stores.
14. [Telegraf — Environment variables](https://docs.influxdata.com/telegraf/v1/configuration/environment-variables/) — referencing environment variables and secret stores.
15. [InfluxDB OSS 2 — Enable TLS](https://docs.influxdata.com/influxdb/v2/admin/security/enable-tls/) — encrypting client/server connections and Telegraf HTTPS config.
16. [InfluxDB 3 Core — Regenerate an admin token](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/regenerate/) — conditions to regenerate the operator token and recovery server when the token is lost.
