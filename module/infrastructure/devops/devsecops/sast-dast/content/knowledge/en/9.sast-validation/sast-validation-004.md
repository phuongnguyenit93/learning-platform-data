# Evaluating the Effectiveness of Input Validation and Existing Protections

A SAST alert typically describes a data path from an **untrusted source** to a **potentially dangerous sink**. When inspecting the code, the tester sees that the developer added an **if** condition, a **@Valid** annotation, a **sanitize(...)** function, parameterized queries, an authorization layer, or a web application firewall. So is the alert a **false positive**, or can the vulnerability still occur?

The answer does not lie in whether *a check is visible*. You must prove **the check actually runs**, **validates the right data**, **blocks the exact risk type at the sink**, **has no alternate bypass path**, and **remains effective in the deployed environment**. Input validation that is excellent for business logic may be irrelevant to SQL injection; an authorization policy may block user A from viewing user B's invoice without escaping HTML; a WAF may mitigate certain attack cases without making dangerous code correct.

This lesson belongs to the **SAST Validation** chapter of the **DEVSECOPS_SAST_DAST** module. This module helps distinguish SAST from DAST, choose approaches to inspect vulnerabilities in source code and running applications, read and verify results, handle false positives, and integrate **Semgrep**, **CodeQL**, and **OWASP ZAP** into CI/CD. The focus here is **evaluating the actual effectiveness of existing protections**, from code review to testing evidence.

**Learning objectives:**

- Distinguish **syntactic** validation, **business semantic** validation, **normalization**, **encoding**, **sanitization**, **parameterization**, **authorization**, and **deployment controls**.
- Read a source → propagation → sink path and determine whether a guard/sanitizer truly lies on the alerted path.
- Evaluate the effectiveness of **Jakarta Bean Validation**, service-layer checks, parameterized SQL queries, safe HTML rendering, and defensive controls in Java/Spring.
- Verify a finding using positive tests, negative tests, authorization tests, and DAST in authorized staging.
- Accurately classify **true positive**, **false positive**, **not exploitable under current controls**, **needs investigation**, and **coverage gap**.
- Feed test evidence and quality gate criteria into CI/CD, avoiding treating “scanner reported nothing” as an absolute guarantee of safety.

> **Core rule:** a measure may be credited with mitigating or eliminating a finding only when proven that **it applies before the sink, on the exact value and in the right context**, while runtime/configuration assumptions remain true.

## 1. “Has Validation” Does Not Mean “Vulnerability Eliminated”

Consider a simulated endpoint searching users by name:

~~~java
@GetMapping("/users/search")
List<User> search(@RequestParam String name) {
    if (name.length() > 40) {
        throw new IllegalArgumentException("Too long");
    }
    String sql = "SELECT * FROM users WHERE name = '" + name + "'";
    return repository.executeRawSql(sql);
}
~~~

The developer checked **length**: is the data over 40 characters? Yet this check **does not separate data from SQL syntax**. If **executeRawSql** runs the string-concatenated SQL query, the danger remains. Even when **name** is constrained by type, length, or certain characters, string concatenation is still not the preferred safe query design.

Compare with an API using query parameters:

~~~java
String sql = "SELECT id, name FROM users WHERE name = ?";
return jdbcTemplate.query(
    sql,
    (rs, index) -> new User(
        rs.getLong("id"),
        rs.getString("name")
    ),
    name
);
~~~

In the second example, **name** can still be untrusted data, yet it is passed **separately from the SQL structure** via driver/framework binding. This is a direct control suitable for an SQL sink. Length checking remains useful for business logic and resource bounds, not as the primary defense against SQL injection.

### 1.1. Four Questions Before Closing a Finding

1. **Right place?** Is validation executed on every path leading to the sink, including helpers, batch jobs, other APIs, or background flows?
2. **Right value?** Is the checked value the exact value reaching the sink after parsing, decoding, string concatenation, and transformation?
3. **Right purpose?** Does the rule prevent the specific risk (SQL injection, XSS, SSRF, path traversal, BOLA...) or merely confirm valid format?
4. **Right reality?** Do annotations/providers, code paths, client configs, decoders, middleware, reverse proxies, and runtime tests confirm the control truly operates?

If any of the four questions lacks sufficient data, keep the status **needs investigation** rather than marking false positive.

## 2. Classifying Protections to Avoid Confusing Their Roles

| Control | What It Guarantees When Properly Implemented | What It Does Not Automatically Guarantee |
|---|---|---|
| **Syntactic input validation** | Data matches type, length, format, or value set | Does not automatically stop SQLi/XSS at all sinks |
| **Semantic/business validation** | Value fits business logic (start date before end date, valid quantity) | Does not replace permission checks and output encoding |
| **Canonicalization/normalization** | Uniform representation for comparison and policy enforcement | Does not make data “clean” for every purpose |
| **Allowlist** | Accepts only intended values or targets | Does not replace parameterization or authorization if objects remain user-selectable |
| **Parameterized SQL** | SQL structure and data separated via proper driver APIs | Does not automatically check record access permissions; cannot bind every identifier |
| **Context-aware output encoding** | Ensures content is treated as data in the exact HTML/attribute/JS context | Not automatically safe for SQL, shell, or every DOM sink |
| **HTML sanitization** | Strips dangerous HTML elements per library policy | Does not guarantee safety if content is improperly transformed post-sanitization |
| **Authorization** | Decides who can perform what action on which resource | Does not fix code injection within permitted flows |
| **CSRF protection** | Reduces unintended state-changing requests under appropriate auth models | Does not replace authz, validation, or XSS prevention |
| **CSP, WAF, network egress** | Additional browser or infrastructure defenses | Does not by default remove root vulnerabilities in code |
| **Timeout, quota, size limit** | Limits load and resource impact | Does not necessarily prevent unauthorized access or injection |

Distinguishing **input validation** from **sink-specific defense** is a core skill when evaluating a SAST alert. Most business-valid data can still contain characters with special meaning when passed into another interpreter.

### 2.1. Syntax and Semantics Are Two Different Validation Layers

Suppose an API accepts room bookings:

- **Syntax:** is the date properly formatted, is guest count a positive integer, is the room code in the accepted code set?
- **Semantics:** must end date follow start date, does the room exist and remain in service, does guest count stay within capacity?
- **Authorization:** is the current account allowed to modify or view **that specific** booking?
- **Safe usage:** values are bound into SQL, rendered to HTML using appropriate encoding, or used as file paths per the respective policy.

A record with a valid room code does not mean the caller has permission to view someone else's booking history.

### 2.2. Purpose-Built Allowlists, Not Banning Every Unusual Character

For **countryCode** or **role** with only a few values, an exact allowlist works very well:

~~~java
enum ExportFormat { CSV, JSON }
~~~

For personal names or free-form comments, accepting only unaccented Latin letters both breaks valid data and **does not replace** output encoding. Sensible checks are length limits, valid encoding, and field business rules; upon display, context-appropriate handling is still required.

Do not turn security requirements into filters banning single quotes or angle brackets on every field. Legitimate data may contain them, and blacklist-based filtering rarely covers every interpretation variant.

## 3. Method for Evaluating a Guard on a Source → Sink Path

### 3.1. Read the Flow, Not Just the Alerting Line

A SAST finding often shows:

~~~text
HTTP request
  → controller parameter / DTO
  → intermediate variable
  → validate or normalize function
  → service / helper
  → sink SQL / HTML / outbound HTTP / file
~~~

To determine whether validation works, reconstruct the **data path** and **control-flow graph**:

~~~mermaid
flowchart TB
    A["Source: request input"] --> B["Parse + normalize"]
    B --> C{"Does validation run before sink?"}
    C -- "No" --> X["Finding requires investigation"]
    C -- "Yes" --> D{"Fail-closed on bad data?"}
    D -- "No" --> X
    D -- "Yes" --> E{"Matches risk/sink?"}
    E -- "No" --> X
    E -- "Yes" --> F{"All paths/callers enforce policy?"}
    F -- "No/unclear" --> G["Check bypass paths"]
    F -- "Yes" --> H["Verify runtime + regression"]
    G --> X
    H --> I["Evidence-backed conclusion"]
~~~

### 3.2. Guards and Sanitizers Differ in SAST Models

A **guard** is a condition such as:

~~~java
if (!isAllowed(value)) {
    throw new IllegalArgumentException("Rejected");
}
use(value);
~~~

The result of **isAllowed** controls whether the sink executes. If the condition is strong enough for the goal, it can act as a **barrier guard** in data-flow analysis.

A **sanitizer** is usually a transformation returning a processed value:

~~~java
String output = escapeHtmlText(input);
renderHtmlText(output);
~~~

For a tool to recognize a sanitizer/barrier, the rule author must know the **exact** contract of **isAllowed** or **escapeHtmlText**, match the sink context, and ensure it cannot be bypassed.

Intermediate cases exist: a validator function may **throw an exception** on invalid input without returning a value; an escape function may return modified data. Therefore, when writing CodeQL/Semgrep models, never treat all functions named **validate**, **clean**, or **sanitize** as sanitizers.

### 3.3. Guards Must Sit on Every Path to the Sink

~~~java
void handle(String input, boolean preview) {
    if (preview) {
        validateAllowedId(input);
    }
    dangerousSink(input);
}
~~~

If **preview = false**, the sink executes without validation. This is not complete protection even though the code calls **validateAllowedId**.

Version that properly blocks before the sink:

~~~java
void handle(String input, boolean preview) {
    validateAllowedId(input); // Throws exception when invalid
    if (preview) {
        renderPreview(input);
    }
    useAllowedId(input);
}
~~~

You must inspect what **validateAllowedId** actually checks and how **useAllowedId** uses the input. For instance, if **useAllowedId** concatenates the value into SQL, a validator checking only length still does not satisfy the injection goal.

### 3.4. Check the Exact Same Value After Transformation

~~~java
String checked = request.getParameter("target");
validateTarget(checked);

String actual = request.getParameter("otherTarget");
httpClient.get(actual);
~~~

The validator checks **checked** while the sink uses **actual**. This is an obvious data gap. More subtle cases: checking a raw URL while later code **decodes it a second time**, swaps the host via redirect, reads from a different DTO, or mutates an object via an alias before use.

**Trace the origin of the actual value reaching the sink, rather than looking at similar variable names.**

### 3.5. Is Validation Truly Fail-Closed?

Common mishandling patterns:

~~~java
try {
    validateId(input);
} catch (Exception ignored) {
    log.warn("Invalid input; continuing");
}
repository.load(input);  // Still uses rejected data
~~~

Or:

~~~java
if (!isAllowed(input)) {
    log.warn("Not allowed");
}
sendToUpstream(input);   // No return/throw
~~~

A sound check function whose **result is ignored by the caller** or that continues after an exception still fails to protect the sink. During review, verify **return**, **throw**, exception types, catch blocks, and all fallback branches.

## 4. Java/Spring: Evaluating the Real Effectiveness of Bean Validation

### 4.1. Annotations Declare Constraints, Yet Require Execution Flow

Jakarta Bean Validation allows declaring:

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

record SearchRequest(
    @NotBlank @Size(max = 80) String name,
    @NotNull @Min(1) @Max(100) Integer limit
) {}
~~~

Annotations express intent: name is non-blank and bounded in length, limit is between **1–100**. Yet to conclude constraints execute at the endpoint, check:

- Does the controller trigger validation via **@Valid** or **@Validated** in the appropriate cases?
- Does the application have an active and properly configured **Bean Validation provider**?
- Does the DTO have nested fields, Lists, Maps, or validation groups requiring cascading checks?
- When validation fails, does the controller return an appropriate 4xx and **halt business processing**?
- Are there direct service call paths from queues, schedulers, test utilities, or other APIs **bypassing the controller**?
- Do constraints reflect **actual business rules** rather than being purely cosmetic?

### 4.2. Illustrative Endpoint with @Valid

~~~java
import jakarta.validation.Valid;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

record UserDto(long id, String name) {}

@RestController
class UserSearchController {
    private final JdbcTemplate jdbc;

    UserSearchController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @PostMapping("/users/search")
    List<UserDto> search(@Valid @RequestBody SearchRequest input) {
        return jdbc.query(
            "SELECT id, name FROM users WHERE name = ? LIMIT ?",
            (rs, rowNum) -> new UserDto(
                rs.getLong("id"),
                rs.getString("name")
            ),
            input.name(),
            input.limit()
        );
    }
}
~~~

Here there are **two protection layers with different jobs**:

1. **@Valid** with **SearchRequest** constraints checks format and business bounds; verify a provider is present and Spring actually activates it, then test invalid HTTP payloads.
2. **JdbcTemplate.query** takes fixed SQL with **?** and data in separate arguments; that is the key mechanism preventing SQL injection here, not the existence of **@Size**.

**Version note:** the example uses **record** types and **jakarta.validation** imports, suitable for modern Java/Spring stacks. How validation applies to parameters, methods, and nested values depends on the Spring Framework version and annotation placement; verify with tests rather than inferring from snippets. Spring MVC exceptions, such as **MethodArgumentNotValidException** or **HandlerMethodValidationException**, can also vary by case.

### 4.3. Example Without @Valid

~~~java
@PostMapping("/users/search")
List<UserDto> search(@RequestBody SearchRequest input) {
    return service.search(input.name(), input.limit());
}
~~~

Constraints are still declared on the DTO, yet **one cannot conclude from this snippet alone that Spring will enforce them**. Without **@Valid** or another proven validation path, the reviewer must check configuration and tests. Even when a controller has @Valid, the service might be called from other paths with unchecked data.

### 4.4. Is Validation at the Service Layer Effective?

A service annotated with **@Validated** and method parameter constraints may use **method validation**, yet enforcement depends on the configured Spring/Bean Validation mechanism. With proxy-based validation, calls not passing through the proxy (e.g., self-invocation in certain AOP setups) can bypass the interceptor. Spring MVC also has its own method validation capabilities in corresponding versions.

**Verify with tests:** invoke via the exact bean/controller like the real application, send invalid data, and verify the service/sink **is never called**. Do not conclude from annotations alone or from a unit test calling an object directly without the runtime container.

### 4.5. Verification Using MockMvc

Example test snippet for an endpoint with **@Valid**, a Bean Validation provider, and full Spring MVC configuration loaded:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class SearchValidationTest {
    @Autowired MockMvc mvc;

    @Test
    void rejectsBlankName() throws Exception {
        mvc.perform(post("/users/search")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"name\":\"\",\"limit\":10}"))
           .andExpect(status().isBadRequest());
    }

    @Test
    void rejectsOutOfRangeLimit() throws Exception {
        mvc.perform(post("/users/search")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"name\":\"Lan\",\"limit\":101}"))
           .andExpect(status().isBadRequest());
    }
}
~~~

The example primarily confirms status **400**. To verify deeper, spy/mock the repository or inspect query logs to prove **the request was rejected before the sink ran**. Do not assume every 400 response proves validation: a 400 can also come from JSON parse failures or other exceptions.

When using **@WebMvcTest**, ensure beans needed for the controller, validator, and security filters are validly supplied/mocked; the test objective is verifying the **same runtime mechanism** as the release deployment.

## 5. SQL Injection: Validation Assists, Parameterization Directly Protects the SQL Statement

### 5.1. A Strict Allowlist Can Reduce Risk, Yet Do Not Over-Rely on It

For example, an endpoint requires product codes matching **[A-Z]{2}[0-9]{4}**. Checking the entire string against that rule heavily restricts input, which can block many ways of injecting SQL syntax into data. This is **valuable evidence** when evaluating a finding's conditions.

However:

- Risk may reappear if the code format changes or the code is reused in another SQL context.
- Another endpoint or background path might not apply the allowlist.
- Format checking does not replace record access permissions and does not make concatenated SQL a good long-term practice.
- A validator might fail to match the full input if the regex or API is misused.

Therefore, for **data values**, use **PreparedStatement/JdbcTemplate/JPA parameter binding** even when input is validated.

### 5.2. For Table Names, Column Names, and Sort Directions

SQL placeholders usually bind **data values**, not table/column names or keywords like **ASC/DESC**. For these structural parts, map user choices to a server-side set of constants:

~~~java
enum SortKey {
    NAME, CREATED_AT
}

String sqlColumn(SortKey key) {
    return switch (key) {
        case NAME -> "name";
        case CREATED_AT -> "created_at";
    };
}
~~~

Then use the selected constant column and continue binding the remaining **values**. Here, the enum allowlist limits **which SQL syntax users can select**; inspect all default/fallback branches.

### 5.3. SQL Finding Evaluation Matrix

| Actual Code | Preliminary Conclusion | Verification Step |
|---|---|---|
| Request data concatenated into SQL | Substantiated SQLi suspicion | Verify executing sink and call conditions |
| **length <= 80** check, then SQL concatenation | Check unsuitable to eliminate SQLi | Fix to bind parameters |
| Very narrow mandatory **@Pattern**, still concatenating SQL | May reduce risk in a specific case | Check coverage, full-match, bypass paths; binding still recommended |
| Literal SQL with **?**, input in tuple/bind parameter | Strong anti-SQLi evidence at sink | Check whether driver and ORM perform binding properly |
| Column name from enum mapped to constant | Suitable for identifier portion | Check map strictness and all branches |
| Stored procedure uses parameters yet internally concatenates SQL | Injection can still exist | Review implementation inside the procedure |

The final conclusion does not rely solely on seeing **prepareStatement(...)**: if code **concatenated input prior to preparing**, calling the prepare API **does not remove the risk**.

## 6. XSS: Input Checks Do Not Replace Context-Aware Output Encoding

A business-valid string, such as a display name or comment, can still contain characters that browsers interpret as HTML when inserted directly into a template or DOM sink.

~~~javascript
const name = new URLSearchParams(location.search).get("name") || "";
if (name.length <= 80) {
  document.querySelector("#welcome").innerHTML = name; // Sink
}
~~~

Length checking bounds input size, **not HTML safety**. To display plain text, use a text-accepting API:

~~~javascript
const name = new URLSearchParams(location.search).get("name") || "";
if (name.length <= 80) {
  document.querySelector("#welcome").textContent = name;
}
~~~

The same value placed inside **HTML text**, **HTML attribute**, **URL**, **JavaScript string**, or **CSS** can require different rules. There is no universal escape function protecting every context automatically. When rendering user-authored HTML is required, use a **maintained HTML sanitizer** library with an explicit policy, and avoid transforming sanitized content afterward in ways that reintroduce risk.

### 6.1. Distinguishing Easily Misreported Situations

| Usage | What to Check |
|---|---|
| Server template auto-escapes text data | Does the engine/version truly escape at that exact spot? |
| Frontend framework renders via text expression | Is there default escaping? Is any escape-bypassing API used? |
| **innerHTML** or dynamic HTML APIs | Did input pass a properly configured sanitizer or switch to a text API? |
| **textContent** | Appropriate text sink, generally avoids HTML parsing for that value |
| HTML sanitizer followed by unchecked HTML concatenation | Does sanitization remain valid after the transformation step? |
| CSP or WAF enabled | Additional defense; does not replace context-appropriate output handling |

When a SAST rule reports XSS, trace **source**, **actual render point**, **framework encoding**, and **intermediate operations**. Seeing **escapeHtmlText** elsewhere in the file does not prove the alerted sink is protected.

### 6.2. Behavioral Testing Without Using Exploit Payloads

You can use test strings containing ordinary markup characters, such as **<sample>&"**, in synthetic data to determine whether the browser renders it as **text** or turns it into DOM elements. Also inspect HTML source/response encoding and context. There is no need to run out-of-scope impactful scenarios to check whether output is encoded properly.

A response properly encoded in HTML text **does not** prove the same string is safe if JavaScript subsequently reads it and assigns it to **innerHTML**.

## 7. Authorization, Mass Assignment, and CSRF: Checking the Right Type of Control

### 7.1. BOLA/IDOR: Valid Input Yet Unauthorized User

Consider the API:

~~~java
@GetMapping("/invoices/{id}")
Invoice invoice(@PathVariable @Positive Long id) {
    return invoiceRepository.findById(id).orElseThrow();
}
~~~

**@Positive** only checks **id > 0**. It does not answer whether that invoice belongs to the logged-in user. If the repository returns someone else's invoice, the system can still suffer from **Broken Object Level Authorization (BOLA/IDOR)**.

Query by owner/permissions or enforce server-side authorization:

~~~java
@GetMapping("/invoices/{id}")
Invoice invoice(
        @PathVariable @Positive Long id,
        Authentication authentication) {
    String userId = authentication.getName();
    return invoiceRepository
            .findByIdAndOwnerId(id, userId)
            .orElseThrow(() -> new ResponseStatusException(
                    HttpStatus.NOT_FOUND));
}
~~~

The snippet illustrates binding an object to an authenticated identity, **not yet** a complete model for systems with shared access, tenants, proxy identity, or administrators. Ensure **authentication.getName()** is genuinely the proper user/owner key in the system. Repository method names do not replace tests proving real ownership filtering.

### 7.2. Mass Assignment / Overposting

A JSON request may include **role**, **ownerId**, or **isAdmin** even if the UI does not show those fields. If the controller binds the DTO straight into an entity and saves it, an attacker can alter disallowed fields.

**@Valid** on a DTO can reject malformed values without proving the user **is allowed to modify that field**. Use input DTOs exposing only editable properties, and have the service derive owner/role from the authenticated identity and server-side policy.

### 7.3. CSRF and Cookie Mechanisms

For state-changing endpoints using automatically sent session cookies, CSRF protection may be required depending on the browser model and system policy. Blocking input with unusual characters or using **@Valid** does not prevent a valid request not intentionally authorized by the user.

When assessing existing defenses, inspect **CSRF tokens, Origin/SameSite, Spring Security configuration, protected request types**, and non-UI flows. Do not conclude every Bearer-token API is equivalent to cookies, nor assume SPAs are inherently immune to CSRF.

## 8. Path Traversal, SSRF, and Canonicalization: “Check One Thing, Use Another” Risks

### 8.1. Filename Format Validation Is Insufficient If Arbitrary Paths Are Built

For filename inputs, one way to reduce attack surface is letting the server map **documentId → stored file path**, rather than accepting full paths from users.

If paths genuinely must be processed, inspect:

- Whether the value is decoded/normalized **before** checking.
- Whether the path is absolute or relative, or contains **..** components.
- Whether **canonical path** or symlinks can point the file outside the allowed directory.
- Whether TOCTOU exists between check and file open; what safe open primitives the OS/runtime supports.
- Whether underlying mounts, filesystems, or execution environments differ from expectations.

Code like **path.normalize().startsWith(root)** can be an important check layer, yet with **symlinks or filesystem changes between check and open**, it cannot be assumed complete. For strict sandboxing needs, prefer server-side file IDs and appropriate open primitives like **SecureDirectoryStream** when supported.

### 8.2. SSRF: Host Regex Is Insufficient If Redirect/DNS Changes Target

Suppose code allows only URLs with **host = images.partner.test**, yet the HTTP client automatically follows **Location** to another host or re-resolves DNS right before connecting. Conditions verified against the initial **URI** may no longer hold for the **actual destination**.

Assessing SSRF defense effectiveness should ask:

1. Is the URL parsed, matching exact scheme/host/port/path?
2. Is policy re-applied on **every redirect hop**, or is following disabled?
3. Does the resolved destination IP fall within allowed network ranges?
4. Does the client connect using the **exact checked address**, avoiding checking DNS once and re-resolving (**TOCTOU/DNS rebinding**)?
5. Do proxies, cloud metadata blocking, and outbound egress have enforced barriers?

**A function named isValidUrl() may be syntactically valid yet not an SSRF sanitizer.** Read fully how the client connects in staging and check egress logs.

### 8.3. Parse Then Validate, Never Re-Decode Inconsistently

Common pitfalls:

- Checking raw requests while a downstream library **URL-decodes a second time**.
- Checking a normalized path while using the **unnormalized path** at the sink.
- Checking a hostname by substring while the HTTP client parses a different host.
- Checking a filename while an upload parser or storage layer renames/re-paths it.
- Checking outer JSON schema without bounding nested objects/arrays.

Good rule: define clear steps for **decode/parse**, business-needed **normalization**, **validation** on the representation actually used, and **no uncontrolled transformation** afterward. In some systems, Unicode normalization must be consistent during comparisons, yet **normalization is not itself sanitization**.

## 9. Method to Verify a Finding with Existing Protections

Maintain a verification record containing **code evidence**, **runtime evidence**, and **evidence of gaps**.

### 9.1. Step 1 — Understand the Alert and Threat Model

Record:

- Rule/query ID, tool, version, commit, file, and line.
- Risk class (SQLi, XSS, SSRF, path traversal, authorization...).
- Source: who controls the data and when?
- Sink: which API consumes the data, in what context?
- Verification goal: what consequence must be prevented, and what conditions suffice for it to occur?

Do not lower severity solely because an endpoint requires login if low-privileged accounts can still reach the sink. Conversely, if an endpoint is undeployed or a feature flag is permanently off in a specified environment, record the **assumption** and check the likelihood of re-enabling in other releases.

### 9.2. Step 2 — Map the Flow and Locate Protection Layers

~~~mermaid
flowchart LR
    S["Source"] --> P["Parse/normalize"]
    P --> V["Syntactic/business validation"]
    V --> A["Authorization"]
    A --> C["Pass through service/helper"]
    C --> D["Sink-specific defense"]
    D --> K["Sensitive sink"]
    M["CSP/WAF/egress/rate limit"] -. "Defense in depth" .-> K
~~~

**Questions to ask for each layer:**

- Does it run **before the sink** or only on a different path?
- Is the control in the **right runtime version/profile**?
- When it fails, does it **fail closed** or continue anyway?
- Is the control sufficient for the **sink type under review**?
- Are there **bypass paths** via other endpoints, queues, batches, direct service calls, or cross-role interactions?

### 9.3. Step 3 — Verify Protection Independently of SAST

SAST inspects code and may read validator logic without knowing for sure whether annotations/providers/configs actually work at runtime. Therefore test:

- **Validator unit tests:** data is accepted/rejected accurately per rules.
- **Controller/service integration tests:** when invalid, no operation reaches repository, file, or outbound client.
- **Two-account A/B authorization tests:** B cannot access or modify A's resources without permission.
- **Output encoding tests:** browser/response treats input as text in the right context.
- **Configuration tests:** security filter chain, Bean Validation provider, proxy, redirects, egress, cache.
- **DAST on staging:** observe requests/responses, error conditions, and actual scanner coverage.

A unit test directly calling **validate(...)** and passing does not prove the controller **uses** that validator on every request.

### 9.4. Step 4 — Repeat with Negative Variants

If data is properly rejected for one bad input, test additional categories:

| Category | Examples to Test | Purpose |
|---|---|---|
| Missing/null | Omitted field, null, empty string | Check required/nullable, defaults |
| Boundary | Below min, at min, at max, above max | Check off-by-one |
| Structure | Unexpected nested object, extra field, oversized array | Check schema, overposting, resources |
| Encoding | Unicode, delimiters, normalized representations | Check consistency between parse and use |
| Alternate path | Other endpoints, batch jobs, async workers | Find guard bypass paths |
| Identity | Unauthenticated, user A, user B, test admin | Verify authorization differs from validation |
| Sink variant | Other SQL queries, HTML contexts, redirect hops | Determine whether defense holds at every site |
| Runtime | Staging/prod config, library version, feature flag | Check finding assumptions |

Not every test requires attack payloads. For validation logic, malformed inputs and controlled test data usually suffice to prove a blocking decision. For injection, prioritize checking query/DOM/URL structures, safe APIs, and actual effect without impacting out-of-scope systems.

### 9.5. Step 5 — Draw a Conclusion with Explicit Conditions

No single label explains every case:

| Conclusion | Required Evidence | Action |
|---|---|---|
| **True positive / confirmed** | Flow can execute, protection insufficient, risk confirmed | Fix root cause, add regression test |
| **False positive** | Code/guard/sink misunderstood, no risk flow under true assumptions | Document evidence, optionally tune rule |
| **Mitigated by verified control** | Suspicious code path exists yet a specific verified defense layer prevents impact | Document dependent layer, owner, and change conditions |
| **Needs investigation** | Unknown provider/config, path, library, or test data | Keep finding open, gather further verification |
| **Coverage gap** | A specific source, sink, role, or environment was not tested | Report missing coverage separately, add tests |
| **Accepted risk** | Real risk persists with documented approval from an authorized owner | Record approver, scope, expiration date |

Depending on organization workflow, **mitigated** may be recorded as risk reduction, accepted risk, or another state; **do not disguise it as false positive** when the root risk remains yet is blocked by changeable external config.

## 10. Semgrep and CodeQL: How to Model Validators Properly?

### 10.1. Taint Rules Can Misreport When Failing to Understand a Sanitizer

A Semgrep rule typically declares **pattern-sources**, **pattern-sinks**, and optionally **pattern-sanitizers** or propagators. Illustrative example finding request data passed to a raw SQL API argument:

~~~yaml
rules:
  - id: java-untrusted-to-raw-sql
    languages: [java]
    severity: WARNING
    message: "Review SQL built from request-controlled values."
    mode: taint
    pattern-sources:
      - pattern: $REQ.getParameter(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: $STMT.executeQuery($SQL)
          - focus-metavariable: $SQL
      - patterns:
          - pattern: $CONN.prepareStatement($SQL)
          - focus-metavariable: $SQL
~~~

This is a **narrowly scoped pedagogical rule**, not covering all sources/sinks or engines. It tracks servlet **getParameter(...)** sources into SQL expressions. If SQL is a fixed literal and input is bound to PreparedStatement via **setString(...)**, the rule should not treat that input itself as the SQL string. If the SQL string is concatenated with input **before** calling **prepareStatement**, risk remains.

### 10.2. Why You Should Not Declare Sanitizers Arbitrarily

An illustrative rule snippet for a **single specific sink type** might use:

~~~yaml
pattern-sanitizers:
  - pattern: escapeHtmlText(...)
    exact: true
~~~

Yet **only** add this to an XSS rule for **HTML text** after inspecting its implementation and proving the escaping is suitable. Never add an HTML sanitizer to an SQL rule. Never declare every function named **validateInput(...)** as a sanitizer.

Example helper:

~~~java
String sanitizeInput(String value) {
    return value.trim();
}
~~~

**trim** does not make a string safe for SQL injection or HTML output. If a rule treats the helper's return value as clean, the scanner can produce **false negatives**.

A helper checking **isAllowed(value)** and **returning false** can act as a branch-based **barrier guard**, distinct from a sanitizer returning transformed strings. When modeling, express the exact check type and sink execution condition.

### 10.3. CodeQL: Flow Checking via Models and Barrier Limits

In CodeQL, data-flow/taint queries can define **sources**, **sinks**, **barriers**, and additional flow steps. **Path queries** help inspect the steps inferred by analysis between source and sink.

A source→sink path **does not automatically prove** all branch conditions are feasible. Conversely, an overly broad modeled barrier can make real findings disappear. For complex requirements, CodeQL **flow state** can track multiple data properties—for instance, whether a path might still be absolute or still contain traversal components. That is useful when **a single check is insufficient**, and two coordinated checks protect the sink.

**Do not assume the engine has modeled every project validator.** Library versions, invocation styles, proxies, and custom helpers affect analysis paths. If a rule misses a valid validator, update the model or tune the rule alongside regression tests; if reducing false positives drops real bug cases, that is not an improvement.

### 10.4. Regression Test Suite for Rules

| Test Fixture | What Should SAST Do? |
|---|---|
| Request → SQL concatenation → executeQuery | Alert |
| Request → concatenated SQL → prepareStatement | Alert |
| Request → PreparedStatement **setString** parameter; literal SQL | Do not alert SQL injection via bound data |
| Request → trim → SQL concatenation | Still alert |
| Request → an HTML escape function → SQL concatenation | Still alert SQL injection |
| Request → validator proven to block branch before sink | Depends on validation type and sink; compare behavior |
| Source cannot actually reach sink due to mutually exclusive branches | Avoid false positive if engine has sufficient path sensitivity |
| Source flows through cross-file helper to sink | Test inter-procedural/cross-file capability, record limits |

When writing Semgrep rule tests, you can use **ruleid: <id>** comments above expected alert lines and **ok: <id>** above lines that should not alert; run **semgrep --test** on matching rules and fixtures. This lesson focuses on **evaluating protection controls**, not treating illustrative rules as production-verified detection suites.

## 11. End-to-End Practice Scenario: User Profile Update API

Suppose a profile management app has an endpoint **PATCH /api/profiles/{id}**. Account A is permitted to update A's own display name; A must not edit **role**, **ownerId**, or B's profile. The system uses Spring MVC, a repository, and a web page displaying usernames.

### 11.1. Easily Confused Design

~~~java
@PatchMapping("/api/profiles/{id}")
Profile update(
        @PathVariable @Positive Long id,
        @Valid @RequestBody ProfileRequest req) {
    Profile profile = repository.findById(id).orElseThrow();
    profile.setDisplayName(req.displayName());
    profile.setRole(req.role());
    return repository.save(profile);
}
~~~

Suppose **ProfileRequest** has **@NotBlank** and **@Size(max = 80)** on **displayName**. Issues to separate:

- **Input validation:** checks name is non-blank and valid length.
- **Authorization:** the code above shows no check verifying whether the caller has permission to edit profile **id**.
- **Mass assignment/overposting:** **role** is read from the request and written to the profile, though business rules prohibit it.
- **XSS:** if the page displays **displayName** via **innerHTML**, length checking is insufficient.
- **SQL injection:** cannot conclude solely from repository code; must check how queries are implemented.

An authorization finding **cannot be closed** simply because @Valid is present on the DTO.

### 11.2. Design Separating Authorization and Editable Data

Improvement idea:

~~~java
record EditDisplayName(
    @NotBlank @Size(max = 80) String displayName
) {}

@PatchMapping("/api/profiles/{id}")
ProfileView update(
        @PathVariable @Positive Long id,
        @Valid @RequestBody EditDisplayName req,
        Authentication authentication) {
    String actorId = authentication.getName();
    Profile profile = profileService.loadEditable(id, actorId);
    profile.setDisplayName(req.displayName());
    return profileService.saveAsView(profile);
}
~~~

**Assumptions that must be verified:**

1. **loadEditable(id, actorId)** truly checks permissions on the requested profile, not merely that the actor is logged in.
2. **EditDisplayName** exposes only user-editable fields; JSON binding has clear rules for extra fields per parser config (and tests verify no admin fields get mapped).
3. **@Valid** is active, rejecting invalid data before save.
4. **saveAsView** does not inadvertently expose sensitive fields.
5. Frontend uses proper output encoding when rendering displayName.
6. Other update paths—internal jobs, legacy APIs, admin tools—enforce their own policies rather than relying solely on this endpoint.

### 11.3. Verification Matrix

| Scenario | Input | Expectation |
|---|---|---|
| A edits A's name | Valid name | 2xx, data updated properly |
| A edits A's name | Empty string / over 80 chars | 4xx, no database write |
| A edits B's profile | Valid name | 403/404 or equivalent denial, B unmodified |
| A tries sending **role=admin** | JSON with extra field | No privilege escalation; role not bound to entity |
| A views name containing markup chars | Business-valid data | Rendered as text or safe HTML |
| Unauthenticated user | Valid payload | Rejected per auth policy |
| A uses legacy API path | Similar payload | Cannot bypass authorization or validation |
| Validator disabled via misconfiguration | Invalid payload | Tests catch immediately before release |

Each case requires evidence beyond HTTP status: for unauthorized cases, verify **no side effects** in the database. For XSS cases, check how the UI renders it, not merely that the JSON endpoint returns 200.

## 12. What Do DAST and Integration Tests Help Verify?

**DAST** like OWASP ZAP observes requests/responses of the running app. It can help spot input rejection, cookies, headers, redirects, HTML responses, and certain injection behaviors. However, DAST does not automatically know all **business rules** or compare accounts A/B unless appropriately configured/tested.

### 12.1. Staging Protection Verification Workflow

1. **Scope:** use an authorized isolated staging environment, synthetic data, test accounts A/B, and request rate limits.
2. **Discovery:** use a browser or API docs to find exact endpoints, methods, routes, and operations.
3. **Valid baseline:** run a valid request to observe expected behavior.
4. **Invalid inputs:** test out-of-range values, nulls, invalid schemas, formatting characters, and unexpected fields.
5. **Sink evidence:** check repositories/HTTP stubs/event logs for side effects after rejected requests.
6. **Context defenses:** check HTML output, SQL binding, object permissions, redirects, and egress per finding.
7. **Regression:** after fixing, re-run both negative and positive cases to spot over-blocking.
8. **Triage:** reconcile SAST findings with tests and keep clear notes on untested paths.

### 12.2. What DAST Does Not Prove on Its Own

- **Failing to reproduce SQLi** does not mean the SAST rule is wrong: the scanner may not reach the code path or the app handles errors differently.
- **400 response** does not prove the validator blocked before the sink: the app might have executed the operation before failing.
- **No visible XSS** could be due to a different frontend, role, or disabled feature flag.
- **WAF blocking requests** proves a defense layer at test time, not that underlying code is safe.
- **ZAP completed** does not mean the scanner checked every API, role, and SPA state.

For high-impact findings, combine **code traces**, **unit/integration tests**, **runtime logs clean of sensitive data**, and scoped DAST. You do not need to test in production or against real customer data to obtain useful evidence.

## 13. Using Evidence to Drive Decisions in CI/CD

An effective pipeline not only runs scanners, it also verifies **the reliability of controls cited to close findings**.

~~~mermaid
flowchart TB
    A["Pull request"] --> B["Build, unit + integration tests"]
    B --> C["SAST: Semgrep / CodeQL"]
    C --> D["Triage source → guard → sink"]
    D --> E{"Protection proven?"}
    E -- "Not yet" --> F["Keep finding / add tests / fix code"]
    F --> A
    E -- "Yes" --> G["Deploy to authorized staging"]
    G --> H["ZAP + context-specific negative/positive tests"]
    H --> I{"Bypass, side effect, or coverage gap?"}
    I -- "Yes" --> F
    I -- "No" --> J["Record evidence + finding status"]
    J --> K["Release quality gate"]
~~~

### 13.1. Quality Gates That Should Be Separated

| Gate | What Is Checked? | Action on Failure |
|---|---|---|
| **Build/extraction** | Did SAST analyze the right commit and required code? | INCOMPLETE; forbid false “green scans” |
| **Rule regression** | Does the rule still flag positive cases and avoid negative ones? | Fix rule/tests |
| **Input validation tests** | Are invalid values rejected with no side effects? | Block PR/triage per severity |
| **Sink-specific tests** | Are parameterized queries, output encoding, and URL policies correct? | Fix at sink |
| **Authorization tests** | A/B, tenant, role, alternate endpoints | Block release on severe flaws |
| **DAST staging** | Scope, accounts, states, responses, and coverage | INCOMPLETE when scan coverage is insufficient |
| **Finding triage** | Is there evidence to close/downgrade risk? | Keep open, require verification |
| **Risk exception** | Are owner, rationale, expiration, and compensating controls present? | Reject vague exceptions |

### 13.2. Measuring Coverage by Protection, Not Just Test Count

Suppose a service has four ways to invoke **updateProfile**:

- User REST API.
- Admin REST API.
- Message queue consumer.
- Internal migration CLI.

If validation only runs on the user REST API, reporting **“@Valid is present”** is insufficient. You need an **entry point × validation × auth × sink** matrix and verified path counts.

A simple tracking table:

| Entry point | Right guard? | Sink-specific defense? | Runtime test? | Status |
|---|---|---|---|---|
| User REST | Yes | Yes | Yes | Verified |
| Admin REST | Yes per admin role | Yes | Yes | Verified |
| Queue consumer | Unknown | Yes | No | Coverage gap |
| Migration CLI | Internal data yet may affect | Yes | No | Needs review |

Items marked **No** do not automatically equate to a vulnerability, yet cannot be grouped as verified safe.

### 13.3. Managing Exceptions and False Positives

When concluding a finding does not need immediate code fixes, record:

- Scanner/rule/query ID and affected commit.
- Source–sink evidence, guards, or sink-level protections.
- Test results proving effectiveness, environment, and configuration versions.
- **Dependent assumptions**: e.g., WAF policy, CSP, egress network, framework escaping.
- Approver and re-evaluation date.
- Reopen triggers: library upgrades, endpoint changes, validator updates, renderer changes, enabling feature flags, proxy or analysis tool changes.

**Never disable a rule repository-wide** because of a single false finding. If false positives genuinely recur due to a missing model, add tests and update the model or use narrowly scoped exceptions with rationale and expiration.

## 14. Short Discussion Scenarios

### Scenario A — @Size Makes SQL Safe?

An endpoint accepts names up to 40 characters long, then concatenates the name into SQL. SAST reports SQL injection.

**Assessment:** @Size does not guarantee protection against altering SQL syntax. Parameterization is needed. Validation complements business bounds, yet is insufficient to close the finding.

### Scenario B — HTML Sanitizer Present Yet Sink Uses Original Data

~~~javascript
const clean = sanitizeHtml(untrusted);
target.innerHTML = untrusted;
~~~

**Assessment:** the sanitizer produces **clean**, yet the sink reads **untrusted**. Having a sanitizer in the file is not enough; the source-to-sink flow remains unprotected.

### Scenario C — A Cannot Edit B's Invoice Thanks to Hidden Button

The SPA hides the edit button for invoices not owned by the user, yet the API accepts valid requests if called directly.

**Assessment:** client-side visibility is not authorization. Test sending a request as A to B's invoice (authorized synthetic data), verifying the server denies it with no side effects.

### Scenario D — Code Remains Dangerous Yet Egress Firewall Blocks Connections

SAST reports SSRF in a service accepting arbitrary URLs. Staging has an egress policy blocking networks outside an allowlist.

**Assessment:** a firewall can **reduce or block impact** in the verified environment, yet code still accepts unintended URLs. Document the network policy dependency, check DNS/redirects, and evaluate if other deployments lack the policy. Do not mark false positive solely from staging state.

### Scenario E — Test Only Checks HTTP 400

SAST reports file access outside the allowed directory. The API returns 400 on unusual filenames.

**Assessment:** need to know whether the 400 comes from a validator before file reads or from an error occurring after opening the file. Use filesystem stubs/logs or unit tests with spies to prove no unauthorized read occurred.

### Scenario F — Input Parsed by JSON Parser Then Validated

The controller validates JSON object fields without limiting payload size and depth. A huge request consumes excessive resources right during parsing.

**Assessment:** post-parse validation **does not protect the parser itself**. Enforce request body size, nesting, and resource limits at the gateway/server/parser, then run schema and business validation afterward.

## 15. Self-Assessment Questions

**Question 1.** SAST reports SQL injection. You see `name.length() <= 80` before concatenating name into the query. Can you close it as false positive?

**Answer:** Not based solely on length checks. Must prove the sink prevents input from altering SQL syntax, preferring parameterization and execution verification.

**Question 2.** An endpoint has `@Valid @RequestBody`. What evidence is needed to conclude validation actually works?

**Answer:** Confirm an active provider and proper config, test invalid requests are rejected, verify service/sink do not run when invalid; check other entry points that might bypass the controller.

**Question 3.** When does output encoding resolve an XSS finding that input validation cannot?

**Answer:** When business-valid data still enters HTML/DOM. Context-appropriate encoding or safe DOM APIs ensure data is treated as text; input validation does not replace this.

**Question 4.** Why is `id > 0` insufficient to protect `GET /invoices/{id}`?

**Answer:** It validates identifier format, not whether the caller is authorized for that invoice. Server-side object/tenant authorization is required.

**Question 5.** A function named `sanitizeInput` only calls `trim()`. Should it be declared as a sanitizer for SQL injection rules?

**Answer:** No. Trim does not make data safe for SQL; misdeclaring it can create false negatives.

**Question 6.** ZAP did not reproduce XSS, yet CodeQL shows input can reach `innerHTML`. Can we conclude CodeQL is wrong?

**Answer:** Not yet. Must inspect the actual path, role/state, data source, DOM rendering, and DAST scope; if bypass paths exist or tests lack coverage, keep as needs investigation.

**Question 7.** A WAF protects the endpoint today. How should the SAST finding be classified?

**Answer:** Evaluate the compensating control based on evidence, environment, config volatility, and root risk. It can be recorded as mitigated under verified control, not defaulted to false positive.

**Question 8.** An expression is validated before being decoded one more time and used as a file path. What is the risk?

**Answer:** The value at the sink differs from the checked representation; canonicalization/decoding bypass may exist. Consistently parse/normalize/validate and enforce policy on the value actually used.

**Question 9.** Why must there be both positive tests for valid data and negative tests for rejected data?

**Answer:** Negative tests prove bad inputs are blocked; positive tests prove guards do not break business functionality. Both catch overly narrow or overly broad rules or fixes.

**Question 10.** When should **coverage gap** be reported instead of false positive?

**Answer:** When a specific endpoint, role, source, sink, runtime, or condition could not be tested. Lack of evidence does not mean a false alert.

## 16. Checklist When Reviewing an Existing Protection

- [ ] Identified the exact source, sink, threat model, and propagation path.
- [ ] Distinguished syntactic validation, business validation, and sink-specific defense.
- [ ] Guard/sanitizer runs on **every critical path** to the sink.
- [ ] Checked value is the exact value actually used after parse/normalize.
- [ ] Failed checks halt processing and produce no side effects.
- [ ] Annotations, providers, interceptors/proxies, and security filters actually run at runtime.
- [ ] SQL uses parameter binding via the proper API; dynamic identifiers use constant allowlists.
- [ ] HTML/DOM uses safe APIs or context-appropriate encoding/sanitizers.
- [ ] Authorization is checked per object, tenant, and role rather than just ID format.
- [ ] File/HTTP targets enforce path/URL policies, DNS/redirect/egress checks as needed.
- [ ] Tests exist for boundaries, nulls, nested inputs, roles, and alternate entry points.
- [ ] DAST results are cross-referenced with source code and side-effect logs.
- [ ] False positive, mitigated, accepted risk, and coverage gap are classified distinctly.
- [ ] Regression tests and protection layer owners are recorded.
- [ ] Results are tied to exact commit, scanner version, config, and test environment.

## References

- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) — distinguishing syntax/semantics, allowlists, parsing, and consistency checks.
- [OWASP — SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — parameterized queries, identifier allowlists, and validation limits.
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) — context-aware output encoding/sanitization and safe sinks.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — resource-level permission checks and least privilege.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — allowlists, DNS, redirects, and egress.
- [Spring Framework — Java Bean Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html) and [Spring MVC Validation](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-validation.html) — constraints and runtime activation.
- [Semgrep — Taint Analysis](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/) — sources/sinks/sanitizers/propagation and reading results.
- [CodeQL — About Data Flow Analysis](https://codeql.github.com/docs/writing-codeql-queries/about-data-flow-analysis/) and [Flow State](https://codeql.github.com/docs/codeql-language-guides/using-flow-labels-for-precise-data-flow-analysis/) — data-flow models, barriers, and partial sanitization.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — testing running application behavior.

**Remember:** when evaluating a SAST finding, do not ask **“is there input validation?”**; ask **“which control actually prevents the risk at the sink, on the right path, and in the right environment?”**. Validation checks format/business rules, parameterization protects SQL, output encoding protects display contexts, authorization protects resources; WAF/CSP/egress are conditional supplementary layers. Close an alert or lower risk only with **source code evidence, runtime tests, and explicitly documented assumptions**, then sustain it with regression tests and quality gates in CI/CD.
