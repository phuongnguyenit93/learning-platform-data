# Partitioning Sensitive Data

## 1. Why does sensitive data need to be partitioned?

**Compartmentalization** is a design principle that organizes resources, data, privileges, and access paths into **domains with clearly controlled boundaries**. An incident, compromised account, or buggy code path in one domain should not automatically allow an attacker to access all data in other domains.

Imagine an ordering system serving hundreds of businesses. Customer data, payment records, and orders of business A must not leak to business B; operational logs must not become a full copy of personal information; the email-sending service account must not read all payment records. If all data sits in one store, uses a single broad-privilege credential, and lacks object-level controls, one bad access path can spread impact across the entire system.

**Partitioning sensitive data** is more than splitting a database into multiple tables or enabling disk encryption. It combines:

- **Data classification:** identify what data is sensitive, why, who owns it, and for what purpose it may be used.
- **Trust boundaries:** specify which domains may receive, process, store, or transmit data; data crossing boundaries must be checked.
- **Effective authorization:** each principal/workload acts only on needed data within its tenant, task, and time window.
- **Fault and privilege separation:** contain impact if a service, key, or account is compromised.
- **Lifecycle controls:** backups, replicas, logs, caches, search, events, test data, archival, and disposal must preserve appropriate boundaries.
- **Verification evidence:** test valid access, cross-zone access, and behavior when one control layer fails.

This lesson belongs to the **Compartmentalization** chapter of the **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES** module. The module's goal is applying **least privilege, secure defaults, defense in depth, and fail-secure error handling**, identifying **trust boundaries**, shrinking the **attack surface**, and evaluating architectural decisions before deployment.

After this lesson, learners can:

1. Map and inventory data zones by sensitivity, tenant, purpose, environment, and authorized subjects.
2. Choose suitable partitioning models: table/schema separation, dedicated databases, accounts, storage clusters, networks, encryption keys, or dedicated services.
3. Distinguish **logical isolation**, **privilege isolation**, **cryptographic isolation**, and **infrastructure isolation**; recognize each layer's limits.
4. Design data flowing across APIs, queues, caches, search, analytics, backups, and logs without widening access scope.
5. Handle admin privileges, background tasks, incidents, key compromises, and cross-tenant support needs without breaking boundaries.
6. Test, measure blast radius, and document evidence-backed architectural decisions.

## 2. Classifying data and defining protection boundaries

No single partitioning model fits every organization. First classify **by impact and intended use**, then choose storage locations, privileges, and controls.

| Example data category | Characteristics | Handling considerations |
| --- | --- | --- |
| Public data | Intentionally published | Integrity controls, publication source, anti-tampering |
| Internal data | Processes and reports not intended for external parties | Restrict to organization accounts and functional scope |
| Personal/customer data | Names, contacts, transaction records, support history | Tenant/purpose bounds, sensitive fields, retention periods |
| Sensitive payment data | Payment-related info, tokens, financial details | Strong partitioning, process only permitted fields, avoid extra copies |
| Authentication & secret data | API keys, private keys, signing secrets, credentials | Dedicated secret/key store, narrow workload access, rotation, auditing |
| Security governance data | Policy configs, audit logs, emergency recovery data | Separate edit, approval, and audit privileges |
| Derived operational data | Logs, traces, snapshots, search indexes, summary reports | Strip/mask unneeded data, separate access controls and retention |

This classification is **illustrative**. Organizations must define terms, owners, legal/contractual requirements, and sensitivity for their real systems. An email address or order ID may be sensitive in one context and not in another. Aggregated data can also reveal information if groups are too small or re-identification is possible.

### Five partitioning axes that often coexist

1. **Tenant/customer:** prevent customer A from reading, writing, exporting, or inferring B's data.
2. **Sensitivity level:** public profiles, internal info, PII, secrets, and highly sensitive data may require distinct storage paths and privileges.
3. **Business purpose:** the notification service needs only a destination address and allowed content, not full financial records.
4. **Environment/operational state:** production, staging, development, analytics, and incident response do not share secrets or raw data by default.
5. **Organizational/geographic/infrastructure boundaries:** operations teams, integration partners, processing/storage regions, and external providers carry distinct trust assumptions.

One object can sit on **multiple axes**: contact details of customer A in production, used solely for support and notifications, disallowed from export to development. Therefore, a single boolean like `is_sensitive=true` is often insufficient to enforce policies.

### Every zone needs a protection contract

| Zone attribute | Questions to answer |
| --- | --- |
| `zone_id` and included data | What data types belong to this zone? Where are copies/derivatives? |
| Owner/steward | Who approves access grants and policy changes? |
| Permitted actors and workloads | Who may read, write, search, export, administer, and back up? |
| Purpose and lifetime | Why is the data used and until when should it persist? |
| Entry/exit points | Through which APIs, queues, DBs, and exports does data enter and leave? |
| Policies and conditions | Where are tenant, resource, role, consent, approval, and context checked? |
| Keys/credentials | Which keys are used, and who may decrypt or create copies? |
| Audit and failure behavior | How are missing permissions/keys/policies denied; who may view trails? |
| Acceptance evidence | Which cross-zone tests, failure tests, side-effect tests, and effective-privilege reports exist? |

A named zone with **no privilege boundaries** is just an organizational label. Security boundaries must actually block invalid principals at entry points or resource-access points.

## 3. Threat model: if a domain is compromised, what is impacted?

Partitioning limits **blast radius**: the range of data, systems, and privileges impacted when a component is compromised or fails. State explicit assumptions:

- An attacker hijacks a session of a tenant A user.
- The email workload leaks its credentials and can call APIs/DBs within that workload's rights.
- An endpoint misses a tenant check or allows swapping resource IDs.
- An operator holds overly broad access rights.
- One zone's secret or encryption key is exposed.
- A bug in a queue processor causes A's message to execute in B's context.
- A snapshot, search index, or export file is accessed directly outside the main API.

| Scenario | Without proper partitioning | Target with partitioning |
| --- | --- | --- |
| User A session hijacked | Queries data system-wide by swapping IDs | Only objects belonging to A under active permissions can be used |
| Notification service account leaked | Reads all customer, payment, and secret tables | Reads only fields and resources required to send notifications |
| API omits tenant check | Returns B's record to A | DB/data-policy layer still constrains scope |
| Worker receives wrong-tenant event | Writes order state belonging to B | Verifies source, scope, tenant, and state at executor |
| Backup credential leaked | All production backups can be downloaded | Separate backup store privileges and keys, restricted copy/restore |
| One encryption key leaked | Decrypts every tenant/environment | Bounded key scope, rotation, and key-usage controls |
| Admin account abused | Bypasses policies, alters audit logs, accesses all zones | Separation of duties, JIT, approvals, monitoring, and privilege boundaries |

**Partitioning does not eliminate all threats on its own.** If a root operator or central key-management service holds global rights, splitting databases may not restrict them. Evaluate the **control plane** (authority to alter configs/keys/policies) as well as the **data plane** (normal read/write paths).

## 4. Reference architecture: clear boundaries, minimal cross-zone paths

Consider a multi-tenant ordering service. General order details, contact information, and payment-related details differ in sensitivity and purpose.

~~~mermaid
flowchart LR
    CLIENT[Customer / Tenant A] -->|B1| GW[Gateway / authentication]
    GW -->|B2| ORD[Orders API / PEP]
    ORD -->|B3| ODB[(Orders DB - tenant scoped)]
    ORD -->|B4: minimal info| NOTIF[Notification service]
    NOTIF -->|B5| CONTACT[(Contact vault)]
    ORD -->|B6: payment reference| PAY[Payment adapter]
    PAY -->|B7| TOKEN[(Payment token vault)]
    ORD -->|B8: schema-bound event| QUEUE[(Tenant-scoped events)]
    QUEUE --> WORKER[Reporting worker / PEP]
    WORKER --> REPORT[(Report storage)]
    SEC[Security operations / JIT] -->|B9| KEY[Key and secret management]
    KEY -.->|Per-workload/zone grant| CONTACT
    KEY -.->|Per-workload/zone grant| TOKEN
~~~

In this architecture:

- **Orders API** handles orders and reference IDs without automatically holding rights to decrypt all payment tokens.
- **Notification service** receives only verified requests and accesses only necessary contact info.
- **Payment adapter** runs under a separate identity and privileges, calling only granted payment services/secrets.
- **Reporting worker** never assumes every event is valid; it verifies tenant, source, purpose, and report scope.
- **Key/secret management** is a critical boundary: restrict who may request decryption, use keys, rotate, and administer policies.

A minimal flow crosses boundaries without handing entire records to every service. **Data minimization** (passing only required data) reduces both the attack surface and how much sensitive data resides in secondary zones.

### What to define whenever data crosses a boundary

1. Are **sender** and **receiver** identities authenticated?
2. For what **purpose and action** is the data sent?
3. Are unneeded fields tagging along in the payload?
4. Are tenant and resource bound from a trusted source?
5. Is the receiver authorized to store, process, re-export, or forward the data?
6. When the receiver fails, is the payload dumped verbatim into a dead-letter queue or log?
7. Are data and keys separated across backups, caches, analytics, and test environments?

## 5. Partitioning levels: from logical to infrastructure

Partitioning is a **risk- and cost-driven decision**, not a rigid rule requiring one database per customer. Options can be combined:

| Model | Benefits | Risks / limitations | When to consider |
| --- | --- | --- | --- |
| Shared tables, `tenant_id` key | Simple operations, fits many small tenants | Missing-tenant queries, broad DB accounts, shared backups | When PEPs and data protections are consistent |
| Shared DB, separate schema per tenant | Clearer namespace and operational boundaries | Same DB instance/role or backups can still access multiple schemas | Need stronger logical split on shared infrastructure |
| Dedicated database per tenant | Easier separation of backups, credentials, migrations, and DB grants | Many DBs raise operational cost and complexity | Sensitive tenants, high isolation requirements |
| Separate cloud account / project | Separates IAM, quotas, logs, and multi-layer resources | Shared control plane/operators still hold broad rights; high cost | Organizational boundaries, high risk, customer mandates |
| Separate network zone or cluster | Restricts reachability and fault domain | Does not replace authorization inside services and DBs | Restricting east–west traffic, separating environments |
| Dedicated data/object store and keys | Restricts access to copies, decryption, and permission changes | Misconfigured IAM/KMS grants or broad parent keys still propagate | Sensitive data, backups, file stores, tenant prefixes |
| Purpose-built business service | Prevents spreading full records to all consumers | Adds APIs/contracts and integration complexity | Secrets/payments/PII requiring specialized ownership |

**Physical separation does not guarantee privilege separation.** Two separate databases accessed by one shared app account holding admin rights on both still create one wide failure point. Conversely, a shared-table model with tight data policies and proper workload privileges can meet defined requirements, though it still shares infrastructure and backup risks.

### Choosing based on real requirements

Ask:

- If a tenant A account is compromised, could it read tenant B's data?
- If a service/workload leaks credentials, which tables, objects, or keys are exposed?
- If the DB/query layer has a coding bug, does a DB/IAM layer still bound the tenant?
- If tenant A's data must be erased or moved, can you operate on it without impacting B's data?
- When restoring one tenant from backup, is there risk of restoring B's data by mistake or widening access?
- Are operator, CI/CD, admin, automation, and observability privileges bounded as tightly as application privileges?

Answer with **threat models, business requirements, technical limits, and test evidence**—never pick a split simply because "more microservices sound safer."

## 6. Least privilege inside each data zone

Partition boundaries hold only when principals cannot walk across from their zone into another. Splitting by role/tenant is a start, yet effective privileges also depend on **action, object, purpose, and context**.

| Principal | Illustrative minimal privileges | Must not hold by default |
| --- | --- | --- |
| Customer A | Read/update select own records in tenant A | Reading tenant B records, secrets, internal reports |
| Support staff A | View assigned cases and support-needed fields | Full contact vault access, payment tokens |
| Orders service | Query assigned orders, emit normalized events | Reading private keys, token vault, DB admin privileges |
| Notification service | Access contact vault per authorized job | Reading refund amounts, all order tables, or payment secrets |
| Payment adapter | Use payment reference/token per verified transaction | Exporting all customer data, modifying KMS policies |
| Reporting worker | Read purpose-matched dataset, generate scoped/expiring reports | Unrestricted tenant exports, bypassing retention |
| Backup workload | Read required copies and write to backup vault | Self-approving cross-tenant restores, deleting audit logs |
| Production operator | Incident-scoped JIT privileges with auditing and approval | Unbounded read/modify access across all zones indefinitely |

### Controlling privileges per action

Permission to **read** contact details does not imply permission to **export all** contact details. Data operations can be separated into:

- Reading a single object.
- Listing/searching/aggregating collections of objects.
- Creating/updating/deleting.
- Exporting/downloading or creating share links.
- Decrypting/using keys.
- Backing up/restoring.
- Modifying policies and granting access to others.

Administrative actions such as **grant access**, **change encryption policy**, or **restore snapshot** carry far greater blast radius than reading one record; they need dedicated boundaries and approval workflows.

## 7. Designing tenant boundaries at the API and database

In multi-tenant applications, a common mistake is **trusting a client-supplied `tenant_id`**, or checking the tenant in middleware while letting the repository run unscoped queries.

### Anti-pattern: querying by global ID without tenant

~~~python
# WRONG: any authenticated user can guess order IDs in another tenant.
def get_order(request, order_id):
    if request.user.is_authenticated:
        return db.query("SELECT * FROM orders WHERE id = ?", [order_id])
    return unauthorized()
~~~

### Approach: deriving scope from a trusted identity

~~~python
# Pseudocode: illustrates binding principal, tenant, and action.
def get_order(request, order_id):
    actor = authenticate_request(request)
    if actor is None:
        return unauthorized()

    # Never derive trusted tenant from client query strings or bodies.
    allowed_tenants = authorization.allowed_tenants_for(
        actor, action="orders.read"
    )
    if not allowed_tenants:
        return forbidden()

    order = repository.find_order_in_allowed_scope(
        order_id=order_id,
        allowed_tenants=allowed_tenants,
    )
    if order is None:
        return not_found_without_revealing_other_tenants()

    if not authorization.can(
        subject=actor,
        action="orders.read",
        resource=order,
        context={"tenant_id": order.tenant_id},
    ):
        return forbidden()

    return render_only_permitted_fields(order, actor)
~~~

In production code, handle errors and timeouts when resolving scope or policies; **missing a valid decision must deny**, never widening to all tenants. Apply the same checks to list, search, update, export, GraphQL, batch, and worker APIs—not just detail read endpoints.

### Row-level security (RLS) as a defense layer

A DBMS can support RLS to check tenant scope directly at the database. **Conceptual** example using PostgreSQL-like syntax:

~~~sql
-- Prerequisites: tenant_id column is UUID,
-- app binds tenant to transaction via a trusted mechanism,
-- runtime account is neither superuser nor BYPASSRLS.
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_isolation ON orders
  USING (
    tenant_id =
      NULLIF(current_setting('app.tenant_id', true), '')::uuid
  )
  WITH CHECK (
    tenant_id =
      NULLIF(current_setting('app.tenant_id', true), '')::uuid
  );
~~~

**Important caveats:** a custom session variable can be changed by any client able to execute SQL under that database role. Application-set RLS does not protect against SQL injection or a compromised workload able to set arbitrary contexts. You must control session/connection sources, block arbitrary SQL execution, use dedicated roles, secure call paths, and prevent session-context bleed in connection pools. Higher-assurance partitioning may require stronger DB identity/role authentication or separate DBs/accounts.

Never use a table-owning role or a **`BYPASSRLS`** role as the runtime identity and conclude RLS is enforced. Verify with the real runtime account, including maintenance, migration, export, and view/function paths.

## 8. Encryption and key management must also be partitioned

Encryption protects **data confidentiality** under specific conditions, yet does not replace authorization. If one service can call decrypt across all data using a single key or KMS grant, splitting tables or encrypting rows separately may not stop cross-tenant exposure when that service is compromised.

### Distinguishing three layers

| Layer | Primary protection | Risks to analyze |
| --- | --- | --- |
| Encryption in transit (TLS/mTLS) | Data on the wire; channel auth when properly configured | An authorized peer lacking **data permission** can still read |
| Encryption at rest (disk/storage encryption) | Data on physical media or storage devices | Application accounts holding object-read rights are auto-decrypted by platform |
| App/field-level encryption, zone-scoped keys | Restricts raw-store readers who lack decrypt rights | Overly broad key grants; plaintext exposed in logs/caches/workers |

A common pattern is **envelope encryption**: data is encrypted with a data encryption key (DEK), and the DEK is wrapped by a key encryption key (KEK) controlled by a key management system. Keys or policies can be separated by tenant, data class, purpose, or environment.

~~~text
Tenant A / Contact Data          Tenant B / Contact Data
  plaintext A                       plaintext B
      |                                  |
  encrypt with DEK_A                encrypt with DEK_B
      |                                  |
  ciphertext A                      ciphertext B
      |                                  |
  DEK_A wrapped by KEK_A            DEK_B wrapped by KEK_B
      |                                  |
  KMS policy A                      KMS policy B
      \_________ separate usage access controls _________/
~~~

This diagram illustrates **partitioning decryption authority**; it does not require a physical KMS key per record. Choose key granularity based on risk, cost, key-system limits, revocation needs, backups, and latency.

### Mandatory questions for key architecture

1. Which principals/workloads may **encrypt**, **decrypt**, **rotate**, **revoke**, **grant**, or **delete keys**?
2. Can service A use tenant B's key simply by sitting in the same cloud account?
3. Who can edit KMS policies, grant decrypt roles, or impersonate workloads?
4. Have production keys ever been copied into staging, logs, or support tools?
5. If a key is exposed, how narrowly can affected data be bounded and rotated?
6. Is there a way to recover valid data if a key breaks/becomes unavailable **without widening privileges**?
7. When KMS fails or a key is missing, does the app **halt sensitive processing** or fall back to plaintext storage?

**Fail secure:** when keys or decryption conditions cannot be verified, never store sensitive data in plaintext, fall back to a zone-wide default key, or switch to a broader query.

**Deleting a key is not always equivalent to deleting data under legal or business obligations.** Plaintext copies, cached DEKs, or snapshots under older keys may persist. Address deletion and retention across the entire lifecycle, not just in the key store.

## 9. Data partitioning extends beyond the primary database

Many incidents occur in **copies or derived data** rather than source tables. A properly tenant-scoped production query can be undermined when an export job writes files to a shared bucket or an analytics pipeline strips tenant attributes.

| Copy / processing path | Easily missed risk | Controls to consider |
| --- | --- | --- |
| **API responses** | Returning unneeded PII fields; verbose errors exposing cross-tenant IDs | Field-level authorization, response projection, error sanitization |
| **Cache** | Cache key uses only `order_id` without tenant/actor/scope | Policy-scoped keys, TTL, invalidation, block wrong-response reuse |
| **Search index** | Filtered only in UI; index queries yield cross-tenant results | Server-side tenant filter, authorization on results/counts/facets |
| **Queue/topic** | A's event processed by B's consumer | Tenant/provenance in messages, producer identity, consumer scope, ACLs |
| **Dead-letter queue** | Raw payloads containing PII/secrets stored long-term | Redaction, encryption, narrow ACLs, TTL, re-verification on replay |
| **Logs/tracing** | Auth headers, addresses, payment bodies land in central logs | Avoid logging secrets, mask PII, dedicated log-read rights, retention |
| **Analytics/data warehouse** | Joins or exports drop tenant labels; analysts see all data | Dataset partitioning, query policies, proper de-identification, auditing |
| **Backups/snapshots** | Restoring A into B's environment or using zone-wide credentials | Backup policies, keys, source manifests, restore scope, approvals |
| **Exports/object storage** | Broad or long-lived URLs/capabilities | Private buckets, download scope/expiry, data authorization, lifecycle |
| **Development/staging** | Copying real production data to weaker environments | Compliant synthetic/anonymized data, restrict copies |
| **Workstations/admin tools** | Downloading raw data locally and sharing | Export privileges, device policies, auditing, retention limits, access control |

### Example: cross-tenant cache bug

~~~python
# WRONG: order IDs are globally unique, yet responses may hold
# different sensitive fields depending on user and policy.
cache_key = f"order:{order_id}"

# Design keys around exact decision context.
# Conceptual example, not guaranteed sufficient for every policy:
cache_key = (
    f"tenant:{trusted_tenant_id}:order:{order_id}:"
    f"view:{authorized_projection_id}:policy:{policy_version}"
)
~~~

Even with `tenant_id` in the cache key, policies tied to active assignments, consent, or current roles can invalidate old responses. Define **when caching is allowed**, invalidation/revocation mechanisms, and access controls on cached data. For sensitive data, prefer caching neutral data and **filtering fields at response time** instead of caching full user-scoped responses.

### Events must carry scope without trusting self-declared metadata

An event from Orders service might look like:

~~~json
{
  "event_id": "evt-83",
  "event_type": "order.completed",
  "tenant_id": "tenant-a",
  "order_id": "order-101",
  "schema_version": 2,
  "occurred_at": "2026-12-03T09:00:00Z"
}
~~~

This is illustrative data only. Receiving workers must verify **producer provenance, integrity, schema, validity of tenant/order, business state, and replay resistance**. A `tenant_id` field inside a message does not prove the emitter was authorized for that tenant.

Send only **reference IDs or minimal fields** when consumers can retrieve needed data through controlled APIs. Never dump entire customer profiles into every event "for easier debugging"; that multiplies zones holding sensitive data.

## 10. Backups, restores, exports, and deletion must preserve zone boundaries

An organization might partition tenants at the API yet dump the entire database during backups into a bucket readable by every operator. Partitioning on the recovery path is then lost.

### Scenarios to protect

Suppose only tenant A requests restoring deleted orders. The restore task must:

- Identify the **exact snapshot**, tenant, source, and point in time.
- Hold appropriate **restore privileges** and approvals scaled to sensitivity.
- Avoid accidentally overwriting or importing tenant B's data into zone A.
- Avoid exposing backup buckets or decryption keys to unrelated workloads.
- Preserve or reapply tenant policies, access rights, and classifications post-restore.
- Reconcile records and audit the restore event.

**Separated backup storage** does not stop restoring into the wrong destination, and **encrypted backups** do not stop a restore account from decrypting everything unchecked.

### Data lifecycle

~~~mermaid
flowchart LR
    A[Purposeful collection] --> B[Classify & attach tenant / owner]
    B --> C[Application processes in scope]
    C --> D[(Primary zone storage)]
    D --> E[Cache / Index / Analytics]
    D --> F[Backups & copies]
    E --> G[Retention / deletion]
    F --> G
    D --> G
    G --> H[Verify permissions & remaining copies]
~~~

**Data deletion** must account for all copies: DB, indexes, object storage, caches, analytics, backups, and logs (within applicable requirements). For immutable backups or mandatory retention rules, plan natural expiration and mechanisms preventing deleted records from re-entering active systems. Never promise instant global deletion when the architecture cannot perform it.

### Exports as a distinct action

Permission to read one record does not grant permission to export an entire dataset. Partitioning designs should distinguish:

1. Viewing one record in the UI.
2. Searching/listing multiple records.
3. Downloading files or generating share links.
4. Pushing data to partners/analytics.
5. Bulk restores/snapshots.

Each action may require different approvals, monitoring, limits, destinations, and scopes. **A valid download URL** can be forwarded if it acts as a bearer capability; evaluate expiry/revocation policies and actual object storage access controls.

## 11. Partitioning when multiple systems participate in one business flow

In practice, one request spans multiple zones. Consider a refund:

1. Customer service confirms a valid request and locates an order in tenant A.
2. Orders service checks order state and refund eligibility.
3. Payment adapter receives only **payment reference + amount** to process, not full customer history.
4. Payment adapter uses its dedicated credentials/token vault to issue the command to the provider.
5. Orders service receives the outcome and updates state with idempotency protection.
6. Logging keeps only reconciliation metadata, omitting raw credentials or sensitive payloads.

**Key point:** the path from Orders to Payment is a boundary. A valid request at Orders does not entitle Payment adapter to read arbitrary tenants' data. Payment adapter should be able to **verify command source, scope, and transaction validity**.

### Cross-zone access contract

| Contract part | Example | Risk if missing |
| --- | --- | --- |
| Producer/source identity | Orders service authenticated by workload identity | Any workload can trigger refunds |
| Resource binding | Payment reference bound to verified order/tenant | A's command affects B's transaction |
| Action and scope | Refund specific transaction only, no export token | Multi-privilege credential abused |
| Data minimization | Reference ID, amount, idempotency ID only | Payloads leak PII and secrets |
| Integrity and replay control | Unique transaction ID, valid schema/source | Forged or replayed messages cause duplicate refunds |
| Failure behavior | No Permit/integrity means no command issued | Failures turn into unchecked execution paths |
| Audit | Correlation ID without secret tokens | Cannot trace cross-zone impact |

**Partitioning does not ban all cross-zone interaction.** It requires **defining, bounding, and verifying every allowed flow** while removing unnecessary ones.

### Consistency and time of decision

If data or permissions change between check and execution (**TOCTOU**), transaction/version checks and re-verification at the executor may be necessary. A job queued yesterday should not automatically export data after permissions were revoked. Systems must document when authorization evidence remains usable and how expired authority is blocked.

## 12. Environment, regional, and admin-tool boundaries

Tenant partitioning is insufficient if production and development share credentials or real data is freely copied to laptops:

- **Production vs staging/development:** separate accounts, keys, network routes, secret stores, and data. When using synthetic data, ensure no unauthorized real data slips in.
- **Analytics/BI:** grant access by dataset, purpose, and consumer; if using aggregated or de-identified data, evaluate re-identification risk rather than assuming it is public.
- **Data residency:** capture storage/processing requirements from contracts and regulations; include backups and auxiliary services in the zone map.
- **Vendors/partners:** share only necessary fields and capabilities; contracts, API identities, and retention must align with purpose.
- **Operators/administrators:** use temporary elevation where appropriate, MFA/step-up, separation of duties, and auditing; never concentrate unbounded control over policies, data, keys, and audit in a single account.

### Administrators can break zones if designs ignore the control plane

Suppose an operator can:

1. Edit IAM to grant themselves read access to all data.
2. Change KMS policies to decrypt every tenant.
3. Take a snapshot and restore it outside the authorized environment.
4. Edit logs or erase action trails.

Even with separated databases, this operator can cross every boundary. Separate privileges for **granting access**, **approving**, **executing**, **key administration**, and **reading/editing audit** where risk demands. Break-glass must follow a separate controlled, time-limited, alerted, and post-audited workflow—never a blanket bypass flag.

## 13. Choosing partitioning granularity by blast radius and operational cost

Do not aim for "as many zones as possible." Over-fragmented architectures sharing one super-credential or lacking clear owners can be more complex without improving isolation. Too coarse an architecture lets one app bug affect every tenant.

### Factors to compare

| Factor | Evaluation question | Desired evidence |
| --- | --- | --- |
| Privilege scope | At most what data can a compromised identity read/write? | Effective IAM/DB permissions by workload and tenant |
| Decryption scope | Which zones can one leaked key/grant decrypt? | KMS key policies, key grants, cross-zone decrypt tests |
| Network paths | Can workload A connect to B's DB, secret store, or service? | Network policies, security groups, allowed-connectivity tests |
| App bug blast radius | Can a query missing a tenant filter return B's data? | Negative tests at service/DB, data authorization |
| Operational blast radius | How many tenants can one bad migration/restore affect? | Runbooks, execution permissions, restore tests, versioning |
| Data copies | How many places retain plaintext or re-identifiable data? | Data-flow inventory, logs, exports, backups, analytics |
| Operational capacity | Who handles per-zone key rotation, backups, quotas, migrations? | Owners, processes, monitoring capability, cost |
| Performance | How much latency or query/sync cost does partitioning add? | Measure on realistic scoped workloads, do not guess |
| Environment & compliance | Are there data/environment/region separation mandates? | Classification, contracts, verification of applicable constraints |

### Two sample options

**Option A – shared database, shared tables:** `tenant_id` on all sensitive tables, DB row policies combined with service PEPs, least-privilege workload identities, tenant-scoped queries, bounded backups/logs. Operational cost may be lower, yet requires rigorous review of DB grants, data pipelines, and shared infrastructure failure risk.

**Option B – dedicated database per sensitive tenant cohort:** separate database credentials, backup policies, and keys; service routing to the right zone; privilege-separated admin accounts. Data isolation across accounts/DBs can be stronger for certain threats, at the expense of higher operational overhead for migrations, monitoring, quotas, routing, recovery, and cross-DB permissions.

You cannot pick the "right" option by name alone. Measure against the **assumed attacker**, **data invariants**, **manageability**, and **test evidence**.

### Verifiable metrics

Do not rely solely on "number of databases" as a security metric. Track internal metrics such as:

~~~text
Compartments_with_verified_access_policy =
  count of zones with verified actor/action/resource/scope enforcement

Unowned_sensitive_data_copies =
  count of sensitive data copies lacking an owner or retention rule

Cross_tenant_access_test_pass_rate =
  properly blocked cross-tenant test cases /
  total cross-tenant test cases executed

Maximum_effective_privilege_scope_for_workload =
  maximum set of resources/actions a workload's credentials
  can exercise in the current live state
~~~

**Limitations of these metrics:** passing tests do not prove uninventoried paths do not exist; maximum privilege scope must be derived from effective permissions, inherited policies, and impersonation paths. You can compare **before vs after** architectural changes, always stating definitions, environments, and measurement scope.

## 14. When partitioning policies or infrastructure fail: fail secure

Security partitioning can be defeated not only by business code, but also by error states:

| Failure | Wrong behavior | Required secure behavior |
| --- | --- | --- |
| Cannot determine request tenant | Defaults to shared/global tenant | Do not perform tenant-dependent actions; return appropriate error |
| DB/IAM policy fails to load | Skips tenant predicate | Do not open read/write access to sensitive data |
| Authorization service unreachable | Uses client-declared role or permits | Deny protected action, record metrics, coordinate recovery |
| KMS fails to return zone key | Uses default key or stores plaintext | Do not decrypt/encrypt across zones; never downgrade protection |
| Data not found in tenant A | Searches across all tenants "to improve hits" | Query only authorized scope |
| Cache entry lacks tenant/policy fields | Serves existing response from another user | Reject cache entry whose authorization cannot be verified |
| Event lacks provenance/tenant | Consumer grabs tenant from global state | Do not process sensitive event; alert and quarantine event |
| Restore fails mid-way | Opens temporary DB-wide permissions | Maintain unavailable/reconciling state; recover under control |
| Backup or log zone unreachable | Dumps sensitive data to a public bucket | Never publish to a less secure store; alert |
| Data migration incomplete | Reads both zones unchecked | Track migration version/state; verify scope on both sides |

**Fail secure does not mean every error returns HTTP 403.** Permission failures may return 403, authentication failures 401, and missing security dependencies 503. The invariant is **zero unauthorized access or side effects**, regardless of status code.

### Migrating between data zones

Partitioning evolves over time: large tenants move to dedicated databases, or contact data moves into a vault. A migration can temporarily create **two concurrent copies** and dual read/write paths. Before moving:

1. Record source, destination, owner, keys, tenant scope, purpose, and migration window.
2. Define authentication/authorization mechanisms in both old and new zones.
3. Protect data in transit, reconcile integrity, record counts, classifications, and sensitive fields.
4. Control concurrent updates, source of truth, routing cutover order, and migration job permissions.
5. Verify the target zone holds no broader privileges than intended, including backups/logs/indexes.
6. Revoke obsolete credentials and paths after cutover; dispose of residual data per retention.
7. On rollback, never use compromised snapshots/roles/keys or move data to policy-violating zones.

A **dual-read/dual-write** migration path temporarily widens the attack surface. Give it an expiration, auditing, and removal plan—never keep it indefinitely "just in case."

## 15. Testing partitioning: checking access and impact

Tests must create data across **at least two distinct zones or tenants**, execute under real identities with differing rights, and cover both normal flows and missing attributes/policies. The table below is a reference framework:

| Code | Scenario | Expected evidence |
| --- | --- | --- |
| P01 | Customer A views own order | Exact permitted data, zero out-of-scope fields |
| P02 | Customer A swaps order ID to tenant B's order | Returns neither B's data nor unnecessary inference info |
| P03 | Support agent A reads record outside assignment | Out-of-scope record not returned |
| P04 | Client sends `tenant_id=B` while session belongs to A | Server never trusts client-asserted tenant to widen access |
| P05 | List/search/count APIs across multiple tenants | Results and totals strictly within scope |
| P06 | Batch contains one valid-tenant item and one B item | Zero effect on B's item; atomic/partial contract honored |
| P07 | Runtime DB account queries tenant B out of scope | Blocked by appropriate DB/policy layer |
| P08 | DB owner/admin or `BYPASSRLS` role accidentally used for runtime | Review catches cross-boundary privilege; fails acceptance |
| P09 | Connection pool reuses session from tenant A request for B | Tenant context does not leak, linger, or widen privileges |
| P10 | Notification workload requests payment secret | KMS/secret manager denies |
| P11 | Payment adapter attempts to decrypt Contact zone data | Lacks rights to use out-of-scope keys |
| P12 | Key missing, wrong, or KMS times out | Never returns plaintext or switches to a global key |
| P13 | Cache holds A's response while requester is B | Never serves A's cached response to B |
| P14 | Search index queried without tenant filter | Query blocked/constrained by policy; returns no B data |
| P15 | Fake producer emits event claiming tenant B | Worker verifies provenance/schema and makes no cross-zone change |
| P16 | Queue replays event after permissions or state changed | Honors validity rules and prevents unintended duplicate processing |
| P17 | DLQ captures payload containing PII/secrets | Content not leaked via DLQ/log read permissions; proper retention |
| P18 | Error logs from sensitive transaction | Contains no raw tokens, secrets, or unneeded PII payloads |
| P19 | User A downloads tenant B's report URL | Object storage/proxy/capability blocks |
| P20 | Presigned URL expired or revoked per chosen mechanism | Cannot be used beyond approved limits |
| P21 | Analytics workload queries unauthorized sensitive dataset | Cannot read out-of-purpose fields/datasets |
| P22 | Copying production data to staging | No unauthorized real data or production secrets carried over |
| P23 | Backup operator attempts restoring snapshot A into B | Tenant, permission, and approval checks block misdirected import |
| P24 | Non-compliant storage region/zone selected | Refuses writing data to unapproved locations |
| P25 | Admin privilege elevates itself further | Authority/SoD/audit controls enforce limits or block |
| P26 | Simulated leak of tenant A database key/credential | Effective privilege scope does not spread to B per target model |
| P27 | AuthZ service / DB policy times out | Zero unauthorized reads or mutations |
| P28 | Export job finishes after requester's rights were revoked | Behavior matches authorization model and defined revocation window |
| P29 | Data A mid-migration; both old/new zones active | No duplicate/out-of-scope reads; verified cutover |
| P30 | Tenant A deletion/retention triggered | Copies follow disposal rules and never resurface improperly |

### Test results must show observable effects

- For **Read/List/Search**: check payload contents, fields, totals, facets, and metadata—not just HTTP 200/403.
- For **Update/Delete/Refund**: check DB state, partner requests, and queues; zero side effects before authorization.
- For **Export/Download**: check created files, bucket permissions, URLs, and recipient/time bounds.
- For **Keys/Secrets**: check decrypt/key-usage privileges per workload and tenant without recording real key material in reports.
- For **Backup/Restore/Migration**: check snapshot identity, tenant metadata, reconciliation counts, and credential scope.
- For **Logs/Analytics**: inspect what actually landed in secondary systems and who can read them.

**Test within authorized bounds**, using synthetic resources with controlled values and states. Never use real customer data or live production keys as test fixtures without proper processes and authorization.

## 16. Practical lab: partitioning customer and payment data

### Context

An order-management SaaS serves three tenants: A, B, and C. Currently:

- One database holds `orders`, `customer_contacts`, and `payment_references` tables with a `tenant_id` column.
- Orders API and Reporting API share **the same DB account**, granted read access across all tables.
- Notification worker needs customer emails yet currently receives **the entire order object** via queue.
- Payment adapter needs `payment_reference` to process refunds yet also holds read access to `customer_contacts`.
- One object store holds reports; object names include `tenant_id`, yet the bucket policy allows any workload to read.
- Cache keys contain only `order_id`, without scope/policy.
- Production snapshots are copied into staging for analysts using the same encryption key.
- Operators can grant themselves DB rights and modify KMS grants without review.

During testing, an employee of tenant A swapped an order ID in the API and read tenant B's contact details. The engineering team proposed "moving each tenant to its own schema" and claimed the risk was completely solved.

### Learner tasks

1. **Classify assets:** list orders, contacts, payment references, secrets/keys, reports, analytics, snapshots, and logs; specify owners, purposes, and sensitivity.
2. **Map boundaries:** tenant/client → API → DB; Orders → Notification; Orders → Payment; Reporting → object storage; Production → Staging; Operator → IAM/KMS.
3. **Write at least six invariants:** e.g., A cannot read B, payment workload cannot decrypt contact vault, production data never flows directly to staging, backups never open cross-zone access.
4. **Analyze effective privileges:** which boundaries do the shared DB account and broad bucket policy break? Is moving to separate schemas enough?
5. **Select models:** compare shared tables + row policies, separate schemas/databases, dedicated vault services, and per-zone keys/credentials by risk.
6. **Design data contracts:** which fields does Notification receive? Which does Payment receive? Should events carry reference IDs or full payloads?
7. **Design copy controls:** cache, search index, exports, DLQ, logs, backups, staging, and download links.
8. **Design failure cases:** empty `tenant_id`, policy failure, KMS unavailable, job retries, connection pool retaining old context.
9. **Propose admin permission changes:** separate granting/approving/using keys and restores; define auditing/break-glass conditions.
10. **Build at least ten test cases**, covering cross-tenant, DB privileges, cache, workers, keys, storage, restores, and fault injection.
11. **Evaluate before/after:** identify the maximum data scope a compromised identity/workload can read or affect; note verification limits.
12. **Write an ADR:** choose partitioning granularity, rationale, costs, residual risks, and deployment criteria.

### Preliminary proposal table

| Zone/flow | Vulnerability to address | Control direction | Evidence |
| --- | --- | --- | --- |
| Orders API → DB | Wrong-tenant query, overly broad DB role | Resource AuthZ, scoped queries, proper DB policy/role | A cannot read/modify B; runtime role restricted |
| Orders → Notification | Payload carries excessive data | Minimal event/reference, separate contact permissions | Worker cannot read payment references |
| Orders → Payment | Payment adapter has contacts access | Dedicated service identity, separate vault scope/keys | Cannot read/decrypt contact data |
| Reporting → Object storage | Broad shared bucket ACL | Private objects, scope/expiry/purpose controls | Workload A cannot download B's reports |
| Cache/Search | Unbound tenant/validity | Scoped keys, policies, invalidation | Cross-zone data never returned via cache/index |
| Production → Staging | Real data copies and production keys | Compliant synthetic/de-identified data, different keys | Staging cannot use production keys/secrets |
| Backup/Operator | Global restore/grant rights | Backup vault, approvals, IAM/KMS separation | Restoring B never imports A; audited |

**Passing criterion:** learners demonstrate **partitioning boundaries across both data paths and admin paths**, not merely renaming schemas. Legitimate business tasks still succeed, while a wrong-tenant or wrong-purpose principal/workload cannot read, decrypt, export, or trigger unauthorized side effects.

## 17. Architecture Decision Record (ADR) template

~~~text
ADR-SEC-COMPARTMENT-01 — Partitioning sensitive data by tenant/purpose

Context:
  Multi-tenant SaaS currently shares a DB role and transmits overly broad data.
Assets:
  Orders, contacts, payment references, reports, secrets, and backups.
Threats:
  Cross-tenant access, compromised workloads, key exposure,
  data copied into caches/queues/staging, and overly broad admin privileges.
Boundaries:
  Client->API; API->DB; Orders->Notification/Payment;
  Reporting->Storage; Production->Staging; Operator->IAM/KMS.
Invariants:
  No reads/writes/exports outside tenant or purpose;
  no decrypts outside key grants; never open access when policy/key is missing;
  backups/restores never break boundaries.
Options:
  A. Shared tables with app and DB scope controls.
  B. Separate schemas/databases for sensitive tenants.
  C. Risk-based blend of A/B, isolating highly sensitive data services
     with zone-scoped IAM, credentials, and keys.
Decision:
  Select C with tenant/sensitivity tiers reviewed explicitly.
  PEPs at APIs and workers; per-workload DB grants/policies.
  Contact and payment data processed only in necessary services.
  Separate policies for key grants, backups, exports, caches, logs, and analytics.
  Production never shares secrets/keys arbitrarily with staging.
Trade-offs:
  Additional KMS, IAM, backup, migration, and monitoring operations;
  potential increases in latency, connection count, cost, and complexity.
Residual risks:
  Admin/control plane still holds privileges; shared policy bugs;
  plaintext in legacy copies; already-downloaded data cannot auto-revoke;
  dual-read migration windows.
Evidence:
  Data flow map, IAM/DB/key permissions, tests P01-P30,
  retention docs, and cross-zone restore/read test results.
Owners:
  Data owner, application team, IAM/Security, and platform operations.
Release criteria:
  Zero cross-tenant access/side-effect paths within test scope;
  auxiliary/backup/key partitions match policies;
  any exceptions have owners, deadlines, and remediation plans.
~~~

ADRs must replace illustrative assumptions and tests with **evidence from the real system**. Splitting zones into separate infrastructure can raise isolation for certain threat models, yet also raises misconfiguration risks if operational discipline is lacking.

## 18. Checklist and self-assessment questions

### Pre-deployment checklist

- [ ] Inventory of sensitive data by purpose, tenant, environment, owner, and retention exists.
- [ ] Diagram covers all processing zones, stores, copies, and ingress/egress paths—including backups, logs, queues, search, analytics, and exports.
- [ ] Each zone has an explicit read/write/export/decrypt/admin permission contract, not just a schema or namespace name.
- [ ] Principals/workloads hold least privilege and effective permissions are verified at runtime.
- [ ] Detail, list, search, batch APIs and background jobs all verify tenant/resource using trusted data.
- [ ] Client-sent `tenant_id` or roles are never used to widen permissions.
- [ ] DB accounts, RLS/roles, connection pooling, and admin data paths are verified; no runtime `BYPASSRLS` role.
- [ ] KMS grants and key policies are bound to the right workloads/zones; key errors never produce plaintext or global fallback keys.
- [ ] Cross-zone event/API payloads are minimized; provenance, schema, and scope are verified.
- [ ] Caches and search cannot return another tenant/actor's results due to unscoped keys or filters.
- [ ] Object storage and download URLs enforce proper permissions, scope, lifetime/revocation; buckets are not unintentionally public.
- [ ] Logs, traces, DLQs, and analytics do not become uncontrolled stores of secrets or PII.
- [ ] Backups/restores, retention, data deletion, and copies have dedicated owners, keys, and acceptance processes.
- [ ] Production/staging and storage regions do not share credentials/keys or real data against policy.
- [ ] IAM/KMS/DB/policy administration enforces separation of duties and risk-appropriate auditing.
- [ ] Dependency failures or missing tenant/policy/key never allow unauthorized sensitive data access.
- [ ] Tests cover valid access, cross-tenant, wrong-purpose, key/DB/backup, failures, queues, caches, and concurrency.
- [ ] ADR records chosen partitioning level, trade-offs, blast radius, verification limits, residual risks, and owners.

### Self-assessment questions

1. Which types of impact does compartmentalization aim to bound if a service or account is compromised?
2. Why might separating databases per tenant while sharing one full-privilege DB account fail to provide effective isolation?
3. How does partitioning by tenant differ from partitioning by processing purpose and sensitivity?
4. Why does encryption at rest not replace per-workload decrypt/key-usage authorization?
5. If a runtime role holds `BYPASSRLS`, what does enabling RLS on a table still protect and what must be checked?
6. Why can a client-sent `tenant_id` never serve on its own as the source of truth for authorization?
7. Which data copies outside the primary database must be audited so zones are not broken?
8. Why can a cache key containing `tenant_id` still be insufficient when policies depend on assignments or recently revoked rights?
9. What is wrong with a notification worker receiving the full payment object just to read an email? Which data contract should replace it?
10. How do you evaluate per-tenant keys versus a shared key with strict usage grants?
11. When restoring A's snapshot, what measures prevent accidentally importing B's data or widening key access?
12. If the authorization service or KMS is unavailable, where must fail-secure behavior be enforced?
13. Which new attack paths does a dual-read/write migration open, and how should they be bounded?
14. Why is "having 10 databases instead of 1" insufficient to prove blast radius was reduced?

**Remember:** partitioning sensitive data is about **separating real blast radius**, not merely splitting folders, tables, or service names. Effective boundaries tie together **identities, permissions, keys, data flows, copies, operations, and testing**. Identify who can do what if one domain is breached, allow only necessary data flows, and maintain **secure defaults, least privilege, defense in depth, and fail-secure error handling** across the entire data lifecycle.
