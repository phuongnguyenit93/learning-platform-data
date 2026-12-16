# Input Validation, Sanitization, and Context-Specific Output Encoding

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we learn how to statically analyze Java source code and bytecode—from control flow, data flow, and abstract interpretation to bug-detection and security-risk rules—while learning how to read alerts in the IDE, build, and CI. For programs receiving external data, a central recurring question is: **can data coming from an untrusted source reach a sensitive operation without being handled appropriately?**

This lesson belongs to the **Untrusted Data** chapter and focuses on three kinds of processing often grouped together, yet **not equivalent**:

1. **Input validation:** determines whether data conforms to expected type, format, size, and business rules; rejects or handles it explicitly when invalid.
2. **Sanitization:** transforms or removes disallowed structures according to a **specific policy and context**, such as allowing only certain HTML tags when displaying rich text.
3. **Context-specific output encoding:** converts data into a representation that the parser at the **usage target (sink)** interprets as data rather than executable code/markup, such as HTML text or HTML attributes.

Core principle: **there is no single "general sanitize" function that makes a string safe everywhere.** A string safe to display inside an HTML paragraph is not guaranteed safe when used as a URL, JavaScript code, OS command, or SQL query.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify **trust boundaries**, **sources**, **data-flow paths**, **transforms**, **sinks**, and the effects of **taint analysis**.
2. Distinguish validation, sanitization, and output encoding by purpose, timing, and protection boundaries.
3. Write allowlist-based Java validation rules for data with an explicit contract, including length, type, and business conditions.
4. Choose appropriate handling for **HTML text, HTML attributes, URLs, SQL, JavaScript/DOM**, and several other sinks.
5. Recognize why **`PreparedStatement`** is preferable to string concatenation and manual escaping in SQL.
6. Understand when rich HTML needs a specialized sanitizer, while plain text should generally be **encoded on output** rather than having arbitrary characters stripped.
7. Read security alerts from Java analysis tools: know what is proven, where false positives/false negatives may arise, and when library models are missing.
8. Design effective test cases and build/CI workflows that do not rely on the assumption "0 warnings = safe."

## 2. Untrusted Data and Trust Boundaries

An **untrusted** value is one whose origin or properties have not been sufficiently verified for the intended operation. These sources go beyond user forms:

| Source | Java example | Risk when misused |
| --- | --- | --- |
| HTTP request | Query parameter, JSON body, header, cookie | SQL injection, XSS, SSRF, unauthorized operations |
| Uploaded file | Filename, MIME type, content, metadata | Path traversal, file overwrite, parser exploit |
| Database or cache | Fields previously saved by users | **Stored XSS**, long-lived data remaining untrusted |
| Queue/event | Payloads from other systems | Injection, malformed schema, or spoofing |
| Environment/config | Environment variables, config supplied by other processes | Altered command or target URL |
| External SDK or library | API results, callbacks | Uncertain contract or data origin |
| Log/CLI arguments | Strings passed in by other processes | Log forging, command injection |

**Untrusted does not mean the data is always malicious.** It means we cannot implicitly use the data in a sensitive context without necessary guarantees.

A **trust boundary** is where data crosses between two domains with different trust assumptions, such as from an HTTP request into a service or from a service into an SQL query. A field stored in a database **does not become trusted merely by being read from the database** if its original source was a user.

### 2.1. Source → Transform → Sink

~~~mermaid
flowchart LR
    A["HTTP input / uploaded file<br/>Untrusted source"] --> B["Parse and validate contract"]
    B --> C["Data flow through Java service"]
    C --> D{"Sink to use"}
    D --> E["HTML text / attribute:<br/>context-specific encoding"]
    D --> F["SQL value:<br/>PreparedStatement parameterization"]
    D --> G["Rich HTML:<br/>allowlist-based sanitization"]
    D --> H["File / URL / shell:<br/>validate and use safe APIs"]
~~~

*This diagram reflects general data-flow thinking. Depending on the sink, an application may not need a sanitizer step; and validation does not substitute for sink-level handling.*

In **taint analysis**, some data carries a `TAINTED` label when originating from a source; assignments and calls can propagate that label to a sink. When a tool sees no appropriate protective transformation along the path, it may report a `source-to-sink` finding.

## 3. Validation, Sanitization, and Encoding: Direct Comparison

| Aspect | Validation | Sanitization | Output encoding |
| --- | --- | --- | --- |
| Core question | Is the data **accepted**? | Which **structures** is the content allowed to keep? | How must the data be represented at the **specific target**? |
| Example | `userId` consists only of letters/digits, length 3–32 | Allow only `p`, `strong`, `em` when accepting rich HTML | Encode `<` as `&lt;` when inserting into HTML text |
| If it fails | Reject/log error in a controlled way | Does not guarantee safety outside the sanitizer policy | Parser may interpret data as markup/code |
| Timing | At input and at business boundaries | When accepting or normalizing special content | **Near the sink** and matching context |
| Replaces sink-safe techniques? | **No** | **No**, except when a very specific contract is proven | Does not replace SQL parameters, authorization, URL checks, etc. |

For example, validation allowing last names with an apostrophe like `O'Connor` makes sense. Banning apostrophes to "avoid SQL injection" both breaks business requirements and is the wrong SQL defense. The right approach is **SQL parameterization**, not corrupting input data.

### 3.1. Do Not Use One Global `CLEAN` Flag

A value can be "valid as a display name" yet unsafe as an HTML attribute, SQL statement, filename, or URL path. Therefore, in taint analysis:

~~~text
VALID_USER_ID  ≠  HTML_ENCODED  ≠  SQL_PARAMETERIZED
HTML_SANITIZED ≠  SAFE_JS       ≠  SAFE_URL
~~~

An accurate security rule typically needs to track taint/sanitizer kinds **per context**. When encountering a function named `sanitize()` without knowing its implementation, an analyzer should not assume the result is safe for every sink.

## 4. Designing Contract-Based Input Validation

A good validation process starts from the **meaning of the data field**, not from a list of "dangerous" characters.

### 4.1. Fields with a Clear Format: Allowlist

Suppose an application specifies that user IDs consist only of ASCII letters, digits, and underscores, length 3–32:

~~~java
import java.util.Objects;
import java.util.regex.Pattern;

final class UserIdRules {
    private static final Pattern USER_ID =
            Pattern.compile("[A-Za-z0-9_]{3,32}");

    static String validateUserId(String candidate) {
        Objects.requireNonNull(candidate, "candidate");

        if (!USER_ID.matcher(candidate).matches()) {
            throw new IllegalArgumentException("Invalid user ID");
        }

        return candidate;
    }
}
~~~

This code expresses a **specific contract**, not a universal rule for all usernames. `Pattern.matcher(...).matches()` requires the entire string to match the pattern; writing an allowlist is easier to review than a blocklist of a few known attack strings.

If the application permits international usernames, e.g., accented names, the pattern above is **functionally insufficient**. In that case, you need appropriate Unicode, length, normalization, and business rules rather than haphazardly extending a character-blocking regex.

### 4.2. Checking Type and Numeric Bounds

~~~java
static int parsePageSize(String text) {
    final int value;

    try {
        value = Integer.parseInt(text);
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException("Invalid page size", ex);
    }

    if (value < 1 || value > 100) {
        throw new IllegalArgumentException("Page size out of range");
    }

    return value;
}
~~~

Here the contract includes:

- Syntax must be parseable as an `int`.
- Value must lie in `[1, 100]`.
- Out-of-range inputs are **rejected**, not silently coerced to another value unless business rules explicitly state so.

Some systems also need to bound **byte length, code point count, or payload size**, not merely character count, to prevent resource exhaustion. Syntactic validation alone must not be treated as sufficient DoS defense.

### 4.3. Syntax Checks Do Not Replace Authorization

~~~java
static boolean looksLikeAccountId(String accountId) {
    return accountId != null
            && accountId.matches("[A-Za-z0-9-]{8,40}");
}
~~~

Even when `accountId` passes the regex, the current user **is not automatically authorized** to read or modify that account. You must check **authorization** against the account, role, tenant, and actual target object accessed.

### 4.4. Avoid Silently Modifying Data Users Did Not Ask to Change

Operations like `trim()`, case folding, stripping accents, swapping equivalent characters, or Unicode normalization can alter identifiers. Normalize only according to **defined business rules**; document whether comparisons happen before or after normalization and ensure consistency with storage.

## 5. Canonicalization and Order of Operations

**Canonicalization/normalization** converts data into a standard representation defined by the application. It is not automatically sanitization or output encoding.

For instance, a system allowing Unicode characters might choose NFC normalization:

~~~java
import java.text.Normalizer;

static String normalizeDisplayName(String input) {
    if (input == null) {
        throw new IllegalArgumentException("Name required");
    }

    String normalized = Normalizer.normalize(input, Normalizer.Form.NFC);
    if (normalized.isEmpty() || normalized.codePointCount(0, normalized.length()) > 80) {
        throw new IllegalArgumentException("Invalid display name length");
    }
    return normalized;
}
~~~

This **does not make the name safe to insert raw into HTML or SQL**. NFC resolves only one class of representational equivalence; it does not check all control characters, naming policies, or output targets.

### 5.1. Do Not Inadvertently Decode/Encode Multiple Times

A string from HTTP may already have been decoded once by the framework. If the business layer decodes it again, previously encoded characters can emerge after validation, creating **cross-layer inconsistency bugs**.

Principles:

1. Clarify **who is responsible for parsing/decoding** at the input boundary.
2. Convert data to canonical form under **defined rules**, with size limits.
3. Validate on the **form that will be used for business decisions**.
4. On output, apply **safe APIs or sink-appropriate output encoding**.
5. Avoid overlapping encode/decode steps that cause downstream parsers to interpret data differently from the validation layer.

There is no single normalize/decode order right for every protocol; you must examine how your framework and sinks process data.

## 6. Context-Specific Output Encoding for HTML

**Cross-site scripting (XSS)** happens when untrusted data is placed into a page in a way the browser can interpret as executable code or unintended structural markup.

In particular, **HTML is not a single uniform context**. Text nodes, attributes, URLs inside attributes, JavaScript, CSS, and templates have different parsing rules.

| Output location | Example | Preferred safe approach |
| --- | --- | --- |
| HTML text | `<p>USER</p>` | HTML text encoding or DOM `textContent` |
| Quoted HTML attribute | `<input value="USER">` | HTML attribute encoding; fixed attribute name |
| URL component in `href` | `/search?q=USER` | Encode query component, enforce scheme/host policy, then attribute-encode |
| JavaScript data in page | `<script>... USER ...</script>` | Avoid inline embedding; pass via safely serialized JSON or data attributes |
| JavaScript DOM text | `element.textContent = USER` | Use text node APIs; avoid `innerHTML` |
| CSS/style | `style="...USER..."` | Avoid arbitrary CSS; use value allowlists and corresponding APIs |
| Rich HTML content | Formatted comment | Allowlist-based HTML sanitizer before rendering in allowed locations |

**HTML text encoding does not mean safety inside a JavaScript string or URL.** The encoding technique must match the **final parser context**.

### 6.1. Java Example with OWASP Java Encoder

The snippet below illustrates the **OWASP Java Encoder** library API, assuming the dependency is properly declared in the project:

~~~java
import org.owasp.encoder.Encode;

static String renderText(String userText) {
    return "<p>" + Encode.forHtml(userText) + "</p>";
}

static String renderAttribute(String userValue) {
    return "<input value=\"" +
            Encode.forHtmlAttribute(userValue) +
            "\">";
}
~~~

- `Encode.forHtml` fits inserting **plain text** into an **HTML text context**.
- `Encode.forHtmlAttribute` fits inserting data into an **HTML attribute value** at an appropriate position, with a **fixed attribute name** and explicit quotes.
- Neither method is a general sanitizer for all of HTML/JS/CSS.
- Never construct arbitrary tag names, attribute names, or `onerror`/`onclick` handlers from input even if values are encoded.

The example omits servlet response writing to focus on encoder semantics. In production, using a template engine with **context-aware auto-escaping** is usually easier to maintain than manual HTML string concatenation.

### 6.2. Why Place Output Encoding Near the Sink?

A display name should be stored as meaningful data rather than storing `&lt;` in place of `<` everywhere by default:

~~~text
Original data:     <Mai & An>
Storage:           <Mai & An>          (if contract allows)
HTML text output:  &lt;Mai &amp; An&gt;
JSON output:       serialize per JSON rules
SQL value output:  pass as PreparedStatement parameter
~~~

If you store HTML-encoded text and display it in multiple places, **double encoding** or context mismatch easily occurs. Encoding near the sink ensures the code knows exactly which parser will read the data next.

## 7. HTML Text, DOM APIs, and Script Contexts

On the frontend, a sharp distinction:

~~~javascript
const userInput = new URLSearchParams(window.location.search).get("name") ?? "";
const target = document.getElementById("greeting");

// Suitable when the goal is strictly displaying plain text:
target.textContent = userInput;

// Dangerous if untrusted data gets interpreted as markup:
// target.innerHTML = userInput;
~~~

`textContent` sets text content and does not require manually HTML-escaping before assigning. `innerHTML` causes the string to be parsed as HTML; malicious payloads can abuse HTML structures or event handlers without an appropriate sanitizer.

### 7.1. Do Not Embed Input Directly Into JavaScript Code

This conceptual pattern is dangerous:

~~~html
<script>
    const message = "USER_INPUT_INSERTED_RAW_HERE";
</script>
~~~

If the data contains quotes, control characters, or script closing sequences, simple HTML text encoding **does not guarantee** safety across all contexts.

Safer and easier-to-review approaches:

- Put data in DOM elements as text or properly encoded attributes.
- Read via `textContent` or `dataset` and use it as data.
- Pass data via a JSON response with proper `Content-Type` and parse as JSON, avoiding `eval`.
- If data must be serialized into an HTML script block, use a serializer/escaper verified **safe for script-embedding context in your template/framework**, including closing-tag handling, rather than manual concatenation.

**Content Security Policy (CSP)** is an additional defense layer—it **does not replace** safe HTML/JS generation.

## 8. URLs: Component Encoding Is Not Destination Verification

Suppose you need to build a search URL with a user value:

~~~java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

static String searchUrl(String query) {
    return "/search?q=" +
            URLEncoder.encode(query, StandardCharsets.UTF_8);
}
~~~

`URLEncoder` fits **form/query parameter encoding** in this example; it **must not** be used to validate a full URL or replace handling for individual path segments. For URLs embedded in an HTML `href` attribute, you must also output the HTML attribute properly, e.g., `Encode.forHtmlAttribute(safeUrl)` in an appropriate template.

### 8.1. Blocking `javascript:` and Unwanted Schemes

If input is used as a **full link address**, HTML-encoding alone is not enough:

~~~html
<a href="UNTRUSTED_URL">Open</a>
~~~

A URL with a disallowed scheme can still be dangerous even if characters are HTML-encoded. A dedicated policy is needed:

- Allow only required schemes, e.g., `https` and possibly `http` per business needs.
- Check host/port/destination against an allowlist if required by the feature.
- Avoid letting users arbitrarily dictate redirect URLs or internal resources.
- When rendering HTML, attribute-encode the value **after** validating the URL.

### 8.2. SSRF Is Not Solved by HTML Encoding

If the backend uses a user-supplied URL to make an HTTP call, the risk is **server-side request forgery (SSRF)**. You need destination restrictions, internal DNS/IP and redirect handling, protocol/port controls, network egress policies, and protection against destination changes between validation and connection.

A regex checking "URL starts with https://" **does not prove the target is safe**. HTML/URL encoding are parsing rules, not authorization for the server to connect to that address.

## 9. SQL: Use Parameterization Instead of Manual Escaping

Input used as a **value** in SQL should go through an interface that separates parameters from query syntax.

### 9.1. Unsafe Example

~~~java
static void findUser(
        java.sql.Statement statement,
        String name) throws java.sql.SQLException {

    String sql = "SELECT id FROM users WHERE name = '" + name + "'";
    try (java.sql.ResultSet result = statement.executeQuery(sql)) {
        while (result.next()) {
            // ...
        }
    }
}
~~~

Here `name` can alter **SQL syntax** because it is spliced directly into the statement. Minimal validation and `replace("'", "''")` are not reliable general solutions across databases, escaping modes, and query types.

### 9.2. Safe Example for Value Parameters

~~~java
static void findUserSafely(
        java.sql.Connection connection,
        String name) throws java.sql.SQLException {

    final String sql = "SELECT id FROM users WHERE name = ?";

    try (java.sql.PreparedStatement statement =
                 connection.prepareStatement(sql)) {
        statement.setString(1, name);

        try (java.sql.ResultSet result = statement.executeQuery()) {
            while (result.next()) {
                // ...
            }
        }
    }
}
~~~

For the value `name`, `PreparedStatement` separates data from SQL syntax via the driver/database mechanism. That **does not** replace length validation, business conditions, or authorization.

**Important:** `?` parameters are for **values**, not directly for table names, column names, or dynamically concatenated `ORDER BY` directions. For dynamic identifiers/keywords, use an **allowlist mapping valid choices to fixed SQL constants defined in code**.

~~~java
static String orderByColumn(String requested) {
    return switch (requested) {
        case "name" -> "name";
        case "created" -> "created_at";
        default -> throw new IllegalArgumentException("Invalid sort field");
    };
}
~~~

The snippet uses a switch expression available in Java versions supporting that syntax. When building on older JDKs, convert to a standard `switch` statement. The returned value is an **allowlist-selected SQL constant**, not an input string concatenated directly.

## 10. When Is Sanitization Needed: Structured Rich HTML

If users only enter **plain text**, it is best to keep the data as text and **encode at the HTML sink**. But if the application intentionally lets users enter rich text, such as:

~~~html
<p>Hello <strong>everyone</strong></p>
~~~

then encoding everything as text destroys formatting. The problem now is **choosing which HTML structures are allowed to remain**, such as `p`, `em`, `strong`, and valid links, while removing attributes, event handlers, schemes, and tags outside the policy.

### 10.1. Java Example with a Dedicated HTML Sanitizer

Example using the **jsoup** library, once the dependency and appropriate policy have been chosen:

~~~java
import org.jsoup.Jsoup;
import org.jsoup.safety.Safelist;

static String sanitizeRichHtml(String untrustedHtml) {
    return Jsoup.clean(untrustedHtml, Safelist.basic());
}
~~~

- `Safelist.basic()` is **one predefined policy**, not a blanket guarantee for every case or product policy.
- The sanitized output is meant for an **HTML body display context where the application accepts rich HTML**. Never use that output as JavaScript code, SQL, shell commands, or arbitrary attributes.
- Configure and verify your application's specific tag/attribute/URL-scheme policy; inspect link handling, embedded content, and parser behavior per library version.
- If sanitized content passes into another system, verify that the **final parser** shares the same assumptions.

### 10.2. Common Mistakes

- Using a simple regex to "strip `<script>`" and treating the HTML as safe.
- Blocking only a few strings like `onerror`, `javascript:`, or `<iframe>` while missing syntactic variants.
- Allowing rich HTML and then embedding the result into a **JavaScript string**.
- Labeling all outputs from any function named `sanitize` as `CLEAN` without knowing its policy.
- Using an HTML sanitizer to "clean" SQL or shell commands.

Sanitization is a **format policy**, not a substitute for security mechanisms of other sinks.

## 11. File Paths: Validation, Normalization, and Filesystem Boundaries

Inputs like filenames or upload paths can lead to **path traversal** if combined directly with application paths:

~~~java
// Unsafe if fileName comes from an untrusted source:
java.nio.file.Path path = uploadRoot.resolve(fileName);
~~~

Strings containing `..` components can steer reads/writes outside the intended directory. By design, a strong risk reduction is **not accepting arbitrary paths**, instead using **server-issued IDs** looked up in a controlled mapping.

### 11.1. Example of Lexical Path Checking After Resolve

~~~java
import java.nio.file.Path;

static Path resolveUnderRoot(Path root, String name) {
    if (name == null || name.isBlank()) {
        throw new IllegalArgumentException("Missing file name");
    }

    Path normalizedRoot = root.toAbsolutePath().normalize();
    Path candidate = normalizedRoot.resolve(name).normalize();

    if (!candidate.startsWith(normalizedRoot)) {
        throw new SecurityException("Path escapes root");
    }

    return candidate;
}
~~~

This is a **lexical path-level defense**, **not sufficient for full filesystem safety**:

- Symlinks/junctions can point outside the root even when the lexical path stays inside.
- The environment can change between checking and opening the file (TOCTOU).
- Path separator rules and filesystem behaviors vary by OS.
- Writing uploaded files also requires checks for size, content type, permissions, target naming, and overwrite policies.

For solid control, avoid letting users dictate filenames, combined with directory-relative safe file-opening mechanisms and OS symlink policies. `Path.normalize()` is **not a universal sanitizer for path traversal**.

## 12. Shell, Logs, and Other Sinks

### 12.1. Shell Command Injection

Never take input and concatenate it into a command string executed through a shell:

~~~java
// Dangerous example if the command is interpreted by a shell:
String command = "grep " + userPattern + " " + fileName;
~~~

The preferred approach is **not going through a shell** when unnecessary: use Java APIs directly or invoke the executable with separated arguments via `ProcessBuilder`:

~~~java
ProcessBuilder builder = new ProcessBuilder(
        "grep", "--", userPattern, trustedFile.toString());
Process process = builder.start();
~~~

This example illustrates only **argument separation** and using `--` for executables supporting end-of-options markers. You must verify the target program's option semantics; some tools still interpret arguments dangerously as options or paths. Never use arbitrary executables, never let users choose the executable path, and never assume `ProcessBuilder` is automatically safe against all forms of **argument injection**.

### 12.2. Log Forging

Data written to logs can contain newlines or control characters, causing events to appear as multiple forged log lines.

You should:

- Use proper structured logging.
- Limit size and remove or encode control characters according to the log format.
- Keep sensitive data out of logs to avoid leaking tokens/passwords.
- Never assume parameterized logging eliminates all log forging; it primarily structures the call and message formatting.

### 12.3. HTTP Headers, LDAP, Templates, and Serialization

Each sink requires its own rules. For example:

- HTTP headers need API and protocol validation; prevent CRLF injection.
- LDAP filters should use APIs or escaping dedicated to **filter syntax**, not HTML encoding.
- Template engines need position-appropriate auto-escaping, avoiding raw/unescaped HTML output for unhandled data.
- Deserializing untrusted data requires safe parsers, type/size constraints, and gadget restrictions; an HTML-encoded string does not make an object parser safe.

## 13. How Does Taint Analysis View These Three Protection Layers?

A taint-analysis engine can model:

~~~text
SOURCE  -> ASSIGN/CALL -> TRANSFORM -> SINK
~~~

For HTTP input flowing to `Statement.executeQuery`:

- **Source:** HTTP value.
- **Propagation:** assignments, concatenation, method calls, returns, heap/fields.
- **Sanitizer/barrier:** an API accurately modeled for the **SQL context**, e.g., value parameterization via `PreparedStatement`.
- **Sink:** executing an unparameterized SQL query.

For HTTP input flowing to an HTML response:

- **Sink:** HTML text or HTML attribute.
- **Appropriate transform:** matching HTML text/attribute encoding, or using safe DOM/template-escaping APIs.
- **Not a substitute:** merely checking `input.length() <= 100` does not protect against XSS.

### 13.1. Distinguishing Flow-Sensitive and Interprocedural Taint

~~~java
String html = requestValue;        // Possibly TAINTED
html = "Welcome";                  // Overwritten with a constant
renderHtmlText(html);              // No longer depends on requestValue
~~~

A **flow-sensitive** analysis can recognize that `requestValue` was overwritten before the sink. Conversely:

~~~java
String html = normalizeFromVendor(requestValue);
renderHtmlText(html);
~~~

without the implementation or summary of `normalizeFromVendor`, the tool should retain the possibility that data still flows through the return rather than labeling it safe by default.

### 13.2. Library Models and Trust Boundaries

In Java, an analyzer can lose track of data when it passes through:

- SDKs or JARs whose bytecode was not scanned.
- Reflection, proxies, and dynamic dispatch.
- Native/JNI or RPC calls.
- Callbacks and heap side effects.
- Frameworks performing binding, mapping, or serialization.

A rule can yield a **false negative** if a propagation model is missing; or a **false positive** if it assumes every unknown call preserves taint even when real code strips data entirely. Therefore, separate **execution evidence**, **model-based possibility**, and **unobserved portions**.

### 13.3. Abstract States Are Not Universal Safety Labels

~~~text
VALUE_VALIDATED_FOR_ACCOUNT_ID
HTML_TEXT_ENCODED
HTML_ATTRIBUTE_ENCODED
SQL_VALUE_BOUND
RICH_HTML_SANITIZED_FOR_POLICY_X
UNKNOWN
~~~

The labels above are **illustrative symbols**, not standard state names of any specific scanner. A tool must know which state truly acts as a **barrier** for which sink.

## 14. Analyzing Real Alerts in the IDE, Build, and CI

Suppose a report shows:

~~~text
Rule: possible-cross-site-scripting
Source: request.getParameter("name")
Flow: controller -> service -> template model
Sink: HTML response
Sanitizer: not recognized
Analysis: completed for web module
~~~

Do not react by renaming a function to `sanitizeInput` or adding `replace("<", "")`. A sounder review workflow:

1. **Check source:** does the data truly come from a request, or is it assigned a constant before the sink?
2. **Identify exact sink:** HTML text, attribute, JavaScript, URL, or rich HTML? Each needs different handling.
3. **Trace flow:** are there reassignments, branch guards, method calls, or fields/heaps that change the data?
4. **Check encoding:** does the template engine auto-escape in the right context? Is the encoder double-encoding or used in the wrong position?
5. **Check models:** does the scanner recognize the framework, encoder library, and external summaries in use?
6. **Verify feasibility:** can you construct a benign test input that gets parsed as markup at the sink position?
7. **Fix the root cause:** prefer safe APIs at the sink; add business-contract validation; use sanitizers only for content needing structure preserved.
8. **Check CI:** right commit, complete classpath, enabled rules, scanned sources, completion status, suppressions/baselines, and model versions.

### 14.1. False Positives

Example: a template already escapes text using the proper mechanism, yet the analyzer lacks a model for that template engine and still reports taint reaching the sink. Document the framework/version evidence and rendering context; improve the summary or apply a narrowly scoped suppression—**do not disable the XSS rule project-wide**.

### 14.2. False Negatives

Example: a model author marks a string-formatting function as a "generic sanitizer," causing the tool to stop tracking taint; data is still spliced into SQL. The scanner reports 0 findings while a real bug remains.

Another cause is scans omitting modules, bytecode dependencies, callbacks, or exception paths. **0 warnings is insufficient to prove there is no injection.**

## 15. Designing Tests for Processing Layers

Tests should verify **protective properties**, not merely look for a few attack keywords.

| Area | Test cases | Expected outcome |
| --- | --- | --- |
| User ID validation | `abc_1`, whitespace, overlong string, out-of-contract Unicode | Accept/reject per specification |
| HTML text | `<b>test</b>`, `&`, quotes | Render as text, create no new HTML nodes |
| HTML attribute | Double/single quotes, special characters | Do not break out of quoted attribute boundary |
| Rich HTML | Allowed tags and disallowed tags/scripts/handlers | Keep only structures matching allowlist |
| SQL | Names with single quotes, payloads with SQL operators | Passed as **parameter value**, does not alter query syntax |
| URL | Queries with spaces, `&`, disallowed schemes | Properly encode components, reject disallowed destinations |
| Path | `..`, absolute paths, symlinks, long filenames | Prevent escaping storage boundaries and filename policies |
| Log | Strings with CR/LF and control characters | Do not forge events/log structure |
| Taint model | Data passing through opaque library | Finding retained or reported as unmodeled |

### 15.1. Reproducing XSS via Safe DOM Checks

To test output encoding, you do not need to run real attack scripts. Use a test payload like `<b>hello</b>` and verify:

- Where only plain text is expected, the DOM contains **text** `<b>hello</b>`, with no new `b` element.
- Where rich text is allowed, `b` is kept only if policy permits it.
- Disallowed attributes/scripts do not appear in the DOM tree after sanitization.

Tests should run in an isolated test environment with assertions on the **resulting DOM**, avoiding raw string comparisons because parsers may normalize differently.

### 15.2. Do Not Test Only Famous Payloads

Focus tests on parser confusion points:

- HTML documents and DOMs handling entities/encoding differently.
- Unicode normalization and strings with equivalent characters.
- Quotes and URL components after decoding.
- Sanitizer/encoder library version upgrades.
- Data passing through multiple encode/decode layers.
- Parameters that are `null`, empty, overlong, or abnormal relative to the contract.

Combine unit tests, property-based tests where appropriate, scanners, and reviews by **sink context**, rather than just a list of a few malicious strings.

## 16. Java Design and Review Checklist

1. Does **every input** have an explicit contract for type, size, format, business constraints, and access rights?
2. Which **trust boundary** introduces the data? Could data retrieved from a database/cache contain user content?
3. Is input **decoded/normalized multiple times** or compared across two different forms?
4. Into **which parser** does output go: HTML, attribute, URL, SQL, JS, shell, path, or log?
5. Are **APIs separating data from syntax** used whenever possible instead of manual string concatenation?
6. If rich HTML is required, does the sanitizer have an **explicit allowlist and policy**?
7. If there is a method named `sanitize` or `escape`, what evidence shows it is safe for the **exact sink**?
8. Are **nullness, aliasing, method summaries, and taint propagation** handled across relevant libraries?
9. Do tests verify behavior **after the final parser**, including edge cases, not just strings before encoding?
10. Does CI scan all modules, with correct dependencies, complete models, and no timeouts/skips?

A "possible injection" alert must be analyzed by **data path and usage context**. "Already validated" suffices only when that validation itself **proves the conditions needed by the sink**; in most cases, sink APIs or encoders are still required.

## 17. Practice Exercises with Answers

### Exercise A — Distinguishing the Three Operations

An endpoint receives `displayName = "An & Bình"` and displays it inside a `<p>` tag.

**Question:** How do validation and HTML encoding solve two different problems? Should `An &amp; Bình` be stored in the database?

**Answer:** Validation decides whether the name meets product rules (length, characters). HTML encoding ensures `&` is interpreted as **text** when output into HTML text. There is no need to store HTML-encoded data as the general storage form; store the canonical business representation and encode at the sink.

### Exercise B — SQL Injection and Names with Quotes

~~~java
String sql = "SELECT id FROM users WHERE name = '" + name + "'";
~~~

**Question:** Is banning all single quotes in input an appropriate SQL injection solution? Write a better approach.

**Answer:** No. Single quotes are valid characters in many names. Use `PreparedStatement` with `WHERE name = ?` and `setString(1, name)`. Keep name-contract validation and authorization separate as needed.

### Exercise C — HTML Text or HTML Attribute?

The value `userInput` is used in two places:

~~~html
<p>USER_INPUT</p>
<input value="USER_INPUT">
~~~

**Question:** Should the same encoder be used for both positions?

**Answer:** Do not assume so. HTML text and HTML attribute values are different contexts; use matching encoders (e.g., `Encode.forHtml` and `Encode.forHtmlAttribute`), keep attribute names fixed, and enclose attribute values in quotes.

### Exercise D — When Is a Sanitizer Needed?

One page displays comments only as **plain text**. Another page lets users use `strong` and `em`.

**Answer:** The plain-text page should use text nodes or HTML output encoding. The rich-text page needs an **allowlist-based HTML sanitizer** to retain only a permitted set of HTML structures. A rich-HTML sanitizer is not automatically safe for embedding into scripts/SQL.

### Exercise E — Validation and SSRF

A feature takes a user-entered URL and makes an HTTP call from the server. The developer checks that the URL starts with `https://`.

**Question:** Is this safe enough?

**Answer:** Not yet. You need host/port policies, internal DNS/IP handling, redirect handling, and network access controls. A valid scheme does not mean a safe destination. URL component encoding does not replace outbound address controls.

### Exercise F — Data Passed Through a Formatter

~~~java
String text = vendorFormatter.format(requestValue);
renderHtml(text);
~~~

**Question:** Can a taint tool mark `format()` as a general sanitizer solely because of its name?

**Answer:** No. You must know the contract and implementation, `renderHtml`'s parser, and the exact context. If unknown, retain the possibility of taint propagating through the return or flag a missing model.

### Exercise G — Path Traversal

~~~java
Path file = root.resolve(userSuppliedName).normalize();
~~~

**Question:** Does `normalize()` prevent all access outside `root`?

**Answer:** Not yet. You must still check containment against `root`, control symlinks and races, permissions, and filenames. A strong solution is usually **mapping ID → server-generated filename**, rather than accepting arbitrary paths.

### Exercise H — Statement-Order Taint

~~~java
String sql = requestSql;
sql = "SELECT id FROM public_items";
statement.executeQuery(sql);
~~~

**Question:** Is there a data flow from `requestSql` to the sink in this snippet? What if the two assignments are swapped?

**Answer:** In the first snippet, `sql` is overwritten with a constant before the sink; under sequential semantics with no intervening side effects, no dependence on `requestSql` remains. If swapped, the sink can receive the untrusted input itself. **Flow-sensitive** analysis distinguishes the two cases.

### Exercise I — "0 Warnings" in CI

A report shows 0 findings, yet the scanner failed to load the external taint model for an HTTP SDK and could not analyze one module.

**Question:** Can you declare the application free of injection vulnerabilities?

**Answer:** No. The result lacks scope and data-propagation models, risking missed buggy paths. Fix the classpath/model configuration, ensure the job completes, and re-run; even then, conclusions apply only to verified rules, assumptions, and scope.

## 18. Key Takeaways

- **Validation** checks data against an **input contract**; it does not replace encoding or protective APIs at the sink.
- **Sanitization** transforms according to a **policy and permitted structures**, typically suited when preserving some rich HTML; no universal sanitizer exists for SQL/HTML/JS/shell.
- **Output encoding must match the parser context**: HTML text differs from HTML attributes, URLs, JavaScript, and CSS. Place it near the sink.
- For **SQL values**, prefer **`PreparedStatement` and parameterization** over string concatenation or manual escaping. For **DOM text**, prefer `textContent` over `innerHTML`.
- **URL/SSRF, path traversal, shell, logs, and authorization** have distinct boundaries; they cannot be solved by HTML-encoding all inputs.
- In **taint analysis**, trace **source → propagation → transform → sink**. Validation does not automatically turn data "safe" for every sink; wrong library models can cause false positives or false negatives.
- When reading alerts in the **IDE, build, and CI**, verify the path, context, framework/models, scan scope, and completion status; **0 warnings does not prove the entire program is safe**.
