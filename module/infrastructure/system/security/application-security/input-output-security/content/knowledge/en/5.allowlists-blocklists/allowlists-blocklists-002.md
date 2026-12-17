# Blocklists Easily Miss Variants and Alternate Encodings

Blocklists typically describe strings or patterns that an application considers dangerous. The approach looks simple: search for a forbidden keyword, character, or snippet and reject the request. However, data can be represented in many ways, decoded across multiple layers, or interpreted by parsers according to distinct rules. A finite blocklist struggles to cover all such variants.

For example, a filter may search for a string in plain text form while a downstream component receives the value after percent-decoding, HTML entity decoding, or Unicode normalization. The filter and the consuming component then do not see the same value. An attacker can exploit this gap to pass data through validation and trigger unintended behavior.

When designing controls for untrusted data entering and leaving an application, a blocklist should only serve as an auxiliary layer to explicit rules. Primary defenses must rely on proper format parsing, consistent canonicalization, allowlist validation, and APIs that separate data from syntax. Output must still be encoded for the target context.

## 1. Why are blocklists hard to make comprehensive?

A blocklist answers the question: “Is a forbidden pattern seen in this string?”. Yet the real security question is usually: “What will the next component interpret this value as, and is that value permitted in this feature?”. These two questions are not equivalent.

There are many reasons why the same meaning can have multiple representations:

- **Case differences:** a component compares case-insensitively, while the blocklist stores only one casing.
- **Different encodings:** characters can be represented with percent-encoding in URLs, HTML entities in HTML, or escape sequences in JSON and programming languages.
- **Multiple encoding layers:** proxies, frameworks, and business code may decode at different times. A filter checking before decoding sees different data than the sink.
- **Unicode:** a character can exist as a precomposed form or a base character plus combining marks; some characters look identical but have different code points.
- **Different separator rules:** operating systems, path libraries, or parsers may interpret forward slashes, backslashes, dots, and whitespace differently.
- **Parser semantics:** a string containing no blocked keywords may still be interpreted as a URL scheme, CLI option, attribute name, or control structure.
- **Differences across layers:** reverse proxies, web servers, frameworks, and applications may parse the same request differently.

This cannot be solved by adding endless patterns to a blocklist. Each new rule may still miss another variant or accidentally block legitimate data.

## 2. Categories of variants commonly missed

### 2.1. Case differences

Some identifiers or keywords are compared case-insensitively. If a blocklist checks only one spelling, other casings may fail to match. However, not all data should be lowercased: passwords, tokens, binary data, and certain identifiers are case-sensitive.

Determine the comparison rules of the destination component itself. For enums or identifiers specified as case-insensitive, normalize using well-defined ASCII or Unicode rules and then compare against an allowlist. Do not arbitrarily change the case of all input.

### 2.2. Percent-encoding and repeated decoding

URLs allow certain characters to be represented via percent-encoding. A request may be decoded at the proxy, web server, framework, or application. If a blocklist runs before decoding while the sink uses the post-decode value, the two layers are inspecting two different representations.

Another design flaw is repeated decoding. Data decoded once may still contain a sequence resembling an escape sequence; a downstream layer decodes again and produces characters the earlier check never saw. Designate a single component responsible for protocol-compliant parsing/decoding, use that result throughout, and reject malformed or ambiguous representations.

Do not call URL decode functions multiple times to “make sure it is clean”. Repeated decoding can alter semantics and introduce discrepancies between a proxy and the application. If the protocol contract forbids a specific encoding form, reject it using clear parsing rules.

### 2.3. HTML entities, JSON escapes, and language escapes

A character can be written using an HTML entity in an HTML document, an escape in JSON, or an escape sequence in a programming language. A blocklist scanning only raw text may not see the character after the parser decodes it.

As a principle: a text filter inspecting content before the HTML parser processes entities does not reliably inspect the final DOM tree. Likewise, a JSON string after parsing has a different value from the JSON character sequence on the wire. Controls must be placed at the right layer: parse the format with a standard parser, validate the parsed value, and encode when placing it into an output context.

### 2.4. Unicode and visually similar characters

Unicode allows certain text to be represented by multiple visually equivalent code point sequences. There are also characters that look similar in shape yet have different code points, zero-width characters, bidirectional text control characters, and special whitespace characters.

This affects account names, domain names, paths, identifier keys, and comparison rules. A blocklist searching only for ASCII characters may miss Unicode lookalikes; yet stripping all non-ASCII characters breaks international names and is not a general-purpose defense.

Choose a Unicode policy per data field. For identifiers requiring equivalence comparisons, you may normalize to NFC or apply defined case-folding rules. NFKC can be useful for certain identifier types but can erase meaningful distinctions; do not apply it indiscriminately to display content or free-form data. For internationalized domain names, use a proper IDNA library instead of writing a custom converter.

### 2.5. Separators and paths

Paths can contain relative segments, OS-dependent separators, encoded characters, or symbolic links. Blocking a string like `..` in raw input does not prove the final path remains inside the permitted directory.

Instead of searching for a dangerous pattern, use the platform's path APIs to construct a canonical path, resolve the real path, and verify it still resides inside the permitted root directory. Account for symbolic links, mount points, and changes between check time and file open time. Prefer opening files with APIs that can confine operations to a root directory or verified handle when supported by the platform.

### 2.6. URL and CLI semantics

A URL may contain no blocked string yet still carry a disallowed scheme or hostname. A value may also be passed safely as a process argument yet be interpreted by the child program as a control option.

For URLs, parse with a standard library and allowlist the scheme, hostname, port, and required components. For CLIs, fix the executable, pass separate arguments rather than a command string, and validate each argument against the program's contract. When the program supports it, use an end-of-options delimiter so subsequent values cannot be mistaken for flags.

## 3. Example: blocklist and parser seeing different data

Suppose an application wants to forbid certain internal paths. A weak approach is to search for the string `admin` in the raw query and allow the request if not found. This approach has several flaws:

- The value may be percent-decoded after the blocklist runs.
- Casing may be handled inconsistently.
- A URL may be interpreted by the parser into a hostname, path, or other component differently than simple string inspection.
- A route may be mapped after normalization, rewriting, or routing at a proxy.

A better design is not to base access decisions on whether a string contains a keyword. Parse the request into a structured route and resource, map the route to a specific permission, and then verify whether the caller has permission to access that resource. If the feature only permits a set of routes, declare an allowlist of allowed routes or handlers.

Illustrative route allowlist example:

~~~ts
const routes = new Map([
  ['/profile', 'profile.read'],
  ['/reports', 'reports.read'],
]);

function requiredPermission(pathname: string): string {
  const permission = routes.get(pathname);
  if (!permission) {
    throw new Error('Route is not allowed');
  }
  return permission;
}
~~~

In a real application, `pathname` must come from a router or URL parser configured consistently with the web server; do not take a raw request string and assume it has been canonicalized. Check resource permissions after the route is resolved.

## 4. Where can blocklists be useful?

Blocklists are not always useless. They can act as a supplementary layer in narrow scenarios with clear rules:

- Rejecting control characters in a field that forbids them, such as CR/LF in a header value.
- Blocking certain file types known to be unacceptable in an upload feature, alongside actual format verification.
- Detecting common attack patterns to log, alert, or apply rate limits.
- Preventing specific special values in a business field with a strict contract.
- Applying supplementary protective policies at a WAF or gateway, where the blocklist is used for detection rather than as the sole trust boundary.

For a blocklist to be useful, clearly define which data is inspected, in which representation, which parser will consume it, and the consequence when a pattern is detected. For fields with a small value domain, an allowlist is usually simpler and more reliable. For free-form content, do not assume you can enumerate every dangerous string.

Blocklists also need to avoid false positives. A string with a sensitive keyword may be legitimate data in product names, articles, source code, or support discussions. Apply policies per field and feature rather than banning keywords globally.

## 5. Defense workflow: parse, canonicalize, validate, use

A solid workflow must ensure the validation step and the usage step see a value with the exact same meaning.

### Step 1: Parse according to the proper format

Use standard protocol or framework parsers to analyze URLs, JSON, multipart payloads, paths, or file formats. Set limits on size, depth, element count, and processing time. Reject malformed data or ambiguous representations not allowed by the contract.

Do not use regex as a substitute for parsers of HTML, URL, JSON, XML, SQL, or binary formats. Regex can be useful for checking a simple field after parsing, but should not be used to replicate the semantics of a complex language.

### Step 2: Canonicalize intentionally

Choose the canonical representation appropriate to the data type:

- URL: use a URL parser; standardize handling of hostname, scheme, port, and path.
- Unicode: choose a normalization/case policy matching the identifier type.
- Paths: use the OS path API and verify the resolved real path.
- Filenames: normalize and generate a separate server-assigned storage name.
- Enum codes: normalize per official rules before allowlist lookup.

Decode per protocol only at the proper layer and the proper number of times. If both a proxy and the application could decode or rewrite, configure and test so both agree. Avoid storing multiple representation variants of the same identifier if doing so creates discrepancies during comparison or authorization.

### Step 3: Validate against allowlists and semantics

After parsing and canonicalizing, confirm the value conforms to the field's contract: type, range, structure, limits, route list, scheme, host, file type, or permitted option set.

Example of validating an enum using an allowlist:

~~~ts
const allowedModes = new Set(['summary', 'detail', 'export']);

function parseMode(value: unknown): string {
  if (typeof value !== 'string') {
    throw new Error('mode must be a string');
  }

  const normalized = value.toLowerCase();
  if (!allowedModes.has(normalized)) {
    throw new Error('unsupported mode');
  }
  return normalized;
}
~~~

This example is only suitable if the `mode` contract specifies case-insensitivity under ASCII rules. Do not apply `.toLowerCase()` to every field or every language. For Unicode identifiers, explicit normalization and case-folding rules must be defined.

Syntactic validation does not replace authorization. A well-formed path can still point to a resource the caller is not authorized to access. An allowlisted hostname can still lead to inappropriate content if the system allows redirects to another destination.

### Step 4: Use APIs that separate data from syntax

Even after validation, keep data as data values when using it:

- SQL: prepared statements and placeholders for values; allowlists for dynamic identifiers.
- Shell: fixed executable, argument array, and `shell: false` when appropriate; validate semantics of the child program.
- HTML: DOM APIs setting text or template auto-escaping; parser-based sanitizer if HTML must be permitted.
- URL: URL API and individual query/path components; check scheme and destination.
- JSON: standard serializer/parser; validate schema and strip sensitive fields.
- Logs: structured logging, control character handling, and redaction.

### Step 5: Encode at the output sink

If data is rendered in output, encode according to the final context. HTML text, HTML attributes, JavaScript, URL components, and other formats each have their own rules. Do not store an HTML-encoded version and then use it for SQL, JSON, or shell. Data should be stored according to its business meaning; encoding happens at the sink.

## 6. Canonicalization is not “lowercasing everything”

Normalization must align with semantics. Overly broad normalization can alter legitimate data or cause identifier collisions.

Keep in mind:

- Do not lowercase passwords, tokens, signatures, or binary data.
- Do not strip Vietnamese diacritics or force usernames to ASCII just to simplify a blocklist.
- Do not apply NFKC to all free-form content; only use it when the identifier policy permits those equivalences.
- Do not blindly decode percent-encoding in every string; parse only according to the protocol being handled.
- Do not use a single normalization function for URLs, OS paths, display names, and identifiers.
- Do not validate a normalized path and then reopen it using a string that could be altered or follow a different symbolic link.

The goal is to produce a canonical representation suited to the data type and ensure validation, authorization, and usage all operate on that same representation.

## 7. Examples by attack surface

### URLs and redirects

Do not use a blocklist to look for a few dangerous schemes in raw URLs. Parse the URL and accept only the required schemes and hosts. For internal redirects, prefer application-controlled relative routes or map destination codes to fixed URLs. Do not let hostname substrings decide permissions.

### Paths and uploads

Do not merely block `..` or slashes in filenames. Generate a server-assigned storage name, use path APIs, verify the real path resides inside the root directory, validate file types via content and parsers, enforce resource limits, store in isolation, and check permissions on every download.

### HTML and XSS

Do not try to enumerate every dangerous tag, attribute, or script string with a blocklist. If only text is needed, render using `textContent` or template auto-escaping. If user-generated HTML is required, use a parser-based sanitizer with an allowlist of tags, attributes, and URL schemes.

### SQL and shell

Do not block a few quote characters or semicolons and then concatenate strings into statements. Use prepared statements for SQL and process creation APIs with separate argument lists for shells. Allowlist dynamic syntactic elements and validate against the program's contract.

### Logs and APIs

Do not simply strip newline sequences with an arbitrary replacement. Use structured logging and framework header APIs, reject disallowed control characters, and redact sensitive data. For APIs, serialize properly, validate schemas, and return only fields the caller is authorized to see.

## 8. Common design mistakes

| Practice | Problem | Better approach |
|---|---|---|
| Blocking a few keywords or characters | Encoding, casing, and Unicode variants may not match | Parse properly, canonicalize, and validate against an allowlist |
| Running a blocklist before decoding while using the post-decode value | Filter and sink evaluate two different representations | One clear parse/decode layer; use the exact same parsed result |
| Decoding repeatedly to find obfuscated patterns | May produce different semantics than the parser or open up double-decoding | Decode exactly once per protocol; reject malformed or ambiguous forms |
| Converting every string to lowercase or ASCII | Corrupts legitimate data, causes collisions, or mismatches parser rules | Field-specific normalization policies |
| Using regex to filter HTML, URLs, or paths | Regex cannot replace parsers and platform rules | Standard parsers, DOM APIs, URL APIs, and path APIs |
| Treating a WAF blocklist as the sole control | Can miss internal paths, stored data, or parser differences | Server- and sink-level controls; WAF only as a supplementary layer |
| Validating then concatenating strings into commands | Valid data can still alter the syntax of another context | Prepared statements, argument arrays, serializers, or structured APIs |

## 9. Review checklist

- [ ] Identify parsers and data representations at every boundary: proxy, web server, framework, application, and sink.
- [ ] Check casing, percent-encoding, HTML entities, JSON escapes, Unicode, and repeated decoding cases.
- [ ] Reject malformed or ambiguous data according to the protocol contract.
- [ ] Canonicalize only per data type rules; do not apply a global transformation.
- [ ] Use allowlists for enums, routes, schemes/hosts, SQL identifiers, file types, and CLI options.
- [ ] Check access permissions on the parsed/canonicalized resource.
- [ ] Use structured APIs to keep data separate from syntax in SQL, shell, DOM, URLs, JSON, and logs.
- [ ] Encode or sanitize for the final context at the sink.
- [ ] Check for path traversal, symbolic links, archive entries, and TOCTOU conditions when handling files.
- [ ] Ensure WAF/blocklists serve only as a supplementary layer; core controls live in the application.
- [ ] Test valid variants, malformed inputs, nested encodings, and stored-then-replayed data.
- [ ] Monitor false positives and update policies without arbitrarily expanding blocklists.

Blocklists can help detect certain known patterns, but they cannot comprehensively define the set of dangerous data across all parsers and representations. Secure design begins with understanding the format, normalizing with proper semantics, accepting only permitted values, and keeping data separate from syntax at the sink. When a blocklist is needed, treat it as a narrowly scoped secondary rule and never place full security trust in finding every variant of a string.
