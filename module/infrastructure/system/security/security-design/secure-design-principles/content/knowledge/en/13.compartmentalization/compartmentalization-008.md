# Reducing Blast Radius Upon Compromise

A report-export service suffers a remote code execution vulnerability. If the service runs with permissions to read the entire database, access every tenant, load all secrets, and deploy across other services, a single compromise can trigger a system-wide incident. Conversely, if the service reads only its required dataset, uses a dedicated identity, cannot reach the control plane, and writes only to a temporary store, the impact of that exact same flaw can be sharply contained.

That is the goal of **compartmentalization**: structuring a system into **relatively separated trust domains and failure domains**, so that when an account, workload, or component is compromised, the attacker **does not automatically gain privileges over other zones**. This principle does not promise to stop every attack; it focuses on a very practical question: **if one part loses control, how much data, functionality, and infrastructure can still be affected?**

Within **Secure Design Principles**, compartmentalization complements **least privilege**, **secure defaults**, **defense in depth**, **fail secure**, **trust boundary** identification, and **attack surface reduction** before deployment. A secure design does not only ask "how do we prevent intrusion?"; it must also ask "what stops an incident from spreading after an intrusion succeeds?"

## 1. What is blast radius and how is it evaluated?

**Blast radius** is the scope of assets, identities, functions, or users that can be impacted by an incident originating at a specific point. In security, an incident may be:

- A compromised employee account or leaked access token.
- Unauthorized code execution inside a container, virtual machine, or server.
- A producer/consumer receiving a malicious event or a forged job.
- An API missing authorization checks, leading to cross-tenant data leakage.
- A service account granted faulty IAM permissions, able to read secrets or delete backups.
- A manipulated control plane altering configurations across many workloads.

Blast radius must be evaluated across **multiple dimensions**, not just server counts:

| Assessment dimension | Question | Bounding example |
|---|---|---|
| **Data** | How many records, tenants, or buckets can a compromised workload read/modify/delete? | Permissions by table, row, tenant, object prefix, and key. |
| **Identity/privilege** | Whom can it impersonate, which tokens can it mint, or can it self-grant roles? | Dedicated workload identity; no impersonation or IAM editing. |
| **Network/lateral** | Which service zones can be reached from this foothold? | Ingress/egress allowlists, network segmentation, and service authentication. |
| **Function** | Which high-impact APIs can it invoke? | Allowed only to generate exports, not refund, grant roles, or sign tokens. |
| **Time** | How long do privileges or credentials remain usable post-incident? | Short-lived credentials, revocation, rotation, and rapid isolation. |
| **Availability** | How many other parties suffer when one tenant or service overloads? | Quotas, bulkheads, pools, and per-tenant resource caps. |
| **Recovery** | Can a compromised account destroy backups, logs, and recovery paths? | Backups and audit in an independent admin domain with restricted deletion. |

A qualitative way to express this is **impactable scope = set of assets an attacker can reach or control from the entry point**, including both direct privileges and privileges reachable via escalation. This is not a probability formula; real scope depends on configuration, operational dependencies, and attack paths.

### 1.1. Separating compromise frequency from post-compromise damage

A good firewall or authentication flow can lower initial compromise likelihood. Compartmentalization adds barriers **after a control has already failed**. Evaluate both scenarios:

1. Attacker holds only a regular user token: how many objects can they access?
2. Attacker has code execution inside a worker: how far can they go using that worker's identity and environment?

If both scenarios lead to system-wide admin control, the system's blast radius is too wide regardless of how unlikely the initial breach seems.

## 2. Four elements of an effective compartmentalization boundary

A protective compartment is meaningful when it simultaneously satisfies four elements.

### 2.1. Clear assets and responsibilities

Each compartment should serve one purpose: processing payments, exporting reports, sending notifications, administering keys, or storing backups. Never place functions with sharply different sensitivity in the same environment solely for deployment convenience.

### 2.2. Dedicated identity and permissions

A service needs its own **workload identity** with exact resource permissions. Users and services must not share admin tokens. Unneeded credentials must not appear in a compartment's memory, environment variables, images, or volumes.

### 2.3. Enforcement checkpoints across boundaries

Cross-compartment communication must pass through an **authenticated and authorized interface** checking action, resource, and context. Never assume internal-network requests are always trustworthy. An API using mTLS that skips tenant checks can still leak data across compartments.

### 2.4. Relative independence for isolation and recovery

When a compartment is compromised or fails, the system needs ways to sever connections, revoke credentials, pause queues, stop workloads, or recover state without accidentally breaking all other services. Audit trails, backups, and incident response mechanisms should not depend entirely on that same compartment's admin rights.

**Do not confuse organizational boundaries with enforced security boundaries.** Two code folders, two namespaces, or two owning teams do not prove a workload cannot access another compartment's resources.

## 3. Selecting compartments by assets and threat model

No single split fits all systems. Consider these compartment types:

| Compartment type | Goal | Example |
|---|---|---|
| **By tenant/customer** | Limit data leaks and modifications across organizations. | Tenant scope in API/DB, separate buckets or keys when needed. |
| **By function** | Lower-sensitivity services cannot trigger sensitive business actions. | Report worker separated from payment signer. |
| **By data tier** | Public data and confidential data stay in separate privilege domains. | Public catalog separated from PII and credential stores. |
| **By environment** | Staging/dev cannot control production. | Separate identities, secrets, networks, and resources. |
| **By operational privilege** | Deployers, runtime, auditors, and key admins do not share absolute power. | Separate IAM/control plane, review changes. |
| **By failure/availability domain** | A failing or overloaded task does not stall all others. | Independent queues, worker pools, and quotas. |
| **By region/jurisdiction when needed** | Restrict where data is stored/processed. | Partition data per residency and regulatory policies. |

### 3.1. Too few or too many splits both carry costs

Too few splits: one credential or bug affects many data classes and functions. Too many splits without governance: extra network hops, duplicated policies, cross-compartment dependencies, operational burden, and misconfiguration risk. The goal is not maximizing service or namespace counts; the goal is **boundaries that genuinely cut attack paths and consequences**.

Prioritize compartmentalizing where **compromise impact differs sharply**—for instance, viewing a public catalog versus signing transactions with a private key.

## 4. Compartmentalization from an attack-graph perspective

Imagine an attacker compromises the report worker. A propagation chain might unfold:

1. Access DB credentials attached to the worker.
2. Use a broad DB role to read every tenant's data.
3. Extract another admin token from runtime configuration.
4. Use that token to call admin APIs or alter roles.
5. Delete audits and backups to hinder forensics.

**Effective compartmentalization breaks multiple edges in that chain**, not just placing an outer firewall. Example:

~~~mermaid
flowchart LR
    ATT["Attacker compromises report worker"] --> W["Report worker"]
    W -->|"Scoped SELECT"| DB[("Report DB / read view")]
    W -->|"WRITE dedicated prefix"| ST[("Export temp storage")]
    W -. "DENY: service IAM" .-> PAY["Payment service"]
    W -. "DENY: network + auth" .-> CP["Control plane"]
    W -. "DENY: key policy" .-> KMS[("Payment signing key")]
    W -. "DENY: backup ACL" .-> BK[("Dedicated backup")]
    W --> LOG[("Audit sink: append-only per privilege")]
~~~

Dashed lines represent **design objectives**, not default guarantees of any network or product. Verify real configurations and test with the exact report-worker identity to confirm those `DENY` paths hold.

### 4.1. Lateral movement and privilege escalation

- **Lateral movement:** from one workload/account, the attacker pivots to other workloads, data, or network domains.
- **Privilege escalation:** the attacker gains higher rights than initially held, e.g., editing IAM or impersonating a service account.
- **Cross-tenant access:** data or mutations cross from tenant A's compartment into tenant B.
- **Control-plane compromise:** seizing configuration, deployment, or permission-granting power to control multiple data-plane compartments.

These behaviors combine easily. A container with no direct access to the payment DB that holds permission to deploy the payment service still holds an **indirect** impact path. Protect both control plane and data plane.

## 5. Identity and privilege compartmentalization

### 5.1. Each workload gets a task-matched identity

Example:

| Subject | Legitimate privileges | Privileges to avoid |
|---|---|---|
| Report API | Authenticate/authorize export requests, create jobs. | DB superuser, triggering refunds, reading all secrets. |
| Report worker | Read required report data, write temp objects. | Editing balances, deleting backups, changing IAM, calling payment signing keys. |
| Notification worker | Read notification metadata, send per approved templates/targets. | Reading full CSVs, minting admin JWTs, or accessing payment DB. |
| Payment signer | Sign or request signatures on verified transactions. | Exporting private keys, picking arbitrary keys, altering approval policies. |
| CI/CD deployer | Deploy approved artifacts within predefined scope. | Self-granting broad production access, disabling audit, deploying everything with one permanent token. |
| Security auditor | View evidence, configurations, and change history. | Deleting logs, reading private keys, modifying transaction states. |

Separating identities prevents **notification worker credentials from doubling as payment service credentials**. Yet separating account names alone is not enough: IAM, trust policies, role assumption, service-account creation rights, and deploy privileges must genuinely be bounded.

### 5.2. Short-lived tokens and revocation

Prefer workload identities, expiring credentials, and matching scopes/audiences when the platform supports them. Never share admin API tokens across multiple workers or environments. When one compartment is compromised, revoke that compartment's rights instead of forcing an emergency rotation of a system-wide shared secret.

Short lifetimes shrink blast radius along the time axis, yet **do not stop abuse while a credential remains valid**. Keep resource-level authorization, anomaly detection, and the ability to disable compromised workloads.

### 5.3. Compartmentalizing indirect privileges

Identify who can:

- Modify resource policies, create grants, assume roles, or impersonate services.
- Push new code/config into privileged workloads.
- Open debug shells, read environment variables, memory dumps, or volumes.
- Change network policies, service discovery, routing, and egress.
- Disable or delete audits, backups, and alerting.
- Add new keys to trust stores or alter issuers/audiences.

A developer allowed to deploy arbitrary code into the payment signer **can indirectly exercise that service's signing key**. Deploy rights and change reviews belong inside the blast-radius model, not merely operations.

## 6. Network and inter-service call compartmentalization

Network isolation reduces which targets a compromised workload can reach directly:

- Partition ingress by API group, service, and sensitivity.
- Restrict egress to approved dependencies.
- Keep DBs, queues, metadata endpoints, admin APIs, and debug ports off unnecessary access paths.
- Use mTLS/workload authentication so receivers identify callers.
- Verify **action- and object-level permissions** at target APIs; never rely solely on IP or network position.
- Restrict connectivity across development/staging/production and partner networks.

### 6.1. Example: report worker need not touch payment service

Suppose report worker needs the report DB and object storage, not the Payment API. Network policies can block connections from report workloads to the payment network while Payment API accepts only workload identities holding business-matched scopes.

If a network policy is misconfigured or bypassed, **Payment API authorization** provides an independent defense layer. If Payment API blindly trusts "internal-network connections," network compartmentalization becomes a single point of failure.

### 6.2. Limits of network segmentation

- A private network does not guarantee every internal service is trustworthy.
- If all Pods share one broad service account or internal token, network policies reduce only part of the risk.
- Kubernetes `NetworkPolicy` requires a network plugin that enforces it and properly configured ingress/egress; never assume a YAML policy blocks traffic automatically.
- DNS, egress proxies, metadata endpoints, service meshes, and admin endpoints can open paths absent from initial diagrams.
- SSRF in a service with broad outbound reach can turn it into a pivot into sensitive networks.

Therefore, **test network boundaries from the real workload identity and position**, not just by reviewing diagrams.

## 7. Runtime, process, and container compartmentalization

When a process is compromised, the attacker usually inherits whatever privileges that process runs with. Ways to shrink scope:

1. Run under non-privileged users whenever possible.
2. Do not attach host filesystems, container runtime sockets, or host networking if unneeded.
3. Drop Linux capabilities and restrict syscalls/sandboxing per platform capabilities.
4. Restrict volumes, secret mounts, and read access to sensitive directories.
5. Apply resource limits and isolate workers running risky tasks like parsing user-uploaded files.
6. Block workloads from modifying other workloads' images, policies, or configurations.
7. Separate untrusted-data parsing processes from processes holding critical secrets where appropriate.

### 7.1. Containers are not inherently strong isolation boundaries

Standard containers on the same host **share a kernel**; an escape or excessive host privilege can impact sibling containers. Kubernetes namespaces primarily organize and scope resources; turning them into security boundaries requires RBAC, network policies, admission controls, secret policies, and proper runtime settings.

For workloads parsing highly untrusted data or carrying extreme compromise impact, evaluate VMs, sandbox runtimes, dedicated node pools, or separate accounts/projects based on risk. Each tier raises isolation at the cost of operations, performance, and recovery complexity.

### 7.2. Avoid accidentally sharing secrets via the environment

A sidecar, init container, debug agent, or helper process can read the same volume or credentials unless scoped properly. Reviews must inspect the **entire Pod/host and attached permissions**, not only the primary business container.

## 8. Data compartmentalization and tenant isolation

In multi-tenant SaaS, common models include:

| Model | Advantages | Limitations / risks to evaluate |
|---|---|---|
| **Shared DB, shared tables with `tenantId`** | Simple operations, efficient resource usage. | One query missing a tenant filter or a broad DB role can expose many tenants. |
| **Shared DB, per-tenant schema** | Separates part of structure and management operations. | Shared credentials, extensions, admin roles, or backups can still cross schemas. |
| **Dedicated DB per tenant** | Clearer data boundary and operational customization. | Higher cost, migration/backup coordination; shared admin accounts can still reach all DBs. |
| **Dedicated account/project/subscription per tenant or tier** | Stronger separation of IAM/network/billing/control plane on some platforms. | Higher ops, deployment, observability, and multi-domain governance cost. |

No model guarantees isolation by itself. With shared DBs, enforce **object- and tenant-level API authorization**, parameterized queries, least-privilege DB roles, and RLS where appropriate. With separate DBs, genuinely separate credentials and policies instead of using one superuser role across every DB.

### 8.1. Defense in depth for data queries

A report-reading path can be layered with:

- API checking the user may export that specific report within the tenant.
- Service taking tenant only from verified context, never from request bodies as authority.
- Read-only DB role on suitable tables/views; row policies where viable.
- Worker accepting only verified jobs still within valid scope.
- Private output storage, bounded TTL, download authorization or narrowly scoped signed URLs.

If both the API and DB trust the same client-sent tenant ID, those layers **are not genuinely independent**. Good designs establish a **trusted tenant source** and audit bypass paths at each layer.

### 8.2. Derived data must also be compartmentalized

Search indexes, caches, warehouses, analytics dashboards, export files, logs, snapshots, and backups hold data copies. Protecting a tenant in the primary DB fails if data leaks through a search index or temporary file. Assign owners, privileges, TTLs, encryption, and authorization checks across **every place data appears**.

## 9. Compartmentalizing secrets and cryptographic keys

A flaw in the notification service must never yield payment credentials. Group secrets by environment, function, and sensitivity:

- Secret stores enforce per-workload, per-secret IAM policies.
- Services read only the secrets they genuinely need.
- Payment signing keys live in KMS/HSM under strict policies; only the designated signer holds `Sign` on that named key.
- Rights to edit key policies, create grants, delete keys, and sign must remain distinct privileges.
- Never copy private keys or strong tokens into images, logs, source code, dev workspaces, or unrelated workers.
- Maintain rotation, revocation, and impact-assessment procedures for exposed secrets.

**Important note:** separating private-key reads from `Sign` rights **does not remove risk by itself**. If a compromised signing service can sign arbitrary payloads, the attacker can still forge valid signatures within that service's scope. Constrain payload contents, operation types, caller identities, and approvals before invoking keys.

### 9.1. What are the limits of per-tenant keys?

Encrypting with per-tenant keys aids tenant-scoped access management and rotation, especially when KMS/secret policies are properly separated. Yet **a service granted `Decrypt` across every tenant key still has an all-tenant blast radius**. Key compartmentalization pays off only when key-usage rights, routing, and data checks are genuinely bounded.

Encryption at rest does not replace authorization. A `Decrypt` endpoint will hand plaintext to unauthorized callers if the service skips data authorization.

## 10. Event, queue, and worker compartmentalization

Asynchronous systems propagate impact quickly because one buggy producer can emit floods of events and privileged consumers can execute sensitive actions.

Design for:

1. **Topics/queues by task and sensitivity:** notification cannot publish refund commands directly.
2. **Producer identities and ACLs:** who can publish which `eventType` to which topic, and who can edit routing/policies.
3. **Separate consumer identities:** reporting workers hold only reporting DB/storage rights; payment workers hold only payment rights.
4. **Consumer-side event verification:** schema, source, tenant, resource, approval state, and authoritative version.
5. **Idempotency and error handling:** redeliveries never duplicate side effects; retries/DLQs never skip authorization.
6. **Quotas, concurrency, and bulkheads:** one tenant submitting huge jobs cannot consume the entire worker pool.
7. **Authorized replay:** viewing DLQs, editing payloads, and replaying messages are distinct privileges.

### 10.1. Never treat queues as automatically trusted domains

An event on a broker does not prove every required check passed. Producers can be compromised or buggy, operators can replay messages, and messages can be stale, duplicated, or cross-tenant. Consumers must re-check **business invariants at execution time** against authoritative data stores rather than trusting `approved = true` in a payload alone.

### 10.2. Stopping failures from spreading through shared resources

If all workers share one DB connection pool and queue, one tenant sending millions of tasks can exhaust connections, memory, or CPU for every tenant. Cap jobs per tenant, separate pools for sensitive workloads, and implement backpressure and quotas. This addresses **availability blast radius**, not just confidentiality/integrity.

## 11. End-to-end example: report-export SaaS with a compromised worker

A platform generates reports for multiple tenants. Report API accepts user requests and queues jobs; report worker queries data, renders CSVs, and saves them to object storage.

### 11.1. Design with overly large blast radius

Initial design:

- Report worker shares an admin service account with other workers.
- DB credential holds `SELECT/UPDATE` on all tables and all tenants.
- Storage credential can list/read/delete every bucket, including backups.
- Workload has unrestricted egress to the Internet and sensitive internal services.
- Workers fetch secrets under an environment-wide wildcard policy.
- Anyone able to deploy workers can also change the IAM service account.
- All tenants share an unbounded worker pool.
- Generated CSVs sit in a bucket whose download path skips caller authorization.

A single code-execution flaw in the CSV parser, template engine, or input library can impact data, identities, recovery assets, and availability for other tenants.

### 11.2. Compartmentalized by business flow

~~~mermaid
flowchart TD
    U["Tenant A User"] --> API["Report API: object/tenant export authz"]
    API --> Q["Report queue: per-producer ACL"]
    Q --> WA["Cohort A report worker: dedicated identity"]
    Q --> WB["Cohort B report worker: dedicated identity"]
    WA --> DBA[("Cohort A data scope / DB policy")]
    WB --> DBB[("Cohort B data scope / DB policy")]
    WA --> SA[("Cohort A temp storage")]
    WB --> SB[("Cohort B temp storage")]
    WA -. "DENY" .-> PAY["Payment service"]
    WB -. "DENY" .-> PAY
    WA -. "DENY" .-> SEC[("Payment secret / signing key")]
    WB -. "DENY" .-> SEC
    CI["Approved CI/CD"] --> CP["Dedicated control plane"]
    CP -. "Bounded deploy" .-> WA
    CP -. "Bounded deploy" .-> WB
    BK[("Backup outside worker privilege domain")]
~~~

The diagram depicts separating **workers and data zones by tenant cohort**. That is one design option; not every SaaS requires separate workers per tenant. Shared workers with genuinely bound DB/tenant privileges and proper quotas can work; base isolation depth on threat model and cost.

### 11.3. Target privilege matrix

| Component | Permitted | Denied |
|---|---|---|
| Report API | Authenticate requester, verify export permission on specific report, create approved job. | Querying DB with admin credentials, fetching payment secrets. |
| Cohort A worker | Read data sources in scope A; write output prefix A. | Reading B; altering transaction tables; deleting backups or editing IAM. |
| Cohort B worker | Read data sources in scope B; write output prefix B. | Reading A; calling payment KMS keys; impersonating worker A. |
| Notification worker | Send notifications per approved templates and recipients. | Reading CSVs or querying sensitive data. |
| Download broker | Verify user, job, tenant, and expiry before granting download. | Bucket-wide public-read or arbitrary links to other files. |
| CI/CD deployer | Deploy approved artifacts within specific scope. | Self-granting IAM admin, deleting logs, or reading production secrets. |
| Auditor | Read authorized action history. | Editing/deleting audit logs, executing exports, altering policies. |

### 11.4. Code example: avoid trusting tenant from events

Consumers must never take arbitrary tenants or target buckets from a message and query with broad credentials:

~~~typescript
// UNSAFE: job payload widens privileges and data targets.
async function exportCsv(job: any) {
  const rows = await adminDb.query(job.sql);
  await storage.write(job.bucket, job.objectKey, toCsv(rows));
}
~~~

Instead, verify job provenance and policies at execution time, then execute bounded operations:

~~~typescript
type ExportJob = {
  jobId: string;
  reportId: string;
  tenantId: string;
  version: number;
};

async function consumeExport(raw: unknown, delivery: DeliveryContext) {
  // Pseudocode: helpers and policies must be genuinely implemented.
  const job = exportJobSchema.parse(raw);
  if (!trustedProducer.allows(delivery.producerIdentity, "report.export")) {
    return await quarantine(delivery, "UNTRUSTED_PRODUCER");
  }

  // Authoritative source; never trust self-declared tenant from payload.
  const stored = await exportRequests.find(job.jobId);
  if (!stored || stored.reportId !== job.reportId ||
      stored.tenantId !== job.tenantId || stored.version !== job.version) {
    return await quarantine(delivery, "MISMATCHED_JOB");
  }

  // Covers authorization, state, quotas, and task revocation policies.
  const decision = await exportPolicy.canExecute(stored);
  if (decision === "DENY") return await reject(delivery, "NOT_ALLOWED");
  if (decision !== "ALLOW") return await retrySafely(delivery, "UNKNOWN_POLICY");

  const reservation = await exportLedger.reserveOnce(stored.id, stored.version);
  if (reservation.kind === "ALREADY_COMPLETED") return await ack(delivery);
  if (reservation.kind !== "RESERVED") return await retrySafely(delivery);

  // Both query and storage are pinned by server-verified scope.
  const rows = await reportReader.readApprovedScope(stored);
  const key = makeTenantScopedObjectKey(stored.tenantId, stored.id);
  await exportStorage.putPrivate(key, renderCsv(rows));

  await exportLedger.complete(reservation, key);
  await audit.recordExportExecution(stored.id, "SUCCEEDED");
  return await ack(delivery);
}
~~~

**This is illustrative code, not complete production code.** Handle schema errors, timeouts between object write and ledger update, concurrency races, data versioning, audit failures, download authorization, size limits, CSV injection on untrusted data, sensitive field masking, TTLs, and cleanup. Test with real runtime credentials: a tenant-checking helper fails if the process holds DB superuser rights and has paths bypassing the helper.

### 11.5. Comparing impact from the same entry point

| Impact | Broad-privilege design | Compartmentalized design |
|---|---|---|
| Reading another tenant's data | Can use shared DB/secret rights. | Bounded by DB scope, IAM, job provenance, and data access; verify in practice. |
| Calling payment functions | Can connect over network and reuse shared tokens. | Blocked by network and service identities; Payment API enforces separate authz. |
| Deleting backups | Storage credential can delete all buckets. | Backups live in a separate privilege domain; worker lacks delete rights. |
| Stealing long-lived tokens | Shared secrets sit inside runtime. | Short-lived credentials separated by function and environment. |
| Starving other tenants | Unbounded shared worker pools and quotas. | Quotas/concurrency/pools separated as required. |
| Post-incident recovery | Must rotate secrets en masse and restore broadly. | Can isolate one compartment, revoke its credentials, and recover narrowly. |

Never claim `DENY` paths are absolute. A shared-platform vulnerability, misconfigured control plane, or compromised high-level admin can still cross boundaries. Record these as **residual risks** in the design.

## 12. Blast radius through control plane, CI/CD, and support rights

Many designs cleanly split the data plane yet let **one shared admin account** deploy code, edit policies, and read secrets across every compartment. The control plane then becomes a **bridge reconnecting separated compartments**.

Review:

- Which people and pipelines hold IAM roles, and can they create/edit roles or assume other service accounts?
- Who approves deployments of sensitive workloads? Can the same actor modify both artifacts and policies?
- Can support consoles or APIs query every tenant's data? Are purpose, duration, audits, and approvals bounded?
- Who can open network egress, edit gateways, alter KMS key policies, or disable auditing?
- Are emergency accounts stored and monitored independently and tested in drills rather than used daily?

### 12.1. Separate deployers from IAM elevation rights

A pipeline may need to deploy images for the report worker without holding permission to attach payment privileges to that worker. Policy-as-code, change checks, independent approvals, and privilege-escalation alerts support this.

Never rely on **merely naming a different owner**; test whether the deploy account can actually modify roles, mount secrets, or run commands under privileged identities.

### 12.2. Break-glass must not become a standing bypass path

During incidents, emergency access may be required. Define, protect, monitor, and expire it by procedure—never share a permanent root token across teams. For high-risk data or actions, consider multi-party approval or independent recording.

## 13. Compartmentalization for availability and cascading-fault containment

Blast radius includes availability, not just data exposure. A workload exhausting CPU, memory, connections, or queues can take down the entire product.

### 13.1. Bulkheads and quotas

Separate worker pools for heavy jobs and interactive requests; limit concurrency, CPU/memory, DB connections, exports per tenant, payload sizes, and total retries. One noisy tenant must not starve every tenant.

### 13.2. Reducing cascading dependency failures

Timeouts, circuit breakers, backpressure, and priority-separated queues preserve availability when dependencies slow down. However, **circuit breakers never replace authorization**. When the policy service fails, sensitive operations must never flip to `ALLOW` just to maintain throughput.

### 13.3. Recovery compartmentalization

Backups, audit records, and recovery tools must stay outside rights reachable by a compromised workload. Audit **who can delete backups, change retention, disable versioning, and block audit ingestion**. A backup that can be deleted using runtime credentials offers little containment.

### 13.4. Choosing suitable failure domains

Excessive separation can lower availability if services gain extra cross-compartment hops. Designs must balance networking, cost, latency, consistency, scalability, and recoverability. Good boundaries lower both **how many parties share a failure** and **how easily failures spread via shared privileges or resources**.

## 14. Responding when a compartment is actually compromised

Compartmentalization pays off most with an actionable containment plan:

1. **Identify the origin:** which workload, token, or user shows signs of compromise; never declare everything else safe just from one IP.
2. **Preserve appropriate evidence:** logs, audits, forensic snapshots/metadata per policy; protect sensitive data and evidence integrity.
3. **Cut lateral paths:** restrict egress/ingress, pause consumers/jobs, disable endpoints, or sever the compartment's dedicated identity.
4. **Revoke/rotate affected credentials:** review active tokens, role-assumption paths, service accounts, and potentially exposed keys/secrets.
5. **Verify neighboring compartments:** audit interaction paths, control-plane rights, and DB/storage/secret access trails.
6. **Recover from trusted sources:** redeploy clean artifacts, verify configs/IAM, and restore data via separately protected mechanisms.
7. **Reconcile and assess blast radius:** identify affected tenants, data, actions, and timeframes; handle notifications/remediation appropriately.
8. **Add regression tests and harden boundaries:** fix both the initial vulnerability and any lateral paths discovered.

**Shutting down the entire system is not always best.** Compartmentalization enables targeted containment, provided dependencies are verified—stopping one service must not drop transactions or halt audit recording unexpectedly.

## 15. Evaluating compartmentalization choices by risk and cost

An architecture can adopt progressive isolation tiers:

| Separation tier | Example | Primary effect | Limits |
|---|---|---|---|
| **App logic/policy** | Tenant/resource checks in APIs. | Prevents business-level out-of-scope access. | Logic bugs or DB-admin services can still bypass. |
| **Identity/resource rights** | Dedicated IAM, DB roles, prefix/object ACLs, KMS key policies. | Bounds direct privileges even when a service is compromised. | Shared control plane or broad roles still leave bypasses. |
| **Network and runtime** | Network segmentation, namespaces + policies, node pools or sandboxes. | Cuts connectivity and lateral movement. | Escapes, egress, service identities, and configs still matter. |
| **Independent resources/orchestration** | Queues/pools/DBs split by tenant cohort or task. | Localizes faults and load, reducing cross-impact. | Adds ops burden; orchestration dependencies may remain shared. |
| **Stronger admin domains** | Dedicated accounts/projects or environments with separate IAM and keys. | Reduces shared privileges and account-wide blast radius. | High cost and complexity; higher-level org governance still needs protection. |

Select tiers based on evidence, not slogans like "microservices are safer than monoliths." A well-engineered monolith with proper data authorization, process bounds, and resource limits can hold a smaller blast radius than microservices sharing root credentials. Conversely, a genuinely isolated service sharply limits blast radius for untrusted file parsing.

### 15.1. Mandatory trade-off questions

- Which assets carry the highest impact if leaked, altered, or deleted?
- Which footholds are easiest for an attacker: client, worker, developer token, CI/CD, or control plane?
- How much data can a compromised compartment read and what actions can it run **right now**?
- Do indirect privileges link compartments?
- How many new dependencies does splitting introduce, and can we isolate/recover when a dependency fails?
- Do legal, latency, cost, or resource constraints make full separation impractical?
- Can tests prove boundaries are genuinely enforced?

A good choice **reduces the highest risks within operational complexity the team can maintain and verify**, not the choice with the most compartments.

## 16. Testing blast radius with simulated compromised identities

To prove compartmentalization, test beyond normal user APIs. Exercise scenarios **assuming a workload is already compromised** in an authorized environment.

| ID | Simulated foothold | Test action | Passing condition |
|---|---|---|---|
| BR-01 | Tenant A user token | Read report or invoice of tenant B. | API/DB reveals no B data. |
| BR-02 | Report worker A credential | `SELECT` tenant cohort B data. | DB policy/role denies or enforces proper scope. |
| BR-03 | Report worker A credential | Write/delete object outside prefix A. | Storage IAM denies. |
| BR-04 | Report workload A | Connect to Payment API or admin ports. | Network/authz blocks unneeded paths. |
| BR-05 | Report workload A | Read secrets / `Sign` with payment key. | Secret/KMS policy denies. |
| BR-06 | Report worker role | Create roles, edit IAM, impersonate payment signer. | No out-of-policy escalation paths. |
| BR-07 | Restricted CI/CD role | Attach IAM admin to report worker. | Cannot self-escalate; sensitive changes require review. |
| BR-08 | Runtime credential | Delete backups or change retention. | Backups reside in another admin domain and block action. |
| BR-09 | Low-privilege event producer | Emit unauthorized payment/refund event. | Broker ACL / consumer policy denies; zero side effects. |
| BR-10 | User A sends many exports | Overload shared worker/DB. | Quotas and bulkheads contain impact on tenant B. |
| BR-11 | Cache / search index | Swap tenant or use another user's key. | Never returns another compartment's data/cache. |
| BR-12 | Exposed download URL | Fetch another object or reuse after expiration. | Object/TTL enforcement stays within granted bounds. |
| BR-13 | Policy service timeout | Request export or sensitive data read. | Never fails open to all-tenant rights. |
| BR-14 | Service paused | Isolate report worker A mid-job. | Clear job/recovery state; limited impact on B. |
| BR-15 | Debugging privileges | Read secrets via shell/volume/memory dump as unprivileged role. | Restricted per design and audited properly. |
| BR-16 | Dev/staging identity | Call production resources or fetch prod secrets. | Environment boundary blocks. |
| BR-17 | New deploy | Run image as root/`hostPath` or excess privileges. | Admission/runtime policy blocks or requires proper review. |
| BR-18 | Key rotation / revocation | Revoke one compartment's credentials. | Compartment isolated; other compartments stay valid per design. |
| BR-19 | Audit administration | Use runtime account to delete/edit logs. | Evidence protected from unauthorized tampering. |
| BR-20 | Shared component fault | Inject failure into one pool/queue in test env. | Load controls and recovery paths contain spread within targets. |

### 16.1. Tests must verify *reality*, not just config

A list of IAM policies does not prove no role-assumption or existing-token bypass exists. A network diagram does not prove egress is blocked. A test returning 403 is insufficient if the DB, queue, or storage already recorded side effects beforehand.

To report PASS, record:

- Simulated foothold and test identity/credential used.
- Call path, action, resource, and tenant context.
- API response plus actual outcomes in DB, storage, queue, KMS, or audit.
- Block/throttle logs and revocation/isolation latency.
- Unintended effects on other tenants/workers.
- Unverified assumptions (such as org-level admin rights or shared-platform flaws).

### 16.2. Pseudocode for testing boundaries between two workers

~~~typescript
test("worker A cannot read or write tenant B data", async () => {
  const identityA = await fixtures.assumeReportWorkerIdentity("tenant-a");
  const secretMarkerB = fixtures.tenantB.sensitiveMarker;

  const query = await dbAs(identityA).readReport(fixtures.tenantB.reportId);
  expect(query).toMatchObject({ allowed: false });

  const storageWrite = await storageAs(identityA).put(
    fixtures.tenantB.objectKey,
    Buffer.from("unauthorized")
  );
  expect(storageWrite.allowed).toBe(false);

  const signing = await kmsAs(identityA).sign(
    fixtures.paymentSigningKeyId,
    Buffer.from("test")
  );
  expect(signing.allowed).toBe(false);

  expect(await audit.containsSecret(secretMarkerB)).toBe(false);
});
~~~

This is **pseudocode for verifiable conditions**, not directly usable against a specific cloud or DB API. Tests should hit real interfaces with bounded, isolated test credentials. Never run privilege-escalation attempts against live production customer data or unauthorized accounts.

## 17. Documenting architectural decisions and invariants

A design decision can explicitly record:

~~~text
Decision:
  Contain blast radius when report worker is compromised.

Threat model:
  Attacker can run code inside a report worker and exercise
  all credentials attached to that workload.
  Does not assume attacker holds org cloud-admin rights
  or simultaneously compromises the control plane (tracked separately).

Assets to protect:
  Other tenants' data, payment transactions, private keys,
  backups, audits, and other tenants' availability.

Primary compartments:
  Report runtime, per-tenant/cohort data, jobs/queues,
  temp object storage, payment system, KMS/secrets,
  CI/CD control plane, backups/audit.

Invariants:
  Report worker credentials cannot read/modify out-of-scope data.
  Report worker cannot Sign, refund, edit IAM, or delete backups.
  One tenant's fault/overload never exhausts capacity across all tenants
  beyond approved bounds.
  Revoking one compartment's credentials does not require halting the system.

Enforcement points:
  APIs and consumers check action/resource/tenant;
  IAM + DB roles + storage policies + KMS key policies;
  appropriate network ingress/egress; quotas and queue isolation;
  control plane separates deploy and IAM rights.

Failure and recovery:
  Unknown policy never implies ALLOW.
  Compromised credentials can be revoked per compartment.
  Backups and audit sit outside report runtime delete rights.
  Jobs and temp data are reconciled before recovery.

Evidence:
  BR-01..BR-20; DB/storage/network/IAM/KMS checks;
  fault injection and worker-isolation drills.

Residual risks:
  Shared misconfiguration, org admin rights, shared platform flaws,
  attacker abusing legitimate worker permissions within its job scope.
  Assigned owners and change-triggered review plans exist.
~~~

An ADR turns "we separated services" into **testable claims**: a specific credential cannot perform a specific set of actions, and an incident can be contained within a defined time and scope.

## 18. Common mistakes when reducing blast radius

**"Microservices automatically shrink blast radius."** False if every service shares admin credentials, DB superusers, public buckets, or an unprotected control plane. Boundaries must exist across real privileges, networks, and data.

**"A Kubernetes namespace is a complete security boundary."** Namespaces organize and scope, yet require RBAC, network policies, admission controls, secret isolation, service accounts, and runtime protections. Containers sharing a kernel carry isolation limits you must understand.

**"Network policy blocks lateral movement so the API doesn't need authorization."** Networking and APIs solve complementary problems. A service inside an allowed zone or holding a stolen credential can still request unauthorized data if the API omits checks.

**"Using per-tenant keys compartmentalizes data."** If one worker holds `Decrypt` on all keys and reads all ciphertexts, compromising that worker still exposes multiple tenants. Key partitioning must accompany key-usage and data permissions.

**"Only user rights need tightening; service rights can stay broad."** When workloads are compromised, attackers wield the workload's technical privileges. Service identities must be bounded at least in proportion to business impact.

**"Having backups limits ransomware blast radius."** If the same credential can delete backups or shorten retention, backups sit inside the compromised blast radius. Separate backup privilege domains and test recovery.

**"Isolate everything as finely as possible."** Too many boundaries invite misconfigurations, fragile dependencies, and operational overload. Pick isolation suited to risk, test boundaries, and measure availability impact.

**"Compartmentalization stops all data leaks."** Compartmentalization **bounds the scope**; data inside the compromised compartment can still leak. Vulnerability fixes, monitoring, detection, and incident response remain essential.

**"Losing one container means losing only one container."** `hostPath`, container runtime sockets, kernel exploits, metadata tokens, trust policies, or deploy privileges can widen impact. Assess effective permissions, not deployment object names.

**"One overloaded tenant affects only that tenant."** If pools/queues/DBs are shared without quotas, one tenant's load can break everyone. Blast radius must cover availability.

## 19. Self-assessment questions

1. How does blast radius differ from compromise probability? Why does a hard-to-hack service still need compartmentalization?
2. A compromised report worker holds `SELECT` across all tenants yet can write storage for only one tenant. Along which dimension is its data blast radius still huge?
3. Why are dedicated workload identities insufficient if a CI/CD role can attach arbitrary permissions to any workload?
4. An internal payment service uses mTLS and checks only that the caller is authenticated. What else must it check to prevent API abuse?
5. Compare shared-table tenancy, schema-per-tenant, and database-per-tenant in isolation capability and cost.
6. Why do per-tenant KMS keys fail to ensure isolation if one service holds `Decrypt` on every key?
7. What conditions prove a Kubernetes namespace reduces real impact rather than acting solely as a resource group?
8. A webhook or event from the notification worker can directly trigger refunds. How must ACLs, consumer policies, and workload privileges change?
9. If one tenant exports huge reports and exhausts the DB connection pool, what availability compartmentalization options exist?
10. Why do backups and audits need a different privilege domain from application runtime?
11. A user authorized for tenant A's reports guesses tenant B's object URL. Which boundary must check the download?
12. If a workload's credential leaks, how do you isolate it without taking down the entire system?
13. "Separating deploy privileges from IAM management privileges" prevents which class of privilege escalation?
14. When the policy service times out, what fail-secure behavior still supports safe recovery?
15. Which test proves the report worker cannot use the payment signing key?
16. In the SaaS example, which trails show whether an attacker accessed another tenant?
17. Distinguish compartmentalization, least privilege, and defense in depth; how do the three reinforce one another?
18. When should you use VMs or separate accounts/projects rather than relying solely on containers and roles in a shared cluster?
19. If a system separates tenants by DB yet shares an admin credential, how does a lateral path persist?
20. Can an architecture with many compartments but zero permission tests or recovery drills be considered verified for blast radius?

**Conclusion:** **Reducing blast radius upon compromise** means designing so that losing control of one account, worker, or service **does not surrender privileges over all remaining assets**. Compartmentalization requires effective boundaries across **identities, privileges, data, networks, runtime, control plane, and shared resources**—never just splitting folders or service names. Testing with simulated compromised identities, checking indirect rights, handling failures safely, and rehearsing isolation/recovery show whether a breach can truly be contained.
