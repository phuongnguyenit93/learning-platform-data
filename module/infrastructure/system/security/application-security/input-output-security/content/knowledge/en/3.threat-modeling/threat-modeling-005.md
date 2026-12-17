# Attackers Exploiting Differences Between Parsing Layers

This lesson falls within `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, in the **Threat Modeling** chapter. This scope focuses on designing controls for untrusted data entering and leaving an application: distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts; preventing injection and XSS; handling dangerous files; and limiting leaks through logs, APIs, and shells.

An application typically has multiple components reading or interpreting the same piece of data: CDNs, reverse proxies, API gateways, WAFs, web servers, frameworks, middleware, routers, business libraries, databases, filesystems, and browsers. Each component may apply different parsing, decoding, normalization, or duplicate-value handling rules. **Attackers exploit a parser differential when the same input is interpreted by two layers as two different structures or values.** When the inspecting layer sees one meaning while the executing layer acts on another meaning, security controls can be bypassed.

The core issue is consistency throughout the data flow. Validation at a gateway only holds meaning if downstream services share the same understanding of message boundaries, paths, headers, encodings, and body structures. Canonicalization must follow a single unified rule; data must then be validated and passed to sinks via safe APIs. Parser differentials cannot be solved by adding a single regex or a generic escape function.

## 1. Modeling Parsing Layers and Trust Boundaries

A parser turns a byte sequence or text into a meaningful structure: an HTTP request into method, path, headers, and body; a URL into scheme, host, path, and query; JSON into objects; multipart into fields and files; HTML into a DOM; a path into a filesystem object. Parsers also dictate how malformed inputs, encoded characters, duplicate fields, and delimiters are handled.

A web request flow can traverse many layers:

```mermaid
flowchart TD
    A[Untrusted client] --> B[CDN / Load balancer]
    B --> C[Reverse proxy / WAF]
    C --> D[Web server / HTTP parser]
    D --> E[Framework / Middleware]
    E --> F[Router / Input validation]
    F --> G[Business logic]
    G --> H[Database / Filesystem / Process]
    G --> I[Serializer / Template]
    I --> J[Browser or API client]
```

Every arrow is a boundary that must be understood. A request may be parsed at a proxy and reconstructed into a different request when forwarded. A body may be decompressed, decoded, or type-converted before reaching the framework. A path may be decoded by the router and normalized again by the filesystem. Sanitized HTML may be re-parsed by the browser. Therefore, the threat model must document all participating parsers, not just the final endpoint.

For each layer, determine:

- Is the input raw bytes, a decoded string, a parsed object, or canonicalized data?
- Which parser determines boundaries and structure? What version and configuration are running?
- What are the rules for duplicate values, whitespace, malformed characters, encoding, and missing fields?
- Does the next layer receive the verbatim input or a newly reconstructed representation?
- Which component performs security checks, and which component executes the final action?
- When two layers disagree, does the system reject, pick one value, merge values, or continue processing?

Never assume different libraries behave identically simply because they all support HTTP, URLs, JSON, or HTML. Verify behavior via documentation, configuration, and integration tests.

## 2. Why Parser Differences Create Vulnerabilities

A security control usually has two parts: the **decision** (e.g., whether a request is allowed to proceed) and the **action** (e.g., which route is invoked, which resource is read, which command runs). A parser differential arises when these two parts do not rely on the exact same interpretation.

General example: a WAF analyzes a path under rule A and concludes it points to an ordinary resource. The backend framework decodes or normalizes further under rule B and concludes the path points to a sensitive area. The WAF checked a different value than the one the application used. Similarly, a proxy and backend may disagree on where an HTTP request ends; a gateway and an application may select two different values when a header appears multiple times.

Conditions that increase risk include:

1. **Repeated parsing:** data is decoded or re-parsed across multiple layers, each applying different rules.
2. **Multiple parsers for the same data:** WAF, proxy, framework, and application independently interpret the request instead of sharing one verified structure.
3. **Ambiguous input:** duplicate fields, conflicting delimiters, unusual whitespace, invalid encodings, or malformed structures that are still accepted.
4. **Protocol translation:** a layer converting HTTP/2 to HTTP/1.1, or decompressing and rebuilding bodies, introduces new interpretations.
5. **Checking and using two different representations:** validation uses the pre-normalization string, whereas filesystem, router, or browser operations use the post-normalization value.
6. **Inconsistent error handling:** one layer rejects malformed data while another repairs or attempts recovery to keep processing.

The defensive objective is to eliminate ambiguity, maintain a single canonical representation throughout, and ensure every check runs on the exact value the executing component will use.

## 3. Common Parser Differential Scenarios

### HTTP Request Smuggling: Proxy and Backend Disagree on Request Boundaries

HTTP/1.1 requires precisely identifying which bytes belong to headers and which belong to each request's body. If a reverse proxy and a backend interpret body-length directives differently, they may disagree on where a request ends. This desynchronization is commonly called **HTTP request smuggling**. When a connection is reused, bytes treated by one layer as leftover or trailing data can be interpreted by another layer as a separate request.

A classic source of risk is conflicting framing information—for example, a request carrying both a content-length directive and a chunked transfer directive in ways handled inconsistently across layers. Proxies, WAFs, and backends may differ in precedence rules, validity checks, or how headers are stripped upon forwarding. Differences in duplicate headers, whitespace, malformed header lines, and translation between HTTP/2 and HTTP/1.1 must also be examined.

Consequences can include mismatched requests, access controls applied to a different request than the one executed by the backend, or one user's data affecting processing on a shared connection. This is a protocol and proxy boundary risk; validating a JSON field inside a controller will not address it.

Defensive controls:

- Use up-to-date proxies, web servers, and frameworks adhering to the same specification version and HTTP configuration.
- Reject requests with ambiguous framing, conflicting framing headers, disallowed duplicate values, or malformed syntax; close connections when necessary to avoid reusing desynchronized state.
- At the gateway, normalize and reconstruct requests following an explicit pipeline; strip hop-by-hop headers properly and never forward superseded framing directives.
- Align proxy and backend configuration for accepting HTTP/1.1, HTTP/2, and protocol downgrades. Test both paths through the gateway and internal connections.
- Never rely solely on a WAF to compensate for a backend parser with divergent or unsafe behavior.

### URLs and Paths: Repeated Decoding or Normalization

URLs consist of multiple components with distinct encoding rules. A proxy may inspect a path in percent-encoded form, the router decodes the path, middleware decodes again, and the filesystem library normalizes separators and path segments. If layers disagree on decode count and normalization order, a string can pass checks in one form while carrying a different meaning downstream.

Example of a flawed flow: a filter checks the raw string for forbidden path segments; the router percent-decodes after the filter runs; another middleware decodes again; the filesystem resolves the transformed path. The checked value is no longer the value being opened.

Defensive controls:

- Use one well-defined URL parser at the ingestion boundary; avoid splitting URLs manually with `split`, regexes, or ad-hoc string replacements.
- Designate which layer is responsible for decoding each component. Never decode repeatedly and never let a layer silently re-interpret a string already handled by an earlier parser.
- Canonicalize paths using filesystem APIs appropriate to the deployment OS; then verify the final path resides inside the allowed root directory.
- Enforce authorization on the resolved resource, not merely the pre-normalized URL string.
- Account for symlinks and race conditions: checking a path string before opening a file is insufficient if directory structures can change between operations.

For user-supplied redirect URLs, parse into components, validate scheme and host/origin against an allowlist, and only then use them. Percent-encoding does not prevent open redirects or disallowed URL protocols.

### Duplicate Headers and Divergent Value Selection Rules

Some headers may be sent multiple times or merged by intermediaries. A proxy might select the first value, the last value, or join values with commas; the backend framework might apply a different rule. If headers governing routing, authentication, client IP, or security policies are interpreted differently, layers may make decisions based on mismatched identities or request attributes.

Examples to include in the threat model include host-identifying headers, forwarding metadata like `Forwarded` or `X-Forwarded-*`, authentication headers, duplicate cookie names, and framing-related headers. Never assume every header has semantics permitting multi-value merging.

Defensive controls:

- Specify which headers may appear multiple times per protocol and application contract; reject duplicates where a single value is required.
- Define one source of truth for host and client address. Trust only headers overwritten by a trusted proxy; never trust values supplied directly by clients.
- Configure proxies to overwrite or strip client-supplied forwarding headers before appending trusted values.
- Never use arbitrary headers as the basis for authorization. Identity must be verified through authentication mechanisms and sessions/tokens with proper signature, expiration, audience, and permission checks.

### JSON: Duplicate Keys, Numeric Types, and Inconsistent Schemas

JSON can be parsed by a gateway, schema validator, and application using different parsers. An object with duplicate keys might keep the first value in one library, the last value in another, or be rejected. If the gateway inspects one value while the application uses another, controls can be bypassed.

Numeric types can also diverge. A runtime using floating-point numbers cannot accurately represent very large integers; another runtime may preserve 64-bit integers. Systems can also differ on accepting out-of-domain values, coercing strings to numbers, or handling `null`, missing fields, and extra fields.

Defensive controls:

- Use a unified JSON parser or ensure every layer enforces the same policy; reject objects with duplicate keys.
- Enforce explicit schemas: data types, required fields, optional fields, value ranges, lengths, nesting limits, and policies for unrecognized fields.
- Never silently coerce values that fail schema checks. Clearly distinguish absent fields, `null`, empty strings, and `0`.
- For identifiers or integers exceeding the runtime's exact precision, use validated string formats or dedicated integer types.
- The gateway and application must validate the exact same parsed structure, or the gateway must forward a canonical representation generated after parsing rather than letting the backend re-interpret an ambiguous body.

### Multipart and File Uploads: Parsers Disagreeing on Boundaries or Filenames

`multipart/form-data` contains boundaries, per-part headers, text fields, and file contents. Upload middleware, WAFs, malware scanners, and the application may differ on how they handle malformed boundaries, duplicate field names, multiple files for the same field, filenames, encoded filenames, or non-standard part headers.

If a scanner inspects one file part while the application saves or processes another, or if a filter checks a filename before another parser decodes it, controls can be evaded. Metadata such as extensions and MIME types also do not prove the actual content matches that type.

Defensive controls:

- Use a maintained multipart library and align parsers across inspection, storage, and processing layers.
- Reject malformed boundaries or part structures, duplicate fields disallowed by contract, and ambiguous file headers.
- Generate new storage names server-side; never use client-supplied filenames as paths.
- Check extensions against an allowlist, MIME types, and content signatures as supporting signals; analyze files using dedicated parsers inside a low-privilege environment.
- Enforce limits on request size, part count, decompressed size, duration, and resources. Store outside the web root, disallow execution, and serve downloads only via authorized endpoints.

### HTML: Differences Between Sanitizers and Browser Parsers

HTML is a complex language. Browser parsers recover from malformed markup by auto-closing or restructuring certain elements. A sanitizer may parse HTML using a library or configuration that differs from the browser. If an application sanitizes a string, then modifies it or places it in a context that causes the browser to parse it differently, dangerous structures can reappear. Bugs of this class are commonly referred to as mutation XSS.

Defensive controls:

- When only text is needed, use `textContent` or template auto-escaping; never pass untrusted strings into `innerHTML`.
- When rich text is needed, use a maintained HTML sanitizer configured with allowlists for tags, attributes, and URL schemes; keep the library updated and test in real browsers.
- Never modify sanitized HTML strings using HTML-unaware concatenation or replacement before rendering.
- Place sanitizer output only into the supported HTML context. An HTML sanitizer does not make data safe for JavaScript, CSS, URLs, SQL, or shells.
- Set accurate `Content-Type` and `X-Content-Type-Options: nosniff` when serving content; isolate origins for user-uploaded content where appropriate.

## 4. Identifying and Prioritizing Risks in the Threat Model

Not every difference between two parsers is a vulnerability. Risk arises when a discrepancy affects a security decision or sensitive action. Evaluate along the path from data source to sink and determine the consequences if two layers interpret the data differently.

| Component / boundary | Discrepancies to look for | Potential impact | Control priority |
|---|---|---|---|
| CDN, proxy, HTTP backend | Body framing, duplicate headers, protocol translation | Request desynchronization, request or policy confusion | Align parsers, reject ambiguous requests, end-to-end testing |
| WAF, router, middleware | URL decoding, path normalization, delimiters | Route policy bypass, path traversal | Single canonicalization rule, check final resolved resource |
| Gateway, JSON parser, service | Duplicate keys, type coercion, extra fields | Validating one value, executing another | Unified parser/schema, reject duplicate keys and implicit coercion |
| Upload middleware, scanner, worker | Boundaries, filename, MIME, file content | Scanning one payload while processing another | Single parser, server-assigned filenames, sandboxing, and resource limits |
| Sanitizer, template, browser | Malformed HTML, embedding context, re-parsing | XSS or mutation XSS | Text APIs, maintained sanitizer, browser testing |
| Application, filesystem | Unicode, separators, symlinks, path resolution | Reading/writing outside allowed directories | Filesystem APIs, canonical paths, least privilege |

When prioritizing, weigh exposure, attacker control over input, complexity of the parser chain, privileges of the final component, and impact scope. Parsers at the internet edge or protocol-translation boundaries often carry broad impact because a single flaw can affect many endpoints.

## 5. Process for Analyzing a Parser Differential Scenario

The following process can be used during threat modeling, architecture reviews, or evaluating a new data flow.

### Step 1: Identify Sensitive Assets and Actions

Specify the data or actions to protect: login sessions, API access, personal data, internal files, database records, OS processes, or browser-executed content. Avoid vague descriptions like "protect the request"; pinpoint the exact consequence if the final parser misinterprets the input.

### Step 2: Map the Path and Inventory Every Parser

Follow a request from ingestion to execution. Record component names, libraries, versions, input/output protocols, and every parse, decode, normalize, serialize, or re-parse step. Mark where data is checked and where data is consumed.

### Step 3: Locate Ambiguity Points

Inspect the following areas:

- Message boundaries: body length, chunking, multipart boundaries, and delimiters.
- Duplicate values: HTTP headers, cookies, JSON keys, form fields, or filenames.
- Encoding: percent-encoding, Unicode, charsets, invalid UTF-8, escape sequences, and decompression.
- Normalization: casing, path separators, dots, whitespace, and equivalent characters.
- Error recovery: parsers auto-fixing markup, ignoring bad bytes, coercing types, or keeping trailing data.
- Protocol translation: HTTP/2 to HTTP/1.1, JSON to objects, URLs to paths, or file contents to internal structures.

### Step 4: Write Testable Abuse Cases

Describe the structural input condition, how each parser interprets it, which control is bypassed, and what the final sink does. For example: "The gateway rejects a field value per schema, but the downstream service picks a different instance of the duplicate field; the service uses that value to make an access control decision." Writing it this way helps the team pinpoint where to fix and test.

### Step 5: Place Controls at the Right Boundary

Prefer rejecting ambiguous or malformed data at the first authoritative parser. Use one parser or a shared canonical representation; canonicalize once; validate after canonicalization; pass structured data rather than raw strings; and check permissions on the actual target resource. If parsers cannot be unified, define an exact forwarding contract and test equivalence across layers.

### Step 6: Confirm Behavior in an Integrated Environment

Test across the full realistic path through CDN/proxy/WAF, web server, framework, and backend. Isolated unit tests on a single parser do not prove integrated layers share the same interpretation. Tests must run against deployment-like configurations and versions, including HTTP/1.1, HTTP/2, or gateway translation paths if used.

## 6. Designing Consistent Processing Rules

A sound input-handling contract clearly defines the following stages:

| Stage | Design rule |
|---|---|
| Byte ingestion | Bound size, timeouts, header/part counts, and structural depth before deep parsing |
| Parsing | Select an authoritative parser; reject invalid syntax, disallowed duplicate fields, and ambiguous representations |
| Canonicalization | Define one normalization pass per data type; never decode repeatedly or normalize arbitrarily across layers |
| Validation | Check types, schemas, lengths, value domains, and business rules on the canonicalized value |
| Authorization | Check identity and permissions on the final resource after resource identifiers are resolved |
| Execution | Use structured APIs: parameterized queries, filesystem APIs, process APIs with separated arguments |
| Output | Serialize properly; encode for HTML/JavaScript/URL context; use sanitizers only for rich HTML |
| Logging | Emit structured events without secrets; avoid logging raw sensitive bytes or strings capable of forging records |

If multiple services accept the same data type, publish a shared schema and canonicalization contract. Schema versions must be managed as an interface across services. When changing a parser or library, evaluate the impact on legacy inputs, malformed data, and duplicate values.

### Example: Handling URLs Under a Single Contract

The JavaScript example below illustrates parsing a URL into structured components via a standard API, then verifying scheme and host before use. In real systems, align with the router on which layer decodes the path; do not decode `pathname` again if the framework already did so.

```js
function parseAllowedRedirect(input) {
  if (typeof input !== "string" || input.length > 2048) {
    throw new Error("Invalid URL");
  }

  const base = new URL("https://app.example.invalid");
  const target = new URL(input, base);

  if (
    target.protocol !== "https:" ||
    target.origin !== base.origin ||
    target.username !== "" ||
    target.password !== ""
  ) {
    throw new Error("Redirect destination is not allowed");
  }

  return target;
}
```

This snippet constrains relative or absolute redirect URLs to the selected origin. It does not replace authorization on the target route, nor is it a filesystem path canonicalization function. The system must avoid re-parsing the original string at another layer under different rules.

### Example: Validation on a Parsed Object

```js
function validateCreateRequest(body) {
  if (body === null || typeof body !== "object" || Array.isArray(body)) {
    throw new Error("Body must be a JSON object");
  }

  const allowedKeys = new Set(["displayName", "plan"]);
  for (const key of Object.keys(body)) {
    if (!allowedKeys.has(key)) {
      throw new Error("Unsupported field");
    }
  }

  if (
    typeof body.displayName !== "string" ||
    body.displayName.length < 1 ||
    body.displayName.length > 80
  ) {
    throw new Error("Invalid displayName");
  }

  if (!["basic", "pro"].includes(body.plan)) {
    throw new Error("Invalid plan");
  }

  return {
    displayName: body.displayName.normalize("NFC").trim(),
    plan: body.plan
  };
}
```

This illustrates application-layer validation after the body has been parsed. It cannot detect duplicate JSON keys if the parser already merged them silently beforehand. To guarantee that property, configure the parser or choose a parser capable of detecting and rejecting duplicate keys while reading JSON bytes. This example also does not replace authentication, authorization, rate limiting, or business state checks.

## 7. Testing for Parser Differentials

Testing must compare how different layers interpret the same dataset. Do not merely check whether the final response returns an expected status code; verify that the inspected request structure and values match what the backend actually executes.

A test suite should include:

- HTTP: duplicate headers, conflicting framing headers, unusual whitespace, malformed header lines, missing or trailing body bytes, chunking, and proxied paths.
- URL/path: percent-encoding, nested encoding, alternative separators, dot segments, Unicode NFC/NFD, null characters, and paths with symlinks.
- JSON: duplicate keys, unknown fields, missing fields, `null`, very large numbers, decimals, wrong types, and deep nesting.
- Multipart: malformed boundaries, duplicate field names, multiple files, filenames with special characters, MIME mismatches, and archives with large decompressed sizes.
- HTML: malformed markup, disallowed tags/attributes, URLs in attributes, post-sanitization mutations, and parse outcomes in supported browsers.
- APIs and logs: spoofed identity headers, extra response fields, control characters, sensitive data, and log-forging strings.

Useful testing techniques include:

1. **Differential testing:** send the same corpus through multiple parsers or processing layers and compare parsed structures, accept/reject decisions, and final values.
2. **Property-based testing:** generate structured variants from schemas to uncover boundary cases, duplicate fields, or encoding discrepancies.
3. **Parser fuzzing:** test parsers with malformed and anomalous inputs inside a resource-bounded test environment.
4. **Integration testing:** execute through deployment-representative proxy, WAF, server, and service configurations; test protocol translations as well.
5. **Regression testing:** preserve discovered discrepancy test cases to ensure library or configuration updates do not reintroduce them.

A helpful invariant is: **the value checked must be the value used.** For filesystem resources, verify that the actual opened file object resides inside the allowed root directory. For JSON, apply schemas to objects produced by the designated parser without duplicate keys. For HTTP, proxy and backend must agree on every request's boundaries. For HTML, content entering the DOM must be text or context-appropriate sanitizer output.

When recording errors, log the request identifier, processing component, parser version, decision, and error code. Never arbitrarily log full raw requests, cookies, tokens, passwords, or uploaded files. If reproduction samples must be retained, store them in a controlled test environment, mask sensitive data, and set a retention limit.

## 8. Common Mistakes in Design and Review

| Mistake | Consequence | Fix |
|---|---|---|
| Checking only at the WAF | The backend may parse the request differently | Align parsers and test end-to-end from proxy to backend |
| Decoding in multiple middleware layers | A value can change meaning after passing checks | Designate the decoding layer; reject multiply-decoded or invalid data |
| Using regexes to validate complex URLs/paths/HTML | Regexes fail to model full syntax and parser recovery rules | Use dedicated parsers and validate the parsed structure |
| Accepting duplicate fields by "last value wins" without a contract | Gateway and service may pick different values | Reject disallowed duplicates; define explicit semantics |
| Checking only filename and MIME | Names and metadata can be spoofed; content may differ | Parse content, rename server-side, sandbox, and enforce resource limits |
| Assuming JSON parsing means data is safe | Data can still violate schemas or be used in unsafe contexts | Validate schemas, enforce authorization, and encode on output |
| Sanitizing HTML and then concatenating strings | Modifications can recreate dangerous structures | Never mutate strings post-sanitization; use DOM APIs and proper sanitizers |
| Testing each service in isolation | Fails to catch discrepancies across proxy, gateway, and backend | Run differential testing across real integrated paths |

## 9. Threat Model Review Checklist

Before approving a new data flow, verify:

- [ ] All parsing layers from ingestion to sink have been mapped.
- [ ] Parsers, versions, configurations, and protocols at every boundary are documented.
- [ ] Handling of duplicate headers/fields, invalid encodings, whitespace, and ambiguous structures is explicitly defined.
- [ ] Each data type is decoded/canonicalized by a single authoritative rule.
- [ ] Validation runs on the canonicalized representation actually used by business logic.
- [ ] Authorization runs on the final resolved identity and resource.
- [ ] Data is passed to SQL, shells, filesystems, and browsers using structured APIs separated from syntax.
- [ ] Output is serialized or encoded for the exact context; rich HTML uses a maintained sanitizer.
- [ ] Uploads are parsed, bounded, stored, and served under safe policies.
- [ ] Gateway, proxy, and backend have integration tests proving consistent interpretation.
- [ ] Logs provide sufficient detail for investigation without leaking secrets or enabling log injection.
- [ ] Regression tests are preserved for all discovered parser differentials.

## Conclusion

A parser differential is a risk arising when multiple layers interpret the same data without agreeing on structure, encoding, duplicate values, or message boundaries. Attackers seek to make the inspecting layer and the executing layer see two different meanings. Threat models must trace the entire parser chain, pinpoint ambiguities, and describe consequences at the final sink. Effective defense relies on authoritative parsers, rejecting ambiguous inputs, consistent canonicalization, validating the actual value used, APIs separating data from syntax, and cross-layer integration testing. When every layer shares a clear data contract, the chance of deceiving one layer while another executes a different meaning drops substantially.
