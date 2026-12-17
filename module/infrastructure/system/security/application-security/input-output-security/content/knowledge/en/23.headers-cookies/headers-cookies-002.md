# Do Not Put Arbitrary Input into Set-Cookie or Location

This lesson belongs to the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** module, in the **Headers and Cookies** chapter. It guides how to handle untrusted data when an application generates `Set-Cookie` and `Location` response headers. These are two headers that can directly affect browser state, login sessions, cookie transmission scope, and navigation targets. Concatenating raw input into these headers can lead to header injection, response splitting, cookie attribute manipulation, open redirects, or data leakage.

The core principle is to treat header values as structured data. Use framework/library APIs to create cookies and URLs, clearly define which components are controlled by the application, validate values against an allowlist, and let the library perform standard-compliant serialization. Never let user data arbitrarily determine cookie names, cookie attributes, schemes, hosts, or redirect targets.

## 1. Why Do Set-Cookie and Location Need Protection?

HTTP response headers are sent before the body. Browsers and intermediaries read headers to decide how to process the response. A user-controlled value concatenated directly into a header can alter the structure of the response.

Two common cases:

- `Set-Cookie` creates or updates a cookie. Cookies can store session identifiers, preferences, or state data. Attributes such as `Domain`, `Path`, `Expires`, `Max-Age`, `Secure`, `HttpOnly`, and `SameSite` determine how the browser stores and sends the cookie.
- `Location` specifies the target to which the browser will navigate when the response uses an appropriate redirect status. If the target is taken arbitrarily from a query, form, storage, or external data, the application can become an open redirect.

The risks are not limited to XSS. Header injection can add other headers, corrupt response content, alter cache behavior, create unexpected cookies, or redirect users to phishing websites. When proxies, gateways, or multiple layers of HTTP parsers are present, inconsistent interpretation can also cause response splitting or request/response desynchronization in certain architectures.

## 2. Header Injection and CRLF

HTTP headers are separated by newline characters according to the protocol. CRLF is the carriage return and line feed pair. If an application allows untrusted data containing these control characters to enter a header value, an attacker may attempt to terminate the current header and inject additional headers or alter the boundary between headers and body.

Example illustrating a header concatenation flaw:

~~~js
const displayName = request.query.name;
response.setHeader("X-Display-Name", displayName);
~~~

This is a custom header, but the same principle applies to `Set-Cookie` and `Location`. If the API does not reject CR/LF or the application builds raw responses manually, input can affect the header structure. Some modern frameworks automatically reject newlines in header values; that behavior should not be treated as the sole control.

Data forms that must be treated as dangerous include:

- Direct CR (`\r`) and LF (`\n`).
- Percent-encoded CR/LF or representations across multiple decoding layers.
- Control characters and sequences that a library might decode before placing into a header.
- Values that are truncated, joined, or normalized differently across gateways, frameworks, and upstream servers.

Do not use regex to strip a few characters and continue trusting raw input. Define what data is permitted in each component, parse according to the proper format, and build headers with structured APIs. If a field is only allowed to be an identifier or enum, use a specific character and value allowlist.

### How Does Header Splitting Differ from Open Redirect?

| Issue | Cause | Impact |
|---|---|---|
| Header injection/response splitting | Input can alter header boundaries or content. | Adding/modifying headers, corrupting responses, unexpected cookies, or unintended cache/security behavior. |
| Open redirect | Application accepts an uncontrolled navigation target. | Phishing, forwarding users to spoofed sites, abusing trust in a legitimate domain. |
| Cookie attribute manipulation | Input can alter the cookie value or attributes. | Overwriting cookies, wrong scope, weakened protection, or affecting sessions. |

An application can suffer from an open redirect even without CRLF. Conversely, header injection can occur in another header even without a redirect. Both header structure and the meaning of the value must be controlled.

## 3. Do Not Concatenate Raw Input into Set-Cookie

Cookie headers have their own syntax. A `Set-Cookie` response header contains a cookie name/value along with optional attributes. Manual string concatenation forces the application to handle delimiters, encoding, quoting, dates, cookie scope, and browser-specific rules on its own.

Insecure example:

~~~js
const name = request.query.name;
const value = request.query.value;

response.setHeader(
  "Set-Cookie",
  name + "=" + value + "; Path=/; SameSite=None"
);
~~~

Here both the name and value are determined by the request. The data can alter how cookies or attributes are separated if not serialized properly. Another mistake is letting users directly control `Domain`, `Path`, `Expires`, `Max-Age`, or `SameSite`, causing cookies to be sent to unintended hosts/paths or weakening policy.

Use the framework's cookie API:

~~~js
response.cookie("theme", validatedTheme, {
  path: "/",
  httpOnly: true,
  secure: true,
  sameSite: "lax",
  maxAge: 60 * 60 * 1000
});
~~~

In this example, the cookie name and attributes are constants controlled by the application; `validatedTheme` is restricted to a set of product values, such as `light` or `dark`. The framework is responsible for serializing the cookie according to its rules. Check the documentation and behavior of the framework in use, especially when setting multiple cookies in one response.

## 4. Cookie Name and Cookie Value

Cookie names should be constants or selected from an internal allowlist. Do not take cookie names from query parameters, form fields, or messages. A cookie name can affect other cookies on the same domain/path and can be used to spoof or overwrite state.

Cookie values must be encoded according to cookie rules, not treated as an arbitrary string. Specifically:

- Do not put CR, LF, or control characters into a cookie value.
- Do not manually concatenate `;`, `,`, or attribute fragments into raw values.
- Use an appropriate cookie/serializer API to encode values.
- Validate type, length, and value domain before serializing.
- Do not store HTML or template source in cookies and render them directly.
- Do not put secrets in cookies without an appropriate protection mechanism.

If an object needs to be stored, serialize it to JSON first, enforce a size limit, and then use a cookie serializer that supports safe encoding. When reading the cookie, parse and revalidate it. Cookies coming from the browser are still untrusted input; users can modify values, replay cookies, or send values not created by the application.

Do not treat Base64, URL encoding, or JSON serialization as encryption or integrity protection. If a cookie carries sensitive data or determines authentication state, use a server-managed random session identifier or a cookie signed/encrypted with a vetted library. Signatures detect tampering but do not hide contents; encryption also requires proper key and nonce management.

## 5. Cookie Attributes Must Be Decided by the Application

Cookie attributes are policy, not free-form input.

| Attribute | Meaning | Recommended Policy |
|---|---|---|
| `Domain` | Specifies the domain to which the cookie can apply. | Omit if subdomain sharing is not needed; do not take from the request. |
| `Path` | Restricts the path for which the browser sends the cookie. | Choose a fixed path by feature; do not treat Path as an authorization boundary. |
| `Expires` | Absolute expiration timestamp. | Compute on the server from configuration or validated business logic. |
| `Max-Age` | Relative lifetime. | Set a reasonable limit; do not let arbitrary input create infinite cookies. |
| `Secure` | Only send the cookie over a secure channel. | Enable in production over HTTPS. |
| `HttpOnly` | Prevents JavaScript from reading the cookie via `document.cookie`. | Enable for session/authentication cookies when JS access is not required. |
| `SameSite` | Controls cookie sending in certain cross-site contexts. | Choose `Lax`, `Strict`, or `None` per business flow; `None` requires `Secure`. |
| `Priority` | Hints cookie retention priority on supporting browsers. | Do not use as a security measure or access control. |

Do not let users send `secure=false`, `httpOnly=false`, or `sameSite=none` and apply them directly. Cookie configuration must come from server policy. Across multiple environments, HTTPS and domain configuration must be managed per deployment environment, avoiding using an untrusted Host header or forwarded host to construct the cookie domain.

### Cookie Prefixes

Some browsers support prefixes such as `__Host-` and `__Secure-` with specific constraints. For example, a cookie whose name starts with `__Host-` requires Secure, Path `/`, and no Domain attribute in compliant browsers. Prefixes can help browsers enforce stricter constraints, but compatibility and support must be verified. Do not add a prefix and assume the cookie is already protected; all conditions of the prefix must be met.

## 6. Multiple Set-Cookie Headers Must Be Handled Properly

A response may need to set multiple cookies. `Set-Cookie` has special semantics: each cookie is normally sent in a separate header field. Do not join multiple cookies into a single comma-separated string as some generic list headers are handled, because the `Expires` attribute can also contain commas and combining them can cause browsers to parse incorrectly.

Use a framework API that supports multiple cookies:

~~~js
response.cookie("session_id", sessionId, sessionCookieOptions);
response.cookie("csrf_token", csrfToken, csrfCookieOptions);
~~~

Or use a proper header-appending API provided by the framework. Do not overwrite a previous cookie with a subsequent `setHeader` call if the API does not support multiple values. Verify that the actual response has separate `Set-Cookie` headers. When reading headers on the server or in test clients, use a multi-value API instead of assuming a single string.

Do not write full cookie headers to logs. Cookies can contain session IDs, CSRF tokens, or personal data. When investigation is needed, log the cookie name, policy version, and success/failure status; redact the value.

## 7. Do Not Put Arbitrary Input into Location

`Location` is commonly used with redirect statuses such as 301, 302, 303, 307, or 308. Its value is typically a URI-reference: an absolute URL or a relative path. If an application takes a value from `next`, `returnUrl`, `redirect`, `continue`, or a similar field and puts it directly into Location, it can become an open redirect.

Insecure example:

~~~js
const next = request.query.next;
response.redirect(next);
~~~

The input could be a URL to an external website, an inappropriate scheme, or a destination outside the flow the user expects. Even if the framework blocks CRLF, an open redirect still exists if it permits a valid but unauthorized URL.

If navigating only to internal pages, prefer a route key allowlist:

~~~js
const redirectTargets = {
  dashboard: "/dashboard",
  orders: "/account/orders",
  support: "/support"
};

function redirectToTarget(request, response) {
  const key = request.query.destination;
  const path = redirectTargets[key] || redirectTargets.dashboard;

  response.redirect(303, path);
}
~~~

The client sends only a business key; the server selects a fixed path. Never let the client determine the host or scheme.

## 8. Parse and Validate URLs Before Using Them as Location

If the product genuinely needs to accept a URL, parse it with a URL parser and apply a specific policy. Do not validate with simple regexes or prefix string checks like `startsWith("https://trusted.example")`. Strings with lookalike hostnames, userinfo, ports, subdomains, or misplaced dots can bypass string checks.

Example allowing only a defined set of origins:

~~~js
const allowedOrigins = new Set([
  "https://app.example.test",
  "https://accounts.example.test"
]);

function approvedRedirect(rawValue) {
  if (typeof rawValue !== "string" || rawValue.length > 2048) {
    return null;
  }

  let target;
  try {
    target = new URL(rawValue, "https://app.example.test");
  } catch {
    return null;
  }

  if (target.protocol !== "https:") return null;
  if (!allowedOrigins.has(target.origin)) return null;
  if (target.username || target.password) return null;

  return target;
}

const target = approvedRedirect(request.query.next || "");

if (target) {
  response.redirect(303, target.href);
} else {
  response.redirect(303, "/dashboard");
}
~~~

This is just a policy example. Determine allowed origins from trusted server configuration, not from Host or X-Forwarded-Host which clients can spoof if the proxy trust boundary is not configured. If only a few paths are needed, a path/route allowlist is even stricter than allowlisting an entire origin.

Consider:

- Scheme: usually allow only HTTPS for external targets.
- Origin: compare scheme, host, and port accurately after parsing.
- Hostname: do not use substring checks; handle IDN and canonicalization consistently.
- Userinfo: reject URLs with username/password unless there is a clear use case.
- Port: allow only expected ports.
- Path: if needed, restrict to specific routes.
- Fragment/query: strip or retain as needed; do not carry unintended secrets.
- Relative URL: clearly decide whether to allow them or accept only route keys.
- Redirect chains: avoid redirecting through another internal endpoint that could forward to an external host.

Do not manually decode URLs multiple times before parsing. One layer might decode `%2f`, `%5c`, or control characters while another layer parses differently. Designate a single parse/canonicalize point, then validate on the parsed URL object.

## 9. Relative URLs Also Need a Policy

Relative URLs like `/account` are often suitable for internal redirects, but care is needed with forms starting with `//`, backslashes, paths that can be normalized, or URLs containing a scheme. A relative reference can be resolved by the browser into an absolute URL against the current base.

If using route keys, there is no need to accept relative URLs from users. If accepting paths, parse with a fixed base origin, verify the origin does not change, and confirm the path belongs to the allowed set. Avoid allowing paths that could route through another redirect endpoint without checking the final target.

A simpler approach is to store the server-determined destination in session state bound to a random nonce or key. When the user finishes logging in, the server looks up the key and redirects to the previously verified destination. Do not trust a `returnUrl` sent back from the browser merely because it appears in a legitimate login flow.

## 10. Combining Redirects with Authentication and CSRF

Parameters like `returnTo`, `continue`, or `next` frequently appear in login, logout, password reset, OAuth callback, and payment flows. They can be abused to lead users away from a trusted domain right after they perform a sensitive action.

Controls:

- Redirect only to routes/origins in the allowlist.
- Do not put access tokens, authorization codes, or secrets into uncontrolled target URLs.
- For OAuth/OIDC, validate the redirect URI against registered client configuration and use state/nonce per the protocol.
- Check CSRF and authorization for the action independently of the redirect.
- Do not treat the redirect target as a place to store authentication results or transaction proof.
- Use a redirect status matching request semantics; after POST, 303 is commonly used to switch to GET.
- For temporary redirects, choose 302/303/307 based on the method and desired behavior; do not pick a status solely out of habit.

An open redirect on a legitimate domain can be used in phishing emails or multi-domain redirect chains. Therefore, the allowlist must be checked on the server at the final endpoint generating the Location response.

## 11. Framework and Reverse Proxy Controls

Web frameworks usually provide dedicated cookie and redirect APIs. Use high-level APIs instead of building raw responses manually. However, frameworks differ in how they validate, encode, handle multi-value headers, and configure proxies.

When implementing:

- Identify the official APIs for creating cookies and redirects.
- Read the documentation for the actual framework/runtime version in use.
- Enable error handling if a header value contains CR/LF or invalid characters.
- Do not catch an exception and fall back to raw header construction.
- Verify trusted proxy configuration before using forwarded host/proto.
- Ensure the reverse proxy and application server agree on how headers are parsed.
- Do not let middleware overwrite `Set-Cookie` or `Location` created by handlers.
- Test responses after passing through the proxy/gateway, not just response objects in unit tests.

Some frameworks reject CR/LF in header APIs; some may serialize or normalize in their own way. Verify actual behavior and pin tested versions. Framework CRLF protection does not automatically solve cookie policy or open redirect issues.

## 12. Example of Policy-Driven Cookie and Redirect Implementation

A handler can keep the cookie name, attributes, and routes under server control:

~~~js
const allowedThemes = new Set(["light", "dark", "system"]);
const redirectTargets = {
  dashboard: "/dashboard",
  orders: "/account/orders"
};

function updatePreferences(request, response) {
  const requestedTheme = request.body.theme;
  const theme = allowedThemes.has(requestedTheme)
    ? requestedTheme
    : "system";

  response.cookie("ui_theme", theme, {
    path: "/",
    secure: true,
    httpOnly: true,
    sameSite: "lax",
    maxAge: 30 * 24 * 60 * 60 * 1000
  });

  const destinationKey = request.body.destination;
  const destination = redirectTargets[destinationKey] || redirectTargets.dashboard;

  response.redirect(303, destination);
}
~~~

This example illustrates a basic policy. If a cookie only stores a preference that JavaScript needs to read, HttpOnly might not be enabled for that cookie; however, authentication/session cookies should be designed separately and normally have HttpOnly enabled. Do not reuse the same policy for every cookie just because an API has a sample configuration.

The cookie name `ui_theme`, path, Secure, HttpOnly, SameSite, and expiration are all defined by the server. The user only chooses a theme value from the allowlist and a destination key. If input data is invalid, the application uses a default value or rejects the request per contract.

## 13. Testing Set-Cookie

Tests must check both the serialized value and the final headers received by the client.

### Input and Structure Tests

- Empty, boundary-length, and oversized cookie values.
- Direct and percent-encoded CR, LF, and CRLF.
- Semicolons, commas, spaces, quotes, and Unicode characters.
- Invalid or non-allowlisted cookie names.
- Values encoded exactly once and decoded/parsed consistently.
- Inability to inject or alter `Domain`, `Path`, `Expires`, `Max-Age`, `Secure`, `HttpOnly`, or `SameSite` via input.
- A response setting multiple cookies still emits separate Set-Cookie fields.
- Cookie values do not appear in logs.

### Policy and Browser Behavior Tests

- Session cookies have Secure, HttpOnly, and SameSite per policy.
- Preference cookies have only necessary scope and are not used as server privileges.
- `__Host-`/`__Secure-` prefixes satisfy supporting browser requirements.
- Cookie domain/path does not expand beyond the intended scope.
- Cookies expire or are deleted using the matching name, path, and domain policy.
- Proxies/gateways do not merge or overwrite multiple Set-Cookie fields.

Use HTTP integration tests to inspect raw response headers. Do not inspect only the options object before framework serialization. Browser automation can be used in the test environment to confirm cookies are stored and sent with the right attributes.

## 14. Testing Location and Open Redirects

Cases to test:

- Missing, empty, oversized, or duplicate target parameters.
- Valid and invalid route keys.
- Same-origin absolute URLs, out-of-allowlist origins, and disallowed schemes.
- Relative paths, protocol-relative URLs, and paths with unusual separators.
- Spoofed hostnames containing a trusted domain substring without sharing the same origin.
- URLs with userinfo, different ports, IDNs, or fragments.
- Direct, percent-encoded, and single/double-decoded CR/LF.
- Redirect chains through other internal endpoints.
- POST redirects with 303/307 status matching semantics.
- Checking the final Location header after the reverse proxy.

A good test verifies the response status, the parsed Location, and browser behavior. Do not merely check that the redirect function was called. Confirm the final destination belongs to the policy and no unexpected headers are present.

## 15. Logging, Monitoring, and Error Handling

Do not log raw `Set-Cookie` because it can expose session identifiers, tokens, or personal data. Do not log raw `Location` if the URL has a query containing an authorization code, email, reset token, or secret.

Log instead:

- Request/correlation ID.
- Policy code or selected route key.
- Validation result and rejection reason as a code.
- Allowlisted cookie name, without its value.
- Redirect category or destination ID, without necessarily logging the full URL.
- Framework/runtime version and response serialization outcome when needed for investigation.

If a header value is invalid, reject the operation or use a business default. Do not ignore the error and send a partial response in an ambiguous state. Avoid returning exceptions, stack traces, or internal configuration to clients.

Monitor the count of rejected redirects, cookie policy violations, and header serialization errors. Sudden spikes can indicate broken clients, bots probing endpoints, or a framework change causing incompatibility. Metrics should not use raw URLs or cookie values as labels.

## 16. Common Mistakes

- **String concatenation to build Set-Cookie:** easily creates syntax errors or allows input to alter cookie attributes.
- **Stripping CRLF only:** does not prevent open redirects, cookie scope manipulation, or malformed values.
- **Letting clients pick Domain/Path/SameSite:** loses server control over cookie policy.
- **Manually encoding cookie values:** can encode with wrong rules or double-encode; use an appropriate serializer.
- **Joining multiple Set-Cookie headers with commas:** can cause browsers to misparse attributes.
- **Believing the framework blocks all risks:** CRLF protection does not mean redirect targets and cookie policies are safe.
- **Using prefix strings to verify hosts:** can accept spoofed domains or confusing userinfo.
- **Validating redirects only on the client:** clients can be bypassed; the server must enforce.
- **Using an untrusted Host header to build URLs:** can produce wrong redirects or cookie domains.
- **Logging full cookies/URLs:** easily exposes sessions, reset tokens, or authorization codes.
- **Not testing through the proxy:** middleware or gateways can alter headers after unit tests have passed.

## 17. Implementation Checklist

- [ ] Raw input is never concatenated into `Set-Cookie` or `Location`.
- [ ] Cookie names and cookie attributes are decided by the server or selected from an allowlist.
- [ ] Cookie values are type/length validated and serialized with an appropriate API.
- [ ] CR, LF, and control characters are rejected at the header boundary.
- [ ] Session cookies have Secure, HttpOnly, and SameSite according to the threat model.
- [ ] Domain, Path, Expires, and Max-Age are configured intentionally.
- [ ] Multiple cookies are sent as separate Set-Cookie fields.
- [ ] Cookie values or URLs containing secrets are not logged.
- [ ] Redirects use route keys or a URL parser and origin/path allowlist.
- [ ] Scheme, hostname, port, userinfo, and relative URLs are handled per policy.
- [ ] The server enforces redirect policy; client validation is not relied upon.
- [ ] Host/forwarded headers are trusted only when proxy trust configuration is valid.
- [ ] OAuth/login/reset flows validate redirect URIs, state/nonce, and do not leak tokens.
- [ ] Tests cover CRLF, encoding, duplicate parameters, open redirects, and cookie attributes.
- [ ] Integration tests verify raw responses after the framework and reverse proxy.
- [ ] Validation failures do not fall back to raw headers or return internal details.

## 18. Conclusion

`Set-Cookie` and `Location` are structured response headers that directly affect the browser. Keep cookie names, attributes, and routes under server control; validate values against a schema/allowlist; use the framework's cookie serializer and URL parser; reject CRLF; and inspect final responses through the proxy. Cookie policy must protect sessions and cookie transmission scope. Redirect policy must prevent open redirects and keep targets within the allowed set. Client-side validation never replaces server-side controls.
