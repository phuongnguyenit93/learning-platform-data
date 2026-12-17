# Splitting Trust Boundaries in Legacy Systems

## 1. Problem Statement and Learning Objectives

A long-lived system often accumulates assumptions such as "calls from the internal network are trustworthy," "all modules share one session," "giving the service account read access to the entire database is fine because the app filters tenants itself," or "internal queues never receive messages from outsiders." Those assumptions may have fit a narrow initial scope, yet become dangerous when the system exposes partner APIs, adds mobile clients, moves to the cloud, or splits into microservices.

A **trust boundary** is where data, identity, privileges, or commands pass from a domain with one level of control to a component executing an action. **Splitting trust boundaries in legacy systems** is not merely breaking a monolith into multiple services: it is the process of **identifying, making explicit, and enforcing boundaries** that previously existed only implicitly, while preserving business operations and rolling out safely.

This lesson belongs to the **Legacy refactoring** chapter in the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module. The module's objective is applying least privilege, secure defaults, defense in depth, and fail-secure error handling; identifying trust boundaries, reducing attack surface, and evaluating architectural decisions before implementation.

After studying this lesson, you will be able to:

- Map **data flows, effective privileges, and entry points** of a legacy system before changing its architecture.
- Detect implicit trust assumptions such as shared databases, global admin roles, shared sessions, trusted headers, over-privileged cron jobs, and code-executing plugins.
- Define **security invariants** that must hold while multiple versions operate simultaneously.
- Choose incremental separation paths using facades, adapters, anti-corruption layers, the strangler pattern, and properly placed policy enforcement.
- Prevent **confused deputy, BOLA/IDOR, cross-tenant data access, downgrade, credential leakage, and authorization bypass**.
- Design migration/rollback plans, negative tests, fault injection, observability, and handover evidence.

**Opening scenario:** A monolith managing orders, customers, and payments uses a single shared database account with read/write access across every table. After extracting a Payment Service, the team lets the new service reuse that account to avoid compatibility errors. External APIs call Order Service with `customer_id`; Order Service forwards that value unchanged so Payment Service can look up card details. Result: **a client-supplied parameter crossed the new boundary** and executed under an overly broad service account. This is an example of **confused deputy** and a failure to split trust boundaries.

Core message: **network boundaries, deployment boundaries, and trust boundaries do not automatically coincide**. Adding another service, endpoint, or firewall does not prove the system enforces correct authorization.

## 2. Understanding Trust Boundaries in Legacy Architectures

### 2.1. A Trust Domain Is Not Just the Network

A *trust domain* comprises components sharing authentication, authorization, governance, policy, operational, or data guarantees. Boundaries require inspection whenever:

- Requests enter internal APIs from the Internet or partners.
- Data flows from browser/mobile clients to application servers.
- Module A asks Module B to change a resource's state.
- Workers pull messages from a broker and execute privileged actions.
- Applications use service accounts to read databases or secret stores.
- External plugins, scripts, or libraries are installed, loaded, and executed.
- Records leave the domain for search indexes, caches, warehouses, logging, or vendors.
- Support staff and batch migrations invoke high-privilege functions.

**Boundaries can be needed even within the same process.** For example, an image-processing library receiving user-uploaded files handles untrusted input; or reporting and payment modules running inside one monolith should not share card-data access privileges.

### 2.2. Commonly Confused Concepts

| Concept | What It Solves | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| Splitting repositories/modules | Code organization, team ownership | Absence of direct access paths bypassing policy |
| Splitting deployments/services | Process isolation, independent scaling | Resource-level authentication/authorization |
| Adding firewalls/service mesh | Connection limits, workload authentication | Whether a user is authorized to view a specific invoice |
| TLS encryption | Confidentiality and integrity in transit, when peer verification is right | Whether the payload has a valid intent or the actor is authorized |
| SSO/JWT | Proving identity or claims per configuration | Tenant isolation and field-level authorization |
| RBAC | Mapping roles to permissions | That roles are not overly broad or lacking indirect escalation paths |
| Separate database schemas | Reducing logical coupling | That accounts cannot cross-read or access via replicas |
| API Gateway | Ingress checks, rate limiting, authn | That admin endpoints, workers, or DBs cannot bypass |

Thus, when splitting a monolith into services, the key question is not "how many services exist?" but **"where is every sensitive action verified, based on what evidence, and what privileges are actually granted to the receiver?"**

## 3. Why Do Legacy Systems Have Blurred Boundaries?

### 3.1. Architectural Origins

Many systems originally served one staff group inside a closed network. Over time, components evolved into access paths with differing trust levels:

1. Sessions were shared across modules, then a simple API token was exposed for mobile.
2. A cron job read entire tables for reporting; later, APIs called the same un-authorized function.
3. A `tenant_id` field initially existed only for display, later becoming the customer isolation boundary.
4. An `is_admin` mechanism added for support staff was reused across every service.
5. Queues originally handled internal jobs; later, partners were allowed to publish events to a topic.
6. Database connection strings, shared secrets, and tokens were placed in configs readable by many services.

Accumulated changes create **implicit trust**: callers assume callees check permissions, while callees assume callers already checked. Consequently, no layer takes clear responsibility.

### 3.2. Warning Signs

| Sign in Legacy Code | Implicit Assumption | Failure Scenario |
| --- | --- | --- |
| `getOrder(orderId)` takes no principal/tenant | "Caller already checked permissions" | Guessing IDs to read another tenant's orders |
| `X-User-ID` carried in requests | "Internal headers are genuine" | Client injects a high-privilege identity |
| `database_root_connection` used by app | "Our code won't be exploited" | RCE in one module grants full-DB privileges |
| `if auth_service_down: allow` | "Uptime matters more than deny" | Policy outage turns into data disclosure |
| `role == "admin"` checked on request body | "Admin flag from client/SDK is accurate" | Mass assignment or role spoofing |
| `event.isApproved` trusted unconditionally | "Message broker is always trustworthy" | Replay or spoofed event triggers payouts |
| Copying shared library `auth_utils` everywhere | "All policy copies stay identical" | Version drift and endpoints missing checks |
| One API key for all partners | "All partners are equivalent" | Cannot isolate or revoke individual partners |

Not every warning sign proves an existing vulnerability. They are **hypotheses to verify by tracing actual data flows and effective privileges**.

## 4. First Step: Measure and Re-Map the System Before Refactoring

Changing architecture without knowing access flows risks dropping security controls or breaking business functionality. Before splitting services, build an **inventory** of entry points, data flows, trust boundaries, and effective privileges.

### 4.1. Sample Business Flow

Suppose a monolith manages customers, orders, payments, and support:

```mermaid
flowchart LR
    WEB["Browser / mobile"] --> GW["Legacy web server"]
    PART["Partner API"] --> GW
    OPS["Support console"] --> GW
    GW --> ORD["Order module"]
    GW --> PAY["Payment module"]
    GW --> CUS["Customer module"]
    ORD --> DB[("Shared database")]
    PAY --> DB
    CUS --> DB
    GW --> JOB["Legacy scheduler"]
    JOB --> DB
    JOB --> MSG["Shared queue"]
    MSG --> W["Export worker"]
    W --> ST[("Object storage")]
    GW --> IDP["Identity provider"]
    PAY --> EXT["Payment provider"]
```

This diagram does not yet capture full trust boundaries. Add:

- Who can alter `customerId`, `tenantId`, `role`, or `approved`.
- Whether authn/authz runs at ingress, business modules, database, and workers.
- Which principals and credentials cross each arrow.
- Whether workers treat messages as **data needing verification** or **pre-authorized commands**.
- Secondary data paths: backups, search, exports, logs, tracing, BI, batch migrations.
- Behavior when the IdP, database, queue, policy, or provider fails.

### 4.2. Building a Data Flow and Privilege Table

| Source → Target | Data Crossing | Party Controlling Input | Effective Privilege at Target | Boundary to Verify |
| --- | --- | --- | --- | --- |
| Mobile → Web API | JWT, `orderId` | End user | API session | Signature/audience/expiry; order ownership |
| Partner → Web API | `partnerId`, update commands | External partner | Shared API key | Individual partner identity; operation scope |
| Order → Payment | `customerId`, amount | Order module and client-supplied parts | Full-privilege DB account | Approved intent, tenant, amount, service privileges |
| Scheduler → DB | Scheduled SQL | Scheduler/operator | Root DB credential | Schema/column restrictions; specific task |
| Queue → Export worker | `tenantId`, list IDs | Valid producers and replay risk | Multi-prefix storage write | Message auth, scope check, idempotency |
| Support console → Customer | Customer ID, ticket ID | Support staff | Shared admin role | JIT, purpose, ticket, audit |
| Payment → Provider | Token, amount, recipient | Backend service | Provider token | Egress, recipient/amount binding, idempotency |

**Start with effective privileges**, not just diagram labels. A service token may be permitted to assume another role, read another service's secrets, or invoke an overly broad API proxy.

### 4.3. Gathering Information Safely Without Causing Incidents

- Inspect request routes, sanitized service logs, connection configs, and traffic metrics within authorized bounds.
- Read role definitions and grant sources in admin systems; verify actual privileges instead of inferring from role names.
- Interview business owners about rare tasks: refunds, audit exports, incident response, and emergency migrations.
- Identify infrequent jobs, legacy APIs, feature flags, and direct non-gateway calls.
- Use only synthetic or protected data during replay/testing; avoid logging raw tokens, passwords, or PII.

You do not need a perfect complete call graph before starting. Prioritize **flows carrying sensitive data and high-privilege paths**, recording unverified parts as owned gaps.

## 5. Defining New Boundaries Using Security Invariants

Do not pick boundaries solely around database tables or class names. First establish **security invariants** that must never break during migration:

1. **Identity integrity:** sensitive requests always carry a user or workload identity verified by a trustworthy mechanism.
2. **Tenant isolation:** tenant A actors cannot read, write, or export tenant B data without a valid grant.
3. **Resource authorization:** coarse roles do not replace action checks on specific resources.
4. **Least privilege:** extracted services do not carry the monolith's root/database admin rights unnecessarily.
5. **Data confidentiality:** card details, tokens, secrets, and PII do not spill into new services, queues, logs, or vendors.
6. **Integrity and replay protection:** moving synchronous flows to async does not create duplicate writes or reactivate revoked rights.
7. **Fail securely:** failures in policy, tenant metadata, IdP, or new services never become bypasses.
8. **Auditability:** sensitive actions link to actor, action, resource, decision, and appropriate policy version.

A legacy API may need to preserve payload formats for old clients, **but must never preserve a known BOLA flaw for backward compatibility**. If old behavior is inherently insecure, fixing it may be a breaking change requiring partner notice and a transition schedule.

### 5.1. Boundary Contract Template

```yaml
# Illustrative pseudoconfiguration, not tied to a specific policy engine.
boundary_id: orders-to-payments
caller_identity: verified-order-service
business_actor: verified-user-or-authorized-system-intent
allowed_actions:
  - payment.create_for_approved_order
resource_scope:
  tenant: from_trusted_order_record
  order_id: approved_order_id
required_checks:
  - workload_authentication
  - actor_authorization_or_valid_business_intent
  - amount_and_currency_match_approved_order
  - idempotency_key_scoped_to_intent
  - recipient_matches_verified_merchant
deny_when:
  - missing_tenant_or_actor
  - stale_or_revoked_authorization
  - invalid_request_signature_or_identity
  - policy_indeterminate
```

This is an **intent specification for review**. Implementation must verify which values count as trusted, how authorization is revoked, and where amount/recipient are bound. A YAML file only takes effect when enforced by an appropriate mechanism and tested.

## 6. Choosing Rational Boundaries Instead of Arbitrary Splitting

A good boundary has a **data/workflow owner, clear API contract, dedicated identity, and enforcement mechanism**. Not every domain must become a separate service immediately.

### 6.1. Establish Logical Boundaries Before Physical Splits

Inside a monolith, you can:

1. Route all order writes through `OrderApplicationService`.
2. Route payment actions through `PaymentApplicationService`; prevent other modules from calling payment repositories directly.
3. Pass **verified actor and permissions** as explicit context rather than relying on global mutable sessions.
4. Define specific actions and check ownership/tenant at domain boundaries.
5. Enforce interfaces and tests across all callers (APIs, batch, admin, queues).
6. Narrow data access privileges per flow using appropriate credentials/schemas/views where feasible.

Logical boundaries reveal and fix circular or bypassing calls before introducing network latency, distributed failure modes, and credential management overhead.

### 6.2. When Should You Extract a Service?

| Signal | What Extraction Can Offer | What to Verify First |
| --- | --- | --- |
| Distinct data privilege needs | Dedicated runtime identity, smaller blast radius | Is the shared DB account genuinely eliminated? |
| Clear business domain and owner | Specialized policy, lifecycle, and auditing | Is the actor–action–resource contract tight enough? |
| Resource isolation needs | Network, CPU, secret, and egress limits | Do queues/caches/logs still expose broad shared paths? |
| Independent deployment helps | Fast patching, canaries, controlled rollbacks | Do mixed versions preserve security invariants? |
| Just wanting "microservices" | Possibly zero security benefit | Are we needlessly adding attack surface and complexity? |

**A monolith with clear boundaries and separated privileges can be safer than many microservices calling each other with a shared admin token.**

## 7. Strangler Pattern and Anti-Corruption Layer in Refactoring

The **strangler pattern** migrates functionality incrementally from the old system to new components via a routing layer or facade so clients need not change all at once. An **anti-corruption layer (ACL)** translates between old models/contracts and new models, stopping unsafe legacy assumptions or data from leaking into the new domain.

Suggested design:

```mermaid
flowchart LR
    C["Client / partner"] --> E["Ingress: authn + rate limit"]
    E --> F["Facade / version router"]
    F -->|Unmigrated features| L["Legacy monolith"]
    F -->|Migrated features| A["Boundary adapter + validation"]
    A --> P["Domain PEP: actor/action/resource"]
    P --> S["New payment domain"]
    S --> DBN[("Restricted payment DB")]
    L --> DBL[("Legacy shared DB")]
    S --> AUD["Audit / observability"]
    L -.->|Controlled migration| A
```

### 7.1. A Facade Cannot Be the Only Security Boundary

Facades work well for version routing, request size checks, and ingress authentication. However, **new business modules must still enforce resource authorization**, because internal calls, batch jobs, and async tasks exist.

A common mistake:

```text
if request.path.startswith("/v1/"):
    return old_handler_without_tenant_check(request)
else:
    return new_handler_with_tenant_check(request)
```

Though convenient for compatibility, the `/v1` branch can become a lasting bypass path. Both adapters should traverse the same **verifiable authorization logic** for the same resource type.

### 7.2. Anti-Corruption Layers Must Reject Ambiguous Data

In legacy code, `tenant_id` might be optional and `status=1` meant "created." In the new domain, tenant is mandatory and states are explicit. The ACL must:

- Map field names/enums using explicit translation tables.
- Obtain identity and tenant from **trusted sources**, never guessing from the request body.
- Reject unknown values or missing invariant-critical data, or place them into quarantine.
- Never map `unknown` to `approved` or `public`.
- Never deserialize directly into models containing server-owned fields like `owner_id`, `approved`, or `role`.
- Minimize and validate data returned through legacy APIs so new sensitive fields are not leaked.

If a legacy record's owner cannot be determined, use an evidence-based backfill/triage workflow; **never automatically assign records to whichever tenant is querying**.

## 8. Separating Identities, Sessions, and Delegated Authority

When a monolith makes in-process calls, login info may sit in thread-local variables or global sessions. After splitting services, "putting `userId` in a header" easily causes spoofing flaws.

### 8.1. Two Layers of Identity to Distinguish

- **Workload identity:** identity of the calling service; limits "which Payment Service APIs can Order Service invoke."
- **Business actor/intent:** user or system task the command serves; verifies "is this person authorized to pay for this order."

Payment Service must evaluate both layers appropriately. A service account having technical call privileges does not mean it can initiate payments on behalf of arbitrary users and tenants.

### 8.2. Avoid Trusting Unverified Headers

Example dangerous request:

```http
POST /internal/payments HTTP/1.1
Host: payment.internal.example.test
X-User-ID: administrator
X-Tenant-ID: tenant-b
X-Role: admin
Content-Type: application/json

{"order_id":"order-b-7","amount":100000}
```

These values can be caller-spoofed. Allow such fields only if generated by a **trusted gateway/service context** with origin verification and impossible for clients to overwrite. In many architectures, it is safer to use tokens/credentials with appropriate issuer, audience, expiry, and scopes, paired with domain authorization at the callee. Do not invent custom header-signing schemes when maintained, appropriate identity/delegation standards exist.

### 8.3. Confused Deputy During Service Separation

Suppose Export Service can read all invoices for internal tasks. If the monolith sends a list of `invoice_ids` from a tenant A user and Export Service fails to verify each invoice's tenant, the user can abuse the service's privileges to access tenant B's documents.

Reduce risk via:

1. Domain PEP at read/export time checking **actor–action–resource–tenant**.
2. Dedicated workload identity permitted to call only needed services/operations.
3. Business intent created post-authorization with scope, expiry, replay controls, and auditability.
4. Database query/storage prefix constraints by tenant and required fields.
5. Negative tests proving direct endpoints and worker/queue paths both deny cross-tenant access.

### 8.4. Do Not Propagate Legacy Tokens Forever

When moving to asynchronous processing, do not store user access tokens indefinitely in queues. If an approved task must continue after the user goes offline, use a **bounded delegation/business intent model**: actor, action, resource, tenant, expiry, state, revocation rules, and worker identity. Rules governing whether to continue or require re-authorization must be stated explicitly by sensitivity level, not left to timeouts.

## 9. Separating Databases and Data Privileges Step by Step

A **shared database** is a major coupling source and often a blurred trust boundary. Module A can read Module B's tables directly even if the new API enforces authorization. Therefore, splitting code before splitting data privileges can create an **illusion of isolation**.

### 9.1. Data Privilege Reduction Roadmap

1. **Inventory:** list all direct cross-module reads/writes/queries, accounts, stored procedures, batch jobs, reporting, and backups.
2. **Assign data owners:** which module may mutate the entity's source of truth; who may read via contracts.
3. **Route access through interfaces/domain APIs:** block new callers from running arbitrary SQL against another domain's schema.
4. **Separate credentials:** runtime, migration, support, and backup use distinct identities, never the same root DB account.
5. **Constrain schemas/tables/rows/columns:** privileges, views, RLS, or equivalent per database capabilities.
6. **Split physical ownership where appropriate:** new databases/schemas, contracted sync pipelines, consistency guarantees, and recovery mechanisms.
7. **Remove old paths:** once evidence shows zero callers remain, revoke privileges and secrets—do not merely mark deprecated.

### 9.2. Example of Fixing Unscoped Tenant Queries

Unsafe pattern:

```sql
-- INSECURE: query ignores tenant and owner.
SELECT * FROM invoices WHERE invoice_id = :invoice_id;
```

A stronger defense queries only within verified scope:

```sql
-- Illustrative: :verified_tenant_id comes from a trusted context.
SELECT invoice_id, status, total_amount
FROM invoices
WHERE invoice_id = :invoice_id
  AND tenant_id = :verified_tenant_id;
```

**Note:** a tenant filter does not replace all permission checks; users in the same tenant may still lack permission to view a specific invoice. On writes, combine owner/state/version or transactional checks to avoid TOCTOU:

```sql
UPDATE invoices
SET status = 'APPROVED', version = version + 1
WHERE invoice_id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'PENDING'
  AND version = :expected_version;
-- Succeeds only when exactly one row is updated.
```

All parameters must be safely bound. When using RLS, test that low-privilege workloads cannot set session role/tenant context to another tenant; a database rule alone also does not replace domain authorization and auditing.

### 9.3. Expand–Migrate–Contract for Security-Sensitive Data

If legacy records lack `tenant_id`, transitional stages can include:

- **Expand:** add new fields, check restrictive defaults, avoid defaulting unowned data to public.
- **Migrate:** backfill from evidence-backed sources; verify record counts, ownership, constraints, and discrepancies.
- **Controlled dual-read/dual-write:** only when genuinely needed, specify the **source of truth** and divergence detection. Avoid sync loops.
- **Contract:** delete old columns/privileges/adapters only after verifying no needed callers remain; maintain rollback plans aligned with new data.

Having two copies of data does not automatically guarantee integrity. During transition, protect event ordering, idempotency, authorization freshness, and rollback correctness.

## 10. Boundaries at Legacy Queues, Jobs, and Batches

A monolith often runs cron jobs or message consumers with high privileges because they are "internal only." After splitting services, queues become a separate boundary: **receiving a message does not mean the message is authorized to execute**.

Required controls:

- Producer/consumer identities and topic/queue ACLs.
- Schema version, message ID, tenant/resource binding, expiry, or usage conditions.
- Distinguishing **descriptive** message fields from permissions verified against an authoritative source.
- Deduplication/idempotency where side effects execute, not solely at the Gateway.
- State transition checks to prevent old replayed events from restoring revoked rights.
- Dead-letter queues with ACLs, encryption, retention, limits, and safe replay procedures.
- Audits/traces excluding secrets, PII, or full tokens carried in messages.

### 10.1. Example Worker Processing Data via Business Intent

```python
def process_export_job(message, verified_workload_identity):
    require_workload_permission(
        verified_workload_identity, "export.execute"
    )

    job = job_repository.find_verified_job(message.job_id)
    if job is None or not job.is_active():
        return reject("unknown_or_expired_job")

    # Actor/tenant/resources come from controlled stored intent,
    # never trusting self-asserted role/tenant in the message.
    decision = authorizer.evaluate(
        actor=job.actor,
        action="invoice.export",
        tenant=job.tenant_id,
        resources=job.approved_invoice_ids,
        intent=job,
    )
    if not decision.valid_allow:
        return reject("authorization_failed")

    if not claim_idempotently(job.id):
        return already_processing_or_completed()

    invoices = invoice_repository.read_authorized_projection(
        tenant_id=job.tenant_id,
        invoice_ids=decision.allowed_invoice_ids,
        fields=decision.allowed_fields,
    )
    return write_to_scoped_storage(job, invoices)
```

Pseudocode does not solve every concurrency detail: `claim_idempotently` needs strong storage guarantees, object writes need idempotency, and subsequent download channels must also authenticate. If permissions are revoked mid-job, continuing vs. aborting must match the **approved delegation model**.

## 11. Separating Secrets, Networks, and Runtime Privileges

A legacy system may share one `DATABASE_URL`, one email token, one payment key, and the same config file across all modules. After creating a new service, copying the entire config file means **no real trust boundary was separated**.

### 11.1. Privilege Provisioning Principles for New Services

| Resource | Before Refactoring | Desired After Refactoring |
| --- | --- | --- |
| Database | All modules share a high-privilege account | Service identity with proper schema/operation/tenant scope |
| Secrets | All secrets in one env file | Separate secret paths and read ACLs per workload |
| Network egress | Any workload can call any endpoint | Business-destination allowlists, block unneeded egress |
| Service-to-service | Trust all internal IPs | Authenticate workloads, scope APIs, bound actor/intent |
| CI/CD | One token deploys all environments | Separated build/publish/deploy rights, short-lived tokens |
| Storage | Worker writes any bucket/prefix | Per-tenant/job prefixes, appropriate ACLs and TTLs |
| Diagnostics | Log full requests and headers | Field allowlists, redaction, need-to-know log access |

### 11.2. Rotating and Revoking Old Credentials

Creating a new secret is insufficient if the monolith's shared secret still accesses the extracted domain. Plan to:

1. Issue a new identity/credential for the new workload with bounded scope and lifetime.
2. Deploy and verify allow/deny behavior with the new credential.
3. Shift traffic and jobs, monitoring callers still using the old credential.
4. Revoke the old identity's privileges on extracted resources.
5. Rotate/revoke secrets that may have leaked or been overly shared.
6. Rehearse rollback **without re-granting root privileges** to run the old build.

The procedure must account for in-flight data and transactions. Revoking a credential mid-migration should not leave half-finished state without a reconciliation mechanism.

## 12. Planning Migration in Safe Vertical Slices

Replacing an entire monolith with microservices simultaneously amplifies risk. Deliver in **vertical slices**: migrate one business journey at a time along with its boundaries, data, policies, and tests.

```mermaid
flowchart TD
  A["Inventory + threat model + security invariants"] --> B["Establish logical boundaries in monolith"]
  B --> C["Create identity/policy/contract for new domain"]
  C --> D["Adapter + ACL + allow/deny tests"]
  D --> E{"Policies and side effects correct?"}
  E -->|No| F["Fix model / tighten privileges"]
  F --> D
  E -->|Yes| G["Shadow / canary on limited traffic"]
  G --> H{"Security + integrity pass?"}
  H -->|No| I["Halt traffic shift, reconcile, investigate"]
  I --> D
  H -->|Yes| J["Switch ownership and restrict old privileges"]
  J --> K["Retire bypass paths, legacy secrets, and old code"]
```

### 12.1. Suggested Rollout Table

| Phase | Objective | Required Evidence Before Advancing |
| --- | --- | --- |
| Baseline | Understand all entry points, data flows, and effective privileges of the feature | Diagrams, owners, policies/invariants, baseline tests |
| Encapsulate | Legacy modules call via controlled interfaces | No new callers hitting privileged DBs/functions directly |
| Enforce | Place PEP/validation on mandatory paths | Positive and negative tests across every entry point |
| Extract | Move runtime/service/data ownership by slice | Dedicated workload identity, secret/network scopes, contracts |
| Compare | Shadow decisions or side-effect-free comparisons | Explainable diffs; no duplicated transactions |
| Canary | Shift limited traffic with monitoring and stop path | Audits, denials, side effects, tenant isolation, rollback drill |
| Retire | Eliminate old paths, revoke privileges/secrets | Remaining inventory clean, zero bypass, production-safe tests |

### 12.2. Shadow Traffic and Dual-Write Carry Distinct Risks

**Shadow traffic** helps for read-only flows or comparing decisions in isolation, but never submit real payment charges twice just to compare old vs. new systems. For sensitive data, shadow paths also require authorization, PII minimization, and defined test-data storage.

**Dual-write** may be needed during data migration, yet two writers updating truth increases race, duplicate, and divergence risks. Establish one authoritative writer, event/outbox/idempotency mechanisms, and explicit reconciliation rules.

## 13. Backward Compatibility Must Never Preserve Vulnerabilities

Legacy clients may depend on old routes, fields, error codes, and versions. During refactoring, **format compatibility** must be separated from **security invariants**.

For example:

| Legacy Requirement | Acceptable Compatibility | What to Avoid |
| --- | --- | --- |
| API v1 sends `customerId` | Adapter accepts field yet verifies owner/tenant via trusted source | Using that field as proof of authorization |
| Old client omits `visibility` | Server defaults to `private` per policy | Defaulting to `public` for "old clients" |
| Legacy token still valid | Accept only within baseline scope/TTL and verify fully | Falling back to skipping signature/audience |
| API v1 returns old schema | Serialize permitted fields into v1 schema | Returning full new entity containing secrets/PII |
| Old consumer lacks new enum | Handle unknown states restrictively and alert | Mapping unknown values to `APPROVED` |
| Legacy job needs migration | Dedicated worker credential, scoped intent, audit | Leaving root DB account permanently |

If a legacy API originally lacked tenant isolation, enforcing the new policy may be a breaking change **requiring proactive partner communication and support**, not an excuse to keep allowing cross-tenant reads.

## 14. Fallbacks and Error Handling While Two Architectures Co-Exist

Co-existence is when the system has multiple entry points, multiple sources of truth, or temporary routing. Anticipate failures: misrouting, stale policies, queue replays, expired tokens, disconnects, and version rollbacks.

### 14.1. Fail Securely at Each Boundary

| Failure Mode | Dangerous Refactor Mistake | Safe Behavior to Test |
| --- | --- | --- |
| New service timeout | Facade falls back to un-authorized legacy handler | Fall back only to a path upholding the same invariants; otherwise fail safely |
| PDP/IdP unavailable | `except: allow` or assign high default role | Deny sensitive operations; use approved fallback cache/policy if designed |
| Missing tenant metadata | Assign current tenant automatically | Quarantine or deny until evidence is available |
| Old/new data mismatch | Read old record to bypass revoked status | Reconcile with versioning/source of truth without weakening security |
| Duplicate queue delivery | Worker re-runs refund/export | Idempotency at side effect, check actor/intent |
| Old API version | Keep branch skipping authorization | Single policy core across all supported versions |
| Code rollback | Redeploy binary using root credential | Only rollbacks verified against current policy, schema, and identity |
| Secret rotation | Copy secret system-wide to fix errors | Scoped, audited credential rollback procedure |
| Audit pipeline failure | Disable audit and let all transactions pass | Mandatory audit obligations and durable storage/denial per policy |

**Fail securely does not mean turning off the whole product.** Public data or validly authorized tasks may continue within approved bounds. Yet a new service must never cite "legacy is failing" as justification to assume admin rights or skip tenant checks.

### 14.2. Code Rollback Must Not Roll Back Security Invariants

Before canary, define the compatible version matrix:

- Old/new application versions;
- Migrated database schemas and data;
- Policy bundles and still-permitted tokens/credentials;
- Queue schemas and in-flight jobs;
- Completed vs. pending backfill steps;
- New audit/secret locations, deployment paths, and recovery mechanisms.

If an older release does not understand `tenant_id` or a new `REVOKED` status, rolling back to it can strip protections. In that case, **do not trigger old rollback paths simply because the deployment tool supports it**; use conditional rollback, forward fixes, or disable functions that cannot run safely.

## 15. Threat Modeling When Splitting Trust Boundaries

| Threat | Legacy → New Scenario | Impact | Controls and Verification |
| --- | --- | --- | --- |
| **BOLA/IDOR** | New adapter trusts `resource_id` without checking owner | Cross-tenant disclosure/mutation | Domain PEP + scoped data queries + cross-tenant negative tests |
| **Confused deputy** | New service uses root credential for weak caller | Escalation via service | Dedicated workload identity + actor/intent verification |
| **Header spoofing** | New service trusts `X-User-ID` | Identity impersonation | Verified auth context + issuer/audience validation |
| **Policy bypass** | v1/batch route skips PEP | Unauthorized actions | Entry-point inventory, unified policy core, bypass tests |
| **Mass assignment** | Old DTO maps directly onto new entity | Self-modifying owner/role/status | Field allowlists and server-owned attributes |
| **Schema downgrade** | New enum mapped to allow | Actions on invalid states | Deny unknown, versioned contracts |
| **Shared credential** | Monolith secret keeps full rights on new service | Large blast radius | Segregate/rotate/revoke, verify effective IAM grants |
| **Queue replay** | Old event triggers refund or role grant | Duplicate writes, re-granted rights | Dedup, state checks, intent-based authz |
| **Dual-write inconsistency** | Both sides write differently | Corrupted financial or tenant state | Single writer authority, outbox, reconciliation |
| **TOCTOU** | Owner/tenant changes between check and write | Unauthorized write | Conditional updates, transactions, re-authorization |
| **Overbroad telemetry** | Shadow traffic logs full requests/tokens | PII/secret leak | Log allowlists, redaction, ACL/retention |
| **Fail-open fallback** | New service timeout → direct access to old DB | Policy bypass | Deny-by-default + fault injection |
| **Supply-chain boundary** | New service's dependency runs install script with secrets | Credential leak/poisoned artifact | Restricted CI, pinning, provenance, minimal secrets |
| **Partial rollback** | Old code ignores new ACLs/schemas | Opened permissions or data corruption | Mixed-version compatibility matrix + rollback drills |

Threats do not come solely from external Internet attackers. **Operators, service accounts, CI jobs, and message producers** are also subjects requiring authentication and bounded privileges; their inputs can be wrong or compromised.

## 16. Refactoring Tests Must Prove Both Policy and Behavior

A successful migration proves more than just the new API returning matching payloads. Test **security invariants** across primary paths, legacy paths, and failure states.

### 16.1. Integration Test Matrix

| Scenario | Execution Flow | PASS When |
| --- | --- | --- |
| Valid access | User A reads order A via v1 and v2 | Both allow, returning only in-scope fields |
| Cross-tenant | User A guesses order B | v1, v2, batch, and worker all deny |
| Spoofed role/tenant | Send `X-Role=admin`, `X-Tenant-ID=B` headers | No privilege escalation, no tenant switch |
| Missing metadata | Legacy record lacks trusted tenant/owner | Data not exported or auto-assigned an owner |
| Mass assignment | Client sends `approved=true`, `ownerId=B` | Server-owned fields remain untouched |
| Workload privilege | Payment Service tries reading HR/backup tables | DB and IAM deny |
| New service timeout | Kill new endpoint | Does not fall back to un-authorized legacy handler |
| Policy unavailable | Disconnect PDP/tenant service | No fail-open on sensitive data |
| Invalid token | Wrong audience/expiry/signature | All processing paths reject |
| Replay | Resend export/payment event | No duplicate or over-privileged side effects |
| Stale data | Revoke grant mid-migration | Old/new flows do not honor expired allows |
| Rollback | Revert to old version while new schema/policy exist | Tenant isolation and integrity hold, or rollback is blocked |
| Secret rotation | Revoke old monolith credential | New service stays scoped; old code cannot read extracted domain |
| Export/logging | Shadow and canary with synthetic PII | No leaked secrets or out-of-scope fields |

**Check side effects**, not just status codes: mutated DB rows, object storage, emitted events, payment provider calls, granted privileges, audit records, and data emitted to logs/traces. An HTTP 403 is not a PASS if the export was already created before the error returned.

### 16.2. Contract Tests and Property Tests

Contract tests ensure legacy/new clients and services agree on formats; **security property tests** prove forbidden outcomes never occur across any path. For example:

```text
For every principal p, resource r, action a, entrypoint e:
    if p.tenant != r.tenant
       and no verified cross-tenant grant permits (p,a,r):
        the protected side effect must not occur,
        regardless of old/new version, retries, headers or queue path.
```

Suites should generate varied principals, tenants, resource types, states, permissions, versions, and event orderings; both legacy and new APIs share the same **security invariant oracle**, never treating insecure legacy behavior as the expected result.

### 16.3. Scoped Fault Injection

In staging with synthetic data, test:

1. New service times out immediately after committing.
2. Legacy DB stays online while new service loses read rights to unrelated tables.
3. Policy/IdP loses connectivity mid-request.
4. Queue redelivers an event after the worker already wrote side effects.
5. Resource changes tenant or locks between authorization and write.
6. Token expires or credential rotates mid-call.
7. API rolls back while data is only partially backfilled.
8. Audit sink fails when an operation requires mandatory auditing.

Tests must have owners, blast limits, and stop criteria. Upon detecting an invariant violation, **halt rollout**, isolate impact, and investigate before proceeding.

## 17. Observing Migration Without Compromising Secrets

To know a boundary is truly split, measure both **legacy path usage** and **policy enforcement on the new path**.

| Metric / Signal | Question Answered | What to Avoid |
| --- | --- | --- |
| `legacy_route_requests_total` | Are clients still using the old route? | Putting raw user IDs into high-cardinality labels |
| `authorization_denied_total` | Do denials shift anomalously during traffic migration? | Treating `deny = 0` as safe |
| `authz_policy_version` | Which policy version do old/new nodes run? | Ignoring drift |
| `cross_tenant_negative_test_pass` | Did any path drop tenant checks? | Testing only happy paths |
| `legacy_db_credential_usage` | Where is the shared credential still used? | Revoking before valid replacements exist |
| `unknown_owner_records` | How many records still lack verified owners? | Auto-assigning to querying tenant |
| `dual_write_divergence` | Do old and new states diverge? | Silently overwriting divergence without evidence |
| `queue_duplicate_suppressed` | Are workers still receiving duplicate events? | Assuming duplicates cannot happen |
| `sensitive_log_leak_test` | Do shadow/canary leak tokens/PII? | Logging raw bodies or `Authorization` headers |
| `rollback_drill_pass` | Can we recover without restoring root rights? | Declaring rollback passed just because endpoints return 200 |

**Audits and telemetry are not the same.** Diagnostic traces may sample or drop events on collector failure; audits must satisfy integrity, scope, and retention requirements. If audit logging is mandatory, policy for audit pipeline failures must be defined in advance.

### 17.1. Closure Criteria for a Legacy Boundary

A boundary is considered safely migrated when:

- No required callers traverse identified bypass paths; any still-supported legacy routes enforce equivalent PEPs.
- The new principal holds properly scoped effective privileges, and old credentials have been revoked from new resources.
- Data owner, API contract, tenant mapping, field scope, and source of truth are defined.
- Positive and negative tests across API, worker, database, and storage all PASS.
- Rollout/fallback/rollback preserve invariants or fail closed safely.
- Operational evidence, owners, runbooks, and drift detection are in place.

You cannot close an item solely because **the old module was deleted from the repo** if database accounts, IAM roles, API v1, or export workers still hold privileged access paths.

## 18. Case Study: Extracting Payment Service from a Commerce Monolith

**Current architecture:** A monolith has `POST /orders/pay` and a payment-processing worker. The same `app_admin` DB account reads `customers`, `orders`, and `payment_methods` across all tenants. Customers log in via sessions, yet the API forwards `customer_id` to `charge(customer_id, amount)` without domain ownership checks. Refund jobs created by support staff run in a queue and can replay even after the staff member's rights are revoked. The project plans to extract Payment into a separate service while keeping the old endpoint via a facade.

### 18.1. Design Tasks

1. Identify at least five implicit trust boundaries.
2. Write invariants for **tenant isolation**, amount/recipient binding, refund rights, and duplicate-charge prevention.
3. Propose PEP placements and how to propagate identity/session without trusting self-asserted headers.
4. Choose a strategy for the shared database and app admin credential.
5. Specify how to support API v1 without preserving the authorization bug.
6. Design rollback when payment has committed yet the facade times out.
7. Produce a pre-canary test matrix.

### 18.2. Reference Analysis

**Boundaries:** browser→API; facade→Payment; Payment→shared DB; worker→queue; Payment→provider; support console→refund job; service→secret store; CI→artifact registry. Each boundary has actors, inputs, and privileges to verify.

**Security invariants:**

- An actor may initiate payment only for orders they are authorized to act on; tenant verified from server-side sources.
- Amount/currency/recipient bind to the approved order and cannot be altered across retries.
- One payment intent never creates two charges due to timeout or redelivery.
- Refunds verify business privileges and valid intent at side-effect time; service account privileges never substitute for user authorization.
- API v1 and v2 uphold identical invariants; sensitive data never leaks via responses/logs.

**Proposed design:** the facade validates inputs and translates schemas; Payment Service authenticates workloads, fetches the approved order/intent from an authoritative source, enforces actor–action–resource authorization; DB queries constrain tenant and needed fields; provider calls use stable idempotency keys. Workers validate business intent and authorization before refunding. Issue a dedicated credential for Payment, phase out `app_admin`, and stop direct SQL from Order into payment tables.

**Failure-mode note:** facade timeout after Payment commits does not prove failure. Keep state as `UNKNOWN/PENDING_RECONCILIATION`, query by operation ID and downstream idempotency key, never submit a new charge with a fresh key. Code rollback must preserve dedup mechanisms and new authorization policies.

### 18.3. Sample Handover Test Suite

| Test | Scenario | PASS When |
| --- | --- | --- |
| Allow path | Tenant A user pays for approved order A | One valid payment, audit records right actor/intent |
| Cross-tenant | Tenant A user requests order B | v1/v2/worker all deny; provider not called |
| Amount tampering | Client alters amount or recipient | Rejected or server-approved data enforced |
| Header spoofing | Sends `X-Role=admin` or `X-Tenant-ID=B` | Grants no privileges |
| Shared DB isolation | Payment tries reading unrelated tables | New credential denied by DB |
| Duplicate retry | Response lost post-commit, client retries | Single charge, state reconciled |
| Refund replay | Event replayed after privilege revocation | Follows policy/intent; no unauthorized refund |
| Legacy route fallback | New service times out | Does not call un-authorized handler or auto-allow |
| Policy outage | PDP/tenant metadata unavailable | No unauthorized payment/refund created |
| Rollback | Reverts to old build on new schema | Preserves invariants or blocks unsafe rollback |

**Expected review deliverables:** old/new boundary diagrams, payment data source of truth, permission matrix, data migration plan, end-to-end tests, error/rollback policies, owners, and open findings.

## 19. Pre-Deployment Review Checklist

When evaluating a legacy trust-boundary splitting plan, ask:

1. **Entry points:** Have legacy/new APIs, admin tools, cron, queues, partners, support, direct DB access, and exports been listed?
2. **Actors:** Do user and workload identities come from trusted sources; do any shared headers/sessions/secrets remain?
3. **Data:** Who owns each table/resource, and how are legacy records missing tenant handled?
4. **Threat model:** Are attackers, trust boundaries, effective privileges, confused deputy, BOLA, and replay described?
5. **Invariants:** Are tenant isolation, data confidentiality, integrity, field scope, fail-secure, and auditing explicit?
6. **PEPs:** Does every sensitive operation have an enforcement point before side effects, including workers and API v1?
7. **Contracts:** Do adapters/ACLs reject ambiguous data, unknown enums, and server-owned fields?
8. **Credentials:** Do new services have separate identities/secrets/DB accounts; is there a verified revocation plan for old privileges?
9. **Network:** Are service-to-service authentication, bounded egress, and real attack-surface reduction present?
10. **Async:** Do queues/jobs enforce producer identity, intent scope, TTL, idempotency, and replay controls?
11. **Migration:** Are source of truth, backfill plan, divergence detection, and preservation of tenant metadata clear?
12. **Compatibility:** Do old clients work within valid bounds without using old endpoints to bypass policy?
13. **Failure:** When IdP/PDP/new service/DB/audit fails, is there safe denial or an approved degraded mode?
14. **Rollback:** Were mixed versions, credential rotation, schemas, and pending operations tested before shifting traffic?
15. **Verification:** Do positive/negative/security-property/fault-injection tests verify side effects?
16. **Operations:** Are there telemetry for legacy path usage, policy drift, excess privileges, owners, and incident procedures?
17. **Retirement:** When are obsolete routes, code, secrets, privileges, and leftover data removed? Who verifies zero remaining dependencies?

Concrete outputs should include **boundary maps**, **effective privilege matrices**, **security invariants**, **compatibility/migration matrices**, **threat models**, **happy/failure path test results**, **rollback runbooks, and owned findings lists**. Unproven assumptions must be marked **unverified**, not counted as passed.

## 20. Summary

**Splitting trust boundaries in legacy systems** is the work of turning assumptions like "we already trust each other because we share code/network/database" into **verifiable authentication, authorization, data, and operational contracts**. Splitting a monolith into multiple processes is merely one mechanism; the substantive goal is **reducing effective privileges, eliminating bypass paths, bounding blast radius, and protecting invariants while the system evolves**.

Principles applied throughout:

- **Least privilege:** services, workers, CI, and operators retain only necessary privileges, scoped and time-bounded.
- **Secure defaults:** unowned records, invalid tokens, failing policies, or untrusted messages are never permitted automatically.
- **Defense in depth:** ingress authn, domain PEPs, DB/storage constraints, queue ACLs, and egress controls reinforce one another.
- **Attack surface reduction:** eliminate direct SQL paths, shared secrets, fallback bypasses, legacy endpoints, and unneeded plugins after transition.
- **Fail securely:** timeouts, rollbacks, mixed versions, and migration errors never open privileges or fabricate business state.

The deciding question during refactoring is: **"If an external actor controls this input, can it travel through adapters, services, queues, or databases to make a higher-privileged component perform an unauthorized action?"** Only when new boundaries enforce policy, privileges are narrowed, and negative tests prove the answer is "no" has the project genuinely improved security rather than merely rearranging architecture.
