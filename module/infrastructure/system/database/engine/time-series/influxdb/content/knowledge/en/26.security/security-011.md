# Access Auditing and Enterprise or Cloud Security Features

> **Chapter:** Security  
> **Scope:** Planning and conducting InfluxDB access audits, identifying the exact audit trails each product actually provides, and using Enterprise- or Cloud-specific security capabilities. This lesson distinguishes audit trails from operational logs, query history, user/token inventories, and provider compliance reports.
>
> **Expected Outcomes:** Know how to audit users, roles, and tokens; enable the right audit log sources on InfluxDB Enterprise v1; understand multi-user RBAC in InfluxDB 3 Enterprise 3.12; leverage Cloud Dedicated query logs; distinguish InfluxDB 3 Cloud from legacy Cloud TSM; and establish procedures for evidence retention, access reviews, credential revocation, and incident investigation.

## 1. What Must an Access Audit Prove?

An access audit is the process of collecting and reconciling evidence to answer:

- **Who** authenticated or used which credential?
- **Who** was granted what permissions, on which database/instance/cluster?
- **Who** created, modified, or revoked users, roles, or tokens?
- **What activity** occurred: queries, writes, configuration changes, cluster administration?
- **When and from where** was the request sent?
- **What was the outcome**: succeeded, denied, or failed?
- **Where is the evidence** stored, who can read it, and how long is it retained?

Not every log answers all of these questions. You must distinguish at least four data categories:

| Data Type | Examples | Audit Value |
| --- | --- | --- |
| Audit event | User creation, role changes, Meta API calls, creating/revoking invitations | Shows administrative actions and involved principals |
| Access/request log | HTTP requests, client addresses, endpoints, statuses, request IDs | Shows requests entering the service and HTTP outcomes |
| Query history | Query text, database, token ID, timestamp, status | Shows data-query activity |
| Operational log | Compaction, WAL, storage errors, latency | Supports operations and troubleshooting; rarely suffices to prove who accessed data |

A busy health dashboard or verbose server log does not mean the system has a complete audit trail. Conversely, a detailed query history table does not prove who changed a role or deleted a token.

### 1.1. Distinguishing Authentication, Authorization, and Accounting

| Component | Question | Examples |
| --- | --- | --- |
| Authentication (AuthN) | Which identity is connecting? | Username/password, OAuth/OIDC, API token |
| Authorization (AuthZ) | What is that identity allowed to do? | Read/write a database, manage tokens, create databases |
| Accounting/Audit | What actions occurred and what evidence exists? | Request logs, query history, audit events, invitation history |

Enabling authentication does not automatically generate audit logs. Creating roles does not automatically prove which request used that role. Enabling operational logs does not guarantee logs contain principals, token IDs, or administrative actions.

### 1.2. A Complete Audit Trail Requires Multiple Sources

A practical auditing setup typically combines:

1. InfluxDB user/role/token inventories.
2. Logs from InfluxDB APIs or Meta APIs.
3. Query history when provided by the product.
4. Identity provider logs for SSO/OIDC.
5. Reverse proxy, API gateway, or load balancer logs.
6. External SIEM/log archives.
7. Tickets/change records for approved modifications.

Each source covers a different scope. Map which events are recorded where, which events are missing, and what compensating controls are required.

---

## 2. Auditing Capabilities by Generation and Edition

Never use one generic description for all InfluxDB products. Audit and RBAC features vary substantially across generations, editions, and deployment models.

| Product | Access Management | Documented Access/Admin Evidence | Important Limitations |
| --- | --- | --- | --- |
| InfluxDB 1 OSS | Authentication and per-database permissions | HTTP/server logs collected by operators | Lacks Enterprise Fine-Grained Authorization (FGA) |
| InfluxDB Enterprise 1.x | Database, measurement, series; LDAP and Enterprise controls | Meta API audit-style logging via `cluster-tracing`; HTTP/structured logs | `cluster-tracing` focuses on requests to meta nodes, not every query/write |
| InfluxDB 2 OSS | API tokens and per-organization/bucket permissions | Server logs and operator-maintained token inventories | Do not assume an Enterprise audit trail exists |
| InfluxDB Cloud (TSM, gen 2) | Cloud TSM docs describe Owner role and token permissions | InfluxData states internal access is logged/audited; SOC 2 report available | Provider internal logs are not a customer-accessible audit export |
| InfluxDB 3 Core | Token authentication; no Enterprise multi-user RBAC | `system.queries` for recent queries; system/operational logs | `system.queries` is in-memory state, not a durable audit log |
| InfluxDB 3 Enterprise 3.12+ | Multi-user authentication and RBAC, opt-in | `system.queries`, server logs, specialized logs | `system.queries` remains recent/ephemeral; does not replace an audit pipeline |
| InfluxDB 3 Cloud | Admin/Member/Auditor, custom roles, and account/instance permissions | User/invitation records in Admin UI | Invitation history and user lists are not a full log of all actions |
| InfluxDB Cloud Dedicated | Admin/Member/Auditor, user management, and database tokens | Invitation history, Query History/`query_log` when enabled | Query log is off by default, logs queries only; does not cover all admin actions |

**Documentation verification date:** 2026-12-07. Capabilities can differ between legacy Cloud TSM, InfluxDB 3 Cloud, and Cloud Dedicated. Before compiling compliance documentation, confirm the exact product name, version, region, and service tier in use.

---

## 3. InfluxDB Enterprise v1: FGA and Meta API Audit Logging

### 3.1. Enable Authentication Before Managing Permissions

In InfluxDB 1.x, authentication is disabled by default. Unless enabled, authorization is not enforced. Enterprise FGA also requires authentication to be enabled first.

Create an admin user with InfluxQL:

~~~sql
CREATE USER audit_admin WITH PASSWORD 'REPLACE_WITH_SECRET' WITH ALL PRIVILEGES
~~~

In the data node configuration file:

~~~toml
[http]
  auth-enabled = true
~~~

For an Enterprise cluster, authentication settings across meta/data nodes must align with the running version's documentation. After making changes, restart meta and data nodes following the cluster's operational procedure.

Never store real passwords in committed scripts or docs. Use a secret manager or secure deployment mechanism.

### 3.2. Enterprise Fine-Grained Authorization (FGA)

InfluxDB Enterprise v1 offers Fine-Grained Authorization to control permissions at these levels:

- Database.
- Measurement.
- Series.

InfluxDB OSS 1.x provides only database-level `READ`/`WRITE`/`ALL` permissions. FGA is an Enterprise-only feature.

Typical FGA workflow:
1. Enable authentication.
2. Create users and roles.
3. Grant baseline database permissions.
4. Apply restrictions for non-admin users.
5. Create grants opening only the required scope.
6. Review permission mappings and test using non-admin users.

Example baseline permission grant:

~~~sql
CREATE DATABASE telemetry
CREATE USER analyst WITH PASSWORD 'REPLACE_WITH_SECRET'
GRANT READ ON telemetry TO analyst
~~~

FGA lets administrators further restrict read/write permissions by measurement or series via the Meta API. Do not rely solely on database `GRANT` statements and assume all data is isolated.

**Important limitation:**

Enterprise v1 documentation explicitly notes that FGA does not apply to read/write operations executed via Flux. If relying on FGA to separate permissions at the measurement/series level, disable Flux per InfluxData's recommendation or implement compensating controls at the service layer. Otherwise, an access path bypassing FGA restrictions may exist.

### 3.3. Enabling Audit-Style Logging for the Meta API

InfluxDB Enterprise v1 has a **cluster-tracing** option in meta node configuration. It defaults to `false`. When enabled, meta nodes log HTTP requests to the Meta API along with sanitized `POST` details representing administrative commands.

Example meta node config file:

~~~toml
[meta]
  cluster-tracing = true
~~~

Or using an environment variable:

~~~bash
INFLUXDB_META_CLUSTER_TRACING=true
~~~

Sample log fields in documentation include:
- Timestamp.
- Caller host/IP.
- Username.
- HTTP method.
- URI/endpoint.
- Command/action.
- HTTP status.
- Request ID.
- User-agent.
- Execution time.

Abbreviated example:

~~~text
ts=2026-12-07T08:30:00Z
service=meta-http
host=10.10.2.18
username=admin
method=POST
uri=/user
command=create
status=200
request-id=...
execution-time=85ms
~~~

In actual logs, sensitive payloads such as passwords/hashes are sanitized or redacted. Even so, protect logs because they can contain usernames, endpoints, administrative command structures, and internal metadata.

### 3.4. Scope of `cluster-tracing`

`cluster-tracing` is a source of audit-style evidence for HTTP requests to **meta nodes**. It is useful for investigating:
- User creation/deletion.
- Permission changes via the Meta API.
- Cluster administration operations executed via meta endpoints.
- Caller, endpoint, status, and request ID of actions.

It does not automatically serve as a complete log of:
- All InfluxQL queries.
- All Telegraf writes.
- All data-plane requests.
- All failed authentications at proxies or external systems.
- All identity provider activity.

Therefore, combine `cluster-tracing` with HTTP access logs, identity-provider logs, and reverse-proxy logs when data-access auditing is also needed.

### 3.5. Collecting and Storing Logs

On systemd systems, Enterprise v1 logs are normally sent to journald. Example:

~~~bash
sudo journalctl -u influxdb-meta.service --since "2026-12-07 00:00:00"
~~~

To follow continuously:

~~~bash
sudo journalctl -u influxdb-meta.service -f
~~~

On older systems using SysV init, logs may reside in files under `/var/log/influxdb`. Exact paths depend on installation method and service manager.

Production procedure:
1. Enable `cluster-tracing` on meta nodes per audit policy.
2. Ensure logging is not redirected to `/dev/null`.
3. Forward journald/file logs to a SIEM or log archive.
4. Synchronize NTP clocks across meta/data nodes, proxies, and identity providers.
5. Preserve request IDs to correlate events across multiple nodes.
6. Configure rotation, retention, and log read permissions.
7. Periodically verify that logs actually record events after an approved test administrative action.

Enabling tracing too broadly increases log volume. Choose exact nodes, windows, and retention matching audit requirements.

### 3.6. LDAP and Enterprise v1 Security

Enterprise v1 supports LDAP authentication. LDAP centralizes identities, yet auditing logins and group changes typically requires correlating LDAP/Active Directory logs as well.

For complete auditing:
- Record the mapping between InfluxDB usernames and directory identities.
- Record synced or authorized groups/roles.
- Collect LDAP bind and group-membership change logs.
- Correlate grant/revoke timestamps against Meta API logs.
- Test access after disabling a user in the directory.

Do not treat LDAP as an audit log. LDAP provides authentication/directory integration; audit logs must be collected from both the directory and InfluxDB.

---

## 4. InfluxDB 3 Enterprise: Multi-User RBAC Starting in Version 3.12

### 4.1. Multi-User Authentication Is Opt-In

Starting in InfluxDB 3 Enterprise 3.12, multi-user authentication and RBAC became GA yet remain disabled by default. They must be explicitly enabled via server parameters.

Supported methods:
- `basic`: username/password sign-in.
- `oauth`: authentication via an OAuth/OIDC identity provider.
- `basic,oauth`: enable both.

Example:

~~~bash
influxdb3 serve --user-auth-type basic,oauth
~~~

If using only `apiv3_` token authentication as in prior workflows, enabling multi-user auth does not replace or invalidate existing token workflows.

With `basic` sign-in, the server requires an RSA key pair to sign JWTs. The private key must be in PKCS#1 format; documentation guides generating the key via:

~~~bash
openssl genrsa -traditional -out jwt-private-key.pem 2048
~~~

Do not use a PKCS#8 key for the `basic` sign-in setup described in this documentation. User-issued JWTs have a one-hour lifetime per current documentation.

### 4.2. Three Built-In Roles

InfluxDB 3 Enterprise provides three roles:

| Role | Main Permissions | Disallowed |
| --- | --- | --- |
| Admin | Full permissions; manage users, roles, and tokens | No standard role restrictions |
| Auditor | List/describe databases; read tokens, users, and roles | Cannot query/write data; cannot manage users/roles |
| Member | Query/write data; create databases; create, read, and delete database tokens | Cannot delete databases; cannot manage users, roles, or admin tokens |

The `Auditor` name is easily misunderstood. This role reads metadata for auditing, yet cannot read time-series data contents. Both `Auditor` and `Member` lack access to certain system endpoints such as `/health`, `/metrics`, `/ping`, `/ready` and cannot query the `_internal` database under the documented RBAC model.

Only the `Admin` role or an admin token holds full permissions. When designing query-log audits or inspecting system databases, do not assume `Auditor` can query `_internal` simply because the role is named `Auditor`.

When designing audit workflows, do not grant `Admin` just because an auditor needs to view user/token lists. Use `Auditor` if reading metadata suffices; if reading data is required, design an appropriately scoped role/token.

### 4.3. Custom Roles and Token Scope Limitations

In InfluxDB 3 Enterprise, custom role authoring is disabled by default via `--rbac-authoring-disabled`. Viewing roles and assigning built-in roles remain available; creating/editing custom roles requires enabling authoring per version documentation.

A security limitation to include in checklists:

**Token scope can exceed role scope.** A user permitted to create tokens (`Admin` or `Member`) can create a database-level token with broader permissions than that user's own role. Current documentation notes that restrictions on non-admins primarily prevent tokens from granting system-resource permissions.

Therefore, audits must separately check:
- User roles.
- Token types.
- Database scopes.
- Read/write permissions of tokens.
- Which tokens are issued to applications/services.
- Business owners and expiration dates.
- Whether the token is still needed.

Never conclude a token is safe merely because its creator holds the `Member` role.

### 4.4. Separating User JWTs and `apiv3_` Tokens

InfluxDB 3 Enterprise has two distinct credential flows:

| Credential | Used For | Lifecycle |
| --- | --- | --- |
| User JWT | Multi-user sign-in via basic/OIDC | Time-limited JWT; refreshed via auth flow |
| `apiv3_` token | API/CLI and existing token workflows | Managed separately via token commands |

Signing out of the CLI with `influxdb3 auth logout` only removes local credentials. It does not revoke the JWT on the server; already-issued JWTs remain valid until expiration, currently documented as one hour.

When offboarding staff:
1. Revoke or delete user permissions per procedure.
2. Revoke API tokens managed by the user if no longer needed.
3. Rotate shared tokens if every distribution location cannot be verified.
4. Check identity-provider sessions/tokens if using OIDC.
5. Do not assume logging out on one workstation has revoked all credentials on the server.

### 4.5. Recent Queries in `system.queries`

InfluxDB 3 Core and Enterprise provide a system table named `system.queries` to inspect recently executed queries.

Example:

~~~sql
SELECT
  id,
  issue_time,
  query_type,
  query_text,
  phase,
  success,
  running
FROM system.queries
ORDER BY issue_time DESC
LIMIT 20
~~~

Can be called via CLI:

~~~bash
influxdb3 query \
  --database telemetry \
  "SELECT id, issue_time, query_type, query_text, phase, success, running FROM system.queries ORDER BY issue_time DESC LIMIT 20"
~~~

Useful fields:
- `id`: query identifier.
- `issue_time`: timestamp issued.
- `query_type`: SQL/InfluxQL.
- `query_text`: query content.
- `phase`: processing phase.
- `success`/`running`: execution status.
- `duration`/compute metrics: processing duration and related statistics.

**Limitation:** `system.queries` is recent/ephemeral in-memory state, not a durable audit log. Never use it as sole evidence for long-term access history or post-restart incident investigations.

### 4.6. Do Not Confuse Different Log Types in InfluxDB 3

| Source | Contents | Is It an Access Audit Log? |
| --- | --- | --- |
| `system.queries` | Recent queries and execution status | Useful for query troubleshooting; not a durable log |
| `system.processing_engine_logs` | Logs generated by Processing Engine triggers | Plugin logs, not a user authentication log |
| Server stdout/stderr | Server component logs, errors, and system activity | Operational evidence; check whether principal/action are recorded |
| `influxdb3 debug sweep` | Audit trail of orphaned-file cleanup | Audit of cleanup passes, not a user access audit |

The `influxdb3 debug sweep` command reads the audit trail written by orphaned-file cleanup into object storage. This is evidence of cleanup passes, not login history or token usage. Never let the shared word "audit" mislead you into thinking both logs cover the same scope.

---

## 5. InfluxDB 3 Cloud: Roles and User/Invitation Records

InfluxDB 3 Cloud is a managed service with its own Admin UI for managing users and account/instance permissions.

### 5.1. Built-In Roles and Custom Roles

Default roles:

| Role | Primary Capabilities |
| --- | --- |
| Admin | Manage account and instances; manage users, roles, and tokens |
| Member | Create/query/write/delete databases per permissions; manage database/resource tokens |
| Auditor | View users, instances, invitations, database schemas, and token metadata; cannot query/write data or modify resources |

InfluxDB 3 Cloud supports custom roles. Permissions are divided into:
- Account permissions: users/invitations and account resources.
- Instance permissions: databases, tokens, and system endpoints per instance.
- Database permissions: can apply to all databases, including future databases, or specific databases.

A user with multiple roles receives the combined permission set of those roles. When changing roles, inspect effective combined permissions rather than just reading role names.

### 5.2. What Does the Admin UI Record?

The Admin UI can display:
- Current users and emails.
- Assigned roles.
- User join timestamps.
- Invitation recipients.
- Pending/Accepted/Revoked/Expired status.
- Invitation sent and expiration timestamps.

Admins can invite users, assign roles, update roles after invitations are accepted, and revoke pending invitations.

Invitation records help prove when an invitation was created or revoked. However, do not treat the Users/Invitations page as a complete log of every role change, every login, every query, or every token request.

### 5.3. Reviewing Tokens and Roles

In InfluxDB 3 Cloud:
- The Tokens page in the Admin UI requires the `Admin` role.
- `Member` can create database tokens via CLI or HTTP API if permitted by role.
- `Auditor` can view metadata per granted permissions, yet cannot query/write data.
- Token scopes must be audited separately from roles.

Do not grant `Admin` to a service account merely so an application can create database tokens. Grant least privilege and manage tokens through controlled provisioning pipelines.

---

## 6. InfluxDB Cloud Dedicated: Query Logs and Invitation History

Cloud Dedicated is a managed service providing single-tenant dedicated clusters. Notable audit capabilities include Admin UI user/invitation records and query logging when enabled.

### 6.1. User Roles and Invitation Records

The Admin UI supports:
- Viewing users and invitations.
- Viewing email, role, invite ID, and invitation timestamp.
- Inviting users with `Admin`, `Member`, or `Auditor` roles.
- Revoking unaccepted invitations.
- Viewing invitation status and status changes.

The three roles have different scopes:

| Role | Permissions in Cloud Dedicated |
| --- | --- |
| Admin | Read/write all cluster resources; create/delete databases, tables, tokens; invite/revoke user invitations and administer the cluster |
| Member | Read databases and select cluster resources; create database tokens; cannot create/delete databases or manage users |
| Auditor | Read-only on cluster resources; view databases, tables, configs, and invitations; cannot modify resources or create tokens |

Current documentation notes:
- Roles are assigned when sending an invitation.
- Changing a role after an invitation is accepted currently requires contacting InfluxData Support.
- Invitation records persist after a user is deleted; use `influxctl users list` to confirm the active user list.

This helps audit invitation lifecycles, yet does not replace a full audit log of all user activity.

### 6.2. Query Logging Is Disabled by Default

Query logging on Cloud Dedicated:
- Records queries executed on the cluster.
- Is disabled by default due to additional ingest/storage overhead.
- Is designed primarily for troubleshooting, not continuous monitoring.
- Requires contacting InfluxData Support to enable.
- Once enabled, admin users can view Query History in the Admin UI without needing a database token.

In Query History you can:
- Search by Database Token ID.
- Filter by success/failure.
- Filter by database.
- Filter by query type such as SQL/InfluxQL.
- Filter by source such as User Queries or UI.
- Filter by time range.
- View query text, status, duration, and timestamp.

This is strong evidence for investigating which token executed which query. It does not record all write requests or all account administration actions.

### 6.3. Querying `_internal.query_log`

When query logging is enabled, data is stored in the `_internal` database, `query_log` table. You need a database token with read permission on `_internal` to query via `influxctl`.

Example:

~~~bash
influxctl query \
  --token "$INTERNAL_READ_TOKEN" \
  --database _internal \
  --language sql \
  "SELECT time, auth_id, namespace_name, query_type, query_text, success, end_to_end_duration_ns FROM query_log ORDER BY time DESC LIMIT 100"
~~~

Key fields:

| Column | Meaning |
| --- | --- |
| `time` | Timestamp the query log entry was recorded |
| `auth_id` | Database token ID used to authenticate the query |
| `namespace_name` | Database where the query ran |
| `query_type` | `SQL` or `InfluxQL` |
| `query_text` | Actual query text |
| `success` | Whether query succeeded or failed, stored as string |
| `phase` | Execution phase |
| `end_to_end_duration_ns` | Total end-to-end duration |
| `trace_id` | Trace ID for correlating logs/traces |

Example investigating queries from one token:

~~~sql
SELECT
  time,
  auth_id,
  namespace_name,
  query_type,
  query_text,
  success,
  trace_id
FROM query_log
WHERE auth_id = 'token-id-xxxx'
ORDER BY time DESC
LIMIT 100
~~~

`success`/`running` values in `query_log` are documented as strings `'true'`/`'false'`. Use string comparisons when filtering.

### 6.4. Protecting Query Logs

Query text can reveal:
- Database/table names.
- Filters containing sensitive data.
- Literals inside SQL statements.
- Metadata about user activity.

Therefore:
- Restrict who can read `_internal`.
- Never grant `_internal` read tokens to normal applications.
- Never surface query text on public dashboards.
- Ship logs to controlled audit storage.
- Enforce appropriate retention and access policies.
- Before sharing logs with third parties, strip token IDs or query literals if unnecessary.

---

## 7. InfluxDB Cloud TSM: Distinguishing Provider Security from Customer Audits

InfluxDB Cloud TSM is the TSM-based Cloud generation, distinct from InfluxDB 3 Cloud and Cloud Dedicated.

Cloud TSM documentation describes:
- User authentication via Auth0.
- Support for social sign-on.
- API tokens owned by organizations and assigned permissions on creation.
- RBAC in these docs describes the Owner role with full organization privileges.
- SSO and MFA available via Enterprise SSO for customers on annual commercial contracts.
- InfluxData states internal Cloud access is regularly logged and audited.
- Customers can request SOC 2 Type II reports and ISO 27001 information from InfluxData.

Interpret these points accurately:

1. InfluxData's internal access logs are provider-side controls, not a customer API to download per-user audit events for an organization.
2. SOC 2 reports are evidence of the provider's control program, not a tenant's access history.
3. Owner-only RBAC in Cloud TSM docs differs from the Admin/Member/Auditor model of InfluxDB 3 Cloud.
4. API tokens still require least-privilege management, rotation, and revocation.

For Cloud TSM, maintain external token inventories and user lists, keep change requests/approvals, and contact Support/Sales when compliance evidence or service-side audit info is needed.

---

## 8. Establishing a Periodic Audit Process

An audit process should produce evidence reconciling identities, permissions, tokens, and activities.

### 8.1. Building an Inventory

Maintain an audit table:

| Field | Example | Purpose |
| --- | --- | --- |
| `principal` | user/email/service account | Human or application identity |
| `principal_type` | `human`/`service` | Distinguish humans from machines |
| `product/version` | Enterprise 3.12 / Cloud Dedicated | Identify exact audit capabilities |
| `role` | Admin/Member/Auditor/custom | Administrative permissions |
| `token_id` | token identifier | Correlate query/write activity |
| `token_scope` | database, read/write, resource | Verify actual permission scope |
| `owner` | responsible team or person | Ensure credential accountability |
| `created_at` | timestamp | Credential lifecycle |
| `expires_at` | timestamp if applicable | Track expiration |
| `last_reviewed` | timestamp | Prove periodic review |
| `approval_ref` | ticket/change ID | Link to approval |

Never store raw tokens or secrets in the inventory. Store only token IDs, metadata, and secret storage locations.

### 8.2. User and Role Reviews

Every audit cycle:
1. Pull the current user list from the appropriate Admin UI/CLI/API.
2. Reconcile against HR rosters and service owners.
3. Confirm users remain on the team and still need access.
4. Review `Admin` and custom roles.
5. Check whether users holding multiple roles accumulate overly broad effective permissions.
6. Verify departed or transferred users were removed or had permissions revoked.
7. Record timestamp, reviewer, and approval ticket.

Prioritize reviewing:
- Admin or operator privileges.
- Database create/delete rights.
- Token create/delete rights.
- Read access to `_internal` or query logs.
- Role/user management rights.
- Tokens used in production pipelines.

### 8.3. Token Reviews

Every token needs:
- A clear owner.
- A stated purpose.
- A specific database scope.
- Necessary read/write permissions.
- A defined secret storage location.
- A rotation workflow.
- A revocation procedure when ownership changes.

Steps:
1. List token IDs and permission scopes.
2. Map token IDs to service/account owners.
3. Identify unused tokens.
4. Revoke redundant tokens.
5. Issue new least-privilege tokens when needed.
6. Update secret managers and pipelines.
7. Verify services operate with the new tokens.
8. Record rotate/revoke events and approvals.

Never assume a `Member`'s created token is bounded by the `Member`'s role in InfluxDB 3 Enterprise; inspect the token's actual scope.

### 8.4. Centralized Evidence Storage

Ship relevant log sources into a SIEM or log archive:
- Enterprise v1 meta node logs with `cluster-tracing`.
- HTTP access logs/reverse proxy logs.
- Identity provider logs for LDAP/OIDC/SSO.
- Cloud Dedicated query logs if enabled.
- Cloud user/invitation snapshots.
- Change tickets and token inventories.

Each event should correlate:
- UTC timestamp.
- Principal or token ID.
- Source IP/host where available.
- Endpoint/action/query type.
- Target database/resource.
- Result/status.
- Request ID/trace ID.
- Approval/change ID for administrative actions.

Never assume InfluxDB provides every field automatically. Where a field is missing from InfluxDB logs, document the compensating source such as API gateway, identity provider, or ticketing system.

### 8.5. Protecting Audit Logs

Audit logs can contain sensitive data. Apply:
- TLS when shipping logs.
- Encryption at rest in log archives.
- Dedicated RBAC for the SIEM.
- Immutable/WORM storage where compliance requires.
- Retention aligned with legal and internal policies.
- NTP synchronization.
- Rotation and alerts if log pipelines stop running.
- Redaction of tokens, passwords, private keys, and sensitive query literals.

Never store raw credentials in logs or tickets. For query logs, restrict read access to `query_text` and `query_params`.

---

## 9. Investigating Access Incidents

### 9.1. Leaked Token

Procedure:
1. Identify the token ID and service owner.
2. Revoke the token or disable the credential using the product's mechanism.
3. Create a replacement token with least-privilege scope.
4. Update secret managers and services.
5. Inspect query logs or access logs from the suspected exposure time onward.
6. Check databases, query types, source IPs, statuses, and trace/request IDs if available.
7. Preserve evidence before log retention expires.
8. Assess whether related credentials must also be rotated.

Cloud Dedicated `query_log` includes `auth_id` to match token IDs. If your product lacks a query audit log, rely on gateway/identity-provider logs and token inventories to scope impact.

### 9.2. User Leaving the Organization

- Revoke the user or role via Admin UI/CLI/Support workflow.
- Delete/revoke tokens managed by the user if no other owner remains.
- Transfer ownership to a service account or new team.
- Check whether those tokens are embedded in apps, Telegraf, dashboards, or jobs.
- Confirm SSO/LDAP sessions and group memberships are revoked.
- Record offboarding timestamp and approval.

In InfluxDB 3 Enterprise, local logout does not immediately revoke server-side JWTs; JWTs remain valid until expiry per documentation. For `apiv3_` tokens, manage and revoke them separately.

### 9.3. Detecting Anomalous Administrative Activity

Indicators to investigate:
- Creating admin users outside change windows.
- Bulk role changes across multiple users.
- Creating unusually broad-scoped tokens.
- Meta API requests from unfamiliar IPs/hosts.
- Spikes in `401`/`403` requests.
- Failed queries or unusual query text from unfamiliar tokens.
- Invitations sent to emails outside approved domains.
- Query logs or audit pipelines suddenly stopping.

Combine request IDs, timestamps, and token IDs to stitch events across InfluxDB, proxies, identity providers, and the SIEM.

---

## 10. Hands-On Audit Examples by Product

### 10.1. Enterprise v1: Verifying Meta API Audit Logs

Enable configuration:

~~~toml
[meta]
  cluster-tracing = true
~~~

Restart/reload per version and deployment procedure. Perform an approved admin action in a test environment, such as creating a test user. Inspect meta node logs to verify:
- Timestamp is present.
- Caller host/IP is present.
- Username is present.
- Endpoint/action is present.
- HTTP status is present.
- Request ID is present.
- Password/hash is not logged in plaintext.

Then forward logs to the SIEM and verify searchability by username, endpoint, or request ID.

### 10.2. Enterprise v1: Testing FGA

Create a user permitted to read only a designated measurement. Test:
- Querying the granted measurement succeeds.
- Querying a prohibited measurement fails.
- Prohibited writes fail.
- Separately verify Flux; if Flux remains enabled, do not assume FGA blocks operations executed via Flux.

Save test results as evidence for permission reviews.

### 10.3. Enterprise 3.12: Reviewing Users and Tokens

Enable multi-user authentication with the appropriate methods:

~~~bash
influxdb3 serve --user-auth-type basic,oauth
~~~

Create users with matching roles and verify:
- `Auditor` views audit metadata without querying/writing data.
- `Member` queries/writes per permissions, without managing users/roles.
- `Admin` performs administrative actions.
- Database tokens created by `Member` have their scopes audited independently from the role.
- Old `apiv3_` tokens are inventoried and revoked separately when no longer needed.

Do not enable custom role authoring without a permission matrix review workflow.

### 10.4. Enterprise 3: Viewing Recent Queries

~~~bash
influxdb3 query \
  --database telemetry \
  "SELECT id, issue_time, query_type, query_text, phase, success, running FROM system.queries ORDER BY issue_time DESC LIMIT 20"
~~~

Use results to inspect recent queries. When documenting verification, note the time limits of this data; do not treat it as long-term historical evidence without an external log archive.

### 10.5. Cloud Dedicated: Investigating Queries by Token ID

Request Support to enable query logging. Once enabled, create a database token with read-only access to `_internal` for the audit team.

~~~bash
influxctl query \
  --token "$INTERNAL_READ_TOKEN" \
  --database _internal \
  --language sql \
  "SELECT time, auth_id, namespace_name, query_type, query_text, success, trace_id FROM query_log ORDER BY time DESC LIMIT 100"
~~~

Filter by token:

~~~sql
SELECT
  time,
  auth_id,
  namespace_name,
  query_text,
  success
FROM query_log
WHERE auth_id = 'token-id-xxxx'
ORDER BY time DESC
LIMIT 100
~~~

Cross-reference `auth_id` against the token inventory to locate the service owner. Do not confuse token ID with the raw token secret.

---

## 11. Common Auditing Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| No admin requests visible in Enterprise v1 logs | `cluster-tracing` disabled or meta node logs not collected | Check `[meta]`, env vars, and journald/log forwarder |
| FGA appears not to block queries | Flux remains enabled and FGA does not apply to Flux | Disable Flux per recommendations or add another control layer |
| InfluxDB 3 `Auditor` cannot query data | Expected role behavior; `Auditor` reads metadata only | Use separately approved query permissions if data reads are needed |
| `Member` token has unexpectedly broad access | Token scope can exceed role scope in Enterprise 3 | Inventory and review permissions of every token |
| Missing query history in Enterprise 3 | Looking at `system.queries`, which is recent/ephemeral state | Collect external logs or use a service with durable query logs |
| Cloud Dedicated lacks Query History | Query logging disabled by default | Contact Support to enable and assess overhead |
| Cloud TSM lacks an audit export | Docs describe provider internal logs, not a tenant export API | Maintain token inventories, change records, and ask Support for compliance evidence |
| User logged out yet JWT still works | Logout only clears local credentials | Revoke user/token via server-side workflow or wait for JWT expiry |
| Invitation history remains after deleting user | Invitation records are retained | Use active user lists to confirm access was revoked |
| Logs cannot correlate across nodes | Clock skew or missing request/trace IDs | Sync NTP and forward structured logs |
| Query logs leak information | `query_text`/`query_params` may contain sensitive literals | Restrict read access, redact, and enforce appropriate retention |

---

## 12. Periodic Audit Checklist

### Identity and Authentication

- [ ] Confirmed exact product and version: Enterprise v1, Cloud TSM, Enterprise 3, Cloud 3, or Cloud Dedicated.
- [ ] Authentication is enabled and tested.
- [ ] Shared admin accounts are avoided where named users are possible.
- [ ] LDAP/OIDC/SSO reconciled with the identity provider.
- [ ] Offboarding revokes users, sessions, and corresponding tokens.

### Authorization and Tokens

- [ ] Users have clear owners and purposes.
- [ ] Roles follow least privilege.
- [ ] Custom roles undergo permission reviews.
- [ ] Database tokens have specific scopes.
- [ ] Tokens are mapped to service owners.
- [ ] Unused tokens are revoked.
- [ ] Token rotations have change records.
- [ ] For Enterprise 3, token scopes are reviewed independently of user roles.
- [ ] For Enterprise v1 FGA, checked Flux limitations.

### Audit Evidence

- [ ] Enterprise v1 `cluster-tracing` enabled if Meta API auditing is required.
- [ ] Meta node logs forwarded and retained per policy.
- [ ] HTTP access logs/proxy logs collected if data-plane auditing is required.
- [ ] Enterprise 3 `system.queries` is not mistaken for a durable audit log.
- [ ] Cloud Dedicated query logs enabled if required and overhead assessed.
- [ ] `_internal` query log access restricted only to required teams.
- [ ] Cloud user/invitation records snapshotted periodically.
- [ ] Cloud TSM compliance reports distinguished from customer access logs.
- [ ] Log archive enforces NTP, access control, rotation, and integrity protection.

### Testing and Incident Response

- [ ] Tested unauthorized and authorized users.
- [ ] Tested token read/write scopes.
- [ ] Tested revocation/rotation.
- [ ] Tested querying audit logs and correlating token IDs.
- [ ] Alerts configured if log pipelines stop operating.
- [ ] Process exists to preserve evidence before log retention expires.
- [ ] Accountable reviewer and ticket exist for each review cycle.

**Takeaway:** Enterprise/Cloud security features do not automatically equal a complete audit trail. Enterprise v1 has audit-style logging for the Meta API; Enterprise 3.12 has multi-user RBAC, yet `system.queries` remains ephemeral in-memory recent query data; Cloud Dedicated offers optional `query_log` and invitation history; Cloud TSM publishes provider internal controls and compliance reports. For reliable audits, combine user/role/token inventories, properly scoped logs, identity-provider evidence, and durable SIEM archiving.

## Official References

1. [InfluxDB Enterprise v1 — Configure meta nodes](https://docs.influxdata.com/enterprise_influxdb/v1/administration/configure/config-meta-nodes/) — `cluster-tracing`, default `false`, Meta API request logging, and environment variables.
2. [InfluxDB Enterprise v1 — Release notes](https://docs.influxdata.com/enterprise_influxdb/v1/about-the-project/release-notes/) — Meta API audit trail when `cluster-tracing` is enabled.
3. [InfluxDB Enterprise v1 — Configure authentication](https://docs.influxdata.com/enterprise_influxdb/v1/administration/configure/security/authentication/) — enabling authentication and JWT.
4. [InfluxDB Enterprise v1 — Fine-grained authorization](https://docs.influxdata.com/enterprise_influxdb/v1/administration/manage/users-and-permissions/fine-grained-authorization/) — FGA per database/measurement/series and Flux limitation.
5. [InfluxDB Enterprise v1 — Log and trace operations](https://docs.influxdata.com/enterprise_influxdb/v1/administration/monitor/logs/) — log locations, journald, HTTP access logging, and structured logging.
6. [InfluxDB Cloud (TSM) — Security](https://docs.influxdata.com/influxdb/cloud/reference/internals/security/) — Auth0, Owner role, contract SSO/MFA, and SOC 2.
7. [InfluxDB 3 Enterprise — Manage users and authentication](https://docs.influxdata.com/influxdb3/enterprise/admin/security/manage-users/) — multi-user auth, OAuth/OIDC, JWT, and version 3.12.
8. [InfluxDB 3 Enterprise — RBAC](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/rbac/) — Admin/Auditor/Member, custom roles, and token scope limitation.
9. [InfluxDB 3 Enterprise — Query system data](https://docs.influxdata.com/influxdb3/enterprise/admin/query-system-data/) — `system.queries`, trigger logs, and system tables.
10. [InfluxDB 3 Enterprise — Debug sweep](https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/debug/sweep/) — audit trail for orphaned file cleanup, not a user access audit.
11. [InfluxDB 3 Cloud — Manage users](https://docs.influxdata.com/influxdb3/cloud/admin/users/) — Admin/Member/Auditor, custom roles, and invitation management.
12. [InfluxDB 3 Cloud — Understand roles](https://docs.influxdata.com/influxdb3/cloud/admin/users/roles/) — account/instance permissions and effective combined permissions when a user has multiple roles.
13. [InfluxDB Cloud Dedicated — Manage users](https://docs.influxdata.com/influxdb3/cloud-dedicated/admin/users/admin-ui/) — roles, invitation IDs, timestamps, and invitation history.
14. [InfluxDB Cloud Dedicated — View the query log](https://docs.influxdata.com/influxdb3/cloud-dedicated/query-data/troubleshoot-and-optimize/query-log/) — `query_log`, `auth_id`, query text, and enabling conditions.
