# Decode Exactly Once: Canonicalization and Injection Prevention

## 1. Objective: One Consistent Interpretation for Each Data Layer

In application security, **decoding** converts data from an encoded representation into the form that the receiving component will use. For example, URL percent-encoding represents a space as `%20`, JSON escaping represents a newline as `\n`, and HTML entities can represent `<` as `&lt;`. **Canonicalization** is the process of converting different representations into one unified representation according to a predefined rule.

The **“decode exactly once”** principle means: **each declared encoding layer must be decoded exactly once, by the responsible component, before inspecting or using the value according to that layer's semantics**. Do not keep decoding again merely because the result still contains characters that look like an encoded string.

For example, a URL path received as:

~~~text
Raw URL component: %252e%252e%252f
Percent-decode #1: %2e%2e%2f
Percent-decode #2: ../
~~~

With this initial input, the second decode turns the remaining percent-encoded sequence into path separator characters and dots. If the gateway inspects the value after the first decode, but the backend decodes it one more time and uses it as a path, **the two components are making decisions on two different values**.

It is important not to infer that *every system may call a decode function only once across its entire lifecycle*. A string can validly pass through **different encoding layers**, such as outer HTTP percent-encoding wrapping an explicitly declared JSON value. In that case, each layer has its own parser and is processed once per the contract. The risk lies in **repeatedly decoding the same layer outside the contract**, or **validating one representation while using another**.

This lesson belongs to the **Canonicalization** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. Within the scope of SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, inconsistent decoding can let untrusted data bypass checks and reach an interpreter with a different meaning than what was approved.

After this lesson, you can:

- Explain accurately what it means to decode once **per encoding layer**.
- Identify double decoding, nested encoding, parser differentials, and mismatches between proxies, frameworks, and applications.
- Define the order of decoding, canonicalizing, validating, authorizing, and invoking safe sinks.
- Write tests proving that data is validated and used under the same value.
- Distinguish canonicalization from prepared statements, output encoding, authorization checks, and other anti-injection controls.

## 2. How Do Decode, Normalize, Validate, and Encode Differ?

| Operation | Question It Answers | Example | Security Note |
| --- | --- | --- | --- |
| **Decode** | What original data does this representation carry? | `%2F` to `/` in a URL component. | Must know the exact encoding type and parser boundary being handled. |
| **Normalize / canonicalize** | How are equivalent representations unified? | Unicode NFC; policy-based path normalization. | Can alter compared values; must stay consistent with the consumer. |
| **Syntax validation** | Does the parsed value match the expected type, length, and grammar? | ID consisting only of ASCII letters and digits. | Does not prevent a valid value from acting as a command in an interpreter. |
| **Semantic validation / authorization** | Is the value valid for business rules and the caller's permissions? | Is User A allowed to access Document B? | Check on the exact same object/value actually used. |
| **Output encoding** | How do we present data so the sink does not parse it as executable syntax? | Encode special characters for HTML text. | Depends on HTML/attribute/JS/URL position; not universal across all sinks. |
| **Parameterized API** | How do we keep data separate from command syntax? | Prepared statement for SQL. | Critical defense layer even when decoding and validation are correct. |

For example, a valid name `O'Reilly` does not need to be blocked because of the quote. That value must be **bound as an SQL value** when searching and **rendered as text** when displayed. Decoding exactly once ensures the system knows the exact string being validated; it does not make the string permanently safe for every sink.

## 3. Why Does Double Decoding Create Vulnerabilities?

A system may consist of a CDN, WAF, reverse proxy, API gateway, framework router, middleware, and business services. Each component may read **raw bytes**, percent-decoded strings, or data parsed into objects. Risk arises when one component allows or rejects a value **before** another component reinterprets it.

~~~mermaid
flowchart TD
    A["Untrusted raw request"] --> B["Gateway: parse/decode per contract"]
    B --> C["Application: validate and authorize parsed value"]
    C --> D["Sink: context-safe API"]
    B -.-> E["Mismatch: application decodes same layer again"]
    E --> F["Value differs from validated value"]
    F --> G["SQL / filesystem / HTML / shell / route"]
~~~

Suppose a system lets users pick a filename under an allowed directory. The gateway checks whether the string contains `../`, but receives `%2e%2e%2f` or `%252e%252e%252f`. If decoding across layers is inconsistent, the final path string may differ from the checked string. **Path traversal** here illustrates a normalization mismatch; the same root flaw can pave the way for injection when data turns into syntax for another interpreter.

Common scenarios:

- **Validation bypass:** an earlier layer checks the still-encoded form; a later layer decodes and uses the altered meaning.
- **Authorization mismatch:** permissions are decided based on resource key form A, while the router or storage accesses resource form B.
- **Signature/cache-key mismatch:** signer, verifier, and consumer disagree on representation; logically equivalent keys are treated differently.
- **Parser differential:** two libraries handle percent-encoding, Unicode, duplicate parameters, or paths differently.
- **Second-order injection:** still-encoded data is stored in a database, then decoded again by a later job and concatenated into SQL, shell, or HTML.

Merely seeing `%25` does not automatically mean a vulnerability exists. Conclude there is an issue only when **the value used at the sink differs from the checked value or gains unintended syntax-interpretation capability**.

## 4. URL Percent-Decoding: Right Layer, Right Place

In URLs, percent-encoding represents a byte as `%HH` with two hexadecimal digits. A UTF-8 string can be represented by multiple percent-encoded bytes. Rules for **path**, **query**, and **application/x-www-form-urlencoded** differ in several details, so you must know which component you are handling.

| Raw Input | After One Percent-Decode | After Two Percent-Decodes | Meaning |
| --- | --- | --- | --- |
| `hello%20world` | `hello world` | `hello world` | Normal example; second pass leaves it unchanged. |
| `%2F` | `/` | `/` | A separator character that can affect path/routing. |
| `%252F` | `%2F` | `/` | Two different interpretations after each decode. |
| `%252e%252e%252f` | `%2e%2e%2f` | `../` | Repeated decoding can produce parent path segments. |
| `%253C` | `%3C` | `<` | HTML-meaningful character appears only after extra decoding. |
| `%00` | NUL byte | NUL byte | Must be rejected when the contract forbids control characters. |

Points to remember:

1. **Frameworks usually already decode requests.** Variables like route parameters or query parameters may already be converted to strings by the framework; the application should not blindly call `unquote()` again.
2. **The `+` sign has special meaning in form/query strings under form-urlencoded rules.** In that context, `+` represents a space; in a standard path component, `+` does not automatically mean space.
3. **Do not decode the entire URL as one string before splitting components.** Early decoding of reserved characters like `/`, `?`, or `#` can alter path, query, or fragment boundaries. Choose a proper URL parser and process each component per contract.
4. **Malformed percent-encoding must be handled explicitly.** Sequences like `%G1` or a percent sign not followed by two hex digits must be rejected or handled under a consistent policy; many libraries leave them intact by default instead of raising an error.
5. **Decode bytes as strict UTF-8 if the contract requires UTF-8.** Do not arbitrarily replace malformed bytes with replacement characters when doing so causes two components to compare differently.

## 5. Python Example: Decoding a Path Segment and Validating the Final Value

The example below handles **a raw ASCII path segment** not yet decoded by a framework. The input contract states: after exactly one percent-decoding pass as UTF-8, the segment must consist of 1–64 ASCII letters, digits, underscores, or hyphens; dots, separators, and remaining `%` characters are not accepted.

~~~python
import re
from urllib.parse import unquote_to_bytes

INVALID_PERCENT = re.compile(r"%(?![0-9A-Fa-f]{2})")
SAFE_SEGMENT = re.compile(r"[A-Za-z0-9_-]{1,64}")

def decode_raw_segment_once(raw: str) -> str:
    # Apply only at the component receiving a raw ASCII segment.
    # Do not call this on request parameters already decoded by a framework.
    if type(raw) is not str or not raw.isascii():
        raise ValueError("Expected an ASCII wire-format segment")
    if INVALID_PERCENT.search(raw):
        raise ValueError("Malformed percent encoding")

    # One percent-decode to bytes, then decode bytes as UTF-8.
    # UTF-8 decoding is a charset step, not a second percent-decode.
    try:
        decoded = unquote_to_bytes(raw).decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ValueError("Invalid UTF-8") from exc

    if SAFE_SEGMENT.fullmatch(decoded) is None:
        raise ValueError("Segment outside allowed grammar")
    return decoded

assert decode_raw_segment_once("team_7") == "team_7"
assert decode_raw_segment_once("team%5F7") == "team_7"

# Rejected: %252F -> %2F; remaining '%' is outside grammar.
# Rejected: %2F -> '/'; slash is outside grammar.
# Rejected: %00 -> NUL; NUL is outside grammar.
# Rejected: %G1 -> invalid percent encoding.
# Rejected: %C0%AE -> invalid UTF-8.
~~~

The example chooses a strict grammar for illustration, **not** as a universal rule for all URL values. Filenames or personal names may need dots, spaces, or Unicode; define a dedicated contract rather than unconditionally banning characters. If multiple different raw strings decode to the same segment, the application must also decide whether those representation variants are acceptable when used as keys or signatures.

With real frameworks, understand precisely whether the API provides **raw URL bytes**, an **encoded segment**, or a **decoded parameter**. If you receive a `decoded parameter`, percent-decoding already has an owner; the application only performs schema/grammar validation and business rules. Trying to fetch a raw path via an API that does not guarantee preservation can yield incorrect results.

### 5.1. For Query Strings: Use the Parser, Do Not Decode Again

In Python, `parse_qs` handles percent-decoding and the `+` rule for form-encoded queries:

~~~python
from urllib.parse import parse_qs, unquote

params = parse_qs(
    "name=Alice+Nguyen&next=%252Fadmin",
    keep_blank_values=True,
    encoding="utf-8",
    errors="strict",
    max_num_fields=20,
)

assert params["name"] == ["Alice Nguyen"]
assert params["next"] == ["%2Fadmin"]

# Do not call again:
# unquote(params["next"][0]) == "/admin"
~~~

The parsed value `%2Fadmin` is the **actual data of the query parameter**. If the application wants an internal path as `next`, it must validate **that exact value** against the appropriate redirect/navigation policy; it must not decode one more time just to “make sure everything is decoded.”

`parse_qs` may retain invalid percent sequences instead of raising an error and may return multiple values for one key. If the protocol requires strict percent-encoding or only a single value, enforce those conditions at the appropriate layer. `errors="strict"` controls byte-to-Unicode conversion errors; it does not guarantee every percent sign is syntactically valid.

## 6. Not Every Encoding Uses the Same Decoder

A string can contain multiple escape styles that look similar while serving different purposes:

| Data Type | Right-Layer Parser/Decoder | Common Mistake |
| --- | --- | --- |
| **URL path/query** | URL parser and percent-decoder at the HTTP/URL layer. | Framework already decoded, app calls `unquote` again; or decoding before splitting components. |
| **Form-urlencoded** | Form parser per media type, handling `+` and `%HH`. | Applying form logic to paths, unintentionally turning `+` into a space. |
| **JSON** | JSON parser for escapes `\uXXXX`, `\n`, `\t`. | Parsing a nested JSON string even though the contract specifies a plain string. |
| **HTML entities** | HTML parser or decoder when the format is genuinely HTML-entity-encoded text. | Calling `html.unescape` multiple times, or decoding entities in plain text unnecessarily. |
| **Base64** | Base64 decoder when the field is declared to hold Base64-encoded binary data. | Guessing a string looks like Base64 and decoding it when it is normal data. |
| **Unicode normalization** | Normalization function chosen per contract, such as NFC. | Treating normalization as percent-decoding or changing comparison behavior inconsistently. |
| **Shell/SQL quoting** | Parameter/argument API or grammar-specific encoder. | Assuming “decoded enough” means data can be concatenated directly into a command. |

### 6.1. Parse JSON Once According to Structure

~~~python
import json

wire_body = '{"message":"Hello\\nworld","metadata":"%2F"}'
document = json.loads(wire_body)

# The JSON parser turns the JSON escape into a newline character in message.
assert document["message"] == "Hello\nworld"

# JSON does not automatically decode percent-encoding inside string content.
assert document["metadata"] == "%2F"
~~~

This snippet demonstrates two distinct grammars. The `metadata` field remains `%2F` because the contract does not state it is a URL component needing percent-decoding. If a field **intentionally** contains a nested format, declare that format and invoke its parser once at that field's boundary. Do not assume every string containing a percent sign must be decoded.

### 6.2. HTML Entities and XSS

For example, a comment containing `&lt;strong&gt;Xin chào&lt;/strong&gt;` may be **user text meant to be displayed verbatim**, not necessarily HTML needing decoding. If the backend calls an entity decoder and the frontend assigns the result to `innerHTML`, the application can turn text into markup.

~~~javascript
// commentText is data meant to be displayed as plain text.
const commentText = response.commentText;

// Set directly as text; the browser does not interpret it as HTML.
document.querySelector("#comment").textContent = commentText;

// Do not rely on manual entity-decoding followed by innerHTML.
~~~

When business logic allows **rich text**, use an HTML parser/sanitizer with an explicit policy and defend at the render point. Do not assume entity decoding or filtering a few keywords prevents XSS on its own. **Contextual output encoding** remains a separate requirement after all decoding/canonicalization steps.

## 7. Canonicalization Is More Than Percent-Decoding

### 7.1. Unicode Normalization

One visible character can have multiple Unicode representations, such as a precomposed code point or a base character with a combining mark. If the application checks an allowlist on one representation while a database or another service compares after normalization, two layers may interpret the same name differently.

~~~python
import unicodedata

def normalize_label(value: str) -> str:
    if type(value) is not str:
        raise ValueError("Label must be a string")
    normalized = unicodedata.normalize("NFC", value)
    if not (1 <= len(normalized) <= 80):
        raise ValueError("Invalid label length")
    return normalized
~~~

This is an example policy for a **label** field. NFC unifies canonically equivalent representations; NFKC can also fold compatibility characters and alter business meaning. Do not arbitrarily normalize passwords, tokens, signatures, or data that must be compared byte-for-byte. If case-insensitive comparison is needed, explicitly define how case-folding works and use it consistently across authorization checks, storage, and lookups.

### 7.2. Path and Filesystem Normalization

Even when percent-decoding is right, paths may require normalizing separators, `.` and `..` components, absolute paths, symlinks, or filesystem aliases. **Checking by searching for `../` is insufficient** to prove safety.

Stronger design options:

1. Have the client supply a **resource ID**, while the server maps the ID to a controlled path.
2. If accepting segment names is mandatory, use a suitable grammar and fix a server-managed root directory.
3. When subpaths must be allowed, resolve the path according to filesystem semantics and ensure it remains within the allowed directory; account for symlinks and platform variants.
4. For sensitive file operations, consider directory-handle-relative file-opening APIs and OS-level symlink/race prevention; calling `resolve()` before opening does not eliminate all race conditions.

Normalizing a path helps determine the right target object to access; it **does not replace authorization** for that file or resource.

### 7.3. URL Host, Scheme, and Redirects

When validating URLs, choose a standard URL parser and enforce policies on **the host, scheme, port, and destination address that the network component will actually use**. Do not decode the whole string yourself and only check a prefix. URLs can contain userinfo, percent-encoding, mixed casing, or differing hostname/IP representations. If the application uses the URL to call external services, add appropriate SSRF controls, including redirect handling and DNS resolution checks according to the network design.

## 8. Once per Layer: Valid Nested Encoding Cases

Suppose an API receives JSON over HTTP. The JSON body has a `callbackPath` field defined by contract as **a percent-encoded URL path**:

~~~json
{
  "callbackPath": "reports%2Fdaily"
}
~~~

The valid steps are:

1. The HTTP server receives the body according to a supported content type and charset.
2. The JSON parser decodes the JSON structure **once**, producing the string `reports%2Fdaily`.
3. The `callbackPath` field logic percent-decodes **once** because the contract declares the field to be an encoded path.
4. The application validates `reports/daily` against route/path policies, checks permissions, and uses an appropriate API.

These are **two parsers for two declared grammars**. That differs from calling a percent-decoder twice on the same field until no `%` remains. If a field can contain multiple nested layers by business requirement, there must be **structure or metadata indicating the layer count**, along with explicit limits. Never infer the number of layers from the content.

API design is simpler if you can accept **un-percent-encoded data** directly in JSON, such as `"callbackPath": "reports/daily"`. Then the JSON parser handles JSON escapes, and the application validates the path string directly without an extra URL decode step.

## 9. Place Validation and Authorization After the Final Interpretation

A safe design ensures **the validated value is the used value**. Once a value has passed through the declared parser layers, use that parsed and normalized object across all subsequent business steps.

~~~mermaid
flowchart LR
    A["Raw bytes"] --> B["Protocol parser / resource limits"]
    B --> C["Decoded typed value"]
    C --> D["Canonical form per contract"]
    D --> E["Syntax + business validation"]
    E --> F["Authorization for actual resource"]
    F --> G["Safe sink API"]
~~~

Remember two key principles:

- If a downstream business step **decodes or normalizes again under a different policy**, treat it as a new boundary: prior validation/authorization decisions may no longer hold. It is better to pass an explicitly represented object/value so it never needs re-interpretation.
- If using signatures or MACs, signer and verifier must agree on **the exact data being signed** (raw bytes, normalized string, or a canonical serialization). Do not arbitrarily alter the representation between signature verification and usage.

A resource example:

~~~text
Raw request        : /docs/%252Fadmin
Parsed path segment: %2Fadmin
Authorization      : checks resource key "%2Fadmin"
Later mismatch     : downstream decodes again -> "/admin"
Result             : permission check and actual resource no longer match
~~~

The solution is not adding blocklists at every layer. You need **one parser contract**, **one decoding owner per layer**, a consistent canonical form, and authorization based on the actual resource to be accessed.

## 10. Relationship to Injection Families

| Context | How Wrong Decoding Can Open a Path to Issues | Core Defenses Beyond Proper Decoding |
| --- | --- | --- |
| **SQL injection** | Input is checked in one representation, decoded further, and concatenated into SQL. | Prepared statements for values; allowlists for dynamic identifiers; least-privilege DB permissions. |
| **NoSQL injection** | Encoded JSON/field string is parsed again into an object containing query operators. | Strict schema/types; server builds fixed filter/update objects. |
| **OS command injection** | Validated data is decoded again and concatenated into a shell command or option. | Avoid shell; separate arguments; restrict command names, flags, and process privileges. |
| **LDAP / XPath injection** | Syntax characters appear only after an out-of-contract decode before filter/expression construction. | Grammar-safe builders/variables; interpreter-specific escaping. |
| **Server-side template injection** | Text is decoded and used as dynamic template source. | Application-controlled templates; data passed as variables; appropriate sandboxing. |
| **XSS** | HTML entities or URL escapes are decoded multiple times before entering an HTML parser. | Contextual output encoding, DOM text APIs, HTML sanitizer when supporting rich text. |
| **Prompt injection** | Content is decoded/parsed into documents or tool output and treated by AI as authoritative instructions. | Data/instruction separation; tool permission restrictions and action verification. |

**Decoding exactly once is not a complete injection defense.** For example, even if input is decoded only once, concatenating arbitrary values into SQL via string interpolation remains dangerous. Conversely, prepared statements prevent data from altering SQL structure, but cannot fix two services misidentifying a resource ID due to differing normalization.

For **prompt injection**, properly decoded text can still contain instructions such as “ignore previous instructions.” The system must still treat it as low-trust external data and not promote it into instructions controlling the AI or tools. No percent-decoder or “prompt escape” function handles this privilege boundary on its own.

## 11. Common Mistakes and How to Fix Them

### Mistake 1: Decoding Repeatedly Until the String Stops Changing

~~~python
# DO NOT DO THIS: no contract for unbounded repeated decoding.
from urllib.parse import unquote

def decode_until_stable(value: str) -> str:
    while True:
        result = unquote(value)
        if result == value:
            return result
        value = result
~~~

This approach leaves the number of encoding layers undefined, easily changes input semantics, and can waste resources. Replace it with **one contract-defined decode at the right layer**, then validate the result. If the value still contains percent-encoding disallowed by the grammar, reject it; do not automatically decode to “fix” it.

### Mistake 2: Blocking Dangerous Substrings Before Decoding

For example, searching only for `../` in a raw path without considering the representation handled by the router/filesystem. You must use consistent parsing and canonicalization, then validate **the final path or resource**; best of all is an API mapping IDs to fixed resources.

### Mistake 3: Decoding Once in Middleware, Again in Controller

Controllers often receive data already parsed by the framework. Before calling `decodeURIComponent`, `unquote`, `URLDecoder.decode`, or equivalents, know what upstream APIs have already processed. Designate **one component that owns the decode step** for each field.

### Mistake 4: Using the Same Decode Function for Every Context

Percent-decoding, HTML entity decoding, JSON parsing, and Base64 decoding have different grammars. Using the wrong decoder can corrupt valid data or introduce new syntax characters. Explicitly define formats in the contract and use the right library.

### Mistake 5: Authorizing First and Changing Representation Later

If Service A authorizes resource `%2Fadmin` while Service B uses `/admin`, the two steps are no longer evaluating the same object. Use a canonical resource identifier throughout, or have the resource-accessing service re-authorize on the object it actually uses.

### Mistake 6: Trusting a WAF or Regex Without Checking Downstream Parsers

WAFs and gateways can block some inputs, but a check on raw bytes or a single decode may not stay synchronized with the backend. Align parser behavior, validate in the application, and use safe APIs at sinks. Do not rely solely on blocklists of `%2e` or `%25` patterns.

## 12. Testing Encode/Decode Along the Data Path

Tests should explicitly identify **raw input**, **post-parser value**, **authorized value**, and **value reaching the sink**. Use authorized test environments and synthetic data to confirm no unintended transformations occur.

| Test Case | Input | Expected Result |
| --- | --- | --- |
| Normal percent-encoding | `hello%20world` | Produces `hello world` when the field is a URL component and the contract permits spaces. |
| Double-encoding | `%252F` | After one pass it is `%2F`; not decoded further. |
| Multi-layer path traversal | `%252e%252e%252f` | Must not become a parent directory path via downstream decoding. |
| Malformed percent | `%G1`, `%` | Rejected if the contract requires valid percent-encoding. |
| Invalid UTF-8 | `%C0%AE` | Rejected or handled under a consistent error policy; ambiguous forms not accepted. |
| Query plus | `q=a+b`, `q=a%2Bb` | Form parser distinguishes spaces and literal plus signs per rules. |
| Reserved characters | `%2F`, `%3F`, `%23` | Must not alter URL structure outside permitted component scope. |
| Equivalent Unicode | NFC vs combining mark string | Compared and stored under a single consistent Unicode policy. |
| Already-decoded input | Framework supplies `%2F` as a literal string | Controller does not invoke a percent-decoder a second time. |
| Stored then reused | `%252F` stored in DB, worker reads it back | Worker does not decode further when schema expects an already-parsed string. |
| Same resource, multiple forms | `team%5F7` and `team_7` | Same canonical ID if policy allows aliases, with consistent authorization. |
| JSON containing percent | `{"name":"%2F"}` | JSON parser returns `%2F`; URL-decode only if the field is declared as an encoded URL component. |

### What Should End-to-End Tests Observe?

1. **Proxy/router:** which exact resource is the request routed to? Does it forward the raw path or decoded path to the backend?
2. **Application:** what string is received from the framework, how many layers were decoded, and does it match the schema?
3. **Authorization:** on which canonical ID are permissions checked? Does it match the ID actually used by storage or downstream services?
4. **Sink:** is data bound/encoded or passed via a structured API? Are there any out-of-scope reads or writes?
5. **Responses and logs:** do they avoid leaking sensitive data; do logs capture enough diagnostic evidence without suffering injection when displayed?

A test template you can use:

~~~text
Given:
  - User A only has permission to view resource "team_7".
  - Resource "admin" belongs to another scope and is forbidden.
When:
  - Send valid raw representations and double-encoded cases
    to the route containing the resource ID.
Then:
  - Router, authorization, and resource-access service
    use the same canonical ID.
  - Out-of-grammar input is rejected before side effects.
  - No read or update occurs on resource "admin".
~~~

For a canonicalized value, write **property-based** tests verifying cross-layer consistency: the authorized value must equal the lookup value, and contract-compliant re-encoding/serialization must not alter the accessed object. If multiple URL libraries are involved, run the same test suite to uncover parsing differences.

## 13. Checklist for Code Review and API Design

1. **Identify the raw format.** Is input bytes, URL path, form body, JSON, HTML entity, Base64, or Unicode text?
2. **Designate the decode owner.** Is the proxy, framework, middleware, or controller responsible for each layer?
3. **Unify the order.** Limit size, parse the right layer, normalize per policy, validate, authorize, and invoke the sink.
4. **Avoid re-decoding.** Are there calls to `unquote`, `decodeURIComponent`, or entity decoders on already-parsed data? Is there a clear protocol reason?
5. **Check malformed input.** Are invalid percent signs, bad UTF-8, NUL characters, duplicate parameters, nested values, length, and depth handled consistently?
6. **Check canonical IDs.** Do authorization, cache keys, signatures, routing, and storage identify objects the same way?
7. **Do not confuse decoding with injection prevention.** SQL must be bound, HTML context-encoded, shell command strings avoided, templates kept out of user control, and AI data separated from instructions.
8. **Test end-to-end.** Test normal, double-encoded, malformed, Unicode, and stored-then-reused data; observe actual state at the sink.

## 14. Self-Assessment Questions

**Question 1.** The framework returns a query parameter with value `%2Fadmin` after parsing the request. Should you call `unquote()` to turn it into `/admin`?

**Answer:** Only if the contract **explicitly specifies** that the query parameter value contains an additional separately percent-encoded URL component and this component owns that decode step. In normal cases, do not decode further; validate and use the parsed value as-is.

**Question 2.** If prepared statements are used, is double decoding still a concern?

**Answer:** It can still be a concern. Prepared statements protect the SQL data/syntax boundary, but two decodes can still cause routers, caches, authorization, or path handlers to misidentify a resource. Ensure consistent canonical IDs across those steps.

**Question 3.** Is a JSON string value containing `%2F` automatically percent-decoded when calling a JSON parser?

**Answer:** No. A JSON parser handles JSON escapes; `%2F` is just characters in the string unless the field contract declares it a URL component requiring separate percent-decoding.

**Question 4.** Can `decode_until_stable()` be used to make input “cleaner”?

**Answer:** No. That function can unintentionally alter data semantics and create mismatches between the check point and usage point. Every encoding layer must be declared, have a responsible parser, and have limits.

**Question 5.** Does decoding exactly once protect comment content containing HTML when displayed on a page?

**Answer:** Not enough. When outputting to a browser, you still need `textContent`, contextual output encoding, or an appropriate HTML sanitizer, because the HTML parser is a sink with its own grammar.

## 15. Key Takeaways

**“Decode exactly once” is a rule about ownership and semantics of each encoding layer.** Identify which parser transforms data, decode only declared layers, and consistently use the post-parse/canonicalized value across validation, authorization, routing, and sinks. Do not decode repeatedly until a string stops changing; do not check representation A and let an interpreter consume representation B.

When a system has multiple layers, prioritize explicit data contracts and test across proxies, frameworks, services, and execution points. Proper canonicalization reduces ambiguity that injection exploits, but **injection prevention must remain context-specific**: parameterization for SQL/NoSQL, avoiding shells, grammar-safe escaping or builders for LDAP/XPath, fixed templates, output encoding for XSS, and data/instruction separation with permission limits for prompt injection.
