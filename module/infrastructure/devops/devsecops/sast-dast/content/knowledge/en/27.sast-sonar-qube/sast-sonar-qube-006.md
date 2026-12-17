# Reading Finding Locations and Remediation Guidance

A Java/Spring Boot pipeline reports SonarQube found **3 Security issues, 5 Reliability issues, and 18 Maintainability issues**. An engineer opens the first issue at `OrderService.java:87`, sees the call `jdbc.query(sql, ...)` and a "How can I fix it?" button. Fixing only line 87 with a suppression or altering string concatenation so the rule stops matching may **leave the root cause unresolved**: HTTP input still reaches SQL as syntax. Elsewhere, SonarQube flags a cookie as a **Security Hotspot**; the engineer assumes it is a confirmed vulnerability and files a critical ticket, even though HTTPS policy and where cookies are set still need inspection.

The most important skill when reading SAST results is distinguishing **where the tool is pointing**, **what the rule message says**, **how data flows toward risk**, **what makes a finding true or false**, and **what constitutes a verifiable fix**. **An underlined location is not necessarily where the bug originates.** An issue transitioned to `Fixed` after a new scan also does not automatically prove security behavior is safe if scan scope or rulesets changed.

This lesson belongs to the **SAST with SonarQube** chapter of module **DEVSECOPS_SAST_DAST**. Learners practice reading SonarQube finding locations, rationales, and remediation guidance; distinguishing **SAST from DAST**; reading/verifying alerts and false positives; coordinating **Semgrep, CodeQL, and OWASP ZAP**; and putting fix verification into **CI/CD**.

> **Scope and versions:** Field names, issue types, severity levels, tab positions, and triage actions may vary by **SonarQube Server/Cloud, version, edition, user permissions, Standard Experience, or Multi-Quality Rule (MQR) mode**. This content describes workflows and terminology currently used in SonarQube Server docs; verify against your running version's UI and documentation. Rule IDs, paths, API responses, numbers, and projects in examples are **simulated** unless explicitly noted. Never active-scan apps or run exploits outside authorized staging/labs; never store secrets/PII in evidence.

## 1. Learning outcomes

After this lesson, you can:

1. Open a SonarQube issue and identify **project, branch/PR, revision, rule key, primary location, secondary locations, execution flow, and issue status**.
2. Distinguish **Bug, Vulnerability, Code Smell, Security Hotspot** in Standard Experience from **Reliability, Security, Maintainability** classifications in MQR mode.
3. Understand how **rule description** differs from issue message and read tabs such as `Where is the issue?`, `Why is this an issue?`, and `How can I fix it?` (where available by version).
4. Trace a **source→propagation→sink** path, recognizing untrusted inputs, wrappers, sanitizers/guards, and root-cause locations.
5. Distinguish **primary location** from fix location; understand secondary locations can be **related code points** rather than always dataflow steps.
6. Interpret **severity/impact, technical debt or effort estimates, CWE/OWASP tags, status, and assignee** without inferring exploitability from a single label.
7. Verify findings against **code, configuration, trust boundaries, call graphs, and runtime evidence**, avoiding hasty false-positive conclusions.
8. Write patches fixing **SQL injection, resource leaks, credential/config pitfalls, and XSS/authorization weaknesses** using sound security principles.
9. Distinguish **issue lifecycle** (`Open/Accepted/False positive/Fixed`) from **Security Hotspot review** (`To review/Acknowledged/Safe/Fixed`), per version.
10. Use **SonarQube for IDE** in connected mode when suitable to locate code on the exact revision; never treat IDE results as replacing server scans.
11. Check **New Code vs Overall Code, Quality Profile vs Quality Gate, PR analysis vs branch analysis**, and conditions causing alerts to "vanish" without code fixes.
12. Produce **FIX_VERIFIED** evidence combining code changes, tests, comparable scans, and supplemental DAST; integrate gates into CI/CD without hiding flaws.

## 2. Start from *analysis context*, not the flagged line

One red dashboard screenshot does not tell you which team, code, or release has a problem. Before opening files, gather:

| Question | Needed evidence | Why it matters |
|---|---|---|
| Which project? | Project key/repository mapping | Avoid fixing the wrong similarly named service |
| Which commit/build? | SCM revision/analysis timestamp | Server may be showing old code analysis |
| Branch or PR? | Branch name/PR target/base | New-code issues differ from overall issues |
| Which engine/ruleset? | Server/analyzer version, Quality Profile | Rule behavior/coverage shifts across versions |
| Did scan complete? | Scanner result + server processing + analysis result | Unfinished upload/CE task leaves UI stale |
| Which languages/files? | File path, source roots, exclusions | Other modules' files may be unscanned |
| Full viewing permissions? | Browse project, issue access, security permissions | Restricted roles may hide hotspots/source |
| Runtime context exists? | Staging/test fixtures and endpoint mappings | SAST path does not mean route is reachable |

Example synthetic metadata:

```yaml
analysis:
  projectKey: lab-orders-api
  branch: feature/secure-search
  commit: abc1234
  analysisKind: pull-request
  analyzerMode: java-ruleset-reviewed
  qualityProfile: lab-java-security-v3
  serverVersion: recorded-by-ci
  serverProcessing: COMPLETED
  sourceScopeVerified: true
```

**Never treat synthetic metadata as a real report.** In real pipelines, these values must come from scanner/server SCM and trusted policy stores, never hand-typed to make dashboards look clean.

### 2.1. UI can display issues from a prior scan

The CLI scanner typically **uploads a report to the server**, and then the server processes it and computes the Quality Gate. Opening the UI too early or looking at the wrong branch can show issues from the previous analysis. Scanner exit code 0 does not prove **the server finished processing** or that the gate PASSED.

### 2.2. New Code is only one slice

On PRs, SonarQube determines changed code to display/gate issues on **new code**. This helps prioritize new changes yet can omit hundreds of old issues in overall code, depending on the Quality Gate. **New Code Clean ≠ entire repository free of vulnerabilities**.

## 3. Distinguish issue types before deciding to fix

In configurations/versions using **Standard Experience**, familiar labels are **Bug, Vulnerability, Code Smell, Security Hotspot**. In **MQR mode**, issues carry impacts across **Reliability, Security, Maintainability**, potentially affecting multiple qualities simultaneously. Check instance mode before comparing severities across dashboards.

| Common type/label | Practical meaning | Decision workflow |
|---|---|---|
| **Bug / Reliability issue** | Code may behave wrongly, resource/logic issues | Inspect occurrence conditions and fix/test |
| **Vulnerability / Security issue** | Pattern/flow with potential security safety impact | Trace source–sink, verify, and fix/triage |
| **Code Smell / Maintainability issue** | Maintainability/readability impacted | Consider tested refactoring |
| **Security Hotspot** | Sensitive code needing **review** per threat model | Review context; conclude Safe/Fixed/keep per workflow |
| **External issue import** if any | Finding imported from external tools | Verify origin tool and semantics; do not equate with native analyzers |

### 3.1. Vulnerability and Security Hotspot **are not the same**

**Vulnerability** warns about a security flaw identified by an analyzer; accuracy/exploitability in actual code still needs verification. **Security Hotspot** marks a point needing **accountable human review**; the hotspot itself does not assert a vulnerability exists.

Examples:

- SonarQube flags cookie creation lacking `Secure`. Verify whether the cookie holds session data, how TLS termination/ingress enforces HTTPS, and actual cookie-setting logic.
- Weak hashing for **passwords** carries very different security meaning from public-file checksums; context dictates remediation.
- Suboptimal regex may be maintainability/reliability, yet if fed untrusted input causing API ReDoS, risk can be much more severe.

### 3.2. Never infer urgency solely from issue type

A Security issue may be unreachable in current environments; a Reliability issue may cause outages in payment flows. Prioritization also weighs **exploit preconditions, asset criticality, exposure, data sensitivity, confidence, blast radius, business impact, and fix cost**.

**Tool severity = one signal**, never CVSS itself, nor a replacement for threat models or authorized risk acceptance.

### 3.3. MQR severity vs Standard severity

Depending on mode/version, UI severity displays via **software quality impacts** or classic issue/rule severity scales. When aggregating across projects, store mode + severity source; never take `Major/High` from two different classification schemes and assume equivalence.

## 4. Opening and locating an issue: basic reading order

Typical workflow in **SonarQube Server**:

1. Open the right **project** and **branch/PR**.
2. Open **Issues** list and select the issue.
3. Identify **rule key**, type/quality impacts, severity, and status.
4. Open details, locate **Where is the issue?** to read the message + **primary location**.
5. If **secondary locations** exist, open each related location and read its message.
6. If an **execution flow** exists, follow steps from **source** to **sink**; do not jump straight to the last line.
7. Read **Why is this an issue?** and rule description to understand risk/violation.
8. Check **How can I fix it?** or version/rule fix guidance; compliant/noncompliant snippets are illustrations, not drop-in patches for every app.
9. Reconcile against code at the **actual commit** and branch before editing.
10. Record minimum evidence and assign owner/triage status.

Exact tab/label names may differ in SonarQube Cloud, Server versions, or IDE. If no flow appears, do not assume "no source exists"; the rule may not emit flows, UI permissions may restrict views, or the analyzer may not model the full path.

### 4.1. Anatomy of an issue card

```text
Project/PR: lab-orders-api / PR-427
Rule key:   java:illustrative-sql-taint-rule
Impact:     Security / High (example; not real issue)
Status:     Open
Assignee:   order-service-owner
Primary:    src/main/java/lab/OrderService.java:87
Message:    User input may influence SQL command construction.
Secondary:
  - OrderController.java:42 : HTTP request parameter source
  - OrderService.java:76    : value propagated to query builder
Flow:
  source HTTP → service argument → concatenation → JDBC SQL sink
```

These fields are **constructed for learning how to read**, not a raw SonarQube API JSON/screenshot; rule key/line numbers are illustrative only.

## 5. Primary location: is the flagged spot always where to fix?

**Primary location** is typically where the main message attaches in code — e.g., the sink execution call, object instantiation, or rule-violating statement. It is **not necessarily where untrusted data enters or where the root cause lives**.

### 5.1. Java/Spring SQL injection example

```java
// Intentionally insecure code — lab use only.
@RestController
class OrderController {
    private final OrderService service;

    @GetMapping("/orders/search")
    List<Order> search(@RequestParam String customer) {
        return service.search(customer);  // HTTP source
    }
}

@Service
class OrderService {
    private final JdbcTemplate jdbc;

    List<Order> search(String customer) {
        String sql = "SELECT id FROM orders WHERE customer = '"
                   + customer + "'";     // Unsafe composition
        return jdbc.query(sql, orderMapper); // SQL sink
    }
}
```

An analyzer may attach **primary** at `jdbc.query(...)`, where data enters the DB; yet the proper fix must **prevent user input from becoming SQL syntax**. Moving the query call or adding comments does not change the root cause.

### 5.2. Primary ≠ root cause ≠ fix location

| Component | Role in example | Possible action needed |
|---|---|---|
| HTTP controller `@RequestParam` | Source | Identify trust boundary and validation |
| `OrderService` string concatenation | Propagation/root cause | Stop concatenating input into SQL |
| `jdbc.query(sql, ...)` | Sink/possible primary location | Switch to parameterized API |
| Repository helper | Alternative fix location | Design API accepting bound values only |
| Regression test | Proof of fix | Verify preserved functionality and SQL safety |

Fixing **at the API design layer** can outperform patching dozens of callsites, provided semantics do not break and warnings are not merely hidden.

### 5.3. Verify whether a location still maps to HEAD

SonarQube analyzed commit `A`; the developer is viewing commit `B` with shifted lines, so line 87 may hold different logic. Before identifying code by line number:

- Compare commit SHA and branch.
- Use path/file context, method signatures, and surrounding code.
- Check issue details/SCM attribution and source/sink snippets if permitted.
- Use **Open in IDE**/**connected mode** when suitable, while still verifying branch match.
- If code changed, rescan the exact commit before calling an issue fixed or stale.

**Never patch a numeric line blindly without verifying the logical function.**

## 6. Secondary locations: secondary points are not always a flow

A rule can report **secondary locations** when a violation spans multiple points: declaration and use, resource open/close calls, duplicate literals, source/sink steps, or contributing statements.

### 6.1. Resource lifecycle example

```java
void readReport(Path path) throws IOException {
    InputStream stream = Files.newInputStream(path); // Location A
    if (shouldReturnEarly()) {                      // Location B
        return;
    }
    consume(stream);                                 // Location C
    stream.close();                                  // Location D
}
```

A resource-leak issue may point at **stream open** or an **early return path**, with secondary locations explaining open/escape/close. This is not injection source→sink taint. Primary/secondary serve to explain **which rule was violated**.

### 6.2. How to navigate secondary locations

For each location:

1. Read that location's annotation/message, not just its line number.
2. Note its role: declaration, condition, path step, use, sink, fix candidate.
3. Trace control flow: which branches actually execute?
4. If code spans files, open the right module/callsite.
5. Check paths with exceptions/early returns or `finally` cleanup.
6. Keep evidence minimal; never copy full source into public tickets.

**Secondary locations** may list multiple points **not ordered by dataflow**. Only when Sonar displays an **execution flow** should steps be read sequentially as a path.

### 6.3. One issue can have multiple flows

A vulnerability or resource bug may have multiple valid paths reaching the same primary location. Do not fix one path and assume the whole issue is resolved while another path still hits the sink or leaks cleanup. Inspect all displayed flows plus real paths not yet modeled.

## 7. Execution flow: reading from *source* to *sink*

For issues with **dataflow/taint analysis**, SonarQube can show steps from where data arrives (**source**) through intermediate handling to a sensitive call (**sink**). That is static **candidate** evidence, not a successful runtime exploit.

```mermaid
flowchart TD
    A["Source\nHTTP parameter customer"] --> B["OrderController.search(customer)"]
    B --> C["OrderService.search(customer)"]
    C --> D["SQL concatenation\nunsafe composition"]
    D --> E["Sink\nJdbcTemplate.query(sql, ...)"]
    E --> F["Candidate SQL injection"]
    S["Parameterized statement + bind values"] -.->|"Remediation"| E
```

### 7.1. Four mandatory questions for every dataflow

1. **Source**: Can data be controlled by an untrusted user/actor? `@RequestParam`, JSON body, file upload, queue message, stored DB content?
2. **Propagation**: How was data transformed? String concat, serialization, wrappers, aliases, method calls, async?
3. **Sanitizer/barrier**: Is there a guard actually preventing that flaw class? `trim()` is not an SQL sanitizer; HTML escaping does not make strings safe for SQL.
4. **Sink**: Does the API treat input as sensitive syntax/path/HTML/command? Is parameter binding or context-right escaping applied?

### 7.2. A flow proves neither exploitability nor reachability

A static analyzer may not know:

- Deployment branch/feature flag conditions.
- Proxies/gateways/security filters in other modules.
- Runtime caller/tenant permissions.
- Normalization/sanitization performed by insufficiently modeled libraries.
- Whether an API wrapper internally validates or binds parameters.
- Whether code is reachable in production builds.
- Whether cross-service paths via queues/HTTP are modeled.

**Do not dismiss a finding just because you cannot exploit it immediately**; check assumptions and coverage. Equally, never label "exploited" from a static path alone.

### 7.3. Example path annotation template

```yaml
issueInvestigation:
  issueAlias: SQLI-ORDER-001
  analyzedCommit: abc1234
  primary:
    role: sink
    file: OrderService.java
    line: 87
  source:
    entrypoint: "GET /orders/search"
    input: "customer"
    trust: UNTRUSTED
  flow:
    - "Controller.search(customer)"
    - "Service.search(customer)"
    - "SQL string concatenation"
    - "JdbcTemplate.query(raw SQL)"
  sanitizerObserved: false
  frameworkGuardUncertainty: REVIEW_PENDING
  verdict: CANDIDATE_REQUIRES_VALIDATION
```

This is a **lesson-designed schema**, not SonarQube Web API output and not a real finding.

## 8. Rule key, message, and guidance: read in three layers

A SonarQube rule has an **identifier**, "why" rationale, noncompliant/compliant examples, and fix guidance. An issue is **an application of that rule to concrete code**.

| Layer | Question | Watch out for |
|---|---|---|
| **Rule ID/key** | Which rule fired? | Do not infer from severity; open description |
| **Issue message/location** | Which line and why flagged here? | Message may attach to a single expression |
| **Rule rationale** | What is the common mechanism/impact? | May describe generic scenarios |
| **Fix guidance** | What fix fits each context? | Must adapt to framework and behavior |
| **Actual evidence** | In this project, are source/sink/guards true? | Requires code review and tests |
| **Runtime impact** | Do endpoint/tenant/role create risk? | DAST/API tests when needed |

### 8.1. "Why is this an issue?" does not replace root-cause review

For example, a **weak hash function** rule may explain why MD5 fails for password storage; yet if code only computes a non-security checksum for public files, read the security rationale in actual context. Do not blindly swap every MD5 call without checking protocol/compatibility; passwords need dedicated password hashing (Argon2id/bcrypt/PBKDF2 per policy), salts, and migration.

### 8.2. "How can I fix it?" is guidance, not an unconditionally safe patch

A fix sample may:

- Omit business validation for brevity.
- Miss exception/timeout handling.
- Ignore project-proprietary wrappers.
- Not address rollout/legacy-data migration.
- Satisfy one rule without covering the whole threat model.

Use guidance to establish the **principle**, then write regression tests, verify side effects, and run code review.

### 8.3. AI CodeFix / AI-suggested fixes need human review

Some versions/editions offer AI-suggested fixes (possibly an `AI CodeFix` tab). Do not assume every project has it, or that suggested patches are secure and compile. For restricted-sharing source code, check policies on sending code to external/related services before enabling. Reviewers must check semantics, tests, license/consent, and security invariants.

## 9. Follow risk categories; never apply one "fix" to every type

| Alert group | Possible primary location | Common root cause | Right fix direction |
|---|---|---|---|
| SQL injection | SQL execution call | Untrusted input concatenated into query syntax | Bind parameters, allowlist identifiers |
| Command injection | Process execution | String concatenation into shell commands | Argument arrays, avoid shell, strict allowlists |
| Path traversal | File read/write | Client path escapes root or follows symlinks | Canonical root checks, OS permissions, safe handles |
| XSS | DOM/HTML rendering sink | Untrusted data becomes active markup | Contextual output encoding/safe sinks |
| SSRF | HTTP client call | Untrusted URL fetches internal resources | Destination allowlists, redirect/DNS/egress protections |
| Resource leak | Stream/connection open/return | Left open on some control paths | Try-with-resources, proper `finally` semantics |
| Null dereference | Dereference expression | Missing invariant/null check | Null-safe design and tests |
| Hardcoded secret | String literal/config | Credentials committed in source | Revoke/rotate, secret manager, prevent recurrence |
| Weak crypto | Cipher/hash API | Algorithm/key/IV mismatch for purpose | Context-safe protocols/primitives |
| Cookie Security Hotspot | Cookie creation/header | Secure/SameSite/HttpOnly/transport context | Review cookie sensitivity + HTTPS policy |
| Authorization/BOLA | Unscoped object lookup | Missing role/owner/tenant checks | Trusted subject + object policy, A/B tests |
| Maintainability smell | Duplicated/complex code | Code structure impedes safe edits | Tested refactoring preserving security behavior |

**These are investigation starting points**, not claiming SonarQube supports every category across every language/edition. DAST only sees reachable flows; SAST can surface code paths DAST never hit.

## 10. Practice 1: fixing SQL injection at the root cause

### 10.1. Code before fix

```java
@Service
class OrderService {
    private final JdbcTemplate jdbc;

    List<Long> findIds(String customer) {
        String sql =
            "SELECT id FROM orders WHERE customer_name = '" +
            customer + "'";
        return jdbc.query(sql, (rs, rowNum) -> rs.getLong("id"));
    }
}
```

Note this is an **intentionally insecure lab fixture**. Never put this method into real services or run on customer data.

### 10.2. Fix with bind parameters

```java
@Service
class OrderService {
    private final JdbcTemplate jdbc;

    List<Long> findIds(String customer) {
        return jdbc.query(
            "SELECT id FROM orders WHERE customer_name = ?",
            (rs, rowNum) -> rs.getLong("id"),
            customer
        );
    }
}
```

Here the fixed query string uses placeholder `?`; `customer` passes as a **bound value**, never concatenated into SQL syntax. Confirm the `JdbcTemplate.query` overload actually binds parameters as illustrated in your Spring version.

### 10.3. Why is manual regex/escaping not the preferred choice?

- SQL spans many dialects and encodings; manual quote escaping easily misses cases.
- Replacing `'` with `''` in one layer does not prevent SQL injection in another layer.
- Blocking one "dangerous payload" fails against other injection classes.
- `trim()`, `replaceAll()`, and HTML encoding do not guarantee SQL safety.
- Parameter binding secures **values**; dynamically chosen **identifiers/order-by** clauses require column/direction allowlists.

### 10.4. Tests to verify

- **Positive behavior:** queries containing harmless quotes in customer names still execute as literal values (no unexpected syntax errors).
- **Result correctness:** returned records match the exact customer without altering search semantics.
- **SQL execution:** DB integration tests confirm the driver receives bind values instead of concatenated strings.
- **Security regression:** static rules still flag unsafe fixtures while fixed code shows no flow into raw SQL sinks.
- **Comparable scanner run:** use identical source scope/ruleset and exact commit, avoiding suppressions.
- **DAST if needed:** authorized staging synthetic data and test accounts, no destructive payloads.

### 10.5. Never "fix" by renaming a method

If SonarQube keys a rule on `jdbc.query`, wrapping the call inside `queryHelper(sql)` may make the finding vanish if the analyzer fails to trace across the helper; yet the root cause remains. **Finding disappearance ≠ vulnerability fixed**.

## 11. Practice 2: reading secondary locations of a resource leak

An unclosed-resource rule may flag **resource acquisition** and point to **return/exception paths** as secondary locations. The goal is not adding `close()` on one line to silence alerts, but ensuring lifecycle safety across all control paths.

### 11.1. Code before fix

```java
void process(Path path) throws IOException {
    InputStream stream = Files.newInputStream(path);

    if (shouldSkip()) {
        return; // Resource may stay open.
    }

    parse(stream);
    stream.close(); // Not reached when parse throws.
}
```

Here `newInputStream` acquires the resource; `return` skips cleanup; `parse` can throw; `close` fails to guard all paths. A Sonar rule may place primary/secondary markers on different lines depending on engine and rule.

### 11.2. Fix using try-with-resources

```java
void process(Path path) throws IOException {
    try (InputStream stream = Files.newInputStream(path)) {
        if (shouldSkip()) {
            return;
        }
        parse(stream);
    }
}
```

Try-with-resources guarantees `close` on scope exit per Java semantics, whether returning normally or throwing. Check **ownership**: if the stream is handed off to a caller/consumer for ongoing use, do not close it prematurely.

### 11.3. Regression checks

- Success path reads data properly.
- `shouldSkip` path closes the resource.
- When `parse` throws, the stream still closes.
- No double-close/early-close breaks clients.
- Scan uses identical Java module/ruleset/source revision, never ignoring the file to "fix".
- Review all secondary paths, not just one displayed path.

**Primary location is not automatically the fix site:** root cause is incomplete resource lifecycle management.

## 12. Practice 3: Security Hotspot on cookies

A hotspot about a missing `Secure` attribute requires checking **what the cookie carries and under what conditions browsers/runtime send it**, rather than assuming every unflagged cookie is confirmed exploitation.

### 12.1. Pseudocode

```java
Cookie cookie = new Cookie("qa_session", sessionId);
cookie.setHttpOnly(true);
cookie.setPath("/");
response.addCookie(cookie);
```

The cookie sets `HttpOnly` yet lacks explicit `Secure`. Team must verify:

1. Is it a sensitive session credential?
2. Does the site always enforce HTTPS, and where is TLS terminated?
3. Does the app/ingress/framework add `Secure` on final responses?
4. Can browsers ever send the cookie over plain HTTP?
5. Do `SameSite`/Domain/Path/expiration satisfy auth/CSRF policies?
6. Are password reset/session fixation/logout behaviors affected?

### 12.2. Fix when the cookie needs `Secure`

```java
Cookie cookie = new Cookie("qa_session", sessionId);
cookie.setHttpOnly(true);
cookie.setSecure(true);
cookie.setPath("/");
response.addCookie(cookie);
```

Centralizing cookie configuration via Spring Boot/Spring Security may beat per-controller settings, provided it matches deployment. `Secure` does not replace HTTPS/HSTS/CSRF/session rotation; modern browsers generally require `Secure` alongside `SameSite=None`.

### 12.3. DAST verifying actual headers

```http
HTTP/1.1 200 OK
Set-Cookie: qa_session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
```

This is an **illustrative** response, not a real ZAP capture. On authorized staging, inspect final HTTP responses past ingress/CDN/proxies without saving real cookie values. If app code omits `Secure` yet the edge proxy enforces safe flags, obtain **runtime/config evidence** before reviewing the hotspot `Safe`. Never select `Safe` just because a comment claims "always HTTPS".

## 13. Practice 4: path traversal and root boundaries

```java
@GetMapping("/reports/{name}")
ResponseEntity<Resource> download(@PathVariable String name) {
    Path candidate = uploadRoot.resolve(name);
    return serveFile(candidate);
}
```

A finding might point to `resolve` or `serveFile`, yet the root cause is a client-controlled path escaping allowed directories or accessing another tenant's object.

### 13.1. Lexical boundary fix direction

```java
Path root = uploadRoot.toRealPath();
Path candidate = root.resolve(name).normalize();

if (!candidate.startsWith(root)) {
    throw new AccessDeniedException("Outside allowed root");
}

// Must also handle symlinks, TOCTOU and permissions in file-opening flow.
```

`normalize` + `startsWith` provides **lexical path** defense, insufficient by itself against symlinks, TOCTOU race conditions, malicious zip extraction, or OS permission bypasses. Use canonical filesystem strategies/safe handles and test inside sandboxes.

### 13.2. Allowed path does not mean allowed object

Tenant B's private file may sit inside the valid root directory. If A downloads it, that is **object-level authorization/BOLA**, not necessarily path traversal. Pair source review with A/B API tests to verify tenant/owner policies.

## 14. Practice 5: Spring authorization and finding limits

Example candidate identified by custom/external rules:

```java
@PreAuthorize("hasRole('VIEWER')")
@GetMapping("/documents/{id}")
DocumentView get(@PathVariable String id) {
    return service.findById(id);
}
```

**Do not claim default SonarQube has a rule detecting BOLA on the code above.** This example teaches reading findings and SAST limits. `hasRole("VIEWER")` checks part of **function-level authorization**, without proving VIEWER Alice may read VIEWER Bob's private document.

### 14.1. Questions when opening the issue

- Does `id` actually come from the client?
- Does `findById` filter `tenantId`/`ownerId` or check share grants?
- Do other policies exist in services/filters/aspects/DB Row-Level Security?
- Are principal/tenant claims sourced from trusted authentication or client-supplied headers?
- For public/shared endpoints, does expected policy differ from private?
- Does the rule understand context or merely match the name `findById`?

### 14.2. API test matrix

| User | Object | Expected |
|---|---|---|
| Alice VIEWER, tenant Alpha | Alice's private doc | ALLOW |
| Bob VIEWER, tenant Alpha | Bob's private doc | ALLOW |
| Alice VIEWER, tenant Alpha | Bob's private doc | DENY |
| Alice VIEWER, tenant Alpha | Bob's shared doc with READ grant | ALLOW READ |
| Alice VIEWER, tenant Alpha | Tenant Beta private doc | DENY |
| Anonymous | Alice's private doc | DENY |

**Positive controls** A→A and B→B must pass. If every request returns `401`, that is `AUTH_NOT_VERIFIED`. If B→B returns `404`, object B may be missing; never claim A→B denial proves policy.

### 14.3. Fix direction at the query boundary

```java
// Owner-only illustration; shared/tenant admin requires separate policy.
Optional<Document> findByIdAndTenantIdAndOwnerId(
    String id, String tenantId, String ownerId);
```

`tenantId` and `ownerId` must derive from trusted server-side principals, never self-declared body/query/header fields. When policies allow sharing or admins, expand logic carefully rather than rejecting legitimate requests.

### 14.4. When is it a false positive?

A heuristic flagging "no owner check in controller" may be a false positive if the service or RLS enforces it across all paths. Yet you must prove it via source/config and runtime A/B positive/negative controls before dismissing; saying "Spring Security handles everything" is insufficient.

## 15. Triage workflow from alert to decision

```mermaid
flowchart TD
    A["SonarQube issue"] --> B["Verify project, branch, commit, scan"]
    B --> C["Read rule + primary/secondary/flow"]
    C --> D["Inspect source/sink/guard and API semantics"]
    D --> E{"Rule claim correct?"}
    E -->|"No, proven"| F["False-positive review\nreason/evidence"]
    E -->|"Yes"| G{"Fix now?"}
    G -->|"Yes"| H["Fix root cause + regression tests"]
    G -->|"Deferred with authority"| I["Accepted risk\nowner/expiry/control"]
    G -->|"Unclear"| J["More evidence\nINCONCLUSIVE"]
    H --> K["Comparable rescan + DAST if relevant"]
    K --> L{"Verified?"}
    L -->|"Yes"| M["FIX_VERIFIED"]
    L -->|"No"| J
```

### 15.1. Four labels that are not interchangeable

| Decision label | Meaning | Does NOT mean |
|---|---|---|
| **Valid issue** | Rule claim is accurate and risk path is substantiated | Exploited in production |
| **False positive** | Analyzer misread context/risk claim | Whole rule family is useless |
| **Accepted risk** | Real risk deferred under authority | Vulnerability is fixed |
| **Fix verified** | Code and tests show root cause remediated | Whole system is vulnerability-free |
| **Inconclusive** | Insufficient evidence or incomplete scan | False positive / fixed |

Never click `False positive` just because triage time is short.

### 15.2. Simulated investigation ticket

```yaml
triage:
  issueAlias: ORDER-SQL-001
  tool: SonarQube
  project: lab-orders-api
  analyzedCommit: abc1234
  branch: feature/secure-search
  ruleKey: java:illustrative-sqli
  primaryLocation: "OrderService.java:87"
  flow:
    source: "OrderController.search(customer)"
    propagation: "SQL concatenation"
    sink: "JdbcTemplate.query(raw text)"
  hypothesis: SQL_INJECTION
  confidence: NEEDS_VERIFICATION
  owner: orders-team
  reviewer: appsec-reviewer
  proposedFix: "Prepared/bound SQL query + regression tests"
```

**Lesson-defined schema**, not raw SonarQube JSON. Avoid placing raw private source/snippets/PII/tokens in public tickets.

## 16. Issue lifecycle: Open, Accepted, False positive, and Fixed

In modern SonarQube Server, **regular issues** may transition across these statuses (exact UI labels and permissions depend on version/instance):

| Status | UI meaning | Accurate security assessment |
|---|---|---|
| **Open** | Analyzer detected an issue needing action | Needs triage per rule/context |
| **Accepted** | Authorized user chose to defer/not fix | Risk may still exist |
| **False positive** | Authorized user proved analyzer erred | Requires evidence and reviewer |
| **Fixed** | Server judged issue no longer detected after new scan | Must verify coverage and patch |

Some older versions had different statuses or resolutions like `Confirmed`; do not apply legacy UI docs blindly to all versions. Manual transitions typically require corresponding issue-management permissions.

### 16.1. Accepted is not a way to "fix" issues

Some metrics/gate ratings exclude `Accepted` issues; **that is a governance choice**, not removing the vulnerability. Require:

- Risk owner and authorized approver.
- Evidence of exploit conditions, impact, scope, and duration.
- Justification for deferral and compensating controls.
- Expiration date / re-evaluation trigger.
- Ticket linked to root cause; protect audit trail.
- Dedicated `RISK_ACCEPTED` status in the risk register.

Once expired, reopen/re-evaluate; never leave accepted risks open-ended.

### 16.2. False positive must refute the rule's claim

A rule flags SQLi because source→sink lacks binding. If the callsite uses a **genuinely parameterized** query, the analyzer may have hit a model false positive. Verify API implementation and tests, not merely `safe` in a method name. If the rule enforces a maintainability policy (e.g., forbidding raw calls), literal matches may still be valid even without exploitable SQLi.

### 16.3. Fixed is a hint, not full proof

SonarQube tracks issues across scans and automatically marks `Fixed` when an issue disappears. Yet findings can disappear because:

- File was excluded/not analyzed by the scanner.
- Rule/Quality Profile changed or was deactivated.
- Parser/analyzer changed.
- Source code sits in a module no longer built/extracted.
- Scan ran on the wrong branch/PR.
- Taint model lost track across a new helper.
- External report failed to upload.
- Code was merely renamed/moved, breaking mapping.

Thus require a separate **FIX_VERIFIED**: root-cause code change, passing regression tests, comparable scan, and runtime tests when needed.

### 16.4. Bulk triage caution

With 50 findings on the same rule, never bulk-mark `False positive` before clustering by **method/route/source–sink**. 40 instances may be safe via parameter binding while 10 use raw SQL. Track finding identity by root cause so multiple paths are not hidden.

## 17. Security Hotspots have a separate lifecycle

**Security Hotspots** require human review of sensitive code to decide whether fixes or safeguards apply. On several SonarQube Server versions, the lifecycle includes **To review**, **Acknowledged**, **Fixed**, **Safe**.

### 17.1. Hotspot review workflow

1. Open hotspot on exact project/branch and commit.
2. Read `What's the risk?` and impact category.
3. Read `Assess the risk`/`Ask Yourself Whether` per current UI.
4. Inspect environment and data sensitivity: cookies, crypto, auth, remote calls...
5. Read `How can I fix it?` or secure coding guidance.
6. If verified safe, record evidence and set review status `Safe`.
7. If fix needed, apply patch, test behavior, and review `Fixed`.
8. If action needed yet unfinished, use `Acknowledged`/`To review` per workflow.
9. Record owner/reviewer/timestamp and test links; never leave `To review` stale.
10. If tied to runtime headers/sessions, verify via staging/DAST.

### 17.2. Safe hotspot differs from false-positive vulnerability

A hotspot may **rightly flag code needing review**, yet context review shows it safe—not an analyzer mistake. For vulnerabilities, `False positive` means the rule's conclusion on that instance is wrong. Separate the two in reports, since metrics and permission workflows differ.

### 17.3. Review priority is not a CVSS score

Hotspots carry review priorities by risk category to help teams prioritize **inspection**, not asserting exploitability. A High-priority hotspot can still be Safe when proven controls hold; conversely, a Low-priority hotspot can become serious in specific contexts.

## 18. Analyzing false alarms and missing coverage

### 18.1. Four common causes of false positives

- **Wrong source/trust:** Input treated as untrusted is actually a server-supplied enum/constant.
- **Wrong sink semantics:** Wrapper named raw actually parameterizes internally, or analyzer conflates two overloads.
- **Missing sanitizer/guard model:** Policy-compliant guard lives in another layer.
- **Infeasible control flow:** Path lies in a branch unreachable under verified builds/configs.

These possibilities must be **proven**, never guessed just to dismiss.

### 18.2. Arguments insufficient to mark false positive

| Argument | Problem |
|---|---|
| "Internal API only" | Internal callers may be untrusted |
| "Already authenticated" | Authentication does not check owner/tenant |
| "Has `@Valid`/regex validation" | Validation does not replace SQL binding, SSRF allowlists, or authorization |
| "No exploit found" | Tests may have used wrong inputs/roles/routes |
| "ID uses UUID" | Does not replace object-level authorization |
| "ZAP 0 alerts" | DAST may not have logged in or reached endpoints |
| "CI green" | Gate may cover only new code or narrowed rulesets |
| "Low severity" | Service-specific business impact may be high |
| "IDE did not flag" | Local rule scope differs from server |
| "Already Accepted" | Risk has not been eliminated |

### 18.3. Scanner false negatives differ from issue false positives

A specific issue may be a false positive while **the analyzer still misses** many other root causes. Coverage gap causes:

- Java/Spring multi-module build missing sources.
- Quality Profile disables relevant rules.
- Overly broad scanner exclude patterns.
- AST parser/extractor fails on language syntax version.
- Taint tracking breaks across framework wrappers, async, or reflection.
- Tool/edition lacks a rule family.
- Source lives only in runtime config/secret managers.
- DAST lacks protected sessions or fixtures.

When no finding appears, record `NOT_OBSERVED_WITH_SCOPE`, never `SECURE`.

## 19. Triage by risk rather than severity alone

| Assessment dimension | Practical question |
|---|---|
| Exposure | Public, private network, build-time, or test-only? |
| Auth required | Anonymous, VIEWER, ADMIN? |
| Data sensitivity | PII, financial, credentials, private tenant objects? |
| Source trust | User-controlled, header, queue, DB-stored value? |
| Reachability | Is method activated by routes/feature flags? |
| Blast radius | Single account, multiple tenants, whole cluster? |
| Preconditions | Needs special conditions or ordinary input? |
| Existing controls | RLS, egress, allowlist, sanitizer, WAF, audit? |
| Confidence | Source→sink trace and runtime fixtures verified? |
| Fix cost | Local patch, API design, migration, or protocol change? |
| SLA | Critical business service, deadlines, policy exceptions? |

A low-severity SonarQube finding on a customer-data upload flow may outrank a maintainability smell in test code. Conversely, a severe maintainability smell is not automatically security-critical.

### 19.1. One issue with multiple tool observations

Semgrep points to SQL string concat, CodeQL traces HTTP→SQL, SonarQube places primary at the JDBC sink. This can be **one logical issue** with three observations. Deduplicate by root cause/risk path while retaining tool/rule/version evidence, rather than summing into three vulnerabilities.

### 19.2. One sink can have multiple risk paths

If two different endpoints reach the raw SQL sink with different guards and data transformations, check **both paths**. Never deduplicate away evidence of a still-exposed entrypoint.

## 20. SonarQube for IDE: connecting to read the right code

SonarQube for IDE supports surfacing issues inside editors plus **Connected Mode** workflows syncing rules/projects with SonarQube Server or Cloud per version/plugin.

### 20.1. Recommended workflow

1. Open the right repository and branch/commit.
2. Configure project binding to the exact instance.
3. Sync rule configuration if supported.
4. Use `Open in IDE` from issue details when available.
5. Read callsites and surroundings; open secondary locations if shown.
6. Fix root cause, run unit/integration tests.
7. Commit patch, let server scan/Quality Gate analyze the exact revision.
8. Verify post-fix status; do not rely solely on IDE diagnostics.

### 20.2. Local IDE results do not replace server scans

- IDE may be at HEAD while server scanned an earlier commit.
- Some server-only/taint flows do not render fully in IDE.
- Branch matching may rely on heuristics.
- Local settings can diverge from server Quality Profiles if disconnected or unsynced.
- IDE lacks full CI build/extraction context.
- An issue absent in IDE does not prove the server issue is a false positive.

## 21. Quality Profile and Quality Gate: two distinct tools

**Quality Profile** determines **which rules apply to a language/project**. **Quality Gate** is the **set of conditions for accepting analysis results** (e.g., new-code quality/security/coverage per policy).

| Concept | Role | If changed |
|---|---|---|
| Quality Profile | Enable/disable/tune rules per language | Findings appear/vanish with zero code change |
| Rule definition | Describes violations and fixes | Semantics may change on analyzer upgrades |
| Quality Gate | Defines PASS/FAIL conditions | Gate flips green/red despite identical issue counts |
| New Code Definition | Defines new-code boundary | Set of gated issues changes |
| Analysis Scope | Include/exclude source/test/generated files | Scanner may skip risk paths |
| Issue status | Open/Accepted/False positive/Fixed | Alters metrics/triage without code edits |
| Security Hotspot review | To review/Safe/Fixed... | Review metrics differ from regular issues |

### 21.1. Trap of "no more issues" from deactivating rules

Example:

```text
Run A:
  Quality Profile: java-sec-v3
  Rule: SQLi taint enabled
  Issue: OrderService.java:87

Run B:
  Quality Profile: java-lite-v4
  Rule: SQLi taint disabled
  Issues: 0

Wrong:
  "SQLi has been fixed."

Correct:
  "Rule coverage reduced; remediation not proven."
```

### 21.2. New Code vs Overall Code

PR analysis typically focuses on changes relative to target branch, while overall code holds historical issues. A Quality Gate setting conditions only on **new code** can PASS even while main carries accepted/legacy vulnerabilities. Dashboards must separate both axes; never equate Quality Gate PASS with **all issues fixed**.

## 22. Scanner execution, server processing, and Quality Gate

SonarQube typically separates at least three milestones:

1. **Scanner:** ingests source/config, generates and uploads analysis report.
2. **Server Compute Engine / processing:** processes report, updates issues, computes metrics/gate.
3. **Consumer:** CI/PR decoration/dashboard receives server verdict.

```mermaid
flowchart TD
    A["Checkout target commit"] --> B["Build and Sonar scanner"]
    B --> C["Upload report"]
    C --> D["Server processing task"]
    D --> E["Issues / metrics / Quality Gate"]
    E --> F["CI merge/release decision"]
    C -.->|"upload failed"| G["SCAN_FAILED"]
    D -.->|"task failed/stale"| G
    F --> H["AppSec review + remediation"]
```

### 22.1. Quality Gate wait

Some SonarQube Scanner workflows support parameters:

```properties
sonar.qualitygate.wait=true
sonar.qualitygate.timeout=300
```

Per SonarQube Server docs, enabling `sonar.qualitygate.wait` makes the scanner wait for Quality Gate status and fail the pipeline if the gate fails; set timeout to match workload. Without it, pipelines checking only scanner exit code can get a **false PASS before server processing finishes**. Verify actual CI plugin behavior/version; gate wait does not replace verifying **scope and source revision**.

### 22.2. Three distinct states

```text
scannerUploadStatus: COMPLETED
serverProcessingStatus: COMPLETED
qualityGateStatus: PASSED

Insufficient to claim:
  all security bugs fixed
  all critical files/rules covered
  accepted risks no longer exist
  runtime authorization confirmed
```

If server processing times out or errors, mark `INCONCLUSIVE/SCAN_FAILED`, never turning it into `qualityGateStatus: PASSED`.

## 23. Reading Web API results without losing context

When pushing findings to issue trackers or building CI reports, SonarQube offers a **Web API** per version/edition. Read **your exact instance's API documentation**, as endpoints, schemas, paging, auth, and fields change across versions.

### 23.1. Fields worth capturing conceptually

| Field needed in report | Meaning | Notes |
|---|---|---|
| Server/project/branch/PR | Analysis origin | If blank or wrong → do not assign finding |
| Issue key | Observation ID in Sonar | Do not assume permanent root-cause ID |
| Rule key | Detecting rule | Include rule/profile version |
| Issue type/impacts | Security/reliability/maintainability | Follows MQR/Standard mode |
| Severity | Prioritization signal | Not CVSS itself |
| Component/file path | Source file containing primary | Redact sensitive paths if unneeded |
| Primary text range | Start/end location | Line numbers can drift |
| Secondary locations/flows | Sources, propagation, or related points | Absence does not prove safety |
| Message | Why rule fired | Separate from root cause |
| Status/assignee | Triage status | Accepted/False positive are not Fixed |
| Analysis timestamp/revision | Provenance | Match exact branch/commit |
| Security Hotspot review | Separate hotspot status | Do not merge into issue lifecycle |
| Quality Gate status | CI policy outcome | May reflect new code only |

### 23.2. Illustrative JSON record (not standard Web API schema)

```json
{
  "illustrativeOnly": true,
  "project": "lab-orders-api",
  "analyzedCommit": "abc1234",
  "branch": "feature/secure-search",
  "issueKey": "FAKE-ISSUE-427",
  "rule": "java:illustrative-sqli",
  "status": "Open",
  "primary": {
    "component": "OrderService.java",
    "startLine": 87,
    "kind": "sink"
  },
  "secondary": [
    {
      "component": "OrderController.java",
      "line": 42,
      "kind": "source"
    },
    {
      "component": "OrderService.java",
      "line": 76,
      "kind": "propagation"
    }
  ],
  "triageDecision": "REVIEW_REQUIRED"
}
```

When exporting from the real API, never blindly map every `secondary location` to `source`. For many rules, secondary locations indicate code-smell or resource-lifecycle points, **not taint flows**.

### 23.3. Protecting data during sync

- Use least-privilege API tokens; never place tokens in URLs.
- Query only authorized projects; do not dump issues across all repos.
- Never log bearer tokens, cookies, raw source snippets, or PII.
- Use redacted summaries on broad dashboards, storing raw evidence in restricted stores.
- Handle pagination/errors/rate limits per real API; never treat empty responses from auth failures as "0 findings".
- Record source URL/commit/analysis ID so authorized reviewers can trace back.
- When importing external analyzer reports (Semgrep/CodeQL SARIF), track **which tool originated the finding** and distinct rule semantics.

## 24. How to verify a fix: three non-skippable layers

A patch counts as remediation across **three independent layers**:

**Layer 1 — Code-level correctness:** root cause eliminated, safe API semantics, code review PASS.

**Layer 2 — Static analysis validity:** SonarQube issue gone on a **comparable** scan with intact Quality Profile/rules/scope; Semgrep/CodeQL (if required) still flag unsafe fixtures.

**Layer 3 — Runtime security behavior:** integration/DAST/API tests on staging match build, roles/tenants, and synthetic data pass.

```mermaid
flowchart LR
    A["Original finding\nrule + primary + flow"] --> B["Root-cause patch"]
    B --> C["Unit/integration tests"]
    C --> D["Comparable SAST rescan"]
    D --> E["DAST/API checks if relevant"]
    E --> F["Reviewer evidence"]
    F --> G["FIX_VERIFIED"]
```

### 24.1. What does "comparable" mean?

Compare two runs under matched conditions:

- Same repository/project key and corresponding module scope.
- Old/new commits clearly identified.
- Quality Profile/ruleset or rule deltas documented.
- Analyzer/engine version and capabilities equivalent or regression-tested.
- Source includes/excludes and language support stable.
- Build profile/annotation-generated code retained.
- Branch/new-code definitions properly understood.
- External tool import/report pipelines not disabled.
- Issue suppressions/risk acceptances not unauthorizedly modified.

If rules legitimately changed, **document the differences** rather than pretending runs are identical while claiming fixed.

### 24.2. Repeat minimal failing case

For SQL injection:

```text
Before:
  Query concatenates HTTP input into SQL syntax.
  Synthetic input with quote causes unexpected parse behavior.
  SAST path links request parameter to SQL query.

After:
  Query uses prepared statement and bound parameter.
  Same input is treated as data, not SQL syntax.
  Unit/integration test validates expected results.
  SAST same risk rule/source scope no longer reports this flow.
  Positive unsafe fixture is still detected by scanner.
```

Pick **non-destructive** test inputs on authorized staging. DAST is not for firing destructive payloads at production.

### 24.3. What if the finding vanishes without a code fix?

Mark `COVERAGE_CHANGE` or `INCONCLUSIVE_COVERAGE`, investigating rule deactivation, ignored files, build changes, profiles, and issue tracking before calling FIX_VERIFIED.

### 24.4. What if the finding remains yet code is safe?

Mark `REVIEW_REQUIRED`, checking API semantics, taint dataflow, and runtime evidence. If proven an analyzer false positive, triage via `False positive` with rationale/evidence and add a regression rule test if possible. Never disable the entire security rule.

## 25. Using SonarQube with Semgrep, CodeQL, and ZAP without double-counting

| Tool | Strong evidence | Limitations to remember |
|---|---|---|
| **SonarQube** | Rule violations, issue locations, secondary/flow where supported, maintainability/quality signals | Blind to many runtime contexts/owner policies |
| **Semgrep** | Language/engine pattern and taint rules, custom detection | Depends on rule/source-sink modeling, scan scope |
| **CodeQL** | Source-level queries, databases, and dataflow paths | Depends on extraction, library models, query scope |
| **OWASP ZAP** | HTTP/browser/API observations on running apps | Blind to business authorization; needs auth/scope |
| **API/Playwright tests** | User-role/tenant/object policy and behavior fixtures | Covers only written scenarios |
| **Manual code review** | Guard, invariant, and business-context analysis | Needs repeatable evidence to reduce subjectivity |

### 25.1. Logical finding instead of summing alerts

Suppose three scanners point at `OrderService.findIds` concatenating input into SQL. Open **one root-cause ticket** with references:

```yaml
logicalFinding:
  alias: ORDERS-SQLI-001
  rootCause: "HTTP input concatenated into SQL command"
  owner: orders-team
  observations:
    - tool: SonarQube
      position: "OrderService.java:87"
      kind: SAST_ISSUE
    - tool: Semgrep
      position: "OrderService.java:76"
      kind: SAST_PATTERN
    - tool: CodeQL
      path: "Controller -> Service -> JDBC"
      kind: SAST_DATAFLOW
    - tool: ZAP
      state: NOT_RUN
  fixStatus: REVIEW_PENDING
```

**Synthetic data:** No tool was actually executed. Each observation has distinct credibility/scope; retain original evidence and never treat tool count as risk count.

### 25.2. Never let "ZAP found nothing" negate static findings

ZAP may not have reached the endpoint, lacked auth, lacked seeded data, or only ran passive scanning. Require runtime **coverage evidence**: endpoint/method called, right principal, response body/side effect asserted. Otherwise mark `NOT_RUN/INCONCLUSIVE`, never labeling the static finding false positive.

### 25.3. Things SAST cannot prove alone

- Gateway/CSP/cookie headers applied post-TLS termination.
- Runtime tenant A/B policies and share grants.
- Database row-level access behavior.
- Dynamic environment secrets/feature flags.
- Inter-service message/dataflows and unscanned workers.
- Exploitability dependent on real browser/HTTP responses.

Choose complementary techniques by **risk path**, never forcing SonarQube into conclusions beyond its scope.

## 26. CI/CD integration and finding data quality

### 26.1. Reference pipeline

```text
1. Checkout intended commit
2. Build/test and verify source scope
3. Run Sonar scanner against approved instance
4. Wait for server analysis and quality gate verdict
5. Verify project/branch/revision/profile/required rules
6. Retrieve relevant new and overall issues
7. Triage blocking findings and risk exceptions
8. Run Semgrep/CodeQL tests for source-level coverage gaps
9. Run ZAP/API tests on authorized staging with test identities
10. Aggregate security verdict, redact artifacts, cleanup
```

### 26.2. Illustrative Maven/SonarScanner commands

```bash
# Variables SONAR_HOST_URL/SONAR_TOKEN must be supplied via
# approved CI secret store; never echo their values.
# Repository already has Maven scanner plugin/configuration reviewed.
mvn -B -DskipTests=false verify

mvn -B sonar:sonar \
  -Dsonar.projectKey=lab-orders-api \
  -Dsonar.qualitygate.wait=true \
  -Dsonar.qualitygate.timeout=300
```

Commands are an **illustrative skeleton**, with no live repo/Maven plugin environment in the lesson. In real projects, versions, Java support, build stages, branch/PR metadata, URLs, tokens, and policies come from trusted CI configuration. Never pass `-Dsonar.login=plaintext` or print secrets. Build/test scanners must match official scanner plugin and server compatibility.

### 26.3. Failure modes

| Condition | Accurate conclusion |
|---|---|
| Scanner process failed | `SCAN_FAILED` |
| Upload completed yet Compute Engine task incomplete | `INCONCLUSIVE_PENDING_ANALYSIS` |
| Quality Gate failed due to new-code security issue | `FAIL_POLICY/FAIL_SECURITY` after triage |
| Gate PASS yet security-required source file excluded | `INCONCLUSIVE_COVERAGE` |
| Gate PASS, unexpired accepted critical risk yet policy requires exception | `PASS_WITH_APPROVED_EXCEPTIONS` if approved, not `NO_RISK` |
| Issue marked `Fixed` in UI after rule deactivation | `REMEDIATION_UNVERIFIED` |
| Scan on right commit/rules passes, fix tests and DAST pass | `FIX_VERIFIED_WITH_DECLARED_SCOPE` |
| ZAP auth failed, saw login page only | `DAST_AUTH_NOT_VERIFIED`, not "0 vulnerabilities" |

### 26.4. Quality Gate is necessary, not the whole AppSec program

Quality Gates measure many things (bugs, vulnerabilities, duplication, test coverage, maintainability...), yet **measurement scope depends on rules/profiles/new-code definitions**, while runtime risk needs DAST/API/manual security tests. A trustworthy security pipeline tracks **execution**, **coverage**, and **risk** as three separate dimensions.

## 27. Writing verified reports, avoiding "fake green dashboards"

```yaml
securityAssessment:
  service: lab-orders-api
  commit: abc1234
  branch: feature/secure-search
  environment: synthetic-staging

  sonarqube:
    instanceVersion: recorded-by-ci
    ruleProfile: java-security-v3
    analysisTask: COMPLETED
    qualityGate: PASSED
    requiredSourceFilesAnalyzed: VERIFIED
    requiredSecurityRulesActive: VERIFIED
    issueAliasesReviewed:
      - ORDER-SQL-001
    issueStatusOnServer: Fixed
    remediationVerified: false

  remediation:
    changedCode: "parameterized JDBC query"
    rootCauseReviewed: true
    unitTests: PASS
    integrationTests: PASS
    comparableRescan: PASS

  dast:
    scanner: ZAP
    authorizedTarget: preview-lab
    authenticationVerified: NOT_RUN
    requiredEndpointCoverage: NOT_RUN
    findings: NOT_RUN

  decision:
    state: PENDING_RUNTIME_VERIFICATION
    owner: appsec-reviewer
    reason: "SAST fix evidence exists; required DAST proof absent"
```

This is an **intentionally simulated report**: the SonarQube issue shows `Fixed` per scan, yet `remediationVerified: false` and mandatory DAST has not run, so the overall verdict is **PENDING_RUNTIME_VERIFICATION**, not PASS. All fields must come from real CI/tests/evidence and reviewers, never hand-setting PASS flags to bypass controls.

### 27.1. Minimum evidence to retain

- Finding rule key, project, branch/commit, and authorized issue ID/URL.
- Redacted primary and relevant secondary/flow locations.
- Rule claim, status, owner/reviewer.
- Code diff/root-cause remediation.
- Unit/integration test IDs and outcomes.
- Sonar analysis/task/quality gate statuses, effective Quality Profile.
- Semgrep/CodeQL coverage when required.
- DAST target/identity/route coverage when relevant.
- Accepted-risk approval/expiry if unfixed.
- Source classification and report retention.

Never store credentials, cookies, bearer tokens, raw production data, or full private source on public tickets.

## 28. Common traps when reading SonarQube locations

### A — Primary location points to SQL sink; dev only edits controller

Dev adds `customer.trim()` in the controller and claims it is sanitized. Yet data still concatenates into SQL strings. **Conclusion:** SQL injection unfixed. Bind parameters; never treat `trim()` as an SQL sanitizer.

### B — A secondary location lies in another file

An unclosed-resource issue places a secondary location at a `return` inside another service. The engineer patches only the underlined callsite, missing an exception path. **Conclusion:** inspect all control paths and ownership.

### C — Security Hotspot treated as confirmed critical vulnerability

A cookie lacks explicit `Secure` in code, yet the runtime proxy configures it centrally. **Conclusion:** review hotspot and verify final HTTPS headers; never auto-mark exploitable or auto-Safe without evidence.

### D — Issue disappears after extracting a helper

Source→sink stays unchanged, only wrapped in a custom helper unmodeled by the analyzer. **Conclusion:** coverage dropped; no FIX_VERIFIED. Add source review/tests and custom Semgrep/CodeQL models if needed.

### E — Quality Profile edited alongside code changes

An SQLi rule is deactivated in the same PR; dashboard shows zero issues. **Conclusion:** policy/regression failure; check effective profile and require code-owner review.

### F — PR Quality Gate PASS while main retains legacy issues

Gate checks new code only. **Conclusion:** PR satisfies new-code policy, does not prove overall code is clean. Legacy/accepted security risks keep separate owners and SLAs.

### G — SonarQube for IDE omits a server-reported issue

IDE is on a newer commit, connected mode is unbound, or local analyzers lack server-only flows. **Conclusion:** sync branch/version/rules; never dismiss server issues as false positives automatically.

### H — Finding in test-only code

A hardcoded credential in a synthetic test fixture may still violate coding policy. **Conclusion:** verify whether the token is real/used out of scope and classify accordingly. Never put credentials in tickets; if real, revoke/rotate.

### I — Code smell rule flags overly complex method

A refactoring reduces cognitive complexity yet accidentally drops a tenant check. **Conclusion:** maintainability fixes need security regressions; never trade authorization policies for cleaner metrics.

### J — SonarQube reports Fixed yet scanned file was just excluded

No diff fixing unsafe SQL exists. **Conclusion:** `INCONCLUSIVE_COVERAGE`, restore file to scope and rescan.

### K — ZAP finds nothing while SonarQube flags a taint flow

ZAP crawled only public pages without a test identity. **Conclusion:** DAST lacks coverage to refute; supply authenticated API fixtures and route evidence.

### L — Semgrep and SonarQube both flag the vulnerability

Both tools point to the same SQL sink from one controller path. **Conclusion:** keep both observations, triage as one logical finding if root cause matches.

### M — One issue has multiple flows

Dev fixes only the first flow; another flow via a request header still reaches the sink. **Conclusion:** test and review all flows; each trust boundary may need separate verification.

### N — Accepted used instead of risk approval

Team marks critical findings Accepted without owners or time limits. **Conclusion:** accepted status does not mean org risk owners approved; enforce governance and review expiries.

### O — Imported SARIF fails to appear

CodeQL emits an alert in SARIF yet SonarQube's dashboard stays empty. **Conclusion:** check import config/format, branch/profile, and task processing; never infer the bug was fixed.

### P — Severity changed due to MQR mode

Team compares a `Major` Standard issue with a `High Security impact` MQR issue and adds scores identically. **Conclusion:** normalize policies first and retain mode/version.

### Q — Source line drift

Server shows an issue at line 87 of an older commit; line 87 on the current branch is a different method. **Conclusion:** use commit/path/function context and reanalyze, never patch blindly by line number.

### R — SQLi issue sits in an undeployed sample module

Finding may still violate coding policy, yet runtime risk differs from production endpoints. **Conclusion:** assess exact exposure/reachability and verify source scope; do not dismiss as false positive if the rule bans unsafe APIs outright.

## 29. Practice exercises and verification questions

### Exercise 1 — Read an issue card

Given synthetic data: project `lab-orders-api`, PR 427, SQL injection rule, primary `OrderService.java:87`, secondary `OrderController.java:42`.

**Task:** Identify data source, sensitive sink, SQL composition site, unproven claims, and evidence needed before fixing.

**Guidance:** Primary may be the sink; secondary may be the HTTP source. Check source→sink and raw SQL semantics, not line numbers alone.

### Exercise 2 — Secondary locations without taint

A resource-leak rule lists 3 secondary lines at stream open, return, and parse. List control paths to test and apply try-with-resources where ownership fits.

### Exercise 3 — Search issue in IDE

Server analyzed `abc1234`, local IDE sits on `def5678`. Describe how to avoid patching the wrong code, verify branch binding, and know when a new scan is required.

### Exercise 4 — Rule description vs issue message

Generic rule says "Use safe query APIs"; issue message points to `jdbc.query`. Write a parameter-binding patch and test with data containing harmless quotes.

### Exercise 5 — Issue type shift

One report lists "High Security" in MQR mode and another "Vulnerability Major" in Standard Experience. Can they be equated immediately?

**Guidance:** No; read rule impact, severity scale, instance mode, and business context.

### Exercise 6 — Cookie hotspot

Give 3 decisions: `Safe`, `Fixed`, `To review/Acknowledged`. For each, list HTTPS, sensitivity, and response header evidence.

### Exercise 7 — False positive

An SQLi rule matches `executeQuery`, yet the wrapper API actually binds values. What evidence is needed to mark `False positive`? Are integration tests and implementation review required?

### Exercise 8 — Accepted risk

An issue is real yet fixing it impacts protocol compatibility. Write a risk acceptance with owner, expiry, compensating control, and audit evidence. Why is it not `Fixed`?

### Exercise 9 — New Code Quality Gate

PR is green; main has 14 legacy vulnerabilities. Write an accurate conclusion for the PR and remaining work for overall code.

### Exercise 10 — False FIXED

After scanning, an old issue in `AuthService.java` turns Fixed, yet the file sits in `sonar.exclusions`. Write a process distinguishing real fixes from scope reduction.

### Exercise 11 — Resource ownership

One method receives an `InputStream` from its caller and another opens the stream itself. Which should `close` it? Explain why try-with-resources does not apply to every caller-owned resource.

### Exercise 12 — Same-role BOLA

A `hasRole('VIEWER')` controller looks up by client ID. Create A/B same-tenant fixtures and cross-tenant user C. Define positive controls and negative outcomes.

### Exercise 13 — SonarQube + CodeQL duplicate

Two tools report the same `OrderService` sink, yet one includes an extra header source path. Count as 1 or 2 findings? Write logic grounded in root cause and trust boundaries, keeping full evidence.

### Exercise 14 — ZAP 0 alerts

Scanner crawled `/login` only; SonarQube flagged a taint path to `/api/search`. Explain why it cannot be dismissed and how to verify ZAP authenticated sessions.

### Exercise 15 — Data protection

Issue flow contains internal path structure and a JSON response with a token. Design redacted evidence and a restricted report store; keep raw traces/credentials off public tickets.

### Exercise 16 — Scanner processing

CI scanner finished upload while server analysis is still running. Script reports success and merges PR. Design quality gate wait/async checks; define `SCAN_FAILED` vs `INCONCLUSIVE_PENDING_ANALYSIS`.

### Exercise 17 — Fix regression

Developer replaces SQL concat with bound parameters; SonarQube marks Fixed. Write a **FIX_VERIFIED** checklist covering source diff, tests, comparable scan, and DAST, not just status.

### Exercise 18 — Analyzing an issue with no secondary locations

A Code Smell has only a primary location on a complex method. Does lacking secondary locations mean the rule lacks source/sink? Explain why not every issue is dataflow.

### Exercise 19 — Classifying security hotspot vs vulnerability

One cookie lacks explicit `Secure` and one HTTP→SQL taint path exists. For each alert, state workflow, expected evidence, and review decision.

### Exercise 20 — Integrated record

Create a `securityAssessment` covering commit, rule keys, primary/secondary locations, triage, owner, Quality Profile, Quality Gate, remediation, DAST coverage, and accepted-risk expiry. If mandatory DAST is `NOT_RUN`, what must the overall gate be?

## 30. Checklist for reading and remediating SonarQube findings

- [ ] Confirmed exact project key, branch/PR, and analyzed commit.
- [ ] Scanner upload and server analysis/task completed.
- [ ] Verified SonarQube edition/version and Standard vs MQR mode.
- [ ] Recorded rule ID, message, severity/impact, and issue status.
- [ ] Never treated tool severity alone as CVSS/business impact.
- [ ] Inspected primary location on the exact code revision.
- [ ] Distinguished primary location from root cause and fix location.
- [ ] Opened all relevant secondary locations.
- [ ] Never assumed every secondary location is a taint source.
- [ ] Reviewed all execution flows if the issue shows multiple flows.
- [ ] Verified whether source is truly untrusted data.
- [ ] Checked propagation/wrappers/call paths across modules.
- [ ] Verified sanitizers, validations/guards match the risk class.
- [ ] Checked whether the real sink uses input as syntax/command/path/markup.
- [ ] Read `Why is this an issue?` or rule description.
- [ ] Read `How can I fix it?` if provided by feature/version.
- [ ] Never applied sample fixes blindly to real APIs.
- [ ] With AI CodeFix, patches are still reviewed and tested like human code.
- [ ] Distinguished Bug/Vulnerability/Code Smell from Security Hotspot.
- [ ] Security Hotspots receive dedicated review and evidence for Safe/Fixed decisions.
- [ ] Never treated hotspots automatically as confirmed vulnerabilities.
- [ ] Evaluated data sensitivity, exposure, privileges, tenants, and blast radius.
- [ ] False positives require rule claim, code evidence, and reviewer.
- [ ] Accepted risks require owner, approval, expiry, and compensating controls.
- [ ] Never used Accepted/False positive solely to make Quality Gates green.
- [ ] Never used `sonar.exclusions` or rule deactivation as fix proof.
- [ ] Quality Profile and active rules verified across scans.
- [ ] New Code Quality Gate separated from Overall Code risks.
- [ ] Inspected scanner/source analysis scope, parser/build, and rule coverage.
- [ ] Fixed root causes rather than renaming functions or adding suppressions.
- [ ] For SQLi, input bound as value; dynamic identifiers allowlisted.
- [ ] For resource leaks, checked all return/exception paths.
- [ ] For cookies, checked final response through ingress/HTTPS in staging.
- [ ] For path traversal, checked symlinks/TOCTOU/authorization.
- [ ] For BOLA, ran principal/tenant/owner A/B positive/negative controls.
- [ ] Added unit/integration/regression tests for the fix.
- [ ] CodeQL/Semgrep observations correlated by logical root cause.
- [ ] DAST/ZAP evidence confirms exact target, authenticated session, and route coverage.
- [ ] Compared scanner results across comparable runs on the exact commits.
- [ ] SonarQube `Fixed` independently verified before marking FIX_VERIFIED.
- [ ] When scanner/report/CE tasks fail, pipeline never returns PASS.
- [ ] If rules/coverage shrank, verdict is INCONCLUSIVE_COVERAGE.
- [ ] Raw issue evidence, source snippets, and tokens protected per policy.
- [ ] Report records owner, triage rationale, risks, tests, revision, and limitations.
- [ ] Never inferred "0 alerts" or "green Quality Gate" means the app has zero vulnerabilities.

**Conclusion:** Reading SonarQube is more than looking at an underlined line and editing until the warning vanishes. **Primary location** shows where the rule attaches its message, **secondary locations** reveal related points, and **execution flow** can trace data from **source to sink**. Read **rule rationale and fix guidance**, then inspect the real root cause across language, framework, identity, and runtime context. **Security Hotspots** require dedicated review; **Accepted** is not fixed, and **Fixed in the UI** is not verified remediation if scan scope or rules changed. Combining **code review, regression tests, comparable SAST rescans with SonarQube/Semgrep/CodeQL, and DAST/API checks with ZAP** delivers honest CI/CD security evidence rather than chasing dashboard green.

## References

- [SonarQube Server — Reviewing issues](https://docs.sonarsource.com/sonarqube-server/user-guide/issues/reviewing/) — primary, secondary locations, and execution flow.
- [SonarQube Server — Issue introduction](https://docs.sonarsource.com/sonarqube-server/user-guide/issues/introduction/) — issue lifecycle, locations, and issue statuses.
- [SonarQube Server — Fixing issues](https://docs.sonarsource.com/sonarqube-server/user-guide/issues/fixing/) — fix suggestions, rule descriptions, IDE integration, and AI CodeFix per edition.
- [SonarQube Server — Managing Security Hotspots](https://docs.sonarsource.com/sonarqube-server/2025.4/user-guide/security-hotspots/) — hotspot risk review and Safe/Fixed/To review statuses.
- [SonarQube Server — SonarQube rules](https://docs.sonarsource.com/sonarqube-server/quality-standards-administration/managing-rules/rules/) — rule classification, software qualities, MQR, and Standard.
- [SonarQube Server — Quality standards and new code](https://docs.sonarsource.com/sonarqube-server/user-guide/about-new-code/) — Quality Profile, Quality Gate, new-code definitions, branch/PR.
- [SonarQube Server — Connected mode](https://docs.sonarsource.com/sonarqube-server/user-guide/connected-mode/) — opening issues in IDE, synchronized rules.
- [SonarQube Server — Analysis parameters](https://docs.sonarsource.com/sonarqube-server/2026.1/analyzing-source-code/analysis-parameters/parameters-not-settable-in-ui/) — `sonar.qualitygate.wait`, timeout, external issue imports.
- [SonarQube Server — Issue management solution](https://docs.sonarsource.com/sonarqube-server/2025.4/user-guide/issues/solution-overview/) — issue tracking, auto status, and code change recognition.
- [SonarQube Documentation](https://docs.sonarsource.com/) — selecting exact product/version and Web API documentation from the instance.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — dynamic testing and behavioral verification.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — BOLA, property/function-level authorization, and runtime API risks.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — prepared statements and parameter binding.
- [OWASP Cross-Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) — output encoding/safe DOM sinks.
- [Semgrep Documentation](https://semgrep.dev/docs/) — structural/taint rules and source-level security findings.
- [CodeQL Documentation](https://codeql.github.com/docs/) — queries, dataflow, source–sink paths, and code scanning evidence.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — active/passive DAST, auth, API testing, and result interpretation.
- [NIST Secure Software Development Framework](https://csrc.nist.gov/projects/ssdf) — processes for finding, fixing, and verifying secure software.
