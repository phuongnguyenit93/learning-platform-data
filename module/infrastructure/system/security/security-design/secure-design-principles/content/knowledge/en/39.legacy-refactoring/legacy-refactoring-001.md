# Identifying Insecure Legacy Design

## 1. Why Can a Legacy System Operate Well Yet Still Be Insecure?

A system is called **legacy** not necessarily because it uses an old language or has many lines of code. It is typically a long-lived system that has accumulated historical decisions, implicit dependencies, and architectural constraints that make changes hard to predict. Some legacy systems remain secure thanks to proven controls; conversely, a newly written application can carry insecure designs from the start.

The problem becomes especially dangerous when original assumptions no longer hold. For example:

- An API originally called only from an internal network is now exposed to partners, yet still trusts the `X-User-Id` header sent by the caller.
- A monolith service that once served a single customer later became a multi-tenant SaaS, yet queries still filter records by `id` without binding the tenant.
- A worker that once ran under a dedicated account now shares a service account with permission to read every bucket and database.
- An authorization module used to enforce checks directly at the API, but a new reporting endpoint accesses the database and exports data without going through this module.
- The system still retains cryptography, sessions, and dependencies based on security assumptions from years ago; key lifecycles and upgradability have not been reassessed.

In these cases, the software may still return HTTP 200, meet SLAs, and trigger no alerts. **Passing availability and functional tests is not proof that trust boundaries are still valid.**

**Identifying insecure legacy design** is the process of pinpointing where the system's trust model, privileges, data flows, or policy enforcement mechanisms are outdated, incomplete, or unverifiable. This is the first step in deciding whether to isolate, add controls, refactor, or migrate incrementally—**not a call to rewrite the entire application**.

In the **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES** module, this topic applies six core principles:

1. **Least privilege:** tracing permissions broader than actual needs, especially on service accounts and administrative tools.
2. **Secure defaults:** detecting processing paths that default to allow when configuration is missing, no policy exists, or an error occurs.
3. **Defense in depth:** examining what protection layers remain if a gateway, middleware, or dependency fails.
4. **Fail securely:** checking whether timeouts, exceptions, cache misses, and fallbacks can bypass or drop controls.
5. **Trust boundaries:** identifying which assumptions about callers, networks, tokens, queues, and input data are no longer guaranteed.
6. **Reducing attack surface:** identifying endpoints, protocols, services, dependencies, and permissions that are no longer needed.

### Learning Objectives

After this lesson, learners will be able to:

- Describe **insecure legacy design** in terms of attack paths and threatened invariants, rather than relying solely on code age.
- Map assets, data, identities, entry points, and trust boundaries of a legacy system.
- Detect warning signs of flaws in authentication, authorization, sessions, secrets, cryptography, data, dependencies, and error handling.
- Distinguish between a **red flag**, an evidence-supported finding, and a confirmed vulnerability.
- Assess exposure, impact, execution privileges, and uncertainty to prioritize verification.
- Write an actionable finding: impact path, evidence, assumptions, existing controls, and recommended mitigations.
- Plan safe observation and verification before moving to refactoring or migration.

## 2. Distinguishing Technology Age, Technical Debt, and Security Debt

These concepts often appear together but are not equivalent:

| Concept | Signs | Correct Conclusion |
| --- | --- | --- |
| **Legacy system** | Historical dependencies, old interfaces, hard to change, many consumers | Understand contracts and risk scope before modifying |
| **Technical debt** | Duplicated logic, missing tests, overlapping APIs, hard to upgrade | Increases maintenance cost; may create conditions for security bugs |
| **Security debt** | Broad privileges, missing enforcement points, old tokens, unrotated keys, unpatched dependencies | Security risk exists or accumulates and needs remediation |
| **Outdated dependency** | Old version, newer release available or upstream unmaintained | A signal to evaluate, not automatic proof of exploitability |
| **Confirmed vulnerability** | Concrete exploit path/conditions confirmed | Must be prioritized by actual impact and exposure |
| **Compensating control** | An external control layer reducing exploitability | Must verify scope and potential bypasses |

An old piece of code using a still-supported library, separated privileges, and comprehensive regression tests can be safer than newly written code implementing custom cryptography. **The goal is not "modernization at all costs," but verifying and reducing trust assumptions that no longer hold.**

### 2.1. Three Conclusion Levels During Review

It should be recorded clearly:

1. **Signal / red flag:** a suspicious sign, e.g., seeing `isAdmin` in a handler without yet knowing whether there is a full policy branch underneath.
2. **Finding / risk supported by evidence:** confirmed that a control-missing path and potential impact exist, though not necessarily proving exploitation in production.
3. **Confirmed impact:** observed policy-violating consequences in an authorized test environment, or credible evidence of unauthorized access.

Do not treat every `TODO` comment, outdated dependency, or HTTP usage in a test file as a production incident. Conversely, **do not wait to prove real data leakage** before mitigating an access path that clearly lacks object-level authorization.

## 3. Starting with Assets, Invariants, and Operational Scope

Before reading code, determine **what must be protected** and in what context the system runs. Otherwise, scanners may return hundreds of alerts that cannot be prioritized.

### 3.1. Asset and Identity Inventory

| Category | What to Record | Security Questions |
| --- | --- | --- |
| Users | Customers, support staff, admins, partners | Who can request which actions? |
| Workload identity | Service accounts, batch users, CI jobs, schedulers | Are permissions shared or over-provisioned? |
| Resources | Databases, files, queues, buckets, caches, search indexes, backups | Which data copies can be read outside the primary path? |
| Data | Tenant IDs, PII, tokens, payment data, logs, configs | Which data has mandatory classification and retention? |
| Entry points | HTTP/RPC, webhooks, messages, CLI, cron, admin consoles | Which entry points can untrusted callers use? |
| Exit points | Partner APIs, emails, logs, analytics, file exports | Across which boundaries are data and privileges carried? |
| Configuration | Reverse proxies, ingress, IAM, feature flags, secret stores | Who can change or bypass controls? |
| Dependencies | Packages, plugins, base images, external services | Code from which sources runs during build or runtime? |

This is not just a component list. For each item, attach **owner, environment, exposure, privileges, and evidence source**. A "non-public" database can still be accessed via a worker with overly broad service credentials.

### 3.2. Selecting Testable Invariants

Example for a multi-tenant invoicing system:

~~~text
Invariant A:
  Users of tenant A cannot read/modify/export tenant B's invoices,
  unless an exception is explicitly approved and separately audited.

Invariant B:
  Only explicitly authorized actions are executed.
  PDP errors, missing principals, or invalid policies do not become ALLOW.

Invariant C:
  Tokens/secrets do not appear in responses/logs outside legitimate purposes.

Invariant D:
  Privilege revocation takes effect according to the published contract,
  including across workers, caches, and remote regions.
~~~

**Invariants separate design flaws from technical preferences.** An older solution using a monolith or custom RPC can still preserve tenant isolation. A new microservice with dozens of endpoints lacking object-level authorization still violates the invariant.

### 3.3. Assessment Scope

Before testing, clearly record:

- Environment under review: source, staging, shadow traffic, production observation, or controlled testing.
- Running version/build and corresponding infrastructure configuration.
- Permitted APIs, synthetic tenants, test data, accounts, and operations.
- Operations that are **prohibited**: reading real customer data, causing high load, corrupting data, exceeding authorization scope.
- Owners and escalation procedures if a vulnerability potentially affecting production is found.

For sensitive systems, **prefer static inspection, isolated test environments, synthetic data, and authorized observation**. It is unnecessary to run intrusive exploitation against production to conclude that a control point is missing.

## 4. Redrawing Actual Data Flows and Trust Boundaries

Old architecture diagrams may be outdated. Logical flows must be reconciled against current deployments and secondary paths.

### 4.1. Diagram of a System Evolving Over Time

~~~text
                      [External users / partners]
                                  |
                                  v
                          [Legacy API Gateway]
                             authn / routing
                                  |
                +-----------------+----------------+
                |                                  |
                v                                  v
          [Legacy Monolith]                  [New Export API]
            |       |                               |
            v       +--> [Shared Cache]             v
       [Shared DB]                            [Message Broker]
            ^                                      |
            |                                      v
       [Batch Admin]                         [Export Worker]
            |                                      |
            +----------------------+---------------+
                                   |
                                   v
                             [Object Store]
                                   |
                                   v
                             [Public CDN?]
~~~

If you only review `Legacy Monolith`, it is easy to miss `Batch Admin`, `Export Worker`, or CDN URLs. An overlooked path can bypass the entire policy of the primary API.

### 4.2. Finding Implicitly Assumed Trust Boundaries

| Boundary | Common Legacy Assumption | Questions to Verify |
| --- | --- | --- |
| Client → Gateway | "Gateway authenticated it, so internal headers are trustworthy" | Are spoofed headers stripped before attaching identity? Is there direct ingress? |
| Gateway → Service | "Internal network means authorized" | Are there workload identity, service authz, and object authz? |
| Service → Database | "Service account can read every table for convenience" | Are there tenant scopes, DB roles, and source protection policies? |
| API → Queue | "The job was once allowed, so it is always allowed to run" | Does the worker re-check permissions at execution? Replay protection? |
| Service → Cache | "Cache only speeds things up, no security impact" | Does the key include tenant/action/revision? Does TTL violate revocation? |
| Service → Log | "Logs are on a private network, can log full requests" | Are tokens/PII present? Who can read them, and how long are backups retained? |
| Build → Registry | "Package installed successfully means trustworthy" | Are there lockfiles, digests, provenance, CI privilege limits? |
| Ops → Prod | "Admins always need system-wide privileges" | Are there narrow permissions, approvals, TTL, and audit for break-glass? |

### 4.3. Verifying Actual Flows with Multiple Evidence Types

Do not trust a single diagram alone. You can combine:

1. Endpoint routes, middleware, and handlers read in authorized source code.
2. Ingress/service mesh/IAM configurations and database grants from authoritative sources.
3. Redacted traces or logs to observe actual service calls without collecting tokens or sensitive payloads.
4. Lists of queue consumers/producers, scheduled jobs, exports, and webhooks.
5. Integration tests using synthetic accounts/tenants to verify a specific access path.

**No observed traffic does not prove an access path is disabled.** A rarely used endpoint can still be found by an attacker. Conversely, code existing in a repository does not mean it is deployed in production; scope and reachability must be verified.

## 5. Identifying Flaws in Authentication and Trust Propagation

Authentication determines who is sending the request; authorization decides what that principal is permitted to do with a specific resource. Legacy systems often conflate the two steps or pass identity via unprotected variables/headers.

### 5.1. Easy-to-Miss Warning Signs

- Endpoints use `userId` or `tenantId` from the URL/header to determine scope without matching against the authenticated principal.
- Internal services trust `X-User-Id`, `X-Role`, `X-Is-Admin` without knowing whether the gateway strips client-supplied headers.
- All services share a single API key, making it impossible to identify which workload initiated a request.
- A user account is locked, yet old sessions/JWTs continue to be accepted beyond published limits.
- Admin console and business endpoints share cookies/sessions with unclear permission policies.
- Cookies or tokens have overly long lifetimes without revocation mechanisms suited to sensitive actions.
- Failed authentication branches return a "guest" principal, yet business paths treat guest as having default permissions.
- Relying on internal-network mTLS as sufficient to let a service read all users' resources.

### 5.2. Example of Identifying Insecure Header Trust

~~~typescript
// Legacy: this information could be client-supplied if the proxy does not protect it.
async function currentUser(req: Request) {
  return {
    id: req.headers["x-user-id"],
    isAdmin: req.headers["x-is-admin"] === "true"
  };
}
~~~

**Red flag:** privilege-deciding data comes from headers. Before concluding this is a vulnerability, inspect the full ingress path: whether the proxy strips headers, whether context is signed/stamped, whether the service can be called directly, and which callers are allowed to generate headers.

A better architecture typically passes **a verified principal from trusted middleware**, verifies workload identity, and checks object-level permissions at the service or an unbypassable enforcement point.

### 5.3. Verification Questions

| Question | Evidence to Look For |
| --- | --- |
| Where does the principal come from? | Middleware, issuer/audience validation, trust chain, and route code |
| Who is allowed to mint privileged claims? | Gateway/service identity, signer, issuance permissions, and audit |
| Are there paths bypassing the gateway? | Ingress inventory, network policy, service endpoints, admin tools |
| What happens when permissions are revoked? | Token TTL, introspection/epoch, caches, and revoke tests |
| What if the identity provider times out? | Error handling branch: deny/restricted, not implicit allow |

Do not use token length or signature presence as proof of current permissions. A validly signed JWT can still carry stale permissions after a role has been revoked.

## 6. Signs of Fragmented or Bypassed Authorization

This is often the most severe risk group in legacy systems, especially after splitting a monolith into smaller services.

### 6.1. Common Anti-Patterns

1. **BOLA/IDOR:** endpoints only check that the user is logged in, then read resources by ID.
2. **Broken function-level authorization:** a user with `read` permission can invoke `export`, `delete`, or admin functions.
3. **Inconsistent tenant isolation:** one API filters by tenant, while a reporting API or search index does not.
4. **Scattered role checks:** service A uses `AND`, service B uses `OR`, workers omit the tenant condition.
5. **Implicit permission by UI path:** if the button was visible in the UI, the backend trusts the user has permission.
6. **Overly broad admin privilege:** `if (isAdmin) return true` bypasses all tenants and purposes.
7. **Bypass via object store/CDN:** issuing long-lived URLs without binding to the right object/method/scope.
8. **Bypass via queue:** messages contain `authorized: true`, but workers do not verify source and current entitlement state.

### 6.2. Example of a Query with Cross-Tenant Risk

~~~typescript
// Authenticated, but missing object-level authorization.
async function getInvoiceUnsafe(req: Request) {
  const principal = await authenticate(req);
  if (!principal) throw unauthorized();

  // Invoice ID is caller-controlled data.
  return database.invoice.findUnique({
    where: { id: req.params.invoiceId }
  });
}
~~~

**Signal:** the query only constrains `id`; no tenant, ownership, or permission check is visible. Do not definitively conclude data exposure if reliable database RLS or another protection layer exists; verify the actual execution path and DB permissions.

One control direction:

~~~typescript
async function getInvoiceSafely(req: Request) {
  const principal = await verifiedPrincipal(req);
  const invoiceId = parseInvoiceId(req.params.invoiceId);

  const invoice = await database.invoice.findFirst({
    where: {
      id: invoiceId,
      tenantId: principal.tenantId
    }
  });
  if (!invoice) throw notFound();

  const decision = await authorize({
    principal,
    action: "invoice.read",
    resource: invoice
  });
  if (decision.effect !== "allow") throw forbidden();

  return invoiceResponseDto(invoice);
}
~~~

The code above is **conceptual illustration**, not complete with respect to transactions, PDP errors, concurrency, RLS, logging, and real ORM usage. Its design value lies in constraining the query with a trusted tenant, then checking **the specific action against the actual resource** before returning a DTO containing permitted fields.

### 6.3. Access Paths Requiring Dedicated Inspection

| Path | Commonly Appearing Risk |
| --- | --- |
| `GET /objects/{id}` | Reading objects outside the tenant |
| `GET /objects` | Lists/aggregates revealing out-of-scope objects |
| `POST /objects/export` | Read permission inadvertently becomes bulk export permission |
| `PUT /objects/{id}` | Modifying owner, tenant, or state fields via mass assignment |
| `POST /jobs` | Queue stores unbounded allow decisions |
| `GET /attachments/{key}` | Downloading files by key/URL without checking parent resource |
| `/admin/*` | General admin privileges lacking scope and audit |
| Search/analytics | Data replicas using weaker filters than the primary database |

**Complete mediation:** every path to a resource requires corresponding controls, not just the main UI endpoints. This must be verified using an **access-path graph**, not merely grepping middleware names in a single file.

## 7. Signs of Overbroad Privileges in Services and Infrastructure

Legacy systems often retain permissions from an era when one service did everything. After splitting the system, services continue sharing the same database user, cloud key, or CI account with overly broad permissions.

### 7.1. Red Flags

- Multiple services use the same credential without distinguishing workload identity.
- An API account can `SELECT/UPDATE/DELETE` all tables despite needing only one table.
- An import-only file-reading worker also has bucket management permissions.
- Services run as root or hold unnecessary OS capabilities.
- Cloud IAM uses wildcard `*` for actions/resources where scope could be narrowed.
- CI build jobs have production deployment and secret-reading permissions despite only running tests.
- Break-glass privileges remain permanently active without expiration or audit.
- Database RLS exists, but the application role can bypass it.
- No separation between reading config, changing policies, and approving releases.

### 7.2. Distinguishing Risk from Legitimate Need

A service may need broad privileges for migrations, backups, or incident recovery. What matters is **purpose, dedicated identity, time bounds, approval conditions, and auditability**. Do not strip every admin permission during refactoring before understanding operational chains; equally, do not leave rarely used privileged paths as the default privilege for web requests.

| Evidence to Ask For | Example |
| --- | --- |
| Effective permissions | IAM policies, DB grants, filesystem ACLs, workload capabilities |
| Legitimate need | Which action/endpoint needs that permission and why? |
| Narrowing feasibility | Specific resource ARN/path/tenant/schema/scope |
| Abuse potential | Can the permission be exercised via untrusted requests or compromised code? |
| Compensating controls | Isolation, approval, dedicated job identity, audit, and alerts |

**Least privilege** is not just reducing end-user permissions. It must be enforced at every **process, container, service account, job, queue consumer, and pipeline**.

## 8. Input Validation, Trust Boundaries, and Legacy Parsers

A system may use a modern framework yet remain insecure if it trusts data already checked by an upstream service or handled by an old parser. All data crossing a trust boundary must be classified by **source, format, size limits, semantics, and usage**.

### 8.1. Risky Design Patterns

| Sign | Risk Path | Recommended Verification |
| --- | --- | --- |
| SQL/commands/queries concatenated from input | Altering statements, escaping operation scope | Review query construction, parameterization, test anomalous inputs |
| Parsing XML/CSV/file uploads with unclear defaults | Parser may process entities, formulas, paths, or oversized files | Review parser options, resource limits, and untrusted inputs |
| Deserializing untrusted objects into behavioral types | Unexpected instantiation/evaluation | Check allowed formats and types, remove dangerous mechanisms |
| Accepting webhooks without verifying signature/source | Forged events, altering business state | Verify authenticity, freshness, replay protection |
| Trusting user-supplied URLs then HTTP fetching | SSRF, accessing internal endpoints or metadata | Scheme/host allowlist, DNS/redirect handling, egress isolation |
| Using `../` or object keys directly to build file paths | Accessing wrong directories, escaping scope | Canonicalization, object identifiers, filesystem permissions |
| Client values overwriting security-sensitive fields | Mass assignment, changing role/tenant/owner | DTO allowlists, field-level authorization |
| No payload size or parse depth limits | CPU/RAM exhaustion, availability impact | Size limits, depth limits, timeouts, and resource budgets |

These examples are **signals requiring investigation**. String concatenation code might only use fixed constants with no external input; an XML parser might already have dangerous behaviors disabled. Conclusions must rest on data actually reaching a **sensitive sink** and runtime configuration.

### 8.2. Tracing Data Sources and Impact Sinks

~~~text
Source                    Validation/transform                Sink
------------------------------------------------------------------------
HTTP parameter      --->   parser, schema, allowlist    ---> SQL query
Webhook body        --->   signature, timestamp check    ---> state change
Uploaded file       --->   size/type/structure limits    ---> file parser
Partner URL         --->   allowlist + DNS/redirect      ---> outbound HTTP
Queue message       --->   producer authn + schema       ---> privileged job
Imported CSV        --->   cell handling / output escape ---> spreadsheet
~~~

A validation step may check **syntax** without checking **authorization**. For example, `tenantId` being a well-formed UUID does not mean the caller is authorized to access that tenant.

### 8.3. Validating Input in the Right Place with the Right Semantics

Pseudocode example:

~~~typescript
// Red flag: security-domain fields taken directly from body.
const invoice = await invoiceRepository.create(req.body);

// Improvement direction: accept only valid fields the caller is allowed to modify.
const validatedInput = parseInvoiceCreateInput(req.body);
const principal = await verifiedPrincipal(req);

const invoice = await invoiceRepository.create({
  tenantId: principal.tenantId,       // server-derived
  amount: validatedInput.amount,
  description: validatedInput.description
});
~~~

Valid schema alone is not enough: verify business invariants, operation bounds, encoding at the **output sink**, and resource permissions. Avoid generic "sanitize all special characters" rules that can corrupt legitimate data while missing context-specific SQL/HTML/shell/CSV risks.

## 9. Legacy Secrets, Cryptography, Sessions, and Protection Configs

Decisions that look "stable, never broken" often carry dangerous assumptions about keys, passwords, and security standards.

### 9.1. Signs Requiring Evaluation

- API tokens, passwords, private keys, or connection strings embedded in source/config/images, logs, or deploy scripts.
- A single key shared across multiple environments/tenants or lacking an owner/rotation.
- Default accounts, weak passwords, or shared credentials still enabled.
- TLS verification, hostname checks, or certificate validation can be disabled via an unmanaged flag.
- Sensitive data stored or transmitted without appropriate encryption/access controls.
- Encryption uses unclear algorithms, modes, padding, or IV/nonce generation; decryption errors may leak overly detailed distinctions.
- Password hashing lacks an appropriate key derivation function or uses outdated cost parameters.
- Secrets injected into environment variables where runtime environments have overly broad read and logging access; **environment variables are not a secret vault by themselves**.
- Unknown locations of key copies, validity periods, or replacement/revocation procedures.
- Overly long-lived sessions lacking logout/revocation mechanisms or context-appropriate cookie attributes.

**Do not "upgrade an algorithm" simply by changing a config string and deploying.** Old data may still require decryption, old signatures may need verification during transition, and protocol compatibility can affect business flows. Evaluate migration paths, key versioning, rollback capability, and data consequences.

### 9.2. Asking Questions Without Guessing

| Question | Needed Evidence |
| --- | --- |
| Where are secrets provisioned and who can read them? | Secret manager policies, IAM, runtime environment, config loading |
| If a credential leaks, how can it be revoked? | Rotation/revocation runbooks, drills, and audits |
| Where is TLS verified? | Actual channel, certificate/hostname validation, proxy configuration |
| How is data at rest protected? | Storage key management, read permissions, backups/replicas |
| Can keys be migrated without data loss? | Versioned encryption, recovery tests, time-bounded dual-read plan |
| Do locked sessions remain active? | Token caches, expiry, introspection, and revocation contracts |

Do not assert an application "has no encryption" solely because source code lacks crypto functions: encryption may live at the database, storage, or proxy layer. At the same time, **storage encryption does not replace object-level authorization** if a service can read every record.

### 9.3. Distinguishing Legacy Factors from Actual Missing Controls

For instance, an application receiving terminated TLS from a reverse proxy can be valid if trust boundaries and the proxy–service link are appropriately protected. Risk emerges when:

1. A config that was safe in an old topology now has an added ingress path bypassing the proxy.
2. Backends accept unauthenticated connections from networks that are no longer trusted.
3. The app trusts client-supplied protocol headers without normalization.
4. Certificates, identities, or key rotation exist only on paper and remain unverified.

**Evaluate the entire transmission path**, not just a single `https: true` flag.

## 10. Fail-Open, Error Handling, and Failure Execution Paths

Many vulnerabilities do not surface when every dependency is healthy. They appear when a PDP times out, a registry fails, a database returns null, a cache misses, or an exception goes unhandled.

### 10.1. Red Flags in Code

~~~typescript
// Red flag: authorization check failure is treated as granting access.
try {
  return await accessControl.canExport(user, invoice);
} catch {
  return true;
}

// Red flag: missing config disables protection in production.
const enforceAuthz = process.env.ENFORCE_AUTHZ !== "false";
// Need to inspect actual environment, default values, and who can change config.
~~~

In the second snippet, the expression is not inherently fail-open; deployment processes, environment values, and config management must be examined. The concerning signal is **the ability for configuration changes to disable critical controls without guardrails**, not that every feature flag is wrong.

### 10.2. State Matrix

| Event | Suspicious Legacy Behavior | Secure Design Direction |
| --- | --- | --- |
| PDP timeout | `allow` to preserve SLA | Deny/defer operations requiring authz, log reason, and alert |
| Identity source failure | Treat user as anonymous while stale permissions persist | Clearly classify public endpoints, deny sensitive privileges |
| Unverifiable policy artifact | Use arbitrary version/default allow branch | Do not activate; use valid version within bounds or block |
| Missing tenant attribute | Assign `tenant=default` to keep running | Deny and report invalid data |
| Stale permission cache | Continue allowing indefinitely | Enforce freshness/lease or online check per contract |
| Database error after check | Retry write without re-verifying | Transaction/idempotency and re-check permissions on retry |
| Event parse failure | Skip authz yet still process side effects | Do not execute side effects, safe dead-letter and investigate |
| Unable to write audit | Silently ignore where audit is mandatory | Fallback/buffer/throttle mechanism per defined policy |

**Fail closed** does not mean halting all public functionality when the PDP fails. An endpoint returning public information under an explicit policy may keep operating. Classify actions, confidentiality/integrity impacts, and pre-designed degraded modes.

### 10.3. Detecting Swallowed Exceptions

Signs to look for in code:

- `catch {}`, `except: pass`, or returning default values regardless of cause.
- Authorization errors converted to `null` that callers interpret as "no restrictions."
- RPC fails, yet workers continue using previously stored decisions without checking versions.
- All errors return `200 OK` with no decision logs, leaving bypasses without signals.
- Exception messages inadvertently contain tokens, raw queries, or personal data.

Do not merely count `catch` blocks. Some error paths return legitimate safe fallbacks. **Trace from the error to external actions**: is the sensitive operation still executed?

## 11. Data, Privacy, and Unmanaged Copies

A legacy design might protect the primary database yet leak data through logs, export files, backups, search indexes, or test environments. **Data flow** is part of the security model, not merely a storage concern.

### 11.1. Signs of Over-Purpose Data Usage

- Collecting excessive PII fields because an old form required them, with no current justification.
- Copying raw request bodies into debug logs, including tokens, headers, and personal information.
- Export files retained long-term with overly broad object ACLs or URLs.
- Backups having different retention or access permissions than primary data without controls.
- Data deleted from primary remains queryable in search/analytics copies.
- Test environments using raw production data without appropriate controls.
- Old schemas or events continuing to emit sensitive fields even though consumers no longer use them.
- Data mixed across tenants in indexes, cache keys, or analytics pipelines.

### 11.2. Tracing the Data Lifecycle

~~~text
Collect -> Validate -> Store -> Read -> Export/Share -> Archive -> Delete
                            |         |             |
                            v         v             v
                         Cache     Analytics       Backup
                            |         |             |
                            +---------+-------------+
                                      |
                              Access + retention
~~~

For any sensitive data type, identify all **storage locations, read locations, actors, purposes, and retention periods**. If you cannot answer, record an **unknown/visibility gap** rather than concluding "data only lives in the database."

### 11.3. Encryption Does Not Solve Every Data Leak

Encryption at rest and in transit is an important protection layer, however:

- A service with decryption permissions can still return the wrong tenant's record.
- Logs may record values before encryption or after decryption.
- Pre-signed URLs can grant file read access bypassing API authz.
- Encrypted backups still require IAM, key lifecycles, and deletion mechanisms.
- Analytics may infer sensitive information from derived data.

Therefore, evaluate **access permissions, data minimization, and exchange boundaries** together; do not treat "database encrypted" as proof of complete protection.

## 12. Old Dependencies, Build Pipelines, and Supply-Chain Assumptions

Legacy systems often carry deep transitive dependencies, old build tools, auto-installed plugins, and binaries of unknown origin. This represents both an update risk and a boundary where **external code executes with the organization's privileges**.

### 12.1. Supply-Chain Risk Signs

| Sign | Why It Matters | What to Check |
| --- | --- | --- |
| No lockfile or dependency locking | Resolver may pull different versions on each build | Resolved graph, reproducibility, and release process |
| Build fetches artifacts from dynamic URLs | Contents can change outside your control | Digest/commit, trusted source, and publishing permissions |
| Unmaintained package/plugin | No security patches or compatibility support | Exposure, execution paths, and replacement options |
| Install scripts run in CI with secrets | External code can read tokens or alter artifacts | CI privileges, egress, secret exposure, sandboxing |
| Single SDK pulls in unused parsers | Increases input surface and execution footprint | Transitive graph, optional modules, actual artifact |
| Base image lacks inventory | Unknown actual OS libraries or runtime | Per-artifact SBOM, image digest, container privileges |
| Artifacts built manually on developer machines | No provenance/reproducible build | Build history, publishers, environment controls |
| All services share long-lived registry tokens | Credential leak has broad impact | Credential scope, lifetime, rotation, and logging |

**A CVE on an old dependency is a triage signal, not automatic proof of exploitability in the product.** However, "not seeing code call it" is not enough to dismiss risk either: postinstall scripts run at build time; initialization code can self-execute; reflection and plugins can make reachability analysis incomplete.

### 12.2. Inspecting the Graph from Source to Final Artifact

~~~text
App
 ├─ SDK A
 │    └─ Parser C
 ├─ SDK B
 │    └─ Parser C
 └─ Build Plugin D
      └─ Native Tool E

Scope:
  - Runtime: A, B, C
  - Build: D, E (can run before deployment)
  - Artifact: inspect actual contents, not just the manifest
~~~

If A is removed, Parser C may still remain via B. If D is only excluded from the runtime image, D's code still ran in CI. Thus, when identifying a risk branch, record **which scope it exists in and what privileges it holds**.

### 12.3. SBOMs and Scanners Are Supporting Evidence

A **Software Bill of Materials (SBOM)** describes components and relationships within the scope observable by the inventory tool. **SCA** helps look up advisories and license information. Neither proves safety on its own:

- Vendored code or embedded binaries may be missed.
- Manifests may differ from final artifacts.
- Advisories may not yet exist for a hijacked package.
- A package with a CVE may not lie on an affected path, requiring contextual assessment.

Identification must combine **resolved graphs, provenance, build permissions, actual artifacts, reachable entry points, and upgradability**, not just alert line counts.

## 13. Signs of Missing Observability, Audit, and Verifiability

A design may have security controls yet lack evidence that they still operate after system upgrades. In legacy systems, instrumentation is often added for performance metrics, not designed to answer **which security decision executed when an event occurred**.

### 13.1. Identifying Observability Gaps

| Sign | Consequence | Recommended Evidence |
| --- | --- | --- |
| Logs only contain HTTP status, no action/resource/policy ID | Cannot tell if request passed object-level authorization | Structured decision logs with appropriate scope |
| Many exceptions caught and ignored | Policy/PIP failures or missing data go unseen | Reason codes, error metrics, and alerts |
| Gateway audits thoroughly, but workers log no decisions | Jobs may run under stale permissions without trace | Audit at the final enforcement/execution point |
| No policy digest/epoch | Cannot identify which rule version produced `allow` | Attach immutable policy version to decision records |
| Unknown which nodes use stale permissions/policies | Revocation may fail to cover full scope | Telemetry on active version and freshness |
| Logs include tokens, PII, or raw bodies | Observability becomes a data leak path | Redaction/allowlists, access permissions, and retention |
| No owner for alerts | Incidents are visible, yet nobody responds | Service routing, runbooks, and escalation |

Do not conclude "no logs means the request never happened." A missing trace may result from dropped telemetry or a bypass path; cross-check evidence from resource systems and other boundaries.

### 13.2. Good Evidence Without Exposing Data

An illustrative decision audit:

~~~json
{
  "decision_id": "dec-example-042",
  "trace_id": "tr-example-712",
  "action": "invoice.export",
  "resource_type": "invoice",
  "enforcement_point": "export-worker",
  "policy_id": "billing.invoice.export",
  "policy_digest": "sha256:EXAMPLE_DIGEST",
  "entitlement_revision": 83,
  "effect": "deny",
  "reason_code": "PRIVILEGE_REVOKED",
  "environment": "production"
}
~~~

The values above are hypothetical. For real subject/resource correlation, use access-controlled references and appropriate retention periods. **Do not log raw JWTs, cookies, account numbers, invoice contents, or personal data unnecessary for investigation.**

### 13.3. Metrics That Detect Divergence Between Policy and Execution

- Number of entry points in the inventory and percentage with enforcement tests.
- Percentage of decisions carrying policy digest, action, boundary, and reason.
- Frequency of evaluator/PIP errors, invalid policies, and stale entitlement caches.
- Number of nodes using policy versions outside the approved list.
- Percentage of job processing paths enforcing authorization at execution time.
- Events changing admin privileges, bypass configurations, or anomalous secret access.
- Requests violating invariants in controlled test environments, e.g., cross-tenant `allow`.

These metrics must be evaluated alongside data sources. A rising `deny` count alone does not prove the system is more secure; a vulnerability might return **HTTP 200 success** and generate no operational errors.

## 14. Evidence-Based Legacy Review Process, Not Guesswork

An effective review moves from **bounding the problem** to **verifiable findings**. Do not start with a scanning campaign and paste every alert into a backlog without context.

### 14.1. Eight-Step Process

~~~text
Define scope and protected assets
            |
            v
Security invariants + assumptions
            |
            v
Map data flows and entry points
            |
            v
Identify trust boundaries / privileged operations
            |
            v
Collect code + config + deployment evidence
            |
            v
Form hypotheses and test safely
            |
            v
Risk triage + immediate containment if required
            |
            v
Finding, owner, regression tests, review triggers
~~~

**Step 1 — Scope.** Identify services, modules, environments, users, data, and authorized test scope. Verify the actual running build/version so you do not review dead code by mistake.

**Step 2 — Write invariants and assumptions.** For example: "no cross-tenant exports," "admins require granted scope," "PDP timeout does not result in allow." Record key assumptions such as "all ingress traverses the gateway."

**Step 3 — Map entry points.** List HTTP endpoints, RPCs, webhooks, scheduled jobs, queue consumers, storage URLs, admin utilities, and data copies. Trace actual impact paths to resources.

**Step 4 — Identify where permissions are decided.** For each path, ask where the principal comes from, which action/resource is evaluated, who grants the permission, where the PEP lives, and how errors are handled.

**Step 5 — Collect evidence.** Combine source review, runtime configs, IAM/DB grants, policy artifacts, SBOMs, telemetry, and existing tests.

**Step 6 — Verify hypotheses safely.** Use synthetic accounts/tenants in staging, mocks, or isolated tests. Simulate timeouts, missing inputs, revoked permissions, queue retries, and non-gateway paths when authorized.

**Step 7 — Triage.** Prioritize by impact, exposure, reachability to assets, component privileges, compensating controls, and uncertainty. If an active data leak path exists, escalate to containment/incident response per procedure.

**Step 8 — Document findings.** Each finding includes risk path, version/scope, evidence, owner, priority, mitigations, verification tests, and review triggers.

### 14.2. Evidence Sources and Limitations

| Method | Good at Detecting | Common Limitations |
| --- | --- | --- |
| Architecture and data flow review | Trust boundaries, bypass paths, system-wide privileges | Easily misses new routes if docs are stale |
| Static analysis (SAST) | Dangerous code patterns and some data flows | False positives/negatives, hard to see runtime configuration |
| Software composition analysis (SCA) | Dependencies, advisories, and package metadata | Does not verify reachability or unknown malicious code |
| Configuration/IaC review | IAM, ingress, storage ACLs, TLS flags | Cannot see app behavior if other controls are wrong |
| Authorized DAST/API testing | Runtime endpoint behavior within test scope | Limited coverage, data, and environment |
| Unit/integration/security regression | Specific invariants in defined scenarios | Does not cover uninventoried paths |
| Audit/telemetry analysis | Anomalies and actual traffic flows | Missing logs do not prove absence of risk |
| Threat modeling | Attack possibilities from flows, actors, and boundaries | Depends on model quality and assumptions |
| Artifact/SBOM inspection | Actual components in distribution artifacts | May miss embedded binaries or dynamically loaded configs |

**Combining multiple sources** matters more than optimizing a single tool. For instance, a scanner flags an old parser module; flow review shows only that parser processes partner files; config proves the parser can receive external XML; testing confirms behavior. Thus, the team forms an assessment grounded in the actual impact path, not merely library version.

### 14.3. No Destructive Testing in Production

The goal of the identification phase is understanding the system and gathering enough evidence for decisions. Depending on authorization and environment, you can:

- Test with synthetic tenants, synthetic data, and objects containing no real data.
- Use unit/integration contract tests confirming denial, rather than creating real unauthorized access.
- Analyze `fail closed` behavior using fault/mock injection in staging.
- Use network policies and authorization configs to verify bypass paths without probing out-of-scope systems.
- When discovering severe risks in production, notify the owner/on-call and apply authorized containment procedures.

Not every vulnerability requires proving "successful exploitation" to be prioritized; doing so could increase harm to customers.

## 15. Prioritizing Risk and Writing Actionable Findings

**Security triage** should not rank issues solely by code age, issue count, or scanner score. Describe the **path from a potentially harmful actor to an asset**, along with protective conditions.

### 15.1. Evaluation Dimensions

| Dimension | Question |
| --- | --- |
| **Impact** | What scale of data exposure, integrity loss, disruption, or privilege escalation could the worst case cause? |
| **Exposure** | Is the entry point public, partner, internal, admin, or test-only? Reachable by untrusted callers? |
| **Privilege** | How broad are the affected component's DB, network, secrets, or tenant permissions? |
| **Exploit conditions** | Which prerequisites are needed, and do valid call paths/state transitions already exist? |
| **Compensating controls** | Are reliable blocking layers still effective? Can they be bypassed via another path? |
| **Detectability** | If it occurs, are logs/alerts sufficient to detect and investigate? |
| **Uncertainty** | What evidence is still missing? Would missing information change the decision? |
| **Remediation cost** | Can it be blocked immediately via config/permissions, or does it need long-term refactoring? |

A cross-tenant `allow` bug on a low-traffic public endpoint may outrank dozens of outdated packages running only in an isolated build. An overly broad admin credential can likewise be dangerous even when used infrequently.

### 15.2. Illustrative Priority Matrix

| Finding | Exposure | Potential Impact | Current Evidence | Remediation Priority |
| --- | --- | --- | --- | --- |
| API reads invoice by ID only, no tenant authz visible | Authenticated public | Cross-tenant data disclosure | Source + staging test confirmed missing control path | Urgent if production path is similar |
| Worker trusts `authorized=true` after enqueue | Internal async | Export after permission revocation | Source only, no revoke test yet | High; block or verify permissions at execution |
| Old key shared across multiple services | Internal with high privileges | Blast radius expansion on key leak | IAM and inventory confirm sharing | High; plan safe separation/rotation |
| Outdated package with advisory, test-scope only | Isolated CI | Impact depends on build conditions | Graph shows test scope, no code path observed | Triage by CI privileges and applicability |
| Missing policy version in logs | All regions | Harder incident investigation | Audit schema missing field | Should be added, priority depends on scope |

This is a **hypothetical assessment**, not an official severity rating. Organizations must apply their own criteria aligned with data classification and incident policies. Do not label an issue "Critical" simply because `grep` matched a suspicious function name.

### 15.3. Finding Template

~~~markdown
# FINDING-LEG-017: Export worker trusts permissions from stale message

Status: VALIDATION_REQUIRED
Component: invoice-export-worker
Environment: production candidate / staging test
Affected action: invoice.export
Security invariant:
  Do not export under permissions that have been revoked at execution time.

Observation:
  The worker reads message.authorized and executes without checking
  current entitlements. No evidence of infrastructure guardrails yet.

Threat path:
  User enqueues validly -> role is revoked -> worker runs old message
  -> export file may be generated under privileges no longer valid.

Evidence:
  - Code review: job consumer version R12
  - Contract test: revoke-after-enqueue missing
  - Assumption: worker only receives messages from trusted producers

Impact / uncertainty:
  Risk of sensitive data leakage; need to verify all storage access paths.

Immediate containment:
  If permissions cannot be verified, pause sensitive exports.

Recommended remediation:
  PEP at worker, trusted entitlement source, execution-time permission check,
  data scoping, and decision audit.

Verification:
  Test revoke before execution, queue retry, partitioning,
  no file created when insufficiently authorized.

Owner: Invoice Platform
Review trigger: changes to queue, policy, token lifetime, or adding regions.
~~~

**Findings must separate observations from hypotheses.** The template above does not claim production has already leaked data, because actual guardrails still need verification. If tests or telemetry show unauthorized exports have occurred, the status and incident workflow must be escalated accordingly.

## 16. Case Study: Single-Tenant Monolith Expanded into Multi-Tenant SaaS

### 16.1. Context

An accounting application running for 8 years originally gave each customer a dedicated instance and separate database. After transitioning to a SaaS model, multiple tenants share the same database. The team added `tenant_id` to a few tables and verified JWTs at the gateway; many legacy paths still use object IDs directly.

Current architecture:

~~~text
 [Browser / Partner]
         |
         v
  [API Gateway]
         |
         +---> [Invoice API] -------> [Shared Invoices DB]
         |           |
         |           +---> [Legacy Report Module]
         |                         |
         |                         v
         |                     [Export Queue]
         |                         |
         |                         v
         +------------------> [Export Worker] ---> [Object Store]
         |
         +---> [Support Admin] ------------------> [Shared DB]
~~~

**Security goal:** tenant A users cannot read, modify, or export tenant B data. The `invoice.export` permission can be revoked; export operations must preserve invariants even when executed asynchronously.

### 16.2. Assumptions at Risk of Having Expired

| Historical Assumption | Why It May Be Wrong | Evidence to Collect |
| --- | --- | --- |
| "Each database holds only one tenant" | Now using shared database | Schema, DB grants, queries, and tenant conditions |
| "Gateway is the only entry point" | Partners, admins, and workers have separate paths | Ingress inventory, internal routes, and job topology |
| "Roles in JWT always reflect permissions" | Roles may be revoked before token expiry | Revocation contract, caches, and worker checks |
| "Every export is authorized by the API" | Report module or worker may bypass | Flow traces, consumer code, storage permissions |
| "Admins need to view all tenants" | Unrestricted by ticket, scope, and duration | Support workflows, IAM, audit, and approvals |
| "Export files are only readable by creator" | Object ACLs/URLs may be overly broad | Bucket policies, URL TTL, object key mapping |

### 16.3. Signals from Source Code

Invoice reading module:

~~~typescript
// Hypothetical legacy code illustrating a warning sign.
async function loadInvoice(id: string) {
  return invoiceRepository.findById(id);
}
~~~

Report module:

~~~typescript
// Request data does not prove permission to expand tenant scope.
async function queueExport(req: Request) {
  await exportQueue.send({
    tenantId: req.query.tenantId,
    invoiceIds: req.body.invoiceIds,
    authorized: true
  });
}
~~~

Worker:

~~~typescript
// Red flag: trusting a flag created earlier as perpetual authorization.
async function handleExport(message: ExportMessage) {
  if (!message.authorized) return;
  const invoices = await invoiceRepository.loadMany(message.invoiceIds);
  await objectStorage.writeCsv(invoices);
}
~~~

Do not call these snippets sufficient proof about the entire system without knowing middleware, database RLS, queue signatures, storage ACLs, and infrastructure. Yet they establish **three clear hypotheses to test**: missing tenant scope, trusting client/queue permissions, and an export path lacking execution-time decisions.

### 16.4. Risk Path Map

~~~text
User tenant A
   |
   +--> /invoices/{id} ----> shared DB
   |       (tenant B id?)
   |
   +--> /reports/export --> Queue --> Worker --> Object Store
   |                                     |
   |                               uses role at T1?
   |
   +--> support route ----> DB (over-privileged account?)
~~~

Questions to answer:

1. When passing a tenant B invoice ID from user A in a **test environment**, does the API deny before returning data?
2. Does the report path bind invoice IDs to the tenant from a **trusted principal**?
3. If `invoice.export` is revoked between enqueue and execution, does the worker re-check?
4. Through which URLs or service accounts can generated export files be read?
5. Can RLS or database grants block paths lacking application-layer checks?
6. Does the support route enforce justification, scope, duration, and auditing for cross-tenant access?

### 16.5. Review Conclusions by Evidence Level

| Component | Observation | Status | Next Action |
| --- | --- | --- | --- |
| `loadInvoice(id)` | No tenant filter visible in function | Signal | Check callers, RLS, and run negative tests |
| `queueExport(req)` | Tenant taken from request; self-asserted auth flag | Strong signal | Trace principal and permissions across API + worker |
| `handleExport` | No entitlement check visible at execution | Supported finding if no other guardrails exist | Test revoke-after-enqueue, assess permission source |
| Object store | ACL/URL policy not yet observed | Unknown | Review IAM, pre-signed URLs, download permissions |
| Support route | Has direct DB access | Signal | Verify scope, reason, TTL, and audit |

**Do not mark the whole system "exploited" from a few source snippets**, nor delay protecting an obviously high-risk path. If required evidence for a mandatory invariant is missing, new deployment gates must stay **PENDING/BLOCKED** until verification is complete.

### 16.6. Prioritizing Mitigations Without Immediate Rewrite

- Constrain API/reporting by tenant and action at enforcement points; enforce at the database where appropriate.
- Require the export worker to authenticate message origin and verify current permissions at execution time.
- Reduce worker and object storage IAM privileges, apply short-lived URLs and clear scopes.
- Add negative tests for cross-tenant access, retries, token revocation, and missing context.
- Add decision audits, policy versioning, and metrics detecting workers acting on stale state.
- Lock down unused routes, disable default credentials, and restrict admin paths.
- Once baselines and protective controls are in place, decide whether to split modules or migrate data incrementally.

Replacing a monolith with microservices **does not automatically fix BOLA, broad privileges, or secret management**. A sound refactoring transfers invariants and test evidence into the new architecture instead of copying legacy assumptions across multiple services.

## 17. From Findings to a Controlled Refactoring Roadmap

Risk identification is an input to refactoring, not a license to modify every module simultaneously. Legacy systems often lack tests, have undocumented consumers, and depend on old behaviors; abrupt changes can **remove working protection layers** or expose data during migration.

### 17.1. Three Intervention Levels

| Level | Examples | When to Use | What to Verify |
| --- | --- | --- | --- |
| **Immediate containment** | Block data-leaking routes, tighten IAM, disable leaked credentials, halt unauthz exports | High-risk paths or incident indicators | No invariant-violating paths remain; operational recovery path exists |
| **Add protection & tests** | Worker PEP, tenant-scoped queries, policy bundles, audit, regression tests | Need to keep system running and reduce risk incrementally | Cover all entry points, PDP failures, caches, and admin privileges |
| **Structural refactoring** | Split functions, change identity propagation, swap SDKs, split DBs/tenants | Architectural debt makes controls hard to sustain | Before/after comparison, data/permission migration, canary, and rollback |

The three levels need not follow a rigid sequence: an actively exploited vulnerability may require immediate containment; an unused module can be removed outright. What matters is that **each step has invariants, tests, owners, and a failure plan**.

### 17.2. Conditional Safe Strangler Pattern

The **strangler pattern** incrementally shifts functionality from the legacy system to new components through a controlled routing layer. The goal is reducing big-bang change, at the risk of two execution paths enforcing different policies.

~~~text
                   [Gateway / Router]
                          |
                  +-------+-------+
                  |               |
                  v               v
             [Legacy path]    [New path]
                  |               |
              Legacy PEP       New PEP
                  |               |
                  +-------+-------+
                          |
                   [Protected data]
~~~

Verify that:

1. Legacy and new paths uphold the same tenant/action/resource invariants.
2. The router does not allow clients to pick the weaker version to bypass policy.
3. Write paths use appropriate contracts and concurrency handling, avoiding policy-violating double-writes.
4. Logging can distinguish results/versions per path.
5. If one path fails, fallback does not automatically route requests to a weaker path.
6. Once the old path is retired, legacy database/storage privileges and routes are genuinely revoked.

**Do not consider "routing 95% of traffic to the new version" safe** if the remaining 5% can still be exploited. For critical security flaws, block the weak path across the entire scope before prolonged canaries.

### 17.3. Characterization Tests vs. Security Regression Tests

**Characterization tests** record existing behavior to avoid regressions when modifying legacy code. However, if current behavior allows cross-tenant access, "recording behavior" tests must never turn a vulnerability into a preserved requirement.

Distinguish:

| Test Type | Purpose | When Insecure Behavior Is Found |
| --- | --- | --- |
| Characterization | Understand legacy outputs, errors, and contracts | Flag incorrect behavior; do not legitimize as acceptance criteria |
| Security invariant | Prove boundaries are not violated | Require deny/block outcome |
| Compatibility | Verify legitimate consumers still function | Update consumers, adapters, or migrations as needed |
| Fault injection | Observe behavior when dependencies fail | Prevent errors from turning into grants |
| Data migration validation | Check permissions and integrity during data transfer | Block if rows lose tenant/owner or get wrong ACLs |

A good test suite **preserves legitimate functionality while changing inherently insecure behavior**. That is the difference between structural cleanup and secure refactoring.

### 17.4. Controlling Changes Without Creating New Bypasses

For example, when upgrading an app to multi-tenancy:

- Derive tenant context from a trusted principal and bind it in queries/mutations.
- Do not grant broad database privileges to a new service just to "run migrations."
- For migrated data, verify record counts, tenant mappings, owners, ACLs, and secret states.
- Avoid falling back to unfiltered queries when the new schema is not ready.
- If the data schema does not yet satisfy invariants, prefer **blocking risky operations** rather than guessing the tenant.
- Clean up old routes, accounts, and feature flags when the transition finishes.

A safe refactoring path may be longer than a "quick rewrite," but it reduces the likelihood of introducing new risks during transition.

## 18. Handling False Positives, False Negatives, and Evidence Gaps

Part of identification skill is **not overclaiming**, while also not dismissing signals just because scanners produce noise.

### 18.1. Potential False Positives

- Static scanner flags `eval` in test code with no production execution path; verify build/scope before assigning runtime risk.
- HTTP in a health check used only inside a managed encrypted channel; inspect topology and trust boundaries.
- Query by ID only, yet reliable database RLS genuinely blocks cross-tenant access; verify session context, DB roles, and bypass capabilities.
- A password-looking string in a test fixture is not a production secret; still verify it does not accidentally match a real credential.
- Dependency has an advisory, yet the package is absent from the affected artifact; inspect build scopes, native code, and install scripts.

### 18.2. False Negatives to Watch Out For

- Scanners miss issues because permission logic lives in stored procedures or dynamic queries.
- API source has proper middleware, yet object storage URLs have uncontrolled read access.
- Unit tests pass, yet a new worker operates via a message queue lacking coverage.
- All packages are up to date, yet CI jobs run with unrestricted secrets and egress.
- Tokens are properly signed, yet roles inside tokens were revoked; current entitlements are not checked.
- Network policies block internet ingress, yet a compromised internal workload can call services with broad privileges.

### 18.3. Documenting Uncertainty Helpfully

Instead of:

> "Could be hacked because of old code, severity Critical."

Write:

> "Handler `GET /invoices/{id}` loads objects by ID and no tenant check is visible within the reviewed source scope. Production RLS and DB permissions are not yet verified. Absent another blocking layer, an authenticated caller could access out-of-tenant invoices. Need DB role review and cross-tenant negative tests before expanding traffic."

This record makes clear to the owner **what was observed**, **what remains unknown**, and **which verification is required**. Do not use ambiguity to delay verification; equally, do not report an unverified incident as already occurring.

## 19. Checklist for Identifying Insecure Legacy Design

### 19.1. Scope and Boundaries

- [ ] Identified critical assets, data classifications, users, workloads, and business actions.
- [ ] Verified actual running code/config/artifact versions.
- [ ] Built data-flow diagrams covering APIs, RPCs, queues, admin tools, caches, indexes, object stores, and backups.
- [ ] Every trust boundary has clear data sources, identities, and enforcement points.
- [ ] Recorded which assumptions still hold and which lack evidence.
- [ ] Defined authorized testing scope, synthetic data, and incident reporting procedures.

### 19.2. Authorization and Privileges

- [ ] Do not equate authentication with action/object authorization.
- [ ] Tested permissions on resource IDs and list/search/export endpoints.
- [ ] Do not use client-asserted tenant, owner, role, or `isAdmin` as authorization proof.
- [ ] Workers, batch jobs, support/admin tools, and storage enforce equivalent controls without bypass paths.
- [ ] Service accounts, DB grants, IAM, and CI permissions reviewed against least privilege.
- [ ] Policy exists for break-glass: subject, purpose, scope, TTL, audit, and revocation.
- [ ] Verified caches and tokens against privilege revocation contracts.

### 19.3. Input, Cryptography, and Data

- [ ] Traced untrusted inputs to SQL/command/file parser/HTTP fetch and related sinks.
- [ ] Schema validation, resource limits, and context-aware output encoding in place.
- [ ] Credentials/secrets not hard-coded, exposed in logs, or over-privileged.
- [ ] Crypto/TLS/credential lifecycles have owners and verifiable rotation/migration plans.
- [ ] PII constrained by purpose, access control, retention, and export paths.
- [ ] Log/cache/search/analytics/backup copies do not become weaker read paths than the primary store.

### 19.4. Defense and Operations

- [ ] Deny/restricted handling exists for PDP, config, entitlement, and policy artifact errors.
- [ ] No automatic fallback to `allow` on timeouts, missing tenant, or stale caches.
- [ ] Appropriate dependency/build/runtime inventory and provenance/install-script controls exist.
- [ ] Evaluated unused admin/debug/legacy endpoints.
- [ ] Audit records action, enforcement point, policy version, and reason without unnecessary secrets.
- [ ] Findings include scope, evidence, unknowns, impact, owner, and verification tests.
- [ ] Release gates/containment exist for critical vulnerabilities prior to long-term refactoring.
- [ ] Passing functional tests is not treated as proof that security invariants hold.

## 20. Practical Exercises

### Exercise A — Spotting Red Flags Without Jumping to Conclusions

Given the illustrative snippet:

~~~typescript
async function getCustomer(req: Request) {
  const user = await authenticate(req);
  if (!user) throw unauthorized();

  return customerRepository.findById(req.params.customerId);
}
~~~

Tasks:

1. Point out **two warning signs** that could violate object-level authorization.
2. Why is this code snippet **insufficient** to conclude production allows cross-tenant reads?
3. Which middleware, RLS, DB roles, and trust boundaries must be checked?
4. Propose a negative test using **synthetic data** to verify the tenant invariant.
5. Write a finding with three sections: **Observed / Unknown / Next verification**.

**Passing criterion:** do not claim "data has been leaked" from a single function alone, yet pinpoint the missing control path needing investigation.

### Exercise B — Checking Permissions After Offloading to a Worker

A legacy system authenticates the user at the API and enqueues a message:

~~~json
{
  "user_id": "u-test-5",
  "tenant_id": "tenant-A",
  "action": "invoice.export",
  "authorized": true,
  "invoice_ids": ["inv-101", "inv-102"]
}
~~~

The worker processes the message 20 minutes later using a service account permitted to read all invoices and write files to a shared bucket.

Tasks:

1. Draw the path from caller to exported file.
2. List at least four assumptions that may be false.
3. Analyze the risk if the user's permission is revoked during the 20-minute wait.
4. Specify appropriate PEPs at the API, worker, and storage layers.
5. Propose execution-time tenant and permission checks where errors fail closed.
6. Design tests for message replay and PDP timeout.

**Hint:** a message with `authorized=true` is not proof of continuing permission. Revocation consistency must align with product requirements.

### Exercise C — Assessing Legacy Accounts and Dependencies

A scheduled reporting job shares the same service account as the web application. The account can `SELECT` all tables, write to a bucket, modify IAM, and read secrets. CI uses an unversioned plugin with an install hook that accesses the network.

Complete the table:

| Item | What to Observe | Risk | Short-Term Control | Completion Evidence |
| --- | --- | --- | --- | --- |
| Service account | ... | ... | ... | ... |
| Database access | ... | ... | ... | ... |
| Object storage | ... | ... | ... | ... |
| CI plugin | ... | ... | ... | ... |

Separate what is **verified** from what **needs further investigation**. Propose least-privilege permissions for the reporting job without breaking legitimate migration tasks.

### Exercise D — Prioritizing Among Five Findings

Suppose a system has:

1. A public API showing signs of missing tenant authorization on an invoice read route.
2. An old parser dependency with an advisory, only inside an isolated test scope.
3. Production secrets appearing in logs readable by many people.
4. An unused admin endpoint still deployed with high privileges.
5. A dashboard omitting policy digests in decision audits.

Rank **investigation and containment priorities** based on exposure, impact, privileges, evidence, and uncertainty. Do not sort solely by CVE count. Identify which items require immediate action before a refactoring plan, and what follow-up questions are needed before concluding.

### Exercise E — Planning a Safe Refactor for a Monolith

A monolith that originally served one tenant now runs a shared database. The team wants to split it into `Customer Service` and `Billing Service` over two months while keeping file export operational.

Build a three-phase plan:

- **Baseline:** assets, trust boundaries, IAM, tenant invariants, tests, logs, and stored data.
- **Protect:** narrow privileges, tenant-scoped queries, worker PEP, error handling, and containment.
- **Migrate:** canary routing, policy version alignment, data migration, dual-path verification, and retiring old privileges/routes.

Propose at least four release gates; ensure an older version cannot be used for rollback if it reopens cross-tenant bugs.

### Exercise F — Validating a Scanner Conclusion

A scanner reports: "Outdated XML library has a high-severity advisory," but build docs state the library is used only in a test plugin. The development team proposes closing the finding immediately.

Explain:

1. Why **test scope** can reduce production risk yet is insufficient to declare safety?
2. How should plugins, install scripts, CI secrets, network egress, and final artifacts be checked?
3. Under what conditions is it justified to lower priority or close the finding?
4. When is it still necessary to update, replace, or isolate the dependency?

**Passing criterion:** base decisions on actual scope, execution, and privileges—not merely the "dev dependency" label.

## 21. Summary

Identifying insecure legacy design is the work of **recovering and re-verifying a system's security assumptions**. Dangerous signs rarely lie in a single outdated syntax construct, but rather in the seams between components: principals trusted from headers, resources loaded purely by ID, jobs running on stale permissions, overly broad service account privileges, data copied into logs, dependencies installed with build privileges, or fallbacks turning errors into allows.

An effective process starts with **assets and invariants**, moves to mapping data flows and trust boundaries, traces entry points to impact, gathers **source/config/runtime evidence**, verifies safely with authorized test data, triages risk, and records accountable findings. **A red flag is not a confirmed incident by itself; neither is an absence of alerts proof of safety.**

During remediation, prioritize **closing dangerous attack paths, bounding privileges, and building invariant tests** before making major structural changes. A sound migration not only keeps the application running, but keeps every enforcement point bound to the same principles: **secure defaults, least privilege, defense in depth, and never executing sensitive actions when authorization cannot be verified**.

Before every refactoring decision, ask: **"If a historical assumption is already wrong, what paths could a caller take to touch unauthorized data or privileges, and what evidence proves we blocked those paths?"** That is the starting point for evolving legacy systems securely, verifiably, and sustainably.
