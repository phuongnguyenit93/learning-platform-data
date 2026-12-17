# Verifying Closure Criteria, Detecting Recurrence, and Checking Unintended Effects

In a DevSecOps workflow, **editing one line of code does not mean a vulnerability is completely remediated**, and a scanner stopping alerts **does not by itself prove a finding can be closed**. The patch may remain undeployed; scan rules may have been disabled; alternate exploit paths may still exist; or the patch may break legitimate features, leak data through secondary paths, or degrade availability.

The lesson **"Verifying Closure Criteria, Detecting Recurrence, and Checking Unintended Effects"** belongs to the **Remediation and Verification** chapter of the **DEVSECOPS_SAST_DAST** module. The module aims to distinguish **SAST** (source/dataflow analysis) from **DAST** (observing running apps), choose suitable techniques, triage false positives, and integrate checks into **CI/CD** with **Semgrep, CodeQL, and OWASP ZAP**. At this stage, the tester's job is **proving risk was resolved across the right scope**, not merely moving a ticket to Done.

Exercises use synthetic data, authorized environments, small requests, and regression checks. Destructive exploitation, out-of-scope scanning, or real user credentials are never required.

> **Core principle:** A finding should transition to **Verified Closed** only when you know **the root cause was fixed**, **the fix exists in the actually deployed artifact**, **tests prove the old flawed path is blocked**, **legitimate features and critical invariants stay intact**, and **evidence suffices for later re-verification**.

## Learning Objectives

After this lesson, you can:

1. Distinguish `Fix Implemented`, `Deployed`, `Mitigated`, `Verified Closed`, `False Positive`, `Not Applicable`, `Risk Accepted`, and `Reopened`.
2. Establish **closure criteria** per finding type, covering root-cause evidence, full entry-point coverage, positive/negative tests, and artifact provenance.
3. Build **test oracles** verifying a flaw is gone without confusing HTTP status or alert counts with security.
4. Combine **Semgrep, CodeQL, ZAP, integration tests, and manual review** to verify changes across source and runtime.
5. Detect **recurrence** via merges/backports, rule suppressions, environment config drift, dependency updates, new features, or route bypasses.
6. Use **fingerprints, baselines, regression suites, and release gates** without "losing" findings on line-number or rule shifts.
7. Check **unintended effects** of patches across authorization, UI, API contracts, data integrity, performance, queues, sessions, and resilience.
8. Establish **rollbacks, canaries, monitoring, ownership, and finding reopen triggers**.
9. Honestly triage scan errors, empty results, false positives, and insufficient evidence.
10. Write closure records clear enough for another engineer to reproduce verification on the exact deployed build.

## 1. How "Fixed" and "Closed" Differ

Consider a **BOLA/IDOR** flaw: buyer A can call `GET /api/orders/B2` and read buyer B's order. A developer replaces `findById(id)` with an owner-filtered repository method. That code change is necessary, yet many questions remain:

- Does `/api/orders/{id}` invoke the new method or the old one?
- Do `GET /api/orders/export` or GraphQL `order(id:)` still have unscoped read paths?
- Is the fix inside the running **image**, or only on a branch?
- Did A/B tests use valid sessions and real fixtures?
- Did `403` come from authorization, or from missing CSRF/tokens **never reaching the service**?
- Can user A still view their own A1?
- Does B2 data appear in caches, logs, error messages, or secondary responses?
- Do staging tenant/role configs match production flows requiring protection?

Work should be called **verified remediated** only with evidence answering the essential questions.

### 1.1. Remediation State Chain

```mermaid
flowchart TD
    A["Finding detected"] --> B["Triage: confirmed / FP / NA / inconclusive"]
    B --> C["Root cause + affected scope"]
    C --> D["Fix implemented"]
    D --> E["Review + SAST / integration regressions"]
    E --> F["Build and deploy exact artifact"]
    F --> G["DAST / runtime retest + side-effect checks"]
    G --> H{"All closure gates passed?"}
    H -- "Not yet" --> I["OPEN / INCOMPLETE / MITIGATED"]
    H -- "Passed" --> J["VERIFIED_CLOSED + evidence"]
    J --> K["Monitor for recurrence"]
    K -- "Evidence of regression" --> L["REOPENED + incident/risk triage"]
    L --> C
```

This is a reference flow. For actively exploited vulnerabilities, **containment** and incident response may run in parallel before full review completes.

### 1.2. Statuses That Must Not Be Merged

| Status | Meaning | Means finding is gone? |
| --- | --- | --- |
| **OPEN** | Issue recorded, not yet resolved | No |
| **FIX_IN_PROGRESS** | Work underway, insufficient evidence | No |
| **FIX_IMPLEMENTED** | Code/config changed in a revision | Not yet; may be undeployed |
| **DEPLOYED_PENDING_VERIFY** | Artifact containing patch deployed | Not yet; needs retest |
| **MITIGATED** | Exploit path reduced via temporary control | Not necessarily |
| **VERIFIED_CLOSED** | Closure criteria met for approved scope | Evidenced for that scope |
| **FALSE_POSITIVE** | Scanner claim/interpretation proven wrong by evidence | Flaw absent as described in reviewed context |
| **NOT_APPLICABLE** | Applicability conditions do not hold on this asset/artifact | No patch needed on this asset once proven |
| **RISK_ACCEPTED** | Authorized party accepts remaining risk with time limit | **No**, weakness may still exist |
| **INCONCLUSIVE** | Insufficient evidence to confirm or refute | No |
| **REOPENED** | Flaw path returned or fix found incomplete | No |

Some ticketing systems have fewer states. Equivalent mappings work, yet reporting must **preserve the difference between "mitigated" and "patched/verified."**

## 2. Six Gates Before Closing a Finding

A pragmatic model uses six independent gates:

| Gate | Question | Minimum evidence |
| --- | --- | --- |
| **G1 — Identity** | Which exact finding, root cause, and asset? | ID, CWE/CVE if applicable, service, route/file, owner |
| **G2 — Scope** | Have all related entry points and variants been listed? | Endpoint, resolver, caller, environment inventory |
| **G3 — Remediation** | Does the fix eliminate the root cause or just mask symptoms? | Diff, review, tests on sink/policy boundary |
| **G4 — Deployment** | Is the fix inside the runtime artifact of the right environment? | Commit, image digest, deployment ID, config revision |
| **G5 — Verification** | Is the old flawed path blocked within authorized scope? | Positive/negative tests, right SAST/DAST, zero scanner errors |
| **G6 — Non-regression** | Do legitimate features and other invariants stay intact? | Permission, data, API contract, performance, side-effect tests |

**Never skip G4**: clean code on a PR while production runs an old image is **unverified**. **Never skip G6**: fixing BOLA by blocking all requests stops data leaks yet breaks valid functionality.

### 2.1. "Sufficiently Tested" Depends on Declared Scope

If tests verified only `GET /api/orders/{id}` for buyer roles on staging:
- State **Verified for GET buyer object-read on staging image X**.
- Do not claim **the entire authorization subsystem is secure** without testing export, update, admin, or GraphQL.
- If initial closure criteria required all service entry points, test those paths before closing.

A sound conclusion states **scope, conditions, versions, and limits** explicitly.

### 2.2. Unknown Does Not Equal Pass

If you do not yet know:
- Which routes call the same service?
- Which feature flags are enabled?
- Whether data migrations ran?
- Whether scanners ran the right rules?
- Whether staging shares gateway policies?

Mark **unknown/gap** and assign an owner, rather than leaving blanks and assuming pass.

## 3. Classifying Root Cause Before Choosing Fixes

Fixing only **symptoms** can silence scanners while vulnerabilities remain.

| Flaw class | Detected symptom | Insufficient symptom fix | Sustainable fix direction |
|---|---|---|---|
| **SQL injection** | String-concatenated input in query | Block one input character | Parameterized queries and allowlist dynamic identifiers/sorts |
| **XSS** | Untrusted text in HTML sink | Escape one endpoint only | Contextual encoding/safe DOM APIs and check sibling sinks |
| **BOLA/IDOR** | `findById` returns unowned object | Block one specific ID | Repository/service query scoping by principal/tenant |
| **BFLA** | Admin endpoint checks login only | Hide admin button on frontend | Enforce permissions at service/method/endpoint |
| **SSRF** | Server fetches client-sent URL | Blacklist one hostname | URL policies, egress controls, redirect/DNS validation, timeouts |
| **Secret exposure** | Hardcoded token in repo | Delete one line in current file | Rotate/revoke secret, scrub history/artifacts per policy, use secret manager |
| **Cookie config** | Session cookie missing `Secure`/`HttpOnly` | Edit local config | Verify `Set-Cookie` behind TLS proxies in real runtime |
| **Resource abuse** | API allows unbounded queries | Return 429 after spawning costly work | Validate/quota before costly work, deadlines, and cleanup |
| **Vulnerable dependency** | CVE in used package | Bump manifest only | Update lockfile/build/real image and verify active version |

### 3.1. "Changing the Error Message" Is Not Remediation

Suppose an API has SQL injection and exposes SQL errors. Changing the exception handler to `HTTP 500: Internal Error` makes DAST **miss the old signature**, yet the backend still executes unsafe data. **Source→sink paths and real impact** must be inspected, not just UI/responses.

### 3.2. "Disabling the Rule" Is Not Remediation

Likewise, Semgrep/CodeQL stop reporting when:
- Rules are disabled.
- Source is excluded.
- CodeQL database builds skip modules.
- Baselines suppress findings.
- Report adapters fail.

These are **scan integrity** failures, not proof of vulnerability remediation.

## 4. Writing Closure Criteria During Triage

Every finding needs a **verification oracle** before coding fixes. An oracle is **a rule separating right behavior from wrong**, rather than merely "green scanner."

### 4.1. Example: BOLA in an Order API

**Finding:** user A can read user B's order B2.

**Concrete closure criteria:**

1. `buyer-a` reads `order-a` cleanly per policy.
2. `buyer-b` reads `order-b` cleanly.
3. `buyer-a` cannot read `order-b`, response contains zero B data.
4. Unauthenticated users are rejected per auth contract.
5. List/export/GraphQL/update/delete paths sharing the object enforce permissions if inside finding scope.
6. Denied requests never write unauthorized B data to logs/queues/caches.
7. Subsequent valid requests still work after negative tests.
8. Tests run on the artifact containing the fix without auth/CSRF/session noise.
9. CI regression tests and runtime retest evidence exist.
10. Related findings are linked and not hidden by old suppressions.

**A single HTTP 403 does not meet all ten criteria.** 403 could stem from an expired token, never reaching authorization.

### 4.2. Example: Reflected XSS

Closure criteria may include:
- **Harmless** test payload renders as encoded text or is omitted.
- No remaining path reaches browser execution contexts across supported browsers.
- Similar sinks reviewed: HTML, attributes, URLs, JavaScript, DOM.
- Legitimate input and display features continue working.
- Regression tests cover special inputs and multiple templates/render paths.
- CSP/Trusted Types, if used, act as added layers without replacing context-safe output handling.
- DAST checks browser behavior per test plan rather than merely watching alerts disappear.

### 4.3. Example: Dependency With CVE

Closure criteria:
- Inventory confirms affected component inside exact artifact.
- Fixed version or vendor-recommended remediation exists.
- Real dependency tree/lockfile/build removes the affected version from target deployments.
- Compatibility tests pass for legitimate behaviors.
- No second copy/shaded jar/old runtime image retains the flawed version.
- New deployment carries exact digest.
- SCA/SAST and runtime inventories confirm within scope.
- If mitigating rather than patching: record **Mitigated**, never **Patched**.

## 5. Building Oracles With Positive and Negative Controls

A valuable test proves **the fix blocks dangerous behavior** while preserving **legitimate behavior**.

| Control type | Question | Example |
|---|---|---|
| **Positive control** | Can legitimate users still do their work? | Buyer A views order A1 |
| **Negative security control** | Is the old exploit path blocked? | Buyer A cannot view order B2 |
| **Boundary control** | Are boundary limits enforced accurately? | `pageSize=20` allowed, `pageSize=21` handled per policy |
| **State/side-effect control** | Did denied requests leave traces/changes? | Zero DB updates, queue jobs, emails, cache writes |
| **Recovery control** | After denial, does the system remain healthy? | Next valid request still succeeds |
| **Cross-entrypoint control** | Are alternate paths to the same logic protected? | REST and GraphQL enforce the same permission guard |
| **Deployment control** | Do tests hit the exact patched build? | Image digest and config revision match |

### 5.1. Do Not Turn "All Requests Return 403" Into a Pass

Suppose a fix adds `denyAll()` across `/api/orders/**`. Negative test A→B2 definitely gets blocked, yet A→A1 also gets blocked. **That is a functional regression**, not an acceptable closure state.

### 5.2. Do Not Let Missing-CSRF Tests Masquerade as BOLA Checks

A POST getting `403` due to a missing CSRF token **never reached** service permission checks. Separate into:
- Positive POST control with valid CSRF token.
- Negative authorization test with unprivileged principal yet valid CSRF/session.
- Dedicated CSRF negative test with missing/invalid token.

Different test objectives require **independent oracles**.

## 6. Closure Evidence: Minimal Yet Re-Verifiable

A closure record should include:

| Component | What to preserve |
|---|---|
| **Finding identity** | ID, title, CWE/CVE if applicable, initial severity/priority |
| **Root cause** | Source→sink path, missing policy, affected routes/operations |
| **Fix evidence** | PR/commit, diff, review, and remediation summary |
| **Affected versions** | Before and after releases, image digests, config revisions |
| **Test oracle** | Expected behavior of positive/negative cases |
| **Test execution** | CI runs, scanner versions, test suites, environments, account aliases |
| **SAST evidence** | Rule/query coverage, analyzed paths/modules, errors |
| **DAST evidence** | Host/route/method/principal, sanitized requests/responses |
| **Functional regression** | Legitimate features still working |
| **Side-effect verification** | DB/queue/email/cache/job/latency checks per scope |
| **Limitations** | Untested entry points, roles, or environments |
| **Decision** | Closed/Mitigated/Accepted/Incomplete, owner, reviewer, timestamp |
| **Reopen criteria** | Signals triggering reopening |
| **Retention** | Secure storage location and retention period |

**Never** store real bearer tokens, session cookies, passwords, PII, or unredacted raw HARs. Use aliases/fixtures and redacted reports.

### 6.1. Difference Between Assertions and Evidence

- `"Permissions fixed"` is an **assertion**.
- `"OrderService.findByIdAndTenantId(...), PR #..., MockMvc test A→B2 denied, DB query count bounded, staging image sha256:... retested"` is **verifiable evidence**.

Screenshots are not mandatory for every finding; provenance-backed test outputs and source reviews are often more reliable than contextless screenshots.

## 7. Provenance: Right Commit Is Not Enough—It Must Be the Running Artifact

A system can suffer mismatches:
- Fix merged to `main` while production runs an old hotfix branch.
- CI SAST scans commit B while CodeQL database still holds commit A.
- ZAP tests staging image A while the fix sits in image B.
- Production gateway config edited directly without changing source.
- Feature flags differ between staging and production.
- Multi-region deployments fall out of sync.
- Blue/green serves traffic from two images concurrently.

### 7.1. Verification Chain

```mermaid
flowchart LR
    C["Fix commit"] --> B["Build artifact + SBOM"]
    B --> D["Image digest / deploy manifest"]
    D --> S["Running staging revision"]
    D --> P["Production / region revision"]
    S --> T["Runtime retest"]
    P --> M["Scoped runtime verification / monitoring"]
```

Every link needs connecting evidence. **Mutable image tags like `latest` are insufficient** to confirm a deployment carries a fix; use immutable image digests/deployment metadata where available.

### 7.2. Scoped Conclusions Per Environment

If retesting occurred only in staging:
- Record **Verified in staging**.
- Claim verified in production only with appropriate runtime verification or deployment attestation and policy-approved controls.
- Where production active testing is prohibited, combine **deployment attestation + monitoring + approved low-impact checks**, and document limitations.

Never claim production passed DAST retesting based solely on source or staging tests.

## 8. Scope Verification: One Root Cause Often Has Many Entry Points

A service permission flaw can be invoked from:
- REST controllers.
- GraphQL resolvers.
- Internal admin interfaces.
- Background jobs running under service accounts.
- Batch exports.
- WebSocket endpoints or event consumers.

Fixing **one controller** may clear ZAP alerts on the old URL while leaving other callers vulnerable.

### 8.1. Entry-Point Checklist

- Which HTTP methods exist: GET, POST, PATCH, PUT, DELETE, HEAD?
- Does the route live on public APIs, admin APIs, or partner gateways?
- Are there multiple security filter chains or method security annotations?
- Are there GraphQL queries/mutations/field resolvers?
- Are there export/bulk operations accepting lists of object IDs?
- Do async workers/event consumers invoke the same service?
- Do read replicas/caches/materialized views provide alternate read paths?
- Do certain tenants or subdomains have different configs?
- Do API versions `v1` and `v2` run side by side?
- Are there legacy endpoints or rarely enabled feature flags?

A passing result applies strictly to **paths tested against closure criteria**. Place everything else into inventory and risk review.

## 9. Spring Boot Example: Fixing Authorization in Services and Repositories

Suppose the legacy flaw occurred because the controller passed `id` to a service calling repository `findById(id)` without owner checks.

### 9.1. Pattern Needing Review

```java
// Weak-point illustration only: never use in production.
@GetMapping("/api/orders/{id}")
public OrderDto getOrder(@PathVariable UUID id) {
    return orderService.getOrderById(id);
}

// Legacy example service loading strictly by ID:
public OrderDto getOrderById(UUID id) {
    return repository.findById(id)
        .map(mapper::toDto)
        .orElseThrow(NotFoundException::new);
}
```

If any logged-in user can request another user's `id`, this is **BOLA**. Hard-to-guess UUIDs **do not replace authorization**.

### 9.2. Principal/Tenant-Scoped Remediation Pattern

```java
public interface OrderRepository extends JpaRepository<Order, UUID> {
    Optional<Order> findByIdAndTenantIdAndOwnerId(
        UUID id,
        UUID tenantId,
        UUID ownerId
    );
}

@Service
@RequiredArgsConstructor
public class OrderQueryService {
    private final OrderRepository orders;
    private final OrderMapper mapper;

    @Transactional(readOnly = true)
    public OrderDto getOrder(UUID orderId, SessionPrincipal principal) {
        // principal must originate from a trusted authentication context;
        // never take arbitrary owner/tenant from request bodies.
        return orders.findByIdAndTenantIdAndOwnerId(
                orderId,
                principal.tenantId(),
                principal.userId()
            )
            .map(mapper::toDto)
            .orElseThrow(NotFoundException::new);
    }
}
```

This illustrates Spring Data JPA style. `SessionPrincipal`, `OrderMapper`, `NotFoundException`, and auth mappings depend on the application. In production:
- Verify the principal holds valid membership in the tenant.
- Check function permissions at endpoint/service layers.
- Ensure admin/support roles keep legitimate authorized branches without accidentally wiping valid rights.
- On update/delete/bulk, **verify permissions before side effects**.
- Ensure every route uses the new service instead of leaving unscoped `findById` paths active.
- Never assume `@Transactional` or `@PreAuthorize` alone prevents BOLA if checking login only.

### 9.3. Why "Repository Has an Owner Filter" Still Isn't Enough

If another controller calls `repository.findById()` directly, bypasses persist. You must:
1. Find all callers via code review/SAST.
2. Test every in-scope entry point.
3. Reduce unsafe path exposure through service architecture.
4. Add database row-level policies as defense in depth where suitable, without substituting for business authorization.
5. Check caches and export/report paths.

## 10. Spring MockMvc Tests: Positive, Negative, and Side-Effect Free

Authorization test suites need **real A/B fixtures in the test DB** and matching authentication contexts. Pseudocode close to Spring Security Test—adapt to project schemas and setup:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderAuthorizationRegressionTest {
    @Autowired MockMvc mvc;
    @Autowired OrderRepository orders;

    // Synthetic fixtures created in @BeforeEach or test data builders.
    // orderA belongs to buyerA in tenantA; orderB to buyerB/tenantB.
    UUID orderA;
    UUID orderB;

    @Test
    @WithMockUser(username = "buyerA", roles = "BUYER")
    void buyerCanReadOwnOrder() throws Exception {
        // Test auth principal adapter must map buyerA
        // to the fixture's exact userId/tenantId.
        mvc.perform(get("/api/orders/{id}", orderA))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(orderA.toString()));
    }

    @Test
    @WithMockUser(username = "buyerA", roles = "BUYER")
    void buyerCannotReadOtherTenantsOrder() throws Exception {
        mvc.perform(get("/api/orders/{id}", orderB))
            // 403 or 404 per API contract, not either/or
            // in one environment; assert the specific contract code.
            .andExpect(status().isNotFound());

        // Test record remains unaltered.
        assertThat(orders.findById(orderB)).isPresent();
    }
}
```

**Do not treat snippets as runnable tests**: execution needs imports, fixture setup, accurate principal adapters, transaction handling, and DTO contracts. `@WithMockUser` mocks username/authorities only; if code reads JWT claims or custom principals, supply matching fixtures. **A 404 test proves nothing about authorization** if `orderB` doesn't exist; prove existence via buyerB positive controls or direct repository checks.

### 10.1. Adding Update Tests When Side Effects Exist

For `PATCH /api/orders/{id}`:
- Buyer A can update allowed fields on A1.
- Buyer A cannot update B2.
- CSRF/JWT configured per app contract to avoid interference.
- After denied requests, DB record B2 **stays unchanged**.
- Queue/audit events/emails **suffer no unauthorized side effects**.
- Sensitive fields resist mass assignment.
- Use DTOs/validation and verify business state, not status alone.

### 10.2. Retest Targets and Coverage Scope

| Scenario | Principal | Object | Expected |
| --- | --- | --- | --- |
| R1 | Buyer A | Order A1 | Allow |
| R2 | Buyer B | Order B2 | Allow |
| R3 | Buyer A | Order B2 | Deny, zero B2 leaked |
| R4 | Buyer B | Order A1 | Deny, zero A1 leaked |
| R5 | Anonymous | Order A1 | Auth block per contract |
| R6 | Authorized Support | Assigned order | Allow per policy |
| R7 | Out-of-scope Support | Unassigned order | Deny |
| R8 | Buyer A | List/export | Zero B2 leaked |
| R9 | Buyer A | PATCH/DELETE B2 | Zero side effects |
| R10 | Buyer A | Valid request after errors | System still functional |

Massive fixture generation or real user data is unnecessary. Small, clearly related fixtures usually suffice for authorization regressions.

## 11. Verifying SQL Injection: Beyond Disappearing SQL Errors

Suppose CodeQL/Semgrep detects input concatenated into SQL. Proper fixes use parameterized queries:

```java
// Illustrative weakness:
String sql = "SELECT * FROM orders WHERE customer_id = '" + customerId + "'";

// Better pattern using bind parameter:
String sql = "SELECT * FROM orders WHERE customer_id = ?";
jdbcTemplate.query(sql, rowMapper, customerId);
```

Check further:
- `customerId` has the right type and principal scope.
- Non-bindable parts like `ORDER BY` identifiers use **allowlists**.
- Were other methods using the same query builder updated?
- Are queries still concatenated on any alternate path?
- Do normal data queries and valid special characters still work?
- Were any significant query-plan/latency regressions introduced?
- Did SAST rules/queries scan exact source and stop matching the old path; DAST uses strictly **non-destructive** requests if needed.
- Never substitute "response shows no DB error" for source/sink verification.

**One injection test does not prove all SQL inputs are safe**; restrict conclusions to verified paths and expand coverage as needed.

## 12. Verifying XSS: Fixing Sinks While Preserving Display Features

Dangerous frontend pattern:

```javascript
// Risk illustration only: never use with untrusted data.
output.innerHTML = userProvidedText;
```

If business logic only renders text, a safer approach:

```javascript
output.textContent = userProvidedText;
```

However, not all content is plain text; rich-text editors require policy-based sanitization and per-context handling.

### 12.1. XSS Closure Criteria

- Data flow from untrusted source to sink fixed for the exact context.
- No equivalent DOM sinks remain in shared components.
- Browser tests confirm **harmless** test inputs never run as scripts.
- Normal content and Unicode/HTML special characters render cleanly.
- CSP was not disabled to "fix compatibility."
- All in-scope browsers/routes inspected.
- No malicious test code stored in real data or dangerous public payloads used.
- Flaw origin and regression tests archived to prevent recurrence.

### 12.2. Common False Positive

ZAP reports reflected input, yet the response is JSON with `Content-Type: application/json` and the client never puts it into an HTML sink. Inspect the consuming context before concluding; **never assume all JSON reflection is inherently safe**, because client scripts might still render unsafely.

## 13. Verifying Secret Exposure Fixes: Deleting Strings Is Not Enough

A committed token may persist in:
- Git history.
- Build artifacts.
- Image layers.
- Logs/traces.
- CI caches.
- Legacy deployment configs.
- Developer machines or log aggregators.

Minimum closure criteria for secret exposure:
1. Confirm whether the secret is real, its permission scope, and where it is used.
2. **Revoke/rotate** the credential per runbook.
3. Migrate to secure provisioning (secret managers/workload identities) where suitable.
4. Remove the value from current source and block future commits.
5. Audit history/artifacts/logs under retention/redaction policies; coordinate history rewrites carefully to avoid breaking teams.
6. Verify the old credential no longer works using **authorized admin/telemetry mechanisms**, without attempting unauthorized exploitation.
7. Deploy the new secret and confirm legitimate functionality.
8. Enable and run scoped SAST/secret scanning; ensure logs do not leak new credentials.
9. Monitoring shows zero ongoing anomalous usage within checked scope.

**Deleting a line in a PR cannot close a credential-leak incident** while the old credential stays active.

## 14. Verifying Session/Cookie/Authentication Fixes

Cookie issues require checking **runtime headers and browser behavior**. Example:

```http
Set-Cookie: __Host-session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
```

If the finding was a session cookie missing `HttpOnly`:
- Inspect real login/renewal `Set-Cookie` headers.
- Separate session cookies from theme/CSRF preference cookies.
- Confirm browsers accept the cookie.
- Test `document.cookie` on the page cannot read the session cookie.
- Confirm login, logout, and SSO callbacks continue working.
- Check proxies/TLS termination and environment profiles.
- Never conclude XSS is solved just because HttpOnly is present.
- Never put real session IDs in reports.

If the finding was CSRF:
- Prove state-changing requests missing/with invalid CSRF tokens are blocked.
- Prove valid requests with right CSRF tokens succeed.
- Verify browser same-site/cross-site flows if relevant.
- Never assume `SameSite=Lax` automatically replaces CSRF policies.

## 15. DAST/ZAP: Re-Checking Runtime While Knowing What Scanners Tested

**OWASP ZAP** inspects responses/headers, passive findings, and controlled requests; active rules vary by setup. Yet a **0-alert ZAP report** proves nothing if:
- Scanners crawled public pages only.
- Auth failed or sessions expired.
- Routes redirected to login.
- Required rules were disabled.
- Passive scan queues hadn't drained.
- Operations lacked the right roles/objects.
- Staging still ran an old image.
- Reports showed new alerts only, hiding baseline/accepted alerts.
- Scans errored out or pipelines misparsed reports.

### 15.1. Authorized Staging Retest Workflow via ZAP

1. Lock finding ID, route/method, expected behavior, and approved scope.
2. Confirm staging **image digest/commit** contains the fix.
3. Verify test principals hold right roles/tenants via healthchecks like `/api/me`.
4. Send a **positive control** request to the exact handler.
5. Send small negative requests per approved scenarios without destructive payloads.
6. Inspect `HTTP status, response body, redirects, auth state`.
7. For state changes, compare before/after data or use instrumentation/fake dependencies.
8. Record scanner policy and completion status rather than comparing alert counts abstractly.
9. Clean up test sessions/fixtures and redact tokens/cookies from artifacts.
10. Conclude **strictly within executed scope**, never claiming whole services are vulnerability-free.

### 15.2. Safe Baseline Example Cannot Replace Targeted Retests

```bash
# Illustrative: use only on authorized staging with a valid scan plan.
zap-baseline.py \
  -t https://staging.example.test \
  -J zap-remediation-baseline.json
```

Baseline/passive scans help catch cookie/header regressions yet **never verify BOLA, business logic, or DB side effects automatically**. Authorization findings require **API regression/manual tests** with test accounts and ownership oracles.

### 15.3. Avoiding Retest Side Effects

If routes involve payments, bulk deletes, exports, emails, or outbound calls, prefer:
- Local/integration tests with mocks.
- Dedicated staging with fake queues and sandboxed dependencies.
- Low request counts, concurrency = 1, no auto-retries.
- Explicit owner, stop conditions, and cleanup.
- Never active-scan routes causing unauthorized side effects.

**Closing a security finding is never worth an availability outage or data corruption.**

## 16. Semgrep: Confirming Rules Still Execute Post-Fix

Suppose Semgrep flagged `secure: false` cookie issuance or unsafe input handling. Post-fix:
- Old paths no longer match.
- Confirm **rule configs and source roots** remain accurate.
- Rules were not disabled/ignored.
- Files did not move outside scan scope.
- Parsers did not skip files on new syntax.
- CI reads the current run's outputs.
- Team-managed rules pass positive fixtures proving they still catch flaws.

### 16.1. Heuristic JavaScript Semgrep Rule Example

```yaml
rules:
  - id: training.node.review-http-only-disabled
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Cookie has httpOnly:false. Verify whether it carries credentials
      or sensitive data and whether it reaches runtime.
    metadata:
      category: security
      cwe: ["CWE-1004"]
    pattern: res.cookie($NAME, $VALUE, {httpOnly: false, ...})
```

This is purely a **heuristic** rule:
- May miss wrappers, aliases, or dynamically constructed configs.
- May flag theme/CSRF cookies JS legitimately needs to read.
- Cannot know whether the route runs in production.
- Does not replace runtime `Set-Cookie` verification.
- Must test syntax/semantics against real Semgrep versions and positive/negative fixtures.

### 16.2. Reference Command

```bash
semgrep scan \
  --config security/cookie-review.yml \
  --json --output semgrep-retest.json .
```

A meaningful **0 findings** requires knowing:
- Were target JS/TS files scanned?
- Was the rule ID loaded?
- Were there zero parse/config errors?
- Did the rule match positive fixtures?
- Did any suppression or baseline hide results?
- Was the scan bound to the exact commit?

"Fixed because Semgrep is green" is insufficient if those answers are missing.

## 17. CodeQL: Checking Source→Sink Paths and Exact Database Versions

CodeQL checks **dataflow, taint tracking, and authorization patterns** per query packs and library models, yet cannot inherently know all business logic or runtime feature flags.

### 17.1. CodeQL Retest Workflow

1. Check out the exact fix revision.
2. Create or refresh the database per valid workflow; confirm build/extraction.
3. Verify critical modules exist inside the database.
4. Run query suites relevant to the finding, not just generic quality rules.
5. Inspect SARIF findings, code flows, and query failures.
6. Compare findings against root cause; zero matches do not replace code review.
7. Cross-check against query positive controls if applicable.
8. Record database/query pack/commit and modeling limits.
9. Combine with integration/DAST when runtime verification is needed.

CLI reference for Java/Kotlin projects with matching builds:

```bash
codeql database create ./codeql-retest-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-retest-db codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-retest.sarif
```

**Commands are reference only** and were not executed during authoring. Specific query packs may not cover the flaw class being verified; **empty reports alone** never prove remediation.

### 17.2. Inspecting SARIF Instead of Checking Only `results: []`

A SARIF run might look like:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleAnalyzer",
          "rules": [{"id": "example/security-check"}]
        }
      },
      "invocations": [
        {"executionSuccessful": true}
      ],
      "results": []
    }
  ]
}
```

Illustrative structure only. Verify further:
- Does `runs` match the right tool and commit?
- Did `invocations` report any errors if supported by the exporter?
- Did query/extraction logs show failures or partial runs?
- Did input/module coverage match expectations?
- Did target rules/queries actually execute?
- Were any findings filtered or suppressed?
- Do results match the exact deployed artifact?

**Empty SARIF from a module-missing database is a coverage gap**, not a pass.

## 18. When Scanners "Stop Finding" Because Analysis Broke

Many failures produce fake zeroes:

| Symptom | Indicator | Decision |
| --- | --- | --- |
| Wrong Semgrep config path | 0 rules / 0 scanned files | **ANALYSIS_INCOMPLETE** |
| CodeQL extraction missing module | Database exists yet omits vulnerable service | **PARTIAL_COVERAGE** |
| ZAP sees login only | Mostly 302/401 instead of real handlers | **AUTH_COVERAGE_GAP** |
| Scanner timeout | Partial report or killed job | **SCANNER_ERROR/PARTIAL** |
| Report from wrong revision | Stale artifact timestamp/run ID | **ARTIFACT_MISMATCH** |
| Rule disabled/suppressed | 0 visible findings, raw non-zero | **REPORT_FILTERED** |
| DAST gets 403 due to missing CSRF | Cannot evaluate authorization logic | **INCONCLUSIVE** |
| Source files ignored | Rules no longer see files | **NO_COVERAGE** |
| API moved to new route | Scanner still hits old URL | **TARGET_DRIFT** |
| Rule version changed ID | Fingerprints fail to match | **RECONCILE_RULE_MAPPING** |

Never move any of these to `Verified Closed`. If an incomplete scan still outputs findings, those findings **still require triage**.

## 19. Detecting Recurrence: Forms of Regression

**Reappearance/regression** is not just a developer rewriting the exact same buggy line. Weaknesses return in many ways:

1. **Source regression:** merges/backports reintroduce old logic.
2. **Route regression:** new endpoints invoke service paths missing guards.
3. **Authorization policy drift:** roles or tenant checks change.
4. **Config drift:** production profiles drop TLS/cookie/CORS/CSRF flags.
5. **Dependency drift:** lockfile updates/reverts bring back CVEs.
6. **Image drift:** one region/replica stays on an unpatched image.
7. **Feature flag change:** re-enabling previously disabled functionality.
8. **Gateway bypass:** new ingress routes around WAF/rate/auth rules.
9. **Test drift:** regression tests get skipped or test data turns stale.
10. **Rule drift:** Semgrep/CodeQL queries change or get disabled.
11. **Coverage drift:** scanners inspect fewer source/API operations than baseline.
12. **Data drift:** large volumes/new tenants alter code paths and side effects.
13. **Schema drift:** GraphQL fields/mutations expose paths to old resolvers.
14. **Service refactor:** extracting microservices drops entry-point annotations/filters.
15. **Background paths:** jobs/queues run logic previously called only from controllers.

**Recurrence** can share the old root cause or introduce a new root cause yielding the same weakness class. Classify before reopening or filing new findings.

### 19.1. Data to Preserve for Regression Identification

- Original finding ID and CWE/category.
- Root cause and affected fields/routes/functions.
- Rule/query IDs and versions.
- Code paths and dataflow fingerprints.
- Affected assets/owners and deployment revisions.
- Fix commits/PRs + backported branches.
- Regression test names/IDs.
- Closure evidence.
- Related rule suppressions/exceptions.
- Triggers and thresholds requiring reopening.

A **line number** or **raw scanner alert ID** rarely remains stable across refactors.

## 20. Fingerprints and Deduplication: Avoiding Lost Findings on Line Shifts

Scanners can compute fingerprints from:
- Rule ID.
- File path/region.
- Symbol/function.
- Source/sink flows.
- Surrounding line context.
- Repo/asset identifiers.

Adding 10 lines above a flaw shifts line numbers. Relying solely on `file:line` creates **fake new findings** while marking **old findings gone**.

### 20.1. Practical Fingerprint Model

An internal identifier might combine:
- `service` + `root_cause_category`.
- `entrypoint/operation`.
- `sensitive sink/asset`.
- `rule family` or CWE.
- `code flow stable identifiers` where available.

You don't have to hash everything into one opaque string; storing **the raw fields** lets reviewers compare when fingerprints shift. Tools compute their own fingerprints (such as SARIF fingerprints); **never assume two tools' fingerprints match**.

### 20.2. Reopen or Open a New Finding?

| Situation | Recommended handling |
| --- | --- |
| Same root cause, old route, same behavior returns | **REOPEN** original finding |
| Fix undeployed in one in-scope region | Update/reopen per deployment scope |
| New entry point hitting same shared service bug | Link shared root cause; reopen or file child finding |
| Different root cause, same CWE, different feature | New finding, link as related |
| Rule ID changed while code keeps same bug | Reconcile fingerprints; do not treat as new bug |
| Scanner stopped running so alert vanished | **ANALYSIS_INCOMPLETE**, do not close |
| Proven FP yet rule behavior changed | Re-triage rather than permanently suppressing |
| CVE returns after dependency downgrade | Reopen/remediate workflow and audit all images |

**Deduplication exists to organize work**, not erase evidence or affected scope.

## 21. Baselines, Suppressions, and Exception Expirations

Baselines focus teams on new findings relative to known state, yet can generate **illusory zeroes**.

### 21.1. Three Numbers to Keep Separate

```text
Raw findings from scanner:       12
Already accepted/suppressed:      8
New visible findings:             4
Verified closed this release:     2
Existing open issues:             6
```

A dashboard displaying `new visible findings = 0` never means `raw findings = 0` or `existing open issues = 0`.

### 21.2. Suppression Rules

Valid suppressions require:
- Specific rule/finding ID and narrow scope.
- Rationale and evidence of false positive or compensating controls.
- Approving owner.
- Expiration/review date.
- Reopen triggers when code/routes/exposure change.
- Never apply directory-wide wildcards when one spot needs an exception.
- Never delete regression tests just because an alert was accepted.
- Track suppressed finding counts over time.

**Suppressing is not remediating.** Even when approved for risk acceptance, underlying vulnerability status must stay visible.

## 22. Designing Regression Tests Across Defense Layers

Strong test suites progress from small/cheap to runtime:

| Layer | Goal | Example |
| --- | --- | --- |
| **Unit** | Rules/validators work properly | Permission predicates, input caps, query builders |
| **Integration** | Service + DB/cache/queue behave cleanly | Scoped repository queries, zero side effects |
| **Contract/API** | HTTP methods, statuses, responses/bodies stable | Authz 403/404, data shapes, pagination |
| **SAST** | Old patterns/dataflows gone from source scope | Semgrep, CodeQL |
| **DAST/browser** | Runtime behaves accurately in target deployment | ZAP/header tests, safe API requests |
| **Release smoke** | Exact image/config, core paths healthy | Auth + healthchecks + critical paths |
| **Observability** | Zero signs of unintended side effects | 5xx rates, latency, queues, permission anomalies |
| **Periodic review** | Catch config/dependency/route drift | Full scans, asset inventories, baselines |

### 22.1. Every Bug Needs at Least One Specific Regression Case

If the bug was "buyer A reads B2," a test checking only "anonymous gets 401" **misses the target**. Tests must seed **two principals and two differently owned objects**.

If the bug was "concatenated SQL," a test checking only "API returns 200 on normal input" **is insufficient**. Assert code-level parameterization paths and policy-compliant edge inputs.

### 22.2. Verify Tests Actually Ran

A CI test named `shouldRejectOtherTenant` marked `@Disabled` or excluded by the runner yields zero evidence. Record:
- Test name.
- Runner/report.
- Executed count.
- Pass/fail/skipped.
- Build/commit.
- Fixture/setup success.
- Zero hidden exceptions.

Never treat **0 tests failed** as success when **0 tests executed**.

## 23. Comprehensive Verification Workflow for Authorization Flaws

BOLA/BFLA bugs often recur via code refactors or new endpoints. Suites should span an **operation × role × object × state matrix**:

| Operation | Principal | Object/state | Expected |
| --- | --- | --- | --- |
| `GET /orders/A1` | Buyer A | Owned, ACTIVE | Allow |
| `GET /orders/B2` | Buyer A | Unowned | Deny |
| `PATCH /orders/A1` | Buyer A | Owned, EDITABLE | Allow permitted fields |
| `PATCH /orders/B2` | Buyer A | Unowned | Deny; DB B2 unchanged |
| `DELETE /orders/A1` | Buyer A | Owned yet FINALIZED | Deny if policy forbids |
| `GET /orders/export` | Buyer A | Multiple records | Zero B data |
| `POST /admin/orders/{id}/approve` | Buyer A | Any | Function-level deny |
| Same admin action | Test Admin | Right scope/permissions | Allow |
| GraphQL `order(id:)` | Buyer A | B2 | Deny |
| Background export job | Service identity | Tenant A | Processes tenant A only |

Check **before and after requests** on write operations. HTTP status alone never proves zero side effects.

### 23.1. Response-Related Logic Bugs

- API returns 404 for unauthorized objects while error logs print customer names.
- Denied response bodies still contain sensitive emails/IDs.
- List endpoint omits B2 yet returns `totalCount` including other tenants' rows.
- CSV exports and PDF reports use separate query paths and still leak data.
- Caches return a prior principal's data because keys omit tenant.
- Async jobs enqueue before permission checks return 403.

**These are extra closure criteria** that scanners will not always surface automatically.

## 24. Checking Unintended Effects Post-Patch

Security patches can introduce other risks or break business features. Sound remediation asks both **"is the flaw fixed?"** and **"did we introduce new problems?"**

### 24.1. Impact Categories

| Category | Example | Appropriate verification |
| --- | --- | --- |
| **Functional** | Valid users receive 403/404 | Positive role tests, E2E smoke |
| **Authorization** | Buyer fix accidentally elevates support | Role matrices and cross-tenant tests |
| **Data integrity** | Migration drops owner/tenant references | Counts, constraints, reconciliation on fixtures |
| **API contract** | Response schema/status shifts unexpectedly | Contract tests, client compatibility |
| **Performance** | Scoped query lacks index, latency spikes | Query plans/integration metrics |
| **Availability** | Gateway rule blocks healthchecks/SSO | Healthchecks, 5xx rates, error budgets |
| **Session/auth UX** | SameSite Strict breaks SSO callbacks | Staging browser workflows |
| **Concurrency** | Race fix introduces deadlocks or retries | Small controlled integration tests |
| **Async side effects** | Job enqueued before permission check | Fake queue/transaction tests |
| **Observability** | Hiding errors strips needed log context | Structured logging checks |
| **Privacy** | New error message leaks object IDs/tenants | Error response reviews |
| **Build/dependency** | Library upgrade alters TLS/parser behavior | Build, compatibility, and smoke tests |
| **Deployment** | Config overridden in one region | Deployment manifests + runtime checks |
| **New security regression** | Fixing XSS by disabling CSP | CSP/header tests, browser checks |

### 24.2. Do Not Equate "Side Effect" with "Immediate Rollback"

Some changes **intentionally** tighten behavior: previously allowed policy-violating requests must now fail. That is not a functional bug. Compare against **approved expected behavior**, not just legacy behavior.

Conversely, if valid users cannot log in, pay, or process orders post-fix, assess impact severity and execute rollback plans if warranted.

## 25. API Contracts and Backward Compatibility

A security patch may alter:
- HTTP 200 to 403/404 on unauthorized requests.
- Error body/field names.
- Pagination defaults or caps.
- CORS/cookie behavior.
- Headers requiring CSRF tokens.
- Input validation rules and accepted formats.
- Rate-limit/Retry-After contracts.
- JWT claims/roles.
- GraphQL nullability or schema fields.

### 25.1. Separating Valid Changes from Client Breakage

For example, after fixing BOLA:
- Buyer A reading B2 getting 404 is a **valid change** if policy intentionally masks existence.
- Buyer A reading A1 getting 404 is a **regression**.
- A client previously relying on reading others' orders **against policy** may break; fix the client rather than re-opening the flaw for "compatibility."

### 25.2. Additional Checks Needed

- Consumer-driven contract tests if used by the project.
- E2E login, SSO/cookies, and CSRF.
- SDK/client parsing against new statuses/errors.
- Pagination and empty-result semantics.
- Validations avoiding breaking legacy valid un-migrated data.
- Schema/versioning and deprecation policies.
- Retry semantics for 429/503 responses.

## 26. Performance: A Safe Fix That Is Too Slow Is Still Insufficient

Replacing an unindexed owner-less query with a multi-join query lacking indexes can stall the database. It stops data leaks yet introduces an availability risk.

### 26.1. Controlled Verification

- Measure query counts on small fixtures against baseline.
- Inspect query plans/indexes in authorized environments.
- Confirm bounded pagination on lists/exports.
- Check N+1 queries in new resolvers/services.
- Track staging latency across key business operations.
- Inspect transaction locks and connection pools.
- Maintain timeouts/cancellations.
- Never run stress or load scans on production to "verify a patch."

### 26.2. Performance Gates Do Not Replace Security Gates

A 100 ms patch that leaks data is **insecure**. A patch blocking leaks while causing 100% `503`s for valid users also **fails release criteria**. Keep both acceptance gates separate.

## 27. Checking Migrations, Caches, and Long-Lived State

Not every vulnerability ends once new logic deploys. Stateful systems must examine:

- Legacy records lacking owners/tenants.
- Cached responses leaked before the fix.
- Pre-fix tokens/sessions still valid.
- Queued jobs created under flawed authz.
- Unrebuilt materialized views.
- Object storage holding old exports.
- Emitted outbox/events needing compensation.
- Indexes/constraints/DB policies unapplied across clusters.
- Old mobile clients/SDKs calling legacy contracts.

### 27.1. Data Remediation Plan

When persisted state is impacted:
1. Determine **scope** via authorized logs/snapshots/audits.
2. Prepare migration/backfill scripts with rollbacks.
3. Test on scrubbed synthetic dataset copies.
4. Apply transactions/constraints and idempotency properly.
5. Verify invariants post-migration.
6. Purge caches, revoke sessions/tokens, cancel jobs, or delete artifacts per policy.
7. Monitor during rollout.
8. Never manually edit real data outside approved workflows.

**Closing a code finding** does not mean **historical data consequences** are resolved. Link separate incident/data-remediation tickets where needed.

## 28. Rollouts, Canaries, and Rollbacks

Shipping security fixes quickly still needs guardrails.

### 28.1. Pre-Rollout

- PR reviews and regression tests complete.
- Fix commit, image digest, and runtime configs known.
- DB migration and feature-flag plans ready.
- Customer-facing behavioral shifts identified.
- Dashboards for 4xx/5xx, latency, authz-deny rates, queues, and logs active.
- On-call owner and rollback procedure ready.
- Plan defined for when rollback risks **reopening the vulnerability**.
- Approved containment ready if patch deployment stalls.

### 28.2. Canaries Do Not Replace Full Verification

Partial canary deployments catch operational bugs early, yet:
- Rare routes/tenants may receive zero canary traffic.
- Special roles trigger specific auth branches.
- Old and new images serve concurrently.
- Normal traffic does not test security boundaries.

Combine **targeted regressions + telemetry + artifact consistency**, never relying solely on "canary 5xx looks fine."

### 28.3. Rollbacks Can Restore the Vulnerability

When rolling back to a BOLA-vulnerable image:
- Treat the rollback as a **risk-exposure change**, not mere operational recovery.
- Keep gateway containment/feature toggles active while recovering if needed.
- Notify incident owners and update findings to **OPEN/REOPENED/MITIGATED**.
- Verify which image digests actually serve traffic post-rollback.
- Never leave tickets **Verified Closed** once vulnerable builds re-enter service.

**Security owners and operations owners must decide jointly**, especially during emergencies.

## 29. Detecting Recurrence in CI/CD

Pipelines need two gates:

1. **Analysis Integrity Gate:** Did Semgrep/CodeQL/ZAP/tests run across full scope without errors/partial runs?
2. **Security Regression Gate:** Did old flaws return, acceptance tests fail, or new blocking findings appear?

```mermaid
flowchart TD
    A["PR / dependency / config change"] --> B["Semgrep / CodeQL + unit tests"]
    B --> C{"Scan integrity valid?"}
    C -- "No" --> X["ANALYSIS_INCOMPLETE"]
    C -- "Yes" --> D["Compare findings vs. baseline/fingerprints"]
    D --> E["Run targeted security regression tests"]
    E --> F{"Fix invariants + positive controls pass?"}
    F -- "No" --> Y["REGRESSION: block/triage"]
    F -- "Yes" --> G["Deploy exact image to staging"]
    G --> H["ZAP/passive + safe targeted DAST"]
    H --> I{"Runtime/side effects pass?"}
    I -- "No" --> Y
    I -- "Yes" --> J["Report verified scope + release evidence"]
```

### 29.1. Diff Scans vs. Full Scans Serve Different Needs

- **PR diff scan:** catches new issues in edits; fast, yet misses cross-file context or unchanged flawed code.
- **Full scan:** re-checks module source/dependencies on schedule or release gates.
- **Targeted regressions:** re-verify specific entry points/root causes that previously failed.
- **Runtime DAST:** checks deployed artifacts and policies uninferable from source alone.

**Never take 0 findings in a diff scan** as proof the whole repository is safe.

### 29.2. Rule Updates Can Re-Surface Old Findings

When scanners upgrade or rules change:
- Fingerprints/line numbers may shift.
- Previously missed findings may appear.
- Previously triaged FPs may stop matching exceptions.
- Reconcile against root cause and prior evidence.

Never bulk-reopen or bulk-close solely because rule IDs shifted; review mappings.

## 30. Safe CI Workflow Pseudocode

The following is an **internal specification**, not runnable GitHub Actions/GitLab/ZAP config. Real pipelines must implement each gate with valid tooling and metadata.

```yaml
# Pseudocode - cannot be copied and run directly.
security_remediation_pipeline:
  identity:
    finding_id: "AUTHZ-ORDER-001"
    fix_revision: "record-actual-commit"
    image_digest: "record-build-artifact"
    approved_test_environment: "isolated-staging"

  preflight:
    source_and_target_revision_match: required
    required_rules_loaded: required
    required_modules_extracted: required
    authenticated_test_principals_valid: required
    test_data_fixture_ready: required

  stages:
    - sast_semgrep_and_codeql
    - targeted_unit_and_integration_tests
    - deploy_exact_image_to_staging
    - passive_zap_and_safe_api_retest
    - verify_side_effects_and_operational_health

  integrity_gate:
    scanner_errors: must_be_zero_for_required_checks
    required_files_or_operations: must_be_reached
    report_schema_and_run_id: must_match
    skipped_security_tests: must_be_reviewed

  closure_gate:
    root_cause_fixed: required
    negative_security_tests_pass: required
    positive_functional_tests_pass: required
    unauthorized_side_effects: zero
    affected_entrypoints_reviewed: required
    runtime_revision_verified: required
    remaining_gaps: disclosed
    reviewer_approval: required

  recurrence:
    finding_fingerprints_saved: true
    baseline_suppressions_have_expiry: true
    reappearance_triggers_retriage: true
    rollback_to_vulnerable_image_reopens_finding: true

  report:
    redact_secrets_and_personal_data: true
    status_if_scan_incomplete: "INCONCLUSIVE"
    status_if_fix_not_deployed: "FIX_IMPLEMENTED"
    status_if_all_gates_pass: "VERIFIED_CLOSED"
```

**Note:** If the image is undeployed, the right status is `FIX_IMPLEMENTED` or equivalent, never `DEPLOYED_PENDING_VERIFY`. YAML keys describe policy; real implementations enforce executable checks and exact state mappings.

## 31. Offline Python Model: Classifying Closure Criteria

This example manipulates in-memory data only and **executes no scanners, HTTP requests, databases, or Python during authoring**. It models a policy **refusing auto-closure when scan integrity or deployment proof is missing**.

```python
# training_closure_gate.py -- pure data unit tests, no network.
from dataclasses import dataclass, replace
import unittest


@dataclass(frozen=True)
class Evidence:
    finding_confirmed: bool
    false_positive_verified: bool
    not_applicable_verified: bool
    root_cause_fixed: bool
    reviewed_entrypoints: bool
    build_contains_fix: bool
    deployed_correct_revision: bool
    scanner_completed_required_scope: bool
    negative_security_tests_pass: bool
    positive_functional_tests_pass: bool
    unauthorized_side_effects_absent: bool
    relevant_runtime_retest_pass: bool
    recurrence_detected: bool
    mitigation_only: bool
    remaining_gaps_approved: bool


def classify(e: Evidence) -> str:
    if e.recurrence_detected:
        return "REOPENED"

    if e.false_positive_verified:
        return "FALSE_POSITIVE_VERIFIED"

    if e.not_applicable_verified:
        return "NOT_APPLICABLE_VERIFIED"

    if not e.finding_confirmed:
        return "NEEDS_TRIAGE"

    if e.mitigation_only:
        return "MITIGATED_NOT_CLOSED"

    if not e.root_cause_fixed or not e.reviewed_entrypoints:
        return "FIX_INCOMPLETE"

    if not e.build_contains_fix:
        return "FIX_NOT_IN_BUILD"

    if not e.deployed_correct_revision:
        return "DEPLOYMENT_UNVERIFIED"

    if not e.scanner_completed_required_scope:
        return "ANALYSIS_INCOMPLETE"

    if not e.negative_security_tests_pass:
        return "SECURITY_RETEST_FAILED"

    if not e.positive_functional_tests_pass:
        return "FUNCTIONAL_REGRESSION"

    if not e.unauthorized_side_effects_absent:
        return "SIDE_EFFECT_REGRESSION"

    if not e.relevant_runtime_retest_pass:
        return "RUNTIME_RETEST_MISSING"

    if not e.remaining_gaps_approved:
        return "COVERAGE_REVIEW_REQUIRED"

    return "VERIFIED_CLOSED"


def complete_evidence() -> Evidence:
    return Evidence(
        finding_confirmed=True,
        false_positive_verified=False,
        not_applicable_verified=False,
        root_cause_fixed=True,
        reviewed_entrypoints=True,
        build_contains_fix=True,
        deployed_correct_revision=True,
        scanner_completed_required_scope=True,
        negative_security_tests_pass=True,
        positive_functional_tests_pass=True,
        unauthorized_side_effects_absent=True,
        relevant_runtime_retest_pass=True,
        recurrence_detected=False,
        mitigation_only=False,
        remaining_gaps_approved=True,
    )


class ClosureGateTests(unittest.TestCase):
    def test_verified_closed_when_all_gates_pass(self):
        self.assertEqual(classify(complete_evidence()), "VERIFIED_CLOSED")

    def test_code_fix_without_deploy_is_not_closed(self):
        e = replace(
            complete_evidence(), deployed_correct_revision=False
        )
        self.assertEqual(classify(e), "DEPLOYMENT_UNVERIFIED")

    def test_missing_build_fix_is_not_closed(self):
        e = replace(complete_evidence(), build_contains_fix=False)
        self.assertEqual(classify(e), "FIX_NOT_IN_BUILD")

    def test_incomplete_scan_cannot_be_pass(self):
        e = replace(
            complete_evidence(), scanner_completed_required_scope=False
        )
        self.assertEqual(classify(e), "ANALYSIS_INCOMPLETE")

    def test_negative_test_fails(self):
        e = replace(
            complete_evidence(), negative_security_tests_pass=False
        )
        self.assertEqual(classify(e), "SECURITY_RETEST_FAILED")

    def test_positive_control_detects_deny_all_regression(self):
        e = replace(
            complete_evidence(), positive_functional_tests_pass=False
        )
        self.assertEqual(classify(e), "FUNCTIONAL_REGRESSION")

    def test_unauthorized_side_effect_detected(self):
        e = replace(
            complete_evidence(), unauthorized_side_effects_absent=False
        )
        self.assertEqual(classify(e), "SIDE_EFFECT_REGRESSION")

    def test_runtime_retest_missing(self):
        e = replace(
            complete_evidence(), relevant_runtime_retest_pass=False
        )
        self.assertEqual(classify(e), "RUNTIME_RETEST_MISSING")

    def test_entrypoint_coverage_missing(self):
        e = replace(complete_evidence(), reviewed_entrypoints=False)
        self.assertEqual(classify(e), "FIX_INCOMPLETE")

    def test_mitigation_is_not_patch_verification(self):
        e = replace(complete_evidence(), mitigation_only=True)
        self.assertEqual(classify(e), "MITIGATED_NOT_CLOSED")

    def test_detected_recurrence_reopens(self):
        e = replace(complete_evidence(), recurrence_detected=True)
        self.assertEqual(classify(e), "REOPENED")

    def test_false_positive_requires_separate_verification(self):
        e = replace(
            complete_evidence(),
            finding_confirmed=False,
            false_positive_verified=True,
        )
        self.assertEqual(classify(e), "FALSE_POSITIVE_VERIFIED")

    def test_not_applicable_is_not_fixed(self):
        e = replace(
            complete_evidence(),
            finding_confirmed=False,
            not_applicable_verified=True,
        )
        self.assertEqual(classify(e), "NOT_APPLICABLE_VERIFIED")

    def test_remaining_gaps_need_approval(self):
        e = replace(
            complete_evidence(), remaining_gaps_approved=False
        )
        self.assertEqual(classify(e), "COVERAGE_REVIEW_REQUIRED")


if __name__ == "__main__":
    unittest.main()
```

When learners save the file locally in a lab environment:

```bash
python -m unittest -v training_closure_gate
```

**Model limitations:**
- Boolean flags are **assumed inputs**, never self-certified as true from tickets.
- Verifies no real tools, networks, data, logs, or deployments.
- Validates no reviewer signatures/approvals.
- Does not model severity, multi-region deployments, incident states, or full risk acceptances.
- A finding may involve multiple root causes and more test suites than one flag set.
- Post-closure recurrence alerts require **retriage**; not every fingerprint match is a confirmed bug.
- This is **illustrative logic**, not a workflow engine or compliance policy.

## 32. Re-Verifying Empty Reports and False Positives

A finding may be closed as **False Positive** only with proof **the rule's claim is untrue in real context**. Examples:
- Tool flags "session cookie missing HttpOnly," yet the cookie is purely for themes and holds no credentials.
- SQL concatenation rule matches a debug/log string never reaching an SQL sink.
- CodeQL dataflow overlooks a sanitizer enforced across all paths.
- ZAP sees string reflection without any executable browser context across checked flows.

### 32.1. "False Positive" Must Never Substitute for "Hard to Reproduce"

Distinct states:
- **False positive:** evidence refutes the flaw claim.
- **Could not reproduce:** failed to recreate under test; may owe to sessions, data, or versions.
- **Not applicable:** advisory/asset conditions do not apply.
- **Inconclusive:** insufficient evidence.
- **Mitigated:** flaw remains while exploit path is reduced.
- **Verified fixed:** root cause fixed and retested on exact artifact.

Never turn every un-reproduced finding into a false positive.

### 32.2. When Semgrep/CodeQL/ZAP Report 0 Post-Fix

Ask:
1. Did the scanner run at the right revision/time?
2. Were relevant rules/queries loaded?
3. Were target files/modules/routes scanned?
4. Was ZAP's auth session valid?
5. Do test fixtures and targets still exist?
6. Were new suppressions/ignores added?
7. Are output report schemas/parsers accurate?
8. Is there independent source/runtime evidence?
9. Are retained raw reports available for comparison?
10. Did scanner versions change between runs?

Only when backed by reliable answers does 0 findings serve as **supporting evidence**.

## 33. Post-Closure Monitoring: Which Signals Require Reopening?

A finding may require reopening after:
- New alerts sharing the root cause post-merge/release.
- Manual tests confirming the old path still works.
- Rollback to a vulnerable image.
- Gateway/feature-flag changes re-exposing a bypass.
- Vulnerable dependency versions returning.
- Regression tests failing on target branches/releases.
- Evidence showing prior closure checked the wrong image, role, or endpoint.
- Incidents/logs indicating matching exploit activity.
- Compensating controls expiring or getting disabled.
- New routes traversing an unpatched sink.

**Never auto-reopen solely for the same rule ID on a new line**; triage whether root cause or asset matches.

### 33.1. Multi-Layer Monitoring

| Goal | Source | Limit |
|---|---|---|
| Detect old deploys | Image/deployment inventory | Does not prove exploitability alone |
| Detect authz regressions | Security integration tests, audit denials | May miss untested roles/tenants |
| Detect new XSS/SQL paths | SAST/CodeQL, code review | Does not replace browser/DB runtime tests |
| Detect config drift | Config scanners, runtime headers | Must hit exact environment |
| Detect returning CVEs | SBOM/SCA/dependency inventory | Needs applicability checks |
| Detect exploit signals | App logs/WAF/IDS/alerts | Prone to false positives/negatives |
| Detect availability regressions | p95 latency, 5xx, DB/queue metrics | Does not replace security verification |
| Detect disabled tests | CI test inventory, skipped counts | Does not prove oracle accuracy |

### 33.2. Monitor Without Logging Secrets

Useful signals include:
- Route/method and status.
- Principal alias or pseudonym.
- Tenant scope alias.
- Correlation ID.
- Policy decision reason.
- Rule/finding fingerprint.
- Redacted trace/span metadata.
- Deployment revision.

Raw `Authorization` headers, cookie values, session tokens, or personal data are never needed to detect regressions.

## 34. Unintended Effects: Post-Release Observation

After deploying a fix, monitor for a period appropriate to the feature and risk policy:
- Unusual spikes in 401/403/404?
- Legitimate users hitting logout/SSO loops?
- Error budgets/latency impacted?
- Batch jobs backing up?
- API clients receiving incompatible error formats?
- DB query counts jumping from owner checks or joins?
- Cache misses or tenant cross-talk?
- Unexpected webhooks/emails?
- Legacy endpoint versions still running vulnerable images?
- Out-of-scope routes blocked too broadly?
- Policies/feature flags differing from production?
- Signs of repeated exploitation post-fix?

### 34.1. Do Not Infer Causality from Single Correlations

If latency rises post-deploy, causes might include:
- Missing index on a new query.
- Concurrent migration running.
- Increased background traffic.
- Cold caches.
- Slow external services.
- An unrelated release deployed simultaneously.

Correlate deployment timelines, traces, canaries, and metrics. **Never assume the fix caused an outage** solely from proximity, yet never ignore anomalies either.

### 34.2. When Is Rollback Warranted?

Decisions weigh:
- Severity of the old security issue.
- Impact of the new functional/availability regression.
- Availability of temporary containment.
- Feasibility of patching forward.
- Safe reversibility of data migrations.
- User/customer impact and notification duties.

No universal rule like "rollback if 5xx > X" fits every system. Runbooks need **owners/thresholds and plans for managing reopened vulnerability risk**.

## 35. Verification Scenarios and Conclusions

### Scenario A — Fix Committed Yet Undeployed

CodeQL on `main` shows zero findings; staging/production still run pre-patch images.

**Conclusion:** `FIX_IMPLEMENTED`, not `Verified Closed`. Verify builds and retest on the exact image.

### Scenario B — Empty ZAP Report While Unauthenticated

ZAP hits `302 /login` on nearly every private request.

**Conclusion:** `AUTH_COVERAGE_GAP`; never close BOLA/BFLA based on 0 alerts.

### Scenario C — CodeQL Database Missing Service Module

Query report shows `results: []`; build/extractor skipped the module with vulnerable code.

**Conclusion:** `ANALYSIS_INCOMPLETE`; fix extraction/coverage and re-run.

### Scenario D — Negative Test Passes Due to `denyAll()`

Buyer A cannot read B2, yet also cannot read A1.

**Conclusion:** Narrow security negative test passed, **functional regression**; closure gates unmet.

### Scenario E — Fixed in REST Only, GraphQL Calls Old Service

REST returns 404 on B2, while GraphQL `order(id: B2)` still returns data.

**Conclusion:** Root-cause/entry-point coverage incomplete; keep finding OPEN or file child finding, fix service boundary.

### Scenario F — SQL Error Disappeared After Changing Exception Handler

DAST stops reporting SQL injection while the query builder still concatenates strings.

**Conclusion:** Unremediated; source review/SAST must verify parameterization and sinks.

### Scenario G — Cookie Secure Right Locally, Missing at Runtime

Spring config sets `secure=true` in source; production proxy re-issues session cookies missing `Secure`.

**Conclusion:** Runtime configuration unmet; locate the `Set-Cookie` issuer and fix the live deployment.

### Scenario H — Suppression Turned Dashboard Green

Raw findings persist, yet directory-wide suppressions apply.

**Conclusion:** Visible 0 cannot justify closure. Review suppression scope/expiry against root cause.

### Scenario I — Dependency Updated Yet Old Image Still Runs

Lockfile uses fixed version; one region missed rollout and retains the vulnerable library.

**Conclusion:** Remediated in source, incomplete deployment scope; keep issue open per asset.

### Scenario J — Secret Deleted Yet Unrotated

Token removed from repo, yet remains usable in production.

**Conclusion:** Secret exposure incident remains open; revoke/rotate and verify per runbook.

### Scenario K — Patch Causes N+1 and Latency Spike

Owner-scoped query returns accurate data while GraphQL nested resolvers fire excessive DB queries.

**Conclusion:** Authorization improved; resolve performance regression before or alongside release.

### Scenario L — Request Returns 403 Yet Still Queues Job

Authorization middleware executes after enqueueing.

**Conclusion:** Security side effect persists; fix validation and transaction/queue ordering.

### Scenario M — Regression Test Skipped by Runner

Test file added yet marked skip; CI reports "0 tests failed."

**Conclusion:** No executed regression evidence. Fix test runner/filters.

### Scenario N — Hotfix Applied to Main Branch Only

Older supported production release branch missed the backport.

**Conclusion:** Inventory maintained branches and backport policies; finding persists on that release.

### Scenario O — Renaming Function Shifts Scanner Fingerprint

Same root cause, changed line/symbol causes tool to open a new alert and close the old one.

**Conclusion:** Reconcile by codeflow/entry point/root cause; never let churn mask regressions.

### Scenario P — Proven False Positive

Rule flags SQL concatenation inside a test log string with no SQL sink and undeployed code.

**Conclusion:** Close as evidenced FP; do not count as security remediation or vulnerability fix.

### Scenario Q — CVE Not Applicable to Image

Package appears in an old lockfile yet is absent from runtime artifacts, verified via SBOM/image.

**Conclusion:** `NOT_APPLICABLE` for inspected image; record inspected version and re-review conditions.

### Scenario R — Risk Accepted Without Expiration

Vulnerability accepted "forever" with no owner or review date.

**Conclusion:** Fails risk-acceptance governance; assign owner, expiration, evidence, and reassessment triggers.

### Scenario S — Canary Passes While Rare User Roles Are Blocked

Canary carries only buyer traffic, missing support/admin scenarios.

**Conclusion:** Canary does not prove full role matrix; add targeted tests before claiming all roles pass.

### Scenario T — Vulnerability Returns After Rollback

System rolls back to a BOLA-vulnerable image to restore availability.

**Conclusion:** Reopen finding and initiate containment/incident triage; do not preserve prior Verified Closed status.

### Scenario U — Unable to Active-Scan Export

Export causes side effects and staging has not isolated workers/email.

**Conclusion:** Do not force active scans; use fake queues/integration tests, record **runtime deferred/coverage gap** and owner.

### Scenario V — New Config in Git Yet Missing on One Pod

One replica runs old config retaining CORS/cookie weaknesses.

**Conclusion:** Check deployment drift and rollout scope; runtime retests must reflect target replicas/regions.

## 36. Practice Exercise: Designing Closure Criteria for a BOLA Finding

Hypothetical demo system:
- `orders-api` using Spring Boot + PostgreSQL.
- `GET /api/orders/{id}`, `PATCH /api/orders/{id}`, and `POST /api/orders/export`.
- Buyer A belongs to tenant A; Buyer B belongs to tenant B.
- Pre-fix root cause: service loaded by `id` without owner/tenant constraints.
- Patch: scoped repository queries, permission guards prior to side effects.
- Environment: **isolated staging**, synthetic data, no outbound emails or events.

### 36.1. Table for Learners to Complete

| Test ID | Target | Positive/Negative | Expected | Evidence | Current status |
| --- | --- | --- | --- | --- | --- |
| C1 | A reads A1 | Positive | 200 exact A1 | MockMvc/API | Not tested |
| C2 | A reads B2 | Negative | 403/404 per contract, zero B leaked | API + response | Not tested |
| C3 | B reads B2 | Positive | 200 exact B2 | API + fixtures | Not tested |
| C4 | A PATCHes B2 | Negative | Denied, DB B2 unchanged | Integration DB | Not tested |
| C5 | A exports | Negative data leak | CSV contains zero tenant B | Fake export | Not tested |
| C6 | Authorized admin role | Positive | Per permission matrix | Role test | Not tested |
| C7 | GraphQL API calling same service | Negative | Cannot read B2 | GraphQL integration | Not tested |
| C8 | Matching Semgrep/CodeQL rules | Static | Rules run cleanly, old unsafe path gone | Rule + coverage logs | Not tested |
| C9 | Staging runs fix image | Deployment | Exact digest | Deploy manifest | Not tested |
| C10 | ZAP targets authorized build | Runtime | Right identity, route, policy | Redacted requests | Not tested |
| C11 | Denied request enqueues zero jobs | Side effect | Fake queue count = 0 | Test trace | Not tested |
| C12 | No major latency regression | Operational | Within approved staging budget | Metrics/query plans | Not tested |

**Never mark PASS prior to execution evidence.** Where items cannot be safely tested, mark `deferred` with rationale rather than beautifying reports.

### 36.2. Self-Check Questions

1. Why is C2 insufficient without C1/C3?
2. Why must `403` in C4 still check DB/queues?
3. If C8 produces an empty report from 0 source files, which closure gate fails?
4. If staging runs the old image while the PR fix passes, what is the right status?
5. Why does passive-only ZAP fail to prove BOLA is resolved?
6. When C5 cannot run because exports hit real SMTP, what should you do?
7. If GraphQL still bypasses, reopen the finding or open a child issue?
8. If the patch doubles DB query latency, what is needed before release?
9. If rolling back to a vulnerable image, who must be notified?
10. Which evidence must be redacted to protect sensitive data?

### 36.3. Guided Answers

1. C1/C3 confirm valid objects and principals, ruling out tests hitting only login or missing fixtures.
2. Controllers may enqueue/update before checking permissions; status never proves side-effect safety.
3. **Analysis integrity/coverage gate**.
4. `FIX_IMPLEMENTED` or `DEPLOYED_PENDING_VERIFY` depending on progress, never `VERIFIED_CLOSED`.
5. Passive scanners lack object-ownership oracles.
6. Use fake queues/mail sinks, integration tests, or defer with owner approval.
7. Link root cause, map scope; keep issue open or reopen/child-link per policy.
8. Query plans, indexes, N+1 metrics, and performance regression fixes.
9. Security owner, release/on-call lead, and incident coordinator per policy.
10. Authorization/cookies/tokens, sensitive IDs, PII, raw HARs, and response bodies.

## 37. Re-Verifiable Finding Closure Report Template

```yaml
# Internal descriptive schema, NOT direct output from Semgrep/ZAP.
remediation_verification:
  finding_id: "AUTHZ-ORDER-001"
  vulnerability_category: "CWE-639"
  title: "Cross-tenant order read"
  status: "DEPLOYED_PENDING_VERIFY"

  scope:
    service: "orders-api"
    methods:
      - "GET /api/orders/{id}"
      - "PATCH /api/orders/{id}"
      - "POST /api/orders/export"
    principals:
      - "buyer-a-test"
      - "buyer-b-test"
    out_of_scope:
      - "production active scan: not authorized"

  root_cause:
    description: "Order lookup lacked tenant and owner constraint"
    owner_team: "orders-team"
    changed_service_method: "OrderQueryService.getOrder"

  fix:
    commit_sha: "record-actual-commit"
    pull_request: "record-actual-link"
    image_digest: "record-actual-digest"
    deployment_id: "record-actual-id"
    code_review_complete: false

  static_validation:
    semgrep:
      rules_loaded: "not yet verified"
      source_coverage: "not yet verified"
      result: "NOT_RUN"
    codeql:
      extraction_complete: "not yet verified"
      query_suite: "record-actual-suite"
      result: "NOT_RUN"

  runtime_validation:
    environment: "isolated-staging"
    positive_role_tests: "NOT_RUN"
    negative_owner_tests: "NOT_RUN"
    no_unauthorized_side_effects: "NOT_RUN"
    zap_targeted_checks: "NOT_RUN"
    exact_deployed_revision_verified: false

  unintended_effects:
    valid_buyer_flow: "NOT_RUN"
    support_admin_role_matrix: "NOT_RUN"
    db_latency_review: "NOT_RUN"
    export_queue_cleanup: "NOT_RUN"

  closure:
    criteria_approved: true
    evidence_redacted: true
    reviewer: "record-reviewer-on-completion"
    decision: "INCONCLUSIVE"
    reopen_trigger: "same cross-tenant access observed again"
    remaining_gaps: ["runtime verification pending"]
```

This template **intentionally holds NOT_RUN/INCONCLUSIVE**. In real workflows:
- Populate actual logs, test runs, and artifact IDs.
- Transition `status` only after gates genuinely pass.
- For intentional exceptions, link approvals and review dates.
- Never conflate deployment confirmation with runtime test verification.
- Never store raw tokens/sessions/customer data.

## 38. Execution and Finding Closure Checklist

### A. Before Fixing

- [ ] Finding, source, rule/query, artifact, owner, and impact confirmed.
- [ ] Root cause and inventory of related entry points documented.
- [ ] Exploit prerequisites and affected roles/tenants/objects understood.
- [ ] Closure criteria and positive/negative/security/non-regression oracles defined.
- [ ] Mitigation plan ready if immediate containment is needed.
- [ ] Synthetic test fixtures and approved operating scope established.
- [ ] Plan ready for all maintained branches/regions needing updates.

### B. After Source/Config Changes

- [ ] Fix addresses root cause, not merely messages/exceptions/UI.
- [ ] Code reviewed and sibling callers/routes checked.
- [ ] Regression tests actually executed, never skipped.
- [ ] Semgrep/CodeQL analyzed exact files/modules/rules without scanner failures.
- [ ] No new suppressions/ignores inadvertently hide the finding.
- [ ] Positive controls pass; functionality not locked out globally.
- [ ] Negative controls and no-side-effect assertions pass.
- [ ] Critical privilege levels/tenants/states covered.
- [ ] Dependency/config migrations and artifact builds verified.

### C. After Deployment

- [ ] Exact image digest, commit, configuration, and deployment/region confirmed.
- [ ] ZAP/API/browser retests use right principals, endpoints, and routes.
- [ ] `0 alerts` never substituted for scanner completion/reachability evidence.
- [ ] Sessions/CSRF/roles do not distort vulnerability checks.
- [ ] Redacted evidence free of tokens and sensitive data archived.
- [ ] Zero unauthorized side effects caused during retesting.
- [ ] API contracts, legitimate features, latency, DB/queues, and caches verified per scope.
- [ ] Rollback plan avoids silently reintroducing the vulnerability.
- [ ] Owner approved closure or documented existing gaps/mitigations.

### D. After Closure

- [ ] Finding ID, root cause, fix commit, deployment, test evidence, and reviewer archived.
- [ ] CI regression tests and full-scan schedules active where appropriate.
- [ ] Clear fingerprints/baselines stored to detect recurrence.
- [ ] Suppressions/risk acceptances carry owners and expirations.
- [ ] Reopen triggers defined for recurrence, rollbacks, drift, or test failures.
- [ ] Monitoring aids detection without leaking secrets/PII.
- [ ] Never claim "vulnerability eliminated everywhere" beyond verified scope.
- [ ] Separate tickets exist for historical data cleanup/incident follow-up if required.
- [ ] Limitations and untested areas honestly documented.

### Key Takeaways

- **Fix implemented ≠ deployed ≠ verified closed.** A single PR, commit, or zero-alert report never suffices for closure.
- **Closure criteria must rely on test oracles:** the flawed path is blocked, legitimate flows work, zero unauthorized side effects occur, and the exact build is deployed.
- **SAST (Semgrep/CodeQL)** and **DAST (ZAP)** yield different types of evidence; before trusting empty outputs, verify scope, rules, auth, and execution.
- **Vulnerabilities can return** via merges, backports, config changes, dependencies, new routes, rollbacks, or suppressions; keep regression tests, inventories, and stable fingerprints.
- **Patches can cause unintended effects:** spurious 403s, broken SSO, shifted API contracts, slow DBs, queued jobs, or lost data. Security and correctness must be tested together.
- **Mitigated, accepted, false positive, and not applicable** are distinct decisions; never treat them as equivalent to patched/verified.
- **Good closure reports are re-verifiable:** others can tell which finding, which version, what was tested, where evidence lives, and when to reopen.
