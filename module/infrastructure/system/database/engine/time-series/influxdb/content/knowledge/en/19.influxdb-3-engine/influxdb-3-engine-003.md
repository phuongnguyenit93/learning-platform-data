# Catalog, Schema, and Metadata Controlling Data Access

> **Chapter:** InfluxDB 3 Engine. **Scope:** understand SQL catalogs, databases, schemas, and metadata in InfluxDB 3; distinguish data-describing metadata from access permissions; inspect schema and token details; apply token scopes, schema modes, and RBAC appropriately for InfluxDB 3 Core or Enterprise. Examples use database **telemetry**, table **env_sensor**, tags **site**/**device_id**, and fields **temperature_c**/**humidity_pct**.

InfluxDB 3 has two groups of mechanisms that must be understood together without conflating them. **Catalog and schema** describe databases, tables, columns, and metadata visible to the query engine. **Authentication and authorization** determine who or which token is permitted to read, write, describe, or administer those resources. A table appearing in metadata does not mean every client can read that table's data; conversely, a token with query permission on a database does not make an undeclared table or column valid in an explicit schema.

This lesson focuses on the boundary between structure and access permissions, especially the differences between InfluxDB 3 Core and InfluxDB 3 Enterprise. This distinction is critical when deploying Telegraf, dashboards, query applications, and operator accounts.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish instance, catalog, database, schema, table, and column in InfluxDB 3.
2. Explain the roles of the **public** catalog and the **iox**, **system**, and **information_schema** schemas.
3. Use **SHOW TABLES**, **SHOW COLUMNS**, **information_schema**, and system tables to explore metadata.
4. Distinguish schema-describing metadata from time-series data and token metadata.
5. Explain authentication, authorization, subject, resource, action, and permission in the ABAC model.
6. Recognize InfluxDB 3 Core's admin token scope versus Enterprise's scoped resource tokens.
7. Distinguish **read**, **write**, **describe**, **create**, **delete**, and system-endpoint read permissions.
8. Understand multi-user RBAC in InfluxDB 3 Enterprise 3.12+, including Admin, Auditor, and Member roles.
9. Distinguish implicit schema from explicit schema and understand why schema enforcement does not replace authorization.
10. Design least-privilege provisioning flows for Telegraf, dashboards, analysts, and administrators.
11. Diagnose access errors based on database context, token scope, role, schema mode, and metadata.
12. Avoid false assumptions when migrating security configurations between InfluxDB 3 Core and Enterprise.

## 2. Data Organization and Metadata Model

### 2.1 From Instance to Column

InfluxDB 3 stores time-series data in **databases**. Each database can contain multiple **tables**; tables have **columns** representing timestamps, tags, and fields.

| Level | Meaning in InfluxDB 3 | Example |
|---|---|---|
| Instance | An InfluxDB 3 server or cluster | metrics-prod |
| Database | Container for time-series data | telemetry |
| Catalog | Catalog namespace used by the SQL query engine | public |
| Schema | Logical grouping of tables and views inside a catalog | iox, system, information_schema |
| Table | Data group corresponding to a measurement | env_sensor |
| Column | Timestamp, tag, or field | time, site, temperature_c |

In InfluxDB 3's SQL context, **public** is typically DataFusion's default catalog; **iox** is the schema containing user-created tables; **system** contains operational metadata tables; **information_schema** contains views describing SQL structure.

**Database** and **schema** are two distinct levels. The Query API's **db** parameter or the CLI's **--database** option selects the database to query. Within that database, the catalog/schema determines the table namespace. Do not use **iox** as if it were a database, and do not substitute catalog name **public** for a database.

### 2.2 Relationship Diagram

```mermaid
flowchart TD
    I["InfluxDB 3 instance / cluster"] --> D["Database: telemetry"]
    I --> C["SQL catalog: public"]
    D -. "database context for query" .-> C
    C --> IOX["Schema: iox"]
    C --> SYS["Schema: system"]
    C --> IS["Schema: information_schema"]
    IOX --> T["Table: env_sensor"]
    T --> TIME["time"]
    T --> TAGS["site, device_id"]
    T --> FIELDS["temperature_c, humidity_pct"]
    SYS --> ST["queries, parquet_files, caches..."]
    IS --> META["tables, columns, views, df_settings..."]
    I --> AUTH["Authentication / Authorization"]
    AUTH --> TOK["Tokens / user identity"]
    TOK --> PERM["Permissions on database and system resources"]
```

Metadata describes objects in the catalog; the authorization layer decides which actions a token or user can perform on a resource. These two layers interact at query execution time, but they are not the same mechanism.

### 2.3 Differences from InfluxDB 1.x and 2.x

| Generation | Familiar data namespace | Approximate equivalent in InfluxDB 3 |
|---|---|---|
| InfluxDB 1.x | Database + retention policy + measurement | Database + table; retention configured at database/table depending on product |
| InfluxDB 2.x | Organization + bucket + measurement | Database + table |
| InfluxDB 3.x | Database + table + column; SQL catalog/schema provides metadata namespace | Current model |

In InfluxDB 1.x, the retention policy is part of data addressing. InfluxDB 3 unifies database and retention period into a database model; InfluxQL compatibility still requires DBRP mapping per compatibility conventions. When migrating applications, do not assume database, bucket, and SQL schema names are interchangeable across every API.

## 3. Exploring Catalogs and Schemas with SQL

### 3.1 Listing Tables

Select the database first, then use **SHOW TABLES**:

```sql
SHOW TABLES;
```

Results include columns such as **table_catalog**, **table_schema**, **table_name**, and **table_type**. Condensed example:

```text
table_catalog | table_schema       | table_name  | table_type
public        | iox                | env_sensor  | BASE TABLE
public        | system             | queries     | BASE TABLE
public        | information_schema | tables      | VIEW
public        | information_schema | columns     | VIEW
```

- **table_catalog**: the SQL catalog containing the object.
- **table_schema**: the schema containing the object.
- **table_name**: the table or view name.
- **table_type**: object type, such as data table or view.

Tables in the **iox** schema are user-created tables. **system** and **information_schema** are metadata namespaces. The exact list depends on version and product.

### 3.2 Querying information_schema.tables

When filtering and sorting metadata:

```sql
SELECT
  table_catalog,
  table_schema,
  table_name,
  table_type
FROM information_schema.tables
WHERE table_schema = 'iox'
ORDER BY table_name;
```

This query lists data tables in the **iox** schema. It does not read sensor points and does not tell you which tokens have permission to read a table.

### 3.3 Inspecting Columns of a Table

```sql
SHOW COLUMNS IN env_sensor;
```

Or query detailed metadata:

```sql
SELECT
  table_schema,
  table_name,
  column_name,
  data_type,
  is_nullable
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND table_name = 'env_sensor'
ORDER BY ordinal_position;
```

**data_type** indicates the column's data type; **is_nullable** indicates whether the column can accept NULL. Both tags and fields appear as columns in SQL. A string-typed column alone is insufficient to conclude it is a tag; cross-check the table definition or ingest configuration.

### 3.4 Viewing Schemas and Session Settings

List schemas in the catalog:

```sql
SELECT
  catalog_name,
  schema_name
FROM information_schema.schemata
ORDER BY catalog_name, schema_name;
```

View query engine session settings:

```sql
SHOW ALL;
```

Or:

```sql
SELECT name, setting
FROM information_schema.df_settings
ORDER BY name;
```

**SHOW ALL** and **information_schema.df_settings** reflect settings of the current DataFusion session. They are not a permission list, not server-wide configuration, and not proof that a token can access every database.

### 3.5 Selecting the Right Database Context

CLI:

```bash
influxdb3 query \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  "SHOW TABLES"
```

HTTP Query API:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "q=SHOW TABLES" \
  --data-urlencode "format=jsonl"
```

**db=telemetry** sets the database for the SQL statement. The token in the header is checked before the server permits execution. Never put real tokens into SQL statements, URLs, source code, or logs.

## 4. System Schema and Internal Metadata

### 4.1 Distinguishing the Three Schemas

| Namespace | Contents | Examples |
|---|---|---|
| **iox** | User-created data tables | env_sensor, host_metrics |
| **system** | Server and table operational metadata | queries, parquet_files, last_caches |
| **information_schema** | Views describing catalogs and schemas | tables, columns, views, df_settings |

**system.queries** can provide information about currently running or recently executed queries. **system.parquet_files** describes storage files managed by the engine. These tables may vary by version; check **SHOW TABLES** and **SHOW COLUMNS** before relying on a specific column.

### 4.2 Distinguishing the system Schema from the _internal Database

Some InfluxDB 3 documentation and APIs use the special **_internal** database to query administrative metadata, such as **system.tokens**. This is a special database, not synonymous with the **system** schema inside a business database.

Example querying token metadata when supported by the version and permissions:

```sql
SELECT
  name,
  permissions
FROM system.tokens;
```

Run this query against the **_internal** database using a token with appropriate permissions. Token metadata may include name, permissions, creation time, or hash; the server never returns the raw token secret after creation. Do not assume every role is permitted to query **_internal**.

### 4.3 Metadata Is Not Sensor Data

**information_schema.columns** describes columns; **system.queries** describes query activity; **system.tokens** describes tokens. They do not replace data inside **iox.env_sensor**.

When a dashboard shows no data, distinguish three possibilities:

1. The table does not exist or has no points yet.
2. The query is selecting the wrong database/schema/table.
3. The token lacks permission to query the resource or describe the required metadata.

Do not infer that a table does not exist merely because a client cannot read it; access permissions may restrict listing or querying.

## 5. Catalog Metadata and Authorization Are Two Separate Layers

### 5.1 Metadata Answers "What Objects Exist?"

Catalogs and schemas answer questions such as:

- Which tables exist in the selected database?
- Which schema does a table belong to?
- Which columns exist and what are their data types?
- Is an object a data table or a view?
- Which default catalog/schema is the query session using?

This is structural information. Metadata does not by itself grant permissions to a caller.

### 5.2 Authorization Answers "What Is Permitted?"

Authorization evaluates:

- **Subject:** the calling token or user.
- **Resource:** a database, system endpoint, or other resource.
- **Action:** read, write, describe, create, delete...
- **Permission:** which actions are allowed on a specific resource.
- **Context:** additional contextual information if used by policy.

For example, a token with **read** on database **telemetry** can query authorized data. A token with only **describe** may be allowed to list databases or view schemas without reading points. **write** permission allows ingesting data; it does not automatically permit deleting databases or managing users.

### 5.3 Schema Mode Is Not an ACL

An explicit schema can reject a write because a table or column is undeclared. That is a data-contract check, not an identity or read-permission check.

Similarly, a column appearing in **information_schema.columns** does not mean the system supports per-column read/write permissions. Database/resource access is managed at the authorization layer; do not use schema, tag, or field names to replace ACLs.

## 6. Authentication and Authorization in InfluxDB 3 Core

### 6.1 ABAC Model

InfluxDB 3 Core uses an **Attribute-Based Access Control (ABAC)** model to evaluate permissions. In this model:

- **Authentication (authn)** verifies the token.
- **Authorization (authz)** decides whether the token is allowed to perform an action on a resource.
- **Subject** is the token representing the caller.
- **Resource** includes databases and system information endpoints.
- **Action** is the requested operation.
- **Permission** describes the set of actions allowed on a resource.

A token is a subject's credential; anyone holding the token can perform the operations granted to it. Therefore, protecting tokens is just as important as protecting passwords.

### 6.2 Admin Tokens in Core

InfluxDB 3 Core supports admin tokens:

- **Operator token** named **_admin**, which is the first administrative token created for an instance.
- The operator token has full permissions and cannot be edited or deleted; it can be regenerated via CLI/API procedures.
- **Named admin tokens** created by an administrator have full permissions; they can have an expiry set, and can be edited or deleted.
- The secret is returned upon token creation; store it in a secret manager immediately.

Create an operator token:

```bash
influxdb3 create token --admin
```

Create a named admin token:

```bash
influxdb3 create token \
  --admin \
  --name "ops-maintenance" \
  --expiry 90d \
  --token "$OPERATOR_TOKEN"
```

Admin tokens grant full permissions across the instance. Do not share a single administrative token across all Telegraf agents and dashboards if administrative access is not required.

### 6.3 Providing Tokens to CLI and HTTP API

The CLI can accept tokens via an environment variable:

```bash
export INFLUXDB3_AUTH_TOKEN="$INFLUX_TOKEN"
influxdb3 show databases
```

Or pass **--token** directly. The HTTP API uses Bearer:

```http
Authorization: Bearer AUTH_TOKEN
```

InfluxDB 1.x/2.x compatibility endpoints also support their respective token mechanisms. On v1 Basic compatibility endpoints, the password is the token and the username is ignored; on v2 endpoints, use **Authorization: Token**. Prefer headers over passing tokens in query strings because URLs can be logged in access logs, proxy logs, or terminal history.

### 6.4 Core Limitations Compared to Enterprise

Do not apply Enterprise **resource token** creation commands to Core. Core documentation focuses on admin tokens and the ABAC model; fine-grained resource tokens with **--permission** syntax are documented for InfluxDB 3 Enterprise and Cloud, not features to assume by default in Core.

Some compatibility APIs may refer to credentials as database tokens. That does not mean every Core release shares the same **db:**/**system:** resource-token workflow as Enterprise. When designing least privilege, verify the exact edition and version running before selecting token types.

## 7. Resource Tokens in InfluxDB 3 Enterprise

### 7.1 Token Scope

InfluxDB 3 Enterprise supports **resource tokens** with permissions scoped by resource. Two common groups:

- **db**: databases, permitting read/write/describe or database operations depending on supported actions.
- **system**: system information endpoints, such as health or metrics.

Permissions have the form:

```text
RESOURCE_TYPE:RESOURCE_NAMES:ACTIONS
```

Examples:

```text
db:telemetry:read
db:telemetry:write
db:telemetry:read,write
system:health:read
```

**RESOURCE_NAMES** can be one or more resource names, or **\*** when applying across all resources of that type. Wildcards widen scope significantly; use them only when the workload genuinely requires them.

### 7.2 Distinguishing Actions

| Action | General meaning |
|---|---|
| **read** | Query data in the database |
| **write** | Write data into the database |
| **describe** | List databases and inspect schemas without reading point data |
| **create** | Create databases when supported by the resource type and version |
| **delete** | Delete databases when supported by the resource type and version |
| **system:...:read** | Read the specified system endpoint |

Available actions depend on resource type and version. Do not infer that **delete** or **create** is supported on system endpoints merely because they appear in a general list of actions.

### 7.3 Creating a Write-Only Token for Telegraf

Example creating a token that can only write to the **telemetry** database:

```bash
influxdb3 create token \
  --permission "db:telemetry:write" \
  --name "telegraf-telemetry-writer" \
  --expiry 90d \
  --token "$ADMIN_TOKEN"
```

This token serves ingest. If Telegraf only sends metrics, there is no need to grant **read** to the writer token. Configure the output plugin to consume the token via a secret/environment variable; do not commit tokens to Git-managed configuration files.

### 7.4 Creating a Read-Only Token for Dashboards

```bash
influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "dashboard-telemetry-reader" \
  --expiry 90d \
  --token "$ADMIN_TOKEN"
```

A dashboard that only runs queries needs neither write nor database-admin permissions. If the dashboard needs to inspect schema metadata, verify whether the role/token also needs the **describe** action per requirements and version.

### 7.5 Creating a Schema-Describe-Only Token

```bash
influxdb3 create token \
  --permission "db:telemetry:describe" \
  --name "schema-inventory-reader" \
  --expiry 30d \
  --token "$ADMIN_TOKEN"
```

This type of token suits table/column inventory tools that do not need to read sensor data. **describe** is not equivalent to **read**: being able to view schemas does not mean permission to query point data.

### 7.6 Granting Read Access to a System Endpoint

Example token to read the health endpoint:

```bash
influxdb3 create token \
  --permission "system:health:read" \
  --name "health-probe" \
  --expiry 30d \
  --token "$ADMIN_TOKEN"
```

System tokens should be granted only for the endpoints a probe requires. Do not grant **system:*:read** for a simple health check if there is no requirement to read all system information.

### 7.7 Managing Tokens and Secrets

- **influxdb3 show tokens** lists token metadata; do not use it to recover a lost secret.
- The token secret is returned at creation time and cannot be read back in raw form from metadata.
- Set an expiry on temporary tokens or application tokens with a clear lifecycle.
- When a token is exposed or no longer used, revoke/delete the token and update clients.
- Track owner, purpose, database scope, creation time, and expiration date.

Do not share admin tokens with everyday applications. Permission to create resource tokens also requires control because someone allowed to create tokens can mint tokens broader than the scope they use to query.

## 8. Multi-User RBAC in InfluxDB 3 Enterprise

### 8.1 Version Scope

Multi-user authentication and RBAC became Generally Available in **InfluxDB 3 Enterprise 3.12**, though it remains opt-in. It governs users signing in with personal accounts and receiving JWTs. Existing **apiv3_** token workflows continue to operate independently; enabling RBAC does not automatically convert every API token into a user role.

Enable password authentication:

```bash
influxdb3 serve --user-auth-type basic
```

Enable OAuth/OIDC:

```bash
influxdb3 serve --user-auth-type oauth
```

Allow both:

```bash
influxdb3 serve --user-auth-type basic,oauth
```

The default is **--user-auth-type none**, meaning multi-user authentication is off. Password sign-in requires configuring a JWT signing key per the version's documentation; OAuth/OIDC requires configuring the identity provider's issuer, audience, and client ID.

### 8.2 Three Built-In Roles

| Role | Primary permissions | Notable restrictions |
|---|---|---|
| **Admin** | Full permissions; manage users, roles, and tokens | Intended for trusted administrators |
| **Auditor** | List/describe databases; read user, role, and token metadata | Cannot query or write data |
| **Member** | Query, write, create databases; create/read/delete resource tokens; read users and roles | Cannot delete databases; cannot manage users, roles, or admin tokens |

Auditor can inspect database structure but cannot read point data. This is a classic illustration of the difference between **describe** and **read**.

Auditor and Member cannot access system endpoints such as **/health**, **/metrics**, **/ping**, **/ready**, and cannot query the **_internal** database. Use an admin token/role for administrative tasks requiring those permissions.

### 8.3 Assigning Roles to Users

After creating users and enabling multi-user authentication, administrators assign appropriate roles. The CLI supports role assignment:

```bash
influxdb3 update user-roles \
  USER_ID \
  --role Auditor \
  --token "$ADMIN_TOKEN"
```

Replace **USER_ID** with the user ID created in Enterprise. The role assignment command takes the user ID as a positional argument; users sign in with password or OAuth/OIDC depending on server configuration.

### 8.4 Custom Roles

Custom role authoring is disabled by default via **--rbac-authoring-disabled=true**. When custom roles are needed, administrators must explicitly enable role authoring per the Enterprise version's guide. Do not assume custom roles can be created immediately after enabling user authentication.

### 8.5 Important Restriction When Granting Token Creation

In Enterprise RBAC, users permitted to create resource tokens (such as Admin or Member) can create tokens with database permissions broader than the database scope of their own role. Therefore, the **Create Resource tokens** permission is sensitive; grant it only to trusted users. A user's RBAC role does not always constrain the scope of tokens that user creates.

## 9. Explicit Schema and Implicit Schema

### 9.1 Implicit Schema

Implicit schema is the default mode. When writing Line Protocol with a new table or column, InfluxDB 3 can automatically create the table/column from incoming data. This mode fits flexible schema evolution where ingest applications need to add new fields without prior declaration.

### 9.2 Explicit Schema

Explicit schema requires declaring tables and columns before writing. Writes referencing an undeclared table or column are rejected.

Example creating an explicit database on InfluxDB 3 Enterprise:

```bash
influxdb3 create database \
  --schema-mode explicit \
  --token "$ADMIN_TOKEN" \
  telemetry_strict
```

Afterwards, declare tables/tags/fields using Enterprise's schema administration commands/APIs before sending points. The schema mode is chosen at database creation and cannot be converted in-place to the other mode; changing modes requires creating a new database and migrating data.

### 9.3 Differences Between Core and Enterprise

| Feature | InfluxDB 3 Core | InfluxDB 3 Enterprise |
|---|---|---|
| Implicit schema | Yes, default | Yes, default |
| Explicit schema | Not supported | Yes |
| Writing to undeclared table/column | Created automatically per implicit mode | Created automatically if implicit; rejected if explicit |
| Changing schema mode after database creation | No explicit mode to switch to | Cannot be changed in place |
| Purpose | Flexible ingest | Can enforce schema contracts before ingest |

Explicit schema is not a permission model. It validates write structure; tokens/roles still decide who can write to the database. Nor does schema mode create per-column read permissions.

### 9.4 Schema Evolution

In explicit schema, schema extension per Enterprise rules may allow adding declared tables/columns. Do not treat it as a mechanism to automatically rename, drop, or change column types. Check the schema evolution limits of the exact release before designing migrations.

## 10. Procedure for Inspecting Metadata and Access Permissions

A diagnostic workflow should move from namespace to permission:

### Step 1 — Identify the Exact Instance and Edition

Record Core vs. Enterprise, exact version, endpoint/port, and active auth mode. Do not use Enterprise **--permission** or RBAC guidance for Core without confirming corresponding feature support.

### Step 2 — Select the Database

Use **--database** in the CLI or **db** in the HTTP Query API. A valid query executed against a different database may return empty tables or report object not found.

### Step 3 — Explore Tables/Schemas

```sql
SHOW TABLES;
```

Filter user objects in the **iox** schema; inspect **table_type** to distinguish data tables from metadata views.

### Step 4 — Verify Columns

```sql
SHOW COLUMNS IN env_sensor;
```

Cross-check column names, data types, and nullability against Telegraf/Line Protocol configuration or declared schemas.

### Step 5 — Identify the Subject/Token

Check which token the application uses, whether the token has expired, whether it belongs to Core or Enterprise workflows, and which header/environment variable supplies the secret.

### Step 6 — Cross-Check Permissions

For Enterprise resource tokens, verify the database name and required **read**, **write**, or **describe** actions. For Enterprise RBAC, verify the user role and multi-user authentication status. For Core, confirm whether the token is an admin token authorized to perform the action.

### Step 7 — Inspect Internal Metadata When Authorized

Administrators can use **influxdb3 show tokens** or query token metadata in **_internal** when supported by the version and authorized for the token. Do not require analysts or dashboards to read **_internal** for routine operations.

## 11. Practical Example: Separating Permissions by Application Role

Suppose a monitoring platform has four components:

| Component | Responsibility | Appropriate permission in Enterprise |
|---|---|---|
| Telegraf agents | Write metrics into **telemetry** | **db:telemetry:write** |
| Dashboard | Read metrics and render charts | **db:telemetry:read** |
| Schema inventory job | List tables/columns | **db:telemetry:describe** |
| Operations admin | Create databases, tokens, and administer server | Admin token/role under controlled workflow |

Separating tokens by workload ensures that if a dashboard secret leaks, an attacker does not automatically gain write or database-admin privileges. When Telegraf must write to multiple databases, grant exactly those databases rather than an instance-wide wildcard.

In Core, do not copy Enterprise resource-token examples verbatim. If only admin tokens exist, protect admin tokens like full-privilege credentials; restrict the network surface, isolate instances/databases per operational needs, and consider Enterprise if resource-level tokens and multi-user RBAC are required.

## 12. Common Access Errors

| Symptom | Possible cause | How to check |
|---|---|---|
| HTTP 401 or unauthorized | Wrong, expired, revoked, or missing token | Check Authorization header, secret, and expiry |
| Valid token but query rejected | Missing action or resource scope | Cross-check database and **read** permission |
| Write rejected | Token lacks **write** or explicit schema has undeclared table/column | Check permissions and schema mode |
| Cannot list databases/schemas | Missing **describe** or role lacks metadata view rights | Check describe permission/role |
| **SHOW TABLES** shows no table | Wrong database context or table not yet ingested | Check **db**, ingest, and **iox** schema |
| **information_schema.columns** returns empty | Filtering wrong schema/table or database | Inspect **SHOW TABLES**, **SHOW COLUMNS** |
| Analyst can read schema but cannot query points | Has **describe** only, missing **read** | Grant read if business needs data |
| Member cannot query **_internal** | Designed RBAC restriction for system database | Use permitted system/admin workflow |
| Resource token command errors on Core | Using an Enterprise feature | Verify edition and token docs for the right product |
| Write rejected despite token having write permission | Table/column undeclared in explicit schema | Check schema definition and write payload |
| Token leaked in logs | Token passed in URL or request headers logged | Switch to secret store and Bearer header; rotate token |
| User role has no effect on legacy API tokens | RBAC applies to multi-user JWTs; **apiv3_** token workflow is independent | Determine the client's actual credential type |

## 13. Permissions and Metadata Design Checklist

- [ ] Identified InfluxDB 3 Core vs. Enterprise and version.
- [ ] Distinguished instance, database, catalog, schema, table, and column.
- [ ] Verified database context before querying metadata.
- [ ] Used **SHOW TABLES**/**SHOW COLUMNS** to verify actual structure.
- [ ] Distinguished **iox**, **system**, and **information_schema**.
- [ ] Do not treat catalog/schema metadata as an ACL.
- [ ] Selected implicit or explicit schema suited to the edition and ingest workflow.
- [ ] Distinguished data read permissions from schema describe permissions.
- [ ] Telegraf token has write permission only on required databases.
- [ ] Dashboard has read permission only on required databases.
- [ ] Administrative tokens are not embedded in regular applications.
- [ ] Resource token scope is limited by database/action when supported by Enterprise.
- [ ] Controlled token-creation permissions because new tokens can have broad scope.
- [ ] Enterprise multi-user RBAC enabled intentionally with proper role assignments.
- [ ] Understood Auditor cannot query/write and Member cannot access **_internal**/system endpoints.
- [ ] Token secrets stored securely with expiry/rotation/revocation.
- [ ] Tokens are never recorded in URLs, source code, or logs.
- [ ] Verified metadata and queries using the actual application credentials.

## 14. Self-Check Exercises

### Exercise A — Catalog and Database

In InfluxDB 3 SQL queries, do **public** and **telemetry** serve the same role?

**Answer:** No. **telemetry** is the database selected for the query; **public** is the default SQL catalog the query engine may display in metadata.

### Exercise B — iox Schema

Table **env_sensor** appears with **table_schema = 'iox'**. What does that indicate?

**Answer:** It is a user-created data table inside the queried database. It does not indicate which tokens are authorized to read the table.

### Exercise C — Metadata vs. Data Permission

A token has **describe** but not **read**. Can the token inspect the schema and then query temperature?

**Answer:** It can inspect metadata/schemas per granted permissions, but has no permission to read point data. Querying temperature requires **read**.

### Exercise D — Core vs. Enterprise

Can **influxdb3 create token --permission "db:telemetry:read"** be used as a common feature across both Core and Enterprise?

**Answer:** No. Fine-grained resource tokens are documented for Enterprise/Cloud; do not assume this command applies to Core.

### Exercise E — Explicit Schema

An Enterprise database in explicit mode receives a write with an undeclared column. Why is the write rejected?

**Answer:** Schema enforcement rejects undeclared tables/columns. This is a schema-contract failure; write permission and schema declaration are independent conditions.

### Exercise F — RBAC Auditor

An Auditor can view databases/schemas but cannot query points. Is this contradictory?

**Answer:** No. Database describe permission and data read permission are distinct actions. Auditor is granted inventory visibility without data query/write access.

### Exercise G — Token Scope

An Enterprise Member has permission to create resource tokens. Why must this permission be controlled?

**Answer:** RBAC documentation notes that tokens created by an authorized user can be granted a broader database scope than the user's own role database scope. Grant token creation only to trusted users.

## 15. Conclusion

In InfluxDB 3, databases contain tables; catalogs and schemas provide namespaces for the SQL query engine to describe tables, columns, and system metadata. **iox** holds user data, **system** holds operational metadata, and **information_schema** describes SQL structure. This metadata helps applications discover schemas but does not grant read or write permissions on its own.

Access rights are determined by authentication and authorization. Core uses tokens and admin-token workflows; Enterprise adds database/system-scoped resource tokens and opt-in multi-user RBAC starting in 3.12. Enterprise also supports explicit schemas to enforce ingest contracts; Core uses implicit schemas. When designing systems, separate read, write, and describe permissions, scope tokens by workload, keep token secrets safe, and verify both permissions and schema mode separately. Clarifying these boundaries ensures Telegraf, dashboards, analysts, and operators access only the exact data and operations they need.

### Official Documentation

- [InfluxDB 3 Core — Information schema](https://docs.influxdata.com/influxdb3/core/reference/sql/information-schema/).
- [InfluxDB 3 Core — Query system data](https://docs.influxdata.com/influxdb3/core/admin/query-system-data/).
- [InfluxDB 3 Core — Authentication and authorization](https://docs.influxdata.com/influxdb3/core/reference/internals/authentication/).
- [InfluxDB 3 Core — Manage tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/).
- [InfluxDB 3 Core — Create a database](https://docs.influxdata.com/influxdb3/core/admin/databases/create/).
- [InfluxDB 3 Enterprise — Create resource tokens](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/create/).
- [InfluxDB 3 Enterprise — Role-based access control](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/rbac/).
- [InfluxDB 3 Enterprise — Manage users and authentication](https://docs.influxdata.com/influxdb3/enterprise/admin/security/manage-users/).
- [InfluxDB 3 Enterprise — Enforce a schema](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/enforce-schema/).
