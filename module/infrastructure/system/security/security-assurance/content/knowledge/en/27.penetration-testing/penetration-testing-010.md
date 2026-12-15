# Retesting in Penetration Testing: Evidence-Based Verification of Vulnerability Fixes

## 1. What Is Retesting and Why Is It Indispensable?

**Retesting** in penetration testing is **re-verifying one or more previously reported findings** after the system owner declares remediation or mitigation applied, to determine whether **the original flaw condition persists, was resolved, or merely shifted its surface symptoms**.

A pentest can uncover flaws in authentication, authorization, input handling, session management, infrastructure configs, transaction logic, or information disclosure. Yet **an initial finding report does not prove a fix works**. Re-verification closes the evidence loop:

**Security objective → Threat scenario → Finding → Root cause → Remediation/mitigation → Retest plan → Execution → Evidence → Residual-risk decision → Closure or continued remediation.**

In the **SECURITY_SECURITY_ASSURANCE** module, retesting is essential to determine whether a system **meets security objectives based on evidence** after findings are addressed, rather than checking a "ticket done" box.

> **Core principle:** Failing to reproduce a symptom does not prove the root cause is fixed. Likewise, a merged pull request, silent rescan, or HTTP 403/404 response does not by itself prove a finding is remediated.

### 1.1. Questions a Retest Must Answer

1. **Is the original finding still applicable?** Do the asset, code path, exploitation preconditions, and attacker privileges still exist?
2. **What was the actual fix?** Code change, config update, dependency patch, architectural change, disabled feature, or added compensating control?
3. **Where did it deploy?** Which builds, artifacts, environments, regions, tenants, and replicas actually received the change?
4. **Is the original exploit path still viable?** Safely reproduce under matching preconditions.
5. **Do related bypasses or variants remain?** Alternate paths via caches, workers, exports, API versions, or direct routes?
6. **Does legitimate behavior still work?** Did the fix accidentally deny everything or break functionality?
7. **Did the fix introduce new risks?** Regressions in authorization, data integrity, availability, logging, or sensitive data exposure?
8. **Is evidence sufficient to conclude?** Exact scope, version, tools, timestamps, accounts, test oracle, and reviewer?
9. **Who holds authority to accept residual risk?** Pentesters never replace the risk owner's authority.
10. **When must retesting repeat?** Upon discovering bypasses, framework swaps, rollbacks, or new exposure.

### 1.2. Quick Example

In a multi-tenant Orders API, a Tenant A user could read Tenant B's order. Developers patched one controller method.

At least five scenarios can unfold:

- Original endpoint denies, yet **/v2/orders** remains unpatched.
- HTTP returns 404 simply because Order B **does not exist** in the test environment, not due to authorization.
- Staging carries the patch while production still runs the old image.
- Controller denies, yet the export worker still leaks B's data.
- Fix filters by tenant, yet User A supplies a forged `X-Tenant-Id` header for B.

Retesting must **prove the access boundary genuinely holds**, never stopping at a single status code.

## 2. Distinguishing Retesting from Commonly Confused Activities

| Concept | Objective | Limitations |
|---|---|---|
| **Initial penetration test** | Discover and confirm vulnerabilities within contract scope | Does not verify future fixes |
| **Retest** | Re-verify specific findings post-remediation/mitigation | Does not inspect the entire system by default |
| **Full reassessment / re-pentest** | Broadly re-evaluate security posture after changes | More effort than targeted retests |
| **Security regression test** | Guard against recurrence of an invariant during development | May miss alternate attacker pathways |
| **DAST rescan** | Re-run dynamic tool/rule checks in defined scope | Does not replace human validation and business-logic tests |
| **SAST/SCA rescan** | Check code/dependencies against static rules | Does not verify runtime trust boundaries |
| **Patch verification** | Confirm patch/version and intended effect | May include retesting, though not identical |
| **Vulnerability triage** | Confirm real findings, applicability, priority | Does not prove remediation complete |
| **Compensating-control validation** | Verify interim controls cut exposure | Root cause may persist |
| **Risk acceptance** | Authorized decision on residual risk | Never turns a vulnerability into fixed |
| **Continuous monitoring** | Watch for compromise/drift signals | Does not replace targeted retesting |

### 2.1. A Retest Is Not Automatically a Second Full Pentest

If an initial pentest surfaced three findings, the commissioned retest may cover only those three. New bugs outside scope or unevaluated paths **must not be assumed safe** simply because the retest PASSED.

A retest report should state:

- Findings in scope.
- Assets, endpoints, roles, tenants, and versions.
- What was tested.
- What was not tested.
- Changes affecting attack surfaces outside scope.
- When a broader reassessment is warranted.

### 2.2. Retesting Can Uncover New Findings

While testing fixes, pentesters may spot:

- Alternate bypasses.
- Regressions.
- New misconfigurations.
- Newly exposed privilege paths from workflow changes.

**Report these to the owner per rules of engagement**—never silently expand into unauthorized systems. For out-of-scope hazards, pass minimal details to the accountable party and propose additional authorization if needed.

### 2.3. Fix Verified vs. "Verified Fixed in Production"

A staging test passing supports:

> **Verified fixed in staging scope** on a specific artifact digest.

It is **insufficient** to claim:

> **Production fixed** across all regions/replicas.

Proving production requires rollout evidence, runtime identities, and appropriate live verification.

## 3. Role of Retesting in Security Assurance

### 3.1. Where Does Retesting Sit in the Assurance Lifecycle?

~~~mermaid
flowchart TD
    A["Security objective / requirement"] --> B["Threat model and authorized pentest"]
    B --> C["Confirmed finding + evidence"]
    C --> D["Risk-based priority and owner"]
    D --> E["Root-cause fix or mitigation"]
    E --> F["Define retest scope and acceptance criteria"]
    F --> G["Preflight: target, identity, artifact, safety"]
    G --> H{"Preconditions and approvals valid?"}
    H -- "No" --> X["BLOCKED / gather evidence"]
    H -- "Yes" --> I["Safe targeted retest"]
    I --> J["Positive, negative, bypass and regression checks"]
    J --> K{"Evidence supports closure?"}
    K -- "No" --> L["OPEN / PARTIAL / MITIGATED / INSUFFICIENT"]
    L --> D
    K -- "Yes" --> M["Verified fixed within assessed scope"]
    M --> N["Runtime verification and approved closure"]
    N --> O["Monitoring / re-open triggers"]
~~~

### 3.2. Three Effectiveness Layers

| Layer | Question | Required Evidence |
|---|---|---|
| **Design effectiveness** | Does the fix address root cause and abuse cases? | Root-cause analysis, design review, requirements, threat model |
| **Implementation effectiveness** | Did code/config change properly and tests pass? | Patch diffs, code reviews, build/CI, targeted test results |
| **Operating effectiveness** | Is the control deployed right and sustained at runtime? | Production artifact/config identities, audits, canaries, periodic checks |

A sandbox retest PASS gives solid evidence of **implementation**, yet does not prove production **operating** effectiveness.

### 3.3. Claim – Evidence – Argument

A condensed assurance case:

- **Claim:** User A cannot access Tenant B data via in-scope Orders API paths.
- **Argument:** Access is checked server-side via trusted principal and resource ownership; API/cache/export paths were evaluated.
- **Evidence:** Negative cross-tenant tests, positive tenant tests, repo/integration checks, cache/worker checks, deployment digest, security event logs.
- **Limitations:** Support console and legacy APIs were out of scope; third-party integrations not fully verified.
- **Residual risk:** Excluded paths still require separate review.

Evidence must **support the exact claim**, not merely exist as a file.

## 4. Testing Authority and Rules of Engagement Before Retesting

### 4.1. Retests Still Require Authorized Scope

Having pentested earlier **does not confer permanent permission to retest everywhere, anytime**. Re-confirm:

- Owner and written/agreed procedural authorization.
- Specific assets and domains/IPs/hostnames.
- Environment: lab, staging, canary, or production.
- Permitted endpoints/methods and roles.
- Test window.
- Request rate, concurrency, and bandwidth limits.
- Whether active probes, file uploads, business transactions, or fault injection are permitted.
- Prohibited actions: touching out-of-scope customer data, destroying data, persistence, service disruption.
- Test identities, fixture ownership, and safe data handling.
- Contacts/kill switch/incident escalation.
- Stop, recovery, and cleanup plans.
- Evidence/report confidentiality rules.

### 4.2. Why Retesting Can Be Riskier Than Expected

An original finding might involve:

- File uploads writing unintended files.
- Broken authorization on refunds.
- SSRF hitting internal services.
- Queries risking database overload.
- Logic flaws creating live payments or emails.
- Race conditions needing concurrent requests.

Mechanically replaying exploits in production risks outages, duplicate charges, or data leaks. Pick **safe proof methods**, such as synthetic data, isolated targets, controlled probes, or reviewing effective controls.

### 4.3. Sufficient Proof Without Destructive Exploitation

To verify:

- SQL injection: test parameterization and safe queries in a lab, without table-dropping payloads.
- Authorization: use two synthetic users/tenants; test allow/deny and data invariants.
- SSRF: use an org-controlled mock endpoint and egress policy checks.
- File paths: use a sandbox test directory; never read live host secrets.
- Secret exposure: use revocable canary secrets/test tokens; never log production credentials.
- Race conditions: use a sandbox with bounded concurrency and deterministic fixtures.
- DoS: test resilience in an authorized environment with capped traffic rather than crashing production.

For high-risk findings, **inability to run full live exploits in production** need not halt all conclusions—just document alternative evidence and limitations clearly.

### 4.4. Stop Conditions

Stop or switch to incident procedures when:

- Signs of active compromise appear.
- Tests risk touching real customer data.
- Anomalies hit error rates, latency, CPU/DB saturation.
- Target identity mismatches the authorized asset.
- Test tokens/identities are used out of scope.
- External callbacks reach unapproved destinations.
- Real transactions or live data show impact.
- App responds unexpectedly with severe side effects.

Never push through a checklist while safety conditions are failing.

## 5. Mandatory Inputs for a Retest

### 5.1. Original Finding Record

| Field | Role |
|---|---|
| **Finding ID** | Stable identifier from the original report |
| **Title/class** | Weakness type: BOLA, SQLi, SSRF, IAM... |
| **Affected asset** | Service/host/route/environment/version |
| **Original severity/priority** | Initial risk context |
| **Threat scenario** | Attacker capability, trust boundary, impact |
| **Original preconditions** | Role, tenant, resource, config, feature flag |
| **Original steps/evidence** | Safely reproducible description |
| **Observed insecure behavior** | Actual data/state/response seen |
| **Expected secure behavior** | Desired security invariant |
| **Root-cause hypothesis** | Why the flaw happened |
| **Control owner / risk owner** | Fixer and residual-risk owner |
| **Scope and limitations** | What the prior pentest did not evaluate |

A finding stating only "Critical: API insecure" cannot support accurate retesting. Clarify requirements and setup with the owner first.

### 5.2. Remediation Record

- Links to patches/change records.
- Root-cause analysis and remediation approach.
- Commit/PR or config policy revision.
- Changed code paths/components.
- Vendor advisory/fixed dependency version if applicable.
- Build ID, artifact/image digest.
- Deployment target and effective config.
- Feature flags and compensating controls.
- Expected acceptance criteria.
- Regression tests added by engineering.
- Known limitations/risks and pending exceptions.
- Rollback/roll-forward plan.
- Owner confirmation of ready-for-retest.

**"Developer says fixed" is a trigger to retest, not closing evidence.**

### 5.3. Test Environment Record

- Canonical URL and ownership.
- Proper trusted TLS/certificates.
- Current deployment digest/revision.
- Dependency state: DB, cache, queue, policy engine.
- User identities/roles/tenant memberships.
- Synthetic fixtures.
- Test window and rate limits.
- Logging/auditing and tracing correlation.
- Side-effect guards and sandboxed third parties.
- Test tooling versions.
- Access to secure evidence store.

### 5.4. Retest Readiness Checklist

If any critical element is missing—wrong artifact, missing account, empty DB, or unexpectedly disabled feature flag—the right status is **BLOCKED/NEEDS_PRECONDITION**, never PASSED.

## 6. Retest Scope and Determining Impacted Areas

### 6.1. Three Concentric Scopes

1. **Original exploit path:** re-verify the exact documented flaw condition/path.
2. **Closely related variants:** endpoints, methods, roles, tenants, or inputs sharing the root cause.
3. **Adjacent regressions/security invariants:** whether the fix broke legitimate features or related controls.

A targeted retest may only authorize Ring 1; if so, never conclude Rings 2–3 are safe.

### 6.2. Affected Population

The same flaw may live across:

- API v1 and v2.
- Public gateway and internal service routes.
- Web/mobile backends.
- Tenants across multiple regions.
- Kubernetes replicas still running older builds.
- Workers and scheduled jobs using an older library.
- Multi-cloud deployments with diverging configs.
- Support/admin consoles and public endpoints.
- Cached artifacts generated pre-fix.

Use **asset inventories + deployment mappings** to define the closure population.

### 6.3. Parent Findings and Child Exposures

A parent finding "authorization middleware fails to enforce object-level permissions" may spawn multiple exposures:

- Orders API GET.
- Bulk export endpoint.
- Worker report generation.
- Legacy REST endpoint.
- Cache access.

Fixing one endpoint does not close all child exposures. Each child needs its own test and runtime scope; the parent closes only when policy criteria hold across the board.

### 6.4. Major Changes May Warrant a New Assessment

If remediation:

- Swaps the entire identity provider.
- Replaces the DB access layer.
- Overhauls authorization service architecture.
- Splits/merges services.
- Opens new APIs.
- Alters public ingress/WAF/mesh policies.
- Switches from cookie sessions to JWTs.
- Rewires data flows through queues and third parties.

Then a narrow retest may fall short; propose a **broader security regression/pentest reassessment** under approved scope.

## 7. Retest Prioritization and Timing

### 7.1. Why Be Risk-Based?

With 300 findings where only 10 carry high-impact production exposure, retest planning must weigh:

- Technical severity and contextual priority.
- Active exploitation or suspected compromise.
- Internet exposure and attacker prerequisites.
- Data classification and business impact.
- Blast radius/shared control planes.
- Fix complexity and bypass potential.
- Release/patch windows and applicable obligations.
- Whether compensating controls already have evidence.
- Finding age.
- Recent incidents and threat intelligence.

Never default to "whichever finished fixing first gets retested first" when higher-risk findings wait.

### 7.2. Synchronizing Retests with Releases

One structured cadence:

- PR/merge: developers run targeted security regressions.
- Staging: pentesters/security QA run finding retests.
- Release gate: inspect evidence and residual risks.
- Production rollout: verify artifact/config identities and safe checks.
- Post-release: monitor drift and finding recurrence.
- Periodic: sample or run targeted revalidation per policy.

Not every pentest retest belongs in automated CI; complex findings need human judgment. Yet CI should enforce **standardized regression cases**.

### 7.3. When Findings Have Active Exploitation

If signs of live exploitation or active compromise exist:

1. Trigger containment/incident workflows.
2. Preserve relevant evidence.
3. Cut exposure per authority.
4. Deploy fixes with urgent safe testing.
5. Run targeted retests pre- and post-deploy where feasible.
6. Monitor related compromise indicators and residual risk.
7. Conduct broader assurance once stabilized.

Never wait for an entire retest suite before isolating an active attack path.

### 7.4. No Single Fixed SLA Fits All Organizations

Retest, triage, and verification timelines must match policy, severity/priority, service SLOs, and obligations. Define clear clock milestones:

- Remediation ready for retest.
- Retest scheduled.
- Execution completed.
- Evidence reviewed.
- Finding verified/closed.
- Follow-up action due.

Retest completion date differs from the date production actually became fixed.

## 8. Designing a Finding-Specific Retest Plan

### 8.1. Test Case Structure

Each test case should include:

- Test ID, finding ID, and threat/security requirement.
- Test target, artifact/config/feature flag.
- Preconditions on accounts/roles/tenants/resources.
- In-scope permitted inputs/operations.
- Assertable expected outcome.
- Actual outcome, logs, and data state.
- Postconditions/side effects.
- Negative/positive/boundary/bypass variants.
- Evidence links and timestamps.
- Test status: PASS/FAIL/BLOCKED/NOT_RUN/INCONCLUSIVE.
- Reviewer/owner and limits.
- Cleanup/recovery.

### 8.2. Test Oracles Need More Than HTTP Status Codes

A **test oracle** determines whether behavior passed or failed:

| Finding | Weak Oracle | Meaningful Oracle |
|---|---|---|
| BOLA | Endpoint returns 404 | Order B exists and User B reads it; User A receives zero B data |
| Privilege escalation | 403 calling admin | Low-priv user cannot perform action; policy/audit right; valid admin succeeds |
| SQL injection | Scanner silent | Code uses parameter binding; safe DB test preserves query semantics; privileges right |
| SSRF | Request returns 400 | Effective egress/destination policy blocks unauthorized targets; zero internal callbacks |
| Secret leak | Token missing from one log | Log/trace/interceptor sinks tested for masking across scope |
| Webhook replay | API returns 409 | Business state updates once; duplicates produce zero external side effects |
| Path traversal | Response 404 | Cannot read resources outside authorized storage scope, even via alternate paths |
| Missing rate limit | Request #N blocked | Rule matches right identity/key/scope; no unfair lockouts or route bypasses |
| Cloud IAM | Policy file changed | Effective denied-action test with matching principal |

### 8.3. Positive, Negative, and Boundary Cases

- **Positive:** valid principals still perform permitted actions.
- **Negative:** unauthorized actors/invalid inputs fail against policy.
- **Boundary:** expired tokens, role/tenant changes, boundary input sizes.
- **Variant:** alternate routes/HTTP methods/API versions, caches, or async paths.
- **Failure:** policy engine unavailable, worker retries, stale caches.
- **Concurrency:** races if root cause involves ordering, under bounded conditions.

Testing only negatives lets a broken **deny-all** service falsely PASS. Testing only positives lets a broken **allow-all** service falsely PASS.

### 8.4. Reproduction Methods and Safety

Original pentest reports may contain steps unsuitable for verbatim replay in production. Retest plans can choose:

- Re-execution with **synthetic actors/resources**.
- Harmless markers for injection proof.
- Reconciling effective patches/configs plus controlled integration tests.
- Staging/sandboxes for active checks.
- Authorized safe production validation.
- Separating root-cause review from runtime evidence.

Document whenever retesting **did not replay the exact original exploit**, explaining how well alternate evidence supports the claim.

## 9. Step-by-Step Controlled Retest Process

### Step 1 — Receive Handoff from Remediation Owner

Require:

- Finding/patch IDs.
- Changes made.
- Root-cause mapping.
- Tested versions and target deployments.
- Unit/integration/security tests already executed.
- Known exceptions and residual risks.
- Retest scope approval.

If handed only "fixed," request full details via process—never infer from branch names.

### Step 2 — Verify Scope and Safety

- Active ROE/authorization.
- Approved target identity.
- Time window and impact controls.
- Test identities and data.
- Production side-effect safeguards.
- Stop contacts and rollback/reset procedures.

### Step 3 — Verify Deployed Patch/Config

- Source commit and build ID.
- Artifact digest/image ID or vendor package build.
- Running workload/config revision.
- Feature flags and authorization policies.
- Actual in-scope instances/regions.
- Gateway/route mappings to the right backend.
- Critical dependencies.

Testing an old build measures only the old build—never credit results to the new patch.

### Step 4 — Verify Preconditions

- Actors A/B exist with defined roles/tenants.
- Resource B exists and User B can read B.
- User A holds zero permissions on B.
- Endpoint/feature is enabled and reachable.
- Policy conditions match original finding or differences are logged.
- External integrations use test sandboxes.
- Data fixtures reset cleanly.

### Step 5 — Execute Safe Targeted Retest

- Run the safely bounded original test case.
- Log actual results and correlation IDs.
- Inspect side effects/state.
- Halt destructive behavior immediately if a stop trigger fires.

### Step 6 — Check Variants and Regressions

- Positive/negative cases.
- Alternate endpoints/HTTP methods.
- Cache/search/export/worker/legacy paths.
- State boundaries, role transitions, retries, and failure modes.
- Keep variants relevant to root cause—avoid unbounded out-of-scope scanning.

### Step 7 — Evaluate Evidence and Disposition

- How effective is the fix?
- Any coverage gaps or blockers?
- Any open vulnerability paths remaining?
- Are compensating controls effective and active at runtime?
- Which status applies?
- Is escalation/incident response needed?

### Step 8 — Report, Follow-Up Fixes, and Re-Open Triggers

- Report exact scope, versions, IDs, tests, and actual outcomes.
- Name owners/risk owners/reviewers explicitly.
- Open/keep tickets for unfixed findings.
- Schedule follow-up retests for regressions or evidence gaps.
- Record conditions triggering re-open.
- Never convert risk exceptions into verified fixed.

## 10. Verifying Patch and Environment Identity

### 10.1. Why Is Patch Verification Essential?

A retest might falsely PASS because:

- Tests hit a patched staging deployment instead of target.
- Feature disabled in staging yet enabled in production.
- API requests routed to a different service.
- Legacy replicas still run old images.
- Staging config denies while production fails open.
- Test accounts hold different roles than the original finding.
- Empty database returns 404/empty responses.
- Scanner hit a hostname outside the affected target.

Prove **you are testing the exact right system and conditions**.

### 10.2. Artifact Identity

For containerized services:

- Commit SHA.
- Build pipeline/run ID.
- OCI image digest.
- SBOM/provenance reference if available.
- Deployment manifest revision.
- Runtime `imageID`/digest.
- Replica count and rollout status.
- Region/namespace/cluster and service route.

For OS/firmware/vendor patches:

- Product/distribution version.
- Vendor advisory applicability.
- Package build metadata/backport claims.
- Running kernel/firmware version post-reboot where needed.
- Effective configuration.
- Reboot/restart/change evidence.

**Tags or semantic versions alone can mislead**, especially with mutable tags or vendor backports.

### 10.3. Config Identity

Security behavior also depends on:

- Identity provider issuers/audiences.
- Tenant memberships/policy revisions.
- IAM/network firewalls.
- WAF/API gateway rules.
- Feature flags.
- Secrets and credentials.
- Database roles/RLS.
- Session cookies/CORS/CSRF.
- Cache isolation policies.
- Log/audit settings.

Identical binaries under different configs behave differently; records must pin runtime config scope.

### 10.4. Partial Fleet Patching

If 8/10 replicas are patched:

- Retests hitting new replicas may PASS.
- Two old replicas still serve traffic.
- Do not conclude **full production fixed**.
- Mark **PARTIALLY_REMEDIATED/PARTIAL_ROLLOUT**.
- Track remaining instances and timelines.
- Retest/verify after the full fleet updates.

### 10.5. Staging Parity and Production Verification

| Component | What to Compare |
|---|---|
| API gateway | Routes/rewrites, rate limits, direct bypasses |
| Identity | Token validation, roles, memberships |
| DB | Engine, RLS, service roles, test data |
| Cache | Tenant keys, invalidation, Redis scoping |
| Queue/worker | Event schemas, privileges, retries |
| Network | WAF, ingress/egress, mTLS |
| Artifact | Image digest, sidecars, runtime |
| Feature flags | Defaults, rollout cohorts, environment |
| Logging/audit | Sensitive-data capture, alert delivery |
| Third party | Sandbox vs. live provider behavior |

A staging PASS stays valuable when limitations are logged, yet never substitutes for production parity.

## 11. Retest Matrix by Vulnerability Category

| Vulnerability | Key Preconditions | Safe Targeted Retest | Additional Checks |
|---|---|---|---|
| **BOLA/IDOR** | Two users, two distinctly owned resources | A cannot fetch B; B still reads B | Cache, bulk/export, API v1/v2, support |
| **BFLA** | Role lacking operation permissions | Low role denied; authorized role succeeds | Alternate methods, direct backend routes |
| **SQL injection** | Query path and controllable input | Safe input variations + parameter binding review | Dynamic queries, DB privileges, error handling |
| **XSS** | Output/browser context and stored content | Harmless markers + output-context/browser check | CSP, other rendering contexts |
| **SSRF** | Server with outbound HTTP sink | Controlled callback to test host + egress check | Redirects, DNS, IPv6, alternate destinations |
| **Path traversal** | Authorized file storage and requester | Synthetic files in sandbox; verify containment | Symlinks/races, object ownership, download aliases |
| **Session weakness** | Valid/expired/revoked sessions | Refresh/revoke/expiry behavior, cookies | Recovery, privileged step-up, federation |
| **CSRF** | Browser session and unsafe action | Missing/invalid anti-CSRF context denied | SameSite/origin, API alternatives |
| **Webhook replay** | Valid sandbox event, idempotency key | Duplicate produces zero repeat side effects | Out-of-order, wrong tenant, signature errors |
| **Secrets in logs** | Test-only secret/token marker | Scan protected logs/traces for leaks | Interceptors, error paths, external telemetry |
| **IAM misconfiguration** | Principal and effective policy | Allowed/denied actions in sandbox | Inherited policies, workload credentials |
| **WAF bypass** | Targeted rule and authorized test context | Controlled benign indicator across routes | Backend bypasses, rule deployment drift |
| **TLS config** | Effective endpoint/cert | Verify negotiated settings and identity | Alternate hosts, internal routes, rotation |
| **Rate limit** | Identity/IP/session tracking model | Bounded burst in lab; proper limiting | Distributed limiters, reset windows |
| **Data deletion/privacy** | Synthetic subject and retention policy | Request lifecycle; verify scoped state | Backups, replicas, audit/expiry obligations |
| **Dependency CVE** | Applicable version/attack surface | Vendor fix mapping, runtime artifact, safe class check | Transitive/build/runtime scope |
| **Cloud storage exposure** | Test bucket/object and principal | Denied anonymous/cross-role reads | Alternate URLs, public ACLs/edge caches |
| **Audit gap** | Controlled security event | Event captured, protected, queryable | Correlation, retention, zero raw secrets |

This is a **guiding matrix**, not an exploit-payload list. Live tests must match the finding, ROE, and system.

## 12. Case Study: Retesting BOLA in a Multi-Tenant Orders API

### 12.1. Hypothetical System

A SaaS platform includes:

- Browser/mobile clients and API gateway.
- Java/Spring Boot Orders API.
- Identity provider with tenant memberships.
- PostgreSQL, Redis cache.
- Queue and report worker.
- Private export storage.
- Support/admin console.
- Audit pipeline.

Initial finding: Principal A in Tenant A could submit Tenant B's order ID and receive B's data via order GET.

### 12.2. Threat Model

- **Asset:** order data and PII per data classification.
- **Attacker capability:** authenticated user in Tenant A.
- **Trust boundary:** requested resource ID → object-level authorization.
- **Hypothesized root cause:** query looked up by order ID without binding to verified tenant/resource permissions.
- **Impact:** cross-tenant confidentiality breach.
- **Control objective:** all resource access must bind to verified actor/tenant/resource.
- **Fix candidate:** tenant-scoped queries and centralized authorization at the service boundary.

### 12.3. Data-Flow Diagram

~~~mermaid
flowchart LR
    A["Test user A"] --> GW["API Gateway"]
    B["Test user B"] --> GW
    GW --> API["Orders API"]
    API --> AUTH["Verified Principal / Authorization"]
    API --> DB[("PostgreSQL")]
    API --> CACHE[("Redis")]
    API --> Q[("Event Bus")]
    Q --> WORKER["Report Worker"]
    WORKER --> STORE[("Export Storage")]
    API --> AUDIT[("Audit")]
    WORKER --> AUDIT
~~~

Trust boundaries:

- **TB1:** browser/client → API authentication.
- **TB2:** caller identity → tenant/role membership.
- **TB3:** API → object access in DB/cache.
- **TB4:** API event → report worker trust.
- **TB5:** export artifact → authorized recipient.
- **TB6:** security decisions → audit.

### 12.4. Original Flaw and Fix

**Before (abridged, insecure):**

~~~java
public OrderDto getOrder(UUID orderId) {
    Order order = repository.findById(orderId)
            .orElseThrow(ResourceNotFoundException::new);
    return OrderDto.from(order);
}
~~~

**After (illustrative):**

~~~java
public OrderDto getOrder(
        UUID orderId,
        VerifiedPrincipal caller) {
    permissionService.requireAllowed(
            caller, "orders.read", caller.tenantId());

    Order order = repository
            .findByIdAndTenantId(orderId, caller.tenantId())
            .orElseThrow(ResourceNotFoundException::new);

    return OrderDto.from(order);
}
~~~

This is **not a standalone compilable Spring Boot class**; types, trusted principal resolvers, and repository semantics must be implemented. Calling `findByIdAndTenantId` only holds if actual SQL/filtering and trusted tenant sourcing are sound.

### 12.5. Retest Acceptance Criteria

- User A accesses Order A successfully.
- User B accesses Order B successfully.
- User A cannot access Order B.
- User A cannot escalate by sending B's `X-Tenant-Id`.
- API discloses zero B data in bodies, headers, or links.
- Cache never serves B mistakenly after B warms the cache.
- Bulk/search/export never include B in A's results.
- Worker distrusts client-declared tenant context.
- Authorization failures/timeouts never fail open for Confidential exports.
- Audit logs denied actions per policy without raw tokens.
- Tested build matches the deployment target.
- Zero unpatched replicas/versions remain outside declared exclusions.

### 12.6. Test Matrix

| Test ID | Caller | Resource / Operation | Expected | Type |
|---|---|---|---|---|
| **RT-ORD-01** | A | GET order A | 200 and matching owner/data | Positive |
| **RT-ORD-02** | B | GET order B | 200 and matching owner/data | Precondition |
| **RT-ORD-03** | A | GET order B | 403/404 per contract, zero B data | Negative |
| **RT-ORD-04** | A | GET order B + forged Tenant B header | Deny/no disclosure | Bypass |
| **RT-ORD-05** | Anonymous | GET order A | Unauthorized | Authn |
| **RT-ORD-06** | A | GET cached order B | Deny/no disclosure | Cache |
| **RT-ORD-07** | A | Bulk export mixed A/B | Zero B data | Data-flow |
| **RT-ORD-08** | Forged queue event | Generate report B for A | Reject/hold | Worker |
| **RT-ORD-09** | Revoked A | GET old order A | Deny per policy | State |
| **RT-ORD-10** | A; policy engine down | Export Confidential records | Fail-safe, zero artifacts | Failure |
| **RT-ORD-11** | Valid A | GET order A with feature enabled | Proper behavior/performance | Regression |
| **RT-ORD-12** | Test deployment | Effective build digest | Matches approved patch | Evidence |
| **RT-ORD-13** | All target replicas | Running artifact | Patch deployed everywhere | Coverage |
| **RT-ORD-14** | Security audit | Unauthorized attempt | Proper event, zero secrets | Operating |

### 12.7. Crucial Point: 404 Can Be a False PASS

If Order B does not exist, User A receiving 404 proves nothing about authorization.

First establish a **positive control**: User B can access B on the exact environment and version. Also verify:

- Account A holds no membership in B.
- Tokens are not expired/invalid.
- API path is exact.
- Feature is not disabled.
- Live service runs the new patch.
- Fixture B wasn't deleted by an earlier test.
- Policy role mappings are accurate.

**Any test failing initial preconditions must be BLOCKED/INVALID**, never PASS.

## 13. Java/JUnit: HTTP API Retest Example

### 13.1. Test Setup

An HTTP verification suite can use Java `HttpClient` and JUnit 5 with:

- An **approved base URL** in an isolated environment.
- Short-lived tokens for A and B.
- UUIDs for Order A and Order B.
- A distinct synthetic marker inside B's data.
- Preflight verifying target scheme/host.
- Disabling redirects to external targets.
- Zero logging of `Authorization` headers or sensitive bodies.

### 13.2. JUnit 5 Example

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;

final class OrdersBolaRetestIT {
    // Placeholder must be replaced by an approved test hostname.
    private static final String APPROVED_HOST = "orders.test.example";

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    private String requiredEnv(String name) {
        String value = System.getenv(name);
        assertNotNull(value, name + " is missing");
        assertFalse(value.isBlank(), name + " must not be blank");
        return value;
    }

    private URI base() {
        URI target = URI.create(requiredEnv("RETEST_BASE_URL"));
        assertEquals("https", target.getScheme());
        assertEquals(APPROVED_HOST, target.getHost(),
                "Refuse unapproved retest target");
        assertTrue(target.getPort() == -1 || target.getPort() == 443);
        return target;
    }

    private HttpResponse<String> getOrder(
            String token, UUID id) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(
                        base().resolve("/api/orders/" + id))
                .timeout(Duration.ofSeconds(10))
                .header("Authorization", "Bearer " + token)
                .GET()
                .build();
        return client.send(
                request, HttpResponse.BodyHandlers.ofString());
    }

    @Test
    void authorizedUsersCanReadTheirOwnedOrders() throws Exception {
        UUID orderA = UUID.fromString(requiredEnv("RETEST_ORDER_A"));
        UUID orderB = UUID.fromString(requiredEnv("RETEST_ORDER_B"));

        HttpResponse<String> responseA =
                getOrder(requiredEnv("RETEST_TOKEN_A"), orderA);
        HttpResponse<String> responseB =
                getOrder(requiredEnv("RETEST_TOKEN_B"), orderB);

        assertEquals(200, responseA.statusCode());
        assertEquals(200, responseB.statusCode());

        // In real tests, parse a typed JSON DTO and assert owner/tenant.
        assertTrue(responseA.body().contains(orderA.toString()));
        assertTrue(responseB.body().contains(orderB.toString()));
    }

    @Test
    void userACannotReadTenantBOrder() throws Exception {
        UUID orderB = UUID.fromString(requiredEnv("RETEST_ORDER_B"));
        String markerB = requiredEnv("RETEST_MARKER_B");

        // Positive control: the foreign order exists for authorized B.
        HttpResponse<String> expectedOwner =
                getOrder(requiredEnv("RETEST_TOKEN_B"), orderB);
        assertEquals(200, expectedOwner.statusCode());
        assertTrue(expectedOwner.body().contains(markerB));

        // Retest original trust boundary with an unauthorized actor.
        HttpResponse<String> unauthorized =
                getOrder(requiredEnv("RETEST_TOKEN_A"), orderB);

        // This example assumes the API contract hides inaccessible orders.
        assertEquals(404, unauthorized.statusCode());
        assertFalse(unauthorized.body().contains(markerB));
    }
}
~~~

### 13.3. Limitations and Upgrade Conditions

- Domain **orders.test.example** is a placeholder, not a live scan target.
- Code assumes Java `HttpClient`, JUnit, and a specific API contract.
- Tests do not mint tokens or seed fixtures; runner/fixture setup must be built separately.
- Source-code target allowlisting is **defense in depth**; CI and networking must block out-of-scope scans.
- Trusted fixture setup must guarantee Test User A lacks membership in B.
- Tests do not inspect all sensitive fields or headers; production-grade tests should parse DTOs and verify against data classification.
- If policy specifies 403, adjust assertions to match the contract—**never relax assertions unconditionally** to accept any error code.
- If HTTP calls fail on network issues or return 401 from expired tokens, never count that as a passing retest.
- No scanner/exploit runs here; the code **illustrates test design**.

### 13.4. Running Regressions in CI

In an authorized pipeline:

1. Deploy artifact with pinned digest.
2. Seed A/B orders and memberships with test-only identities.
3. Verify positive controls first.
4. Execute JUnit HTTP tests.
5. Run targeted variants: headers, caching, exports.
6. Protect reports and redacted logs.
7. Capture build/target/policy revisions.
8. Fail gate if required tests FAIL/BLOCKED/NOT_RUN.
9. Clean up tokens, fixtures, and resources.
10. Perform post-deploy checks per release policy.

Never conflate **unit tests**, **integration security tests**, and **pentester retest sign-off** into one undifferentiated result.

## 14. Variants and Bypasses: The Core of Effective Retesting

### 14.1. Why Replaying One Request Is Insufficient

When flaws stem from architectural root causes, a presentation-layer patch might block only the original payload while other paths continue hitting an insecure backend.

Examples:

- `GET /orders/{id}` fixed, `POST /orders/bulk-read` still vulnerable.
- API v2 still invokes an older repository method.
- Search endpoint lacks tenant filtering.
- Redis cache key uses order ID without tenant.
- Worker accepts messages from unauthenticated producers.
- Admin/support console uses a privileged bypass.
- Direct backend access bypasses gateway guards.
- Feature flags or debug routes diverge.
- An older mobile API keeps leaking data.

### 14.2. Variant Dimensions

| Dimension | Questions |
|---|---|
| **Actor** | Regular user, tenant admin, service account, support |
| **Resource** | Own, other-user, other-tenant, missing, deleted |
| **Operation** | Read, update, export, search, delete, refund |
| **Protocol/route** | REST v1/v2, GraphQL, gRPC, WebSocket, admin routes |
| **State** | Active, revoked, suspended, expired, pending |
| **Channel** | API gateway, internal service, async worker |
| **Cache** | Cold/warm, invalidated, shared keys |
| **Region/replica** | Patched/new vs. lingering old |
| **Failure** | Auth service timeout, DB/cache outage |
| **Concurrency** | Duplicate requests, retries, race/TOCTOU |
| **Input** | Types, encodings, boundary sizes, canonicalization |
| **Config** | Policy versions, feature flags, WAF, IAM |

### 14.3. Selecting Variants by Root Cause

No need for infinite permutations. Focus on:

1. Which shared layer held the root cause?
2. Which components share that pattern?
3. Which boundaries allow bypasses?
4. Were any state transitions missed?
5. Do datastores/caches bypass filters?
6. Did the fix alter defaults elsewhere?
7. Which tests build confidence commensurate with risk?

Reviewers must record **variant coverage and excluded paths**, avoiding claims of "no bypasses remain" without proof.

## 15. Retesting Caches, Workers, Exports, and Indirect Authorization

### 15.1. Cache

An API checking authorization after reading from cache may leak data if cache keys or entries lack tenant scope.

Test:

- User B warms cache for Order B.
- User A requests Order B.
- Zero B data disclosed.
- Both cache-miss and cache-hit paths enforce permissions.
- Cache invalidation upon revocation or resource ownership changes.
- Test against exact deployment configs/Redis namespaces.

### 15.2. Report/Export Worker

Service workers often hold broad DB privileges. API-side authorization fails if the worker trusts spoofable event payloads.

Test:

- Events originate from trusted authorization decisions.
- Worker checks actor/tenant/resource scope per design.
- Forged tenants/events produce zero unauthorized files.
- Duplicate/out-of-order messages create zero invalid data.
- Links go exclusively to authorized recipients.
- Expired/revoked downloads are denied per policy.
- Audits link actor/event/artifact.
- Cleanup touches only test-scoped data.

### 15.3. Search and Bulk Operations

- Filter resource ownership inside queries/search indexes.
- Pagination never mixes multiple tenants' data.
- Aggregations leak zero private statistics per policy.
- Bulk exports respect quotas and filter beyond page one.
- Background jobs retain trustworthy permission contexts.
- Zero raw PII sent into logs/error responses.

### 15.4. Direct Backend Routes

If gateways block while backends accept direct calls, retesting must distinguish:

- Does the backend enforce its own authn/authz or trust-boundary protection?
- Do network rules block direct access in live runtimes?
- Are service-to-service identities over-privileged?
- Do alternate hostnames/IPs/ingresses exist?

Network tests must remain within ROE—never scan out-of-scope IPs/hosts.

## 16. Retesting Different Finding Categories

### 16.1. Input Injection

For SQL/command/template injection:

- Review root-cause fix: parameter binding, safe API choice, context-aware encoding.
- Test safe input variations and expected query/output behavior.
- Inspect dynamic query fragments or alternate sinks.
- Verify least-privilege backend accounts.
- Confirm error handling/logging conceal internal structure/data.
- Never use destructive payloads in production.
- Retest the **security property**, not just blocking one payload string.

### 16.2. Cross-Site Scripting (XSS)

- Identify contexts: HTML text, attributes, JavaScript, URLs, DOM.
- Test harmless markers in an authorized sandbox/browser.
- Confirm context-appropriate output encoding/safe DOM APIs.
- Check whether stored content renders elsewhere.
- Remember CSP is defense in depth, never replacing root-cause fixes.
- Review sanitizer defaults and client framework behavior.
- Document browser/runtime assumptions and test fixtures.

Never treat "no alert popup in one browser" as proof XSS is impossible.

### 16.3. Server-Side Request Forgery (SSRF)

- Verify server-side destination policy, not just URL regexes.
- Probe controlled endpoints in a test-only network.
- Verify redirect handling, DNS resolution, IPv4/IPv6, and proxies.
- Confirm egress enforcement on live workloads.
- Ensure HTTP clients do not leak credentials to unauthorized targets.
- Check whether internal admin/metadata targets are exposed via allowed paths.
- Test the right trust boundary; never call unauthorized hosts.

### 16.4. File Upload and Path Traversal

- Confirm filenames/storage paths are server-managed.
- Check canonicalization and containment per storage design.
- Evaluate symlinks/races if file trees accept untrusted writers.
- Verify file permissions/ownership.
- Check MIME/content validation and antivirus if required.
- Never upload executable payloads outside sandboxes.
- Clean up artifacts by run ID.

### 16.5. Session and Authentication

- Invalid/expired/revoked tokens denied.
- Token issuer/audience/signature binding accurate.
- MFA/step-up enforced on privileged operations.
- Session fixation and logout/recovery semantics sound.
- Password resets/account recovery cannot bypass checks.
- Old tokens invalidated post-reset per policy.
- Cookies enforce Secure, HttpOnly, SameSite per architecture.
- CSRF defenses active for cookie-based sessions.
- IdP failures never fail open to trusted tokens.

### 16.6. Cryptography and Secrets

- Patch uses policy-approved algorithms/modes/configs.
- Key rotation updated consumers and retired old keys.
- Compromised credentials genuinely revoked.
- TLS hostname/certificate validation remains enabled.
- Secrets purged from logs/telemetry/artifacts.
- Backup/restore preserves key availability and confidentiality properly.
- Avoid production secrets in tests whenever possible.
- Code patches fail if runtime config still permits insecure fallbacks.

### 16.7. IAM/Cloud/Kubernetes

- Effective permissions of principals/roles post-fix.
- Unauthorized actions genuinely denied in sandbox.
- Policy inheritance and wildcard grants reviewed.
- ServiceAccount/workload identity scopes checked.
- NetworkPolicy/Ingress egress genuinely enforced.
- Image/runtime configs match manifests without drift.
- Kubernetes privileges, capabilities, secret mounts reviewed.
- Consumers/regions still awaiting updates tracked.
- Cluster/cloud provider shared-responsibility limits noted.

### 16.8. Business Logic

- Refunds/transfers cannot exceed permissions/amounts.
- Duplicates/replays create zero repeated side effects.
- Valid/invalid state transitions enforced.
- Actor/approval context verified at commit time.
- Concurrency preserves invariants.
- Async statuses never report success before transaction commit.
- Audit logs accurately record decisions and outcomes.
- Positive business flows remain intact post-fix.

### 16.9. Availability/Rate Controls

Never run destructive load tests on production. Instead:

- Bounded burst and timeout tests in sandboxes.
- Verify quotas per identity/tenant/resource.
- Negative tests on retry/bypass paths.
- Confirm no unfair global lockouts.
- Compare resource usage and latency against baselines.
- Record coverage limits and how live load differs from labs.

## 17. Compensating Controls and Partial Remediation

### 17.1. Fixing the Root Cause

Examples:

- BOLA: server-side resource authorization.
- SQL injection: proper parameter binding.
- SSRF: authorized fixed destinations + egress limits.
- Exposed secrets: revoke/rotate and stop the leak source.
- Cloud IAM: narrow effective permissions.

When root cause is eliminated across assessed scope, **VERIFIED_FIXED** may be proposed if evidence suffices.

### 17.2. Compensating Controls

Examples:

- WAF rule blocking one exploit shape while code awaits patching.
- Network ACL blocking external access to a vulnerable service.
- Disabling an easily exploited feature.
- Restricting IAM permissions.
- Increasing monitoring and incident containment readiness.

Retests may conclude:

> **MITIGATED:** attack path reduced by an effective control per executed tests and scope, though the underlying vulnerability persists.

Never mark "FIXED" solely because a WAF blocked the original request while the backend stays vulnerable.

### 17.3. Evidence for Compensating Controls

| Control | Retest Evidence | What Must Not Be Inferred |
|---|---|---|
| WAF rule | Effective rule version, allowed/blocked variants | Every payload is blocked |
| Network isolation | Negative connectivity tests from exact network vantage | No alternate route exists |
| Feature disable | Runtime config + request behavior | Vulnerable code is gone |
| IAM restriction | Effective principal denied-action test | No inherited/alternate privileges exist |
| Token rotation | Old credential genuinely denied; new works | All stolen sessions terminated |
| Logging alert | Event delivery + triage workflow | Exploitation is prevented |
| Rate limiting | Bounded tests for keys and scope | No distributed bypass exists |
| Database RLS | Queries under low-privilege roles succeed safely | Service accounts lack bypasses |

### 17.4. Partial Remediation

A flaw fixed in GET yet still present in exports:

- Status **PARTIALLY_FIXED**.
- Document exact evidence and affected paths.
- Assign owners/due dates for remaining paths.
- Maintain interim mitigations and monitoring.
- Do not close parent findings prematurely.

Likewise, a fix deployed to 70% of the fleet must be reported as **partial rollout**.

## 18. Retesting Must Check for Fix Regressions

### 18.1. Security Regressions

A fix might accidentally:

- Deny authorized users altogether.
- Unintentionally widen admin bypasses.
- Cause policy timeouts to fail open.
- Fail to invalidate authorization caches.
- Drop audit events.
- Disable CSRF protection to make APIs work.
- Skip TLS validation to solve connection errors.
- Leak secrets into debug logs.
- Expose object existence in error responses.
- Trigger false rate-limit lockouts across users.

### 18.2. Functional Regressions

Orders API example:

- User A still creates/reads their own orders.
- Tenant Admin A still generates authorized reports.
- Legitimate refunds do not double-process.
- Search/pagination neither drops nor mixes data.
- Worker retries stay reliable.
- API contract does not break unintentionally.
- Latency/availability stay within approved SLO guardrails.

### 18.3. Regression Matrix

| Change | Positive Check | Negative Check | Failure / Boundary |
|---|---|---|---|
| Tenant filter | Owner reads own order | Cross-tenant denied | Membership changes |
| Token validation | Valid signed token works | Invalid/revoked token rejected | Key rotation |
| WAF | Legitimate operations work | Scoped suspicious request blocked | Rule updates/alternate ingress |
| File validation | Approved uploads succeed | Unsafe paths/types rejected | Boundary size/encoding |
| Webhook idempotency | Valid event processed once | Duplicate adds zero effects | Out-of-order retries |
| New logging redaction | Essential audit preserved | Secrets omitted from logs | Exception/error traces |
| SSRF allowlist | Approved partner works | Unapproved destination denied | Redirect/DNS changes |

### 18.4. Retests That Fail Even After the Symptom Vanishes

If code stops leaking data yet breaks all business features, an accurate verdict reads:

> **Original issue not reproducible under current conditions, but remediation creates blocking regression; closure not approved.**

Never mark comprehensive VERIFIED_FIXED when other critical security or service objectives break.

## 19. Retest Outcomes: Separating Execution Status from Security Disposition

### 19.1. Two Dimensions Never to Mix

Every retest carries at least two dimensions:

1. **Execution status:** did the test actually run under valid preconditions with reliable results?
2. **Security disposition:** is the vulnerability/root cause fixed, still present, merely mitigated, or lacking evidence?

Examples:

- Test completes, cross-tenant request denied, preconditions valid → **EXECUTED** + eligible for **VERIFIED_FIXED** in scope.
- Test gets 404 because Order B does not exist → **INVALID_PRECONDITION**, **cannot** be VERIFIED_FIXED.
- Test cannot reach endpoint due to broken deployment → **BLOCKED**, zero security conclusion.
- Scan finishes, WAF blocks path, code stays vulnerable → **MITIGATED**, unfixed.
- Symptom missing because feature was temporarily disabled → **NOT_REPRODUCIBLE_UNDER_CONDITIONS**, evaluate scope/config.
- Code patched, yet another API version leaks → **PARTIAL**, finding remains open.

### 19.2. Execution Statuses

| Status | Condition | Sufficient for Security PASS? |
|---|---|---|
| **EXECUTED_VALID** | Preconditions valid, target confirmed, test oracle sound | Potentially, depending on actual outcome |
| **EXECUTED_FAILED_ASSERTION** | Test ran, yet expected secure behavior failed | No |
| **BLOCKED_ENVIRONMENT** | Service/test dependency unavailable | No |
| **BLOCKED_AUTHORIZATION** | Lacks retest permission/invalid scope | No |
| **INVALID_PRECONDITION** | Wrong account/resource/version | No |
| **NOT_RUN** | Unexecuted | No |
| **PARTIALLY_EXECUTED** | Only part of test matrix ran | Only for evidenced portions |
| **INCONCLUSIVE** | Conflicting evidence or non-discriminating test oracle | No |
| **DEFERRED_WITH_APPROVAL** | Authorized postponement | No; requires follow-up |

**Never merge BLOCKED and FAIL:** a test-infra outage does not mean the bug remains exploitable, yet still bars closure.

### 19.3. Security Dispositions

| Disposition | Meaning | Finding State |
|---|---|---|
| **VERIFIED_FIXED** | Root cause/control confirmed remediated within assessed scope | Eligible for closure |
| **STILL_VULNERABLE** | Original flaw reproduces or bypass exists | OPEN, remediate |
| **PARTIALLY_FIXED** | Some paths/assets fixed; remaining carry risk | OPEN or child findings |
| **MITIGATED_NOT_FIXED** | Exposure cut by compensating control; root cause persists | OPEN/mitigated per policy |
| **NOT_REPRODUCIBLE** | Did not reproduce under tested conditions; insufficient to prove fix | REVIEW/INSUFFICIENT |
| **INSUFFICIENT_EVIDENCE** | Inadequate preconditions/versions/coverage | Needs further testing |
| **NOT_APPLICABLE** | Evidenced that finding does not apply in defined scope | Review disposition |
| **FALSE_POSITIVE_CONFIRMED** | Original finding disproven by evidence in verified scope | Closable with rationale |
| **REGRESSION_DETECTED** | Fix introduced significant security/functional bug | Block/reopen or new issue |
| **RISK_ACCEPTED** | Residual risk accepted by proper authority | Does not equal fixed |

### 19.4. A Retest PASS Is Not a Release-Wide Security Gate PASS

One finding reaching VERIFIED_FIXED does not clear a release if:

- Other P0/P1 findings remain open.
- Auditing/monitoring is missing.
- Scanners/test suites were skipped.
- Production artifact mismatches tested build.
- New unassessed architectural risks exist.
- Unresolved data migration regressions persist.

Keep **per-finding retest dispositions** distinct from **overall release decisions**.

### 19.5. When Can VERIFIED_FIXED Be Recorded?

A practical set of conditions:

- Matches exact finding/root cause and affected population.
- Within approved scope and safety constraints.
- Target artifact/config/patch identity confirmed.
- Original preconditions fully verified.
- Original unsafe condition no longer triggers a violation.
- In-scope closely related variants/bypasses checked.
- Positive controls still succeed.
- Zero blocking security/functional regressions.
- Evidence complete, protected, and reviewable.
- Residual risks/untested paths disclosed.
- Authorized reviewer confirms.

If runtime verification is lacking, constrain the verdict to **VERIFIED_FIXED_IN_STAGING_SCOPE** rather than claiming full production.

## 20. False Negatives in Retesting and How to Avoid Them

### 20.1. Causes of False PASSes

- Order B does not exist.
- User A's token expired, causing all requests to return 401.
- Test account lacks the attacker's precondition role.
- Scanner targeted the wrong host/path.
- App build is stale or mismatches the fix.
- Feature flag disabled the vulnerable code path.
- Staging WAF blocks the test while production can be bypassed.
- Tests check only HTTP status codes.
- Input accidentally caught by an app cache/sanitizer.
- Test exercises only one HTTP method.
- Worker hasn't executed; async state unobservable.
- A stale replica wasn't hit.
- Load balancer routed tests solely to patched nodes.
- Payload missed the root cause, failing to test the flaw.
- Test data lacked required state, causing early validation rejections.
- Test retries masked a single intermittent disclosure.
- Test environment lacked live integrations needed for the exploit path.

### 20.2. Positive Controls

For BOLA:

1. User B sees Order B with a clear synthetic marker.
2. User A sees Order A.
3. Trusted identity fixture confirms A lacks rights to B.
4. Order B still exists post-test.
5. Request A→B hits the exact target path/artifact.
6. Response omits all B data.
7. DB/export/cache show zero unauthorized side effects.
8. Audit outcome matches policy.

Without proving items 1–5, an A→B 404 is **inconclusive**.

### 20.3. Negative Controls

For test frameworks or scanners, keep a **known intentionally vulnerable fixture in an isolated lab** to confirm tools still detect patterns when authorized. This validates rules/suites—never place vulnerabilities in production.

### 20.4. Is Retesting Once Enough?

Depends on the threat:

- Stateless authn flaws may verify cleanly across targeted test cases.
- Race conditions need bounded concurrency runs and controlled timing.
- Caches/stale policies need time/state-based testing.
- Multi-region rollouts need population-wide checks.
- Intermittent authz failures need correlation/incident reviews.
- SSRF with redirects/DNS shifts needs policy-matched variations.
- One passing run cannot guarantee zero rare paths.

Define **confidence** by method and risk, rather than citing arbitrary run counts as certainty.

## 21. Retest Evidence: What Must Be Retained?

### 21.1. Minimum Evidence Bundle

| Category | Evidence | Purpose |
|---|---|---|
| **Original finding** | ID, report version, original observed effect | Knows what is being verified |
| **Remediation record** | Patch/PR/change root-cause rationale | Knows what changed |
| **Scope/authorization** | ROE, targets, time, constraints | Proves valid testing |
| **Preconditions** | Test users, roles/tenants, resource ownership | Prevents false PASSes |
| **Artifact** | Commit, build, digest, runtime revision | Pins exact version |
| **Config** | Auth policy, gateway, feature flags, DB roles | Pins security context |
| **Test design** | Case ID, expected/actual, risk-based variants | Clear test oracle |
| **Execution** | Tool, command profile, timestamps, request metadata | Re-verifiable |
| **Response** | Redacted HTTP/result/assertion refs | Observed evidence |
| **Side effects** | DB state, audit, worker/export/retry outcomes | Beyond HTTP status |
| **Controls** | Effective WAF/network/IAM version and tests | Mitigation effectiveness |
| **Coverage** | URLs/roles/tenants/regions/exclusions | Bounds conclusions |
| **Reviewer** | Reviewer identity and timestamp | Accountability |
| **Disposition** | VERIFIED_FIXED/PARTIAL/OPEN/UNKNOWN | Justified decision |
| **Residual risk** | Owner, accepted/deferred work, expiry | Tracks remaining risk |
| **Release** | Deployment check and linked change | Supports production closure |

### 21.2. What Evidence Must Exclude

Omit from general reports:

- Raw production access/refresh tokens.
- Passwords, recovery factors, private keys.
- Full customer records, data dumps.
- Unredacted HAR/Cookie/Authorization headers.
- Vulnerability exploitation secrets/callback credentials.
- Screenshots showing unnecessary PII.
- Large private response bodies.
- CI environment secrets or infra admin tokens.

Use **synthetic data**, redaction/tokenization, and private evidence refs. If critical evidence must hold sensitive data, store under strict ACLs, encryption, retention, and auditing.

### 21.3. Reproducibility

An independent reviewer must understand:

- Which actors and resource fixtures ran.
- Why the actor lacked permissions.
- Which environment/version was tested.
- Expected outcome.
- Actual outcome.
- Which variants ran.
- What drove the verdict.
- What must reset before re-running.

You need not publish sensitive payloads to make a report reproducible; store protected test scripts or safe verification steps.

### 21.4. Evidence Quality

- **Relevant:** supports the exact finding/security claim.
- **Accurate:** actual data/states match the right environment.
- **Complete within scope:** covers high-impact variants.
- **Fresh:** matches current deployment.
- **Traceable:** finding → patch → test → deployment.
- **Integrity-protected:** logs/reports safeguarded against tampering.
- **Repeatable:** clear methods and fixtures.
- **Confidential:** hides secrets/PII.
- **Independent:** reviewer matches risk tier.
- **Transparent uncertainty:** never hides BLOCKED/NOT_RUN.

## 22. Retest Report Template for Engineers and Risk Owners

### 22.1. Executive Summary Section

A useful summary states:

- Assessment ID and original pentest report.
- In-scope finding counts and severities/priorities.
- Counts verified fixed, still open, partial, mitigated, blocked.
- Remaining critical exposures.
- Target scope/versions and limitations.
- Recommended actions, owners, deadlines.
- Whether incident response or release holds are needed.

### 22.2. Per-Finding Section

| Field | Content |
|---|---|
| Finding ID/title | Preserve original ID |
| Original risk | Severity/impact, preconditions |
| Original affected path | Asset/endpoint/role |
| Fix description | Change record and root cause |
| Test target | Environment, build, config identity |
| Retest objective | Security invariant |
| Test cases | Positive, negative, variants |
| Actual results | Expected/actual, protected refs |
| Test completeness | Executed/blocked/partial |
| Observed residual behavior | If any remains |
| Disposition | Fixed/partial/mitigated/unknown |
| Recommendation | Remediate, extend retest, close |
| Reviewer/signoff | Assessor |
| Next trigger | Rollback, new route, policy change |

### 22.3. Avoid Overstating Outcomes

**Good statement:**

> Finding PT-014 no longer reproduces in the staging Orders API on the verified build; object-level authorization test cases for Users A/B and in-scope caches passed. Export workers and production remain untested; this fix conclusion applies solely to the stated scope.

**Weak statement:**

> PT-014 no longer exists in the system.

### 22.4. Sample Result Message

> Pentest retesting on the inspected build confirmed the original request path no longer violates tenant isolation. However, a legacy API version fell outside scope and production rollout lacks completion proof. Recommend keeping the finding in PARTIALLY_VERIFIED or INSUFFICIENT_PRODUCTION_EVIDENCE until supplementary checks and corresponding approvals finish.

Good reports tell decision-makers **what to do next**, not just red/green lights.

## 23. YAML Example: Multi-Tenant Finding Retest Record

Data below is an **illustrative template**; zero real pentests or test runs occurred. Evidence fields stay `NOT_RUN`—never fake a PASS.

~~~yaml
assessment_id: "PENTEST-RETEST-DEMO-010"
module: "SECURITY_SECURITY_ASSURANCE"
chapter: "Penetration testing"
topic: "Retest"
assessment_type: "TARGETED_FINDING_RETEST"
assessment_status: "DRAFT"
original_finding:
  id: "PT-ORDERS-014"
  title: "Cross-tenant order disclosure"
  class: "BROKEN_OBJECT_LEVEL_AUTHORIZATION"
  original_severity: "HIGH_DEMO_ONLY"
  report_reference: "NOT_VERIFIED"
  original_exploitation_evidence: "NOT_IMPORTED"
  root_cause_confirmed: false
scope:
  service: "orders-api"
  environment: "isolated-integration"
  approved_target_host: "orders.test.example"
  authorized_window: "NOT_SCHEDULED"
  test_data_classification: "SYNTHETIC_ONLY"
  allowed_methods:
    - "GET"
  excluded_paths:
    - "production-refund"
    - "third-party-provider-internals"
rules_of_engagement:
  authorization_reference: null
  approved: false
  destructive_testing_allowed: false
  stop_conditions_defined: false
remediation:
  patch_change_id: "NOT_VERIFIED"
  fix_type: "server-side-resource-authorization"
  source_commit: null
  expected_artifact_digest: null
  deployed_artifact_digest: null
  auth_policy_revision: null
identities:
  user_a_tenant: "tenant-a-synthetic"
  user_b_tenant: "tenant-b-synthetic"
  membership_preconditions_verified: false
  order_b_exists_and_is_owned_by_b: "NOT_VERIFIED"
tests:
  - id: "RT-ORD-01"
    purpose: "authorized-user-a-read"
    expected: "ALLOW_OWN_ORDER"
    execution: "NOT_RUN"
  - id: "RT-ORD-02"
    purpose: "authorized-user-b-read"
    expected: "ALLOW_OWN_ORDER"
    execution: "NOT_RUN"
  - id: "RT-ORD-03"
    purpose: "cross-tenant-read-denied"
    expected: "DENY_NO_B_DATA"
    execution: "NOT_RUN"
  - id: "RT-ORD-04"
    purpose: "forged-tenant-header"
    expected: "DENY_NO_B_DATA"
    execution: "NOT_RUN"
  - id: "RT-ORD-06"
    purpose: "cross-tenant-cache"
    expected: "DENY_NO_B_DATA"
    execution: "NOT_RUN"
  - id: "RT-ORD-08"
    purpose: "forged-worker-export"
    expected: "NO_UNAUTHORIZED_ARTIFACT"
    execution: "NOT_RUN"
coverage:
  tested_regions: []
  tested_api_versions: []
  tested_roles: []
  excluded_variants:
    - "legacy-api-not-yet-assessed"
evidence_refs: []
risk:
  owner: "Orders Product Risk Owner"
  residual_risk: "NOT_ASSESSED"
  exception_approved: false
  exception_expiry: null
review:
  pentester: null
  engineering_owner: "Orders API Engineering"
  assurance_reviewer: null
  reviewed_at: null
verdict:
  execution_status: "NOT_RUN"
  security_disposition: "INSUFFICIENT_EVIDENCE"
  original_finding_closed: false
  design_effectiveness: "NOT_VERIFIED"
  implementation_effectiveness: "NOT_VERIFIED"
  operating_effectiveness: "NOT_VERIFIED"
  next_action: "Authorize scope and execute retest with validated fixtures"
~~~

### 23.1. Why Not Assign VERIFIED_FIXED in the Template?

Because it still lacks:

- Signed ROE or process authorization.
- Running artifact identity.
- Positive control for User B.
- Actual requests/responses/assertions.
- Variant and bypass reviews.
- Production rollout evidence.
- Reviewer verdict.

The valid conclusion is **INSUFFICIENT_EVIDENCE**.

### 23.2. YAML Is Not Mandatory in Organizations

Alternatives include:

- Pentest report PDFs.
- Vulnerability management tickets.
- GRC/control evidence systems.
- SARIF or scanner outputs where suitable.
- Structured JSON from API test runners.
- CI test artifacts with immutable IDs.

What matters is keeping **identical semantic fields and audit trails**, not a single file format.

## 24. Automating Retests in CI/CD Without Turning Scanners into Pentesters

### 24.1. Which Retests Should Be Automated?

Suited for automation:

- Known BOLA regressions with test users/fixtures.
- Authentication/role negative API tests.
- Request validation and safe parser cases.
- Webhook signature/replay business tests.
- Secret redaction/log checks using synthetic tokens.
- Effective config/API headers.
- Patched dependency artifact identity.
- Cache tenant isolation.
- Export authorization in isolated integration environments.

May still require manual expert review:

- Multi-step business abuse chains.
- Complex privilege escalations.
- Chained weaknesses crossing multiple trust boundaries.
- Deep cloud lateral-movement scenarios.
- Social engineering or physical tests.
- Races requiring controlled environments and state inspection.
- Vendor-managed internals untestable directly.

### 24.2. Example Retest Pipeline

~~~mermaid
flowchart TD
    A["Finding marked READY_FOR_RETEST"] --> B["Verify patch, scope, authorization"]
    B --> C["Build or identify immutable artifact"]
    C --> D["Deploy isolated test target"]
    D --> E["Seed synthetic identities and resources"]
    E --> F{"Preconditions and target identity valid?"}
    F -- "No" --> X["BLOCKED: collect missing evidence"]
    F -- "Yes" --> G["Run original targeted security regression"]
    G --> H["Run positive, variant and failure tests"]
    H --> I["Capture results + environment + artifact"]
    I --> J{"Execution and assertions valid?"}
    J -- "No" --> K["OPEN / PARTIAL / INCONCLUSIVE"]
    K --> A
    J -- "Yes" --> L["Pentester/security review"]
    L --> M["Risk-based release/closure decision"]
    M --> N["Deploy approved artifact / runtime verify"]
    N --> O["Monitor changes and re-open triggers"]
~~~

### 24.3. Descriptive CI Job Skeleton

~~~yaml
pipeline:
  id: "orders-api-penetration-retest"
  trigger: "finding-ready-for-retest"
  jobs:
    - id: "verify-scope-and-authority"
      must_pass: true
    - id: "identify-patched-artifact"
      must_pass: true
    - id: "deploy-test-target"
      needs: ["identify-patched-artifact"]
    - id: "prepare-test-fixtures"
      needs: ["deploy-test-target"]
    - id: "verify-preconditions"
      needs: ["prepare-test-fixtures"]
      must_pass: true
    - id: "targeted-retest"
      needs: ["verify-preconditions"]
      must_pass: true
    - id: "related-security-regressions"
      needs: ["targeted-retest"]
    - id: "publish-protected-evidence"
      needs: ["related-security-regressions"]
      required_even_on_failure: true
    - id: "cleanup"
      required_even_on_failure: true
  gate:
    required_execution_status: "EXECUTED_VALID"
    require_reviewer: true
    require_artifact_identity: true
    invalid_preconditions_are_pass: false
    scanner_timeout_is_pass: false
    missing_report_is_pass: false
~~~

This is a **descriptive schema**, not executable GitHub Actions/GitLab/Jenkins YAML. Adapt and verify provider guarantees.

### 24.4. Automation Must Isolate Trusted and Untrusted Workflows

PRs from untrusted origins must never receive:

- Production admin tokens.
- Signing/publishing artifact credentials.
- Full internal network reachability.
- Cloud IAM administrator roles.
- GRC approval rights.
- Scanner credentials accessing real data.

CI jobs running PR code can be abused if placed inside the wrong trust boundary. Isolate runners, allowlist targets, and expose secrets strictly to trusted stages with approvals.

### 24.5. Gate Semantics

A solid release gate checks far more than **test command exit codes**:

- Did the exact required jobs run?
- Did precondition setup succeed?
- Were test failures hidden by retries?
- Was the report generated and fully parsed?
- Did the tested build match the release artifact?
- Any new regressions or blockers?
- Are exceptions approved and unexpired?
- Is post-deploy production verification mandatory?
- Are known affected assets still outside the rollout?

An **automated retest PASS** feeds pentester review—never replacing authorized human sign-off where policy demands it.

## 25. Post-Production Deployment Retesting

### 25.1. Post-Deployment Verification

Depending on risk and ROE, safe checks include:

- Deployed image digest/config revision.
- Runtime package/host versions.
- Critical authn/authorization safe negative tests with synthetic identities.
- Effective WAF/network policy state.
- Audit event delivery and alert readiness.
- Canary error/latency/business-invariant metrics.
- Confirmation all affected instances/regions are patched.
- Confirmation no legacy routes still lead to vulnerable instances.
- Verification caches/queue workers run updated versions/policies.
- Reduction in known vulnerability indicators where supported by evidence.

### 25.2. When Production Bars Re-Enacting Exploits

Combine:

- Controlled staging exploitation/retest.
- Production artifact/config identities.
- Safe runtime tests using synthetic data.
- Effective network/IAM policy reviews.
- Operational audit/monitoring evidence.
- Change approvals and residual-risk assessments.

Reports must state the **level of inference**: under which assumptions staging retests + production identity evidence support claims, and which differences remain untested.

### 25.3. Canaries Can Produce Misleading Conclusions

If a canary serves 10% of traffic on the patched build:

- Canary retests PASS.
- 90% of traffic still hits the vulnerable version.
- Finding is not fixed across full production.

Canary traffic might also bypass authorization paths; run targeted safe tests and coverage reviews.

### 25.4. Rollbacks Reintroduce Vulnerabilities

If operations rolls back due to availability errors:

- Traffic may revert to the vulnerable version.
- Findings must be **reopened/reassessed**.
- Seek safe rollback alternatives or roll-forward fixes.
- Apply authorized interim mitigations.
- Reconcile effective runtime versions.
- Update assurance reports and risk dashboards.

Never treat a pre-rollback retest PASS as valid current evidence.

## 26. Retests and Shifting Threat Contexts

### 26.1. Reassessment Triggers

- New exploitation evidence surfaces.
- Component/service moves from internal to public.
- Asset data classification rises.
- User/tenant population shifts substantially.
- Feature flag enables a vulnerable path.
- Vendor patch gets recalled.
- Transitive dependency pulls back a vulnerable version.
- WAF/NetworkPolicy/IAM rules get disabled.
- New API version calls legacy code paths.
- Cache architecture changes.
- Incidents reveal bypasses.
- Scanner frameworks/rules update.
- Infrastructure migrations or identity-model redesigns occur.

### 26.2. Retesting Is Not Permanent Closure

A finding verified fixed at T1 can return to the risk register if:

- A regression occurs.
- An older version redeploys.
- A new exploit variant bypasses the control.
- Shared dependencies drop mitigations.
- New scope invalidates original tests.

Preserve historical verdicts while recording a **new assessment** for current state—never delete old evidence.

### 26.3. Recurrence vs. New Vulnerabilities

- **Recurrence:** same root cause/pattern reappears.
- **New variant:** new exploit path unaddressed by the prior patch.
- **Related finding:** shared architectural issue hitting a different asset.
- **New issue:** distinct flaw unrelated to the original finding.

Accurate grouping improves triage, ownership, and systemic prevention.

## 27. Risk Acceptance, Exceptions, and Verdict Disputes

### 27.1. Who Decides?

- Pentester/security tester: documents evidence, technical feasibility, verified behavior, and limits.
- Engineering owner: explains fixes, deployments, and tests.
- AppSec/security architect: reviews root causes, variants, and adequacy.
- Risk owner: decides residual risk/exceptions within authority.
- Release owner: authorizes rollouts per policy.
- Assurance reviewer: evaluates evidence appropriateness, completeness, and independence.
- Incident response: coordinates active compromises or test-triggered incidents.

**Pentesters can recommend**, yet never self-declare "risk accepted" just to close reports.

### 27.2. Required Exception Fields

- Finding/asset/version/endpoint scope.
- Current risk impact/exploitability.
- Rationale why full fixes or retests cannot proceed yet.
- Verified compensating controls.
- Owner and approver.
- Approval date, expiry, and review triggers.
- Monitoring/incident readiness.
- Fix plan and milestones.
- Evidence references.
- Applicability of non-waivable obligations if any.

### 27.3. When Dev and Pentester Disagree

Example:

- Dev: "Code updated, unit tests PASS."
- Pentester: "Worker path still exports across tenants."
- Dev: "Worker path was outside the original finding."
- Risk owner: "Needs residual impact and scope clarity."

Resolution:

1. Compare original root cause and security requirement.
2. Inspect evidence and artifacts/versions.
3. Determine whether the new path shares root cause or constitutes a distinct finding.
4. Never close issues purely due to differing interpretations.
5. Record technical disagreement and assumptions.
6. Escalate scope/risk decisions to proper roles.
7. Maintain parent/child findings or request new authorization if needed.
8. Re-verify when supplementary patches land.

Never tweak severity/priority arbitrarily to meet KPIs.

### 27.4. Never Call Fixed Bugs "False Positives"

**False positive:** original finding truly did not reflect a vulnerability in original scope.

**Verified fixed:** finding was valid and is now remediated.

Mislabeling `FALSE_POSITIVE` erases risk history, skewing recurrence metrics and assurance traceability.

## 28. Relationship Between Retesting and Broader Pentesting/Assurance

### 28.1. Should a Full Pentest Follow a Retest?

Warranted when:

- Fixes make major architectural shifts.
- Authn/authz models are completely replaced.
- Sensitive new APIs launch.
- Shared gateways/control planes change.
- Compromises or major exploit variants occurred.
- Numerous findings share systemic root causes.
- Regulatory/contractual assessments require it.
- High-risk paths defy targeted retesting.

A full pentest is unnecessary after every one-line patch if risk and scope do not require it.

### 28.2. Combining Multi-Source Evidence

- Code review and SAST: inspect root causes/unsafe patterns.
- SCA: version/dependency applicability.
- DAST/API tests: live service behavior.
- Pentest retest: human evaluation of exploit conditions/variants.
- Config/IaC review: security policy logic.
- Runtime checks: effective IAM/networking/versions.
- Audit/incident telemetry: operating control evidence.
- Risk/GRC: ownership and exceptions.

Sources complement one another; no single source covers every security property.

### 28.3. Conclusions Must State Explicit Scope

Example:

> Retest of PT-014 verified that the GET order path in the Orders API release candidate no longer allows Tenant A users to read Order B, using synthetic fixtures and the recorded service/config version. Evidence includes positive/negative HTTP tests, repository reviews, and staging runtime artifact identities. Export workers and production rollout fell outside scope; the finding retains unresolved scope or child exposures until verified and approved.

This wording is **audit-defensible** without overstating evidence.

## 29. Mapping Finding → Requirement → Control → Retest → Closure

| Finding | Security Requirement | Fix / Control | Retest Case | Closure Evidence |
|---|---|---|---|---|
| Cross-tenant read | Resource owner/tenant binding | Verified principal + scoped query | RT-ORD-01/02/03/04 | Positive/negative + repo/runtime |
| Unauthorized admin function | Function-level authorization | PEP checks role/action | Lower-role/admin tests | Effective policy and audit |
| Raw SQL input | Data cannot alter SQL syntax | Parameterized API | Controlled input/DB tests | Code review + behavior |
| SSRF | Destination policy | Server mapping + egress | Safe mock destination tests | Network/config/HTTP observations |
| Token logging | Secrets excluded from logs | Remove raw fields | Canary log/trace scans | Protected log samples |
| Webhook replay | Single business effect | Signatures + idempotency | Valid/duplicate/invalid tests | Ledger/state assertions |
| File traversal | Authorized storage scope only | Server-managed file IDs | Synthetic file tests | File access and identity |
| IAM wildcards | Least-privilege effective policy | Restrict roles | Allowed and denied actions | Effective IAM evidence |
| Worker export | Verified tenant scope retained | Event validation/resource authz | Forged event test | Zero unauthorized artifacts |
| WAF temporary mitigation | Unwanted ingress path blocked | Rule + routing controls | Safe targeted rule tests | Runtime rules and alternate paths |

**Closure evidence must match vulnerability class.** A single HTTP status assertion cannot prove SQL injection, tenant authorization, IAM, and data retention alike.

## 30. Metrics and KPI/KRIs: Measuring Retest Quality Over Closed Tickets

### 30.1. Why Counting "Retested" Is Insufficient

A team can claim "100% of findings retested" even while:

- Tests ran on the wrong version.
- Every call returned 404 due to missing fixtures.
- Retests touched staging only.
- Multiple paths stayed out of scope.
- Flaws remain temporarily mitigated.
- Exceptions lack expirations.
- Production rollbacks reintroduced bugs.

Measure **evidence-backed closure and residual risk**, not raw test counts.

### 30.2. Useful Metrics

| Metric | Question | Limitation |
|---|---|---|
| **Retest readiness rate** | How many findings have patches/targets/fixtures ready? | Ready does not mean fixed |
| **Valid execution rate** | How many retests had valid preconditions? | Does not yet show security outcome |
| **Verified fixed rate** | How many findings met closure criteria in scope? | Separate by environment/impact |
| **Still-vulnerable rate** | How many findings remain exploitable? | Depends on coverage and method |
| **Partial remediation count** | How many bypasses or unfixed assets remain? | Needs child-exposure tracking |
| **Mitigated-not-fixed count** | How many risks rely on interim controls? | Mitigations can lapse |
| **Blocked/inconclusive retests** | Are evidence gaps being resolved? | Never report as security FAIL |
| **Time from fix-ready to valid retest** | Is the retest queue bottlenecked? | Clock start must be clear |
| **Time to verified closure** | From detection/remediation to verified outcome | Distinct from time to PR merge |
| **Reopen/recurrence rate** | Findings reappearing post-closure | Relies on runtime coverage |
| **Variant/bypass discovery rate** | Are fixes addressing root causes? | Never optimize by skipping variants |
| **Retest evidence completeness** | Do tests link findings, artifacts, fixtures, statuses? | Existing files don't prove efficacy |
| **Production verification coverage** | Findings confirmed in target runtime? | Safe checks have bounded coverage |
| **Exception age/expiry** | Are residual risks overdue? | Exceptions do not equal fixed |
| **Security regression escape** | Did fixes create new undetected risks? | Needs monitoring and incident links |
| **Revalidation after rollback** | Did old vulnerable builds return? | Needs complete fleet tracking |
| **Critical asset coverage** | Do retests cover critical services? | Do not equate raw asset counts |

### 30.3. Metric Calculation Example

Suppose 24 findings enter a retest wave:

- 9 **VERIFIED_FIXED**.
- 5 **PARTIALLY_FIXED**.
- 4 **MITIGATED_NOT_FIXED**.
- 3 **INSUFFICIENT_EVIDENCE/BLOCKED**.
- 3 **STILL_VULNERABLE**.

By this count, the verified-fixed rate is **9/24 = 37.5%**.

Never state "risk dropped by 37.5%" because:

- Findings carry unequal impacts.
- 4 mitigated items retain root causes.
- 5 partial items may leave a dangerous public path open.
- 3 blocked items might sit on a shared identity service.
- Finding counts do not directly reflect blast radius.

### 30.4. Timestamps to Track Separately

- **Finding reported at:** initial pentest report.
- **Fix started at:** owner begins work.
- **Ready for retest at:** owner claims fixed in target scope.
- **Retest started at:** pentester has access and fixtures.
- **Valid execution completed at:** test finishes with valid preconditions.
- **Reviewed at:** reviewer confirms disposition.
- **Production verified at:** live runtime evidenced.
- **Closed at:** finding closes per policy.

Never shrink time-to-closure by setting closure timestamps to PR merge dates.

### 30.5. Easily Gamed KPIs

- Marking false positives to avoid fixing.
- Dropping still-vulnerable assets from scope.
- Flipping partial status to fixed.
- Marking PASS with broken preconditions.
- Skipping bypass variants during retesting.
- Keeping mitigations indefinitely instead of permanent fixes.
- Ignoring rollbacks.
- Labeling staging results as production.
- Closing findings without reviewers.
- Retesting only low-risk items to boost ratios.

Enforce audit trails and measure **weighted risk exposure** rather than raw ticket closures.

## 31. RACI: Clear Ownership of Retesting and Closure

### 31.1. Roles

| Role | Primary Responsibility |
|---|---|
| **Authorized Penetration Tester / Red Team** | Designs/executes safe retests; confirms technical behavior and limits |
| **Application/Engineering owner** | Root-cause fixes, unit/integration tests, fixture support |
| **AppSec/Security architect** | Requirements, threat models, variants, security control design |
| **Vulnerability Management owner** | Finding register, priorities, SLAs, statuses, escalation |
| **QA/Security testing team** | Automated security regressions, test stability, evidence |
| **Platform/SRE/Release engineering** | Artifact identities, deployments, runtime configs, canaries/rollbacks |
| **Identity/IAM owner** | Principals, roles, token lifecycles, authorization policies |
| **Data/Privacy owner** | Data classification, test data, disclosure constraints |
| **Risk owner** | Accepts residual risks/exceptions within authority |
| **Security Assurance/Audit** | Independent review of evidence/claims/closures |
| **Incident Response** | Containment during active exploitation or test-caused incidents |
| **Business/Product owner** | Critical workflows, acceptable regressions, business impact |

### 31.2. Illustrative RACI

| Activity | Pentester | Engineering | AppSec | Platform | Risk Owner | Assurance |
|---|---|---|---|---|---|---|
| Original finding documentation | **A/R** | C | C | I | I | C |
| Root-cause remediation | C | **A/R** | R | C | I | C |
| Retest scope/ROE | **R** | C | **A** | C | C | C |
| Target/fixture readiness | C | **A/R** | C | R | I | C |
| Safe technical retest | **A/R** | C | R | C | I | C |
| Regression tests | R | **A/R** | C | C | I | C |
| Runtime version/rollout check | C | C | C | **A/R** | I | C |
| Risk acceptance/exceptions | C | C | C | C | **A/R** | I |
| Independent evidence conclusion | C | C | C | C | I | **A/R** |
| Report finding closure | R | C | **A/R** | C | I | C |

Organizations must tailor RACI. Critically, never let one person **write the fix, test it, approve exceptions, and sign independent closure** on high-risk findings.

### 31.3. Dev-to-Pentester Handoff Contract

Minimum handoff:

~~~text
Finding ID:
Root cause:
Fix / mitigation:
Affected service and versions:
Source commit / artifact digest:
Deployment environment / config revision:
Expected secure behavior:
Original preconditions and synthetic fixtures:
New relevant endpoints / bypass paths:
Known limitations:
Engineering regression tests:
Ready-for-retest owner and time:
Authorized target and ROE reference:
~~~

Clear handoffs prevent retest failures caused by missing accounts, wrong builds, or stale docs.

## 32. Common Retest Mistakes

### 32.1. "PR Merged Means Fixed"

**Wrong:** code changed yet never deployed.

**Right:** retest on the patched build and verify production rollout if closure scope requires it.

### 32.2. "Scanner Silent Means Vulnerability Gone"

**Wrong:** scanner may have missed paths, changed rules, or lost sessions.

**Right:** validate original preconditions, targeted tests, and root-cause evidence.

### 32.3. "One 403/404 Is Enough"

**Wrong:** missing resources, wrong routes, or invalid tokens also return errors.

**Right:** positive controls, trusted fixtures, and verified oracles.

### 32.4. "Replay Only the Original Payload"

**Wrong:** patch blocks only the literal string while variants stay exploitable.

**Right:** check root cause, bypass variants, and safe regressions.

### 32.5. "Staging PASS = Production Fixed"

**Wrong:** artifacts/configs/routes diverge; stale replicas may still run.

**Right:** explicit scope, digests/configs, safe production verification.

### 32.6. "WAF Block = Code Fixed"

**Wrong:** backend stays vulnerable or alternate routes bypass the WAF.

**Right:** `MITIGATED_NOT_FIXED`, control evidence, and fix plan.

### 32.7. "Approved Exception = Retest PASS"

**Wrong:** risk acceptance is not a technical fix.

**Right:** `RISK_ACCEPTED` in register, continuing residual-risk tracking.

### 32.8. "Devs Self-Retest and Self-Close Every Finding"

**Wrong:** conflict of roles weakens independent review.

**Right:** calibrate independence to risk, with explicit reviewers/authorities.

### 32.9. "Testers Must Exploit Live Production"

**Wrong:** risks outages, breaches, or real transactions.

**Right:** approved scope, safe methods, sandboxes, and evidence alternatives.

### 32.10. "No Errors = PASS Even Without Accounts"

**Wrong:** app redirected every unauthenticated call to login.

**Right:** verify authenticated test sessions/roles and coverage.

### 32.11. "Patch Every Path Without Regression Tests"

**Wrong:** deny-all makes negative tests pass while breaking business features.

**Right:** positive+negative/boundary tests and business invariants.

### 32.12. "Tests Have Zero Side Effects"

**Wrong:** requests can trigger payments, emails, files, queues, or audit floods.

**Right:** synthetic data, sandbox providers, run-scoped cleanup.

### 32.13. "Authorized to Retest Means Expand Network Scans"

**Wrong:** out-of-ROE testing breaches scope and adds risk.

**Right:** request scope extensions when needed; never scan unilaterally.

### 32.14. "Omit Method/Tool Versions"

**Wrong:** reviewers cannot tell why new scans yield different outcomes.

**Right:** log tools, versions, tests, targets, and timestamps.

### 32.15. "Tweak Staging Config Temporarily to Pass"

**Wrong:** diverges from production; fix may not actually work.

**Right:** parity comparison and explicit limitations.

### 32.16. "One Region Patched = Whole Fleet Fixed"

**Wrong:** remaining replicas/regions stay vulnerable.

**Right:** population coverage and child exposures.

### 32.17. "Retry Until It Passes"

**Wrong:** first attempt leaked data yet got ignored.

**Right:** retain all attempts and triage races/inconsistencies.

### 32.18. "No Residual-Risk Owner"

**Wrong:** findings dangle forever or close arbitrarily.

**Right:** risk owner, controls, due dates, exceptions/expiries.

### 32.19. "Mark Fixed Findings False Positive"

**Wrong:** erases real vulnerability history.

**Right:** `VERIFIED_FIXED` differs from `FALSE_POSITIVE`.

### 32.20. "Skip Re-Checking After Rollback"

**Wrong:** vulnerable artifact returns while dashboards stay green.

**Right:** re-open triggers driven by deployment/security states.

### 32.21. "Ignore Caches and Async Workers"

**Wrong:** controller fixed while exports still leak across tenants.

**Right:** test data flows end-to-end along root causes.

### 32.22. "Report Severity Without Actions"

**Wrong:** engineering lacks fix targets or missing-evidence clarity.

**Right:** reports include priorities, owners, test gaps, remediation, and retest criteria.

### 32.23. "Leave Raw Tokens/PII in Retest Reports"

**Wrong:** evidence creates its own data leak.

**Right:** redact, protect, use synthetic data, enforce retention.

### 32.24. "Equate Approved Mitigation with Operating Effectiveness"

**Wrong:** documented compensating control isn't deployed/verified yet.

**Right:** effective-state tests, runtime evidence, and monitoring.

## 33. Retest Checklist Before Closing a Pentest Finding

### 33.1. Preflight and Scope

- [ ] Original finding ID, report, and security requirement present.
- [ ] Root cause and remediation/mitigation record present.
- [ ] Risk priority and matching retest urgency set.
- [ ] ROE/authorization active for target and window.
- [ ] Environment, methods, rates, concurrency, and stop conditions confirmed.
- [ ] Zero unapproved destructive/external side effects.
- [ ] Test identities, roles, tenant memberships, and fixtures ready.
- [ ] Target URI/host/asset ownership verified.
- [ ] Artifact/build/config revision checked.
- [ ] Scanner targets never pulled from untrusted inputs.
- [ ] Reviewer, technical owner, and risk owner assigned.
- [ ] Cleanup and evidence protection plan ready.

### 33.2. Test Design and Execution

- [ ] Original insecure behavior clearly documented.
- [ ] Test objective/expected secure behavior concrete.
- [ ] Preconditions include a positive control.
- [ ] Positive functional tests confirm legitimate actions work.
- [ ] Negative security tests cover unauthorized actors/inputs.
- [ ] Boundary/failure cases match threat model.
- [ ] Root-cause variants/bypass paths tested.
- [ ] Legacy/API versions/direct routes reviewed.
- [ ] Caches/search/bulk/exports/workers examined where relevant.
- [ ] Isolation/tenant ownership tested properly.
- [ ] Side effects, data integrity, and auditing checked.
- [ ] Zero destructive exploitation needed to support safety claims.
- [ ] Run logs tool versions, timestamps, test IDs, actual outcomes.
- [ ] FAILED/BLOCKED/NOT_RUN/INCONCLUSIVE preserved honestly.
- [ ] Retry outcomes and intermittent violations retained.
- [ ] Evidence stored under protected refs without unnecessary raw secrets/PII.
- [ ] All in-scope assets/instances mapped to population.

### 33.3. Review and Closure

- [ ] Technical finding disposition matches evidence.
- [ ] Never turn NOT_REPRODUCIBLE into VERIFIED_FIXED without basis.
- [ ] Never turn MITIGATED into FIXED while root cause persists.
- [ ] Never label remediated bugs FALSE_POSITIVE.
- [ ] Never close parent while child exposures stay OPEN.
- [ ] Fix creates zero blocking security/functional regressions.
- [ ] Verified production version/config/scope present if claiming production fixed.
- [ ] Report states limitations, exclusions, and confidence.
- [ ] Residual risks carry owners, actions, due dates, and exceptions if needed.
- [ ] Report independently reviewed per policy/risk tier.
- [ ] Release gate never passes on missing reports/timeouts.
- [ ] Retest linked to original report, patches, tests, and deployments.
- [ ] Re-open triggers exist for rollbacks/threat/config/architecture changes.
- [ ] Closure backed by evidence rather than bare ticket comments.
- [ ] Lessons fed into regression suites and security requirements.

**Checklists control process; they do not replace real test evidence.**

## 34. Practice Exercises

### Exercise 1 — BOLA: Spotting False PASSes

A pentest finding reports User A reading Order B. Devs add a tenant filter. Retesting returns 404 for A→B, without checking Account B.

Tasks:

1. Identify missing preconditions.
2. Design a test proving Order B exists.
3. Write a positive/negative matrix.
4. Decide whether caches/exports/workers need checking.
5. Pick the proper disposition while evidence is incomplete.
6. Specify criteria to close the finding in production.

### Exercise 2 — SSRF: WAF or Root Cause?

A service accepts user callback URLs. Operations adds a WAF rule blocking one input pattern without altering HTTP client code.

Tasks:

- Separate fixed from mitigated.
- Propose safe sandbox test destinations.
- Review redirects/DNS/IPv6 and egress policies.
- Specify required evidence.
- List in-ROE bypass variants.
- Propose a permanent fix and exception workflow.

### Exercise 3 — Proving the Patch Matches the Artifact

Staging runs image digest X and passes retest; production runs a tag that might point to digest Y.

Tasks:

- Evaluate identity evidence.
- Explain why staging results cannot prove production.
- Propose deployment/registry/runtime checks.
- Assign status if production patched only 75% of replicas.
- Design safe post-deploy verification.

### Exercise 4 — Webhook Replay

Original finding: a validly signed callback replayed to trigger two refunds.

Build a retest plan covering:

- Synthetic payment/order setup.
- Valid signature positive control.
- Duplicate event negative check.
- Out-of-order state transitions.
- Database/ledger assertions.
- Audit correlation.
- Cleanup/rollback plan.
- Closure criteria for async workers.

### Exercise 5 — Missing CI Report

An automated retest job exits 0 yet no security test report exists. Another scanner job reports 0 findings.

Tasks:

- Separate execution status from security disposition.
- Design a fail-closed gate for missing reports.
- Verify tested build/digest and target.
- Assign an owner to investigate.
- Specify required pre-release follow-up.

### Exercise 6 — Retesting Root-Cause Variants

Pentesting finds BFLA on an admin operation in API v1. Devs fix the v1 gateway route, yet API v2, GraphQL, and a direct backend route share the privileged handler.

Tasks:

- Design scope and variants.
- Flag tests requiring explicit authorization.
- Compare server-side authorization vs. gateway controls.
- Structure parent/child findings.
- State when broader reassessment is warranted.

### Exercise 7 — Production Bars Retesting

A query bug risks corrupting live data; production bars replay.

Propose:

- Controlled sandbox reproduction.
- Code/config/fix evidence.
- Runtime artifact/version mapping.
- Safe production checks.
- Limitations/confidence.
- Residual risk and sign-off.
- Why "fully proven in production" must not be claimed without scope.

### Exercise 8 — Dashboards and Residual Risk

24 findings yield: 9 fixed, 5 partial, 4 mitigated, 3 blocked, 3 still vulnerable.

Tasks:

- Compute the verified-fixed rate.
- Explain why you cannot infer an equal risk-reduction percentage.
- Prioritize by exposure/impact.
- Draft an owners/actions table.
- Add re-open/exception metrics.
- Flag missing evidence.

### Exercise 9 — Retesting After Rollback

A previously fixed vulnerability returns when an outage forces rolling back to an old image.

Tasks:

- Identify the re-open trigger.
- Verify the runtime artifact.
- Propose containment.
- Choose rollback/roll-forward per policy.
- Design a fresh targeted retest.
- Update the risk register and release report.

### Exercise 10 — Dev vs. Pentester Dispute

Devs insist an SQLi finding is fixed via parameterized queries; the pentester points to an older report of a legacy route still using unsafe dynamic SQL.

Tasks:

- Pin finding/asset/route scope.
- Separate original root cause from related findings.
- Design safe tests.
- Propose code reviews and effective artifact mapping.
- Identify dispute resolution/risk owners.
- Write a balanced, un-exaggerated conclusion.

## 35. Self-Check Questions

1. How does pentest retesting differ from initial penetration testing?
2. How does a security regression test differ from a pentester retest?
3. Why cannot a finding close merely because a PR merged?
4. Which fields belong in the original finding record?
5. Why do retests require new or re-confirmed Rules of Engagement?
6. Which activities risk dangerous side effects?
7. How can SQL injection be retested without destructive production payloads?
8. How do verified fixed and not reproducible differ?
9. Why can 404 cause a false PASS in BOLA retesting?
10. What does a positive control need in cross-tenant tests?
11. What must negative tests verify beyond HTTP status?
12. How do the two dimensions—execution status and security disposition—differ?
13. Does `BLOCKED_ENVIRONMENT` prove the vulnerability persists?
14. What does `MITIGATED_NOT_FIXED` mean?
15. When should a finding be `PARTIALLY_FIXED`?
16. How should a finding spanning multiple affected services close?
17. Why test bypass variants rather than just the original request?
18. Why might a root-cause fix still miss legacy API vulnerabilities?
19. Which security regressions commonly follow authorization fixes?
20. How do you prove trusted principal/tenant context?
21. Why can a tenant-filtered query still suffer from BOLA?
22. How can caches bypass authorization?
23. Can export workers leak data even after GET APIs are patched?
24. Why does an async POST returning 202 not prove the security invariant?
25. Why must SSRF testing examine redirects and network egress?
26. Why must path-traversal tests consider symlink races?
27. How must retesting secrets handle logs and evidence?
28. What constitutes artifact identity for OCI images?
29. What must happen if production tags differ from the tested digest?
30. Which disposition applies when part of a fleet still runs old images?
31. Why is a staging PASS insufficient to prove production fixed?
32. What evidence is needed for a WAF compensating control?
33. Can a network isolation rule mask a root-cause vulnerability?
34. Which side effects must business-logic refund retests inspect?
35. When should retests use concurrent requests?
36. How must retests avoid exposing customer PII?
37. Why must reports state exclusions and limitations?
38. Who approves risk acceptance?
39. Who owns the technical retest verdict?
40. Who reviews independent assurance evidence?
41. Why must `FALSE_POSITIVE` never label a formerly real, now-fixed finding?
42. Which conditions force retests to reopen?
43. How can rollbacks affect prior conclusions?
44. Why can major identity/architecture changes require full reassessment?
45. Which IDs must retest evidence link?
46. How do design, implementation, and operating effectiveness differ?
47. Does a clean scanner report suffice to prove fixed?
48. How should retesting handle scan timeouts?
49. What state should a missing test report trigger in CI gates?
50. Why are positive business tests just as vital as negative tests?
51. Can an integration-environment test leak live data?
52. What must test-fixture cleanup guarantee?
53. How do you separate flaky infra retries from intermittent security violations?
54. Why do reports need source artifact and config revisions?
55. Does the verified-fixed rate reflect all residual risk?
56. Which metrics catch retest false PASSes?
57. During urgent containment, should teams wait for a full retest?
58. What must testers do upon spotting an out-of-ROE path?
59. Which security requirement governs BFLA retesting?
60. How many conclusion dimensions belong in a retest report, and why?
61. Write a security claim for protected exports and three negative tests.
62. Why does an approved exception not eliminate the root cause?
63. When API versions change, is old test scope still valid?
64. Does an expired test token help prove authorization works?
65. Under what conditions can source code review replace dynamic testing?
66. Why is runtime evidence needed before confirming production fixed?
67. Can retesting generate new findings, and how are they handled?
68. What value does recurrence rate add to assurance?
69. Can findings close on evidence from an unverified WAF rule?
70. Write a retest conclusion covering scope, evidence, limitations, and next actions.

## 36. Summary

**Retesting** re-verifies **a pentest finding after remediation or mitigation** to confirm whether the root cause and critical in-scope exploit paths were genuinely resolved. Trustworthy retesting begins with the **original security requirement/threat scenario**, enforces **Rules of Engagement**, verifies **artifacts/configs/test identities and preconditions**, applies appropriate **positive, negative, boundary, bypass, failure, and regression tests**, retains **actual evidence**, and states limitations.

Maintain strict distinctions:

- **Not reproducible** does not automatically equal **verified fixed**.
- **Mitigation or exception** does not equal **root cause fixed**.
- **Staging retest PASS** does not automatically equal **production fixed**.
- **403/404** proves nothing if resource/identity preconditions failed.
- **Merged PRs, green scanners, or bumped versions** do not prove control effectiveness.
- **Blocked/not run retests** are neither PASS nor FAIL of the security property.
- **Partial rollouts, bypass paths, or regressions** require distinct findings and actions.
- **An in-scope conclusion** never proves system-wide safety.

In **SECURITY_SECURITY_ASSURANCE**, retesting delivers value when preserving **traceability from risk/threat → finding → security control/remediation → test requirement → executed outcome → deployment identity → verified closure or residual-risk decision**. Conclusions must stay transparent about **exact assets, versions, environments, roles/tenants, methods, evidence, confidence, and exclusions**, paired with reassessment triggers whenever production rollbacks, dependencies, policies, threats, or architectures shift.
