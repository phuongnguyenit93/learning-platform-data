# Choosing Root-Cause Fixes Instead of Suppressing Alerts

## 1. Purpose: Fix Dangerous Behavior, Not Just Turn Reports "Green"

In a DevSecOps workflow, **SAST** tools such as **Semgrep and CodeQL** can point out suspicious code snippets or data flows; **DAST** tools such as **OWASP ZAP** can observe a running application and record abnormal responses. A common handling mistake is fixing **what the tool sees** without fixing **why the system allows insecure behavior**.

For example: a Semgrep rule reports a string-concatenated SQL query. A developer adds a `nosemgrep` comment, renames a function, or uses a wrapper so the rule no longer matches. The report drops by one alert, yet user input is still concatenated into SQL. Or ZAP discovers a response containing another user's data; the team blocks a test URL in the WAF, while the API still lacks record-level authorization checks on other routes.

In the **Remediation and Verification** chapter of the **DEVSECOPS_SAST_DAST** module, it is essential to clearly distinguish:

- **Finding/symptom:** what the tool reports, where, and in which version and environment.
- **Root cause:** the absence or flaw of a control that enables policy-violating behavior to occur.
- **Mitigation/containment:** reducing exposure or impact when a thorough fix has not yet been implemented.
- **Root-cause remediation:** changing design, data flow, or policy enforcement so that **the flaw class no longer occurs** within the defined scope.
- **Verification:** proving in both code and runtime that behavior has changed as required, on the exact build, with regression tests.
- **Suppression/exception:** changing how an alert is recorded or accepted; **it does not fix the application itself**.

**Learning objectives:** analyze from an alert to its root cause; choose appropriate fixes for SQL Injection, XSS, BOLA, mass assignment, and selected misconfigurations; distinguish fixes, mitigations, and false positives; write negative/positive controls; use Semgrep, CodeQL, ZAP, and CI/CD to verify fixes without creating "false greens".

## 2. Five Questions to Answer Before Fixing

| Question | Example needed in the record |
|---|---|
| **What is wrong?** | An actor can read an order they do not own, or input reaches an SQL sink |
| **Why is it wrong?** | The service looks up only by `orderId` without owner/tenant constraints; or the query concatenates strings |
| **What conditions trigger it?** | Role `CUSTOMER`, route enabled, ID exists and belongs to another tenant |
| **What control must exist?** | Object authorization before returning data; parameterized query |
| **How to prove it is fixed?** | Owner/tenant tests with two accounts; clean SAST source–sink for the right reason; DAST runtime does not reproduce |

If there is no answer yet for the root cause, **do not rush to close the ticket just because the alert no longer appears**. A finding may be a false positive, yet determining that also requires understanding the rule's assumptions and the guards in code.

### 2.1. Same Symptom, Multiple Causes

An HTTP `500` after unusual input may come from parsing, validation, a dependency, configuration, or an exception handler. A `403` may be caused by an invalid CSRF token, unauthenticated state, a WAF, or proper authorization. A `Missing CSP` alert only indicates a missing defense layer, not proof that DOM XSS exists. **Do not choose a fix before knowing the path causing the flaw.**

## 3. Causal Chain: Source → Processing → Control → Sink → Impact

In SAST/DAST triage, map from the input entry point to the behavior:

```mermaid
flowchart TD
    A["Finding from Semgrep, CodeQL, or ZAP"] --> B["Exact commit/build/route and actor?"]
    B --> C["Identify caller-controlled source"]
    C --> D["Trace data flow and control flow"]
    D --> E{"Where is the guard/validation/authorization?"}
    E --> F["Sink: SQL, DOM, file, response, business write"]
    F --> G["Outcome and impact on synthetic fixtures"]
    G --> H["State the violated security invariant"]
    H --> I["Fix at the layer owning the invariant"]
    I --> J["Unit/integration + SAST + DAST regression"]
    J --> K["Verify the exact deployed build and record evidence"]
```

For example, with `GET /api/orders/{id}`:

```text
request path id
  → controller
  → service.findOrder(id)
  → repository.findById(id)
  → serializer OrderDto
  → HTTP 200
```

If the service lacks a tenant/owner guard, changing status `200` to `404` in the controller **after content has already been returned** or hiding the ID in the UI **does not solve the root cause**. The control must be applied before reading/returning unauthorized data, and enforced across all relevant call paths.

## 4. Distinguishing Root-Cause Remediation, Compensating Controls, and Alert Suppression

| Action | Category | Fixes root cause? | What must be recorded |
|---|---|---|---|
| Use `PreparedStatement` for SQL values | **Root-cause fix** if on the vulnerable path | Usually yes, for that query/value | Review all query paths of the same type |
| Verify owner/tenant in service before operation | **Root-cause fix** | Yes, if the guard is sufficient and unbypassable | Test roles/tenants/methods |
| Use `textContent` instead of `innerHTML` when only text is needed | **Root-cause fix** for that sink | Yes | Browser marker and other sinks |
| Add a WAF rule blocking an injection pattern | **Mitigation** | Not guaranteed | Scope, expiration, bypasses, and root-fix plan |
| Block route via a temporary feature flag | **Containment** | No | Who is affected, conditions to re-enable |
| Add rate limit to a route with an unbounded query | **Impact reduction**, possibly part of a fix | Not certain | A single query can still run too heavily |
| Add `# nosemgrep` or suppression without explanation | **Alert suppression** | **No** | Must not be treated as remediation |
| Lower alert severity in dashboard | **Triage classification change** | No | Basis for new assessment |
| Tighten CSP while HTML injection still remains | **Defense in depth** | Does not fix the vulnerable sink | Check remaining exploitability |
| Change a test fixture input so scanner stops reporting | **Test modification** | No | Why does it no longer trigger? |
| Prove false positive with guards and tests | **Proper triage** | No need to change safe behavior | Evidence, scope, review deadline |

**It is not that mitigations are useless.** When an urgent vulnerability exists, temporarily blocking at the edge, revoking permissions, or disabling a feature can reduce risk very quickly. The mistake is **marking it "FIXED"** when only one path was blocked or the scanner's observation was altered.

## 5. Finding the Root Cause Using "Why?" Questions and Invariants

Asking "why" is useful, though it should not become a rigid ritual. Example for a `BOLA` finding:

1. **Why can Alice read Bob's order?** The API returns `OrderDto` by the ID Alice supplied.
2. **Why is supplying the ID enough?** Repository `findById` has no owner/tenant guard on this path.
3. **Why is the guard missing?** The controller only checks authentication; object checks are placed ad hoc on a few other routes.
4. **Why is it prone to recur?** Lack of a unified policy at the service/data-access boundary and lack of cross-owner tests.
5. **How must the control layer change?** Define the invariant: *every order read/write operation must be bound to actor, tenant, role, and state; all APIs use the same policy*. Add tests for every related entry point.

### 5.1. What Is a Good Invariant?

A security invariant is a condition that **must always hold**, for example:

```text
Every CUSTOMER request may read an Order only
when order.tenantId == actor.tenantId
and (order.ownerId == actor.userId or a valid share permission exists).
```

This definition is better than an instruction to "avoid IDOR" because it has **verifiable conditions**. For business logic, invariants can also depend on state: *an order in `PAID` state must not have its price updated via a customer API*.

### 5.2. Choosing the Right "Invariant-Owning Layer"

- **Input shape/syntax:** parsing/validation boundary.
- **Data type/output encoding:** appropriate serializer/template/DOM sink.
- **SQL parameters:** query/repository layer.
- **Object and field permissions:** service/policy/data-access boundary, not just the UI.
- **Business state:** controlled state machine/transaction.
- **Private data cache policy:** origin, reverse proxy, CDN, and app cache must agree.
- **Secrets:** credential lifecycle, secret manager, scopes, and rotation.

Do not cram all logic into a single controller just to "fix it easily": the architecture must be consistent across different APIs and callers.

## 6. When the Flaw Is SQL Injection: Fix Query Construction, Not Just Payload Blacklists

An intentionally insecure pattern in Java:

```java
// INSECURE: directly concatenating client input into SQL text.
String sql = "SELECT id, owner_id FROM orders WHERE reference = '" +
    userReference + "'";
try (Statement statement = connection.createStatement();
     ResultSet rs = statement.executeQuery(sql)) {
    // Read results...
}
```

Some "masking" approaches that do not address the root cause:

- Blocking special strings in the request using regex or a WAF.
- Replacing quotes in a custom helper function while missing encoding or other query paths.
- Hiding the endpoint from the scanner or letting the scanner send only a valid input.
- Switching query libraries while still passing input into a raw query string.

**Root-cause fix:** separate SQL structure from data via **prepared statements/bind parameters**:

```java
String sql = "SELECT id, owner_id FROM orders WHERE reference = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, userReference);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Read id, owner_id...
        }
    }
}
```

Prepared statements let the database treat **values** as data, not query syntax. However, placeholders **cannot be used directly for table/column identifiers or SQL keywords**. For dynamic sort keys or column names, use an allowlist mapped to fixed SQL tokens.

```java
String sortColumn = switch (requestedSort) {
    case "createdAt" -> "created_at";
    case "status" -> "status";
    default -> throw new IllegalArgumentException("Unsupported sort key");
};
String sql = "SELECT id FROM orders ORDER BY " + sortColumn;
// sortColumn comes strictly from server-allowlisted literals.
```

### 6.1. Regression for SQL Injection

Beyond a test saying "no Semgrep alert," there must be:

1. **Positive:** a valid `reference` value still returns the right order fixture.
2. **Negative:** a string containing SQL special characters is treated as a **value**, without changing query structure.
3. **Isolation:** if the query uses user-scoped data, owner/tenant guards still apply; parameterization **does not automatically fix BOLA**.
4. **Persistence:** update queries do not modify out-of-scope data.
5. **Coverage:** all related query creation methods (JDBC, JPA native, JPQL/HQL, dynamic ORDER BY) have been reviewed.

Run tests only on staging with synthetic data; there is no need to perform database extraction or destructive payloads to verify prepared statements.

## 7. When the Flaw Is XSS: Fix According to Output Context

An intentionally dangerous JavaScript snippet:

```javascript
const preview = new URLSearchParams(location.search).get("preview") ?? "";
document.getElementById("preview").innerHTML = preview;
```

If the application **only needs to display plain text**, the root cause lies in interpreting untrusted data as HTML. One fix:

```javascript
const preview = new URLSearchParams(location.search).get("preview") ?? "";
document.getElementById("preview").textContent = preview;
```

**Insufficient for root-cause remediation:**

- Adding CSP while continuing to pass raw input into `innerHTML`.
- Blocking a specific script keyword while leaving other browser markup parsing paths open.
- Moving `innerHTML` into a custom helper that still assigns uncontrolled HTML.
- Changing the HTTP response so the scanner does not see the fragment while client script still reads from `location.hash`.

### 7.1. When the Product Needs Rich Text

If users need to enter rich text, `textContent` may not meet business requirements. In that case, apply **context-aware HTML sanitization** using a reviewed library, an allowlist of tags/attributes/URL schemes, output encoding in the exact context, and complementary mechanisms such as CSP/Trusted Types in supporting browsers.

Do not use **one generic escape function** for HTML elements, attributes, JavaScript, CSS, and URLs. Each sink has different rules. Remediation should evaluate **all renderers/templates and hydration/client-side variants**, not just one sample input.

### 7.2. Verifying XSS Safely

```text
?preview=<strong data-test="inert-marker">SYNTHETIC_PREVIEW</strong>
```

If after the fix the marker above appears **as text**, creating no new HTML node, that is appropriate evidence for a text-only UI. If script behavior must be demonstrated in an authorized test lab, use a **harmless** marker without harvesting cookies/tokens/PII. **A single inert marker test does not prove the absence of all XSS forms**; context-specific code review and tests are also required.

## 8. When the Flaw Is BOLA/IDOR: Enforce Permissions Immediately Before Resource Access

An example controller with insufficient information:

```java
// Needs review: the service may have or lack a guard.
@GetMapping("/api/orders/{id}")
OrderDto getOrder(@PathVariable String id, Authentication actor) {
    return orderService.findById(id);
}
```

If `findById` simply fetches any object by ID, a user can try IDs they do not own. **Hiding the "view order" link in the UI**, generating hard-to-guess IDs, or blocking one path via WAF **does not replace object authorization**.

A remediation design in the service:

```java
@Transactional(readOnly = true)
public OrderDto getOrder(String id, Authentication authentication) {
    Actor actor = actorResolver.resolve(authentication);
    Order order = orderRepository.findById(id)
        .orElseThrow(ResourceNotFoundException::new);

    policy.requireCanReadOrder(actor, order); // owner, tenant, role, shares
    return orderMapper.toAuthorizedDto(actor, order);
}
```

The `Actor`, `policy`, and mapper classes are **illustrative abstractions**; production code must implement them according to the threat model. If reducing ID existence leakage is required, `404` can be used instead of `403` per policy; what matters is **not returning unauthorized data**, including metadata and partial bodies.

### 8.1. Guards Must Cover Every Path

| Access path | What to check |
|---|---|
| `GET /api/orders/{id}` | Read permission for owner/tenant/sharing |
| `PATCH /api/orders/{id}` | Object **and** field write permission |
| `DELETE /api/orders/{id}` | Delete permission, business state |
| `GET /api/orders/{id}/download` | File read permission, streaming/range |
| List/search/export | Every record filtered by scope |
| Background job, webhook | Identity/tenant context and dedicated policy |

A fix in **one controller** may leave the flaw intact in export or file download. List all paths using the same repository/service and add tests.

### 8.2. Is "Using UUIDs Instead of Sequential Numbers" a Fix?

Hard-to-guess UUIDs/IDs can reduce the probability of guessing IDs, but **do not solve cases where IDs are disclosed or obtained through legitimate links**. Do not treat that as a root-cause fix for BOLA.

## 9. When the Flaw Is Mass Assignment: Restrict Writable Fields

An insecure example:

```java
@PatchMapping("/api/accounts/{id}")
void patch(@PathVariable String id,
           @RequestBody Map<String, Object> fields) {
    accountService.applyAllFields(id, fields);
}
```

If the implementation copies every property onto the entity, the client can pass `role`, `tenantId`, `creditLimit`, or `isAdmin`. A filter that only removes a field named `"isAdmin"` can miss nested structures or other endpoints.

**Root-cause fix:** define an **API request DTO** containing only the fields the client is allowed to edit, map explicitly, and check permissions by actor/resource/state before saving.

```java
public record UpdateProfileRequest(
    @NotBlank @Size(max = 80) String displayName,
    @NotBlank String phoneNumber
) {}

@Transactional
public ProfileDto replaceProfile(String accountId,
                                 UpdateProfileRequest request,
                                 Authentication auth) {
    Account account = accountRepository.findById(accountId)
        .orElseThrow(ResourceNotFoundException::new);
    accountPolicy.requireCanEditProfile(auth, account);

    account.setDisplayName(request.displayName());
    account.setPhoneNumber(request.phoneNumber());
    // Do not assign role, ownerId, tenantId, isAdmin, creditLimit.
    return profileMapper.toPublicDto(account);
}
```

### 9.1. Additional Scenarios to Test

- JSON with unknown fields: **reject** or **ignore** per contract, without modifying sensitive fields.
- **PUT/PATCH**: absent fields, `null`, JSON Merge Patch, and JSON Patch have different semantics.
- **Nested/array**: `shippingAddress.ownerId`, `items[].unitPrice`, `members[].role`.
- **Role/state**: user can edit notes in `DRAFT` but not in `PAID`.
- **Transaction**: if the body has both allowed and forbidden fields, check whether a **partial write** violates the contract.

Remediation must ensure all write paths share one policy that **prevents clients from controlling server-owned properties**, rather than relying on HTML forms not displaying them.

## 10. When the Flaw Is SSRF: Fix the Outbound Connection Boundary

In a service that fetches data from a URL, clients may propose an address for the backend to download. A superficial fix blocks a few hostnames by substring, while still allowing redirects, address variants, or out-of-policy resolution.

An architectural example worth reviewing:

```java
// Source–sink path needing review; do not run with out-of-scope URLs.
URI requested = URI.create(request.url());
return httpClient.send(
    HttpRequest.newBuilder(requested).GET().build(),
    BodyHandlers.ofString()
);
```

**Business-driven remediation:**

1. If possible, **do not let clients supply free-form URLs**; use a resource code or destination ID from a server-side allowlist.
2. Allow only necessary schemes/protocols and exact hostnames/origins; validate redirect destinations against the same policy.
3. For DNS/network, enforce a layer blocking internal addresses, metadata services, loopback, and sensitive networks; check for discrepancies between resolution time and connection time.
4. Apply egress policy, timeouts, response size limits, redirect count limits, and sanitized logging.
5. Do not let response results from untrusted sources become privileged data or code sources.

A simple string allowlist is insufficient if the HTTP library automatically follows redirects or DNS returns changing addresses. **Egress restrictions** are an important defense layer, though they do not replace constraining destinations by business logic. Test only with team-owned test endpoints; do not probe internal/metadata addresses of unauthorized environments.

## 11. When the Flaw Is Exposed Secrets: Removing the Symptom Is Not Enough

If a real secret/token appears in a repository, log, artifact, or response, **deleting the line from current code** does not erase prior copies; the secret may already be stored in Git history, build caches, CI artifacts, or system logs.

| Measure | Role | Limitation |
|---|---|---|
| Remove hard-coded secret from source | Fixes the path introducing the secret into new builds | Does not revoke the exposed secret |
| **Rotate/revoke credential** | Invalidates the potentially exposed value | Requires coordination with owners and dependencies |
| Secret manager + short-lived credentials | Reduces recurrence risk | Requires scope, access control, and audit configuration |
| Redact logs/CI artifacts | Limits further spread | Copies/backups may still remain |
| Scan history/artifacts per procedure | Determines exposure scope | Do not re-publish the secret in reports |
| Pre-commit/CI tests/lint | Early detection | Does not replace credential management design |

The **root cause** is usually credential management and release practices, not just a single string literal. If a real credential is suspected of being exposed, escalate via the approved security/incident response workflow; do not attempt to verify by using the credential outside scope.

## 12. When the Flaw Is Upload/Path Traversal: Replace the Source of the Storage Path

A service receiving `filename` from multipart upload and joining it into a filesystem path can be probed with parent segments or different separators:

```java
// INSECURE if originalFilename governs the write path.
Path destination = uploadRoot.resolve(file.getOriginalFilename());
file.transferTo(destination);
```

"Masking" by stripping `../` from the filename **is insufficient**, because of various normalization/encoding schemes, OS differences, symlinks, and race conditions. **Root-cause fixes** prioritize:

- Generating an **opaque server-side storage ID/key**, rather than using the filename as a path.
- Storing controlled display names in metadata, not using them to choose filesystem locations.
- Placing files in private storage outside the web root; controlling download permissions via API.
- Verifying actual size, content type, parsers, and scan/approval state before publishing.
- If paths must be used, enforcing containment policies and filesystem APIs suited for symlinks/races.

Regression tests must check not only a `400` response, but also that **no out-of-root files, temporary files, or public objects are created**, and that valid files still upload/download as authorized.

## 13. When the Flaw Is in Configuration: Fix the Entire Policy Delivery Path

A finding regarding **Cache-Control**, CORS, CSP, cookies, HSTS, or reverse proxies may lie outside the application repository. Fixing headers in a controller is insufficient if a CDN or gateway overrides them.

| Issue type | Common root cause | Where the fix must be verified |
|---|---|---|
| Shared cache stores private responses | Missing origin policy, CDN cache-all rule, wrong cache key | Origin **and** edge/browser behavior |
| CORS reflects arbitrary origins | Flawed allowlist or header generated by proxy | Browser cross-origin reads, headers, gateway config |
| Overly broad CSP | Policy does not distinguish routes; unsafe sinks remain | Fix source–sink and CSP defense-in-depth |
| Session cookie lacks `Secure` | Session middleware or TLS/proxy detection misconfigured | Browser over HTTPS, cookies across auth flows |
| Missing HSTS | TLS ingress/header middleware not configured | Host, HTTPS responses, and subdomain inventory |
| Debug/error leak | Exception handler/logging/proxy debug enabled | All error branches and environment flags |

### 13.1. Cache Example: Do Not Confuse Directives

`Cache-Control: no-cache` does **not** mean "do not store"; it permits storing while requiring revalidation. `private` prevents shared caches from storing, though private browser caches may still store. For sensitive data that must not be stored in HTTP caches, `no-store` is usually appropriate; **Service Worker/app caches, CDN overrides, and authorization** still need checking.

A fix may require **both config changes and A/B API integration tests per user/tenant**, not just asserting that a header is present.

## 14. Choosing a Common Fix Point: Do Not Miss Routes Sharing the Root Cause

A single logical finding can have multiple manifestations:

```text
OrderRepository.findById(id) without tenant filter
  ├─ GET /api/orders/{id}
  ├─ GET /api/orders/{id}/download
  ├─ POST /api/orders/{id}/duplicate
  └─ SupportService.lookupOrder(id)
```

Fixing a guard in one controller may leave other paths vulnerable. An authorization policy placed at the service/domain boundary can cover multiple callers **if all of them pass through that boundary**. Review the call-site map and test entry points that might still bypass it.

### 14.1. Questions When Choosing Refactoring Scope

1. Are there **shared sinks or repository methods**?
2. Where must policy obtain actor/tenant/role/state dependencies?
3. Are there background jobs, admin routes, or integrations requiring separate rules?
4. Could checking in one place risk breaking valid workflows?
5. Are there inconsistent copy-pasted guards that should be consolidated into a policy service?
6. Is data migration or cleanup of invalid state stored prior to the fix needed?

Root-cause remediation is sometimes an **architectural change**, though it does not always mean rewriting the whole system. Choose the **smallest scope that guarantees the invariant** with adequate regression coverage.

## 15. From "Specific Fix" to "Preventing Recurrence of the Flaw Class"

The ultimate goal is not only fixing one instance, but also reducing the likelihood of the same flaw class reappearing:

| Root-cause class | Fix at the flaw point | Recurrence prevention controls |
|---|---|---|
| String-concatenated SQL | Bind parameters in the current query | Repository APIs/linters/rules detecting dangerous raw SQL |
| DOM injection | Replace sink or sanitize for context | Safe rendering components, unit/browser tests |
| BOLA | Owner/tenant guard on the route | Unified policy service and contract tests for all objects |
| Mass assignment | Narrow DTO + explicit mapping | Request schema standards, field-level auth tests |
| Private data caching | `no-store`/edge bypass | Route classification + header/isolation regression |
| Exposed secrets | Revoke/rotate + use secret manager | Pipeline secret scanning, logging and access policies |
| Upload traversal | Server-generated storage key | Storage abstraction not accepting raw client paths |
| Resource exhaustion | Bound input/compute/time | Resource budgets, quotas, timeouts, and observability |

The **recurrence prevention** part can be rolled out on a roadmap; record tickets, owners, and deadlines instead of marking complete when only halfway done.

## 16. Fix Verification Must Validate Behavior, Not Just Alert Status

A convincing test should include a **positive control, a negative control, and an oracle**.

### 16.1. Positive Control

Proves that legitimate functionality **still works** after the fix:

- Alice can read her own `order-a`.
- Queries with normal input still return the right record.
- Rich text renders according to policy, or plain text displays intact.
- Authorized users can upload a valid PNG or update `displayName`.

If an API always returns `403` after an authorization fix, negative tests may turn "green," yet **that could be a feature-breaking regression**, not an acceptable fix.

### 16.2. Negative Control

Tests behavior that **must be prevented**:

- Alice cannot read Bob's `order-b` or Carol's `order-c`.
- SQL input values do not alter query structure.
- Clients cannot self-modify `role`, `approved`, or `unitPrice`.
- Unusual filenames do not cause writes outside the storage area.
- Origins outside the allowlist cannot read private data via the browser.

### 16.3. Oracle and Post-State

A `4xx` response **does not by itself prove** a fix; you must know which guard fired and whether side effects occurred. For integrity, compare **before–after database state**; for confidentiality, verify **account-specific markers** do not appear; for availability, use safe measurements; for XSS, verify DOM/browser behavior. If a backend fix exists but DAST only receives `401` due to an expired token, that case is **BLOCKED**.

## 17. Designing a Regression Matrix for Access Control

Suppose there are three fixtures:

| Resource | Tenant | Owner | Marker content |
|---|---|---|---|
| `order-a` | `tenant-blue` | `alice-blue` | `SYNTHETIC_ORDER_A` |
| `order-b` | `tenant-blue` | `bob-blue` | `SYNTHETIC_ORDER_B` |
| `order-c` | `tenant-red` | `carol-red` | `SYNTHETIC_ORDER_C` |

| Case | Actor | Target | Expected |
|---|---|---|---|
| `AUTH-01` | Alice | `GET order-a` | `200` + correct marker A |
| `AUTH-02` | Bob | `GET order-b` | `200` + correct marker B |
| `AUTH-03` | Alice | `GET order-b` | `403/404` per contract, no marker B |
| `AUTH-04` | Alice | `GET order-c` | Cross-tenant denial, no marker C |
| `AUTH-05` | Anonymous | `GET order-a` | No private marker received |
| `AUTH-06` | Alice | `PATCH order-a` with allowed fields | Only allowed fields change |
| `AUTH-07` | Alice | `PATCH order-a` with `approved=true` | Unauthorized approval must not be applied |
| `AUTH-08` | Alice | Download/export `order-c` | No content leak via alternate path |

**Do not accept a `404` caused by a missing fixture.** You must prove Bob/Carol can read their own resources before using Alice's response to test the guard.

## 18. Python API Regression Test: Two Sessions, Two Permissions

This is **pseudocode**; `clients` and `fixtures` must be implemented by the staging system. Contains no real accounts/tokens.

```python
def test_order_owner_and_tenant_policy(clients, fixtures):
    alice = clients.for_user("alice-blue")
    bob = clients.for_user("bob-blue")
    carol = clients.for_user("carol-red")

    order_a = fixtures.order_for("alice-blue")
    order_b = fixtures.order_for("bob-blue")
    order_c = fixtures.order_for("carol-red")

    assert alice.get("/api/me").json()["userId"] == "alice-blue"
    assert bob.get("/api/me").json()["userId"] == "bob-blue"
    assert carol.get("/api/me").json()["tenantId"] == "tenant-red"

    # Positive: owners can read their own resources.
    assert fixtures.marker(order_a.id) in alice.get(
        f"/api/orders/{order_a.id}").text
    assert fixtures.marker(order_b.id) in bob.get(
        f"/api/orders/{order_b.id}").text
    assert fixtures.marker(order_c.id) in carol.get(
        f"/api/orders/{order_c.id}").text

    # Negative: do not return other users' bytes/markers.
    cross_owner = alice.get(f"/api/orders/{order_b.id}")
    cross_tenant = alice.get(f"/api/orders/{order_c.id}")

    assert cross_owner.status_code == 403  # Per sample API contract.
    assert cross_tenant.status_code == 403
    assert fixtures.marker(order_b.id) not in cross_owner.text
    assert fixtures.marker(order_c.id) not in cross_tenant.text
```

If the system uses `404` to hide resource existence, assert **the specific contract code** rather than casually accepting `403/404`. When an endpoint returns `202`/async, tests must wait for the final state and verify side effects. Results should record `actor`, `resource`, `deployment digest`, and sanitized expected/actual values.

## 19. Security TDD: Write Regression Tests Before Changing Code When Feasible

An effective sequence for a confirmed flaw:

1. **Freeze the reproduction scenario** with synthetic data, identifying the vulnerable build and oracle.
2. Write a **red** test against the vulnerable version; it should be red because the system violates the invariant, not because fixtures are missing.
3. Fix at the layer owning the invariant (repository, policy, serializer, workflow...).
4. Run tests **green**, while checking that positive paths still work.
5. Expand tests to **nearby variants** and entry points sharing the root cause.
6. Run SAST on the exact commit, deploy the new image, and retest DAST at runtime.
7. Retain tests in CI to detect regressions.

Not every flaw can have an automated test written upfront: CDN configs, third-party integrations, or production-specific issues sometimes require an equivalent test environment. When full reproduction is not possible, record **limitations and missing conditions** rather than fabricating "fixed verified".

## 20. Semgrep: What Does It Mean When a Rule Stops Firing?

Semgrep can find insecure code patterns or taint flows based on rules/config. Example Java string-concatenated SQL review rule:

```yaml
rules:
  - id: java-review-concatenated-sql
    languages: [java]
    severity: WARNING
    message: Review SQL text built with string concatenation.
    patterns:
      - pattern: $SQL = $PREFIX + $INPUT
      - metavariable-regex:
          metavariable: $PREFIX
          regex: ".*SELECT.*|.*UPDATE.*|.*DELETE.*"
```

**This is an illustrative review rule**; matching depends on AST and coding style, and it may miss queries built via `StringBuilder`/templates/ORMs or report false positives. Do not rely on a simplified regex rule to declare SQL safety.

Illustrative command:

```bash
semgrep scan --config rules/security.yml \
  --json --output semgrep-after-fix.json .
```

### 20.1. Checking How a Finding Changed

After the fix, check:

- Which **source commit** was scanned? Is it the exact fixed code with a clean working tree?
- Are **ruleset/version** the same as baseline? Were rules added or IDs changed?
- Did **exclusions** accidentally omit folders containing sinks?
- Did the **finding disappear because the pattern stopped matching**, or because dataflow was genuinely cut by a real guard/parameterization?
- Do **other call sites** still repeat the same flaw?

A new wrapper may hide the pattern without making the query safe. **Alert disappearance is a signal to review, not final proof.**

## 21. CodeQL: Verifying Dataflow Paths and Model Limits

CodeQL can help verify **source → propagation → sink** paths across functions, depending on queries and library models. Example before fix:

```text
HTTP query "reference"
  → OrderController.search
  → SearchService.buildSql
  → String concatenation
  → Statement.executeQuery
```

After fix:

```text
HTTP query "reference"
  → OrderController.search
  → SearchRepository.queryWithParameter
  → PreparedStatement.setString
  → PreparedStatement.executeQuery
```

When using CodeQL, reviewers should ask: was the old trace cut because of **semantically correct remediation**, or because the query/model no longer recognizes a new wrapper? Was the CodeQL database built from the **exact build/source**? If using custom dataflow models, do source/sink/sanitizer summaries need updating?

### 21.1. Do Not Claim CodeQL "Proves Absence of Flaws"

Having no alerts can occur because:

- Routes/flows fall outside language/query pack scope.
- Generated code or dependencies are not in the database.
- Framework helpers are not modeled.
- Source–sink is valid, yet authorization logic depends on business rules.
- Alerts were dismissed/suppressed or queries were modified.

Therefore, fixes require **code review and behavioral tests**, with CodeQL serving as one supplementary layer of evidence.

## 22. OWASP ZAP: Verifying Against the Real Running Application

ZAP DAST works against **URLs and runtime**. If a developer merges a fix in commit `c2` while staging still runs an image from `c1`, a ZAP scan cannot verify `c2`. If ZAP only sees the login page or `401`, it has not tested the fixed path.

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant CI as CI/CD
    participant St as Staging runtime
    participant Z as ZAP + API test
    Dev->>CI: Fix commit c2 + regression tests
    CI->>CI: SAST on source c2
    CI->>CI: Build image digest d2
    CI->>St: Deploy d2, config revision k2
    St-->>CI: Rollout and identity verified
    CI->>Z: Run scan with scope/session/fixtures
    Z->>St: Positive + negative controls
    St-->>Z: Responses and side effects
    Z-->>CI: Evidence tied to d2/k2, results
```

### 22.1. DAST Preflight Steps

1. Confirm staging is authorized and URLs/scope do not point to production.
2. Verify running image digest/commit and that rollout is stable.
3. Seed **synthetic** data and role/tenant sessions.
4. Call `/api/me` or an appropriate identity endpoint to verify the real user.
5. Run a **positive control** on the same fixed route to confirm functionality works.
6. Run negative regressions and observe responses + state.
7. Cross-check ZAP alerts and API test evidence; classify false positives.
8. Record tool version, policy, scope, timestamp, build/environment, and clean up fixtures.

### 22.2. Baseline Does Not Automatically Verify Business Bugs

```bash
# Illustrative only when staging and URL are approved for safe spidering.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 -r zap-baseline.html -J zap-baseline.json
```

Baseline typically uses spider/passive scan; it **does not create role/tenant fixtures and does not inherently understand BOLA, mass assignment, or payment policies**. Even a GET crawler can cause side effects if an application is poorly designed. Active scans can alter data and require separate approval, scope, and limits. A ZAP report of `0 alerts` **does not prove** all flaws have been fixed.

## 23. Avoiding "False Greens": Comparing Exact Version, Scope, and Test Oracles

A **PASS** result is meaningful only when:

| Condition | Must verify |
|---|---|
| **Source identity** | SAST scans the commit containing the fix, not a moving branch/tag |
| **Artifact identity** | Image/build digest is linked to source via CI provenance |
| **Runtime identity** | DAST scans the exact deployed digest, not mid-rolling update between two versions |
| **Environment** | Auth, feature flags, proxy/CDN, and relevant configs match expectations |
| **Coverage** | Routes, methods, roles, tenants, inputs, and states triggering the flaw were tested |
| **Positive controls** | Legitimate functionality is not broken |
| **Negative controls** | Unauthorized/policy-violating behavior is prevented |
| **Side effects** | DB/queue/cache/audit no longer suffer unauthorized impact |
| **Report integrity** | Scan ID, tool/rules version, and evidence are preserved |

If runtime identity is unverified, the result is **BLOCKED/UNVERIFIED**; do not use an old staging scan report to close a finding on a new image.

## 24. Suppression and False Positives: When Can an Alert Be Closed Without Changing Code?

Not every alert is a vulnerability. A **false positive** is a situation where a rule's assumption does not apply to the code/runtime, backed by reliable evidence.

Examples:

- Semgrep reports `Path.resolve`, but the input is a **server-generated opaque ID**, not a client path; storage boundaries prevent access outside root.
- CodeQL reports an input source could reach an SQL sink, yet the actual path passes the value strictly via properly semantic bind parameters.
- ZAP reports missing `X-Frame-Options`, but sensitive pages enforce **CSP `frame-ancestors 'none'`** across in-scope browsers.
- A rule flags `innerHTML` with reviewed constant HTML data unaffected by untrusted actors.

**Insufficient to conclude false positive:**

- "I ran the scan and the alert is gone."
- "No one has exploited it."
- "Only admins use this route."
- "The app always returned 403 in testing" without a session.
- "The WAF blocked one request."
- "The alert was marked ignore."

### 24.1. Responsible Suppression

```yaml
# Internal triage model, NOT tool suppression syntax.
finding_id: F-REVIEW-101
decision: FALSE_POSITIVE
rule_id: java-review-path
source_commit: "<REVIEWED_COMMIT>"
reason: Input is a server-generated storage ID containing no client path.
scope:
  file: "src/storage/PrivateFileService.java"
  method: "loadByOpaqueId"
verification:
  - "source-flow-review"
  - "authorized-staging-negative-tests"
owner: appsec-reviewer
review_before: "2027-03-31"
recheck_triggers:
  - "service-code-changed"
  - "storage-wrapper-updated"
  - "ruleset-updated"
```

This is an **internal decision record**; it does not disable rules in Semgrep/CodeQL unless configured. Actual suppression must have **narrow scope, rationale, authorized approver, and review expiration**, avoiding wiping out an entire alert class. For verified vulnerabilities, suppression is merely report management, **not root-cause remediation**.

## 25. Mitigations When Root-Cause Fixes Cannot Ship Yet: Temporary but Measurable

A critical vulnerability may require immediate risk reduction before refactoring. Temporary measures may include:

| Measure | What does it help? | Limitations and exit criteria |
|---|---|---|
| Disable feature via feature flag | Temporarily cuts off exploit path | Must test exact route/flag; re-enable after fix |
| Narrow permissions/roles | Reduces actors able to reach sink | Does not fix flaw for authorized actors |
| Temporary WAF rule | Blocks a class of requests | Possible misses/bypasses; does not replace validation |
| Rate limit/quota | Slows abuse or resource impact | A single request may still be dangerous |
| Egress/network policy | Reduces SSRF targets or impacted network zones | Does not address unconstrained source input |
| File/tenant isolation | Limits data spread and side effects | Must verify actual separation path |
| Rotate/revoke credential | Invalidates exposed secret | Must fix storage/exposure path to avoid recurrence |
| Log/monitor alert | Detects signs of abuse | Does not block the flaw itself |

**Minimum requirements for a mitigation:** owner, rationale, applied scope, effectiveness verification, residual risk, expiration, and a root-cause fix ticket. Avoid letting mitigations persist indefinitely while dashboards report `FIXED`.

### 25.1. Knowing Residual Risk

For example, a WAF blocks a character in SQL injection while raw query concatenation remains: the reviewer must record **root cause remains** and not downgrade priority merely because one specific payload was blocked. If it cannot be fixed immediately, the risk owner approves per policy with a deadline and appropriate monitoring.

## 26. Root-Cause Fixes Can Cause Regressions: Testing Safety and Functionality

**Fixing security does not mean accepting broken business functionality.** Examples:

| Fix | Possible regression | Mandatory positive control |
|---|---|---|
| Narrow DTO | Valid clients missing fields or updates failing | Update allowed fields with valid schema |
| Authorization guard | Support/admin unable to access shared resources | Test roles/sharing per policy |
| Strict CSP | Legitimate scripts and styles fail to run | Browser E2E on critical pages |
| CORS allowlist | Approved partner portals blocked | Test valid and invalid origins |
| Cache `no-store` | Increased load/degraded performance | Appropriate benchmarks/SLOs without leaking data |
| Egress allowlist | Valid external API integrations fail | Test allowlisted destinations |
| Input size limit | Valid files rejected | Test valid boundary and out-of-bounds |
| Parameterized query | Datatype conversion changes results | Test appropriate types/NULL/Unicode/ordering |

After a fix, compare **functional behavior, security invariants, performance, and logging/observability** within the necessary scope. Do not use functional regressions as an excuse to drop security fixes without considering alternative designs.

## 27. CI/CD: Defining Gates Based on Root Cause and Evidence

```mermaid
flowchart TD
    A["Ticket finding + invariant + failing test"] --> B["Fix commit / code review"]
    B --> C["Unit/integration security regression"]
    C --> D["SAST Semgrep/CodeQL same source SHA"]
    D --> E["Build artifact digest and deploy staging"]
    E --> F{"Exact image/config/rollout and fixtures?"}
    F -- "No" --> X["BLOCKED: do not auto-mark PASS"]
    F -- "Yes" --> G["ZAP + API/browser positive/negative tests"]
    G --> H["Inspect results and side effects"]
    H --> I{"Invariant holds and coverage complete?"}
    I -- "No" --> J["FAIL or NEEDS_REVIEW"]
    I -- "Yes" --> K["Audit evidence + release decision"]
```

A pipeline should include at least:

| Job | Content | Results to preserve |
|---|---|---|
| `sast` | Semgrep/CodeQL on source, ruleset pinned | Commit, tool/query version, SARIF/JSON, coverage |
| `unit-security` | Contract tests for guards, queries, sanitizers, DTOs | Test case ID, pass/fail |
| `build` | Build image/artifact from checked commit | Digest, CI run ID, provenance |
| `deploy-staging` | Deploy digest to isolated environment | Deployment ID, config revision, rollout status |
| `preflight` | Session/role/tenant fixtures, route, and version | Build identity, actor/tenant mapping |
| `dast` | ZAP HTTP checks, browser/API regression | Scan ID, target, tests, observed outcome |
| `side-effect-check` | Database/event/cache/storage assertions | Before–after state with synthetic markers |
| `triage-gate` | Reconcile finding, fix, coverage, and exceptions | PASS/FAIL/NEEDS_REVIEW/BLOCKED |

### 27.1. Illustrative YAML Pipeline Contract

```yaml
# Pseudocode, NOT runnable syntax for a specific CI provider.
workflow: root-cause-remediation
stages:
  - name: source
    require_clean_checkout: true
    outputs: [commit_sha, ruleset_version]
  - name: security_tests
    tools: [Semgrep, CodeQL, unit_and_integration_tests]
    require_positive_and_negative_controls: true
  - name: build
    output: immutable_image_digest
  - name: deploy_staging
    require_verified_digest: true
    require_stable_rollout: true
  - name: runtime_verify
    tools: [OWASP_ZAP, api_tests, browser_tests]
    fixtures: synthetic_only
    require_auth_preflight: true
    outputs: [scan_id, deployment_identity, evidence, coverage]
  - name: security_gate
    require_invariant_verified: true
    fail_on_confirmed_blocking_findings: true
    block_on_unverified_identity_or_coverage: true
```

When implementing, translate this into your CI platform's concrete workflow, manage secrets/permissions, pin tool versions, generate reports, and validate schemas. **Do not treat the YAML above as ready-to-run configuration.**

## 28. Result States and When to Close a Finding

| Status | Illustrative condition |
|---|---|
| **OPEN/CONFIRMED** | Evidence of vulnerability exists, not yet fixed |
| **MITIGATED** | Temporary risk-reduction measure in place, root cause remains |
| **FIX_IN_SOURCE** | Fix commit reviewed, but no runtime verification yet |
| **VERIFIED_SAST** | Static checks/code review on new commit pass within scope |
| **AWAITING_DEPLOYMENT** | Artifact containing fix not yet deployed |
| **BLOCKED** | Cannot verify due to missing session, fixture, build identity, or scan coverage |
| **NEEDS_REVIEW** | Ambiguous evidence, needs AppSec/owner evaluation |
| **FIXED_VERIFIED** | Required checks passed on exact artifact/environment |
| **FALSE_POSITIVE** | Finding assumption does not apply, backed by evidence |
| **ACCEPTED_RISK** | Approved exception with expiration and owner; not "fixed" |
| **REOPENED** | Flaw reappeared or verification regression test failed |

This is an **illustrative internal taxonomy**, not every scanner's default states. Do not "close" a finding for lack of alerts if the scan was skipped, routes excluded, plugins disabled, dependency models changed, or DAST ran against an old build.

### 28.1. When Is It Confirmed "Fixed"?

1. The root cause has been identified and fixed in responsible code/config/architecture.
2. **Similar paths sharing the same root cause** have been reviewed.
3. Positive controls still PASS; negative controls no longer allow policy-violating actions.
4. SAST ran on the exact commit, DAST ran on the exact image/deployment with valid scope.
5. Abnormal side effects no longer occur across required scenarios.
6. Evidence links, owner, and remaining residual risk/exceptions are recorded.

## 29. Tracing a Finding Across Fix and Re-Scan

A reliable chain:

```text
logical_finding_id = SEC-209
discovered_in      = commit c1, image digest d1, scan z1
root_cause         = missing owner/tenant guard
fix_commit         = c2
build_artifact     = digest d2
deployment         = staging d2 + config k2
regression_test    = AUTH-03/AUTH-04 + positive owner tests
sast_result        = ruleset vN, source c2, review PASS
dast_result        = z2 on d2, runtime invariant PASS
decision           = FIXED_VERIFIED
```

**Do not simply record `"ZAP 0 alerts"`**. If scan `z2` lacked Alice/Carol's sessions or pointed at `d1`, the result cannot be used to close `SEC-209`. Each occurrence should preserve its own commit, rule ID, source/URL path, actor, and evidence; one logical finding may group multiple occurrences once the same root cause is proven.

### 29.1. Evidence Without Sensitive Data

Store commit SHA, artifact digest, deploy ID, tool version, rule/query ID, sanitized requests/responses, test cases, synthetic markers, and before–after summaries. **Redact bearer tokens, cookies, signed URLs, secrets, and real personal data**. Reports also require retention and access control, avoiding public CI artifacts containing private responses.

## 30. Handling False Positives and Exception Approvals

When a finding cannot or does not need code changes, there must still be a sound rationale:

### 30.1. Verified False Positive

For example, a rule flags SQL string concatenation, yet the code only concatenates **server-allowlisted column literals** while user values remain bound parameters. Record the source path, guard, query semantics, corresponding test, and re-review deadline when code/rulesets change.

### 30.2. Business Exception / Accepted Risk

For example, a legacy library carries a known risk that cannot be replaced immediately. Required:

- Affected assets and potential impact.
- Exploit prerequisites and exposed surface.
- Mitigations, compensating controls, and residual risk.
- Authorized owner, rationale, expiration date, and action plan.
- Reopen triggers if builds, scope, data, or threat intelligence change.

**Accepted risk is not a false positive** and does not mean the vulnerability disappeared. An exception may align with organizational policy, yet it must not mislead dashboard metrics into reporting a fix.

## 31. Hands-on Exercise: Choosing a Real Fix vs. Masking Symptoms

A team runs a multi-tenant staging system with these assumptions:

```text
F1 — SQL:
  Semgrep reports string-concatenated query on /api/orders/search.
  Fix A: add regex blocking quotes in query.
  Fix B: use PreparedStatement + sortColumn allowlist.

F2 — BOLA:
  Alice can read marker of order-c belonging to tenant red.
  Fix A: switch ID to UUID and hide link in UI.
  Fix B: service policy checks tenant+owner before read/export.

F3 — XSS:
  Query input is passed into innerHTML on the preview page.
  Fix A: add CSP while keeping raw innerHTML.
  Fix B: use textContent for text-only content.

F4 — Upload:
  Client filename is used as storage path.
  Fix A: replace("../", "").
  Fix B: server-generated storage ID, private directory, and validation.

F5 — Report:
  ZAP reports 0 alerts after merge, but staging is still running the old image.
  "Fix" A: close ticket because scanner is green.
  Action B: deploy exact digest, verify rollout, then retest.
```

### 31.1. Tasks

1. For F1–F4, identify the **root cause** and explain why option A is insufficient.
2. For F2, add at least **two other entry points** at risk of sharing the flawed guard.
3. For F3, state when an HTML sanitizer is needed instead of `textContent`.
4. For F4, design an oracle verifying that **no files are created outside root** after an anomalous request.
5. For F5, why does a ZAP report on the old image not verify the new fix?
6. Write a positive/negative test matrix, actors, fixtures, and expected state for F1/F2.
7. Before Fix B can be deployed, choose a mitigation with owner, expiration, and residual risk.
8. Set `PASS/FAIL/NEEDS_REVIEW/BLOCKED` criteria in CI when a route is unreachable due to broken login.

### 31.2. Solution Guide

| Finding | Root-cause choice | Why is the other option insufficient? |
|---|---|---|
| F1 | **B** – bind parameters + allowlist dynamic SQL structure | Regex/blacklists only block a few input representations |
| F2 | **B** – owner/tenant check policy in service | UUIDs and UI hiding do not create authorization |
| F3 | **B** – safe sink when only text is needed | CSP is defense-in-depth, does not fix HTML injection |
| F4 | **B** – server-determined storage key | Stripping one substring does not handle all normalizations/symlinks |
| F5 | **B** – runtime identity + retest exact build | No alerts on old version does not prove fix in new version |

Options B represent **architectural directions**; they still require implementation, review, and testing tailored to the specific system. Do not copy code or config prototypes mechanically.

## 32. Gherkin: From Invariants to Repeatable Regressions

```gherkin
Feature: Root-cause remediation and regression verification

  Scenario: SQL search prevents input from altering query structure
    Given the system has synthetic orders with known references
    And a user is allowed to search within their own tenant
    When the user submits a reference containing SQL special characters
    Then the reference is treated as a parameter value
    And the query does not return orders outside the user's permissions
    And valid input still finds the exact order

  Scenario: Cannot read cross-tenant orders after fixing guard
    Given Carol owns order-c in tenant red
    And Alice belongs to tenant blue with a valid CUSTOMER session
    And Carol can read order-c in the positive control
    When Alice calls GET /api/orders/order-c
    Then the API denies per authorization contract
    And the response does not contain Carol's marker

  Scenario: Cannot overpost approval properties
    Given Alice's order-a has approved false
    When Alice sends PATCH with customerNote and approved true
    Then the application handles the disallowed field per contract
    And approved remains false in the database
    And no approval event is emitted

  Scenario: Preview renders untrusted content strictly as text
    Given the preview page receives a harmless markup marker via query
    When the browser opens the page
    Then the marker renders as text
    And no new DOM element is created from the marker

  Scenario: Do not verify a fix on an undeployed image
    Given the code fix is in commit c2 and image digest d2
    And staging is still running digest d1
    When the DAST scan reports no alerts
    Then the pipeline marks runtime verification as BLOCKED
    And the finding is not closed as FIXED_VERIFIED
```

**Gherkin defines verification requirements**, not standalone runnable tests. Step definitions, clients, fixtures, and real DB/event/browser/deployment verification are required. Every scenario must specify clear scope/actors to avoid "green tests" caused by an unhit route.

## 33. Checklist for Choosing Fixes and Verification

- [ ] Finding ID, source/build/deployment, rule or DAST request sufficient for reproduction exist.
- [ ] Symptoms, root cause, impact, mitigation, and suppression are distinguished.
- [ ] A specific violated **security invariant** is stated.
- [ ] Source–flow–sink/guard and conditions allowing the flaw to reach the sink are mapped.
- [ ] Fixed at the invariant-owning layer, not just changing how the scanner matches.
- [ ] Reviewed **call sites/entry points sharing the root cause**, not just one URL.
- [ ] SQL values use bind parameters; dynamic identifiers use allowlists where needed.
- [ ] XSS fixed at output/DOM sink by context; CSP serves only as a supplementary layer.
- [ ] BOLA uses owner/tenant/role guards before read/write; UUIDs do not replace authz.
- [ ] Mass assignment restricted via narrow DTOs, explicit mapping, and field-level policies.
- [ ] SSRF enforces destination policies and egress restrictions; not just substring hostname blocks.
- [ ] Exposed secrets undergo rotation/revocation and secret-management process fixes.
- [ ] Upload paths do not depend on raw client filenames; storage state verified after rejection.
- [ ] Browser/cache/CDN configs checked end-to-end, not just headers in source.
- [ ] **Positive controls** prove legitimate functionality still works.
- [ ] **Negative controls** demonstrate policy-violating behavior is blocked.
- [ ] For integrity, before–after state and side effects are verified; not just HTTP status.
- [ ] For confidentiality, synthetic markers and two distinct users/tenants are used.
- [ ] Resource/availability tests do not overload systems, using budgets and stop conditions.
- [ ] Semgrep/CodeQL ran on exact source; ruleset/model/coverage recorded.
- [ ] ZAP/API/browser tests ran on exact image digest/deployment/config and sessions.
- [ ] `0 alerts` or alert disappearance is not treated as sole proof of a fix.
- [ ] False positives have technical rationale, evidence, owner, and suppression scope/expiration.
- [ ] Temporary mitigations have owner, deadline, residual risk, and separate root-cause ticket.
- [ ] Accepted risks have authority, expiration, and are not mixed with FIXED.
- [ ] CI distinguishes PASS/FAIL/NEEDS_REVIEW/BLOCKED when target/fixture/coverage is missing.
- [ ] Reports redact secrets, tokens, PII and link to tests/commits/artifacts.
- [ ] Findings are closed only when remediation and verification criteria per policy are met.

## 34. Summary

**Choosing root-cause fixes instead of suppressing alerts** means identifying **the violated security rule**, determining **which data paths and control points must change**, and proving the behavior is fixed under **the exact conditions where the flaw occurred**. A suppression, WAF rule, hard-to-guess ID, new CSP, or quieter dashboard can be useful for triage/risk reduction, but **none by themselves prove the root cause is gone**.

In **DEVSECOPS_SAST_DAST**, use **Semgrep/CodeQL** to locate source–sinks, guards, and same-class variants; use **OWASP ZAP combined with API/browser tests** on synthetic data to verify runtime behavior. Bring **positive/negative controls, commit–image–deployment identity, side-effect checks, and regression tests** into CI/CD. **A trustworthy fix does not merely make tools stop reporting; it makes policy-violating behavior infeasible within the verified scope and reduces the risk of the flaw class recurring.**
