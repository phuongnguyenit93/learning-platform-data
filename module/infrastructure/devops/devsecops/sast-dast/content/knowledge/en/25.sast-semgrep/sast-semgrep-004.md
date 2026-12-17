# Writing Pattern-Matching Rules for Risky APIs

## 1. Why Write Custom Semgrep Rules for APIs?

An API codebase typically contains many entry points handling untrusted data: query parameters, JSON bodies, URL paths, HTTP headers, cookies, message-queue payloads, webhooks, or file uploads. This data can reach **sensitive sinks** such as SQL queries, OS command execution, server-side URL fetches, HTML responses, file-path operations, or privileged attribute updates. **Semgrep** is a SAST tool that can use **syntax-aware structural pattern matching rules** to route these suspicious code paths into review.

For example, in an Express API, `res.redirect(req.query.next)` warrants inspection because callers can influence the redirect destination. A Java/Spring API calling `Runtime.getRuntime().exec(command)` inside a request handler also requires input analysis. A suitable Semgrep rule can catch these patterns early when opening a pull request (PR), **before the application even runs**.

However, **"matching a snippet" does not mean "proving a vulnerability."** A redirect might be allowlisted in an earlier layer; a command might use only constant strings; an SQL query concatenating server-chosen literals differs from concatenating untrusted input. Writing sound rules requires defining the **exact behavior to review, pattern scope, negative cases, and false-positive/false-negative trade-offs**.

Within the **SAST with Semgrep** chapter of the **DEVSECOPS_SAST_DAST** module, this lesson progresses from simple YAML rules to testing practices and CI/CD operations, while explaining when to use **CodeQL** for deeper flow analysis and **OWASP ZAP** to verify runtime behavior. The API examples contain **intentionally unsafe code for learning**, meant strictly for authorized lab repositories and staging environments using synthetic data.

**Learning objectives:**

1. Explain why Semgrep structural patterns differ from plain text searches using `grep` or regex.
2. Write YAML rules using `id`, `languages`, `severity`, `message`, `pattern`, `patterns`, `pattern-either`, `pattern-inside`, and metavariables.
3. Use rules to flag **dangerous API calls needing review** in JavaScript/TypeScript Express and Java/Spring.
4. Design **positive/negative tests** using `ruleid`/`ok`, analyze FP/FN, and refine rules systematically.
5. Understand the limits of pattern matching regarding **interprocedural dataflow, sanitizers, authorization, and business logic**.
6. Integrate reviewed rulesets into Semgrep scan/test, normalize outputs, reconcile with CodeQL/ZAP, and govern CI/CD security gates.

## 2. Design Mindset: Source, Transformation, Guard, Sink, and Invariant

Before writing YAML, state a clear **security hypothesis**:

| Component | Question | Example |
|---|---|---|
| **Source** | Who controls the data? | `req.query.url`, `@RequestParam`, JSON body |
| **Transformation** | How is data concatenated/parsed/mapped? | String concat, DTO mapping, helpers |
| **Guard** | Is there validation, an allowlist, or an owner/tenant check? | Policy service, URL destination allowlist |
| **Sink** | Which sensitive API is called? | `res.redirect`, `Statement.executeQuery`, `exec` |
| **Invariant** | What must always hold true? | Client cannot control SQL structure or unapproved destinations |
| **Impact** | What happens if controls fail? | Unauthorized access, state alteration, data exposure |

```mermaid
flowchart LR
    A["HTTP request / webhook / file"] --> B["Source: query, body, path"]
    B --> C["Mapping / validation / transformations"]
    C --> D{"Guard and security policy valid?"}
    D -- "Pass" --> E["Sink processes data safely"]
    D -- "Missing or flawed" --> F["Risk at sink: SQL, OS, URL, file, response"]
    G["Semgrep structural rule"] --> H["Match pattern needing review"]
    H --> I["Code triage + tests + runtime evidence"]
    I --> D
```

A **simple rule** usually identifies a **sink or code shape**; it does not prove external input truly reaches that sink. Tracing source–sink across multiple functions requires considering **Semgrep taint mode compatible with your version/ruleset**, **CodeQL dataflow**, and code review; proving runtime impact requires testing within an authorized environment and scope.

### 2.1. Start from the Missing Control, Not Attack Payloads

Consider a verification requirement: *"User-supplied redirect targets must be checked against an origin/path allowlist before the server sends a redirect."* Write a rule flagging `res.redirect(req.query.next)` for review, rather than writing a rule hunting for a specific malicious URL in source. Rules built around **API usage/sinks** are far more durable than payload-based rules.

## 3. How Semgrep Recognizes Code Structure

Semgrep parses supported languages into syntactic representations and matches patterns structurally rather than as raw character strings. Key capabilities include:

- **Metavariables** such as `$X`, `$REQUEST`, `$DEST` match an appropriate node/expression and can be reused to bind identical values.
- **Ellipsis `...`** describes a sequence of elements whose details are omitted, depending on language/pattern context.
- **`pattern-either`** provides multiple alternatives (**OR**).
- **`patterns`** combines conditions (**AND**), including exclusion clauses.
- **`pattern-inside`** scopes or constrains matches within a larger syntactic block.
- **`pattern-not`, `pattern-not-inside`** exclude patterns, though caution is needed to avoid dropping risky cases.
- **`metavariable-regex`** and other metavariable constraints narrow matched values.

Two code snippets differing in whitespace or variable names share the same structure and both match. Conversely, code with **equivalent semantics expressed differently** may miss a simple structural rule. That is why you must write **multiple test variants** and document limitations.

### 3.1. Syntactic Matching Does Not Automatically Understand Business Policy

Semgrep does not inherently know whether an order belongs to Alice or Bob, which data fields are confidential, or which role may flip `approved`. A rule can flag `repository.findById(id)` for review, yet **must not declare BOLA** if a guard sits in another service. For business authorization, policy review and API tests using two accounts/tenants are required.

## 4. Minimal Structure of a Semgrep YAML Rule

Each rule sits under `rules` with a stable ID, language list, severity, message, and matching operators:

```yaml
rules:
  - id: js.express.review-query-redirect
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Review redirect destination sourced directly from request query;
      enforce a server-side allowlist before redirecting.
    pattern: res.redirect(req.query.$FIELD)
    metadata:
      category: security
      technology: [express]
      confidence: MEDIUM
      references:
        - https://owasp.org/www-community/attacks/Unvalidated_Redirects_and_Forwards_Cheat_Sheet
```

**Explanation:**

| Component | Role | Team convention |
|---|---|---|
| `rules` | List of rules | One file may hold multiple rules |
| `id` | Rule identifier | Stable, reflects stack/flaw class, never renamed lightly |
| `languages` | Parsed languages | Verify the rule genuinely supports both JS and TS |
| `severity` | Rule priority label | Does not replace business risk |
| `message` | Guidance when matched | States conditional risk; never claims confirmed exploit |
| `pattern` | Single structure to match | This is **one direct pattern** |
| `metadata` | Triage details | Category, technology, confidence, CWE/references as applicable |

The rule above **catches only one direct access form**: variables literally named `res` and `req`, and property notation `req.query.x`. It can miss `response.redirect(request.query.next)`, bracket access, aliases, helpers, or data passed through multiple functions. This is **not a YAML bug**, but an **explicit boundary of this illustrative rule**.

### 4.1. Never Copy Rules Without Checking Schema and Version

Semgrep CLI versions and rule packs can vary in flags, metadata, or taint/experimental feature support. Before putting a rule into CI, run **validation and rule tests on the pinned version**. The `references` field here points only to related documentation, not proof the rule catches every open redirect.

## 5. Rule Development Workflow Does Not Start with "Writing Regex"

Recommended lifecycle:

```mermaid
flowchart TD
    A["Choose API sink and security invariant"] --> B["Create positive + hard-negative fixtures"]
    B --> C["Write minimal Semgrep pattern"]
    C --> D["Validate YAML/parser and run rule tests"]
    D --> E{"Do TP/FP/FN meet targets?"}
    E -- "No" --> F["Classify false positives and misses"]
    F --> G["Adjust patterns/guards or switch to taint/dataflow"]
    G --> D
    E -- "Yes" --> H["Scan representative code at fixed source SHA"]
    H --> I["Review findings, severity, and coverage"]
    I --> J["Add rule to PR/CI policy per version"]
    J --> K["Monitor drift, suppressions, regression tests"]
```

If a rule triggers at many callsites yet reviewers cannot determine what action to take, the rule should be **narrowed or moved from blocking to review-only** per policy. A great rule is not the one firing the most alerts; it must **identify real issues, carry tests, minimize noise, and avoid missing dangerous variants within its declared scope**.

## 6. Lab 1: Detecting Direct Query Redirects in Express

Consider an Express API:

```javascript
// Unsafe if 'next' allows origins/paths outside an allowlist.
app.get("/login/continue", (req, res) => {
  res.redirect(req.query.next);
});
```

**Hypothesis:** a value taken directly from `req.query.next` is passed to `res.redirect`. That is a review pattern for **open redirect (CWE-601)**. Looking at this snippet alone, however, does not reveal whether upstream middleware already validated the destination.

Minimal rule:

```yaml
rules:
  - id: js.express.direct-query-redirect
    languages: [javascript]
    severity: WARNING
    message: Check query-derived redirect target against a server-side allowlist.
    pattern: res.redirect(req.query.$PARAM)
    metadata:
      category: security
      cwe:
        - "CWE-601: URL Redirection to Untrusted Site ('Open Redirect')"
      confidence: MEDIUM
```

### 6.1. What Exactly Does This Rule Detect?

It can match:

```javascript
// ruleid: js.express.direct-query-redirect
res.redirect(req.query.next);

// ruleid: js.express.direct-query-redirect
res.redirect(req.query.returnUrl);
```

It does **not** necessarily match:

```javascript
// ok: js.express.direct-query-redirect
res.redirect("/dashboard");

// Passed through an intermediate variable: a direct-only rule can miss this.
const destination = req.query.next;
res.redirect(destination);

// Bracket access or different variable names: needs rule variants/tests.
response.redirect(request.query["next"]);
```

**Never "fix" this by renaming `req.query.next` to a `destination` variable just to silence the scanner.** Fix the root cause with destination validation/allowlisting with proper semantics, then test both allowed and disallowed redirects.

## 7. Writing Positive/Negative Tests with `ruleid` and `ok` Annotations

Semgrep supports organizing **rule tests**: create a fixture file sharing the rule file's stem, and place `ruleid: <rule-id>` directly above lines expected to match and `ok: <rule-id>` above lines that should not match. Exact test syntax/CLI behavior must be verified on your pinned Semgrep version.

Illustrative layout **inside a lab repository**:

```text
rules/
  js/
    express-query-redirect.yml
    express-query-redirect.js
```

`express-query-redirect.yml` holds rule `js.express.direct-query-redirect` from Section 6. Fixture `express-query-redirect.js`:

```javascript
const express = require("express");
const app = express();

app.get("/continue", (req, res) => {
  // ruleid: js.express.direct-query-redirect
  res.redirect(req.query.next);

  // ok: js.express.direct-query-redirect
  res.redirect("/dashboard");
});
```

Illustrative commands:

```bash
# Run on rules/test fixtures in a repo you are authorized to edit.
semgrep scan --validate --config rules/js/
semgrep test --config rules/js/
```

A **`semgrep test` PASS** proves the rule behaves as expected **on the written fixtures**—not that it finds every open redirect. Add diverse positives and hard negatives. If your CLI version lacks those exact subcommands/flags, use the testing syntax supported by your pinned version and record that version in CI.

### 7.1. Do Not Write Tests Consisting Only of the Statement Used to Design the Rule

If tests only contain `res.redirect(req.query.next)`, the rule merely memorizes one expression. Add cases with different property names, aliases, types, middleware guards, redirect helpers, and other response functions to evaluate generalization; document which cases are **intentionally out of scope** rather than hiding misses.

## 8. Expanding API Patterns with `pattern-either`

In Express, destinations may come directly from **query or body**. Use `pattern-either` for OR logic:

```yaml
rules:
  - id: js.express.review-direct-user-redirect
    languages: [javascript, typescript]
    severity: WARNING
    message: Review a redirect target taken directly from query/body input.
    pattern-either:
      - pattern: res.redirect(req.query.$FIELD)
      - pattern: res.redirect(req.body.$FIELD)
    metadata:
      category: security
      technology: [express]
```

The rule matches either form. It **does not verify** whether values are attacker-controlled at runtime, nor does it **match** every alias of `req`/`res`. If the API uses different variable names, generalize with metavariables:

```yaml
rules:
  - id: js.express.review-request-object-redirect
    languages: [javascript, typescript]
    severity: WARNING
    message: Review request-derived redirect target and caller validation.
    pattern-either:
      - pattern: $RES.redirect($REQ.query.$FIELD)
      - pattern: $RES.redirect($REQ.body.$FIELD)
```

**Trade-off:** a broader rule matches any object with that shape, not just Express. Variables can carry any names; pair with **hard-negative** rule tests and real application architecture knowledge to control FPs. Avoid tightening purely around `req`/`res` names if the stack uses aliases widely.

### 8.1. OR in `pattern-either` Differs from AND in `patterns`

`pattern-either`: only **one** branch needs to match. `patterns`: all conditions in the list must be satisfied within the match/metavariable relationships Semgrep enforces. The two constructs are not interchangeable. Accidentally using AND can demand both `req.query` and `req.body` in a single expression, causing FNs.

## 9. Combining `patterns` with `metavariable-regex` Conditions

Sometimes you want to review only known high-risk field names like `next`, `returnUrl`, or `redirectTo`. Filter the metavariable:

```yaml
rules:
  - id: js.express.review-login-redirect-fields
    languages: [javascript, typescript]
    severity: WARNING
    message: Validate a dynamic login redirect destination.
    patterns:
      - pattern-either:
          - pattern: $RES.redirect($REQ.query.$FIELD)
          - pattern: $RES.redirect($REQ.body.$FIELD)
      - metavariable-regex:
          metavariable: $FIELD
          regex: "^(next|returnUrl|redirectTo)$"
```

This is a **narrow property-name search pattern**, **not a complete security policy**. Data can arrive via `callback`, `url`, bracket notation, or intermediate variables. Never use this filter as the **sole blocking gate** to claim the application has no open redirects.

### 9.1. When Should `metavariable-regex` Be Used?

It helps when code conventions are known and you want to filter out unrelated API/property names. Regex on a metavariable runs against **the captured code text**, not runtime values, and does not replace application allowlists. Overly tight regex increases FN; overly loose regex increases FP. Always test valid variants and security-relevant exceptions.

## 10. Using `pattern-inside` to Scope into API Handlers

In a Node/Express monorepo, tests/scripts might also call `res.redirect`. When you want to review only inline route handlers, use `pattern-inside`:

```yaml
rules:
  - id: js.express.review-route-direct-redirect
    languages: [javascript]
    severity: WARNING
    message: Review redirect from an Express GET route handler.
    patterns:
      - pattern-inside: |
          $APP.get($ROUTE, (req, res) => {
            ...
          })
      - pattern: res.redirect(req.query.$FIELD)
```

This pattern is **deliberately narrow**:

- Covers only `$APP.get` routes with arrow callbacks taking `(req, res)`.
- Can miss `router.post`, async functions, extracted named handlers, expression-body arrows, or middleware.
- Cannot tell whether the route path is public or authentication-protected.

**Intentional scope narrowing** is valid when the rule's target is stated accurately. Never write "scanned all redirect-prone APIs" when the rule matches only one route shape.

### 10.1. Avoid Long, Brittle `pattern-inside` Blocks

Encoding entire handler bodies, controller names, and irrelevant details inside `pattern-inside` makes rules break easily during refactoring. Constrain only **security-significant context**; when tracking data through multi-step helpers, move to taint/dataflow analysis instead of endlessly stretching structural patterns.

## 11. Repeating Metavariables to Bind Identical Expressions

An important technique: when the same `$DEST` appears across positions in a pattern, Semgrep can bind identical expressions to reduce unrelated matches within **the structure described by the rule**. For instance, reviewing a variable copied directly from query and passed to redirect:

```yaml
rules:
  - id: js.express.review-local-query-redirect
    languages: [javascript]
    severity: WARNING
    message: Review a redirect from a request query value copied into a local variable.
    patterns:
      - pattern-inside: |
          const $DEST = req.query.$FIELD;
          ...
          res.redirect($DEST);
      - pattern: res.redirect($DEST)
```

**Limitation:** this targets one **specific code shape**: `const`, identical `$DEST`, no intermediate transforms, same scope block. If the variable is reassigned, passed through helpers, or destructured differently, the rule may miss it or fall short of proving the full data path. Test syntax, behavior, and metavariable unification on the pinned Semgrep version; do not treat it as a complete interprocedural tracker.

### 11.1. Writing "Data Flows Through a Variable" Does Not Turn a Structural Rule into Taint Mode

A `patterns` rule still checks primarily **code shape and match relationships**. It does not automatically resolve all control-flow branches, reassignments, sanitizers, or dynamic dispatch. To assert unsafe cross-method flows, use appropriate dataflow analysis and verify the model.

## 12. Lab 2: Java/Spring and OS Command Execution APIs

An API becomes risky when uncontrolled input reaches OS command execution:

```java
@RestController
class MaintenanceController {
    @PostMapping("/maintenance/run")
    public String run(@RequestParam String command) throws Exception {
        // INTENTIONALLY UNSAFE EXAMPLE - DO NOT DEPLOY.
        Runtime.getRuntime().exec(command);
        return "submitted";
    }
}
```

This is a **dangerous sink** needing review. For a first rule, simply detect the execution API:

```yaml
rules:
  - id: java.review-runtime-exec
    languages: [java]
    severity: ERROR
    message: >-
      Review OS command execution. Ensure request or external data cannot
      influence the command structure; prefer fixed operations.
    pattern: Runtime.getRuntime().exec($CMD)
    metadata:
      category: security
      technology: [java]
      confidence: MEDIUM
```

The rule matches `Runtime.getRuntime().exec(command)`, yet **cannot tell on its own** whether `command` came from a request or is constant. `severity: ERROR` sets **inspection priority**, without proving CRITICAL impact or exploitable command injection.

### 12.1. Distinct Cases to Separate

```java
// ruleid: java.review-runtime-exec
Runtime.getRuntime().exec(command);

// Still matches if constant string, though review is still useful for policy.
Runtime.getRuntime().exec("echo synthetic");

// Not part of Runtime.exec pattern, though potentially another risky sink.
new ProcessBuilder("echo", "synthetic").start();
```

**Hard negative:** a fixed command executed from a guarded service might not be *command injection* even though it invokes a sensitive API. The reliable fix is **preventing clients from picking commands**, using allowlisted operation IDs and validated arguments—not merely adding suppression comments.

## 13. Writing Controller-Scoped Rules for Java/Spring

If the goal is to focus on commands invoked directly inside `@PostMapping` handlers:

```yaml
rules:
  - id: java.spring.review-command-in-post-handler
    languages: [java]
    severity: WARNING
    message: Review command execution directly in an HTTP POST handler.
    patterns:
      - pattern-inside: |
          @PostMapping(...)
          public $RET $METHOD(...) {
            ...
          }
      - pattern: Runtime.getRuntime().exec($CMD)
```

**This is a review rule tied to one annotation/method shape**; it misses `@GetMapping`, `@RequestMapping`, non-`public` methods matching differently, or sinks inside called services. In Spring, controllers usually delegate to services; a controller-only rule can miss the riskiest part of the app.

### 13.1. Choose Honest Scope Instead of Creating False Coverage

Two options:

1. **Sink-centric rule:** catch all `Runtime.exec` across app code, with reviewers verifying reachability/sources.
2. **Handler-centric rule:** catch direct execution inside HTTP handlers—fewer FPs, higher FN rate across helpers/services.

Both can run **at different priority tiers** if triage capacity fits. Never cite a handler-centric pattern as proof all command sinks were reviewed.

## 14. Java/Spring: Detecting SQL Concatenation Directly at the Sink

A classic sign needing review:

```java
// Unsafe when userReference controls SQL structure.
String prefix = "SELECT id FROM orders WHERE reference = '";
ResultSet rs = statement.executeQuery(prefix + userReference + "'");
```

A rule targeting **direct string concatenation passed** to `executeQuery`:

```yaml
rules:
  - id: java.sql.review-concat-at-execute-query
    languages: [java]
    severity: WARNING
    message: >-
      Review SQL text built with concatenation directly at executeQuery;
      bind untrusted values and allowlist dynamic SQL identifiers.
    pattern: $STMT.executeQuery($LEFT + $RIGHT)
    metadata:
      category: security
      technology: [jdbc]
```

**What this rule catches:** direct concatenation in the `executeQuery` argument. It may also flag server-controlled literal concatenation (an FP for injection). It **cannot catch** queries built earlier and assigned to a variable.

```java
// Can be missed by the direct-at-call rule:
String sql = "SELECT id FROM orders WHERE reference = '" + reference + "'";
ResultSet rs = statement.executeQuery(sql);

// Safer for input values:
PreparedStatement ps = connection.prepareStatement(
    "SELECT id FROM orders WHERE reference = ?"
);
ps.setString(1, reference);
ResultSet safe = ps.executeQuery();
```

### 14.1. Parameter Binding Differs from SQL Identifier Allowlisting

Placeholders `?` or named parameters bind **values**. They cannot substitute directly for **table/column names, SQL keywords, or `ORDER BY` identifiers**. When an API lets callers pick a sort column, map an enum/allowlist to fixed **server-side SQL tokens**. When reviewing false positives, separate **concatenating allowlisted identifiers** from **concatenating client-controlled values**.

## 15. Expanding SQL Rules with `pattern-either` and Scope Control

`executeUpdate` is equally risky when SQL is concatenated directly. One variant:

```yaml
rules:
  - id: java.sql.review-direct-dynamic-statement
    languages: [java]
    severity: WARNING
    message: Review concatenated SQL supplied directly to a JDBC Statement.
    pattern-either:
      - pattern: $STMT.executeQuery($LEFT + $RIGHT)
      - pattern: $STMT.executeUpdate($LEFT + $RIGHT)
```

**Scope and limitations:**

- The rule does not verify `$STMT` actually has type `java.sql.Statement`.
- Can match methods sharing those names on unrelated types.
- Misses `StringBuilder`, `String.format`, text blocks, dataflow from helpers, or dynamic JPA/JPQL queries.
- Does not handle authorization: parameterization **does not fix BOLA** if a query returns another tenant's orders.

In systems using multiple query frameworks, you need a **multi-rule suite or taint/models** rather than forcing one pattern to "catch all SQL injection."

## 16. SSRF: Outbound HTTP Client Patterns Using Dynamic URLs Need Review

In Java/Spring, a potential SSRF sink is `RestTemplate.getForObject`, though not every dynamic URL is attacker-controlled:

```java
@GetMapping("/api/preview")
public String preview(@RequestParam String url) {
    // Lab-only: URL has no destination policy.
    return restTemplate.getForObject(url, String.class);
}
```

Rule finding **HTTP client calls**:

```yaml
rules:
  - id: java.spring.review-resttemplate-destination
    languages: [java]
    severity: WARNING
    message: Review remote URL destination and SSRF network boundaries.
    pattern: $CLIENT.getForObject($URL, ...)
    metadata:
      category: security
      technology: [spring]
```

**Do not treat every match as confirmed SSRF.** `$URL` might be resolved by the service through an allowlist, or helpers might call `exchange`/`execute`/`WebClient` unseen by this rule.

### 16.1. Security Invariant for URL Inputs

- Ideally clients send only a **destination ID** mapping to server-configured targets.
- Enforce scheme/origin/host and redirect policies as required.
- Combine egress policies, DNS/network constraints, timeouts, response size caps, and logging.
- Never treat string blacklists of a few hostnames as sufficient SSRF defense.
- Run DAST only against **team-owned** endpoints in isolated staging, never probing internal metadata or out-of-scope targets.

**Pattern matching is strictly a review trigger.** Full verification needs code/path review, destination policies, and safe tests.

## 17. File APIs: Finding File Paths Read Directly from Requests

In Express:

```javascript
app.get("/download", (req, res) => {
  // Risky example if file path is client-controlled.
  res.sendFile(req.query.file);
});
```

Rule:

```yaml
rules:
  - id: js.express.review-request-file-path
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Review a file path read directly from request input. Prefer server
      storage IDs, enforced root boundaries and authorization.
    pattern-either:
      - pattern: res.sendFile(req.query.$FIELD)
      - pattern: res.download(req.query.$FIELD)
      - pattern: res.sendFile(req.body.$FIELD)
```

### 17.1. Do Not Confuse File-Path Controls with Object Authorization

Even when a path is normalized inside a root directory, the API can still return **Bob's private file to Alice**. Fixes need both **server-controlled storage keys, root confinement, symlink/race protections where relevant, and actor/tenant authorization**. A Semgrep rule matching `sendFile(req.query.file)` cannot prove either layer is sufficient.

## 18. Mass Assignment: Catching Whole-JSON-Body Object Assignment

In Node.js, the pattern:

```javascript
app.patch("/profile", (req, res) => {
  // Unsafe if req.body includes role/isAdmin/tenantId.
  Object.assign(account, req.body);
  res.json({ updated: true });
});
```

Rule:

```yaml
rules:
  - id: js.api.review-object-assign-request-body
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Review bulk assignment of request body to an object; enforce explicit
      writable fields and per-object/field authorization.
    pattern: Object.assign($TARGET, req.body)
```

This rule **catches only one `Object.assign` shape**. It misses `{...req.body}`, ORM `update(req.body)`, spread destructuring, nested patch operations, JSON Patch, or service-layer mapping. Nor does it prove `$TARGET` is a persistent entity or sensitive object.

### 18.1. Fixes Must Enforce Field Ownership

For profile updates, the API request DTO should accept only `displayName`/`phone` with explicit mapping, denying client updates to `role`, `tenantId`, `approved`, or `creditLimit`. Verify **field-level policy**, owner/tenant, and state; use API tests comparing state before and after. Replacing `Object.assign` with a helper that still copies all fields **hides the pattern without fixing the root cause**.

## 19. XSS Risk in HTML-Returning APIs: Spot the Sink, Don't Guess Impact

In Express, `res.send` can return HTML with a client-controlled string, or plain text/JSON depending on content type and framework behavior:

```javascript
app.get("/preview", (req, res) => {
  res.type("html");
  res.send(req.query.preview);
});
```

Direct review rule:

```yaml
rules:
  - id: js.express.review-untrusted-html-response
    languages: [javascript, typescript]
    severity: WARNING
    message: Review direct request data returned as HTTP response body.
    patterns:
      - pattern-either:
          - pattern: res.send(req.query.$FIELD)
          - pattern: res.send(req.body.$FIELD)
      - pattern-inside: |
          $APP.get($PATH, (req, res) => {
            ...
          })
```

**Note:** this pattern does not constrain `Content-Type: text/html`; the name `review-untrusted-html-response` is a **hypothesis**, not an XSS certificate. For JSON/text responses or escaped templates, impact differs. For dedicated XSS triage, reviewers inspect **HTML/attribute/JS/CSS/URL contexts, escaping/sanitizers, and browser behavior**. ZAP/browser tests with harmless markers help verify runtime rendering.

### 19.1. Do Not Use CSP to Pretend an Unsafe Sink Is Fixed

CSP is a **defense-in-depth layer**, not a replacement for output encoding or safe DOM sinks. If displaying plain text only, use `textContent` on the client; if controlled HTML is needed, apply an appropriate sanitizer and test allowed cases. Never add a CSP and close an unreviewed raw `innerHTML` finding.

## 20. Why Patterns Alone Cannot Detect BOLA/IDOR

Consider an API:

```java
@GetMapping("/api/orders/{id}")
public OrderDto get(@PathVariable String id) {
    return orderService.findById(id);
}
```

Calling `findById` **does not prove BOLA**: `orderService.findById` may enforce owner/tenant policy internally or sit behind a wrapper guard before returning data. Conversely, `@PreAuthorize` on an API does not guarantee proper **object-level authorization**.

A very coarse review rule:

```yaml
rules:
  - id: java.spring.review-get-by-id-controller
    languages: [java]
    severity: INFO
    message: Review object-level authorization for resource lookups.
    pattern: return $SERVICE.findById($ID);
```

This is purely a **review prompt**, prone to high FP counts while missing APIs calling other helpers. It **must never** enter a High/CRITICAL blocking gate without triaging on a representative codebase.

### 20.1. What Evidence Does Real BOLA Verification Require?

Describe actors, owners, tenants, resources, and policy. Staging example:

| Actor | Tenant | Resource | Marker |
|---|---|---|---|
| `alice-blue` | `tenant-blue` | `order-a` | `SYNTHETIC_ORDER_A` |
| `bob-blue` | `tenant-blue` | `order-b` | `SYNTHETIC_ORDER_B` |
| `carol-red` | `tenant-red` | `order-c` | `SYNTHETIC_ORDER_C` |

Positive control: Carol can read `order-c`. Negative control: Alice requesting `order-c` must be denied with zero `SYNTHETIC_ORDER_C` markers in responses or side effects. **A Semgrep `findById` rule only puts code into review**; integration/API tests prove business policy in an authorized environment.

## 21. `pattern-not`: Cutting Noise at the Risk of Dropping Dangerous Cases

Semgrep supports **`pattern-not`** to exclude a defined structure. Illustrative example:

```yaml
rules:
  - id: js.express.review-redirect-except-fixed-dashboard
    languages: [javascript]
    severity: WARNING
    message: Review redirect target.
    patterns:
      - pattern: res.redirect($DEST)
      - pattern-not: res.redirect("/dashboard")
```

The second clause excludes only redirects to that **specific literal path**. If many fixed-path routes are valid, add precise exclusions or switch to a rule targeting **direct input**. **Avoid overly broad `pattern-not` clauses** like excluding all `res.redirect(safeRedirect(...))` calls without verifying what the helper actually enforces.

### 21.1. Add Negative Patterns Only When Paired with Invariants and Tests

A sound pattern suppression requires:

1. Positive cases caught before and still caught after the edit.
2. Hard negatives excluded because they are genuinely safe **per verified policy**.
3. Nearby dangerous syntax variants still matching.
4. Clear ownership and review rationale.

**Silencing an alert does not fix a vulnerability.** Separate tuning a rule to reduce FPs from modifying code to enforce a security invariant.

## 22. `pattern-not-inside` and the Risk of Trusting Ineffective Guards

`pattern-not-inside` can exclude matches inside a known block, yet it is a major source of **serious false negatives** when applied mechanically.

Example never to infer safety from blindly:

```java
if (isTrustedDestination(url)) {
    // Example: helper might miss redirects or DNS rebinding.
    return restTemplate.getForObject(url, String.class);
}
```

If a rule excludes every sink inside `if (isTrustedDestination(...))`, it trusts a **helper name** without knowing whether the helper validates protocol, host, redirects, or network boundaries. Even when the block matches cleanly, policy enforcement may be inadequate.

**Principle:** reserve `pattern-not-inside` for **verified safe patterns with concrete semantics**, never for functions simply named like validation. For complex semantic guards, prefer taint/dataflow review and tests.

## 23. `metavariable-regex`, `metavariable-pattern`, and `focus-metavariable`

Constraint operators make rules sharper when used properly:

| Technique | Purpose | Limitation |
|---|---|---|
| `metavariable-regex` | Filter metavariable text by regex | Does not inspect runtime values |
| `metavariable-pattern` | Apply another pattern to a captured expression | Requires understanding parser/language context and thorough testing |
| `focus-metavariable` | Pin alert location onto the key expression | Does not give the rule dataflow intelligence |
| `pattern-inside` | Scope matches inside a syntactic region | Can miss paths through helpers/services |
| `pattern-not` | Exclude a specific match shape | Can hide bugs if too broad |

Example using **focus metavariable** on the destination:

```yaml
rules:
  - id: js.express.focus-redirect-destination
    languages: [javascript]
    severity: WARNING
    message: Review this redirect destination expression.
    patterns:
      - pattern: res.redirect($DEST)
      - focus-metavariable: $DEST
```

The rule **alerts on `$DEST`** instead of the whole call, helping reviewers spot the input quickly. Yet it still matches a safe literal `"/home"` without extra filters. Focus improves **location clarity**, not the accuracy of the risk conclusion.

### 23.1. `metavariable-pattern` on an Expression

```yaml
rules:
  - id: js.express.review-redirect-query-expression
    languages: [javascript]
    severity: WARNING
    message: Review redirect destination derived directly from query.
    patterns:
      - pattern: res.redirect($DEST)
      - metavariable-pattern:
          metavariable: $DEST
          pattern: req.query.$FIELD
```

Unlike the single-`pattern` example, this illustrates **capturing the destination and constraining its shape**. Test against your Semgrep parser/version; do not assume it covers wrappers or helpers. When a direct pattern suffices, `res.redirect(req.query.$FIELD)` is simpler and easier to audit.

## 24. Context-Bound Limits of Ellipsis (`...`)

Semgrep uses `...` to omit irrelevant elements, e.g.:

```yaml
rules:
  - id: java.review-url-client-call
    languages: [java]
    severity: WARNING
    message: Review URL and redirect policy for outbound HTTP requests.
    pattern: $CLIENT.getForObject($URL, ...)
```

Here `...` represents trailing arguments after `$URL`. It does **not** mean "any dataflow anywhere across the program." Inside `pattern-inside`, ellipsis can span statements in a block **per language grammar**. Common pitfalls:

- Placing ellipsis where the parser forbids it.
- Overusing ellipsis so unrelated logic matches.
- Assuming ellipsis guarantees statements execute along the same runtime path.
- Leaving too many unconstrained metavariables so nearly everything matches.

**Solution:** validate rules, write tests for concrete behaviors, inspect match locations/snippets, and document scope/limitations before gating CI.

## 25. When to Move from Structural Matching to Taint Mode

When source and sink sit across statements or functions, patterns become too rigid:

```java
public String search(String reference) {
    String sql = buildQuery(reference);
    return repository.queryRaw(sql);
}
```

A rule looking only for `$STMT.executeQuery($LEFT + $RIGHT)` misses `buildQuery(reference)` if its implementation sits in another file. **Taint analysis** models sources, propagation, and sinks to catch flows invisible to single-expression patterns.

Illustrative **conceptual Semgrep taint mode example**, starting from a Servlet API source and JDBC sink. Must be validated against your Semgrep version and project model:

```yaml
rules:
  - id: java.review-servlet-input-to-statement
    languages: [java]
    severity: WARNING
    mode: taint
    message: >-
      Review servlet input reaching a raw JDBC Statement SQL argument.
      Verify parameter binding and source/sink modeling.
    pattern-sources:
      - pattern: $REQ.getParameter(...)
    pattern-sinks:
      - pattern: $STMT.executeQuery($SQL)
```

### 25.1. Why Taint Still Produces FPs and FNs

- The rule marks `getParameter` as a source, yet data may be **allowlisted/transformed** into fixed structures.
- `executeQuery` might receive an **SQL constant** or a value unaffected by the source.
- Unmodeled interprocedural propagation, framework abstractions, and sanitizers cause FNs.
- Taint capabilities vary across versions/modes; never claim a simple config sees every service boundary.
- **Authorization logic** is not solved merely by tracking tainted data.

Taint tracks more flows than structural patterns, yet works only as well as its verified sources, sinks, sanitizers, and call paths. For complex cases, **CodeQL** adds deep dataflow/call-graph queries; runtime tests remain necessary to verify impact.

## 26. How CodeQL and Semgrep Complement Each Other

| Scenario | Where structural Semgrep fits | What CodeQL adds |
|---|---|---|
| Direct `res.redirect(req.query.next)` | Fast matching and easy rule authoring | Intermediate-variable/scope tracing when modeled |
| SQL concat right inside `executeQuery` | Direct structural rule | Cross-function source–sink paths |
| Custom API wrappers | Needs many variants or taint | Custom queries/models for stack-specific flows |
| Hardcoded dangerous APIs | Clear sink-centric rules | Additional reachability/flow analysis if queried |
| BOLA missing guards | Flags methods for review | Call/dataflow helps, though business policy remains manual |
| Business state transitions | Pattern rules assist review | Cannot prove business invariants without semantic models |

**Never assume CodeQL automatically proves "exploitability."** A dataflow trace missing framework models still yields FPs/FNs; Semgrep and CodeQL labels are **triage signals**, not final risk ratings.

## 27. OWASP ZAP: Verifying Runtime Behavior After Semgrep Alerts

Suppose Semgrep flags a query-derived redirect. A **safe verification** workflow:

1. Review code to confirm routes, middleware, destination validation, and origin policies.
2. Deploy the build matching **the exact source commit and artifact digest** to authorized staging.
3. Use a test destination **owned by the team**, never pointing to third-party sites to capture traffic.
4. Send an allowed redirect request and an out-of-allowlist destination request; check `Location` headers and statuses against the API contract.
5. Inspect browser behavior when needed; never infer impact from one header alone.
6. Record finding ID, scan run ID, test actor, config version, sanitized response, and outcome.

**ZAP Baseline** focuses on spidering/passive checks and **does not run deep business API scenarios** without explicit configuration. Never mark a Semgrep SQLi or BOLA finding invalid simply because ZAP reported `0 alerts`; ZAP may have skipped the route, lacked authentication, or hit an older image.

```bash
# Strictly on authorized staging, scope, and safe GET paths.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 -r zap-baseline.html -J zap-baseline.json
```

Tenant-isolation API tests require **dedicated clients/tests** using synthetic actors and markers. Active DAST can mutate state; run it only with approval, bounded scope, and cleanup.

## 28. A Rule's Test Suite Must Cover Diverse Variants

Testing a rule solely on samples invented by its author leads to **overfitting**. Suggested matrix:

| Case ID | Scenario | Expectation for direct-query-redirect rule |
|---|---|---|
| `JS-01` | `res.redirect(req.query.next)` | Match |
| `JS-02` | `res.redirect(req.query.returnUrl)` | Match |
| `JS-03` | `res.redirect("/dashboard")` | No match |
| `JS-04` | `res.redirect(req.body.returnUrl)` | No match in query-only rule; matches in expanded rule |
| `JS-05` | `const dest=req.query.next; res.redirect(dest)` | Not guaranteed to match in direct-only rule |
| `JS-06` | `response.redirect(request.query.next)` | Misses if rule hardcodes `res`/`req` |
| `JS-07` | `res.redirect(req.query["next"])` | Needs testing; not covered by default |
| `JS-08` | `res.redirect(validatedUrl)` | Misses direct-only; validator needs code review |
| `JS-09` | `res.redirect(req.query.next)` after middleware allowlist | Still matches direct shape; FP candidate after triage |
| `JS-10` | Helper `redirectToNext(req, res)` | Inspect implementation; direct-only rule may miss |

If the rule's stated goal is **reviewing redirects taken directly from requests**, `JS-09` remains a valid match of the **risk pattern**, not necessarily a pattern-level FP. If the goal is defined as **exploitable open redirect**, `JS-09` is an FP. **Declare your target ground truth explicitly** before computing precision.

### 28.1. Negative Tests Must Include Hard Negatives

- Server-defined constant destinations.
- Verified destination enum mappings.
- Paths properly allowlisted after decoding/normalization.
- HTTP clients using fixed URLs despite risky-looking method names.
- Prepared statements with bound values.
- Controllers backed by accurate object-level guards in services.

Never mark a case negative just because a helper name contains `safe` or a comment says `validated`.

## 29. Running Scans to Capture Reproducible Evidence

Example scanning with a tested rule:

```bash
# Repo must have an explicit source SHA; tool/ruleset versions pinned in CI.
git rev-parse HEAD

# Run rule on code; save JSON for triage rather than eyeballing console output.
semgrep scan \
  --config rules/js/express-query-redirect.yml \
  --json --output semgrep-results.json .
```

With multiple rulesets:

```bash
semgrep scan \
  --config rules/security/ \
  --json --output semgrep-security-results.json .
```

**Do not equate "scanner process exited cleanly" with "zero findings."** A scan can succeed while reporting alerts; CI must check **tool health**, output schema, scanned files, and policy gates separately. Flags, profiles, and exit semantics vary across Semgrep versions; pin versions, test in a CI sandbox, and write manifests.

### 29.1. Verifying Coverage

Confirm:

- Does the scanned repository/SHA match the PR head or synthetic merge commit?
- Does the ruleset revision match the approved release?
- Which paths were excluded by config or CLI flags?
- Are JavaScript/TypeScript/Java supported by the parser in the active mode?
- Were oversized or generated files skipped?
- Were there parser errors, timeouts, partial scans, or missing rules?

**A zero-alert report** on un-scanned regions proves nothing about vulnerability absence.

## 30. Reading Semgrep Results: From Rule ID to Decision

A **simplified hypothetical** JSON result illustrating logical fields:

```json
{
  "check_id": "js.express.direct-query-redirect",
  "path": "src/routes/login.js",
  "start": {"line": 12, "col": 3},
  "end": {"line": 12, "col": 31},
  "extra": {
    "message": "Check query-derived redirect target against a server-side allowlist.",
    "severity": "WARNING"
  }
}
```

This is **illustrative data**, not an actual Semgrep report executed here. Exact fields, metadata, and fingerprints vary by version/output mode. During triage, reviewers should record:

| Field to add | Reason |
|---|---|
| Rule ID/version | Did the rule change since baseline? |
| File/symbol/call site | Identify where to fix or source origin |
| Source commit + scanned scope | Confirm the finding belongs to target code |
| Candidate source and sink | What data reaches the call? |
| Guard/middleware/context | Are equivalent controls present? |
| Exploit preconditions | Is the route reachable; which roles/flags? |
| Confidence and business impact | Unverified or runtime-confirmed? |
| Decision/owner/deadline | FP, confirmed, needs review, mitigation/fix |

Never determine final severity solely from `extra.severity`. A `High` rule may be a false positive; a `Warning` rule in a sensitive data-access path may demand higher priority.

## 31. Rule Precision/Recall: Evaluating Against Labeled Cases

Suppose a **hypothetical** benchmark has 30 API cases with truly uncontrolled input redirects and 40 API cases safe per invariant, labeled independently of Semgrep:

| Outcome | Case count |
|---|---:|
| True Positive (TP) | 23 |
| False Positive (FP) | 5 |
| False Negative (FN) | 7 |
| True Negative (TN) | 35 |

\[
\mathrm{Precision}=\frac{TP}{TP+FP}=\frac{23}{28}\approx82.1\%
\]

\[
\mathrm{Recall}=\frac{TP}{TP+FN}=\frac{23}{30}\approx76.7\%
\]

\[
\mathrm{F1}=\frac{2TP}{2TP+FP+FN}=\frac{46}{58}\approx79.3\%
\]

**Do not apply these numbers to real-world Semgrep performance.** They illustrate calculation steps once ground truth and matching policies exist. `TN` counts only explicitly declared negative opportunities, never every silent line of code. `NOT_ASSESSED`/scan errors must be tracked separately and never counted as TN.

### 31.1. Never Compute Recall by Inspecting Only the Scanner's Own Alerts

If a team inspects only 28 alerts and confirms 23 are valid, they measure **precision among reviewed alerts**. They remain blind to the **7 FNs** without independent positive cases. Good workflows pair security review or independent fixtures to uncover what the scanner missed.

## 32. False Positives: Diagnose Root Causes Instead of Blanket Suppressing

Common FP causes in structural rules:

1. **Overly broad pattern:** `$CLIENT.getForObject` matches HTTP clients never receiving untrusted destinations.
2. **Guard sits elsewhere:** input was already allowlisted/normalized before the call.
3. **Constant/literal:** command/query/destination is not caller-controlled.
4. **Library type mismatch:** same method name on a different class.
5. **Test/demo code:** rule ran on samples intentionally holding flawed examples.
6. **Framework semantics:** paths or request bodies passed through an effective mapper sanitizer.

**Triage process:** inspect source–sink and guards; verify build/route; test behavior on fixtures if needed; conclude **TRUE_POSITIVE, FALSE_POSITIVE, NEEDS_REVIEW, or NOT_ASSESSED** per policy. Never cite "could not reproduce because token expired" as proof of a false positive.

### 32.1. Tune the Rule or Create an Exception?

| Situation | Preferred action |
|---|---|
| Repeated FPs on a pattern describable more precisely | Refine the rule with regression tests |
| FP confined to one module with a verified wrapper | Scope-limited exception/review; never drop the whole repo |
| Valid finding awaiting incomplete remediation | Keep ticket, owner, and SLA; never call it FP |
| Rule lacks framework model | Record gap; tune rule/taint/CodeQL model |
| Scanner output shifts after ruleset upgrade | Rule-migration triage; don't assume new code bugs |

**Never use `nosemgrep` or file exclusions merely to turn dashboards green.** Justified suppressions need a reviewer, narrow scope, evidence, and a review date.

## 33. False Negatives: Catching Misses with Deliberate Testing

A rule `res.redirect(req.query.$PARAM)` can miss:

```javascript
// Equivalent source/flow shapes that miss direct-only matching.
const destination = req.query.next;
res.redirect(destination);

const { next } = req.query;
res.redirect(next);

const destinationFromBody = request.body.redirectTo;
response.redirect(destinationFromBody);
```

FN causes include **shape differences, aliases, scope, interprocedural flows, parsers, exclusions, or guard models**. Piling on arbitrary patterns can spike FPs fast. Workflow:

1. Record the case ID and missed path.
2. Check whether it sits inside the rule's declared scope.
3. If yes, add a positive test and improve the rule.
4. If unsuited for structural matching, escalate to taint/CodeQL/custom integration tests.
5. Report coverage gaps and residual risk; never label a rule `100% complete`.

**FNs matter most on sensitive APIs**, yet FP control remains essential. Tune thresholds by data classification, criticality, and reviewer bandwidth.

## 34. Controlled Scope and Exclusion Management

Teams often exclude `vendor` or generated files for faster scans. That is reasonable when separate dependency/generated-code policies exist, but never exclude application code due to alert volume.

```yaml
rules:
  - id: js.express.review-direct-user-redirect
    languages: [javascript, typescript]
    severity: WARNING
    message: Review user-derived redirect destinations.
    pattern-either:
      - pattern: res.redirect(req.query.$FIELD)
      - pattern: res.redirect(req.body.$FIELD)
    paths:
      exclude:
        - "vendor/**"
        - "**/*.generated.js"
```

**Note:** `paths.exclude` constrains where this rule applies by path matching, while CLI/repo configs may filter at other layers. Inspect **actual post-scan coverage**. Avoid overly broad globs like `src/**` that drop business code. Generated files **edited by hand or handling security-sensitive data** still require clear policy.

## 35. Connecting Rule Tests to CI/CD

A sound pipeline separates these layers:

```mermaid
flowchart TD
    A["PR source SHA + ruleset revision"] --> B["Validate Semgrep YAML + rule tests"]
    B --> C{"Rule syntax/tests pass?"}
    C -- "No" --> X["BLOCKED: rule quality failure"]
    C -- "Yes" --> D["Semgrep scan on right source and scope"]
    D --> E{"Scanner completed + report valid?"}
    E -- "No" --> Y["BLOCKED: scan incomplete"]
    E -- "Yes" --> F["Normalize findings + baseline + triage"]
    F --> G{"New blocking security finding?"}
    G -- "Yes" --> H["FAIL / mandatory review"]
    G -- "No" --> I["PR gate PASSES per policy"]
    I --> J["Build immutable artifact + deploy staging"]
    J --> K["Complementary CodeQL + ZAP/API regression tests"]
    K --> L["Release gate: risk + runtime evidence"]
```

**Rule tests** must run on rule YAML edits or Semgrep upgrades, not solely on application code edits. **Scan failures** must produce `BLOCKED`, never `PASS` from empty outputs. PRs can run Semgrep quickly while CodeQL full scans and ZAP runtime gates run pre-merge/staging per budget and policy.

## 36. Illustrative Pipeline Contract YAML (Not a Ready-to-Run CI Config)

```yaml
# Illustrative pseudocode, NOT GitHub/GitLab/Jenkins syntax.
workflow: custom-semgrep-security-rules
stages:
  - name: checkout
    require_exact_source_sha: true
    output: [source_sha]
  - name: validate_rules
    tool: Semgrep
    tasks: [validate_rule_schema, run_ruleid_ok_tests]
    require_pinned_version: true
    on_error: BLOCKED
  - name: scan
    tool: Semgrep
    config_ref: approved-security-ruleset
    require_scope_manifest: true
    output: [json_report, scan_status, tool_version, source_sha]
    on_failure_or_partial: BLOCKED
  - name: triage
    inputs: [new_findings, approved_baseline, review_records]
    require_evidence_and_owner_for_exceptions: true
  - name: pr_gate
    fail_on_confirmed_new_blocking_findings: true
    hold_on_unresolved_high_risk: true
  - name: verify_runtime
    tools: [CodeQL, OWASP_ZAP, api_regression_tests]
    staging_only: true
    require_artifact_digest_match: true
  - name: audit
    outputs: [scan_manifest, finding_decisions, policy_revision]
```

To operationalize this, implement commands, access controls, parsers/validators, runners, secret handling, report uploads, and policy evaluators. Writing `on_failure_or_partial: BLOCKED` in YAML does not make a CI platform understand or enforce it automatically.

### 36.1. Separate Blocking Policy from Tool Execution Success

- **Tool health PASS, alerts present:** policy/triage decides which findings block.
- **Tool health PASS, no alerts in scope:** zero findings under the active ruleset; **does not prove all flaws are gone**.
- **Tool health FAIL / missing coverage:** `BLOCKED`; never record `0 vulnerabilities`.

Never use `semgrep ... || true` to hide scanner crashes without verifying outputs. For review-only rules, configure gate policies explicitly while keeping **scan health** mandatory.

## 37. Diff-Aware Scans and Baselines for Legacy Debt

Legacy repositories may already hold many alerts. Strategy:

1. Run a **full Semgrep scan** on a fixed milestone commit, storing ruleset/scope/report hashes.
2. Triage legacy findings by owner, impact, confidence, and SLA; baseline **does not equal accepted risk**.
3. On PRs, run full or diff-aware scans appropriately, blocking **newly introduced blocking findings**.
4. Track ruleset upgrades: alerts newly surfacing from added rules (**newly detected**) differ from bugs introduced by PR code.
5. Schedule periodic full `main` scans and debt burndown; never auto-reset baselines on every merge.

```bash
# Example when Semgrep CLI version supports --baseline-commit
# and checkout has sufficient Git history to resolve merge-base.
semgrep scan \
  --config rules/security/ \
  --baseline-commit <MERGE_BASE_SHA> \
  --json --output semgrep-pr-diff.json .
```

**Diff-aware scans** highlight changed code; they do not replace full scans or security review of old code newly made reachable by a PR. If `<MERGE_BASE_SHA>` is absent in a shallow checkout, fix CI preflight rather than assuming zero findings.

## 38. Every Custom Rule Needs an "Operations Runbook"

Maintain each rule like an internal product unit:

| Field | Should contain |
|---|---|
| Rule ID | `js.express.direct-query-redirect` |
| Purpose | Review direct query-derived redirects |
| Scope | JS Express route shapes; does not cover all aliases/flows |
| Owner | AppSec + stack owner |
| References | CWE/OWASP or design policies; not substitutes for proof |
| Positive fixtures | Request input → redirect patterns to catch |
| Hard-negative fixtures | Constant paths and reviewed validated helpers |
| Known false negatives | Bracket access, aliases, helpers, dataflow |
| Alert message | States action; never claims unverified exploit |
| Confidence expectation | Pattern may be suspicious; needs validation |
| CI classification | Review-only until precision justifies blocking |
| Review triggers | Semgrep upgrades, Express API shifts, codebase refactors |

**Never drop a brand-new broad rule straight into blocking gates across thousands of repositories.** Start in review/report-only mode, measure TP/FP/FN on representative code, check triage load, and promote enforcement gradually.

## 39. Hands-On Exercise A: Writing a Rule for Request-Body Redirects

**Prompt:** An API takes `req.body.returnUrl` and passes it directly to `res.redirect`. Write a JavaScript rule and create positive/negative tests.

```javascript
app.post("/continue", (req, res) => {
  // Needs review: client body decides destination.
  res.redirect(req.body.returnUrl);
});

app.get("/dashboard", (req, res) => {
  // Valid: server-chosen literal path.
  res.redirect("/dashboard");
});
```

**Requirements:**

1. Pick a clear, stable rule ID.
2. Use `pattern` (or `pattern-either` if including query).
3. Write `ruleid` for the body case and `ok` for the literal path.
4. List at least **three possible FNs** when input flows through variables or helpers.
5. Explain why the rule produces **review candidates** rather than proving open redirect.

### 39.1. Solution Guide

```yaml
rules:
  - id: js.express.review-body-redirect
    languages: [javascript]
    severity: WARNING
    message: Review request body used directly as redirect destination.
    pattern: res.redirect(req.body.$FIELD)
```

Test fixture:

```javascript
// ruleid: js.express.review-body-redirect
res.redirect(req.body.returnUrl);

// ok: js.express.review-body-redirect
res.redirect("/dashboard");
```

**Expected FNs:** `const x=req.body.returnUrl; res.redirect(x)`, calls via an insecure `safeRedirect(req.body.returnUrl)` helper, or different variable names like `response`/`request`. Add variant tests rather than stopping after one pass.

## 40. Hands-On Exercise B: Scoping a Java Spring Rule Properly

**Prompt:** Detect **direct HTTP command execution** in `@PostMapping`, then contrast with catching every sink inside services.

Simulated code:

```java
@PostMapping("/maintenance/run")
public String run(@RequestParam String operation) throws Exception {
    // Do not use this code in real environments.
    Runtime.getRuntime().exec(operation);
    return "ok";
}

public void runInternalMaintenance() throws Exception {
    Runtime.getRuntime().exec("echo synthetic");
}
```

**Requirements:**

1. Write a handler-centric rule using `pattern-inside` and `pattern`.
2. Write a sink-centric rule `Runtime.getRuntime().exec($CMD)`.
3. Explain why coverage and FP rates differ between the two.
4. Point out that a service method receiving controller input can be missed by the handler-centric rule.
5. State the root-cause fix: server-side allowlisted operation IDs and validated arguments, avoiding client-supplied shell commands.

### 40.1. Brief Solution Guide

Handler-centric rule appears in Section 13; sink-centric rule in Section 12. Never label every match `command injection confirmed`. After static review, write lab unit/API tests proving **operation IDs are allowlisted** and users cannot control command structure.

## 41. Hands-On Exercise C: Triaging Alerts and Making CI Decisions

A PR shows hypothetical signals:

| Finding | Evidence | Reasonable status |
|---|---|---|
| `F1` Semgrep: `res.redirect(req.query.next)`; helper unseen | Direct pattern match; preconditions unknown | NEEDS_REVIEW |
| `F2` Java `executeQuery($L+$R)` where both strings are allowlisted literals | Code review confirms no untrusted value | FALSE_POSITIVE under injection invariant |
| `F3` `Runtime.exec` receives `@RequestParam` variable; route reachable | Clear source–sink; sandbox unchecked | HIGH_CONFIDENCE / urgent review |
| `F4` API lets Alice read Carol's marker on matching staging build | Verified runtime impact | CONFIRMED; may FAIL per policy |
| `F5` CodeQL database failed; empty report | No scan evidence | BLOCKED |
| `F6` Semgrep rule test failed after ruleset edit | Invalid rule quality | BLOCKED rule promotion |

**Task:** state the security invariant, reviewer, fix or follow-up, and needed test scope for each case; distinguish **finding triage status** from **CI gate status**. `F4` is runtime BOLA evidence even if simple Semgrep rules missed it. `F5/F6` are never `PASS` on empty output.

### 41.1. Never Substitute Severity Labels for Confidence and Impact

A pattern rule set to `ERROR` only prioritizes review; it does not prove attacker-controlled sources, reachable dataflow, or business impact. Unclear cases get `NEEDS_REVIEW` with an owner and deadline instead of silently passing. If a new ruleset floods FPs, **tune rules/tests and policies** under review rather than stripping the risk class from the gate.

## 42. Gherkin for Rule Testing and Runtime Behavior

```gherkin
Feature: Semgrep structural rules for risky APIs

  Scenario: Detect redirect directly taking a query parameter
    Given a Semgrep rule reviewing res.redirect receiving a req.query field
    And a JavaScript fixture containing res.redirect(req.query.next)
    When running rule tests with the pinned Semgrep version
    Then a finding is matched at that call site
    And the rule test does not depend on network input or a browser

  Scenario: Do not alert on redirects using a constant path
    Given a test fixture containing res.redirect("/dashboard")
    When running rule js.express.direct-query-redirect
    Then no match is produced by the direct-query rule on that line

  Scenario: Detect rule change breaking regression tests
    Given a rule YAML with positive and hard-negative fixtures
    And a PR edits the rule so the positive fixture stops matching
    When CI runs Semgrep tests
    Then the rule-validation job fails
    And the rule is not promoted to the blocking ruleset

  Scenario: Do not infer complete SQL Injection coverage from a direct-call pattern
    Given a rule matching only Statement.executeQuery with direct concatenation
    And a service building the query in an intermediate variable
    When the scan does not alert on the service's executeQuery line
    Then the result is recorded as a detection limitation of the rule
    And the reviewer considers complementary taint/dataflow analysis

  Scenario: Semgrep BOLA alert does not replace integration authorization tests
    Given Alice and Carol have synthetic order data across two tenants
    And the API exposes a GET route by order ID
    When an API negative test requests Carol's resource with Alice's session
    Then the response must not contain Carol's private marker
    And Semgrep remaining silent is not sufficient reason to skip that test

  Scenario: Scanner lacking coverage must not be marked PASS
    Given a custom ruleset with mandatory Java and JavaScript rules
    And the scanner fails to parse a Java module
    When CI collects a scan report with zero alerts from the Java module
    Then that module is recorded as BLOCKED or NOT_ASSESSED
    And the gate does not assume the module is safe

  Scenario: Fix verified against the matching staging build
    Given an SQLi issue fixed using parameter binding at source commit c2
    And staging currently runs an image digest from commit c1
    When OWASP ZAP or an API test does not reproduce the alert
    Then runtime verification for c2 is recorded as BLOCKED
    And the finding is not closed as FIXED_VERIFIED for c2
```

Gherkin defines **acceptance criteria** and does not execute by itself without step definitions, fixture code, Semgrep CLI, API clients, and staging authorization. Static tests **need no** dangerous execution—only source analysis. Dynamic tests must stay strictly within agreed environments and synthetic data.

## 43. Common Mistakes When Authoring Custom Semgrep Rules

| Issue | Symptom | Fix |
|---|---|---|
| Bad YAML indentation | Rule fails to parse | Validate YAML/config before scanning |
| Wrong language selected | Misses matchable code | Test JS/TS/Java separately |
| Forgot `$` on metavariable | Matches literal identifier; few or zero hits | Review pattern and fixtures |
| Used `patterns` instead of `pattern-either` | Mistakenly ANDs query and body sources | Separate AND/OR and test |
| Overly rigid `pattern-inside` | Misses handlers outside that exact shape | Add variants or broaden scope |
| `metavariable-regex` on field names | Misses business-named fields | Test variants; document known FNs |
| Overly broad `pattern-not` | Dangerous cases disappear | Re-check hard positives after suppressing |
| Mistaking pattern for taint flow | Misses intermediate variables/helpers | Use taint/CodeQL or review |
| Missing hard negatives | FPs explode on large repos | Build negative fixtures with valid guards |
| Treating every sink match as an exploit | Inflated severity/risk | Verify source, guards, and impact |
| Unversioned ruleset edits | Cannot explain appearing/disappearing alerts | Pin versions and track rule migrations |
| Scanning new code while DAST hits old image | Fix verified against wrong build | Tie source SHA to build digest |
| Swallowing tool errors with `|| true` | Fake green CI | Block whenever scan health/coverage fails |
| Suppressing all legacy findings | New debt goes untracked | Approved baseline with expiry |

### 43.1. Checklist for Debugging a Non-Matching Rule

1. Did rule YAML **pass validation** and is the file loaded via `--config`?
2. Does `languages` match the source file and parser version?
3. Does the code match the pattern's **exact syntactic structure**?
4. Do metavariables/ellipses capture the right argument or statement?
5. Is `patterns` ANDing mutually exclusive conditions?
6. Are `pattern-inside`/`pattern-not` accidentally dropping matches?
7. Was the file excluded/ignored, oversized, hit a parser error, or timed out?
8. Do `ruleid`/`ok` test files reference the exact rule ID?
9. Is the gap inherent to **structural matching** or a different code path needing taint/CodeQL?
10. Should you **test against new dangerous variants** before widening the rule?

## 44. Pre-Merge Checklist Before Promoting Rules into CI/CD

- [ ] Rule targets a specific risky API or security invariant, not "find all bugs."
- [ ] Rule ID is stable, with clear owner, scope, severity, message, and guidance.
- [ ] Tests cover sources, sinks, and risky variants **within scope**.
- [ ] Negative/hard-negative tests cover safe code that looks risky.
- [ ] Documentation explains **what a match means** and what remains unproven.
- [ ] Uses `pattern` for one shape, `pattern-either` for OR, and `patterns` for AND appropriately.
- [ ] `pattern-inside` scopes accurately without silently dropping unmodeled helper/service paths.
- [ ] `metavariable-regex` is tested with names/expressions beyond typical examples.
- [ ] Never suppresses via `pattern-not`/`pattern-not-inside` without verifying guards.
- [ ] Checked FP/FN before promoting a rule from review-only to blocking.
- [ ] False positives carry evidence/owner/scope and review dates; no blanket suppressions.
- [ ] Never equates `Severity: ERROR` with CVSS Critical or confirmed exploit.
- [ ] Semgrep scans/tests run on pinned tool versions and ruleset commits.
- [ ] YAML/schema and parser validation run before full scans.
- [ ] `ruleid`/`ok` tests run in CI whenever rulesets change.
- [ ] Test snippets never contain real credentials or customer data.
- [ ] Source SHA, scan scope, includes/excludes, tool version, and report hashes are retained.
- [ ] Scanner failures/partial/invalid reports yield `BLOCKED`, never PASS.
- [ ] When using baselines, newly introduced issues are distinguished from newly detected ones from rule upgrades.
- [ ] Complex flows consider Semgrep taint or CodeQL dataflow.
- [ ] BOLA/business logic has owner/tenant API tests and side-effect oracles.
- [ ] XSS/CORS/redirect browser/DAST tests use context, scope, and harmless markers.
- [ ] ZAP runs strictly on approved staging; active scans have bounds and cleanup.
- [ ] Fixes are verified against the exact source/build/artifact digest and environment.
- [ ] Security gates output explicit PASS/FAIL/NEEDS_REVIEW/BLOCKED reasons and audit evidence.
- [ ] Rule changes receive independent review; PRs cannot relax rules to bypass findings.
- [ ] Metrics track TP/FP/FN, reviewer time, rule drift, and per-module coverage.

## 45. Summary

**Writing pattern-matching rules for risky APIs** with Semgrep starts with a clear **behavior to review** and **security invariant**. Use `pattern` and metavariables for syntax, `pattern-either` for OR options, `patterns` for AND conditions, `pattern-inside` for context scoping, and exclusions **only with evidence and tests**. Every rule needs positive/hard-negative fixtures, FP/FN notes, detection scope, and reviewer guidance—never equating a sink match with an exploited vulnerability.

In **DEVSECOPS_SAST_DAST**, **Semgrep** catches risky callsites early in PRs; **CodeQL** complements with complex source–sink tracing; **OWASP ZAP and API/browser tests** verify running application behavior. Pin versions, protect rulesets, check scan health/coverage, handle false positives responsibly, and gate CI/CD on real risk. **A good rule does not merely "alert"—it is tested, explainable, avoids hiding false negatives, and guides developers to fix root causes rather than silencing the scanner.**
