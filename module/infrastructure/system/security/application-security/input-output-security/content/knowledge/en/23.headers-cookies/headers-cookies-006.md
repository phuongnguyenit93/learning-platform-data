# Decode Cookies Exactly Once

## Objectives

Cookies are data sent back by clients in HTTP requests. An application may use cookies to carry session identifiers, preferences, CSRF tokens, or a business value with a custom format. By contract, a cookie value is opaque data by default; HTTP itself does not specify that every cookie value must be percent-decoded. Some applications choose to percent-encode values before sending, some use Base64URL or signed tokens, and some use random strings that require no decoding.

Bugs arise when multiple layers decode the same value, or when an application decodes the entire Cookie header before splitting individual name-value pairs. A single decode pass can turn an encoded character into a delimiter, dot, slash, or control character. If a subsequent layer decodes or re-parses again, the data may be interpreted differently from the initial check. This can cause validation bypasses, session confusion, incorrect access permissions, path confusion, or parser differentials.

The rule to apply is to determine the exact cookie format, parse the header along cookie boundaries first, and decode only values defined as encoded—exactly once at one owning boundary. Afterward, downstream layers receive the normalized value and do not decode it again. If a cookie is an opaque token, Base64URL, or a format already handled by a library, do not manually apply a URL decoder.

After this lesson, learners will be able to:

1. Explain why cookie values are not URL strings by default and do not automatically require decoding.
2. Distinguish the Cookie request header from the Set-Cookie response header.
3. Parse cookies before decoding values and avoid altering header delimiters.
4. Identify the cookie format and choose the right decoder, or skip decoding when unnecessary.
5. Perform strict single-pass percent-decoding and reject malformed encodings.
6. Avoid double decoding across proxies, frameworks, middleware, and business code.
7. Establish the order of decoding, canonicalization, signature verification, and validation by contract.
8. Test cookies with special characters, nested encodings, duplicate names, and real processing paths.

## 1. Cookie Values Are Opaque Data by Contract

### 1.1. HTTP Does Not Require Every Cookie Value to Be Percent-Decoded

Cookies are exchanged through two headers with different purposes:

~~~http
Set-Cookie: session_id=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
Cookie: session_id=opaque-value; theme=dark
~~~

Set-Cookie is a response header sent by the server to create or update a cookie. Cookie is a request header in which the user agent sends back matching cookie name-value pairs. Attributes such as Path, Domain, Secure, HttpOnly, SameSite, Expires, and Max-Age belong to Set-Cookie; they are not sent back as per-cookie attributes in the Cookie request header.

The HTTP cookie format restricts the set of valid characters in cookie names and values. However, it does not dictate that every value must be URL-encoded. Applications and libraries may choose a specific encoding, so the cookie's contract must be known before decoding.

Examples of different value formats:

| Cookie Value Format | Handling |
|---|---|
| Random session identifier using only safe characters | Use as an opaque identifier; do not URL-decode |
| Base64URL token | Decode Base64URL only when reading the payload per format; do not arbitrarily percent-decode |
| JWT or structured token | Use a token library; do not manually URL-decode segments |
| Application percent-encoded value | Percent-decode exactly once per contract |
| Simple preference string | Parse against the defined schema; do not decode if not encoded |
| Cookie already decoded by framework parser | Do not invoke a decoder a second time |

Do not infer format from whether a value contains percent signs or looks like a URL. Explicitly identify where the cookie is created, which encoder is used, and the server-side parser.

### 1.2. Cookies Are Not Query Strings or Form Fields

The Cookie request header generally consists of semicolon-separated name-value pairs. It does not have the semantics of a query string or application/x-www-form-urlencoded.

One important difference: in form-urlencoded, plus signs can be interpreted as spaces. With standard percent-decoding of cookies under an encodeURIComponent contract, plus signs do not automatically turn into spaces. Using the wrong form decoder can alter the data.

Do not use a query-string parser or form parser for the Cookie header just because both contain name-value pairs. Use a cookie parser compliant with HTTP cookie syntax and verify that library's decoding behavior.

### 1.3. Distinguish Cookie Names and Cookie Values

The cookie name is the token identifying the cookie; the cookie value is the data bound to that name. Do not manually percent-decode cookie names unless specified by the contract. Do not automatically lowercase or alter cookie names during lookup if the application treats names as exact case-sensitive identifiers.

Policy should define:

- Which cookie names the application uses.
- Which cookies are session, preference, CSRF, or other functions.
- Which value formats are accepted for each name.
- Whether percent-decoding or Base64URL decoding is needed.
- Which decoder owns that operation.
- Length limits and validation rules after decoding.

Do not apply the same decoder to every cookie merely because they reside in the same header.

## 2. Parse the Header First, Decode Values Later

### 2.1. Do Not Decode the Entire Cookie Header

The Cookie header contains multiple name-value pairs and delimiters. If the entire header is decoded before parsing, a value containing a percent-encoded delimiter can become a real delimiter.

For example, an application stores preferences with a percent-encoded value:

~~~http
Cookie: prefs=theme%3Ddark%3Bmode%3Dcompact; session_id=abc123
~~~

If the entire header is decoded first, the string can become:

~~~text
prefs=theme=dark;mode=compact; session_id=abc123
~~~

The semicolon that was originally inside the value can now be interpreted by the parser as a new cookie boundary. The header structure has been altered before the parser identifies the cookie pairs.

Proper workflow:

1. Receive the raw Cookie header from the HTTP server.
2. Parse the header according to cookie grammar using an appropriate library.
3. Extract the exact cookie name and its corresponding raw value.
4. Determine whether that cookie requires decoding per contract.
5. If so, decode the value exactly once.
6. Validate the result and pass it forward as a typed value.
7. Do not reassemble into a header string and parse again.

### 2.2. Use a Cookie Parser, Do Not Split Manually by String

Do not write a custom parser by splitting the entire header and manually handling equals signs, quotes, and whitespace. Use the platform's standard cookie parser or a maintained library. Verify how the library handles:

- Multiple cookies in the same header.
- Cookie headers passed as multiple fields or combined by the server.
- Whitespace around delimiters.
- Invalid or malformed values.
- Duplicate cookie names.
- Whether it automatically percent-decodes values.
- How it reports errors when decoding fails.

Do not assume all frameworks share the same behavior. Some libraries decode values by default, while others keep raw values. Without knowing what the parser already did, you cannot decide whether additional decoding is needed.

### 2.3. Duplicate Cookie Names Require a Clear Policy

Browsers can send multiple cookies with the same name when cookies were created with different Paths or Domains. The request Cookie header does not carry complete Path/Domain metadata for each cookie. Therefore, the backend can receive pairs with the same name without always being able to tell which cookie was intended.

For sensitive cookies such as sessions or access privileges:

- Avoid issuing the same cookie name across multiple Paths/Domains unnecessarily.
- Use consistent Path and Domain configurations.
- Determine explicitly whether the parser picks the first value, the last value, or returns multiple values.
- Consider rejecting requests if a sensitive cookie appears multiple times.
- Do not concatenate or arbitrarily choose between values.
- Test actual proxy and framework behavior.

Do not let one layer pick the first cookie while another layer picks the last cookie. Doing so can cause the gateway and the application to authenticate two different sessions.

## 3. Identify the Exact Format Before Decoding

### 3.1. Percent-Encoded Cookies

If an application creates a cookie by percent-encoding a value, the contract must specify:

- The exact encoder used.
- The charset, usually UTF-8.
- Characters encoded and how plus signs are handled.
- The corresponding decoder.
- How malformed percent sequences are handled.
- Length limits before and after decoding.
- Whether the cookie value is signed or encrypted before or after encoding.

Only when this contract exists should a percent-decoder be applied. Do not guess that every string containing %xx was encoded with the same rules.

### 3.2. Opaque Session Identifiers

A good session cookie usually carries a random, unpredictable identifier containing no business data, which the server uses to look up session state. If the identifier is generated from a safe character set such as Base64URL, no percent-decoding is needed.

Do not put arbitrary user data into the session ID. Do not decode a session ID to extract a user ID or role when the design calls for server-side sessions. Session validation, expiry, rotation, and authorization must be performed by the server.

### 3.3. Base64 and Base64URL

Base64URL is a binary-to-text encoding using an alphabet suitable for URL contexts. It is not the same as percent-encoding. Do not call a URL decoder to process Base64URL, and do not call a Base64 decoder before verifying the proper alphabet, padding, and format.

If a cookie contains a Base64URL token:

1. Parse the cookie pair.
2. Preserve the token per the serialization contract.
3. Check length and alphabet.
4. Verify the signature or structure using the token library if applicable.
5. Decode the payload only when required by the verification workflow.
6. Validate claims and expiration.
7. Do not use a decoded payload as authorization proof before verifying the token.

### 3.4. Signed or Encrypted Cookies

Signed cookies typically contain data and a MAC/signature to detect tampering. Encrypted cookies can protect confidentiality and integrity under a specific scheme. The order of operations depends on the format:

- If the signature is computed over the exact serialized bytes of the cookie value, verify against that exact representation before modifying or decoding it.
- If the contract specifies signing over a canonicalized value, apply the exact specified canonicalization and decoder before verifying.
- If a cookie/token library already performs parsing, decoding, or verification, do not repeat that step in business code.
- After verification, still check expiry, audience, issuer, purpose, session state, and access permissions.

Do not reorder verify/decode steps based on guesswork. A single byte difference can produce a different signature; multiple representations can resolve to the same value after decoding. The signing contract must clearly define which representation is protected.

## 4. Decode Exactly Once

### 4.1. A Single Boundary Owns Decoding

Each cookie type needs a single point responsible for transforming the raw transport value into the canonical application value. This boundary can be cookie middleware or a dedicated adapter. Downstream components receive only the parsed and normalized value.

Model:

    Raw HTTP Cookie header
              |
              v
    Cookie parser per HTTP cookie syntax
              |
              v
    Extract exact name-value pair
              |
              v
    Check cookie format per contract
              |
              v
    Decode once if required by contract
              |
              v
    Validate / verify on exact representation
              |
              v
    Canonical typed value for application
              |
              v
    Business logic does not decode again

Do not let controllers, services, repositories, and helpers all call a decoder on the same value.

### 4.2. Single-Pass Percent-Decoding Example

Suppose an application creates a cookie value using a corresponding percent-encoding encoder. A value might contain:

~~~text
%252Faccount
~~~

After the first decode pass:

~~~text
%2Faccount
~~~

If another layer decodes once more, the result becomes:

~~~text
/account
~~~

The value after two decodes has a different meaning from the value after one decode. If validation runs on the first representation or after one decode while the consumer decodes again, controls can be bypassed.

Do not write "decode until unchanged" logic. Do not loop a decoder to try to make every value look readable. The number of decodes must be part of the contract, independent of how many encoding layers appear in the input.

### 4.3. Reject Malformed Encodings

If a cookie is required by contract to be percent-encoded, malformed sequences must be handled according to a clear policy. Examples:

- A % sign without two following hex characters.
- Invalid hex sequences.
- Byte sequences that do not form valid UTF-8 if the contract requires UTF-8.
- Values exceeding size limits after decoding.
- Control characters or delimiters disallowed by the schema.

Typically, sensitive cookies with malformed encoding should be rejected or treated as invalid cookies requiring re-authentication. Do not silently drop invalid characters, replace them with question marks, or attempt partial decoding because other layers may interpret them differently.

### 4.4. Do Not Use a form-urlencoded Decoder

Some decoders convert + signs into spaces because of application/x-www-form-urlencoded semantics. Cookie values do not follow that rule by default.

If a cookie is encoded with encodeURIComponent, use the corresponding decoder or a cookie library with a compatible contract. In JavaScript, decodeURIComponent preserves + as a plus sign; URLSearchParams or form decoders may behave differently. Do not substitute a decoder merely because its function name contains the word URL.

### 4.5. Reserved Characters After Decoding Remain Data

A cookie value may contain percent-encoded delimiters such as semicolons or equals signs. After decoding, those characters belong to the parsed cookie value. Do not concatenate that value into a new Cookie header or re-parse it as a header string.

If the application needs to use the value in another format, pass it through an appropriately structured API. For example, if the value is used as a query parameter, use a URL builder and encode the corresponding component; if displayed, output-encode for the HTML context. Do not reuse cookie decoding as a general sanitization step.

## 5. Canonicalization and Validation After Decoding

### 5.1. Define the Canonical Representation

Canonicalization brings data to a standard representation per contract. For percent-encoded cookies, the canonical representation is usually the UTF-8 value decoded exactly once. For opaque tokens, the canonical representation may be the original serialized token itself. For Base64URL, the canonical representation may be the token string following the specified alphabet and padding rules.

There is no single canonicalization rule for all cookies. Define it per cookie name and format.

### 5.2. Validate After the Specified Canonicalization Step

If data is encoded for transport, business validation normally needs to run on the value decoded per contract. For example, a preference cookie might allow an enum such as light, dark, or system. After decoding once, check the exact enum; do not accept approximate values or trailing content.

For signed tokens, verify the signature against the signed representation before trusting the payload. Then validate claims and session state. Never let one layer verify on a raw value while another layer uses a different decoded value.

### 5.3. Do Not Over-Normalize

Avoid automatic operations such as:

- Decoding multiple times.
- Trimming or stripping control characters without a contract.
- Arbitrary case conversion.
- Unicode normalization outside format rules.
- Replacing + signs with spaces.
- Replacing dots, slashes, or delimiters to "clean" data.
- Converting between UTF-8 and other charsets without specification.

These transformations can cause two components to interpret the same cookie in two different ways. If business logic requires normalization, define the exact canonical form and perform it at a single boundary.

### 5.4. Cookies Are Not an Independent Authorization Source

Decoding exactly once does not prove a cookie is trustworthy. Clients can modify cookie values, send expired cookies, or forge nonexistent cookies. For session cookies, the server must look up a valid session or cryptographically verify the token per scheme. Authorization must check the caller, resource, action, and tenant.

Do not place roles, admin privileges, or approval states into unsigned cookies and trust them directly. If using signed/encrypted cookies, integrity, expiry, audience, and necessary revocation conditions must still be verified.

## 6. Synchronizing Decoding Across Proxies, Frameworks, and Business Code

### 6.1. Check Whether the Parser Automatically Decodes

Many frameworks provide convenient cookie objects. However, library behavior varies: some libraries only parse name-value pairs, some automatically percent-decode values, and some provide both raw and decoded accessors.

Before adding a decoder:

1. Identify the parser library and version running.
2. Read documentation on default decoding and malformed input.
3. Write integration tests with values containing percent sequences.
4. Confirm which middleware runs before controllers.
5. Confirm whether the backend receives raw headers or headers transformed by a proxy.
6. Document which boundary owns decoding.

Do not call decodeURIComponent merely because a variable is named cookieValue. That variable may already have been decoded by the framework.

### 6.2. Do Not Decode at Multiple Layers

An anti-pattern:

~~~javascript
// Middleware
req.cookies.preference = decodeURIComponent(req.cookies.preference);

// Controller
const preference = decodeURIComponent(req.cookies.preference);

// Service
const normalized = decodeURIComponent(preference);
~~~

Decoding at three layers causes the representation to change based on how many times code traverses those layers. An endpoint might pass through different middleware or call a service directly and yield different results.

Better design:

~~~javascript
// Cookie adapter is the sole boundary.
// Parser behavior must be verified before choosing a decoder.
const cookieContext = readAndValidateCookies(request);

const preference = cookieContext.preference; // canonical value
profileService.updatePreference(preference);
~~~

Business services receive parsed and validated values without needing to know about percent signs or transport encodings in the Cookie header.

### 6.3. Proxies Must Not Arbitrarily Decode Cookies

Reverse proxies, WAFs, gateways, or middleware may normalize headers. If one layer decodes the Cookie header and a later layer parses again, delimiters can shift. If the proxy and backend decode different numbers of times, they may authenticate or route based on different values.

Required practices:

- Forward the Cookie header unaltered per standard unless an explicit contract exists.
- Do not use rewrite rules to URL-decode the entire header.
- If a proxy needs to inspect cookies, use a compatible parser and do not mutate raw values outside policy.
- Avoid passing one representation in headers and a different representation in unbound metadata.
- Test across the entire proxy -> gateway -> application chain.

### 6.4. Pass Parsed Values as Typed Representations

If an application has multiple modules, create an explicit adapter or type for processed cookies. For example, distinguish:

- RawCookieValue: value obtained from the parser, not yet application-decoded.
- DecodedCookieValue: decoded exactly once per specific format.
- VerifiedSessionToken: token with verified integrity and basic claims.
- SessionContext: server-side session looked up and checked.

Do not let modules arbitrarily cast raw strings into trusted types. Constructors or factories for verified types should only be invoked after the corresponding checks succeed.

## 7. Consistent Cookie Creation and Issuance

### 7.1. Encode Exactly Once When Creating Cookies

If an application chooses to percent-encode a value before sending, do so once and use the framework's Set-Cookie serializer. Avoid encoding manually and letting the library encode again.

Conceptual example:

~~~javascript
const encodedValue = encodeURIComponent(preferenceValue);

// The cookie serializer must be configured not to encode again,
// or pass the value according to the library's exact contract.
response.cookie("preference", encodedValue, {
  path: "/",
  secure: true,
  httpOnly: true,
  sameSite: "lax"
});
~~~

The example illustrates ordering only. A specific cookie API may automatically encode values. Verify the actual Set-Cookie output and designate a single place to perform encoding. Do not assume every framework behaves the same way.

### 7.2. Prefer Values with a Safe Alphabet

For session identifiers or opaque tokens, prefer formats with a cookie-value-safe alphabet, such as Base64URL or random strings in a library-supported encoding. Then no percent-decoding is needed on the request path.

Do not invent custom encodings if the framework provides standard cookie serializers and parsers. A simple, documented, and tested format reduces client-server bugs.

### 7.3. Configure Cookie Flags

Cookie attributes help mitigate risks related to transport and browser access:

- Secure: send the cookie only over secure connections per user-agent rules.
- HttpOnly: disallow JavaScript access to the cookie via document.cookie.
- SameSite: control certain cross-site cookie transmission scenarios.
- Path and Domain: restrict cookie transmission scope; configure narrowly and consistently.
- Max-Age or Expires: limit lifetime.

These flags do not replace single-pass decoding, validation, or session verification. HttpOnly also does not prevent the browser from sending cookies in requests; it only restricts JavaScript access.

For critical session cookies, consider the __Host- prefix: requires Secure, Path=/, and no Domain attribute per supporting user-agent rules. The __Secure- prefix requires Secure. Verify browser compatibility and actual issuance configuration.

### 7.4. Do Not Confuse Set-Cookie Attributes with Cookie Values

Do not decode or parse Path, Domain, SameSite, Secure, or HttpOnly as part of the cookie value. These attributes belong to the Set-Cookie response header. When the browser sends a Cookie request header, it sends only matching name-value pairs.

When creating multiple cookies, emit each Set-Cookie header via the server's API. Do not join Set-Cookie headers into an arbitrary comma-separated string; Expires can contain commas and improper merging can confuse parsers.

## 8. Error Scenarios and Handling

### 8.1. Malformed Percent-Encoding

If a cookie under a percent-encoded contract contains an invalid sequence, do not attempt partial decoding. For preference cookies, the cookie can be ignored and a safe default used. For sessions or authentication tokens, reject the credential and require a valid authentication flow. Avoid returning detailed errors that reveal parser or token internals.

### 8.2. Decoded Value Exceeding Limits

A short value before decoding can expand into larger or more complex data after processing, especially when formats involve compression or nested encoding. Limit header and raw value size before decoding, then limit decoded length and structure after decoding.

Do not decompress or deserialize complex cookie contents if functionality does not require it. If a token contains a structured payload, use a safe parser and limit depth, field count, and processing time.

### 8.3. Delimiter Characters After Decoding

A value may contain semicolons, equals signs, or other characters after decoding. That must not allow the cookie parser to re-run on the value. Keep it within an independent data field. If the cookie schema disallows those delimiters, reject via validation; do not silently strip characters.

### 8.4. Unicode and UTF-8

If the encoder uses UTF-8, the decoder must verify that byte sequences are valid UTF-8. Do not decode using the machine's or locale's default charset. Do not arbitrarily normalize Unicode if the value is a token, signature, or identifier with a byte-level contract.

For session tokens or signatures, preserve the signed byte representation. Apply Unicode normalization only when the business schema explicitly defines it and it does not alter the representation used for signature verification.

### 8.5. Missing, Expired, or Invalid-Signature Cookies

A missing cookie may be the normal state for an unauthenticated user or an expired cookie. A cookie with an invalid signature or invalid format must never fall back to a default privilege value. Handle according to the authentication contract: treat as unauthenticated, rotate the session, or require re-login.

Do not log raw tokens for investigation. Use request ID, cookie name, error type, parser version, and non-sensitive metadata.

## 9. Safe Implementation Examples

### 9.1. Adapter for Percent-Encoded Cookies

Illustrative JavaScript example. The parseCookieHeader function must be an appropriate cookie parser verified to preserve raw values without auto-decoding:

~~~javascript
function readPreferenceCookie(request) {
  const parsed = parseCookieHeader(request.headers.cookie || "");
  const rawValue = parsed.getSingle("preference");

  if (rawValue === undefined) {
    return "system";
  }

  if (rawValue.length > 512) {
    throw new InvalidCookieError();
  }

  let decoded;
  try {
    // Use only when the cookie-issuing contract specifies
    // the value was percent-encoded exactly once.
    decoded = decodeURIComponent(rawValue);
  } catch {
    throw new InvalidCookieError();
  }

  if (decoded.length > 128) {
    throw new InvalidCookieError();
  }

  const allowed = new Set(["light", "dark", "system"]);
  if (!allowed.has(decoded)) {
    throw new InvalidCookieError();
  }

  return decoded;
}
~~~

Points to maintain:

- The parser splits cookie pairs before decoding.
- getSingle expresses the duplicate-name policy; if the library lacks a similar API, implement duplicate detection explicitly.
- The decoder is called at one boundary only.
- decodeURIComponent does not convert plus signs to spaces.
- Malformed percent or UTF-8 sequences throw an error rather than partially decoding.
- The value is checked against an enum after decoding.
- Services receive the normalized preference and do not decode again.

If the framework parser already auto-decodes, remove the decode step in the adapter and test that behavior. Do not copy the example while assuming the project's parser behaves identically.

### 9.2. Opaque Session Cookies

For session cookies, URL decoding is usually unnecessary:

~~~javascript
function readSessionCookie(request) {
  const parsed = parseCookieHeader(request.headers.cookie || "");
  const token = parsed.getSingle("__Host-session");

  if (token === undefined || token.length > 256) {
    return null;
  }

  if (!isValidSessionTokenAlphabet(token)) {
    return null;
  }

  return sessionStore.lookup(token);
}
~~~

The session store must verify that the session exists, has not expired, has not been revoked, and is bound to the appropriate identity. Do not decode the token if it was created as an opaque identifier. Cookie flags must be configured upon issuance.

### 9.3. Signed Token Cookies

For signed tokens, use a token verification library matching the exact serialization contract:

~~~javascript
function readSignedSessionCookie(request) {
  const parsed = parseCookieHeader(request.headers.cookie || "");
  const serializedToken = parsed.getSingle("session");

  if (serializedToken === undefined) {
    return null;
  }

  // The library handles encoding and verification
  // according to the configured token format.
  const claims = verifyAndParseSessionToken(serializedToken);

  validateExpiryAudienceAndPurpose(claims);
  return loadAuthorizedSession(claims.sessionId);
}
~~~

Do not manually percent-decode before verifying unless the token scheme documentation specifies that the signature is computed on the decoded canonical value. If the library already decodes, do not repeat it at a downstream layer. A valid signature proves only integrity per the key and scheme; expiry, audience, purpose, session state, and access permissions must still be checked.

## 10. Testing and Acceptance Criteria

Testing must prove that cookies are parsed and decoded the exact number of times across the entire pipeline, not just test an isolated decoder function.

### 10.1. Test Dataset

| Case | What to Verify |
|---|---|
| Value needing no encoding | Not decoded or altered |
| Valid percent-encoded value | Decoded exactly once |
| Value containing %25 | Not decoded repeatedly at downstream layers |
| Value containing %3B or %3D | Header parsed first; delimiters do not create new cookie pairs |
| Plus sign | Not converted to space unless required by contract |
| Malformed percent sequence | Rejected per policy, not partially decoded |
| Invalid UTF-8 sequence | Rejected if contract requires UTF-8 |
| Base64URL/JWT | Not arbitrarily percent-decoded |
| Cookie already decoded by framework | Business code does not decode a second time |
| Duplicate cookie name | Deterministic behavior or rejected |
| Oversized value | Limited before and after decoding |
| Invalid signature | Not used as session or privilege |
| Expired cookie | Rejected per session/token policy |
| Proxy and backend | Receive the same representation per contract |

### 10.2. Testing Decode Count and Parser Chain

- Place tests at the cookie parser, middleware, and controller layers.
- Record representations at each boundary using non-sensitive test fixtures.
- Confirm a percent-encoded value is not decoded at two layers.
- Verify the gateway/WAF does not decode the entire Cookie header.
- Verify the parser does not auto-decode if the adapter also decodes.
- Verify the same cookie routed through different endpoints produces the same canonical result.
- Verify services called directly do not re-decode typed values.
- Verify requests with multiple same-named cookies do not produce different selections across layers.

Do not log real cookies in tests or production. Use synthetic fixtures and harmless tokens.

### 10.3. Security and Regression Testing

- Test delimiter injection after decoding.
- Test double-encoded values and canonicalization mismatches.
- Test that signatures are verified on the exact intended representation.
- Test that session cookies are not accepted when malformed or duplicate.
- Test cookie flags on Set-Cookie responses.
- Test Path/Domain scope and prefixes if used.
- Verify proxy, load balancer, and framework upgrades do not change decode behavior.
- Add regression tests for any double-decode or parser-disagreement bugs.

### 10.4. Acceptance Criteria

Controls can be considered complete when:

- Every cookie has a clear format contract.
- The cookie parser separates name-value pairs before any application-level decoding.
- Opaque cookies are not arbitrarily decoded.
- Percent-encoded cookies are decoded only once at a single boundary.
- Malformed encodings and out-of-schema decoded values are rejected.
- No layer re-decodes the canonical value.
- Signature verification uses the exact representation specified by the scheme.
- Duplicate names have a consistent policy.
- Proxies, frameworks, and backends use the same contract.
- Sessions and authorization are still verified server-side.
- Integration tests cover the entire request path.

## 11. Common Mistakes

- **Decoding the entire Cookie header before parsing:** encoded characters can turn into delimiters.
- **Assuming every cookie value is URL-encoded:** many cookies are opaque tokens or Base64URL.
- **Using a query/form parser for the Cookie header:** can alter plus signs and delimiters under different semantics.
- **Double decoding:** can turn a still-encoded string into structural characters at a downstream layer.
- **Decoding until unchanged:** decode count becomes indeterminate and can open bypass paths.
- **Assuming the parser preserves raw values without checking:** frameworks may auto-decode by default.
- **Calling decoders in controllers and services:** each layer creates a different representation.
- **Using a URL decoder for Base64URL or JWT:** confuses encodings and formats.
- **Verifying signatures after modifying bytes:** the signature may no longer protect the actual representation.
- **Verifying on raw while consuming a different decoded value:** the check and consumer use different data.
- **Re-parsing a decoded value as a Cookie header:** delimiters inside the value can create new cookie pairs.
- **Picking duplicate cookies in arbitrary order:** proxy and backend may select different sessions.
- **Stripping invalid characters instead of rejecting:** data can be interpreted differently across layers.
- **Using cookies to decide permissions without verification:** client-sent cookies remain untrusted input.
- **Believing HttpOnly replaces all protections:** HttpOnly does not stop cookies from being sent in requests or mishandled by the server.
- **Not testing across proxies and frameworks:** decoder unit tests miss pipeline double decoding.

## 12. Review Checklist

Before reading or issuing cookies, confirm:

- [ ] Cookie name, purpose, and value format are defined for each cookie.
- [ ] Cookie header and Set-Cookie header are verified to be handled separately.
- [ ] Raw Cookie header is parsed with an appropriate cookie parser before decoding.
- [ ] Entire headers are never decoded, and decoded values are never re-parsed as headers.
- [ ] Opaque session IDs, Base64URL, and JWTs are not arbitrarily percent-decoded.
- [ ] If percent-decoding is required, only one boundary owns that operation.
- [ ] The framework parser does not perform extra decoding outside the contract.
- [ ] The decoder matches the defined encoder and charset.
- [ ] Plus signs are not unexpectedly converted to spaces.
- [ ] Malformed percent and UTF-8 sequences are handled under an explicit policy.
- [ ] Length limits are enforced before and after decoding.
- [ ] Decoded values are validated against a schema or allowlist.
- [ ] No repeated decoding steps exist in controllers, services, proxies, or repositories.
- [ ] Signature/MAC verification uses the exact serialized or canonical representation.
- [ ] Duplicate cookie names are handled consistently, especially for session cookies.
- [ ] Cookie flags Secure, HttpOnly, SameSite, Path, Domain, and expiry are configured per the threat model.
- [ ] Sessions and authorization are verified server-side.
- [ ] Logs never write raw cookies, session IDs, tokens, or secrets.
- [ ] Integration tests confirm decode count and representation across the entire proxy/framework chain.

Cookie values must be processed according to their defined format, not guessed from string appearance. Parse the Cookie header first, identify which cookies actually require percent-decoding, decode exactly once at a single boundary, and pass normalized values to downstream layers. For opaque tokens or library-handled cookies, do not decode further. Combining this rule with validation, signature/session verification, a duplicate-cookie policy, and end-to-end testing ensures components interpret the same value and prevents bypasses caused by inconsistent canonicalization.
