# CSRF with Cookies and OAuth Transaction Correlation

In browser applications, session cookies are typically sent automatically according to browser rules. While this behavior helps applications maintain login sessions, it also creates Cross-Site Request Forgery (CSRF) risk: another website can cause the user's browser to send a request to a logged-in application, and the browser may automatically attach the session cookie to that request.

OAuth 2.0 and OpenID Connect face a related risk: an attacker may try to inject an authorization response from a different transaction into the application's callback, causing the login session or account to be linked incorrectly. The application must bind the authorization request, callback, browser session, and authentication decision to the same transaction. The state, PKCE, and nonce parameters solve different parts of this problem.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, where OAuth 2.0 is used for authorization and OIDC adds user authentication. The content focuses on cookie protection and transaction correlation for browser applications, BFFs, and SPAs; it does not depend on Java, Spring, or Spring Security.

## 1. What Is CSRF?

Cross-Site Request Forgery is an attack in which an attacker causes a victim's browser to send a request to an application where the victim is already logged in. The browser may automatically include valid session cookies with the request, tricking the server into treating the attacker-initiated request as an intentional user action.

Example:

1. A user logs into a banking portal at app.example.
2. The browser stores the portal's session cookie.
3. The user opens a malicious page at attacker.example in the same browser.
4. The malicious page causes the browser to send a request to app.example's money-transfer endpoint.
5. If the endpoint relies on the session cookie without CSRF checks, the server may process the request under the victim's login session.

The attacker usually does not need to read the response. The objective is to make the server perform a side-effect action using the victim's privileges.

CSRF differs from XSS. CSRF exploits automatic credential sending by the browser; XSS executes untrusted code in the application's origin and can read data or issue requests as the application. The two attacks can combine, so defenses are needed against both.

## 2. Why Do Cookies Create CSRF Risk?

Session cookies are typically configured by domain, path, expiry, and the SameSite attribute. When a request satisfies those rules, the browser attaches the cookie without needing the initiating page's JavaScript to read the cookie value.

This is convenient for session-based authentication, yet the server cannot infer user intent for a specific action from the mere presence of a cookie. A cookie proves the browser carries a session, not that the user intentionally initiated the specific action.

Requests commonly needing CSRF protection include:

- Money transfers, order creation, or payments.
- Changing email, password, MFA, or account details.
- Inviting users, changing roles, or modifying tenant configurations.
- Creating API keys, linking devices, or granting OAuth permissions.
- Logging out, unlinking accounts, or changing consent.
- Administrative operations and data updates.

Never trigger side effects via GET. State-changing operations should use appropriate methods such as POST, PUT, PATCH, or DELETE protected by CSRF controls.

## 3. Distinguishing Cookie CSRF from Bearer Tokens in Authorization Headers

In a cookie-session model, the browser attaches cookies automatically per domain/path/SameSite rules. Another website can trigger a request without knowing the cookie value, so the server must verify an appropriate request origin and anti-CSRF token.

With a Bearer access token explicitly placed in the Authorization header by JavaScript, the browser does not automatically attach that token to cross-site requests. An attacker from another origin normally cannot read the token or set that header without code execution inside the application's origin. However, that does not eliminate all risks:

- If the token is stored in localStorage or exposed via XSS, an attacker can use it.
- If the API accepts both cookies and Bearer tokens, the cookie path remains exposed to CSRF.
- If CORS is misconfigured or the server accepts credentials unexpectedly, risk increases.
- XSS within the application's origin can issue requests with the user's permissions.
- Malicious browser extensions or compromised devices fall outside standard protection assumptions.

Do not apply a single conclusion across all credential mechanisms. Determine whether requests are authenticated via cookies, Bearer headers, or a mix before choosing CSRF controls.

## 4. CSRF Variants to Identify in Browser Applications

| Variant | Target | Example |
|---|---|---|
| State-changing CSRF | Modify data under the victim's session | Sending an email-change request |
| Login CSRF / session swapping | Bind the victim's browser to an attacker-controlled account | Victim is silently logged into the attacker's account |
| OAuth authorization response injection | Inject a code or error from another transaction into the callback | Callback accepts a code not belonging to the initiated transaction |
| Consent/connection CSRF | Trick the victim into linking or authorizing an unwanted client | Connecting a third-party app |
| Logout CSRF | Force the user to log out or disrupt their session | Calling the logout endpoint from an external page |

These variants may share some defenses, yet a single CSRF token must never be assumed to solve every OAuth correlation issue automatically.

## 5. Cookie Attributes: Secure, HttpOnly, and SameSite

Cookie attributes help reduce the attack surface:

| Attribute | Effect | Limitations |
|---|---|---|
| Secure | Browser sends cookie only over HTTPS | Does not prevent CSRF if the request still arrives over HTTPS |
| HttpOnly | JavaScript cannot read the cookie via document.cookie | Does not stop the browser from sending the cookie automatically; does not stop XSS from issuing requests |
| SameSite=Lax | Restricts cookies on many cross-site requests; still permits certain safe top-level navigations | Does not replace CSRF tokens across all flows |
| SameSite=Strict | Restricts cookies more aggressively on cross-site navigations | May drop cookies during return redirects from an identity provider |
| SameSite=None; Secure | Allows cookies in cross-site contexts per browser policy | Requires other CSRF defenses; browsers may restrict third-party cookies |

Session cookie example:

~~~http
Set-Cookie: __Host-app_session=SESSION_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The __Host- prefix requires Secure, Path=/, and no Domain attribute in supporting browsers. It helps mitigate certain subdomain cookie injection risks. Names and attributes must fit the actual architecture.

SameSite is a helpful defense layer, not sole proof that a request is same-origin or user-intended.

## 6. Choosing SameSite for OAuth/OIDC Flows

Applications typically redirect the browser from the relying party (RP/client) to the OpenID Provider (OP/authorization server) and back to the callback. This is a cross-site top-level navigation.

- With callbacks using response mode query, the browser usually returns to the RP via a top-level GET. SameSite=Lax cookies are normally sent in this safe top-level navigation.
- With response mode form_post, the OP delivers the authorization response to the RP via a cross-site POST. Lax cookies are usually omitted in cross-site POSTs, so correlation relying on a Lax cookie may fail.
- SameSite=Strict cookies may be omitted when the browser returns to the RP from the OP, preventing the app from locating the session that started the transaction.
- SameSite=None; Secure may be needed for some cross-site POST flows, but expands cookie transmission scope and demands strict CSRF tokens and origin checks.

Do not downgrade the entire session cookie to SameSite=None merely to fix a failing callback. First determine the response mode, which cookie truly needs to be sent, and whether a server-side transaction store or GET callback can be used safely. Test cookie settings on target browsers under realistic privacy controls.

## 7. Synchronizer Token Pattern for CSRF Tokens

The synchronizer token pattern creates an unpredictable token bound to the server-side session. The application embeds the token in forms or request headers; when receiving a state-changing request, the server compares the submitted token against the session-bound token.

Form example:

~~~html
<form method="post" action="/profile/email">
  <input type="hidden" name="csrf_token" value="RANDOM_SESSION_BOUND_VALUE">
  <input type="email" name="email">
  <button type="submit">Update</button>
</form>
~~~

Custom header request example:

~~~http
POST /api/profile/email HTTP/1.1
Cookie: __Host-app_session=SESSION_VALUE
Content-Type: application/json
X-CSRF-Token: RANDOM_SESSION_BOUND_VALUE

{"email":"new@example.com"}
~~~

The server must:

- Generate tokens with a cryptographically secure random number generator.
- Bind the token to the appropriate session or transaction.
- Verify the token on every state-changing endpoint using cookie authentication.
- Perform safe comparison and reject missing, wrong, or expired tokens.
- Never write tokens to logs or URLs.
- Refresh or invalidate tokens alongside the session lifecycle.

An attacker from another origin cannot read the token from the application's page due to the same-origin policy, making it difficult to include the valid token in forged requests. If an attacker has XSS in the application's origin, they can read the token; CSRF tokens do not replace XSS defenses.

## 8. Double-Submit Cookie Pattern

Another pattern is the double-submit cookie: the server sets a CSRF cookie and the client sends the same value in a request header or body. The server checks that both values match.

A naive implementation is vulnerable to cookie injection or cookie tossing if an attacker controls a subdomain capable of setting cookies with the same name. Therefore, never simply compare two arbitrary matching strings without session binding.

A stronger approach is a signed double-submit token: the token carries a signature or MAC, is bound to the session identifier, and undergoes integrity verification. The CSRF cookie does not need HttpOnly if JavaScript must read it to populate a header, though the primary session cookie must remain HttpOnly. Evaluate subdomain risks and configure host-only cookies.

Synchronizer tokens are usually easier to reason about when the server maintains a session store. Double-submit can fit certain stateless architectures, provided it is implemented securely rather than assumed safe merely because two copies exist.

## 9. Origin, Referer, and Fetch Metadata Checks

The server can use request metadata as an additional defense layer:

- Origin: verify the request's origin on state-changing requests.
- Referer: use as an auxiliary signal when Origin is absent, subject to privacy policies.
- Sec-Fetch-Site: distinguish same-origin, same-site, cross-site, or none.
- Sec-Fetch-Mode and Sec-Fetch-Dest: provide context on request type.

For sensitive endpoints, reject cross-site requests if the endpoint should only be called from the same-origin application. Explicitly handle missing headers caused by browsers, proxies, or non-browser clients; never automatically treat missing metadata as safe.

Same-site does not mean same-origin. A compromised subdomain may count as same-site with the main app in certain cookie contexts. Consequently, exact Origin validation is usually stronger than relying solely on site-level distinctions.

## 10. CORS Does Not Replace CSRF Protection

CORS specifies whether a browser allows JavaScript at another origin to read a response and, in some cases, whether requests with non-simple headers/methods are permitted. CORS is not a user authentication mechanism and does not guarantee all cross-site requests are blocked.

HTML forms can submit certain simple cross-origin requests without preflight. The browser may attach matching cookies per SameSite. If an endpoint accepts form-urlencoded or multipart payloads without CSRF controls, an attacker can still trigger side effects even without reading the response.

Secure CORS configuration remains important:

- Maintain an explicit origin allowlist.
- Never reflect arbitrary Origin values.
- Permit only needed methods and headers.
- Never combine wildcard origins with credentialed requests.
- Enable Access-Control-Allow-Credentials only when needed and understand its scope.
- Never treat CORS success as authorization.

## 11. What Is the OAuth state Parameter Used For?

The state parameter correlates the authorization response with the authorization request initiated by the client. The client generates an unpredictable random value, stores the corresponding transaction, and sends state in the authorization request. When the browser returns to the callback, the client checks whether state matches a pending transaction.

Authorization request example:

~~~http
GET /authorize?
  response_type=code&
  client_id=web-client&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&
  scope=openid%20profile&
  state=RANDOM_TRANSACTION_STATE&
  code_challenge=BASE64URL_CHALLENGE&
  code_challenge_method=S256
~~~

When the callback arrives:

~~~http
GET /oauth/callback?code=AUTHORIZATION_CODE&state=RANDOM_TRANSACTION_STATE
~~~

The client must locate the stored transaction, verify an exact state match, and only then exchange the code. Never process a code or error response if state is invalid.

State should be an opaque value containing no sensitive data or modifiable privilege attributes. If state encodes a transaction reference, that reference must be unpredictable and verified server-side.

## 12. State Must Be Bound to a Specific Browser Session and Transaction

Generating a random string and comparing it back is insufficient if the application does not bind it to the browser that started the login. An attacker could initiate a flow in their own browser, capture a state/code, and trick the victim's browser into completing that callback.

An RP-side transaction record might contain:

| Field | Role |
|---|---|
| state_hash or state reference | Identifies the transaction, avoiding raw storage if supported by design |
| browser_session_id | Browser session that initiated the transaction |
| issuer | Selected OP/authorization server |
| client_id | Client registration |
| redirect_uri | Callback URI used |
| code_verifier | Transaction-specific PKCE verifier |
| nonce | OIDC nonce value if applicable |
| created_at / expires_at | Creation and expiration timestamps |
| status | pending, completed, failed, consumed |
| return_path | Allowlisted post-login return path |

When the callback arrives, the application must verify both the originating browser session and the corresponding transaction. If it cannot prove the callback belongs to the initiating session, reject it and require starting over.

Never use a static state across logins. Never use a single global variable overwritten when the user opens multiple tabs. Every transaction requires its own state, TTL, and single-use consumption.

## 13. Login CSRF and Session Swapping

Login CSRF can occur when an attacker starts an authorization flow using their own account and forces the victim's browser to complete the callback carrying that transaction's code. If the RP fails to bind the response to the browser's transaction, the victim may be logged into the attacker's account.

Consequences can be severe: the victim may upload personal data to the attacker's account, link services, or save payment details to the wrong account.

Mitigations:

- Random, unique state bound to the originating browser session.
- Validate state before exchanging the authorization code.
- Use PKCE S256 with a unique verifier per transaction.
- With OIDC, validate nonce in the ID token.
- Rotate the session ID after successful login to prevent session fixation.
- Never automatically link accounts or accept callbacks without a pending transaction.
- Require re-confirmation when linking third-party accounts or switching the logged-in identity.

## 14. What Does PKCE Add to Transaction Correlation?

Proof Key for Code Exchange (PKCE) generates a code_verifier and code_challenge pair per authorization transaction. The client sends the challenge in the authorization request and keeps the verifier; when exchanging the authorization code at the token endpoint, the client presents the verifier for the authorization server to check.

With S256:

~~~text
code_challenge = BASE64URL(SHA256(code_verifier))
~~~

PKCE stops a party that only obtained the authorization code from exchanging it without the matching verifier. It is especially vital for public clients, while also benefiting confidential clients.

PKCE should not be used as an excuse to drop state across all architectures. Certain profiles and threat models allow PKCE to provide CSRF protection when the client ensures the verifier is secret, unique, and bound to the right transaction. Nonetheless, state remains an explicit correlation mechanism that catches mismatched responses and is widely used. Follow the OAuth Security BCP and provider profiles.

Never reuse a code_verifier across transactions. Never store the verifier where cross-site attackers can read it. With a BFF, store the verifier in the server-side transaction store; with an SPA, use appropriate temporary storage protected against XSS.

## 15. How Does OIDC Nonce Differ from State?

An OIDC nonce is a value sent by the client in the Authentication Request and returned inside the ID token. The client compares the nonce in the ID token with the value stored for the transaction to detect replayed ID tokens or tokens not belonging to the current authentication request.

| Parameter | Where Sent | Where Verified | Goal |
|---|---|---|---|
| state | Authorization Request, returned in authorization response | RP callback | Correlate callback with browser transaction, prevent CSRF |
| code_verifier | Kept at client, sent in token request | Token endpoint | Bind authorization code to client transaction |
| nonce | Authentication Request, returned in ID token | OIDC client verifying ID token | Bind ID token to authentication request |

Nonce does not replace state. State does not replace nonce. PKCE does not replace ID token validation. Each mechanism guards a distinct boundary.

## 16. Issuer Validation and Mix-Up Defense

If a client supports multiple authorization servers/issuers, callbacks must be bound to the issuer chosen when initiating the transaction. Otherwise, an attacker may trick the client into processing an authorization response from the wrong issuer.

Mitigations:

- Store the expected issuer inside the transaction record.
- Check the authorization response issuer identifier if the provider supports RFC 9207.
- If no issuer response parameter is present, use distinct issuer/callback configurations per profile and design.
- When exchanging the code, use the exact token endpoint and client configuration of the issuer that started the transaction.
- Verify the ID token's issuer, audience, signature, and nonce per OIDC.
- Never select an issuer by trusting arbitrary callback parameters.

Never fetch token/JWKS endpoints from URLs supplied in a callback or unverified token. Issuers and endpoints must come from trusted configuration or discovery.

## 17. GET Callbacks and form_post Response Mode

Authorization responses typically return to the RP via query parameters in a top-level GET or via response mode form_post depending on the provider.

### GET Callback

Example:

~~~http
GET /oauth/callback?code=AUTHORIZATION_CODE&state=STATE_VALUE HTTP/1.1
Host: app.example.com
Cookie: __Host-app_session=SESSION_VALUE
~~~

Top-level GET generally works smoothly with SameSite=Lax session cookies. However, code and state in URLs may appear in browser history, proxy logs, and monitoring. Callbacks need log redaction, Cache-Control: no-store, appropriate Referrer-Policy, and a clean redirect after processing.

### form_post Callback

Example:

~~~http
POST /oauth/callback HTTP/1.1
Host: app.example.com
Content-Type: application/x-www-form-urlencoded

code=AUTHORIZATION_CODE&state=STATE_VALUE
~~~

This is a cross-site POST from the OP to the RP. SameSite=Lax cookies are normally omitted here. If the callback relies on a session cookie, design a compatible and secure correlation mechanism, such as a purpose-scoped correlation cookie with SameSite=None; Secure or another controlled transaction mechanism. Do not weaken the application-wide session cookie arbitrarily.

Regardless of response mode, the RP must still verify state/transaction, issuer, PKCE, and required OIDC checks.

## 18. Secure Callback Processing

The callback is a sensitive endpoint because it receives an authorization response from another origin. Processing sequence:

1. Accept responses only at the exact registered redirect URI.
2. Identify the browser session/correlation context that initiated the transaction.
3. Read state and locate the pending transaction.
4. Confirm the transaction is unexpired, unconsumed, and bound to the current session.
5. Verify the issuer/authorization server matches the transaction.
6. If the response contains an error, still verify state before handling the error.
7. If the response contains a code, exchange it at the right token endpoint with code_verifier.
8. Verify the ID token if using OIDC, including signature, iss, aud, exp, and nonce.
9. Atomically mark the transaction consumed.
10. Rotate the session ID and create a new application session upon successful login.
11. Redirect to an allowlisted internal path, stripping code/state from the URL.

Never use the callback to redirect to arbitrary URLs in state or query parameters, which can create open redirects. Never load third-party images, scripts, or analytics on the callback page before removing code/state from the URL.

## 19. Multiple Tabs and Concurrent Transactions

Users may open multiple tabs, sign into multiple accounts, or start parallel authorization flows. If the application stores only one state, nonce, or code_verifier per session, newer transactions overwrite older ones.

Requirements:

- Generate a distinct transaction ID and state each time a flow begins.
- Store multiple pending transactions within the same browser session.
- Bind each verifier, nonce, issuer, and redirect URI to its exact state.
- Consume only the transaction matching the callback.
- Use atomic operations to prevent callback replay or concurrent double consumption.
- Cap the number of pending transactions and enforce TTLs to prevent abuse.
- On logout or account switch, clean up pending transactions per policy.

Never use a global state or a single cookie whose value gets overwritten across tabs. Use a server-side transaction store keyed per transaction.

## 20. BFF and SPA: Cookies Still Need CSRF Protection

A Backend-for-Frontend (BFF) stores access tokens and refresh tokens server-side. The browser only receives an HttpOnly session cookie; the BFF calls downstream APIs with the access token.

This model avoids putting OAuth tokens in JavaScript, yet the browser still sends the BFF cookie automatically. Therefore, state-changing BFF endpoints still require CSRF protection.

For SPAs holding tokens and explicitly attaching Bearer Authorization headers, ambient-cookie CSRF risk is typically lower for token-only APIs. Nevertheless, applications still must protect cookie-authenticated endpoints such as login, logout, account linking, and any BFF routes. XSS can still steal tokens or make same-origin requests.

Do not treat a BFF as eliminating CSRF. A BFF changes token storage and trust boundaries; it does not replace CSRF tokens, SameSite, Origin validation, or authorization.

## 21. Logout and Sensitive Operations Also Need CSRF Protection

Logout can be abused to force users out, disrupt sessions, or set up another login attack. Never implement logout via GET merely for convenience.

Other sensitive operations include:

- Linking or unlinking third-party accounts.
- Granting or revoking consent.
- Changing email, password, or MFA.
- Adding trusted devices.
- Creating or deleting API keys.
- Switching tenants, roles, or permissions.

These endpoints require state-changing methods, CSRF tokens, and Origin/Fetch Metadata checks per policy. For OAuth account linking, verify the current user, transaction state, and linked issuer/account; never automatically attach an identity merely because a callback is validly signed.

## 22. Session Fixation and Post-Login Session Rotation

An attacker may try to make a victim use a session identifier known or controlled by the attacker. If the application keeps the same session ID before and after login, the attacker can exploit session fixation.

After successful authentication:

- Generate a new session ID.
- Invalidate the old session ID.
- Migrate necessary session data in a controlled manner.
- Bind the verified principal to the new session.
- Consume the OAuth transaction.
- Issue the new cookie with Secure, HttpOnly, and appropriate SameSite.

Do not merely overwrite the browser cookie value while leaving the old session active on the server. Invalidate the old session identifier in the session store.

## 23. Error Handling and Failure Modes

If state is wrong, the transaction is missing, the session mismatches, or the nonce is invalid, the application must reject the callback. Never try to process the code anyway “just to see if login succeeds”.

| Situation | Handling |
|---|---|
| Missing state | Reject callback |
| Mismatched state | Reject and log a security event |
| Expired/already-used state | Reject and ask the user to restart |
| Browser session mismatch | Reject callback |
| Issuer does not match transaction | Reject; do not exchange code with the wrong endpoint |
| Wrong PKCE verifier | Token endpoint rejects code exchange |
| Wrong OIDC nonce | Reject ID token/session |
| Authorization server returns error | Handle only after state is verified |
| Missing/invalid CSRF token | Reject state-changing request |

Do not expose other users' transaction details or account info on error pages. You may display a request ID and guidance to restart. Log reason codes, never codes, verifiers, tokens, or cookies.

## 24. Testing CSRF and OAuth Transaction Correlation

Testing must confirm both that valid requests succeed and attack requests are rejected.

| Test Case | Setup | Expected Result |
|---|---|---|
| Basic cookie CSRF | External site submits a POST form to an update endpoint | Rejected when CSRF token is missing |
| Invalid CSRF token | Request has valid cookie but mismatched CSRF token | 403 or rejected per policy |
| External Origin | State-changing request carries an Origin outside the allowlist | Rejected |
| SameSite | Test top-level GET, cross-site POST, and form_post | Cookies sent per expected policy; flows do not rely on false assumptions |
| Missing/wrong state | Callback lacks state or carries state from another transaction | Code is not exchanged |
| Login CSRF | Attacker's account code is injected into the victim's browser | Rejected due to no transaction bound to the browser session |
| PKCE mismatch | Code verifier does not belong to the transaction | Token endpoint rejects |
| Nonce mismatch | ID token contains a nonce different from the transaction | No session created |
| Callback replay | Resubmit an already-consumed callback | Rejected |
| Multi-tab | Two parallel flows in the same browser | Each callback completes only its own transaction |
| Issuer mix-up | Response from a different issuer than the transaction | Rejected |
| Logout CSRF | External page calls logout via GET/POST | GET has no side effect; POST requires CSRF protection |

Test on real browsers across different cookie policies and privacy settings. Unit tests can verify policy logic, but they do not replace real-browser testing of navigation, cookie SameSite behavior, and form_post.

## 25. Secure Browser OAuth/OIDC Implementation Checklist

Before deploying a browser application to production, verify:

- [ ] Clearly distinguish which endpoints use session cookies and which use Bearer headers.
- [ ] Every state-changing cookie-authenticated request has CSRF protection.
- [ ] Session cookies use Secure, HttpOnly, and appropriate SameSite; never rely on SameSite alone.
- [ ] No side effects are triggered via GET.
- [ ] Synchronizer tokens or signed double-submit tokens are properly bound to the session.
- [ ] Origin/Referer and Fetch Metadata are checked per policy.
- [ ] CORS is not treated as CSRF protection.
- [ ] Each OAuth authorization transaction has a random, unique state with a TTL and one-time consumption.
- [ ] State is bound to the browser session that initiated the flow.
- [ ] Each transaction has its own PKCE verifier and uses S256.
- [ ] OIDC nonce is generated and verified separately from state.
- [ ] Issuer, redirect URI, token endpoint, and JWKS are bound to the trusted transaction/configuration.
- [ ] Both query and form_post callbacks are tested with cookie SameSite behavior.
- [ ] Error callbacks also verify state.
- [ ] Multiple tabs can maintain independent transactions without overwriting one another.
- [ ] Callback replay, login CSRF, code injection, and issuer mix-up are rejected.
- [ ] Session ID is rotated after login; the old session is invalidated.
- [ ] BFF endpoints still enforce CSRF protection even though tokens stay server-side.
- [ ] Logout, account linking, consent, and sensitive actions are protected.
- [ ] Logs/traces never contain cookies, authorization codes, states, verifiers, access tokens, or refresh tokens.
- [ ] Negative tests run on real browsers and monitoring tracks transaction correlation failures.

## 26. Key Takeaways

- CSRF exploits automatic browser transmission of session cookies; a valid cookie does not prove the user intentionally initiated the request.
- Secure protects cookie transport over HTTPS; HttpOnly restricts JavaScript from reading cookies; SameSite reduces some cross-site requests but does not replace all CSRF controls.
- state binds the authorization response to the initiated browser transaction.
- PKCE binds the authorization code to the transaction's specific code_verifier.
- nonce binds the ID token to the OIDC Authentication Request.
- state, PKCE, and nonce address related goals and cannot arbitrarily substitute for one another.
- A form_post callback is a cross-site POST; Lax cookies are typically omitted, requiring an appropriate correlation context.
- CORS controls browser response reading and certain preflighted requests; it does not replace CSRF protection.
- A BFF keeps tokens server-side, yet BFF session cookies still carry CSRF risk.
- Login CSRF can log a victim into an attacker's account if the callback is not bound to the browser transaction.
- Every transaction needs its own state/verifier/nonce, TTL, and one-time consumption; support multiple tabs safely.
- Rotate session IDs after login and protect callbacks, logout, account linking, and all state-changing endpoints.

When securing browser applications, treat cookies as credentials automatically carried by the browser and treat every OAuth callback as a transaction requiring correlation. Combining CSRF tokens, SameSite, and Origin checks with state, PKCE, and nonce in their proper roles ensures requests and authorization responses are accepted only when they belong to the exact browser session and transaction the user initiated.
