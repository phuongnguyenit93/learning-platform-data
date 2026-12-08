# Data Management Service and Managing Data Operation Permissions

An engineer is assigned to inspect 20 failed orders on **ApsaraDB RDS for MySQL**. To investigate, they need **read access to a few columns** in `orders`, without needing `UPDATE` privileges, without downloading full customer tables onto a laptop, and certainly without database root. If a team simply shares one DB account and password, the organization cannot answer: *Who read the data? Who exported a file? Who approved the `UPDATE`? Do grants expire automatically? Which columns hold sensitive data that must be masked?*

**Alibaba Cloud Data Management (DMS)** is a centralized database management service enabling users to connect, query, modify schemas/data, export data, and audit operations under controlled workflows. Inside a single DMS tenant, administrators can **grant permissions by instance, database, table, row, or sensitive column**, assign **data owners**, separate **Query / Change / Export**, enforce **ticket and approval flows**, apply **security rules** to block dangerous SQL, and inspect **operation logs**. However, exact control boundaries depend on **DMS control mode**, **Security Hosting**, **database engine**, and enabled features.

This lesson belongs to the **Data Governance and Migration** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The module teaches building and operating Alibaba Cloud systems from accounts, RAM, VPC, ECS, OSS, and databases through containers, serverless, and event integration—with strong security, scalability, monitoring, and cost control. Scenarios center on a **Spring Boot order system on ECS/SAE/ACK backed by RDS/PolarDB**, involving developers, DBAs, Data Owners, Security, SREs, and auditors.

> **Reference baseline:** official DMS 5.0 documentation verified through **2026-11-29**. Compact/Normal UIs, feature names, quotas, editions, and pricing vary by tenant, region, and product release. Account names, database names, SQL, and ticket IDs here are **illustrative**. Never enable Security Hosting, switch control modes, grant/revoke permissions, alter security rules, run write/delete SQL, export sensitive data, or edit production merely to practice; those actions require admin privileges and change approvals.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain what DMS is and how it differs from **RAM**, **native database privileges**, **VPC/whitelists**, **DTS**, and **DBS**.
2. Distinguish the three **control modes**: Flexible Management, Stable Change, and Security Collaboration.
3. Understand **Security Hosting** as a distinct capability enabling password-free access and granular permissions—never equating it by default with Security Collaboration.
4. Describe the roles **DMS Administrator, Security Administrator, DBA, Regular User, and resource owner**, and delegate scoped authority cleanly.
5. Describe scopes from instance → database → table → row → sensitive column while separating **Query / Change / Export** and metadata visibility.
6. Design an access request ticket capturing **justification, scope, duration, approver, least privilege, and expiration**.
7. Explain the flow of **SQLConsole, security rules, SQL review, precheck, approval, data change tickets, execution, rollback, and audit**.
8. Apply **classification, masking, export controls, watermarks, operation audits, SQL audits**, and retention per mode.
9. Spot risks like **RAM permission fallback, shared DB credentials, bypassing DMS via direct connections**, and direct SQL result-set exports.
10. Build a permission matrix across dev/test/prod, on-call, auditors, and external vendors.
11. Monitor **expiring grants, overdue tickets, export volumes, high-risk SQL, and DMS control-mode costs**.
12. Complete two tabletop / read-only Console labs without mutating production.

## 2. Where Does DMS Sit in the Data Architecture?

~~~mermaid
flowchart TB
  U["Developer / DBA / Auditor / SRE"] --> ID["Alibaba Cloud account / RAM / SSO"]
  ID --> DMS["Data Management (DMS 5.0)"]
  DMS --> POLICY["DMS roles, permissions, hosting, security rules"]
  POLICY --> TICKET["Access request / SQL review / data change / export ticket"]
  POLICY --> CONSOLE["SQLConsole / secure managed access"]
  TICKET --> APPROVE["Owner / DBA / Security approval"]
  APPROVE --> EXEC["Authorized execution"]
  CONSOLE --> DB["RDS MySQL/PostgreSQL / PolarDB / MongoDB ..."]
  EXEC --> DB
  DB --> AUD["DMS operation audit / logs / data tracking"]
  DMS --> AUD
  APP["ECS / SAE / ACK / FC application"] -->|"Native driver & app identity"| DB
  AUD --> COMPL["Audit evidence, monitoring, incident response"]
~~~

**Critical boundary:** Spring Boot JDBC connections to RDS **do not necessarily traverse DMS**. DMS policies apply to paths routed through DMS or its secure proxy; a user can still connect to the **direct DB endpoint** using valid DB credentials if networking and DB grants allow it. Enforcing holistic governance requires managing **RAM, DMS, native DB GRANTs, VPC/security groups, TLS, secrets, and DB auditing** together.

### 2.1. Distinguishing DMS, DTS, DBS, DAS, and RAM

| Component | Function | Common Misconception |
|---|---|---|
| **DMS (Data Management)** | Database access, permissions, SQLConsole, changes, tickets, audit, sensitive data | Not a database engine or default replication tool |
| **DTS (Data Transmission Service)** | Full/incremental migration, sync/subscription per product | Does not replace DMS request/approval/audit workflows |
| **DBS / RDS Backup** | Backup, restore, disaster recovery per engine | DMS rollback tickets do not replace backup/PITR |
| **DAS** | Database diagnostics, slow SQL, performance/autonomy | Does not grant DMS Change permissions |
| **RAM** | Cloud identities, roles, API permissions, SSO integration | RAM policies do not automatically grant native SQL `GRANT`s |
| **RDS/PolarDB** | Engine, SQL transactions, native grants, durability | DMS Query/Export grants do not replace DB-level controls |
| **VPC/SG/whitelist** | Network reachability | Permitting TCP does not imply data authorization |
| **ActionTrail** | Cloud control-plane API history for supported events | Does not log individual SQL `SELECT`s inside DBs by default |
| **SLS/CloudMonitor** | Logs/metrics/alerts per integration | Does not capture DMS permission audits unless configured |

### 2.2. Governance Roles Mapped to Accountability

- **Platform team:** provisions RDS/PolarDB, VPCs, KMS, backups, and IAM boundaries.
- **DMS administrator:** registers instances, manages DMS tenants/users/roles, coordinates rule sets and control modes.
- **DBA:** oversees engine health, grants, schema/data changes, backups/restores, and technical approval nodes.
- **Data Owner:** decides who can read/write/export a business database or table.
- **Security Officer:** governs PII classification, masking, risk policies, audits, and exception controls.
- **Developer:** requests scoped `Query` access and opens change tickets when authorized.
- **Auditor:** inspects evidence; holds no default reason to possess `Change` or `Export` rights.

Sound governance ties every privileged action to **an identified individual, exact resource, business justification, expiration, and approver**.

## 3. Five Layers a SQL Operation Must Clear

~~~mermaid
flowchart TD
  A["User wants to query/change/export"] --> B{"Cloud login / RAM / SSO allowed?"}
  B -->|"No"| DENY["Deny + audit"]
  B -->|"Yes"| C{"Valid DMS user role + resource permission?"}
  C -->|"No"| REQ["Request/grant ticket"]
  C -->|"Yes"| D{"Security rules / approval / sensitive policy OK?"}
  D -->|"No"| BLOCK["Block or route through approval"]
  D -->|"Yes"| E{"Network + native DB privileges sufficient?"}
  E -->|"No"| ERR["Connection/permission denied"]
  E -->|"Yes"| F["Execute via controlled access path"]
  F --> AUD["Collect DMS + database evidence"]
~~~

This is a **defense-in-depth mental model**, not the sole internal evaluation order across all DMS versions. September 2026 DMS permission docs note DMS may **check fine-grained permissions first and fall back to RAM permissions** depending on settings; understand **RAM permission verification fallback** rather than assuming absolute deny-by-default.

### 3.1. Layer-Separation Example

A developer holds a RAM policy to log into DMS, yet:

- Not added as a user in the DMS tenant → zero DMS resource permissions.
- Holds DMS `Query` on `orders` → can query in SQLConsole per policy.
- Lacks `Change` → cannot run direct `UPDATE`s.
- Holds `Change` yet security rules require a ticket → must pass precheck/approval.
- `customer_phone` is classified sensitive → needs explicit column permission matching masking policy.
- Missing VPC whitelist or backend DB grant → still hits connection/permission denied.
- Using an overly broad direct DB account outside DMS → **bypasses DMS completely**; must close via network/credential controls.

**Denial at one layer never proves other layers are secure.** Audit each layer independently.

## 4. Three DMS Control Modes

DMS **Control modes (2026-03-28)** defines three instance modes:

| Control Mode | Use Case | Key Governance Features | Billing Overview |
|---|---|---|---|
| **Flexible Management** | Individual / simple dev | Basic SQLConsole, basic data/schema management, feature caps | Free control mode |
| **Stable Change** | Teams needing stable changes | Lock-free operations, SQL review, expanded audit/ops features | Billed per SKU/duration |
| **Security Collaboration** | Multi-team, production/compliance | Fine-grained controls, metadata access, customizable security rules/approvals, DevOps flows | Billed per SKU/duration |

**Feature matrices matter more than picking the “highest tier”:** capabilities like **row-level metadata access control, custom approval templates, and custom security rules** require Security Collaboration, whereas **Security Hosting** can be enabled in other modes to unlock conditional fine-grained permissions. Never conflate the two concepts.

### 4.1. Capability Diagram

~~~mermaid
flowchart LR
  F["Flexible Management"] --> S["Stable Change"]
  S --> C["Security Collaboration"]
  F --> FEAT["Basic SQL/data management"]
  S --> SAFE["Stable SQL changes/SQL review"]
  C --> SEC["Custom rules + approvals + metadata/row controls"]
  H["Security Hosting (separate feature)"] --> PW["Password-free logon + resource permissions"]
  PW -. "Does not auto-enable" .-> SEC
~~~

### 4.2. Why Not Upgrade Modes Impulsively?

Switching to Stable Change or Security Collaboration incurs charges and changes runtime behavior. Before upgrading control modes:

1. Verify admin authority, budgets, and instance quotas.
2. Check the feature matrix for both current and target modes.
3. Test in non-production if connection or security-rule behavior shifts.
4. Assign security rule / ticket owners so approvals don't bottleneck.
5. Verify audit retention and compliance requirements.
6. Monitor DMS Order Management / Billing post-change.

## 5. How Security Hosting Differs from Security Collaboration

### 5.1. Security Hosting

Per **Security Hosting FAQ (2026-07-24)**, this feature enables DMS to centrally manage access and provide **password-free database logon** for authorized DMS users, avoiding sharing raw DB usernames/passwords. With **Hosting disabled**, instance permission requests generally stay at **Instance-Login** level; when **enabled**, DMS can manage instance/database/table/row/sensitive-column grants conditionally.

**Security Hosting does not eliminate technical DB credentials on the DMS backend.** DMS still stores/uses an administrative DB credential configured during registration/hosting. “Password-free” describes the **end-user experience inside DMS**, not disabling SQL authentication on the database engine.

### 5.2. Security Collaboration

This is a **control mode** providing:

- Custom **security rules** (DSL/checkpoints).
- Custom approval workflows.
- Schema design and standardized changes.
- Rule-driven SQL review with risk thresholds.
- Metadata access control and row-level governance per feature matrix.
- Longer operation audit retention per comparison docs.

### 5.3. Key Differences

| Capability | Security Hosting (without Collaboration) | Security Collaboration |
|---|---|---|
| Password-free logon | Yes | Yes |
| Resource-level permissions | Yes where hosting & product support | Yes |
| Table schema design workflow | Not granted by Hosting alone | Yes per feature |
| Custom security rules/DSL | Not from Hosting alone | Yes |
| Custom approval process | Not from Hosting alone | Yes |
| Metadata access control | Depends on control mode | Yes per matrix |
| Sensitive column control | Requires separate **Sensitive Data Protection** | Requires matching feature/entitlement |
| SQL review | Advisory depending on mode | Can enforce rule-based mandatory fixes |
| Audit retention | Depends on control mode | 2026 matrix notes up to 3 years for operation logs |

**Never claim “enabling Hosting gives 3-year audits or custom approvals.”** For long-term compliance, verify the exact control mode, entitlements, and retention table.

## 6. DMS Tenants, System Roles, and Resource Roles

DMS organizes users inside a **tenant**; AliCloud/RAM/SSO accounts supply **entry identities**, while DMS users/roles govern permissions inside DMS. **Manage Users (2026-08-07)** specifies keeping at least **one active administrator** in the tenant—never revoke the last admin.

### 6.1. System Roles

| System Role | Typical Duties |
|---|---|
| **Administrator** | Manages DMS tenant, users/roles, instance registration, and global settings |
| **DBA** | Manages instances/DBs and handles technical approvals and ownership-scoped grants |
| **Security Administrator** | Manages sensitive data policies and audit/security controls conditionally |
| **Regular User** | Requests permissions, uses SQLConsole, and submits tickets within approved grants |
| **Schema Read-only** | Views metadata within supported scope; lacks `Query`/`Change`/`Export` on data |

**Never treat RAM `AdministratorAccess` as a DMS least-privilege model.** DMS user docs note an auto-initialization behavior awarding Admin on early logins for RAM users holding `AdministratorAccess`; always **audit admin role assignments** and never grant cloud-wide admin solely for DB access.

### 6.2. Resource Roles

| Resource Role | Scope | Notable Authority |
|---|---|---|
| **Instance DBA** | Instance | Manages DB/table grants, views data except restricted sensitive columns, joins approvals |
| **Instance Owner** | Single instance | Manages instance permissions within ownership scope |
| **Database Owner** | Single database | Grants/revokes on that database and its tables; joins owner approvals |
| **Table Owner** | Single table | Grants/revokes table permissions and manages table ownership conditionally |

**DBA, instance owner, database owner, and table owner** are DMS-defined resource roles. Per 03/2026 docs, **an instance has one DBA** and **a table can have up to three owners** in that resource model. Never make “every developer a DBA” merely to skip permission tickets.

### 6.3. Ownership Does Not Unlock All PII

An owner may query owned tables, yet **access-controlled sensitive columns/rows** still enforce dedicated policies/permissions. Separate duties across roles:

- **Resource owner:** validates business purpose and who needs table access.
- **Security owner:** approves cleartext PII access by classification.
- **DBA:** evaluates SQL/lock/schema/durability risks.
- **Auditor:** inspects evidence without altering data.

That is **separation of duties**, rather than one role holding unchecked control over all data.

## 7. Permission Scope: Instance → Database → Table → Row/Column

### 7.1. Resource Scope Hierarchy

~~~mermaid
flowchart TB
  I["DMS Instance: rds-orders-prod"] --> D1["Database: orders"]
  I --> D2["Database: catalog"]
  D1 --> T1["Table: orders"]
  D1 --> T2["Table: payments"]
  T1 --> ROW["Row permissions: tenant/customer subset"]
  T1 --> COL["Sensitive column: phone/email"]
  I --> PERF["Instance performance permissions"]
  T2 --> OBJ["Programmable objects / routines"]
~~~

DMS **Permissions (2026-09-02)** lists:

| Resource Category | Scope and Example |
|---|---|
| **Instance Login** | Instance login when Security Hosting is disabled |
| **Instance Performance** | View instance performance metrics |
| **Instance Data** | Query/Export/Change across instance excluding restricted sensitive rows/columns |
| **Database Data** | Operations scoped to database `orders` |
| **Table Data** | Scoped strictly to `orders.order_items` instead of all tables |
| **Row Permission** | Restricts rows per condition and supported feature; requires parent permissions |
| **Sensitive Column** | Controls Query/Export/Change on columns like `customer_phone` |
| **Programmable Objects** | Access stored routines/functions/procedures per engine |
| **Resource Owner** | Can grant/revoke permissions to others within owned scope |
| **Metadata Visibility** | Unauthorized users cannot even see protected resources when access control is active |

**Row/column permissions work only when supported by the feature, DB engine, and hosting/mode.** Never grant table-level permissions on an instance with Security Hosting disabled and assume comprehensive row filtering applies.

### 7.2. Sample Resource Matrix

| User | Resource | Query | Change | Export | Duration |
|---|---|---|---|---|---|
| `order-qa` | Test `orders.order_items` | Yes | No | No | 14 days |
| `order-dev` | Prod `orders.order_status` | Yes | No | No | 2 hours (incident) |
| `order-deploy` | Prod schema migration | No casual Query | Ticket + approval | No | Change window only |
| `finance-analyst` | Prod masked billing view | Yes (masked) | No | Ticket + approval | 30 days |
| `security-auditor` | Operation audits | Log scope | No | Per audit policy | 7 days |
| `platform-admin` | DMS tenant config | No PII `SELECT` needed | Admin config per change | Not by default | Minimal standing access |

**Least privilege:** grant the exact table/column, exact verb, exact duration, and exact context. Never grant instance-wide `Query` when investigating 20 order IDs in one small table.

## 8. Query, Change, and Export: Three Very Different Permissions

### 8.1. Query

**Query permission** allows running SQL queries inside **SQLConsole** on authorized resources. It does not grant `UPDATE` rights or full database exports. However, queries can still return PII if sensitive features are disabled or columns remain unclassified, and **result-set exports** carry a major caveat.

### 8.2. Change

**Change permission** allows running mutating statements in SQLConsole subject to **active rules**, as well as submitting data change / schema synchronization tickets. **Holding `Change` never bypasses approval**: security rules can still block `DELETE` or require prechecks/tickets for DML/DDL.

### 8.3. Export

**Export permission** governs submitting **data export tickets**. Per 09/2026 Permissions docs, **Export permission is not required to export a SQL result set directly from SQLConsole**—a critical exception to understand and control separately.

**Security implication:** denying Export while allowing Query **does not block all data exfiltration**. Under Security Collaboration, configure **SQLConsole security rules controlling result-set export**, enforce row caps, sensitive masking, auditing, and network/DLP controls; always test with a non-admin account.

| Purpose | Primary Permission | Additional Guardrail |
|---|---|---|
| `SELECT id,status FROM orders` | Query | Column/row permissions, result limits |
| Fix broken order via `UPDATE` | Change | Ticket + SQL review + backup + DBA approval |
| Export CSV for audit | Export ticket workflow | Masking, watermark, file retention, data owner approval |
| Download 3,000-row SQLConsole result set | Query + SQLConsole policy | Never rely solely on Export permission |
| View RDS CPU/locks | Instance Performance | Do not grant data `Query` |
| List table/schema names | Metadata visibility | Must not imply row `SELECT` |

### 8.4. Table Query + Sensitive Column Restriction

Someone holding `Query` on `orders` yet **lacking plaintext permission on `customer_phone`** must see masked/denied values per Sensitive Data Protection; table `Query` must never expose cleartext sensitive columns. **Masking policies** can differ between SQLConsole and direct JDBC, so verify every access path.

## 9. Metadata Access Control: Hiding Resource Existence

Users lacking access to `executive_payroll` often **should not even see the table name**, let alone query rows. DMS Metadata Access Control restricts:

- **Instance access control:** unauthorized users cannot discover or request the instance.
- **Database access control:** only authorized users browse the DB; unauthorized users cannot request access to controlled DBs.
- **User access control:** restricted users see only explicitly granted resources and cannot request additional ones.

2026 Permissions docs note this requires **Security Collaboration** and proper access-control configuration—essential in multi-team tenants mixing HR/finance with production.

**Never confuse “hidden table names” with data encryption.** If direct DB credentials or open network paths persist, DMS metadata hiding never replaces native DB grants or network security.

### 9.1. Risk of RAM Permission Verification

DMS evaluates **fine-grained DMS permissions first, then RAM user permissions** depending on settings. Broad RAM policies on users can therefore produce unexpected access beyond the intended DMS matrix.

To enforce strict DMS governance, 09/2026 docs describe **disabling RAM permission verification in DMS** and enabling **metadata access control** on Security Collaboration instances. This is a **tenant-level security configuration change**, not a developer toggle—obtain Security/DBA approval, assess impact on existing users/automation, and run negative tests before rollout.

## 10. Registering an RDS Instance in DMS

DMS must know the instance, engine, endpoint, and credentials before managing it. **Register a cloud database instance (2026-08-27)** requires:

- Supported engine/type.
- Registering user holds DMS system role **Administrator or DBA**.
- **Never use a public endpoint when registering an Alibaba Cloud database instance** per cloud-source guidance.
- Use a **dedicated database account for DMS**, never reusing app or personal accounts.
- Grant the DMS backend DB account only privileges needed for **actual enabled features**, avoiding shared `SUPER` credentials across environments.
- IP whitelists or network paths must allow the **DMS service** to reach the instance; some Console flows auto-add DMS IPs.
- Configure **control mode**, connection, tags, business environment, DBA/owner, and **Security Hosting** per policy.

### 10.1. Registration Workflow (Authorized Operators Only; Not Executed Here)

1. Confirm Alibaba Cloud account, region, instance ID, engine, and environment.
2. In **DMS 5.0 → Data Assets → Instances → New**, pick the cloud instance.
3. Verify private/regional endpoint, VPC/whitelist, TLS, and account scope.
4. Select control mode **by governance need**—never pick Security Collaboration blindly for its name.
5. Assign DBA, instance owner, business environment, and resource group/team.
6. Enable Security Hosting when aligned with password-free/centralized access policies.
7. Run Test Connection in the Console and verify metadata discovery.
8. Audit default DMS user/permission assignments before onboarding teams.
9. Document asset inventory, owner, and connection/role/secret rotation runbooks.

**Never paste DB passwords into tickets or chat.** When the Console prompts for credentials, only authorized operators enter them securely. Never share one `root`/`admin` account between DMS and Spring Boot apps.

### 10.2. Cross-Account / Hybrid Registration

DMS can register instances in external accounts or self-managed environments via supported **cross-account permissions, networks, or gateways**—it is not restricted to single-account RDS. For on-premises/third-party DBs, **Database Gateway** avoids public endpoints and supports SSL per docs.

Even when centrally registered, each source still requires **native DB credentials/grants, network controls, compliance, data residency, and auditing** per owner policies.

## 11. Lifecycle of an Access Request

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant DMS as DMS Permission Center
    participant Owner as Resource Owner / DBA
    participant Sec as Security Officer (if needed)
    participant DB as Managed database
    Dev->>DMS: Apply Query on orders.order_items for 2 hours
    DMS->>DMS: Validate resource, validity, policy
    DMS->>Owner: Approval request
    Owner-->>DMS: Approve with business justification
    opt Sensitive columns/extra risk
      DMS->>Sec: Extra approval
      Sec-->>DMS: Approve/deny
    end
    DMS-->>Dev: Grant for limited validity window
    Dev->>DMS: SQLConsole read-only query
    DMS->>DB: Controlled access
    DB-->>DMS: Authorized/masked result
    DMS-->>Dev: Result + audit record
    Note over DMS: Expire/revoke access when time is up
~~~

### 11.1. What Does a Regular User Do?

Per **Manage Permissions (2026-07-22)**:

1. Log into DMS 5.0 via authorized account/RAM/SSO.
2. Open **Permission Center → Permission Tickets** or **Permissions** depending on Compact/Normal UI.
3. Click **Access apply** and choose the scope: instance, database, table, row, or sensitive column (subject to Security Hosting).
4. Search for the resource. Wildcard `%` searches work per docs, though metadata access control may hide restricted resources.
5. Choose **Query / Export / Change**, validity duration, and business reason.
6. Submit the ticket; wait for owner/DBA or Security Collaboration approval templates.
7. Access the scoped resource only after status reaches **Approved/Granted**.
8. Upon finishing, **Release permission** early or let it expire; never hold standing privileges unnecessarily.

If **User Access Control** blocks self-service requests, coordinate with the owner/admin—never work around via RAM admin roles or shared DB accounts.

### 11.2. Sample Ticket Content (Educational)

~~~yaml
# Logical review example; NOT a DMS OpenAPI schema.
request_id: "DEMO-ACCESS-2026-1129"
requester: "dev-orders-oncall"
environment: "production"
resource:
  instance: "rds-orders-prod"
  database: "orders"
  table: "order_items"
requested_operation: "QUERY"
sensitive_columns: []
reason: "Investigate status of 20 timed-out order IDs"
time_window_utc:
  start: "2026-11-29T09:00:00Z"
  end: "2026-11-29T11:00:00Z"
approver_roles: ["DatabaseOwner", "DBA"]
evidence: "INC-DEMO-4242"
data_handling: "No export; no PII access"
~~~

**This is not an official DMS OpenAPI payload.** It enforces documenting **who/what/why/how long** for reviewers rather than automating grants through unverified APIs.

### 11.3. Default Approvers Vary by Mode

- **Security Collaboration:** follows configured **security rules and approval templates**.
- **Non-Security Collaboration + Hosting disabled:** docs state the default approver for login permissions is typically the instance **DBA**.
- **Non-Security Collaboration + Hosting enabled:** default is typically the **resource owner**, falling back to **DBA** if unassigned.

Never assume “DBAs always approve every Query request” when custom owners or approval chains exist.

## 12. Grant, Revoke, Expire, and Ownership

Access governance does not end at clicking **Approve**. Manage the full lifecycle:

| Stage | Requirement | Evidence |
|---|---|---|
| Request | Resource, operation, reason, validity | Ticket ID |
| Approval | Owner/DBA/Security per risk tier | Approval history |
| Grant | DMS applies exact scope | Permission entry and expiry |
| Use | SQLConsole/changes inside validity window | Operation audit |
| Review | Audit for out-of-scope usage | Audit review |
| Revoke | Proactive revocation on task completion | Revocation record |
| Expire | Auto-revocation at expiry per mode | Expiry/status |
| Offboarding | User leaves/switches teams | User disabled; all grants reviewed |

### 12.1. Never Disable a User and Forget Orphaned Tickets

A departing team member may still retain:

- DMS resource ownership/permissions.
- Pending access/change/export tickets.
- Personal native DB accounts and saved passwords.
- RAM policies, API AccessKeys, or SSO group memberships.
- Notebooks, BI tools, or DTS workflows running under their credentials.

Offboarding must coordinate **HR/IdP, RAM, DMS admins, DBAs, and app owners**, while transferring **resource ownership** so approval chains never stall.

### 12.2. Break-Glass Access

During severe production outages:

- Emergency accounts must remain **individually attributable**, protected by MFA/SSO and audited.
- Broad privileges stay **strictly time-bounded**, tied to an incident ticket and reviewer.
- Post-incident, revoke access, rotate exposed secrets if needed, and review every executed command.
- **Never delete audit logs** or borrow shared root DB accounts to skip tickets.
- Rehearse emergency access beforehand rather than inventing it mid-outage.

## 13. Policy Matrix Design: Permissions by Role and Environment

| Persona | DEV | STAGING | PROD |
|---|---|---|---|
| Regular Developer | Query/Change synthetic data per policy | Masked Query; Change via ticket | JIT table-scoped Query; Change via ticket |
| On-Call Developer | Audited debugging | Query + precheck | 1–2h incident Query, no Export |
| DBA | Manage instances, schemas, backups | Changes per change control | DBA role + high-risk approvals/backup gates |
| Security Officer | Inspect classification/masking | Audit PII pipelines | Approve sensitive/export; operation audits |
| Data Analyst | Mocked/aggregated data | Masked analytics | Masked view Query; export via ticket |
| External Vendor | Synthetic data with expiry | Minimal scope, separate accounts | Denied by default; multi-tier exception approval |
| Auditor | Read-only compliance artifacts | Read-only logs | Audit reports, zero `UPDATE`/`DELETE` |
| CI/CD Service | Deploy nonprod schemas | Managed migrations | Least-privilege automation + signed release approvals |

### 13.1. Concrete Policy Decisions

- **`order-dev`** investigating a bug: 2-hour `Query` on `orders.order_status` only—no access to `payments`.
- **`dba-prod`** running an `ALTER TABLE` migration: `Change` ticket with backup/lock plans and approvals.
- **`finance-analyst`** building reports: `Query` masked/aggregated views only; file downloads require a dedicated Data Export ticket.
- **`security-auditor`** investigating PII access: reads DMS sensitive data audits without receiving cleartext `SELECT` on customer tables.

Any exception in the matrix must document **reason, duration, data classification, and compensating controls**, never hardening into permanent standing access.

## 14. SQLConsole: Safe Querying Goes Beyond Having Query Permission

### 14.1. Read-Only Commands in a Lab Database

~~~sql
-- MySQL on orders_lab. Synthetic data ONLY, never production.
SELECT VERSION() AS engine_version;
SELECT DATABASE() AS current_db;

-- Illustrative query path. Table orders_lab.order_status must exist in LAB.
SELECT order_id, status, updated_at
FROM orders_lab.order_status
WHERE order_id IN (1001, 1002, 1003)
ORDER BY order_id
LIMIT 20;
~~~

**Run only simple `SELECT`/`EXPLAIN` statements on authorized lab tables.** If real tables hold PII and someone runs `SELECT *`, holding `Query` never authorizes capturing or screenshotting raw PII. Never use `SELECT INTO OUTFILE` or side-effecting stored functions during read-only work.

### 14.2. Read-Only Queries Can Still Cause Incidents

- Full scans across billion-row tables spike CPU and I/O.
- Missing `JOIN` predicates cause Cartesian products and OOMs.
- `SELECT ... FOR UPDATE` **acquires row locks** inside transactions.
- Views/UDFs/stored procedures can trigger hidden side effects beyond plain `SELECT`.
- Huge result sets saturate networks and exfiltrate PII.
- Masked output for a DMS user does not mean a direct service account querying the same table sees masked data.

**Best practice:** filter on indexed columns, enforce `LIMIT`, use `EXPLAIN` (avoid `EXPLAIN ANALYZE` in production without approval), enforce timeouts, and set query guardrails. In SQLConsole, configure security rules restricting **permitted SQL types**, row caps, and result-set export per mode.

### 14.3. Diagnosing Denied Queries Across Layers

When a `SELECT` fails, isolate the layer:

1. **DMS permission:** `Query` resource grant missing or expired.
2. **Metadata access:** instance/table hidden.
3. **Sensitive column:** table permitted yet column masked/denied.
4. **Native DB grant:** backend DB account lacks `SELECT`.
5. **Network/TLS:** DMS → RDS connectivity failure.
6. **Security rule:** SQLConsole policy blocked the statement.
7. **SQL syntax/engine:** wrong schema, version syntax, or resource limit.

Never “solve” `Access denied` by granting root DB accounts or RAM `AdministratorAccess`.

## 15. Security Rules, Approval Nodes, and Templates

Under **Security Collaboration mode**, DMS uses **security rule sets** and **DSL/checkpoints** to govern which operations run directly, require approval, or get blocked. Per **Security Rules 2026**, there are three tiers:

- **Approval node:** who approves—DBA, Owner, Admin, or custom approvers.
- **Approval template:** approval chain order, e.g., `Owner → DBA → Admin`.
- **Security rule:** condition (SQL type, environment, risk, row count, export size, etc.) selecting the action and template.

~~~mermaid
flowchart TD
  REQ["SQL query/change/export"] --> RULE["Security rule checkpoint"]
  RULE --> RISK{"Risk level / SQL type / data sensitivity"}
  RISK -->|"Low permitted"| PASS["Execute within current policy"]
  RISK -->|"Approval required"| TEMPLATE["Owner → DBA → Security/Admin"]
  RISK -->|"Forbidden"| DENY["Deny + explain reason"]
  TEMPLATE --> CHECK["Precheck & authorization"]
  CHECK --> EXEC["Authorized scheduled execution"]
  PASS --> AUD["DMS operation audit"]
  EXEC --> AUD
  DENY --> AUD
~~~

### 15.1. Where Are Rule Sets Configured?

DMS 5.0 typically exposes **Security and Specifications / Security and disaster recovery (DBS) → Security Rules**, varying slightly between Compact and Normal UIs. Administrators choose a **rule set matching engine and environment**, then bind it to instances. Per docs, **one instance binds to one security rule set** in standard workflows; verify scope rather than assuming distinct rule sets per database inside one instance.

### 15.2. High-Value Control Points

| Checkpoint | Example Policy |
|---|---|
| SQLConsole Query | `LIMIT`/row cap, result export restrictions, allowed SQL types |
| SQLConsole DML | Block direct `UPDATE`/`DELETE` in production |
| Schema design / DDL | Block `DROP TABLE` or large-table `ALTER` without change tickets |
| Data change | Risk tiers by SQL, affected rows, transaction safety, rollback |
| Export | Tiered approvals by row count and sensitivity |
| Permission request | DB/Table/PII approvals via Owner and Security |
| Sensitive field | Masking, column-level permissions, plaintext restrictions |
| Environment | DEV permits lab testing; PROD mandates approvals |

### 15.3. Policy Design Sketch (Not Executable DSL)

~~~yaml
# Illustrative review policy; NOT DMS Security Rule DSL syntax.
environment: production
sqlconsole:
  allow_query: true
  direct_change: false
  result_set_export: false
data_change:
  DML:
    require_ticket: true
    require_precheck: true
    approval: ["Owner", "DBA"]
    require_rollback_plan: true
  high_risk:
    examples: ["DELETE without WHERE", "TRUNCATE", "DROP TABLE"]
    approval: ["Owner", "DBA", "Security"]
data_export:
  sensitive_columns: "deny unless explicit permission and approval"
  require_business_reason: true
  log_and_watermark: true
access:
  default_ttl_hours: 2
  resource_scope: "table / specified columns"
~~~

**Never paste this YAML into the DSL editor.** DMS security rules use native DSL syntax/actions, and newly added rules may start **Disabled by default** until explicitly enabled by an administrator. Build and verify rules in the official editor/precheck on a test instance; **a disabled rule provides zero protection**.

## 16. SQL Review: Catching Risks Before They Become Incidents

DMS **SQL Review** supports published engines and control modes, validating statements against rule-set guidelines. **SQL Review 2026** docs describe severities like **Must Improve**; supported SQL/engines and rule modes vary.

### 16.1. Mistakes Worth Blocking

- `DELETE FROM orders` without a `WHERE` clause in production.
- Unconditional `UPDATE payments SET status='PAID'`.
- `ALTER TABLE` on massive tables without lock and rollback controls.
- `SELECT *` hitting PII tables outside authorized scope.
- Redundant indexes or missing primary keys where schema standards mandate PKs.
- Implicit type casts preventing index usage.
- DML affecting more rows than the ticket ceiling permits.
- Wildcard queries on financial tables lacking business justification.

### 16.2. SQL Review Does Not Prove Complete Safety

Prechecks validate **syntax, SQL type, estimated affected rows, and security rules**, yet cannot replace:

- **DB transaction correctness** or business constraints.
- **Data masking / PII** reviews.
- Live production query plans.
- Real-time lock contention or replication lag at execution time.
- Backup/restore readiness.
- Idempotent retries if operations time out.
- Change window and on-call readiness.

Even an approved statement can corrupt data if `WHERE` targets the wrong tenant or rows change mid-window; accountable engineers must validate real impact.

## 17. Data Change Tickets: Making Edits Reversible When Prepared

Per **Standard Data Change (2026-09-23)**, DMS supports tickets for executing `INSERT`, `UPDATE`, `DELETE`, or `TRUNCATE` conditionally, immediately or scheduled, with prechecks/approvals per mode/rule. For certain `UPDATE`/`DELETE` operations, DMS can generate backup/rollback statements.

~~~mermaid
sequenceDiagram
  participant Dev as Developer
  participant DMS as DMS Change Ticket
  participant Owner as Data Owner
  participant DBA as DBA
  participant DB as RDS / PolarDB
  Dev->>DMS: Proposed SQL + scope + expected rows + rollback
  DMS->>DMS: Precheck rules / SQL risk / permissions
  DMS->>Owner: Business approval
  Owner-->>DMS: Approve
  DMS->>DBA: Technical approval
  DBA-->>DMS: Approve with window
  DMS->>DB: Execute within change window
  DB-->>DMS: Affected rows / status
  DMS-->>Dev: Ticket execution result + audit
~~~

### 17.1. Sample Change Preparation (Read-Only SQL)

Suppose an order in the lab needs fixing. Before submitting DML, inspect scope with `SELECT`:

~~~sql
-- Read-only precheck on authorized ORDERS_LAB table.
SELECT order_id, status, version
FROM orders_lab.order_status
WHERE order_id = 1001
  AND status = 'PENDING'
LIMIT 2;

-- Do NOT run UPDATE here. Writes must go through an approved ticket.
~~~

Change tickets should capture:

- Incident/business case, environment, InstanceId, and table.
- Idempotency & exact business key, expected affected rows (e.g., **1**).
- Precheck `SELECT` and planned SQL (containing no secrets/PII).
- Backup/PITR and **staging-verified rollback SQL**.
- Lock contention, connection impact, and downstream replication effects.
- Approval chain, execution window, and on-call monitor.
- Post-execution checks: affected rows, audit ID, business invariants, error budget.
- Abort, rollback/roll-forward, and postmortem procedures.

**“DMS auto-generated rollback” does not guarantee safe recovery.** `TRUNCATE` or destructive DDL cannot be undone with single SQL statements; even with `UPDATE`/`DELETE`, concurrent mutations after the ticket can make an old rollback script overwrite newer valid state. Inspect isolation, concurrent writers, and business values before restoring.

### 17.2. DMS Data Tracking Is Not a Backup

For **binlog-enabled MySQL**, DMS Data Tracking traces DML within binary log retention and builds undo/rebuild SQL per mode. **Data Tracking (2026-08-27)** emphasizes:

- Requires **MySQL 5.6+ with binlog enabled** on supported engines.
- Does not track **DDL** like DML.
- Tracking depends strictly on **binlog retention**; history vanishes once logs purge.
- Flexible Management is restricted; Stable Change / Security Collaboration offer broader capabilities.
- Never replaces RDS/DBS **backup/PITR** or restore drills.

If a faulty transaction corrupts millions of rows, text backup scripts without snapshots/PITR/restore plans leave severe exposure.

## 18. Data Export: Governing Data Leaving the System

Data exports sit at the intersection of **access rights**, **purpose**, **sensitivity**, **retention**, **audits**, and **external leakage**. An engineer checking 20 failed orders must never hold permissions to dump 50 million customer rows.

### 18.1. Three Export Mechanisms

| Activity | Path | What Must Be Controlled |
|---|---|---|
| **SQLConsole result-set export** | Query in SQLConsole then export result | **DMS Export permission is not mandatory** per docs; enforce dedicated SQLConsole rules |
| **SQL result-set export ticket** | Submit ticket to export a SQL result set | Approval/risk/row limits/sensitivity per control mode |
| **Database/table export ticket** | Export whole tables, DBs, or schemas | Export permission, approval template, PII rules, format, retention |

Per **Export Data 2026**, SQLConsole caps displayed/exported rows in certain UIs; larger datasets require **SQL result-set export tickets**. Never guess one universal row limit across editions/versions—verify your exact SQLConsole mode and rules.

### 18.2. Essential Export Policy Elements

- **Purpose limitation:** export solely for an approved case.
- **Data minimization:** filter rows/columns; forbid lazy `SELECT *`.
- **Classification:** explicitly tag PII, financial, internal, and public fields.
- **Masking:** export sensitive columns masked by default.
- **Approval chain:** Data Owner + Security when thresholds or cleartext apply.
- **Watermark:** embed traceable watermarks where supported to deter leaks.
- **File encryption:** encrypt stored, downloaded, and exchanged files.
- **Retention and deletion:** explicit file TTL, storage location, and owner.
- **Audit:** log ticket ID, filename, operator, row/byte counts, and timestamp.
- **Transfer boundary:** forbid copying real data to personal laptops, chats, or public repos.

### 18.3. Approved Export Flow

~~~mermaid
sequenceDiagram
  participant A as Analyst
  participant D as DMS Data Export Ticket
  participant O as Data Owner
  participant S as Security Officer
  participant DB as Database
  A->>D: Query scope + purpose + output format
  D->>D: Validate Export + sensitivity/row policies
  D->>O: Approve business need
  O-->>D: Approve
  opt Sensitive/large export
    D->>S: Security approval
    S-->>D: Approve masked/watermarked export
  end
  D->>DB: Authorized SQL/file export task
  DB-->>D: Bounded result
  D-->>A: Controlled download
  D->>D: Record ticket/operator/action
~~~

**Never assume every Data Export Ticket automatically requires two approvers.** Approval templates come from Security Collaboration rule sets while other modes use defaults; misconfiguration can skip reviews.

### 18.4. Watermarking vs. Masking

- **Masking:** obscures values (e.g., phone `09****123`) so recipients cannot read raw data.
- **Data watermark:** embeds traceable identifiers inside data where supported for leak forensics.
- **File watermark:** visible document labels; does not anonymize contents.
- **Encryption:** secures data at rest/in transit under key policies; does not block authorized readers from viewing cleartext.

A watermarked export **still leaks PII** if sent to unauthorized recipients. Combine **masking + approval + encryption + retention + logging** instead of relying on any single control.

## 19. Sensitive Data Protection: Classifying and Masking Sensitive Columns

Per DMS **Field Sensitivity Level (2026-03-28)** and **Manage Sensitive Data (2026-08-28)**, DMS defines:

| Security Level | Typical Meaning | Display Without Sufficient Grant |
|---|---|---|
| **Low** | Low-sensitivity internal data | Usually plaintext per policy |
| **Medium** | Sensitive data | Masked/ciphertext per rule |
| **High** | Confidential / high-risk PII | Masked/ciphertext; requires explicit permission |

Example for an order system:

| Field | Proposed Enterprise Classification | Access |
|---|---|---|
| `order_id` | Low/Internal | Scoped Query |
| `order_status` | Low/Internal | Scoped Query |
| `customer_name` | Medium | Mask or use test data |
| `customer_phone` | High | No cleartext without dedicated approval |
| `delivery_address` | High | Fulfillment workflow only |
| `payment_token` | High / Restricted | Never exported; service identities only |
| `card_number` | Never store plaintext | PCI/security compliance, tokenization |

This is a **proposed classification policy**—DMS does not automatically tag those column names as High. Docs note Security Collaboration may default unclassified columns to **Low**; therefore **scan and classify sensitive columns** before trusting masking is active.

### 19.1. Prerequisites for Effective Masking

1. DMS instance has **Sensitive Data Protection** enabled with proper entitlements.
2. Fields are scanned/detected or classified per policy.
3. Grant scoped Query/Export/Change on the **parent database/table**.
4. Grant **sensitive column permissions** when access is needed, specifying display format.
5. Choose **masked/semi-masked/plaintext** per business need, duration, and approver.
6. Verify output in SQLConsole using a non-Admin test user.
7. Audit direct JDBC/BI/proxy paths separately; DMS masking **does not cover connections bypassing DMS**.

### 19.2. Semi-Masking vs. Plaintext

Example for phone `0901234567`:

~~~text
Source of truth (in DB table):      0901234567
SQLConsole for allowed support:     090****567
SQLConsole for unauthorized role:   **********
Approved restricted workflow:       0901234567
~~~

These are **illustrative outputs**; actual masking depends on configured algorithms and policies. Only justified, approved roles view plaintext; neither Data Owners nor DBAs should bypass sensitive restrictions automatically.

### 19.3. Masking Does Not Replace Encryption or DLP

DMS masking algorithms apply across **SQLConsole queries, ticket exports, or secure access proxies** as supported by the product. However:

- Spring Boot apps connecting directly to RDS via JDBC bypass DMS masking.
- Users holding native DB credentials outside DMS read raw values if native `GRANT`s allow.
- Backup/CDC/DTS pipelines can move raw PII downstream unless governed at the destination.
- Downloaded logs and exports do not self-destruct when DMS grants expire.
- KMS encryption keys cannot prevent authorized decryptors from reading rows/columns.

Secure **native DB access, VPC/security groups, secrets, TLS, key management, classification, DLP, and retention** together.

## 20. Row-Level Permissions and Multi-Tenant Data Isolation

Suppose a SaaS `orders` table stores multiple merchants. Support staff for Tenant A must see only `tenant_id='A'` rows, never the full table.

### 20.1. Scope of Row Permissions

DMS offers row-level permission management under **Security Hosting + eligible mode/feature**, requiring parent DB/table grants first. However, **row-expression syntax and engine support** are not universal; check docs and test on your exact RDS/PolarDB engine.

**Never treat DMS row permissions as the sole row-level security boundary for live apps.** Multi-tenant SaaS apps must enforce **application authorization**, and optionally **native PostgreSQL Row-Level Security** or schema isolation by design.

### 20.2. Tenant A/B Safety Matrix

| User / Service | DMS Scope | Application / Native Controls |
|---|---|---|
| Support A | Query `orders` restricted to Tenant A where supported | App authorization/roles, native DB rules |
| Support B | Query Tenant B | Never share Tenant A accounts |
| Finance BI | Aggregated/masked views | Data minimization, export tickets |
| Orders service | Domain-scoped CRUD DB role | App/data-layer tenant scoping |
| Migration bot | Temporary Change ticket | Transactions, backups, validation |

**A missing `WHERE tenant_id = ?` clause** must never cause cross-tenant leaks due to developer habit. Enforce tenant boundaries at layers that cannot be accidentally skipped, verified by negative tests and audits.

## 21. Native Database Privileges and Paths Outside DMS

DMS maintains its own governance layer, while the SQL engine still enforces **database users/roles/grants**. Neither replaces the other.

### 21.1. Three Distinct Accounts

| Identity | Example | Scope |
|---|---|---|
| **DMS user** | RAM/SSO user `dev-hoa` | DMS login, roles, and permission tickets |
| **DMS backend DB account** | Dedicated DBA-managed account used to register the instance | Native DB privileges for authorized DMS actions |
| **Application DB account** | Spring Boot `orders_service` | Business CRUD via JDBC from ECS/SAE/ACK |

**Never share one high-privilege DB account across DMS, applications, and automation.** Sharing obscures who executed native SQL, breaks audit attribution, and widens blast radius on credential leaks.

### 21.2. Auditing MySQL Grants (Lab Environment)

~~~sql
-- MySQL: run ONLY on an authorized LAB DB for read-only metadata checks.
SELECT CURRENT_USER() AS authenticated_account;
SELECT USER() AS connection_identity;
SHOW GRANTS FOR CURRENT_USER();

-- Do not run GRANT, REVOKE, or CREATE USER in read-only labs.
~~~

DMS supports **Manage database accounts** across MySQL, PostgreSQL, MongoDB, and certain managed engines per compatibility matrices—a **separate feature** from DMS Query/Change/Export permissions. Native DB account management still requires DBA review rather than letting regular users create SQL logins in production.

### 21.3. Direct DB Connectivity Is a Governance Bypass

~~~mermaid
flowchart TB
  ADMIN["DMS user"] --> DMS["DMS + policies + audit"]
  DMS --> DB["RDS / PolarDB production"]
  APP["Spring Boot / Batch jobs"] -->|"JDBC native credential"| DB
  BAD["Unapproved laptop with DB password"] -. "Potential bypass if network open" .-> DB
  DB --> NATIVE["Native grants / VPC / TLS / engine audit"]
  DMS --> DMSAUD["DMS operation logs"]
  NATIVE --> DBSITE["DB engine / network security telemetry"]
~~~

**Defense design:** disable unnecessary public DB access, whitelist strictly approved VPCs/bastions/proxies, isolate least-privilege DB accounts, eliminate long-lived AccessKeys/DB passwords, enable engine-level auditing per policy, rotate secrets, and monitor anomalies. Never claim DMS operation logs capture SQL sent directly via external clients bypassing DMS.

## 22. DMS Audit: Knowing Who Accessed What and for How Long

### 22.1. Operation Logs and Audit Scope

Per 2026 DMS docs, Operation Audit records:

- Permission apply/grant/release/revoke events.
- SQLConsole activity per audit mode scope.
- Data change/export tickets, execution statuses, and actors.
- Sensitive field access via Sensitive Data Audit where enabled.
- Approval history, source IP, feature, target DB, and ticket/task IDs per event type.

**Never assume every single action is logged**: Manage Permissions docs note exceptions such as **metadata access control changes** in certain operation logs. Direct non-DMS connections require **DB-native audits** or source logs.

### 22.2. Retention Depends on Control Mode

Per **Control Modes** and **Security Hosting FAQ 2026**:

| Mode / Context | Documented Operation Audit Retention |
|---|---|
| **Flexible Management (basic)** | View logs for the **past 24 hours** per docs |
| **Stable Change** | Feature matrix states **up to 3 years** |
| **Security Collaboration** | Feature matrix states **up to 3 years** |
| **Sensitive Data Audit** | Varies by feature/entitlement and event type; verify separately |
| **ActionTrail / DB engine logs** | Governed by respective service and retention policies |

**Three years in the table reflects DMS operation audit retention in 2026 docs**, not automatic 3-year retention for RDS slow logs, binlogs, OS logs, or ActionTrail events. For 7-year compliance archives, verify approved log exports/archival pipelines rather than assuming Console retention covers it.

### 22.3. Tracing a Suspicious Event

Suppose a PII table was exported at 10:42. Search DMS across:

1. **UTC time window + timezone**, account, and instance.
2. **User identity** (DMS account/RAM/SSO), role, and source IP.
3. **Ticket ID**, approval nodes, business justification, and SQL/operation type.
4. **Data categories** and sensitive columns/rows queried or exported.
5. **Result set / export file size**, watermark, and download source (if logged).
6. **Active permission grant/expiry** at the time of the event.
7. **Cross-check native DB/audit/VPC logs** if direct access is suspected.
8. **Escalate as an incident**—never alter/delete logs or pull unauthorized raw samples.

### 22.4. Sensitive Data Audit

**Sensitive Data Audit (2026-03-28)** covers events involving:

- SQLConsole queries or data edits on sensitive fields.
- SQL result-set exports.
- Database exports.
- Regular data changes.

Logs capture operator, feature, event time, database, IP, and ticket/task. Never cite “zero hits in Sensitive Data Audit” as proof nobody viewed PII if **sensitive classification was never configured**, access bypassed DMS, or retention/entitlements were missing.

## 23. Approval Workflows Preventing Conflicts of Interest

Effective governance does not force 6 people to approve every `SELECT`; it uses **risk-tiered approvals matching action and data sensitivity**.

| Risk Tier | Example | Sample Approval |
|---|---|---|
| **Low** | Query a non-PII lab table | Owner or policy auto-approve |
| **Medium** | 2-hour masked prod Query | Data Owner |
| **High** | Bulk export of PII columns | Owner → Security → DBA |
| **Critical** | Delete prod rows or `DROP` critical table | DBA + Owner + change board, backup/restore plan |
| **Emergency** | Break-glass during major outage | Incident commander + retrospective review |

This is a **recommended model**, not default behavior on every DMS tenant. In Security Collaboration, configure approvers via **approval nodes/templates**, and verify default approvers on your exact instance.

### 23.1. Owner → DBA Pattern

- **Owner:** Is this action business-justified? Are data scope and PII classification accurate?
- **DBA:** Are query plans, locks, replication lag, affected rows, rollback, and backups ready?
- **Security:** Are raw exports, cross-region transfers, DLP, and retention compliant?
- **Requester:** Post-approval, executes solely the approved SQL/parameters inside the change window.
- **Auditor:** Audits evidence and exceptions post-execution.

### 23.2. Never Self-Approve Your Own High-Risk Change

In production, prevent a single user from simultaneously:

1. Requesting `Change` on sensitive tables.
2. Acting as Data Owner to self-approve.
3. Acting as DBA to execute.
4. Holding permission to purge audit logs.

Enforce separation of duties via company policy, distinct identities, and audit trails. Configure DMS approval chains alongside enterprise governance so no individual accumulates unchecked control.

### 23.3. CI/CD-Driven Changes

Schema migrations from CI/CD can flow through DMS tickets/automation **where supported by product and org policy**, or through change-approved pipelines using scoped DB service roles. Never assume every Flyway/Liquibase script automatically passes through DMS; direct RDS connections still need native DB grants, managed secrets, approvals, provenance, and auditing.

## 24. JIT Access, Time-Bounded Grants, and Shrinking Standing Privileges

### 24.1. Why Permanent Standing Privileges Are Dangerous

An on-call engineer handling three incidents a month yet holding permanent `Query` across all production tables for 365 days exposes massive blast radius if compromised. DMS supports **validity periods** and automatic expiration across supported permissions/hosting/modes.

**Just-in-Time (JIT) access:**

1. Zero standing production data access off-duty.
2. Open a minimal-scope ticket tied to an incident/change.
3. Owner/DBA approves strictly for the needed duration.
4. DMS grants scoped query/ticket access.
5. Once resolved, revoke early, verify audits, and close the ticket.

### 24.2. Time Windows Do Not Replace Scope Limits

A 15-minute instance-wide `Change` grant can still wipe critical tables. Combine **table/column scoping, SQL rules, row caps, approvals, backups, and query reviews**; expiration limits **exposure duration**, never substituting for narrow scope.

### 24.3. Permission Review Cadence

| Frequency | Check |
|---|---|
| Daily | Unrevoked expired grants, orphaned tickets, high-risk SQL runs |
| Weekly | Standing prod Query/Change/Export grants and anomalous exports |
| Monthly | Team transfers, unused grants, Owner/DBA assignments |
| Quarterly | SSO/RAM/DMS parity, native DB accounts, masking, metadata visibility |
| Post-incident | Temporary escalation grants, related audits, restore readiness |

Never deploy automation that blindly **revokes live application service accounts** without dependency checks; separate human user permissions from machine identities to prevent outages.

## 25. Resolving RAM and DMS Permission Conflicts

### 25.1. “I Have RAM `AdministratorAccess` Yet Cannot Edit a Table”

Possible causes:

- RAM authorizes cloud APIs, yet DMS **system roles or resource permissions** are missing.
- Security Hosting is off, or metadata access control hides the instance.
- A DMS security rule requires a Change ticket/approval.
- The native DB backend account lacks `UPDATE`/`ALTER`.
- Sensitive row/column permission is missing.
- Instance network/whitelists or password-free config mismatches.

**Never debug by opening public IPs or creating root DB accounts.** Have admins/DBAs isolate the exact layer.

### 25.2. “DMS Denies `Query` Yet the RAM User Still Gets Through”

**Permissions (2026-09-02)** notes DMS checks fine-grained permissions then falls back to RAM verification depending on settings. Overly broad RAM policies can therefore break intended DMS boundaries. Steps:

1. Identify whether the path is **DMS SQLConsole/secure proxy** or direct JDBC.
2. Inspect DMS control mode, Security Hosting, metadata access, and permission entries.
3. Audit the user’s RAM policies and eliminate wildcard admin grants.
4. Security team evaluates the **RAM permission verification** setting per docs.
5. Verify positive/negative cases using **two separate test accounts** in a lab.
6. Tighten both RAM and DMS permissions—never flip global prod settings without approval.

### 25.3. “I Cannot Find the Database to Request Access”

Possible causes:

- Metadata access control hides the instance/database.
- User Access Control blocks submitting new permission requests.
- Database wasn't registered or dictionary metadata wasn't synced.
- User logged into the wrong DMS tenant/account/region.
- Search filters or instance status hide it.
- User account is disabled or expired.

Open a ticket with the **resource owner/DMS Admin**—never borrow someone else’s account to search protected resource names.

## 26. Real-World Incidents and Response Procedures

### 26.1. Incident A — Production Query Returns Cleartext PII

1. Stop sharing results; never paste PII into chat or tickets.
2. Record user identity, timestamp, instance, SQL operation ID, and scope.
3. Check if Sensitive Data Protection is enabled, column classification level, and active masking algorithms on that path.
4. Inspect column-level grants and TTL.
5. Confirm whether the query ran via DMS SQLConsole or direct JDBC.
6. Security Owner assesses exposure and directs remediation.
7. Fix classification/masking/grants under **change approval** and test with an unprivileged account.
8. Securely archive audit evidence and file compliance incident reports.

### 26.2. Incident B — Developer Holding `Query` Exports 1 Million Rows

If exported via **SQLConsole result set**, DMS **Export permission may not block it**. Audit SQLConsole export rules, row limits, sensitive policies, and data audits; if exported via ticket, inspect approval templates and watermarks. Never assume revoking Export permission alone fixes the gap.

### 26.3. Incident C — Approved `UPDATE` Affects 200,000 Rows

- Caught in precheck: **No-Go**, tighten `WHERE`, benchmark plans/scope, re-review.
- Already executed: freeze dependent writes if needed, raise an incident, and inspect backups/rollback evidence with DBAs.
- DMS rollback tickets help where SQL/data state permits, yet concurrent transactions may have modified rows since.
- Run **RDS PITR/restore drills** when undo SQL cannot cleanly restore consistency.
- Never run ad-hoc mass “undo `UPDATE`s” on production based on guesswork.

### 26.4. Incident D — DMS Ticket Approved Yet Operation Still Denied

Common causes:

- Ticket granted **`Query`** while user attempts **`Change`**.
- Instance/database/table scope mismatches the target.
- Validity window already expired.
- A sensitive column/row requires separate authorization.
- SQLConsole security rules differ from ticket rules.
- Backend DB account or network lacks privileges.
- Ticket is approved yet still awaiting its scheduled execution window.
- Statement unsupported by engine or hit locks/timeouts.

Inspect audit logs and exact errors rather than loosening approval rules blindly.

## 27. Observability and Permission Governance Reporting

### 27.1. Key Governance Dashboard KPIs

| KPI | Meaning | Actionable Use |
|---|---|---|
| **Active standing prod grants** | Long-lived high-risk access | Drive down by owner and environment |
| **Grants expiring within 7 days** | Upcoming revocations/renewals | Prevent automatic indefinite extensions |
| **JIT permission ratio** | Share of time-bounded grants | Distinguish incident access from standing roles |
| **Pending permission ticket SLA** | Approval bottlenecks | Fix Owner/DBA coverage and escalations |
| **Blocked high-risk SQL** | Rule enforcement effectiveness | Tune rules and investigate intent |
| **Executed high-risk SQL** | High-impact mutations actually run | Post-change review and verification |
| **Sensitive plaintext views** | Legitimate need vs. PII exposure | Alert on unusual users/hours |
| **Export volume / rows / user** | Exfiltration indicator | Audit watermarks and retention |
| **Failed native logons** | Credential/network drift or probing | Check DMS whitelists and TLS |
| **Unticketed DB operations** | Bypass / rogue changes | Cross-check native DB audits |
| **Unused owners/permissions** | Access creep | Quarterly recertification |
| **Cost per DMS control mode** | FinOps | Identify idle billable instances |

**Not all KPIs are built-in DMS dashboard counters**; aggregate logs/reports via authorized APIs/exports within tenant retention and capabilities. Never invent non-existent API metrics.

### 27.2. Standardizing Audit Events

An internal normalized audit record might look like:

~~~json
{
  "schema": "example-audit-v1",
  "timestampUtc": "2026-11-29T10:42:11Z",
  "principal": "dms-user-support-demo",
  "instance": "rds-orders-prod",
  "resource": "orders.order_items",
  "action": "Query",
  "decision": "Allowed",
  "ticketId": "DEMO-ACCESS-4242",
  "sqlFingerprint": "SELECT order_id,status FROM ... WHERE ...",
  "rowCount": 20,
  "containsSensitiveData": false,
  "source": "DMS SQLConsole"
}
~~~

**Illustrative JSON only**, not an official DMS log schema or live output. When extracting real logs, mask IPs/usernames/DB names per policy and **never log raw SQL carrying literal secrets or PII**.

### 27.3. Alert Triage

- **P0:** Unauthorized PII export, sudden admin role escalation, unticketed queries on payroll tables.
- **P1:** Repeatedly blocked high-risk DML, abnormally large exports.
- **P2:** Grants failing to expire on schedule, missing audit feeds, masking regressions.
- **P3:** Stale owners, orphaned users, billing anomalies.

Route alerts via SLS/CloudMonitor/IM as architected while tuning **false positives** and restricting alert-recipient permissions so notifications never leak sensitive payloads.

## 28. DMS Cost and FinOps

DMS **is not a single flat SKU**; pricing splits across **control modes**, **Sensitive Data Protection**, Data+AI, and add-ons. Per **Billable Items (2026-08-24)**:

| Product / Mode | 2026 Reference Unit Rate | Notes |
|---|---:|---|
| **Flexible Management** | Free control mode | Feature and audit caps apply |
| **Stable Change pay-as-you-go** | **USD 1/instance/day** | By instance count and duration |
| **Security Collaboration pay-as-you-go** | **USD 2/instance/day** | Custom governance and audit |
| **Sensitive Data Protection pay-as-you-go** | **USD 1.56/instance/day** | Separate SKU, usable alongside modes |
| **Security Hosting** | Free per 2026 FAQ | Does not waive control-mode/feature fees |
| **Subscription** | Tiered package quotas | Do not apply paygo unit prices directly to subscriptions |

**Published prices are reference snapshots, not live account quotes**, excluding taxes, credits, backend RDS/PolarDB, SLS, and related services. 2026 DMS docs note pay-as-you-go and subscription **cannot swap credits directly across billing methods**; review unsubscription/repurchase rules before switching.

### 28.1. Simple Estimation Example

Suppose an enterprise manages:

- **8 instances** under Security Collaboration for **30 days**.
- **3 of those instances** also enable Sensitive Data Protection.
- Assume **pay-as-you-go**, ignoring discounts/credits/taxes.

\[
C_{\mathrm{collab}}=8\times30\times2=480\ \mathrm{USD}
\]

\[
C_{\mathrm{sensitive}}=3\times30\times1.56=140.40\ \mathrm{USD}
\]

\[
C_{\mathrm{DMS\ estimate}}=\boxed{620.40\ \mathrm{USD}}
\]

This covers **hypothetical DMS feature fees only**; add RDS compute/storage, backups/PITR, networking, export storage/log retention, staffing, and supporting tools. At large fleet sizes or multi-year terms, **subscription plans/quota tiers** yield different math.

### 28.2. Controlling Bills Post-Onboarding

- Audit **DMS Order Management** by control mode, instance count, period, and SKU.
- Check instances marked **Disabled/Abnormal** that still consume billable quotas per pricing rules.
- When removing DMS entries, verify true **Delete** behavior and impact on audits/ownership.
- Never downgrade production from Security Collaboration to Flexible solely to save a few dollars if compliance controls vanish.
- Tag instances/teams, track cost-center chargebacks, and confirm which instances genuinely need paid Sensitive Data Protection.
- Compare subscription vs. paygo over **identical horizons**, factoring ops labor and breach risk.

### 28.3. Data Governance TCO

**Total Cost of Ownership (TCO)** extends beyond the DMS invoice:

\[
TCO_{\mathrm{data\ governance}}=C_{\mathrm{DMS\ licensing}}+C_{\mathrm{DB\ native\ resources}}+C_{\mathrm{audit\ storage}}+C_{\mathrm{operations}}+C_{\mathrm{risk\ remediation}}
\]

Skipping audits and approvals looks cheap upfront until one unauthorized data dump or bad `UPDATE` triggers **far higher forensic and recovery costs**. Conversely, enabling Security Collaboration on disposable sandboxes wastes money. Optimize by **risk classification, scope, duration, and audit obligations** across equal security baselines.

## 29. Lab 1 — Designing DMS Permissions for an Orders Platform

**Objective:** design a permission matrix, approval chain, and time bounds. This is a **tabletop** exercise—do not create live users or grants.

### Context

- `rds-orders-prod` holds database `orders` with `orders`, `order_items`, `payments`, and `customers`.
- `rds-orders-test` holds non-PII test data.
- Roles: developer, on-call support, DBA, Security, finance analyst, auditor.
- Production mandates two approvers for every Change; `phone`, `address`, and `payment_token` are sensitive.
- On-call needs to investigate 20 order IDs for 2 hours.
- Finance needs daily revenue aggregates without customer lists.

### Part A — Complete the Matrix

| Persona | Resource | Requested Right | Sensitive Columns | Duration | Approver |
|---|---|---|---|---|---|
| Developer | TEST `orders.order_items` | Query/Change | Zero PII | 7 days | Test Owner |
| Support on-call | PROD `orders.order_status` | Query | Masked | 2 hours | Owner/DBA per policy |
| Finance | PROD masked aggregate view | Query | No cleartext | 30 days | Data Owner |
| DBA migration | PROD schema | Change via ticket | N/A | Change window | Owner/DBA + change board |
| External vendor | TEST masked data | Time-bound Query | Masked | 1 day | Security + Owner |
| Auditor | DMS audit reports | Audit view | No raw PII | 7 days | Security |

Task: explain why **instance-level Query** fails least privilege for on-call; why **Export** should be withheld from finance for dashboard-only work; and when explicit sensitive-column permissions apply.

### Part B — Edge Cases

1. A developer holding `Query` exports a SQL result set: which control is missing?
2. A user holds RAM Admin yet DMS Query fails: which layers need checking?
3. A finance analyst sees `payments` in search despite having no permission: does metadata access control fix this?
4. Support’s 2-hour ticket expired yet native DB credentials still work: how do offboarding/secrets/network fix it?
5. An Owner left the company leaving pending tickets unapproved: how do you transfer ownership?

### Pass Criteria

- Explicitly addresses **DMS permissions + native DB grants + networking**.
- Covers the **SQLConsole result-set export loophole**.
- Applies **Sensitive Data Protection and masking** accurately.
- Includes expiry, revocation, owners, and audit trails.
- Never requires RAM `AdministratorAccess` or shared DB root.

## 30. Lab 2 — Tabletop Review of a High-Risk SQL Change

**Objective:** design a fail-safe Data Change ticket without executing DML.

### Context

Order `order_id=1001` sits in `PENDING` despite completed payment. After Payment Service and ledger verification, status must become `PAID`. A DBA proposes an `UPDATE`.

### 30.1. Safe Precheck `SELECT`

~~~sql
-- Run ONLY in a LAB environment with synthetic tables and Query grants.
SELECT order_id, status, version, updated_at
FROM orders_lab.order_status
WHERE order_id = 1001
  AND status = 'PENDING'
LIMIT 2;
~~~

**Do not execute `UPDATE` from this guide.** Production edits require verifying payment transaction links, order event history, optimistic concurrency/versions, and idempotency—one status flip never substitutes for an approved business reconciliation.

### 30.2. Sample Change Request

~~~yaml
# Review template; NOT an official API payload or DMS security DSL.
ticket_type: "DATA_CHANGE"
business_case: "Update demo order status after payment confirmation"
target:
  environment: "STAGING"
  database: "orders_lab"
  table: "order_status"
expected_rows: 1
sql_review: "Required"
precheck: "SELECT by order_id/status/version"
transaction_policy: "Use approved DML transaction if supported"
roll_back_plan: "Capture prior row version and validated reverse action"
approval_chain:
  - "Data Owner"
  - "DBA"
execution_window_utc:
  start: "2026-11-29T11:00:00Z"
  end: "2026-11-29T11:15:00Z"
postcheck:
  - "affected_rows == 1"
  - "version increment / business invariant"
  - "payment ledger reconciliation"
  - "API p95/error rate within SLO"
~~~

### 30.3. Go/No-Go Criteria

| Check | Go If | No-Go If |
|---|---|---|
| Business validation | Ledger and order state align | Payment confirmation unverified |
| SQL scope | Targets exact 1 order/tenant | Missing `WHERE` / wrong affected count |
| Approval | Owner and DBA signed off | Requester bypassed approvals |
| Backup/rollback | Recovery tested on staging | No backup/PITR or risky tx |
| Change window | Inside window, on-call/monitoring ready | Active outage or conflicting deploy |
| Post-check | DB + app invariants pass | HTTP 500s / error budget breached |
| Audit | Ticket, actor, SQL fingerprint, evidence complete | Missing traceability |

If the `UPDATE` returns **`affected_rows=0`** (someone already changed it or status left `PENDING`), never widen `WHERE` and retry blindly—stop and reconcile business state.

## 31. Lab 3 — Simulated Permission and Audit Investigation

An auditor receives an alert:

~~~json
{
  "incident": "DEMO-PII-EXPORT",
  "eventTimeUtc": "2026-11-29T10:42:11Z",
  "user": "support-temp",
  "access": {
    "resource": "orders.customers",
    "permission": "Query",
    "validUntilUtc": "2026-11-29T11:00:00Z"
  },
  "observed": {
    "channel": "SQLConsole",
    "operation": "ResultSetExport",
    "rows": 2500,
    "containsPII": true
  }
}
~~~

This is **synthetic data**, not a real DMS log. Build an investigation checklist:

1. Was `Query` active at the event timestamp?
2. Why could a result set be exported without `Export` permission?
3. Did SQLConsole security rules permit result-set exports?
4. Were PII columns classified/masked? Did the user hold sensitive-column grants?
5. Do watermarks or download artifact audits exist?
6. Who approved access—Owner or DBA?
7. Does direct non-DMS DB access exist?
8. Should permissions be revoked, passwords rotated, endpoints blocked, or a security incident opened?
9. Does the tenant's operation audit retention cover the investigation window?
10. How do we prevent recurrence without breaking legitimate support workflows?

**Expected output:** accurate timeline, evidence-backed root cause, containment, and remediation—never jumping to “DMS was hacked” simply because `Export` permission was absent.

## 32. Troubleshooting by Symptom

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Cannot log into DMS | RAM/SSO tenant mismatch or unregistered user | Account, tenant, SSO, role |
| Cannot see instance | Metadata access control, tenant, unregistered instance | Owner/Admin and instance list |
| Cannot submit permission request | User Access Control blocks self-service | Permission policy and owner workflow |
| Only Instance-Login available | Security Hosting disabled | Hosting status / control mode |
| Hosting on yet still asks password | Broken hosting/connection or user lacks grant | Connection status, dedicated DB account |
| `Query` granted yet `SELECT` denied | Sensitive column, native DB grant, expired TTL, rules | Ticket, role, DB error, SQL type |
| `Change` ticket approved yet doesn’t run | Scheduled window, failed precheck, runtime/native SQL error | Ticket stage and execution logs |
| SQLConsole `SELECT` blocked | Security rules, row limit, or query risk | Rule checkpoint and `EXPLAIN` |
| `Export` denied yet user downloads CSV | SQLConsole result-set export differs from Export ticket | SQLConsole export rule |
| DBA cannot see sensitive plaintext | Column classified Medium/High requiring explicit grant | Classification / column permissions |
| DMS masks cleanly yet JDBC app sees raw | App connects directly to DB outside DMS | Endpoint, native grants, app security |
| Row restrictions fail to apply | Mode/hosting/engine unsupported | Feature matrix and permission scope |
| Expired permission still allows access | Direct native DB account, cached creds, audit lag | Access path, grants, host roles |
| RAM user bypasses DMS matrix | RAM verification fallback or direct RDS access | RAM policies / DMS settings / network |
| Approval stuck indefinitely | Owner away/unassigned; misconfigured template | Owners, approver nodes, SLAs |
| DMS SQL Review lacks mandatory fixes | Wrong control mode/rule set or Disabled rule | Review feature and enabled rules |
| Exported file leaks raw PII | Masking disabled, wrong algorithm, approved plaintext | Ticket, field controls, watermarks |
| Operation logs show 1 day only | Flexible Management / basic mode | Control mode / retention matrix |
| Missing SQL audit events | Non-DMS path, unsupported event type, retention expired | Native DB audit, DMS logs |
| DMS cannot reach RDS | VPC/whitelist/SSL/DB account or endpoint | DMS IP ranges, TLS, native grants |
| DMS bill jumps after onboarding | Stable/Security Collaboration + Sensitive Protection | DMS Order Management |
| No DDL rollback available | Data Tracking covers DML/feature limits only | RDS backup/PITR and restore drills |

**Fast triage flow:** (1) identity & tenant → (2) instance/hosting/mode → (3) resource scope/TTL → (4) sensitive columns/metadata → (5) security rule & ticket state → (6) native DB grants/network → (7) audit/billing. Never change tenant-wide policies until you isolate the exact blocking layer.

## 33. Common Misconceptions

| Misconception | Reality |
|---|---|
| “RAM `AdministratorAccess` bypasses all DMS Query/Change controls.” | RAM, DMS roles, rules, and native DB privileges are separate layers. |
| “Security Hosting equals Security Collaboration.” | Hosting handles password-free login/resource grants; Collaboration is a mode adding rules/approvals. |
| “Enabling Hosting removes all backend DB credentials from DMS.” | Password-free is for end users; backend connections still use managed DB credentials. |
| “Flexible Management includes enterprise row-level controls by default.” | Depends on mode, hosting, and the feature matrix. |
| “Database owners always see all PII.” | Sensitive column restrictions can require separate explicit grants. |
| “`Query` permission allows `UPDATE`.” | `Query` and `Change` are distinct permissions. |
| “Holding `Change` skips approvals.” | Security rules can mandate tickets/approvals or block statements. |
| “Denying `Export` prevents downloading anything from SQLConsole.” | Result-set export is a separate exception requiring its own rule. |
| “DMS masking automatically masks direct JDBC connections.” | Masking applies through supported DMS/proxy paths, not raw DB drivers. |
| “Metadata access control replaces DB-level `GRANT`s.” | It hides resource visibility inside DMS; it never replaces native DB grants. |
| “An approved ticket guarantees the SQL is harmless.” | Still requires prechecks, business tests, affected-row bounds, and rollback plans. |
| “DMS rollback tickets replace backups.” | They cannot undo arbitrary DDL/truncation/corruption; PITR/restore is still required. |
| “Data Tracking stores every SQL forever.” | Scoped to DML, supported engines, binlog retention, and control modes. |
| “Every RAM admin is automatically a permanent DMS admin.” | Audit tenant roles, auto-initialization behavior, and explicit assignments. |
| “DMS audit logs capture every JDBC statement.” | Direct DB clients require native DB auditing. |
| “DMS retains logs 3 years across all modes by default.” | Flexible differs from paid modes, and event types/retentions vary. |
| “Data watermarks strip PII from exports.” | Watermarks aid leak tracing; masking/encryption serve different roles. |
| “Creating a new security rule enforces it immediately.” | New rules may default to Disabled; confirm enabled status and prechecks. |
| “Table-level permissions suffice for multi-tenant SaaS.” | Enforce row/tenant scoping in app/native rules plus negative tests. |
| “Disabling a DMS user revokes all other DB credentials.” | Native DB accounts and API keys need separate offboarding. |
| “15-minute instance-wide `Change` for on-call is least privilege.” | Short TTLs do not replace table/column scoping and SQL rules. |
| “DMS is free because Security Hosting is free.” | Control modes and Sensitive Data Protection carry separate paid SKUs. |
| “Expiring `Query` deletes previously downloaded CSVs.” | Revocation never erases external files; enforce full data lifecycle controls. |
| “Two approvals guarantee zero outages.” | Approvals lower risk yet never replace business correctness and monitoring. |

## 34. Self-Assessment Questions

1. What does Data Management (DMS) do, and how does it differ from DTS, DBS, and DAS?
2. Why doesn’t DMS `Query` replace native DB `SELECT GRANT`s and VPC whitelists?
3. What are DMS’s three control modes, and when should you select Security Collaboration?
4. How does Security Hosting differ from Security Collaboration?
5. When Security Hosting is disabled, at what level are permissions normally requested?
6. Why does DMS password-free logon not mean the database engine skips authentication?
7. How does a DMS Administrator differ from a DBA and a Data Owner?
8. What can an Instance Owner, Database Owner, and Table Owner grant/revoke?
9. Why does resource ownership not automatically grant plaintext access to sensitive columns?
10. How do `Query`, `Change`, and `Export` differ semantically?
11. Why can a user lacking `Export` permission still download a SQL result set from SQLConsole?
12. What does Metadata Access Control protect, and which mode enables it?
13. If DMS denies access yet a RAM user performs unexpected actions, which layers should you inspect?
14. Which fields belong in a standard JIT permission ticket?
15. How do default approvers differ between Security Collaboration and non-Security Collaboration?
16. Why assign resource owners before enabling an `Owner → DBA` approval template?
17. How do you use time-limited permissions to investigate a production incident?
18. Why can read-only `Query` SQL still harm performance or security?
19. How do SQL Review and security rules differ in purpose?
20. Will a newly created yet Disabled rule block dangerous SQL?
21. Which stages does a Data Change Ticket pass through before execution?
22. When can you not rely on DMS rollback SQL for recovery?
23. How does Data Tracking depend on MySQL binlog retention?
24. Can Sensitive Data Protection mask columns that remain unclassified or disabled?
25. Distinguish Low/Medium/High classifications and masked vs. plaintext display.
26. Does DMS masking automatically apply to direct Spring Boot JDBC queries?
27. Do DMS row permissions alone protect multi-tenant SaaS if apps use broad native credentials?
28. Why separate the DMS backend DB account from the application DB account?
29. Compare Operation Audit retention between Flexible Management and Security Collaboration per 2026 docs.
30. Which metadata fields can Sensitive Data Audit record on exports?
31. Which distinct risks do data watermarks and encryption mitigate?
32. For an `UPDATE` expecting 1 row where precheck reports 200,000, is it Go or No-Go?
33. A user transfers teams while still holding DMS ownership and native DB grants: how do you offboard them?
34. If a company needs 8 Collaboration instances + 3 Sensitive Protection for 30 days at the illustrative rates, what is the estimated DMS feature bill?
35. Why require security/FinOps review before changing production control modes?
36. When can a DMS access request be blocked even if the user knows the database name?
37. Audits reveal 2,500 PII rows downloaded via SQLConsole: which control paths must be checked?
38. How do you prove a policy is enforced using positive and negative tests?
39. When 3-year DMS retention falls short of compliance mandates, what archival paths must you check?
40. Does a proposal giving “all developers production `Query`/`Change` for convenience” satisfy least privilege?

## 35. Official Alibaba Cloud Documentation

The sources below reflect DMS 5.0 documentation published/updated in **2026**. Before production changes, verify **region, tenant, instance mode, Security Hosting, edition, feature availability, and current Console UI**; tables here are educational guidance, not deployment authorization.

1. [DMS — Control modes](https://www.alibabacloud.com/help/en/dms/product-overview/control-modes): Flexible Management, Stable Change, Security Collaboration, and feature/billing matrix.
2. [DMS — Permissions](https://www.alibabacloud.com/help/en/dms/permissions/): resource-level Query/Change/Export, row/sensitive/metadata, and RAM verification, 2026-09-02.
3. [DMS — Manage permissions](https://www.alibabacloud.com/help/en/dms/manage-permissions): ticket requests, validity, owner/DBA approvals, 2026-07-22.
4. [DMS — Manage permissions (getting started)](https://www.alibabacloud.com/help/en/dms/getting-started/manage-permissions-2): operation/owner/metadata permission categories.
5. [DMS — Security Hosting FAQ](https://www.alibabacloud.com/help/en/dms/support/security-hosting-faq): hosting vs. Security Collaboration, password-free, expiration, 2026-07-24.
6. [DMS — DMS administrator](https://www.alibabacloud.com/help/en/dms/product-overview/dms-administrator): tenant admin duties, 2026-09-22.
7. [DMS — User management](https://www.alibabacloud.com/help/en/dms/manage-users): users, role assignments, minimum admin account rule, 2026-08-07.
8. [DMS — Resource roles](https://www.alibabacloud.com/help/en/dms/product-overview/resource-roles): DBA, Instance/Database/Table Owner.
9. [DMS — Data Owner](https://www.alibabacloud.com/help/en/dms/product-overview/data-owner): grants/revocations and approval nodes.
10. [DMS — Metadata access control](https://www.alibabacloud.com/help/en/dms/getting-started/access-control): hiding unauthorized resources.
11. [DMS — Register cloud database instance](https://www.alibabacloud.com/help/en/dms/getting-started/register-an-apsaradb-instance): supported types, private endpoints, dedicated DB account, 2026-08-27.
12. [DMS — Manage database accounts](https://www.alibabacloud.com/help/en/dms/manage-user-permissions-on-mysql-databases): native MySQL/PostgreSQL/MongoDB grants, 2026-09-02.
13. [DMS — Security rules management](https://www.alibabacloud.com/help/en/dms/manage-security-rules): rule sets, checkpoints, DSL, enablement, 2026-06-02.
14. [DMS — Security rules and approvals](https://www.alibabacloud.com/help/en/dms/product-overview/security-rules): nodes/templates, SQLConsole, export/change rules, 2026-03-28.
15. [DMS — SQL Review](https://www.alibabacloud.com/help/en/dms/sql-review): SQL risks and mandatory improvements.
16. [DMS — Regular data change](https://www.alibabacloud.com/help/en/dms/getting-started/change-data): precheck, approval, execution, rollback principles.
17. [DMS — Standard data change](https://www.alibabacloud.com/help/en/dms/change-regular-data): data change tickets, approvals, and rollback, 2026-09-23.
18. [DMS — Data Tracking](https://www.alibabacloud.com/help/en/dms/data-tracking): binlog-based MySQL DML analysis and retention, 2026-08-27.
19. [DMS — Data export security rules](https://www.alibabacloud.com/help/en/dms/data-export-1): risk/row/sensitive approvals, 2026-06-20.
20. [DMS — Export data](https://www.alibabacloud.com/help/en/dms/export-data-1): database and SQL result-set ticket flows, watermarks, formats.
21. [DMS — Field sensitivity levels](https://www.alibabacloud.com/help/en/dms/product-overview/field-security-level): Low/Medium/High, masked fields.
22. [DMS — Manage sensitive data](https://www.alibabacloud.com/help/en/dms/manage-sensitive-data): column classification/permissions/masking, 2026-08-28.
23. [DMS — Masking algorithms](https://www.alibabacloud.com/help/en/dms/create-a-data-masking-algorithm): masking via DMS SQLConsole/export/secure proxy.
24. [DMS — Sensitive data audit](https://www.alibabacloud.com/help/en/dms/audit-sensitive-data): operator/operation/task auditing.
25. [DMS — Ticket management](https://www.alibabacloud.com/help/en/dms/ticket-management-1): create/view/close requests.
26. [DMS — Global configuration](https://www.alibabacloud.com/help/en/dms/configuration-management): SQL/data change policies, forced rollback statements, and settings.
27. [DMS — Billable items & pricing](https://www.alibabacloud.com/help/en/dms/product-overview/pricing): control modes, Sensitive Data Protection, quotas/subscriptions/paygo; 2026-08-24.
28. [DMS — Log on to a database](https://www.alibabacloud.com/help/en/dms/log-on-to-a-database-instance): authentication, Security Hosting, network/SSL troubleshooting.
29. [DMS — DMS policies](https://www.alibabacloud.com/help/en/dms/permission-policy): policy and permission templates (canary in 2026); do not assume GA across all accounts.
30. [DMS — Register cross-account instance](https://www.alibabacloud.com/help/en/dms/register-a-database-instance-that-is-owned-by-another-alibaba-cloud-account): centralized cross-account management.

**Conclusion:** **DMS does not replace RAM, native DB `GRANT`s, or networking**; it adds a **centralized data access and operation governance layer**. Safe operations require distinguishing **Security Hosting vs. Security Collaboration**, granting exact **resource + `Query`/`Change`/`Export` verb + duration**, enforcing **Owner/DBA/Security approvals**, enabling **masking/row/metadata controls** where genuinely supported, closing the **SQLConsole result-set export loophole**, and auditing **both DMS logs and native database logs**. The end state is a system where every production query, export, or mutation has an **owner, justification, scope, evidence trail, and recovery plan**, rather than an unmanaged list of privileged accounts.
