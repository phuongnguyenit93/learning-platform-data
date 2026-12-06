# Extension Field Conventions and Avoiding Unnecessary Dependencies

HTTP allows applications to use **extension header fields** to convey information beyond fields found in common standards. An API might need a correlation ID, an experimental capability, processing preference info, or gateway metadata. Yet a custom field can also create **hidden dependencies**: clients only work when a specific proxy forwards the header, caches fail to realize responses vary by that header, or a new release changes how an old field name is interpreted.

Therefore, good extension field design is not merely picking a reasonable-sounding name. It encompasses **semantics, value syntax, trust scope, handling missing or unknown fields, registration/standardization, traversal across HTTP/1.1–HTTP/3, and compatibility strategy**.

This lesson belongs to the **HTTP Headers** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Along the request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections, we use extension fields as a case study to practice reading messages, analyzing content negotiation, caching, redirects, and client–server communication failures.

After this lesson, you will be able to:

- Clearly distinguish **standard fields**, **extension fields**, **registry-registered fields**, and **API-private contract fields**.
- Choose stable field names and understand why you should not prefix new fields with `X-` by default.
- Define value grammar, repetition/merging rules, case sensitivity, data limits, and meanings of absent/empty/malformed values.
- Distinguish **ignore**, **fallback**, **reject**, and **capability negotiation** behaviors when encountering unsupported fields.
- Anticipate impacts from proxies, gateways, caches, CORS, and differences among HTTP/1.1, HTTP/2, and HTTP/3.
- Reduce reliance on custom headers when standard mechanisms such as `Accept`, `Prefer`, `Link`, `Location`, or `traceparent` already exist.
- Build backward-compatibility strategies and test request–response flows across multiple intermediaries.

## 1. What Is an Extension Field?

An HTTP field consists of a **name** and a **value**. Example:

~~~http
GET /reports HTTP/1.1
Host: api.example
Accept: application/json
Example-Feature: preview

~~~

In the example, `Accept` is an HTTP field with standardized semantics. `Example-Feature` is a **hypothetical name used for this lesson**: it carries no automatic meaning merely from having valid header syntax. To use it, client and server must agree on what `preview` means, whether it can be ignored, and how the response changes.

Four concepts to distinguish:

| Concept | Practical Meaning |
|---|---|
| **Field with standardized semantics** | Has a specification defining role, syntax, and handling, e.g., `Content-Type`, `Cache-Control` |
| **Extension field** | An additional field name defined by another spec/application to extend HTTP capabilities |
| **Registered field** | Name and metadata recorded in the **IANA HTTP Field Name Registry**; registration statuses can vary |
| **API-private field** | Name used by two parties under a private contract, possibly unregistered or not widely standardized |

**Do not equate “present in the registry” with “every browser, server, and proxy must support it”.** Registration helps prevent name collisions and publishes reference docs; it does not automatically add features to running software.

Conversely, a private field is not automatically “invalid HTTP”. Given a valid name and protocol-compliant messages, systems can relay and process it under the application contract. Problems arise when an application **requires all intermediaries to understand that field** without an explicit negotiation mechanism.

### 1.1. Extensibility Does Not Equal Interoperability

Suppose:

~~~http
GET /invoice/42 HTTP/1.1
Host: api.example
Example-Feature: new-pdf-renderer

~~~

If the API ignores `Example-Feature` when unsupported and returns the default representation, the client has a fallback. Yet if the client always assumes the field's presence triggers the new renderer and parses the body in a new format, both sides easily **misinterpret the contract** when requests hit an older server version.

Good extensibility must define **what happens when unknown** right from the start.

## 2. Before Creating a New Field: What Mechanisms Does HTTP Already Have?

An extension field should only be created when it solves a requirement not adequately expressed by existing mechanisms. Do not invent new names merely to avoid reading standard specifications.

| Need | Consider First | Avoid Inventing Unnecessarily |
|---|---|---|
| Client wants JSON or HTML | `Accept` and `Content-Type` | `X-Response-Format: json` |
| Client accepts gzip/Brotli | `Accept-Encoding`, `Content-Encoding` | `X-Gzip-Enabled: true` |
| Selecting representation language | `Accept-Language`, `Content-Language` | `X-Locale: vi` for ordinary negotiation |
| Client suggests processing style | `Prefer` when preference semantics fit | `X-Please-Return-Minimal: yes` |
| Pagination links / resource relations | `Link` with relation types | `X-Next-Page-Url` |
| Redirection or newly created resource | Status `3xx`/`201` with `Location` | `X-Redirect-To` |
| When to retry | `Retry-After` | `X-Retry-In-Milliseconds` absent special contracts |
| Cache directives | `Cache-Control`, `Vary`, `ETag` | `X-Can-Cache: true` |
| Resource authentication | `Authorization`, `WWW-Authenticate` | Client-supplied `X-User-Role` |
| Distributed tracing | W3C Trace Context: `traceparent`, `tracestate` | Inventing multiple ambiguous trace headers |

Not every need has a matching standard field. For instance, an **idempotency key** on a transaction-creation API or an experimental option may require a custom contract. In such cases, adopt **ecosystem-accepted specs** if available, or design the custom field with explicit semantics and compatibility rules.

### 2.1. When Should Data Go in URL, Body, or Headers?

A new header field is not the right place for all application data:

- **URL/path/query**: resource identifiers or appropriate resource-selection parameters. For example, `/reports/42?view=summary` can be part of API design.
- **Request body**: structured business data such as orders, complex filters, updates, or object lists.
- **Header**: request/response metadata processed at the protocol or infrastructure layer, e.g., negotiation, access conditions, correlation, or brief preferences.
- **Response status**: HTTP-level outcomes, such as `201 Created`, `202 Accepted`, `304 Not Modified`, `429 Too Many Requests`.

Never stuff a tens-of-kilobytes JSON payload into a header because it is “easy to grab in middleware”. Many servers/proxies cap header section size and may reject with `431 Request Header Fields Too Large` or other errors. Headers are also logged far more widely than bodies.

## 3. Field Naming Conventions: Concise, Stable, Unambiguous

### 3.1. HTTP Field Names Have Their Own Grammar

An HTTP field name is a **token**; it cannot contain spaces, colons, or control characters. Examples:

| Name | Assessment | Why |
|---|---|---|
| `Example-Feature` | Syntactically valid | Uses letters and hyphens |
| `Example-Request-ID` | Syntactically valid | Uses digits and hyphens |
| `example_feature` | Valid token syntax | Underscores are allowed, though hyphenated names are usually easier to read |
| `Example Feature` | Invalid | Contains whitespace |
| `Example:Feature` | Invalid | `:` separates name and value |
| `/example-feature` | Invalid | Slashes are invalid in field names |
| `:example` | Invalid as a regular HTTP field | Leading `:` is not regular field syntax; H2/H3 define dedicated pseudo-headers |

Field names are **case-insensitive**:

~~~http
Example-Feature: preview
example-feature: preview
EXAMPLE-FEATURE: preview
~~~

These are three ways of writing **the same field name**, not three independent namespaces. Never create two distinct features whose names differ only by casing.

In HTTP/2 and HTTP/3, **field names transmitted on the wire must be lowercase**, e.g., `example-feature`. Libraries may display normalized forms differently; cosmetic differences do not change semantics. **Values** must still follow their own grammar and must not be automatically lowercased.

### 3.2. Names Should Express Clear Purpose

Compare:

~~~http
Example-Flag: 1
~~~

with:

~~~http
Example-Report-Mode: summary
~~~

In an API contract, the second name is much clearer to document. Still, avoid stuffing every implementation detail into the name, such as `Example-Enable-Report-Renderer-V2-Use-Algorithm-B-Now`: that signals internal feature flags leaking into the public API.

Naming principles:

1. **Describe a stable concept** rather than Java class names or deployment servers.
2. **Avoid collisions** with standard fields or widespread extensions carrying different semantics.
3. **Avoid overly generic names** like `Mode`, `Version`, or `Flag` without clear scope.
4. **Prefer one field with a clear schema** over many overlapping, conflicting flags.
5. **Do not embed version numbers into field names** every time an algorithm changes; preserve semantic contracts or plan migrations.

## 4. The `X-` Prefix: History and Modern Recommendations

In legacy systems, developers frequently named fields:

~~~http
X-Request-ID: abc-123
X-Feature-Flag: preview
X-Trace-Source: gateway
~~~

The `X-` prefix was historically used to signal “non-standard” or “private”. However, **RFC 6648** advises against creating new **`X-`-style categorization prefixes and similar variants** for new protocol elements/parameters, because that naming convention causes long-term compatibility issues.

### 4.1. Why Renaming from X-Foo to Foo Causes Trouble

Suppose an experimental release used:

~~~http
X-Example-Mode: fast
~~~

After widespread adoption, the authors want to publish the “official” name:

~~~http
Example-Mode: fast
~~~

Immediately, difficult questions arise:

- What if old clients send `X-Example-Mode` while new servers only read `Example-Mode`?
- If **both fields appear together** with conflicting values, which wins?
- Does a proxy allow one name while blocking the other?
- Do caches hold `Vary: X-Example-Mode` in old copies and `Vary: Example-Mode` in new copies?
- Must both names be supported forever just because of historical naming?

Being “experimental” never guarantees a field name can later be changed for free. **An extension name once deployed and documented becomes part of the interoperability surface.**

### 4.2. Is Every Field Starting with X- Wrong?

**No.** Many applications and infrastructures use historical names such as `X-Request-ID`, `X-Forwarded-For`, or `X-Forwarded-Host`. Their existence **does not make an HTTP message syntactically invalid**, and RFC 6648 **does not mandate mass-renaming** existing deployments.

When maintaining running systems:

- Preserve existing contracts until a safe migration plan exists.
- Never assume every `X-` header is trustworthy or proxy-generated.
- For new fields, choose clear semantic names without needing an `X-` prefix.
- When renaming, define explicit rules for handling both names simultaneously and conflicting values.

### 4.3. Do Not “Guess” Field Properties from Prefixes

All of these claims are unreliable:

- “Starting with `X-` means proxies are free to drop it.”
- “No `X-` means it is already an IETF standard field.”
- “The name `X-Forwarded-User` means the user was authenticated by the gateway.”
- “The name `X-Cache` means the response is definitely cacheable.”

Scope, trustworthiness, and handling obligations must come from a **defined specification or contract**, not name appearance.

## 5. Field Registration: IANA and the Difference Between Registration, Standardization, and Support

The **IANA HTTP Field Name Registry** catalogs field names and document references. Registration procedures are described in HTTP Semantics, including statuses such as **permanent** and **provisional**.

When an extension targets multiple products or organizations, registration helps:

1. Avoid name collisions with existing fields.
2. Publish definitions and docs for implementers.
3. Help tools, libraries, and infrastructure recognize a unified name.
4. Provide a lookup point so others do not reinvent another name for the same semantics.

However:

- **Registration is not standardization**: entries can hold differing statuses; read the referenced spec and process.
- **Registration is not adoption**: servers do not automatically gain parsers for a field just because it is in the registry.
- **Registration creates no trust**: registered fields can still carry self-declared or spoofed client data.
- **Never claim a name is “standardized”** without the corresponding specification and status.

For organization-internal fields, you still need **internal contract documentation**: who produces it, who consumes it, scope, syntax, unknown/duplicate handling, and support lifetime. When scope expands across independent systems, consider publishing a spec/registration instead of letting an ambiguous name spread.

## 6. Value Contracts: Syntax Matters More Than a Pretty Name

A well-named extension can still fail if parties interpret its **value** differently.

Look at:

~~~http
Example-Feature: preview
~~~

At a minimum, the specification must clarify:

| Question Required in Contract | Example Decision |
|---|---|
| Where does the field appear? | Only GET requests to `/reports` |
| What does it mean? | Asks server to return preview representation if supported |
| Valid values? | `preview` or `stable`; other tokens treated as unknown |
| Is the value case-sensitive? | In this example, mode tokens are defined case-insensitively |
| What does an absent field mean? | Default to `stable` |
| What does an empty field mean? | Invalid, not equivalent to absent |
| May multiple field lines repeat? | No; only one value permitted |
| What if two conflicting values arrive? | Reject request; do not pick first or last line |
| What if an unknown value arrives? | `400` per contract, or documented fallback |
| How does the response report applied mode? | Body metadata or a separate response field if needed |
| Across caches? | `Vary: Example-Feature` if mode affects cacheable responses |
| Across proxies and browsers? | Do not list in `Connection`; configure CORS if cross-origin |

Two different APIs can make different choices. **There is no universal HTTP rule** for `Example-Feature` values because it is an unstandardized illustrative field.

### 6.1. Distinguishing Absent, Empty, Unknown, and Malformed Fields

| Request Form | Condition | Illustrative Handling |
|---|---|---|
| No `Example-Feature` | **Absent** | Return default variant |
| `Example-Feature: preview` | **Known value** | Use preview if supported |
| `Example-Feature:` | **Empty** | Per example spec: syntax/value error |
| `Example-Feature: experimental-v9` | **Unknown value** | Fallback or error per explicit contract |
| Two `Example-Feature` lines with opposing values | **Duplicate/conflicting** | Reject or apply specified rule; never arbitrary |
| Value containing control chars or exceeding limits | **Malformed/oversized** | Reject safely; never interpolate raw into logs/responses |

This is why **“ignore if not understood”** is safe only for extensions designed to be **optional with safe fallbacks**. If a value can alter security or side-effecting behavior, never silently treat all cases as default.

### 6.2. Multiple Field Lines and Commas: Never Merge Blindly

Example:

~~~http
Example-Feature: preview
Example-Feature: stable
~~~

If the field is defined as **single-valued**, two lines create conflicting values. Proxies or frameworks must not merge them into `preview, stable` and pick whichever they feel like.

Conversely, a field **defined as a list** can allow multiple values following specified list syntax and repetition rules. Combining generally must preserve order and element semantics.

**Not every field is a comma-separated list.** `Set-Cookie` is a critical example that must not be folded with commas; `Expires=Wed, ...` contains commas inside dates. For new extensions, designers **must explicitly document whether combining field lines is permitted**.

### 6.3. Do Not Stuff Ad-Hoc CSV or JSON Syntax into Headers

A field like:

~~~http
Example-Options: mode=fast,retries=3,labels="a,b"
~~~

requires a parser understanding quotes, escapes, commas, whitespace, and data types. If a client uses naive `split(",")`, `labels="a,b"` gets sliced into two fragments.

When structured metadata legitimately belongs in a field, consider **Structured Field Values for HTTP (RFC 8941)** instead of inventing syntax without standard parsers. If data is a large, complex business object, it usually belongs in the **body** with an appropriate media type.

## 7. Structured Fields: A Verifiable Way to Design Extension Syntax

RFC 8941 defines structured value types such as **Item**, **List**, and **Dictionary**, with consistent syntax for tokens, strings, numbers, booleans, and parameters.

Suppose a new contract needs to express two capability flags:

~~~http
Example-Features: export=?1, preview=?0
~~~

This is an **unregistered illustrative field** whose value follows **Structured Field Dictionary** syntax:

- Key `export` has boolean `?1` (true).
- Key `preview` has boolean `?0` (false).
- Keys, values, and ordering must be processed per Structured Fields rules and the field's spec.

This is far cleaner than letting every service decide independently whether `true`, `TRUE`, `1`, `yes`, or `on` mean the same thing.

### 7.1. Structured Fields Do Not Automatically Define Business Semantics

Even with RFC 8941, the contract must still answer:

- Is `export=?1` a **requirement** or merely a **preference**?
- If the server does not support `export`, should it ignore, fail, or fall back?
- Can new keys be added without breaking old clients?
- Should values affect cache keys?
- Can Dictionaries span multiple field lines, and how are duplicate keys handled per parser/spec?
- Which size and security limits apply?

**Structured Fields is a syntax standard, not automatic semantic standardization.** Choosing an unambiguous machine-readable syntax eliminates parser divergence yet does not absolve you from documenting semantics.

### 7.2. Never Force Existing Standard Fields into Structured Fields

`Set-Cookie`, `Date`, `Authorization`, and many legacy HTTP fields have their own grammars. Never run an RFC 8941 parser over them just to unify code. Structured Fields fits **fields explicitly defined with that syntax**, not as a replacement parser for pre-existing fields.

## 8. Compatibility: Unknown Fields Should Not Break Core Functionality

HTTP is extensible, yet **a recipient cannot magically understand the meaning of an unspecified field name**.

### 8.1. Optional Fields with Safe Fallbacks

Client:

~~~http
GET /reports/42 HTTP/1.1
Host: api.example
Accept: application/json
Example-Feature: preview

~~~

An older server does not recognize `Example-Feature`. If this feature is designed as **optional**, the server can still return the default stable form:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private
~~~

Newer clients must inspect the **actual response** and never assume preview was applied simply because they sent the request header. You can include actual `mode` in the body, or define a clear response field, e.g.:

~~~http
Example-Feature-Applied: stable
~~~

This too is an illustrative name, **not a standard HTTP field**. It needs its own contract and must never replace `Content-Type` when actual media types differ.

### 8.2. When Is Silent Fallback Unacceptable?

Suppose a client sends:

~~~http
Example-Require-Signed-Result: true
~~~

and will execute a payment or security decision upon receiving the response. If an older server ignores the field and returns an **unsigned** result, the client cannot treat the response as valid.

A mandatory requirement needs an **explicit detection mechanism**, such as:

- Prior capability negotiation via supported endpoints or contract versions.
- Media types/versions or protocol extensions with clear “must understand” rules.
- Directly verifying the signature/required property in the response rather than relying on the request header's presence.
- Refusing to proceed with sensitive operations when mandatory conditions are unmet.

**HTTP has no universal “server must understand every custom header” mechanism.** Designing a mandatory security requirement as an optional header sent with no confirmation step is an application-protocol flaw.

### 8.3. Extensions Should Support Two-Way Confirmation

A useful pattern:

~~~text
Client:
  Send preference/capability request.
  Do not assume outcome before inspecting response.

Server:
  Apply if supported and permitted.
  Return metadata or status/body confirming outcome when needed.

Client:
  Verify outcome against mandatory/optional requirements.
  Apply clean fallback or explicit error.
~~~

You do not need a new response field for every preference if standard status codes or body fields already convey the outcome. The goal is **avoiding silent assumptions that a field was understood**.

## 9. Use Standard `Prefer` Instead of Habitually Inventing Flags

RFC 7240 defines the `Prefer` request field for clients to express **preferences for how the server handles a request**. Example:

~~~http
POST /jobs HTTP/1.1
Host: api.example
Prefer: respond-async
Content-Type: application/json
Content-Length: 2

{}
~~~

`respond-async` is a defined preference; it does not force the server to always process asynchronously. A server that supports and honors it may return:

~~~http
HTTP/1.1 202 Accepted
Preference-Applied: respond-async
Location: /jobs/42
Content-Length: 0

~~~

This snippet illustrates an asynchronous API contract: `Location: /jobs/42` is an **API-designed** URL for polling job status, **not an automatic redirect triggered by `202`**. `Preference-Applied` informs the client which preference took effect, yet status, response body, and endpoint contract must still be checked.

Another preference example:

~~~http
Prefer: return=minimal
~~~

Where appropriate, the client indicates it prefers a smaller response representation. Servers may support or ignore it per RFC semantics and application policy.

### 9.1. When Is Prefer Insufficient?

If a request demands a **business guarantee** — e.g., a transaction must execute at a specific isolation level — do not stuff that requirement into `Prefer` and assume the server committed to it. A preference differs from a requirement. Use explicit API contracts and verification steps.

If a new field serves a genuinely different purpose, designing a dedicated extension can be reasonable. The goal is not “banning custom headers”, but **avoiding duplicating an already standardized mechanism**.

## 10. Proxies and Gateways: How Extension Fields Traverse Multiple Hops

### 10.1. Unknown Fields Are Not Hop-by-Hop by Default

Request arriving at proxy:

~~~http
GET /reports HTTP/1.1
Host: api.example
Example-Feature: preview
Accept: application/json

~~~

An HTTP/1.1 intermediary must not drop `Example-Feature` by default merely because it does not recognize the name. Under general HTTP forwarding rules, **unrecognized fields do not automatically become connection-specific**. Of course, a proxy may enforce a configured filter policy, security limit, or protocol-gateway contract; applications should never design critical features without testing the real proxy chain.

### 10.2. `Connection` Is Not a Way to Declare End-to-End Extensions

~~~http
GET /reports HTTP/1.1
Host: api.example
Connection: Example-Feature
Example-Feature: preview

~~~

This is misconfigured if `Example-Feature` is meant for the origin with multi-hop semantics. `Connection` names fields dedicated to the current hop: intermediaries process it per HTTP/1.1 rules and strip it when forwarding.

**Never list an end-to-end field inside `Connection` just to “register” or “activate” an extension.** Doing so can prevent the field from **ever reaching its intended processor**.

### 10.3. Single-Hop Custom Headers Must Be Specified Properly

Sometimes a proxy genuinely needs metadata meant **only for the next upstream** or only from client to edge. Define clearly where the field is generated, verified, and stripped. Do not assume `X-` expresses this scope.

In HTTP/1.1, `Connection` is the mechanism declaring connection-specific fields on the incoming hop; when moving to HTTP/2/3, never emit `Connection`. Many internal mechanisms belong in configuration, trusted connections, tracing, or service-to-service protocols rather than a public field any client can spoof.

### 10.4. Never Copy Headers While Forgetting Framing

A gateway translating HTTP/1.1 → HTTP/2 can preserve an extension field such as `Example-Feature` when valid and permitted, yet must:

1. Drop HTTP/1.1-style `Connection`, `Keep-Alive`, and `Transfer-Encoding` when moving to H2.
2. Translate request target and authority into appropriate pseudo-headers.
3. Parse `Transfer-Encoding: chunked` on H1, then transmit content bytes via H2 DATA frames.
4. Preserve or update representation metadata such as `Content-Type`, `Content-Encoding`, and `Content-Length` per actual data.
5. Control fields carrying credentials or sensitive metadata.

**A custom field never overrides message framing rules.** Presence of an extension header does not excuse recipients from rejecting `Content-Length`/`Transfer-Encoding` conflicts.

## 11. Caching and `Vary`: New Fields Can Create Response Variants

Suppose the same URL has two representations:

~~~http
GET /reports/42 HTTP/1.1
Host: api.example
Example-Feature: preview

~~~

Server returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Example-Feature
Cache-Control: public, max-age=60
~~~

If response selection actually depends on `Example-Feature`, `Vary` tells caches to check this request field value before reusing a cached response. Without `Vary`, a shared cache could serve the preview copy for a stable request or vice versa.

### 11.1. When Should Vary Be Omitted?

**Do not mechanically put every custom header into `Vary`.** If `Example-Request-ID` is solely for tracing and does not change the selected representation, usually avoid:

~~~http
Vary: Example-Request-ID
~~~

Because every request has a unique ID, cache reuse collapses even though the underlying content is identical.

Conversely, if a custom field affects status, media type, language, encoding, or bytes of a cacheable representation, evaluate `Vary` or alternative cache policies per RFC 9111 semantics.

### 11.2. Fields Containing Personal Data and Caching

A dangerous anti-pattern:

~~~http
GET /account HTTP/1.1
Host: api.example
Example-User-ID: 42

~~~

The server returns account data just by trusting `Example-User-ID`. The flaw goes beyond cache keys. **Clients can supply any ID they want**, so authorizing based on that header is a security vulnerability.

Fix:

- Authenticate principals via verifiable mechanisms.
- Authorize per resource or tenant.
- For sensitive personal responses, set `Cache-Control: private` or `no-store` as required.
- Never use `Vary: Example-User-ID` as a substitute for authentication.

### 11.3. Cache Interactions During Experimental Extensions

If an API is migrating from `X-Example-Mode` to `Example-Mode`, some responses may `Vary` on the old name and others on the new name. Those two cache keys are not automatically equivalent. During migration, **audit both variant-selection logic and `Vary`**; avoid choosing variants by one name while emitting `Vary` for the other.

## 12. Browsers and CORS: Custom Request Headers Can Trigger Preflights

In browsers, a cross-origin request using a custom header may require a **CORS preflight** before sending the main request.

Example:

~~~javascript
const response = await fetch("https://api.example/reports/42", {
  method: "GET",
  headers: {
    "Accept": "application/json",
    "Example-Feature": "preview"
  }
});
console.log(response.status);
~~~

`Accept` with standard values is generally a CORS-safelisted request header. `Example-Feature` is **not** a safelisted request header, so the browser may send an `OPTIONS` preflight for this cross-origin fetch.

Illustrative preflight:

~~~http
OPTIONS /reports/42 HTTP/1.1
Host: api.example
Origin: https://app.example
Access-Control-Request-Method: GET
Access-Control-Request-Headers: example-feature

~~~

A response allowing that origin and request header may include:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Example-Feature
Vary: Origin

~~~

These are illustrative fields for a specific **CORS policy**. Browsers also enforce rules regarding credentials, preflight caching, and security; do not assume every server must return this exact example.

### 12.1. CORS Is Not Authentication

Allowing `Example-Feature` in `Access-Control-Allow-Headers` **does not authenticate** the client or the value `preview`. Non-browser HTTP clients do not enforce CORS, so servers must validate data and permissions independently.

### 12.2. Custom Headers Can Increase Network Overhead

Adding a custom header to every web-app request can turn previously simple cross-origin requests into preflighted requests, increasing latency and infrastructure load. Before adding one, ask:

- Does it truly need to be sent on **every endpoint**?
- Can standard `Accept`, `Prefer`, URL parameters, or body fields serve instead?
- Are requests cross-origin, and do they require special credentials modes?
- Will the header inflate cache-key or log cardinality?

**Never invent a header just to “tag every fetch from the app”** when it serves no essential function.

## 13. Trust Boundaries, Sensitive Data, and Header Injection

Every field sent by an external party to a server must be treated as **untrusted data** until verified by an appropriate mechanism. Having a field name that “looks like internal metadata” does not make it trustworthy.

### 13.1. Never Treat Custom Headers as Identity

~~~http
GET /admin HTTP/1.1
Host: api.example
Example-Role: administrator

~~~

If a server grants admin rights just because `Example-Role` has that value, any attacker can send that field. Likewise, `X-Internal-Request: true` does not prove a request came from the internal network.

If an API gateway authenticates and passes principal info to a backend:

1. Trust identity metadata only over a **channel between authorized components**.
2. Edge must strip/overwrite spoofed headers of the same name from clients.
3. Backend verifies the trusted proxy connection/source and enforces resource authorization.
4. Never rely on an unverifiable field name in place of tokens, mTLS, sessions, or proper authentication.

### 13.2. Keep Secrets Out of Widely Logged Fields

Headers appear in proxy logs, tracing, APM, error reports, and browser DevTools. Never put passwords, access tokens, or personal data into `Example-Request-ID`, `Example-Debug-Context`, or telemetry fields just because “it isn't Authorization”.

When credentials are truly required, use a defined security mechanism, mask values in logs, and bound lifetime and access scope. For correlation IDs, use random identifiers embedding no PII or secrets.

### 13.3. Header Values Must Never Contain Arbitrary CR/LF

A dangerous string-concatenation design:

~~~text
headerLine = "Example-Note: " + userInput + "\r\n"
~~~

If `userInput` contains unvalidated CR/LF, legacy HTTP components can parse new header lines or break message boundaries. This is **HTTP response splitting / header injection**.

Mitigations:

- Use HTTP library APIs that set fields and validate syntax.
- Validate values against the field's **grammar and length limits**.
- Never construct raw HTTP messages by concatenating user strings.
- Never emit legacy folded lines (**obs-fold**); modern protocols forbid arbitrary generation of that form.
- Never reflect untrusted values into `Location`, `Set-Cookie`, `Content-Disposition`, or sensitive fields without validation/canonicalization.

### 13.4. Field Size and Count

A custom field carrying thousands of items can cause requests to be rejected by CDNs or proxies before reaching the application. HTTP sets **no single universal byte limit across all implementations**; software and configs vary.

Clients must handle `431 Request Header Fields Too Large` appropriately. Servers also need limits on:

- Total header section size.
- Individual name/value lengths and field counts.
- Decoded/parsed size of structured values.
- Cost of logging, tracing, signature verification, and cache-key storage.

When large payloads are needed, the **body** is usually the right place.

## 14. Java 11+: Adding Custom Fields and Handling Fallbacks Explicitly

The Java example below builds a request in memory and simulates two responses: a new server returning confirmation metadata, and an old server omitting that field. **No network call is made.**

~~~java
import java.net.URI;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public class ExtensionFieldDemo {
    // Illustrative value set supported by this API contract.
    private static final Set<String> MODES = Set.of("stable", "preview");

    static String appliedMode(HttpHeaders headers) {
        List<String> values =
            headers.allValues("Example-Feature-Applied");

        // Absent field = server did not confirm the feature.
        if (values.isEmpty()) {
            return "stable";
        }
        // Example field is defined as single-valued: reject duplicates.
        if (values.size() != 1) {
            throw new IllegalArgumentException("Duplicate mode field");
        }

        String mode = values.get(0).trim().toLowerCase(Locale.ROOT);
        if (!MODES.contains(mode)) {
            throw new IllegalArgumentException("Unknown applied mode");
        }
        return mode;
    }

    public static void main(String[] args) {
        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example/reports/42"))
            .header("Accept", "application/json")
            .header("Example-Feature", "preview")
            .GET()
            .build();

        System.out.println(request.headers()
            .firstValue("example-feature").orElse("(missing)"));

        HttpHeaders newServer = HttpHeaders.of(
            Map.of(
                "Content-Type", List.of("application/json"),
                "Example-Feature-Applied", List.of("preview"),
                "Vary", List.of("Example-Feature")
            ),
            (name, value) -> true
        );
        HttpHeaders oldServer = HttpHeaders.of(
            Map.of("Content-Type", List.of("application/json")),
            (name, value) -> true
        );

        System.out.println(appliedMode(newServer)); // preview
        System.out.println(appliedMode(oldServer)); // stable
    }
}
~~~

Notes for real-world deployment:

1. `Example-Feature` and `Example-Feature-Applied` are **purely illustrative contract fields**; the program does not prove real servers support them.
2. `appliedMode` shows how **not to assume the server understood the request field**. For a mandatory requirement, you must **reject** when confirmation is missing rather than falling back to `stable`.
3. `allValues` is used to detect repeated fields; `firstValue` can mask contradictions when the contract requires a single value.
4. Normalizing with `toLowerCase(Locale.ROOT)` is valid **only because the illustrative contract defines mode tokens case-insensitively**. Never apply that rule to Bearer tokens, `ETag`, signatures, or arbitrary header values.
5. `HttpHeaders.of` does not parse raw HTTP wire data or enforce CORS, caching, proxies, trust, or authorization.
6. With real HTTP clients, use standard APIs to set headers and test redirects, proxies, size limits, and HTTP versions. Never emit forbidden fields such as `Connection` over HTTP/2/3.

### 14.1. Writing Compatibility Tests for Extension Fields

A minimal test matrix should cover:

| Test | Expectation |
|---|---|
| Extension omitted | Correct and consistent default behavior |
| Supported value sent | Server executes or confirms per contract |
| Unknown value | Intentional fallback or error per specification |
| Empty value | Not confused with absent |
| Two conflicting field lines | Does not arbitrarily pick one value |
| Differently cased field name | Still looks up as the same field name |
| HTTP/2/3 | Lowercase field names, no connection-specific headers attached |
| Through reverse proxy/CDN | Not dropped, duplicated, or semantically altered against contract |
| Cross-origin browser | Preflight/CORS handled properly |
| Cacheable response varying by extension | `Vary` and cache policy select exact variant |
| CR/LF or oversized value | Safely rejected, never injected into logs/messages |

**Testing direct client ↔ origin alone is insufficient** when production traffic passes through CDNs, gateways, or other hops.

## 15. Migrating Legacy Names and Avoiding Long-Term Coupling

Suppose a legacy version uses:

~~~http
X-Example-Mode: preview
~~~

And you want to transition gradually to:

~~~http
Example-Mode: preview
~~~

A low-risk migration plan should:

1. **Define one unified semantic contract** for both names during transition.
2. **Deploy server support for reading the new name first**, while continuing to accept the old name where needed.
3. **Define precedence or conflict rejection** if a request contains both names with different values. Never merge them blindly.
4. **Update cache/`Vary` and proxy allowlists** when either name affects representation selection.
5. **Roll out clients sending the new name**, with controlled fallback if the contract allows.
6. **Track legacy-name usage rates** via privacy-safe telemetry.
7. **Publish clear deprecation and sunset dates**; remove the old name only after assessing impact.

### 15.1. If Both Names Appear Together

~~~http
X-Example-Mode: stable
Example-Mode: preview
~~~

These are **two different field names**, not two casings of the same name. Therefore, default parsers cannot tell they represent the same feature. The **migration contract** must define handling; a conservative choice is rejecting requests with conflicting values so client, proxy, and server never make diverging decisions.

### 15.2. Feature Flags Do Not Belong in Public APIs

Avoid exposing an entire internal feature-flag system as public HTTP headers. If a new algorithm is purely an internal implementation change leaving the response contract intact, handle it server-side via configuration, rollouts, or experimentation infrastructure.

A public field should exist only when the client genuinely **needs to declare, choose, or observe an outcome** per contract. The smaller the long-term compatibility surface, the easier the system is to evolve.

### 15.3. Signs You Created Unnecessary Coupling

- New clients attach `Example-Feature` to every URL, even endpoints that do not use it.
- Servers lack sensible defaults and error out merely because an optional debug flag is missing.
- A proxy becomes “mandatory” because only that proxy knows to inject a custom header.
- Systems use multiple differing `X-...` names for the same correlation ID.
- One custom field packs authentication, tenant, timeout, and response format into an unschematized string.
- Clients assume a feature took effect solely from sending the request header without checking the response.
- Caches serve the wrong variant due to missing `Vary`.

These signs indicate it is time to **simplify the contract and clarify responsibility boundaries**.

## 16. Scenario Exercises with Solutions

### Exercise A — Should a New Field Start with X-?

An API team is designing an experimental field `X-Example-Feature` and plans to rename it to `Example-Feature` at launch.

**Question:** Must it start with `X-` to be “proper HTTP”?

**Solution:** No. RFC 6648 advises against introducing `X-` prefixes on new names because they create migration/compatibility debt. Pick a clear, distinct name with a solid contract from the start rather than planning a rename once stable.

### Exercise B — Does an Unknown Custom Header Break HTTP?

~~~http
GET /reports HTTP/1.1
Host: api.example
Example-Feature: preview

~~~

**Question:** Must an older server unfamiliar with this field return an error?

**Solution:** Not by any general HTTP rule. For an optional extension, the server may ignore it and use default behavior. However, if the API contract requires understanding the value to preserve safety/business correctness, an explicit confirmation/error mechanism is needed.

### Exercise C — Differently Cased Header Names

~~~http
Example-Feature: preview
example-feature: stable
~~~

**Question:** Are these two differently named fields or two field lines of the same name?

**Solution:** The same **field name**; HTTP names are case-insensitive. If the contract defines it as single-valued, this is a duplicate/conflict case handled per published rules, not two separate features.

### Exercise D — Extension Lost Behind a Proxy

Request:

~~~http
Connection: Example-Feature
Example-Feature: preview
~~~

**Question:** Why did the origin never receive `Example-Feature`?

**Solution:** In HTTP/1.1, names inside `Connection` are marked as hop-only for the incoming hop and intermediaries must strip them before forwarding. Never place origin-intended fields in `Connection` to “activate” features.

### Exercise E — Unknown Field over HTTP/2

An H2 client sends:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /reports
example-feature: preview
~~~

**Question:** Does the extension field name need a leading `:`?

**Solution:** No. `example-feature` is a regular HTTP field, whereas `:`-prefixed pseudo-headers are limited to protocol-defined names. Clients must never invent `:example-feature`.

### Exercise F — Unexpected CORS Preflight

A browser calls a cross-origin API with `GET`, then the frontend team adds `Example-Feature: preview` and observes an `OPTIONS` request.

**Question:** Is this definitely a proxy bug?

**Solution:** No. A custom request header outside CORS-safelisted request headers can cause browsers to issue a preflight. The server's CORS config must permit the origin, method, and header; never treat CORS as authentication.

### Exercise G — Cache Serving Wrong Variant

A server returns two different bodies depending on `Example-Feature`, yet the cacheable response lacks `Vary`.

**Question:** What can happen?

**Solution:** A cache can reuse the preview response for a stable request or vice versa. If the field influences representation selection, evaluate `Vary: Example-Feature` and appropriate cache policies.

### Exercise H — Does Trace ID Belong in Vary?

~~~http
Example-Request-ID: 8f2c...
~~~

**Question:** If the ID is only for correlating logs, should `Vary: Example-Request-ID` be added?

**Solution:** Usually **no**. An ID changing on every request destroys cache reuse without corresponding to content variants. Include a request field in `Vary` only when it genuinely affects response selection under caching semantics.

### Exercise I — X-User-Role Is admin

~~~http
X-User-Role: admin
~~~

**Question:** Can the backend grant admin permissions solely from this value?

**Solution:** No. Clients can send arbitrary fields themselves. If an authenticating proxy passes info downstream, trust the proxy/connection boundary and prevent client spoofing; still enforce resource authorization.

### Exercise J — Two Names During Migration

~~~http
X-Example-Mode: stable
Example-Mode: preview
~~~

**Question:** Should we pick the new name or old name based on line order?

**Solution:** Not by default. These are two distinct field names with conflicting values. The migration contract must define precedence/error handling; rejecting conflicts is usually more predictable and safer than order-dependent behavior.

### Exercise K — What Do Structured Fields Solve?

~~~http
Example-Features: export=?1, preview=?0
~~~

**Question:** Does RFC 8941 determine that `export` is immediately enabled?

**Solution:** No. RFC 8941 defines Dictionary and boolean syntax; semantics of `export`, confirmation, fallback, security, and caching remain governed by the field's contract.

### Exercise L — Oversized Header

A client sends a custom header containing thousands of data items, and the server returns `431 Request Header Fields Too Large`.

**Question:** Should we split the data across multiple same-named header lines and resend?

**Solution:** Not a reliable fix. Total header size can still exceed limits, and repetition may violate the schema. Move large business payloads into the **request body** and design appropriate size/validation limits.

### Exercise M — Preference Is Not a Requirement

~~~http
Prefer: respond-async
~~~

**Question:** Can the client assume the server queued the job and will only return `202`?

**Solution:** No. `Prefer` expresses a preference; the server may not support or apply it. Clients must read the actual status and metadata received. If asynchronous execution is mandatory, use explicit contracts and confirmation.

### Exercise N — Missing Confirmation Response Field

Client sends `Example-Feature: preview`, and server returns `200` without confirming the applied mode.

**Question:** How should the client interpret this?

**Solution:** According to the designed contract. For an optional feature, the client can apply its fallback and inspect the body; for a mandatory requirement, **never assume** it was activated — treat it as unconfirmed or raise an error.

### Exercise O — Extensions and Content-Encoding

Server returns:

~~~http
Content-Type: application/json
Content-Encoding: gzip
Example-Feature-Applied: preview
~~~

**Question:** May the client parse JSON directly from the gzip bytes simply because it recognizes preview mode?

**Solution:** No. Custom headers do not alter representation decoding order: read status/framing, decode `Content-Encoding`, then parse per `Content-Type`. Extensions supplement application semantics rather than replacing HTTP.

### Exercise P — Using Connection to Forward Extensions over HTTP/2/3?

**Question:** Should a gateway wanting `Example-Feature` to reach an H2 origin send `connection: example-feature` alongside that field?

**Solution:** No. `Connection` is forbidden in HTTP/2 and HTTP/3. Preserving extension semantics relies on valid fields and forwarding policy, never HTTP/1.1 connection options on newer protocols.

## 17. Design Checklist and Reference Materials

Before publishing a custom HTTP field, answer every question thoroughly:

1. **Is a new field truly necessary?** Did you evaluate `Accept`, `Prefer`, `Link`, `Location`, `Retry-After`, `Authorization`, body, and URL?
2. **Is the name stable?** Valid token grammar, free of registry collisions, not relying on `X-` to mean “experimental”?
3. **Are semantics unambiguous?** Producer/consumer, request/response direction, applicable endpoints, valid values, data types?
4. **How are absent/empty/unknown/duplicate values handled?** Is it safe if older receivers ignore it?
5. **Is confirmation of support needed?** Optional preference vs. mandatory requirement; does the response report what actually applied?
6. **Is parsing standardized?** Considered Structured Fields where fitting; avoiding splitting every value on commas?
7. **Does it survive proxies/gateways?** No end-to-end fields inside `Connection`; compatible across H1/H2/H3 and framing?
8. **Does it affect caching?** Are `Vary`, cache keys, `Cache-Control`, and variants consistent?
9. **Does browser/CORS behavior change?** Will the custom header trigger preflights and require updated policies?
10. **What are trust properties?** Could clients spoof it, or could it carry PII/secrets, CR/LF, or oversized data?
11. **What is the upgrade strategy?** Legacy server support, dual-name migration, deprecation, and telemetry?
12. **Was it tested along the real path?** CDN, reverse proxy, cache, gateway, browser, Java client, and HTTP versions?

**Core takeaway:** HTTP supports extensibility, yet an extension adds value only when parties share a **clear contract, sound fallbacks, and minimal unnecessary coupling**. Prefer existing standard mechanisms; when a custom field is needed, define syntax and semantics carefully, enforce trust boundaries, support both old and new clients, and preserve request–response correctness across all intermediaries.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP field definitions, forwarding, message semantics, and field-name registration rules.
- [RFC 9110 — Section 5: Field Syntax and Semantics](https://www.rfc-editor.org/rfc/rfc9110.html#section-5): field names, values, field lines, and syntax.
- [RFC 9110 — Section 7.6: Message Forwarding](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6): intermediary responsibilities and `Connection`.
- [RFC 9110 — Section 16.3: Field Name Registration](https://www.rfc-editor.org/rfc/rfc9110.html#section-16.3): HTTP field name registration rules.
- [IANA HTTP Field Name Registry](https://www.iana.org/assignments/http-fields/http-fields.xhtml): look up field names and specification references.
- [RFC 6648 — Deprecating the X- Prefix](https://www.rfc-editor.org/rfc/rfc6648.html): why to avoid `X-` prefixes for new extension names.
- [RFC 8941 — Structured Field Values for HTTP](https://www.rfc-editor.org/rfc/rfc8941.html): Item, List, and Dictionary syntax and corresponding parsers.
- [RFC 7240 — Prefer Header for HTTP](https://www.rfc-editor.org/rfc/rfc7240.html): expressing client preferences and `Preference-Applied`.
- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html): `Link` and link relation types.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, `Vary`, cache keys, and response safety.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `431 Request Header Fields Too Large`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html), [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html), [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): framing, connection-specific field restrictions, and transport rules.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` and `tracestate` for distributed tracing, not authentication.
