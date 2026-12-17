# URL Normalization and Percent-Encoding

A URL is a structure composed of multiple components, each with its own interpretation rules. A single URL string can have multiple representations pointing to the same resource; conversely, a small change in a delimiter or decoding behavior can cause a parser to resolve a different resource. Therefore, applications must parse URLs into structured components, normalize according to explicit rules, and enforce policies using the exact same interpretation that the final consumer will apply.

URL normalization and percent-encoding fall under canonicalization for untrusted data entering and leaving an application. They help unify representations, avoid discrepancies across proxies, routers, caches, and applications, and reduce bugs such as path traversal, open redirects, or SSRF. However, syntactic normalization does not itself prove a URL is safe: scheme, host, port, access permissions, and intended usage must still be validated separately.

## 1. URL Structure and Component Boundaries

An absolute URL generally follows the form:

~~~text
scheme://[userinfo@]host[:port]/path?query#fragment
~~~

| Component | Role | Example |
|---|---|---|
| Scheme | Specifies protocol or access method | `https`, `http` |
| Userinfo | Credentials embedded in URL; generally should be avoided | `user:password@` |
| Host | Domain name or server address | `api.example.com` |
| Port | Service port | `:8443` |
| Path | Resource path, composed of segments | `/v1/users/42` |
| Query | Query parameters | `?page=2&sort=name` |
| Fragment | Client-side location or state | `#section-2` |

Characters such as `:`, `/`, `?`, `#`, `[`, `]`, and `@` can act as delimiters in certain positions. Characters `&` and `=` commonly separate parameter pairs in queries per application convention. The same character can be literal data inside one component yet a delimiter inside another.

Consequently, never treat a URL as a generic text string. Parse it into scheme, authority, path, query, and fragment; then apply rules specific to each part. If you only need to add a query parameter, use a query parameter API. If you need to construct a path segment, encode that segment. Avoid manual string concatenation.

## 2. How Does Percent-Encoding Work?

Percent-encoding represents an octet using the `%` character followed by two hexadecimal digits. For example, `%20` represents the octet with hex value `20`. For Unicode text in URLs, text is typically encoded into UTF-8 bytes first, and each byte is represented as `%HH` when needed.

For instance, the character `ế` has a multi-byte UTF-8 representation; a URL can represent those bytes as a percent-encoded sequence. Percent-encoding is an octet-level representation encoding, not security encoding, not encryption, and does not authenticate data origin.

### Reserved and Unreserved Characters

Under the common URI syntax of RFC 3986, the unreserved set consists of ASCII letters, digits, and `-`, `.`, `_`, `~`. The reserved set consists of general delimiters and component-specific sub-delimiters.

| Group | Typical Characters | Meaning During Normalization |
|---|---|---|
| Unreserved | `A-Z`, `a-z`, `0-9`, `-`, `.`, `_`, `~` | Percent-encoded forms can be normalized back to raw characters without changing URI meaning under general syntax |
| Gen-delimiters | `:`, `/`, `?`, `#`, `[`, `]`, `@` | Can delimit components; never decode arbitrarily in arbitrary positions |
| Sub-delimiters | `!`, `$`, `&`, `'`, `(`, `)`, `*`, `+`, `,`, `;`, `=` | Meaning depends on component and application conventions |

A percent-encoded reserved character can carry a different meaning than the raw delimiter character. For example, `/` in a path separates segments; `%2F` may be preserved by one parser as literal data inside a segment, whereas another layer may decode it into `/`. If a proxy preserves `%2F` while a router decodes it, the two layers see different path structures.

The key rule is to encode per component and never decode reserved characters globally. Whether encoded slashes, encoded backslashes, or control characters are permitted must be an explicit policy aligned across proxy, server, and framework.

### Hexadecimal and UTF-8

The two hex digits in `%HH` may be uppercase or lowercase and still represent the same octet. A common canonical form uses uppercase hex digits, such as `%2F`. For Unicode characters, parsers must decode byte sequences as valid UTF-8. Malformed percent-encoding or invalid UTF-8 byte sequences should be rejected per policy rather than repaired differently across layers.

Do not assume every `%` begins valid percent-encoding. For example, a `%` not followed by two hex digits is malformed under percent-triplet rules. Parsers can react differently: raise an error, leave it intact, or replace it. Such discrepancies can create vulnerabilities if validation and consumption layers disagree.

## 3. How Percent-Encoding Differs from Form Encoding

A frequent mistake is assuming `+` always equals a space. In general URI syntax, `+` is a valid literal character and does not inherently mean space. However, the `application/x-www-form-urlencoded` format commonly uses `+` to represent spaces in form/query data parsed under that convention.

| Data | URI Component Encoding | Form URL-Encoded |
|---|---|---|
| Space | Typically `%20` | Typically `+` |
| Literal plus sign | `%2B` | `%2B` |
| `&` inside value | `%26` | `%26` |
| `=` inside value | `%3D` | `%3D` |

Therefore, know whether data is being processed as a path segment, query component, or form body. Never use a form decoder to decode paths, and never blindly turn every `+` in a URL into a space. Doing so can corrupt valid values or introduce cross-layer differentials.

For example, if a query parser interprets `q=a+b` as `a b`, while another component treats `+` as a literal plus sign, the two components process the same request differently. Use a unified parser and define explicit rules for query parameters.

## 4. URL Normalization: Producing a Consistent Representation

Normalization brings a URL into a stable form according to a defined set of rules. For HTTP(S) URLs, steps commonly considered include:

1. Parse the URL using the platform's standard parser and determine whether it is absolute or relative. If relative, resolve it against a trusted base URL.
2. Normalize the scheme to lowercase, e.g., `HTTPS` to `https`.
3. Normalize the hostname according to domain rules, including lowercasing and IDNA/Punycode when Unicode is present.
4. Handle default ports per scheme, such as the default port for HTTPS, per parser and protocol rules.
5. Normalize percent triplets, such as uppercasing hex digits; percent-encoded unreserved characters may be decoded per URI policy.
6. Resolve dot segments in paths using the exact same rules as the router or server.
7. Preserve query semantics, including order and repeated parameters, unless the application contract specifies explicit normalization.
8. Determine whether fragments are needed by the feature; fragments are generally not sent in HTTP requests to the server.

Not every application needs to implement every step manually. Use the platform-supported URL parser, then enforce explicit policies on the components under control. Some environments use the WHATWG URL parser, while other libraries follow RFC 3986 interpretations; never assume they behave identically on malformed or unusual URLs.

### Hostname, Scheme, and Port

Schemes and hostnames are case-insensitive for identification. Hostnames can contain Unicode and are converted via IDNA for comparison or transport. Comparing hosts as raw strings can miss equivalent forms or mistakenly accept a hostname containing confusable characters.

Default ports and explicit ports can be normalized by a parser to the same URL form. Nevertheless, access policies should check allowed ports explicitly. Never assume every HTTPS URL is trustworthy; host and port still determine the connection destination.

Avoid URLs containing userinfo in features that do not require embedded credentials. A string like `trusted.example@attacker.example` can trick readers into thinking the part before `@` is the hostname, whereas the parser treats it as userinfo and the actual host is the part after.

### Path and Dot Segments

Paths can contain `.` and `..` segments, which carry navigational semantics in many parsers. Some layers normalize them before routing; others decode percent-encoded dots before or after normalization. If layers disagree, paths can escape prefixes or directories that the application intends to restrict.

Never search only for the literal string `../`. Determine how the router actually interprets paths, handle percent-encoded dots and separators under the same rules, and verify the final resource lies within the allowed scope. For filesystems, URL paths and filesystem paths are separate namespaces: after mapping to an OS path, canonicalize with filesystem APIs and check containment on the real path.

### Query and Repeated Parameters

Queries typically take the form of key/value pairs, yet URI syntax does not force every application to interpret queries under a single rule. Frameworks may select the first value, the last value, or build an array when a key appears multiple times.

For instance, `role=user&role=admin` may be interpreted differently by a gateway, a cache, and an application. If one layer inspects the first value while another uses the last value, access controls can be bypassed. Define an explicit policy for duplicate parameters: reject them, accept only a single value, or handle them as an array with an explicit schema.

Do not reorder query parameters or strip duplicate parameters merely to produce a "cleaner" URL if order or multiplicity is meaningful. Some request-signing APIs, caches, and business endpoints depend strictly on exact parameter order or a dedicated canonical string.

## 5. Encode the Right Component, Never the Entire URL

Encoding must occur at the component the data will occupy. The safe approach is to construct URLs via structured APIs:

~~~js
const url = new URL('/search', 'https://app.example');
url.searchParams.set('q', userQuery);
url.searchParams.set('page', String(pageNumber));

const requestUrl = url.toString();
~~~

`URLSearchParams` handles query parameters under form URL-encoded rules, including space representation. Never manually concatenate `?q=` with user data because `&`, `=`, `#`, and other characters can alter query structure.

When placing a value into a path segment, encode that segment individually:

~~~js
const itemId = userSuppliedId;
if (itemId === '.' || itemId === '..' || itemId.length === 0) {
  throw new Error('Invalid path segment');
}
const encodedSegment = encodeURIComponent(itemId);
const url = new URL('/items/', 'https://api.example');
url.pathname = `/items/${encodedSegment}`;
~~~

This example uses `encodeURIComponent` for a single segment. If the ID contract only permits UUIDs or a narrow character set, still validate the ID against that contract. Encoding prevents data from being misinterpreted as delimiters; it does not prove the value is authorized or exists.

In JavaScript, `encodeURI` preserves characters with URL structural meaning and is suited for an already-structured URI; `encodeURIComponent` encodes a single component. Never use `encodeURI` for a single query or path segment value. Conversely, never call `encodeURIComponent` on an entire URL because it will encode required structural delimiters.

Also remember that `encodeURIComponent` is not an HTML encoder. If a URL is inserted into HTML markup as a string, the HTML attribute context must still be protected. When possible, use DOM properties like `link.href = url.href` to avoid building markup strings; if using templates, enable context-appropriate auto-escaping.

## 6. Decode Exactly Once and Avoid Parser Differentials

A safe workflow designates which layer is responsible for parsing and decoding each component. Subsequent validation, authorization, and usage steps must all operate on that same interpretation.

A common bug is repeated decoding:

~~~text
Request containing percent-encoded data
        |
        v
Proxy decodes once
        |
        v
Application decodes again
        |
        v
Previously encoded characters become delimiters
~~~

If validation runs after the first decode while a router or library decodes a second time, the actual value reaching the sink differs from the checked value. Never call `decodeURIComponent` repeatedly to "sanitize" a URL. Parsers should reject malformed percent sequences, and applications must agree explicitly on where decoding happens.

Key parser differentials to check:

- `%2F` and `%5C`: are encoded slashes or backslashes kept inside segments or converted into separators?
- `%2E`: are encoded dots normalized before dot-segment checks?
- `%00` and control bytes: do parsers, filesystems, or C libraries handle null/control characters differently?
- `+` sign: does the query parser use general URI rules or form URL-encoded rules?
- Unicode hostnames: do proxies, DNS resolvers, and applications use the same IDNA rules?
- Duplicate query keys: do layers pick the first value, last value, or a list?
- Backslashes and repeated separators: do routers or the OS treat them as forward slashes?

If a component cannot be configured to share the same rules, reject ambiguous representations or pass a parsed, structured representation across layers. Do not let each layer guess.

## 7. Enforcing URL Policies After Parsing

Canonicalization answers "what value do these representations resolve to?". Validation and authorization answer "is that value permitted for this feature?". Keep these two steps distinct.

For user-supplied destination URLs, a policy may include:

- Allow only required schemes, typically `https:` for external links.
- Allowlist hostnames or origins if the feature only accesses a fixed set of services.
- Validate ports, userinfo, Unicode hostnames, and IP address forms per policy.
- For redirects, redirect only to validated URLs; consider permitting only same-origin relative paths.
- For server-side fetches, defend against SSRF by checking hosts and resolved IP addresses after DNS resolution, rejecting loopback, link-local, or disallowed internal networks, and re-checking redirects and DNS at connection time.
- Never rely on hostname substring checks or URL prefix checks to determine origin.

Example checking an external URL allowing only HTTPS and two fixed hostnames:

~~~js
const allowedHosts = new Set([
  'docs.example.com',
  'support.example.com'
]);

function parseAllowedDestination(input) {
  const target = new URL(input);

  if (target.protocol !== 'https:') {
    throw new Error('Unsupported URL scheme');
  }

  if (!allowedHosts.has(target.hostname)) {
    throw new Error('Destination host is not allowed');
  }

  if (target.username || target.password) {
    throw new Error('URL userinfo is not allowed');
  }

  return target;
}
~~~

This example is a policy check for client-side navigation URLs. It is not a complete SSRF defense for server-side HTTP fetches. For SSRF, verify the actual IP address used by the connection, handle DNS rebinding, validate every redirect, and enforce network egress policies.

## 8. URL Canonicalization in Caching, Routing, and Signatures

Multiple components use URLs as keys or identifiers: reverse proxies, CDN caches, routers, authorization systems, audit logs, and request-signing mechanisms. If components canonicalize differently, the same request can be cached under one key while routed or authorized by the application under a different key.

Risks to evaluate:

- **Cache key mismatch:** cache and origin normalize slashes, percent-encoding, or queries differently, causing responses for one request to be served to another.
- **Authorization mismatch:** middleware inspects an undecoded path while the router uses a decoded path.
- **Signature mismatch:** client and server construct different canonical requests due to query ordering, duplicate keys, headers, or percent-encoding.
- **Audit mismatch:** logs record raw URLs while execution uses normalized URLs, preventing investigators from reconstructing the actual target resource.

For request signing, follow the exact canonical request algorithm specified by the protocol or provider. Never apply ad-hoc rules like "sort all query parameters" or decode every `%HH`; parameter order, duplicate parameters, signed headers, and encoding can be part of the signature. After verifying the signature, do not mutate the request in ways that alter the signed resource.

For caching and authorization, choose a canonical representation, ensure all layers share parsing/normalization rules, and test equivalent URLs alongside semantically distinct URLs. Never rely solely on raw URL strings for authorization comparisons.

## 9. Examples of Common Mistakes

| Anti-Pattern | Why It Is Dangerous | Proper Approach |
|---|---|---|
| Encoding an entire URL with `encodeURIComponent` | Breaks required delimiters and turns the URL into a single component | Parse URL, then encode path/query components individually |
| Using `encodeURI` for query values | Leaves certain query delimiter characters unencoded | Use `URLSearchParams.set` or an appropriate component encoder |
| Decoding the entire path before routing | Encoded slashes or backslashes can become separators | Use a unified parser/router; decode per component and only once |
| Replacing all `+` signs with spaces | Corrupts URI data containing literal plus signs | Use form decoding only for form-encoded formats |
| Checking only for literal `../` | Misses encoded dots, alternate separators, and parser differentials | Canonicalize per the actual parser, then check containment |
| Lowercasing the entire URL | Paths and queries may be case-sensitive per application | Normalize only components defined as case-insensitive by syntax |
| Sorting all query parameters | Can alter duplicate-key semantics or signatures | Preserve semantics; canonicalize only per explicit contract |
| Assuming a parsed URL is safe | Syntactically valid URLs can still use disallowed schemes/hosts/ports | Validate scheme, origin, port, and permissions per purpose |
| Using one parser for checks and another for execution | Two components can see two different resources | Unify parser/canonicalization and run differential tests |

## 10. Implementation and Testing Checklist

- [ ] Parse URLs into components using a supported parser; define handling for relative URLs and base URLs.
- [ ] Define policies for scheme, hostname, port, userinfo, and fragment per feature.
- [ ] Percent-encode by component; never encode an entire URL and never use form decoders for paths.
- [ ] Handle Unicode via UTF-8 and IDNA under consistent rules; reject malformed percent/UTF-8 sequences.
- [ ] Normalize percent triplets and unreserved characters per an explicit rule; never decode reserved delimiters blindly.
- [ ] Align handling of dot segments, encoded slashes/backslashes, and duplicate query keys with routers/proxies.
- [ ] Decode exactly once at the designated layer; ensure no hidden decoding occurs after validation.
- [ ] Validate URLs after parsing against allowlists and enforce authorization independently of canonicalization.
- [ ] For SSRF, check DNS/IPs, redirects, and server-side network egress.
- [ ] For caching, authorization, and signatures, ensure canonical requests/keys are defined accurately and consistently.
- [ ] Test `%2F`, `%5C`, `%2E`, `%25`, `%00`, malformed percent triplets, invalid UTF-8, `+`, `%20`, Unicode hostnames, default ports, and duplicate query keys.
- [ ] Test absolute URLs, relative URLs, protocol-relative URLs, URLs with userinfo, redirect chains, and unusual host forms.
- [ ] Log parsed/canonicalized forms alongside request IDs for investigations, without logging tokens or credentials in URLs.

URL normalization establishes a consistent representation; percent-encoding keeps data separate from component delimiters; validation and authorization decide whether the destination is permitted. When all three responsibilities are ordered properly and share rules across layers, applications avoid parser-differential vulnerabilities while preserving the semantics of valid URLs.
