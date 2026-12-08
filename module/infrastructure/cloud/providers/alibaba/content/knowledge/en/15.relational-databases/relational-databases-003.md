# Private Networking, Whitelists, and Database Access Accounts on Alibaba Cloud

An ordering application running on ECS, ACK, or Function Compute needs to query a database, yet **not every computer on the Internet should be allowed to connect**. With **ApsaraDB RDS**, access-path security consists of multiple layers: VPC and private routing, **internal connection endpoint**, **IP address whitelist or security-group authorization**, **database account** authentication, SQL permissions, TLS, and auditing. Missing one layer can break connectivity; making one layer too permissive can expose data even while the other layers remain intact.

This lesson in the **Relational Databases** chapter of the **CLOUD_PROVIDERS_ALIBABA** module focuses on designing secure connections from Spring Boot APIs on ECS/ACK, Function Compute, and admin tools to **ApsaraDB RDS for MySQL/PostgreSQL**. Learners practice choosing private networking, assigning whitelists to exact sources, separating administrative privileges from application accounts, verifying SSL/TLS, diagnosing errors, monitoring, and controlling operational risks.

> **Context as of 11/2026:** examples use RDS in the Singapore region with a private VPC. Instance names, VPCs, CIDRs, hostnames, accounts, databases, and passwords are **illustrative**, not real provisioned values. Operations modifying whitelists, accounts, or SQL `GRANT`s must only run on authorized lab resources with a verified rollback path. Feature syntax/availability depends on engine, edition, region, and version.

## 1. Learning Objectives

After this lesson, learners can:

1. Describe the access path **ECS/ACK/FC → VPC → RDS internal endpoint → whitelist/security-group admission → DB authentication → SQL authorization**.
2. Distinguish **RDS private/internal endpoint** from public endpoint; understand VPC isolation, routing, hostnames, and cross-region/cross-VPC limits.
3. Identify the **actual source IP address** to whitelist for ECS, ACK with Flannel/Terway, FC via VPC, and on-premises clients.
4. Explain the default whitelist **127.0.0.1**, CIDR, propagation delay, and why **0.0.0.0/0** is unsuitable for production.
5. Distinguish **RDS security-group authorization** from **ECS security group outbound/inbound rules**, knowing that RDS IP whitelists and security-group authorizations are additive.
6. Distinguish **Alibaba Cloud RAM users/roles** from **database privileged/standard accounts** and MySQL/PostgreSQL **SQL `GRANT`/`REVOKE`**.
7. Design **separate accounts for applications, reporting, and migrations**, applying least privilege and storing credentials securely.
8. Configure/verify TLS, read error logs, and build runbooks for whitelist management, rotation, incident response, backups, and cost.

## 2. Principle: Four Separate Questions

When an API reports an RDS connection error, distinguish:

1. **Is there a network path?** VPC/region, endpoint, DNS, routes, security groups, and port.
2. **Is the connection source in the RDS-permitted whitelist or ECS group?** RDS may block clients before SQL authentication.
3. **Are the DB username and password valid?** The database server authenticates independently; whitelists do not create accounts.
4. **Does that account have privileges on the target database/schema/table?** Logging in does not imply permission to `SELECT`, `INSERT`, `CREATE TABLE`, or `DROP DATABASE`.

~~~mermaid
flowchart LR
  USER["orders-api application"] --> EGRESS["ECS / ACK Pod / FC VPC"]
  EGRESS --> ROUTE["VPC route + DNS + Security Group"]
  ROUTE --> ENDPOINT["RDS internal hostname:3306/5432"]
  ENDPOINT --> WL{"Client source IP / SG allowed by RDS?"}
  WL -->|No| DROP["Connection blocked"]
  WL -->|Yes| AUTH{"Database account authentication succeeds?"}
  AUTH -->|No| DENY["Access denied / authentication failed"]
  AUTH -->|Yes| PERM{"SQL GRANT sufficient for operation?"}
  PERM -->|No| FORBIDDEN["Permission denied"]
  PERM -->|Yes| OK["Execute SQL + return result"]
~~~

The diagram shows a **diagnostic mental model**, not the exact packet-processing order of every RDS edition. Network/whitelist/SQL privileges are **three distinct control groups**; an Allow in one group does not bypass boundaries of the others.

### 2.1 Four Layers That Do Not Replace Each Other

| Layer | Example | What It Protects | What It Does Not Protect |
| --- | --- | --- | --- |
| **VPC/internal endpoint** | RDS and ECS in same VPC | Private network boundary, avoids public path by default | Does not authenticate users inside the database |
| **RDS IP whitelist / SG authorization** | Allow 10.40.1.10/32 or an ECS SG | Limits which sources can open connections | Does not decide which user may `DELETE` |
| **Database credentials and SQL grants** | `orders_app` has DML only on `orders` | DB identity and data-operation rights | Does not stop attacks from a compromised host if credentials leak |
| **TLS and audit** | `VERIFY_IDENTITY`, SQL Explorer/Audit | Protects transit and enables traceability | Does not replace VPC and least privilege |

**A private network does not automatically mean safe.** Hosts inside a VPC can still be compromised; leaked credentials can be abused from whitelisted sources. Defense-in-depth and monitoring are required.

## 3. Designing VPC and Internal Endpoints for RDS

### 3.1 Reference Architecture in the Same Region/VPC

~~~mermaid
flowchart TB
  CLIENT["Web / Mobile"] --> ALB["Public ALB: HTTPS 443"]
  subgraph VPC["VPC ap-southeast-1: 10.40.0.0/16"]
    subgraph ZONEA["Zone A: vSwitch app-a"]
      ECS["ECS orders-api A: 10.40.1.10"]
      POD["ACK orders-api Pod / Node"]
    end
    subgraph ZONEB["Zone B: vSwitch app-b"]
      ECSB["ECS orders-api B: 10.40.2.10"]
    end
    subgraph DB["RDS MySQL/PostgreSQL"]
      DNS["Private RDS endpoint"]
      WL["Whitelist: exact app sources / limited CIDRs"]
      SQL["DB users: orders_app / reporting_ro / migrator"]
      DNS --> WL --> SQL
    end
  end
  ALB --> ECS
  ALB --> ECSB
  ECS --> DNS
  ECSB --> DNS
  POD --> DNS
  SQL --> DATA[("orders database")]
  OPS["Admin via controlled VPN/bastion/DMS"] -. "Authorized sources only" .-> DNS
~~~

In this example, the private application network is **10.40.0.0/16**, with app instances in two zones having distinct private IPs. RDS uses a **service-provisioned hostname**. For MySQL, the port is typically **3306**; for PostgreSQL, typically **5432**, though you must verify the **actual port** in the console.

**Do not connect using a hardcoded RDS IP.** Primary/secondary failover or configuration changes can alter the IP behind the hostname; use the DNS endpoint and configure reconnection in the connection pool.

### 3.2 Internal vs Public Endpoints

| Criterion | Internal Connection Endpoint | Public Connection Endpoint |
| --- | --- | --- |
| How is it provisioned? | Provided by RDS by default | Must be requested/allocated separately if supported |
| Access path | Private connectivity within supported topology | Over the Internet |
| Suitable when | ECS/ACK/FC in same VPC or properly peered VPCs | Exceptional remote access needs after review |
| Preferred for production | **Yes** | Avoid unless strictly required |
| Still needs whitelist and DB account? | **Yes** | **Yes** |
| Is the IP behind DNS fixed? | Not guaranteed | Not guaranteed; use hostname |

Alibaba Cloud documentation from 10/2026 notes that **RDS no longer supports creating new instances on Classic Network**; guides mentioning Classic Network/ClassicLink primarily serve migration or legacy systems. New projects should use **VPC**. Legacy docs may still describe enhanced whitelists categorized by **VPC/Classic**, so verify existing instances carefully.

### 3.3 Same VPC, Different VPC, and Cross-Region

- **Same region, same VPC:** the private endpoint path is normally the simplest supported option; still requires a valid whitelist, port, and account.
- **Same region, different VPC:** VPCs are logically isolated; merely having an internal hostname does **not** create a route. You need **VPC Peering/CEN** or a supported interconnect, plus matching routes/security/whitelists.
- **Different region:** no direct private routing by default. Consider **CEN, VPN Gateway, Express Connect**, or database refactoring/migration depending on latency/RPO goals. Never treat a private endpoint as a globally routable public address.
- **On-premises:** via VPN/Express Connect and routes to the VPC, whitelist the on-premises source private IP/CIDR as seen by RDS; if using the Internet, allocate a public endpoint and whitelist only **fixed public egress IPs**.
- **Different account:** design cross-account/VPC connectivity per corresponding product and explicit permissions; never infer access just from sharing an organization.

**The farther the region, the higher the latency of every SQL round-trip.** An API making 20 sequential SQL calls can suffer severe latency if RDS is in another region; keep compute and database close and batch queries.

## 4. IP Whitelist: RDS's Network Gate

The **IP address whitelist** specifies which source IPs/CIDRs RDS accepts connections from. When creating RDS MySQL/PostgreSQL, the **default** whitelist usually contains only **127.0.0.1**, meaning **no external application access is allowed** until you add appropriate IPs.

### 4.1 CIDR and Examples to Understand

| Value | Scope | Recommendation |
| --- | --- | --- |
| **10.40.1.10** or **10.40.1.10/32** | Single private IPv4 | Good when source IP is stable |
| **10.40.1.0/24** | Subnet of 256 addresses | Reasonable when Pods/instances rotate IPs within an isolated private subnet |
| **10.40.0.0/16** | Entire large VPC | Too broad if untrusted workloads share the VPC |
| **203.0.113.10/32** | Example public IP in TEST-NET-3 | Illustrative only for bastion/static egress cases |
| **127.0.0.1** | Default loopback | Blocks remote connections from ECS apps |
| **0.0.0.0/0** | **All IPv4 addresses** | **Never use in production**, especially with a public endpoint |
| **0.0.0.0** | Not valid CIDR for all-Internet | Do not confuse with 0.0.0.0/0 |

Do not whitelist an **ECS public IP** if requests travel over the **private endpoint** and RDS sees the **private IP**. Conversely, clients going through a public endpoint/NAT require the **egress IP seen by RDS**, not a laptop's private IP.

**Whitelisting is not SSL/TLS.** A connection from an authorized IP without encryption may still violate security requirements; configure TLS separately.

### 4.2 Whitelist Groups and Limits

According to 2026 RDS MySQL/PostgreSQL documentation:

- The default whitelist group can have its entries edited, but **the group itself cannot be deleted**.
- An instance can have up to **50 whitelist groups** and **1,000 IP/CIDR entries** depending on engine/edition and template usage.
- Multiple groups combine as a union permitting sources listed in any applicable allow group; **it is not an ordered firewall Deny list**.
- Whitelist changes typically have a **propagation delay of about one minute** and normally do not require an instance restart.
- System groups like **dms, dts, hdm_security_ips** may be added by internal services for management; do not arbitrarily delete or alter them without confirming their role.

Legacy RDS MySQL features an **enhanced whitelist mode** separating **VPC/Classic Network** groups, so VPC clients must go into the **VPC-type whitelist**. Do not apply legacy rules blindly to every MySQL 8.0/new edition.

### 4.3 Whitelist Templates and Blast Radius

**Whitelist templates** allow applying a shared IP/CIDR set across multiple RDS MySQL instances; handy when many DBs are accessed by a fixed app range. However:

- Editing a template can change permissions across all linked instances **simultaneously** after propagation.
- Deleting a template can cut off access for multiple applications relying on its entries.
- Document **owner, dependent apps, list of instance IDs, change approval, and rollback**.
- Avoid mixing development IPs, production IPs, and untrusted partners in one template.

Templates are toil-reduction tools, **not a permission boundary replacing RAM/SQL**.

## 5. Which Source IP Needs to Be Whitelisted?

What matters most is not RDS's IP address, but the **source IP when TCP packets reach RDS**.

| Workload Source | Connection Path | What Source to Add to RDS Whitelist? |
| --- | --- | --- |
| ECS in same VPC | Internal endpoint | **ECS private IP**, or an approved dedicated subnet |
| Multiple frequently replaced ECS instances | Internal endpoint | **ECS security-group authorization** if supported, or dedicated private CIDR |
| ACK using **Flannel** | Pod → node SNAT → internal endpoint per CNI | **ECS worker node private IP** or appropriate node range |
| ACK using **Terway** | Pod has a VPC IP | **Pod private IP** or dedicated Pod CIDR/vSwitch per design |
| ACK virtual node/ECI | Mode-specific CNI/Pod IP assignment | Check **actual source IP/CIDR** of Pods in that mode; do not assume Flannel rules apply |
| Function Compute attached to VPC | FC VPC/vSwitch → internal endpoint | **vSwitch CIDR** used by FC per FC documentation |
| Bastion or admin ECS in same VPC | Internal endpoint | Bastion private IP, as `/32` if static |
| On-prem via VPN/Express Connect | Private routing | On-prem CIDR/IP actually reaching RDS after any NAT |
| Laptop over Internet (exception) | Public endpoint | Office/VPN **static public egress IP/32**, not private IP |

**Flannel vs Terway is a key interview point:** ACK Flannel typically presents node IPs to RDS, while Terway typically presents Pod IPs. However, if your setup adds NAT/proxies or special CNI modes, observe the real network path rather than guessing from the plugin name.

### 5.1 Finding IPs in the Console

- ECS: go to **ECS Console → Instances → select region**, inspect the instance's private IP.
- ACK: go to **ACK Console → Cluster → Workloads/Pods or Nodes**, inspect **Pod IP / Node IP** and CNI; verify against RDS routes and vSwitches.
- FC: check the function's **Network/VPC settings** for the **vSwitch CIDR** assigned to FC; do not whitelist a transient runtime IP assuming it stays constant.
- On-prem: inspect the organization's NAT/egress gateway; do not use an external browser IP lookup from a different machine as proof of a server's source IP.

### 5.2 Why Is Whitelisting Too Broad a Range Dangerous?

Suppose a VPC is **10.40.0.0/16**, where the API uses subnet **10.40.1.0/24**, while test environments and unrelated VMs share the VPC. Adding the entire **10.40.0.0/16** to the RDS whitelist means machines in all other subnets can reach the DB authentication layer if routes/SGs also allow it.

Prefer **dedicated app subnets + tight CIDR whitelists**, or **security-group authorization** for the exact ECS fleet where available. If Pod IPs churn frequently, use a dedicated Pod network range with clear lifecycle governance; **never add 0.0.0.0/0 just to avoid managing IPs**.

## 6. RDS Security Group Authorization vs ECS Security Groups

RDS MySQL allows linking **ECS security groups** as allowed connection sources alongside IP whitelists. This is not the same as placing all traffic under one ECS firewall rule.

| Mechanism | Where It Lives | Function | Limitations |
| --- | --- | --- | --- |
| **ECS SG outbound rule** | ECS security group | Controls traffic leaving ECS | Does not automatically permit RDS access |
| **ECS SG inbound rule** | ECS security group | Controls traffic entering ECS | Does not replace the RDS whitelist |
| **RDS IP whitelist** | RDS Console | Specifies accepted source IPs/CIDRs | Must update if IPs change |
| **RDS security-group association** | RDS MySQL Whitelist and SecGroup | Allows **ECS instances in linked SGs** to reach RDS | Engine/edition/region dependent; not all Pods/FCs are ECS SG members |

**Important:** for RDS MySQL, the IP whitelist and linked ECS SGs **both take effect additively (union of permissions)**. If the whitelist has `0.0.0.0/0`, linking a narrow SG does not restrict RDS; you must **remove the overly broad entry**.

07/2026 documentation notes each RDS MySQL instance supports up to **10 security groups** where the feature exists in the region/edition; some regions do not support it. SGs must match the network type. Changing network types can **invalidate** SG associations, requiring reconfiguration.

### 6.1 When Should You Use SG Association?

- An API running on **Auto Scaling ECS** frequently rotates private IPs, while all fleet instances belong to a dedicated SG.
- You want access policies tied to an **application server group** rather than maintaining individual ECS IPs.
- You have ensured the SG **contains only ECS instances needing DB access** and SG admins cannot arbitrarily add unapproved hosts.

**Do not assume ACK Terway Pods or Function Compute automatically inherit all rights from a linked ECS SG.** For those, verify the actual source IP and network mode recognized by RDS to avoid over-permissioning via identity confusion.

## 7. Configuring IP Whitelists in the RDS Console

### 7.1 Safe Procedure

1. Verify **Account → Region → RDS Instance ID → Engine/version → VPC**; never edit production by mistake.
2. Open **RDS Console → Instances → Instance → Whitelist and SecGroup** (label may vary by edition).
3. Inspect **Whitelist Settings**, confirming mode, current groups, and any applied templates/system groups.
4. Select default or create a purposefully named group like **orders-app-vpc**.
5. Add the **exact private IP/32** or **smallest reasonable source CIDR**, e.g., `10.40.1.10/32` and `10.40.2.10/32`.
6. Save, wait roughly **one minute** for propagation; test from the **actual workload source**, not a random laptop.
7. Verify signed DB login, SQL permissions, TLS, application metrics, and change audit.
8. Only after new sources work cleanly, remove obsolete entries and document rollback.

**Never add `0.0.0.0/0` to fix “cannot connect to database”.** It opens the whitelist to all IPs; if a public endpoint is active, brute-force and credential-stuffing risk spikes sharply.

### 7.2 Before/After Change Example

~~~text
RDS MySQL instance: orders-db-lab (illustrative)
Internal endpoint: <internal-rds-hostname>
Port: 3306

Whitelist BEFORE:
  default: 127.0.0.1

Whitelist AFTER:
  default: 127.0.0.1
  orders-app-vpc: 10.40.1.10/32,10.40.2.10/32

Expected:
  ECS orders-api A (10.40.1.10) → network admission OK
  ECS orders-api B (10.40.2.10) → network admission OK
  ECS unrelated (10.40.9.30)    → network admission DENY
  Internet anonymous client      → no public endpoint; no public route
~~~

This is an **expected state description**, not proof of actual network or account success. SQL account/credentials and `SELECT`/`INSERT` grants must still be tested separately.

### 7.3 Updating Whitelists Without Disrupting Applications

- **Add-first, verify, remove-old**: use when migrating ECS fleets/CIDRs/Pod subnets.
- Add routes/whitelists first, switch application endpoints/rollout next, and delete old entries last.
- For whitelist templates, review **all affected instances**.
- Record before/after test cases: **approved client succeeds**, **unapproved client fails**, **database role cannot execute forbidden SQL**.
- For remote maintenance, use **DMS** or a private-connected bastion rather than opening a public DB endpoint unnecessarily.

## 8. RDS Accounts: RAM Identity vs Database Identity

When provisioning an RDS instance, there are two identity layers:

- **Alibaba Cloud RAM user/role:** used to call **RDS Console/OpenAPI**, such as viewing instances, managing whitelists, creating/resetting DB accounts, enabling logs, or managing networks.
- **Database account:** username and password authenticated by the database engine when a client connects to **MySQL/PostgreSQL**, paired with SQL permissions at the database/schema/table level.

A RAM role with **rds:DescribeDBInstances** does not automatically gain **`SELECT` on the `orders` table**. Conversely, a DB account with only `SELECT` cannot open a public endpoint or modify RDS whitelists via Alibaba Cloud APIs.

### 8.1 Identity Model

~~~mermaid
flowchart TB
  ADMIN["Platform admin / CI"] --> RAM["Alibaba Cloud RAM role"]
  RAM --> CONSOLE["RDS Console / OpenAPI"]
  CONSOLE --> CONFIG["Network, whitelist, accounts, backup, audit"]
  APP["Spring Boot orders-api"] --> CREDS["DB credentials from secret manager"]
  CREDS --> CONNECT["MySQL/PostgreSQL authentication"]
  CONNECT --> GRANTS["SQL GRANT/REVOKE"]
  GRANTS --> TABLES["orders schema and tables"]
  APP -. "VPC/Whitelist required" .-> CONNECT
~~~

**If an ECS/ACK/FC RAM role is used to read secrets from KMS or a secrets manager**, that is permission to **fetch credentials**, not RDS authenticating IAM directly instead of a database username/password. Some engines/services offer specialized advanced authentication mechanisms; use them only after verifying support on the target instance.

### 8.2 Privileged and Standard Accounts

| Characteristic | RDS MySQL | RDS PostgreSQL |
| --- | --- | --- |
| **Privileged account** | At most **one account** with extended privileges to manage the DB instance | Can create **multiple privileged accounts** per RDS PostgreSQL capabilities |
| How privileged account is created | **Console or API**, not ordinary SQL `CREATE USER` | **Console or API** |
| **Standard account** | Multiple accounts; login-only by default until granted rights | Multiple accounts; database/schema/object privileges must be configured explicitly |
| How standard account is created | Console, API, or SQL | Console, API, or SQL |
| Recommended app rights | `SELECT/INSERT/UPDATE/DELETE` on exact database/tables | `CONNECT/USAGE` and DML on exact schemas/tables |
| Should runtime use a privileged account? | **No** | **No** |
| Can account type change after creation? | Cannot switch type directly | Check engine/account type rules; granting privileges yourself does not convert RDS account type |

To avoid confusion: **an RDS privileged account is not an unrestricted OS or system-table superuser**. Alibaba Cloud maintains managed-service boundaries on engines. PostgreSQL privileged accounts have broad permissions, yet still differ from unrestricted self-managed superusers.

### 8.3 Separating Accounts by Workload

| DB Identity | Usage | Recommended Permissions |
| --- | --- | --- |
| **orders_app** | 24/7 orders API | `SELECT, INSERT, UPDATE, DELETE` on required business tables |
| **orders_reporting_ro** | Dashboard reporting | `SELECT` only on approved tables/views |
| **orders_migrator** | Flyway/Liquibase, release schema migrations | Required `CREATE/ALTER/DROP` in managed schema, CI/deploy only |
| **orders_support_ro** | Ops troubleshooting | Minimal `SELECT`, ideally via masked views |
| **rds_privileged_admin** | Account and structure admin per change request | Never given to app runtime; stored in secure vault |

**One account for every application** destroys least privilege and auditability: if one API is compromised, an attacker can read/alter another API's data. Separate principals by service/environment and track **owner, rotation date, and database scope**—never share a password across production, staging, and lab.

### 8.4 DB Passwords and Credential Lifecycle

- Generate strong, unique passwords; store in **KMS/Secrets Manager or an organization-approved secret store**.
- Never place them in Git, Dockerfiles, emails, CI logs, shell commands saved to history, or unencrypted config files.
- On ECS, use RAM instance roles to access the secret store; on ACK use RRSA/workload identity; on FC use scoped execution roles.
- Plan **graceful rotation** to minimize downtime: provision new account, roll out new connection strings/secrets, monitor, then revoke old account.
- Changing the password of an account with active connection pools **may leave existing connections alive briefly** while new connections fail until credentials sync; never rotate passwords carelessly during peak hours.
- Immediately revoke compromised credentials; inspect active sessions, SQL audits, and access history.

## 9. MySQL: Granting SQL Permissions to Application Accounts

Suppose an **RDS MySQL** instance has database **orders**, with **orders_app** and **orders_reporting_ro** created as **standard accounts** via Console/API. Use a privileged account or an account with appropriate `GRANT` authority in a **lab environment**.

### 9.1 Granting Exact Required Rights

~~~sql
-- MySQL illustration for existing accounts.
-- Run as a DB identity with GRANT privilege on database orders.
-- Verify actual host-part of the account before applying.

GRANT SELECT, INSERT, UPDATE, DELETE
ON orders.*
TO 'orders_app'@'%';

GRANT SELECT
ON orders.*
TO 'orders_reporting_ro'@'%';

-- Admin checks granted permissions:
SHOW GRANTS FOR 'orders_app'@'%';
SHOW GRANTS FOR 'orders_reporting_ro'@'%';
~~~

**Crucial for MySQL:** the host part of a DB account, e.g., `'orders_app'@'%'`, is **MySQL account matching**, **not a replacement for RDS IP whitelists/VPC networking**. The host-part may be created/managed by RDS tooling; inspect the actual account so you do not run `GRANT` against the wrong host and wonder why rights are missing.

In production, **`SELECT` on an entire database** may still be too broad: if only `orders` and `order_items` are needed, consider **table-level** `GRANT`s. Separate the migration account from the runtime account so SQL injection in an API cannot run DDL.

### 9.2 Table-Level Grants Only

~~~sql
-- Specific example if orders_app does not need access to all tables.
GRANT SELECT, INSERT, UPDATE
ON orders.purchase_orders
TO 'orders_app'@'%';

GRANT SELECT, INSERT
ON orders.order_items
TO 'orders_app'@'%';

-- Never grant CREATE USER, DROP TABLE, SUPER, or global rights to runtime.
~~~

Use this only **after designing baseline grants**; if broad `orders.*` was already granted in Section 9.1, adding narrower grants **does not shrink** existing rights. True least privilege requires **revoking broad grants first** under a change plan.

### 9.3 REVOKE and Permission Verification

~~~sql
-- Apply only with change approval and confirmed account scope.
-- Example: remove DML rights from reporting account if granted by mistake.
REVOKE INSERT, UPDATE, DELETE
ON orders.*
FROM 'orders_reporting_ro'@'%';

-- Log in as the target account and inspect effective grants:
SHOW GRANTS FOR CURRENT_USER();

-- Verify actual authenticated server identity:
SELECT USER(), CURRENT_USER(), DATABASE();
~~~

**Note:** `REVOKE` can fail if the exact privilege was not granted at that scope, or permissions may still come from another grant. Evaluate overall grants per engine; never assume a single `REVOKE` clears all rights if global or database-level grants remain.

### 9.4 Common MySQL Errors

| Error | Common Meaning | Where to Check |
| --- | --- | --- |
| **ERROR 1045 (28000) Access denied** | Wrong password/account host, incompatible auth | Username, password, `user@host`, plugin/SSL |
| **ERROR 1044 (42000) Access denied to database** | Account lacks database privileges | `SHOW GRANTS`; use properly scoped standard account |
| **ERROR 1142 command denied** | Missing table-level privilege | Table-level `GRANT SELECT/DML` |
| **ERROR 1040 Too many connections** | Pool/concurrency exceeds engine limit | RDS metrics, Hikari `maxPoolSize`, app replicas |
| **ERROR 2003 Can't connect to server** | TCP/network/whitelist/endpoint error | DNS, port, VPC, SG, whitelist |

A **standard account with default login only** cannot create databases or alter schemas. Never fix this by running the app as the privileged account; grant proper permissions or use a dedicated migration role.

## 10. PostgreSQL: Permissions by Database, Schema, and Object

PostgreSQL uses **roles**, **databases**, **schemas**, **tables**, and **sequences**. A user who can log into a database will still hit **permission denied for schema app** without `USAGE`/`CREATE`.

### 10.1 Separating Application and Migration Rights

Suppose RDS PostgreSQL has database **orders**, schema **app**, and three safely created DB roles:

- **orders_app:** DML only.
- **orders_report_ro:** read-only on required tables.
- **orders_migrator:** owner or role executing migrations with DDL rights in schema `app`.

~~~sql
-- Connect with a role authorized to manage grants, in a lab environment.
-- Database orders and schema app must already exist.

GRANT CONNECT ON DATABASE orders
TO orders_app, orders_report_ro, orders_migrator;

GRANT USAGE ON SCHEMA app
TO orders_app, orders_report_ro;

GRANT USAGE, CREATE ON SCHEMA app
TO orders_migrator;

GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA app
TO orders_app;

GRANT SELECT
ON ALL TABLES IN SCHEMA app
TO orders_report_ro;

-- For apps using sequences for primary keys:
GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA app
TO orders_app;
~~~

`ON ALL TABLES` grants apply only to **existing tables** in the schema, not future tables created by migrations. Use **`ALTER DEFAULT PRIVILEGES`** targeting the exact **owner/role creating objects**:

~~~sql
-- Applies only to future tables created by orders_migrator
-- in schema app (or specified role), not all owners.
ALTER DEFAULT PRIVILEGES
FOR ROLE orders_migrator
IN SCHEMA app
GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLES TO orders_app;

ALTER DEFAULT PRIVILEGES
FOR ROLE orders_migrator
IN SCHEMA app
GRANT SELECT ON TABLES TO orders_report_ro;

ALTER DEFAULT PRIVILEGES
FOR ROLE orders_migrator
IN SCHEMA app
GRANT USAGE, SELECT ON SEQUENCES TO orders_app;
~~~

**Do not copy-paste SQL verbatim before schema `app` exists or if roles have wrong ownership.** PostgreSQL object ownership governs `ALTER`/`DROP`; app DML rights do not let the app alter schemas. If using the default **public** schema, inspect `public` schema privileges and engine-version policies rather than assuming `PUBLIC` has `CREATE` everywhere.

### 10.2 Verifying Effective PostgreSQL Permissions

~~~sql
-- Run on the active connection; primarily read-only checks.
SELECT current_user, current_database(), inet_client_addr(), inet_server_addr();

-- Check caller's privileges on actual schema/table:
SELECT has_schema_privilege(current_user, 'app', 'USAGE') AS can_use_app_schema;

-- Hypothetical table app.purchase_orders:
SELECT has_table_privilege(current_user, 'app.purchase_orders', 'SELECT') AS can_read_orders;

-- Using psql in lab to inspect role/schema grants:
-- \du
-- \dn+
-- \dp app.*
~~~

**`inet_client_addr()`** shows the IP PostgreSQL sees for the session, helping verify source IP; it can return `NULL` for local/special connections, and proxies change the perceived source. Never generalize the network path of all Pods/clients from a single log IP.

### 10.3 Differences in Privileged Accounts

RDS PostgreSQL supports creating **multiple privileged accounts** via Console/API, whereas RDS MySQL has one privileged account in the standard model. Even so, a PostgreSQL privileged account **is not identical to a self-managed superuser**: system operations/tables are protected by Alibaba Cloud with dedicated constraints.

Apps never need privileged accounts just to `SELECT`/`INSERT`. If migrations need `ALTER TABLE`, design owner/migrator roles properly. Avoid overusing **`GRANT ALL PRIVILEGES ON DATABASE`**, which does not automatically grant schema/table rights the way beginners expect.

## 11. TLS/SSL: Protecting Data in Transit

**A private VPC path does not encrypt SQL traffic by itself.** For financial/customer data or compliance requirements, enable **TLS**, verify server certificates, and establish rotation procedures.

### 11.1 Verification Modes

| Mode | Description | Protection Level |
| --- | --- | --- |
| **DISABLED/disable** | Unencrypted | Unsuitable for sensitive data |
| **PREFERRED/prefer** | Can fall back to plaintext depending on client/server | Does not guarantee TLS |
| **REQUIRED/require** | Requires TLS without necessarily verifying server certificate | Better than plaintext, needs server identity validation |
| **VERIFY_CA/verify-ca** | TLS + CA verification | Stronger protection against server spoofing |
| **VERIFY_IDENTITY/verify-full** | TLS + CA + hostname identity | Preferred when certificates and endpoints match |

### 11.2 Enabling TLS on RDS MySQL

According to RDS MySQL documentation updated **13/10/2026**, **SSL encryption is disabled by default** on covered instances. Enable via:

1. **RDS Console → Instance → Data Security → SSL**.
2. Check MySQL version, minor engine version, edition, and the **TLS-protected endpoint**.
3. Enable SSL, optionally selecting **Forceful Encryption** if supported and clients are tested.
4. Download the **CA certificate chain** and configure client verification.
5. Test TLS connections in the lab before enforcing in production; schedule maintenance if the operation triggers a restart/switchover.

**Caution:** enabling/disabling SSL across engines/editions may cause a **restart or primary/secondary switchover**; updating certificates on certain MySQL versions may also trigger restarts. Certificates expire, requiring proactive renewal and app reconnect testing. If read-only replicas exist, enabling SSL on primary does not automatically enable it on every replica.

### 11.3 MySQL CLI: Testing TLS Connections

~~~bash
# Run on an authorized ECS/bastion; never put passwords on the command line.
# Replace hostname/path with real values after downloading CA from RDS Console.
mysql \
  --host=<RDS_INTERNAL_HOST> \
  --port=3306 \
  --user=orders_app \
  --password \
  --ssl-mode=VERIFY_IDENTITY \
  --ssl-ca=/etc/rds-certs/ApsaraDB-CA-Chain.pem \
  orders
~~~

This example uses a MySQL CLI supporting **`--ssl-mode`**. `VERIFY_IDENTITY` fails if the certificate hostname mismatches; **never “fix” it by disabling verification**—use the matching endpoint/certificate and CA configuration. Inside the session, verify:

~~~sql
SHOW STATUS LIKE 'Ssl_cipher';
SHOW STATUS LIKE 'Ssl_version';
~~~

A **non-empty `Ssl_cipher`** indicates an encrypted session. In Java/Spring Boot, configure a JDBC driver supporting **`sslMode=VERIFY_IDENTITY`** with the corresponding truststore/CA.

### 11.4 PostgreSQL SSL and Client Verification

On RDS PostgreSQL, configure SSL on the **Data Security/SSL** page per edition/engine; download the CA chain and use client **`sslmode=verify-full`** when hostnames match.

~~~bash
# Run in an authorized admin terminal.
# psql prompts for password as required by auth configuration.
psql "host=<RDS_INTERNAL_HOST> \
port=5432 \
dbname=orders \
user=orders_app \
sslmode=verify-full \
sslrootcert=/etc/rds-certs/ApsaraDB-CA-Chain.pem"
~~~

**Important:** enabling SSL on RDS PostgreSQL **may not automatically force every client onto TLS**; blocking non-TLS requires enforcing an SSL/ACL policy. 10/2026 docs describe **client certificate ACL** or managed **`pg_hba.conf`** options where supported, which can temporarily impact availability. Do not try to edit `pg_hba.conf` directly on a managed host like a self-hosted server; use the service UI/workflow.

## 12. Spring Boot Application: Connecting to RDS Without Exposing Credentials

The **orders-api** app should receive configuration from a secrets store/CI runtime, never from Git:

~~~yaml
# Illustrative application.yml. Contains URL/username placeholders only.
# No real secrets are stored here.
spring:
  datasource:
    url: jdbc:mysql://<RDS_INTERNAL_HOST>:3306/orders?sslMode=VERIFY_IDENTITY
    username: placeholder-orders-app
    password: placeholder-replace-through-secret-injection
    hikari:
      maximum-pool-size: 10
      minimum-idle: 2
      connection-timeout: 3000
      validation-timeout: 5000

management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

**This is a structural template, not a copy-paste production `application.yml`.** In production, datasource values **are injected via environment variables or a secrets manager**; never commit literal passwords in YAML. JDBC **`VERIFY_IDENTITY`** requires a compatible **trusted CA certificate/Java truststore**; adding the query parameter alone fails if the JVM does not trust the RDS certificate. For PostgreSQL, use the PostgreSQL JDBC URL with `sslmode=verify-full` and matching CA config.

### 12.1 Connection Pool Sizing During Scaling

Suppose `orders-api` runs **20 Pods** on ACK, each with **Hikari `maximumPoolSize=10`**:

~~~text
20 Pods × 10 connections/Pod = max ~200 DB connections

If HPA scales up to 60 Pods:
60 × 10 = max ~600 DB connections
~~~

This excludes admin sessions, batch workers, replication/system connections, and connection leaks. RDS instances have **`max_connections` limits by engine/instance class**. When Pods autoscale, budget total connections and consider a database proxy or appropriate pool limits.

**Readiness and liveness:** the API may tie readiness to RDS if it cannot serve requests during a DB outage. However, never tie liveness to the DB in a way that causes **all Pods to restart** during an RDS failover, triggering a connection storm. Tune timeouts/retries/circuit breakers to SLOs.

### 12.2 Java/Spring Boot Security Checklist

- Configure the **JDBC URL with the internal RDS hostname**, not a public hostname or static IP unless necessary.
- Inject passwords through approved mechanisms; restrict read access to container env/logs/secrets.
- Use the **`orders_app`** database account and a separate migration account.
- Configure TLS server identity verification and plan CA rotation.
- Set appropriate query timeouts, statement timeouts, pool sizes, retry policies, and transaction isolation.
- Use **`PreparedStatement`/ORM parameter binding** to prevent SQL injection; never concatenate raw input into SQL.
- Monitor DB latency, slow queries, active/idle/waiting pool connections, 5xx rates, and RDS CPU.

## 13. Connecting from ECS, ACK, Function Compute, and Admin Environments

### 13.1 ECS in the Same VPC

**Scenario:** Spring Boot on ECS `10.40.1.10` needs to connect to RDS MySQL.

1. Confirm ECS and RDS share the same region and VPC; copy the RDS internal hostname/port from the Console.
2. Verify ECS **security group outbound** allows TCP 3306 and check routes/DNS.
3. Add **`10.40.1.10/32`** to the RDS whitelist, or consider **RDS SG association** for the ECS fleet if supported.
4. Provision standard DB account **`orders_app`** with DML on the right database/schema.
5. Enable TLS and verify certificates on the client.
6. Connect from the ECS instance itself; inspect app readiness, DB latency, logs, and error codes.

**Do not** assign public IPs to RDS or ECS just for two same-VPC instances to communicate. Even if ECS has an EIP for serving Internet traffic, connections to the RDS internal endpoint remain private when DNS/routes are right.

### 13.2 ACK: Flannel vs Terway and Pod Churn

~~~mermaid
flowchart TB
  subgraph ACK["ACK Managed cluster in VPC"]
    PF["Flannel Pod 172.XX.YY.ZZ"] --> NF["ECS worker private IP (SNAT)"]
    PT["Terway Pod 10.40.5.50"] --> NT["VPC Pod IP"]
  end
  NF --> RDS["RDS internal endpoint + whitelist"]
  NT --> RDS
~~~

| CNI | What RDS Typically Sees | How to Design Whitelist |
| --- | --- | --- |
| **Flannel** | ECS worker private IP | Node pool private CIDR or appropriate ECS group |
| **Terway** | Pod private/VPC IP | Dedicated Pod vSwitch/CIDR or verified Pod IPs |
| **Terway with special configs** | Depends on SNAT/NAT/sidecar/proxy | **Measure actual source IP** first; never guess |

When node pools autoscale, **new worker ECS private IPs** might fall outside old whitelists/SGs. When a Terway Pod reschedules to another vSwitch, its source IP can change. For production:

- Use **dedicated node/pod subnets** so CIDRs stay narrow and predictable.
- Ensure all vSwitches eligible to schedule the workload are whitelisted, without exposing the entire VPC unnecessarily.
- Separate namespaces/service accounts and DB roles per service; network access never replaces authentication.
- If using ECI/ACS serverless Pods, check the mode and actual source network in docs before choosing a whitelist.

### 13.3 Function Compute Inside a VPC

Per FC documentation updated **09/2026**, for Function Compute to reach an **RDS internal endpoint**, you must:

1. Select the **same region**, attaching the function to a **VPC and vSwitch** with a route to RDS.
2. Allow the corresponding network/security group to reach the database port.
3. Add the **CIDR of the vSwitch configured for the function** to the RDS IP whitelist per FC docs; never whitelist a transient instance IP assuming it stays fixed.
4. Configure **RDS internal hostname**, port, DB username, secret/password, and TLS.
5. Set **concurrency limits** and database connection strategies to prevent connection storms when functions scale.

If FC intentionally calls an RDS public endpoint, documentation recommends using a **static public egress IP** and whitelisting that IP. This is an exception; whenever possible, use a VPC private connection to minimize public exposure.

### 13.4 DMS, Bastions, and VPN for Administration

**Data Management (DMS)** is a controlled DB management tool well-suited for SQL review, approvals, and auditing. When using DMS/DTS/DAS, RDS may maintain system whitelist groups for those services; check ownership/function before deleting them.

If using a **bastion ECS** in the same VPC:

- Restrict bastion access behind VPN and administrative authentication.
- Whitelist only the **bastion's private IP** on RDS, avoiding entire office ranges unless needed.
- Run DB clients from the bastion with standard/read-only accounts for routine lookups.
- Log audits and time-box privileged access.

If DBAs must work from an office over the Internet, prefer **VPN/Express Connect or DMS** before requesting an RDS public endpoint. If a public endpoint is mandatory, use a static public egress `/32`, TLS verification, scoped DB privileges, change windows, and revoke the public endpoint afterward.

## 14. Layer-by-Layer Connection Troubleshooting

When an app says **“cannot connect to database”**, do not edit the whitelist before identifying which layer failed.

### 14.1 Safe Diagnostic Flow

~~~mermaid
flowchart TD
  START["App fails to connect to RDS"] --> DNS{"Resolves internal hostname?"}
  DNS -->|No| FIXDNS["Check DNS / VPC / private endpoint"]
  DNS -->|Yes| TCP{"TCP port reachable?"}
  TCP -->|No| FIXTCP["Route, SG, whitelist, port, RDS status"]
  TCP -->|Yes| TLS{"TLS handshake & cert verify OK?"}
  TLS -->|No| FIXTLS["RDS SSL, CA, hostname, client mode"]
  TLS -->|Yes| AUTH{"DB authentication succeeds?"}
  AUTH -->|No| FIXAUTH["User/password, host mapping, rotation, DB role"]
  AUTH -->|Yes| PRIV{"SQL query authorized?"}
  PRIV -->|No| FIXPRIV["SHOW GRANTS / PostgreSQL schema privileges"]
  PRIV -->|Yes| APP["Inspect SQL, pool, latency, and app logic"]
~~~

Note: some **whitelist** blocks surface as timeouts, connection resets, or varying driver errors depending on engine/proxy/route. The diagram guides inspection order rather than mapping unique error codes per layer.

### 14.2 Read-Only Tools to Check Endpoints and Ports

~~~bash
# Run from the authorized host/Pod or bastion, NOT a random local machine.
# Replace endpoint with the real internal RDS hostname.

nslookup <RDS_INTERNAL_HOST>

# Linux with netcat:
nc -vz <RDS_INTERNAL_HOST> 3306

# PostgreSQL:
nc -vz <RDS_INTERNAL_HOST> 5432
~~~

On Windows PowerShell:

~~~powershell
# Checks TCP reachability only; does not authenticate to the DB.
Resolve-DnsName <RDS_INTERNAL_HOST>
Test-NetConnection -ComputerName <RDS_INTERNAL_HOST> -Port 3306
~~~

**TCP reachability does not prove SQL login or permissions succeed.** Do not rely on ICMP ping because many managed endpoints/firewalls drop ICMP while TCP works fine. A command run on a laptop over VPN may also have a **different source IP** than a Pod.

### 14.3 DB Self-Verification Commands

For MySQL, once authenticated:

~~~sql
SELECT USER(), CURRENT_USER(), DATABASE();
SHOW GRANTS FOR CURRENT_USER();
SHOW STATUS LIKE 'Ssl_cipher';
SHOW STATUS LIKE 'Ssl_version';
SELECT 1;
~~~

For PostgreSQL:

~~~sql
SELECT current_user, current_database(), inet_client_addr(), inet_server_addr();
SELECT current_setting('ssl') AS server_ssl_setting;
SELECT 1;
~~~

**`server_ssl_setting = on`** only tells you the server supports SSL—**it does not prove the current session is encrypted**. On PostgreSQL, verify session encryption via **`pg_stat_ssl`** per current permissions:

~~~sql
SELECT pid, ssl, version, cipher
FROM pg_stat_ssl
WHERE pid = pg_backend_pid();
~~~

### 14.4 Common Failure Scenarios

| Symptom | Possible Cause | Priority Check |
| --- | --- | --- |
| DNS fails to resolve RDS internal hostname | DNS/VPC config, typo in hostname | RDS Console, VPC DNS, runtime resolver |
| TCP timeout to 3306/5432 | Different VPC/region, route, SG, whitelist | Network topology, client source IP, target port |
| Still fails right after adding whitelist | Propagation delay or wrong source IP added | Wait ~1 minute, verify actual source IP |
| ECS public IP whitelisted yet still blocked | Client uses RDS internal endpoint, source is **private ECS IP** | Switch whitelist to matching private IP |
| ACK Flannel Pod cannot reach RDS | Whitelisted **Pod IP** instead of **node IP** | Verify CNI, node SNAT, client source |
| ACK Terway fails after reschedule | Pod changed private IP/vSwitch | Check new Pod CIDR and vSwitch |
| FC times out after scaling | Missing VPC/vSwitch whitelist or RDS `max_connections` | FC network, CIDR, concurrency, RDS metrics |
| MySQL ERROR 1045 | Wrong DB username/password/host-part | Account, secret, password rotation |
| MySQL ERROR 1044/1142 | Logged in but lacks `CREATE`/`SELECT`/DML | `SHOW GRANTS` on exact account |
| PostgreSQL permission denied for schema | Missing `USAGE` on schema | Schema grants and default privileges |
| PostgreSQL permission denied for relation | Missing `SELECT`/`INSERT` on table | Table owner, grants, and `search_path` |
| SSL handshake error | Wrong CA, hostname mismatch, TLS version | Certificate chain, endpoint, driver |
| TLS required but client configured `prefer` | Client fell back or server rejected | Set `VERIFY_IDENTITY`/`verify-full`, configure trust |
| Fails only in prod when many Pods deploy | Total pools exceed `max_connections` | Hikari pool × replicas, active sessions |
| Connections drop after RDS failover | Driver/pool caches old DNS/IP, TCP reset | DNS TTL, reconnect policy, RDS event history |
| Only DMS or DTS fails after editing whitelist | Deleted service system group | Check `dms`/`dts`/`hdm_security_ips` groups |

**Never fix issues by adding `0.0.0.0/0`, creating an admin DB user for the API, or disabling TLS verification.** Each shortcut turns an availability bug into a major security incident.

## 15. Monitoring, Auditing, and Administrative Permissions

### 15.1 Telemetry to Monitor

| Layer | Source/Metric | Purpose |
| --- | --- | --- |
| Cloud management | ActionTrail, RDS Event History | Who edited whitelists, endpoints, DB accounts, SSL settings |
| SQL audit | DAS SQL Explorer and Audit if supported by edition/region | Trace users, source IPs, anomalous SQL |
| Engine logs | Error logs, slow query logs, connection errors | Password failures, slow SQL, lock contention |
| RDS metrics | CPU, memory, connections, IOPS, network, storage | Capacity and performance |
| ECS/ACK/FC | App logs, connection pools, error rates, latency | Identify client-side or autoscaling faults |
| Security | RAM permissions reviews, credential rotation dates | Prevent excessive privileges and stale credentials |
| Cost | RDS instance/storage/backup, NAT/VPN, audit retention | Spot cost spikes or idle resources |

Per 2026 RDS MySQL docs, **SQL Explorer and Audit** logs SQL text, accounts, and source IPs, but requires **DAS Enterprise Edition** and region support. Never assume audit logs are free or available on every RDS edition; verify pricing and retention.

### 15.2 Sample Whitelist Change Request

~~~yaml
# Illustrative change ticket only, NOT a real API payload.
request_id: CHG-2026-1130-001
environment: production
rds_instance: "<RDS_INSTANCE_ID>"
owner: team-orders
purpose: "Add new orders-api vSwitch"
source_ip_or_cidr:
  - "10.40.3.0/24"
connection: "internal"
db_account: "orders_app"
approval:
  - platform
  - security
verification:
  approved_client: "TCP + TLS + SELECT 1 succeeds"
  denied_client: "Unapproved source still rejected"
rollback: "Remove new CIDR after restoring old route/node pool"
expires_review_date: "2027-02-01"
~~~

Apply a similar template for **database accounts**: creator, SQL privileges, justification, expiry, rotation owner, dependent services, and `REVOKE`/rollback tests. For shared whitelist templates, list every impacted instance.

### 15.3 Administrative Separation of Duties

- **Platform/SRE:** modify only RDS networking/whitelists and instance operations on owned resources.
- **DBA:** manage privileged accounts, databases, migration grants, and backups/restores per process.
- **Developer:** read-only instance status as needed; test SQL with standard accounts within scoped datasets.
- **Security/Auditor:** inspect configurations, logs, and account grants; restrict access to sensitive business data.
- **CI/CD:** migration or secret retrieval rights inside approved change windows; never use an always-on admin account.

When writing RAM policies for RDS OpenAPI, grant only required API actions/resources—never grant full RDS `FullAccess` or `AdministratorAccess` to an app pipeline that only deploys code.

## 16. Security Incidents and Recoverability

### 16.1 Detecting an Overbroad Whitelist or Leaked DB Credential

Suppose an RDS MySQL instance has a public endpoint and its IP whitelist was just changed to `0.0.0.0/0`.

**Phase 1 — Containment & Triage:**

1. Confirm instance ID, region, public endpoint, whitelist groups/templates, and change timestamp.
2. Preserve scoped evidence from **ActionTrail/Event History/SQL audit** per procedure, avoiding pasting passwords/PII into chat.
3. Identify the change actor (RAM role, CI, Console action) and assess whether any credentials/accounts leaked.

**Phase 2 — Block Risk:**

1. **Replace `0.0.0.0/0` with approved CIDRs/IPs**; keep a valid admin path ready so you do not lock yourself out.
2. If Internet access is unneeded, **release the public endpoint** via RDS/edition procedure, watching for SSL configs and restart impact.
3. If credential exposure is suspected, **rotate/reset DB account passwords**, revoke related secrets/STS tokens, and distribute new secrets securely.
4. If an account holds excessive DDL or database-wide grants, execute **`REVOKE`** per plan while verifying the app stays healthy.

**Phase 3 — Analysis and Recovery:**

- Inspect source IPs, users, suspicious statements, data anomalies, or deletions in SQL logs.
- Check RDS backups/binlogs/PITR per edition to pick a recovery point if data was tampered with.
- Evaluate internal/legal incident notification obligations.
- Fix the source IaC/pipeline/RAM permissions or template so the whitelist is not reopened.
- Add automated alerts for public endpoint creation, `0.0.0.0/0` additions, privileged DB account grants, or TLS disabling.

**Rotating passwords does not recover deleted data.** You need backups, binlogs/PITR, restore tests, and matching RPO/RTO. Removing a public endpoint may require turning off public-endpoint SSL settings first, potentially causing a restart; never rush this on production outside a change window.

### 16.2 HA/Failover Does Not Guarantee Unbroken Connections

RDS HA automatically fails over primary/secondary upon failure, but:

- Old TCP connections can drop; the app must reconnect.
- Backend IPs behind the DNS endpoint can change; **never hardcode IPs**.
- Connection pools must purge stale connections and apply backoff.
- TLS certificate/endpoint hostname verification must continue passing post-failover.
- In-flight SQL transactions must have their outcomes checked before retrying to avoid **duplicate writes**.
- Before changing whitelists/VPCs/networks, account for **read-only instances**, database proxies, and dependent endpoints if used.

### 16.3 Cost and Performance

Whitelists and DB accounts are primarily **security controls**, not direct levers to cut RDS rent. Still, network and ops choices have side effects:

| Decision | Impact |
| --- | --- |
| Use internal endpoint in same region | Usually lower latency and minimizes public exposure |
| Cross-region via CEN/VPN/Express Connect | Incurs network/service charges and added latency; measure first |
| Open public endpoint | Widens attack surface; auxiliary network charges vary by service/path |
| Enable SQL Explorer/Audit | Can incur DAS Enterprise/log retention fees |
| Enable TLS | Minor CPU/latency overhead depending on workload; prioritize data protection per policy |
| Oversized Hikari pool | Consumes DB sessions/memory, risks `Too many connections` |
| Offload read-only/reporting workloads | Improves isolation, though read replicas/proxies bill separately |
| Maintain bastion/VPN | Extra cost in exchange for stronger remote-access governance |

**Do not use “RDS public inbound traffic isn't billed separately” as an excuse to open a public endpoint.** Check real costs per region, edition, network topology, and intermediate services. Security and compliance are baseline constraints, not optional add-ons when cheap.

## 17. Lab Exercise: orders-api Connecting to RDS Over Private Network

**Objective:** deploy a test app on ECS or ACK in Singapore connecting to RDS MySQL via its **internal endpoint**, permitting only designated sources, using a **standard account** with DML rights, and proving an unlisted client is rejected.

### 17.1 Hypothetical Diagram and Configuration

| Resource | Illustrative Value | Role |
| --- | --- | --- |
| Region | ap-southeast-1 | All lab resources in same region |
| VPC | vpc-orders-lab, 10.40.0.0/16 | Network isolation |
| vSwitch A | 10.40.1.0/24 | ECS orders-api A, private IP 10.40.1.10 |
| vSwitch B | 10.40.2.0/24 | ECS orders-api B, private IP 10.40.2.10 |
| RDS | rds-orders-lab | MySQL 8.x, HA if lab budget permits |
| RDS endpoint | Console-provided private hostname | Do not set fixed RDS IP |
| RDS port | 3306 | Verify actual setting |
| DB | orders | Demo database |
| Accounts | orders_app, orders_reporting_ro | Separate write and read |
| Whitelist group | orders-app-vpc | Holds approved private ECS IPs |
| Unauthorized client | ECS in another VPC or ECS 10.40.9.30 | Negative lab test |
| TLS connection | VERIFY_IDENTITY | Uses downloaded CA chain |

**Cost:** provisioning real ECS/RDS/VPN/ALB/CloudMonitor resources incurs fees even with zero requests. Check pricing, lab time limits, and cleanup steps. Never use real order data.

### 17.2 Part A — Network Preflight

1. Inspect **VPC ID, region, vSwitch** of ECS and RDS; confirm both share a supported network.
2. Check the RDS **internal hostname and port** under **Database Connection**.
3. Verify the ECS security group allows outbound TCP 3306; do not pointlessly open inbound TCP 3306 on ECS.
4. Note the initial whitelist **`127.0.0.1`** and verify no public endpoint is allocated.
5. Run **`nslookup` on the RDS hostname** from ECS and compare with your local machine to observe network context differences.
6. Run **`nc -vz <RDS_INTERNAL_HOST> 3306`** from ECS before editing the whitelist; record the actual failure/behavior.

**Note:** when the default RDS whitelist blocks traffic, TCP test behavior may vary depending on how the network drops packets. Never rely solely on ping.

### 17.3 Part B — Configure Tight Whitelist

1. Open **Whitelist and SecGroup**, verifying exact RDS instance ID and whitelist mode.
2. Create group **`orders-app-vpc`**, adding **`10.40.1.10/32`** and **`10.40.2.10/32`**.
3. Do not enter **`0.0.0.0/0`**; wait roughly one minute for propagation.
4. From ECS `orders-api` A, test DNS + TCP, then DB login after creating accounts.
5. From a lab ECS **outside the allowed range** and outside any RDS-authorized SG, attempt the same connection and confirm network admission fails.
6. If using RDS SG association, inspect **both the whitelist and SG list**—no overly broad entries may remain.

### 17.4 Part C — Create Standard DB Accounts

1. Using the privileged DB account in RDS Console, create **`orders_app`** and **`orders_reporting_ro`** as standard accounts.
2. Create lab DB **`orders`**; prepare table `purchase_orders` with dummy data.
3. Grant `orders_app` **`SELECT, INSERT, UPDATE, DELETE`** on required tables.
4. Grant `orders_reporting_ro` **`SELECT`** only, without `INSERT`/`UPDATE`/`DELETE`.
5. Run **`SHOW GRANTS`** to document privileges. Use the privileged account only for admin steps, never in the API.
6. Store passwords in an approved secret store; never put real passwords in lab notes or CI logs.

Sample test table:

~~~sql
-- Only for the orders database in lab,
-- run by a migration role or admin with DDL rights.
CREATE TABLE purchase_orders (
  id BIGINT PRIMARY KEY,
  customer_ref VARCHAR(50) NOT NULL,
  status VARCHAR(20) NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO purchase_orders (id, customer_ref, status)
VALUES (1001, 'demo-user-01', 'NEW');
~~~

**Do not create this database/table in production**; `CREATE`/`INSERT` require an appropriately privileged role. In real systems, schema migrations must be versioned, rollback-ready, and backed up.

### 17.5 Part D — Test the Three Defense Layers

| Test | Caller | Action | Expected |
| --- | --- | --- | --- |
| N1 | Whitelisted ECS A | TCP to internal hostname | Network admission allowed |
| N2 | Non-whitelisted ECS | TCP to internal hostname | Blocked by network policy |
| N3 | ECS A | MySQL login with wrong password | Authentication denied |
| P1 | ECS A with `orders_app` | `SELECT purchase_orders` | Succeeds |
| P2 | ECS A with `orders_app` | `INSERT purchase_orders` | Succeeds |
| P3 | ECS A with `orders_app` | `DROP TABLE purchase_orders` | Denied |
| P4 | ECS A with `reporting_ro` | `SELECT purchase_orders` | Succeeds |
| P5 | ECS A with `reporting_ro` | `UPDATE purchase_orders` | Denied |
| T1 | ECS A with `orders_app` | Connect TLS `VERIFY_IDENTITY` | Handshake + certificate OK |
| T2 | ECS A with wrong CA/hostname | Connect TLS `VERIFY_IDENTITY` | Fails, no plaintext fallback |
| O1 | Authorized cloud admin | View whitelist change history | Change recorded in audit |

For `UPDATE`/`DROP` tests verifying denial, use a **lab DB with zero real data**. Never fire destructive SQL at production hoping permissions will block it.

### 17.6 Part E — Test ACK and FC Paths

**ACK Flannel:** on a test Pod in the same VPC, record both Node IP and Pod IP, then compare with the source IP observed in PostgreSQL/MySQL logs when authorized. Base the whitelist on **node IPs** if Flannel uses standard node SNAT.

**ACK Terway:** use Pod IPs or the Pod vSwitch CIDR, verifying across Pod reschedules; never whitelist Node IPs out of habit when the server sees Pod IPs.

**FC VPC:** attach the function to the target VPC/vSwitch, whitelist the vSwitch CIDR per FC docs, run a `SELECT 1` with short-lived credentials, and note concurrency/pool connections. Do not trigger hundreds of test invocations at once against a small RDS.

### 17.7 Part F — Cleanup and Handover Evidence

- Save the **VPC diagram**, endpoint type, whitelisted source IPs, group owner, and DB account/grant matrix.
- Capture **PASS/FAIL** status of network/TLS/auth/SQL tests without storing passwords.
- Record request IDs, change IDs, timestamps, and RDS event history/audits if available.
- Delete/revoke unused lab resources and credentials once approved; retain backups if recovery is needed.
- Verify **RDS/ECS/storage/DAS/VPN/logging billing** stops accruing after finishing.

## 18. Case Scenarios and Suggested Answers

### A. ECS Works, ACK Times Out

RDS MySQL in VPC `orders` whitelists only **`10.40.1.10/32`** for the ECS app. The team moves the API to ACK with a **Terway Pod** assigned IP **`10.40.5.23`**. The Pod resolves RDS internal DNS but TCP connection to port 3306 fails.

1. Why can ECS connect while the Pod cannot?
2. Which IP or CIDR should be added so new Pods can scale/reschedule?
3. Why isn't adding the ECS worker node's private IP enough?
4. What else should be checked besides the whitelist?

**Hint:** Terway normally uses **Pod private IPs**, so `10.40.5.23` is outside ECS whitelist `10.40.1.10`. Whitelist the narrowest dedicated Pod CIDR/vSwitch, and verify CNI, routes, SGs, RBAC/secrets, TLS, and SQL grants.

### B. Function Compute Hits 1040 Too Many Connections

An FC worker processing OSS events reaches **peak 150 concurrent function instances**. Each instance opens a **connection pool of max 8**. A small RDS instance has tight connection limits and also serves a 24/7 API.

1. Calculate the upper bound of connections FC could open.
2. Why won't widening the whitelist fix this error?
3. Propose concurrency limits, connection reuse/pooling/proxy, queues, and metrics.
4. Suggest how to protect data when events are retried.

**Hint:** 150 × 8 = **1,200 potential connections** before counting the API and admin sessions. Size RDS/pools, throttle concurrency, and enforce idempotency; whitelists only filter sources.

### C. Reporting Account Accidentally Deletes Data

Initially, the team used a single **privileged MySQL account** for API, reporting, and database migrations. A reporting query suffered SQL injection and executed `DELETE` on `orders`.

1. At which layers did root causes occur?
2. Design three replacement DB accounts and a grant matrix.
3. Should reporting `SELECT` be granted at database level or table level?
4. Does an ECS RAM role automatically restrict SQL `DELETE` on a privileged DB account?
5. Outline the audit, recovery, and rotation plan.

**Hint:** separate **`orders_reporting_ro`**, **`orders_app`**, and **`orders_migrator`**; use prepared statements, RBAC/secret stores, and backup/PITR. RAM instance-management rights differ from SQL `GRANT`s.

### D. PostgreSQL Login Succeeds, Table Read Fails

Account **`orders_report_ro`** logs into database `orders`, yet **`SELECT * FROM app.purchase_orders`** returns **`permission denied for schema app`**.

1. What privileges are needed on database, schema, and table?
2. Why isn't `GRANT CONNECT` enough?
3. If Flyway creates a new table later, why might reporting still fail to read it?
4. Which role must `ALTER DEFAULT PRIVILEGES` reference?

**Hint:** `CONNECT` on database, `USAGE` on schema, `SELECT` on tables; default privileges must target the **owner/migrator role that actually creates new tables**.

### E. Public Endpoint and Whitelist Modification

An RDS MySQL instance had a public endpoint opened by DBAs for maintenance; the whitelist accidentally held **`0.0.0.0/0`**. Afterward, the operator only rotated the DBA password without revoking the endpoint.

1. Is data automatically exposed just by an open whitelist? At which steps does risk rise?
2. Why doesn't rotating the password substitute for narrowing network access?
3. Outline a containment plan with rollback and audit checks.
4. If disabling SSL on the public endpoint triggers a restart, how should the change be organized?

**Hint:** an open whitelist does not bypass SQL auth, yet widens the attack surface for credential stuffing and misconfigurations; narrow the whitelist, remove the public endpoint when unneeded, and verify TLS and audits.

### F. Failover Changes Backend IP

An app connects to RDS by numeric IP instead of DNS endpoint. After an RDS HA switchover, all new DB sessions fail.

1. Why is the internal DNS endpoint better than an IP?
2. Which connection pool/retry/DNS TTL factors must be inspected?
3. Can retrying an order-creation transaction cause duplicate side effects?
4. Should you open the whitelist to the entire Internet during failover?

**Hint:** never open the whitelist. Use the official RDS hostname, tune reconnect/backoff, and enforce transaction idempotency keys.

## 19. Production Checklist

- [ ] RDS uses **VPC** with an **internal endpoint**; public endpoint is disabled unless explicitly approved.
- [ ] Verified **region/VPC/vSwitch/routes/DNS** between ECS/ACK/FC and RDS.
- [ ] Whitelist contains only **approved real source IPs/CIDRs**; no **`0.0.0.0/0`**.
- [ ] Identified exact **ECS private IP**, **ACK Flannel node IP**, **ACK Terway Pod IP**, or **FC vSwitch CIDR** per actual mode.
- [ ] If RDS SG association is used, reviewed all ECS members and **IP whitelists together**.
- [ ] Add-first/verify/remove-old workflow in place for vSwitch, node pool, or VPC migrations.
- [ ] Default/system whitelist groups documented; never delete `dms`/`dts`/`hdm_security_ips` arbitrarily.
- [ ] Privileged database account reserved for admin; apps use **dedicated standard accounts**.
- [ ] Apps have exact SQL grants; reporting is read-only; schema migrations use a separate account.
- [ ] On PostgreSQL, verified **`CONNECT` + `SCHEMA USAGE` + `TABLE/SEQUENCE` grants + `DEFAULT PRIVILEGES`**.
- [ ] No passwords/secrets in Git, Docker images, CI logs, or command history.
- [ ] **Credential rotation/offboarding** and safe pool reload/restart workflows exist.
- [ ] TLS enabled and clients verify **CA/hostname**, never relying on `prefer` when encryption is mandatory.
- [ ] Certificate renewal plan and change windows scheduled for SSL actions causing restarts/switchovers.
- [ ] App uses internal DNS hostname, handles failover reconnects, and performs idempotent retries.
- [ ] Calculated **total DB connections = replicas × `maxPoolSize`** plus other clients.
- [ ] RDS event history, CloudMonitor, and SQL audit active per edition/region as needed.
- [ ] Incident runbooks ready for **`0.0.0.0/0` whitelist, public endpoint, credential leak, SQL misuse**.
- [ ] Backups/PITR and restores tested against **RPO/RTO**; HA is never treated as backup.
- [ ] Costs for RDS, read replicas/proxies, auxiliary networking, DAS auditing, SLS, and bastion/VPN budgeted.

## 20. Official Documentation

The following Alibaba Cloud links were verified as of **11/2026**. Before real implementation, re-check **engine, instance class, edition, region, API version, and limits**:

- [ApsaraDB RDS for MySQL — Configure IP address whitelist](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-an-ip-address-whitelist-for-an-apsaradb-rds-for-mysql-instance) — default whitelist, ECS/ACK source IPs, groups, and setup.
- [RDS MySQL — Common whitelist issues](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/whitelist-common-cases-and-issues) — 127.0.0.1, 0.0.0.0/0, propagation delay, and enhanced mode.
- [RDS PostgreSQL — Configure IP address whitelist](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/configure-an-ip-address-whitelist-for-an-apsaradb-rds-for-postgresql-instance-1) — default whitelist, limits, and source IPs.
- [RDS MySQL — Configure ECS Security Groups](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/set-security-group) — security-group authorization and relation to whitelists.
- [RDS MySQL — Whitelist templates](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/whitelist-template) — templates, propagation, and blast radius.
- [RDS MySQL — Request or release a public endpoint](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/apply-for-or-release-a-public-endpoint-for-an-apsaradb-rds-for-mysql-instance) — internal vs public, hostnames, and TLS caveats.
- [RDS MySQL — Connect to an RDS instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/how-do-i-connect-to-an-apsaradb-rds-instance) — network types and private/public access.
- [ECS — Connect over internal network](https://www.alibabacloud.com/help/en/ecs/user-guide/internal-network) — intra-region ECS/RDS and VPC connectivity.
- [Function Compute — Access RDS via VPC](https://www.alibabacloud.com/help/en/functioncompute/how-does-function-compute-access-rds-1) — FC VPC connection and DB accounts.
- [Function Compute — Add database whitelist for FC](https://www.alibabacloud.com/help/en/functioncompute/how-to-configure-an-ip-address-whitelist-when-i-access-a-database) — vSwitch CIDR and static public egress IP.
- [RDS MySQL — Create database accounts](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/create-an-account-on-an-apsaradb-rds-for-mysql-instance) — privileged/standard accounts.
- [RDS MySQL — Account permissions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/account-permissions) — grants by account type.
- [RDS PostgreSQL — Create accounts and databases](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/create-a-database-and-an-account-on-an-apsaradb-rds-for-postgresql-instance) — privileged/standard accounts.
- [RDS PostgreSQL — Account permissions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/account-permissions-1) — permission scope and limits of managed roles.
- [RDS MySQL — Enable SSL encryption](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-a-cloud-certificate-to-enable-ssl-encryption) — certificates, force SSL, engine requirements, and restarts.
- [RDS PostgreSQL — Enable SSL encryption](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/configure-ssl-encryption-for-an-apsaradb-rds-for-postgresql-instance) — TLS and CA verification.
- [RDS PostgreSQL — Enforce client SSL](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/forcefully-enable-ssl-connections-on-the-client) — ACL/`pg_hba` configuration per feature.
- [RDS MySQL — Best practices for data security](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/best-practices-for-data-security) — auditing, network isolation, encryption, and backups.
- [RDS MySQL — SQL Explorer and Audit](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-sql-explorer-and-audit-feature-on-an-apsaradb-rds-for-mysql-instance) — DAS Enterprise audit per edition/region.
- [PostgreSQL — GRANT](https://www.postgresql.org/docs/current/sql-grant.html) and [ALTER DEFAULT PRIVILEGES](https://www.postgresql.org/docs/current/sql-alterdefaultprivileges.html) — SQL semantics of schemas/tables and permissions for newly created objects.
