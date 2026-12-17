# What Is Secure Evolvability

**Secure evolvability** is the **ability to change and extend a system over time while maintaining, verifying, and potentially strengthening its core security properties**. Change here is not limited to adding features: it also includes architectural transitions, API upgrades, replacing authentication mechanisms, modifying authorization policies, rotating keys, migrating data, replacing libraries, and retiring legacy components.

A system may be secure at the time of its initial deployment yet become less secure after a few releases: adding an API that bypasses authorization, keeping a legacy endpoint without MFA for compatibility, moving data into a service that does not enforce tenant isolation, or rolling back in a way that revives revoked permissions. Secure evolvability asks the critical question: **after a change, which security guarantees still hold, what evidence proves they hold, and how will the system behave if the transition fails?**

In the **Secure evolvability** chapter of the **Secure Design Principles** module, this concept applies the principles of **least privilege, fail-safe defaults, defense in depth, and fail-secure error handling**, while practicing **trust boundary identification, attack surface reduction, and pre-implementation architectural decision review**. Secure evolvability is a property of the **architecture, change process, verification methods, and recovery capabilities**, rather than a standalone framework or tool.

> **Core mindset:** a change is only considered security-complete when the system preserves its required invariants **before, during, and after** the transition — including while old and new versions are running concurrently.

## Learning Objectives

After this lesson, you will be able to:

1. Define secure evolvability and distinguish it from maintainability, extensibility, backward compatibility, resilience, and security by design.
2. Identify risks that arise when extending features, adding services, changing data flows, identity mechanisms, policies, and dependencies.
3. Establish **security invariants** and **fitness functions** (architectural verification checks) that apply across versions.
4. Design controlled changes using **change-based threat modeling, versioned contracts, phased migrations, staged rollouts, rollbacks, and legacy path retirement**.
5. Explain why weak mechanisms must not be kept indefinitely solely for compatibility, and why application rollbacks must not undo security revocation events.
6. Outline and test a transition plan from a single-tenant to a multi-tenant architecture without exposing cross-tenant data.

## 1. From Point-in-Time Security to Multi-Version Security

Conventional secure design reviews often focus on a single version:

- Does the API authenticate and authorize requests properly?
- Is sensitive data protected?
- If a dependency fails, does the system fail safely?
- Have trust boundaries and attack surfaces been identified?

Secure evolvability adds the dimension of **time**:

- When API v2 is introduced, does API v1 continue to protect data as committed?
- When some instances already run the new code and the rest run the old code, which policy is enforced?
- When rotating signing keys, do clients and servers receive the trusted key set in the right order?
- During data migration, do access permissions and tenant isolation remain accurate during the dual-read/dual-write phase?
- When a vulnerability is discovered, can weak algorithms or endpoints be retired without paralyzing the entire system?
- If a rollout fails, can the system return to an operational state **without restoring revoked permissions**?

### 1.1. Distinguishing Related Concepts

| Concept | Focus | Example | How It Differs from Secure Evolvability |
|---|---|---|---|
| **Maintainability** | Ease of fixing, reading, and maintaining | Small modules, clear tests | Easily modifiable code can still introduce vulnerabilities when policies change |
| **Extensibility** | Ease of adding behavior or integrations | Plugins, API extensions | Extension points can become privilege escalation paths |
| **Backward compatibility** | Legacy clients continue to operate | Keeping the v1 endpoint during upgrades | Must not mean keeping weak protocols forever |
| **Resilience** | Withstanding faults and recovering from incidents | Failover, retry, backup | Secure evolvability also examines **security correctness across changes** |
| **Security by design** | Building security into the design from the start | Least privilege, trust boundary | Secure evolvability preserves and evolves those guarantees across generations |
| **Crypto agility** | Controlled replacement of cryptographic algorithms, keys, and protocols | Key rotation, deprecating old algorithms | A specialized capability within secure evolvability |

These attributes complement one another. A modular architecture reduces the blast radius of changes, but if a module can grant itself broad permissions or bypass a policy enforcement point, **extensibility does not equal security**.

### 1.2. Defining a Good Outcome

A change demonstrates good secure evolvability when:

1. **Security invariants are clearly defined** and are not weakened during the transition.
2. **The impact of the change is bounded**, preventing permissions or configurations from leaking into unrelated components.
3. **Versions have verified compatibility contracts**, covering tokens, APIs, data, policies, and failure behavior.
4. **Deviations are detectable** through tests, telemetry, audits, and real-state verification.
5. **Safe rollback/roll-forward paths exist**, without restoring dangerous credentials, permissions, or configurations.
6. **A retirement plan exists** for legacy mechanisms, progressively shrinking the attack surface instead of accumulating compatibility code forever.

## 2. Why Do System Changes Introduce New Security Risks?

A seemingly small change can cross multiple boundaries.

**Example:** an order management application originally served a single company. The product team wants to sell to multiple companies, so they add a `tenant_id` field and a new reporting API.

- The old API queries orders by `order_id` without filtering by `tenant_id`.
- The export job runs under a service account with read access to the entire database.
- The old cache uses the key `order:{id}`, without a tenant component.
- Audit logs record only `user_id`, not the tenant.
- Legacy tests only used a single tenant, so cross-tenant access was never detected.

The new feature may work on the happy path while violating the invariant **"a user in tenant A cannot read or modify tenant B's data"** through the old API, cache, or background job.

### 2.1. Common Change Types Requiring Security Review

| Change Type | Security Risk | Questions to Ask |
|---|---|---|
| Adding an endpoint or feature | New entry point, missing validation/authorization | Do all entry paths share the same policy and resource checks? |
| Splitting into services/microservices | New trust boundaries, workload identities, and permissions | Does the target service verify who is calling and on whose behalf? |
| Adding tenants/regions | Data leakage, geographic policies, cross-scope permissions | Are there tenant/region invariants in DB, cache, queues, and object storage? |
| Changing tokens/SSO | Wrong audience, issuer, stale sessions, old keys | Does the resource server properly validate the trust set and session state? |
| DB/schema migration | Missing/null authorization columns, incorrect backfill, state loss on rollback | In each phase, where is data read from and how is it protected? |
| Upgrading dependencies | Breaking changes, new vulnerabilities, changed secure defaults | Are version control, provenance, and regression tests in place? |
| Changing encryption/keys | Inability to decrypt old data or continued acceptance of compromised keys | Is there a plan for trust transition, key versioning, and key retirement? |
| Feature flags | Execution paths outside policy, overly broad toggle permissions | Who can toggle flags, and what is the default behavior if the flag system fails? |
| Rollback or disaster recovery | Resurrection of revoked sessions/permissions | Which security state sets must never be rolled back? |
| Retiring legacy APIs | Clients still dependent, insecure fallbacks | Are there usage metrics, a sunset plan, and a migration roadmap? |

## 3. Security Invariants as the Anchor for Evolvability

A **security invariant** is a condition that must always hold true within a specific scope, regardless of which version the code is on.

Examples:

- Users may only read data belonging to their authorized tenant under the current authorization decision.
- Every sensitive write operation must be authenticated, authorized, and checked against resource state at the enforcement point.
- No API may accept an access token with the wrong issuer or audience, even if the client uses an older version.
- Revoked permissions must not be automatically re-granted after a rollout, rollback, or restore.
- Workload accounts must not have permission to modify resources outside their assigned scope.
- Creating an asynchronous job must not bypass quota, tenant, or audit checks merely because execution is deferred.
- Passwords, raw tokens, private keys, or secrets must never be written to logs or traces.

### 3.1. Distinguishing Invariants from Configuration Parameters

| Category | Example | How to Manage |
|---|---|---|
| **Invariant** | No unauthorized cross-tenant access | Do not allow feature flags or API versions to bypass it |
| **Controlled mutable policy** | Which roles can export reports, when step-up auth is required | Versioned policy, review, audit, and testing |
| **Operational parameter** | 2-second timeout, quota of 5 concurrent jobs | Bounded configuration, load testing, and rollback |
| **Service objective** | p99 latency, error budget, recovery time | Monitoring, SLOs, and incident response |

"Never have bugs" is not a verifiable design invariant. By contrast, "every order read query enforces a tenant predicate derived from the verified principal" is a concrete, testable commitment.

### 3.2. Invariants Must Hold During Transition Phases

```mermaid
flowchart LR
    A["V1: initial state"] --> B["Expand: support both old/new formats"]
    B --> C["Migrate: incrementally shift data/traffic"]
    C --> D["Enforce: new policy active"]
    D --> E["Contract: remove legacy paths"]
    A -. "security invariant" .-> E
```

A common mistake is testing only the final `V2` state. In reality, high risk often lies in the **phase where V1 and V2 operate concurrently**: one node already requires tenant context while an older node accepts requests without it; a cache uses new keys while an older worker still reads old keys.

Therefore, for each phase, explicitly specify:

1. Which data is authoritative?
2. Which versions are allowed to read/write, and which token types are accepted?
3. Where is authorization enforced?
4. How are lost connections or incompatible data handled?
5. What conditions permit advancing to the next phase?

## 4. Design Principles Underlying Secure Evolvability

### 4.1. Least Privilege Across Every Change

Every new service, pipeline, or role should be granted the **smallest necessary scope of permissions**. When splitting a system, do not copy the monolith's full permissions to every microservice. When adding an administrative feature, do not grant delete-all-resources permissions merely because reading cluster status is needed.

Unused legacy permissions must be reviewed and revoked on schedule. Continuously **adding permissions** for migration convenience expands the attack surface with every release.

### 4.2. Fail-Safe Defaults with Bounded Compatibility

If `tenant_id` is unknown, a new token version is unrecognized, or resource ownership cannot be verified, **do not allow by default**. The system may deny the request or route it through a controlled migration flow, rather than introducing an `allowAllForLegacyClients=true` mode.

Every compatibility exception needs an **owner, scope, expiration date, compensating controls, and usage telemetry**. "Temporary" exceptions without an end date often become weak mechanisms that persist for years.

### 4.3. Defense in Depth When Splitting Components

A gateway validating a token does not mean downstream services can trust arbitrary self-asserted headers. A UI hiding an admin button does not replace server-side authorization. A database with row-level policies does not replace command and tenant checks in the service. Additional protective layers limit impact when one component changes erroneously.

### 4.4. Protecting Trust Boundaries Across Every Version

Whenever an API, queue, event, storage system, or operator traverses a new component, re-evaluate **who authenticates whom**, **which fields can be spoofed**, and **who has authority to turn data into a decision**.

For example, adding a worker to process payments does not mean the worker may trust an `approved_by` field in a client-supplied message. The message should only reference an authenticated command, an authorized action/resource, and a committed or re-verifiable state.

### 4.5. Controlled Error Handling

Incompatibilities, stale caches, policy store outages, or out-of-sync rollouts must never result in bypassing authentication or authorization. Yet failing closed on all non-essential flows indiscriminately can cause outages: classification by risk is required.

For example, reading public configuration data may continue using a valid cached copy within an allowed window; administrative privilege elevation must deny when a trusted authorization decision is unavailable.

## 5. Architecting for Bounded Change

An architecture that evolves securely typically exhibits the following properties:

| Capability | Design Approach | Security Benefit |
|---|---|---|
| **Clear module/service boundaries** | Well-defined interfaces, data owned by a single service | Reduces paths that could bypass policy |
| **Principled, consistent enforcement** | PEP on every execution path, versioned PDP/policy | Prevents legacy APIs and new workers from applying conflicting rules |
| **Versioned contracts** | API schemas, event schemas, token profiles, data | Detects incompatibilities explicitly rather than guessing silently |
| **Config as controlled data** | Review, ownership, value bounds, audit | Prevents "config changes" from becoming security bypasses |
| **Durable, historical changes** | Versioned migrations, idempotency, outbox where needed | Simplifies event reconciliation and returning to a trusted state |
| **Invariant testing** | Integration, contract, authorization, and migration tests | Proves conditions hold across versions |
| **Protected observability** | Metrics, logs, traces, audits without secrets | Detects anomalies without introducing data leaks |
| **Retirement path for legacy parts** | Deprecation, sunset, usage tracking, replacement plan | Reduces security debt and attack surface |

**Splitting services does not automatically improve security.** If each service has inconsistent policies, tokens propagate indiscriminately, and DB permissions are broad, the new architecture can be more dangerous than the monolith. Evolvability comes from **contracts, boundaries, permissions, and verification**, not from the number of microservices.

## 6. Change-Based Threat Modeling: Evaluating the Delta, Not Just the Final Version

Before an architectural change, ask **what newly appears or disappears**.

### 6.1. Recommended Process

1. **Describe the change:** features, data, APIs, policies, dependencies, versions, and traffic sources.
2. **Map before/after paths:** identify where data travels, where decisions are made, and where configuration is distributed.
3. **List assets and invariants:** identities, permissions, tenants, secrets, audit logs, availability, and revocation state.
4. **Identify new boundaries:** services, queues, vendors, cloud regions, pipelines, operators, or legacy clients.
5. **Find bypass paths:** legacy endpoints, background jobs, internal APIs, caches, maintenance scripts, and schema fallbacks.
6. **Design phased migration:** version combinations, feature flags, who can enable them, and how to fail safely.
7. **Select evidence:** tests, metrics, audits, security property checks, and rollback criteria.
8. **Record decisions:** architecture documentation/ADR with owner, exception deadlines, and sunset roadmap.

### 6.2. Delta Assessment Table

| Question | Before Change | After Change | New Risk | Control |
|---|---|---|---|---|
| Who can call the API? | Internal mobile app | Mobile + partner APIs | New token audiences/clients | Distinguish issuer, audience, scope |
| Who stores data? | Single database | DB + object storage | Shared bucket across tenants | Access policies, prefix/object ownership |
| Who executes jobs? | Synchronous API | Asynchronous worker | Message replay and service privilege | Verified commands, idempotency, workload identity |
| Where do permission policies live? | Monolith | Gateway + service + PDP | Divergent checks across layers | PEPs with consistent contracts and tests |
| Where are audit trails stored? | Application logs | Logs + audit store + vendor | Missing events or data leaks | Audit schema, retention, redaction |

## 7. Architecture Decision Record (ADR) for Security Changes

An important change decision should capture at least:

```text
Title: Migrate order API to tenant-aware authorization
Status: Proposed / Accepted / Superseded
Owner: Platform + Security + Order Team

Context:
  - V1 uses order_id without tenant context.
  - V2 serves multiple organizations with sensitive data.

Security invariants:
  - Cannot read/modify orders of another tenant.
  - Do not trust caller-supplied tenant_id.
  - All mutations have audit records and resource versioning.

Options:
  - Add tenant guard to V1, then deploy V2.
  - Switch immediately to V2 for all traffic.

Decision:
  - Enforce guard in V1 first.
  - Expand schema, backfill, verify, canary V2.
  - Sunset V1 only after measuring that required traffic has drained.

Risks:
  - Legacy cache keys lack tenant.
  - Export worker runs with overly broad DB permissions.

Validation:
  - Cross-tenant tests for API, worker, and cache.
  - Shadow policy comparison, canary deny metrics.
  - Kill switch does not bypass authorization.

Rollback:
  - Code can roll back only to a version with the tenant guard fixed.
  - Never restore revoked permission states.
```

ADRs help future engineers understand **why** a decision was made. They do not replace actual reviews or testing; time-bound risk acceptances must be tracked until closure.

## 8. Security Fitness Functions: Continuous Security Verification

A **fitness function** is a repeatable check that evaluates an architectural property. For secure evolvability, key invariants should be turned into **tests, CI/CD rules, or runtime checks**.

Examples:

| Invariant | Verification Check | When It Runs |
|---|---|---|
| No cross-tenant data access | Test API/DB/cache with two distinct tenants | PR, integration, pre-release |
| Wrong-audience tokens are rejected | Test validly signed token with wrong `aud` | Auth changes and regression |
| No workload has cluster-admin outside policy | IAM/RBAC checks and policy-as-code | IaC changes, pre-deploy, scheduled |
| No raw credentials logged | Synthetic marker tests through logger/trace/collector | Unit/integration and observability upgrades |
| Privileged operations have durable audit | Commit/outbox tests, audit gap and recovery checks | Integration, failure injection |
| Legacy APIs cannot bypass new policies | Contract/security regression tests for both v1/v2 | Throughout migration |
| Rollback does not resurrect revoked permissions/sessions | Restore/rollback scenario tests | DR drills and releases |
| Deprecated signing algorithms are rejected | Negative JWT/crypto verification tests | Key rotation, library upgrades |

### 8.1. Multi-Tenant Authorization Test Example

```typescript
// Test pseudocode: API/function names are illustrative.
describe("orders isolation across versions", () => {
  for (const apiVersion of ["v1", "v2"]) {
    it("does not expose tenant B data to tenant A", async () => {
      const tokenA = await issueTestToken({
        subject: "user-a",
        tenant: "tenant-a",
        audience: "orders-api"
      });
      const orderB = await createOrderForTenant("tenant-b");

      const response = await testClient.get(
        apiVersion,
        orderB.id,
        tokenA
      );
      expect([403, 404]).toContain(response.status);
      expect(response.body).not.toContain(orderB.privateMarker);
    });
  }
});
```

This test illustrates the **expected security condition**, not standalone runnable code. Choose 403 or 404 based on your policy for preventing resource existence disclosure; do not assume every system must return the same code. Writes, lists, searches, exports, caches, async jobs, and direct storage access must also be tested. Testing only the API v2 happy path is insufficient.

### 8.2. Tests Must Prove Both "Correct Allow" and "Correct Deny"

A test suite that expects 403 for every request might score high on security while rendering the service useless. Simultaneously verify:

- Users with valid permissions in the right tenant can complete their tasks.
- Users lacking permissions are denied, even when altering URLs, bodies, or roles.
- Clients on legacy versions do not receive extra permissions.
- When the PDP, cache, or dependent services fail, sensitive actions do not fall back to default permit.
- Revoked tokens/credentials do not come back to life after deploys, restarts, or backup restores.

## 9. API Evolution and Safe Compatibility Contracts

API versioning is not merely changing `/v1` to `/v2`. It can change:

- Which fields the client sends and the server trusts;
- Who is authorized for an action;
- How resources, tenants, owners, and states are represented;
- Error/response codes used for client-side decisions;
- How concurrent requests, retries, and idempotency are handled.

### 9.1. Four Rules When Supporting Legacy Versions

1. **Maintain a security floor:** every active version must meet the published minimum protection baseline; legacy versions missing guards must be patched or shut down.
2. **Do not rely on client-asserted fields for authorization:** `user_id`, `tenant_id`, and `role` in body/query/headers do not replace an authenticated principal.
3. **Validate explicitly:** new fields have safe defaults, unknown fields do not become permissions; prevent mass assignment and ambiguous parsing.
4. **Have a sunset plan:** measure traffic, announce replacements, set compatibility deadlines, retire weak mechanisms, and verify no fallback paths remain.

### 9.2. Legacy vs. New API Example

**Dangerous design:**

```json
{
  "order_id": "ORD-42",
  "tenant_id": "tenant-b",
  "role": "admin"
}
```

If the server directly trusts `tenant_id` and `role` from the payload to return an order, callers can manipulate inputs and escalate privileges.

**Better design:**

```text
Authenticated principal:
  subject  = user:42
  tenant   = tenant-a
  roles    = [order-reader]

Command:
  order_id = ORD-42

Server:
  1. Validate command schema.
  2. Resolve order ownership from authoritative data.
  3. Evaluate principal + action + resource + tenant.
  4. Deny if mismatch.
  5. Return only fields allowed by policy.
```

A new version may support richer scopes or fields, but **the authorization baseline must apply to both v1 and v2**. If the legacy API cannot be fixed yet, prevent it from processing data requiring the new policy until adequate controls are in place.

### 9.3. Compatibility Does Not Include "Automatic Security Downgrade"

If a client does not support a mandatory authentication mechanism, do not silently fall back to weak passwords/tokens or unauthenticated endpoints. Instead, provide upgrade notices, a migration path, and supported transitional alternatives for a bounded time. Check for downgrade risks across gateways, APIs, SDKs, proxies, and discovery mechanisms.

## 10. Data Schema Evolution and Controlled Migration

A database change may be safe in its final state yet unsafe during migration.

**Example:** adding a `tenant_id` column to the `orders` table in a previously single-tenant system. Before the column is backfilled and read paths filter by tenant, opening the API to multiple tenants will leak data.

### 10.1. Expand – Migrate – Contract

| Phase | Action | Security Condition |
|---|---|---|
| **Expand** | Add new columns/tables/contracts in a compatible manner | Do not expose untagged records via new endpoints |
| **Backfill/Migrate** | Assign accurate tenants from an authoritative source; reconcile data | Do not infer tenant from arbitrary input; inspect missing or anomalous records |
| **Enforce** | Enforce tenant checks and data constraints; shift traffic | Queries must include tenant predicates; apply appropriate foreign keys/constraints |
| **Contract** | Retire legacy read/write paths, remove unused columns and APIs | No bypass paths remain; backup and rollback plans are in place |

### 10.2. Illustrative Sequence

```sql
-- Illustrative migration concept only; do not run verbatim.
ALTER TABLE orders ADD COLUMN tenant_id TEXT NULL;

-- Backfill from an authoritative ownership table, not client input.
UPDATE orders AS o
SET tenant_id = m.tenant_id
FROM authoritative_order_tenant_map AS m
WHERE o.id = m.order_id
  AND o.tenant_id IS NULL;

-- Before enabling multi-tenant access:
-- 1. Reconcile all records; do not accept undetermined tenant_id.
-- 2. Update all APIs/workers/caches to enforce tenant context.
-- 3. Apply appropriate constraints and indexes for the DBMS.
-- 4. Open traffic only after cross-tenant negative tests PASS.
```

**Important:** during the phase where `tenant_id` may be `NULL`, never interpret `NULL` as "visible to all tenants." Quarantine unclassified records or deny access until ownership is established.

### 10.3. Dual-Read/Dual-Write Can Introduce Races and Divergence

If the system reads from two sources or writes to both old and new tables:

- Define the **source of truth** in each phase.
- Attach versions/sequences and idempotency mechanisms to mutations.
- Distinguish unsynchronized data from unauthorized data.
- Verify every read/write path preserves tenant, scope, and current permissions.
- Implement reconciliation, divergence alerts, and a time limit on dual-write.
- Never automatically "fall back to old data" when the new source denies access; that can become an authorization bypass.

### 10.4. Data Rollback Differs from Code Rollback

Once a schema holds new data or constraints, not every migration can be safely reversed. A **roll-forward** plan is needed if rolling back the schema would destroy tenant isolation, erase audit trails, or restore records deleted under policy.

Code rollbacks should target a version **already patched with the security invariant**, rather than an arbitrary older build. If older code cannot uphold the invariant, keep the risky path blocked and remediate rather than opening access.

## 11. Identity and Authorization Evolution

When an application moves from simple roles to ABAC, ReBAC, or a dedicated policy service, two critical questions are **who has permission** and **which service is actually enforcing it**.

### 11.1. Shadow Evaluation to Compare Policies

A new policy can run in **evaluation-only** mode during testing, recording:

- `legacy_permit / candidate_deny`;
- `legacy_deny / candidate_permit`;
- Which resources, roles, and tenants produced differences;
- Business justification for each difference, without logging raw tokens or sensitive data.

**Shadow evaluation does not provide protection by itself.** When the legacy policy permits unsafe access, do not keep using the legacy outcome on sensitive resources just to "avoid changing behavior yet." Enforce a mandatory **security floor** first, then compare and transition advanced policies.

### 11.2. Pseudocode: Invariant Guard Before Both Policies

```typescript
// Pseudocode: illustrates the concept, not a standalone runnable library.
async function readOrder(principal, orderId, rollout) {
  const order = await repository.findById(orderId);
  if (!order) return notFound();

  // Baseline invariant: tenant data must never cross tenant boundaries.
  if (!principal.verified || order.tenantId !== principal.tenantId) {
    return notFound();
  }

  const context = {
    subject: principal,
    action: "order.read",
    resource: order
  };
  const legacy = await legacyPolicy.evaluate(context);
  const candidate = await newPolicy.evaluate(context);
  recordPolicyDifferenceSafely(legacy, candidate, {
    action: "order.read",
    policyVersion: rollout.policyVersion
  });

  // Switch to the new policy only for approved cohorts.
  const decision = rollout.useNewPolicy ? candidate : legacy;
  if (decision.effect !== "Permit") return forbidden();

  return ok(filterAuthorizedFields(principal, order));
}
```

This snippet highlights **preserving the minimum invariant across all versions**. In production, clarify whether resource lookup leaks existence, DB/cache tenant isolation, legitimate cross-tenant grants, resource freshness, and PDP performance. When `newPolicy.evaluate` fails, apply an approved failure policy: never default to `Permit` when the active policy cannot be verified.

### 11.3. Commonly Overlooked Gaps

- A gateway authenticating requests does not mean the worker checked authorization.
- Long-lived tokens carrying old roles may keep granting access after IAM changes.
- Decision caches lacking versioning/TTL may retain `Permit` after revocation.
- API v2 is locked down while batch/export v1 endpoints remain reachable.
- A service account granted broad permissions for migration may remain permanently.

When evolving identity/authorization, implement **session/token versioning, revocation plans, cache invalidation, and cross-entrypoint testing**.

## 12. Crypto Agility: Changing Cryptography Without Sacrificing Safety

**Crypto agility** is the ability to replace algorithms, key pairs, certificates, or protocols via a pre-designed migration path. It does not mean letting clients choose arbitrary algorithms or accepting any key for "compatibility."

### 12.1. Components Requiring Versioning

- `key_id / kid` and lifecycle state of signing keys.
- Ciphertext format version and encryption metadata.
- Allowed algorithms, parameters, and key usage scope.
- Issuer, audience, token profile, and token lifetime.
- Certificate trust chains, transition windows, and revocation policies.

### 12.2. Planned Rotation vs. Compromise Response

| Scenario | Safe Transition | What Not to Do |
|---|---|---|
| **Planned rotation** | Prepare new key, publish valid trust, sign with new key, retire old key after an appropriate window | Keep old keys indefinitely |
| **Suspected or confirmed key compromise** | Isolate, generate key inside trust domain, stop accepting compromised key per incident response, reissue tokens appropriately | Continue trusting a compromised key just to avoid re-login |
| **Algorithm change** | Algorithm allowlist, encrypt/decrypt tests, measure client compatibility, sunset old algorithms | Allow tokens to specify untrusted algorithms |
| **Encrypted data format change** | Versioned ciphertext, controlled read/migration, manage old keys for temporary decryption when safe | Decrypt freely with any key or send plaintext to logs |

For JWTs, verifiers must accept only **configured trusted issuers, audiences, algorithms, and public key sets**; never trust a key-provisioning URL embedded in the token payload. When retiring a compromised key, verify JWKS caches and all verifiers receive the update within the required deadline.

### 12.3. Designing to Avoid Single-Generation Key Lock-In

For long-lived encrypted data, record sufficient key version/ID metadata to select the right decryption key; separate permissions to decrypt legacy data from permissions to create new ciphertext. Re-encrypting data requires integrity checks, reconciliation, and secure backups. **Never roll back to issuing tokens with a compromised key** merely because key rotation broke a legacy client.

## 13. Dependencies and Software Supply Chains Evolve Too

Systems change when libraries, container base images, compilers, CI actions, SDKs, or cloud services change. Secure evolvability must protect the **path that delivers changes to production**:

1. Maintain an inventory of dependencies, versions, sources, and owners.
2. Restrict pipeline privileges; use workload identities and short-lived credentials where feasible.
3. Verify artifact integrity/provenance, package sources, image policies, and promotion paths.
4. Automate vulnerability and license/policy checks in the pipeline, paired with reviewing library security behavior changes.
5. Run security regression tests on upgrades: parsers, auth middleware, TLS, crypto, serialization, ORMs, and framework defaults.
6. Maintain an emergency patching process and ability to retire dangerous dependencies without rewriting every component simultaneously.

A new dependency may introduce network egress, telemetry collectors, or filesystem permissions; checking CVEs alone **is not enough** to detect trust boundary shifts. Similarly, a security patch may alter default behavior and require compatibility testing so teams do not disable controls to "fix" regressions quickly.

## 14. Feature Flags and Configuration in Staged Releases

Feature flags help roll out gradually, but can become bypasses if they disable authentication or open permissions.

### 14.1. Distinguishing Feature Flags from the Security Floor

| Flag | Should It Be Allowed? | Reason |
|---|---|---|
| `new_dashboard_enabled` | Yes, per policy | Enables a new UI without deciding access rights |
| `new_search_engine_enabled` | Yes, if both paths enforce policy | Canary and compare security outcomes |
| `skip_authorization_for_v1` | No | Creates an unauthorized access path |
| `allow_any_tenant_during_migration` | No | Breaks the tenant isolation invariant |
| `require_step_up_for_export` | Manage only via risk policy, not arbitrary toggles | Prevent routine config from disabling mandatory guards |
| `pause_expensive_exports` | Yes, if governed | Reduces load without granting additional permissions |

**Feature flags are part of the control plane.** Who can alter flags, rollout cohorts by principal/tenant, and change audits all matter. A user must not be able to send an `X-New-Policy: off` header to tell the server to skip checks.

### 14.2. Canaries Must Measure Security, Not Just Latency

A rollout may have great p99 latency and zero 5xx errors while leaking data. Monitor:

- Unexpected `Permit/Deny` ratios and policy mismatches;
- Requests denied at tenant/resource boundaries;
- JWT, audience, issuer, and token expiry validation errors;
- Policy-violating grants or missing audit events;
- Token/permission revocation propagation latency;
- Sensitive data access, exports, deletes, and anomalous behavior;
- Error/latency, saturation, queue backlog, and impact on legitimate users.

A sound metric suite evaluates **security guardrails** alongside operational SLOs. Never convert 403 responses into 200s to make canary success rates look better.

## 15. Safe Rollback Is Not "Restoring Everything to the Past"

Rolling back code, schemas, data, configuration, permissions, and credentials are distinct operations. A system that **revoked a stolen session at 14:00** must never re-accept that session simply because an older version was deployed at 14:05.

### 15.1. State Classification

| State Type | How Can It Be Rolled Back? | Conditions |
|---|---|---|
| Code/UI | Revert to a previous safe version | Old version still enforces the security floor and reads the schema |
| Functional configuration | Revert to an approved value | Must not open permissions or disable mandatory checks |
| Business data | Depends on business logic, transactions, and reconciliation | Must not resurrect records deleted under policy outside recovery scope |
| Permissions, sessions, revocations | Usually must **preserve the latest authoritative state** | Do not decrement the security epoch or restore revoked rights |
| Compromised keys/certificates | Never revert to trusting retired keys | Must use a safe issuance/migration path |
| Audit and evidence | Preserve evidence across rollouts and restores | Never delete occurred events to make history "match the old build" |

### 15.2. Safe Kill Switches

When a vulnerability is discovered in a new feature, the system should be able to:

- **Stop the feature or block new side-effect-producing permissions**, without widening access.
- Route risky requests to deny/maintenance or a verified safe path.
- Preserve audit logs and revocation states.
- Never automatically re-enable a legacy API path if that path lacks guards.
- Define an owner and emergency activation procedure, pre-tested and post-audited.

An export kill switch can stop new jobs from being created, but still needs to handle in-flight jobs, generated files, and issued download links; hiding the UI is not enough to revoke side effects.

## 16. Observing and Measuring Secure Evolvability

No single metric measures secure evolvability. Combine **change velocity**, **invariant preservation**, **legacy path status**, and **detection/recovery speed**.

| Signal Group | Useful Metrics/Questions |
|---|---|
| **Security regression** | How many invariant tests fail after a change? Are there any fail-open cases? |
| **Policy drift** | Are PEPs/services running the expected policy version? |
| **Compatibility exposure** | How much traffic still uses legacy APIs/tokens/algorithms? |
| **Revocation correctness** | How quickly are revoked permissions/keys rejected across all regions? |
| **Migration integrity** | How many records lack backfill or have tenant mismatches? |
| **Authz shadow diff** | How many permit/deny differences occur between old and new policies, broken down by cause? |
| **Supply chain** | Outdated dependencies, artifacts lacking provenance, overly broad CI roles? |
| **Delivery safety** | Time to ship patches, rollback/roll-forward readiness, change-induced incidents |
| **Audit completeness** | Which sensitive mutations lack durably recorded events? |
| **Attack surface** | Which legacy endpoints/credentials/permissions remain unretired? |

Note: telemetry used for policy comparison must not expose raw tokens, PII, or cross-tenant data to broad dashboards. When investigating discrepancies, use protected IDs/groups, appropriate retention, and role-based access.

### 16.1. Recognizing "Unretirable" Legacy Paths

Compatibility code added without an owner, usage metrics, or a sunset deadline tends to outlive its welcome. Warning signs include:

- API v1 still accepts legacy token profiles with no identifiable customers;
- Data parsers accept formats without source verification;
- Role migrations grant both old and new permissions indefinitely;
- A shared secret is kept solely because an un-updated nightly script relies on it;
- Decryption routines accept legacy algorithms with no deprecation roadmap;
- Feature flags create fallback paths that omit authorization.

Secure evolvability requires the **ability to remove**, not merely the ability to add.

## 17. Practical Scenario: Scaling a SaaS from Single-Tenant to Multi-Tenant

**Context:** a single-tenant application has three components: `orders-api`, `report-worker`, and PostgreSQL. It uses access tokens containing a user ID without `tenant_id`. The cache uses `order:{id}`; the worker runs with permissions to read all orders. For business growth, the team wants to support multiple enterprises while upgrading authorization from simple RBAC to tenant- and action-scoped policies.

**Mandatory invariant:** no user or workload may read, export, modify, or delete another tenant's data without valid delegated authority under a verified policy.

### 17.1. Before and After Architecture

```mermaid
flowchart TD
    U["Authenticated user"] --> G["Gateway / token validation"]
    G --> A["Orders API + PEP"]
    A --> P["Versioned authorization policy"]
    A --> DB[("Orders DB: tenant-aware")]
    A --> C[("Cache: tenant-aware keys")]
    A --> Q["Bounded job queue"]
    Q --> W["Report worker + workload identity"]
    W --> P
    W --> DB
    W --> S[("Private object storage")]
    A --> AUD[("Audit outbox")]
    W --> AUD
```

**New concern:** user context flows Gateway → API → queue → worker; when crossing trust boundaries, the consumer must verify the origin and allowed conditions. **Do not pass raw user tokens into the queue** for the worker to use freely; use durably recorded jobs/commands with trusted principal/scope metadata and reauthorization where needed.

### 17.2. Phased Transition Plan

| Phase | Tasks | Security Gate Before Advancing |
|---|---|---|
| **0. Inventory** | Catalog APIs, queries, caches, batches, files, roles, tenants, and jobs | No unowned data-handling paths remain |
| **1. Enforce floor** | Patch API v1 with ownership checks; standardize token validation | Negative tests for unauthorized subject access PASS |
| **2. Expand schema** | Add tenant mapping, backfill from authoritative source, add indexes/constraints | Zero missing/mismatched tenant records in newly opened scope |
| **3. Update boundaries** | Update cache keys, DB queries, job schemas, object policies, audit | Tenant is verified on every read/write path |
| **4. Shadow policy** | Compare old/new policies behind invariant guards | Discrepancies classified; no security floor bypasses |
| **5. Canary v2** | Enable verified cohorts, monitor security metrics | Zero cross-tenant access, complete audit, legitimate actions succeed |
| **6. Enforce v2** | Enforce new policy; retire weak v1 paths, plan client migration | All supported clients meet the security floor |
| **7. Contract** | Clean up legacy fields/APIs/caches/roles/secrets | No open fallbacks and temporary accounts are revoked |

### 17.3. Bugs to Catch Before Opening Traffic

| Bug | Impact | Verification Check |
|---|---|---|
| Query `WHERE id = :id` without tenant guard | Users guess IDs to read other tenants' orders | Negative API tests and query audits |
| Cache key uses order ID alone | Serves another tenant's cache on ID collision/logic flaw | Cross-tenant cache and invalidation tests |
| `tenant_id` taken from request body | Caller alters self-asserted tenant | Input/header spoofing tests |
| Worker trusts unauthenticated messages | Forged job exports unauthorized data | Publisher identity, schema, scope, and authorization tests |
| Export files placed in public bucket/path | Data leak outside API | Storage policy, signed URL scope/TTL, and actual download tests |
| Legacy role has broader permissions than V2 | Legacy clients keep performing disallowed actions | Policy diffs and v1/v2 tests |
| Schema rollback drops tenant mapping | Reads/writes lose isolation scope | Pre-production restore/rollback tests |
| Audit omits actor/tenant/job | Cannot investigate improper exports | Linked audit event and commit outcome tests |

### 17.4. Risky Rollback Scenario

After canarying, v2 exhibits a performance bug. Earlier, an administrator revoked export permissions from a suspected compromised account. Historically, v1 lacked tenant checks and used an unexpiring permission cache.

**Do not:** immediately revert to the unpatched v1 build to "restore service," as that reintroduces a vulnerability along with the revoked permissions.

**Do:** roll back to a compatible build **with the invariant guard intact**, preserve the latest revocation/epoch state, or temporarily pause the sensitive export endpoint if no safe path exists. Latency recovery may take longer, but **never trade it for unauthorized access**.

## 18. Cross-Version Test Suite

| Case | Scenario | Expected Result |
|---|---|---|
| Valid backward compatibility | Authorized v1 client calls a supported endpoint | Succeeds within permitted scope |
| Wrong-audience token | Validly signed JWT intended for another API | Rejected by all versions |
| Wrong issuer/alg | Token from untrusted source or algorithm | No downgrade or automatic acceptance |
| Cross-tenant access | User A guesses an order in tenant B | Denied across v1, v2, cache, and exports |
| Field injection | Client sends `role=admin` or `tenant_id=B` | No privilege escalation |
| Policy version skew | One PEP uses old policy, another uses new | Invariant still holds; drift detection/version gate triggers |
| PDP outage | Policy service unavailable | Sensitive actions do not default to permit |
| Stale cache | User's role has been revoked | Cache does not grant access past allowed freshness |
| Queue replay | Job message delivered twice | Does not produce duplicate effects; preserves clear attempt audit |
| Privileged worker | Worker attempted to write into another tenant | Blocked by policy and resource scope |
| Dual-read divergence | Old and new DB disagree on tenant | Never falls back to data permitting unauthorized access |
| Incomplete backfill | Order has no owner assigned | Not exposed to any tenant |
| Mixed-version rollout | v1 and v2 nodes run concurrently | No path skips authorization |
| Canary abuse | Caller injects header requesting bypass | Header does not alter policy or cohort |
| Feature flag failure | Config service timeout / missing flag | Fails safely per action risk class |
| Planned key rotation | New and old tokens within valid window | Only planned key set accepted |
| Compromised key | Token signed with retired key | Rejected even if not expired |
| Logout/revoke before rollback | Revoked permission or session | Never resurrected after rollback/restore |
| Incompatible schema rollback | Old code cannot read new data | Halts cleanly per plan without breaking invariants |
| Audit gap | Business commit lacks mandatory event | Prevented or detected and handled per policy |
| Logging change | New SDK logs request bodies/secrets | Telemetry tests detect and block |
| Dependency upgrade | Auth middleware changes defaults | Negative/positive security tests still pass |
| Version sunset | Legacy API retirement date reached | Clients guided to replacement; weak endpoints closed |
| Availability recovery | Replica fails mid-migration | System preserves safe bounds and recovers cleanly |
| Legitimate permissions | User in right tenant with valid rights | Completes operation; not globally denied |

### 18.1. Intentional Fault Testing

Beyond happy-path testing, rehearse:

- Partial instances running old code while others receive new tokens;
- Temporary unavailability of identity service or config store;
- Events/migrations retried or re-run after a crash;
- Backup restoration with sessions/roles older than current revocations;
- Undelivered cache invalidations and slow policy stores;
- Misconfigured feature flags or compromised flag admin permissions;
- Library updates altering URL/header/claim normalization;
- Full queues or slow workers during an active rollout.

Each scenario needs an **expected outcome**, observability checks, an owner, and a recovery path that avoids unsafe shortcuts.

## 19. Organizational Workflow for Secure Evolvability

A practical lifecycle:

1. **Initiate:** describe change goals, assets, scope, and owner.
2. **Design:** update trust boundaries, data flows, threat models, and security invariants.
3. **Define migration protocol:** expand–migrate–enforce–contract, version/compatibility rules, rollback/roll-forward.
4. **Lock in evidence:** tests, policy checks, audits, monitoring, and go/no-go criteria.
5. **Staged deployment:** canary, verify safety and impact on legitimate users.
6. **Reconcile:** compare before/after security posture and data; detect drift.
7. **Retire legacy paths:** revoke temporary roles/secrets, remove obsolete flags and APIs, close exceptions.
8. **Learn from incidents:** update invariants, tests, ADRs, and runbooks if weaknesses emerge.

### 19.1. Illustrative Go/No-Go Criteria

| Criterion | When Go? | When No-Go? |
|---|---|---|
| Invariant tests | Critical negative/positive tests pass | Any tenant bypass or unauthorized permit exists |
| Migration data | Mappings/constraints/reconciliation within safe bounds | Unowned data could be accessed |
| Identity/policy | Issuer/audience/scope and revocations verified | Paths accept wrong tokens or stale permissions |
| Audit | Mandatory actions produce evidence | Sensitive commits can lose audit trails |
| Rollback | Safe target and tested runbook exist | Can only revert to weak code/permissions |
| Compatibility | Supported legacy clients meet security floor | A legacy version bypasses the security floor |
| Observability | Signals detect regressions and logs are protected | Cannot detect authz failures or telemetry leaks secrets |

Quantitative thresholds must derive from specific risk, telemetry, and business requirements. Never set an arbitrary "90% test pass rate" rule to waive failing critical security tests.

## 20. Common Pitfalls to Avoid

| Pitfall | Why It Is Dangerous | Better Approach |
|---|---|---|
| Threat modeling only the final V2 design | Ignores mixed-version transition windows | Model every phase and new trust boundary |
| "Compatibility" by disabling auth for legacy clients | Creates a permanent downgrade path | Mandatory security floor + sunset plan |
| Splitting microservices while copying admin permissions to all | Expands compromise blast radius | Dedicated workload identities and least privilege |
| Testing only new API routes | Legacy endpoints/batches/workers forgotten | Test invariants across every entry point |
| Rolling back everything from old backups | Restores revoked permissions, tokens, and keys | Separate authoritative security state |
| Using feature flags to disable guards | Flag operators can open vulnerabilities | Flags control features only; guards are non-bypassable |
| Accepting legacy keys/algorithms indefinitely | Retains attack surface and forgery risk | Crypto agility, trust versioning, and sunsetting |
| Dual-writing without reconciliation | Data and policy diverge between old/new stores | Clear authority, sequencing, and reconciliation |
| Running canaries that measure only latency | Misses data leaks or auth bypasses | Security metrics, audits, and negative tests |
| Failing to revoke migration permissions | Temporary privileges become permanent | Owners, TTLs, reviews, and automated cleanup |
| Treating "flexibility" as letting clients send any field | Mass assignment and privilege escalation | Schema allowlists and server-side authorization |
| No owner responsible for deleting legacy code | Security debt compounds every release | Contract phase with verifiable milestones |

## 21. Discussion Questions

1. An application has 100% unit test pass rate, but a legacy API still omits the tenant guard. Can you call this secure evolvability? What additional evidence is required?
2. A release runs old and new policies in parallel. When the old policy Permits and the new policy Denies, how do you investigate and decide on the cutover?
3. A system simultaneously revoked a compromised JWT key and deployed code incompatible with the JWKS cache. Which plan do you prioritize so you do not reopen the dangerous authentication path?
4. During data migration, why should a `NULL tenant_id` never be interpreted as "public"?
5. When rolling back after permissions and data states have changed, what can be reversed, what must be preserved, and why?
6. How do you ensure Gateway controls cannot be bypassed by workers, queues, internal APIs, or maintenance scripts?
7. If a dependency patch breaks some legacy clients, when should you maintain a compatibility layer versus completely terminating the weak behavior?
8. Which metrics prove the ability to retire legacy mechanisms, rather than just the ability to ship new features?

## 22. Pre-Deployment Architecture Checklist

- [ ] Assets, security invariants, and owners for the change are identified.
- [ ] Threat model covers **the delta and every migration phase**, not just the end state.
- [ ] Data, identity, policy, token, and audit flows are mapped across trust boundaries.
- [ ] Every active API/worker/cache version upholds the security floor.
- [ ] Clients cannot self-assert principal, tenant, role, or policy version to bypass guards.
- [ ] New features have fail-safe defaults; no automatic fallback to weak protocols/algorithms.
- [ ] Schemas/APIs/events/tokens are versioned with verified compatibility rules.
- [ ] Data migrations define authority, backfill validation, tenant isolation, race handling, and reconciliation.
- [ ] Authn/authz migrations enforce least privilege, policy versioning, shadow diff testing, revocation, and cache invalidation.
- [ ] Key rotation and crypto migrations plan trust distribution, key retirement, and emergency compromise handling.
- [ ] CI/CD, artifacts, and dependencies enforce source controls, permissions, and security regression checks.
- [ ] Feature flags do not bypass invariants; flag edits and config changes are audited.
- [ ] Canaries monitor both SLOs and security guardrails such as deny/permit rates, data leaks, and audit completeness.
- [ ] Rollback/roll-forward plans are rehearsed; revoked permissions, sessions, keys, or policy-deleted data are never resurrected.
- [ ] Positive/negative tests span v1/v2 APIs, queues, workers, DBs, caches, object storage, and failure paths.
- [ ] Mandatory audit events are durably recorded; telemetry omits raw credentials and excessive data.
- [ ] Every compatibility exception has an owner, justification, scope, expiry, and compensating controls.
- [ ] A retirement plan exists for legacy endpoints, roles, tokens, keys, flags, and data; cleanup is verified.
- [ ] Recovery runbooks and clear go/no-go criteria are established before expanding traffic.

## Key Takeaways

**Secure evolvability is the capability to change a system without losing its existing security guarantees**. It is not simply writing extensible code, preserving compatibility forever, or having a rollback button. The core lies in **defining security invariants, protecting trust boundaries, verifying every transition phase, releasing in stages, and being able to retire mechanisms that are no longer secure**. When engineering changes, access controls, and verification evidence evolve together, the system meets new business demands while preserving **least privilege, fail-safe defaults, defense in depth, and incident resilience**.
