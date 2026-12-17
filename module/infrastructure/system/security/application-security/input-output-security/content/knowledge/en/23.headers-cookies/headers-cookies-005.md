# Do Not Use Cookies to Store Arbitrary JSON

Cookies are a lightweight HTTP mechanism for browsers to send back small amounts of state to a website on subsequent requests. Cookies are suitable for session identifiers, a few short preferences, and data with a clear lifecycle. Cookies are not a general-purpose object store, not a request body, and not a safe place to put an arbitrary JSON document.

Storing arbitrary JSON in cookies increases header size across many requests, adds extra serialize/encode/parse steps, easily runs into browser and proxy limits, complicates versioning, and can cause applications to mistakenly trust client-controlled data. Cookies are also sent automatically according to domain, path, and matching attributes; unnecessary data may be sent to more endpoints than intended.

Designs should keep cookies small, purpose-specific, and properly protected. Typically, a cookie should contain only a random, unpredictable session identifier; session state is stored on the server. If stateless client-side sessions are truly required, use a framework-supported cookie session mechanism with a minimal payload, properly designed signing or encryption, short expiration, and a fixed schema. Do not turn every object in the application into a JSON cookie.

## 1. Cookies Are Part of HTTP Headers

The server sends a cookie to the browser via the **Set-Cookie** header. The browser stores the cookie according to attributes such as domain, path, expiry, Secure, HttpOnly, and SameSite. When a subsequent request matches the cookie's scope, the browser sends name-value pairs in the **Cookie** header.

Example:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session_id=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json
~~~

A subsequent request might contain:

~~~http
GET /account HTTP/1.1
Host: app.example.test
Cookie: session_id=RANDOM_OPAQUE_VALUE
~~~

There is an important distinction: attributes like **Path**, **Secure**, **HttpOnly**, **SameSite**, and **Expires** are used by the browser to manage the cookie; they are not sent back in the Cookie header. The server receives the name and value, then must apply corresponding validation and lookup policies.

A cookie is not a typed object. A cookie value is a string conforming to HTTP cookie rules. If an application puts JSON into it, it must serialize JSON to a string, encode unsuitable characters, and then parse it back upon receipt. These steps introduce extra logic and bugs that a small session identifier does not need.

## 2. Why Not Store Arbitrary JSON in Cookies?

A JSON document can contain many fields, arrays, nested objects, Unicode, quotes, backslashes, and user-controlled data. Cookies are sent in request headers; they are not designed to transport large or frequently changing objects.

Main issues:

| Issue | Consequence |
|---|---|
| Cookie size | Browsers, proxies, gateways, or servers impose limits; large cookies can be rejected, evicted, or cause requests to fail |
| Header overhead | Cookies are sent repeatedly on matching requests, including requests that do not need that data |
| Encoding/decoding | JSON must be properly serialized and encoded; parsing can fail or create discrepancies across layers |
| Client-controlled data | Users can modify cookie values; valid JSON does not mean trustworthy |
| Security and privacy | Cookies are not automatically encrypted or signed; data can be read or tampered with without separate measures |
| Duplicate cookie names | Multiple cookies with the same name can appear across domains/paths; parsers or frameworks may pick different values |
| Versioning | Schema changes can leave clients holding old cookies, causing parse or compatibility errors |
| Caches and logs | Cookie headers may appear in logs or telemetry if misconfigured |
| Automatic transmission scope | Cookies are attached per browser rules and may reach endpoints that do not need the full JSON |

Large cookies also increase overhead across the entire path: browser, CDN, WAF, load balancer, reverse proxy, application server, and logging pipeline. A request can be rejected before reaching the application if total headers exceed a hop's limit.

Cookies are also unsuitable for highly volatile data. Each time JSON is updated, the server must resend the entire value via **Set-Cookie**; the browser must save it again, and subsequent requests resend the full content. An API body or server-side store is better suited for complex state.

## 3. Size Limits and Header Overhead

Browsers and infrastructure do not share a single universal cookie limit applicable to every environment. User agents typically enforce limits per cookie and on total cookies per site; proxies and servers also enforce their own request header limits. Actual limits depend on the browser, configuration, and intermediate hops.

Therefore:

- Keep cookies as small as possible; do not design around an assumption that a large JSON document can be stored.
- Do not treat one test browser's limit as a contract for all clients.
- Count the total size of all headers, not just a single cookie.
- Verify limits at the CDN, WAF, proxy, gateway, and application server.
- Monitor oversized-header errors such as HTTP 431 when components support returning that status.
- Do not split a large JSON payload across multiple cookies to evade limits; this increases overhead, parser complexity, and desynchronization risk.

For example, if a cookie holds 3 KB of data and the browser sends it across dozens of same-domain/path requests, the same amount of data is repeated many times. An object stored in local state or a server-side session does not need to be transmitted on every request.

Set a cookie budget per application: cookie count, target size, cookie names, and transmission scope. Test normal requests, uploads, and endpoints with many other headers to detect total header limit violations.

## 4. Cookies Do Not Inherently Protect Integrity or Confidentiality

Users can inspect and modify cookies via browser tools, extensions, compromised devices, or custom HTTP clients. **HttpOnly** prevents normal JavaScript from reading cookies via **document.cookie**, but does not prevent the device owner or a client from sending a different value. **Secure** tells the browser to send cookies only over a secure connection; it does not encrypt the value server-side or verify content. **SameSite** partially controls cookie sending in cross-site contexts; it does not authenticate data.

Therefore, a JSON cookie must not be trusted simply because:

- It parses with JSON.parse.
- It has the expected field names.
- It was created by the browser on a previous visit.
- It was sent by the same browser.
- It was placed in a cookie with HttpOnly or Secure.

A client can craft arbitrary cookies and send them directly to the server. The server must verify authenticity, access rights, schema, version, and expiration by design. Never use fields in a cookie to determine admin roles, payment amounts, ownership, or access rights without server-side verification.

## 5. Default Choice: Cookies Should Contain Only a Session Identifier

A common and controllable model is to store a random identifier in the cookie while keeping session data on the server:

~~~text
Browser
  |
  | Cookie: session_id = random opaque value
  v
Application
  |
  | Validate session identifier
  v
Session store
  |
  +--> user identity
  +--> authentication state
  +--> expiry and revocation state
  +--> minimal server-side session data
~~~

The session identifier should be generated with a cryptographically secure random generator, have sufficient entropy, and contain no derivable user information or privileges. The server looks up the session and checks status, expiry, revocation, and current permissions.

Cookie example:

~~~http
Set-Cookie: __Host-session=OPAQUE_RANDOM_ID; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The **__Host-** prefix supported by browsers requires the cookie to have **Secure**, **Path=/**, and no **Domain**. This keeps the cookie scoped to the current host rather than shared across subdomains. Verify that target browsers support the prefix and do not configure conflicting attributes.

Advantages of a session identifier:

- Small cookie, low overhead.
- Sensitive data stays on the server instead of being sent on every request.
- Sessions can be revoked immediately on the server.
- Session schema changes do not leave old JSON cookies in browsers.
- Updated permissions and state can be applied on every request.
- Reduces the risk of clients tampering with session fields.

The identifier is still a bearer credential: anyone possessing a valid value can attempt to use it. Therefore, protect the cookie with TLS, Secure, HttpOnly, SameSite, appropriate expiry, rotation on login or privilege change, and session fixation defenses.

## 6. If Stateless Cookies Are Needed, Use a Dedicated Mechanism

There are architectural cases where storing a small amount of state client-side is needed to reduce server-side lookups. In such cases, use a cookie session or token format supported by the framework/library and designed for this purpose. Do not manually serialize arbitrary objects into cookies.

A proper stateless cookie mechanism must define:

- A fixed schema containing only minimal fields.
- A version to manage format changes.
- Signatures or authenticated encryption to protect contents.
- Short lifetime and expiry verification.
- Issuer, audience, or application binding if supported by the format.
- Key rotation and how cookies signed with old keys are handled.
- A way to revoke or invalidate cookies before expiry when necessary.
- Payload size limits.
- Schema validation after cryptographic verification.
- Rules for handling replay and stale data.

Signatures protect integrity and origin based on the key; they do not conceal contents. Anyone holding the cookie can still read the payload if it is only signed. If data requires confidentiality, authenticated encryption implemented with an appropriate library is needed, with proper nonce/key management and without inventing custom algorithms.

Encryption also does not solve everything. An encrypted cookie is still sent automatically, still consumes header space, can still be replayed until expiration or revocation, and still requires schema/authorization validation after decryption.

Do not place passwords, API keys, unnecessary refresh tokens, payment data, sensitive identifiers, or admin privileges into a JSON cookie merely because the cookie is signed or encrypted. Consider server-side sessions or dedicated credential mechanisms instead.

## 7. Signing, Encryption, and Authentication Are Not the Same

These terms are frequently confused:

| Mechanism | What It Protects | What It Does Not Solve Alone |
|---|---|---|
| Encoding (URL/base64) | Represents bytes or characters in a transport format | Does not protect confidentiality or prevent tampering |
| HMAC/signature | Detects tampering and verifies data was created by a key holder | Does not hide content, does not prevent replay |
| Authenticated encryption (AEAD) | Confidentiality and integrity in one mechanism | Does not grant authorization, does not revoke old tokens, does not limit replay |
| HttpOnly | Prevents normal JavaScript from reading cookies | Does not prevent CSRF, does not prevent clients from modifying requests |
| Secure | Restricts sending cookies over insecure connections | Does not verify the payload |
| SameSite | Restricts certain cross-site requests from carrying cookies | Does not replace all CSRF defenses or authorization |

Base64 or base64url is only encoding. Do not use it as encryption. A base64 JSON payload can easily be decoded by anyone receiving the cookie.

A valid signature only proves the payload has not been modified since it was signed with a trusted key. It does not prove the current user is still permitted to perform an action. The server must still check account status, permissions, and mutable business conditions.

## 8. Cookie Attributes and Transmission Scope

Cookie attributes control how browsers store and send cookies. They must be set according to each cookie's purpose:

| Attribute | Purpose | Notes |
|---|---|---|
| Secure | Send only over HTTPS | Use for session cookies and authentication data |
| HttpOnly | Prevent normal JavaScript from reading cookies | Reduces theft via some XSS paths; does not stop automatic requests carrying cookies |
| SameSite | Control cookie sending in certain cross-site contexts | Choose Lax, Strict, or None per flow; None requires Secure |
| Path | Limit URL paths where the browser sends cookies | Not a security boundary between applications on the same origin |
| Domain | Expand cookie to matching domains and subdomains | Omit if subdomain sharing is unnecessary |
| Expires / Max-Age | Cookie storage lifetime | Choose short lifetimes and delete on logout/revocation |
| Priority | Hint to the browser when evicting cookies due to quota | Do not use instead of count/size management |
| Partitioned | Partition cookie by top-level site in supporting environments | Use only when the product needs third-party embedded state and compatibility has been evaluated |

Do not set a broad Domain like .example.test simply for convenience across all subdomains. Subdomains can have different trust levels; sharing cookies widens credential exposure. Path should likewise not be treated as a security sandbox for different applications on the same host.

SameSite must be selected based on login, callback, and cross-site integration flows. If a cookie requires SameSite=None, Secure must be set along with appropriate CSRF defenses. Do not assume SameSite alone adequately protects every endpoint.

## 9. Cookies and CSRF

Browsers automatically send matching cookies with requests. This behavior makes cookies convenient for sessions, but also creates Cross-Site Request Forgery (CSRF) risk: another site can cause a user's browser to send a request to the target website with cookies attached, depending on the method, SameSite, and browser policy.

Common measures:

- Set an appropriate SameSite value, usually Lax or Strict if flows allow.
- Use CSRF tokens for state-changing operations when needed.
- Check Origin or Referer against a trusted policy when appropriate.
- Do not use GET for data-modifying actions.
- Perform server-side authorization checks for every operation.
- Do not treat HttpOnly as a CSRF defense; it controls cookie read access from scripts.

If a cookie contains JSON with a field like isAdmin or transferApproved, CSRF and tampering become even more severe issues. Do not put authorization decisions into a client-side payload and trust it merely because it was parsed or encoded.

## 10. Cookies, XSS, and Other Client-Side Storage

HttpOnly protects cookies from being read directly via JavaScript, yet XSS can still perform actions under the current session by sending requests from the compromised page. Thus, HttpOnly does not make arbitrary cookie data safe or eliminate the need to prevent XSS.

Comparison of state storage locations:

| Storage Location | Suitable For | Risks/Notes |
|---|---|---|
| Small cookie | Session identifiers, short preferences needing automatic transmission | Sent by domain/path; needs Secure/HttpOnly/SameSite and size limits |
| Server-side session store | Session state, permissions, and sensitive data requiring revocation | Requires storage, expiry, scaling, and invalidation |
| localStorage | Client-side preferences not needing automatic transmission | Readable by same-origin JavaScript; XSS can steal data |
| sessionStorage | Per-tab/session UI state | Readable by JavaScript; do not use as a secret store |
| IndexedDB | Larger structured client-side data | Not inherently safe from XSS or compromised devices |
| API request body | JSON documents or complex state sent when needed | Requires authentication, authorization, validation, and size limits |

Do not move large JSON from cookies to localStorage and assume it is safe. Choose storage based on purpose, sensitivity, lifecycle, and whether the data needs to be sent to the server automatically.

## 11. When Only Small Preferences Are Needed

Small preferences such as UI language or display mode can be stored on the client. If using cookies, prefer simple allowlisted values rather than an extensible JSON object.

Example:

~~~http
Set-Cookie: ui_lang=vi; Path=/; Secure; SameSite=Lax; Max-Age=2592000
~~~

The server must still validate the value against the set of supported languages. Do not use preference cookies to decide access rights, transaction values, or security settings.

If preferences do not need to be sent automatically on every request, localStorage or IndexedDB may be more suitable, though that data can be read and modified by same-origin JavaScript. Do not store secrets or session credentials in these stores. For non-critical preferences, treat any client-side value as untrusted input and validate before use.

If many preferences need to be sent together, consider a profile/preferences API with a JSON body and server-side storage. Then the application can validate schemas, ownership, versioning, and audit changes without bloating headers on every request.

## 12. Reading and Parsing Cookies Safely

The server should not manually parse the Cookie header by arbitrarily splitting strings if the framework already provides a maintained parser. Cookie syntax has specific rules and multiple cookies can appear in the same header.

Things to control:

- Explicitly define the cookie names used by the application.
- Handle cases where the cookie is absent or has an empty value.
- Do not assume a cookie appears exactly once; handle duplicate names with a clear policy.
- Do not merge same-named cookies from different paths/domains into one JSON object.
- Do not URL/base64 decode multiple times or in an undefined order.
- Enforce a length limit before parsing.
- If the payload is signed, verify the signature before trusting or using fields.
- After verification, still parse against a fixed schema and validate each field.
- Do not log raw cookie headers, session IDs, or tokens.

If the system receives two cookies with the same name but different paths, different components might choose different values. Avoid letting the reverse proxy, framework, and application interpret them inconsistently. Use distinct cookie names per purpose and configure Domain/Path clearly.

Do not run JSON.parse on a raw cookie before checking size limits and encoding. If a cookie fails to parse, treat it as invalid data: ignore it or require a new session per policy rather than falling back to trusting a partial payload.

## 13. Schema Evolution and Stale Cookies

Cookies can persist after the user closes a tab or restarts the browser, depending on expiry. When the application changes its schema, old cookies can still be sent to the new server.

If using a framework-managed stateless cookie mechanism:

- Include an explicit version field.
- Support only the necessary versions.
- Enforce expiry and key rotation.
- Reject payloads missing required fields or having wrong types.
- Have a strategy to invalidate old cookies.
- Do not automatically map old fields to new permissions without review.
- Keep payloads small and free of unnecessary sensitive data.

With server-side sessions, versions can be stored or session records migrated on the server. When deploying a new schema, consider deleting or regenerating sessions if safe migration is not possible.

Do not extend cookie lifetimes solely to avoid making users log in again when payloads become outdated. Expiry decisions must balance user experience against the risk of lost or stolen credentials.

## 14. Testing Cookies and Request Headers

The test suite should verify that browsers and servers handle cookies according to contract.

| Test Group | Check | Expected Result |
|---|---|---|
| Cookie size | Values below and exceeding application/infrastructure thresholds | Oversized cookies are rejected in a controlled manner; do not break other requests |
| Header budget | Multiple cookies alongside other headers | Total request headers stay within each hop's limit |
| Tampering | Modify fields in stateless cookies | Signature/AEAD fails; server does not trust data |
| Expiry | Expired cookie or revoked session | Request is not authenticated by old session |
| Duplicate name | Two cookies with the same name and different scopes | Behavior is handled clearly, not chosen randomly |
| Schema version | Old cookie version, missing fields, or wrong types | Migrated/rejected per policy |
| Attributes | Set-Cookie has Secure, HttpOnly, SameSite, and scope | Browser stores/sends per expected configuration |
| CSRF | Cross-site request with cookie | CSRF defense executes properly |
| XSS exposure | Script tries to read document.cookie | HttpOnly cookies do not appear in document.cookie |
| Logging | Request with session cookie | Logs contain no cookie values or tokens |
| Revocation | Logout or session revocation | Old session identifier is no longer accepted |
| Cross-browser | Target browsers | Attributes and limits verified against support matrix |

Response headers can be checked:

~~~javascript
const setCookie = response.headers.get("set-cookie");

assert(setCookie.includes("Secure"));
assert(setCookie.includes("HttpOnly"));
assert(setCookie.includes("SameSite=Lax"));
~~~

In browser automation, some APIs do not allow reading **Set-Cookie** from JavaScript because it is a forbidden response header. Inspect cookies via the browser context/cookie store or via response inspection at an appropriate automation layer rather than writing tests that depend on client-side fetch reading this header.

### Checking That Cookies Are Not Sent Where Unneeded

Use browser automation to inspect request headers across endpoints:

- Session cookies are sent to the intended host/path.
- Cookies are not shared to out-of-scope subdomains.
- Secure cookies are not sent over HTTP.
- HttpOnly cookies do not appear in document.cookie.
- Unnecessary preference cookies are not sent to static asset endpoints if Path/Domain can be narrowed or client-side storage used.

Test with real browsers or browser automation to confirm behavior; checking only the Set-Cookie string is not enough to prove the browser stored and sent the cookie as expected.

## 15. Logging, Privacy, and Incident Response

Cookies can contain session credentials or user-identifying data. Writing raw Cookie or Set-Cookie headers to access logs, error logs, tracing spans, or analytics can expose login sessions.

Appropriate practices:

- Redact cookie headers at the reverse proxy, application logger, and tracing agent.
- Do not log session IDs, tokens, or intact JSON cookies.
- If correlation is needed, use a request ID or an internal identifier that is not a bearer credential.
- Restrict access permissions and retention of logs.
- If session cookie exposure is suspected, revoke sessions, rotate credentials/keys appropriately, and investigate scope.
- Do not send cookies via URL query strings; URLs can be saved in history, referrers, analytics, and logs.

If a JSON cookie contains personal information, sending it automatically on many requests also increases the number of places where the data is processed. Minimizing data in cookies reduces privacy risk and simplifies log controls.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing full user object as a JSON cookie | Large headers, exposed internal fields, and hard to revoke | Use an opaque session ID; keep state on the server |
| Base64-encoding JSON and treating it as secret | Anyone with the cookie can decode it | Do not store secrets; if confidentiality is needed use AEAD/framework |
| Signing cookies without checking expiry | Old cookies can be replayed | Short expiry, revocation/versioning, and replay policy |
| Using only HttpOnly to stop CSRF | Browsers still send cookies automatically | SameSite, CSRF tokens, and Origin checks per flow |
| Using broad Domain for all subdomains | Expands credential scope | Omit Domain if unnecessary; use host-only cookies |
| Splitting an oversized cookie into many cookies | Increases header overhead and sync complexity | Use API bodies or a server-side store |
| Parsing JSON before limiting size | Wastes CPU/memory on abnormal cookies | Limit length and validate encoding first |
| Trusting cookies because they come from a browser | Clients can craft requests/cookies themselves | Verify integrity and authorization server-side |
| Logging full Cookie headers | Session credential leakage | Redact at every layer |
| Using cookies for transaction data | Replay/tampering and stale state | Store server-side, verify business rules at operation time |

## 17. Design Workflow and Checklist

Recommended workflow:

1. List the data that needs to persist across requests and determine which data genuinely needs automatic transmission.
2. Choose small cookies for session identifiers or short preferences; do not serialize arbitrary objects.
3. Store session state, permissions, and sensitive data in a server-side store.
4. If stateless cookies are an architectural requirement, use a dedicated framework/library mechanism with minimal schema, appropriate integrity/confidentiality, expiry, and key rotation.
5. Set Secure, HttpOnly, SameSite, Path, Domain, and expiry according to the threat model.
6. Check for CSRF, XSS, session fixation, replay, and revocation.
7. Limit cookie size and total request headers across all hops.
8. Parse cookies with a library/framework and handle duplicate names and versions explicitly.
9. Redact cookies from logs, tracing, and analytics.
10. Test browser storage/transmission, tampering, expiry, scope, header size, and logout/revocation.

Checklist:

- [ ] Cookies contain only session identifiers or short, clearly purposed state.
- [ ] Arbitrary JSON or full user/session objects are not stored in cookies.
- [ ] URL encoding or base64 is not treated as encryption/integrity protection.
- [ ] Session IDs are randomly generated using a CSPRNG and contain no sensitive info.
- [ ] Session state and critical permissions are verified on the server.
- [ ] Stateless cookies use a maintained framework/library mechanism, minimal schema, and clear version.
- [ ] Signing is understood as integrity, not confidentiality; AEAD is used if confidentiality is needed.
- [ ] Expiry, key rotation, and ways to revoke or invalidate old data are in place.
- [ ] Cookies have appropriate Secure, HttpOnly, SameSite, and scope.
- [ ] Domain is not expanded to subdomains unnecessarily.
- [ ] Appropriate CSRF defense is present; HttpOnly is not mistaken for CSRF protection.
- [ ] Individual cookie sizes and total request headers stay within budget.
- [ ] Duplicate cookie names and old schemas are handled consistently.
- [ ] Cookies/tokens do not appear in logs, traces, or URLs.
- [ ] Browser tests cover scope, attributes, tampering, expiry, revocation, and header limits.

Cookies are designed to carry small amounts of state per request, not to transport arbitrary JSON. Using a random session identifier and keeping critical state on the server is the default choice that is easy to revoke, reduces overhead, and retains control. Use stateless cookies only when clearly required, with minimal payloads and a framework mechanism protecting integrity or confidentiality; even then, validate, limit size, defend against CSRF, and test browser behavior.
