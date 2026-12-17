# Catalog of Trusted Sinks and Dangerous Sinks

An application may receive untrusted data from HTTP requests, file uploads, message queues, legacy databases, webhooks, or external services. That data flows through multiple processing layers before reaching a sink: the place where the application displays, executes, stores, transmits, or interprets the data. If the sink interprets data as markup, code, commands, paths, or headers, a value intended simply as text can alter the behavior of the system.

Within the scope of SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, this lesson belongs to the **Governance and Compliance** chapter and focuses on building a catalog of trusted sinks and dangerous sinks. The catalog helps development teams know which APIs can accept untrusted data, what conditions make a sink safe, which encoding/validation/sanitization layers are mandatory, who owns them, and which tests prove the boundary holds. There is no list of "unconditionally safe" APIs: the same API can act as a trusted sink in one context yet become a dangerous sink when fed the wrong data type or used improperly.

## 1. Source, Transformation, and Sink

To build a useful catalog, trace data flow from source to sink rather than merely searching for functions with dangerous names.

- **Source:** where untrusted data enters, such as request parameters, headers, bodies, cookies, uploads, queue messages, webhooks, user-originated database records, or outputs from external processes.
- **Transformation:** steps for parsing, canonicalization, validation, authorization, sanitization, encoding, mapping, or serialization.
- **Sink:** the final API or operation consuming the data, such as DOM insertion, URL navigation, SQL execution, shell processes, file writes, log events, or HTTP responses.
- **Trust boundary:** a boundary where data changes ownership or trust level, such as from browser to server, from an external service to a queue, or from a worker to the filesystem.

Example:

~~~text
HTTP query parameter
        |
        v
Parse + canonicalize per contract
        |
        v
Validate type, range, and permissions
        |
        v
Map to logical value
        |
        v
HTML text sink via textContent
~~~

In this flow, input validation checks whether the data is valid per business rules; canonicalization produces the canonical representation; authorization verifies actor permissions; `textContent` inserts data strictly as text. No single step replaces the others.

Another flow can travel from the same source to a dangerous sink:

~~~text
HTTP query parameter
        |
        v
Concatenate into HTML string
        |
        v
innerHTML
        |
        v
Browser parses markup
~~~

If the string contains markup or event handlers, the browser interprets it as HTML structure. The exact same input can be safe when using `textContent` and dangerous when using `innerHTML`. Therefore, the catalog must document the context and usage conditions, not just API names.

## 2. Trusted Sink Does Not Mean Trusting the Data

A trusted sink is an API or processing path with semantics suited to consuming properly prepared data. Examples:

- `textContent` displays a string as plain text in the DOM.
- `PreparedStatement` binds values as SQL data, separate from SQL syntax.
- A JSON serializer produces a representation adhering to JSON grammar.
- `XMLStreamWriter.writeCharacters` creates an XML text node.
- A Process API accepting an executable and an argument array without invoking a shell.
- A structured logger writing schema-bound fields instead of arbitrary log string concatenation.

These APIs still carry conditions. `textContent` is unsuitable when the product needs to render rich HTML; `PreparedStatement` cannot bind table/column identifiers in most cases; an argument array does not prevent option injection inside the target executable; a JSON serializer does not decide which fields may be returned to clients; a structured logger does not automatically redact secrets.

A dangerous sink is an API or operation that can interpret data as higher-privilege syntax or behavior if the data is uncontrolled. Examples:

- `innerHTML` with untrusted strings.
- `eval` or `Function` with dynamic source strings.
- SQL strings concatenated from request data.
- Shell command strings built via string concatenation.
- File paths taken directly from client filenames.
- Log lines concatenated from input containing CR/LF.
- Unvalidated HTTP header values.
- XML parsers allowing external entities when processing untrusted documents.

The catalog should classify sinks by risk level and context, while documenting the required mitigations. Never mark an API as simply "safe" and allow arbitrary input to flow into it.

## 3. Structure of a Sink Catalog

A strong catalog is a living document, updated alongside code and assigned an owner. Each record should contain at minimum:

| Field | Content |
|---|---|
| Sink ID | Stable identifier to link findings, tests, and reviews. |
| Context/category | HTML, JavaScript, URL, CSS, SQL, shell, filesystem, log, HTTP, serialization, or parser. |
| API/operation | Specific API name, method, wrapper, or call site. |
| Trust classification | Trusted with conditions, dangerous, prohibited, or approved exception. |
| Accepted data type | Text, URL component, enum, numeric value, sanitized HTML, logical identifier, or binary stream. |
| Required controls | Validation, canonicalization, authorization, sanitizer, context encoder, allowlist, parameterization, limits. |
| Forbidden usage | Disallowed input types or calling patterns. |
| Source paths | Sources capable of reaching the sink. |
| Owner | Responsible team and individual. |
| Evidence | Code reference, test ID, static analysis rule, or review record. |
| Review status | Pending, approved, exception, deprecated, or remediation required. |
| Last reviewed / next review | Review date and scheduled re-evaluation date. |

Do not include real secrets, live payloads, or personal data in the catalog. Use field names, schemas, source code references, and synthetic test fixtures. The catalog must be specific enough for reviewers to know where to look and which conditions to verify.

## 4. Sink Catalog for HTML and DOM

HTML/DOM sinks must be classified according to how browsers interpret the data:

| API/sink | Default classification | Conditions or alternatives |
|---|---|---|
| textContent | Trusted for text | Use when displaying text; does not render markup. |
| innerText | Trusted for text display | Has layout/style semantics; consider reflow cost. |
| createTextNode | Trusted for text | Creates a text node to attach via DOM APIs. |
| setAttribute with safe static attribute | Conditional | Attribute name must be code-controlled; value needs semantic validation. |
| setAttribute("href", value) | Conditional/dangerous if arbitrary URL | Parse and allowlist scheme/origin before assigning; block `javascript:` or out-of-policy destinations. |
| setAttribute("src", value) | Conditional | Validate URL/source and allowed resource type. |
| innerHTML | Dangerous | Use only with output from a dedicated allowlist HTML sanitizer, or replace with DOM APIs/`textContent`. |
| outerHTML | Dangerous | Alters node structure; use safe DOM construction. |
| insertAdjacentHTML | Dangerous | Carries the same HTML parsing risks as `innerHTML`. |
| document.write / writeln | Dangerous | Avoid; use DOM APIs. |
| Range.createContextualFragment | Dangerous | Parser accepts HTML string; use only with controlled/sanitized markup. |
| DOMParser.parseFromString with text/html | Conditional/dangerous | Parses uncleaned HTML; do not insert untrusted nodes into live DOM. |
| jQuery html(), append(string) | Dangerous with strings | Use `text()`, `createElement`, or sanitized nodes. |
| Template raw/unescaped expression | Dangerous with untrusted data | Use auto-escaping; raw HTML must only accept sanitized content with verified provenance. |

### 4.1. Example of a Trusted DOM Sink

~~~js
const message = response.displayMessage;
const target = document.querySelector("#status");

target.textContent = message;
~~~

The value is rendered strictly as text. If business requirements demand rich text formatting, do not switch directly to `innerHTML`; use a parser-based sanitizer with tag/attribute/URL allowlists and route the result through a reviewed abstraction.

### 4.2. Attribute APIs Are Not Automatically Safe

`setAttribute` is a DOM API, yet its safety depends on the attribute:

- `title`, `aria-label`, or `data-*` may be appropriate for bounded text values.
- `href` and `src` carry URL semantics; URL validation is required.
- `style` carries CSS semantics; never assign raw user CSS.
- `onclick` and other `on*` attributes are event handlers; never assign dynamic code.
- `srcdoc` contains HTML; requires proper sanitization/isolation or should be avoided.

Do not classify `setAttribute` broadly as trusted. The catalog must specify both attribute names and validation rules. Use `addEventListener` with application-controlled functions instead of event handler strings.

## 5. JavaScript Execution Sinks

Sinks that accept or construct JavaScript source code must be treated as dangerous:

| API/sink | Classification | Handling |
|---|---|---|
| eval(string) | Prohibited for untrusted data | Use a data format parser or fixed logic. |
| new Function(string) | Prohibited for untrusted data | Do not build code from input; use predefined functions. |
| setTimeout(string, delay) | Dangerous | Pass a function reference, never a string source. |
| setInterval(string, delay) | Dangerous | Pass a fixed callback function. |
| Dynamically generated inline script text | Dangerous | Use external modules/static scripts; pass data via JSON/APIs. |
| Event handler attributes like onclick | Dangerous | Use `addEventListener` with code-managed handlers. |
| Dynamic script.src | Conditional/dangerous | URL from logical allowlist, CSP, and appropriate integrity/provenance. |
| Dynamic import(path) | Conditional/dangerous | Map logical module keys to fixed import paths; never use request paths. |
| Worker constructor with dynamic URL | Conditional | Code-managed script URL, CSP `worker-src`, and origin policy. |

Example:

~~~js
// Dangerous: input becomes JavaScript source.
eval(requestValue);

// Trusted pattern: data is passed as an argument to a fixed function.
function renderStatus(value) {
  document.querySelector("#status").textContent = value;
}
renderStatus(requestValue);
~~~

CSP can block certain inline/eval behaviors when properly configured, but it does not make `eval` safe. Never use CSP as an excuse to retain code execution sinks that receive input. If a feature genuinely requires user-defined expressions, use a restricted expression language, parser, and sandboxed/least-privilege interpreter; do not use JavaScript `eval`.

## 6. URL, Navigation, and Network Sinks

URLs can be used by browsers to navigate, load resources, or exfiltrate data; backends can use URLs to fetch resources. Distinguish carefully:

| Sink | Risk | Required controls |
|---|---|---|
| location.href / assign / replace | Open redirect, `javascript:` scheme, or navigation to spoofing sites | Parse URL; allowlist scheme/origin/path; prefer relative paths for internal redirects. |
| window.open | Phishing, tabnabbing, or dangerous schemes | Validate target; use `noopener`/`noreferrer` when applicable; never accept arbitrary URLs. |
| anchor.href | Spoofed links or unsafe schemes | Validate URL semantics; apply HTML attribute encoding when rendering markup. |
| iframe.src | Loading external content and expanding trust boundaries | Origin allowlist, sandbox, frame policies, and `postMessage` validation. |
| script.src | Executing code from loaded sources | Inventory, version pinning, SRI where applicable, CSP, and ownership. |
| fetch / XMLHttpRequest | Sending data to external endpoints or backend-equivalent SSRF | Endpoint/origin allowlist, authorization, CSRF/credential policies, and egress controls. |
| Server-side HTTP client | SSRF, redirects to internal networks, or reading sensitive resources | Parse URL, allowlist scheme/host/port, DNS/IP validation, redirect policies, and egress restrictions. |
| URL builder with query components | Parameter injection if concatenated | Use URI builder and encode individual components; host/base path managed by code. |

### 6.1. URL Validation Is Not URL Encoding

Encoding a component protects the syntax of that part of the URL. It does not verify whether the URL is permitted for navigation or fetching. For example, properly encoding `javascript:alert(1)` does not make that scheme valid for `href`.

A URL policy must specify:

- Allowed schemes, typically only `https` and possibly `http` in specific environments.
- Exact hosts/origins, including ports if necessary.
- Whether relative URLs are permitted.
- Whether userinfo, fragments, or query parameters are allowed.
- How redirect chains are inspected.
- Which DNS resolutions and IP ranges are allowed for server-side fetches.
- Whether loopback, link-local, private networks, and metadata endpoints are blocked per the threat model.

Do not use `substring` or `startsWith` to validate hosts. Parse URLs using a standard library, compare canonical origins/hosts against policy, and inspect redirects at every hop if the backend follows redirects.

## 7. CSS Sinks

CSS has its own parser and grammar. A value may sit inside a CSS string, property value, selector, stylesheet, or URL. Do not treat a CSS string encoder as universal protection:

| Sink | Classification | Conditions |
|---|---|---|
| element.classList.add with fixed class | Trusted with allowlist | Use only class names from an enum/map. |
| element.style.color = value | Conditional | Parse color against allowlist or strict format/range. |
| element.style.setProperty(property, value) | Conditional | Property name and value must be controlled independently. |
| element.style.cssText = string | Dangerous | Never accept CSS declaration strings from input. |
| style element textContent | Dangerous/conditional | CSS source has its own grammar; avoid dynamic stylesheets. |
| CSS selector built from input | Dangerous | Use selector APIs with proper escaping or logical key mapping; do not concatenate arbitrary selectors. |
| CSS url(...) from input | Dangerous | Validate URL and enforce scheme/origin; ideally use server-mapped asset IDs. |

If only theme switching is needed, accept keys like `light`/`dark`/`high-contrast` and map them to fixed classes. If numeric dimensions are needed, parse to numbers, bound the range, and append a code-determined unit. Never accept raw style strings.

## 8. Database Sinks

SQL sinks must distinguish values, identifiers, keywords, and expressions:

| API/operation | Classification | Required controls |
|---|---|---|
| PreparedStatement bind parameter | Trusted for values | Bind all values; validation and authorization are still required. |
| ORM parameter binding | Trusted for values | Verify the API actually binds rather than injecting raw fragments. |
| Query builder composable identifier | Conditional | Select logical keys via allowlist before quoting identifiers. |
| Statement.execute with concatenated SQL | Dangerous | Replace with prepared statements or bound query builders. |
| ORM raw query / literal fragment | Dangerous | Do not interpolate input; review query sources and bind values. |
| Dynamic ORDER BY/column/table | Conditional/dangerous | Allowlist logical keys to fixed identifiers/keywords. |
| Stored procedure accepting dynamic SQL | Conditional/dangerous | Parameterize values; allowlist identifiers; review permissions and execution context. |

Prepared statements generally cannot bind table or column names. If column sorting is needed, accept an API key like `createdAt` and map it to a fixed identifier; never accept literal SQL names. Identifier quoting protects syntax but does not determine whether the actor is authorized to access that column or table.

### 8.1. Trusted SQL Value Binding

~~~java
String sql = "SELECT id, display_name FROM app_user WHERE tenant_id = ? AND id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, tenantId);
    statement.setLong(2, userId);
    try (ResultSet result = statement.executeQuery()) {
        // Map allowed return fields.
    }
}
~~~

The query structure is fixed, and values are bound separately. You must still check tenant authorization and select only needed columns. Do not return full entities or rows if the caller lacks permission to view every field.

## 9. Shell and Process Execution Sinks

| API/operation | Classification | Required controls |
|---|---|---|
| Process API with fixed executable and argument array, shell disabled | Trusted with conditions | Allowlist executables/options; validate semantics; path/cwd/env/permissions/timeout/output limits. |
| Java ProcessBuilder with List<String> | Trusted with conditions | Do not pass command strings through a shell; control each argument. |
| Python subprocess with list and shell=False | Trusted with conditions | Keep shell disabled; allowlist executables and options. |
| Node spawn/execFile with array and shell:false | Trusted with conditions | Fixed executable, argument mapping, option injection defenses. |
| exec(commandString), shell=True, or cmd /c with dynamic input | Dangerous | Eliminate; replace with argument arrays or dedicated APIs. |
| Shell script generated from input | Prohibited for untrusted data | Fixed scripts; pass data via stdin or structured file formats. |

Argument arrays prevent the shell from interpreting characters within arguments, yet the target program may still treat an argument starting with a dash as an option. Use the `--` delimiter if supported by the tool, server-generated filenames, logical option mapping, and least privilege. Do not place secrets in command-line arguments since they can leak via process listings or telemetry.

## 10. Filesystem and Upload Sinks

File sinks can overwrite files, read outside workspaces, or serve active content from the application's origin:

| Sink/operation | Classification | Required controls |
|---|---|---|
| Storage API with server-generated object ID | Trusted with conditions | Authorization, tenant scope, quotas, and object lifecycle. |
| Path resolve under fixed root | Conditional | Canonical path containment, symlink/reparse handling, and race-resistant open. |
| File write with raw client filename | Dangerous | Generate a new storage key; filename is only validated display metadata. |
| Path concatenation from request | Dangerous | Do not concatenate raw paths; use server-side mapping. |
| Archive extract | Dangerous | Block path traversal, absolute paths, symlink escapes, and enforce entry count/size/depth limits. |
| File download | Conditional | Authorization, `Content-Type`, `Content-Disposition`, `nosniff`, and origin policy. |
| Inline rendering of HTML/SVG uploads | Dangerous | Sanitization/origin isolation/sandboxing or forcing attachment per use case. |
| Temporary file | Conditional | Dedicated directory, minimal permissions, randomized names, cleanup, and quotas. |

Never use user-supplied filenames directly as paths. Store original filenames as bounded metadata; generate random storage keys and map them in the database. When reading/writing, resolve the object ID only after checking permissions. Verify containment and symlinks at file open time, rather than relying solely on prior string normalization.

## 11. Log, Telemetry, and Audit Sinks

Logs are an output sink vulnerable to log injection or data leakage:

| Sink/operation | Classification | Required controls |
|---|---|---|
| Structured logger with event schema allowlist | Trusted with conditions | Redact secrets before the sink; bound fields and lengths. |
| String concatenation into log lines | Dangerous | Avoid; prevent CR/LF/control characters and log forging. |
| Logging raw requests/responses/exceptions | Dangerous | Log only selected metadata; restricted diagnostics require dedicated policies. |
| Metric labels from user input | Dangerous | Bounded enums/cardinality; never use raw IDs, emails, or paths. |
| Append-only audit events | Trusted with conditions | Actor/action/target/outcome, integrity, authorization, and retention. |
| Trace baggage/attributes | Conditional | Field allowlist; do not put tokens/PII into spans or baggage. |

Structured logging does not automatically redact data. A JSON field can still contain a password or token; JSON escaping only preserves valid syntax. Do not log full exception objects if their messages or stack traces can contain queries, URLs, paths, or sensitive data.

## 12. HTTP Response, Header, and Serialization Sinks

| Sink/operation | Classification | Required controls |
|---|---|---|
| JSON serializer from response DTO allowlist | Trusted with conditions | Proper `Content-Type`; authorization and field exposure review. |
| XML serializer/marshaller | Trusted with conditions | XML grammar; parser/serializer configs; no manual markup concatenation. |
| String concatenation building JSON/XML | Dangerous | Use standard serializers/marshallers. |
| Response header API with validated values | Conditional | Header grammar, CR/LF rejection, and header name allowlist. |
| Header values concatenated from requests | Dangerous | Reject raw input; use framework APIs and validation. |
| Content-Type selected from server-side representation | Trusted | Media type per endpoint contract. |
| Content-Type derived from filename or client header in responses | Dangerous | Determine from server-side content detection/policy and contract. |
| Error responses with generic codes/messages | Trusted with conditions | Do not expose stack traces, paths, SQL, or secrets. |

A response serializer does not replace a response DTO allowlist. If an entity has `internalToken`, `passwordHash`, or `administrativeFlag` fields, serializing it directly can expose them even though the JSON syntax is completely valid.

HTTP header values must conform to the grammar of the specific header. Never use an HTML encoder for headers. Reject CR/LF and invalid control characters; do not concatenate user data into `Location`, `Set-Cookie`, `Content-Disposition`, or custom headers without semantic validation.

## 13. Deserialization, Template, and Parser Sinks

Some sinks do not produce direct output yet interpret data in ways that can trigger code execution or resource access:

| API/operation | Classification | Required controls |
|---|---|---|
| JSON parser with schema/DTO and limits | Trusted with conditions | Strict type/unknown-field policies, depth/size limits, and no mass assignment. |
| Hardened XML parser | Trusted with conditions | Disable DTDs/external entities/XInclude, enable secure processing, and apply resource limits. |
| Java native ObjectInputStream on untrusted data | Dangerous/prohibited | Avoid native object deserialization; use schema-based data formats and type allowlists if unavoidable. |
| YAML loader in safe mode | Conditional | Use safe loader, schema/type allowlists, and alias/depth/size limits. |
| Auto-escaped template engine | Trusted with conditions | Use in the right context and never enable raw/unescaped mode for untrusted input. |
| Template raw HTML insertion | Dangerous | Accept only sanitized HTML from a managed pipeline. |
| Regular expressions with user-created patterns | Dangerous | Restricted allowlists/DSLs, timeouts, or engines resistant to catastrophic backtracking. |

JSON parsing that is safe against code execution does not mean objects may be mass-assigned into domain entities. Parse into explicit DTOs, validate, authorize, and map fields via an allowlist. For XML, parsers must be hardened before handling untrusted documents. For templates, auto-escaping depends on the engine and syntax; raw mode must be treated as a dangerous sink.

## 14. Summary Table of Trusted and Dangerous Sinks

The following summary table serves as a starting point for reviews. "Trusted with conditions" always requires the conditions documented in the catalog and corresponding tests:

| Context | Trusted sink/pattern | Dangerous sink/pattern |
|---|---|---|
| HTML text | `textContent`, `createTextNode`, template auto-escape | `innerHTML`, `outerHTML`, `document.write` |
| HTML rich content | Parser-based sanitizer + allowlist + reviewed sink | Raw user HTML, homegrown regex sanitizers |
| DOM attribute | Safe static attribute, validated value | Event handlers, `srcdoc`, input-driven attribute names |
| JavaScript | Fixed functions, data passed via JSON/text | `eval`, `Function`, string timers, inline handlers |
| Script loading | Static pinned sources, SRI/CSP per policy | Dynamic script URLs from requests or uncontrolled remote configs |
| URL/navigation | URI builders, parsed URL allowlists | Raw redirect URLs, `javascript:` scheme, arbitrary server fetches |
| CSS | Class enums, typed/allowlisted property values | `cssText`, raw stylesheets, input-driven selectors |
| SQL | `PreparedStatement` bound values; identifier allowlists | SQL concatenation, raw query fragments |
| Shell | Fixed executable + argument array + shell disabled | Command strings, `shell=True` with dynamic input |
| Filesystem | Server-generated storage keys, contained paths | Raw filename/path concatenation, unsafe archive extraction |
| Logging | Structured event allowlists + redaction | Raw payloads, string-concatenated log lines |
| HTTP response | Serializers + DTO allowlists + correct `Content-Type` | Manual JSON/XML concatenation, unvalidated headers |
| XML parsing | Hardened parsers with external access disabled | Parsers allowing unnecessary external entities/DTDs |
| Deserialization | Schema-bound data parsers with limits | Native object deserialization from untrusted sources |

Do not copy this table as a universal API allowlist across all languages. Function names, defaults, and behaviors vary by framework and version. An organization's catalog must point to the exact APIs in use, library versions, and verifying tests.

## 15. How to Build a Catalog from Code

An inventory process can begin with static searches followed by manual verification:

1. Search for common sink APIs across frontend and backend code.
2. Locate internal wrappers such as `renderHtml`, `runCommand`, `executeQuery`, `writeUpload`, and `logRequest`.
3. Trace data flows from requests, queues, files, or databases to call sites.
4. Identify the actual context and data type at the moment the sink receives it.
5. Check transformations before the sink: validation, authorization, canonicalization, sanitizers, encoders, or parameter binding.
6. Verify whether wrappers can be bypassed or have dangerous overloads.
7. Attach test IDs and owners to each record.
8. Classify findings: compliant, needs review, prohibited, or approved exception.
9. Update the catalog whenever adding new frameworks, dependencies, or sinks.

Example search patterns may include `innerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `Function`, `exec`, `queryRaw`, `createStatement`, `ProcessBuilder`, `shell`, `FileOutputStream`, `Paths.get`, logger calls, response header APIs, and XML parser factories. Searching only identifies candidates; you cannot conclude a call site is safe or dangerous based solely on the API name.

Static analysis can help track source-to-sink flows, detect unhandled taint, or block prohibited APIs. However, rules must align with internal frameworks and wrappers. False positives should be resolved via reviewed annotations/abstractions, not by disabling entire rules.

## 16. Safe Wrappers and Internal APIs

Creating wrappers can make the safe path easier to use:

- `renderPlainText(element, value)` always uses `textContent`.
- `buildAllowedRedirect(logicalTarget)` only maps predefined internal routes.
- `queryRecords(sqlTemplate, values)` uses parameter binding and refuses raw value fragments.
- `runApprovedTool(toolKey, args)` maps `toolKey` to fixed executables and validates argument schemas.
- `writeUserUpload(objectId, stream)` resolves storage locations from server-side metadata.
- `logSecurityEvent(eventType, fields)` enforces schema allowlists and redaction.

Wrappers must never mask risks or become generic raw-string APIs. For example, `runCommand(commandString)` merely renames a dangerous sink without making it safe. Wrappers require typed APIs, clear input contracts, least privilege, and tests. Do not provide escape hatches like `rawHtml`, `rawSql`, or `shellFragment` to general business logic.

## 17. Managing Exceptions and Risk Acceptance

Certain use cases may require sinks inherently classified as dangerous, such as rich HTML editors, template engines, or expression evaluators. When elimination is impossible:

1. Document the business purpose and why no safer alternative exists.
2. Identify sources, actors, tenants, data classifications, and the threat model.
3. Restrict contexts, routes, permissions, and usage durations.
4. Assign a technical owner and an authorized risk owner.
5. Document specific mitigations, such as sanitizers, sandboxes, allowlists, resource limits, or isolated origins.
6. Create mandatory tests and regression gates.
7. Set an exception expiration date and review schedule.
8. Revoke the exception when the feature is retired or mitigations no longer hold.

Do not grant indefinite exceptions simply because legacy code has existed for a long time. Do not record raw payloads or sensitive data in exception records. Risk acceptance does not replace vulnerability remediation obligations under policy and must not be used to bypass security invariants.

## 18. Testing the Catalog and Source-to-Sink Flows

Every trusted sink needs tests proving its safety conditions. Every dangerous sink needs tests or static rules proving untrusted input cannot reach it along unapproved paths:

| Context | Test/control | Expected result |
|---|---|---|
| HTML text | Input with markup and event-like text flowing into `textContent` | DOM contains only text nodes; no elements or handlers created. |
| HTML rich content | Out-of-policy fixtures passed through sanitizer | Final DOM contains no out-of-policy tags, attributes, or URLs. |
| DOM attribute | Unexpected URL schemes and event attributes | URLs rejected; no event handlers created. |
| JavaScript | Scan for `eval`/`Function`/string timers; test inputs on data paths | No code execution from input; data passed strictly as values. |
| Script loading | Dynamic URLs outside allowlist or SRI mismatches | Out-of-policy scripts not loaded; integrity mismatches blocked by browser. |
| URL | Open redirects, host lookalikes, scheme-relative URLs, redirect chains | Only permitted destinations accepted. |
| CSS | Values with declaration separators or URLs | Only allowed classes/typed values accepted; no extra declarations injected. |
| SQL | Inputs with quotes/comments and unexpected identifiers | Values bound; out-of-allowlist identifiers rejected. |
| Shell | Arguments with metacharacters and option-like filenames | No shell interpretation; disallowed options rejected. |
| Filesystem | Traversal, symlink escapes, absolute paths, and archive entries | No reads or writes outside the workspace. |
| Log | CR/LF, token markers, and oversized payloads | No log forging; secrets redacted; fields bounded. |
| HTTP header | CR/LF and malformed grammar values | Requests rejected or headers suppressed; no response splitting. |
| JSON/XML | Unknown fields, duplicate keys, XXE, and deep nesting | Schema/parser policies enforced; no external access or resource exhaustion. |
| Governance | New sinks lacking owners, tests, or catalog records | CI/reviews require classification prior to merge. |

Testing must go beyond comparing output strings. For browser sinks, verify the resulting DOM and network behavior; for SQL, inspect query structures and data access; for shells, check argument vectors/process configs in helper tests; for filesystems, verify files cannot escape the workspace; for logs, check for secret markers after formatters/collectors run.

## 19. Governance in the Development Lifecycle

The catalog must integrate with software change processes:

- **Design review:** architects identify new sources/sinks and required controls.
- **Pull request:** developers update the catalog when adding sinks, wrappers, or dependencies with new semantics.
- **CI:** static analysis, forbidden API rules, unit/integration tests, and dependency checks.
- **Release review:** verify active exceptions remain valid, tests pass, and owners are assigned.
- **Runtime monitoring:** track CSP violations, validation failures, blocked URLs, command failures, and log redaction events per policy.
- **Periodic review:** audit unused sinks, dependency updates, expired exceptions, and open findings.
- **Incident response:** update the catalog whenever new source-to-sink paths or control bypasses are discovered.

Establish clear completion criteria: no unclassified new dangerous sinks; conditional trusted sinks must have tests; exceptions must have owners and expirations; severe findings must have remediation plans or valid risk acceptance. Do not turn the catalog into a document updated only right before audits.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Labeling an API unconditionally safe | Call sites may misuse it in wrong contexts or with wrong data types. | Document conditions and accepted data types. |
| Listing only dangerous functions without tracing data flow | Misses wrappers and indirect sources like queues/databases. | Trace source-to-sink flows and trust boundaries. |
| Assuming validation replaces encoding | Valid data can still break parser contexts. | Encode/sanitize specifically for the sink. |
| Assuming encoders replace authorization | Unauthorized actors can still view or access data. | Enforce authorization independently. |
| Assuming prepared statements bind identifiers | Dynamic table/column names can still be concatenated. | Allowlist identifiers and bind values separately. |
| Assuming argument arrays stop all command abuse | Executables still allow option injection or overly broad permissions. | Allowlist options, paths, cwd, env, and privileges. |
| Assuming `setAttribute` is always safe | `href`/`src`/`style`/event attributes have distinct semantics. | Classify by attribute name and value policy. |
| Redacting only at the log viewer | Secrets are already transmitted to storage/collectors. | Redact before the first sink. |
| Exceptions without expiration dates | Dangerous sinks turn into permanent security debt. | Assign owners, mitigations, tests, and expiration dates. |
| Disabling static analysis due to false positives | New dangerous sinks go undetected. | Improve rules/wrappers and review suppressions per finding. |

## 21. Sink Catalog Creation and Review Checklist

1. Does the catalog cover HTML/DOM, JavaScript, URL, CSS, SQL, shell, filesystem, log, HTTP, and serialization/parsers?
2. Does each sink specify exact APIs/call sites, contexts, and accepted data types?
3. Do source-to-sink flows include requests, uploads, queues, webhooks, databases, and dependency outputs?
4. Do trusted sinks document safety conditions, limits, and API misuses to avoid?
5. Do dangerous sinks have remediation plans, forbidden API rules, or managed exceptions?
6. Are validation, canonicalization, authorization, sanitization, and output encoding clearly distinguished?
7. Do tests verify final behavior at the DOM, database, process, filesystem, log, or HTTP response level?
8. Do internal wrappers enforce typed contracts without accepting generic raw fragments?
9. Does every record have an owner, evidence, review date, and status?
10. Do exceptions have risk owners, mitigations, tests, and expirations?
11. Does CI detect new sinks or call sites bypassing wrappers?
12. Is the catalog updated when upgrading frameworks, parsers, ORMs, process APIs, or logging libraries?
13. Is there a workflow for handling findings and incidents when new source-to-sink paths emerge?

A catalog of trusted sinks and dangerous sinks turns untrusted data handling rules into reviewable, testable controls. Explicitly record sources, contexts, APIs, safety conditions, owners, and evidence for every sink. Trusted sinks are only trustworthy when given the right data types under the right conditions; dangerous sinks must be eliminated, wrapped in controlled abstractions, or granted time-bound exceptions. Maintain the catalog alongside code, CI, and incident processes so framework or dependency updates never silently reopen injection paths.
