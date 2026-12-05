# Separating Application Accounts from Administrative Accounts

## Lesson Objectives

An application using **Spring Data Couchbase** only needs to read/write documents, run repository queries, and perform certain operations via `CouchbaseTemplate`; yet in many learning environments, developers immediately configure the application with the `Administrator` account used to create the cluster. While this lets `findById` and `findByStatus` run right away, it introduces a major risk: **an exposed API password can also become the password to delete buckets, alter permissions, or manage the entire cluster**.

In the **Security** chapter of the `SPRING_DATA_COUCHBASE` module, this lesson focuses on **separating identities by operational responsibility**. Rather than merely listing RBAC roles, it builds a workflow from **account design → granting permissions → supplying secrets to Spring Boot → ALLOW/DENY testing → credential rotation/revocation**. Examples use bucket `training`, scope `commerce`, and collections `orders` and `sessions`; the same principles apply to document mapping, repositories, SQL++, indexes, TTL, CAS, transactions, and reactive APIs.

After this lesson, you will be able to:

- Explain why **administrative accounts**, **deployment/migration accounts**, **runtime application accounts**, and **observer accounts** should be separate.
- Distinguish **granting operation-specific permissions** from merely creating a username other than `Administrator`.
- Design accounts for Spring Data KV CRUD, SQL++ queries, and index/scope/collection provisioning.
- Configure Couchbase Server Enterprise or Capella without placing administrative privileges in the application process; understand Community Edition limitations.
- Manage passwords and connection strings via externalized configuration outside source code; know how to rotate credentials with minimal disruption.
- Test both **allowed (ALLOW)** and **must-be-blocked (DENY)** permissions using the exact runtime user.
- Record audit evidence and respond safely if a service account may have been compromised.

> **Prerequisites:** An initialized Couchbase cluster with the Data Service running; Query and Index Services present when using SQL++. Scopes/collections require Couchbase Server 7.0+. Examples granting `data_reader`/`data_writer`/`query_select` scoped to a collection assume **Enterprise Edition** or Capella supporting equivalent RBAC. **Do not apply as-is to Community Edition** due to its restricted role set.

## 1. Risks of Sharing an Administrative Account with Applications

Suppose a development team puts the following into the API runtime configuration:

```yaml
# DO NOT DO THIS: anti-pattern example; never store real passwords.
spring:
  couchbase:
    connection-string: couchbase://127.0.0.1
    username: Administrator
    password: "replace-me-with-a-real-secret"
  data:
    couchbase:
      bucket-name: training
```

Even if `"replace-me-with-a-real-secret"` is just a placeholder, configuring a **Full Admin account** for the application runtime violates separation of duties. It causes several problems:

1. **Excessive blast radius:** A remote code execution vulnerability, leaked environment variables, exposed image/log/CI secrets, or compromised host can grant broad access across multiple buckets and services.
2. **Loss of accountability:** When the same username is shared by admins, pipelines, and applications, audit logs cannot easily identify where an action originated.
3. **Difficult password rotation:** Changing the admin password can simultaneously break the Web Console, deployments, and every API sharing the account.
4. **Impossible least privilege:** Any bug that accidentally runs index DDL or touches another collection can succeed because the account holds excessive privileges.
5. **Unverified security model:** Integration tests running as `Administrator` may PASS even when the real application user lacks required permissions.

### 1.1. Changing the Account Name Is Not Enough

Creating a user named `orders-api` and **assigning it the `admin` role** still grants administrative privileges to the API. Likewise, a user with narrow direct roles that also inherits `admin` or `bucket_admin` from a group still holds broad privileges.

**Definition of done for this lesson:** The application account has a **distinct identity**, **distinct secret**, **only the necessary permissions**, and has been proven unable to perform unauthorized administrative actions.

```mermaid
flowchart LR
    ADMIN["Security/Cluster Admin"]
    PROVISION["Provisioning / Migration Job"]
    APP["Order API (Spring Boot)"]
    OBS["Monitoring / Audit"]
    CONTROL["Users, groups, cluster settings"]
    SCHEMA["Bucket, scope, collection, index"]
    DATA["training.commerce.orders"]
    METRIC["Health, logs, approved stats"]
    ADMIN -->|"Manages identities and policies"| CONTROL
    PROVISION -->|"Creates/updates approved resources"| SCHEMA
    APP -->|"Granted KV CRUD + SELECT"| DATA
    OBS -->|"Read-only observation"| METRIC
```

**An application identity must not have hidden admin paths** via the Web Console, management APIs, broad roles, or inherited groups. Conversely, the provisioning account should only exist or hold privileges when schema changes are needed; it must not be baked into the API process's `application.yml`.

## 2. Designing Four Account Tiers and Responsibilities

| Suggested Identity | Principal | Responsibilities | Permissions It Should Not Have |
| --- | --- | --- | --- |
| **`cluster-operator` / `security-operator`** | Authorized admins or management system | Manage cluster, network, users/groups, auditing, certificates per assigned duties | Never used as a business API login or routine test job credential |
| **`orders-migrator`** | Approved deployment/migration pipeline | Provision approved scopes/collections/indexes, update resource policies within approved scope | Does not need to change other users' passwords or Full Admin just to run `CREATE INDEX` |
| **`orders-api`** | Normal Spring Boot runtime process | KV read/write on `commerce.orders` and business SQL++ `SELECT` | Cannot create indexes, delete buckets, manage users, or read unrelated collections |
| **`orders-observer`** | Controlled observability system | Read health, stats, audit events, or approved metrics | Cannot mutate data, schema, or roles |

Depending on your architecture, you may have **more than four identities**: `billing-api`, `session-api`, `report-reader`, `backup-operator`, `on-call-breakglass`. You do not have to create a separate username for every single role if no distinct use case exists, but **every process or automation with a distinct risk surface and lifecycle** should be evaluated for account separation.

### 2.1. Separating by Environment

```text
Local Docker:
  local-orders-api        -> bucket training (lab only)
  local-provisioner       -> lab bucket/scope/index

Staging Capella:
  staging-orders-api      -> bucket orders_staging
  staging-orders-migrator -> staging resource provisioning

Production Capella:
  prod-orders-api         -> bucket orders_prod
  prod-orders-migrator    -> approved migrations
  prod-security-operator  -> cluster access/security management
```

A production secret **must never be reused** in staging, test, or on laptops. A production account must not be granted roles on another cluster merely because the service name matches. Naming conventions should reflect **environment and role** so rotation, ownership, and auditing remain clear.

### 2.2. Separating by Deployment Boundary

Two repositories, `OrdersRepository` and `SessionsRepository`, sharing a single `Cluster` with the same credentials do **not** have an RBAC boundary between them just because of Java packages, `@Scope`, or `@Collection`. RBAC is bound to the **connection's identity**. If one process needs both collections, its account holds the combined permissions for both; if strict isolation is required, consider separating processes/services and credentials.

When a user has a direct role restricted to `orders` yet belongs to a group with bucket-wide privileges on `training`, its effective permissions remain broad. **You must inspect direct roles, group roles, and external/LDAP group mappings**, not just a single username field on the Security screen.

## 3. Distinguishing Permissions by Spring Data Couchbase Operation

In an **Enterprise Edition** cluster with bucket `training`, scope `commerce`, and collection `orders`, consider these permissions:

| Access Path | Example | Appropriate Role for `orders-api` | Managed By |
| --- | --- | --- | --- |
| **KV read** | Java SDK `get`/`exists`, repository `findById` | `data_reader[training:commerce:orders]` | Runtime |
| **KV write** | `insert`, `upsert`, `replace`, `remove`, repository `save` | `data_writer[training:commerce:orders]` | Runtime |
| **SQL++ read** | `findByStatus`, `@Query` SELECT, `cluster.query("SELECT ...")` | `query_select[training:commerce:orders]` | Runtime if used by business logic |
| **SQL++ mutation** | `INSERT`, `UPSERT`, `UPDATE`, `DELETE` via SQL++ | Corresponding Query Insert/Update/Delete role, if genuinely required | Grant only if statements use them |
| **Indexes** | `CREATE INDEX`, `DROP INDEX` | `query_manage_index` on appropriate keyspace | Migrator/provisioner |
| **Scope/collection** | Create/drop `commerce.orders` | `scope_admin` or appropriate resource management role | Provisioner |
| **Bucket and quota** | Change settings, delete bucket, manage replicas | `bucket_admin` or appropriate admin role | Infra/DBA |
| **User/group/security** | Create users, change roles, rotate passwords | Server/Capella user/security management privileges | Security operator |

**Do not infer permissions from Java API class names:** `CouchbaseTemplate` has both KV and query methods; so does `ReactiveCouchbaseTemplate`. A succeeding `findById` does not prove `findByStatus` has Query Select or the Index Service. Using reactive `Mono`/`Flux` **does not have separate roles**.

### 3.1. Illustrative Runtime Permission Set

If `orders-api` performs KV CRUD on orders and SQL++ SELECT by status, a reference permission set is:

```text
data_reader[training:commerce:orders]
data_writer[training:commerce:orders]
query_select[training:commerce:orders]
```

This is a **role assignment description** for Enterprise Server, not a command to run verbatim on Capella/Community. If the app only uses KV, drop `query_select`; if another workload only runs SQL++ reports, consider a separate `orders-report` account with Query Select and **no** KV write.

`query_select` allows SQL++ `SELECT` through the SDK, yet **does not automatically grant Query Workbench access**. Never elevate the application to `admin` just because this account cannot open Query Workbench.

### 3.2. Why Indexes Must Be Provisioned Ahead of Time

`findByStatus("NEW")` typically uses SQL++ and a secondary index. The `idx_orders_status` index can be created once during **migration**:

```sql
-- Run only with the migration/provisioning identity, not orders-api.
CREATE INDEX idx_orders_status
ON `training`.`commerce`.`orders`(status);
```

Once the index is online, `orders-api` only needs Query Select to run the corresponding read query; it does not need `query_manage_index`. If runtime holds index DDL permissions, a bug or misconfiguration could create/drop indexes and disrupt query load and operational data.

**Do not create indexes in `@PostConstruct` or at application startup across every replica.** When multiple pods start together, DDL statements can race, require unnecessarily broad permissions, and make rollouts unpredictable. Use a migration/infra job with idempotency, auditing, and an online-index readiness gate.

### 3.3. Restricting Admin Roles by Version

Couchbase Server Enterprise separates administrative roles by responsibility:

- `admin` (Full Admin) holds complete control and must be strictly protected.
- `cluster_admin` manages cluster operations outside security; it is not meant as an account for reading documents.
- `bucket_admin` manages buckets within its granted scope, which is broader than CRUD needs.
- `user_admin_local`/`user_admin_external` manage users per domain; note that **permission to create users with Data roles can become an indirect privilege-escalation path** even if the user-admin account cannot read data directly.
- `security_admin` relates to security configuration such as certificates, auditing, and LDAP/SAML; **in Server 8.0+ it is separated from user/group management**. Role names and capabilities can differ in Server 7.x; always verify against your exact version before assigning.

On Server 8.0+, do not assume "security administration" and "user/group management" are the same default privilege. If an account is allowed to create users with data-read roles, auditing **user creation and role changes** is just as critical as monitoring data access.

Source: [Roles and Privileges](https://docs.couchbase.com/server/current/learn/security/roles.html), [Manage Users and Roles](https://docs.couchbase.com/server/current/manage/manage-security/manage-users-and-roles.html), [Couchbase Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html).

## 4. Workflow on Couchbase Server Enterprise

### 4.1. Provisioner or Admin Creates the Runtime Account

On an **authorized lab/staging cluster**, using a user with **local user** management permissions:

1. Open Web Console → **Security → Users & Groups → Users → Add User**. UI labels may vary across Server versions.
2. Choose local user, enter `orders-api` and a strong random password. Store the secret in a secure location; never place it in docs, Git, shell history, or CI logs.
3. Grant `Data Reader` and `Data Writer` with **Bucket = training**, **Scope = commerce**, **Collection = orders**.
4. If the API uses `findByStatus`/`@Query` SELECT, also grant `Query Select` on **the same collection**.
5. Check whether any role has `*`/All Buckets/All Scopes/All Collections. Remove unnecessary wildcards.
6. Check group memberships and inherited roles so no other broad role overrides your restricted scope.
7. Save the user. Log out of the admin account or use a separate session/terminal to test as `orders-api`.
8. Use the `orders-api` credentials in the application and run the positive/negative tests in Section 9.

Do not set the admin password as the app password, do not configure the same account for migrations and the API, and do not grant DDL roles just to simplify startup.

### 4.2. Verifying Accounts and Roles via Read-Only REST

On a **self-managed Server on localhost**, an account with permission to list users/roles can inspect:

```bash
# Pass only the username so curl prompts for the password; never put the password in the command.
curl --fail --show-error --user Administrator \
  http://127.0.0.1:8091/settings/rbac/users

curl --fail --show-error --user Administrator \
  http://127.0.0.1:8091/settings/rbac/groups

curl --fail --show-error --user Administrator \
  http://127.0.0.1:8091/settings/rbac/roles
```

The management REST examples use HTTP **only because it is a lab localhost**. For remote clusters, use **HTTPS/18091**, a dedicated management network, and valid certificates. On Windows PowerShell 5.1, use `curl.exe` instead of the `curl` alias.

Check user `orders-api`:

```text
Expected user: orders-api (local)
Expected direct roles:
  data_reader      training/commerce/orders
  data_writer      training/commerce/orders
  query_select     training/commerce/orders (if SQL++ SELECT is used)
Expected effective groups: no broad privileges beyond requirements
Expected admin/index/schema roles: NONE
```

**Evidence must include group-derived permissions.** A user might only have Data Reader directly while receiving `data_writer[training]` from a group; reading only direct roles will misjudge the blast radius. Results should also record the Server version/edition because available privileges change across releases.

### 4.3. REST Provisioning Is Not an Application Command

For self-managed Server, a user management API looks like:

```text
PUT /settings/rbac/users/local/<username>
Content-Type: application/x-www-form-urlencoded

roles=data_reader[training:commerce:orders],data_writer[training:commerce:orders],query_select[training:commerce:orders]
password=<new-secret-from-secure-channel>
```

This is purely an **illustrative structure**, **not a command to copy and run**. Passing passwords via shell arguments can expose secrets. This endpoint requires an admin account with user-management privileges and must **never** be called by the application API. When modifying an existing user, `PUT` can alter or replace omitted roles/groups; always read existing state, review changes, and verify permissions afterward. When only rotating a password, check the appropriate password-update API option rather than overwriting all roles.

Source: [Couchbase Server — RBAC REST API](https://docs.couchbase.com/server/current/rest-api/rbac.html), [Authorization API](https://docs.couchbase.com/server/current/rest-api/rest-authorization.html).

## 5. Community Edition and Capella: Two Setup Paths Different from Enterprise

### 5.1. Community Edition: Account Separation Still Matters, Granular Roles Are Limited

According to current REST RBAC documentation, Couchbase Server **Community Edition** only allows assigning these roles:

```text
admin
ro_admin
bucket_full_access
```

`bucket_full_access[training]` (a legacy role marked deprecated) grants **KV read/write within bucket** `training`, yet **does not grant Query Select for SQL++**. Community does not allow assigning granular `data_reader[training:commerce:orders]`/`data_writer[...]`/`query_select[...]` roles like Enterprise, even when scopes and collections exist in the bucket. Therefore:

- Create `local-kv-app` with `bucket_full_access[training]` to practice **KV-only** operations on a lab bucket **containing no sensitive data**.
- Keep `Administrator` in Web Console sessions **strictly for provisioning resources, indexes, and admin SQL++ practice**; never put admin credentials in the API's `spring.couchbase.password`.
- Do not claim `local-kv-app` is blocked from `sessions` in the same bucket if it holds `bucket_full_access[training]`; that role is granted at the **bucket level**.
- When you need to test **SQL++ repository queries with an application user** or collection-level least privilege, use **Enterprise Edition or Capella** with the corresponding roles/features.

**Important:** This is an edition limitation, not a reason to give `admin` to the application. Mark granular RBAC checks as **NOT SUPPORTED** instead of a false PASS. If your lab requires real Spring Data derived queries, plan an environment with Query Select support rather than weakening security to work around the limit.

Source: [RBAC REST API — Community Edition Limits](https://docs.couchbase.com/server/current/rest-api/rbac.html), [Roles](https://docs.couchbase.com/server/current/learn/security/roles.html).

### 5.2. Couchbase Capella: Console Admins Differ from Data Access Credentials

On **Capella Operational**, there are **two identity layers to keep separate**:

| Layer | Example | Purpose |
| --- | --- | --- |
| **Capella organization/project user & roles** | User with `Project Owner` or `Cluster Manager` | Log into the Capella UI, manage clusters, and administer org/project permissions per assigned role. |
| **Cluster Access Credentials** | `prod-orders-api` | SDK/API data access on a **specific cluster** using its credentials and access levels/roles. |

To create application credentials, in the Capella Console open **target cluster → Settings → Cluster Access** (some UI versions label it **Access Control**) → **Create Access**:

1. Create credential name `prod-orders-api` and a strong, production-only secret. Never use a Console login account or staging credentials.
2. **Basic Access Credentials:** select bucket/scope/collection and the Capella-provided Read, Write, or Read/Write level. These are predefined permission sets; do not treat "Read" as equivalent to strictly `query_select`.
3. **Advanced Access Credentials:** on **supported paid plans**, assign roles or create custom roles/privileges when you need exact KV vs. Query separation and to exclude index DDL. Select only the resources/privileges truly needed.
4. Check that `All Buckets`, `All Scopes`, or `All Collections` options do not accidentally broaden current or future access.
5. Store the secret in a secret manager, configure the app, and test ALLOW/DENY operations. Never send secrets via email, chat, or commits.

**Independence:** Capella data credentials are not project-management users. Conversely, a project admin managing access credentials is no reason to run Spring Boot under a Capella Console login. The Capella Management API for credentials/roles differs from self-managed Server's `/settings/rbac/...` REST API; **do not apply self-managed Server commands to Capella without verifying support**.

### 5.3. Network Security Is a Different Layer from RBAC

Capella SDKs typically use `couchbases://` (TLS), DNS SRV, and **Allowed IP Addresses** for the **application server's public egress IP** or configured private connectivity. A properly authorized user can still **time out** if its IP is not allowlisted or TLS/DNS fails; that is a network issue, not a role issue.

Conversely, when TCP/TLS connects cleanly yet an operation returns an authorization failure, inspect the roles of that exact user/resource. Never add `0.0.0.0/0` to allowed IPs long-term or disable TLS verification just to diagnose errors.

Source: [Capella — Cluster Access](https://docs.couchbase.com/cloud/clusters/cluster-rbac.html), [Manage Cluster Access Credentials](https://docs.couchbase.com/cloud/clusters/manage-database-users.html), [Capella — Connect](https://docs.couchbase.com/cloud/get-started/connect.html), [Allowed IP Addresses](https://docs.couchbase.com/cloud/clusters/allow-ip-address.html).

## 6. Spring Boot Using Dedicated Runtime Credentials

### 6.1. Basic Configuration with Environment Variables

In a project with a compatible Spring Boot BOM/dependency management:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
}
```

File `src/main/resources/application.yml`:

```yaml
spring:
  couchbase:
    connection-string: ${CB_CONNECTION_STRING}
    username: ${CB_APP_USERNAME}
    password: ${CB_APP_PASSWORD}
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME}
```

These placeholders are **Spring Boot** syntax, not executable commands. Examples:

| Runtime Variable | Local Enterprise (example) | Capella Production |
| --- | --- | --- |
| `CB_CONNECTION_STRING` | `couchbase://127.0.0.1` (lab loopback) | `couchbases://...` string copied from Capella **Connect → SDK** |
| `CB_APP_USERNAME` | `orders-api` | `prod-orders-api` — cluster access credential |
| `CB_APP_PASSWORD` | Secret from the lab password store | Production secret from vault/secret manager |
| `CB_BUCKET_NAME` | `training` | Provisioned production bucket |

**Never use** `CB_ADMIN_USERNAME`/`CB_ADMIN_PASSWORD` in the Spring Boot API. Admin credentials belong only in authorized provisioning workflows, separate from application containers. If `CB_APP_PASSWORD` is missing, let the app/test **FAIL fast** rather than falling back to the Administrator password.

### 6.2. Java Entities and Repositories Must Target the Right Collection

A minimal entity:

```java
package com.example.orders;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class Order {
    @Id
    private String id;
    private String status;

    public Order() {}

    public Order(String id, String status) {
        this.id = id;
        this.status = status;
    }

    public String getId() { return id; }
    public String getStatus() { return status; }
}
```

Repository:

```java
package com.example.orders;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<Order, String> {
    List<Order> findByStatus(String status);
}
```

`findById` primarily uses KV by key, `save` writes a document by key, and `findByStatus` typically generates SQL++ requiring Query Select and a matching index. Spring Data may add type metadata/predicates such as `_class`; if a query returns **0 rows**, the user may not lack permissions—inspect data/metadata and the generated statement. **Annotations do not grant RBAC**: they determine where operations go, while Couchbase checks the privileges of the connected account.

### 6.3. A Single `Cluster` Managed Across the Application Lifecycle

Spring Boot auto-configures `Cluster`, `CouchbaseTemplate`, and repositories from configuration. Use a properly lifecycle-managed client; never call `Cluster.connect(...)` per **HTTP request**. The Couchbase Java SDK recommends **reusing** `ClusterEnvironment`, `Cluster`, `Bucket`, `Scope`, and `Collection` instances because they are thread-safe.

Reusing connections means that **when rotating passwords or changing roles**, you must not assume already-open connections instantly pick up new credentials. Plan a rollout/connection re-initialization and re-test permissions after changing secrets.

### 6.4. Profiles Are Not Security Boundaries

`SPRING_PROFILES_ACTIVE=staging` only controls Spring properties/beans; it **cannot prevent** an application from hitting a production endpoint if environment variables are misconfigured. Alongside profiles:

- Use **separate credentials** per environment and scope roles only to that cluster/bucket.
- Restrict network paths from CI/staging to production.
- Never supply production secrets to unit/integration test jobs.
- Add startup guards/readiness checks to catch wrong bucket/cluster targets before mutations; however, checking names like `training`/`prod` **does not replace** server-side permission enforcement.
- Separate DDL-privileged migration jobs from the application runtime in both staging and production.

## 7. Secret Management and Safe Credential Rotation

### 7.1. Where Passwords Must Never Be Stored

| Storage/Transmission Place | Risk | Appropriate Alternative |
| --- | --- | --- |
| `application.yml`/`application-prod.yml` in Git | Exposed via clones, history, code reviews, build artifacts | Placeholders only; inject secrets at runtime |
| `Dockerfile ARG/ENV` at build time | Can persist in image layers/history/registries | Inject secrets at run time, not build time |
| Docker Compose `.env` committed to Git | Leaked credentials; `docker compose config` can print interpolated values | Secret manager, mounted secrets, block committing `.env` |
| Command-line `curl -d password=...` | Saved in shell history/process list/CI logs | Secure UI or provisioning via secure secret pipeline |
| Logs/Actuator env debug output | Can reveal sensitive env vars and JSON payloads | Mask/redact, restrict access to logs/endpoints |
| Chat, email, tickets, or docs | Secrets persist indefinitely with uncontrolled viewers | Store only a **secret reference** in tickets, never the value |

A **password/secret manager** should provide auditing, access control, encryption, and rotation. Environment variables are convenient locally, yet can be exposed via process/container metadata to OS-privileged users; they are an **injection mechanism**, not a complete secret management solution.

### 7.2. Using `configtree:` When Secrets Are Mounted as Files

Spring Boot supports reading mounted secret files via `spring.config.import`:

```text
/run/secrets/
  spring.couchbase.username
  spring.couchbase.password
```

As an **alternative approach** to credential placeholders in `application.yml`, you can configure:

```yaml
spring:
  config:
    import: "configtree:/run/secrets/"
  couchbase:
    connection-string: ${CB_CONNECTION_STRING}
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME}
```

Here, the filenames directly supply `spring.couchbase.username` and `spring.couchbase.password`; you do not simultaneously require `CB_APP_PASSWORD` for the same setting. **Do not use `optional:` if missing secrets must fail startup.** Ensure read-only mounts, proper file permissions, auditing, and lifecycle management via Kubernetes or your secret system.

**Note:** Mounting a new secret or replacing a file does not guarantee an already-connected `Cluster` re-authenticates immediately. Validate rollout/client recreation behavior for your Boot/SDK versions and deployment platform.

Source: [Spring Boot — Externalized Configuration / Config Trees](https://docs.spring.io/spring-boot/reference/features/external-config.html).

### 7.3. Zero-Downtime Rotation Using the A → B Pattern

If **two runtime credentials** can coexist in the same environment, rotate in sequence:

1. **A is active:** `prod-orders-api-a` holds the verified minimal role set. Inventory everywhere A is used (pods, CI jobs, batch jobs).
2. **Create new B:** `prod-orders-api-b` gets an **equivalent** role set on the exact bucket/scope/collection; secret B resides in the secret manager readable only by authorized workloads.
3. **Test B on staging or canary production:** verify bootstrapping, KV GET, SQL++ SELECT if needed, and negative tests showing no admin rights.
4. **Observed rollout:** update secret/connection references on a subset of instances, monitor 401/403s, timeouts, health, and error rates. Restart/refresh connections as needed so clients pick up credential B.
5. **Confirm all consumers have left A**, including infrequent batch jobs, cronjobs, and ops tools. Do not revoke A just because one pod succeeded.
6. **Revoke/Delete A:** only once no legitimate consumer still depends on A; verify A is rejected while B keeps working. Record audit trail and approver.

```mermaid
flowchart LR
    A["A: old credential active"]
    B["Provision B with least privilege"]
    TEST["Canary: ALLOW and DENY"]
    ROLLOUT["Roll out workloads to B"]
    CHECK["Verify zero consumers on A"]
    REVOKE["Revoke A + audit"]
    A --> B --> TEST --> ROLLOUT --> CHECK --> REVOKE
```

If tooling/environments **do not allow two concurrent credentials**, plan a password change on **one account** and coordinate rollout according to availability requirements. Directly changing a password usually breaks connections still holding the old secret until refreshed. **Never assume zero downtime just by changing an environment variable.**

For Capella, documentation warns that deleting a Cluster Access Credential can interrupt applications actively using it; update workloads first. When using Vault dynamic/short-lived credentials, design TTL, renew/revoke, and connection recreation cycles properly.

### 7.4. Revoking Permissions Is Distinct from Changing Passwords

Rotating a secret only blocks the old password once systems re-authenticate; it does **not** strip overly broad roles granted to account B or via groups. When a service's responsibilities change, perform a **role review and negative tests** alongside rotation. When a service is permanently decommissioned, revoke its secrets, user/group memberships, and corresponding network paths.

## 8. Separating Deployment Steps from Request-Serving Processes

### 8.1. Contract Between Provisioner and Application

A secure deployment pipeline should split into two **differently privileged** stages:

```text
Job 1 — Infrastructure / Schema Provisioning
  Credential: orders-migrator or authorized admin group
  Tasks:
    - verify exact cluster and bucket
    - create or update approved scopes/collections
    - create secondary indexes, wait until online
    - verify TTL/index policies and transaction metadata needs
    - record provisioning output without exposing secrets
          |
          v
        GATE PASS
          |
          v
Job 2 — Application Deployment
  Credential: orders-api
  Tasks:
    - connect to cluster using runtime secret
    - run restricted-permission KV/SQL++ health checks
    - serve traffic and business logic
    - never create indexes, manage users, or alter bucket settings
```

**Separate permissions even when the same DevOps team owns both jobs.** The migrator password must not exist inside application pods. If migration fails or indexes are missing, **fail the deployment gate** rather than granting Index Manage to the API to self-provision.

| Activity | Executing Account | Expected Status for `orders-api` |
| --- | --- | --- |
| `CREATE INDEX` / `DROP INDEX` | Approved `orders-migrator` | **DENY** |
| Create scope/collection | Appropriate provisioning account | **DENY** |
| Change another user's roles/password | Authorized security/user operator | **DENY** |
| Read/write orders via KV | `orders-api` | **ALLOW** |
| SQL++ `SELECT` on orders | `orders-api` if required by business logic | **ALLOW** |
| Non-business SQL++ `UPDATE/DELETE` | Not granted to runtime | **DENY** |
| Read documents in sessions collection | `session-api` with separate credential | **DENY** for `orders-api` |

**Separate CI/CD jobs too:** unit test jobs need no Couchbase credentials; integration test jobs get **test cluster** credentials; API deployment jobs only read runtime secrets; only approved schema migration jobs receive provisioning secrets. Never set admin secrets as global CI environment variables.

### 8.2. Do Not Use `autoIndexCreation` or Startup Index Scripts to Bypass Separation

In some projects, developers enable automatic index creation/DDL at startup to skip a provisioning step. That forces the runtime account to hold DDL privileges and creates race conditions when multiple replicas start simultaneously.

If a project uses framework auto-index creation or custom startup schema code:

1. Disable it for production runtimes unless explicitly reviewed and justified.
2. Move index creation to a migration/one-off job with its own identity.
3. Run the migration before rollout, wait for indexes to go **online**, and verify `EXPLAIN`.
4. Run the application again as **`orders-api` without DDL permissions**; only when that succeeds is account separation proven.

### 8.3. Emergency Break-Glass Accounts

During major incidents, a broadly privileged admin account may be needed. That account should:

- Only be activated via an explicit **incident/approval** workflow with clear ownership.
- Have strong protections (admin-layer MFA/SSO where supported, vault storage, time-boxed access, logging/auditing).
- Never be stored in `application.yml`, container images, long-lived pods, or uncontrolled CI systems.
- Have temporary access revoked or secrets rotated after the incident, with all changes reviewed.

**Break-glass is not a Spring Boot fallback account.** If runtime lacks a permission, inspect roles and submit an approved change—**never automatically reconnect as Administrator**.

## 9. Verifying Boundaries with the Runtime User

### 9.1. Preparing Fixtures in an Isolated Environment

The provisioner (not `orders-api`) pre-creates fixture documents:

```text
training.commerce.orders:
  document key: order::rbac-01
  JSON: {"status":"NEW","type":"order","total":150000}

training.commerce.sessions:
  document key: session::rbac-01
  JSON: {"state":"ACTIVE","type":"session"}
```

Verify using the provisioning identity that **both keys actually exist** before testing `orders-api`. If the `sessions` key does not exist, a `DocumentNotFoundException` will **not** prove the user is blocked by RBAC.

### 9.2. ALLOW/DENY Matrix

| Test | Executed as `orders-api` | Passing Result |
| --- | --- | --- |
| **P1** | KV `get("order::rbac-01")` on `orders` | **ALLOW** and `status = "NEW"` |
| **P2** | SQL++ `SELECT ... USE KEYS "order::rbac-01"` | **ALLOW**, exactly one row if app has Query Select |
| **P3** | KV insert random key in `orders`, then read/delete test key | **ALLOW** if app has Data Writer; run only in lab/staging |
| **N1** | KV `get("session::rbac-01")` on `sessions` | **DENY**, specific permission rejection |
| **N2** | SQL++ SELECT on `sessions` | **DENY**, cannot read other keyspace |
| **N3** | Unapproved SQL++ mutation or `CREATE INDEX` | **DENY**; test in isolated environment, never touch shared data |
| **N4** | Call users/roles admin API using runtime credential | **DENY** |

**Defining a valid DENY:** The response must specifically indicate an **authorization failure** for the tested resource/operation. **Never** treat every exception as a successful DENY. Timeouts can come from networking; 401 from wrong passwords; `DocumentNotFound` from missing keys; `CollectionNotFound` from typos. Negative tests must assert the exact failure type rather than `assertThrows(Exception.class)`.

**Do not run destructive commands:** N3/N4 are described at the test-case level. To automate them, use dedicated test resources and non-destructive operations. Never run `DROP INDEX`, `DROP COLLECTION`, or bulk deletes on a shared cluster just to test permissions.

### 9.3. Read-Only KV Smoke Test with Java SDK

The snippet below is the body of a method injected with a Spring Boot-managed `com.couchbase.client.java.Cluster cluster`:

```java
var bucket = cluster.bucket("training");
bucket.waitUntilReady(java.time.Duration.ofSeconds(30));

var orders = bucket.scope("commerce").collection("orders");
var order = orders.get("order::rbac-01");

if (!"NEW".equals(order.contentAsObject().getString("status"))) {
    throw new IllegalStateException("Wrong seed data or keyspace");
}
System.out.println("P1 KV read: ALLOW");
```

**Checkpoint:** The process/test itself must be configured with `CB_APP_USERNAME=orders-api` or an equivalent Enterprise/Capella account. A test run as `Administrator` is a **different** test and does not demonstrate least privilege.

### 9.4. Index-Independent Read-Only SQL++ Smoke Test

```java
var query = cluster.query(
    "SELECT META(o).id AS docId, o.status " +
    "FROM `training`.`commerce`.`orders` AS o USE KEYS $id",
    com.couchbase.client.java.query.QueryOptions.queryOptions()
        .parameters(
            com.couchbase.client.java.json.JsonObject.create()
                .put("id", "order::rbac-01")
        )
);

var rows = query.rowsAsObject();
if (rows.size() != 1 ||
        !"order::rbac-01".equals(rows.get(0).getString("docId"))) {
    throw new IllegalStateException("P2 SQL++ seed query failed");
}
System.out.println("P2 SQL++ SELECT: ALLOW");
```

`USE KEYS` decouples verifying Query Select from **secondary indexes not yet created or online**. Once the lesson moves to derived repository queries like `findByStatus`, verify Query Service, Index Service, the index on `status`, and metadata mapping (Spring Data may add `_class`-type predicates).

### 9.5. Testing N1 Without Swallowing Errors

In an isolated integration test, with key `session::rbac-01` already confirmed to exist by the provisioner:

```java
var sessions = bucket.scope("commerce").collection("sessions");

// EXPECTED: authorization denied by server; do not execute in production.
sessions.get("session::rbac-01");
```

This snippet is strictly a **test probe expected to be denied**; an actual test must assert that the exception/response is an authorization failure matching your **Java SDK and Server versions**, logging a redacted error context. If it returns a document body, that is a **security FAIL**; if it returns `DocumentNotFound`/timeout, that is **INCONCLUSIVE/test setup FAIL**, never a PASS.

### 9.6. Writing a Read-Only Positive JUnit Integration Test

An illustrative test class inside a Spring Boot app with the starter and JUnit Jupiter:

```java
package com.example.orders;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.beans.factory.annotation.Value;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
class OrdersRuntimePermissionsIT {
    @Autowired Cluster cluster;
    @Value("${spring.data.couchbase.bucket-name}")
    String bucketName;

    @Test
    void apiCanReadOnlyItsOrderFixture() {
        assertEquals("training", bucketName,
            "Use an isolated training cluster for this test");
        var orders = cluster.bucket(bucketName)
                            .scope("commerce").collection("orders");
        assertEquals(
            "NEW",
            orders.get("order::rbac-01")
                  .contentAsObject().getString("status")
        );
    }

    @Test
    void apiCanSelectItsOrderViaSqlpp() {
        assertEquals("training", bucketName);
        var result = cluster.query(
            "SELECT META(o).id AS docId " +
            "FROM `training`.`commerce`.`orders` AS o USE KEYS $id",
            QueryOptions.queryOptions()
                .parameters(JsonObject.create().put("id", "order::rbac-01"))
        );
        assertEquals(1, result.rowsAsObject().size());
    }
}
```

**Scope note:** These two read-only tests prove the credential currently holds KV read and SQL++ SELECT on `orders`, **not yet** Data Writer or the operations that must be DENIED. To prove admin separation, also run negative tests N1–N4 on an isolated cluster. Never run this test class as `Administrator`.

In CI, run integration tests using **dedicated test-environment credentials**, never production secrets. Run tests only after fixtures are seeded and permissions configured. When using `@ActiveProfiles("test")`, ensure the test profile cannot accidentally inherit a production `CB_APP_USERNAME` from the runner.

## 10. TTL, CAS, Transactions, and Reactive Still Require Identity Boundaries

| Business Feature | What Runtime Needs | What Not to Self-Grant |
| --- | --- | --- |
| **Document TTL** | KV mutation permission when saving/replacing a document with expiry | `bucket_admin` just to change Max TTL policy |
| **CAS/optimistic locking** | Read permission to fetch CAS and matching write permission to replace/remove | Cluster Admin to avoid `CasMismatchException` |
| **Derived repository queries** | Query Select on accessed collections; matching indexes | Query Manage Index for the API |
| **Reactive CRUD** | Data Reader/Writer for KV, Query roles when executing SQL++ | No separate "Reactive" role exists |
| **Multi-document transactions** | KV/SQL++ permissions on **all participating collections** and configured transaction metadata resources | Bucket-wide/cluster-wide admin just to "make transactions work" |

**Transactions require special checks:** Java SDK transactions may store **ATR (Active Transaction Record)** entries in a metadata collection and switch to Query mode when SQL++ runs inside a transaction. If an app is restricted to `commerce.orders` while metadata resides in another collection, transactions can fail on permissions even when single-document KV works. The fix is designing the **metadata collection and least-privilege roles required for transactions**, not putting an admin secret into the app. Topology/replicas/durability and SDK/Server versions must also align; a 403 is not a durability error.

**End-user API authentication is not Couchbase RBAC:** Even when `orders-api` holds only `data_reader` on collection `orders`, it can still read **every document in that collection** under its service account privileges. If end user A may only view their own orders, the application must verify **tenant ID, ownership, claims, and business policies** before querying the database. Never let end users share the backend's Couchbase credentials directly.

## 11. Troubleshooting After Account Separation

| Symptom | Check First | Resolution |
| --- | --- | --- |
| Authentication error at startup after replacing Administrator with `orders-api` | Wrong secret, user not created, wrong auth domain | Verify exact runtime account and secret; never revert to Admin in production |
| App `findById` PASSES, `save` denied | Missing Data Writer on target collection | Add only the needed KV write role |
| KV CRUD PASSES, `findByStatus` gets 403 | Missing Query Select or query touches another collection | Check roles and actual SQL++ generated by Spring Data |
| SQL++ SELECT fails with no index | Index not online or mismatched | Run migration via `orders-migrator`; never grant DDL to runtime |
| App user cannot view Query Workbench | Query Select does not grant Workbench UI | Test queries via Java SDK/runtime credential |
| `orders-api` can read `sessions` | Broad direct role or group inheritance, wrong credential used | Review groups/role origins and test active identity |
| API can create indexes itself | User holds excess Index Manage/Admin roles | Revoke roles, review CI/runtime secrets, audit |
| Capella times out before auth | Egress IP not allowlisted, DNS SRV, routing, TLS | Check network from app server; do not alter roles blindly |
| 401 right after password rotation | Instances/batch jobs still using credential A or stale secret | Check secret rollout/version and connection lifecycle |
| New credential B works yet A is still active | Old consumers not migrated or infrequent jobs | Locate all consumers before revoking A; during a breach, prioritize emergency block |
| Test N1 returns DocumentNotFound | Fixture key missing or TTL expired | Seed/verify key via provisioner first; never count as DENY |
| Transaction fails while normal KV works | Missing metadata/Query mode permissions or insufficient topology | Review permissions per collection and transaction prerequisites |

**Diagnostic order:** verify **exact credential + exact cluster** → classify KV/SQL++/DDL → inspect actual target resources → inspect direct/group roles → inspect indexes/services → run positive/negative tests. Never use a superuser account as a default workaround, as it hides authorization bugs.

## 12. When Runtime Credentials May Have Been Exposed

This is an **incident response** scenario, distinct from planned rotation:

1. **Scope the exposure:** Which user, environment, effective privileges, where it appeared (image/log/Git/CI), and whether anomalous use occurred. Do not repeat the secret value in tickets.
2. **Contain the risk:** Following security team procedures, urgently revoke/change the password, restrict network access, or lock the user. Compromised admin credentials carry higher priority due to blast radius; weigh disruption and coordinate response.
3. **Provision replacement credentials safely:** Never reuse the old secret; grant least privilege scoped to collections, update the secret store, and roll out the service.
4. **Audit activity:** Review user/group/role changes, DDL queries, bucket/index mutations, and accessed data within log capabilities. Do not assume every document read is logged unless auditing is configured for it.
5. **Eliminate the leak source:** Remove secrets from exposed configs, fix Git/CI/container logs, and tighten access controls. **Merely deleting plaintext in a new commit does not make an exposed secret safe again.**
6. **Post-replacement verification:** Confirm business ALLOW operations succeed, admin and out-of-scope collections are DENIED, and no valid consumers still rely on the old secret; document evidence and postmortem.

A direct benefit of account separation is that if `orders-api` leaks, a properly designed account **cannot** manage users, indexes, or buckets; your response focuses on **the scope it actually held**. However, data inside `orders` could still be read or modified without authorization, so least privilege never replaces threat monitoring, TLS, key rotation, and input/API controls.

## 13. Scenario Exercises

### Exercise 1 — Separate Account Name, Same Excessive Roles

A development team creates a new user `orders-api`, assigns `admin`, and replaces `Administrator` with `orders-api` in `application.yml`. They claim the administrative account has been separated from the app. True or false?

**Suggested answer:** False. The identity name changed, yet **effective permissions remain Full Admin**. Revoke `admin` and assign Data Reader/Writer/Query Select scoped to the exact collection/operations on a supported edition, checking inherited group roles and negative tests. If running Community Edition, collection-level least privilege cannot be simulated like Enterprise; state the environment limitation explicitly.

### Exercise 2 — Query Allowed, Index Missing

`orders-api` uses `findById`, `save`, and `findByStatus`. On first run, `findByStatus` reports no suitable index. Should `query_manage_index` be granted to `orders-api` so Spring Boot creates the index automatically?

**Suggested answer:** No. Run a migration/provisioning job as `orders-migrator` to create the index, wait for it to go online, and keep the runtime account at Data Reader/Writer and Query Select. If the query still fails, inspect the generated SQL++/`_class` metadata and `EXPLAIN` before adding privileges.

### Exercise 3 — Read-Only Reporting Account

A reporting batch job only runs `SELECT` queries by order status on `orders`. It never calls SDK `get(id)` or SQL++ mutations. Design its account.

**Suggested answer:** Create `orders-report` with `query_select[training:commerce:orders]` on Enterprise Server (or equivalent Capella role), with no Data Writer, Index Manage, or Admin. If the report JOINs another collection, add Query Select on that exact collection. Test the report using the report credential itself.

### Exercise 4 — Shared Password Across Staging and Production

An admin team reuses the same password for `staging-orders-api` and `prod-orders-api` because both environments run identical Java code and schema. What is the problem?

**Suggested answer:** The two environments no longer have independent secret boundaries; a leak in staging compromises production, rotation becomes riskier, and auditing is muddied. Separate credentials and secret manager paths per environment; isolate networks, cluster/bucket roles, and CI access.

### Exercise 5 — Inherited Group Broadens Scope

Direct roles for `orders-api` are limited to `training.commerce.orders`, yet a test reading `sessions` succeeds. A group `all-commerce-writers` was previously attached to the user. How do you investigate?

**Suggested answer:** Inspect user/group role assignments, check origins/inherited roles, and verify the exact active user and cluster. A scope- or bucket-level role can cover `sessions`. Remove unnecessary group grants, then re-run N1 and ALLOW tests. Adding narrow direct roles never cancels broad group roles.

### Exercise 6 — Can a Capella Console Login Replace Cluster Access Credentials?

A developer is a Capella Project Owner, logs into the UI, and wants to put their username/password into `spring.couchbase.*`. Should they?

**Suggested answer:** No. Organization/project roles managing Capella and **Cluster Access Credentials** used by SDKs to access data are two separate layers. Create a dedicated credential for `prod-orders-api` under Cluster Access with appropriate scope and store the secret securely. Use Advanced roles when separate Query Select is required on a supported plan.

### Exercise 7 — Negative Test Fails with Wrong Exception Type

A test as `orders-api` reads `session::rbac-01` and gets `DocumentNotFoundException`. The team marks it PASS assuming the user was denied. Why is this insufficient?

**Suggested answer:** Not finding a key is not an authorization failure. Seed a real fixture using the provisioning identity, verify the bucket/collection target, and assert the response is denied **due to permissions**. Timeouts, missing keys, and wrong collections must FAIL or mark INCONCLUSIVE, never PASS.

### Exercise 8 — Zero-Downtime Password Rotation

`prod-orders-api-a` is used by 12 pods and two batch jobs. An engineer creates `prod-orders-api-b` and updates the 12 pods, planning to revoke A immediately. Is that enough?

**Suggested answer:** Not yet. The two batch jobs may still use A on their next scheduled run. Inventory all consumers, test B, roll out the batch jobs, monitor auth errors, confirm zero usage of A, and only then revoke A. During an active secret compromise, prioritize emergency revocation per incident response and coordinate downtime.

### Exercise 9 — Transaction Fails on Missing Permissions

A service has Data Reader/Writer on `commerce.orders`, yet a transaction also uses SQL++ and a metadata collection and fails authorization. Can this be solved by setting `CB_APP_USERNAME=Administrator`?

**Suggested answer:** No. Analyze the transaction operations, Query mode, Query roles on involved collections, and metadata/ATR collection permissions. Also check topology/replicas and durability. Grant only verified required privileges—never switch to Full Admin.

### Exercise 10 — One Container with Two Repositories

`OrdersRepository` and `SessionsRepository` live in different Java packages but share the same `Cluster` and username. Developers believe each repository enforces its own permissions via annotations. Is that true?

**Suggested answer:** No. RBAC applies to the runtime's connection/identity. Annotations choose scope/collection targets; they do not create separate identities. To enforce true privilege separation, separate processes/services/clients with distinct credentials, or design one reviewed account combining required roles alongside business-level authorization.

## 14. Pre-Release GO/NO-GO Checklist

### Identity and Separation of Duties

- [ ] No `Administrator`/Full Admin in Spring Boot API config, container images, runtime secrets, or fallback code.
- [ ] `orders-api` account is separate from `orders-migrator` and administrative operators.
- [ ] Each account has a documented owner, purpose, review cadence/expiry, and environment.
- [ ] Local/test/staging/prod use distinct credentials; production passwords are never reused.
- [ ] Reviewed direct roles, groups, inherited/external mappings, and wildcards across bucket/scope/collection.
- [ ] Runtime accounts hold no Query Manage Index, Scope Admin, Bucket Admin, User Admin, or Full Admin without approved justification.
- [ ] Provisioning accounts are never mounted into normal application deployments.

### Data Permissions and Testing

- [ ] Every API is classified as KV, SQL++ SELECT, SQL++ mutation, index DDL, or schema provisioning.
- [ ] Runtime user holds permissions on the exact keyspace with roles matching edition/Capella plan.
- [ ] Positive tests run using the exact environment-configured runtime account.
- [ ] Negative tests verify denial on out-of-scope collections without treating missing-key/timeout errors as proof.
- [ ] Indexes are pre-provisioned and online; repository queries run without runtime DDL roles.
- [ ] If using TTL/CAS/transactions/reactive, verified actual operation paths and metadata collections touched.
- [ ] Application-level authorization enforces tenant/ownership checks; collection-level RBAC is not mistaken for record-level policy.

### Credentials and Operations

- [ ] Secrets are fetched from a runtime secret manager or secure mount; never committed to Git, hardcoded in `application.yml`, or printed to logs.
- [ ] TLS, DNS, and IP allowlists/private networking for Capella or remote Server are configured per environment.
- [ ] Consumer inventory and A → B rotation/revocation runbook exist for every secret.
- [ ] Verified connection lifecycle and rollout behavior when rotating passwords; never assume the SDK picks up new secrets instantaneously.
- [ ] Audits of user/role/index changes and security errors flow to monitoring with sensitive data redacted.
- [ ] Emergency revocation and recovery procedures exist if credentials leak.

**GO:** Each identity can only perform operations within its responsibility, ALLOW/DENY test suites pass, and secrets/permissions are managed via independent deployment workflows. **NO-GO:** A runtime account still holds Full Admin, can create users/drop indexes/access out-of-scope collections, or the team cannot track where credentials are used.

## 15. Official References

1. [Couchbase Server — Roles and Privileges](https://docs.couchbase.com/server/current/learn/security/roles.html).
2. [Couchbase Server — Authentication Overview](https://docs.couchbase.com/server/current/learn/security/authentication-overview.html).
3. [Couchbase Server — Manage Users and Roles](https://docs.couchbase.com/server/current/manage/manage-security/manage-users-and-roles.html).
4. [Couchbase Server — RBAC REST API / Community Edition restrictions](https://docs.couchbase.com/server/current/rest-api/rbac.html).
5. [Couchbase Server — Authorization API](https://docs.couchbase.com/server/current/rest-api/rest-authorization.html).
6. [Couchbase Server — Manage Passwords](https://docs.couchbase.com/server/current/manage/manage-security/manage-passwords.html).
7. [Couchbase Server — Scopes and Collections](https://docs.couchbase.com/server/current/learn/data/scopes-and-collections.html).
8. [Couchbase Capella — Cluster Access Roles and Credentials](https://docs.couchbase.com/cloud/clusters/cluster-rbac.html).
9. [Couchbase Capella — Manage Cluster Access Credentials and Rotation](https://docs.couchbase.com/cloud/clusters/manage-database-users.html).
10. [Couchbase Capella — Connect to Your Cluster](https://docs.couchbase.com/cloud/get-started/connect.html).
11. [Couchbase Capella — Allowed IP Addresses](https://docs.couchbase.com/cloud/clusters/allow-ip-address.html).
12. [Spring Boot — Working with NoSQL/Couchbase](https://docs.spring.io/spring-boot/reference/data/nosql.html).
13. [Spring Boot — Externalized Configuration and Config Trees](https://docs.spring.io/spring-boot/reference/features/external-config.html).
14. [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html).
15. [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html).
16. [Couchbase Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html).
17. [Couchbase Java SDK — Error Handling](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html).
18. [Couchbase Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions.html).

## Summary

**Separating application accounts from administrative accounts** means separating **identities, secrets, effective permissions, target environments, and operational lifecycles**—not merely inventing another username. In Spring Data Couchbase, `orders-api` needs only the permissions for the KV and SQL++ operations it actually performs; indexes, schemas, users, and cluster settings belong to distinct provisioning/admin identities.

Only when a team proves that `orders-api` **can read/write orders yet cannot manage users, indexes, or access out-of-scope collections**, backed by secret management and rotation procedures, has the system met this lesson's goal. This model protects advanced features such as `CouchbaseTemplate`, CAS, TTL, transactions, and reactive APIs without handing administrative power to a continuously running HTTP service.
