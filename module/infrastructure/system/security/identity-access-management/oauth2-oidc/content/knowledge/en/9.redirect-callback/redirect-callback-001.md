# Redirect URI Registration and Matching Under Applicable Rules

`redirect_uri` specifies the address to which the Authorization Server redirects the browser or user-agent after processing an authorization request. In the Authorization Code Flow, the redirect response typically carries an authorization code and `state`; therefore, the redirect URI is a critical security boundary. The client must pre-register permitted callback addresses, and the Authorization Server must validate the address in each request according to protocol rules and application type. An incorrect callback can cause the authorization code or response data to be sent to a system controlled by an attacker.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module helps distinguish OAuth 2.0 used for authorization from OpenID Connect used for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, attack defenses, and application across web, mobile, and services. The lesson content applies at the general protocol and security architecture level, independent of Java, Spring, or any specific framework.

## 1. What Is a Redirect URI?

A Redirect URI (also called a redirection URI or callback URI) is the client's URI used to receive responses from the Authorization Server. The client registers this URI in client registration. When initiating an authorization request, the client sends the `redirect_uri` parameter; the Authorization Server verifies that it belongs to the pre-registered set of URIs before redirecting the browser to that address.

For example, a web application registers a callback:

```text
https://planner.example.test/oauth/callback
```

When the user approves consent, the Authorization Server may redirect the browser to:

```text
https://planner.example.test/oauth/callback?code=<authorization_code>&state=<state_value>
```

The registered URI is the base callback address. Response parameters such as `code`, `state`, or `error` are appended according to the response mode; they are not new callback URIs that need separate registration for each transaction.

The Redirect URI answers the question “where is the response sent?”. It does not prove who the user is, does not grant API access permissions, and does not replace callback validation checks. The client must still validate `state`, use PKCE for Authorization Code, and verify the response according to the OAuth/OIDC profile.

## 2. Why Pre-Registration and Strict Matching Are Required

An authorization code is a short-lived code used to exchange for tokens. If the Authorization Server redirects the code to a URI controlled by an attacker, the attacker may attempt to exchange the code or abuse it in another transaction. PKCE makes stealing the authorization code alone harder to exploit, but it does not make sending the code to the wrong destination safe.

Pre-registering redirect URIs helps the Authorization Server restrict response delivery endpoints to addresses confirmed by the client owner. Strict matching prevents a client from arbitrarily supplying an unapproved address at request time.

Related attack patterns include:

- **Open redirector:** a callback or forwarding endpoint accepts an arbitrary target URL and redirects the browser to another website.
- **Redirect URI manipulation:** an attacker alters the hostname, scheme, port, or path to route the response to their own server.
- **Authorization code leakage:** the code appears in URLs, browser history, logs, analytics, the Referer header, or pages containing third-party resources.
- **Client mix-up:** a response from one Authorization Server is mistaken for a response from another issuer when the client does not properly bind the transaction and issuer.
- **Callback confusion:** multiple applications or environments share a callback, causing responses to be processed in the wrong context.

## 3. Redirect URI Matching Rules

### Exact Matching Is the General Principle

RFC 6749 requires the Authorization Server to compare the `redirect_uri` in the authorization request with the registered URI using simple string comparison when the URI is fully registered. RFC 9700 continues to recommend exact matching. OpenID Connect Core also requires the `redirect_uri` value in an Authentication Request to match a registered URI according to OIDC rules.

In practice, a registered URI should be treated as a complete value and only that exact value should be accepted. For example:

| Registered URI | URI in Request | Exact Matching Result |
|---|---|---|
| `https://planner.example.test/oauth/callback` | `https://planner.example.test/oauth/callback` | Accepted. |
| `https://planner.example.test/oauth/callback` | `http://planner.example.test/oauth/callback` | Rejected: different scheme. |
| `https://planner.example.test/oauth/callback` | `https://evil.example.test/oauth/callback` | Rejected: different hostname. |
| `https://planner.example.test/oauth/callback` | `https://planner.example.test:8443/oauth/callback` | Rejected: different port. |
| `https://planner.example.test/oauth/callback` | `https://planner.example.test/oauth/other` | Rejected: different path. |
| `https://planner.example.test/oauth/callback` | `https://planner.example.test/oauth/callback/` | Rejected: different trailing `/`. |
| `https://planner.example.test/oauth/callback` | `https://planner.example.test/OAuth/callback` | Rejected: different path case. |

Do not speculatively normalize URIs before comparison, such as stripping trailing `/` characters, changing schemes, percent-decoding, or treating seemingly equivalent hostnames as the same address. Matching rules must follow the specific protocol and Authorization Server policy. With standard registration configurations, use the exact approved URI string in the request.

### Do Not Use Arbitrary Wildcards

Avoid registering broad patterns such as:

```text
https://*.example.test/*
https://planner.example.test/*
https://planner.example.test/callback?next=*
```

Wildcards can allow an unintended subdomain, path, or parameter to receive the authorization response. If a provider has its own pattern mechanism, use it only when the provider's specification clearly states the rules, ownership constraints, and open redirect protections. The default design should be a list of complete, specific, verifiable, and auditable URIs.

### Fragments Must Not Be Used in Redirect URIs

RFC 6749 specifies that a redirect URI must not contain a URI fragment. The following example is not compliant:

```text
https://planner.example.test/oauth/callback#token-handler
```

Fragments are not sent to the server in an HTTP request like normal paths/queries and can cause inconsistent handling across browsers, routers, and clients. Do not use fragments to select callbacks or pass authentication data in a redirect URI.

### Static Query Components

A redirect URI may contain a static query component if supported by the Authorization Server and deployment profile, but it must be registered and matched according to the rules. Do not use query parameters to turn a callback into an open redirect, such as `?next=https://destination.example`. The authorization response may append protocol parameters; the client must handle them properly without unexpectedly losing or overwriting registered parameters.

## 4. Exceptions for Native Applications

Native applications (mobile or desktop) have several ways to receive callbacks that differ from web applications. RFC 8252 defines appropriate redirect URI types and an important exception for loopback redirects.

### Loopback IP Redirect

A native application may open a temporary HTTP listener on the device's own loopback interface, then open the system browser to perform the Authorization Code Flow. The redirect URI typically uses a loopback IP address such as:

```text
http://127.0.0.1:51004/oauth/callback
http://[::1]:51004/oauth/callback
```

Because the application may select an available port at runtime, RFC 8252 requires the Authorization Server to allow varying ports for loopback IP redirect URIs according to the specification's rules. This exception applies only to the port of a loopback IP URI; do not extend it into a port wildcard for public hostnames or regular web applications.

Key points to maintain:

- Use loopback IP literals `127.0.0.1` or `[::1]` per profile, rather than relying on the `localhost` hostname which can resolve differently.
- The listener binds only to the loopback interface, not listening on LAN addresses or public interfaces.
- Use an appropriate random/ephemeral port, accept responses only for the pending transaction, and shut down the listener upon completion.
- Use PKCE and `state`; redirecting back to loopback does not by itself protect the authorization code.
- Do not apply the dynamic port exception to external hostnames or web application redirect URIs.

### Private-Use URI Scheme

A native application can use a private custom URI scheme, typically based on a reverse domain name controlled by the organization, for example:

```text
com.example.planner:/oauth2redirect
```

The operating system routes the URI to the application that registered the scheme. However, a custom scheme can be registered by another application or hijacked on some platforms. Therefore, use a uniquely namespaced scheme, avoid generic names like `myapp`, and combine with PKCE to mitigate the risk of another app intercepting the authorization code.

### Claimed HTTPS URI

Native apps can also use an HTTPS URI claimed/associated with the app through a platform domain verification mechanism, such as Universal Links or Android App Links. For example:

```text
https://login.example.test/mobile/callback
```

The operating system routes the URI to the app only when the relationship between the domain and the app is verified by the platform. The domain, association file, and app configuration must be maintained accurately. If the association is not verified, the URI may open in a browser or be handled differently; the app must handle fallback safely.

## 5. Redirect URI Registration by Client Type

| Client Type | Redirect URI Example | Rules to Note |
|---|---|---|
| Backend web app | `https://app.example.test/oidc/callback` | HTTPS, organization-controlled hostname, specific path, exact matching. |
| Browser-based app | HTTPS callback or platform-supported callback model | Public client; use Authorization Code + PKCE, protect state, and handle callback in the correct origin. |
| Native mobile with claimed HTTPS | `https://app.example.test/mobile/callback` | Verify domain-app association per OS and use PKCE. |
| Mobile/desktop with custom scheme | `com.example.app:/oauth2redirect` | Private scheme, avoid generic schemes, use PKCE to prevent interception. |
| Native app with loopback | `http://127.0.0.1:{port}/callback` | Dynamic port exception per RFC 8252; loopback bind, temporary listener, and PKCE. |

Do not use public HTTP callbacks for production web applications. The native application loopback exception is a specific case defined in the specification; it does not permit callbacks to arbitrary HTTP hostnames.

## 6. Redirect URI Registration Process

When creating a client registration, the application owner must provide specific callback URIs for each environment and client type. Administrators or automated workflows must verify:

1. **Ownership:** the requesting organization or team controls the corresponding domain, application, or URI scheme.
2. **Purpose:** the URI is genuinely an endpoint for receiving authorization responses, not an arbitrary forwarding URL.
3. **Scheme:** use HTTPS for web and claimed HTTPS where appropriate; use loopback/custom scheme exceptions only per the native app profile.
4. **Hostname/domain:** verify control, avoiding subdomains created by third parties or users that could be taken over.
5. **Path:** use a dedicated callback endpoint; do not point to a general-purpose page with redirect functionality or unrelated data processing.
6. **Port:** fixed for web; allow varying ports only for native loopback per RFC 8252.
7. **Query and fragment:** avoid dynamic queries; contain no fragments; verify how the provider matches URIs with static queries.
8. **Environments:** register separately for development, staging, and production; do not leave test callbacks in production clients unless necessary.
9. **Audit:** record requester, approver, timestamp, reason, and change history.

Example of a web client with two environments:

```json
{
  "client_id": "planner-web-prod",
  "redirect_uris": [
    "https://planner.example.test/oauth/callback"
  ]
}
```

```json
{
  "client_id": "planner-web-staging",
  "redirect_uris": [
    "https://planner-staging.example.test/oauth/callback"
  ]
}
```

Separating clients by environment limits blast radius if staging configuration or credentials are exposed. Do not put both production and staging callbacks in the same client without clear architectural reasons and controls.

## 7. Matching in Authorization Request and Token Request

In the Authorization Code Flow, the client sends `redirect_uri` at the authorization endpoint. The Authorization Server verifies the URI belongs to the registered set and binds the code to the client and the redirect URI used.

When the client exchanges the authorization code at the token endpoint, if `redirect_uri` was sent in the authorization request, the client must send the corresponding value again, and this value must be identical to the URI used in the initial request. This is part of binding the code to the original transaction; the callback must not be switched to another URI when exchanging the code.

Example:

```http
GET /authorize?response_type=code&client_id=planner-web&redirect_uri=https%3A%2F%2Fplanner.example.test%2Foauth%2Fcallback&scope=openid%20profile&state=<state>&code_challenge=<challenge>&code_challenge_method=S256 HTTP/1.1
Host: login.example.test
```

After receiving the code, the client sends the token request over HTTPS:

```http
POST /token HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization_code>&redirect_uri=https%3A%2F%2Fplanner.example.test%2Foauth%2Fcallback&client_id=planner-web&code_verifier=<code_verifier>
```

The example is shortened for readability. A confidential client must also authenticate itself using its registered method. Do not put code verifiers, authorization codes, or client credentials in logs or public URLs.

## 8. What Must the Callback Verify?

Redirect URI matching at the Authorization Server protects where the response is sent. Upon receiving the callback, the client must still verify that the response belongs to a transaction it initiated itself.

### `state`

The client generates an unpredictable `state` value for each authorization request, stores the association with the pending transaction, and matches the returned value. If `state` is missing when requested by the client, or does not match, the client must reject the callback. `state` helps defend against CSRF and binds the response to the transaction; it does not replace PKCE or redirect URI validation.

### PKCE

The client generates a secret `code_verifier` for the transaction and sends `code_challenge` in the authorization request. When exchanging the code, the client sends the verifier. The Authorization Server checks that the verifier corresponds to the received challenge. PKCE protects the code if it is intercepted or another application attempts to capture the callback.

### Issuer and Mix-Up Defense

If the client can interact with multiple Authorization Servers, it must determine which issuer the response came from. It can use the authorization response issuer parameter per RFC 9207 when supported by the provider, or use a dedicated redirect URI per issuer per security guidance. Do not select the token endpoint for code exchange solely based on untrusted parameters in the callback.

### OIDC `nonce`

In OIDC, the client may send a `nonce` to bind the ID token to the authentication request. When sent, the client must verify that the `nonce` claim in the ID token matches the pending transaction. `nonce` protects token binding to the authentication request; it does not replace `state`.

### Error Handling and Single-Use Processing

The callback may carry `error` instead of `code`. The client still needs to verify `state` and the transaction before handling the error. An authorization code is single-use and short-lived. After processing the callback, clear the used transaction state, do not reprocess the code, and redirect the user to a clean internal URL.

## 9. Preventing Open Redirectors and Authorization Response Leakage

A callback can be registered accurately and still be insecure if that endpoint forwards the user to a URL supplied by the request. For example:

```text
https://planner.example.test/oauth/callback?next=https://attacker.example
```

If the callback processes `next` without validation, the Authorization Server sent the code to a valid domain, yet the application may continue redirecting the browser to another domain, leaking data or creating an attack chain. Use an internal target list for post-login redirects, or allow only validated relative paths; do not use arbitrary user-supplied absolute URLs.

The callback should be designed minimally:

- Process only the OAuth/OIDC response and hand off the transaction to internal handling.
- Do not load third-party analytics, ads, images, or scripts on a page that still has the authorization code in the URL.
- Avoid recording the full query string in access logs, application logs, error tracking, or monitoring systems.
- Set an appropriate `Referrer-Policy`, typically `no-referrer`, and avoid navigating to external pages before removing the code from the URL.
- Use `Cache-Control: no-store` for responses containing sensitive data.
- After processing, redirect to a clean internal URL containing no code, state, or detailed error.
- Do not let the callback receive tokens via query string in flows not designed for that response mode.

## 10. Changing and Revoking Redirect URIs

Redirect URIs may change when an application changes domains, path structures, hosting providers, or platforms. This is a security-sensitive change because it changes where authorization responses are delivered.

Controlled change process:

1. Confirm the owner controls the new domain or URI scheme.
2. Verify the new callback has a secure handler endpoint and is not an open redirector.
3. Add the new URI to registration through an approval workflow.
4. Deploy the application and test the authorization request, callback, `state`, PKCE, and token exchange in an appropriate environment.
5. Shift traffic to the new URI.
6. Remove the old URI after confirming no valid application version still uses it.
7. Record audit logs and update ownership records.

If an old URI is compromised or domain control expires, remove/lock the URI immediately, assess whether authorization codes may have been redirected, revoke related grants/tokens where possible, and investigate logs. Do not keep an old URI solely for compatibility if the organization no longer controls that receiving endpoint.

## 11. Redirect URI Test Matrix

| Test Case | Expected Result |
|---|---|
| URI matches registered value exactly | Authorization Server accepts if other conditions are valid. |
| Different `https`/`http` scheme | Rejected, except for the specified native loopback exception. |
| Different hostname or subdomain | Rejected if that URI has not been separately registered. |
| Different port on web callback | Rejected. |
| Varying port on native loopback IP | Accepted under the RFC 8252 exception when other conditions match. |
| Different path or trailing `/` | Rejected under exact matching. |
| URI contains fragment | Rejected. |
| Wildcard not permitted by policy | Registration or request rejected. |
| Callback contains external `next` | Callback does not forward to external URL; request rejected or only allowed internal target used. |
| Token request uses different redirect URI than authorization request | Token endpoint rejects code exchange. |
| Callback has invalid `state` | Client rejects response and does not exchange code. |
| Callback arrives from unexpected issuer | Client rejects or applies configured mix-up defense. |
| Callback replayed with same code | Code is not used a second time; client does not create a new session. |

## 12. Common Mistakes

- **Registering wildcards for convenience:** widens the set of code-receiving endpoints and increases callback hijacking risk.
- **Allowing public HTTP callbacks:** exposes responses on the network; use only the native loopback exception per RFC 8252.
- **Using `localhost` arbitrarily for native apps:** resolution behavior can differ; prefer loopback IP literals per profile.
- **Using generic custom URI schemes:** other apps can register the same scheme; use a private namespace and PKCE.
- **Using callbacks as open redirectors:** attackers abuse a valid endpoint to forward users to external websites.
- **Omitting redirect URI when exchanging code:** the code is not properly bound to the original URI or the token endpoint rejects the request.
- **Assuming PKCE replaces redirect URI validation:** PKCE protects the code verifier; redirect URIs still must be registered and matched.
- **Skipping `state` validation because PKCE is present:** the two mechanisms address different risks and should be used together.
- **Logging full callback URLs:** query strings can contain authorization codes and state.
- **Sharing one callback across all issuers without distinction:** can lead to issuer mix-up if responses are not clearly bound.

## 13. Key Takeaways

A Redirect URI is the address that receives the authorization response and must be pre-registered. The general rule is exact matching of the `redirect_uri` value against the registered URI; do not use wildcards, open redirectors, or fragments. An important exception is native app loopback IP redirects per RFC 8252, which allow dynamic ports within the specified scope. Production web callbacks should use HTTPS; native apps can use claimed HTTPS, private-use URI schemes, or loopback per profile. When exchanging an authorization code, the client must resend the redirect URI corresponding to the original transaction. After the callback, the client must also validate `state`, PKCE, issuer, and `nonce` where applicable, process the code once, avoid leaking the code via logs/referrer, and redirect only to controlled internal destinations.

## Standard References

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, Section 3.1.2 on Redirection Endpoint.
- RFC 8252 — *OAuth 2.0 for Native Apps*, redirect URI types and loopback redirects.
- RFC 9207 — *OAuth 2.0 Authorization Server Issuer Identification*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*, protecting redirect URIs and authorization responses.
- OpenID Connect Core 1.0 — Authentication Request and redirect URI validation.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
