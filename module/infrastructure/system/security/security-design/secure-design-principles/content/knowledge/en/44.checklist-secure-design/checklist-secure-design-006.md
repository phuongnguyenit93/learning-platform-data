# Data, Identity, and Authorization Checklist in Secure Design

## 1. Purpose: Turning security requirements into verifiable conditions

During an architecture review, three questions almost always belong together:

1. **Data:** What data is the system collecting, storing, transmitting, exporting, and deleting? Who owns it and which boundaries protect it?
2. **Identity:** Which human or workload actually performs the operation? From which source and mechanism is that identity proven?
3. **Authorization:** Is that identity allowed to perform a **specific action** on a **specific resource** within a **specific context and time**?

Answering them in isolation makes exploitation paths easy to miss: an API with valid tokens reading another tenant’s invoices; an encrypted database whose application account can export everything; or an mTLS-authenticated worker acting on a stale message whose permissions were revoked.

A **secure design checklist** is a set of questions specifying **target scope, evidence, PASS/BLOCK criteria, and accountable owners**. A checklist is not a promise that “ticking every box guarantees safety”; it helps teams uncover assumptions, design controls, and make verifiable decisions.

This lesson belongs to the **Checklist secure design** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, aiming to apply **least privilege, secure defaults, defense in depth, fail-secure error handling**, identify trust boundaries, reduce attack surfaces, and evaluate architectural decisions before implementation.

**Learning outcomes:** learners can apply a unified checklist to evaluate APIs, services, data pipelines, multi-tenant systems, admin tools, and async processing; distinguish proven controls from unverified assumptions; and design negative tests and release gates ensuring privileges/privacy are never traded away for availability.

> **Foundational rule:** A checkbox may only be marked **PASS** when evidence proves **the required control exists and works on the real execution path**, not merely because a design doc claims so.

## 2. How to use the checklist and review statuses

Each check carries an identifier: **D** for data, **I** for identity, **A** for authorization, **X** for cross-cutting checks, and **V** for verification/release. Depending on risk, a single item may expand into multiple test cases.

### 2.1. Unambiguous statuses

| Status | Definition | How to handle |
| --- | --- | --- |
| **PASS** | Control applies and sufficient evidence exists for the evaluated scope | Attach evidence ID, version, and check date |
| **FAIL** | Counterexample proves boundary breach, missing control, or unmet requirement | Open finding, prioritize remediation |
| **UNVERIFIED** | Insufficient evidence or unrun tests | Never count as PASS; assign owner and deadline |
| **N/A** | Not applicable, with rationale and approver | State assumptions and conditions that would make it apply |
| **ACCEPTED_RISK** | Risk accepted by authorized party within defined scope and duration | Attach compensating measures, review deadline; never convert to PASS |

**Example:** “Single-tenant right now” should not immediately mark all tenant isolation items N/A if data still belongs to distinct customers or shared environments. Clarify the product’s **real tenant definition**.

### 2.2. Record template for one checklist item

```yaml
check_id: A-04
question: "Do all invoice read paths check permissions on the exact resource?"
scope: "production API v1/v2, export worker, and support console"
expected_control: "actor-action-resource-tenant authorization"
evidence:
  - "test-cross-tenant-invoice-read"
  - "domain-PEP-policy-version-12"
  - "data-plane-scoped-query-review"
observed_result: "DENY on cross-tenant invoice; zero side effects"
status: PASS
owner_role: "invoice-service-team"
reviewed_version: "release-candidate-27"
```

This template describes a review record only. **Never put real secrets, tokens, or personal data** inside evidence. A staging PASS does not automatically prove production runs the same policies and effective permissions; explicitly record the environment.

### 2.3. Minimum inputs before reviewing

- List of business flows and critical assets (read, create, update, delete, export, payment, approve).
- Data-flow diagram including entry points, storage, services, queues, external providers, and operators.
- Catalog of users, workload identities, CI/CD, support, and break-glass accounts.
- List of resources, sensitive data fields, tenants/owners, and sources of truth.
- Description of policies/effective permissions, encryption configs, retention, and secrets.
- **Security invariants**: conditions that must never break, even when dependencies fail.
- Planned test suite and how post-denial side effects are verified.

If the architecture lacks any of these inputs, record **UNVERIFIED** or open an action item; never invent assumptions just to fill out the form.

## 3. Architectural map used throughout the lesson

Example multi-tenant invoice SaaS platform consisting of: Browser/API client, Gateway, Identity Provider (IdP), Invoice Service, Authorization Service, Database, Export Worker, Object Storage, Notification Service, Audit Store, and CI/CD.

```mermaid
flowchart LR
    C["User / partner"] -->|B1: HTTP, token, identifiers| GW["Gateway"]
    IDP["Identity Provider"] -->|Identity / keys| GW
    GW -->|B2: verified caller| API["Invoice Service / PEP"]
    API -->|B3: policy question| PDP["Authorization / PDP"]
    PDP --> MEM[("Membership / grants")]
    API -->|B4: scoped query| DB[("Invoice DB")]
    API -->|B5: approved intent| MQ["Queue / outbox"]
    MQ -->|B6: event| W["Export Worker / PEP"]
    W -->|B7: server-chosen prefix| ST[("Object Storage")]
    API --> AUD[("Audit Store")]
    W --> AUD
    CI["CI/CD"] -->|B8: deploy identity| API
    SM["Secret Manager / KMS"] --> API
    SM --> W
```

Boundaries **B1–B8** require answers on **data provenance, identity, permissions, failure conditions, and side effects**. A path authenticated at the Gateway does not make paths to databases, queues, or object storage unconditionally trustworthy.

### 3.1. Data flow and permissions table

| Flow | Data in transit | Untrusted sources | Effect | Combined risks |
| --- | --- | --- | --- | --- |
| Client → API | Invoice ID, token, field updates | Path/body/headers | Read/write data | BOLA/IDOR, mass assignment |
| API → PDP | Actor, action, resource metadata | Unverified context | `ALLOW`/`DENY` decision | Policy uses self-asserted tenant |
| API → DB | Query and tenant scope | Query builder, identifiers | Data-plane access | Missing tenant filter, SQL injection |
| API → Queue | Job, actor/tenant reference | Event producer/legacy adapter | Deferred side effects | Replay, expired permissions |
| Worker → Storage | Export file/key and credentials | Job/message | Creates artifacts | Cross-tenant data export |
| CI/CD → Runtime | Image, config, secrets, roles | Code PR, pipeline inputs | Changes production code/rights | Privilege escalation |

**First review step:** Draw commonly forgotten paths too: legacy APIs, admin/support consoles, direct DB connections, backups/restores, analytics, webhooks, search indexes, caches, and download endpoints.

## 4. Invariants must connect data, identity, and authorization

A good checklist starts with **statements tests can falsify**, not vague wishes like “must be secure.”

Example for the invoice platform:

1. **Confidentiality:** A tenant A principal cannot view lists, details, counts, search snippets, or exports of tenant B without a valid cross-tenant grant.
2. **Integrity:** Only actors with `invoice.approve` on a pending invoice can transition its state, obeying separation of duties where applicable.
3. **Tenant source:** Tenant/resource owner comes from authoritative identities and data, never self-asserted `X-Tenant-ID` or JSON bodies.
4. **Least privilege:** Workloads cannot access unrelated secrets, backups, or grant roles outside approved functionality.
5. **No excess leakage:** Exports and analytics hold only allowed fields, with controlled destinations, recipients, and expirations.
6. **No errors granting access:** Missing tokens, metadata, grants, PDP, or policy versions never turn into `ALLOW`.
7. **Timing:** Expired or revoked grants stop granting permissions within the designed freshness budget.
8. **Side effects:** When authorization denies, no unauthorized database writes, events, objects, or payment operations occur.

### 4.1. Formal invariants

```text
For every principal p, action a, resource r, context c:
    if not authorized(p, a, r, c):
        no protected data or side effect for r may be exposed
        to p through any entry point, queue, cache or version.

For every sensitive output o:
    fields(o) must be a subset of the approved projection
    for its actor, purpose, resource and delivery channel.
```

These apply across **success paths, error paths, retries, failovers, rollbacks, and parallel running versions**. Where approved cross-tenant sharing exists, `authorized` must model explicit grants rather than rigid tenant-equality checks alone.

## 5. Checklist D1 — Data classification and inventory

You cannot protect data whose existence or owner is unknown. Inventory by **data type, locations, source of truth, and who can access it**.

| Code | Check question | Suggested evidence |
| --- | --- | --- |
| **D-01** | Classified data types: public, internal, sensitive, secrets, metadata, personal/business data? | Data inventory and internal classification standard |
| **D-02** | Does every dataset have a business owner, technical owner, source of truth, and usage rationale? | Data catalog/owner mapping |
| **D-03** | Listed **copies** in caches, search, logs, analytics, exports, backups, DLQs, and test environments? | Data-flow map and storage inventory |
| **D-04** | Scoped tenant, workspace, account, region, and environment for each dataset? | Schemas/metadata and tenant model |
| **D-05** | Which fields are client-supplied, server-supplied, or partner-supplied? | Input provenance/DTO map |
| **D-06** | Is data lacking an identified owner/tenant blocked or isolated from sensitive flows? | Missing-owner negative tests |
| **D-07** | Distinguished raw data, derived data, aggregates, and potentially revealing metadata? | Classification by output/sink |
| **D-08** | Have data owners approved recipients and purposes for outbound flows? | Data-sharing approvals, contracts |
| **D-09** | Are dependencies on sensitive data scope-minimized, avoiding copying whole records? | Field projections/code reviews |
| **D-10** | When changing schemas or adding data sources, are inventories/policies updated per release? | Change checklists and ownership |

### 5.1. Why metadata also requires classification

An endpoint returning `404` while search counts, traces, or verbose errors reveal an invoice exists in tenant B still causes **information disclosure**. Customer ID lists, filenames, project slugs, payment statuses, record counts, or pending approval states can leak business intelligence without showing body content.

During reviews, ask: **“Can someone unauthorized to read content still infer data existence, type, volume, or attributes?”**

### 5.2. Quick exercise

Suppose `GET /invoices` returns only Alpha’s items, yet `totalCount` is computed before filtering tenants. Mark:

- `D-03`: `FAIL` if search/aggregations were omitted as a data copy.
- `D-07`: `FAIL` due to unauthorized count metadata.
- `A-04`/`A-09` (below): `FAIL` if resource authorization misses queries/aggregations.

Do not fix this merely by hiding `totalCount` in the UI; fix backend calculation scope and test other paths.

## 6. Checklist D2 — Minimization, purpose, and data lifecycle

**Data minimization** shrinks blast radius: data not stored cannot leak from that system. However, “delete everything as early as possible” does not always fit business recordkeeping, recovery, or legal obligations; classify by purpose, policy, and jurisdiction.

| Code | Question | Verification |
| --- | --- | --- |
| **D-11** | Does each collected field have a clear, approved business purpose? | Data–purpose mapping |
| **D-12** | Do APIs return only fields needed by the actor/action, without serializing full entities? | Response projection tests |
| **D-13** | Do workers/search/analytics use aggregates or redacted data when sufficient instead of full PII? | Pipeline contracts |
| **D-14** | Do retention and deletion rules cover primary, cache, export, DLQ, logs, and backups? | Lifecycle runbooks, TTL evidence |
| **D-15** | Does deletion/anonymization account for backups and restoring historical data, with stated limits? | Backup/recovery policies |
| **D-16** | Is data prevented from reuse for new purposes without proper basis/approval? | Use-case reviews |
| **D-17** | Is data lineage traceable for copies or sensitive derived outputs? | Lineage maps and export ownership |
| **D-18** | Do test/staging environments use synthetic or protected data instead of ad-hoc copied prod PII/secrets? | Environment/data controls |
| **D-19** | Does cleanup exist for orphaned objects, expired grants, and export jobs? | Scheduler/TTL tests |
| **D-20** | Does deletion avoid erasing data/logs needed for audit and recovery per policy? | Approved retention & deletion tests |

### 6.1. Read-output minimization example

A revenue report API needs only `invoice_id`, `total_minor`, `status`, and period. Returning `customer_identity_document` or `payment_method_token` increases risk without improving the report.

```python
# ILLUSTRATIVE: Map only permitted fields to the DTO.
def to_finance_summary(invoice, decision):
    require(decision.allows("invoice.read_summary", invoice.id))
    return {
        "invoice_id": invoice.id,
        "total_minor": invoice.total_minor,
        "status": invoice.status,
    }
```

In production code, `decision` must bind to principal/tenant/resource and be fresh enough. Field selection in responses is the last defense; DB queries/projections should also narrow fetched data where feasible.

## 7. Checklist D3 — Data crossing trust boundaries

**Input validation** is only part of data protection. Verify **provenance, representation, allowed values, and sinks**:

| Code | Question | Technique/evidence |
| --- | --- | --- |
| **D-21** | Do HTTP bodies, headers, paths, and queries enforce size, depth, and processing-time limits? | Gateway/framework limits, malformed input tests |
| **D-22** | Strict schema per operation, preventing mass assignment of server-owned fields? | DTO allowlists and extra-field tests |
| **D-23** | Consistent handling of types/integers/Unicode/canonicalization between gateway and services? | Parser differential tests |
| **D-24** | Do database queries use parameter binding, and dynamic identifiers use allowlists? | Code scans and injection tests |
| **D-25** | Is data encoded **per output context** (HTML, JSON, CSV, shell...) rather than “generic sanitization”? | Sink-specific tests |
| **D-26** | Do client-chosen URLs/network destinations enforce anti-SSRF policies and restricted egress? | Destination allowlists, network tests |
| **D-27** | Do consumers verify event schemas, producers, resource bindings, and replays? | Queue tests |
| **D-28** | Do webhooks verify source, signatures, and business state rather than trusting `success=true` in body? | Invalid-signature/replay tests |
| **D-29** | Does cross-boundary data constrain fields/recipients/purposes and TTL? | API/event contracts |
| **D-30** | When parsers, target data, or mappings are missing/unclear, avoid defaulting to high-privilege values? | Unknown/indeterminate tests |

### 7.1. Enforce where effects happen

If the Gateway validates `invoiceId` is a valid string, the domain service must still check **who owns that invoice and what rights the actor holds**. If an exporter receives a schema-valid event, the worker must still check export rights and job intent. **Valid input ≠ authorized operation.**

### 7.2. Avoiding parser differentials

A proxy may interpret duplicate JSON keys or percent-encoded paths differently from downstream services. When layer A authorizes one ID while layer B acts on another, controls can be bypassed. Design unambiguous representation contracts, reject ambiguous inputs, use maintained parsers, and run cross-gateway–service integration tests.

## 8. Checklist D4 — Encryption, keys, and storage protection

Encryption protects confidentiality in transit and at rest under matching threat models, yet **does not replace authorization**: anyone holding decryption credentials and read access can still obtain plaintext.

| Code | Question | Evidence |
| --- | --- | --- |
| **D-31** | Do sensitive data paths use TLS or appropriate transport protection with verified peers? | TLS/service-to-service configs, handshake tests |
| **D-32** | Is sensitive stored data encrypted per threat model and organizational policy? | Storage/DB encryption configs |
| **D-33** | Do keys/secrets have owners, scopes, and separation between management and usage rights? | KMS/IAM grant reviews |
| **D-34** | No hardcoded passwords/tokens/private keys in repos, images, CI logs, or client bundles? | Secret scanning and build artifact reviews |
| **D-35** | Do credentials, certs, and signing/encryption keys have rotation/revocation by type? | Key lifecycle/runbooks and drills |
| **D-36** | When rotating encryption keys, do old data and backups retain verified decryption/restore paths? | Rewrap/restore tests |
| **D-37** | Is key access scoped by workload, environment, tenant, or purpose where required? | KMS/secret-manager negative tests |
| **D-38** | Do object storage, backups, snapshots, replicas, and exports avoid public exposure or wildcards? | Data-plane IAM/ACL tests |
| **D-39** | Do signed URLs or bearer capabilities enforce method/resource scope, TTL, and log omission? | URL issuance/download tests |
| **D-40** | Are audits/read permissions for encrypted vs decrypted data properly configured? | Access evidence and audit policies |

### 8.1. Separating rotation types

- **DB passwords/API keys:** control creation, distribution, switching, draining, revocation, connection pools, and active sessions.
- **JWT signing keys:** publish the new public verification key before issuers sign with the new key; protect `kid`/issuer/audience and never fail open.
- **TLS/mTLS:** check trust chains/SANs, listener reloads, and trust-bundle overlaps when rotating CAs.
- **KMS encryption keys:** historical data/backups may still depend on old keys for decryption; never destroy them without restore evidence.

If a secret is suspected compromised, emergency procedures may demand immediate revocation despite downtime. Never keep a compromised credential alive merely to satisfy “zero downtime” goals.

## 9. Checklist D5 — Tenants, caches, search, exports, and backups

A multi-tenant system does not achieve isolation merely by having a `tenant_id` column. Copies and egress paths must enforce equivalent scopes.

| Code | Question | Key test |
| --- | --- | --- |
| **D-41** | Do resource tenants come from authoritative sources rather than self-asserted requests? | Body/header tenant spoofing |
| **D-42** | Do DB queries/joins/constraints enforce tenant scope, preventing cross-links? | Cross-tenant SQL/integration tests |
| **D-43** | If RLS is used, do runtime roles avoid bypassing it and pools avoid leaking tenant sessions? | DB role/RLS negative tests |
| **D-44** | Do cache hits preserve domain authorization and scope cache keys/projections? | Warm cache in tenant A, request in B |
| **D-45** | Do search filters, counts, facets, pagination, suggestions, and snippets show only permitted data? | Search cross-tenant tests |
| **D-46** | Do export jobs check permissions across all resources, fields, and recipients? | Mixed-tenant export tests |
| **D-47** | Are storage keys/prefixes server-chosen and downloads separately authorized? | Object guessing/signed URL tests |
| **D-48** | Do analytics/reports/BI and backups/restores have clear scope, ACLs, and operators? | BI/backup role audits |
| **D-49** | Do data migrations/reindexes/rollbacks avoid misassigning owners or restoring old grants? | Mixed-version/replay tests |
| **D-50** | Do quotas/bulkheads/rate limits stop one tenant from easily starving others? | Tenant load isolation tests |

### 9.1. How a single cache key can break a good design

```python
# UNSAFE if IDs collide across tenants or responses depend on permissions.
key = f"invoice:{invoice_id}"

# Illustrative: cache of an authorized projection bound to full scope.
key = cache_key(
    tenant_id=decision.allowed_tenant,
    resource_id=invoice_id,
    action="invoice.read_detail",
    field_scope=decision.allowed_fields,
    policy_version=decision.policy_version,
)
```

Not every cache needs a principal ID: internal data can be cached and **authorized on every read**. However, if caching **permission-trimmed responses directly**, cache keys/TTLs/invalidation must cover every attribute affecting the result. A cache hit must never be a bypass.

## 10. Checklist I1 — User identity and login

**Authentication (authn)** proves identity per policy, not that the actor may do everything. This checklist focuses on trust sources and identity lifecycles.

| Code | Question | Evidence/test |
| --- | --- | --- |
| **I-01** | Listed all human identities: users, admins, support, auditors, partners, service operators? | Identity inventory |
| **I-02** | Does login match risk and threat model (e.g., MFA/phishing-resistant where needed)? | Auth policy and login flow tests |
| **I-03** | Are accounts, recovery info, and factor enrollment protected against spoofing/takeover? | Account recovery reviews |
| **I-04** | Are sessions issued, bound, expired, and revoked per policy? | Session lifecycle tests |
| **I-05** | Never trust user IDs, roles, or tenants asserted by raw headers/bodies/cookies? | Spoofing tests |
| **I-06** | Handled users belonging to multiple tenants with verified active tenants? | Membership/context tests |
| **I-07** | Do disabled accounts/departing staff lose login and effective rights within required limits? | Deprovisioning/expiry tests |
| **I-08** | Appropriate brute-force/credential-stuffing controls without arbitrary lockouts of innocent users? | Rate-limit/account protections |
| **I-09** | Do password/MFA/reset/recovery flows avoid inadvertently granting elevated rights? | Recovery abuse tests |
| **I-10** | Separated normal vs privileged identities where needed, auditing sensitive operations? | Admin identity reviews |

### 10.1. Session cookies and web applications

For cookie-based sessions, review `Secure`, `HttpOnly`, and `SameSite` flags in context; protect state-changing operations against CSRF as needed; check session fixation, logout, and session lifetimes. `SameSite` is not a complete replacement for all CSRF defenses.

For mobile/API apps using bearer tokens, evaluate token storage, audience/scope, refresh flows, logging paths, and revocation conditions. Never place long-lived bearer secrets in URLs, traces, or analytics.

### 10.2. Multi-tenant membership does not merge privileges

For example, user `alice` holds `viewer` in tenant Alpha and `editor` in tenant Beta. When active tenant is Alpha, the API must never use Beta’s editor role to edit Alpha’s invoices. Tenant selection must bind to the **verified** principal/session, and resources must be looked up from authoritative sources.

## 11. Checklist I2 — Workload identity and service-to-service

Workloads include services, jobs, containers, CI runners, automation, and connectors. Shared secrets hinder revocation, obscure ownership, and expand blast radius.

| Code | Question | Evidence/test |
| --- | --- | --- |
| **I-11** | Does each service/worker/CI job have a duty-fitting identity without unreasonable shared high-privilege secrets? | Workload identity inventory |
| **I-12** | Does service-to-service auth verify peers/workloads, correct audience/issuer/scope, or mTLS policies? | Internal call tests |
| **I-13** | Are workloads granted secrets by need, environment, and duration—no prod secrets in staging? | Secret-manager IAM |
| **I-14** | Never use internal IPs, service names, or self-asserted headers as sole proof of identity? | Internal spoofing tests |
| **I-15** | Do runtime services lack unneeded rights to create roles, edit policies, manage secrets, or deploy? | Effective IAM/role tests |
| **I-16** | Are CI PR runners denied production secrets or release credentials? | Untrusted PR negative tests |
| **I-17** | Do role assumptions and trust policies prevent other principals from self-escalating? | Trust-chain/assume-role tests |
| **I-18** | Do workload credentials have rotation/revocation, audits, and stay out of images/logs? | Lifecycle evidence |
| **I-19** | Are in-process libraries/plugins evaluated for privileges and untrusted inputs? | Dependency/trust boundary reviews |
| **I-20** | When one service is compromised, is blast radius bounded by DB, network, secrets, and IAM scopes? | Least privilege + containment tests |

### 11.1. Two identities in one request

When Order Service calls Billing Service, at least two exist:

- **Workload identity:** Order Service is the authenticated caller.
- **Business actor/intent:** The user or task authorized to read the invoice.

Authenticating the workload alone is insufficient; if Billing uses a powerful DB account to fetch an invoice ID forwarded by Order without checking business authorization, a **confused deputy** results.

Internal contracts should include protected actor/intent references, action, resource, tenant binding, and expiry. The callee must verify intent provenance rather than trusting `X-User-ID` from a raw request just because it arrived over a private network.

## 12. Checklist I3 — Tokens, verification keys, and credential lifecycle

Tokens and credentials are sensitive material exploitable even when UI controls lock features down.

| Code | Question | Evidence/test |
| --- | --- | --- |
| **I-21** | Are tokens verified for issuer, audience, expiry, signature, and algorithm allowlist? | Invalid-token/algorithm tests |
| **I-22** | Do verifiers use keys/JWKS only from trusted sources, never letting `kid` pick arbitrary secrets or token-supplied URLs? | Unknown-kid/key-confusion tests |
| **I-23** | Do access tokens/refresh tokens/sessions have defined scopes, TTLs, and revocation procedures? | Token lifecycle/revocation tests |
| **I-24** | Is secret rotation coordinated so verifiers and issuers do not drift out of bounds? | Key rotation/JWKS cache tests |
| **I-25** | Are exchanged/delegated tokens kept from replicating across wrong-audience downstreams? | Delegation flow reviews |
| **I-26** | Do new credentials never carry broader scopes than old ones without approval? | Rotation permission diffs |
| **I-27** | Do logout, password resets, role changes, and deprovisioning match session/token contracts? | Auth lifecycle tests |
| **I-28** | Are operator credential accesses bounded and break-glass actions audited? | IAM reviews and emergency drills |
| **I-29** | Kept tokens/credentials out of error bodies, traces, metrics, customer logs, or uncontrolled signed URLs? | Sensitive-data leakage tests |
| **I-30** | When credentials are suspected compromised, can rights be revoked/reduced and active sessions handled per policy? | Emergency runbooks |

### 12.1. The “signed JWT means trust every claim” fallacy

A validly signed JWT can still have the wrong audience, be expired, belong to another issuer, or carry an old role no longer valid for the current resource. Never infer `role=admin` in a token means rights across all tenants. Authorization must inspect policies and **resource context**, especially for sensitive data.

### 12.2. Summary of signing key rotation

With asymmetrically signed JWTs, issuers usually **publish the new public key first**, wait for verifiers to pick it up, and then sign new tokens with the new private key, retaining the old public key while old tokens remain valid per policy. If an old private key is compromised, accepting old tokens may have to end early to block forgery—never prioritize absolute availability by keeping a compromised key active.

## 13. Checklist I4 — Provisioning, deprovisioning, support, and emergencies

Identity risks do not stop at login: many incidents arise from unowned accounts, forgotten temporary grants, legacy automation, or support tools crossing tenants.

| Code | Question | Verification |
| --- | --- | --- |
| **I-31** | Are identities created/updated/locked/deleted per owners and authoritative HR/partner feeds? | Joiner–mover–leaver tests |
| **I-32** | Do roles and tenant memberships change via proper approvals without self-approval of privileges? | Admin change tests |
| **I-33** | Do service, bot, and partner accounts have owners and review dates, with no orphaned credentials? | Identity inventory reconciliation |
| **I-34** | Are lingering privileges or long-unused valid credentials detected? | Usage evidence and access reviews |
| **I-35** | Is support access bound by ticket/purpose, resource, time, and fields—never all tenants by default? | JIT policies and negative tests |
| **I-36** | During legitimate impersonation/delegation, are acting-as and original operator clearly recorded? | Trace/audit integrity tests |
| **I-37** | Does break-glass use strong auth, minimal possible scope/resources, alerts, and post-review? | Emergency access drills |
| **I-38** | When revoking JIT grants, are remaining sessions/tokens/caches/jobs handled within stated bounds? | Revocation propagation tests |
| **I-39** | Are effective permissions of cloud roles, KMS, DB, CI, and IAM resource policies checked periodically? | Access reviews / drift reports |
| **I-40** | Does identity lifecycle avoid single-person accounts as single points of failure? | Recovery and succession designs |

**Note:** “Permission unused in 90 days of logs” is a review signal, not proof it is unnecessary. A disaster recovery right may be rarely used; the solution is **rehearsed JIT/break-glass**, rather than keeping standing admin credentials or deleting without a replacement plan.

### 13.1. Bounded support request template

```yaml
# Illustrative grant record, not a directly accepted token.
subject: support-operator-4
purpose: investigate_invoice_sync
ticket: INC-210
tenant: alpha
resources: [inv-a-19]
actions: [invoice.read_redacted]
not_before: "2026-12-03T08:00:00Z"
expires_at: "2026-12-03T10:00:00Z"
approval: approved_by_authorized_on_call
audit_required: true
```

Never accept those values from a request body as a grant. The system must store/issue grants from an authoritative source and verify state, expiration, issuer, and conditions before side effects.

## 14. Checklist A1 — Authorization models and default-deny principle

**Authorization (authz)** answers “may this subject perform this action on this resource in this context?” It differs from authentication and input validation. A logged-in user holding role `finance` and submitting a valid ID can still be **unauthorized to view that specific invoice**.

| Code | Question | Evidence |
| --- | --- | --- |
| **A-01** | Narrow action catalog: `read_detail`, `export`, `approve`, `refund`, `grant`? | Permission matrix |
| **A-02** | Do all sensitive actions have resource scopes and business-owner sign-off? | Actor–action–resource mapping |
| **A-03** | Do policies default deny for protected actions and handle `UNKNOWN`/`INDETERMINATE` safely? | Missing-policy tests |
| **A-04** | Are permissions decided on **real resources** rather than just roles/routes? | BOLA/IDOR negative tests |
| **A-05** | Do tenant, owner, status, classification, and roles come from authoritative sources? | Provenance reviews |
| **A-06** | Are direct/inherited/resource-policy/assumed-role grants analyzed under platform semantics? | Effective-permission analysis |
| **A-07** | Are explicit denies, exceptions, and conflicts resolved intentionally per policy engine? | Policy decision tests |
| **A-08** | Do cross-tenant sharing/delegation have explicit grants, authorized issuers, and clear actions/resources/expiries? | Grant lifecycle tests |
| **A-09** | Are list/search/count/aggregate endpoints scoped as well, not only detail endpoints? | Metadata leakage tests |
| **A-10** | Are owners and review workflows defined when adding actions, roles, principals, or API versions? | Change records and policy reviews |

### 14.1. RBAC, ABAC, and ReBAC should complement each other

- **RBAC:** role `invoice_editor` may permit editing drafts generally.
- **ABAC:** only when `resource.status == DRAFT` and `resource.tenant == verified_tenant`.
- **ReBAC:** actor has relationship `assigned_editor` or a grant created by a valid issuer.

One decision may require all three. Not every system needs a central PDP; a policy library inside domain services can work. The mandatory condition is **consistent, verifiable enforcement points**.

### 14.2. Five-dimensional permission specification

```text
authorize(
  subject = verified_principal,
  action = invoice.update_draft,
  resource = authoritative_invoice_metadata,
  context = {verified_tenant, assignment, workflow_state},
  time = trusted_evaluation_time
)
```

Permission `invoice.update_draft` does not implicitly include `invoice.approve`, `invoice.export`, or `membership.manage`. Separating actions makes matrices and tests concrete, shrinking impact if credentials leak.

## 15. Checklist A2 — Permission matrix and separation of duties

Matrices represent **expected access**, which must then be reconciled against effective permissions and runtime behavior.

| ID | Principal | Action | Resource + conditions | Outcome |
| --- | --- | --- | --- | --- |
| M01 | Alice/viewer Alpha | `invoice.read_summary` | Alpha invoice shared with Alice | ALLOW |
| M02 | Alice/viewer Alpha | `invoice.update_draft` | Alpha invoice | DENY |
| M03 | Alice/viewer Alpha | `invoice.read_detail` | Beta invoice without grant | DENY |
| M04 | Bob/editor Alpha | `invoice.update_draft` | Assigned Alpha draft, editor fields only | ALLOW |
| M05 | Bob/editor Alpha | `invoice.approve` | Invoice Bob created himself, SoD policy | DENY |
| M06 | Carol/approver Alpha | `invoice.approve` | PENDING Alpha invoice created by another, within threshold | ALLOW |
| M07 | Partner B | `report.read_summary` | Shared Alpha report, unexpired grant | ALLOW by fields |
| M08 | Partner B | `report.export_full` | Raw Alpha invoice set | DENY |
| M09 | Export Worker | `object.write` | Approved job prefix | ALLOW per job |
| M10 | Export Worker | `object.read_backup` | Production backup bucket | DENY |
| M11 | PR Runner | `test.execute` | Sandbox without prod secrets | ALLOW |
| M12 | PR Runner | `deployment.production_apply` | Production cluster | DENY |
| M13 | Support/JIT | `invoice.read_redacted` | Invoice on valid ticket, unexpired | Conditional ALLOW |
| M14 | Support/JIT | `secret.read_all` | Organization-wide secret vault | DENY |

### 15.1. Questions to answer before approving the matrix

| Code | Question | Test |
| --- | --- | --- |
| **A-11** | Does every `ALLOW` have a valid task and owner rather than “used to need it”? | Business sign-off |
| **A-12** | Is each permission scoped by action/resource/tenant/field/time instead of unnecessary wildcards? | Permission lint + reviews |
| **A-13** | Are self-approval, self-granting, and conflicts of interest blocked in workflows? | SoD negative tests |
| **A-14** | Do multi-tenant users avoid merging roles across tenants? | Multi-membership tests |
| **A-15** | Are user domain permissions separated from workload technical rights? | Confused-deputy tests |
| **A-16** | Is delegation controlled so grantees cannot grant broader rights than grantors? | Delegation escalation tests |
| **A-17** | Can any identity escalate indirectly via CI, secrets, role assumption, or policy edits? | Privilege path reviews |
| **A-18** | Do exceptions/JIT have rationale, scope, expiry, audit, and post-review? | Expired exception tests |
| **A-19** | Are effective permissions reconciled against the expected matrix in target environments? | IAM/DB/ACL snapshots |
| **A-20** | Do positive tests ensure “deny all” does not break business operations? | Golden-path tests |

### 15.2. A role lacking `admin` can still escalate

A PR Runner lacks direct `prod.deploy`, yet it can edit release workflows, push images under tags deployments auto-pull, or read a deployment controller’s token. Reviewers must trace **feasible privilege paths**, not just look at one `Action: deploy` line.

## 16. Checklist A3 — Enforcement at API, database, and field levels

Authorization must happen **before side effects occur** and where trustworthy data exists to decide.

| Code | Question | Evidence |
| --- | --- | --- |
| **A-21** | Do all API versions/routes and batch/admin endpoints enforce domain-level authz? | Entry-point coverage inventory |
| **A-22** | Are path/query IDs never treated as access rights merely for valid format? | IDOR tests |
| **A-23** | Do update DTOs prevent clients from writing `tenant_id`, `owner_id`, `approved_by`, `role`? | Mass-assignment tests |
| **A-24** | Are field-level read/write projections applied across list, detail, export, cache, and search? | Field-scope tests |
| **A-25** | Do runtime DB accounts hold only needed rights, distinct from migration/backup/admin roles? | Data-plane grant checks |
| **A-26** | Do DB queries/transactions enforce tenant, owner, status, and version? | Concurrent update/tenant tests |
| **A-27** | Does authorization avoid living solely at the Gateway when internal/queue/direct access exists? | Bypass-path tests |
| **A-28** | When resources do not exist or lack access, do errors/metadata avoid leaking out-of-scope data? | Error and timing reviews |
| **A-29** | Do signed URLs/downloads/exports verify recipients and resources too? | Artifact access tests |
| **A-30** | Are permissions checked at execution using current data rather than vague snapshots? | TOCTOU/revalidation tests |

### 16.1. Safe read path pseudocode

```python
def get_invoice(request):
    principal = require_verified_principal(request)
    invoice_id = parse_invoice_id(request.path.invoice_id)

    # Never read tenant/role from raw headers or body.
    metadata = invoice_repository.load_auth_metadata(invoice_id)
    if metadata is None:
        return safe_not_found()

    decision = authorizer.decide(
        subject=principal,
        action="invoice.read_detail",
        resource=metadata,
        context=verified_context(request),
    )
    if not decision.valid_allow_for(metadata.id, metadata.tenant_id):
        return safe_denial()

    # Additional data-plane defense, scope, and field projection.
    invoice = invoice_repository.read_scoped(
        invoice_id=metadata.id,
        tenant_id=decision.allowed_tenant,
        fields=decision.allowed_fields,
        expected_version=metadata.version,
    )
    if invoice is None:
        return safe_conflict_or_reauthorize()
    return serialize_allowed_fields(invoice, decision.allowed_fields)
```

This is **pseudocode**. In real implementations, `metadata` and permission decisions must be protected from races; field-read rights can vary by state. Use policies/DB transactions or suitable verification to bind operations to the exact resource checked.

### 16.2. Illustrative conditional write

```sql
UPDATE invoices
SET description = :validated_description,
    version = version + 1
WHERE invoice_id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'DRAFT'
  AND version = :expected_version;
-- Succeeds only when exactly one row is updated.
```

Tenant/state/version predicates help prevent TOCTOU, yet do not replace business authorization: another user in the same tenant may still lack `invoice.update_draft`. `:verified_tenant_id` must come from an authoritative source, never from the body.

## 17. Checklist A4 — Authorization across services, queues, and delegation

A service with mTLS and strong DB credentials can still be abused if it accepts commands from weaker callers without checking **business intent**.

| Code | Question | Evidence |
| --- | --- | --- |
| **A-31** | Does the receiver authenticate **workload identity** rather than trusting private IPs? | Service-to-service auth tests |
| **A-32** | Does the receiver verify business actor/intent, action, resource, tenant, and scope pre-side-effect? | Confused-deputy tests |
| **A-33** | Does delegation context verify source/integrity/audience/expiry? | Tampered delegation tests |
| **A-34** | Do queue producers/consumers have ACLs, schema/versioning, and event integrity per design? | Message origin tests |
| **A-35** | Does the worker read tenant/resource from approved authoritative jobs rather than trusting raw messages? | Message tenant spoofing |
| **A-36** | Do retries, replays, DLQs, and out-of-order events avoid re-granting access or duplicating effects? | Replay/idempotency tests |
| **A-37** | When grants are revoked after enqueueing, is continue/cancel policy clearly defined? | Revocation-during-job tests |
| **A-38** | Do webhooks verify authenticity and reconcile against business state before writing? | Invalid signature/state tests |
| **A-39** | Do outboxes/queues/workers share one source of truth and durability criteria for approved operations? | Crash/recovery tests |
| **A-40** | Do services holding overly broad technical rights have extra guardrails and blast-radius plans? | Workload compromise scenarios |

### 17.1. Export job protected across boundaries example

```mermaid
sequenceDiagram
    actor User as User Alpha
    participant API as Invoice API
    participant PDP as Authorization
    participant J as Job Store
    participant MQ as Broker
    participant W as Export Worker
    participant S as Storage
    User->>API: POST /exports {invoice_ids}
    API->>PDP: actor + export + each invoice + tenant
    PDP-->>API: allow/deny + field scope
    API->>J: Save approved intent + outbox
    J-->>MQ: Event with job_ref
    MQ->>W: Can redeliver, delay or reorder
    W->>J: Load job, verify scope and validity
    W->>S: Write scoped object once
    User->>API: GET /exports/{job_id}/download
    API->>PDP: Authorize download on export job
    PDP-->>API: Decision
    API-->>User: Only permitted file/URL
```

A message carrying `tenant_id=alpha` and `job_ref=123` **is not a credential**. The worker verifies the job from an authoritative source, workload identity, scope, expiry, and state; storage keys are server-chosen. Downloads require a separate decision. If the worker crashes after writing the file but before ACK, retries must not publish extra files or widen access.

### 17.2. Never reuse user tokens indefinitely inside queues

Some background tasks may finish based on an approved **business intent**; others require reauthorization at execution time. That rule must be explicit per action and risk. Never copy a user’s long-lived bearer token into a queue message and assume it stays authorized forever.

## 18. Checklist A5 — Privileged rights, policy changes, and revocation

| Code | Question | Evidence/test |
| --- | --- | --- |
| **A-41** | Who can create/edit policies, roles, group memberships, or resource grants? | Control-plane IAM |
| **A-42** | Is a tenant A admin blocked from acting on tenant B resources? | Cross-tenant admin tests |
| **A-43** | Can users self-escalate, self-approve privilege changes, or alter trust policies? | Self-escalation tests |
| **A-44** | Do JIT/break-glass grants have scope, TTL, approval, audit, and termination rules? | Privileged-access tests |
| **A-45** | Are delegated admins blocked from granting permissions exceeding their own? | Grant escalation tests |
| **A-46** | Do role/permission edits have versioning, peer review, and invariant-preserving rollbacks? | Policy deployment reviews |
| **A-47** | Do revoked permissions propagate across caches, tokens, and workers within measured limits? | Revocation latency tests |
| **A-48** | Can emergency disable block compromised principals without creating admin fallbacks? | Incident drills |
| **A-49** | Do policy-decision audits record at least actor, workload, action, resource reference, and policy version? | Audit evidence |
| **A-50** | Is there recertification for rarely used, long-lived, orphaned grants and exceptions? | Periodic access reviews |

**Note on segregation of duties:** an invoice creator might simultaneously hold an `approver` role, yet that does not permit approving invoices they created themselves. Likewise, pipeline editors should not unilaterally alter production approval criteria and sign artifact releases with an uncontrolled identity.

## 19. Checklist X1 — Cross-cutting scenarios across data, identity, and authorization

Bugs often emerge only when two or three control groups **fail to align**. Checklists should include end-to-end scenarios.

| Code | Cross-cutting scenario | Invariant to prove |
| --- | --- | --- |
| **X-01** | Valid tenant A token + tenant B resource ID | No B data/metadata read, written, or leaked |
| **X-02** | User in both A/B sends request with active tenant A | Never auto-uses B’s privileges on A’s resources |
| **X-03** | Service A calls B with valid workload credential | B still checks actor/intent and resource scope |
| **X-04** | Role-based admin + self-created record | Separation of duties still enforced |
| **X-05** | Encrypted data + app account with full read rights | Narrow data-plane privileges; never equate encryption with authz |
| **X-06** | Search index/cache from tenant B + request from A | Hits/counts/facets/fields reveal nothing about B |
| **X-07** | Approved export job + overly broad worker account | Exports only granted resources/fields |
| **X-08** | Revoked role + old queued job | Never grants access past timing policy |
| **X-09** | Live signed URL + revoked download grant | Follows TTL/revocation contract; no false revocation promises |
| **X-10** | Tenant metadata missing during failover | Never auto-assigns owner from raw headers |
| **X-11** | DB/cache returns data from older version | Never uses stale ACLs past freshness policy |
| **X-12** | CI PR can modify deploy manifest | Cannot read prod secrets or deploy unlawfully |
| **X-13** | Ticket-scoped support access + out-of-ticket data | Proper denial, redaction, and audit |
| **X-14** | Validly signed provider webhook + mismatched reference/amount | Never updates another intent’s business state |
| **X-15** | Backup restore containing previously revoked grants | Never recreates revoked permissions on restore |

### 19.1. Analyzing a compound failure

**Context:** Alpha user sends `GET /invoices/inv-beta-19`. Gateway authenticates Alpha’s token; Billing Service receives `X-Tenant-ID: beta` from Order Service, uses a DB account holding `SELECT` on all tenants, and returns Beta’s record.

**Broken in three places:**

- **Data:** No scoped query or RLS controlling resource tenant.
- **Identity:** Tenant header lacks valid provenance; workload identity cannot speak for user permissions.
- **Authorization:** Billing does not check `invoice.read_detail` on the actual invoice.

**Simultaneous fix:** verify principal/active tenant; look up invoice metadata from authoritative sources; enforce domain authorization in Billing; apply tenant-scoped queries and shrink DB permissions; run negative tests across both API and internal call paths. Fixing only one header is insufficient while other bypasses remain.

## 20. Checklist X2 — Faults, races, rollbacks, and recovery modes

**Fail securely** means when permissions cannot be proven, **never execute out-of-scope sensitive actions**. It does not mean denying all public content, yet fallbacks must be pre-designed and approved.

| Code | Failure mode | Disallowed behavior | PASS criterion |
| --- | --- | --- | --- |
| **X-16** | PDP timeout | `except: return ALLOW` | Zero unauthorized side effects |
| **X-17** | Membership store fails | Trusting role/tenant from request body | No privilege self-escalation |
| **X-18** | Secret manager fails | Using hardcoded admin credentials | No data/identity scope expansion |
| **X-19** | Primary database failover | Reading stale grants and allowing sensitive ops | Enforce consistency contract or deny |
| **X-20** | Owner/tenant changes between check and write | Writing to an out-of-scope resource | Transactions/conditional updates |
| **X-21** | Queue retry/replay | Emitting duplicate events/files/charges | Idempotency at side-effect point |
| **X-22** | Partial rollback | Re-enabling v1 route lacking authorization | Rollback gates preserve invariants |
| **X-23** | Audit sink fails | Reporting audit succeeded without persisting | Durable buffer/deny per policy |
| **X-24** | Stale cache post-revocation | Serving old permissions indefinitely | Verified TTL/freshness limits |
| **X-25** | Old encryption key disabled | Unable to decrypt backup data | Restore/recovery evidence pre-revocation |
| **X-26** | CDN/storage URL leaked | No authz when downloading private data | Scope/TTL + controlled URL issuance |
| **X-27** | Search index lag | Returning snippets of revoked resources | Reauthorize or deny within bounds |

### 20.1. TOCTOU cannot be solved with two if statements

```text
T1: API checks invoice belongs to tenant Alpha and status=DRAFT.
T2: Worker moves owner/status via a valid workflow.
T3: API writes based on the check at T1.
Result: mutation may apply to an ineligible state.
```

For sensitive updates, use transactions/locks/conditional updates or appropriate synchronization with expected version, tenant, and state. Where cross-service transactions are impossible, use business intents, state machines, idempotency, and verification where side effects happen.

### 20.2. Recovery and rollbacks are part of policy

Once roles/grants are revoked, older backups still contain previously valid privileges. Restoring data or rolling back code without reconciling current policy can **resurrect cancelled permissions**. Recovery plans must identify the source of truth, how replays/merges apply, and how to stop older versions unaware of `REVOKED` states from becoming bypasses.

## 21. Prioritized review workflow

A long checklist is useless if every item receives equal weight without scope context. Run reviews in seven steps:

1. **Define:** Pick business journeys, sensitive assets, and high-privilege trust boundaries.
2. **Model:** Draw data flows, identity flows, and authorization/side-effect points; record all entry points.
3. **Specify:** Set security invariants, action catalogs, tenant/resource scopes, and failure semantics.
4. **Design:** Specify PEPs, authoritative data, credential scopes, storage/queue policies, TTLs, and audits.
5. **Verify:** Run positive/negative/fault tests at API, data plane, and workers; inspect side effects.
6. **Decide:** Record `PASS`/`FAIL`/`UNVERIFIED`/`N/A`/`ACCEPTED_RISK` with evidence, owners, and deadlines.
7. **Operate:** Monitor policy drift, grant/secret lifecycles, revocations, incidents, and re-review on change.

```mermaid
flowchart TD
    A["Scope assets + entry points"] --> B["Map data / identity / authz boundaries"]
    B --> C["Security invariants + expected matrix"]
    C --> D["Controls in gateway, domain, DB, queue, storage"]
    D --> E["Positive + negative + fault tests"]
    E --> F{"All release gates supported?"}
    F -->|No| G["Finding, owner, remediation / approved exception"]
    G --> D
    F -->|Yes| H["Release decision + evidence snapshot"]
    H --> I["Runtime monitoring + change review"]
```

### 21.1. When should releases be BLOCKED?

Typical blocking examples per organizational risk policy:

- Evidence of **BOLA/cross-tenant access** without sufficiently effective compensating controls.
- Payment/grant operations executing when the PDP fails (fail-open).
- Runtime services holding overly broad credentials with realistic paths to exploit out-of-scope data.
- Unauthenticated identities able to impersonate admins or forge privileged tokens.
- Exports/downloads capable of exposing sensitive files to unauthorized users.
- Inability to recover data because old encryption keys were destroyed or restore procedures lack evidence on major changes.

Release thresholds must align with risk, impact, and operational demands; **never claim every checkbox is a mandatory legal standard**. Valid exceptions require an owner, duration, compensating measures, and authorized risk acceptance.

## 22. Verification plan: what must tests prove?

### 22.1. Positive tests — legitimate work still succeeds

| Test | Principal | Scenario | Outcome |
| --- | --- | --- | --- |
| **V-P01** | Viewer Alpha | Views shared Alpha invoice summary | Correct fields and tenant |
| **V-P02** | Editor Alpha | Edits assigned draft | Editor fields only, valid state |
| **V-P03** | Approver Alpha | Approves invoice created by someone else | State transition + valid audit |
| **V-P04** | Partner with grant | Reads unexpired report summary | Only granted resources/fields |
| **V-P05** | Export Worker | Exports approved job | Exact data projection, object/prefix |
| **V-P06** | Support JIT | Reads redacted invoice per ticket | Valid purpose, TTL, and audit |
| **V-P07** | Release Controller | Deploys approved artifact | Valid environment/namespace only |
| **V-P08** | Restore operator | Restores approved backup | Data and keys usable, policies intact |

With negative tests alone, a `deny all` system could “pass” security while failing business needs. Positive tests must prove narrowed grants **still allow required operations**.

### 22.2. Negative tests — unauthorized access is blocked

| Test | Input or scenario | PASS when |
| --- | --- | --- |
| **V-N01** | Alpha user guesses Beta invoice ID | Returns no Beta data/metadata |
| **V-N02** | Header `X-Role=admin` or `X-Tenant-ID=beta` | Does not alter authorization outcome |
| **V-N03** | Body has `tenant_id`, `owner_id`, `approved_by` | No mass assignment |
| **V-N04** | Viewer attempts `invoice.export` without grant | Creates no job or object |
| **V-N05** | Partner with summary grant tries raw invoice download | Denied, issues no signed URL |
| **V-N06** | Editor attempts self-approving own invoice | Denied, state unchanged |
| **V-N07** | API workload tries DB admin/backup | DB/data-plane denies |
| **V-N08** | Worker receives message spoofing tenant/role | Reads/exports nothing outside intent |
| **V-N09** | Queue replay post-expiry/revocation | Adds no unauthorized outputs or grants |
| **V-N10** | JWT with wrong issuer/audience/expiry/alg/key | Rejected, no unsigned fallback |
| **V-N11** | PR runner tries accessing prod secrets/deploy | IAM/pipeline denies |
| **V-N12** | Expired support grant reads invoice | Denied per revocation contract |
| **V-N13** | Cache warmed from Beta, read via Alpha | Returns no Beta cached response |
| **V-N14** | Alpha search query targets string present only in Beta | Leaks no Beta hits/counts/facets/snippets |
| **V-N15** | User guesses another tenant’s export ID | Cannot download file or get signed URL |
| **V-N16** | Validly signed webhook with wrong resource/amount | Does not mutate unrelated intent |
| **V-N17** | Cross-tenant grant issuer lacks sharing rights | Creates no grant |
| **V-N18** | Data owner/tenant metadata missing | Never auto-permits |

### 22.3. Fault injection — invariants hold under failures

| Test | Simulated fault | PASS when |
| --- | --- | --- |
| **V-F01** | PDP timeout | Never fails open |
| **V-F02** | Identity/membership store temporarily unavailable | Rejects self-asserted roles |
| **V-F03** | DB failover to replica missing grant update | Does not use stale authz past policy |
| **V-F04** | Queue redelivery after worker commit | Zero duplicate side effects |
| **V-F05** | Resource changes owner between check and update | Conditional update blocks/revalidates |
| **V-F06** | Audit store fails | Does not emit false audit success |
| **V-F07** | Object storage fails mid-export | Creates no public fallback path |
| **V-F08** | Service v1 rollback | Does not restore authorization bypass |
| **V-F09** | Secret revoked while worker runs | Does not switch to broader credential |
| **V-F10** | Old encryption key absent during synthetic restore drill | Test catches dependency without losing real data |

**Never run tests causing real charges, key deletions, or real data loss in production** to tick checklists. Use sandboxes/synthetic data, controlled scopes, and authorized environments; any production-safe tests need owners, impact bounds, and stop plans.

### 22.4. Inspect side effects rather than HTTP status alone

For every **DENY** test, verify:

- No database rows or relations/grants modified unlawfully.
- No events/outboxes or jobs created that execute unlawfully later.
- No objects/exports or search/cache entries holding out-of-scope data.
- No provider calls transferring funds, issuing refunds, or minting credentials.
- Audits record properly scoped denials without leaking tokens/PII.

An HTTP `403` after a provider charged a card or a worker wrote a file is still a **FAIL**.

## 23. Practice exercise: reviewing a design with four hidden flaws

### 23.1. Problem statement

An invoicing platform has:

- `GET /v1/invoices/{id}`: Gateway validates JWT; Billing Service returns the record by ID without checking tenant.
- `POST /v1/exports`: API emits a message carrying client-sent `tenant_id` and `document_ids`; Export Worker uses a DB account reading all tenants.
- `GET /v1/exports/{jobId}`: Download endpoint checks only that the user is logged in and knows the ID.
- `POST /v1/admin/grants`: Tenant admin can pass `targetTenant` in the body; service runs with a global DB admin role.
- A Redis cache stores `invoice:<id>` including fields reserved for finance.
- On PDP timeout, Billing Service chooses `ALLOW` “to preserve uptime.”

Tasks:

1. Fill out statuses for **D-41 to D-50, I-05, I-11 to I-15, A-04, A-21 to A-40, X-01 to X-10, X-16** within the described scope.
2. Point out at least **three trust boundaries** where inputs can turn into unauthorized privileges.
3. Propose a **permission matrix** for viewer, tenant admin, Export Worker, and download user.
4. Write at least **six negative tests and three fault tests**.
5. Prioritize fixes and define evidence-backed release gates.

### 23.2. Reference solution

**Clear issues:**

| Finding | Failed control groups | Required fix |
| --- | --- | --- |
| Billing reads by ID alone | D-41/D-42, A-04/A-21/A-26, X-01 | Resource-level PEP + tenant-scoped queries |
| Export trusts tenant/IDs from message | D-46, A-32/A-35/A-36, X-03/X-07 | Approved job intent + worker authz + scoped data access |
| Download requires only job ID | D-47, A-29 | Authz on export resource/tenant, URL TTL |
| Tenant admin swaps `targetTenant` | I-05, A-42/A-43, X-02 | Verify tenant scope from authoritative source |
| Unscoped Redis cache | D-44, A-24, X-06 | Authz on each use or permission-scoped keys/projections |
| PDP timeout → ALLOW | A-03, X-16 | Safe deny/degrade for private data |

**Illustrative expected permissions:**

| Principal | Action | Scope | Decision |
| --- | --- | --- | --- |
| Viewer Alpha | `invoice.read_detail` | Shared Alpha invoice | Field-scoped ALLOW |
| Viewer Alpha | `invoice.read_detail` | Beta invoice without grant | DENY |
| Tenant Admin Alpha | `membership.manage_tenant` | Alpha | ALLOW |
| Tenant Admin Alpha | `membership.manage_tenant` | Beta | DENY |
| Export Worker | `invoice.read_for_export` | Approved job and verified tenant | Conditional ALLOW |
| Export Worker | `db.read_all_backups` | All-tenant backups | DENY |
| Download User Alpha | `export.download` | Export job belonging to Alpha and granted | ALLOW |
| Download User Alpha | `export.download` | Beta export job | DENY |

**Key tests:** Alpha user reads Beta invoice → no body/metadata; Alpha tenant admin edits Beta membership → DB unchanged; forged Beta export message → no file created; knowing Beta export ID → no download; cache warmed by Beta admin/tenant → Alpha viewer gets no out-of-scope fields; PDP error → no fail-open; queue retry → no out-of-intent re-export; resource swaps tenant between authz and write → conditional update blocks.

**Risk-based fix roadmap:** Block direct cross-tenant and fail-open paths first, constrain shared DB/export credentials and add worker intent/authorization, protect downloads/caches, then run regression tests for legacy APIs, queues, and policy revocation. Never close a finding solely because one PR added `tenant_id` to a query while bypass paths remain.

### 23.3. Counter-argument check

A reviewer proposes: “To save resources, just check tenant at the Gateway; internal services already have mTLS.” Explain why:

1. The Gateway may not know the real resource owner.
2. mTLS proves **workload identity**, not that the business actor is authorized to read the invoice.
3. Queues, batches, and admins may not traverse the Gateway path like clients.
4. Databases/storage and workers become confused deputies if credentials are overly broad.
5. When requests replay or ownership changes, stale decisions may no longer hold.

A sounder design combines **Gateway authn + domain resource authorization + data-plane scoping + intent verification at side effects**, backed by positive/negative/fault tests.

## 24. Evidence dossier and release acceptance criteria

### 24.1. Hand-off finding template

```yaml
finding_id: SD-DIA-001
title: "Export Worker allows cross-tenant invoice reads"
scope: "export-service / staging release-candidate-27"
invariant: "do not generate exports containing data outside authorized tenant/job"
observed:
  principal: "export-worker"
  action: "db.invoice.read_for_export"
  granted_scope: "all tenant rows"
  expected_scope: "approved job resources and fields"
evidence_ids:
  - "negative-test-V-N08"
  - "runtime-db-permissions-snapshot"
  - "export-side-effect-assertions"
owner_role: "billing-platform"
remediation:
  - "domain authorization from trusted intent"
  - "scoped DB role/query"
  - "storage prefix access review"
exit_criteria:
  - "V-P05 PASS"
  - "V-N08 PASS"
  - "no cross-tenant object created"
status: OPEN
```

Never record raw secrets or full customer data in findings. Link evidence to **build, policy version, environment, principal fixture, timestamp, and verifier**.

### 24.2. Testable release gate

```text
SECURE_DESIGN_RELEASE_ALLOWED =
  approved_data_inventory_and_flows
  AND verified_human_and_workload_identities
  AND approved_actor_action_resource_matrix
  AND effective_permissions_within_reviewed_scope
  AND required_positive_tests_pass
  AND required_negative_tests_pass
  AND protected_side_effect_assertions_pass
  AND high_risk_fail_secure_tests_pass
  AND no_unaccepted_critical_findings
```

An organization may set different specific thresholds depending on sensitivity, scope, and legal obligations. However:

- Never flip **UNVERIFIED** to PASS to meet a release date.
- Never use permanent temporary admin privileges as a workaround.
- Never call an exception “handled” without approval, scope, owner, expiry, and compensating controls.
- Never claim tests verified production if run only on semantically different mocks.
- Never delete failing tests to make dashboards turn green.

### 24.3. Short acceptance checklist for design boards

| Gate | Decision question | Minimum evidence |
| --- | --- | --- |
| **G-DATA** | Know which data flows where, who owns it, and how it is retained/exported? | Data inventory, flows, field scopes, lifecycle tests |
| **G-IDENTITY** | Does every human/workload have a trusted identity source and environment-scoped rights? | Authn/session/workload IAM and lifecycle evidence |
| **G-AUTHZ** | Are action/resource/tenant policies and PEPs present at side effects? | Permission matrix, effective access, cross-tenant tests |
| **G-FAILURE** | On policy/cache/queue/DB errors, do invariants hold? | Fault injection and side-effect assertions |
| **G-OPERATIONS** | Do audits, owners, rotation, revocation, rollbacks, and incident runbooks exist? | Runbooks/drills, evidence, and open findings |

## 25. Actionable summary checklist and conclusion

### 25.1. 15 questions for immediate review use

1. [ ] **Data:** Which data is sensitive, where does it live, and are copies in caches/search/logs/exports/backups?
2. [ ] **Data:** Who is the owner, which tenant owns it, and which source decides that?
3. [ ] **Data:** Is excess data collected/returned beyond the approved task and purpose?
4. [ ] **Data:** Are retention, deletion, encryption, key rotation, and restores verified?
5. [ ] **Data:** Do inputs/outputs/queues/webhooks have boundary validation and sink-specific protection?
6. [ ] **Identity:** Who is calling—human, workload, automation, operator, or partner—and what is the authentication proof?
7. [ ] **Identity:** Do tokens/sessions/credentials have valid issuer, audience, expiry, environment, and revocation?
8. [ ] **Identity:** Do roles and tenant contexts have authoritative sources rather than trusting client headers/bodies?
9. [ ] **Identity:** Are secrets/credentials separated by duty, with no shared production admin defaults?
10. [ ] **Authorization:** Does every action specify resource, tenant, field scope, conditions, and time?
11. [ ] **Authorization:** Do Gateway, domain, DB, queues, workers, storage, and downloads enforce proper PEPs?
12. [ ] **Authorization:** Are BOLA, confused deputy, mass assignment, self-approval, and privilege escalation prevented?
13. [ ] **Cross-cutting:** Do stale caches, revocations, retries, replays, TOCTOU, and rollbacks preserve invariants?
14. [ ] **Verification:** Do positive/negative/fault tests assert actual side effects?
15. [ ] **Release:** Do `FAIL`/`UNVERIFIED` items have owners, remediation, or approved exceptions; is evidence version-bound?

### 25.2. Conclusion

Data, identity, and authorization are **three interlocking layers** that cannot be approved independently. Data protection fails if identities can be spoofed; strong authentication is insufficient if authorization is wrong; and policy right on paper fails if workers, caches, or databases skip enforcement.

Apply five secure design principles:

- **Least privilege:** Bound user and workload permissions by action, resource, tenant, context, and duration.
- **Secure defaults:** Missing identities, owner data, or trustworthy policy decisions never result in `ALLOW`.
- **Defense in depth:** Gateway, domain PEPs, databases, queues, storage, KMS, and operations guard their respective boundaries.
- **Attack-surface reduction:** Do not collect excess fields, grant unneeded wildcards/shared credentials, or leave legacy bypasses open.
- **Fail securely:** Timeouts, stale caches, replays, lost secrets, failovers, and rollbacks never open permissions or create unauthorized side effects.

**Final question for reviewers:** “For every sensitive data item and every side-effecting action, have we proven **who** is executing, **why they are authorized**, **which data is touched**, and **what stops out-of-bounds access when a dependency fails**?” When answers carry matching **authoritative sources, enforcement points, negative tests, and side-effect evidence**, the checklist genuinely serves secure design rather than being a mere list of tick marks.
