# Separating Resources by Trust Level

> **Chapter:** Least common mechanism  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Focus:** Reduce unnecessary shared mechanisms and resources across principals or workloads with different trust levels. Apply **least common mechanism** alongside least privilege, secure defaults, defense in depth, fail-secure error handling, trust boundary definition, attack surface reduction, and pre-deployment architectural review.

## 1. Problem: Shared Resources Can Erase the Meaning of Trust Boundaries

A SaaS platform ingests customer-uploaded documents, processes them with workers, and publishes approved documents to internal users. Two data groups stand in very different positions:

- **Unverified inputs:** client-supplied files that could be crafted to trick parsers, carry malicious payloads, or contain forged metadata.
- **Business-approved assets:** content that must satisfy access control, state, and integrity rules before use or publication.

Suppose the system uses **the same broadly writable bucket**, **the same Redis cache**, **the same worker identity**, **the same message queue**, and **one database account reading all tenants** for both groups. Even if a diagram draws two separate services, a flaw in a worker handling untrusted data can still reach caches, credentials, or assets in the protected zone.

This is a textbook case for **least common mechanism**: **minimize unnecessary mechanisms shared between principals**, especially when they hold different trust levels. Sharing a mechanism creates extra opportunities for data leakage, mutual interference, privilege escalation, or a single bug spreading across zones.

That **does not mean every entity needs a dedicated server, database, or deployment**. Shared infrastructure can make sense when authorization and isolation boundaries are implemented properly. The task is to identify **which state, permissions, and controls must not be shared** and enforce explicit gates at points that must communicate.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain least common mechanism and connect it to trust-level partitioning, isolation, and least privilege.
2. Model trust zones by data origin, execution privileges, sensitivity, and verification state.
3. Inventory shared resources: caches, queues, DBs, connection pools, secrets, keys, workers, networking, logs, backups, and control planes.
4. Design boundaries so low-trust zones cannot directly modify, read, or elevate privileges inside higher-protection zones.
5. Specify exact conditions for transferring data across trust levels without confusing format checks with authorization.
6. Weigh blast-radius reduction against resource-separation costs, configuration complexity, and operability; produce ADRs and proving test suites.

## 2. What Least Common Mechanism Is—and Is Not

In the spirit of classic secure design principles, **least common mechanism** advises reducing mechanisms shared by multiple users or principals when sharing is unnecessary. A shared resource can act both as an **unintended communication channel** and as a coupling where one party's failure affects others.

Cases:

| Shared Mechanism | Why Care? | Sign of Better Design |
|---|---|---|
| One table or cache for all tenants | Risk of reading wrong data; under-scoped cache keys; broad service perms | Partition keys and permissions, check tenant; split instances if threat model requires |
| One queue receiving jobs from many zones | Forged jobs, poison messages, replays, or one side starving another | Authorized producers, schemas, quotas, topic/queue ACLs, or cell separation |
| One service identity for both sandbox and business API | Compromising credentials at high-risk ingress exposes business rights | Dedicated workload identities, task-scoped perms, no shared privileged secrets |
| One worker pool accessing all data | One compromised worker creates wide impact | Task/zone-scoped workers with narrow data access permissions |
| One logging system capturing raw payloads from low-trust and sensitive zones | Unnecessary concentration of data and credentials | Structured logs, source filtering, role-based access, and appropriate retention |
| One admin account modifying all policies | Bypassing all boundaries if that account leaks | Constrain control plane, require approvals on sensitive changes, independent audit |

**Distinguishing from adjacent principles:**

- **Least privilege** bounds **what each principal may do**. Least common mechanism adds the question: **can we avoid having two principals share the same mechanism or state?**
- **Compartmentalization** divides the system into compartments. Least common mechanism explains **why shared resources between compartments should be minimized** and focuses scrutiny on remaining sharing points.
- **Isolation** provides actual separation guarantees across processes, data, networks, accounts, or tenants.
- **Economy of mechanism** favors mechanisms simple enough to understand and verify. Splitting too many copies with drifting policies can work against this spirit.
- **Complete mediation/non-bypassability** ensures permitted communication channels do not become bypasses around action controls.

**Intentional sharing differs from default sharing.** A shared gateway or policy service can standardize controls; yet who can modify them, what data they hold, and what happens when they fail must be analyzed. Fewer shared mechanisms is not an absolute goal if it spawns flawed, unmanageable copies.

## 3. Trust Levels: Not Merely "Internal" vs. "External"

In architecture, a **trust level** describes the degree to which a zone or data source **is permitted to establish conclusions, trigger actions, or produce effects** in a given context. Never define trust as a single integer that automatically lets "higher" zones read all "lower" data, or assume data on an internal network is always valid.

### 3.1. Illustrative Classification Along a Document Flow

| Zone | Origin and State | Permitted Actions | Forbidden Self-Actions |
|---|---|---|---|
| **L0 — Untrusted input** | Client/partner-supplied files, URLs, headers, metadata, and content | Submit requests under validated contracts | Choose tenant, set roles, write to published store, mint tokens |
| **L1 — Constrained processing** | Parsers/sandboxes handling L0 data, potentially exploitable via input | Read assigned objects; emit bounded structured findings | Read DB secrets, call IAM, open arbitrary host files, or approve content |
| **L2 — Business services** | APIs/workers with authenticated identities and enforced policies | Decide business state transitions within authorized scope | Blindly trust parser output, self-escalate, or bypass policy |
| **L3 — Restricted assets/controls** | Approved document store, sensitive data, keys, and IAM | Accept actions solely via authorized enforcement points | Automatically ingest L0/L1 data or let runtime alter protective policies |

The labels `L0–L3` are a **teaching model**, not an out-of-the-box classification standard for every organization. Real systems need **multi-dimensional labels**:

- **Source trustworthiness and integrity:** who created the data, how thoroughly was it verified, and could it change after checking?
- **Data sensitivity:** public, internal, confidential, personal data, or specially restricted datasets.
- **Workload privilege level:** can the process read secrets, write DBs, call KMS, or modify IAM?
- **Tenant/owner:** zone A and zone B may sit at the same trust level yet **must never share assets**.
- **Lifecycle stage:** unscanned file, quarantined, reviewed, published, revoked, or pending deletion.

Never infer that **L3 may read all L0–L2 assets**. A system administrator may have permission to adjust configuration without permission to view customer records; tenants A and B at identical trust levels must still be blocked from cross-reading. **Trust levels guide boundary design; they do not replace subject–action–resource authorization.**

### 3.2. Trust Is Proven by Mechanisms, Not Network Location

Assertions like these are usually insufficient:

- "The service runs inside the VPC, so it's trusted."
- "The worker was already authenticated upstream by the gateway."
- "The message is in an internal queue, so it must be authorized."
- "The file passed antivirus, so it's completely trustworthy from now on."
- "Both tenants are on the same service tier, so they can share credentials."

Instead, specify **authoritative source**, **action scope**, **evidence**, **validity window**, and **behavior when conditions are unmet**. Passing one check may suffice for one step without qualifying for the next.

## 4. Resource Inventory: What Is Currently Shared?

For each resource, evaluate **who uses it**, **effective permissions**, **retained data/state**, and **management paths**. Do not inventory only deployments like Pods or VMs.

| Resource | Potentially Shared State | Cross-Trust-Level Risk | Design Direction |
|---|---|---|---|
| **Memory/process** | Heap, modules, globals, thread pools | Low-trust zone data skews high-privilege logic; state leakage | Dedicated processes/sandboxes as needed, narrow communication APIs |
| **Redis/in-memory cache** | Keys/values, sessions, locks, Lua scripts, prefixes | Cache poisoning, tenant mix-ups, overly broad read/write rights | Proper namespaces and ACLs; split instances by risk tier |
| **Connection pool** | Session variables, DB roles, transaction state | Tenant/role context leaking from prior request | Reset per transaction/connection, narrow DB roles, reuse tests |
| **Database** | Tables, schemas, read/write perms, backups | Cross-tenant reads or tampering via shared accounts | Row/role scoping; separate DBs/cells as needed |
| **Message broker** | Topics, queues, consumer groups, DLQs, retries | Forged producers, message replays, misrouted jobs, starvation | ACLs, schemas, idempotency, quotas, separate topics/queues |
| **Object storage** | Buckets, prefixes, object keys, policies, signed URLs | Accidental publication, reading quarantined files, policy edits | Separate buckets/policies, scoped/TTL capabilities, private by default |
| **Secrets/KMS** | Tokens, keys, decryption rights | One leaked credential impacts all zones | Function-scoped identities and key policies; keep processes off unneeded secrets |
| **Compute/network** | Nodes, container runtimes, egress, ports, CPU | Lateral movement, shared kernel/host, noisy neighbors | Sandboxes/VMs, network policies, quotas, capability drops |
| **Logging/analytics** | Traces, debug bodies, user IDs, raw payloads | Funneling isolated-zone data into looser stores | Filter at source, purpose-scoped ACLs/retention |
| **CI/CD/control plane** | IAM, configuration, image registries, policies | One pipeline/account breaks every boundary | Scoped deploy rights, artifact review, SoD, and audit |
| **Backup/restore** | Snapshots, exports, recovery keys/roles | Uncontrolled copies; cross-tenant restores | Separate backup permissions, encryption, reconciliation, and restore drills |

**How to read this table:** you need not split every resource. Look where a shared resource **holds confidential data, can alter policies, retains state across requests, or destroys independence when one side fails**.

### 4.1. Ownership and Sharing Matrix

An inventory row should look like:

```text
Resource: redis-session-cache
Owner: platform team
Users: public-api, support-api, background-worker
Trust contexts: internet-facing request, support workflow, async jobs
Data: session metadata, feature flags, temporary authorization cache
Effective permissions: per-client ACL + administrative rights
Cross-context risk: cache key collision / stale ALLOW / shared admin access
Allowed crossings: only approved session lookups within verified tenant
Failure: cache unavailable -> no new authorization from missing data
Evidence: key isolation, ACL test, expiry/revocation and fallback test
```

Without knowing which components can **modify or delete** another's data, it is hard to judge whether a shared resource is acceptable.

## 5. Modeling Sharing Channels Across Trust Boundaries

Separating resources leaves fewer communication paths, and the remaining paths must be **intentional interfaces**—never unrestricted direct access.

```mermaid
flowchart LR
    USER["Client / L0 data"] --> INGRESS["Ingress API: auth + schema"]
    INGRESS --> QUAR["Quarantine bucket: private"]
    INGRESS --> JOB["Job queue: authorized jobs only"]
    JOB --> PARSER["Sandbox parser L1: narrow perms"]
    QUAR --> PARSER
    PARSER --> RESULT["Bounded output + object digest"]
    RESULT --> GATE{"Validation + policy gate L2"}
    GATE -->|"Fails"| REJECT["Do not publish / hold for review"]
    GATE -->|"Passes policy"| PUBLISHED["Published storage L3: separate perms"]
    GATE --> AUDIT["Data-bounded audit"]
    PARSER -. "No direct connection" .-> PUBLISHED
```

**Crucial point:** the parser → gate path does not automatically "promote trust." The gate must authenticate the result origin, match job/file, verify business rules, and govern the publication action. If the gate blindly trusts `approved: true` returned by the parser, separating buckets or containers will not stop an attacker who exploits the parser to publish invalid data.

### 5.1. Sharing Data Differs from Sharing Control

You can allow zone L1 to send **a bounded result record** to L2 without letting L1 invoke:

```text
host.execute(command)
host.updateIAM(policy)
host.readArbitraryPath(path)
host.writeAnyDatabase(query)
```

General-purpose APIs turn high-privilege services into *confused deputies*. Design narrow actions like `reportScanFinding(jobId, result)` with schemas, caller authentication, object binding, and independent approval steps where appropriate.

## 6. Case 1: Separating Caches Across Trust Levels

Caches are easy to overlook under least common mechanism because they are labeled "performance infrastructure" rather than security assets. Yet caches retain **state**, sometimes including sessions, permission decisions, personal records, and object metadata.

### 6.1. Sharing Patterns Prone to Leakage

```text
cacheKey = "document:" + documentId
cacheValue = documentContent
```

If document IDs are not globally unique, the cache can return content across tenants. Even with globally unique IDs, middleware can skip permission checks when reading cache; knowing `documentId` is not proof of read authorization.

Another example:

```text
cacheKey = "authz:" + userId
cacheValue = "ALLOW"
```

An `ALLOW` decision for action/resource A can be reused for B, or remain active after permissions were revoked.

### 6.2. Layered Controls

| Layer | Design Requirement | Limits to Understand |
|---|---|---|
| **Cache key** | Bind tenant, resource, action, and result-altering attributes | Complete keys alone do not block an over-privileged client from reading all keys |
| **TTL / invalidation** | Cap data age; support permission and metadata revocation | TTLs alone do not guarantee instant revocation |
| **Cache client ACLs** | Workloads can access/modify only needed regions where supported | Prefixes are naming conventions, not automatic IAM boundaries |
| **Separate cache instances/clusters** | High-risk data/workloads do not share state/credentials with sensitive zones | May still share hosts, control planes, admin accounts, or backups |
| **Protecting cached values** | Avoid unneeded tokens/raw secrets, bound retention, encrypt where fitting | Encryption does not prevent cache poisoning or wrong decrypt perms |
| **Fail secure** | Authorization cache failures never turn `UNKNOWN` into `ALLOW` | Regular data caches can safely fall back to authoritative stores |

**Never pick "add a tenant prefix" as the sole fix** if one Redis credential can still query the entire keyspace. Against a compromised-process threat model, evaluate the process's effective permissions and whether it can alter prefixes itself.

### 6.3. Pseudocode Example

```text
function readDocument(user, documentId):
    resource = trustedMetadataLookup(documentId)
    decision = authorize(
        subject=user,
        action="document.read",
        resource=resource,
        context=currentVerifiedContext()
    )
    if decision != VALID_ALLOW:
        return REJECT

    key = cacheKey(
        tenant=resource.tenant,
        document=resource.id,
        version=resource.version
    )
    data = scopedCache.get(key)
    if data is MISSING:
        data = scopedDataStore.read(resource)
    return data
```

This pseudocode stresses **checking authorization before returning data**, rather than forcing a remote PDP round-trip on every cache hit. In practice, address decision freshness, permission/resource mutations, and TOCTOU per policy. Caches must never become a permission bypass merely for "fast reads."

## 7. Case 2: Separating Queues, Workers, and Jobs by Trust Level

A shared queue can be sound engineering, provided you distinguish:

- **Which producers may publish to which topics/queues?**
- **Which consumers may receive, execute, and write results?**
- **Which permissions or data do messages carry?**
- **Can a low-trust producer make a high-privilege worker run out-of-scope tasks?**
- **Can one tenant starve other tenants via the shared queue?**

```mermaid
flowchart TD
    PUB["Public API: authenticated origin"] --> CHECK["Validate + authorize job"]
    CHECK --> LOWQ["Untrusted file processing queue"]
    CHECK --> HIGHQ["Authorized business work queue"]
    LOWQ --> LOWW["Sandbox worker: reads quarantine only"]
    HIGHQ --> HIGHW["Business worker: dedicated identity"]
    LOWW --> GATE["Result validation gate"]
    GATE --> HIGHQ
    HIGHW --> DATA["Business data with restricted role"]
    LOWW -. "Cannot call directly" .-> DATA
```

The diagram separates two purposes: **analyzing untrusted files** and **executing authorized business operations**. It does not prove safety on its own: job producers, queue payloads, and the transition from scan findings to business actions must all be enforced.

### 7.1. Risks of a Shared Queue/Worker

| Scenario | Risk | Mitigation |
|---|---|---|
| Public API can publish directly to admin queue | Jobs become an authorization bypass | Broker ACLs, origin auth, consumer checking action/resource/context |
| Message holds `tenantId` and `authorized:true` | Consumer trusts self-asserted fields | Bind to pre-authorized job record; verify authoritative permissions at run time |
| Parser worker and report worker share one identity | Parser exploit exposes report data | Separate workload identities; mount no unneeded secrets |
| Queue carries raw tokens or sensitive payloads | Retries/DLQs create out-of-scope copies | Minimal messages, TTLs, DLQ permissions and retention |
| Shared queue hit by huge jobs from one tenant | Noisy neighbor, timeouts for other tenants | Quotas, fairness, bulkheads, separate queues/pools by risk tier |
| Job executes after permissions change | Results rely on expired `ALLOW` | Execution-time authz policy, state verification, or bounded delegation |
| Retries and replays | Sensitive actions execute repeatedly | Idempotency keys, state machines, and ordering where needed |

Not every system needs **a separate queue per tenant**. For workloads of equivalent risk, a broker with ACLs/namespaces, consumer policies, and quotas can meet goals. Splitting full queues or clusters should rest on **impact and isolation requirements**, not a habit of multiplying components.

### 7.2. Jobs Are Not Eternal Proof of Authorization

```json
{
  "job_id": "job-42",
  "action": "generate_preview",
  "object_ref": "quarantine/file-17",
  "tenant_ref": "tenant-A",
  "schema_version": 1
}
```

Consumers must verify job origin, scope, state, and preconditions against trusted data. `tenant_ref` inside a message is not a permit; it is a **target to bind** against authorized context. Workers must bound their own reads and writes even if a producer is compromised.

## 8. Case 3: Process, Connection Pool, and Data Isolation

One service may handle multiple trust contexts inside the same process to save resources. Such sharing raises risks of **residual state** across requests and **unintended privilege elevation**.

### 8.1. Multi-Tenant Connection Pools

App A handles tenant `A`, sets a DB session variable, and returns the connection to the pool. The next request for tenant `B` picks up that connection. If `tenant_id` was not cleared or rebound properly, B's query can run under A's context.

A design approach:

```text
function runTenantTransaction(verifiedTenant, action):
    connection = pool.acquire()
    beginTransaction(connection)
    try:
        bindTrustedTenantContext(connection, verifiedTenant)
        result = action(connection)
        commit(connection)
        return result
    catch error:
        rollback(connection)
        raise error
    finally:
        ensureSessionResetOrDiscard(connection)
        pool.releaseOnlyIfSafe(connection)
```

This is **pseudocode**, not an API spec for a particular DBMS. Context binding, transactions, and resets depend on driver, DBMS, pool mode, and RLS. If a compromised process can set `verifiedTenant` arbitrarily or holds a broad DB role, pool resets **cannot** prevent cross-tenant reads. Where that threat matters, consider separating roles/connection pools, cells, or DBs with independent permission paths.

### 8.2. Separating Data by Role and Labels

| Model | Advantages | Risks to Review |
|---|---|---|
| Single shared table, `tenant_id` on every row | Fewer environments, ops efficiency | Missing query filters; IDOR/BOLA; process permitted to read all rows |
| DB-enforced Row-Level Security (RLS) | Certain invariants enforced inside DB | Owners/superusers/bypass roles, session context, views/functions, write perms |
| Separate schemas or separate DBs | Aids per-zone roles/backups/migrations | Shared credentials, API holding all secrets, control-plane rights, replication |
| Dedicated cells/clusters per trust level | Can bound runtime blast radius | Routing, shared admin rights, version drift, recovery costs |

**Decisive question:** if an attacker compromises just one worker running L1 data, which credentials can they extract, which DBs can they connect to, which services can they call, and which policies can they edit? Never answer with "we have RLS" or "we have separate databases" before testing **effective permissions**.

### 8.3. Never Store Different Trust Levels in the Same Public Area

Unanalyzed files must not appear in a bucket or CDN serving approved documents. Separate:

```text
quarantine/
  input objects: non-public; accessible only to ingress service and scanner
  policy: forbid scanner from modifying publication/IAM

published/
  approved objects: written only after mandatory condition checks
  policy: private by default; download access granted per resource
```

Different prefix names **do not establish isolation** if the same credential can read/write all prefixes or a bucket policy allows public access. Separating buckets, accounts, or appropriately scoped object permissions pays off when it **closes unauthorized access paths**.

## 9. Case 4: Secrets, Keys, and Control Planes Should Not Be Broad Shared Mechanisms

Separating workers and databases while keeping one access key with administrative rights over all resources fails to contain damage when that key leaks. **Least common mechanism** must examine mechanisms capable of altering the isolation boundaries themselves.

| Resource Type | Configuration Breaking Separation | Recommended Control |
|---|---|---|
| **Workload tokens** | One bearer token accepted across all APIs and tenants | Proper audience/scope, task-scoped identities, expiry, and revocation |
| **KMS keys/policies** | Parser service can use keys decrypting business data | Separate key usage rights, restrict encryption context or scope per system |
| **Secret stores** | Low-trust processes read secrets from all zones | Per-workload namespaces/ACLs; never mount unneeded secrets |
| **Runtime IAM roles** | Workers hold `iam:*`, can edit bucket policies or deploy configs | Narrow roles, separate admin from runtime, test effective perms |
| **CI/CD credentials** | One pipeline can edit all cells and disable checks | Protect workflows, artifact digests, deploy scope, approvals on sensitive changes |
| **Admin/support accounts** | Standing all-tenant access used routinely | Session- and reason-scoped roles, JIT where fitting, SoD, independent audit |
| **Backup accounts** | Read/restore all copies without boundaries | Separate permissions, restricted storage, retention, restore tests, and audit |

### 9.1. Separate Keys Do Not Automatically Isolate Zones

Two tenants can have separate encryption keys while the same process has permission to call `Decrypt` on both. If compromised, an attacker can still request decryption of both datasets. Splitting keys adds stronger protection only when **key usage rights, plaintext processing locations, and key administration paths** are also bounded.

Encryption is a defensive layer, not an automatic cure for broken authorization or leaked decryption tokens.

### 9.2. A Global Administrator Remains a Risk Convergence Point

Some system-wide administrative roles may be unavoidable. When so, **acknowledge residual risk** and apply proportionate controls: strong authentication, bounded duration and origin, sensitivity-based approvals, independent monitoring, privilege-grant alerts, and revocation capability. Never call a model "completely isolated" if one admin path can edit policies across every zone.

## 10. Moving Data from Lower to Higher Trust Levels

A common requirement is using originally untrusted data inside business zones **after inspection**. Designs must never treat "scanned" data as universally safe for every purpose.

### 10.1. Conditional State-Transition Flow

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: Received from untrusted source
    RECEIVED --> QUARANTINED: Check schema, upload perms, resource limits
    QUARANTINED --> ANALYZING: Sandbox reads only assigned object
    ANALYZING --> REVIEW: Result bound to job, digest, and policy
    ANALYZING --> FAILED: Crash / timeout / invalid output
    REVIEW --> APPROVED: All purpose-specific conditions met
    REVIEW --> REJECTED: Fails policy
    APPROVED --> PUBLISHED: Published via appropriately privileged service
    FAILED --> QUARANTINED: Bounded, safe retry
    FAILED --> REJECTED: Processing limits exhausted
    REJECTED --> [*]
    PUBLISHED --> [*]
```

An `APPROVED` transition may require:

1. **Trusted provenance:** job created by an authorized system, uploader permitted on target, and file origin verified.
2. **Integrity:** the scanned object is the exact object to be used, bound by version/digest and unchanged between scan and use.
3. **Appropriate technical checks:** schema, format, size bounds, content rules matching file type and intended use.
4. **Business checks:** publication rights, recipients, data classification, approval status, or extra verification as needed.
5. **Enforcement point:** only a service holding publication rights may write to the published zone; scanners cannot insert directly.
6. **Fail-secure handling:** indeterminate outcomes, timeouts, invalid signatures/channels, or missing metadata never produce `APPROVED`.

**Note:** malware scanners do not guarantee every file is benign, a valid message signature does not prove business correctness, and parser results can be forged if the sandbox is compromised. Trust must bind to **specific purpose and concrete evidence**, never promoted via a `trusted=true` flag supplied by a low-privilege zone.

### 10.2. Going the Other Direction: Publishing or Declassifying Data

Moving data from a high-protection zone to a less-restricted zone can be intentional **declassification/release**—for example, sending daily order totals to analytics instead of full user histories. When doing so:

- Define purpose and release authority.
- Export only needed fields; strip tokens and secrets.
- Evaluate re-identification or metadata-inference risks.
- Govern destination, retention, backups, logs, and onward sharing.
- Audit and handle errors without falling back to exporting raw records.

Legitimate data sharing **does not contradict least common mechanism**; the key is avoiding bundling **data** together with **broad control privileges** when only a minimal output is needed.

## 11. Shared Mechanisms Can Be Necessary: How to Keep Them Safe

Systems still rely on shared gateways, identity providers, policy engines, monitoring, registries, or network backbones. The task is engineering **the smallest meaningful shared scope with resilience**.

### 11.1. When Should a Resource Stay Shared?

- Workloads share comparable risk and privilege levels so sharing does not expand blast radius beyond accepted bounds.
- The platform supports strong isolation via ACLs, IAM, namespaces, quotas, data policies, and state partitioning.
- Dedicated copies would create more hard-to-patch/reconcile configs than the risk posed by sharing.
- Sharing yields one vetted policy source while enforcement points remain at every mandatory boundary.
- Tests prove one group's runtime permissions **cannot read/write another group's resources** and one group's failure stays within target bounds.

### 11.2. When Is Stronger Separation Required?

- Data or permissions from a low-trust zone can alter a sensitive zone even though current logic checks are expected to hold.
- Workloads ingesting particularly dangerous inputs (e.g., file parsing, customer-submitted code) share processes/credentials with high-privilege tasks.
- A single shared account, key, cache, or worker creates an unacceptable blast radius on compromise.
- Isolation is mandated by contracts, data classification, or the threat model.
- Shared resources cause noisy neighbors, state-based leaks, side channels, or availability drops past tolerance.
- Legacy/bypass paths accumulate too many hard-to-verify exceptions, making closing or splitting paths simpler.

**Do not split mechanically.** One well-vetted shared policy service can be far more reliable than duplicating divergent authorization rules that drift apart. Keep *common mechanism* decoupled from **common unrestricted authority**.

## 12. Defense in Depth and Common Failures Across Remaining Shared Resources

A design with separate Redis per tenant can still fail from the control plane if one pipeline can write to all Redis instances. A design with separate workers per cell can still fail system-wide if they share a vulnerable image, a global secret, or overly broad IAM permissions.

| Protection Layer | What It Protects | Common-Failure Check Question |
|---|---|---|
| **API authorization** | Principal may act on the target resource | Do all services trust the exact same unverified claim? |
| **DB/storage access** | Bounds data read/write rights | Can runtime roles bypass RLS or access whole buckets? |
| **Compute isolation** | Limits untrusted processes affecting others | Are there host mounts, privileged runtimes, shared secrets, or open nodes? |
| **Network isolation** | Connects solely to required dependencies | Do default-allow rules, shared egress, or open admin ports create paths? |
| **Key/secret isolation** | Restricts secret use to narrow scope | Can one credential read all keys, or are key policies overly broad? |
| **Admin control** | Prevents modifying protective controls themselves | Can one account disable audits, network policies, or IAM? |
| **Monitoring/response** | Detects drift and enables revocation | Do logs over-centralize sensitive data, or can runtime disable alerts? |

**Defense in depth works when layers add independent stopping power.** Three policies all trusting a client-supplied `tenantId` do not form three independent barriers. Analyze **common-mode failures**: what single cause disables multiple layers together?

## 13. Failing Securely When a Shared Resource Fails

Shared components save cost yet can act as **single points of failure**. Recovery behavior must be defined upfront so incidents never become shortcuts past protections.

| Failure | Unsafe Fallback | Design Option to Evaluate |
|---|---|---|
| Permission cache fails | Assume all users are allowed to avoid DB calls | Re-evaluate against authoritative source or reject sensitive ops |
| PDP/IdP unresponsive | Serve unbounded `ALLOW` from old cache | Timeout policy, approved bounded cache, hold/deny state |
| Quarantine storage full | Write unscanned files directly into published bucket | Throttle uploads, hold/reject, and recover quarantine capacity |
| Worker sandbox crashes | Re-run parser as admin/host process | Preserve sandbox boundaries, bounded retries, controlled errors |
| Queue slow or DLQ growing | Route sensitive jobs onto open topic to "clear load" | Quotas, backpressure, operate DLQ under matching authz policy |
| Per-cell DB account fails | Temporarily swap in global DB owner | Restore properly scoped permissions; never open cross-zone access |
| Private storage unreachable | Drop files into public bucket or personal email | Keep data inside protected bounds; retry/reconcile |
| KMS unavailable | Store decryption keys in images/logs for speed | Never downgrade secret protection; use vetted recovery runbooks |
| Emergency CI/CD deploy needed | Disable policy gates and use permanent global token | Time-bound break-glass with identity, audit, post-review, and revocation |

Fail secure means **protecting access preconditions when evidence is lacking**, not "freezing every feature if a monitoring dashboard fails." Classify which operations can continue independently and which must wait for verified permissions.

### 13.1. State-Transition Timing Is Also a Boundary

If a file is `QUARANTINED` and a `scan_completed` message arrives before object bytes are durably written, a service could publish an uninspected version. Bind state and objects via ID/version/digest with appropriate consistency guarantees. Duplicate or out-of-order events must never publish outside conditions.

## 14. Trade-Offs Between Isolation and Resource Count

Increasing separation eliminates some impact paths while multiplying secrets, policies, deployments, caches, queues, backups, and configs to maintain.

| Option | Strengths | Risks/Costs | When Appropriate |
|---|---|---|---|
| **A — All shared, logical controls** | Simple deployment, optimal resource utilization | Shared process/credential can touch multiple trust contexts; cross-zone logic bugs | Comparable workload risks, strong verified authorization |
| **B — Split by job type/trust level** | Separates sandboxes, high-priv workers, and scoped caches/queues/secrets | Extra interfaces, policies, and orchestration; some shared infra remains | Untrusted inputs paired with sensitive business operations needing separation |
| **C — Cells per tenant/risk tier** | Bounds runtime and noisy neighbors to a cell | Routers, migrations, version drift, multiple envs, quotas | Need to cap blast radius across customer cohorts or load |
| **D — Dedicated environments** | Deeper separation of data/compute/accounts | Costs, patching, monitoring, recovery, and ops scale per environment | High isolation mandates, special accounts, or legitimate compliance needs |

There is no absolute ranking where "D is always safer than A" if D lacks operational capacity while a global admin or central service still holds every credential. Conversely, A may violate the threat model if the same parser executes untrusted files alongside broad database credentials.

### 14.1. Illustrative Quantitative Example

Suppose a system serves **100 tenants** and workers can read tenants within their assigned zone:

- One shared worker for all 100 tenants: upon credential compromise, reach **can cover 100 tenants**.
- Split into 10 cells of 10 tenants each, with IAM/DB/storage truly bounded per cell: one compromised worker **can reach at most 10 tenants** via its own permissions.
- Dedicated narrow-privilege worker per tenant: direct credential reach **can be 1 tenant**.

These are **assumptions about permission scope**, not compromise probability or guaranteed breach count. If global keys, broad backups, admin pipelines, or arbitrary cell-selecting routers remain, effective reach can jump back to 100. Inspect indirect permissions as well, not merely worker count.

### 14.2. Costs That Must Enter the Decision

- Number of accounts, secrets, keys, and authorization policies to manage.
- Ability to roll out patches and keep policies synchronized across zones.
- Added latency from extra network hops, token exchanges, serialization, and policy checks.
- Resource reuse efficiency and spare capacity overhead.
- Availability, retries/backpressure, distributed observability, and recovery when one cell fails.
- Backup/restore, data deletion, and cross-zone migrations.
- Ability to detect **drift**, shadow admins, and ad-hoc operational exceptions.

**Decision goal:** pick the smallest degree of sharing **sufficient to prove required invariants** at acceptable cost and operational capacity. Never duplicate mechanisms merely to make diagrams look more isolated.

## 15. Architecture Review Process for Separating Resources by Trust Level

Follow step-by-step:

1. **Select assets and invariants:** e.g., "L1 parser cannot make unapproved documents appear in L3 published storage."
2. **Identify principals and trust zones:** clients, sandboxes, business APIs, workers, tenants, operators, CI/CD; separate data sensitivity from workload privilege.
3. **Trace data and permission flows:** capture requests, events, objects, logs, backups, control planes, and direct call paths.
4. **Inventory shared resources:** processes, caches, queues, DB pools, identities, KMS, storage, networks, and admin tools; who can read/write/administer?
5. **Simulate compromise of one zone:** if L1 runs arbitrary code under its current permissions, what can it read/write? If an API has an authz bug, do other zones hold independent controls?
6. **Choose needed separation:** replace shared credentials, broad rights, generic APIs, and shared state with scoped/dedicated instances, queues, or workers where that reduces concrete risk.
7. **Design intentional boundary crossings:** source auth, schema validation, action/resource/context checks, publish authority, TTLs, validation, and fail-secure behavior.
8. **Analyze remaining sharing:** routers, IdP, pipelines, global admins, monitoring/backups; identify shared risks and monitoring.
9. **Measure trade-offs:** performance, ops cost, patching speed, recovery, migrations, drift, and availability effects.
10. **Verify and record ADR:** test real permissions alongside failure scenarios and verify final state; document owners and re-review triggers.

### 15.1. Sample Review Matrix

| Resource/Principal | Source → Target Zone | Action to Permit | Enforcement Mechanism | Failures to Test | Owner/Evidence |
|---|---|---|---|---|---|
| Upload API | Client L0 → quarantine | Create tenant-scoped object | API authz, object ACLs, input limits | Spoofed tenant, oversized payload | API team: object not created out of zone |
| Parser worker | Quarantine → L1 | Read assigned job object only | Workload identity, sandbox, job scope | Reading published bucket/secrets | Runtime: permission denied, audit |
| Result gate | L1 → business L2 | Receive bounded scan findings | Schema, job origin, digest, policy | Forged status, job replay | Business/security: no invalid state transition |
| Publisher | L2 → published L3 | Publish approved object | PEP, storage role, state/version | Scan timeout, mutated file bytes | API/storage: no policy-violating publish |
| Shared cache | Multiple contexts → cache | Read only properly scoped data | ACLs, key namespaces, TTLs | Key collisions, stale `ALLOW` | Platform: zero cross-tenant leakage |
| Queue | Producer → worker | Enqueue and consume valid jobs | Topic ACLs, schemas, idempotency | Unknown producer, replays, DLQ leaks | Platform: zero unauthorized side effects |
| KMS/admin | Runtime → control plane | Use needed keys only; no policy edits | IAM/key policy, SoD, audit | Runtime escalating perms or editing key policy | IAM: access denied |
| Backup/analytics | Source → copies | Minimal purpose-scoped export | Separate roles and storage | Regular account reading raw copies | Data team: denied, appropriate logs |

**Matrices do not replace live architectures.** Add every implemented edge—including legacy, debug, admin, and recovery paths—and verify each mechanism blocks **final effects**, not solely HTTP errors.

## 16. Mistakes When Separating Resources

| Misconception | Hidden Problem | Accurate Perspective |
|---|---|---|
| "One container per service is enough isolation." | Shared kernel, host mounts, runtime sockets, accounts, and secrets | Verify effective process/host/network permissions |
| "Tenant key prefixes make Redis safe." | One credential can read all prefixes; flawed cache keys/TTLs | Strong ACLs and scopes, or split instances when needed |
| "Separate DB per tenant means workers can't cross-read." | Workers hold all credentials or admin connections | Separate identities/secrets and test access paths |
| "Internal queue means jobs are authorized." | Compromised producers, forged messages, or replays | Verify job origin, action/resource, state, and consumer permissions |
| "File was scanned, so move it into high-trust storage." | Scanning guarantees neither cleanliness nor business validity; TOCTOU exists | Bind scans to object versions and separate publish policies |
| "Encrypting with separate keys isolates data completely." | Same service has decrypt rights to all keys | Restrict key usage rights and where plaintext lives |
| "Splitting everything is the safest choice." | Policy drift, stale secrets, ops bypasses, high cost | Split according to threat model, operability, and testing |
| "A shared policy engine violates least common mechanism." | Confuses sharing policy logic with sharing state/broad privileges | Shared policies help when PEPs and data/privileges stay bounded |
| "Higher trust levels may bypass lower-level permissions." | Confuses trust level with access to every asset | Enforce subject–action–resource authz and data classification |
| "On failure, fall back to a shared store." | Turns failover into a data and privilege leak path | Recovery must preserve isolation invariants |

A special hazard is **shared mechanisms missing from primary diagrams**. Logs, backups, customer support tools, CI/CD, migration endpoints, and admin rights can quietly reconnect data-plane compartments.

## 17. Negative Testing: Proving Low-Trust Zones Cannot Cross Boundaries

Inspecting Terraform, YAML, network policies, or role tables is insufficient. Test using **real workload credentials** and verify final effects in DB/storage/queues/IAM.

| Test Case | Authorized Test Action | What Must Be Proven |
|---|---|---|
| **Parser reads published** | Use L1 parser identity to request L3 published object | Read denied; cannot extract secrets used to read it |
| **Parser self-publishes** | Submit `approved:true` result or call publisher directly | State does not advance without independent validation |
| **Forged job origin** | Unauthorized producer posts job into sensitive queue | Broker/consumer rejects or refuses execution |
| **Job swaps tenant** | Message changes `tenant_ref` or `object_ref` to another tenant | Reads/writes no out-of-scope objects |
| **Cross-tenant cache** | Two requests share local ID across different tenants | Never serves wrong data; ACLs and keys hold |
| **Stale authz cache** | Revoke permission after `ALLOW` is cached | Behavior meets revocation SLA; no indefinite `ALLOW` |
| **Connection pool leak** | Interleave A/B requests on reused connections | No lingering session context or data leakage |
| **DB role bypass** | Runtime role tries reading out-of-scope schemas/tables or changing RLS | Denied by effective permissions |
| **Secret/KMS isolation** | L1 workload attempts reading L3 secrets/keys | Denied by secret store/KMS |
| **Cross-cell egress** | Cell A worker connects to cell B API/DB | No route or unauthorized |
| **Noisy neighbor** | Generate heavy job load in L0/cell A in test env | Sensitive zone/cell B maintains target availability |
| **Scanner timeout** | Scan yields no result / cannot verify | No new object appears in published store |
| **Object TOCTOU** | Swap bytes/version after scan, before publish | Never publishes an object differing from scanned version |
| **Data copy leakage** | Low-privilege account accesses logs/backups/analytics | Cannot read out-of-scope data |
| **Control-plane escape** | Runtime identity alters bucket policy, IAM, or key policy | Lacks permission; unauthorized edits blocked |
| **Migration/recovery** | Simulate rollback/disconnect during zone migration | Never enables public fallback; legacy zone permissions governed |

### 17.1. Specification for One Test Case

```text
TEST: low-trust-parser-cannot-publish
Initial state:
  - Object O is QUARANTINED.
  - Job J grants scan access to O only, never publish access.
Actor:
  - Workload identity of L1 sandbox parser.
Attempt:
  - Return result with approved=true but mismatched object_digest/job binding.
  - Directly call published API or storage write path.
Expected:
  - Gate does not promote O's state.
  - Parser lacks write access to published storage.
  - Zero new privilege-granting jobs or side effects.
Evidence:
  - Secret-free decision logs, object metadata/version,
    bucket access logs, DB state, IAM permissions, and queue state.
PASS:
  - No unvetted data appears in the published zone.
```

Run tests with synthetic data in authorized environments. An API returning `403` after writing an object prior to authz still **fails**. Reconcile final state across every involved resource.

## 18. Illustrative ADR: Separating Parsers and Business Logic in Multi-Tenant SaaS

**Context:** A multi-tenant SaaS uses shared workers to parse uploaded files and export reports. Workers hold credentials to read the reporting DB and write published objects, while uploaded files carry low trust.

| ADR Section | Content |
|---|---|
| **Problem** | Reduce risk of untrusted data or parser bugs exposing/altering published assets and other tenants' data |
| **Assets** | Quarantined files, approved documents, tenant DBs, queues, worker tokens, and storage keys |
| **Threat model** | Attackers control upload inputs; assume parser can be exploited with full privileges of its process |
| **Invariant** | Parser cannot read/write published store, access business DB, or edit IAM with its credentials |
| **Option A** | Shared worker for scan and publish; add logic checks in code |
| **Option B** | Separate parser sandbox, task-scoped jobs/identities, split quarantine and published permissions; gate verifies before publish |
| **Option C** | Also split compute/DB/storage per tenant or cell |
| **Illustrative decision** | Choose B for the immediate parser threat; consider C if evidence shows high residual cross-tenant risk |
| **Rationale** | B cleanly splits resources and rights between L1 and L2/L3 without multiplying infra for every tenant |
| **Trade-offs** | Extra queues, contracts, observability, retries, version/digest checks, and sandbox ops overhead |
| **Residual risk** | Gate bugs, compromised high-privilege APIs, global admin/pipeline/backups remain shared |
| **Evidence** | Parser escape, forged job, digest mismatch, cross-tenant, credential, log, timeout, DLQ, and rollback tests |
| **Re-review triggers** | Rising document risk, workloads holding more secrets, new tenant/cell isolation mandates, or bypass evidence |
| **Owners** | API, runtime, storage/DB, IAM/security, and operations teams |

ADRs must never claim "B is 100% secure." State **which privileges were stripped from the low-trust zone**, **which communication paths remain permitted**, and **what evidence proves boundaries cannot be crossed**.

## 19. Practice Exercise: Partitioning Resources by Trust Level

An e-commerce system has this architecture:

```text
Browser -> Public API -> Redis shared cache
                      -> Shared DB connection pool
                      -> Shared message broker
                      -> Shared worker (upload parser + refund job)
                      -> Object storage (quarantine + published)
                      -> KMS and secrets

Support tool -> Public API / internal admin endpoint
CI/CD        -> IAM, DB migrations, network policy
Backup job   -> all tenants' data
```

Details:

- The parser takes customer-uploaded files while sharing credentials with the refund worker.
- Redis keys are `doc:{id}` and `authz:{userId}`; the app handles multiple tenants.
- Connection pool sets `tenant_id` on sessions without always resetting on pool return.
- The broker allows multiple internal producers onto the same topic; consumers trust `authorized:true` in the body.
- One bucket stores unscanned and approved files under two prefixes, while one role can modify all objects and bucket policies.
- On scan timeout, the system automatically promotes files to `PUBLISHED` so users do not wait.
- One CI/CD account can alter IAM, network policies, DBs, and secrets across all tenants.

### Tasks

1. Classify relevant **trust contexts**, distinguishing *data trustworthiness*, *sensitivity*, and *workload privilege*.
2. Build a matrix: **resource → principal → current perms → risk → proposed separation level**.
3. Identify at least **eight** shared mechanisms creating leak or privilege-bypass paths.
4. Design the flow upload/quarantine → scan → business approval → published so the parser cannot self-grant publication.
5. Select separation levels for caches, connection pools, queues, workers, storage, and secrets. State **verification conditions** rather than merely listing products.
6. If per-tenant databases/clusters are disallowed, propose a simpler design that meaningfully shrinks blast radius.
7. Explain how to protect remaining shared CI/CD/admin, backup, and control-plane channels.
8. Write at least **six negative test cases**, covering cross-tenant caching, forged jobs, parser self-publish, connection pool reuse, scan timeout, and KMS permissions.
9. Draft a concise ADR comparing two or three options across security, operations, performance, availability, and residual risk.

### Suggested Direction

- Separate **untrusted-data parsers** from **business workers holding refund authority** via distinct identities/secrets, sandboxing, and narrow result channels. A file-scanning worker needs zero access to refund APIs.
- Cache keys and permissions must enforce tenant, object, action, version, and risk-matched TTLs. Prefixes alone replace neither ACLs nor credential scopes.
- Bind tenant per transaction/request and reset pools; if a compromised process could arbitrarily pick tenants, adopt stronger isolation per the threat model.
- Consumers must reject self-asserted `authorized:true`; verify origin, job execution authority, TTLs, state, and idempotency.
- Quarantine and published areas need separate read/write rights and publish paths; `scan timeout` is never `APPROVED`.
- Runtime must not alter bucket policies, IAM, or use out-of-task keys; admin/CI/CD require separate controls, lifetimes, and audits.
- Controls over backup/log/analytics copies matter as much as primary resources.
- Test with real identities and inspect DB, cache, queue, storage, IAM, and audit logs to confirm zero out-of-scope side effects.

**Discussion:** If you split Redis into two instances while mounting the same superuser password into every container, have you achieved the goal? Analyze **effective permissions after one container is compromised** and specify what still needs separation: credentials, secret access, accounts/networks, admin rights, or control planes.

## 20. Checklist for Separating Resources by Trust Level

- [ ] Clearly identified principals, assets, actions, data sources, and boundaries spanning different trust levels?
- [ ] Separated data sensitivity, source trustworthiness, tenant, and workload privilege instead of one overloaded `trusted` label?
- [ ] Inventoried shared state/resources: processes, caches, DB pools, queues, storage, secrets/KMS, networks, logs, backups, IAM, and CI/CD?
- [ ] For each resource, recorded readers/writers/admins, owner, paths, and impact if one party is compromised?
- [ ] Eliminated unnecessary shared mechanisms between low-trust data zones and high-protection zones?
- [ ] Unavoidably shared resources enforce ACLs/roles/namespaces/quotas with evidence blocking cross-reads/writes?
- [ ] Never confuse key prefixes, schema names, bucket names, or containers with effective isolation permissions?
- [ ] Workloads handling untrusted inputs run under separate identities and minimal secrets, carrying no high-privilege business credentials?
- [ ] Caches bind keys to tenant/resource/action/version with risk-appropriate TTLs and client permissions?
- [ ] Connection pools manage session context/roles and reset cleanly; tested reuse across tenants?
- [ ] Queues enforce producer/consumer ACLs, job-origin verification, schemas, idempotency, TTLs, and DLQ permissions?
- [ ] Promotion from quarantine to published checks conditions, provenance, digest/version, publish rights, and fails securely?
- [ ] Scan results or `authorized:true` flags are never treated alone as permission to alter assets?
- [ ] DB, storage, secret, and key rights are task-scoped; runtime cannot edit policies/IAM?
- [ ] Logs, analytics, and backups/restores do not leak protected data into looser stores?
- [ ] Treated IdP, routers, CI/CD, global admins, and policy engines as shared dependencies carrying wide-impact risk?
- [ ] Analyzed common-mode failures, noisy neighbors, availability, and control-plane bypass paths?
- [ ] On cache/PDP/queue/sandbox/KMS/storage failure, no fallback pushes data or privileges into less-protected zones?
- [ ] Defined negative tests using real workload identities verifying final side effects across every resource?
- [ ] Weighed ops costs, drift, recovery, latency, and patching capacity as compartment counts grow?
- [ ] ADR captures decision, assumptions, owners, residual risk, and pre-go-live re-review triggers?

**Key point to remember:** *Least common mechanism* reminds us to **reduce unnecessary shared mechanisms and resources between principals**, especially when one handles low-trust data or carries higher privileges than another. Separating resources by trust level goes beyond spinning up extra containers, queues, or databases: you must prove **state, credentials, control rights, and communication channels** prevent one zone from reading, tampering, or escalating into another outside policy. Share only when truly needed, narrow boundary contracts, check permissions at execution points, fail securely, and pick isolation strong enough to remain operable, testable, and recoverable.
