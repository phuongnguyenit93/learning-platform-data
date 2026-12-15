# Database credentials: attack surface of database authentication secrets

A **database credential** is information or proof of identity provided by a user, application, or workload to authenticate when connecting to a database. Credentials may include passwords, username/password pairs in connection strings, certificates, client keys, short-lived tokens, cloud IAM identities, or workload identity attributes mapped to a database principal.

Database credentials are typically high-value targets because they unlock access to business data, personal data, transactions, configurations, and sometimes other authentication data. An application credential may be used across thousands of requests and outlive a single container's lifecycle. If credentials leak via source code, images, CI/CD, logs, backups, or developer machines, an attacker can access the database over another network path, extract data, modify records, or establish persistence with a new account.

In managing the data-store attack surface, organizations must inventory **who or which workload connects to the database**, where credentials are issued, how they are stored and distributed, what permissions the database principal holds, which network paths connections traverse, how credentials are rotated/revoked, and which copies might contain secrets. The goal is for every workload to have a distinct identity, least privilege, clear credential lifecycle management, and the ability to detect and respond when credentials are exposed.

## What do database credentials include?

Credentials are the proof used to establish identity when connecting. They differ from authorization policies, even though both work together to determine access.

| Credential Type | Examples | Control Points |
|---|---|---|
| Password-based | Username and password of a database role | Strength, storage, distribution, rotation, and reuse |
| Connection string | String containing host, database, username, password, and TLS parameters | Do not log raw strings; mask secrets and restrict config access |
| Client certificate | Certificate and private key used for mutual TLS or client authentication | Trusted CA, private key protection, expiry, rotation, and revocation |
| Short-lived access token | Token issued by cloud IAM or an identity provider | Issuer, audience, scope, expiry, and refresh/revocation capability |
| Workload identity | Service account, cloud role, or workload identity | Trust relationships, token exchange permissions, and mapping to DB principals |
| Kerberos / integrated authentication | System ticket or identity | Realm, delegation, ticket lifetime, and service account privileges |
| SSH tunnel / proxy credential | Credential to access a bastion or database proxy | Separate tunnel privileges from DB privileges; audit and restrict targets |

Some systems combine multiple layers. For example, a workload uses a cloud identity to obtain a short-lived token, connects through a private endpoint, and authenticates to the database with that token. Another system uses mTLS to a proxy, which maps the workload identity to a database role. Record each layer separately rather than collapsing everything into a single "password" field.

### Credential, principal, and permission

- **Credential:** proof sent or presented for authentication.
- **Principal:** identity determined by the system after authentication, such as a DB role, user, service account, or workload identity.
- **Permission:** actions the principal is permitted to perform, such as connect, select, insert, update, execute, or administer.
- **Secret store:** system storing and distributing credentials or secrets under access control.
- **Rotation:** replacing a credential with a new value or key through a controlled process.
- **Revocation:** invalidating a credential or privilege to prevent further use.

A valid credential does not mean the principal should read every table. Conversely, narrow permission policies do not help if credentials are shared and an attacker can impersonate a workload. Manage authentication and authorization as two distinct layers.

## Where do database credentials reside in the architecture?

One application may have multiple connection paths to the same database: API runtime, workers, migration jobs, reporting services, backup agents, monitoring tools, data pipelines, and operations staff. Each path needs an appropriate principal and permissions.

~~~mermaid
flowchart LR
    DEV[Developer / operator] -->|Approved access| IDP[Identity provider]
    CI[CI/CD pipeline] -->|Deploy identity| SECRET[Secret manager / workload identity]
    API[Application API] -->|Workload identity| SECRET
    WORKER[Background worker] -->|Separate identity| SECRET
    MIGRATION[Migration job] -->|Migration credential| SECRET
    SECRET -->|Short-lived token / secret| CONNECT[DB client / connection pool]
    CONNECT -->|TLS / private route| DB[Database endpoint]
    DB --> ROLE[Database principal and grants]
    ROLE --> DATA[(Schemas / tables / records)]
    AUDIT[Identity, cloud and DB audit] -. observe .-> SECRET
    AUDIT -. observe .-> DB
~~~

This diagram is a conceptual model. A secret manager may not be needed if the platform issues short-lived credentials directly to workloads; there may also be a proxy or database gateway in between. When mapping, identify where credentials are created, where they are exchanged, where they appear in plaintext in memory, and where the database actually verifies the principal.

## Types of principals and access paths to inventory

Do not use a single shared DB account across all components. Common principals:

| Principal / Consumer | Purpose | Permissions to Review |
|---|---|---|
| Application runtime | Handling business requests | Only operations on required schemas/tables/rows |
| Background worker | Processing asynchronous jobs | Only permissions needed for assigned job types |
| Migration role | Schema changes and migrations | Dedicated DDL privileges, used only in pipelines or deployment windows |
| Read-only/reporting | Reporting queries | SELECT on permitted views/schemas; export limits |
| Backup service | Backup and restore | Platform-specific backup/restore privileges; protect copies |
| Monitoring agent | Collecting health/metrics | Read-only access to required metadata and statistics |
| Replication user | Data synchronization or replicas | Dedicated replication privileges, restricted by source and purpose |
| DBA/operator | Database administration | Personal identity, MFA, temporary privileges, and auditing |
| Data pipeline / ETL | Import, export, or transformation | Permissions scoped by dataset, job, and duration |
| Third-party integration | Partner connections | Dedicated principal, narrow scope, rotation, and source controls |

Some tools need elevated privileges to bootstrap or maintain databases. Grant those privileges to a separate principal, use them only when needed, and audit their use. Never let the application runtime inherit DBA privileges or user/role creation rights simply because migrations once ran with the same connection string.

## Where credentials originate and where they can leak

Credentials can appear across many stages: design, build, deploy, runtime, operations, backup, and incident investigation.

| Location | How Credentials Can Appear | Controls |
|---|---|---|
| Source code | Hardcoded passwords or connection strings | Secret scanning, review, and revoking committed credentials |
| Git history | Secrets removed from current files but still in old commits | Rotate immediately; handle history per procedure and check forks/caches |
| CI/CD variables | Pipeline variables or build logs containing secrets | Protected variables, masking, environment scoping, and short-lived identities |
| Container images | Secrets copied into layers, configs, or build arguments | Multi-stage builds, avoid embedding secrets in images/layers, scan artifacts |
| Deployment manifests | Secrets written directly in YAML or Helm values | Secret references, external secret integration, and RBAC |
| Kubernetes Secrets | Base64 data in objects or manifests | Encryption at rest, least-privilege RBAC, secret stores, and auditing |
| Environment variables | Secrets residing in process environments | Restrict process inspection, crash dumps, debug endpoints, and logs |
| Mounted files | Credentials in files mounted into containers | Permissions, read-only mounts, lifecycle, and limiting readable containers |
| Application configs | Connection strings in config files or templates | Secret references, file permissions, and avoiding diagnostic output |
| Application logs | Drivers or exceptions printing connection strings | Redaction, log reviews, and avoiding secret logging |
| APM / traces | Span attributes or error contexts containing DB URLs | Data scrubbing, field allowlists, and agent config reviews |
| Crash / heap dumps | Secrets in memory snapshots | Restrict dumps, encryption, access permissions, and retention |
| Backups / snapshots | Secrets in configs, database dumps, or images | Encryption, access policies, retention, and disposal |
| Developer workstations | `.env` files, shell history, IDEs, local DB clients | Device security, secret managers, and personal credentials |
| Tickets / chat / docs | Secrets pasted for debugging | Never share secrets; use references and revoke if exposed |
| Third-party tools | Plugins, migration tools, or monitoring agents storing credentials | Vendor review, separate scopes, rotation, and auditing |

Removing a secret from the current file does not invalidate the old credential. If a credential was ever committed, printed to logs, or baked into an image, assess where it spread and rotate/revoke based on impact.

## Static credentials vs. short-lived credentials

### Static Credentials

Static credentials are usually passwords or keys that remain valid until changed manually or on a schedule. Their advantage is easy integration across many databases and drivers; their disadvantage is that they are easy to copy, long-lived, and hard to track across all consumers.

Risk increases when:

- One password is shared across multiple services or environments.
- Credentials have no owner or expiration date.
- Secrets reside in images, repositories, or developer machines.
- No audit exists to identify who used them.
- Rotation requires manual updates across many deployments.
- Credentials hold broad privileges without network restrictions.

If long-lived passwords must be used, issue them per workload, store them in a secret manager, restrict DB privileges, protect transport, and establish a tested rotation schedule.

### Short-Lived Credentials and Workload Identity

Short-lived credentials are issued based on workload identity and expire after a set duration. They reduce the usable window of an exposed secret and can eliminate storing long-lived passwords in applications.

Example mechanisms:

- Cloud workload identities exchanged for tokens with an audience scoped to the database.
- Database IAM authentication issuing short-lived connection tokens.
- Client certificates automatically issued and rotated with the workload lifecycle.
- Identity-aware proxies verifying workloads and granting connection access.

Short-lived does not automatically mean secure. Protect token issuance permissions, trust relationships, audiences, private keys, and metadata endpoints. If a workload is compromised, an attacker can still use current tokens or request new ones within the workload's scope. Minimize the source identity's privileges and maintain the ability to revoke or block new issuance.

## Secret managers and credential distribution

A secret manager or cloud key management ecosystem provides controlled secret storage, read auditing, and rotation support. During design, answer:

- Who can create, update, read, delete, and recover secrets?
- Which identity does a workload use to authenticate to the secret manager?
- Are secrets separated by application, environment, account, and database?
- Can a secret be read by every pod in a namespace, or only specific workloads?
- Are version, rotation state, expiry, and owner tracked?
- Do applications receive secrets via API, sidecar, agent, or file mount?
- How long are secrets cached, and how do consumers update upon rotation?
- Do audit logs record the principal, secret version, and access outcome?

### Separating Secret Store and Database Permissions

Permission to read a secret manager should not automatically grant database administrative privileges. A workload only needs to read its own secrets; an operator may manage metadata without reading plaintext; a key administrator may manage encryption keys without querying data. Separation of duties reduces the risk that a single compromised account can both obtain credentials and erase traces.

### Environment Variables and Mounted Files

Environment variables are a common way to pass configuration, but secrets in the environment can appear in process inspection, crash dumps, debug outputs, or child processes depending on OS and permissions. Mounted files can mitigate some risks but still require strict permissions, read-only mounts, and controls over which containers/processes can read them.

No single distribution mechanism fits all platforms. Prefer workload identities or secret manager integrations with rotation; if using file mounts, restrict permissions and watch for updates; if using environment variables, avoid logging environments and limit process access.

### Kubernetes Secrets

Kubernetes Secrets are represented in the API as base64-encoded data when displayed or serialized in standard formats; base64 is not encryption. Ensure you:

- Enable encryption at rest for Secret data in etcd per cluster configuration.
- Restrict RBAC so only required service accounts can get/list/watch specific Secrets.
- Avoid granting list/watch permissions on all Secrets in a namespace unnecessarily.
- Never commit plaintext or base64 Secrets into Git.
- Use an external secret manager or CSI integration where appropriate.
- Limit which pods can mount each Secret and avoid mounting broadly across containers.
- Protect etcd backups, API audits, and the control plane.
- Monitor changes to Secrets, service accounts, and role bindings.

Kubernetes Secrets must still be treated as sensitive secrets. Permission to create pods in a namespace can indirectly permit mounting Secrets that the pod creator can reference, depending on RBAC/admission controls and policies. Assess workload creation/modification rights alongside Secret read permissions.

## Database authentication and TLS

Credentials should never be transmitted over unprotected connections. For networked databases, verify:

- TLS is required for client connections whenever data or credentials traverse a network.
- Clients verify certificate chains and hostnames/server identities.
- Certificate verification is never disabled as a temporary workaround.
- CA bundles are distributed and rotated under control.
- mTLS/client certificates map to the correct principals if supported by the database.
- Proxies or poolers do not strip identity information needed for auditing.
- TLS termination points and downstream hops are clearly documented.

Simply enabling an "SSL" option is insufficient if the client does not verify the server certificate. An encrypted connection without destination verification can still connect to an impersonating server in certain threat models.

## Least privilege for database principals

A credential has a safe blast radius only when its corresponding principal holds appropriate permissions. Never use owner or superuser accounts as application runtime accounts.

Principles:

1. Separate runtime, migration, reporting, backup, replication, and admin principals.
2. Grant CONNECT only to necessary databases.
3. Restrict schemas, tables, views, sequences, stored procedures, and columns by need.
4. Use read-only roles for read-only workflows.
5. Restrict CREATE, ALTER, DROP, CREATE ROLE, SUPERUSER, or equivalent privileges.
6. Enforce tenant/object permissions at the application layer or via appropriate database mechanisms.
7. Periodically review unused privileges and role memberships.
8. Never share one DB credential across dev, staging, and production.

PostgreSQL example illustrating separation of a runtime role and schema/table grants:

~~~sql
CREATE ROLE orders_runtime LOGIN;
GRANT CONNECT ON DATABASE orders_db TO orders_runtime;
GRANT USAGE ON SCHEMA app TO orders_runtime;
GRANT SELECT, INSERT, UPDATE ON TABLE app.orders TO orders_runtime;
GRANT USAGE, SELECT ON SEQUENCE app.orders_id_seq TO orders_runtime;
~~~

This is a reference privilege example; adjust to actual schemas, tables, sequences, and behavior. If runtime does not need to modify all columns, use column-level privileges or stored procedures. Never grant object creation or role management privileges to runtime merely so migrations can run.

Migrations should use a dedicated principal with required DDL rights inside a protected pipeline. Once migration finishes, that credential does not belong in the runtime container.

## Connection strings, pools, and in-memory credentials

Connection strings typically contain host, port, database, username, password, TLS options, and sometimes proxy parameters. A connection string is a secret if it contains passwords, tokens, or sensitive connection details. Avoid:

- Printing raw connection strings at startup or in exceptions.
- Putting connection strings into metric labels, trace attributes, or crash reports.
- Passing connection strings via command-line arguments where they can be listed.
- Sharing connection strings across multiple services.
- Storing them in config files baked into images.
- Using improper URL parsers that misdecode special characters in passwords or log them.

Connection pools hold authenticated connections open for a period of time. Consequently, rotating a password or certificate does not necessarily close existing connections. Understand:

- When does the pool open new connections?
- Are credentials read once at startup or refreshed periodically?
- Are open connections closed when credentials are revoked?
- Can the pool recreate connections when a secret version changes?
- Are reasonable timeouts, max lifetimes, and retries configured?
- Does a pool shared across multiple tenants or principals mix identities?

Short-lived credentials can expire while a connection pool still holds open connections; exact behavior depends on the database and authentication mechanism. Align pool lifetimes and refreshes with token/certificate lifetimes, handle authentication errors when opening new connections, and avoid infinite retries with expired credentials.

## Example connecting with a secret provider and TLS

The Node.js example below illustrates an internal secret provider adapter returning current credentials. This is not a specific vendor API; the adapter must authenticate via workload identity and never log secrets.

~~~javascript
const { Pool } = require("pg");
const { readFileSync } = require("node:fs");

async function createDatabasePool(secretProvider) {
  const credential = await secretProvider.get("production/orders-db");

  return new Pool({
    host: process.env.DB_HOST,
    port: Number(process.env.DB_PORT || 5432),
    database: "orders",
    user: credential.username,
    password: credential.password,
    ssl: {
      ca: readFileSync(process.env.DB_CA_FILE, "utf8"),
      rejectUnauthorized: true
    },
    connectionTimeoutMillis: 5000,
    max: 10
  });
}
~~~

In production applications, handle secret versions, refreshes, pool replacement, and closing old pools during rotation. Never log the credential object or full pool configuration. Protect the CA file and update it according to the certificate lifecycle. If the database supports IAM tokens or workload identities directly, prefer those mechanisms over long-lived passwords.

## Rotation: replacing credentials without disruption

Rotation is the process of replacing the current credential with a new one and retiring the old credential. Effective rotation coordinates the database, secret manager, workloads, connection pools, jobs, migrations, backups, and operational tooling.

### Reference Rotation Workflow

1. Identify the owner, principal, consumers, secret version, and all places using the credential.
2. Check whether parallel credentials or overlap mechanisms are supported.
3. Create the new credential with equal or narrower privileges; never expand privileges during rotation.
4. Update the secret manager or identity binding with the new version.
5. Roll out consumers in waves; verify new connections succeed over TLS with the intended DB principal.
6. Monitor connection pools, authentication errors, latency, retries, and query behavior.
7. Wait for old connections to age out or drain old pools on schedule.
8. Revoke the old credential and verify no legitimate callers still use it.
9. Record audit details, versions, timestamps, and evidence; update the inventory.

### Two Parallel Credentials

If the database permits, create a new principal or password while the old credential remains valid. Gradually migrate consumers to the new credential; after verifying all consumers, revoke the old credential. Avoid leaving both credentials with broader privileges than necessary or active indefinitely.

Some databases do not allow multiple simultaneous passwords on the same role or impose specific rotation limits. In those cases, use two temporary roles with equivalent permissions, a rotation-aware proxy, or IAM tokens. Evaluate transactions, object ownership, and default privileges before switching roles.

### Rotating Certificates and Tokens

Certificate rotation requires overlap between old and new trust bundles when changing CAs; clients and servers must update in order to avoid dropping connections. Short-lived tokens typically refresh automatically, but token issuance rights and audiences must be tightly controlled. Rotation differs from revocation: rotation is a planned replacement, whereas revocation invalidates credentials when exposed or no longer authorized.

## Revocation and responding to compromised credentials

When credential exposure is suspected, immediately limit further use and determine the blast radius. Specific steps depend on the database and incident severity, typically including:

- Identify the affected credential, principal, DB endpoint, secret version, and consumers.
- Block or revoke the credential; disable the role or certificate if needed.
- Revoke related tokens, cloud sessions, key grants, and secret manager access.
- Block network paths if emergency isolation is required.
- Terminate connection pools or existing sessions if revoking the credential does not automatically sever active connections.
- Inspect logins, query audits, role changes, exports, replication, and anomalous data access.
- Check whether the secret appeared in Git, images, CI logs, backups, dumps, traces, or developer machines.
- Issue new credentials and deploy via a trusted channel after removing the root cause.
- Assess read/modified/deleted data and notification obligations per organizational policy.
- Preserve evidence and document the timeline, principal, IPs, queries/actions, and outcomes.

Changing a password without revoking sessions, tokens, or secret-store copies may fail to terminate unauthorized access. Similarly, removing a secret from a CI variable does not invalidate the old credential. Address identities, active sessions, privileges, and secret copies together.

## Cloud IAM authentication and managed databases

Managed databases often integrate with cloud provider IAM so workloads use identities instead of long-lived passwords. This reduces secret sprawl but requires accurate trust and permission configuration.

Questions to answer:

- Which workload identities are permitted to generate connection tokens?
- Do tokens have appropriate audience, scope, and lifetime?
- How are database principals mapped from cloud principals?
- Do roles hold permissions only on the right databases/schemas/tables?
- Where are tokens generated, and can they be logged or cached too long?
- Can a workload obtain another node's or role's credentials via metadata endpoints?
- Are cross-account/project permissions allowed, and what are the trust conditions?
- When a workload is deleted or a role revoked, do DB privileges expire promptly?

Do not assume IAM authentication automatically enforces least privilege inside the database. Cloud IAM may authorize "connect," while DB roles still govern which queries are allowed. Review both layers and ensure tokens cannot be used against other services.

## Backups, replicas, migrations, and data pipelines

Database credentials do not serve application runtimes alone. Auxiliary data tasks often carry broad privileges and receive less scrutiny:

- Backup agents can read or export the entire database.
- Restore jobs can overwrite data or create new databases.
- Replication users can read change streams and broad datasets.
- Migration pipelines can ALTER/DROP schemas.
- ETL/export tools can read many tables and write to external systems.
- Monitoring agents can read metadata, query statistics, or system catalogs.
- Data science notebooks can save credentials inside files or outputs.

Each component requires a dedicated principal, narrow permissions, and appropriate lifetime. Backup credentials must not be used by applications; migration credentials must not reside in runtime images; reporting roles must not hold write access to business data. Backups, snapshots, dumps, and artifacts need encryption, access policies, retention, and secure disposal.

## Common attack paths via database credentials

| Attack Path | Risk-Increasing Conditions | Controls |
|---|---|---|
| Hardcoded secrets | Passwords/connection strings in source code | Secret scanning, rotation, and migrating to a secret provider |
| Git history exposure | Committed secrets remain in history or forks | Revoke credentials, inspect copies, and clean/handle history |
| CI/CD leakage | Broadly accessible build logs, artifacts, or variables | Protected variables, short-lived identities, and log masking |
| Container image leakage | Secrets copied into layers or image configs | Never bake secrets into images; scan artifacts and rebuild |
| Kubernetes Secret exposure | Broad RBAC; base64 mistaken for encryption | Encryption at rest, RBAC, external secrets, and auditing |
| Environment/log leakage | Process env, traces, exceptions, or dumps containing secrets | Redaction, permissions, and restricting dumps |
| Shared DB accounts | Multiple workloads using the same principal | Separate identities, separate roles, and per-caller auditing |
| Excessive DB privileges | Runtime using owner/superuser | Least privilege and separating migration/admin |
| Stale credentials | Credentials lacking owner or rotation | Inventory, expiry, rotation, and revocation |
| Metadata credential theft | SSRF or pods reaching metadata/node roles | Workload identity, metadata protection, and egress policies |
| Connection string exposure | Raw DB URLs in logs/tickets | Masking and secret references |
| Backup/snapshot leakage | Copies containing configs/credentials or sensitive data | Encryption, access control, and retention |
| Cross-environment reuse | Same password across dev/staging/prod | Separate principals and secrets per environment |
| Token replay | Long-lived tokens or overly broad audiences | Short lifetimes, audience restrictions, and revocation |
| Unauthorized secret reads | Workloads permitted to read other services' secrets | Per-workload secret ACLs and auditing |
| Session persistence | Password changed while old connections/sessions stay active | Close sessions/pools and verify revocation |

## Designing a database credential inventory

Every credential or principal needs a record tracking owner, consumers, privileges, and lifecycle. Never store actual secret values in the inventory.

| Field | Details to Record |
|---|---|
| Credential ID | Reference identifier, not the secret value |
| Database / endpoint | Engine, cluster, database, and environment |
| Principal | DB role, user, workload identity, or certificate identity |
| Credential type | Password, token, certificate, IAM, or integrated auth |
| Owner | Technical/business team and accountable individual |
| Consumers | API, worker, migration, backup, monitoring, or operator |
| Secret source | Secret manager, workload identity provider, or certificate authority |
| Delivery method | API, agent, sidecar, file mount, environment, or proxy |
| Permissions | CONNECT, schema/table/column, procedures, admin, and role memberships |
| Network path | Private endpoint, proxy, subnet, TLS hops, and allowed sources |
| TLS / certificate | CA, hostname verification, client cert, and expiry |
| Rotation | Cadence, trigger, overlap, automation, and last rotated |
| Revocation | Disable role, revoke token/cert, terminate sessions, and owner |
| Exposure locations | Repos, CI/CD, images, logs, dumps, backups, and workstations |
| Audit / monitoring | Logins, failed auth, role changes, query audits, and alerts |
| Lifecycle | Proposed, active, rotating, revoked, or retired |
| Evidence / last verified | Secret reference, policy, test, audit, and verification date |

Never record passwords, tokens, private keys, raw connection strings, or secret contents. Use secret identifiers/versions and references to protected systems. If a credential is shared across multiple consumers, document dependencies and a separation plan; do not hide the issue behind a single generic owner.

## Workflow for discovering and assessing database credentials

### 1. Define Data Store Scope

List database clusters, instances, endpoints, accounts/projects, regions, environments, replicas, and proxies. Identify data types, owners, and connecting systems. Include managed databases, self-hosted databases, caches, or data services with separate credential mechanisms if in scope.

### 2. Discover Principals and Consumers

Cross-check DB users/roles, cloud IAM bindings, secret managers, application configs, deployment manifests, CI/CD, migrations, backups, and monitoring. Record which principal is used by which workload. Do not rely solely on role or secret names; verify via configurations and audits.

### 3. Trace Secret Sources and Distribution Paths

Determine where credentials are created, who can read them, how they enter runtime, how long they are cached, and where copies may be written. Inspect source repositories, image builds, deployments, environments, file mounts, logs, traces, and backups under approved permissions.

### 4. Assess Authentication and Network Paths

Verify passwords/tokens/certificates, issuers, audiences, expirations, TLS, hostname verification, private endpoints, and proxies. Check whether credentials can be used from unintended networks or workloads.

### 5. Assess DB Privileges

Review role memberships, CONNECT, schema/table/column grants, procedures, DDL, replication, admin, and role-creation rights. Compare privileges against actual consumer tasks. Check whether runtime uses migration or DBA credentials.

### 6. Inspect Rotation and Revocation

Review last rotated date, expiry, owner, overlap, secret versions, connection pools, and session lifetimes. Verify procedures for exposed secrets, deleted workloads, or retired principals. Confirm old credentials are disabled after rotation.

### 7. Safe Testing

Use test principals and test databases. Confirm consumers connect only with issued identities, read/write only required objects, TLS verifies the server, expired tokens are rejected, and revoked credentials cannot open new connections. Never guess passwords, extract real data, or use production credentials out of scope.

### 8. Document, Prioritize, and Update the Inventory

Record credential ID, principal, consumers, secret source, permissions, network, rotation, exposure locations, owner, evidence, and priority. Track remediation and update whenever adding services, changing databases, switching secret providers, or adjusting permissions.

## Example: separating credentials for Orders API and migrations

A SaaS platform has an Orders API serving requests and a pipeline deploying schema changes. Both connect to PostgreSQL for different purposes.

| Component | Identity | Permissions | Credential Source |
|---|---|---|---|
| Orders API runtime | orders_runtime | CONNECT, minimal DML on business tables | Runtime workload identity/secret provider |
| Migration pipeline | orders_migrator | Required DDL during deployment windows | CI/CD deploy identity and short-lived secret |
| Reporting worker | orders_report | SELECT on approved reporting views | Dedicated workload identity |
| DBA | Personal identity | Administrative privileges via JIT/approval | Identity provider with MFA |

Runtime flow:

1. Orders API runs under its own workload identity.
2. That workload identity is authorized to fetch credentials/tokens scoped solely to the orders database.
3. The DB client connects over a private endpoint with TLS and certificate verification.
4. The database authenticates the `orders_runtime` principal.
5. The role can access only required schemas/tables.
6. The application never logs connection strings or secrets.
7. Connection pools refresh/close in line with credential lifetimes.

Migration flow:

1. The pipeline is triggered by an approved release.
2. The CI/CD identity obtains short-lived migration credentials.
3. The migration job runs under a dedicated DDL role.
4. The job logs an audit trail of migration ID, actor, version, and result.
5. The credential expires or is revoked after the deployment window.
6. Runtime cannot read or use migration secrets.

This design reduces the chance that a bug in the API runtime escalates into schema modification or database administration privileges. Verify that the migration role is not accidentally attached to the runtime deployment and that the pipeline does not persist credentials in artifacts.

## Prioritizing database credential risks

Factors to consider when ranking:

- Does the credential hold superuser, owner, DDL, replication, or full-read access?
- Is the credential used by an Internet-facing service, a workload vulnerable to SSRF, or developer machines?
- Is the secret present in Git, images, logs, backups, or tickets?
- Do multiple consumers share a principal or password?
- Is the credential long-lived, ownerless, or unrotated?
- Do secret manager/IAM policies allow a workload to read other services' secrets?
- Is the DB endpoint reachable from unnecessary networks?
- Is TLS verification disabled or the trust bundle unmanaged?
- Are logins, role changes, queries, and secret accesses audited?
- Was the credential rotated while old sessions/pools remain active?

| Priority | Indicative Signals | Action |
|---|---|---|
| Critical | Privileged credential exposed or unknown principal able to access sensitive data | Revoke/disable, close necessary sessions, investigate audits, and assess impacted data |
| High | Runtime uses shared/broad credentials, secret in repo/image/logs, or no owner | Separate principals, migrate to secret provider, reduce privileges, and rotate |
| Medium | Rotation, TLS, inventory, or auditing incomplete without direct exposure observed | Complete controls and verify on schedule |
| Low | Dedicated identity, least privilege, short-lived/managed credentials, and auditing in place | Maintain periodic reviews |

This is a reference framework. Actual prioritization should reflect data sensitivity, effective privileges, reachability, evidence of credential use, and the spread of secret copies.

## Testing and verification after remediation

Testing should prove authentication, authorization, and credential lifecycle controls:

- Valid principals connect to the intended database/endpoint.
- Unauthorized principals are rejected.
- Runtime cannot use migration or DBA credentials.
- Roles cannot read/write tables, schemas, or tenants outside their grants.
- Tokens with wrong issuer/audience, expired tokens, or invalid certificates are rejected.
- Clients verify server certificates and hostnames.
- Secrets do not appear in source, image layers, logs, traces, command lines, or artifacts.
- Workloads can read only secrets assigned to them.
- Rotation transitions consumers to new credentials and revokes old ones.
- Connection pools open new connections with new credentials and handle existing sessions as planned.
- Revocation blocks new connections; active sessions are handled per incident policy.
- Backups, dumps, DLQs, or snapshots containing credentials are protected and under retention.
- Audits trace principal, timestamp, connection source, and privilege changes.

Use test databases, mock principals, and non-sensitive data. Never run brute-force attacks, password spraying, or production data extraction. If a production secret is discovered in a repository or log, do not copy it into reports; record the reference location, revoke it per procedure, and preserve necessary evidence.

## Maintaining the inventory across the lifecycle

Database credentials change when services are added, databases change, workloads move clouds, secret managers change, or roles are adjusted. Update the inventory when:

- Adding databases, replicas, proxies, schemas, or endpoints.
- Adding or removing workloads, migration jobs, backup agents, reporting consumers, or integrations.
- Creating new principals/roles or modifying role memberships.
- Changing passwords, certificates, token issuers, audiences, or workload identities.
- Changing secret managers, CSI drivers, Kubernetes Secrets, or credential delivery methods.
- Changing DB privileges, network routes, private endpoints, or TLS policies.
- Changing connection pools, token refreshes, session lifetimes, or proxies.
- Discovering secrets in Git, images, CI logs, dumps, traces, or workstations.
- Rotating, revoking, disabling, or retiring credentials.

Integrate secret scanning, dependency reviews, and permission reviews into CI/CD. Do not check only current files; monitor Git history and artifacts. When a service is retired, revoke its DB roles, secret access, IAM bindings, certificates, and network rules; verify no active sessions or consumers remain.

Useful metrics include percentage of credentials with owners, percentage of workloads with dedicated principals, percentage using short-lived identities, count of privileged credentials, count of overdue rotations, secrets detected in repos/images/logs, consumers sharing credentials, revocation time after incidents, and percentage of database connections enforcing TLS verification.

## Common misconceptions

- **Credentials are just passwords.** Certificates, tokens, IAM identities, Kerberos tickets, and connection strings can also be credentials or contain secrets.
- **Secrets in a private repository are safe.** Anyone with read access to the repo, forks, CI, or backups can still obtain them; Git history retains old versions.
- **Base64 is encryption.** Base64 is only encoding; Kubernetes Secrets still need encryption at rest and RBAC.
- **Changing a password revokes all access.** Active sessions, connection pools, tokens, or secret copies may remain valid.
- **One shared DB account is easier to manage.** It destroys accountability and widens blast radius when credentials leak.
- **Applications need DBA privileges to avoid permission errors.** Runtime should hold minimal business permissions; migrations/admin use separate principals.
- **Enabling TLS means the server is verified.** Clients must verify the certificate chain and hostname.
- **A secret manager automatically makes workloads secure.** Workload identities and secret read policies can still be overly broad.
- **Short-lived tokens cannot be abused.** Tokens can still be stolen and used within their validity window; audiences and privileges must be narrow.
- **Rotation is just changing the secret value.** Consumers, pools, sessions, backups, jobs, and old credentials must all be coordinated.
- **Not logging passwords prevents credential leaks.** Connection strings, tokens, certificate material, environment dumps, and traces can also leak secrets.
- **Internal databases do not need strict credential controls.** SSRF, compromised workloads, and developer machine credentials can create access paths.

## Self-check

1. Distinguish credential, principal, and permission in database connections.
2. Where in the application lifecycle can database credentials leak?
3. What are the pros and cons of static credentials versus short-lived workload identities?
4. Why should runtime roles be separated from migration and DBA roles?
5. What does base64 in Kubernetes Secrets mean, and what additional controls are required?
6. How does TLS encryption differ from server certificate verification?
7. Why must rotation account for connection pools and existing sessions?
8. How does revocation differ from rotation in purpose and timing?
9. Which fields belong in a Database Credential Inventory without storing secret values?
10. When a credential leak is detected, which layers must be revoked or investigated?

## Conclusion

Database credentials are direct access paths to data stores and can appear across many components from source code, CI/CD, containers, and secret managers to runtime, logs, and backups. Secure management requires identifying principals and consumers, isolating credentials per workload, restricting database permissions, protecting TLS channels, distributing secrets under control, and operating rotation/revocation in sync with connection pools and sessions. Combining workload identity, secret managers, least privilege, auditing, and lifecycle inventory reduces the likelihood of credentials leaking, being reused, or escalating into out-of-scope data access.
