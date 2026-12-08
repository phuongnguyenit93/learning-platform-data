# Designing Permissions and Network Connectivity for DTS Tasks on Alibaba Cloud

When an enterprise migrates a MySQL database from a private server to **ApsaraDB RDS**, or synchronizes order data from RDS to an analytics platform, **Data Transmission Service (DTS)** must access both source and destination. A task can still fail even when hostnames and passwords are valid: DTS lacks RAM permissions to list instances, DTS IP ranges are blocked by firewalls, VPC routes are incomplete, or the database account lacks privileges to read binlogs or write tables. Conversely, opening the entire network and granting admin accounts just “to make connectivity work” creates data-exposure and unintended-modification risks.

This lesson belongs to the **Data Governance and Migration** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The context is building and operating applications on Alibaba Cloud using **VPC, ECS, RDS, OSS, RAM, VPN Gateway/CEN**, and analytics services. The focus is not merely creating a DTS task, but **designing two source–destination network paths, separating three permission layers, validating prechecks, and revoking access surfaces once finished**.

> **Scope:** Guidance is verified against Alibaba Cloud documentation updated through **November 2026**. Required permissions, network types, cross-region paths, task types, and whitelist behavior vary by **database engine, source/destination type, region, task type, and DTS edition**. IPs, CIDRs, ARNs, account IDs, passwords, instances, and domains here are **illustrative**, not real resources. Practice only on authorized lab accounts/DBs with an existing rollback plan.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish DTS **Data Migration, Data Synchronization, Change Tracking**, and when schema/full/incremental stages are required.
2. Diagram **DTS worker → source database** and **DTS worker → destination database**, avoiding the misconception that the source routes directly to the destination.
3. Choose among **Alibaba Cloud Instance, Self-managed Database on ECS, Public IP Address, Express Connect/VPN/Smart Access Gateway, CEN**, and **VPC data channel** based on topology and task type.
4. Determine when DTS **automatically adds CIDRs/SGs** versus when **firewalls, routes, and whitelists** must be configured manually without opening `0.0.0.0/0`.
5. Distinguish **RAM operator**, **AliyunDTSDefaultRole/service role**, **cross-account AssumeRole**, and **database username/SQL grants**.
6. Grant **least-privilege source rights** for schema/full/incremental migration and **destination rights** sufficient to create/update data, tailored to MySQL/PostgreSQL.
7. Design **TLS, secret rotation, database log retention, data classification, masking**, and access auditing.
8. Execute **connectivity tests, DTS precheck, sync latency checks, data reconciliation**, and safe cutover/cleanup.
9. Troubleshoot **DTS-002010, Abnormal.RamCheckUserRole, AccessDenied, binlog missing, and replication lag** without over-privileging accounts.

## 2. Three Permission Layers Plus One Network Layer

Every DTS task must answer **four separate questions**:

1. **Control plane:** Who is authorized to create/edit/delete DTS tasks, view RDS/ECS metadata, and grant service roles?
2. **Service identity:** Is DTS permitted to access cloud resource descriptors/metadata via a **RAM service role** or **cross-account RAM role**?
3. **Network/data plane:** Can DTS workers reach the **source/destination** IP and port through routes, firewalls, SGs, and whitelists?
4. **Database identity:** Is the configured DTS DB account allowed to **SELECT, read replication logs, CREATE/INSERT/UPDATE/DELETE, or execute DDL** per stage and scope?

~~~mermaid
flowchart LR
  OP["Operator / CI"] --> RAM["RAM user / role"]
  RAM --> API["DTS Console / OpenAPI"]
  API --> SVC["AliyunDTSDefaultRole / cross-account role"]
  SVC -. "Cloud resource metadata" .-> META["RDS/ECS/Network APIs"]
  API --> WORK["DTS workers"]
  WORK --> NETS{"Network source"}
  NETS --> SRC["Source DB"]
  WORK --> NETD{"Network destination"}
  NETD --> DST["Destination DB"]
  US["Source DB account"] -. "SQL/replication grants" .-> SRC
  UD["Destination DB account"] -. "SQL write/DDL grants" .-> DST
  TLS["TLS per connection"] -. "Encryption" .-> NETS
  TLS -. "Encryption" .-> NETD
~~~

**One permission never substitutes for another:** a RAM role can read RDS metadata yet lacks SQL `SELECT` access; a valid DB password still fails if **a whitelist blocks TCP**; successful TCP connectivity still fails incremental sync after full load if replication privileges are missing.

### 2.1 Quick Reference Table

| Layer | Configured Where? | Example | Missing Symptom |
| --- | --- | --- | --- |
| Operator RAM | RAM + DTS task access policy | Permission to create/view tasks | Console API `AccessDenied` |
| Service identity RAM | `AliyunDTSDefaultRole` + `AliyunDTSRolePolicy` | List RDS/ECS instances during setup | `Abnormal.RamCheckUserRole` |
| Cross-account RAM | RAM role and trust policy in DB-owning account | AssumeRole to list instance in another account | Cannot list/select cross-account resource |
| Network/firewall | VPC, SG, database whitelist, IDC firewall | DTS CIDR → TCP 3306 | Timeout / connection refused / precheck fail |
| SQL authentication | DB user/password/TLS | `dts_source`, `dts_target` | Access denied, authentication failed |
| SQL authorization | GRANT/roles per source/destination/stage | SELECT/REPLICATION/INSERT/DDL | Permission denied / precheck grant fail |

## 3. What Work Does DTS Perform?

### 3.1 Task Categories

| DTS Capability | Meaning | Example |
| --- | --- | --- |
| **Data Migration** | Moves schema/full/incremental data via a cutover workflow | Self-managed MySQL → RDS MySQL |
| **Data Synchronization** | Continuously syncs source to destination, supporting one-way/two-way on eligible pairs | RDS → RDS/PolarDB/analytics |
| **Change Tracking / Data Subscription** | Emits change events for custom SDK/endpoint consumers | Audit/CDC → downstream consumer |
| **Data Verification** | Compares full/incremental data to surface discrepancies | Post-full-sync check |

**Do not assume every source–destination pair supports all four modes.** For instance, the **Public IP Address** access method may support **migration** yet **not** **data synchronization** for MySQL in certain configuration paths. Verify the **database type × task type × engine version × region** support matrix.

### 3.2 Schema, Full, and Incremental

~~~mermaid
flowchart LR
  A["Schema migration/sync"] --> B["Full data load"]
  B --> C["Incremental catch-up (CDC/binlog/WAL)"]
  C --> D["Data verification"]
  D --> E["Cutover / continue sync"]
  SOURCE["Source application writes"] --> LOG["MySQL binlog / PostgreSQL WAL"]
  LOG --> C
~~~

- **Schema:** creates or synchronizes supported DDL/database objects; may require `CREATE`/`ALTER` on target.
- **Full:** reads existing records and loads them into the target; raises **CPU, IOPS, network, and read/write QPS**.
- **Incremental:** captures post-snapshot mutations from binlog/WAL and applies them to the target. Available only when source/target support it and log retention/privileges are configured.
- **Verification:** checks counts, hashes/samples, or DTS verification tools as needed; a passing precheck **does not prove data matches**.

**Do not assume full-only = zero downtime.** If the app keeps writing to the source while the snapshot completes, new records are missing at the destination unless incremental catch-up or explicit downtime is used. In one-way migration, avoid dual-writing to both systems without a conflict design.

### 3.3 Source Does Not Need Direct Connectivity to Destination

DTS acts as an **intermediary broker able to reach both databases**. Usually you do not need direct **source VPC ↔ destination VPC** routing solely for DTS sync. However, each leg (**DTS → source** and **DTS → destination**) must match the chosen access method, firewall, SG, and regional rules. In some cross-region migrations, the source leg **may traverse the public network** per task guidance even when both DBs sit on Alibaba Cloud; never assume every DTS path is private.

## 4. Network Topology: Picking the Right Access Method

### 4.1 Access Method Matrix

| Access Method | Typical Source or Destination | How Network Opens | Permissions / Items to Verify |
| --- | --- | --- | --- |
| **Alibaba Cloud Instance** | Managed RDS, PolarDB, MongoDB | DTS uses service integration, usually **auto-adding DTS CIDRs to DB whitelist** | Exact instance ID, region, service role, cross-region exceptions |
| **Self-managed Database on ECS** | MySQL/PostgreSQL on ECS | DTS usually auto-adds rules to the selected **ECS SG** | Host OS firewall must still allow; multi-node cluster exceptions |
| **Public IP Address** | Self-managed/on-premises/other cloud with public endpoint | Public routing; allow **exact DTS public IP CIDRs** in firewall | Only when **task/database type** supports it; TLS + exposure review |
| **Express Connect / VPN Gateway / SAG** | IDC privately connected to Alibaba VPC | Private routes, ENI/VPC data channel if eligible | vSwitch/zone, CIDRs, on-prem firewall, SG |
| **CEN** | IDC/VPC networks linked via Cloud Enterprise Network | Cloud-service CIDRs/routes/attachments per integration | Route propagation, non-overlapping CIDRs, firewalls |
| **Database Gateway** | Databases reachable only via gateway/agent | Product-specific gateway connectivity | Agent health, region, policy, latency |

**This table guides selection, not a guarantee every database or edition supports every access method.** Console labels/screens differ between the new and classic UIs. See [Whitelist DTS server IP addresses](https://www.alibabacloud.com/help/en/dts/user-guide/add-the-cidr-blocks-of-dts-servers-to-the-security-settings-of-on-premises-databases) (10/2026) and [DTS FAQ](https://www.alibabacloud.com/help/en/dts/faq).

### 4.2 Scenario A — RDS MySQL to RDS MySQL, Same Region

~~~mermaid
flowchart LR
  subgraph A["Source VPC — ap-southeast-1"]
    S["Private RDS MySQL source"]
  end
  D["DTS managed workers"] -->|Source leg via Alibaba Cloud Instance| S
  D -->|Target leg via Alibaba Cloud Instance| T
  subgraph B["Target VPC — ap-southeast-1"]
    T["Private RDS MySQL target"]
  end
  META["RAM default role"] -. "Resource discovery" .-> D
~~~

No RDS public endpoint is needed for a typical **same-region** setup. DTS handles integrated CIDRs under Alibaba Cloud Instance; you must still verify actual whitelists, DB credentials, and **precheck**. Some DTS-created RDS whitelist entries persist after task completion and must be cleaned up when no task depends on them.

### 4.3 Scenario B — Self-Managed MySQL on ECS

~~~text
DTS → ECS private/selected access → host firewall → mysqld:3306
                                    │
                         DTS-managed ECS SG rules
                                    │
                            MySQL user grants
~~~

Under **Self-managed Database on ECS**, DTS can automatically add rules to the ECS security group, yet this **does not bypass host firewalls, MySQL `bind-address`, SQL `user@host`, or sibling nodes**. For multi-node ECS clusters (Kafka/Redis/Doris), docs warn DTS may configure the SG only on the first node; remaining nodes require manual configuration.

### 4.4 Scenario C — IDC or External Cloud

~~~mermaid
flowchart LR
  DTS["DTS managed worker"] --> PRIVATE["VPN / Express Connect / CEN / VPC data channel"]
  DTS --> PUB["Public endpoint if supported by task type"]
  PRIVATE --> FW["IDC firewall + routing"]
  PUB --> FW
  FW --> DB["Self-managed MySQL/PostgreSQL"]
  DB --> SQL["Database authentication/replication privilege"]
~~~

Over a **public** path, use a hardened public endpoint, TLS, static routing, and an allowlist of **DTS CIDRs for the exact region/access method**. Over a **private** path, configure routes to on-prem subnets plus return routes; using a VPC data channel substitutes ENI/vSwitch CIDRs in place of a broad DTS IP list. Never fall back to Public IP Address merely because VPN setup is unfinished without security sign-off.

## 5. DTS Whitelists: Automatic, Manual, and Access Lifecycle

### 5.1 When Does DTS Auto-Add IPs to RDS?

Per **DTS whitelist** documentation updated **2026-10-12**:

- **Alibaba Cloud Instance:** for supported engines like **RDS, PolarDB, MongoDB**, DTS generally **auto-adds DTS server CIDR blocks to the database whitelist**.
- **Self-managed Database on ECS:** DTS generally auto-configures the relevant **ECS security group**; still verify OS/DB firewalls and additional cluster nodes.
- **Public IP Address, Express Connect/VPN/SAG, CEN:** usually require **manually adding DTS CIDRs** to firewalls/DB allowlists, or configuring a **VPC data channel** as appropriate.
- **Exceptions:** MaxCompute, OceanBase, cross-border/cross-region migrations, special managed-DB connection types, or other products follow dedicated workflows. Never generalize “automatic” behavior from domestic same-region tasks to all cross-region paths.

**Auto-added access does not mean timely auto-revocation.** After stopping/releasing a task, audit DTS whitelist groups and DTS-created SG rules. Remove them when no task depends on them; keep them if sibling tasks share them. Auto-applied rules also drift from IaC baselines, so log them in the change register.

### 5.2 Locating Exact CIDRs

Never copy random IP blocks from blog posts or old logs:

1. Open Alibaba Cloud’s [Whitelist DTS server IP addresses](https://www.alibabacloud.com/help/en/dts/user-guide/add-the-cidr-blocks-of-dts-servers-to-the-security-settings-of-on-premises-databases).
2. Choose the **DTS region used by the task**, not just the source DB region.
3. Choose the exact **access method** (public, Express Connect/VPN/SAG, or CEN); ranges differ per method.
4. Copy the **published CIDRs for that exact combination**, logging **check date, doc version, and approver**.
5. Open only the required **TCP database port** (e.g., **3306 MySQL** or **5432 PostgreSQL**) in the necessary direction.
6. Run connectivity/precheck; avoid removing existing whitelists while live tasks run.
7. Schedule periodic **CIDR reviews**: provider DTS worker ranges can expand as nodes are added.

**Never hardcode a specific CIDR list in study materials as “valid forever.”** DTS ranges are lengthy, region-specific, and evolving; administrators must pull live ranges from official docs during change tickets or automated checks.

### 5.3 DTS CIDRs vs. Application CIDRs

| Client Type | Who Opens TCP to DB? | IPs to Allow |
| --- | --- | --- |
| Spring Boot ECS/ACK → RDS | **ECS/App Pod** | ECS private IP, ACK node/Pod source IP per CNI |
| DTS → RDS | **DTS worker** | DTS CIDRs (auto or manual depending on method) |
| Bastion/DMS → RDS | **Admin service/client** | Bastion private IP or official DMS IP group |
| DTS VPC data channel → IDC | **ENIs in chosen vSwitches** | ENI vSwitch CIDRs per docs |
| Public migration → self-managed DB | **DTS public egress** | Published public DTS CIDRs for exact region |

**If the ECS app reaches RDS while DTS PreCheck fails**, that does not prove the password is wrong. RDS may whitelist only the ECS app CIDR and lack **DTS CIDRs**. Conversely, DTS connecting successfully does not guarantee ECS apps can connect.

### 5.4 Minimal Firewall Rules

Illustrative policy ticket, **not real firewall commands**:

~~~yaml
# Network access request — simulated for an IDC database.
change_id: CHG-DTS-2026-001
direction: ingress_to_database
source: "DTS_CIDR_SET_FROM_OFFICIAL_DOC_FOR_SELECTED_REGION_AND_METHOD"
destination: "10.52.8.15/32"
protocol: TCP
port: 3306
transport: "Private VPN with TLS"
valid_from: "2026-11-29"
valid_until: "2026-12-15"
owner: data-platform
approval: [network, security, dba]
rollback: "Remove approved DTS-specific entries only after validation"
~~~

Behind **stateful firewalls**, return traffic is tracked automatically; on stateless firewalls/ACLs, allow **ephemeral return ports** and valid routes. A VPC network ACL evaluated before an SG can still block traffic. Never disable host firewalls entirely to get past precheck.

### 5.5 Why Never Use 0.0.0.0/0?

**`0.0.0.0/0`** in a DB whitelist or Internet-facing SG exposes the database port to untrusted sources, inviting port scans, brute-force attacks, and exploit attempts. Restrict to **exact DTS CIDRs** and close them after migration. Even behind passwords and TLS, a public endpoint expands the attack surface.

**Technical exception to distinguish:** the **DTS VPC data channel** uses a service-created **SG named `DTS_VPCNAT`**, documented with an inbound `0.0.0.0/0` rule for **internal ENI communication**. Never attach this SG to other resources, and **never edit/delete DTS-managed rules**, or tasks break. This **never justifies putting `0.0.0.0/0` in your database SG/whitelist**; the roles are completely different.

## 6. VPC Data Channel: PrivateLink and ENIs for DTS

Per the **VPC data channel** guide (2026-07-09), for **IDC links over Express Connect, VPN Gateway, or Smart Access Gateway** where the DB type and region qualify, DTS establishes a **PrivateLink**-based data channel:

1. DTS checks/enables PrivateLink based on prerequisites and account permissions.
2. Operators specify **two vSwitches across two zones** (primary/secondary) inside a VPC connected to the IDC.
3. DTS provisions **two Elastic Network Interfaces (ENIs)**, each with a private IP, inside those vSwitches.
4. DTS does not create new vSwitches or alter user route tables; **enterprise network teams manage IDC routes**.
5. DTS creates the managed **`DTS_VPCNAT`** SG for the data channel; never share it with ECS/ACK workloads.
6. The IDC database need only allow the **ENI vSwitch CIDRs** per docs rather than a long list of DTS server CIDRs.

~~~mermaid
flowchart LR
  WORK["DTS workers"] --> LINK["PrivateLink / VPC data channel"]
  subgraph VPC["Selected VPC"]
    LINK --> E1["ENI in vSwitch Zone A"]
    LINK --> E2["ENI in vSwitch Zone B"]
    E1 --> ROUTE["VPN / Express Connect routing"]
    E2 --> ROUTE
  end
  ROUTE --> FW["IDC firewall: allow vSwitch CIDRs"]
  FW --> DB["On-prem DB private IP:3306"]
~~~

### 6.1 Why Two Zones?

Dual ENIs provide redundant network access points and eliminate single-AZ dependency. Both **vSwitches need free IPs in two zones**, routes/firewall rules to the IDC for both CIDRs, private DNS/DB endpoints, and adequate bandwidth. A channel consumes **at least two IP addresses** and can be reused by tasks sharing that vSwitch pair in the VPC. Per current docs, **VPC data channel itself carries no separate fee**, though **VPN/Express Connect, egress, and underlying network resources still bill**.

### 6.2 VPC Data Channel Does Not Auto-Fix Routing

If connectivity testing fails, check separately:

- Were DTS/PrivateLink/ENIs created?
- Do the **vSwitch CIDRs** have routes to the IDC via VPN Gateway/Express Connect?
- Are **return routes from IDC back to both vSwitch CIDRs** configured?
- Does the IDC firewall permit TCP 3306/5432 from both vSwitches?
- Does the on-prem DB **bind/listen** on the private IP/port rather than only `127.0.0.1`?
- Do **overlapping** private CIDRs make routing ambiguous?
- Do VPC or IDC ACLs/SGs drop traffic or dynamic return ports?

Docs suggest troubleshooting by launching a **test ECS inside the same vSwitch as the DTS ENI** and testing with a DB client. **The test ECS IP differs from the ENI IP**, yet validates the equivalent route and firewall path; still confirm the whitelist covers the **ENI/vSwitch CIDR**.

### 6.3 Do Not Apply VPC Data Channels Everywhere

VPC data channels apply only to published **database type + region + Access Method** combinations. Docs require two vSwitches and channel creation for Express Connect/VPN/SAG in supported regions; **CEN** follows its own cloud-service CIDR configuration rather than the same flow. For **Alibaba Cloud Instance**, DTS typically handles service integration and whitelisting directly without manual PrivateLink channel setup.

## 7. Cross-Region and Cross-Account: Two Independent Dimensions

**Cross-region** changes network paths, latency, and data residency rules; **cross-account** primarily adds RAM authorization/trust and resource visibility. A task can be same-region cross-account, or same-account cross-region.

### 7.1 Scenarios to Distinguish

| Scenario | Extra Requirement | Do Not Assume |
| --- | --- | --- |
| Same account, same region | Instance IDs, role, DB grants, DTS network access | App VPC CIDR covers DTS workers |
| Same account, cross-region migration | Network path, public/private constraints, DTS CIDRs, TLS, egress | Cross-region migration always stays private |
| Cross-account, same region | Cross-account RAM role/trust + DB grants + network | Having the role grants DB SELECT |
| Cross-account, cross-region | Both sets combined, plus data sovereignty review | Both RDS instances always need direct VPC peering |
| IDC → Alibaba RDS | IDC routes/firewalls + DTS method + DB privileges | Inbound on-prem rules suffice without return routes |

Per the DTS FAQ (2026), **same-region migration** between ECS/RDS typically traverses internal networks, whereas **cross-region migration** may use the **public network toward the source** and a private link toward the destination RDS. **Synchronization** can use internal links; exact behavior depends on instance/network/task type. Always rely on the **actual Access Method in the DTS Console**, never inferring from “same/different account.”

### 7.2 Cross-Account Does Not Necessarily Require VPC Peering

Across many cross-account **Alibaba Cloud Instance** tasks, DTS accesses peer-account resources via **RAM role trust** without requiring prior VPC peering between the two VPCs. Still, DTS workers must reach each DB via its integration path. Notably, when choosing **Express Connect/VPN/SAG** in another account, extra fields appear for **Alibaba Cloud Account, RAM Role Name, internal IP, and port**, with dedicated networking steps.

### 7.3 Factors Beyond Routing

- **Regulatory/data residency:** confirm laws, customer contracts, and policies permit cross-region or cross-border data movement.
- **Latency:** full load is bounded by source/target speeds and bandwidth; incremental lag spikes on write bursts.
- **Costs:** cross-region/public transfer can incur charges even when DTS compute stays unchanged.
- **Cutover:** final backlog must drain near 0 and source writes must be controlled before switching the app.
- **DR:** a DTS task does not replace an RPO/RTO plan, backups/restore, or application failover.

## 8. RAM: Operators, Default Service Roles, and Admin Privileges

### 8.1 Which RAM Identity Does What?

| Identity / Policy | Purpose | Assign To |
| --- | --- | --- |
| **`AliyunDTSFullAccess`** | Create/purchase/edit/manage DTS instances/tasks | Only authorized operators/CI needing deploy rights, least privilege |
| **`AliyunDTSReadOnlyAccess`** | View DTS task info | Read-only auditors / SREs |
| **`AliyunDTSDefaultRole`** | Service role allowing DTS to inspect cloud resources | DTS service, never application accounts |
| **`AliyunDTSRolePolicy`** | System policy for DTS default/cross-account roles per docs | **Designated service roles only**; never attach to random app users |
| **`AliyunServiceRoleForDTS`** | Service-linked role for DTS where required by features | Managed by DTS service; do not edit manually |
| **Database `dts_src`/`dts_dst`** | SQL logins and permissions | DTS task connection fields |

**`AliyunDTSFullAccess` grants broad DTS administration**; prefer **custom RAM policies/resource scopes** where supported and maintainable. Never expect ReadOnly access to configure or edit tasks.

### 8.2 Setting Up the Default Service Role

The **Grant DTS permissions to access cloud resources** guide updated **2026-06-20** specifies that first-time DTS usage requires **`AliyunDTSDefaultRole`** with **`AliyunDTSRolePolicy`**, typically granted via approved **RAM Quick Authorization**. To verify:

1. In RAM → Roles, locate **`AliyunDTSDefaultRole`**.
2. **Trust Policy** must list the service principal **`dts.aliyuncs.com`**.
3. **Permissions** must attach **`AliyunDTSRolePolicy`**.
4. Confirm the task operator holds RAM permissions to list/select RDS/ECS resources in the DTS Console.
5. On **`Abnormal.RamCheckUserRole`**, fix trust/policy before touching DB firewalls.

~~~json
{
  "auditExample": "not-a-live-RAM-policy",
  "roleName": "AliyunDTSDefaultRole",
  "trustedService": "dts.aliyuncs.com",
  "expectedPolicy": "AliyunDTSRolePolicy",
  "validation": "Trust principal and attached policy verified"
}
~~~

This is an **illustrative JSON checklist**, not a live RAM trust policy to paste verbatim. Official docs provide the **exact JSON policy and workflow**; never overwrite production trust policies with abbreviated samples. Bootstrapping service roles requires an authorized administrator—never embed root AccessKeys in scripts.

### 8.3 Separating Operators from SQL Privileges

A RAM user holding `AliyunDTSFullAccess` **does not automatically have MySQL/PostgreSQL passwords**. DTS still requires **DB username/password or engine auth** per endpoint. Conversely, a DB account with `SELECT`/`REPLICATION` **cannot stop a DTS task**. Audit both planes simultaneously.

## 9. Cross-Account RAM AssumeRole: Who Authorizes Whom?

A **cross-account DTS task** runs in a task-managing account different from the account owning one or both databases. The **resource-owning account** creates a **RAM role** trusting the task-creating account, attaches the required DTS policy, and enters the **Alibaba Cloud Account and RAM Role Name** in the cross-account endpoint configuration.

### 9.1 Three Scenarios

| Task Created In | Source DB In | Target DB In | Account Creating Cross-Account Role |
| --- | --- | --- | --- |
| Account B | Account A | Account B | **A**, allowing task account B to assume role |
| Account A | Account A | Account B | **B**, allowing task account A to assume role |
| Account C | Account A | Account B | **A and B**, allowing task account C to assume roles |

Same account across different VPCs **does not require a cross-account RAM role**. Sharing the same VPC IP range likewise does not remove RAM authorization when DBs live in separate accounts.

### 9.2 Approved Workflow

1. Confirm account IDs for **task creator, source owner, and destination owner**, alongside instance IDs, regions, task type, and network methods.
2. Each cross-account DB owner creates a **dedicated DTS RAM Role**, e.g., `ram-for-dts-orders`.
3. Set the **trusted principal** to the exact task-creating account per the [cross-account DTS guide](https://www.alibabacloud.com/help/en/dts/user-guide/configure-ram-authorization-for-cross-account-data-migration-and-synchronization).
4. Attach **`AliyunDTSRolePolicy`** per docs or a tested custom minimal policy; **never grant this policy to unrelated app Pods or users**.
5. Verify trust policies avoid wildcard account principals and roles aren't shared across untrusted tenants.
6. In DTS, select **Replicate Data Across Alibaba Cloud Accounts = Yes** for the endpoint and enter **Alibaba Cloud Account** and **RAM Role Name**.
7. Test resource discovery and PreCheck; monitor ActionTrail/STS `AssumeRole` logs per account/role.
8. Upon task completion, verify no sibling tasks rely on the role before revoking trust/deleting it.

**Some bootstrap steps require logging into the resource-owning account** per docs; handle them via authorized admins and change approvals, never storing root AccessKeys in CI or code. Cross-account roles solve **cloud resource access** only—they grant zero SQL privileges.

### 9.3 Two Common Design Mistakes

- Configuring role trust while **forgetting database user/password**: DTS lists the RDS instance yet SQL login fails.
- Adding source IPs to a whitelist without a cross-account RAM role: TCP may work, yet Console/DTS cannot query cloud resource metadata.

## 10. Source and Destination SQL Privileges by Stage

**Provision two separate database principals for DTS source and destination**, never reusing the application account or permanent admin accounts. Source focuses on `SELECT`/CDC; destination needs DML and DDL scoped strictly to migrated objects.

### 10.1 Baseline Privilege Matrix

| Engine / Stage | Source DB Principal | Destination DB Principal |
| --- | --- | --- |
| **Self-managed MySQL schema/full** | `SELECT` on objects; `SHOW VIEW` if views exist | `INSERT/UPDATE/DELETE` and `CREATE/ALTER/INDEX` for schema migration |
| **Self-managed MySQL incremental** | `SELECT` + `REPLICATION CLIENT` + `REPLICATION SLAVE`/`REPLICA` + `SHOW VIEW` + heartbeat `CREATE` per docs | DML; DDL apply privileges if DDL sync enabled |
| **RDS MySQL** | DTS managed integration generally uses object read per guide | Read/write and schema privileges per task |
| **RDS PostgreSQL full** | `SELECT` on tables, `USAGE/CONNECT` on schema | DML and matching schema privileges |
| **RDS PostgreSQL incremental** | DTS may require a **privileged DB owner** | Target privileges per DDL/DML types |
| **Self-managed PostgreSQL incremental** | DTS docs may require source **superuser** | Apply privileges per task support matrix |

This table is an **assessment framework, not a copy-paste grant script**. Read the detailed matrices for [data migration](https://www.alibabacloud.com/help/en/dts/user-guide/prepare-the-database-accounts-for-data-migration) and [data synchronization](https://www.alibabacloud.com/help/en/dts/user-guide/prepare-the-database-accounts-for-data-synchronization). One-way/two-way mode, engine version, and account type change exact requirements.

### 10.2 Elevated Privileges Allowed Only When Mandatory

- **MySQL incremental** reads binlogs and sometimes needs **`CREATE`/heartbeat database** rights to track log positions/latency. Docs mention databases named **`dts`** or **`test`** depending on the task; never arbitrarily drop heartbeat tables while tasks run.
- **PostgreSQL incremental** faces logical replication/WAL constraints; RDS may require privileged owners and self-managed may require superuser. When no least-privilege alternative exists, log an **approved, time-bound, audited exception and revocation plan**.
- **Two-way synchronization** requires write and loop-prevention privileges **on both sides**, plus conflict strategies; never turn one-way into two-way simply by loosening grants.
- Migrating accounts, system tables, stored functions/triggers, or special DDL requires extra grants. Restrict **exact object scope** rather than granting permanent global admin.

**Never treat `GRANT ALL ON *.*` as a default precheck fix**, even if some troubleshooting pages show it. Start from the exact error and task prerequisites, expanding scope minimally; if global rights are genuinely unavoidable, manage them as a privileged exception.

### 10.3 MySQL Source: Full-Only Lab

Example on a **self-managed MySQL lab** with proper host scoping:

~~~sql
-- Run as an authorized DB admin on the lab database.
GRANT SELECT
ON orders_demo.*
TO 'dts_source'@'%';

GRANT SHOW VIEW
ON orders_demo.*
TO 'dts_source'@'%';

SHOW GRANTS FOR 'dts_source'@'%';
~~~

**Host-part `'%'` does not replace RDS/DTS CIDR whitelists**; it is strictly MySQL user@host matching. In production, verify the source IP seen by DTS, enforce TLS, strong passwords, and existing accounts—never open public ports merely because a user carries a wildcard host.

### 10.4 MySQL Incremental: Replication Privileges

~~~sql
-- Illustrative replication privileges for many MySQL DTS connectors.
-- Run ONLY if confirmed required by DTS/engine version and DBA.
GRANT REPLICATION CLIENT, REPLICATION SLAVE
ON *.* TO 'dts_source'@'%';

SHOW GRANTS FOR 'dts_source'@'%';
~~~

**`REPLICATION SLAVE`** is the traditional privilege name in many MySQL versions; newer versions introduce **`REPLICATION REPLICA`** equivalents. DTS may need **`CREATE` for heartbeat tables**; never add `CREATE ON *.*` without scoping the exact database. For **RDS MySQL**, source privilege rules may differ from self-managed due to managed integration.

### 10.5 MySQL Destination: Separating DML and Schema Migration

~~~sql
-- Lab destination MySQL where orders_demo_target already exists.
-- Needed only if DTS performs Full/Incremental DML on pre-created tables.
GRANT SELECT, INSERT, UPDATE, DELETE
ON orders_demo_target.*
TO 'dts_target'@'%';

-- For Schema Migration, add after DDL review:
GRANT CREATE, ALTER, INDEX
ON orders_demo_target.*
TO 'dts_target'@'%';

SHOW GRANTS FOR 'dts_target'@'%';
~~~

Some schema migrations require `DROP`, `VIEW`, `TRIGGER`, or `ROUTINE` privileges beyond this list. **Do not grant them if the task does not need them.** If the target database does not exist yet, pre-create it per the guide before precheck or pick a supported DTS option; DTS does not auto-create databases on every engine.

### 10.6 PostgreSQL Full Snapshot and Schema Privileges

~~~sql
-- Example only: run on PostgreSQL LAB where roles/schemas exist.
GRANT CONNECT ON DATABASE orders_demo TO dts_source_pg;
GRANT USAGE ON SCHEMA public TO dts_source_pg;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO dts_source_pg;

-- Configure only if the exact owner creates future tables:
ALTER DEFAULT PRIVILEGES FOR ROLE orders_owner
IN SCHEMA public GRANT SELECT ON TABLES TO dts_source_pg;
~~~

These grants **do not suffice for PostgreSQL incremental replication** if DTS requires privileged owner/superuser rights for that version/task. Separate target `CREATE`/DDL rights from source `SELECT` rights. Verify ownership and grants on the **exact database and schema**.

### 10.7 Auditing and Revoking Database Accounts

- Create distinct **`dts_source`** and **`dts_target`** accounts with unique passwords, never shared with `orders_app`.
- Record **owner, task ID, source/target engine, grants, deadline, rotation policy, and revocation plan**.
- Any expansion of replication/DDL grants requires change approval.
- Once the task ends and the verification/failback window closes, disable/revoke accounts; **never revoke while the incremental stream is still running**.

## 11. TLS, Secrets, and Protecting Data in Transit

### 11.1 Private Routing Does Not Automatically Guarantee Encryption

DTS supports **Encryption: Non-encrypted or SSL-encrypted** for many database connection types. For **RDS for MySQL**, enable SSL on RDS before selecting **SSL-encrypted** in DTS. Verify encryption **independently for source and destination**—never assume HTTPS Console access encrypts DB traffic.

| Control | Design Requirement |
| --- | --- |
| Database TLS | DB listens and accepts TLS; DTS task selects SSL-encrypted if supported |
| Certificate/CA | Use valid CAs and hostname/certificate verification per connector |
| Authentication | Dedicated source/target DB users with strong passwords |
| Secrets | Never store in Git, CLI history, CI logs, screenshots, tickets, or email |
| Credential rotation | Scheduled DTS connection updates; account for task pause/restart |
| Encryption at rest | Enable KMS/at-rest encryption per DB/OSS edition as needed |
| Data minimization | Select only approved databases/tables/columns |
| Retention | Sufficient binlog/WAL retention; back up both source and target pre-cutover |

Per [Manage database connections in DTS](https://www.alibabacloud.com/help/en/dts/user-guide/database-connection-management) (2026), choosing **SSL-encrypted** requires configuring DB SSL beforehand. Never disable certificate verification to pass PreCheck; fix root CAs, hostnames, and connector versions, or escalate technical limitations to DBA/Security.

### 11.2 Database Password Rotation While a Task Runs

[DTS-related questions](https://www.alibabacloud.com/help/en/dts/support/dts-related-questions) updated **09/2026** warns that rotating source/destination passwords can cause DTS to **error and stop**. Safe procedure:

1. Schedule rotation and list all task IDs/owners sharing the DB account.
2. Generate/update the credential in the secret store per policy.
3. Update the **DTS connection credential** via Basic Information / Change Password per task docs.
4. Run **PreCheck/connection test**, restart any failed module if needed, and monitor incremental lag.
5. Revoke the old password/account only after all dependent tasks stabilize.

**Never rotate DB passwords mid-peak without coordinating active DTS tasks**; impact extends beyond a dropped connection to **CDC lag and binlog retention risk**.

### 11.3 Security and Data Governance Rules

- Classify data (transactional, PII, payment, health, proprietary) and verify which accounts/regions are permitted to hold it.
- If **masking/tokenization/column filtering** is required, verify DTS ETL support and key/referential integrity before enabling.
- Never treat replication as backup: accidental `DELETE`/`UPDATE` on source replicates to target.
- Maintain **RDS backups/PITR**, binlogs/WAL, and an application rollback plan.
- Enable ActionTrail for RAM/resource changes and DB auditing for DB users; DTS logs do not replace full SQL audit trails.
- Cross-border/cross-region transfers require prior approval covering **data residency**, egress, and encryption.

## 12. Pre-Check Design: Network Access Matrix

Before creating a DTS task, document **both legs**, not just the source.

| Attribute | Source | Destination |
| --- | --- | --- |
| Owner account | Account A | Account B |
| Region | `ap-southeast-1` | `ap-southeast-1` |
| Engine/version | Self-managed MySQL 8.x | RDS MySQL 8.x |
| Access Method | Self-managed Database on ECS | Alibaba Cloud Instance |
| Host/Instance ID | ECS ID + DB private IP | RDS Instance ID |
| Port | TCP 3306 | TCP 3306 |
| Network | VPC A/SG/host firewall | VPC B/managed DTS whitelist |
| DTS source CIDR | ECS SG auto rule; verify manually | RDS whitelist auto rule; verify |
| RAM | DTS default role + ECS metadata | DTS default role + RDS metadata |
| DB account | `dts_source`, SELECT + replication | `dts_target`, DML/DDL per task |
| TLS | DB SSL + DTS SSL-encrypted | RDS SSL + DTS SSL-encrypted |
| Log retention | Binlog > projected downtime + backlog | Backups/restore, target metrics |
| Owner | Source DBA | Destination DBA |

This is an **illustrative matrix**—adapt it to reality. If the source sits **on-prem** over **VPN/Express Connect**, replace ECS SG with vSwitch ENI CIDRs, IDC firewalls, routes, and the IDC DB address. Cross-region/cross-account adds cross-account roles, public/private paths, and egress controls.

### 12.1 10-Question Preflight

1. Is the **engine/version → engine/version** pair supported by DTS for the desired task type?
2. Are **source/destination Access Methods** right, or does one leg require Public IP Address unsupported by sync?
3. Are the **DTS service role** and cross-account roles/trusts properly configured?
4. Are VPC/vSwitch/routes and DB endpoints/ports verified?
5. Are ECS SGs, host firewalls, DB whitelists, and source CIDRs exact for **each leg**?
6. Does the DB listen on the right private/public interface, and is `user@host` compatible?
7. Does the source DB have **binlog/WAL, retention, and replication privileges** for incremental sync?
8. Are target databases/schemas/tables, grants, disk/quotas, and backups ready?
9. Have Security approved TLS/certificates/secrets and data classification?
10. Are monitoring, cost budgets, change windows, failback plans, and network cleanup owners assigned?

### 12.2 Read-Only Verification Commands from the Right Network

~~~bash
# Run ONLY on an authorized bastion/lab ECS inside the target topology.
# Endpoints/ports are placeholders, not real hostnames.
nslookup <SOURCE_DB_HOST>
nslookup <TARGET_DB_HOST>
nc -vz <SOURCE_DB_HOST> 3306
nc -vz <TARGET_DB_HOST> 3306
~~~

**A TCP test from a bastion proves bastion → DB only**, not **DTS worker → DB**. VPC data channels allow launching an ECS in the same vSwitch to test routing, yet DTS precheck remains the authoritative verification of DTS's own path. Never pass DB passwords directly on command lines.

### 12.3 MySQL Health and Binlog Prerequisites

~~~sql
-- Source MySQL lab: read-only metadata commands.
SHOW VARIABLES LIKE 'log_bin';
SHOW VARIABLES LIKE 'binlog_format';
SHOW VARIABLES LIKE 'binlog_row_image';
SHOW VARIABLES LIKE 'server_id';
SHOW VARIABLES LIKE 'binlog_expire_logs_seconds';
SHOW BINARY LOGS;

-- Check active user privileges:
SHOW GRANTS FOR CURRENT_USER();

-- Check current engine version against docs.
SELECT VERSION();
~~~

Many MySQL DTS incremental scenarios require **binary logging enabled**, **ROW format**, and sufficient row image/log retention per connector rules. Never change production binlog settings from examples without analyzing replication, HA, backups, and log volume. High write rates can purge binlogs before DTS finishes catching up if retention is too short.

### 12.4 PostgreSQL: WAL and Replication Slots

For PostgreSQL logical change tracking, check **`wal_level`, replication slots, `max_replication_slots`, `max_wal_senders`**, role privileges, database ownership, and WAL storage per DTS docs:

~~~sql
-- Run on PostgreSQL lab with an account authorized to inspect metadata.
SHOW wal_level;
SHOW max_replication_slots;
SHOW max_wal_senders;
SELECT slot_name, slot_type, active, restart_lsn
FROM pg_replication_slots;
~~~

**A lagging replication slot** retains WAL indefinitely and can fill disk. Never drop slots belonging to active tasks; identify the task/owner, log position, recovery plan, and disk alerts before acting.

## 13. DTS Console Workflow: Creating and PreChecking a Task

### 13.1 Data Migration Task

1. Open **Data Transmission Service Console → Data Migration → Create Task**; pick region/source/destination.
2. Select **Source Database Type, Access Method, Region, Instance ID/IP/port**; for cross-account, select Yes and supply the valid account/role.
3. Enter the **dedicated source DB account/password** holding privileges for selected stages.
4. Configure destination similarly with a dedicated target DB account/password; choose **SSL-encrypted** if supported and TLS is enabled.
5. Pick **Migration Types: Schema, Full, Incremental** per downtime targets; avoid unnecessary stages.
6. Select **objects** (database/table/column) and object name mappings per business contract; verify supported DDL/DML types.
7. Set **throttling** for full load to protect source/target; configure monitoring/alerts and instance class/budget.
8. Run **Test Connection / PreCheck**; save any FAIL/WARN reports. **Never ignore connectivity or critical permission errors.**
9. Launch the task inside the change window; monitor full load, incremental catch-up, and verification.
10. Cut over, stop, and release only after owner sign-off, verified data/lag, and a tested failback plan.

### 13.2 Data Synchronization Task

The flow is similar, yet **long-lived sync** carries a distinct lifecycle and permission profile compared to one-off migration. Do not stop sync when full load finishes: keep incremental `Running` with **lag inside SLO**, alerting on task status, source log retention, and password rotations. For **two-way sync**, design conflict/loop-prevention semantics explicitly—two independent one-way DTS tasks do not automatically resolve conflicts.

### 13.3 What Does PreCheck PASS Mean?

PreCheck checks **connectivity, user privileges, environment, schema/DDL compatibility, logs, and prerequisites** for the selected task pair. However:

- **PASS** does not guarantee source and destination data match.
- **PASS** does not guarantee target throughput covers peak writes.
- **PASS** does not guarantee TLS certificates won’t expire mid-sync.
- **PASS** does not guarantee log retention survives multi-hour outages.
- **WARN** requires understanding and documented risk acceptance before proceeding—never skip blindly to save time.

On some errors, DTS **Test Connection in the configuration screen can PASS while PreCheck still FAILS**, notably when whitelists/CIDRs or user privileges are incomplete. Always read the **PreCheck report** for the exact phase and endpoint rather than conflating the two steps.

### 13.4 When the Destination Database Does Not Exist Yet

Per [Database availability precheck](https://www.alibabacloud.com/help/en/dts/database-availability-check-failed), in many setups the **target database must be pre-created**; DTS does not auto-create every DB, though certain engines/versions have exceptions. If PreCheck reports **database availability fail**, verify target schema/database existence, target grants, and object mappings rather than tweaking routes or opening public IPs.

## 14. Lab 1: RDS MySQL to RDS MySQL, Same Region

**Objective:** understand RDS managed connectivity, DTS roles, database privileges, TLS, and data verification. All resources assume **Singapore (`ap-southeast-1`)**; run only inside an authorized lab account/DB.

| Component | Assumed Value | Guardrail |
| --- | --- | --- |
| Source | RDS MySQL 8.x, `source-rds-lab` | Private endpoint, backup |
| Destination | RDS MySQL 8.x, `dest-rds-lab` | Private endpoint, pre-created DB |
| Migration objects | `orders_demo` → `orders_demo_target` | Synthetic data, zero PII |
| Task | One-way Data Migration | Schema + Full + Incremental |
| Network | Alibaba Cloud Instance on both ends | DTS-managed whitelist, verified |
| Cloud identity | `AliyunDTSDefaultRole` | `dts.aliyuncs.com` trust + policy |
| Database users | `dts_source_rds`, `dts_target_rds` | Dedicated, scoped grants |
| TLS | SSL-encrypted if DB and task support | Checked on both endpoints |
| Monitoring | DTS status/lag + RDS metrics | Alert on task failures |

### 14.1 Preparation

1. Verify account, region, engine versions, RDS IDs, DTS support matrix, and billing.
2. Check backups/snapshots on both ends and the restore plan.
3. Prepare `orders_demo` with synthetic rows; record **row counts, PK list, and business totals**.
4. Create destination database `orders_demo_target` if required by the DTS connector.
5. Provision **dedicated standard DB accounts**; grant privileges per **managed RDS MySQL** and task types in docs—never reuse app accounts.
6. Enable TLS if approved, verify certificates/CAs, and store credentials in a secret vault.
7. Confirm DTS service role, operator access, and zero unintended public endpoints.

### 14.2 Network, Task, and PreCheck Setup

1. Select **Alibaba Cloud Instance** for Source and Destination with exact instance IDs/regions.
2. In the RDS Console, confirm **DTS-related IP whitelist groups** added by DTS integration; do not open wide manual CIDRs.
3. Select Schema/Full/Incremental Migration and choose only the tables to migrate.
4. Enable full-load throttling on small RDS instances and monitor API impact.
5. Run **Test Connection and PreCheck**; never ignore connectivity, replication/permission, or SSL failures.
6. Start the task and observe full progress, incremental lag, source binlog retention, and target CPU/IOPS.
7. Once lag settles within threshold, reconcile using DTS Data Verification and sample queries.

### 14.3 Reconciliation Queries on the Lab DB

~~~sql
-- Run separately on source and destination for mapped tables.
SELECT COUNT(*) AS row_count FROM purchase_orders;

SELECT COUNT(*) AS paid_orders,
       SUM(amount) AS total_paid
FROM purchase_orders
WHERE status = 'PAID';
~~~

**Matching `COUNT`/`SUM` does not prove all rows and columns match.** Use key-based comparisons/verification in the right mode. DTS Data Verification imposes rules on PK/unique indexes, task states, and billed modes; confirm in [Configure data verification](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification).

### 14.4 Cleanup

1. Record task ID, source/destination IDs, grants, selected objects, start/end timestamps, precheck results, latency, and validation evidence.
2. Once cutover/failback closes, stop/terminate/release the DTS task per billing mode.
3. Review and remove **only DTS whitelist/SG entries no longer needed by any task**.
4. Disable/revoke dedicated DB accounts or rotate credentials per policy.
5. Check DTS/RDS/SSL/log billing and clean up lab resources as approved.

**Never delete the source database in this exercise.** DTS migration does not delete source data; decommissioning requires a separate project and approval.

## 15. Lab 2: IDC MySQL via VPN and VPC Data Channel

**Context:** an IDC MySQL sits at hypothetical private IP **`10.52.8.15:3306`**; destination RDS is in Singapore. IDC ↔ VPC already has a secure VPN Gateway tunnel.

~~~mermaid
flowchart LR
  DTS["DTS workers"] --> PLC["PrivateLink VPC data channel"]
  subgraph VPC["Alibaba VPC Singapore"]
    PLC --> A["ENI Zone A / vSwitch-A"]
    PLC --> B["ENI Zone B / vSwitch-B"]
    A --> VPN["VPN Gateway"]
    B --> VPN
    DST["RDS destination"]
  end
  VPN --> FW["IDC firewall / return routes"]
  FW --> DB["MySQL 10.52.8.15:3306"]
  DTS --> DST
~~~

### 15.1 Setting Up the Network Path

1. Verify **VPC data channel** support for the engine, access method, and region combination.
2. Choose **Express Connect/VPN Gateway/SAG** matching your environment and pick **2 vSwitches in different AZs** with free private IPs.
3. Confirm DTS provisions ENIs, PrivateLink, and the service SG **`DTS_VPCNAT`**.
4. The network team configures **VPC-to-IDC routes and return routes** for both vSwitch CIDRs.
5. The IDC firewall allows **only the vSwitch CIDRs** to TCP 3306 on the DB host—never the public Internet.
6. The DB listens on private IP/port with TLS and a dedicated source account.
7. In DTS, run connectivity tests and PreCheck; if errors occur, inspect ENIs/vSwitches, routes, host firewalls, and SQL privileges layer by layer.

**Never manually edit or delete the `DTS_VPCNAT` SG or ENIs.** They are service-managed components; never attach that SG to ECS instances or treat its internal rule as precedent for opening database whitelists.

### 15.2 Positive and Negative Test Matrix

| Test | Expected | Investigate If FAIL |
| --- | --- | --- |
| Test ECS on vSwitch routed to IDC | TCP to DB port succeeds | VPN routes / firewall |
| DTS PreCheck source connection | PASS | ENI path, DTS CIDRs/roles, DB auth |
| vSwitch B when vSwitch A is unavailable | Failover path works per design | B CIDR/route/firewall missing |
| SQL `SELECT` on selected object | PASS | DB source grants |
| SQL replication/CDC precheck | PASS when incremental enabled | Binlog/role/heartbeat |
| Wrong DB password in lab | AUTH FAIL | Never “fix” with `0.0.0.0/0` |
| Invalid TLS certificate | TLS FAIL | CA/hostname/DB SSL config |

When the task retires, reconcile DTS-created access and IDC firewall rules; log **owner, expiration date, rollback plan, and other dependent task IDs** before revoking.

## 16. Monitoring DTS: Status, Lag, Accuracy, and Cost

### 16.1 Essential Metrics

| Metric | Where to Check | Why It Matters |
| --- | --- | --- |
| Task status / Exception / Paused | DTS Console + CloudMonitor | Detects stopped tasks |
| Full stage progress/rate | DTS task details | Detects stalled full loads |
| Incremental migration/sync latency | DTS task metrics | Tracks backlog and cutover readiness |
| Verification inconsistency | DTS Data Verification | Detects record/schema drift |
| Source DB CPU/connections/IOPS/binlog | RDS/DB metrics | Protects OLTP and CDC retention window |
| Destination writes/locks/disk | RDS/DB metrics | Spots target apply bottlenecks |
| VPN/CEN packet drops/routing | Network monitoring | Spots network congestion/outages |
| RAM role/DB account changes | ActionTrail / DB audit | Catches unexpected privilege changes |
| DTS/Internet traffic bill | Billing Center | Prevents idle tasks accruing fees |

[Configure monitoring and alerting](https://www.alibabacloud.com/help/en/dts/user-guide/configure-monitoring-and-alerting-1) (07/2026) notes that **Full Synchronization Timeout** may be enabled by default at 24 hours, whereas **Sync Latency/Status** may **not be pre-enabled**. Actively enable alerts and **CloudMonitor subscriptions** for recipients.

### 16.2 Illustrative Alert Template

~~~yaml
# Requirements YAML only; NOT a DTS API request.
task: orders-migration-lab
source_log_retention_hours: 72
alerts:
  sync_latency_warn_seconds: 30
  sync_latency_critical_seconds: 120
  task_status: [Exception, Paused]
  destination_disk_free_percent_min: 20
  source_replication_log_warning_hours: 12
owners: [dba, data-platform, sre]
~~~

These are sample SLOs, not DTS defaults. Tune thresholds around source write rates, binlog/WAL retention, destination capacity, and DBA/SRE response times. **Near-zero lag at a single sample** does not guarantee cutover safety.

### 16.3 Interpreting Incremental Latency

Lag reflects the delay between source changes and destination apply under DTS’s measurement method. When the source sees almost no writes, heartbeats/metric updates require careful interpretation. Per [troubleshoot incremental latency](https://www.alibabacloud.com/help/en/dts/support/an-incremental-migration-or-synchronization-task-of-dts-is-delayed), rising lag stems from undersized DTS specs, large source transactions, slow target writes, or cross-region/network bottlenecks.

**Do not mitigate by extending log retention endlessly** when disk nears capacity; fix the root cause and plan capacity. DTS offers RPS/MB/s throttling on supported stages, though overly strict limits extend backlogs and windows.

## 17. PreCheck and Runtime Troubleshooting Runbook

### 17.1 Symptom – Layer – Action Matrix

| Symptom | Likely Layer | Action Required |
| --- | --- | --- |
| **`Abnormal.RamCheckUserRole`** | RAM service role | Inspect `AliyunDTSDefaultRole`, trust **`dts.aliyuncs.com`**, `AliyunDTSRolePolicy` |
| Cannot list/select RDS instance | RAM/operator/cross-account | Check account/region, role trust, service permissions, instance ID |
| **`DTS-002010`** or connectivity PreCheck fail | Credentials/whitelist/network | Check both DB password and DTS worker IP CIDRs/SGs |
| Test Connection PASS yet PreCheck fail | PreCheck validates more than connectivity | Inspect error report for exact stage, engine, and endpoint |
| MySQL `Access denied user@host` | DB auth/host mapping | Check user/password, MySQL grants, source IP |
| TCP timeout | Route/firewall/SG/IP whitelist | Check actual DTS access method, CIDRs, private/public path |
| Connection refused | DB not listening / wrong port | Check MySQL `bind-address`, port, host firewall |
| Managed RDS source missing DTS whitelist | Managed integration/role/cross-region | Verify Alibaba Cloud Instance type and DTS-created entries |
| Self-managed ECS cluster works only on node 1 | DTS SG auto-added to single node | Manually update SGs/rules on sibling nodes per docs |
| VPN VPC data channel fails reaching IDC | Return routes, vSwitch CIDRs, ENI path | Check VPC/IDC routes and firewalls for both zones |
| Cross-account AssumeRole fails | Wrong principal/trust/role name | Verify Trust Policy, creator account ID, supported workflow |
| TLS handshake failed | Cert/SSL mismatch | Enable DB SSL, check CA/hostname/connector compatibility |
| Full load succeeds yet incremental fails | MySQL binlog/Pg WAL or privileges | Check replication grants, log retention, source ownership |
| Target database unavailable | DB not created or user lacks grants | Verify DB exists, target schema, DML/DDL privileges |
| Data import duplicate PK error | Stale target data or source/target conflict | Check object mapping, cleanup plan, data verification |
| Slow target writes, climbing incremental lag | RDS IOPS/CPU/locks or DTS spec | Check destination metrics, batch sizes, throttling/scaling |
| Task fails after password rotation | DTS still holds old credential | Update DTS connection, recover failed module |
| Job stopped yet billing continues | Task instance/billing lifecycle unclosed | Check DTS instance status, mode; terminate/release per docs |

### 17.2 Why DTS-002010 Is Not Always a Bad Password

Per [Source or destination database connection fails](https://www.alibabacloud.com/help/en/dts/support/what-can-i-do-if-the-dts-instance-cannot-connect-to-the-source-or-destination-database) (06/2026), **`DTS-002010`** occurs whenever DTS cannot reach source or target; a frequent cause is **missing DTS CIDRs in the source/destination whitelist**, especially on cross-region or self-managed DBs. Always inspect **network path + SQL auth** together instead of repeatedly resetting passwords.

### 17.3 8-Step Investigation Flow

~~~text
1. Task ID / task type / source + destination engine / region / account
           ↓
2. Are source and target Access Methods valid? Is Public supported?
           ↓
3. Operator RAM, AliyunDTSDefaultRole, cross-account AssumeRole
           ↓
4. Endpoint/port/DNS/routes/ENI/VPC/SG/firewall/DTS CIDR whitelists
           ↓
5. Source DB auth + SELECT/replication, target DB auth + DML/DDL
           ↓
6. TLS/CA/hostname and credential rotation timing
           ↓
7. Binlog/WAL retention, source/dest capacity, DTS lag/status
           ↓
8. Data verification, remediation, approval/rollback/cleanup
~~~

A fix is verified only when the corresponding **PreCheck PASSES** and negative tests still protect data: unauthorized source IPs remain blocked, read-only source accounts cannot `DROP` tables, and target accounts cannot write outside approved schemas.

### 17.4 When to Escalate?

- Connectivity between DTS-managed workers and managed RDS still fails after verifying IAM/whitelists/DB auth.
- CIDRs shift or regional DTS worker IP lists disagree with current documentation.
- Cross-account roles or PrivateLink ENIs fail to provision despite valid permissions.
- CDC cannot recover a lost binlog/WAL position, or verification mismatches spread broadly.
- Mid-project access method needs changing where the task type blocks in-place edits.

Collect **task ID, request ID, region, timestamps, precheck report, Network Access Matrix, redacted logs, and resource versions** for Alibaba Cloud support; never send passwords, AccessKeys, or PII in tickets.

## 18. Cutover, Failback, and Post-Migration Access Revocation

### 18.1 One-Way Cutover Runbook

~~~mermaid
flowchart TD
  A["Backup source + target / confirm restore plan"] --> B["Full load completed"]
  B --> C["Incremental Running + low stable lag"]
  C --> D["Full/incremental data verification"]
  D -->|Mismatch| FIX["Investigate + repair + rerun checks"]
  FIX --> D
  D -->|PASS| E["Announce cutover + freeze writes to source"]
  E --> F["Wait final changes applied / validate counts"]
  F --> G["Switch app connection/config to target"]
  G --> H["Smoke tests: read/write + latency"]
  H -->|Failure| RB["Apply approved failback procedure"]
  H -->|PASS| I["Observation window + approval"]
  I --> J["Stop/release DTS + revoke temporary access"]
~~~

**Note:** once the application begins **writing to the target**, failback is not simply flipping the URL back. If the source lacks those new writes, reverting can **lose transactions**. Prepare reverse replication, write freezes, idempotent replay, or a business-approved loss window with formal sign-off.

### 18.2 GO/NO-GO Criteria

| Criterion | GO | NO-GO |
| --- | --- | --- |
| DTS state | Incremental Running, zero critical errors | Exception/Paused, lost log position |
| Replication lag | Below steady threshold and verified | High or erratic lag |
| Data verification | Business-critical scope verification PASS | Unresolved row/schema/amount mismatches |
| Target capacity | CPU, IOPS, storage, connections sized for peak | Target near capacity or heavy locking |
| Application | Connection strings, TLS CAs, credentials ready | App fails to connect or authenticate |
| Security | Whitelists/roles have owners and cleanup plans | Public endpoint left overly exposed |
| Recovery | Backup restore and rollback/failback tested | No owner for resolving data divergence |

### 18.3 Safe Access Revocation Order

1. Confirm the **task is no longer needed** and the observation/failback window has closed.
2. Check **task dependencies**: one DTS CIDR or role may serve multiple tasks; never break active tasks.
3. Stop/Terminate/Release per task type and billing mode; save IDs/status and minimal required logs.
4. Remove unused **DTS-specific DB whitelist groups**, DTS-created **ECS SG rules**, and temporary IDC firewall entries.
5. Revoke **cross-account role trusts** only after confirming zero remaining DTS tasks; keep `AliyunDTSDefaultRole` if the account still uses DTS.
6. Disable/revoke **dedicated source/target SQL users** and rotate/remove credential mappings per policy.
7. If a temporary **public RDS/IDC endpoint** was opened, close it and verify no broad routes/SGs remain.
8. Archive the audit record: approver, timestamp, before/after whitelists, source/target IDs, task ID, and verification results.

Per [Release a DTS instance](https://www.alibabacloud.com/help/en/dts/user-guide/release-dts-instances) (09/2026), after task completion or instance release, **revoke unused DTS IP CIDR blocks**. **Pay-as-you-go** instances can be released per procedure; **subscriptions** follow a separate lifecycle and may not support manual release identically.

### 18.4 Post-Migration Data Governance

- **Data lineage:** who produces source data, what transforms/filters/mappings applied, and who owns the destination.
- **Data quality:** row counts, PK uniqueness, referential integrity, timestamps, timezones, decimal precision, charset/collation.
- **Retention:** is the source kept past retention limits? Does the target DB have proper backups/retention?
- **Access:** do legacy accounts still hold unneeded data access? Do DTS roles hold leftover cross-account trusts?
- **Audit:** are DTS configs, precheck, verification, and cutover changes archived?
- **Cost:** have idle running instances, public egress, verification billing, and logs been audited?

## 19. Cost Model for DTS and Networking

### 19.1 DTS Does Not Always Bill Strictly by GB

Per [DTS billable items](https://www.alibabacloud.com/help/en/dts/product-overview/billable-items) (2026-10-12):

| Item | Billing Behavior to Check |
| --- | --- |
| **Data Migration – Schema Migration** | Typically no separate DTS service charge |
| **Data Migration – Full Data Migration** | Typically no separate DTS service charge |
| **Data Migration – Incremental Migration** | Billed while incremental stage is Running, by instance class/duration |
| **Data Synchronization** | Incremental sync instances bill by mode; may bill even with zero changes |
| **Change Tracking** | Instance/transfer usage per feature |
| **DTS Serverless/dedicated clusters** | Billed per compute/cluster allocation model |
| **Data Verification** | Includes free row-count mode and billed volume/type modes; incremental verification has separate rules |
| **Public Internet transfer** | May incur network charges depending on Access Method and task |
| **VPN/CEN/Express Connect** | Independent connectivity services billed separately |
| **RDS/ECS/OSS/CloudMonitor/ActionTrail** | Supporting resources accrue normal bills/usage/retention |

**Pay-as-you-go Data Migration** may bill incremental only while Running. **Synchronization instances** include incremental components and can keep billing with zero new records, and paused-task billing differs from migration. Never assume “zero bytes transferred” equals a zero bill.

### 19.2 Impact of Runtime Duration

~~~text
Hypothetical example:
  DTS incremental migration running 24h/day for 14 days
  = 336 instance-hours assuming uninterrupted runtime.

  If trimmed to 2 days:
  = 48 instance-hours.

  Difference = 288 instance-hours
  (excluding instance class, service rates, billing granularity)

  Network/data:
  source read bytes + destination write bytes + network egress
  + verification + DB compute/IOPS + private connectivity + logs
~~~

This **is not a USD quote**. Feed region, task type, specification/link count, billing mode, durations, and public/private paths into the **Alibaba Cloud Pricing Calculator**. Aggressive throttling stretches the incremental window and raises total cost, yet never push throughput past source/target capacity.

### 19.3 Unit Economics Targets

- **Cost per successfully migrated TB**, counting data that genuinely passed verification.
- **Cost per day of guaranteed incremental freshness**, matching lag SLOs and incident response.
- **Public network bytes per migration**, if EIP/egress is unavoidable.
- **DB impact cost**: temporary RDS scaling/IOPS to hit cutover schedules.
- **Operational/security cost**: duration of widened access, tickets/approvals, monitoring, rollback, and audits.

**Never strip backups, TLS, or monitoring solely to trim part of a DTS bill.** TCO must price the risk of corrupted migrations and application downtime.

## 20. Case Exercises and Guided Solutions

### Scenario A — Same-Region RDS, DTS Fails to Connect

A Spring Boot app on ECS `10.40.1.10` reaches RDS MySQL via its private endpoint. Creating a same-region DTS migration task fails **Source Database Connectivity**. An operator proposes adding `0.0.0.0/0` to the RDS whitelist.

1. Why does ECS connectivity not prove DTS connectivity?
2. Under **Alibaba Cloud Instance**, how does DTS normally manage whitelists?
3. In what order should you check the default service role and database user?
4. What can you inspect on the RDS whitelist and in DTS PreCheck?
5. Which fix avoids opening a public endpoint?

**Hint:** ECS IPs differ from DTS worker IPs; verify **`AliyunDTSDefaultRole`**, Alibaba Cloud Instance mode, DTS-created allowlists, DB credentials/privileges, and PreCheck reports before touching firewalls.

### Scenario B — IDC Over VPN Times Out in PreCheck

An IDC MySQL sits at `10.52.8.15:3306`; Singapore DTS uses a **VPC data channel** with two ENIs in vSwitch-A and vSwitch-B. The network team allowed vSwitch-A’s CIDR but forgot the return route to B.

1. Why can failures appear intermittent?
2. Which inbound firewall and return route entries need fixing?
3. How do PrivateLink/ENIs differ from database SGs?
4. Why must the `DTS_VPCNAT` SG never be deleted?
5. What does testing from an ECS in one vSwitch prove, and what does it miss?

**Hint:** the two ENIs act as zoned access points; the IDC must allow **both vSwitch CIDRs** with bidirectional routing. A single-vSwitch ECS test validates similar routing, while **DTS PreCheck** validates DTS’s full path.

### Scenario C — Cross-Account Has RAM Role Yet SQL Fails

A DTS task lives in **Account B**, while the source RDS lives in **Account A**. Account A created a RAM role for B to assume; the RDS appears in the DTS Console, yet migration fails with **`Access denied for user`**.

1. Distinguish the RAM role from the DB account.
2. Where is the source DB account/user configured?
3. For incremental self-managed MySQL, which additional privilege group is required?
4. How do you avoid sharing one admin password across source and target?
5. Post-migration, what should be revoked first versus last?

**Hint:** cross-account RAM handles **cloud resource discovery/control** only; SQL authentication requires a dedicated DB user with `SELECT`/replication grants, revoked only after the rollback/failback window closes.

### Scenario D — Full Migration Succeeds Yet Incremental Fails

A self-managed MySQL source has `log_bin=ON`. Full load completes, then incremental fails because DTS cannot read binlogs or old binlogs were purged.

1. Why can `SELECT` suffice for full load yet fail incremental?
2. Where do you inspect `REPLICATION CLIENT`, `REPLICATION SLAVE`/`REPLICA`, `SHOW VIEW`, and heartbeat permissions?
3. Which MySQL variables reflect binlog mode and retention?
4. If the log position was lost, can you simply restart the task and assume data stays valid?
5. How do you prevent losing the log window on the next run?

**Hint:** incremental requires CDC/replication privileges and sufficient log retention; once logs are purged, evaluate recovery/reinitialization/backfill rather than assuming the target self-heals.

### Scenario E — Password Rotation Halts the Task

A DBA rotates the `dts_source` password while DTS sync is running without updating the task. Shortly after, **`Sync Status=Exception`** appears and lag spikes.

1. Is the root cause networking or authentication?
2. Where do you update the connection credential?
3. Which metrics should you inspect before recovering?
4. Why shouldn't you disable binlog retention to free disk space?
5. Propose a lower-disruption rotation procedure for next time.

**Hint:** coordinate password changes between the DB secret store and DTS connection settings, restart failed modules per docs, and monitor lag and log retention with alerts.

### Scenario F — Cross-Region Migration Opens a Public Endpoint

A project migrates from source RDS in region X to destination region Y. Seeing DTS migration supports a public source path, the team wants to leave the public endpoint open post-cutover for easy debugging.

1. Why can public path availability depend on **task type and region** rather than cross-account?
2. Which region/access-method CIDR table must you pull for whitelists?
3. How do TLS, data residency, and egress costs factor in?
4. In what order do you clean up network access post-migration?
5. Should a temporary migration public endpoint ever become permanent?

**Hint:** restrict public endpoints with exact DTS CIDRs, TLS, TTLs, and approvals; close them after cutover/failback instead of bypassing VPN/bastion controls.

### Scenario G — Incremental Charges Climb While Source Is Quiet

A pay-as-you-go synchronization task runs 24/7 with almost zero mutations for a week. Seeing a rising DTS bill, the team suspects misconfiguration.

1. Which DTS billable items depend on **running hours/specification** rather than mutated row count?
2. Do schema/full stages in data migration follow the same billing rules as incremental?
3. When can a one-off migration task be stopped/released?
4. Why shouldn't you stop synchronization if the destination still requires data freshness?
5. Name additional cost drivers beyond the DTS instance fee.

**Hint:** incremental synchronization reserves capacity and bills per mode; weigh TCO against freshness needs and consider subscription/serverless editions rather than stopping tasks arbitrarily.

### Scenario H — PreCheck PASSES Yet Destination Differs from Source

After a 5 TB migration, both PreCheck and Full load succeed, yet testing reveals 3,000 missing rows due to wrong mapping/filtering.

1. What does PreCheck verify versus miss?
2. What types of **Data Verification** exist, and when is `COUNT` alone insufficient?
3. Why are PKs/unique indexes and valid-data definitions essential?
4. Should you cut over based solely on latency near 0?
5. What is the workflow to fix mismatches, re-verify, and handle rollback?

**Hint:** PreCheck never proves data equality; verify schemas, full/incremental results, row contents, PKs, and business totals, resolving mapping/SQL/lag issues before GO.

## 21. Misconceptions That Cause Incidents

| Misconception | Accurate Reality |
| --- | --- |
| “DTS is just a TCP proxy from source to target.” | DTS is a managed service connecting, reading, and writing to both endpoints per task |
| “Both DBs must have direct VPC peering.” | Most DTS tasks need no direct source ↔ target route; DTS just needs access to each end |
| “Same account means private; cross-account means public.” | Network path depends on **task type, engine, and region**; cross-account is a RAM issue |
| “Managed RDS always requires manual DTS IP whitelisting.” | Under Alibaba Cloud Instance, DTS usually auto-adds CIDRs, though exceptions exist |
| “DTS CIDRs are the same as application ECS IPs.” | DTS workers/ENIs use distinct source IPs |
| “`0.0.0.0/0` is fine temporarily to pass precheck.” | Drastically increases exposure; use published CIDRs and exact ports |
| “The DTS-created `DTS_VPCNAT` SG can be reused for app ECSs.” | It is dedicated to the internal data channel; never attach it elsewhere |
| “VPC data channel auto-creates routes to the IDC.” | False; VPC/IDC routing and firewalls remain the network team’s job |
| “Having `AliyunDTSFullAccess` lets you `SELECT` from MySQL.” | RAM control plane is separate from SQL accounts/privileges |
| “Cross-account `AssumeRole` replaces DB passwords.” | Role trust covers cloud metadata/resources; SQL login is still required |
| “MySQL `SELECT` suffices for incremental binlog CDC.” | Replication privileges and log prerequisites are also required |
| “PostgreSQL sources never need privileged roles.” | DTS connectors/engines require privileged owner/superuser in documented cases |
| “SSL in the Console guarantees encrypted DB traffic.” | TLS must be enabled on both the DB and the DTS connection |
| “Passing Test Connection means all PreChecks pass.” | PreCheck additionally validates grants, binlogs/schemas, and prerequisites |
| “PreCheck PASS guarantees 100% accurate migrated data.” | Data Verification and business reconciliation are still required |
| “Incremental Running means lag is always 0.” | Lag varies with capacity, large transactions, networking, and target speed |
| “Stopping DTS auto-removes whitelists.” | DTS-created whitelist entries often require manual cleanup |
| “Zero changes means incremental DTS is free.” | Instances bill by running time/mode regardless of traffic volume |
| “DTS sync serves as a backup.” | Replication propagates bad deletes/updates; maintain backups/PITR |
| “Once the app writes to target, reverting the JDBC URL rolls back safely.” | Failback requires handling new target writes to avoid data loss |

## 22. Pre-Production Checklist

- [ ] Identified **Migration, Synchronization, Change Tracking**, or Data Verification per the source–destination support matrix.
- [ ] Selected Schema/Full/Incremental matching downtime/SLO and source log capacity.
- [ ] Built a separate **Network Access Matrix for source and destination** listing region, endpoint, port, CIDRs, and owner.
- [ ] Verified actual DTS **Access Method**; never assumed public or private solely from account/VPC layout.
- [ ] For Alibaba Cloud Instance, checked DTS automatic whitelists and documented exceptions.
- [ ] For Self-managed ECS, verified DTS-added SG rules, host firewalls, `bind-address`, and sibling cluster nodes.
- [ ] For public access, allowed only **published DTS public IP CIDRs** for the exact region/method; never `0.0.0.0/0`.
- [ ] For VPN/Express Connect/SAG, checked **VPC data channel** support, 2 ENIs/vSwitches, bidirectional routes, CIDRs, and `DTS_VPCNAT`.
- [ ] For CEN, checked dedicated cloud-service CIDRs and route semantics rather than assuming VPN behavior.
- [ ] Configured scoped operator RAM policies plus valid DTS default role/trust/policy.
- [ ] Cross-account tasks have proper **owner ↔ creator** role/trust and auditing.
- [ ] Source DB user holds strictly required read/replication/heartbeat privileges.
- [ ] Destination DB user holds DML/DDL strictly on mapped schemas/objects.
- [ ] Any privileged account exceptions (PostgreSQL or two-way) have approvals, expiration, and revocation plans.
- [ ] Credentials live in a secret store with clear rotation procedures; zero leaked AccessKeys/passwords.
- [ ] TLS/SSL enabled and verified on **both source and destination** as required.
- [ ] Source binlog/WAL settings and retention cover full load plus worst-case outage/backlog.
- [ ] Target database/schema pre-created where DTS does not auto-create; quotas/disk/connections sized for peak.
- [ ] PreCheck PASSES; warnings analyzed and signed off by owners.
- [ ] Status/latency alerts, CloudMonitor subscriptions, and network/DB metrics enabled.
- [ ] Data Verification plus row counts, PK/schema, business totals, and late-update checks in place.
- [ ] Cutover includes write freeze/lag threshold, rollback/failback plan, and business stakeholder sign-off.
- [ ] Post-completion plan to stop/release tasks and revoke **whitelists/SGs/cross-account roles/SQL users**.
- [ ] Budget covers DTS running hours/spec, verification, egress/VPN/CEN, RDS/ECS/OSS/logging.
- [ ] Incident runbooks, restore drills, log retention, and post-cutover monitoring tested.

## 23. Official Alibaba Cloud Documentation

The links below match Alibaba Cloud documentation published through **November 2026**; re-verify features, field names, and pricing for your account, region, database engine/version, task type, and edition.

### RAM Permissions and Cross-Account

- [Grant DTS permissions to access cloud resources](https://www.alibabacloud.com/help/en/dts/user-guide/authorize-dts-to-access-alibaba-cloud-resources) — `AliyunDTSDefaultRole`, `AliyunDTSRolePolicy`, trust principal (06/2026).
- [DTS system policies](https://www.alibabacloud.com/help/en/dts/dts) — `AliyunDTSFullAccess`, `ReadOnlyAccess`, role policies.
- [Configure RAM authorization for cross-account tasks](https://www.alibabacloud.com/help/en/dts/user-guide/configure-ram-authorization-for-cross-account-data-migration-and-synchronization) — trust roles + three account scenarios.
- [Configure a cross-account DTS task](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-or-migrate-data-across-alibaba-cloud-accounts) — source/destination account ownership.

### Network, CIDRs, and VPC Data Channel

- [Whitelist DTS server IP addresses](https://www.alibabacloud.com/help/en/dts/user-guide/add-the-cidr-blocks-of-dts-servers-to-the-security-settings-of-on-premises-databases) — automatic/manual CIDRs, special cases, per-region tables (10/2026).
- [What is a VPC data channel](https://www.alibabacloud.com/help/en/dts/user-guide/what-is-a-vpc-data-channel) — PrivateLink ENIs, VPC/vSwitch zones, `DTS_VPCNAT`, and scope (07/2026).
- [DTS FAQ](https://www.alibabacloud.com/help/en/dts/faq) — network/cross-region migration, synchronization differences, and routing.
- [DTS-related questions](https://www.alibabacloud.com/help/en/dts/support/dts-related-questions) — password changes, public Access Method restrictions.
- [Python SDK WhiteIpList example](https://www.alibabacloud.com/help/en/dts/developer-reference/example-for-using-openapi) — fetching DTS IP ranges via OpenAPI when authorized.

### Database Account Privileges and PreCheck

- [Prepare database accounts for data migration](https://www.alibabacloud.com/help/en/dts/user-guide/prepare-the-database-accounts-for-data-migration) — required source/destination privileges by engine and stage (06/2026).
- [Prepare database accounts for data synchronization](https://www.alibabacloud.com/help/en/dts/user-guide/prepare-the-database-accounts-for-data-synchronization) — privileges for one-way and two-way tasks.
- [Troubleshoot source DB connectivity precheck](https://www.alibabacloud.com/help/en/dts/user-guide/source-database-connectivity-check) — auth/whitelist/route (08/2026).
- [Troubleshoot destination DB connectivity precheck](https://www.alibabacloud.com/help/en/dts/user-guide/target-database-connectivity-check) — target account/SG/firewall (08/2026).
- [Source/destination connection error DTS-002010](https://www.alibabacloud.com/help/en/dts/support/what-can-i-do-if-the-dts-instance-cannot-connect-to-the-source-or-destination-database) — missing DTS whitelist cause.
- [Database availability check failed](https://www.alibabacloud.com/help/en/dts/database-availability-check-failed) — target DB not created yet.
- [Manage database connections in DTS](https://www.alibabacloud.com/help/en/dts/user-guide/database-connection-management) — SSL-encrypted/Non-encrypted.

### Monitoring, Verification, Lifecycle, and Billing

- [Configure data synchronization on new DTS Console](https://www.alibabacloud.com/help/en/dts/getting-started/configure-a-data-synchronization-task-using-the-new-dts-console) — source/destination/config/monitoring.
- [Configure DTS monitoring and alerting](https://www.alibabacloud.com/help/en/dts/user-guide/configure-monitoring-and-alerting-1) — status/latency/CloudMonitor (07/2026).
- [Troubleshoot incremental task latency](https://www.alibabacloud.com/help/en/dts/support/an-incremental-migration-or-synchronization-task-of-dts-is-delayed) — RPS/large transactions/target bottlenecks.
- [Configure data verification](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification) — full/incremental verification, PK/unique indexes, and pricing.
- [View data verification results](https://www.alibabacloud.com/help/en/dts/user-guide/view-data-verification-details) — inconsistencies and verification states.
- [DTS billable items](https://www.alibabacloud.com/help/en/dts/product-overview/billable-items) — migration/sync/change tracking, modes, and network charges (10/2026).
- [DTS billing methods](https://www.alibabacloud.com/help/en/dts/product-overview/billing-methods) — pay-as-you-go, subscription, serverless.
- [Release a DTS instance](https://www.alibabacloud.com/help/en/dts/user-guide/release-dts-instances) — pay-as-you-go release and IP allowlist cleanup.
