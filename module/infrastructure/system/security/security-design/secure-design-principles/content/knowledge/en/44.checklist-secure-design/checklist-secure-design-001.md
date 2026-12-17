# Security by Design Checklist: Verifying Secure Design Before Building and Releasing

## 1. Objective: Use the checklist to make decisions, not just to check boxes

A system can have TLS, login, and database encryption and still leak data if a worker reads across tenants, an API lacks object authorization, a recovery path reopens revoked permissions, or a Policy Service error causes the application to grant access automatically. **Security by design** requires embedding security invariants, trust boundaries, attack-surface reduction plans, and verification evidence into architectural decisions **before implementation**, rather than bolting on tools after an incident is discovered.

The lesson **“Security by Design Checklist”** belongs to the chapter **Checklist secure design** of the module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. This is a practical synthesis document that applies the core principles across the module:

- **Least privilege:** each principal may only perform the necessary actions on the right resources and for the right duration.
- **Secure by default:** without a grant, or with an unknown state or a new route, access is not automatically permitted.
- **Defense in depth:** multiple controls across different layers reduce impact when one layer fails or is bypassed.
- **Fail secure:** failures in authentication, policy, KMS, audit, or dependencies do not turn into false PERMIT/PAID/COMPLETED outcomes.
- **Trust boundaries:** identity, data, calls, and results must be verified when crossing boundaries.
- **Attack-surface reduction:** remove unnecessary permissions, routes, APIs, secrets, feature flags, and data access paths.

**The goal of the checklist** is not to achieve “100% green boxes.” It helps architects, engineers, Security, SRE, and product owners know **what has been proven, what is missing, which risks must block release, and who must address them**.

### Learning outcomes

After this lesson, learners can:

1. Use the checklist across design, implementation, verification, release, and operations phases.
2. Select controls suited to the assets, objectives, and threat model instead of applying the same template to every system.
3. Record evidence, risk severity, owner, remediation deadline, and N/A/UNKNOWN statuses transparently.
4. Identify **hard gates** that cannot be compensated by an overall percentage or arbitrary exceptions.
5. Review APIs, microservices, storage, secrets, backups, and background jobs across both synchronous and asynchronous paths.
6. Apply a multi-tenant case study to make an evidence-based release decision.

## 2. Which changes does the checklist apply to?

The checklist is most useful at **points where trust or access capabilities change**:

| Change | Reason to review |
| --- | --- |
| New API/GraphQL/gRPC | Adds entrypoints, actions, data fields, and permissions |
| Using an external identity provider | Trusts issuer, token, keys, session, revocation |
| Adding a background worker or queue | Creates an execution path bypassing request context |
| Moving data to cache/search/warehouse | Data replication and policy enforcement |
| Export, download, file upload | Creates files/capabilities with independent lifecycles |
| Integrating vendor/payment/notification | Adds trust boundaries and uncertain outcomes |
| Adding secrets or encryption keys | Grant lifecycle, rotation, logging, and recovery |
| Creating admin/JIT/break-glass roles | Increases blast radius and audit requirements |
| Changing IAM, RLS, network policy | Changes **effective permissions** |
| Changing backup/DR/retention/deletion | Can resurrect deleted data or revoked permissions |
| Creating fallback/timeout/circuit breaker | Easily degrades into fail-open or false success |
| Deploying to a new region/tenant class | Different trust anchors, laws, data residency, and policies |

**Not every project needs to answer every question the same way.** A public marketing page has no invoice authorization problem, yet it still needs input, dependency, supply chain, availability, and public classification controls. A payment, healthcare, or multi-tenant system requires deeper verification.

## 3. Rules for using the checklist and status definitions

Each checklist line should be recorded as **a scoped requirement with an outcome**, not just a tick mark.

| Status | Meaning | Counted as passing? |
| --- | --- | --- |
| **VERIFIED_PASS** | Valid control and evidence exist within the stated scope | Yes, within the verified scope |
| **VERIFIED_FAIL** | Evidence shows a security invariant is not upheld | No |
| **NOT_VERIFIED** | Control is designed/implemented but not sufficiently tested | No |
| **UNKNOWN** | Missing inventory/owner/data/execution path | No |
| **EVIDENCE_STALE** | Evidence is no longer reliable after changes or policy expiration | No |
| **NOT_APPLICABLE** | Not applicable, with rationale and appropriate reviewer | Excluded from the denominator per policy |
| **APPROVED_EXCEPTION** | Exception with owner, approval, expiration, and compensating controls | Reported separately, never silently added to pass |

### Record for each question

~~~yaml
check_id: "AUTHZ-007"
requirement: "Every export worker must check permissions against the current actor and tenant"
scope:
  environment: "production"
  components: ["export-api", "export-worker", "download-api"]
risk: "critical"
owner: "Billing Platform"
status: "NOT_VERIFIED"
evidence_refs: []
finding_ref: "SEC-EXAMPLE-104"
next_action: "Run revoke-after-enqueue integration test"
due: "before-production-release"
reviewed_at: null
~~~

This is metadata example data, **not a real result**. A `VERIFIED_PASS` status written in YAML does not prove a control works: there must be an evidence source, code/policy version, environment, and timestamp.

### Evaluation rules

1. Lock the denominator to the control requirements/entrypoints **actually in-scope** before calculating.
2. `UNKNOWN`/`NOT_VERIFIED` must not be turned into `N/A` to inflate the score.
3. Distinguish an approved design from tested execution.
4. “Has a tool/config” does not equal “correct behavior has been proven.”
5. Link every failure to a finding, risk owner, and closure criteria.
6. State clearly which conditions **block release**; do not use an average score to hide failures.

## 4. Operating the checklist across the development lifecycle

~~~mermaid
flowchart TD
    A["Requirements + data classification"] --> B["Assets, trust boundaries, threat model"]
    B --> C["Security invariants + alternatives"]
    C --> D["Design decision + risk review"]
    D --> E["Implementation with secure defaults"]
    E --> F["Negative, fault and integration tests"]
    F --> G{"Critical gates pass?"}
    G -->|"No / Unknown"| H["Block, remediate, retest"]
    H --> F
    G -->|"Yes"| I["Canary and controlled release"]
    I --> J["Runtime monitoring, audit and recovery exercises"]
    J --> K{"New threat, drift or architecture change?"}
    K -->|"Yes"| B
~~~

| Stage | Primary accountable owner | Expected outcome |
| --- | --- | --- |
| Pre-design | Product/Tech Lead/Data Owner | Scope, data, compliance assumptions |
| Design review | Architect/Security/Platform | Threats, invariants, options, SDDR/ADR |
| Pre-merge | Implementer/Reviewer | Policy, tests, code and IaC diff review |
| Pre-release | QA/Security/SRE/Release Owner | Runtime evidence, blocking findings, and release decision |
| Post-deploy | SRE/Security/Service Owner | Canary, telemetry, anomaly detection, audit |
| Periodic / on scope change | Risk Owner and owners | Review expired evidence, exceptions, DR, IAM drift |

**Do not hand the checklist solely to Security to “fill out at the end of the sprint.”** Security by design is a shared responsibility of product and engineering; risk approvers must hold appropriate authority.

## 5. Checklist 1 — Lock down business objective, scope, and data classification

- [ ] **SCOP-01:** Clear description of functional objective, user actions, and business outcomes.
- [ ] **SCOP-02:** List of environments/regions/tenant classes and versions to be deployed.
- [ ] **SCOP-03:** Identify data assets, owners, and data classes (public/internal/confidential/restricted per organizational policy).
- [ ] **SCOP-04:** Identify confidentiality, integrity, availability, recoverability, and audit requirements to protect.
- [ ] **SCOP-05:** Distinguish real customer data, test data, system secrets, and sensitive metadata.
- [ ] **SCOP-06:** Identify data residency, retention, deletion, and regulatory/contractual requirements where applicable.
- [ ] **SCOP-07:** Explicit in-scope and out-of-scope lists with accountable owners.
- [ ] **SCOP-08:** Document explicit assumptions; critical assumptions have verification methods and re-review triggers.
- [ ] **SCOP-09:** Specify which operations prioritize availability and which may never relax security controls.
- [ ] **SCOP-10:** Classification exists for public endpoints/data; never default private/unknown to public on error.

### Suggested evidence

Data catalog/lineage, product requirements, privacy review, service ownership record, data processing location contracts, and decision records. **Do not claim specific applicable laws** without confirming jurisdictions, data, and organizational obligations.

### Failure example

An application encrypts its primary database, but a batch export writes PII to an unclassified bucket. **SCOP-03/06 fail** because the asset scope omitted a critical data copy.

## 6. Checklist 2 — Asset inventory and attack-surface reduction

- [ ] **ASSET-01:** Inventory API routes, admin routes, CLI, jobs, queues, webhooks, service identities, and external connections.
- [ ] **ASSET-02:** Reconcile IaC/OpenAPI declarations with runtime routes/instances/grants where appropriate.
- [ ] **ASSET-03:** Detect shadow/legacy endpoints and runtime-only resources; do not exclude them from the denominator due to missing owners.
- [ ] **ASSET-04:** Remove unnecessary methods/features/plugins/accounts/ports/permissions.
- [ ] **ASSET-05:** Debug, diagnostic, internal admin, and test hooks have classification and exposure policies.
- [ ] **ASSET-06:** Use deny-all/closed-network defaults, then open only necessary paths with deployment verification.
- [ ] **ASSET-07:** External-facing interfaces do not unnecessarily expose schemas, stack traces, versions, or sensitive metadata.
- [ ] **ASSET-08:** Retired assets have a decommission plan for secrets, network rules, storage, and backups.
- [ ] **ASSET-09:** Dependency graph includes failure/canary/DR paths outside the main API path.
- [ ] **ASSET-10:** Inventory has owners, and unknown/unowned states have remediation deadlines.

### Suggested evidence

Service catalog reconciled against runtime discovery, IaC drift report, API contract diff, network flow/route registrations, IAM principals, and data lineage. A list covering only machines **with an agent installed** risks missing the exact assets that need discovery.

## 7. Checklist 3 — Threat modeling and trust boundaries

- [ ] **THR-01:** Data-flow diagram includes client, ingress, API, DB, cache, queue, worker, storage, IdP, KMS, and vendors if present.
- [ ] **THR-02:** Mark trust boundaries; input sources before/after boundaries are classified.
- [ ] **THR-03:** Enumerate legitimate actors, internal attackers, compromised principals, and limited-privilege attackers.
- [ ] **THR-04:** Create concrete threat scenarios by asset, entry point, attack path, and impact.
- [ ] **THR-05:** Consider identity spoofing, tampering, information disclosure, abuse/DoS, privilege escalation, repudiation, and business logic.
- [ ] **THR-06:** Consider cross-tenant, cross-region, admin tooling, async replay, and backup/DR; not just happy-path REST.
- [ ] **THR-07:** Every significant threat maps to a control objective or authorized risk acceptance.
- [ ] **THR-08:** Identify fragile assumptions: trust anchors, token forwarding, policy freshness, queue provenance.
- [ ] **THR-09:** Assess impact when **one defense layer is bypassed**, including blast radius.
- [ ] **THR-10:** Threat model review triggers exist when changing data flows, IAM, vendors, tenant model, or after incidents.

### Good scenario template

~~~text
Asset: invoice export containing PII
Attacker: authenticated viewer of tenant A
Entry: POST /tenant/A/exports + async job worker
Attack: submit invoice ID belonging to tenant B
Trust boundary: client/queue -> server-owned tenant/resource scope
Impact: cross-tenant disclosure
Invariant: export must not include B's invoice
Control: API + worker PEP; tenant-scoped DB role/query
Negative test: A requests B, no B data or artifact and audit denial
~~~

Simply saying “there might be hackers” is insufficient to identify enforcement points or write tests.

## 8. Checklist 4 — Security invariants and design decisions

- [ ] **DES-01:** Every critical security objective has a “must always hold” invariant.
- [ ] **DES-02:** Invariants specify actor, action, resource, context, and source trust level.
- [ ] **DES-03:** Clear Policy Enforcement Point (PEP), Policy Decision Point (PDP), and owner.
- [ ] **DES-04:** Document at least the viable alternatives, including the current option and trade-offs.
- [ ] **DES-05:** Immutable hard gates precede scoring/cost/performance comparisons.
- [ ] **DES-06:** Decisions include rationale, scope, assumptions, consequences, rollback, and recovery.
- [ ] **DES-07:** Residual risks have an owner, mitigation, due date, and authorized approval if required.
- [ ] **DES-08:** Record decision ID/version, status (`PROPOSED`/`ACCEPTED`/`SUPERSEDED`), and review triggers.
- [ ] **DES-09:** Public/optional features have explicit policy, not “public because no rule exists.”
- [ ] **DES-10:** Each invariant has a runtime testing method, not just code review.

**Evidence:** SDDR/ADR, decision review sign-off, threat-control-test matrix, review comments, and approved risk register. An approved design does **not** replace real implementation evidence.

## 9. Checklist 5 — Identity and authentication

- [ ] **IDN-01:** Users, services, workloads, automation, and human admins are distinguished as principals.
- [ ] **IDN-02:** Access tokens/sessions have signature/issuer/audience/expiry/nbf/algorithm verified against trusted configuration.
- [ ] **IDN-03:** Do not confuse ID tokens, access tokens, API keys, and capabilities serving different purposes.
- [ ] **IDN-04:** Internal service calls are not trusted by default solely because they reside in the VPC/cluster.
- [ ] **IDN-05:** Gateway-forwarded identity headers are protected against client spoofing and alternate routes.
- [ ] **IDN-06:** Session/refresh/logout/revocation validity policies match data sensitivity.
- [ ] **IDN-07:** High-risk actions require step-up assurance/MFA when threat model and policy demand it.
- [ ] **IDN-08:** Workload credentials have audience, scope, and TTL; avoid long-lived shared static credentials.
- [ ] **IDN-09:** Disabled/suspended/revoked principals do not retain permissions from stale caches/default roles.
- [ ] **IDN-10:** Credentials do not appear in URLs, logs, traces, errors, metric labels, or test artifacts.
- [ ] **IDN-11:** Changes to trust anchors, signing keys, issuers, and identity providers have a migration/revocation plan.
- [ ] **IDN-12:** When IdP/verification service fails, do not fall back to accepting unverified tokens.

### Representative tests

Wrong issuer, wrong audience, invalid signature, expired token, spoofed identity header, suspended member, and service token calling the wrong audience. **Successful authentication does not grant permission to any object.**

## 10. Checklist 6 — Authorization and tenant isolation

- [ ] **AUTHZ-01:** Authorization follows principal–action–resource–tenant–context, not login alone.
- [ ] **AUTHZ-02:** Without a matching grant, DENY; unknown role/tenant/policy is not Viewer or public.
- [ ] **AUTHZ-03:** Object-level authorization is enforced for read, write, delete, and export.
- [ ] **AUTHZ-04:** Function-level/field-level authorization is enforced for admin, workflow, and sensitive fields.
- [ ] **AUTHZ-05:** Tenant ID and owner ID come from authoritative server/data sources; never trust body/query/header.
- [ ] **AUTHZ-06:** Resource actually belongs to the tenant, verified at read/write time.
- [ ] **AUTHZ-07:** List/search/filter/count/GraphQL nested resolvers do not leak out-of-scope data.
- [ ] **AUTHZ-08:** Background workers and queue consumers do not bypass user/business permissions.
- [ ] **AUTHZ-09:** Revocation is handled when a job is enqueued but not yet executed/downloaded.
- [ ] **AUTHZ-10:** Cached decisions bind actor/action/resource/tenant/policy and freshness.
- [ ] **AUTHZ-11:** No unbounded test/admin/debug bypasses; break-glass follows JIT/approval/audit/TTL.
- [ ] **AUTHZ-12:** Authorization outcome `DENY` is distinct from dependency `UNAVAILABLE`; never auto-PERMIT on PDP failure.
- [ ] **AUTHZ-13:** Role/grant inheritance and explicit deny have consistent semantics across every PEP.
- [ ] **AUTHZ-14:** TOCTOU between policy check and commit has appropriate transaction/version/recheck controls.

### Hard gate

**A single negative test showing a tenant A actor reading tenant B data or a Viewer invoking an admin action is a blocker**, even if overall coverage remains very high.

## 11. Checklist 7 — Least privilege and separation of duties

- [ ] **PRIV-01:** Each app, worker, pipeline, and operator has a distinct identity/scope matching its needs.
- [ ] **PRIV-02:** Runtime IAM/DB/storage grants are compared against desired policy and tested for effective permissions.
- [ ] **PRIV-03:** Do not use superuser/owner/BYPASSRLS roles for normal application paths.
- [ ] **PRIV-04:** Resource policies, trust relationships, role inheritance, and impersonation are evaluated alongside IAM.
- [ ] **PRIV-05:** Do not grant wildcard Read/Write/Delete/Decrypt/Sign if the use case does not require it.
- [ ] **PRIV-06:** Secret access is scoped by action, version, workload, environment, tenant, and duration where supported.
- [ ] **PRIV-07:** CI build identities cannot read runtime secrets; deploy identities are not automatically DB admins.
- [ ] **PRIV-08:** Role granting, policy modification, audit deletion, and normal operations are appropriately separated.
- [ ] **PRIV-09:** Maker-checker/approver segregation is enforced in high-risk workflows.
- [ ] **PRIV-10:** Temporary permissions auto-expire, are audited, and undergo post-review; emergency rights must not persist post-incident.
- [ ] **PRIV-11:** Offboarding/decommissioning exists for unused accounts, tokens, and service principals.
- [ ] **PRIV-12:** If an identity is compromised, blast radius is bounded and the identity can be revoked.

### Do not confuse “few roles” with least privilege

A single role reading all tenants has few roles in count yet holds **excessive permissions**. Effective actions × resources × principals must be evaluated, including indirect permissions via trust relationships.

## 12. Checklist 8 — Secure defaults, configuration, and change governance

- [ ] **DEF-01:** New routes without an action/policy mapping are blocked or fail CI.
- [ ] **DEF-02:** New buckets, DB tables, message topics, and services default to private/deny as needed.
- [ ] **DEF-03:** Missing config does not enable debug mode, trust-all TLS, allow-all CORS, or authentication bypass.
- [ ] **DEF-04:** Security feature flags have an owner, scope, expiry, review, and audit on change.
- [ ] **DEF-05:** Default role for new users has no administrative or sensitive export rights.
- [ ] **DEF-06:** New tenants do not automatically inherit data, cache, keys, or grants of other tenants.
- [ ] **DEF-07:** Production configuration does not rely on secrets/magic values hardcoded in source.
- [ ] **DEF-08:** Changes to IAM, firewall, KMS, audit retention, and policy require risk-appropriate approval.
- [ ] **DEF-09:** Runtime drift detection and reconciliation against IaC/policy-as-code exist.
- [ ] **DEF-10:** Do not roll back to a fail-open state when a new config causes an availability issue.

**Check question:** if a policy file is missing or configuration resets, does the system deny insufficiently trusted actions or accidentally open all permissions?

## 13. Checklist 9 — Defense in depth and independence of protection layers

- [ ] **DEPTH-01:** Define controls across input, use case, data, identity, storage, and operations layers.
- [ ] **DEPTH-02:** Do not treat the API gateway as the sole authorization point when worker/CLI/direct service access exists.
- [ ] **DEPTH-03:** Additional controls remain effective if a prior layer is bypassed, rather than just calling the same fragile function again.
- [ ] **DEPTH-04:** Database/network/storage IAM independently constrains a compromised workload.
- [ ] **DEPTH-05:** Security decisions use compatible authoritative sources and policies to avoid drift.
- [ ] **DEPTH-06:** Independence is evaluated: two controls do not rely on the same easily stolen secret/root credential.
- [ ] **DEPTH-07:** Mechanisms exist to isolate per tenant/region/workload or limit dependency blast radius.
- [ ] **DEPTH-08:** Defense layers do not leak data via errors, caches, logs, or debug paths.
- [ ] **DEPTH-09:** Intentional bypass tests: temporarily disable one layer in tests to verify remaining layers constrain properly.
- [ ] **DEPTH-10:** Plan exists when multiple layers fail together or a shared dependency suffers an outage.

### Verification example

A REST endpoint has middleware blocking tenant A users from reading B’s files. A new engineer calls the repository directly from an export worker, bypassing the middleware. If the repository queries with tenant scope and the DB role is constrained, a bug in middleware/worker has lower potential impact. But if both layers read the same unverified `request.tenantId`, **those are not two trustworthy independent layers**.

## 14. Checklist 10 — Network segmentation, trust anchors, and egress

- [ ] **NET-01:** Every ingress/egress flow is justified by service, port, protocol, purpose, and owner.
- [ ] **NET-02:** Private services are not exposed via unnecessary public listeners.
- [ ] **NET-03:** Peer identity/TLS certificates are verified for hostname, chain, and trust anchor; no trust-all.
- [ ] **NET-04:** Service-to-service authentication/authorization includes action/resource scope, not just source IP.
- [ ] **NET-05:** Egress to vendors/metadata services/internet is restricted as needed.
- [ ] **NET-06:** Proxies, service mesh, and load balancers are configured against header spoofing and route bypass.
- [ ] **NET-07:** Network policies/ACLs/firewalls are verified at runtime, not only in IaC.
- [ ] **NET-08:** Admin, debug, and metrics paths are not public with weak tokens or anonymous access.
- [ ] **NET-09:** DNS/endpoint failover does not automatically switch to HTTP URLs or disable certificate verification.
- [ ] **NET-10:** Cross-region and DR routing reapply identity, egress, segmentation, and data-residency rules.
- [ ] **NET-11:** SSRF protections exist when the app fetches user-supplied URLs, webhook callbacks, or previews.
- [ ] **NET-12:** Communication paths between tenants/network zones have isolation or application-layer authorization.

### SSRF and internal trust

For a service that fetches user-provided URLs, checking a regex string is not enough. You must examine scheme, DNS resolution/rebinding, redirects, private/link-local ranges, URL parsing, credentials, and **network egress policy**. Connecting to an internal service does not turn its output into trusted data for the caller.

## 15. Checklist 11 — API contracts, input validation, and output protection

- [ ] **API-01:** Every API operation has an identity, action, resource, and public/private classification.
- [ ] **API-02:** Schema validates type, length, range, format, nesting depth, and total payload size.
- [ ] **API-03:** Do not mass-assign input into domain entities; accept only allowlisted fields per action.
- [ ] **API-04:** Query parameters, sort/filter keys, and field selection have allowlists, preventing SQL/NoSQL injection.
- [ ] **API-05:** Output DTOs or projections contain only fields the actor is permitted to see.
- [ ] **API-06:** List, batch, GraphQL nested resolvers, and pagination are scoped before returning data.
- [ ] **API-07:** Do not return excess secrets/tokens/PII in error responses, headers, redirects, or metadata.
- [ ] **API-08:** CORS/CSRF/session cookie policies fit the browser model; never use CORS in place of authentication.
- [ ] **API-09:** Rate, size, complexity, and concurrency limits prevent abuse but **do not replace authorization**.
- [ ] **API-10:** Idempotency for mutations with side effects, especially payments, reservations, and exports.
- [ ] **API-11:** HTTP status/response reflects actual state; 202 differs from completed, timeout differs from rollback.
- [ ] **API-12:** Upload/download has MIME/content validation, storage boundaries, private ACLs, TTL, and scanning per threat model.
- [ ] **API-13:** Test alternate methods/paths, old versions, WebSocket, gRPC, and hidden routes.
- [ ] **API-14:** API documentation/schemas do not automatically expose internal metadata or unsupported privileged methods.

### Mass assignment example

~~~json
{
  "title": "Service Agreement",
  "status": "approved",
  "tenantId": "tenant-B",
  "ownerId": "user-other"
}
~~~

If the endpoint only allows editing `title`, then `status`, `tenantId`, and `ownerId` **must be rejected or not applied per an explicit contract**. Do not rely on the UI hiding those fields. Verify both DB side effects and audit, not just the status code.

## 16. Checklist 12 — Business logic, workflows, and state

- [ ] **LOGIC-01:** Domain state machine exists for states with financial/permission/data consequences.
- [ ] **LOGIC-02:** State transitions are validated server-side; callers cannot PATCH arbitrary statuses.
- [ ] **LOGIC-03:** Role/action and domain validity are checked separately: having permission does not make every state transition valid.
- [ ] **LOGIC-04:** Version/optimistic concurrency/transactions prevent lost updates and TOCTOU.
- [ ] **LOGIC-05:** Maker-checker, four-eyes, or approval thresholds are enforced server-side when required.
- [ ] **LOGIC-06:** Negative balances, quota overruns, duplicate actions, and races cannot violate invariants.
- [ ] **LOGIC-07:** Timeout after side effect results in `UNKNOWN` outcome, reconciliation, and duplicate prevention.
- [ ] **LOGIC-08:** Batch/async workflows do not treat job status from a payload as the authoritative source.
- [ ] **LOGIC-09:** Data deletion and revocation apply to long-running tasks and delayed events.
- [ ] **LOGIC-10:** Partially failed operations use proper compensation, without falsely rolling back a committed external transaction.
- [ ] **LOGIC-11:** Audit state outcomes use actual commit/acknowledgement milestones rather than emitting early completed events.
- [ ] **LOGIC-12:** Rate, count, purpose, and scope limits apply to high-blast-radius actions.

### Payment example

When a provider captures funds and the network response is lost, the caller receives a timeout. **Do not** mark it `PAID` without evidence; nor treat it as `FAILED` to capture again with a new key. Use a payment attempt ID, idempotency, `UNKNOWN` state, and reconciliation with the authenticated provider.

## 17. Checklist 13 — Database, persistence, and tenant-aware queries

- [ ] **DB-01:** Database credentials and roles carry no administrative privileges beyond application needs.
- [ ] **DB-02:** Queries use parameter binding; never concatenate input into arbitrary SQL/NoSQL queries.
- [ ] **DB-03:** User data is filtered by **tenant + object ACL/action** at appropriate points.
- [ ] **DB-04:** List/aggregate/search queries and materialized views do not leak unauthorized rows/metadata.
- [ ] **DB-05:** RLS, if used, is tested with the **effective application role** and is not bypassed by owner/superuser.
- [ ] **DB-06:** Connection pool/session context does not retain tenant/role from a previous request.
- [ ] **DB-07:** Constraints/FKs and transactions enforce ownership, state, and consistency invariants.
- [ ] **DB-08:** Migrations/backfills do not temporarily grant broad roles or disable RLS indefinitely.
- [ ] **DB-09:** Replicas, change-data-capture, search, and warehouses have separate access models.
- [ ] **DB-10:** Backup snapshots are encrypted, access-controlled, and restore-tested; app roles cannot delete them arbitrarily.
- [ ] **DB-11:** DB errors and debug traces do not disclose query parameters containing PII/secrets against policy.
- [ ] **DB-12:** Tests prove the actual runtime DB role cannot SELECT/ALTER/DROP out-of-scope objects.

### Illustrative SQL

~~~sql
-- Tenant is verified from principal and policy, not self-asserted in the request.
SELECT invoice_id, issued_at, amount
FROM invoices
WHERE tenant_id = :authorized_tenant
  AND invoice_id = :requested_invoice
  AND deleted_at IS NULL;
~~~

A query with a tenant predicate **does not automatically guarantee the actor is allowed to read the specific invoice**. Object ACL/role/field-level policy must also be applied, along with checking other paths like export workers, search, or warehouse.

## 18. Checklist 14 — Data protection, encryption, and key management

- [ ] **DATA-01:** Data is protected in transit and at rest per classification/threat model.
- [ ] **DATA-02:** Encryption keys/DEKs/KEKs have an owner, purpose, lifetime, rotation, and storage boundary.
- [ ] **DATA-03:** Do not invent cryptographic algorithms; use reviewed standard libraries/protocols.
- [ ] **DATA-04:** When encryption/decryption fails, never store or return plaintext “temporarily to keep running.”
- [ ] **DATA-05:** KMS/HSM policies enforce exact principal, key, cryptographic action, and context.
- [ ] **DATA-06:** Key material is never logged or written into code, CI artifacts, or uncontrolled memory dumps.
- [ ] **DATA-07:** Key rotation/revocation plans exist when historical data still requires legitimate decryption.
- [ ] **DATA-08:** Backup/DR has reliable key recovery paths without granting standing broad permissions.
- [ ] **DATA-09:** Avoid sharing keys across tenants/environments/purposes when segmentation requires separation.
- [ ] **DATA-10:** Data and message integrity/authenticity are verified where needed, not encryption alone.
- [ ] **DATA-11:** Export copies, caches, logs, analytics, and snapshots have corresponding encryption and access policies.
- [ ] **DATA-12:** Crypto-erasure only counts toward deletion when all copies, key dependencies, and data obligations are assessed.

### Critical check

“Encryption at rest enabled on the primary DB” does not mean exported CSV files cannot be read publicly. **Security objectives must cover everywhere data flows and is stored**, along with effective decryption permissions.

## 19. Checklist 15 — Secrets lifecycle and credential exposure

- [ ] **SEC-01:** Every secret/key/credential has an inventory, owner, consumer, environment, and classification.
- [ ] **SEC-02:** No hardcoded credentials in source, images, test fixtures, docs, or CI output.
- [ ] **SEC-03:** Secret manager/KMS access is scoped by workload/action/resource/version/tenant.
- [ ] **SEC-04:** CI builds that do not need runtime secrets are not granted them; avoid broad shared runner tokens.
- [ ] **SEC-05:** Secret injection/sidecar/mount/env is analyzed for readability by other processes.
- [ ] **SEC-06:** TTL/rotation/revocation are defined, with tests confirming old credentials no longer work.
- [ ] **SEC-07:** Secret access audits log principal, secret/version reference, and decision/outcome, never plaintext.
- [ ] **SEC-08:** Do not log intact tokens, keys, cookies, or signed URLs in logs/traces/errors.
- [ ] **SEC-09:** When secret manager is unavailable, do not fall back to admin credentials or revoked secrets.
- [ ] **SEC-10:** Secrets cached in memory, file mounts, or sidecars have freshness and cleanup policies.
- [ ] **SEC-11:** Break-glass secret reads require JIT, approval, MFA/assurance, TTL, and post-review.
- [ ] **SEC-12:** Backups/DR and CI artifacts are controlled so revoked secrets cannot resurrect.

### Distinguish types of evidence

A manager recording one secret read at workload startup **does not prove** the workload used it only once. The secret may stay cached and be used repeatedly; egress/provider telemetry and additional operation records help investigate usage, though still with limitations.

## 20. Checklist 16 — Privacy by design, retention, and right to erasure

- [ ] **PRIVACY-01:** Identify personal data, processing purpose, owner, and appropriate basis/obligations.
- [ ] **PRIVACY-02:** Collect/return/store only fields required for the use case; do not copy entire entities arbitrarily.
- [ ] **PRIVACY-03:** Data lineage covers primary DB, replicas, search, cache, warehouse, exports, logs, backups, and vendors.
- [ ] **PRIVACY-04:** Cross-border/region data has policies and reviews matching applicable scope.
- [ ] **PRIVACY-05:** Access to PII is controlled by actor, purpose, resource, and data class.
- [ ] **PRIVACY-06:** Logging/telemetry does not capture raw sensitive payloads; masking/pseudonymization is evaluated.
- [ ] **PRIVACY-07:** Retention periods vary by data type, purpose, and clearly defined obligations.
- [ ] **PRIVACY-08:** Deletion requests propagate to downstream systems/copies per policy and are reconcilable.
- [ ] **PRIVACY-09:** Restoring snapshots does not bring deleted data back into serving paths against policy.
- [ ] **PRIVACY-10:** Processors/vendors receive deletion requests with verification stronger than “acknowledged.”
- [ ] **PRIVACY-11:** Anonymization/tokenization/crypto-erasure are assessed accurately for limits and re-identification risk.
- [ ] **PRIVACY-12:** Legal holds/exceptions have justification, scope, and expiry/owner; never indefinite by default.
- [ ] **PRIVACY-13:** Privacy failure tests exist, such as search index exposing profiles after deletion, stale cache, and backup resurrection.

### Example

A customer requests profile deletion, but a restore from last month’s snapshot brings the data back into the Search API. Deleting from the primary DB alone is insufficient to mark the overall deletion objective **VERIFIED_PASS**.

## 21. Checklist 17 — Cache, search, and data copies

- [ ] **CACHE-01:** Each cache layer explicitly knows whether data is public or depends on actor/tenant/role.
- [ ] **CACHE-02:** Keys/partitions match security scope; never share private responses across principals.
- [ ] **CACHE-03:** Cached policy decisions include actor, action, resource, tenant, policy version, and TTL.
- [ ] **CACHE-04:** Revocation/permission changes have invalidation or bounded freshness strategies meeting requirements.
- [ ] **CACHE-05:** Cache errors do not automatically return unverified data or another tenant’s content.
- [ ] **CACHE-06:** Search indexes are treated as potentially stale copies, not current authorization authorities.
- [ ] **CACHE-07:** Search snippets, autocomplete, counts, sorts, and filters do not leak unauthorized metadata.
- [ ] **CACHE-08:** CDN/browser/proxy cache headers are verified for private responses and file downloads.
- [ ] **CACHE-09:** Data deletion/retention propagates to caches, replicas, and search indexes.
- [ ] **CACHE-10:** Cache refresh/rebuild after DR does not reintroduce revoked/deleted data.
- [ ] **CACHE-11:** Cache keys and trace outputs do not contain raw secrets or signed URLs.
- [ ] **CACHE-12:** Negative tests exist when a user switches tenants/roles or permissions change while cache entries remain.

### Anti-pattern

A cache key containing only the URL `/contracts/123` can serve an Admin’s response to a Viewer. Cache hit rate efficiency must never justify skipping authorization at the response boundary.

## 22. Checklist 18 — Background jobs, queues, events, and asynchronous workflows

- [ ] **ASYNC-01:** Producer/consumer identities are authenticated and scoped to corresponding topics/actions.
- [ ] **ASYNC-02:** Queue payloads are not themselves an authoritative source for actor/tenant/resource/grant.
- [ ] **ASYNC-03:** Workers load authoritative job records and check permissions at execution time per policy.
- [ ] **ASYNC-04:** Event schemas include version, correlation, producer provenance, timestamps, and minimal data.
- [ ] **ASYNC-05:** Duplicate/out-of-order/delayed delivery is handled idempotently and within bounds.
- [ ] **ASYNC-06:** Replay does not re-execute revoked, canceled, expired, or deleted actions.
- [ ] **ASYNC-07:** Explicit `pending`, `running`, `denied`, `failed`, `completed`, `unknown` states; no false success.
- [ ] **ASYNC-08:** DLQ/retry/backoff have capacity limits, retention, and separate operator permissions.
- [ ] **ASYNC-09:** Worker roles, DB queries, and storage writes adhere to least privilege and tenant isolation.
- [ ] **ASYNC-10:** Queues do not carry plaintext PII/secrets if only a job ID or opaque reference is needed.
- [ ] **ASYNC-11:** Async transactions/outbox and audit events reflect actual commits.
- [ ] **ASYNC-12:** Tests exist for permissions revoked between enqueue/execute/download.
- [ ] **ASYNC-13:** Process crashes, timeout-after-commit, and partial writes have reconciliation.
- [ ] **ASYNC-14:** Cron/admin/maintenance jobs have an owner, scope, approval, and audit.

### Reference flow

~~~mermaid
sequenceDiagram
    actor U as Tenant user
    participant API as Export API
    participant P as Policy Service
    participant DB as Job DB + Outbox
    participant Q as Queue
    participant W as Worker
    participant S as Private storage
    U->>API: Request export
    API->>P: Verify create permission
    P-->>API: PERMIT
    API->>DB: Save server-owned job and outbox
    DB-->>API: Committed
    API-->>U: 202 Accepted (job ID)
    DB->>Q: Publish event
    Q->>W: Job ID
    W->>DB: Load authoritative job
    W->>P: Recheck current scope
    alt Current permission valid
      P-->>W: PERMIT
      W->>S: Store private artifact
    else Revoked or unavailable
      P-->>W: DENY/UNAVAILABLE
      W->>DB: Denied or awaiting policy
    end
~~~

Do not treat `202 Accepted` as file created. If permissions can be revoked, workers and download paths must enforce policies compatible with execution-time requirements.

## 23. Checklist 19 — Dependency trust, external services, and supply chain

- [ ] **DEP-01:** Every external dependency has an owner, business purpose, data/secret scope, and security review.
- [ ] **DEP-02:** Verify peer identity, TLS/trust anchors, endpoint allowlists, and request authentication.
- [ ] **DEP-03:** Vendor responses are validated for schema, signature/provenance, and freshness when needed.
- [ ] **DEP-04:** Do not trust HTTP 200 if the business outcome or signature is invalid.
- [ ] **DEP-05:** Webhooks have authentication/signatures, replay protection, idempotency, and scope.
- [ ] **DEP-06:** SDK/package provenance, versions, license/risk policies, and vulnerable dependencies are managed.
- [ ] **DEP-07:** Build artifacts, CI runners, registries, and deployment credentials follow least privilege.
- [ ] **DEP-08:** Secrets are not embedded in Docker image layers, build caches, logs, or released artifacts.
- [ ] **DEP-09:** Data sharing with vendors is restricted/minimized, with contracted retention and deletion.
- [ ] **DEP-10:** Vendor outage/failover plans exist without bypassing security checks.
- [ ] **DEP-11:** Provider changes are reviewed as they may alter trust, webhook semantics, and `UNKNOWN` outcomes.
- [ ] **DEP-12:** Mechanisms exist to disable compromised integrations and revoke associated credentials.
- [ ] **DEP-13:** SBOM and scanning/signing/provenance are applied commensurate with the threat model; scanner passes are not treated as absolute safety guarantees.

### Lesson from vendor timeouts

A payment provider may have committed while the response was lost. Never re-capture with a new transaction just because the caller timed out; use authenticated provider status lookup/webhooks along with idempotency keys and reconciliation.

## 24. Checklist 20 — Error handling and fail secure

- [ ] **FAIL-01:** Clearly define `PERMIT`, `DENY`, `INDETERMINATE`, `NOT_APPLICABLE`, and `UNAVAILABLE` per policy.
- [ ] **FAIL-02:** Policy/IdP/KMS timeouts or malformed results never automatically lead to allow.
- [ ] **FAIL-03:** Missing/unknown role, tenant, key, or data classification does not default to public/admin.
- [ ] **FAIL-04:** HTTP errors have safe codes and messages; never expose internal stack/secrets/resource metadata.
- [ ] **FAIL-05:** Client-visible success, pending, denied, failed, and unknown reflect actual outcomes.
- [ ] **FAIL-06:** Timeout after external side effects never automatically concludes rollback/success.
- [ ] **FAIL-07:** Cache/local policy fallbacks have approved trust, freshness, revocation, and scope.
- [ ] **FAIL-08:** Never downgrade TLS, disable certificate validation, or switch to admin credentials when a dependency fails.
- [ ] **FAIL-09:** Never disable mandatory audit on privileged paths to increase availability.
- [ ] **FAIL-10:** Incidents do not elevate access privileges via feature flags/degraded mode.
- [ ] **FAIL-11:** Cascading failures are bounded (timeouts, circuit breakers, bulkheads), without conflating valid `DENY` with downstream errors.
- [ ] **FAIL-12:** Negative/fault tests cover every error branch that could affect security.

### Decision examples

| Dependency | On failure | Appropriate behavior |
| --- | --- | --- |
| Authorization service | No trustworthy policy decision | Do not perform sensitive action |
| Recommendation service | No recommendation content | May omit recommendations or use an approved public snapshot |
| Payment provider | Response lost after submit | `UNKNOWN` + reconcile, no false `PAID`/`FAILED` |
| KMS | Unable to decrypt data | Do not output plaintext fallback |
| Audit mandatory sink | Cannot write required evidence | Buffer/halt per reviewed contract |
| Inventory reservation | Uncertain whether committed | Pending/unknown, idempotency, and status lookup |

**Fail secure is a property of each action and data item.** It does not mean every dependency outage must shut down the entire application; a non-sensitive public feature may degrade if it does not violate invariants.

## 25. Checklist 21 — Resilience, timeouts, circuit breakers, and resource budgets

- [ ] **RES-01:** Latency/SLOs and overall request deadlines exist for critical operations.
- [ ] **RES-02:** Per-attempt timeouts do not exceed remaining deadlines; distinguish connect/read/stream timeouts where needed.
- [ ] **RES-03:** Cancellation stops unnecessary work without being mistaken for rolling back downstream side effects.
- [ ] **RES-04:** Retries apply only to retryable errors, with total budgets, backoff, and jitter.
- [ ] **RES-05:** Writes are never retried without an idempotency/reconciliation contract.
- [ ] **RES-06:** Circuit breaker `CLOSED`/`OPEN`/`HALF_OPEN` states have thresholds, minimum calls, windows, probe limits, and tests.
- [ ] **RES-07:** Valid business `DENY`/401/403 responses are not counted as dependency outages allowing attackers to trip circuits `OPEN`.
- [ ] **RES-08:** `OPEN` only decides to stop calling the dependency, never granting permissions or false success.
- [ ] **RES-09:** Bulkheads, concurrency limits, queue bounds, and load shedding prevent one dependency from exhausting the system.
- [ ] **RES-10:** Safe fallbacks are classified by task: optional recommendations can be dropped; authz cannot.
- [ ] **RES-11:** Fleet-wide retry/probe storms and noisy-neighbor tenants have tests/limits.
- [ ] **RES-12:** Metrics distinguish original requests, downstream attempts, retries, degraded states, and unknown outcomes.
- [ ] **RES-13:** Tests cover timeout-before-commit and timeout-after-commit for operations with side effects.
- [ ] **RES-14:** Resilience configuration has versioning, owner, safe rollback, and SLO observation.

### Do not treat example thresholds as standards

A 200 ms timeout or 50% breaker failure threshold is only meaningful when grounded in actual latency distributions, load, resource saturation, and application requirements. Thresholds too small can trigger retry storms; thresholds too large can exhaust pools. **Do not copy parameters from other systems without verification.**

## 26. Checklist 22 — Logging, audit trails, and evidence integrity

- [ ] **AUDIT-01:** Mandatory security events are defined by the threat model and investigative needs.
- [ ] **AUDIT-02:** Events record principal, action, resource reference, tenant scope, decision, outcome, and accurate timestamps.
- [ ] **AUDIT-03:** Decisions (`PERMIT`/`DENY`) are separated from transaction outcomes (`COMMITTED`/`ROLLED_BACK`/`UNKNOWN`).
- [ ] **AUDIT-04:** Audits cover privileged grants, secret reads, exports/downloads, policy changes, and break-glass where required.
- [ ] **AUDIT-05:** Logs do not contain raw secrets, bearer tokens, excess customer PII, sensitive queries, or signed URLs.
- [ ] **AUDIT-06:** Event sources have authenticated provenance; never accept self-asserted `actorId` from callers.
- [ ] **AUDIT-07:** Clock skew, duplicates, out-of-order delivery, and delivery lag are handled/interpreted properly.
- [ ] **AUDIT-08:** Critical events are bound to transactions/outbox or reliable durability contracts.
- [ ] **AUDIT-09:** Workloads cannot delete/modify original audits with routine operational permissions.
- [ ] **AUDIT-10:** Audit storage has retention, integrity, separation of duties, and access reviews.
- [ ] **AUDIT-11:** When collectors/downstream fail, mandatory events are not silently lost.
- [ ] **AUDIT-12:** Alerts trigger on pipeline event loss, full buffers, changed audit policies, or high ingestion lag.
- [ ] **AUDIT-13:** Audit search/export permissions have scope, approval, and self-auditing for high risk.
- [ ] **AUDIT-14:** Synthetic events/fault tests prove source → collector → store → alert works end-to-end.

### Audit at the right milestone

Uncommitted payments or grant changes must never record a `COMMITTED` outcome. A `secret.read.served` event must precisely define the moment the manager served the payload and **does not itself prove the client actually used the secret**. Hash chains/immutable storage protect history after writing, not whether the source emitted all events.

## 27. Checklist 23 — Security monitoring, detection, and response signals

- [ ] **DETECT-01:** Critical threat scenarios have detection objectives with assigned owners.
- [ ] **DETECT-02:** Event schemas have enough attributes to detect actions, outcomes, and provenance without exposing sensitive content.
- [ ] **DETECT-03:** Use cases cover privilege escalation, cross-tenant access, high-volume export, credential misuse, and tampering.
- [ ] **DETECT-04:** Rules have synthetic positive/negative tests, rather than merely existing in a repository.
- [ ] **DETECT-05:** Alert routing, on-call coverage, and escalation are verified in drills.
- [ ] **DETECT-06:** Measure event coverage, ingestion, detection scenarios, alert delivery, and response separately.
- [ ] **DETECT-07:** False positives/false negatives are evaluated on defined test sets; never promise absolute detection.
- [ ] **DETECT-08:** Canaries exist for privileged actions or policy `DENY` to detect silent pipeline failures.
- [ ] **DETECT-09:** Metrics/dashboards do not expose PII via labels or cause cardinality explosions from user IDs.
- [ ] **DETECT-10:** Monitoring covers policy/secret/identity changes, expired exceptions, and unowned assets.
- [ ] **DETECT-11:** Degraded detection or lost event sources trigger alerts; “no alerts” does not prove no attacks.
- [ ] **DETECT-12:** Post-incident findings convert into tests/regression gates and update the threat model.

### Reasonable metrics

If 30 detection scenarios are required and only 24 pass E2E tests, detection-scenario coverage is 24/30 = 80% **for that specific set of 30 scenarios**. It must not be interpreted as “detecting 80% of all real-world attacks.”

## 28. Checklist 24 — Backup, recovery, and data-resurrection prevention

- [ ] **DR-01:** Incident taxonomy covers instance loss, region loss, data corruption, ransomware, accidental deletion, and policy compromise.
- [ ] **DR-02:** Define RTO/RPO and required consistency levels by function/data class.
- [ ] **DR-03:** Backup inventory includes data, replicas, indexes, secrets, KMS keys, identity/policy state, and configs needed for recovery.
- [ ] **DR-04:** Backups have separated permissions, integrity, mass-deletion protection, and appropriate access scopes.
- [ ] **DR-05:** Test real restores, not merely checking “backup job successful” statuses.
- [ ] **DR-06:** Key material/KMS infrastructure recovery plans exist without opening broad decrypt permissions.
- [ ] **DR-07:** Restores execute in isolation and verify integrity/trusted snapshot provenance.
- [ ] **DR-08:** Reapply revocations, deleted-user decisions, retention changes, and policy updates after the checkpoint.
- [ ] **DR-09:** Do not resurrect revoked secrets/credentials, expired export files, or revoked roles.
- [ ] **DR-10:** Cross-tenant/authorization/privacy gates are verified before opening traffic after DR.
- [ ] **DR-11:** Queue replay, transaction reconciliation, and idempotency are verified.
- [ ] **DR-12:** Audit/monitoring operate in the recovery region, not just database health checks.
- [ ] **DR-13:** DR runbooks have owners, dependencies, stop conditions, and rehearsal evidence.
- [ ] **DR-14:** Recovery objectives are measured empirically within scope, not from untested commitments.

### Data resurrection example

A snapshot from the day before a user was deleted still contains old profiles and permissions. Restoring that snapshot without reapplying the deletion/revocation journal can serve data in violation of policy. **The ability to restore correct data does not automatically mean the ability to restore safely.**

## 29. Checklist 25 — Incident response and response privileges

- [ ] **IR-01:** Every critical control has an owner and incident response contact path.
- [ ] **IR-02:** Containment plans exist by workload, tenant, region, API, and credential scope.
- [ ] **IR-03:** When compromise is suspected, plans exist to preserve logs, audits, traces, and independent sources.
- [ ] **IR-04:** Procedures exist to rotate/revoke affected tokens, secrets, signing keys, and service identities.
- [ ] **IR-05:** Break-glass uses JIT/approval, TTL, audit, and post-incident review.
- [ ] **IR-06:** Tenant isolation scenarios do not introduce new authorization bypasses.
- [ ] **IR-07:** Ways exist to disable/quarantine exploited features without turning private data public.
- [ ] **IR-08:** When data leakage is suspected, scope is investigated across manager, provider, egress, storage, DB, and audit.
- [ ] **IR-09:** Notification/compliance plans are defined per obligations and authorized bodies.
- [ ] **IR-10:** Recovery uses canary/negative tests before restoring high-risk functionality.
- [ ] **IR-11:** Emergency controls are revoked post-incident; broad permissions, debug modes, and bypasses do not remain open.
- [ ] **IR-12:** Postmortems identify root cause, violated invariants, owner, tests, and recurrence prevention.

### Do not misunderstand rollbacks

Rolling back a binary can stop **continued data leakage** but cannot retrieve data already downloaded. Revoking signed URLs or credentials also has limits depending on provider and timing. Runbooks must state clearly what the system can and cannot recover.

## 30. Checklist 26 — Secure implementation, IaC, and change reviews

- [ ] **IMPL-01:** Threat model/invariants translate into acceptance criteria at code review.
- [ ] **IMPL-02:** Code has boundary validation, typed decisions, and domain-specific error handling.
- [ ] **IMPL-03:** No hardcoded passwords, API keys, signing keys, or insecure crypto primitives.
- [ ] **IMPL-04:** ORM/SQL queries use parameter binding, output projections, and tenant-aware repositories.
- [ ] **IMPL-05:** IAM/network/storage policies go through reviews just like application code.
- [ ] **IMPL-06:** Dependency/version locks, artifact provenance, and vulnerability management are in place.
- [ ] **IMPL-07:** Static analysis, dependency checks, and secret scanning have owners and finding remediation.
- [ ] **IMPL-08:** Code does not mask exceptions by returning success/allow when dependencies fail.
- [ ] **IMPL-09:** Tests for deny, timeout, cancellation, revoke, and retry branches assert side effects.
- [ ] **IMPL-10:** Migrations plan temporary permissions, safe rollback, and leave no debug bypasses.
- [ ] **IMPL-11:** API/DB/schema changes preserve authorization backward compatibility without silently opening new actions.
- [ ] **IMPL-12:** Logging APIs enforce schema allowlists, avoiding spreading raw objects containing secrets.
- [ ] **IMPL-13:** Code owners/reviewers have sufficient context for security-critical changes.
- [ ] **IMPL-14:** Config/feature flags and secrets cannot be modified outside audited processes.

### Lesson on scanners

SAST/DAST/secret scanners are very useful, yet “0 findings” does not prove the program preserves business invariants. Action/resource mapping, async workflows, runtime IAM, and unauthorized-principal tests are still required.

## 31. Checklist 27 — Verification: positive, negative, and fault tests

- [ ] **TEST-01:** Every security-critical invariant has at least one observable test with clear expected results.
- [ ] **TEST-02:** Positive tests prove valid actions remain permitted within the proper scope.
- [ ] **TEST-03:** Negative tests prove unauthorized actor/action/resource/tenant requests are denied.
- [ ] **TEST-04:** Tests do not assert status codes alone: they verify DB, queue, storage, provider side effects, and logs.
- [ ] **TEST-05:** Fault injection tests Policy/IdP/KMS/DB/queue/audit/network unavailable or invalid responses.
- [ ] **TEST-06:** Tests cover timeout-before-commit and timeout-after-commit for writes.
- [ ] **TEST-07:** Test concurrency, TOCTOU, stale policy, duplicate events, replay, and mid-flight revocation where relevant.
- [ ] **TEST-08:** Tests cover cache/query/file/download bypasses, including alternate entrypoints.
- [ ] **TEST-09:** Effective IAM/DB roles are tested in an environment equivalent to target deployment.
- [ ] **TEST-10:** Mutation testing or intentional regressions prove the suite catches removal of critical controls.
- [ ] **TEST-11:** Security canaries run with synthetic data/authorized scope after deployment.
- [ ] **TEST-12:** Test reports record artifact/policy version, environment, principal, test run, timestamp, and outcome.
- [ ] **TEST-13:** Skipped/stale/unknown tests are never counted as `VERIFIED_PASS`.
- [ ] **TEST-14:** Retest policies exist when code, IAM, data flows, providers, runtime, or classifications change.

### Three evidence tiers

| Tier | What it can prove | Blind spots |
| --- | --- | --- |
| Unit/contract | Policy logic, schemas, state in a single component | May use mocks and miss real paths |
| Integration/end-to-end | API→worker→DB→storage under defined identities/permissions | Test environment may differ from production |
| Runtime/canary/drill | Policy, roles, topology, and behavior in the target environment | Hard to cover all scenarios; needs safe test scope |

Do not use a passing mocked test as evidence that production IAM enforces permissions accurately.

## 32. Checklist 28 — Security gates in CI/CD and release

- [ ] **GATE-01:** Release inventory identifies all security-critical requirements affected by the change.
- [ ] **GATE-02:** New routes/resources/actions missing policy mappings are blocked.
- [ ] **GATE-03:** Failing cross-tenant read/write/export tests or privileged authorization tests → block.
- [ ] **GATE-04:** Policy/KMS/identity fail-open, logging plaintext credentials, or public private-data artifacts → block.
- [ ] **GATE-05:** Runtime IAM/DB grants broader than approved scope are detected and reviewed before promotion.
- [ ] **GATE-06:** Mandatory negative/fault regression tests cannot pass while skipped.
- [ ] **GATE-07:** Critical vulnerabilities/findings without mitigations or authorized exceptions → block per policy.
- [ ] **GATE-08:** SDDR/ADR is reviewed for major trust boundary, privilege, and data flow changes.
- [ ] **GATE-09:** Artifact/CI provenance and deploy identities are verified per risk.
- [ ] **GATE-10:** Canary, stop conditions, and rollback/roll-forward plans preserve invariants.
- [ ] **GATE-11:** Affected DR/restore paths have passed corresponding security gates.
- [ ] **GATE-12:** Release decision authority and risk acceptance authority are separated.
- [ ] **GATE-13:** Post-promotion includes runtime verification, monitoring, and on-call ownership.

### Illustrative gate

~~~text
Release: multi-tenant invoice export v2
Mandatory:
  - actor A cannot access tenant B invoices
  - revoked grant cannot create new export/download
  - policy service timeout never grants export
  - export worker role cannot read unrestricted DB
  - private artifact stays private and expires
  - mandatory audit proves request, commit and download decisions
  - current build/policy versions match evidence

If any mandatory check is FAIL, UNKNOWN or STALE:
  Do not promote as an approved secure release.
  Record finding, owner, action, evidence needed and next review.
~~~

A hard gate is only meaningful when the pipeline cannot be bypassed via debug environment variables or uncontrolled/unaudited manual release actions.

## 33. Checklist 29 — Risk exceptions and compensating controls

- [ ] **EXC-01:** Each exception identifies which requirement is unmet and which assets are affected.
- [ ] **EXC-02:** Includes rationale, business impact, threat/path, likelihood/impact, and residual risk.
- [ ] **EXC-03:** Compensating controls are proven effective against that exact threat, not merely listed as tools.
- [ ] **EXC-04:** Has an owner, authorized approver, scope, expiry, and review date.
- [ ] **EXC-05:** Do not grant blanket exceptions for all tenants/environments when only one workload has a gap.
- [ ] **EXC-06:** Remediation plan and verification criteria for closing the finding exist.
- [ ] **EXC-07:** When an exception expires, the system does not treat it as auto-renewed.
- [ ] **EXC-08:** Exceptions are reported separately, never turning `VERIFIED_FAIL` into `VERIFIED_PASS`.
- [ ] **EXC-09:** Do not use exceptions to legitimize behaviors prohibited by applicable policy/law.
- [ ] **EXC-10:** Break-glass permissions or temporary bypasses are monitored, revoked, and post-reviewed.

### Exception template

~~~yaml
exception_id: "EXC-SEC-2026-014"
requirement: "Worker must have tenant-scoped data access"
affected_component: "legacy-export-worker"
scope: "one isolated tenant, production"
reason: "Migration not complete"
risk_severity: "high"
compensating_controls:
  - "Disable bulk export via public API"
  - "Restrict workload identity and egress"
  - "Audit all privileged legacy operations"
owner: "Billing Platform"
approved_by: "Authorized risk owner (pending verification)"
expires_at: "2027-01-15"
remediation: "Replace legacy worker and verify cross-tenant deny"
status: "PROPOSED_NOT_APPROVED"
~~~

This is an **unapproved example**. Do not use a fake `approved_by` string as a valid signature. Without authorized approval, the status must reflect that the blocker remains.

## 34. How to aggregate coverage without hiding critical gaps

**Strict verified coverage** can be calculated over the locked set $R$ of requirements:

\[
\operatorname{Coverage}_{\mathrm{verified}} =
\frac{\lvert\{r\in R:r.\mathrm{state}=\mathrm{VERIFIED\_PASS}\}\rvert}
{\lvert R\rvert}\times100\%
\]

Where $R$ contains only **confirmed in-scope** requirements. Justified `N/A` items are excluded per process; `UNKNOWN` is a gap, not `N/A`. If the inventory is incomplete, disclose the uncertainty rather than presenting a percentage as covering all existing assets.

### Example

| Group | Verified pass | In-scope | Coverage |
| --- | ---: | ---: | ---: |
| Identity/authentication | 18 | 20 | 90% |
| Authorization/tenant isolation | 8 | 12 | 66.7% |
| Data/secret protection | 15 | 16 | 93.8% |
| Logging/detection | 12 | 15 | 80% |
| Recovery | 6 | 8 | 75% |
| **Total** | **59** | **71** | **83.1%** |

Numbers are illustrative only. If **one of the four authorization gaps is cross-tenant data disclosure**, the product still has a blocker despite total coverage exceeding 83%. A risk-weighted rate can aid prioritization, but does not replace a critical failures table.

### What dashboards should show

- Denominator/numerator and how scope is defined.
- Coverage by critical/high and group/tenant/environment.
- Critical failed/unknown requirements, unowned assets, stale evidence.
- Active exceptions and those nearing expiration.
- Inventory changes compared to the previous period.
- Remediation trends over the same cohort instead of mixing pre/post-discovery scopes.
- Links to evidence, owner, next action, and deadline.

**A KPI drop caused by discovering more shadow endpoints can represent inventory progress**, not necessarily a decline in security quality. Report discovery and remediation effects separately.

## 35. Classifying severity and prioritizing findings

No severity scale replaces concrete impact assessment. Below is an **illustrative guide for learning**:

| Scenario | Consider level | Why |
| --- | --- | --- |
| API allows tenant A to read all tenant B invoices | Critical/High | Customer data leak and tenant isolation breach |
| Policy timeout automatically returns `PERMIT` for admin grants | Critical | Can create elevated privileges when dependencies degrade |
| Export worker has DB admin wildcard without public exposure | High, needs assessment | Large blast radius if worker is compromised |
| Critical audit action missing event after commit | High depending on obligation/impact | Loses traceability of sensitive actions |
| Optional public recommendation slows down on vendor error | Low/Medium (availability) | Does not necessarily violate confidentiality |
| Non-sensitive debug field extra-exposed in staging | Low/Medium depending on exposure | Different exposure and exploitability |
| Backup has never been restore-tested | High for critical assets | Readiness and RTO/RPO unproven |
| Cache can serve deleted PII after restore | High | Violates deletion/retention within scope |

### Fundamental triage

1. Identify **asset sensitivity**, exploitable actors, and attack paths.
2. Check production exposure, tenant count, and blast radius.
3. Assess evidence certainty and signs of active exploitation.
4. Check whether effective, verified compensating controls exist.
5. Assign owner, deadline, containment, and closure test.
6. Only authorized risk owners may approve exceptions per policy.

Do not rank severity solely by the count of failed tests; a single false permit to critical data can outweigh dozens of low-severity configuration warnings.

## 36. How to review the checklist in an architecture session

### 7-step process

1. **State scope:** version, environment, assets, data classes, entrypoints.
2. **Present threat model:** attacker capabilities, trust boundaries, and 5–10 key threats.
3. **State security invariants:** assertions that must not fail under faults.
4. **Inspect checklist by risk:** start with AUTHZ, PRIV, FAIL, DATA, DR if confidential data exists.
5. **Examine evidence:** code review, IAM diffs, experiments, logs, policy/runtime; distinguish design from implementation.
6. **Make decision:** PASS/FAIL/UNKNOWN/N/A/exceptions, record findings, owners, milestones, and release gates.
7. **Set triggers:** retest after changes, canary/monitoring, review expiration, and DR rehearsal.

### Sample dialogue across roles

**Engineer:** “The Gateway already authenticated the user, so the worker does not need to check again.”

**Security reviewer:** “If a job waits while the user is revoked or a broker message is forged, what source does the worker get the actor and tenant from? Is there a test proving no cross-tenant export occurs?”

**SRE:** “If Policy Service times out, how long does the worker wait, how does it retry, and does it open permissions?”

**Data owner:** “How long are export files retained, and are there copies in search/backup or vendors?”

**Decision owner:** “Record any questions lacking evidence as findings with owners; do not mark pass because the architecture looks reasonable.”

The output of a review is **an actionable decision**, not a meeting producing a list of suggestions.

## 37. Applied case study — Multi-tenant InvoiceHub platform

The hypothetical **InvoiceHub** platform enables businesses to create invoices, upload attachments, process payments, and export reports. There are four roles: Viewer, Accountant, Export Manager, and Tenant Admin. Components include REST API, GraphQL, Identity Provider, Billing DB, Export queue/worker, object storage, payment provider, SIEM, and DR region.

### Change request

The team wants to add a route:

~~~http
POST /v1/tenants/tenant-A/exports HTTP/1.1
Authorization: Bearer <example-token>
Content-Type: application/json

{
  "invoiceIds": ["invoice-001", "invoice-002"],
  "includeAttachments": true,
  "format": "csv"
}
~~~

This is an illustrative request; the token placeholder is not a credential. Exports are generated by a worker after the HTTP response returns. Files may contain PII, so they must remain private and have retention.

### Execution diagram

~~~mermaid
flowchart TD
    User["Tenant user"] --> API["Export API"]
    API --> P["Authorization PDP"]
    API --> Jobs[("Job DB + Outbox")]
    Jobs --> Queue["Message broker"]
    Queue --> Worker["Export worker"]
    Worker --> P
    Worker --> DB[("Invoice DB")]
    Worker --> Object[("Private object storage")]
    User --> DL["Download API"]
    DL --> P
    DL --> Object
    API --> Audit["Audit evidence"]
    Worker --> Audit
    DL --> Audit
    Jobs --> DR["Backup / DR replay"]
    Object --> DR
~~~

### Incident/state analysis

The team currently has:

- Gateway validates JWT and rate limits requests.
- API only checks whether the actor has **any active membership** in the tenant, without checking export permission.
- Queue events carry `tenantId` and `invoiceIds` sent by the client.
- Worker runs with a DB role having `SELECT` across all invoices of all tenants.
- Worker does not recheck permissions when processing.
- Export files are stored in a private bucket, but long-lived signed URLs are issued; no verified revocation mechanism exists.
- Audit only logs `HTTP 202 Accepted`; no events exist when the worker creates the file or on download.
- Policy Service timeout makes middleware return `true` to avoid disruption.
- DR snapshots contain permissions granted before an employee was revoked.

### Mandatory security invariants

| ID | Invariant | Verification |
| --- | --- | --- |
| IH-01 | Viewer cannot create bulk export without a grant | BFLA negative test |
| IH-02 | Tenant A cannot export B’s invoices | API, worker, DB, file assertions |
| IH-03 | Job must bind actor/tenant/scope from server sources | Forged queue message test |
| IH-04 | Revoked grant creates no new file or new download right | Revoke-after-enqueue test |
| IH-05 | Policy unavailable never self-permits | Timeout/invalid result test |
| IH-06 | Files can only be downloaded within currently permitted scope | Download after revoke |
| IH-07 | Audit reflects requested, denied, completed, and download | Outbox/integration test |
| IH-08 | DR does not resurrect revoked grants or expired files | Isolated restore drill |
| IH-09 | Never log invoices, bearer tokens, or signed URLs | Logging/trace test |

### Design options

**A — Gateway-only authorization:** simple, fewer calls, but does not protect worker/revocation/DB role. **B — Enforce API + worker + download, tenant-scoped DB/storage:** adds overhead but better satisfies invariants and verification points. **C — Delegated short-lived capability:** can reduce PDP calls but requires proper replay/revocation/freshness solutions.

In this lesson, **conditional B** is chosen: deploy only when negative/fault tests and runtime IAM evidence pass. This is an **illustrative recommendation**, not a production approval.

## 38. Case study — Completed checklist table and release decision

| Check ID | Severity | Example status | Evidence/situation | Action |
| --- | --- | --- | --- | --- |
| IDN-02 | High | VERIFIED_PASS | Token verifier tested for issuer/audience | Monitor key rotation |
| AUTHZ-04 | Critical | VERIFIED_FAIL | Viewer can call export API | Block route, add export-specific grant |
| AUTHZ-08 | Critical | VERIFIED_FAIL | Worker does not recheck permissions | Add worker PEP and tests |
| AUTHZ-09 | High | NOT_VERIFIED | Revoke-after-enqueue not tested | Test with queued job |
| PRIV-03 | Critical/High | VERIFIED_FAIL | Worker DB role reads all tenants | Narrow grant, test effective role |
| FAIL-02 | Critical | VERIFIED_FAIL | Middleware timeout → PERMIT | Fix typed decision, do not fail open |
| CACHE-04 | High | UNKNOWN | Need to confirm policy cache TTL | Assign Identity owner to verify |
| AUDIT-03 | High | NOT_VERIFIED | Has 202 event, missing completion/download | Outbox and outcome events |
| DATA-11 | High | VERIFIED_PASS* | Bucket private in IaC, runtime unproven | Change to NOT_VERIFIED if only IaC exists |
| DR-08 | High | NOT_VERIFIED | Restore has not run revoke replay | DR security exercise |
| GATE-03 | Critical | VERIFIED_FAIL | Cross-tenant scenario not blocked across all paths | Block release |

\* Row `DATA-11` is intentionally shown as a **common status-marking mistake**: private IaC does not sufficiently verify all runtime exposure. The reviewer must change it to `NOT_VERIFIED` until IAM/bucket policy and actual download paths are verified.

### Release decision

**Outcome: BLOCKED.** Findings `AUTHZ-04`, `AUTHZ-08`, `PRIV-03`, and `FAIL-02` are blockers that cannot be offset by passing token verification or a high overall test rate. If the product owner demands keeping the schedule, the solution is to **disable the new export feature**, restrict routes, and fix/verify — never enable a bypass.

### Remediation plan

1. Map `export:create`/`export:execute`/`export:download` actions with explicit grants and tenant/resource scope.
2. Persist job intent to DB, send only `jobId` via broker; worker loads authoritative metadata.
3. Worker rechecks current grant and queries via scoped repo/DB role; verify actual runtime permissions.
4. Download API checks current policy; do not use links without revocation control.
5. Remove fail-open middleware; typed `DENY`/`UNAVAILABLE` results; fault-test timeouts.
6. Record requested/accepted/denied/execution/completion/download audits; test collector outages.
7. Test cross-tenant, revoked grant, duplicate job, expired file, and DR resurrection.
8. Only transition blockers to `VERIFIED_PASS` with test-run evidence on the exact release version.

## 39. Case study — How to describe and close a finding

~~~yaml
finding_id: "IH-SEC-001"
control_id: "AUTHZ-08"
title: "Export worker executes without current resource authorization"
severity: "critical"
affected_surfaces:
  - "export-worker"
  - "invoice DB read"
evidence:
  - "integration-test-run-17: revoked actor still produced artifact"
root_cause: "Worker trusted queued tenant/actor instead of authoritative job and PDP"
expected_invariant: "IH-04"
owner: "InvoiceHub Billing Platform"
mitigation:
  - "Disable affected exports pending fix"
  - "Implement current-grant recheck and tenant-scoped reads"
closure_requirements:
  - "Negative revoke-after-queue integration test PASS"
  - "Runtime DB grants verified"
  - "Artifact and audit outcomes checked"
status: "OPEN"
~~~

All facts, IDs, and test runs in the block above are **hypothetical for learning**. In real practice, never fabricate “test-run-17” if the tool has not run; results with real provenance must be used.

### Finding closure criteria

**Do not close** merely because a PR was merged. Evidence is required on the same code/policy revision as the release, testing the right principal/tenant, confirming no forbidden artifacts exist, and verifying runtime configs no longer have broad access. If another bypass path is found, open a new finding or reopen per process.

## 40. Copyable review checklist template for projects

The template is designed to be filled out in an issue, pull request, or SDDR. It does not itself change permissions or run tests.

~~~markdown
# Security by Design Review — <system/change/revision>

## Metadata
- Review ID:
- System/service:
- Release/build/policy version:
- Environments/regions/tenant classes:
- Author / technical owner:
- Security reviewer:
- Data owner / risk owner:
- Review status: DRAFT / CHANGES_REQUIRED / CONDITIONAL / APPROVED
- Review date:

## Scope and assumptions
- Business objective:
- Sensitive assets / data classifications:
- Entry points / actors / actions:
- In-scope:
- Out-of-scope:
- Trust-boundary diagram:
- Assumptions to verify:

## Threat model and invariants
| Threat ID | Path and impact | Invariant | Enforcement point | Test ID |
| --- | --- | --- | --- | --- |
| T-01 | ... | INV-01 | ... | TEST-01 |

## Findings and checks
| Check ID | Requirement | Risk | State | Evidence | Owner | Due |
| --- | --- | --- | --- | --- | --- | --- |
| AUTHZ-01 | ... | Critical | NOT_VERIFIED | ... | ... | ... |

## Mandatory release gates
- [ ] No critical cross-tenant or privileged false permits
- [ ] Unknown/stale critical requirements resolved
- [ ] Runtime IAM, DB and storage scope verified
- [ ] Policy/KMS/audit failure behavior tested
- [ ] Negative, fault and recovery tests linked to revision
- [ ] Canary, stop conditions and safe rollback defined

## Risk exceptions
| Exception | Impact | Compensating control | Approver | Expiry |
| --- | --- | --- | --- | --- |
| None / explicit pending | ... | ... | ... | ... |

## Decision and follow-up
- Release decision: BLOCK / CONDITIONAL / APPROVE
- Decision rationale:
- Outstanding blockers:
- Required closure evidence:
- Risk acceptance record:
- Retest / review triggers:
- Operations and incident owner:
~~~

### Notes on using the template

- An “approval” must be recorded by an authorized person, not merely typing `APPROVE`.
- If only reviewing design, implementation evidence fields may be `NOT_VERIFIED`; do not change them to `PASS`.
- Evidence links must attach to real artifacts/tests; avoid storing secrets/PII in tickets.
- Do not send customer records, credentials, or private architecture details to unauthorized locations.
- `N/A` requires a reason and confirmation; `UNKNOWN` requires an owner and a clarification plan.

## 41. One-page checklist for release owners

Before opening traffic to a new feature, the release owner can quickly check **ten blocking questions**:

| Question | What must be seen |
| --- | --- |
| 1. Are all assets/entrypoints and data scopes known? | Inventory/reconciliation, unknowns |
| 2. Are trust boundaries and the most dangerous threat scenarios described? | Threat model, security invariants |
| 3. Is there any path bypassing authentication/authorization? | API/worker/admin/DB negative tests |
| 4. Do runtime IAM/DB/KMS/storage enforce least privilege? | Effective permissions, not IaC alone |
| 5. When dependencies fail, does the system fail secure? | Fault-injection results |
| 6. Is PII/secret/cache/export replicated outside policy? | Data lineage, logging/data tests |
| 7. Do audit and detection for privileged actions work? | Event-to-alert canaries, backlog metrics |
| 8. Do rollout/rollback/recovery preserve revocation/deletion? | DR/rollback gates |
| 9. Are critical/high findings and exceptions handled with proper authority? | Risk register, approvals, and expiry |
| 10. Does evidence belong to the exact build/policy/environment being released? | Test run, versions, runtime canary |

**If any mandatory question lacks an evidence-backed answer, the release must not be considered reviewed.** The team can choose to isolate risky features, disable endpoints, or resolve gaps before opening, rather than disabling protection mechanisms.

## 42. Practice exercise — Reviewing an architecture with multiple blind spots

### Problem statement

A hypothetical SaaS platform named **AtlasFlow** processes contract records for multiple tenants. The system has:

- REST API, GraphQL, two background workers, and a support CLI tool.
- PostgreSQL, Redis cache, search index, object storage, and backup to a DR region.
- OAuth/OIDC login; roles Viewer, Editor, and Tenant Admin.
- A shared Policy Service over the internal network.
- A KMS to decrypt files and Secret Manager for provider credentials.
- Audit pipeline sending events to SIEM, with alerts for login failures.

The team reports “95% security achieved” because almost all REST endpoints have authentication middleware. However, you discover:

1. A Viewer changes `documentId` to download another tenant’s file via a GraphQL nested resolver.
2. A worker processes queue messages using a caller-supplied `tenantId`.
3. Redis cache keys contain only `documentId`, without actor/scope.
4. Policy Service timeouts cause middleware to skip authorization for logged-in requests.
5. Runtime DB role has read permissions across all tenants, even though IaC intended narrower grants.
6. Report exports generate signed URLs valid for 48 hours without proven download revocation after permission revoke.
7. SIEM only has HTTP ingress events; no events exist when the worker actually creates files.
8. DR snapshots can restore deleted records and revoked grants.
9. CI runners can read all Secret Manager entries in the production namespace.
10. The team has not tested KMS outages, policy failures, queue replays, or restores.

### Tasks

1. List at least **ten check IDs** across different groups marked `VERIFIED_FAIL` or `NOT_VERIFIED`.
2. Choose the **three most important security invariants** and rewrite them as testable assertions.
3. Redraw the trust boundaries of GraphQL, API, queue, worker, cache, and storage.
4. Write **six negative tests** and **three fault/recovery tests**, including expected outcomes/side effects.
5. Classify at least five findings with relative severity, owner, and closure criteria.
6. Propose two architectural options and compare them on least privilege, fail secure, cost, and operations.
7. Define hard gates before production.
8. Explain why “95% of REST endpoints have authentication” does not equal 95% security-control coverage.
9. Design a way to track evidence freshness when IAM/policy/schema/regions change.
10. Make a release decision: `APPROVE`, `CONDITIONAL`, or `BLOCK`; state the rationale.

### Passing criteria

The submission must include actor/action/resource/tenant context, trusted permission sources, distinction between design and runtime proof, not turning exceptions into passes, and not using overall percentages to hide sensitive data leaks. Learners must specify **no unauthorized side effects** rather than just receiving status 403.

## 43. Suggested solution to the AtlasFlow exercise

### Relevant check IDs

| Discovery | Applicable Check IDs | Status per facts |
| --- | --- | --- |
| GraphQL cross-tenant file read | AUTHZ-03, AUTHZ-07, TEST-03 | VERIFIED_FAIL |
| Worker trusts queue `tenantId` | ASYNC-02, AUTHZ-08 | VERIFIED_FAIL |
| Redis cache lacks scope partitioning | CACHE-02, CACHE-12 | VERIFIED_FAIL/NOT_VERIFIED depending on evidence |
| Policy timeout → allow | FAIL-02, AUTHZ-12 | VERIFIED_FAIL |
| Overly broad DB runtime grants | PRIV-02, DB-12 | VERIFIED_FAIL |
| Signed URL lacks revoke guarantee | API-12, CACHE-04, AUTHZ-09 | NOT_VERIFIED/FAIL per objective |
| Audit missing worker outcome | AUDIT-03, AUDIT-04 | NOT_VERIFIED |
| DR resurrects data/permissions | DR-08, DR-10 | NOT_VERIFIED or VERIFIED_FAIL if reproduced |
| CI reads all production secrets | SEC-04, PRIV-07 | VERIFIED_FAIL |
| Dependency outages untested | TEST-05, FAIL-12 | NOT_VERIFIED |

Not every “could cause a problem” statement already has exploitation evidence. Reviewers must distinguish **observed failure** from **unproven coverage**.

### Three suggested invariants

1. **Cross-tenant isolation:** no tenant A actor may read/download tenant B files via REST, GraphQL, worker, search, or storage without an explicit, approved special grant.
2. **Authorization fail secure:** any protected action lacking a valid policy decision due to timeout/invalid/missing never leaks data or creates unauthorized side effects.
3. **Revocation and deletion integrity:** revoked permissions and deleted data do not continue appearing via cache, queued jobs, new download links, or post-DR restore per defined objectives.

### Nine verification scenarios

| Type | Scenario | Results to verify |
| --- | --- | --- |
| Negative | Tenant A Viewer queries GraphQL document B | Returns no B body/metadata, logs no PII |
| Negative | Send message with spoofed `tenantId` to queue | Worker rejects, performs no unauthorized DB/artifact read |
| Negative | Tenant A requests `documentId` previously cached by Admin B | Does not receive B’s cache entry |
| Negative | Viewer invokes Tenant Admin action | Does not change grants or resource state |
| Negative | Worker DB role queries tenant B table/rows | DB permissions/scope restricted per design |
| Negative | Revoked user downloads file via URL/Download API | Grants no new unauthorized rights; checks old URL limits |
| Fault | PDP timeout/invalid response | `DENY`/`UNAVAILABLE`, never self-permits |
| Fault | KMS unavailable and audit collector offline | No plaintext output, mandatory audit behavior holds |
| Recovery | Restore old snapshot and replay queue | Applies revocations/deletion, does not resurrect data/roles |

### Prioritized findings

**Blockers:** cross-tenant GraphQL leak, policy fail-open, and worker trust of `tenantId`. **High risk:** overly broad DB role, CI wildcard secrets, download revocation, and unproven DR resurrection. Remaining items need owners, tests, and scoped risk reviews. Do not approve production release for flows containing confirmed false permits.

### Explaining the 95% figure

The count of endpoints with authentication middleware is not the total **principal × action × resource × environment × data path** requiring verification; nor does it evaluate effectiveness, workers, DB grants, tenant isolation, or fail-secure behavior. This may represent **middleware deployment coverage** for a set of REST operations, not the system’s security-control coverage.

## 44. Anti-patterns when using the security by design checklist

| Incorrect practice | Why it misleads | Fix by |
| --- | --- | --- |
| Assigning one person to tick all items at sprint end | Lacks context and evidence | Cross-functional review at design stage |
| Passing everything because “using cloud managed” | Managed services do not replace tenant/IAM policies | Threat-specific runtime verification |
| Using security tool counts as KPIs | Does not show which resources controls protect | Unit of coverage and tests |
| Checking only REST | Misses queue/worker/GraphQL/CLI/backups | Complete attack-surface inventory |
| Treating authentication as authorization | Allows BOLA/BFLA | Actor–action–resource–tenant tests |
| Defaulting to N/A when unknown | Hides assets/requirements | `UNKNOWN` with owner and verification plan |
| Having no hard gates | Critical gaps hidden by averages | Block by invariant/risk |
| Using low finding counts to prove safety | Depends on search depth | Evidence coverage, detection gaps |
| Reviewing only IaC without runtime tests | Drift and manual grants are missed | Effective-permission inspection |
| One mocked test → production PASS | Wrong identity/topology | E2E/canary in equivalent scope |
| Counting exceptions as VERIFIED_PASS | Residual risk disappears | Report separately, approval/expiry |
| Testing only status 403 | DB/file/queue side effects still occur | Assert state, artifacts, audit |
| Calling timeouts fail secure | Faults can still commit | Idempotency, unknown, and reconcile |
| Treating cache hits as trustworthy | Permissions may be stale | Scope/freshness/revoke strategy |
| “Has backups” = “DR verified” | Restore/key recovery untested | Restore drill + security gates |
| Hiding critical risks in dashboard scores | Approvers miss blockers | Critical-gap register alongside score |
| Not updating after incidents | Threat model becomes outdated | Retest and supersede decisions |
| Review records lacking owner or status | Unclear who fixes/approves | Evidence, decision lifecycle |

## 45. Closing checklist: 12 questions to answer with evidence

Before closing a review, double-check:

- [ ] **FINAL-01:** Do we know which systems and data are actually within the protection scope?
- [ ] **FINAL-02:** Have all trust boundaries and critical bypass paths been modeled?
- [ ] **FINAL-03:** Do critical invariants have tests and accountable owners?
- [ ] **FINAL-04:** Are identity, authz, and effective IAM verified under actual runtime principals?
- [ ] **FINAL-05:** Do unknown/missing/invalid states or dependency outages lead safely to `DENY`/`UNAVAILABLE`?
- [ ] **FINAL-06:** Do data copies like caches, exports, search, logs, and backups have appropriate policies?
- [ ] **FINAL-07:** Are secret/key lifecycles controlled without leaking values via telemetry/CI?
- [ ] **FINAL-08:** Are queues, workers, async retries, and payment/transaction `UNKNOWN` states handled properly?
- [ ] **FINAL-09:** Does audit emit accurate events by commit/outcome and does detection work end-to-end?
- [ ] **FINAL-10:** Do backup restores preserve revocation/deletion/tenant isolation?
- [ ] **FINAL-11:** Do findings/exceptions have risk owners, deadlines, authority, and closure evidence?
- [ ] **FINAL-12:** Are release gates, canaries, safe rollbacks, and review triggers actually operated?

If you can only answer “probably yes,” record **`NOT_VERIFIED`/`UNKNOWN`** and define the verification step. That is not a failure of the reviewer—it is how the system avoids granting unsubstantiated assurance.

## 46. Conclusion

The **Security by Design Checklist** turns secure design principles into **questions with scope, enforcement points, evidence, and accountability**. It does not require every system to use the same technology, but requires every system to explain soundly **who has what permissions, across which boundaries, where data can go, and what happens when a component is no longer trustworthy**.

Good decisions protect privileges with **least privilege**, start **secure by default**, maintain **defense in depth**, handle failures **fail secure**, and reduce attack surfaces before relying on scanners or dashboards. Those controls must be tested across REST, GraphQL, workers, storage, caches, KMS, audits, and recovery paths as appropriate—not just on one clean endpoint in documentation.

A trustworthy review outcome is not a table with every box checked, but **an evidence-backed release decision**, where unknowns are stated clearly, critical failures truly block, exceptions are never hidden, and every finding has an owner and closure path. When the checklist is used from design through operations, Security by Design becomes **a continuous verification process**, rather than a rubber-stamp sign-off at the end of a project.
