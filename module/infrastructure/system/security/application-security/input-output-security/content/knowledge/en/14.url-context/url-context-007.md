# Check Decoded Values Before Making Policy Decisions

A URL can represent the same value in multiple ways. A dot, slash, colon, or Unicode character may appear directly or in percent-encoded form. If an application checks the raw string and decodes afterward, the decoded value may carry a different meaning from the value accepted by policy. Conversely, if the entire URL is decoded before parsing, characters that were data inside a component can turn into structural delimiters.

Within the scope of SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, this lesson belongs to the **URL context** chapter and explains how to parse, decode, and check URLs in the proper order. The principle is to split the URL into components according to URL grammar, decode the right component under protocol rules, produce the canonical representation that the application actually uses, and then apply policy to that representation. Do not decode repeatedly and do not let proxies, routers, applications, or downstream services interpret the same value differently.

## 1. Why Must Policy Evaluate Post-Decode Values?

Percent-encoding represents a byte with a percent sign and two hexadecimal digits. For example, a forward slash can be represented as %2F or %2f; a dot can be represented as %2E. A check looking only for raw characters can miss values that emerge after the URL component is decoded.

Examples:

| Input form | After percent-decoding | Meaning that can arise |
|---|---|---|
| %2e%2e | .. | Parent segment in path. |
| %2f | / | Path delimiter. |
| %5c | \ | Windows-style delimiter in some layers. |
| %3a | : | Can create scheme or port delimiter if decoded in the wrong component. |
| %40 | @ | Can affect userinfo parsing if decoded before parsing authority. |
| %3f | ? | Can alter query boundaries if the entire URL is decoded before parsing. |
| %23 | # | Can alter fragment boundaries if decoded at the wrong layer. |

Suppose a policy blocks path segments equal to .. but only checks the raw string. A request with a percent-encoded segment can bypass the check, and then the router or filesystem decodes it into a parent segment. Policy was applied to a different representation from the one used.

Therefore, every policy depending on character meaning must run after the relevant component has been parsed and decoded according to the proper rules. This includes scheme/host allowlists, path checks, resource name checks, determining redirect targets, and deciding whether a URL is permitted.

## 2. Distinguishing URL Parsing, Component Decoding, and Canonicalization

These three steps are related but not synonymous:

| Step | Role | Example |
|---|---|---|
| URL Parsing | Splitting structure into scheme, authority, host, port, path, query, and fragment per a defined parser. | Identifying host and path of an absolute URL. |
| Component Decoding | Decoding percent-encoding within a component per protocol rules. | Decoding a query parameter or a path segment. |
| Canonicalization | Converting values into the standard form used identically by policy and downstream operations. | Normalizing host, resolving dot segments, and determining the final path. |

Do not decode the entire URL string before parsing. For example, %3F inside a path segment is encoded data; if decoded beforehand, it can become a question mark and cause the remainder to be interpreted as a query. Similarly, %23 can turn into a fragment delimiter, %2F can turn into a path separator, and %40 can alter authority parsing.

Safe pipeline:

1. Limit size and validate encoding of the request target.
2. Parse the URL with a standard parser matching the protocol and execution environment.
3. Extract the specific component to inspect.
4. Decode that component the exact number of times and under the exact rules.
5. Canonicalize according to the component's semantics.
6. Apply policy to the canonical value.
7. Use that exact validated value for subsequent operations; do not let downstream layers decode or normalize differently.

Not every policy uses the same data form. Policies on scheme and host need URL components canonicalized by the parser; policies on query parameters need query values decoded under form/query semantics; policies on paths need paths matching actual router and filesystem rules.

## 3. Decode the Right Component, Do Not Decode the Entire URL

A URL has multiple components and each has its own grammar:

- Scheme identifies the protocol type, e.g., https.
- Authority contains host, port, and optionally userinfo.
- Path consists of segments separated by slashes.
- Query contains key/value pairs or data per the application contract.
- Fragment is a client-side identifier, typically not sent to the server in HTTP requests.

Percent-encoding can appear in path, query, and other components under separate rules. Let the URL parser split components before decoding. Then use the API suited to that component.

### 3.1. Query Parameters

In queries following application/x-www-form-urlencoded rules, a plus sign typically represents a space. URLSearchParams implements this interpretation:

~~~js
const url = new URL(
  "https://app.example/search?q=red+shoes&tag=a%2Fb"
);

const query = url.searchParams.get("q");
const tag = url.searchParams.get("tag");

// query is "red shoes"
// tag is "a/b"
~~~

Values returned by URLSearchParams are already decoded under query/form semantics. Do not automatically call decodeURIComponent again. If the original value contained a literal %2F sequence as data, a second decode can turn it into a slash and alter its meaning.

Plus signs do not carry the same meaning in every URL component. In paths, a plus sign is usually a literal plus; in query form encoding, it is typically understood as a space. Do not replace plus signs with spaces across the entire URL.

### 3.2. Path Segments

For paths, parse the path first, split segments by the delimiter used by the router, and apply consistent decoding and policy to each segment. If decoding a segment reveals a slash or backslash, the value can become a different path structure from what the router originally split.

For example, if a segment contains %2F, after decoding it may contain a slash. The application must make an explicit choice: reject encoded separators, keep them as segment data under a documented rule, or let the router handle them per standard semantics. Do not let proxy and backend adopt two different policies.

### 3.3. Authority and Host

Do not decode the entire authority before parsing host and port. Characters like @, :, square brackets, and dots have structural meaning. Use a URL parser to read hostname, port, and username/password. Host policy must apply to the canonical hostname the runtime uses to connect, including case handling and IDN per parser standard.

Do not compare hosts by prefix or substring. For example, checking whether a string starts with trusted.example can mistakenly accept trusted.example.attacker.invalid. Compare exact origin or hostname against a defined allowlist, and check port if required by policy.

## 4. Decode Exactly Once and Prevent Double Decoding

A common mistake is having multiple layers decode the same data. For instance, a value can be encoded in two layers:

1. Raw data contains %252e%252e%252f.
2. The first layer decodes once to %2e%2e%2f.
3. A later layer decodes again to ../.
4. The policy layer and the usage layer saw two different values.

Applications must explicitly specify which layer is responsible for decoding each component. After parsing/decoding, pass processed values across layers as typed values or canonicalized URL/path objects. Do not call decodeURIComponent, URL decode middleware, or custom decoders again.

Do not decode in a loop until the string stops changing. This creates an unbounded number of decode layers and can turn valid data into delimiters or syntax tokens. If a protocol permits multiple encoding layers, the exact count and position of each layer must be specified; if input has more layers than the contract allows, reject it.

It is not necessary to reject every remaining percent sign after one decode. `%` can be valid data. What must be ensured is that no downstream layer silently decodes again. If a library or server unavoidably decodes again, incorporate that behavior into canonicalization before policy or reject ambiguous representations.

## 5. Handling Invalid Percent-Encoding and UTF-8

Not every percent sequence is valid percent-encoding. Error cases include:

- A `%` sign without two following hexadecimal digits.
- Two characters after `%` that are not hexadecimal.
- A byte sequence after percent-decoding that is not valid UTF-8 when the protocol requires UTF-8.
- Overlong encodings or invalid byte sequences replaced with U+FFFD by a permissive decoder.

The safe policy is usually to reject malformed representations rather than attempting to fix or substitute them and continue. If proxy, framework, and application handle malformed encoding differently, a request could be inspected under one value and routed under another.

In JavaScript, decodeURIComponent rejects certain malformed percent-encodings and invalid UTF-8 with a URIError. Catch the error and convert it into a consistent validation response; do not fall back to the raw string:

~~~js
function decodeComponentStrict(rawComponent) {
  try {
    return decodeURIComponent(rawComponent);
  } catch {
    throw new TypeError("URL component has invalid percent-encoding");
  }
}
~~~

This function illustrates decoding a properly separated component. Do not pass an entire URL into the function. For query parameters already parsed by URLSearchParams, do not call this function again.

## 6. Applying Policy After Decoding and Canonicalization

### 6.1. Scheme and Origin

When accepting a URL for navigation or fetching, parse the URL and check scheme, origin, host, and port against an allowlist. Example:

~~~js
function validateDestination(rawValue) {
  const target = new URL(rawValue);
  const allowedOrigins = new Set([
    "https://docs.example.com",
    "https://support.example.com"
  ]);

  if (target.protocol !== "https:") {
    throw new Error("Only HTTPS is allowed");
  }
  if (!allowedOrigins.has(target.origin)) {
    throw new Error("Origin is not allowed");
  }
  if (target.username !== "" || target.password !== "") {
    throw new Error("Userinfo is not allowed in URL");
  }

  return target;
}
~~~

This example accepts only HTTPS absolute URLs whose origins are in the allowlist. If the use case allows relative URLs, specify a trusted base URL before parsing and verify the resulting origin. Do not check using prefix strings like https://trusted.example because the hostname can include an attacker-controlled suffix.

### 6.2. Path Traversal and Dot Segments

Paths can contain dot segments directly or percent-encoded. A policy searching for `../` in raw input will miss encoded variants. Use the exact same parsing and normalization rules as the router or filesystem the application actually uses, then verify the canonical path remains within the permitted scope.

For routes, clarify whether the router normalizes dot segments, encoded slashes, and backslashes. For filesystems, use OS path APIs, resolve the path beneath a trusted root, and check containment. String checks searching for the `../` substring are insufficient to prove a path stays inside the root directory.

Illustrative example checking containment after resolution:

~~~js
import path from "node:path";

function resolveWithinRoot(rootDirectory, canonicalRelativePath) {
  const root = path.resolve(rootDirectory);
  const target = path.resolve(root, canonicalRelativePath);
  const relative = path.relative(root, target);

  if (
    relative === ".." ||
    relative.startsWith(".." + path.sep) ||
    path.isAbsolute(relative)
  ) {
    throw new Error("Path is outside allowed directory");
  }
  return target;
}
~~~

This function assumes canonicalRelativePath has already been decoded and checked against path component policies before calling. Lexical path checks do not address symlinks or TOCTOU; if users can create symlinks or modify the filesystem, verify real paths and design file open operations to avoid check-then-use races. For uploads, server-generated storage names are generally safer and easier to control than using client-sent names as paths.

### 6.3. Redirects and Open Redirect

If an application receives a redirect URL from a query parameter, take the value after the query parser decodes it, parse the URL against a trusted base if relative URLs are permitted, and then validate origin/path. Do not check the raw parameter before decoding. Do not allow an extra decode layer after policy has accepted it.

If the product only needs on-site redirects, allowlist specific internal paths or origins. If external hosts are allowed, use an exact origin allowlist and also consider subsequent redirects from the chosen target. HTML-encoding or URL-encoding does not substitute for redirect policies.

### 6.4. SSRF and Server-Side URL Fetch

When a server fetches a user-supplied URL, policy must consider the actual destination address after DNS resolution, not just the hostname in the string. Validate scheme, hostname, port, userinfo, IP literals, and address ranges; reject loopback, link-local, private, or internal ranges per infrastructure policy. Address DNS rebinding by binding checks to the actual connected address and controlling redirects at every hop. Do not allow clients to specify proxies or out-of-contract connection parameters.

A URL parser canonicalizes syntax, but does not prove the host is safe to connect to. DNS can return multiple addresses or change over time; if one IP is checked and the HTTP client re-resolves afterward, the connection can go to a different address. Use HTTP clients and network egress policies capable of pinning destination addresses, limiting redirects, and blocking internal network access.

## 7. Processing Order in a URL Pipeline

A pipeline should have clear boundaries:

~~~mermaid
flowchart TD
    A["Raw URL or request target"] --> B["Limit bytes and check encoding"]
    B --> C["Parse per URL grammar"]
    C --> D["Separate scheme / host / path / query"]
    D --> E["Decode component per rules"]
    E --> F["Canonicalize component and path"]
    F --> G{"Policy on canonical value"}
    G -- "Reject" --> R["Reject and log safe metadata"]
    G -- "Accept" --> H["Use exact validated value"]
    H --> I["Router / redirect / fetch / filesystem"]
~~~

Not every component needs manual decoding. The URL parser or query parser may already decode certain parts per contract. Before calling a decoder, determine what the parser has already done. Prevent double decoding by explicitly typing/identifying data state: raw URL, parsed URL, decoded query value, canonical path segment. Do not pass everything around as indistinguishable strings.

## 8. Differences Between Proxy, Router, and Application

A request may pass through a CDN, load balancer, reverse proxy, web server, framework router, and business service. Each layer may:

- Decode percent-encoding once or multiple times.
- Normalize slashes, backslashes, and dot segments.
- Reject or preserve malformed percent sequences.
- Decode UTF-8 permissively or strictly.
- Fold case in host or path.
- Interpret encoded slashes as data or separators.

If a WAF checks before decoding while the backend routes after decoding, policy can be bypassed. If the proxy and application decode a different number of times, the same request can map to two different resources. Document clearly which layer parses/decodes, test across the entire path, and configure layers to share the same semantics.

Do not use forwarded headers or URLs reconstructed from untrusted headers as policy inputs unless the proxy is authenticated. Trust forwarded host/proto only from proxies inside the trust boundary with an explicit allowlist configured. For routes protecting resources, authorization must run on the canonical resource identifier/path that the handler actually uses.

## 9. JavaScript Query and Path Example

The following example shows the query parser providing decoded values while paths are handled under segment rules:

~~~js
function readSearchRequest(rawUrl) {
  const parsed = new URL(rawUrl, "https://app.example");

  if (parsed.origin !== "https://app.example") {
    throw new Error("Invalid origin");
  }

  // URLSearchParams already decodes queries under form/query semantics.
  const searchTerm = parsed.searchParams.get("q") ?? "";

  // URL pathname retains percent-encoding in components.
  // Split segments first, then decode each segment exactly once.
  const decodedSegments = parsed.pathname
    .split("/")
    .map((segment) => decodeComponentStrict(segment));

  for (const segment of decodedSegments) {
    if (
      segment === "." ||
      segment === ".." ||
      segment.includes("/") ||
      segment.includes("\\") ||
      segment.includes("\0")
    ) {
      throw new Error("Path segment is not allowed");
    }
  }

  return { searchTerm, decodedSegments };
}
~~~

This illustrates a route whose policy forbids separators inside segments. The WHATWG URL parser may normalize dot segments during URL parsing; therefore, if traversal attempts must be rejected before normalization as well, inspect the raw request target at the boundary with an appropriate parser and still verify the final canonical path. Do not use this example as a complete router; the application must match the exact path rules of the actual server/router.

Additionally, URLSearchParams treats plus signs under form semantics, whereas path segments should not be processed under the same rules. If rawUrl comes from a framework that already parsed/decoded it, do not repeat the decode step on that value.

## 10. Output Encoding a URL Is a Separate Step

After a URL or component has been parsed, canonicalized, and accepted by policy, the application must still produce output for the right context:

- Use URL APIs to build URLs and encode each query/path component.
- Use HTML attribute auto-escaping when placing URLs into href or src.
- Use a JSON serializer when returning URLs in APIs.
- Do not encode an entire URL with a URL component encoder.
- Do not use HTML encoding to decide whether a scheme or host is allowed.

Example building a query parameter:

~~~js
const target = new URL("/search", "https://app.example");
target.searchParams.set("q", userSearchTerm);
const outputUrl = target.href;
~~~

URLSearchParams encodes query values under appropriate rules. If outputUrl is placed in an HTML href, still use DOM APIs or template auto-escaping. If the destination URL comes from external input, policy validation must occur before use.

## 11. Common Design Mistakes

| Mistake | Risk | Fix |
|---|---|---|
| Checking raw URL before decoding | Policy misses encoded separators or dot segments. | Parse, decode components, and canonicalize before relevant policies. |
| Decoding entire URL before parsing | Data characters can become URL delimiters. | Parse first; decode only the right component. |
| Decoding repeatedly across layers | Double encoding can turn into traversal or alter routes. | Assign one decode owner and do not re-decode. |
| Using one decoder for path and query | Plus signs and reserved characters have different semantics. | Use the right parser/API per component. |
| Searching only for `../` | Misses encoded dot segments or alternate separators. | Use router/path canonicalization and containment checks. |
| Comparing hostnames by prefix | Mistakenly accepts hostnames with attacker-controlled suffixes. | Parse and compare exact hostname/origin. |
| Assuming URL parser equals safe host | SSRF can still reach internal IPs or unsafe redirects. | Validate DNS/IP, redirects, and network egress. |
| Letting proxy and backend decode differently | WAF, router, and handler may protect/route different resources. | Unify semantics and test end-to-end. |
| HTML-encoding instead of URL policy | Dangerous schemes or redirect targets are still accepted. | Validate URL semantics, then encode for the final sink. |

## 12. Testing Decoding and Policy

Testing must traverse the exact pipeline from request target to handler or HTTP client. Unit tests for a decoder are necessary but insufficient if a reverse proxy or framework performs its own normalization.

| Group | Test data | Expected result |
|---|---|---|
| Percent hex case | %2f and %2F; %2e and %2E. | Interpreted identically per component rules; policy does not misfire on hex case. |
| Encoded dot | Segments ., .., and percent-encoded variants. | Canonical path does not escape allowed area; consistent reject/normalize policy. |
| Encoded separators | %2F, %5C, and uppercase/lowercase variants. | Does not alter segment boundaries outside policy; proxy/router/backend agree. |
| Double encoding | %252e%252e%252f and %252F. | No out-of-contract second decode layer. |
| Query plus | +, %2B, and %20 in query. | Query parser distinguishes literal plus signs and spaces per semantics. |
| Reserved characters | %3F, %23, %40, %3A, %26, and %3D. | Not decoded before parsing in a way that alters URL structure. |
| Malformed encoding | %, %G0, incomplete or overlong UTF-8 bytes. | Explicitly rejected; no fallback to raw or silent replacement. |
| Host canonicalization | Uppercase host, IDN, trailing dot, userinfo, port, and lookalike hostnames. | Compare origin/hostname per parser and exact allowlist. |
| Redirect | Absolute URLs, relative URLs, unusual schemes, and multi-hop redirect chains. | Only policy-permitted targets are used. |
| SSRF | Loopback, private IP, link-local, IPv6, multi-record DNS, and redirects. | No connections to internal networks or off-policy addresses. |
| Pipeline differential | Same request through CDN/proxy/router/backend. | All layers use the same canonical target and reach the same policy decision. |
| Output context | URLs rendered into href and JSON. | URL policy and output encoding applied independently. |

For path traversal, verify both the path seen by the router and the final filesystem path. For SSRF, check the actual connected address, not just the URL string. For redirects, check every hop if the client follows redirects automatically. Record parser, proxy, and runtime versions in tests to catch behavioral changes after upgrades.

## 13. Design and Review Checklist

1. How is the raw URL size-limited and which standard parser parses it?
2. Is policy applied on raw strings, parsed components, decoded values, or canonical values?
3. Is each URL component decoded under the right grammar and the exact number of times?
4. Has the query parser already decoded; is there any accidental second decode of query values?
5. Does path handling treat encoded slashes, backslashes, dot segments, and NUL under one unified policy?
6. Are malformed percent-encoding and invalid UTF-8 explicitly rejected?
7. Do proxy, WAF, router, and application share the same parse/decode/normalize behavior?
8. Are scheme, hostname, port, origin, userinfo, and redirects allowlisted on canonical values?
9. If the server fetches URLs, are DNS/IP, redirects, and network egress controlled?
10. Can a policy-accepted value be decoded or normalized further by a downstream layer?
11. On output, is the URL encoded for the final context such as HTML attribute or JSON?
12. Do tests include encoded, double-encoded, malformed, mixed-case, and end-to-end pipeline cases?

A URL policy is only reliable when applied to the exact value that the router, redirect handler, filesystem, or HTTP client will use. Parse first, decode the right component, canonicalize under one consistent rule set, and only then decide to allow or reject. Maintaining a single decode owner in the pipeline and testing every layer prevents encoded input from bypassing policy or mutating into a different resource target in a later processing step.
