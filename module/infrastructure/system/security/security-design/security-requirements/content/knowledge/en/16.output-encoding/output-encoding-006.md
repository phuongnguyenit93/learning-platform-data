# URL encoding

## 1. Why is URL encoding a security requirement?

A URL contains both navigation structure and data. Characters such as `/`, `?`, `&`, `=`, and `#` have syntactic roles in specific positions. If an application concatenates untrusted data directly into a URL, data can be interpreted as new structure.

Suppose a search feature builds a path by string concatenation:

```text
/search?q= + search_term
```

A user enters:

```text
server & sort=admin
```

If concatenated verbatim, the `&` can start another parameter instead of belonging to the search query. The issue is not whether the string "looks dangerous," but that the application failed to preserve the boundary between data and syntax.

URL encoding represents data within the appropriate URL component. In security requirements design, stating "the system must encode URLs" is not enough. The requirement must specify:

- Whether data belongs to a path segment, query name, query value, or fragment.
- Which component receives raw data and owns encoding.
- Charset and serialization conventions, especially handling of spaces and plus signs.
- Which layers parse, decode, normalize, and check authorization.
- Expected outcomes when encountering invalid data or ambiguous representations.

The goal of this lesson is to turn those decisions into verifiable output contracts and acceptance criteria. URL encoding is not a confidentiality encryption, authentication, or authorization mechanism.

## 2. Percent-encoding operates on bytes

### 2.1. Representation form

Percent-encoding represents a byte with a percent sign and two hexadecimal digits:

```text
%HH
```

Examples:

| Data | Percent-encoded representation when treated as data |
|---|---|
| Space | `%20` |
| Plus sign `+` | `%2B` |
| Percent sign `%` | `%25` |
| Ampersand `&` | `%26` |
| Equals sign `=` | `%3D` |
| Hash `#` | `%23` |
| Forward slash `/` | `%2F` |

This table illustrates how characters are represented when they must remain data. It does not mean every character above must always be encoded in every URL position. For example, `/` separating path segments must retain its separator role.

`%2F` and `%2f` represent the same byte. However, systems signing requests, building cache keys, or comparing strings still need a unified representation convention; post-decode equivalence does not make two byte strings identical.

### 2.2. Unicode must be converted to bytes first

For text data using UTF-8:

```text
Unicode character → UTF-8 bytes → percent-encode bytes needing encoding
```

Example:

```text
đ → C4 91 → %C4%91
```

`%HH` cannot be treated as an arbitrary Unicode code point. A single character may require multiple bytes, hence multiple `%HH` groups.

When specifying APIs, clearly state that application-generated query text is serialized with UTF-8 and the receiver interprets it under the same contract. Avoid relying on host default charsets or letting services choose different charsets independently.

### 2.3. Unreserved character set

The following characters are called unreserved in URI syntax:

```text
A-Z a-z 0-9 - . _ ~
```

A component-value encoder may leave this group untouched and percent-encode remaining bytes. However, form-oriented libraries have distinct serialization rules; do not assume every function named "URL encode" returns the exact same string.

More importantly, an encoder does not decide whether data is valid for business rules. The string `..` contains only periods yet can carry special meaning when appearing in a path. That is a path contract and validation concern, not solved merely by running an encoder.

## 3. Encode components, not an already-assembled full URL

Consider the URL:

```text
https://portal.example/catalog/items?q=java&lang=vi#results
```

We can distinguish:

| Component | Example | Design decision |
|---|---|---|
| Scheme | `https` | Usually determined by trusted configuration |
| Authority/host | `portal.example` | Control destination; never take from query encoder |
| Path | `/catalog/items` | Assemble from segments with explicit contracts |
| Query name | `q`, `lang` | Prefer fixed parameter names |
| Query value | `java`, `vi` | Encode value independently with an appropriate mechanism |
| Fragment | `results` | Handled by client; not automatically sent to server in HTTP requests |

An unsuitable approach:

```text
encode("https://portal.example/search?q=" + userInput)
```

The desired approach:

```text
trusted base URL + fixed parameter name + serialize(userInput as a query value)
```

If an entire URL is encoded with a single-value encoder, structural colons, slashes, and question marks are also altered. If nothing is encoded, data can alter structure. To avoid both errors, use URL or URI builder APIs with explicit component parameters.

Function names alone are insufficient for safety. You must know whether the API accepts raw strings or already-encoded strings. A constructor expecting raw components will re-encode percent signs if passed a pre-encoded string.

### 3.1. A path segment is not the entire path

If a business field represents an object name, determine whether it is:

- An opaque identifier within a single segment.
- A hierarchical path spanning multiple segments.
- A display name used only as a query value.

Do not use an encoder for an entire path and accidentally preserve `/` inside data that belongs to a single segment.

Conversely, percent-encoding slashes still does not guarantee a segment stays intact across all layers. Reverse proxies, web servers, and routers may have differing policies for encoded slashes. The contract must state whether to allow or reject them and verify behavior end-to-end.

For object IDs, a more controllable option is constraining the ID format, such as alphanumeric characters plus hyphens, instead of allowing arbitrary path data.

### 3.2. Query values must remain a single value

For example, raw data:

```text
A+B & C=1
```

May be serialized per a query convention using percent-encoding for spaces:

```text
q=A%2BB%20%26%20C%3D1
```

The receiver must recover a single value:

```text
A+B & C=1
```

The `&` and `=` in data must not create additional name/value pairs. Plus signs in data must not turn into spaces.

A query may also contain repeated parameters, such as `tag=a&tag=b`. If the API allows this, model it explicitly as a list. If not allowed, decide whether to reject or how to handle it; encoding does not resolve conflicts between "take first value" and "take last value."

## 4. Distinguish percent-encoding and form encoding

### 4.1. Why do both `%20` and plus signs exist?

In percent-encoding, a space is represented as `%20`.

In the `application/x-www-form-urlencoded` convention, spaces are commonly serialized as `+`, while literal plus signs in data must be encoded as `%2B`.

For the raw string:

```text
A+B C
```

Two representations may be seen:

| Convention | Representation |
|---|---|
| Value encoding using `%20` for spaces | `A%2BB%20C` |
| Form encoding | `A%2BB+C` |

There is no universal rule that `+` in every URL position means a space. That interpretation belongs to form/query parsers applying form conventions; a plus sign in a path does not automatically carry the same meaning.

If encoder and decoder use different conventions, data can be corrupted. Commonly affected fields include search keywords, codes containing plus signs, phone numbers, and tokens issued by another system.

### 4.2. Do not patch strings with ad-hoc replacements

Approaches such as:

```text
replace(" ", "%20")
replace("&", "%26")
```

are not complete encoders. They miss Unicode, percent signs, plus signs, hash signs, and many other cases. Replacement order can also re-encode newly introduced percent signs.

Similarly, do not replace every `+` with a space across an entire URL. That corrupts data in components that do not use form encoding.

Requirements should choose an explicit serializer API and document the convention rather than describing a sequence of character replacements.

## 5. Encode and decode boundaries

### 5.1. "Encode once" must be understood in context

A useful rule is: each data component has exactly one owner responsible for encoding it before serializing into the URL.

This rule does not mean data is never encoded across multiple representation layers. For example, a full URL can be the value of a `returnUrl` parameter inside another URL:

```text
Inner URL: /orders?id=10&view=summary

Outer URL:
/login?returnUrl=%2Forders%3Fid%3D10%26view%3Dsummary
```

The `?` and `&` of the inner URL must become data of the outer query. Each layer has its own contract and must only unwrap its own layer upon interpretation.

What must be prevented is unintended re-encoding at the same layer, or looping decoding until the string "contains no percent signs."

### 5.2. Double encoding

If data already contains:

```text
%2F
```

and is encoded again as raw data, the percent sign becomes `%25`:

```text
%252F
```

This can be the right result if the user genuinely typed the three characters `%`, `2`, `F`. However, it is a bug if code encoded a slash and then a library encoded it again unexpectedly.

Therefore, one cannot conclude a request is malicious solely from `%252F`. You must know the input data, representation layers, and boundary contracts.

Data models should use meaningful names:

```text
rawSearchTerm
serializedQuery
parsedQueryValue
validatedRedirectTarget
```

Avoid a generic `url` variable reused interchangeably for a full URL, a query value, and an encoded string.

### 5.3. Double decoding

Consider the data:

```text
%252e%252e%252f
```

One percent-decode yields:

```text
%2e%2e%2f
```

Another decode can yield:

```text
../
```

If the authorization layer inspects the first representation while the file-reading layer inspects the final representation, the two layers can reach different conclusions about the requested resource.

The design must specify the canonical representation used by resource checks and authorization. Do not call extra decoders on values the framework already decoded, unless the data contract has an explicitly designed nested layer.

For file paths, resource-mapping controls and directory confinement are still required. URL decoding does not replace those controls.

### 5.4. Malformed data

Strings like `%`, `%G1`, or `%2` are not valid percent-encoding sequences. Strings with valid hex percent-encoding can still decode to invalid UTF-8 byte sequences.

For inputs defined as UTF-8 text, the contract should specify:

- Which boundary checks percent-encoding and UTF-8 validity.
- How malformed inputs are rejected with controlled errors.
- Not silently continuing interpretation with another charset.
- Not using differing decode outputs for authorization versus resource access.

If a component must support non-text byte values, model it separately rather than loosely applying UTF-8 requirements to all data types.

## 6. URL encoding does not replace other controls

### 6.1. Scheme and navigation destination controls

A string can be syntactically well-encoded yet still point to a disallowed destination.

For instance, a system has a post-login redirect feature. Encoding `returnUrl` into a query value alone does not ensure a safe redirect target. When using the parsed value, the system must still enforce destination contracts: valid internal paths or origins on an allowlist.

Likewise, URL encoding does not prevent SSRF if the server is allowed to call a user-controlled URL. Controlling scheme, host, port, target address, and redirects belongs to dedicated requirements for outbound requests.

Do not write a requirement:

> Every encoded URL should be unable to lead to open redirect or SSRF.

Write instead:

> The system serializes each query value using the chosen serializer; before redirecting or making outbound requests, apply the feature's destination policy.

### 6.2. URLs placed in HTML add an HTML context

When placing a URL into an `href` attribute, there are two distinct tasks:

1. Construct a URL valid in syntax and destination policy.
2. Represent that URL safely inside an HTML attribute.

Example logical URL:

```text
/search?q=A%26B&lang=vi
```

In HTML source, the `&` separating parameters is typically represented as `&amp;` by an HTML attribute encoder or template engine:

```html
<a href="/search?q=A%26B&amp;lang=vi">Search</a>
```

The browser interprets the HTML entity to obtain the URL value. `%26` belongs inside the `q` value; `&amp;` serves the HTML context. The two mechanisms are not interchangeable.

Do not build HTML strings by inserting arbitrary URLs inside quotes. Prefer attribute-autoescaping templates or DOM APIs using data validated under the appropriate URL policy. Assigning attributes via DOM APIs also does not validate whether schemes or destinations are safe.

### 6.3. URL encoding does not protect secrets

Percent-encoding is a reversible representation, not encryption. Turning:

```text
token=abc+123
```

into:

```text
token=abc%2B123
```

does not make the token more secret. Queries can appear in browser history, logs, monitoring systems, or anywhere URLs are recorded. Credential transmission, lifetime limits, and sensitive data masking require separate design.

URL encoding also does not make a URL safe to log verbatim without sensitive data and log format controls.

## 7. Java example: serializing a query value

### 7.1. Using URLEncoder for its intended purpose

In Java, `URLEncoder` produces form-encoded representations. It is appropriate when the query receiver uses the corresponding convention; do not treat it as a general encoder for paths or entire URIs.

The example below uses the `Charset` overload on Java 10 or later. The base URL and parameter name are constants controlled by the application.

```java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.Objects;

public final class SearchUrls {
    private SearchUrls() {
    }

    public static URI search(String rawSearchTerm) {
        Objects.requireNonNull(rawSearchTerm, "rawSearchTerm");

        String encodedValue = URLEncoder.encode(
                rawSearchTerm,
                StandardCharsets.UTF_8
        );

        return URI.create(
                "https://portal.example/search?q=" + encodedValue
        );
    }

    public static void main(String[] args) {
        URI uri = search("A+B & C=1");
        System.out.println(uri.toASCIIString());
    }
}
```

Expected output:

```text
https://portal.example/search?q=A%2BB+%26+C%3D1
```

A receiver applying the corresponding form/query parser will recover a single `q` value equal to `A+B & C=1`.

Contract points:

- `search` accepts raw, non-percent-encoded data.
- Only the value of the `q` parameter is encoded.
- Charset is explicitly UTF-8.
- Literal plus becomes `%2B`; space becomes `+`.
- `URI.create` accepts an already-serialized URL string; it is not a tool to fix raw query data.

Length limits, business character sets, and empty-field policies must be specified in input requirements. This example illustrates a serialization boundary and does not replace full request handling.

### 7.2. Do not double-decode on the receiving side

With a framework that already parses queries into parameters, the value delivered to the controller is usually already decoded per framework configuration.

Example illustrating the error:

```java
// parsedValue was already parsed/decoded from query by the framework.
// Calling URLDecoder again here can alter data meaning.
String value = java.net.URLDecoder.decode(
        parsedValue,
        StandardCharsets.UTF_8
);
```

If the client sent raw data `%2F`, a proper serializer can produce `%252F`. The server parser recovers `%2F`, which is the intended result of the query layer. Decoding again can turn it into `/`, corrupting the original data.

The fix in the requirement is not "ban percent signs in all data." Specify that controllers receive already-parsed values and must not percent-decode them again, unless a data field has an explicitly documented nested encoding layer.

### 7.3. Builder libraries also require contracts

When replacing string concatenation with a URI builder, identify one of the modes:

| Input mode | Responsibility |
|---|---|
| Builder accepts raw components | Caller passes raw data; builder encodes |
| API accepts serialized URL string | Caller constructs valid string; API parses per contract |
| API accepts encoded components | Caller must ensure proper contextual encoding and avoid re-encoding |

Do not pass `encodedValue` from the earlier example into a builder method documented as accepting raw query values. The library may convert `%` to `%25`, causing unexpected double encoding.

## 8. JavaScript example: distinguishing URLSearchParams and encodeURIComponent

### 8.1. Using URL and searchParams

```javascript
const rawSearchTerm = "A+B & C=1";

const url = new URL("/search", "https://portal.example");
url.searchParams.set("q", rawSearchTerm);

console.log(url.href);
// https://portal.example/search?q=A%2BB+%26+C%3D1

console.log(url.searchParams.get("q"));
// A+B & C=1
```

`URLSearchParams` serializes per form convention, so spaces can appear as `+`. Data passed to `.set()` is raw data.

An approach risking double encoding:

```javascript
url.searchParams.set("q", encodeURIComponent(rawSearchTerm));
```

`encodeURIComponent` produced an encoded string, and then `URLSearchParams` treated the percent signs as data.

### 8.2. encodeURIComponent is not a URL safety validator

```javascript
const encodedValue = encodeURIComponent("A+B C");
// A%2BB%20C
```

This function is useful for representing a single component value under an appropriate contract, but it does not parse or validate a full URL, does not verify origins, and does not replace an HTML attribute encoder.

Moreover, serializers may differ on certain preserved characters. If requests require signatures or exact byte matching, select a specific canonicalization algorithm instead of assuming every library produces identical output.

## 9. Consistent design across proxies, routers, and applications

A request typically traverses multiple layers:

```mermaid
flowchart LR
    A["Client serializes data"] --> B["Gateway / reverse proxy"]
    B --> C["Web server / router"]
    C --> D["Framework parses parameters"]
    D --> E["Resource and authorization checks"]
    E --> F["Execute operation"]
```

Risk appears when layers see two different resources from the same request. For example:

- The gateway preserves encoded slashes while the router decodes them before route selection.
- A filter inspects a string still containing `%2e`, while the file access component uses the decoded string.
- A signature verifier sorts or encodes queries differently from the signer.
- Proxy and backend handle repeated parameters under two different rules.
- Cache treats two URLs as equivalent, while the backend interprets them differently.

Requirements must describe the shared policy and enforcement points. All layers do not strictly need to perform the exact same technical decode step; what must be guaranteed is that no discrepancy alters the resource, permissions, or business data.

### 9.1. Canonicalization and authorization

Canonicalization is choosing a canonical representation for a specific purpose. Do not normalize by decoding every reserved character across the entire URL, as doing so can alter structure.

A contract can specify:

1. The parser splits components per chosen rules.
2. Data components are decoded per proper layer and charset.
3. Validation applies to parsed values.
4. The business resource is resolved from validated values.
5. Authorization and execution use that exact same resource identifier.

For search queries, the post-parse value can be used directly as the search string after validation. For paths leading to files, resource-mapping and file-access controls must be added; do not generalize one normalization recipe for every feature.

### 9.2. Signed URLs or URLs used as cache keys

Two URLs yielding the same data may not share the same byte string:

```text
?q=A%20B
?q=A+B
```

If the query parser uses form conventions, they may produce the same value `A B`. However, a URL signing mechanism comparing raw strings may treat them as different.

Signature contracts must specify serialization algorithm, parameter ordering, repeated parameter handling, percent-encoding, and the exact representation signed. Do not modify a URL after signing unless the algorithm permits it.

Caches also require policies compatible with the backend; do not arbitrarily drop or reorder parameters without determining the effect on request meaning.

## 10. Translating decisions into verifiable requirements

### 10.1. Vague vs. concrete requirements

Vague requirement:

> The system must encode URLs to prevent injection.

Concrete requirement for search:

> The search-link builder must accept keywords as raw text and serialize them into a single query value of parameter q in UTF-8 using form convention. The parameter name and base URL are controlled by the application. After the receiving parser runs, the value of q must equal the accepted input, including plus signs, ampersands, equals signs, and Unicode.

Decoding requirement:

> Controllers receive framework-parsed parameters and must not additionally percent-decode the value of q. Malformed input must be handled with a controlled error at the specified boundary, never silently falling back to another charset.

Path requirement:

> For object routes using an ID in a path segment, the ID must conform to the published format. Gateway, router, and application must apply a consistent policy for encoded slashes and dot segments; invalid requests must not map to a different resource.

These statements have observable conditions and outcomes. They do not promise that URL encoding alone solves every kind of injection.

### 10.2. Risk, requirement, and evidence traceability table

| Risk | Requirement | Acceptance evidence |
|---|---|---|
| Query value creates new parameter | Serialize each value independently | Input containing `&`, `=` yields a single logical value |
| Plus sign turns into space | Encoder and parser share convention | Round-trip preserves `A+B C` |
| Unicode character corruption | UTF-8 charset explicitly specified | Vietnamese values recover intact |
| Double decoding shifts resource | Do not re-decode parsed parameters | Raw string `%2F` remains `%2F` after query layer |
| Proxy/backend discrepancy | Parsing and routing policy verified end-to-end | Layers do not map requests to different resources |
| Redirect to unintended target | Destination checks independent of serialization | Disallowed targets rejected despite valid encoding |
| URL embedded in HTML in wrong context | Encode attribute via template/appropriate API | Data does not break out of attribute or create new attributes |
| Unstable signatures | Canonicalization specified uniformly | Identical logical input produces defined signed representation |

### 10.3. Responsibility assignment

Do not assign broadly "everyone encodes URLs themselves," as callers, SDKs, and servers might all encode the same value.

Responsibilities can be assigned as:

- Business layer provides raw values after appropriate validation.
- Request-building layer handles component serialization.
- Receiving HTTP/parser layer handles parsing and decoding per contract.
- Resource-resolution layer uses parsed values, applying validation and authorization.
- Template layer handles additional encoding for HTML context when rendering links.

SDKs and APIs should explicitly document whether inputs are raw or encoded. In large codebases, data types or wrappers distinguishing raw values from complete URLs can reduce confusion.

## 11. Acceptance scenario suite for URL encoding

The scenarios below are criteria usable when implementing requirements, not test results of a concrete system.

| Data or scenario | Expected result per contract |
|---|---|
| Keyword `java security` | One query value; recovers space accurately |
| Keyword `A+B C` | Literal plus sign and space distinguished |
| Keyword `a&role=admin` | Does not spawn a new `role` parameter |
| Keyword `x#details` | Hash stays in value, does not accidentally create fragment |
| Keyword `đăng nhập` | UTF-8 round-trip preserves text |
| Raw string `%2F` | Remains the three characters `%2F` after one query layer |
| Query with `%`, `%G1`, `%2` | Malformed handling per policy at chosen boundary |
| Bytes invalid under UTF-8 decoding | Does not silently switch charsets or create two interpretations |
| Repeated parameter violating contract | Rejected or handled per published rule |
| Encoded slash in route ID | Causes no resource discrepancy between proxy and backend |
| Nested URL in `returnUrl` | Unwraps exact query layer, then validates redirect target |
| URL displayed in HTML | Complies with both URL contract and attribute context |
| Overly long query | Controlled rejection per defined limit |

### 11.1. Round-trip is necessary but insufficient

A useful property for accepted text values:

```text
parseQuery(serializeQuery(rawValue)) = rawValue
```

This property must apply to the exact chosen serializer and parser, not an arbitrary decoder.

However, a successful round-trip does not prove:

- The URL destination is permitted.
- The user has permission to access the resource.
- The URL contains no sensitive information.
- Proxy and backend agree on routing.
- The link is embedded safely in HTML.

Therefore, also verify query structure, resource identifiers, and end-to-end behavior when the feature traverses gateways/routers.

### 11.2. Select data by boundary

Rather than trying just one "special" string, select data representative of each boundary:

- Query delimiters: `&`, `=`.
- URL delimiters: `?`, `#`, `/`.
- Form differences: space and `+`.
- Encoding: `%`, percent-encoded-like sequences, and Unicode.
- Path normalization: dot segments and encoded slashes per route scope.
- Business policies: empty fields, max length, and malformed IDs.

This selection links each test datum to a concrete requirement rather than vaguely claiming "tested dangerous characters."

## 12. Common mistakes

### 12.1. Encode at input and store long-term

Storing `A%26B` in the database instead of the business value `A&B` binds data to a single output context. When exported to HTML, JSON, or another API, the application may display inaccurately or encode again.

Normally, store the validated original business representation; encode close to URL serialization time. If the system must store an entire serialized URL or a signing string, model it as a distinct data type.

### 12.2. Treating all encoders as equivalent

`URLEncoder`, `URLSearchParams`, `encodeURIComponent`, and URI builders have different contracts. That they all "handle URLs" does not guarantee interchangeability across paths, queries, or signature algorithms.

Identify input, output context, and corresponding decoder rules before choosing an API.

### 12.3. Decoding until no percent signs remain

This breaks representation layers and can alter the resource after validation. Do not design decoding loops conditioned on "string still contains `%`."

If data has nested layers, document the number of layers and each layer's purpose; each component interprets only the layer it owns.

### 12.4. Checking authorization before resolving the exact resource

Checking an encoded path and then opening a file from a differently decoded path can make checks and execution refer to two different resources.

Requirements must bind authorization to the final resource identifier used by the business operation while controlling all preceding transformations.

### 12.5. Assuming percent-encoding makes a URL trusted

An encoded string remains untrusted data until parsed and validated per function. Encoding preserves syntax; validation determines accepted values; destination and authorization checks decide permitted actions. Keep these three responsibilities distinct.

## 13. Conclusion

URL encoding is a way of representing data at URL boundaries, not a general "cleaning" operation. Good design specifies components, charsets, serializers, parsers, and accountable owners for each layer.

A verifiable security requirement must prove data does not alter structure unexpectedly, round-trips preserve values, and processing layers do not resolve to different resources. When URLs are navigated, fetched server-side, or embedded in HTML, the corresponding policies must still be enforced alongside URL encoding.
