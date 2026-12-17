# HTTP parameter pollution and how servers interpret duplicate parameters

## 1. Problem statement: one parameter name, multiple values

An HTTP request can contain **the same parameter name multiple times**, for example:

```http
GET /api/reports?reportId=101&reportId=202 HTTP/1.1
Host: staging.learning.example.test
```

The critical question is not simply "is this URL valid?" but **which value the application actually sees for `reportId`**. Depending on the processing layer, software may pick the first value, the last value, the whole list, join them into a string, or reject the request as ambiguous. If a security filter checks one interpretation while the Controller or downstream service uses another, input checks can be bypassed.

That is the core of **HTTP Parameter Pollution (HPP)**: exploiting or accidentally producing **multiple occurrences of a parameter** in query strings or form data, leading to discrepancies in parsing, normalization, and consumption. HPP is not automatically a vulnerability. It becomes an issue when inconsistent interpretation alters **security controls, business outcomes, or accessed data**.

This topic belongs to the **Input Validation Testing** chapter of the `DEVSECOPS_SAST_DAST` module. The lesson teaches how to build DAST tests against running applications, recognize the limits of HTTP responses, inspect Java/Spring code with SAST (Semgrep, CodeQL) to confirm root causes, handle false positives/false negatives, and maintain checks in CI/CD with OWASP ZAP.

**After this lesson, you can:**

1. Distinguish HPP from intentional multi-value parameters and adjacent issues such as duplicate JSON keys.
2. Trace a parameter from URL/form through proxies, WAFs, Servlet containers, Spring binding, and Services.
3. Identify consequences of **first / last / list / join / reject** handling when layers apply conflicting policies.
4. Write explicit API contracts for single-valued and multi-valued parameters without relying on implicit framework assumptions.
5. Safely test duplicate-parameter variations in ZAP, API/integration tests, and MockMvc.
6. Record evidence, classify alerts accurately, and integrate regression checks into CI/CD.

## 2. Where does HPP arise?

### 2.1. URL query string

```http
GET /api/courses?sort=title&sort=createdAt HTTP/1.1
Host: staging.learning.example.test
```

Two `sort=value` pairs share the **same name after decoding**. HTTP/URI syntax defines no universal rule requiring every application to pick the first or last occurrence. Behavior depends on parsers, frameworks, configurations, and API contracts.

Possible design outcomes:

| Interpretation | Value seen by app | When reasonable? | Risk if misused |
| --- | --- | --- | --- |
| **First wins** | `title` | API explicitly specifies first-wins and all layers agree | Validator inspecting last element may miss active value |
| **Last wins** | `createdAt` | API and all layers enforce identically | WAF inspecting first element may validate wrong value |
| **List/array** | `["title", "createdAt"]` | Multi-valued field like `tag`/`filter` allowed to repeat | Logic expecting a scalar may behave unexpectedly |
| **Join/convert** | e.g., `title,createdAt` or alternate representation | Conversion rule is formally specified | Joining values into one string does not equal picking one value |
| **Reject duplicate** | HTTP `400` per API contract | Scalar params, especially IDs, amounts, redirects, permissions | Avoid falsely rejecting legitimately repeatable fields |

**Do not infer runtime behavior from a framework name alone.** Even within one ecosystem, `getParameter()`, `getParameterValues()`, binding a `String`, binding `List<String>`, and gateway parser settings can yield different representations. Verify the exact running version and configuration.

### 2.2. `form-urlencoded` request bodies

Repeated parameters are not restricted to URLs:

```http
POST /api/search HTTP/1.1
Host: staging.learning.example.test
Content-Type: application/x-www-form-urlencoded

tag=security&tag=java
```

A repeatable list of `tag` values **can be completely valid**. Yet if an API permits only one `courseId` and receives `courseId=101&courseId=202`, the application must clearly decide whether to reject or enforce a documented, tested rule.

### 2.3. Query string and form body sharing the same name

```http
POST /api/enrollments?courseId=101 HTTP/1.1
Host: staging.learning.example.test
Content-Type: application/x-www-form-urlencoded

courseId=202
```

In Servlet environments, request-parameter APIs can aggregate values from both the **query string** and **form body** for matching request/encoding types. Ordering and aggregation follow the Servlet implementation and spec; external layers like WAFs/proxies may inspect only query or only body.

If the application fails to specify where `courseId` must come from, one component validating `courseId=101` in the URL while enrollment logic consumes `202` from the body creates a **dangerous inconsistency**. The fix is defining each field's source, detecting ambiguity, and enforcing uniform handling.

### 2.4. Adjacent issues not to conflate

- **Duplicate JSON object keys** like `{"role":"student","role":"teacher"}` also cause parser differences, yet stem from **duplicate JSON keys**, distinct from query/form HPP mechanics. Test separately per JSON parser.
- **Duplicate HTTP headers** involve header-parsing rules and proxy/server smuggling discrepancies; do not equate them automatically with query-parameter HPP.
- **Path parameters** (`/students/{id}`), matrix parameters, and semicolons vary across routers/containers; treat as related only with real parser evidence.
- **Percent-encoding** or Unicode normalization differences can make two names **look distinct before normalization yet identical afterward**; verify specifically rather than assuming uniform decoding across layers.

## 3. Multiple layers can interpret one request differently

### 3.1. Path diagram

```mermaid
flowchart LR
    C["Client<br/>?reportId=101&reportId=202"] --> G["CDN / API gateway"]
    G --> W["WAF / validation layer"]
    W --> P["Reverse proxy"]
    P --> S["Servlet container<br/>parameter parsing"]
    S --> M["Spring MVC<br/>data binding"]
    M --> L["Service / policy"]
    L --> D["Repository / downstream API"]
```

Each layer can hold different assumptions:

| Layer | What must it understand? | Example mismatch |
| --- | --- | --- |
| **Client/UI** | Which fields may repeat | UI sends one ID, yet raw API calls can submit two |
| **CDN/cache** | Query-based cache key normalization | Cache drops a duplicate or reorders params while backend uses another |
| **WAF/gateway** | Which value rules evaluate | WAF checks one occurrence while backend acts on another |
| **Reverse proxy** | URL normalization, routing, query forwarding | Parameter name decoded at one layer, undecoded at another |
| **Servlet container** | Aggregating query/form params | `getParameterValues` holds multiple values while code reads one |
| **Spring MVC binding** | Binding `String`, `List`, `MultiValueMap`, or DTO | String/list conversion differs from validator assumptions |
| **Service/policy** | Permitted resource, identity, and action | Authz checks `reportId=101` while read uses `202` |
| **Downstream** | Forwarding params to other APIs/DBs | Downstream picks a different occurrence than validated input |

**There is no guarantee that if one layer validates, every downstream layer sees the same value.** HPP testing uncovers inconsistencies rather than merely guessing which parser picks the first element.

### 3.2. Authorization risk example

Suppose an API returns student reports:

```text
GET /api/reports?reportId=101&reportId=202

Gateway policy checks reportId=101, belonging to Student A
Backend service executes query with reportId=202, belonging to Student B
```

This is a **hypothetical defect model** illustrating parser discrepancy impact. It becomes a BOLA/IDOR vulnerability only when the backend actually fetches report 202 **without checking Student A's permission on 202**. If the Service always verifies rights against the **exact ID executed by the Repository**, duplicate handling still needs cleanup yet does not leak data.

### 3.3. Another risk: quantity/bounds checks

```text
GET /api/courses?limit=20&limit=2000
```

If a gateway enforces `limit <= 100` on the first value while the backend uses the last value, query bounds can be bypassed. Conversely, if the backend re-validates the chosen `limit`, caps thresholds, and rejects ambiguous requests, risk drops sharply.

**Principle:** security controls tied to data must run on the **exact value actually consumed**, not merely a version seen by another component.

## 4. Java Servlet: reading one parameter vs. multiple parameters

Common Servlet API methods:

```java
String first = request.getParameter("reportId");
String[] all = request.getParameterValues("reportId");
Map<String, String[]> parameters = request.getParameterMap();
```

| API | Data shape | Risks to check |
| --- | --- | --- |
| `getParameter(name)` | Single `String` or `null` | Hides multiple occurrences; Servlet returns one element per container rules |
| `getParameterValues(name)` | `String[]` array or `null` | Lets you count and inspect every value; must decide when length > 1 |
| `getParameterMap()` | `Map<String, String[]>` | Reveals container-aggregated duplicates; names/sources already parsed |
| `getQueryString()` | Raw undecoded query string per Servlet spec | Useful for investigating normalization differences, yet **never hand-roll parsers for authz** |

Per the Servlet specification, `getParameter(name)` returns one parameter value (typically the first entry in `getParameterValues`), whereas `getParameterValues` retrieves all values. However, **never extrapolate from that to all Spring binding behavior, query–body ordering, or upstream proxy checks**; measure against the exact configured runtime.

### 4.1. Why `getParameter()` alone cannot determine request validity

```java
// Incomplete validation example: looks at only one value.
String reportId = request.getParameter("reportId");
if (reportId != null && reportId.matches("[0-9]{1,12}")) {
    return reportService.getReport(reportId);
}
```

This snippet runs consistently inside a single container, yet **never checks occurrence counts**. If the API contract requires exactly one `reportId`, duplicate requests should be rejected to eliminate ambiguity—especially when gateways, controllers, and Services fetch parameters differently.

This is a **review point**, not automatic proof of exploitation. If the entire stack resolves the same value and checks permissions properly, concrete risk may not materialize; still, rejecting duplicates shrinks error surface on critical scalars.

## 5. Spring MVC: binding can discard occurrence counts

Example controller:

```java
@RestController
class ReportController {
    @GetMapping("/api/reports")
    ResponseEntity<?> show(@RequestParam String reportId) {
        return ResponseEntity.ok(reportService.show(reportId));
    }
}
```

In Spring MVC, binding `@RequestParam String` from multiple values can be influenced by conversion services, data binders, and framework settings. **Never assume `reportId=101&reportId=202` always picks first/last or always errors.** Verify your Spring version, actual execution path, and what the Controller receives via integration tests.

### 5.1. Inspect all values before deciding

Spring MVC supports `@RequestParam MultiValueMap<String, String>` to inspect all bound parameter lists:

```java
@RestController
class ReportController {
    private final ReportService reportService;

    ReportController(ReportService reportService) {
        this.reportService = reportService;
    }

    @GetMapping("/api/reports")
    ResponseEntity<?> show(
            @RequestParam MultiValueMap<String, String> params,
            Authentication authentication) {

        // API contract: strictly one reportId, no extra parameters.
        if (!params.keySet().equals(Set.of("reportId"))) {
            return ResponseEntity.badRequest().build();
        }

        List<String> ids = params.get("reportId");
        if (ids == null || ids.size() != 1) {
            return ResponseEntity.badRequest().build();
        }

        String raw = ids.get(0);
        if (!raw.matches("[0-9]{1,12}")) {
            return ResponseEntity.badRequest().build();
        }

        long reportId = Long.parseLong(raw);
        // Permissions on the exact reportId used must be verified
        // by Service or a trusted policy layer.
        return ResponseEntity.ok(
            reportService.forCurrentUser(
                reportId, authentication.getName()
            )
        );
    }
}
```

This example assumes the route is protected by Spring Security and `Authentication` comes from an authenticated security context. `Set`, `List`, `MultiValueMap`, `Authentication`, and `ResponseEntity` require standard imports. The snippet illustrates three steps:

1. **Validate the allowed parameter names** when the contract strictly allows only `reportId`.
2. **Enforce cardinality of exactly one** for scalars, including when two values are **identical**.
3. **Parse safely and check authorization on the exact `reportId` consumed**.

Never trust `reportId` or usernames from client inputs as authority. Real APIs must return `400`/`403`/`404` and messages leaking no sensitive data per contract.

### 5.2. Do not blindly reject all repeated parameters

A search endpoint may intentionally support:

```http
GET /api/courses?tag=java&tag=security&sort=recent HTTP/1.1
Host: staging.learning.example.test
```

The contract might state:

- `tag`: **multi-valued**, repeatable up to a reasonable cap, validating each element's length and total count.
- `sort`: **single-valued**, must appear at most once; value in allowlist `recent` / `title`.
- `pageSize`: **single-valued**, parsed integer within maximum bound.

For intentionally multi-valued parameters, consume the list **after parser handling** and verify ordering/duplication isn't distorted; avoid calling `getFirst()` and silently discarding subsequent values. Account for URL encoding or Spring comma-splitting rules rather than assuming a comma-separated string always equals two query parameters.

### 5.3. Special caution with mixed form/query inputs

`@RequestParam` in Spring MVC binds **both query parameters and Servlet-parsed form fields**; it does not mean "query string only." If an API requires source separation (e.g., `courseId` strictly from JSON body, never query), enforce it via explicit contract and binding rather than hoping annotations pick one source everywhere.

Using `@RequestBody EnrollmentRequest` with `Content-Type: application/json` sharpens data boundaries, though you must still handle **duplicate JSON keys** per requirements and reject competing query parameters if they affect business logic. Never hand-write URL decoders/parsers to replace tested standard mechanisms.

## 6. When does HPP become a real vulnerability?

### 6.1. Bypassing validation and policy via alternate values

| Hypothetical scenario | Observed control | Executed action | Potential impact |
| --- | --- | --- | --- |
| Query size cap | `limit=20` | Backend uses `limit=2000` | Resource usage exceeds limit |
| Report read check | `reportId=101` | Service returns `reportId=202` | Cross-record access if authz missing on actual ID |
| Redirect target check | `next=/home` | App redirects using other value | Open redirect if final URL unchecked |
| Payment tier check | `plan=basic` | Downstream processes `plan=enterprise` | Broken billing/privileges if server trusts external data |
| Cache key construction | Cache ignores one param | Backend varies response on dropped param | Cache poisoning/mismatch if cache isn't user-scoped |

**These are conditional possibilities, not confirmed findings.** Call it a "bypass" only when evidence proves a control validated value A while the protected action consumed value B, producing security impact.

### 6.2. Record-level authorization remains mandatory

A resource API must verify permissions at object access time:

```text
Identity from trusted Spring Security / session
    + Resource ID after parsing and ambiguity rejection
    → Service authorization policy
    → Repository fetches strictly the authorized object
```

Even when gateway and backend disagree on parameters, **independent authorization on the exact ID consumed** blocks BOLA. Never rely purely on WAFs, gateway regexes, or frontends for authorization.

### 6.3. Consider caching and request signing

HMAC-signed APIs or caching layers require **one canonicalization specification**:

- Which parameters are allowed and repeatable?
- Does parameter order matter?
- When and how many times are names and values percent-decoded?
- How are spaces, plus signs, delimiters, and Unicode normalized?
- Does the signature cover every value the application **executes**, or only a subset?
- Does the cache key isolate users/tenants and include every parameter affecting responses?

If a system signs one representation while executing another, signature checks lose integrity. **Never invent ad-hoc canonicalization**; use standardized specs, vetted libraries, and end-to-end compatibility tests.

## 7. API design rules to prevent ambiguity

### 7.1. Explicit policy per field

| Field type | Examples | Testable starting rule |
| --- | --- | --- |
| **Scalar ID** | `reportId`, `courseId` | Exactly once, non-empty, type-parsed, object authorization checked |
| **Count/bounds** | `pageSize`, `limit` | Exactly once, integer within server-defined range |
| **Navigation target** | `returnTo` | Exactly once, validated against allowlist/safe path post-normalization |
| **Action/state selector** | `action`, `mode` | Exactly once; enum allowlist, server-enforced state policy |
| **Filter list** | `tag`, `category` | Intentionally repeatable, capped element count, each value validated |
| **Out-of-contract fields** | `debug`, `role` | Consistently rejected or ignored per contract, never alters privileges |

**Rejecting duplicates** is the clearest defense for critical scalars. If backward compatibility forces first/last selection, publish the rule, apply it **before validation and authorization**, align proxy/gateway/backend layers, and test on real ingress paths. "Picking whichever works" without a contract invites bugs.

### 7.2. Normalize once and validate in the right place

```mermaid
flowchart TD
    A["Raw HTTP request"] --> B["Approved parser<br/>decoded names/values"]
    B --> C{"Matches schema<br/>& occurrence count?"}
    C -->|"No"| D["400 Bad Request<br/>no business processing"]
    C -->|"Yes"| E["Parse types & value bounds"]
    E --> F["Validation + authorization<br/>on selected value"]
    F --> G["Service / Repository<br/>consumes exact same value"]
    G --> H["Verify postconditions<br/>& redacted logs"]
```

To eliminate discrepancies between outer and inner layers, align a **canonical parameter contract** from API gateway/WAF down to the app. With legacy clients, apply controlled migration strategies instead of changing parser semantics without regression testing.

### 7.3. Resource limits

Even when repeated parameters are legitimate, attackers can send **huge element counts or oversized values**. Cap URL/body size, field counts, repetition counts, per-value lengths, and parse duration. Enforce limits at both gateway and application layers, accounting for parser differences. Resource limits are defense-in-depth; they do not fix broken authorization from ambiguity.

## 8. Building a contract-driven HPP test matrix

Suppose the sample API is:

```text
GET /api/reports?reportId=101
  - reportId: required scalar, positive integer, exactly once
  - all other parameters: out of contract
  - role: student authorized for reportId
  - action: read-only access to permitted record
```

Run these cases **solely against authorized test endpoints/accounts**:

| ID | Illustrative input | Test objective | Expectation per contract |
| --- | --- | --- | --- |
| **HPP-01** | `?reportId=101` | Valid single scalar | Returns record 101 per permissions |
| **HPP-02** | `?reportId=101&reportId=101` | Duplicate **same value** | `400` due to repetition, even when values match |
| **HPP-03** | `?reportId=101&reportId=202` | Duplicate **different values** | `400`; neither 101 nor 202 returned |
| **HPP-04** | `?reportId=202&reportId=101` | Reversed order | `400` like HPP-03, order-independent |
| **HPP-05** | `?reportId=101&reportId=` | One empty value | `400`, no partial processing |
| **HPP-06** | `?reportId=&reportId=101` | Reversed empty position | `400` |
| **HPP-07** | Omit `reportId` | Missing required param | `400` |
| **HPP-08** | `?reportId=abc` | Wrong type | `400`, no server error |
| **HPP-09** | `?reportId=101&debug=true` | Out-of-schema field | `400` per sample contract |
| **HPP-10** | `?reportId=101&report%49d=202` | Encoded parameter name | Must not silently target wrong object; if parser normalizes to same name, reject duplicate |
| **HPP-11** | `?reportId=101&ReportId=202` | Case difference | Apply defined key case-sensitivity/allowlist policy |
| **HPP-12** | `?reportId=101&reportId=999999999999999999999` | Numeric overflow | `400`; never skip validation because first element is valid |
| **HPP-13** | `?reportId=101&reportId=202&reportId=303` | Three occurrences | `400` |
| **HPP-14** | `?reportId[]=101&reportId[]=202` | Out-of-contract array syntax | `400`; never treat as `reportId` when unsupported |

`HPP-10` illustrates percent-encoding the **name**: verify whether the app's parser canonicalizes `report%49d` into `reportId`. Semicolon delimiters, double decoding, or Unicode normalization mismatches belong in **targeted tests** once you know the real parser—never assume all backends behave alike.

### 8.1. Multi-valued fields: test both valid cases and bounds

For `GET /api/courses?tag=java&tag=security`:

| Case | Scenario | Expectation |
| --- | --- | --- |
| **TAG-01** | Single valid `tag` | Processed |
| **TAG-02** | Two valid `tag`s | Both interpreted per contract (clear AND/OR/sort) |
| **TAG-03** | One empty `tag` | Rejected or handled per explicit contract |
| **TAG-04** | Exceeding max `tag` count | Controlled rejection without errors/overload |
| **TAG-05** | `tag` with valid special chars | Not corrupted by string joining/encoding |
| **TAG-06** | `sort=title&sort=recent` | Rejected because `sort` is scalar |

**Do not flag all duplicates as bugs**: `tag` may allow repetition while `sort` does not. Accurate triage depends on contract and postconditions.

## 9. Testing mixed query and form parameters with the same name

For `form-urlencoded` endpoints, build these minimum cases:

| Case | Query | Form body | What to verify |
| --- | --- | --- | --- |
| **MIX-01** | No `courseId` | `courseId=101` | Does contract accept ID from body? |
| **MIX-02** | `courseId=101` | No `courseId` | Does API accept ID from query? |
| **MIX-03** | `courseId=101` | `courseId=101` | Are cross-source duplicates detected? |
| **MIX-04** | `courseId=101` | `courseId=202` | Are conflicting values rejected before creating enrollment? |
| **MIX-05** | `courseId=202` | `courseId=101` | Does ordering/source alter outcome? |
| **MIX-06** | `courseId=101` | `courseId=` | Does not silently pick one while dropping the empty value |

If the contract specifies `courseId` strictly in a JSON body, reject malformed form/query variants per policy. If an API intentionally supports both query and form, enforce **explicit tested precedence rules** or reject simultaneous scalar sources.

To test **the real transport stack** across gateway–proxy–Servlet–Spring, prefer integration tests over an HTTP stack matching staging. MockMvc excels at Controller/binding tests yet does not reproduce all URL normalization, reverse-proxy, or WAF behaviors.

## 10. Hands-on with Spring MockMvc

### 10.1. Verifying scalar duplicates are rejected

After integrating the `MultiValueMap` validation from Section 5 and test fixtures/auth:

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void rejectDifferentDuplicateReportIds() throws Exception {
    mockMvc.perform(get("/api/reports")
            .param("reportId", "101", "202"))
        .andExpect(status().isBadRequest());
}

@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void rejectEvenIdenticalDuplicateReportIds() throws Exception {
    mockMvc.perform(get("/api/reports")
            .param("reportId", "101", "101"))
        .andExpect(status().isBadRequest());
}
```

MockMvc's `param(name, values...)` populates multiple values into the **Mock Servlet request parameter map**, ideal for Controller/validation tests. It **does not prove** real URL encoding or proxy forwarding behavior. If testing parser discrepancies between gateway and backend, run end-to-end HTTP tests on authorized staging.

### 10.2. Ensuring no business logic executes on ambiguous input

Returning `400` is insufficient if the Controller already triggered side effects before validating. For reads, verify the Service was **never called**; for writes, verify data state remained unchanged afterward.

Illustrative Spring test idea:

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void duplicateMustNotReachBusinessService() throws Exception {
    mockMvc.perform(get("/api/reports")
            .param("reportId", "101", "202"))
        .andExpect(status().isBadRequest());

    verifyNoInteractions(reportService);
}
```

This assumes `reportService` is mocked in the test context and untouched by setup/filters; adapt fixtures/imports to your project layout. With real repositories, assert zero unexpected queries via hooks/test DBs or controlled observation.

### 10.3. Verifying valid single value and authorization

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void singleReportIdMustStillCheckOwnership() throws Exception {
    // Fixture: report 202 belongs to student B, not A.
    mockMvc.perform(get("/api/reports")
            .param("reportId", "202"))
        .andExpect(status().isForbidden());
}
```

This test assumes the API returns `403` when unauthorized. Some systems use `404` to avoid object enumeration; match your actual contract. **HPP protection never replaces authorization** on valid single parameters.

## 11. DAST testing with OWASP ZAP

### 11.1. Preparing scope and data

Before sending HPP variations:

1. Confirm staging hostname, endpoint/method list, and test authorization **are approved**.
2. Seed A/B accounts and synthetic records—never real student data.
3. Document each field's contract: scalar/list, query/body source, type, cardinality, max length, and postconditions.
4. Verify ZAP Context/Authentication/Users reach **real APIs**, not `302` redirects to login.
5. Start probing with **side-effect-free** endpoints; write endpoints need isolated fixtures and reset capability.
6. Cap rate and request count, redact cookies/tokens in reports, and never scan out-of-scope hosts.

### 11.2. Passive scan, active scan, and manual requests

| ZAP feature | Suitability for HPP | Limitations |
| --- | --- | --- |
| **Passive scanning** | Inspects observed requests/responses/headers | Cannot generate duplicate cases to expose parser discrepancies |
| **Spider/AJAX spider** | Discovers routes, collects UI query samples | Won't synthesize `param=a&param=b` or reach all roles/states |
| **OpenAPI import** | Identifies operations, params, expected types | Specs typically declare each param once; won't check cross-layer mismatches |
| **Request Editor/Manual Request** | Deliberately sends repeated params with sample data | Must verify postconditions and scope; HTTP status alone is insufficient |
| **Configured fuzzer/workflow** | Executes planned variation sets within request caps | Requires explicit expected outcomes; avoid unbounded request volume |
| **General active scan** | Can catch certain unsafe input-handling patterns | Never assume rules auto-detect HPP; may trigger side effects |

**Never claim "DAST tested HPP" simply because ZAP active scan finished.** Require proof that duplicate-parameter requests traversed the real ingress path and were checked against policy.

### 11.3. Illustrative request sent in staging

```http
GET /api/reports?reportId=101&reportId=202 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <student-A-test-token>
Accept: application/json
```

**Expected outcome** for the sample scalar contract is HTTP `400 Bad Request` with zero private data from report 101 or 202. Inspect redacted request/log records and, for writes, post-request state. Never paste real bearer tokens or cookies into tickets.

### 11.4. Proving parser discrepancy with evidence rather than guesswork

If the gateway logs validating `reportId=101` while the backend logs `202`, that signals a **parser discrepancy** needing investigation. To verify accurately, use **staging-only** logs/traces with masked values or fixture IDs and correlate:

```text
Test Request ID: HPP-03
Raw query (redacted): reportId=101&reportId=202
Gateway-parsed values: [101, 202]
Gateway-selected value: 101    (if gateway picks one)
Spring-parsed values: [101, 202]
Service-selected value: 202    (if present, investigate)
Authorization checked for: 101
Repository executed for: 202
Outcome: unauthorized data access?  [must be proven independently]
```

This is a **hypothetical log record** showing what evidence to gather. Avoid verbose full-request logging in production; protect sensitive fields, session IDs, and PII. If the app rejects duplicates upfront, `Service-selected value` is N/A.

## 12. How far can SAST detect HPP?

### 12.1. Source-code indicators worth reviewing

| Indicator | Code-review question | Why inconclusive alone |
| --- | --- | --- |
| `request.getParameter("id")` | Does contract permit repeated params? | No proof of parser discrepancy or security impact |
| `params.getFirst("reportId")` | Intentional first-wins? Rejected duplicates earlier? | May follow a uniform documented contract |
| `@RequestParam String role` | Trusting client-claimed role? | Must inspect actual Service/SecurityContext checks |
| `@RequestParam List<String> tags` | Legitimate multi-valued field? | Repetition may be intended functionality |
| `getQueryString()` then manual split/decode | Normalization/encoding bugs or proxy mismatch? | Must inspect implementation and tests |
| Gateway checks `limit`, backend re-parses `limit` | Validating and consuming same value? | Must trace real flow and gateway config |
| Downstream signs/canonicalizes query | Does HMAC/cache cover all meaningful values and order? | Depends on signing spec and backend verification |

### 12.2. Semgrep: rule locating APIs to review

A **narrow illustrative** rule finding Servlet single-value parameter reads:

```yaml
rules:
  - id: java.servlet-single-parameter-review
    languages: [java]
    severity: INFO
    message: >-
      Review whether this scalar parameter can occur more than once
      and whether duplicate values are rejected consistently.
    metadata:
      category: security
      technology: [java, servlet]
    pattern: $REQ.getParameter($NAME)
```

This rule **does not detect full HPP vulnerabilities**. It finds `getParameter` calls, flagging plenty of safe code while **missing** `@RequestParam`, `getFirst`, custom parsers, and gateway bindings. Use it for inventory/triage—never assign high severity or fail CI on match alone.

Illustrative discovery command once Semgrep is installed:

```bash
semgrep scan --config rules/java-servlet-review.yml \
  --json --output semgrep-hpp-review.json .
```

`rules/java-servlet-review.yml` is a hypothetical path if placed there. Build positive/negative tests and verify matching against real Java APIs in your repo. Production rules should constrain `HttpServletRequest` types and framework idioms to cut noise.

### 12.3. CodeQL: tracing selected values and consumption points

CodeQL can trace **parsed parameter values** from Controllers/Servlets through Services to Repositories or sinks when supported by queries/models. Yet ordinary dataflow alerts do not know whether **the API contract requires single occurrence** or how a gateway picks first/last.

Practical HPP verification combines:

- Code review/CodeQL to locate inputs, parsing methods, and consumption points;
- Inspecting gateway/WAF/cache configs and normalization behavior;
- Live HTTP tests across the staging network path;
- Business security tests on the exact executed ID/value.

Never say "CodeQL found nothing so there is no HPP," and never treat every `getParameter` call as an unproven vulnerability.

## 13. Classifying false positives, false negatives, and coverage gaps

| Situation | Initial classification | Evidence to collect |
| --- | --- | --- |
| SAST flags `getParameter` on scalar endpoint that already rejects duplicates upfront | **False positive** candidate for a vulnerability-labeled rule | Occurrence-check path and HTTP tests |
| ZAP sees HTTP `400` when duplicate sent per contract | **Expected defensive behavior** | Response, zero side effects or data leaks |
| ZAP sends duplicate yet every request redirects to login | **Coverage blocked** | Auth/session config and whether endpoint actually ran |
| Parser/WAF reads first, Service consumes last and reads unauthorized record | **True positive if verified** | Layered trace, A/B permissions, returned data |
| Zero findings yet zero duplicate cases ran | **Not-tested**, not TN | Test matrix and execution logs |
| HPP rule intended for form duplicates only checked query params | **Potential FN of that rule** | Rule scope, test cases, form inputs, actual outcome |
| Repeated `tag` values supported and handled safely | **Valid behavior**, not automatically a flaw | Contract, multi-value tests, count caps |

**Note:** if a tool never claims to test HPP, staying silent is not automatically a false negative. It is a **coverage gap** requiring API tests or purpose-built rules.

### 13.1. Triage workflow

1. Correlate run/commit, host, request, role, and actual scope.
2. Check field contract: scalar vs. multi-valued, permitted data sources.
3. Determine parameter sequence **before and after** each major layer.
4. Check **which value Controller/Service actually uses** and whether validation runs on that value.
5. For permission-related findings, check role/owner/tenant on the **exact accessed resource**.
6. Verify postconditions: response body, altered records, or cache entries where allowed.
7. Conclude `confirmed`, `false_positive`, `needs_investigation`, `coverage_gap`, or `fixed_and_retested` with redacted evidence.

A `200` on duplicate parameters **is not automatically a flaw** if the API intentionally accepts lists. A `400` **does not prove all parser layers agree** if side effects could occur before rejection. Base conclusions on context and postconditions.

## 14. Case study: course enrollment API behind a gateway

### 14.1. Hypothetical context

A learning platform has:

- `POST /api/enrollments` accepting `courseId` in the form body.
- A gateway checking which courses user A is allowed to enroll in.
- A Spring Controller receiving request data and calling `EnrollmentService`.
- Service writing a new enrollment record via Repository.

A client sends `courseId=101` in the query string and `courseId=202` in the form body. If the gateway checks `101` while the Service uses `202` **without rechecking permissions/eligibility on `202`**, a business-logic flaw exists. Conversely, if the server rejects ambiguous requests or the Service always checks authorization on `202`, the risk may be mitigated.

### 14.2. Dataflow map to draw

```mermaid
flowchart TD
    A["POST /api/enrollments<br/>query courseId=101<br/>form courseId=202"] --> B["Gateway / WAF<br/>parse + validate"]
    B --> C["Servlet / Spring<br/>parameter binding"]
    C --> D{"Scalar contract<br/>enforced consistently?"}
    D -->|"No"| E["Service may receive<br/>unexpected value"]
    D -->|"Yes: reject conflict"| F["400 before business logic"]
    E --> G["Authorization on exact courseId"]
    G --> H["Repository writes enrollment<br/>if authorized"]
```

### 14.3. Questions to resolve

| Question | Evidence to verify |
| --- | --- |
| Where does the contract place `courseId`? | Query, form, or JSON; single or multiple |
| Which value does the gateway actually check? | Redacted logs/configs and test checks |
| How does the Servlet container aggregate values? | `getParameterValues`, parser/encoding in real tests |
| What does the Spring Controller receive? | Does `@RequestParam` or DTO binding drop duplicate info? |
| What does the Service check? | Rights and eligibility on the **persisted ID** |
| Are there side effects? | Enrollment records before/after in test DB |
| What is the fix? | Reject ambiguity, lock data source, enforce Service authz, regression tests |

### 14.4. Priority remediation plan

1. Tighten the API contract—for example, accept one `courseId` solely in a JSON body and forbid competing query/form parameters.
2. Validate **schema, occurrence count, and type** prior to write logic.
3. Align gateway and backend normalization; never let gateway validation replace Service checks.
4. Ensure the Service checks user A **is eligible for the exact `courseId` executed**, even if outer parsers misbehave.
5. Add tests for query/form collisions, reversed orders, identical/different values, and valid baseline cases.
6. Confirm zero stray records are created on rejected requests; retest on staging with the real proxy.

Never "fix" by arbitrarily picking first/last just to keep malformed requests working. Eliminate ambiguity or enforce an explicit contract and check authorization on the final value.

## 15. Integrating HPP testing into CI/CD

### 15.1. Stages and tools

| Stage | Suitable checks | Objective |
| --- | --- | --- |
| **Pull request** | Unit/MockMvc tests rejecting duplicate scalars, valid list tests, Semgrep/CodeQL on changed code | Catch contract drift or unguarded parsing helpers |
| **Integration/build** | HTTP tests through Spring + Servlet container, query/form mixes, proxy tests if available | Verify real parser behavior and zero side effects |
| **Post-deploy staging** | ZAP manual/API workflows on approved hosts, authenticated A/B tests | Verify gateway–WAF–backend consistency and live authorization |
| **Periodic review** | Compare behavior when upgrading Spring, containers, gateways, WAFs, and API specs | Detect parser/canonicalization regressions |
| **Post-remediation** | Re-run failed cases, negative cases, and side-effect checks | Prove root cause fixed rather than silencing alerts |

### 15.2. Three-axis quality gate

Evaluate independently:

1. **Execution health:** did tests/DAST run against the right build, host, and accounts?
2. **Coverage:** were duplicate scalars, valid multi-values, query/form mixes, and object authz exercised?
3. **Security:** were any verified flaws found causing unauthorized access, limit bypass, or business corruption?

Never turn a pipeline "green" for zero alerts when ZAP failed to log in or tests sent no duplicates. If a test skips due to missing fixtures, record `coverage_incomplete` and an owner rather than defaulting to passed.

### 15.3. Sample test result record

```yaml
assessment_id: "HPP-STAGING-EXAMPLE-001"
service: "learning-api-example"
environment: "staging"
build: "commit-under-test"
case_id: "HPP-03"
request:
  method: "GET"
  route: "/api/reports"
  parameter_names: ["reportId", "reportId"]
  test_values: ["101", "202"]
  role: "student-A-test"
  credential_recorded: false
contract:
  reportId:
    cardinality: 1
    duplicate_policy: "reject"
observed:
  http_status: 400
  business_action_executed: false
  unauthorized_data_returned: false
classification: "verified_expected_behavior"
coverage:
  endpoint_reachable: true
  duplicate_case_exercised: true
  postcondition_checked: true
owner: "backend-security-team"
```

This is an **illustrative report**, not real system output. In practice, attach run IDs, parser/gateway/app versions, timestamps, and redacted evidence. Never store cookies/tokens, PII, or sensitive data in shared artifacts.

### 15.4. Tracking meaningful coverage

- **Scalar-parameter coverage:** sensitive scalar fields tested with identical/different duplicates out of total reviewed fields.
- **Source coverage:** query, form, route, JSON (if applicable), and reverse-proxy paths tested per contract.
- **Role/ownership coverage:** scenarios using own vs. another user's resources verified.
- **Normalization coverage:** percent-encoding, reversed order, and mixed-source cases actually executed.
- **Regression stability:** test outcomes hold across framework/proxy/WAF upgrades.
- **False-positive burden:** alerts firing purely on valid duplicates or API matches lacking security impact.

**Never use URL counts or total findings as a proxy for HPP coverage.** An endpoint can be fully crawled with zero duplicate-parameter cases ever sent.

## 16. Practical exercise with guided answers

**Context:** engineering exposes:

```text
GET /api/courses?tag=java&tag=security&sort=recent&limit=20
```

Contract:

- `tag`: repeatable up to 4 values, each from an approved list;
- `sort`: strictly once, only `recent` or `title`;
- `limit`: strictly once, integer from 1 to 100;
- no other parameters permitted;
- data access authorized by logged-in user.

### Questions

1. Does `?tag=java&tag=security&sort=recent&limit=20` represent an HPP bug?
2. What should `?tag=java&sort=recent&sort=title&limit=20` return?
3. How should `?tag=java&sort=recent&limit=20&limit=2000` be handled?
4. If the WAF selects `limit=20` while the backend uses `2000` and returns records beyond the cap, how should the finding be classified?
5. If ZAP raises no alerts yet never sent duplicate parameters, can you conclude no HPP exists?
6. Does a Semgrep rule finding `getParameter("limit")` prove a vulnerability exists?
7. Why test through the gateway rather than relying solely on MockMvc?

### Guided answers

1. **No.** `tag` is permitted to repeat; this is valid behavior when all values and counts satisfy the contract.
2. **Reject**, e.g., `400`, because `sort` is single-valued and appears twice.
3. **Reject**, rather than picking 20 and ignoring 2000 or vice versa; `limit` is both duplicated and out of bounds.
4. **Parser/validation discrepancy** with limit-bypass impact; verify end-to-end and postconditions, then classify as a confirmed finding.
5. **No.** That is a **coverage gap**, not a true negative.
6. **Not yet.** The rule locates single-value reads; you must check anti-duplication logic, real parsers, and business impact.
7. MockMvc tests Spring binding and Controllers in a mock container; real gateways, WAFs, reverse proxies, and Servlet containers may normalize differently.

## 17. Checklist before confirming HPP is controlled

- [ ] Inventoried routes, HTTP methods, query/form/body sources, and explicit schema contracts.
- [ ] Classified every parameter as **single-valued** or **permitted multi-valued**, never guessed from UI.
- [ ] Critical scalars check occurrence count prior to validation and business actions.
- [ ] Multi-valued fields cap element count/length and validate every element.
- [ ] Tested identical duplicates, differing duplicates, reversed orders, empty values, missing/wrong types.
- [ ] Tested percent-encoded parameter names or normalization variants matching the active parser.
- [ ] Where query and form share names, verified source/precedence rules or ambiguity rejection.
- [ ] Checked Spring/Servlet array-to-scalar coercion rather than assuming behavior from versions.
- [ ] Gateway/WAF/cache/application share consistent canonicalization verified by integration tests.
- [ ] Authorization checks the **exact resource/value actually consumed by the Service**.
- [ ] Invalid requests fail **before side effects**, with DB/cache state verified where needed.
- [ ] Legitimate list-accepting APIs still function without being broken by overly strict rules.
- [ ] Semgrep/CodeQL supplement code review without treating pattern matches as proven HPP.
- [ ] ZAP/API tests run on authorized staging with proper roles/sessions, fixtures, and request caps.
- [ ] Distinguished real findings, false positives, false negatives of targeted rules, and coverage gaps.
- [ ] CI/CD results record run/build IDs, test cases, redacted evidence, and retest actions.

**Takeaway:** HTTP parameter pollution is not simply "two `=` signs in a URL." Risk emerges when **different layers parse and use the same request differently**, especially prior to authorization, bounds checks, or cache keying. Define cardinality explicitly, reject duplicated scalars unless contracted otherwise, align parsing/canonicalization across layers, and enforce authorization on the exact value consumed. ZAP verifies HTTP behavior; Semgrep/CodeQL inspect code paths; integration and CI/CD regression tests ensure every layer keeps agreeing on requests.
