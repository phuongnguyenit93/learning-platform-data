# Maintaining Controlled Backward Compatibility

**Backward compatibility** is the ability of a newer version of a system to continue serving clients, data, messages, or workflows built for an earlier version within a **committed scope**. During *legacy refactoring*, this avoids disrupting users and partners who cannot upgrade simultaneously. However, **maintaining compatibility does not mean preserving every old behavior forever—especially behavior that was already insecure**.

**Maintaining controlled backward compatibility** means designing **bounded compatibility contracts**, upholding a **mandatory security floor** across every active path, tracking users still dependent on legacy mechanisms, transitioning in phases, and **retiring compatibility paths** once safety and operational criteria are met. "Partners still use API v1" is never valid justification to maintain weak authentication, trust unverified tenants, skip resource-level authorization, or accept compromised signing keys.

Within the **Legacy refactoring** chapter of the **Secure Design Principles** module, this lesson applies **least privilege**, **secure defaults**, **defense in depth**, **fail-secure error handling**, and the practices of **identifying trust boundaries, reducing attack surface, and evaluating architectural decisions before deployment**. A sound transition design supports valid operations of older clients **without weakening security invariants for any client**.

> **Core principle:** compatibility is an **exception with an owner and lifecycle**, not an exemption from security controls. Every still-active version must meet the security floor; legacy mechanisms failing that threshold must be patched, isolated, replaced, or discontinued.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish backward compatibility, forward compatibility, behavioral compatibility, wire/data compatibility, and security compatibility.
2. Identify security invariants and security floors that **must never be lowered** when keeping old APIs, clients, tokens, schemas, or messages alive.
3. Build a compatibility inventory: dependent subjects, usage levels, trust boundaries, privileges, data, versions, and expiration dates.
4. Design **adapters/compatibility layers, versioned contracts, expand–migrate–enforce–contract, and strangler migrations** without introducing bypass paths.
5. Manage **deprecation, sunset, feature flags, migration windows, exception owners, risk acceptance, and rollbacks** with explicit criteria.
6. Test combinations of versions, tokens, policies, data, workers, and failure states with positive, negative, and security regression tests.
7. Decide when to continue support, when to fix legacy behavior, and when to **retire an insecure mechanism**.

## 1. What Is Backward Compatibility and What Are Its Limits?

For example, an invoicing SaaS is migrating from `/v1/invoices` to `/v2/invoices`:

- v1 clients send an older JSON format and expect legacy error codes and pagination.
- v2 clients use a new schema, explicit tenant data, and resource-level policies.
- Many partners run pinned to v1 and cannot upgrade in one day.

The application can keep accepting the v1 schema and **translate it into the safe domain model on the server**, while enforcing identical authentication, tenant ownership, and per-invoice authorization. Yet if v1 previously allowed accessing any invoice by ID without checking ownership, that behavior **must not be preserved** merely to avoid changing responses for callers previously exploiting the flaw.

### 1.1. Distinguishing Compatibility Types

| Type | What Must Be Preserved? | Example | Security Note |
|---|---|---|---|
| **Wire/protocol compatibility** | Message or HTTP format, encoding, transport within supported scope | Old client sends JSON with field `invoice_no` | Never allow weak protocols or skip validation |
| **API contract compatibility** | Committed paths, types, statuses, errors, calling conventions | Supporting `/v1/invoices/{id}` | Every route/version needs proper authn/authz |
| **Behavioral compatibility** | Valid business behaviors | Authorized client still views own invoices | Never try to preserve unauthorized access |
| **Data/schema compatibility** | Old code reads/writes safely during migration window | Old column persists while new column backfills | Never turn `NULL tenant` into a wildcard |
| **Event/message compatibility** | Old and new producers/consumers exchange safely | Event v1 normalized into new domain command | Never silently drop mandatory security fields |
| **Identity/authorization compatibility** | Controlled migration of tokens, roles, scopes, or policies | Issuing right-audience tokens for new APIs | Never keep disabled algorithms/credentials |
| **Operational compatibility** | Rollout, monitoring, rollback, data repair | Two service versions run in parallel | Both must preserve invariants in mixed-version window |
| **Forward compatibility** | Older version handles newer data per contract | Ignoring optional fields without affecting rights | "Ignore unknown fields" never applies to critical security fields |

**Compatibility is not all-or-nothing.** You may keep read paths while restricting sensitive writes; support legacy payload formats while requiring new tokens; keep legacy events for a transition window while **never letting a missing scope mean access to all data**.

### 1.2. Desired End State

A controlled solution generally achieves:

1. Committed clients remain served **within published scope**.
2. Security contracts and policies are verifiable across all running versions.
3. Compatibility exceptions list **consumers, justification, owner, TTL, protective evidence, and exit plan**.
4. Legacy usage is measured without logging sensitive data.
5. Blocking/revocation paths exist when risk exceeds thresholds; rollbacks never require expanding privileges.
6. Old APIs, tokens, code, roles, and data are ultimately **retired** on schedule.

## 2. Why Does Backward Compatibility Create Security Debt?

Legacy mechanisms carry architectural assumptions that no longer hold:

- The system started single-tenant and never bound tenants into IDs or caches.
- An endpoint was built when privileges were only `admin/user`, whereas now resource/state policies apply.
- Old clients understand only long-lived tokens lacking audience binding.
- Old parsers accept unknown fields or default to public.
- Audit middleware attaches only to v2 while v1 batches still produce side effects.
- Two services run different schema versions, and one ignores critical security fields.
- Adapters run under broad service accounts "to make sure old commands work."

### 2.1. Attack Surface Grows with Compatibility Paths

```mermaid
flowchart TD
    C1["Legacy client v1"] --> G["API Gateway / Authn"]
    C2["New client v2"] --> G
    G --> A1["v1 compatibility adapter"]
    G --> A2["v2 controller"]
    A1 --> D["Shared domain authorization + invariants"]
    A2 --> D
    D --> DB[("Tenant-aware data")]
    D --> AUD[("Audit / Outbox")]
    A1 -. "Cannot bypass" .-> D
```

This diagram shows a sound structure: two distinct input contracts, yet **security invariants and domain actions are enforced in a shared layer**. If the v1 adapter queries the database directly instead of traversing policy enforcement, a new bypass exists. Even if API v1 sits on an internal network, workload authn and resource authorization remain mandatory.

### 2.2. Compatibility Debt Has Two Dimensions

| Practice | Operational Debt | Security Debt |
|---|---|---|
| Keeping v1 endpoints indefinitely | Multiple code paths to patch and operate | Inconsistent patches, policy drift, larger attack surface |
| Accepting multiple token formats/algorithms | Multiple verifiers and mixed claims | Downgrades, audience/issuer confusion, unrevoked old keys |
| Keeping legacy roles alongside new roles | Complex permission mappings | Privilege unions accidentally widen rights |
| Dual-writing schemas indefinitely | Hard data reconciliation | Stale ownership, tenant mismatches, restoring old state |
| Using a "migration-admin" service account | Reliance on privileged operations | Broad rights become a pivot point on compromise |

The goal is not forcing upgrades regardless of fallout. The goal is **minimizing both disruption risk and vulnerability-persistence risk** through evidenced, time-bounded decisions.

## 3. Security Floor: Invariants Non-Negotiable for Compatibility

A **security floor** is the mandatory minimum set of conditions across every still-supported flow, regardless of client, API version, or execution path.

Examples:

- Every endpoint accessing private data must verify principal and current **resource/tenant** permissions.
- Never trust self-asserted `user_id`, `tenant_id`, or `role` in payloads/headers to grant rights.
- Tokens with invalid issuer, audience, signature, disallowed algorithms, or expired validity must be rejected.
- `Unknown/Indeterminate` policy states **must never become Permit**.
- Sensitive writes must validate state transitions/ownership and never commit after guard failure.
- Session/role/key revocations must take effect across both new and legacy paths within approved bounds.
- Never leak raw secrets/tokens via logs, queues, traces, or error responses.
- Privilege changes retain durable audit intents as required; compatibility never strips evidence.

### 3.1. Compatibility Must Never Weaken the Security Floor

| Scenario | What Can Stay Compatible | What Must Never Persist |
|---|---|---|
| v1 client sends `invoice_no` | Map to `invoiceId` and validate | Accepting any invoice without checking owner |
| Legacy token format | Issue right-audience new token via valid migration | Continuing to trust leaked keys or unverified tokens |
| Policy role renamed | Map legacy role to approved permissions | Defaulting unknown roles to admin |
| New tenant schema | Backfill and read during migration window | `tenant_id=NULL` meaning access to all tenants |
| v1 event missing optional field | Safe default or reconstruct from authority | "No tenant" → execute command with global rights |
| Mobile app cannot update yet | Support API v1 under the new security floor | Disabling TLS verification or allowing weak passwords forever |
| Upgrade failure | Roll back to a patched compatible build | Rolling back to a build with a security bypass |

**Changing legacy behavior to fix a vulnerability is intentional.** If v1 previously returned 200 on cross-tenant access and now returns 403/404, that is a **security bug fix**, not a compatibility failure to undo.

### 3.2. Classifying Compatibility Requirements

1. **Must preserve:** committed legitimate behaviors, such as permitted data for authorized clients.
2. **May preserve temporarily:** payload shapes, endpoints, statuses, non-sensitive field orderings, or legacy flows.
3. **Must change:** missing tenant isolation, insufficient authorization, broken secret handling, weak tokens, fail-open paths.
4. **Must deprecate:** paths carrying residual risk despite compensating controls, strictly within an approved time window.

Creating this table before coding prevents a reviewer from mistakenly asking to retain behavior already identified as a vulnerability.

## 4. Building a Compatibility Inventory Before Migrating

You cannot plan a sunset without knowing **who still uses the old path and why**. The inventory must capture **real dependencies**, risk levels, and safety checkpoints rather than merely counting v1 hits.

| Field | Example Information to Collect |
|---|---|
| Legacy contract | `GET /v1/invoices/{id}`, event `order.updated.v1` |
| Consumers | Web clients, old mobile versions, API partners, internal workers |
| Owner / contact | Responsible team, partner, contact channel, SLA |
| Business function | Invoice reads, report exports, status updates |
| Assets / sensitivity | PII, financial data, IAM, public content |
| Authentication | Token type, issuer/audience, lifetime, revocation mechanism |
| Authorization | Role/resource scopes, PEPs, enforcement points |
| Runtime usage | Requests by verified version/client, errors, endpoints |
| Auxiliary paths | Queues, batches, exports, webhooks, DB readers, SDKs |
| Compatibility gaps | Changed fields, error semantics, schema/event profiles |
| Risks / mitigations | Bypasses, fallbacks, rate limits, quotas, audits |
| Milestones | Migration start, deprecation, sunset, closure evidence |

### 4.1. Measuring Usage Does Not Mean Collecting Unlimited PII

Useful signals include:

- Request counts by API version, endpoint template, and operation type.
- Number of **known** active consumers tracked via protected identifiers.
- Error rates, timeouts, 401/403s, policy drift, and rollback readiness.
- Which schemas legacy event/queue consumers still receive, and pending job counts.
- Partner channels confirmed upgraded and traffic cut-off dates.
- Active exception count, owners, TTLs, and risk levels.

Never put raw access tokens, emails, IPs, or user IDs in metric labels; log appropriate protected references in audits to contact owners. Never conclude "no clients remain" from a few traffic-free days when monthly batches, offline modes, or rare workflows exist.

### 4.2. Distinguishing Genuine Clients from Untrusted Traffic

A request carrying `X-Client-Version: v1` does not prove it originated from a legitimate client. Determine client version from **contracts, credentials/client identities, or trustworthy telemetry**, treating version headers as spoofable input. Never let caller-declared versions **disable authorization** or pick weaker policies.

## 5. Phased Threat Modeling, Not Just Final-API Modeling

During migration, systems span multiple states:

```text
T0  Legacy only:        API v1 + old DB schema
T1  Expanded:           API v1 + adapter + new schema
T2  Mixed traffic:      Client v1/v2, worker v1/v2 co-existing
T3  Enforced:           New policy applied to all open paths
T4  Contract phase:     Delete legacy endpoints/fields/roles/keys
T5  Post-sunset:        Only supported contracts remain
```

Risk often peaks during **T1–T3** when versions co-exist:

- Service v1 does not yet understand new tenant claims.
- Old workers consume events from new producers yet ignore security fields.
- New and old cache keys collide, serving wrong-scope data.
- Some nodes still trust revoked public keys.
- New DB query paths apply tenant predicates while old report jobs do not.
- Client-controlled feature flags select weaker legacy policies.
- Rollbacks strip ownership columns, audits, or revocation epochs.

### 5.1. Delta Review Template

| Question | Before | During Migration | Final Target |
|---|---|---|---|
| Who is authenticated? | User token v1 | Two token profiles with trust boundaries | Approved token profile |
| Who enforces privileges? | Legacy service | Adapter + domain PEP + worker | Domain PEP on every path |
| Where is tenant data? | External mapping | `tenant_id` backfill + controlled dual-read | Tenant-aware constraints and queries |
| Which APIs exist? | v1 | v1/v2 in parallel | v2; v1 closed |
| Are audits unified? | Legacy event catalog | Mapped outcomes and causal IDs | New catalog version |
| What on failure? | Legacy recovery runbook | Block paths below security floor | Safe rollback / roll-forward |

Threat modeling must include **often-forgotten paths**: batches, cron jobs, admin consoles, webhooks, imports/exports, maintenance scripts, and partners not calling the primary API directly.

## 6. Compatibility Layers as Translators, Never Backdoors

A **compatibility layer** can accept v1 requests, validate the v1 contract, translate them into normalized domain commands, and send them through the exact same **authorization + state validation + auditing** as v2.

### 6.1. Responsibility Boundaries

| Layer | Should Do | Must Never Do |
|---|---|---|
| Gateway/edge | Authenticate connections/tokens, route properly, rate limit | Skip authn because of `/v1` |
| v1 adapter | Parse/validate old schemas, map fields and errors safely | Trust client-sent roles/tenants |
| Domain API | Verify action/resource, tenant, state, permissions | Grant broader rights for "old clients" |
| Data access | Query by resource scope/tenant, constraints/versions | Fetch everything and filter right before returning |
| Audit/outbox | Emit events matching real outcome, actor, scope | Skip auditing to cut legacy overhead |
| Legacy error mapping | Format errors per supported contract | Turn `403` into a fake success response |

### 6.2. TypeScript: Translate Old DTOs Without Translating Privileges

```typescript
type LegacyInvoiceRead = {
  invoice_no: string;
  tenant_id?: string; // Client-supplied data, not authority.
};

async function getInvoiceV1(
  principal: VerifiedPrincipal,
  input: LegacyInvoiceRead
) {
  const invoiceId = parseLegacyInvoiceNumber(input.invoice_no);
  const invoice = await invoiceRepository.findOne({
    invoiceId,
    tenantId: principal.tenantId // From verified principal.
  });
  if (!invoice) return notFound();

  const decision = await policy.evaluate({
    subject: principal,
    action: "invoice.read",
    resource: invoice
  });
  if (decision.effect !== "Permit") {
    return decision.effect === "Deny"
      ? forbidden()
      : serviceUnavailable();
  }

  // Only translate representation; never bypass field-level authorization.
  const safeFields = pickAuthorizedInvoiceFields(principal, invoice);
  return ok(mapToLegacyResponse(safeFields));
}
```

This is **illustrative pseudocode**, not standalone production code: real systems also require input validation, issuer/audience checks, valid tenant delegation, rate limits, auditing, and exception handling. If legitimate cross-tenant access is needed, model that privilege explicitly and verify it via policy rather than trusting `tenant_id` in payloads.

### 6.3. Do Not Let Adapters Become a "God Service"

Adapters risk accumulating global DB privileges because they understand both old and new schemas. Better practices:

- Map legacy inputs into **narrow domain commands** under verified identities.
- Call resource-owning services via authorized APIs instead of bypassing to the DB.
- Never mount out-of-scope secrets or control-plane credentials.
- Limit the adapter's endpoint count and lifespan.
- Test for bypasses by invoking entry points and workers directly.
- Track every "legacy-only" rule with an owner and sunset date.

## 7. Security Invariants in API Versioning

Different paths `/v1` and `/v2` do not allow different security minimums.

### 7.1. Versioned Contracts

A contract must clearly specify:

- Path, method, content type, accepted fields, and required fields.
- Enum parsing, missing/null/unknown fields, and size limits.
- Status codes, error bodies, retry, and idempotency semantics.
- Authentication profile and required scopes per action.
- Resource/tenant ownership, state transitions, and field-level authorization.
- Rate limits, quotas, and audit obligations.
- Deprecation window/version and how clients detect required upgrades.

### 7.2. Changes Safe to Make While Keeping Old Versions

| Change | Example | Condition |
|---|---|---|
| Non-sensitive field alias | `invoice_no` → `invoiceId` | Validate both; disallow ambiguous values |
| Additive response field | `displayCurrency` | Emit no sensitive fields; old clients ignore safely |
| Block dangerous inputs | `role=admin` in profile update | May break bad callers, yet mandatory for safety |
| Restrict outputs | Return only authorized fields | Never keep leaking raw models just because v1 used to |
| Different status from security fix | Cross-tenant changes 200 → 403/404 | Test accurate behavior; communicate change as needed |
| Add mandatory security field | `resource_version` on updates | Never treat missing version as wildcard; adapt only via authoritative source |

### 7.3. Do Not Trust Every Unknown Field

Forward compatibility may ask clients to ignore **optional extension fields**. Yet on servers, silently ignoring a **new security-constraining field** can execute commands without constraints. Classify fields:

1. Non-sensitive unknown fields → reject or ignore per contract.
2. Fields affecting permissions/tenant/state → require validation and clear semantics.
3. Missing fields required by the security floor → never default to allow.
4. Fields reconstructible from authoritative sources → reconstruct only server-side with verification.

## 8. Token, Session, and Crypto Compatibility Must Have Hard Bounds

This is one area where you **cannot "just keep everything old running."**

### 8.1. Risks of Supporting Legacy Tokens

- Tokens lacking `aud` or verifiers skipping audience checks.
- Multiple issuers trusted simultaneously without clear scope mappings.
- Tokens signed with disallowed algorithms or weak keys.
- Overly long-lived sessions ignoring user privilege revocations.
- JWT verifiers fetching keys from token-supplied URLs.
- Migration modes accepting unverified `isAdmin` claims.
- Edge caches or nodes still trusting revoked keys.

### 8.2. Reasonable Replacement Policies

| Case | Acceptable Action | Strictly Avoid |
|---|---|---|
| Scheduled rotation | Policy-bounded grace window for uncompromised old keys, explicit key version | Accepting old keys indefinitely |
| Compromised key | Immediately distrust key, revoke/reissue tokens per incident response | Extending trust just to spare old clients a re-login |
| Old token missing scope | Exchange/reissue via valid auth, bound to right audience | Auto-granting broad scopes when fields are missing |
| Switching IdP | Federation migration with issuer allowlist, mappings, expiry | Trusting tokens from any issuer during transition |
| Legacy SSO client | Time-bounded upgrade/re-auth path | Disabling MFA/step-up or signature checks |
| Client below min TLS | Upgrade notice or drop non-compliant connections | Re-enabling deprecated ciphers/protocols to stay connected |

**There is no universal token migration algorithm.** Windows, issuers, and grants depend on protocol, policy, client cohorts, and risk; for compromised credentials, incident response may mandate **immediate cutoff** instead of normal sunset timelines.

### 8.3. Distinguish "Decrypting Old Data" from "Issuing Weak New Credentials"

A system may need to **decrypt historical data encrypted with an older key version** during migration, while forbidding **signing new tokens with a revoked key**. Separate `decrypt historical data` from `sign new credentials`; both require auditing, time bounds, and tight access controls.

## 9. Role, Policy, and Permission Migration

Moving from coarse RBAC to ABAC/ReBAC or resource-level policies requires **semantic mapping** of legacy roles, never arbitrary permission unions.

### 9.1. Anti-Pattern: Union of Old and New Privileges

```text
legacy_role = EDITOR
new_policy  = CAN_READ_OWN_INVOICES

DANGEROUS:
  effective_permissions = legacy_permissions UNION new_permissions
  -> legacy EDITOR can still export/edit every invoice.

SAFER:
  - Define action/resource/tenant/context.
  - Enforce invariant security floor on both legacy and new.
  - Approved role mapping verified with negative tests.
  - Sunset weak global role check paths.
```

### 9.2. Protected Shadow Evaluation

Run the new policy in evaluation-only mode to inspect differences:

| Old Result | New Result | Question |
|---|---|---|
| Permit | Permit | Do actor/resource/scope and outcomes match? |
| Permit | Deny | Was old policy too broad, new too narrow, or a valid tightening? |
| Deny | Permit | Does the new policy mint unexpected privileges? |
| Indeterminate | Permit/Deny | Missing context or failing dependency? |

**Shadow mode offers zero protection if the system keeps executing legacy Permits below the security floor.** Before shadowing the new policy, patch or wrap an **unbypassable minimum guard** at enforcement points, then compare additional rules safely. Never log raw principals/tokens/PII for policy comparison; use references and minimal metadata.

### 9.3. Revoked Privileges Are Non-Rollback Security State

When roles or sessions are revoked, legacy clients, stale caches, and queued jobs must honor revocation rules. If the policy store fails, never resurrect stale Permits beyond allowed freshness windows. **Rolling back code does not mean rolling back revocation epochs, IAM grants, or revoked keys.**

## 10. Schemas and Data: Expand–Migrate–Enforce–Contract

Changing databases in live systems requires temporarily supporting multiple versions. Practical pattern:

1. **Expand:** add new columns/constraints/structures readable while nodes upgrade.
2. **Migrate/backfill:** populate from authoritative sources; verify integrity and ownership.
3. **Enforce:** enable new constraints once data and paths comply; ramp traffic in phases.
4. **Contract:** drop old columns/read paths once no legitimate consumers remain; revoke temporary rights.

### 10.1. Example: Adding Tenant Attribution to a Legacy Table

```sql
-- Illustrative SQL; lacks full transaction and operational controls.
ALTER TABLE invoices
  ADD COLUMN tenant_id TEXT NULL;

-- Backfill from a trustworthy mapping table instead of client input.
UPDATE invoices AS i
SET tenant_id = m.tenant_id
FROM authoritative_invoice_tenant_map AS m
WHERE i.id = m.invoice_id
  AND i.tenant_id IS NULL;

-- Before opening multi-tenant APIs:
-- 1. Check records lacking owners; quarantine if unverifiable.
-- 2. Update APIs, workers, caches, exports, and queries to enforce tenant.
-- 3. Add NOT NULL/index/foreign key or appropriate row-level policy.
-- 4. Run cross-tenant tests across all v1/v2 paths.
```

**Never interpret `tenant_id = NULL` as public data or belonging to all tenants.** An unbackfilled record represents **unverified ownership**, not permission to access.

### 10.2. Dual-Read / Dual-Write Requires Authority

| Question | Requirement |
|---|---|
| Which store is the source of truth? | Explicit per phase; never guess on mismatches |
| What if one write succeeds and the other fails? | Durable intents, reconciliation, bounded retries |
| What if the new store denies access? | Never fall back to the old store returning a broader Permit |
| What if updates arrive out of order? | Versions/sequences, conditional writes, idempotency |
| What if new schema adds mandatory security fields? | Never let old consumers ignore them and commit policy-violating commands |
| What on rollback? | Never drop security constraints/state to run guardless old code |

### 10.3. Data Migration Is a Security Event

Backfill/repair scripts often hold broad privileges; grant **scoped, time-bounded least privilege**, validate inputs/outputs, audit ownership changes, protect backups, and revoke credentials upon completion. Reconcile real data; matching row counts alone does not prove tenant/permission correctness.

## 11. Events, Queues, and Workers During Compatibility Windows

In async architectures, new producers and old consumers may run together, and older messages may sit in brokers during deploys.

### 11.1. Event Version Risks

```json
{
  "schema_version": 1,
  "event_type": "invoice.export.requested",
  "invoice_id": "INV-204",
  "requested_by": "user:17"
}
```

Event v1 lacks tenant, command ID, and authorization context. It is **unsafe** for consumers to guess `tenant=all` or assume global workload rights. A protected adapter can:

- Verify producer identity and event type.
- Resolve the invoice from an authoritative source, verifying tenant and business state.
- Verify grants/permissions per contract and required freshness.
- Bind command/idempotency keys, processing deadlines, and outcomes.
- Reject or quarantine messages whose origin/authority cannot be verified.

### 11.2. Multi-Version Co-Existence Scenarios

| Scenario | Hazard | Control Direction |
|---|---|---|
| Producer v2 → consumer v1 | Consumer ignores new permission/tenant fields | Gate event types/versions; never send commands below security floor |
| Producer v1 → consumer v2 | Missing required claims | Resolve authoritative context or reject |
| Retry across v1/v2 messages | Duplicate business effects | Scoped command IDs, idempotency |
| Job sits queued for hours | Permissions or data changed | Re-authorize or enforce expiration per policy |
| DLQ holds stale messages | Replay after privilege revocation | Replay guards, version/state verification |
| Version fallback on parse error | Drops unrecognized security fields | Reject, quarantine, and alert instead of passing through |

**Never place raw user access tokens into queues** so old consumers can "just reuse them." Use verified, scoped, time-bounded job records or delegations, and constrain reprocessing once tokens or permissions expire.

### 11.3. Version Contracts Require Negative Tests

Test more than just parsing new events:

- Messages missing tenant/scope/resource version.
- Messages with conflicting old and new fields.
- Spoofed producers, unknown versions, duplicate commands, malformed schemas.
- Messages arriving after job expiration or role revocation.
- Old consumers processing records whose state already changed.
- Retries after timeouts and dead-letter queue replays.

Every test must inspect **real side effects**, not merely acked message counts.

## 12. When to Keep an Adapter vs. Extract a Separate Service?

A simple adapter inside the gateway/domain works when old versions differ mainly in **schemas and endpoint names**. Yet if the old protocol uses complex parsers, outdated dependencies, or an unacceptable attack surface inside the main process, consider an **isolated compatibility service**.

| Deployment Pattern | Fits When | Risks to Address |
|---|---|---|
| Adapter in new API | Minor DTO/schema differences, shared security contract | Dropping guards or mixing old DTOs into domain models |
| Dedicated compatibility service | Old protocols/parsers need isolation; untrusted dependencies | Adds network/identity boundaries, service accounts, egress |
| Reverse proxy/gateway translation | Simple path/header rewrites without domain resources | Gateway lacks authority for resource-level authz |
| Event/schema adapter | Consumers must translate message formats | Origin validation, missing fields, replay |
| Long-term dual-stack (exception) | Critical consumers missed upgrade deadline | Policy drift and growing security debt; needs sunset |

### 12.1. Isolating Legacy Does Not Mean "Skipping Security"

A service supporting legacy protocols must still enforce:

- Dedicated workload identity and least-privilege IAM.
- Strictly necessary network ingress/egress.
- Authentication, quotas, input validation, and output filtering.
- Domain authorization at the resource-owning service.
- Dedicated telemetry measuring usage/risk without logging raw credentials.
- Dependency/version bounds and retirement plan.

**Isolation shrinks blast radius**, yet if the compatibility service can read every tenant or hits the DB unguarded, it can still act as a confused deputy.

## 13. Deprecation and Sunset: Time-Bounded with an Exit Plan

**Deprecation** announces that an old contract is no longer recommended and support will end on schedule. **Sunset** is the milestone disabling or restricting that contract. Design both as a **risk-governance workflow**, not merely a changelog bullet.

### 13.1. Compatibility Management Lifecycle

```mermaid
flowchart LR
    I["Inventory + risk assessment"] --> N["Notify + migration guide"]
    N --> A["Adapter + security floor"]
    A --> M["Migrate cohorts + measure"]
    M --> G{"Exit criteria reached?"}
    G -->|No, within deadline| M
    G -->|Risk too high| B["Contain / block unsafe path"]
    G -->|Yes| S["Sunset legacy contract"]
    S --> V["Verify no bypass + revoke rights"]
```

You do not have to wait through every phase if **a critical vulnerability, leaked credential, or urgent legal mandate** arises. Urgent cases may require **immediate cutoff or tightening** ahead of standard notice windows while helping users recover safely.

### 13.2. Required Fields for Compatibility Exceptions

| Field | Purpose |
|---|---|
| Legacy contract/version | Know the exact remaining path |
| Consumer/owner | Identify who must upgrade and who is accountable |
| Functional scope | Read-only, write, bulk export, IAM, payments |
| Data/privileges | Tenants, resources, credentials, trust boundaries |
| Risk and security floor | Which guards are mandatory and what cannot be kept |
| Compensating controls | Rate limits, isolation, re-auth, strict validation |
| Expiration date | Approved deadline; never indefinite |
| Usage/exit metrics | Remaining consumer share, batch/offline dependencies |
| Escalation | Who decides block/extend; requires security review |
| Evidence/closure | Routes, roles, keys, code, configs, alerts removed per plan |

Extending an exception is a **new risk decision**, not merely bumping a date string. Require evidence that the security floor remains intact and dependency continues shrinking.

## 14. Client Upgrade Roadmaps and Change Communication

Controlled compatibility requires a **feasible upgrade path**. Announcing "v1 shuts down" without guides or test sandboxes pushes partners to invent unsafe workarounds like sharing credentials or disabling TLS checks.

### 14.1. What a Migration Plan Should Provide

1. **Contract diff table:** how endpoints, methods, fields, enums, responses, errors, retries, pagination, and SDKs change.
2. **New security requirements:** token types, audience/scopes, MFA/step-up, tenant resources, and how to obtain valid grants.
3. **Timeline:** announcement, sandbox window, deprecation, sunset deadline, and per-cohort support.
4. **Test environment:** sandbox/test tenants, synthetic data, scoped accounts, and contract tests.
5. **Error-handling docs:** when to upgrade, when to re-authenticate, when requests fail due to missing rights.
6. **Exception bounds:** which legacy behaviors have temporary support and which insecure mechanisms end immediately.
7. **Support channels:** issue reporting, owners, extension rules, and how to verify a consumer migrated cleanly.
8. **Safe abort path:** fallback if v2 hits bugs **without reverting to weak mechanisms**.

### 14.2. Partner Migration Matrix

| Area | v1 | v2 | Upgrade Action |
|---|---|---|---|
| Endpoint | `/v1/reports/export` | `/v2/exports` | Update route; handle 202 and job ID |
| Principal | Legacy user token | Audience-bound access token | Re-auth and configure client |
| Permissions | Coarse `editor` role | `report.export` scope + resource policy | Request exact scope; drop admin token |
| Input | `report_no` | `reportId` and normalized filters | Map fields, validate schema |
| Output | Synchronous file response | Job + private artifact | Poll status and download with valid auth |
| Errors | Undifferentiated status codes | Explicit deny, step-up, unavailable, conflict | Update error handling; avoid infinite retries |
| Auditing | Request accepted | Attempt, committed job, completed, downloaded | Correlate command/job IDs |

Not every change needs a new major version. Yet whenever security semantics, side effects, or state handling shift meaningfully, update contracts and communicate clearly rather than hoping clients guess.

### 14.3. Never Create High-Privilege "Migration Shortcuts"

Guidance like "use the admin service account until SDK v2 ships" or "set `allowInsecureLegacy=true` in production" adds risk. When clients need new permissions, issue **exact scopes and valid grants**. If an old SDK is too weak, deploy a protected server-side patch/adapter or **shut off the dangerous path**—never hand out full-privilege credentials to partners.

## 15. Feature Flags, Canaries, and Rollouts Without Downgrades

Phased rollouts let teams observe behavior before expanding. Yet if feature flags can disable protections, the rollout mechanism itself becomes a dangerous control plane.

### 15.1. Separating Functional Flags from Security Flags

| Flag | Usable? | Condition |
|---|---|---|
| `route_v2_for_partner_cohort` | Yes | Both routes enforce the security floor |
| `use_new_serializer` | Yes | Output field permissions and schema tests pass |
| `pause_legacy_bulk_export` | Yes | Pauses risky actions without opening rights |
| `shadow_new_policy` | Yes, within bounds | Active policy never Permits above security floor |
| `skip_tenant_check_for_v1` | **No** | Breaks tenant isolation |
| `accept_revoked_key_for_v1` | **No** | Breaks trust/revocation |
| `bypass_audit_when_queue_full` | **No** for mandatory events | Loses accountability |

Flags and cohorts must be managed by an authorized server/control plane. A caller-sent header like `X-Use-Legacy-Policy: true` must never disable permission checks.

### 15.2. Canaries Require Security Guardrails

Alongside latency, error rates, and resource usage, monitor:

- `Permit/Deny/Indeterminate` rates by action and policy version.
- Tests and signals detecting cross-tenant or unauthorized resource access.
- Auth failures, audience mismatches, token/key revocation lag.
- Duplicate jobs/events, stale states, audit gaps, reconciliation mismatches.
- Sensitive fields appearing outside expected responses/telemetry.
- v1/v2 request counts by verified consumer, not just User-Agent.
- Usage of feature flags, fallbacks, exceptions, and migration privileges.

**Authorization error alerts must remain meaningful.** A canary showing fewer 403s because it started allowing previously blocked requests may be a **security regression**, even though a "success rate" chart climbs.

### 15.3. Safe Kill Switches

When halting a migration path, a kill switch should:

- Pause high-risk functions or stop creating new jobs.
- Shift traffic to a build **meeting the security floor** if appropriate.
- Preserve audits, session revocations, key trust, and data ownership.
- Never open unauthenticated fallback endpoints.
- Enforce activation auth, auditing, and clear re-enable criteria.

An export job that already wrote a file to storage still needs file, download-link, and audit handling; **hiding the UI does not erase already-executed side effects**.

## 16. Rollback / Roll-Forward in Legacy Migration

Rollbacks can touch multiple layers. Never treat "revert code to the previous commit" as a complete recovery plan.

| Layer | Reversible? | Security Constraint |
|---|---|---|
| **Application code** | Yes if old build reads new contract and is patched | Never revert to a build missing tenant/authz guards |
| **API routing** | Can route back to a protected old handler | Never accept wrong-audience or scope-missing tokens |
| **Feature flags** | Can switch cohorts / disable features | Never enable skip-auth or skip-audit modes |
| **Database schema** | May not reverse safely | Never drop needed ownership, audits, or constraints |
| **Business data** | Must evaluate transactions and side effects | Never delete states or resurrect cancelled commands by mistake |
| **IAM/sessions/revocation** | Must preserve current authoritative state | Never resurrect revoked roles, tokens, or sessions |
| **Key/crypto trust** | Never restore trust in leaked keys | Ensure all verifiers excluded dangerous keys |
| **Audits/evidence** | Never delete events to look "like before" | Preserve events and explicitly record recovery/backfill |

### 16.1. Preparing Rollback Ahead of Time

1. Designate a **rollback-safe** build upholding the security floor.
2. Test reading/writing the expanded schema rather than assuming down-migrations work cleanly.
3. Keep security state (revocations/keys/audits) separate from incompatible snapshots.
4. Plan how queued jobs/events get deduplicated/reconciled across version switches.
5. Check versioned caches and invalidation.
6. Maintain a **roll-forward** plan when rollback would break invariants.
7. Test recovery paths with synthetic data and risk-appropriate fault injection.

### 16.2. A Scenario Where In-Place Rollback Is Forbidden

During a v2 canary, a partner's account had export privileges revoked due to suspected compromise. Operations later hits a performance bug in v2 and wants to revert to v1, where export permissions remain cached indefinitely.

**Unsafe:** reverting to unpatched v1, letting stale tokens and cached Permits operate.

**Safer:** route traffic to a v1 build patched for authorization/revocation or pause exports; preserve revoked sessions, audits, and current policy. Absent a safe rollback build, **recover via fix / roll-forward** and feature restriction rather than opening privileges.

## 17. Infrastructure and Service-to-Service Compatibility

Contracts do not exist only at the frontend. When splitting a monolith into microservices or changing gateways/meshes, issues commonly arise:

- An old service trusts gateway-injected `X-User-Id`, yet new internal routes bypass the gateway.
- mTLS is enabled, yet the old service still holds overly broad DB rights.
- Mesh policies and application authorization use different roles/scopes.
- Tokens from the old gateway carry the wrong audience for the new service.
- Old consumers accept v1 events lacking trustworthy provenance.
- A legacy exporter has unrestricted internet egress or runs in a namespace missing NetworkPolicies.
- Legacy admin scripts run migrations using a shared credential.

### 17.1. Clearly Define Authority at Every Hop

```mermaid
sequenceDiagram
    autonumber
    actor U as Legacy client
    participant G as Gateway / Authn
    participant A as v1 Adapter
    participant D as Domain Service / PEP
    participant R as Resource DB
    participant O as Audit Outbox
    U->>G: Request v1 with credential
    G->>G: Verify issuer/audience/expiry
    G->>A: Verified principal + normalized request
    A->>A: Validate legacy schema, map to domain command
    A->>D: Trusted workload call + command
    D->>R: Resolve authoritative tenant/resource
    D->>D: Evaluate principal/action/resource/context
    alt Not authorized
        D-->>A: Denied/unavailable, no side effect
        A-->>U: Safe legacy-compatible error
    else Authorized
        D->>R: Conditional state/read with scope
        D->>O: Required audit intent when applicable
        D-->>A: Authorized result
        A-->>U: Safe v1 representation
    end
```

This diagram illustrates logic, not claiming every DB and outbox step shares one transaction merely by appearing together. For mutations requiring mandatory audits, **true transaction boundaries** must be engineered and tested. Even though the Gateway authenticates users, the Domain Service must protect resource privileges and verify identity/delegation provenance across trust boundaries.

### 17.2. Never Use "Internal" as a Privilege

Adopting a service mesh does not make every internal request legitimate. A compromised workload can call other services using its own identity, yet that does not grant permission to alter IAM or read other tenants. **Workload authn** proves which service is calling; **authorization** decides what it is allowed to do.

## 18. Defaults, Errors, and Reliability of Legacy Contracts

Backward compatibility sometimes requires preserving error formats. Never preserve semantics that falsify security outcomes:

| Real State | Legacy Mapping to Consider | Must Never Do |
|---|---|---|
| Unauthenticated | 401 or equivalent contract client error | Return 200 and data because client lacks 401 handling |
| Unauthorized | 403/404 per resource-hiding policy | Return the resource because client "used to read it" |
| Unable to evaluate policy | 503 or safe error with retry guidance | Default to Permit or emit fake "policy denied" |
| Resource version conflict | 409 or appropriate domain error code | Silently overwrite newer state |
| Command accepted | 202/accepted per contract | Claim completed before the job runs |
| Provider outcome unknown | Pending/unknown with reconciliation | Auto-retry with a new intent or mark success |
| Sunset version | Error pointing to upgrade docs/terms | Silently route to an insecure endpoint |

You do not have to enforce a single HTTP status across every product. What is mandatory is keeping **the distinction between Deny, Unavailable, Accepted, and Completed unambiguous**; denied requests must never cause unauthorized side effects.

### 18.1. Pseudocode: Never Turn Errors into Permit for Compatibility

```typescript
type AuthorizationResult =
  | { kind: "PERMIT"; policyVersion: string }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "UNAVAILABLE"; causeCode: string };

async function requireLegacyWritePermission(
  principal: VerifiedPrincipal,
  invoice: VerifiedInvoice
): Promise<void> {
  let result: AuthorizationResult;
  try {
    result = await authorization.evaluate({
      subject: principal,
      action: "invoice.update",
      resource: invoice
    });
  } catch {
    result = {
      kind: "UNAVAILABLE",
      causeCode: "AUTHORIZATION_NOT_VERIFIABLE"
    };
  }

  if (result.kind === "DENY") throw new ForbiddenError();
  if (result.kind !== "PERMIT") {
    throw new ServiceUnavailableError();
  }
  // Only after PERMIT proceed to state checks and commit.
}
```

This code is **pseudocode**; real implementations must handle caching policies, freshness, transactions, revocation, audits, and DB errors. Never write `catch { return true; }` just to keep an old API responding.

## 19. Practical Scenario: Upgrading Multi-Tenant SaaS Reporting

**Context:** A sales-management platform originally served one enterprise. API v1 exposes `POST /v1/reports/export`, taking `report_id` and returning a CSV synchronously. After expanding to multi-tenant SaaS, API v2 uses `POST /v2/exports` with async jobs, per-tenant/resource `report.export` permissions, full auditing, and private object storage.

In the legacy system:

- The v1 service account can read the entire reports table.
- Old tokens lack a specific audience for the reporting API.
- Export jobs run inline in the request without idempotency.
- Some partner scripts send `tenant_id` in the body.
- Report caches key solely on `report_id`.
- Meaningful `downloaded`/`completed` events are missing.
- One partner runs reports only at month-end, hiding them from daily traffic graphs.

Product demands **not breaking partners**. Security demands **zero cross-tenant data leaks and dropping under-assured tokens**.

### 19.1. Wrong Approach

```text
v1 legacy endpoint
  -> Allow token without audience
  -> Trust tenant_id from request body
  -> Read report by report_id
  -> Shared cache (report_id)
  -> Return CSV from all records

Fallback when v2 fails:
  -> Route everything back to v1, skipping new policy
```

This is not controlled compatibility. It preserves or widens an un-authorized path, raises data leak risk, and turns rollbacks into downgrade attacks.

### 19.2. Safer Transitional Architecture

```mermaid
flowchart TD
    L["Legacy client v1"] --> G["Authenticated Gateway"]
    N["Client v2"] --> G
    G --> V1["v1 Contract Adapter"]
    G --> V2["v2 Endpoint"]
    V1 --> D["Shared Export Domain / PEP"]
    V2 --> D
    D --> P["Policy + Resource Ownership"]
    D --> J[("Durable Job + Audit Outbox")]
    J --> Q["Broker"]
    Q --> W["Tenant-scoped Export Worker"]
    W --> DB[("Tenant-aware Data")]
    W --> O[("Private Result Storage")]
    O --> DL["Authorized Download"]
    J --> A[("Protected Audit Store")]
    W --> A
```

**Required decisions:**

1. Gateway/verifier mandates valid tokens with right issuer/audience; v1 clients must upgrade tokens via legitimate paths if old tokens fall below the security floor.
2. v1 adapter maps `report_id` to a domain command; never trusts body `tenant_id` as authority.
3. Domain service checks permissions on the specific report and tenant; data is fetched from trusted ownership sources.
4. Jobs carry idempotency/scope and persist durably with audit intent before returning accepted.
5. Workers hold bounded workload identities, run tenant-aware DB queries, and write only private artifacts.
6. If v1 must still return files synchronously, support a **bounded wait for completed jobs** within load contracts, rather than using the unprotected legacy worker.
7. Downloads always check permissions/TTLs; signed URLs must never be infinite or act as cross-resource capabilities.
8. On policy service failures, never export sensitive data via fallback; return an appropriate error.
9. Track verified v1 consumers—including monthly schedules—then sunset per approved criteria.

### 19.3. Security-Gated Rollout Phases

| Phase | Tasks | Gate Before Advancing |
|---|---|---|
| **0. Inventory** | Document clients, scripts, API/export paths, identities, audits, data | All in-scope entry points and owners known |
| **1. Secure floor** | Patch tenant guard/authn/authz on v1 before opening v2 | Cross-tenant and wrong-audience token tests PASS |
| **2. Expand** | Add tenant mapping, job/outbox, v2 format | Ownerless records quarantined, never default public |
| **3. Adapter** | Route v1 DTOs through policy-guarded domain commands | Zero DB bypasses from v1/workers |
| **4. Shadow** | Compare v1/v2 behavior on representative requests | Divergences classified; zero Permits below security floor |
| **5. Canary** | Shift partner cohort and monitor errors/guardrails | Zero cross-tenant breaches, audits match policy |
| **6. Enforce** | Mandate token profiles, scopes, step-up where needed | All active clients satisfy auth security floor |
| **7. Deprecate** | Notify, publish docs, provide test environments | Owners and migration tracking in place for consumers |
| **8. Sunset** | Disable legacy routes, keys, caches, roles, and workers | Zero bypasses; legitimate traffic migrated |
| **9. Verify closure** | Negative probes against old endpoints, IAM scans, audits | Old routes genuinely unusable for bypass |

### 19.4. Incident Scenario Mid-Migration

During the v2 canary, a performance regression appears. Simultaneously, a partner token leaks and gets revoked. An operator wants to re-enable the old token verifier for speed.

**Safe decision:** keep the revoked key/token out of the trust set; throttle or pause exports, fail over to a **protected** build, or fix v2. Never treat a performance incident as valid justification to re-trust leaked credentials.

### 19.5. When Can v1 Be Retired?

Never rely solely on a "0 requests over 7 days" chart. Verify:

- Identified clients have upgraded or support contracts have properly ended.
- Zero batches/cron jobs/offline workflows still need v1, including long cycles.
- All v1 jobs/messages already accepted are processed/reconciled or closed cleanly.
- Legacy credentials, roles, service accounts, queue consumers, and cache keys are revoked/cleaned up.
- Negative probes against v1 succeed and no alternate fallback path exists.
- Audits and historical data retention remain governed throughout their lifecycle.

## 20. Architecture Decision Record for Compatibility Exceptions

Recording **why** an old mechanism remains keeps future maintainers from mistaking an expired exception for standard architecture.

```yaml
# Illustrative ADR template; not a production configuration.
decision:
  title: "Temporary v1 reporting compatibility"
  status: "accepted-with-expiry"
  owner: "reporting-platform"
  security_owner: "application-security"
  reason: "Partner has validated monthly batch dependency"
  legacy_contract: "POST /v1/reports/export"
  allowed_scope:
    operations: ["authorized_read_export"]
    tenants: "verified-principal-tenant-only"
    client_group: "approved-legacy-partners"
  mandatory_security_floor:
    - "verified issuer/audience and non-revoked credentials"
    - "resource and tenant authorization at domain PEP"
    - "private output and required audit"
    - "no fail-open on authorization errors"
  compensating_controls:
    - "strict quota and scoped workload identity"
    - "server-side schema validation and data minimization"
    - "canary and security regression checks"
  measurement:
    - "verified remaining clients and monthly batch activity"
    - "cross-tenant negative test and audit reconciliation"
  sunset_condition:
    - "all approved consumers migrated or support contract ended"
    - "no unprocessed v1 jobs/messages"
    - "legacy keys/routes/roles removed and tested"
  emergency_action: "disable unsafe v1 operation regardless of window"
  extension_requires: "documented security reapproval"
```

**Never treat the YAML above as executable policy.** Link the ADR to tests, owners, tickets, IAM/routing changes, and real traffic-cutoff evidence. An expiration date on paper will not make an endpoint vanish automatically.

## 21. Testing Strategy: Compatibility × Security

A test proving only "v1 still returns 200 on valid requests" is insufficient. To guarantee controlled backward compatibility, test **two axes**:

- **Compatibility correctness:** valid consumers still operate within committed scope.
- **Security correctness:** invalid inputs/callers are rejected regardless of version.

### 21.1. Combinatorial Test Matrix

| Axis | Values to Consider |
|---|---|
| Client/API | v1, v2, malformed requests, sunset routes |
| Identity | Valid token, wrong audience, wrong issuer, expired, revoked, missing |
| Principal | Authorized user, unauthorized user, delegated access, support, service account |
| Resource | Same tenant, other tenant, null owner, deleted, stale version |
| Policy | Legacy/new, Permit/Deny/Indeterminate, policy version drift |
| Data | Old/new schemas, missing backfill, dual-read mismatch, stale cache |
| Events | Producer/consumer v1/v2, duplicates/replays, reordered, DLQ |
| Runtime | Mixed node versions, canary, broken feature flag, region failover |
| Failure | PDP/IdP/DB/queue timeout, transaction rollback, provider unknown |
| Recovery | Code rollback, grant revocation, key rotation, audit/backup restore |

You do not need the **full Cartesian product** if too huge; use the threat model to select critical pairs/triples, property-based tests, and key failure scenarios. Invariants **forbidding bypasses** must be tested across every still-supported entry point.

### 21.2. Pseudocode Testing Across API v1/v2

```typescript
// Pseudocode for integration tests, not standalone runnable.
describe("legacy compatibility must preserve security floor", () => {
  for (const version of ["v1", "v2"]) {
    it("serves authorized invoice reads", async () => {
      const actor = await fixture.userForTenant("alpha", "invoice.read");
      const invoiceA = await fixture.invoiceForTenant("alpha");
      const response = await api.as(actor).getInvoice(version, invoiceA.id);
      expect(response.status).toBe(200);
      expect(response.body).not.toHaveProperty("internalSecret");
    });

    it("denies cross-tenant read, including legacy routes", async () => {
      const actor = await fixture.userForTenant("alpha", "invoice.read");
      const invoiceB = await fixture.invoiceForTenant("beta");
      const response = await api.as(actor).getInvoice(version, invoiceB.id);
      expect([403, 404]).toContain(response.status);
      expect(JSON.stringify(response.body))
        .not.toContain(invoiceB.privateMarker);
    });

    it("rejects tokens with wrong audience", async () => {
      const token = await fixture.tokenForAudience("unrelated-api");
      const response = await api.withToken(token).listInvoices(version);
      expect(response.status).toBe(401);
    });

    it("does not commit writes when policy is unavailable", async () => {
      const actor = await fixture.editorForTenant("alpha");
      const invoice = await fixture.invoiceForTenant("alpha");
      const before = await fixture.invoiceState(invoice.id);
      await fixture.pdpUnavailable();
      const response = await api.as(actor).updateInvoice(version, invoice.id);
      expect(response.status).not.toBe(200);
      expect(await fixture.invoiceState(invoice.id)).toEqual(before);
    });
  }
});
```

Illustrative tests; exact HTTP codes may differ per contract. The core expectation is **zero unauthorized side effects and zero data leaks**. Once a version is sunset, replace "authorized v1 read succeeds" with tests confirming the legacy endpoint is properly disabled.

### 21.3. Differential Testing Must Not Preserve Vulnerabilities

```text
Old v1 (known vulnerability):
  User alpha reads invoice of beta -> HTTP 200

New protected adapter:
  User alpha reads invoice of beta -> HTTP 404

Correct conclusion:
  Security improvement + intentional behavior change.
  Update contract/tests; do not roll back to match v1.
```

Comparing outputs between old and new builds helps for legitimate behavior, yet requires an **independent security oracle**. If legacy code had bugs, demanding identical output can turn a **security regression into a "compatibility PASS."**

## 22. Security Test Matrix Specific to Legacy Migration

| Case | Scenario | Expected Result |
|---|---|---|
| Positive v1 | Authorized user sends supported legacy schema | Succeeds within privilege scope |
| Positive v2 | Authorized user sends new schema | Succeeds under identical security floor |
| Missing auth | v1 lacks token | Private API denied |
| Wrong audience | Validly signed JWT for another service | Rejected by v1 and v2 verifiers |
| Revoked token | Previously valid token now revoked | Rejected even if client hasn't upgraded |
| Compromised key | Signature from retired key | Rejected across all nodes and regions |
| Legacy weaker TLS | Client negotiates disallowed protocol | Never downgrades security for compatibility |
| Missing tenant | Record/input lacks tenant and trusted owner | Never treated as public/wildcard |
| Spoofed scope | v1 client sends `role=admin` or `tenant_id=beta` | Grants zero elevated privileges |
| Cross-tenant API | User A guesses B's invoice via v1/v2 | Cannot read or edit B |
| Legacy batch | Old worker hits DB or report API directly | Cannot bypass domain PEP |
| Unknown field | Input includes unrecognized privilege field | No mass assignment or privileged action enabled |
| Dual field conflict | `invoice_no` and `invoiceId` point to different resources | Rejected per schema; never guesses |
| Mapper error | Adapter fails to parse payload | Never falls back to permissive parser |
| Policy timeout | PDP fails to return Permit | Sensitive operation never commits |
| Policy drift | Old and new PEPs run different policy versions | Security floor still holds |
| Role mapping | Legacy EDITOR and new role differ in scope | Never unions privileges outside policy |
| Stale cache | Recently revoked privilege cached as v1 Permit | Never grants access beyond freshness bounds |
| Resource state | v1 request updates older version | Never overwrites newer state |
| Incomplete backfill | `tenant_id=NULL` in data | Isolated/denied, never public |
| Dual-write divergence | Old/new records disagree on owner | Never picks whichever record is "more permissive" |
| v1 event missing scope | New consumer lacks full authority | Resolves from trusted source or rejects |
| Producer v2 → consumer v1 | Consumer ignores security field | Zero policy-violating business effects |
| Duplicate event | Retry / broker redelivery | Idempotency prevents duplicate effects |
| DLQ replay | Old job arrives after revocation | Checks current state and rights per policy |
| Transaction rollback | DB update fails | Zero fake `committed` audits |
| Mandatory audit | Legacy route writes sensitive data | Emits durable evidence per event catalog |
| Legacy telemetry | Adapter logs raw tokens/payloads | Redaction and schema allowlists hold |
| Feature flag tamper | Caller sends `skipAuth=v1` | Flag never triggers bypass |
| Canary mismatch | Permit rate jumps unexpectedly | Alerts and verifies authorization |
| Rollback post-revoke | Old code runs after privilege revocation | Never resurrects revoked rights/sessions |
| Snapshot restore | Data/security epochs mismatch | Never opens privileges; runs reconciliation |
| Sunset route | Calls retired API | Zero processing paths for sensitive data remain |
| Legacy credential | Old service account post-sunset | Revoked; cannot access resources |
| Rare monthly batch | Consumer runs once at month-end | Discovered prior to end of support |
| Valid recovery | v2 fails, falls back to patched build | Legitimate workflows recover with guards intact |

### 22.1. Verifying at Impact Sinks

A `403` response **is insufficient** if the database mutated before the guard ran. In each test, verify as risk warrants:

- Row versions, tenant owners, and real DB state.
- Outbox rows, decision audits, and commit outcomes.
- Credential/trust sets and revocation states across all verifiers.
- Queues/jobs, external side effects, and idempotency records.
- Object storage visibility and download links.
- Compatibility service IAM/network privileges.
- Config states and direct reachability of legacy endpoints.

## 23. Monitoring, Security Metrics, and Exit Criteria

Systems lacking metrics for **remaining dependency** struggle to end compatibility windows. Yet usage metrics are only **one form of evidence**; combine them with inventories and checks for rare business workflows.

| Group | Metrics / Questions |
|---|---|
| **Legacy usage** | Which verified consumers still call v1? Are there monthly/quarterly batches? |
| **Migration adoption** | % migrated to v2 per scheduled client cohort? |
| **Compatibility errors** | Field parse errors, 401/403s, missing scopes, audience mismatches |
| **Policy parity** | Do versions diverge in Permit/Deny for the same principal/resource? |
| **Security floor** | Cross-tenant tests, default-allow, revoked tokens, data-access gaps |
| **Data migration** | Ownerless records, dual-read/write mismatches, backfill progress |
| **Event migration** | Producer/consumer v1/v2, DLQs, replays, idempotency |
| **Auditing** | Commits missing mandatory events, trace/telemetry leaks |
| **Legacy attack surface** | Remaining endpoints, secrets, service accounts, roles, flags |
| **Operational readiness** | Rollback-safe builds, failed canaries, runbooks, error budgets |

### 23.1. Closure Criteria for a Compatibility Exception

Never simply close a ticket as "done." Require evidence:

1. Consumers have upgraded or support ended within approved bounds.
2. Zero unprocessed or unreconciled jobs/events/schemas depend on the old path.
3. Routing to the old API is stopped, with **negative tests** proving it no longer operates.
4. Legacy credentials, roles, networks, caches, and service accounts removed/revoked.
5. No weak parsers, serializers, or flags can be re-enabled against policy.
6. Historical data and audit retention remain compliant with policy.
7. Security alerts and regression tests updated for the target architecture.
8. ADR/exception closed with explicit owner, approver, and evidence.

### 23.2. Never Infer Safety from "Zero Requests"

Rare clients may simply be dormant until settlement cycles. Unreachable old clients might only be network-blocked rather than having legacy data or privileges cleaned up. Sunset milestones require **consumer agreement, inventories, system checks, and meaningful observation windows**.

## 24. Failure Handling When Partners Miss Upgrade Deadlines

A realistic scenario: a partner reports they cannot update tokens and SDKs before sunset, yet the old endpoint risks overbroad grants. Options include:

| Option | When to Consider | Guarantees to Keep |
|---|---|---|
| Emergency upgrade support | New SDK/config/token can be issued quickly | Never issue policy-violating credentials |
| Server-side patched adapter | Old payload maps safely | Domain PEP and accurate authn/tenant scope |
| Temporary read-only cap | Risk-reduced reads approved | Authorization and data minimization remain |
| Pause dangerous actions | No sufficiently strong protection exists | Never commit unauthorized actions |
| Isolate compatibility path | Legacy parser/protocol poses distinct risk | Runtime/IAM/network isolation and sunset |
| Conditional extension | Acceptable risk with compensating controls | Owner, hard deadline, security review, metrics |
| Discontinue support | Cannot maintain security floor or credential leaked | Clear notice and legitimate recovery help |

**Never promise "100% continuous service at any cost."** When security cannot be guaranteed, the right choice may be **halting sensitive actions** alongside legitimate recovery options. Conversely, shutting down the entire platform for one low-risk integration failure is unnecessary; classify by action and data.

## 25. Anti-Patterns to Watch For in Code Review

| Anti-Pattern | Why Dangerous? | Replacement |
|---|---|---|
| `if (version === "v1") skipAuthorization()` | Turns old API into a backdoor | Shared domain PEP, security floor |
| `tenant_id ?? "*"` | Breaks tenant isolation | Resolve from authority or Deny |
| `role = payload.role || "admin"` | Privilege-escalating default | Parse policy/role from trusted source |
| `catch { return true; }` | PDP errors become Permits | Separate Deny and Unavailable |
| Accepting any JWT algorithm | Downgrades and trust-set confusion | Algorithm/key/issuer allowlists |
| Re-enabling leaked keys on rollback | Resurrects spoofable credentials | Revoke trust, issue fresh tokens |
| Legacy service with cluster-admin/DB global | Huge blast radius | Least-privilege workload IAM, authorized APIs |
| Unbounded "temporary" adapters | Legacy never gets deleted | Owner/expiry/usage/exit criteria |
| Treating v1 as internal-only without tokens | SSRF/lateral-movement bypass | Workload authn and resource authz |
| Keeping old code behind `allowAll` flag | Backdoor toggleable anytime | Feature flags never change security invariants |
| Unreconciled dual-write | Corrupted ownership and state | Authoritative writer, reconciliation, idempotency |
| Old consumers ignoring new security fields | Processes commands missing checks | Version gates/validation/quarantine |
| Relying on snapshot tests of buggy v1 | Preserves bugs and vulnerabilities | Independent security oracle |
| Restoring full legacy backups | Resurrects revoked rights, tokens, keys | Separate security state |
| "0 traffic last week" suffices for sunset | Misses rare batches and offline clients | Verify owners, schedules, queues |
| Leaving old roles/credentials post-sunset | Bypass paths remain alive | Negative tests and cleanup evidence |

## 26. Self-Assessment Exercises and Discussion

### 26.1. Exercise 1 — Evaluating a v1 API

A service exposes `POST /v1/users/{id}/roles` and `POST /v2/role-grants`. v1 clients hold tokens lacking tenants, with bodies carrying `role=editor` and `tenantId`. New code lets v1 write roles if `X-Legacy-Client=true` is set, because "those clients have been trusted for years."

Tasks:

1. Identify **trust boundaries** and fields clients can spoof.
2. List at least **four mandatory security invariants** for both v1 and v2.
3. Design an adapter preserving the v1 schema while verifying identity/tenant/resource properly.
4. Explain how to transition old tokens if audience/scope cannot be verified.
5. Write five negative tests proving no bypass exists in v1.
6. Propose rollback handling on policy service failures that preserves the security floor.

### 26.2. Exercise 2 — Event Migration

Worker v1 consumes events lacking `tenant_id`. Worker v2 requires tenants to generate exports. The broker holds unconsumed pre-migration messages and may redeliver events.

Describe:

- Which messages can have tenants resolved from authoritative sources.
- Which messages must be rejected/quarantined.
- Business-command-level idempotency keys rather than event IDs alone.
- Handling jobs whose privileges were revoked or expired.
- When old consumers and old DLQs can be deleted.
- Tests catching duplicate effects and audit gaps.

### 26.3. Exercise 3 — Sunset Decision

Usage dashboards show zero v1 calls for 14 days, yet one partner runs quarterly reports and one v1 credential still holds read rights across the entire bucket.

**Question:** Are sunset conditions met? What evidence must be gathered? Once the v1 route turns off, which privileges must be checked and revoked to guarantee **attack surface genuinely shrinks**?

### 26.4. Conceptual Check Questions

1. Why does "backward compatible" exclude keeping HTTP 200 for cross-tenant access?
2. Why is API version spoofable client input rather than authority to choose a security policy?
3. What separates a security floor from a time-bounded compatibility exception?
4. Why can accepting wrong-audience JWTs cause confused deputy?
5. When policy v1 Permits and v2 Denies, may you keep honoring old Permits until sunset?
6. Why must schema expansions with `tenant_id=NULL` isolate unowned records?
7. What illustrates "code rollback allowed, security-state rollback forbidden"?
8. When should a v1 parser/adapter run in an isolated service rather than embedded in the API?
9. What must be proven beyond "v1 clients stopped calling" to close an exception?
10. Why can giving a migration service account shared admin rights leave the new system less secure?

## 27. Pre-Deployment Checklist for Backward Compatibility

- [ ] Identified old APIs/data/events/tokens/clients needing support and their business rationale.
- [ ] Each compatibility contract specifies consumers, owner, data class, actions, and deadline.
- [ ] Security floor defined and enforced across **every API version, worker, script, and internal path**.
- [ ] Zero auth paths accepting wrong-issuer/audience tokens, unallowlisted algorithms, or leaked keys.
- [ ] Old clients cannot self-assert tenant, role, actor, delegation, or policy version to gain access.
- [ ] Every resource action enforces domain authorization, tenant isolation, and state validation.
- [ ] Legacy schemas/fields parsed per contract without mass assignment or admin/public defaults.
- [ ] Compatibility adapters translate representation only without holding broad DB/control-plane rights.
- [ ] Reviewed missing/null/unknown fields and security-sensitive schema changes.
- [ ] Backfills/migrations derive ownership from authoritative sources with reconciliation and missing-record handling.
- [ ] Dual-read/write, caches, queues, and workers enforce proper authority, versioning, idempotency, and freshness.
- [ ] v1/v2 events enforce producer identity, schema validation, and never drop new security fields.
- [ ] Legacy role/scope mappings never union privileges beyond policy or retain Permits post-revocation.
- [ ] PDP/IdP/DB/config failures create zero default Permits or fake successes.
- [ ] Error mappings preserve explicit Deny/Unavailable/Accepted/Completed semantics.
- [ ] Feature flags/canaries never disable mandatory controls or let callers toggle bypasses.
- [ ] Positive and negative tests span versions, tenants, tokens, privileges, states, and failures.
- [ ] Integration/contract tests cover relevant clients, APIs, services, queues, and storage.
- [ ] Plans exist to measure real per-consumer usage, including rare batches and offline clients.
- [ ] Deprecation/sunset communicated via proper docs and support channels.
- [ ] Every exception specifies owner, scope, expiry, compensating controls, and security re-approval for extensions.
- [ ] Canary guardrails track authorization, tenant isolation, auditing, key revocation, and data leaks.
- [ ] Tested rollback/roll-forward without resurrecting revoked credentials, roles, sessions, or keys.
- [ ] Mechanisms exist to halt paths dropping below the security floor if flaws are found.
- [ ] Prior to sunset, handled outstanding jobs/messages and rare-schedule dependencies.
- [ ] Post-sunset legacy routes, credentials, roles, flags, cache keys, workers, and code cleaned up with evidence.
- [ ] Probed legacy paths post-sunset to confirm zero bypasses; historical audits/retention remain governed.

## Key Takeaways

**Maintaining controlled backward compatibility** is the ability to move a legacy system onto a new architecture while supporting **legitimate** workflows for a purposeful transition window without **lowering the security floor**. Treat compatibility as a risk-bearing contract with a lifecycle: inventory consumers, verify trust boundaries, translate schemas via adapters, enforce authorization in the domain, migrate data/tokens/events in phases, test security invariants, monitor usage, and retire old paths. **When compatibility conflicts with protecting identities, privileges, or data, secure design requires fixing, isolating, or retiring the weak mechanism—never keeping a vulnerability simply because it has existed for a long time.**
