# Loose Redirect URI Validation and Open Redirect

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, we distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and examine authorization codes, PKCE, scopes, access tokens, ID tokens, token verification, session management, consent, refresh, and revocation for web, mobile, and service applications. This lesson models the risks when an authorization server validates `redirect_uri` too loosely or a client application has an open redirect, allowing authorization responses to be diverted to unintended destinations.

The principles apply across all languages, frameworks, and providers. An OAuth redirect is a trust boundary: the authorization server must send codes or responses only to callbacks registered for that specific client; the client callback must handle transaction data safely and never forward it to user-chosen arbitrary destinations.

## Role of the Redirect URI in OAuth/OIDC

In the Authorization Code Flow, the client redirects the browser to the authorization endpoint. After authenticating the user and handling consent, the authorization server redirects the browser back to the client's `redirect_uri`, typically accompanied by `code` and `state`. The client validates the response and then exchanges the code at the token endpoint using `code_verifier` when PKCE is used.

`redirect_uri` determines where the authorization server sends the result. If the URI is improperly validated, an attacker can cause codes or authentication data to be sent to an endpoint under their control. If a legitimate client callback itself performs an open redirect, an attacker can leverage the callback as a bridge from a trusted domain to an external domain.

Two common flaws must be distinguished:

- **Loose redirect URI validation at the authorization server:** the server accepts URIs that are not exact matches in the registered list—for instance, matching only prefixes, partial hostnames, or overly broad wildcards.
- **Open redirect in the client application:** an application endpoint accepts a parameter such as `next`, `return`, `continue`, or `url`, and redirects the browser to the request-supplied destination without strict validation.

The two flaws can exist independently or in combination. PKCE protects authorization code exchange, but it does not make loose redirect URI validation safe.

## Threat Model

### Assets to Protect

- Authorization codes and tokens issued after user authentication.
- `state`, OIDC `nonce`, and data binding the login transaction to the client session.
- User login sessions, consent, and API access privileges.
- Client identity, issuer, resource/audience, and granted scopes.
- Sensitive data that may appear in query strings, fragments, logs, telemetry, or referrers.

### Components and Trust Boundaries

| Component | Responsibilities | Boundary Requiring Control |
|---|---|---|
| Browser/user | Initiates login and receives redirect responses. | URLs, queries, fragments, and navigation targets can be manipulated. |
| Authorization server | Authenticates users, handles consent, verifies client/redirect, and issues codes/tokens. | Must return responses only to URIs registered exactly for the client. |
| Client application/callback | Receives codes, verifies `state`, exchanges codes, and creates application sessions. | Must not forward codes or queries to untrusted domains. |
| Open redirect endpoint | Accepts a target URL and returns an HTTP redirect. | Must not allow arbitrary targets or forward sensitive OAuth parameters. |
| Resource server | Verifies access tokens and permissions. | Must accept tokens only with valid issuer, audience, expiration, and scopes. |

### Threat Actors and Assumptions

An attacker can craft legitimate-looking login links, lure users into opening links, register their own client, control an external domain, or exploit an existing open redirect endpoint. In some scenarios, an attacker may control an abandoned subdomain or content on a host covered by a registered wildcard domain.

Goals may include capturing authorization codes, leaking tokens or transaction data, binding login sessions to the wrong account, or directing users to phishing sites. Success depends on how the authorization server validates redirects, how the client handles callbacks, whether PKCE is used, and other verification controls.

## Unsafe Redirect URI Validation Patterns

The authorization server must compare `redirect_uri` against the URIs registered for that exact client using exact matching rules. The following validation approaches leave gaps:

| Weak Validation Approach | Risk Example | Issue |
|---|---|---|
| Prefix matching only | Allows any URI starting with `https://app.example.test/callback`. | Appended path segments or altered URL structures can route the browser to an unexpected host/path. |
| Partial hostname matching | Accepts hostnames containing `example.test`. | A name like `example.test.attacker.invalid` can bypass substring checks. |
| Broad domain wildcards | Accepts `https://*.example.test/*`. | Abandoned subdomains, stale DNS records, or third-party services can be hijacked to receive callbacks. |
| Ignoring path | Validates only scheme and host. | A non-OAuth endpoint may receive codes or forward query parameters. |
| Allowing inappropriate schemes | Accepts `http` or arbitrary schemes for web clients. | Responses can traverse insecure connections or untrusted applications. |
| Divergent URL normalization | Server compares a decoded/canonicalized URL while another component uses the raw form. | Can create interpretation discrepancies across proxies, routers, frameworks, and applications. |

Never use regexes or simple string matching to build a custom general-purpose URL validator. Use a standard URI parser to verify structure, while ensuring the final acceptance decision follows registered URI matching policy. In modern OAuth, safe practice is exact string matching for registered redirect URIs—not prefix, suffix, or arbitrary wildcard matching.

### Loopback Exception for Native Apps

RFC 8252 allows a narrow exception for native apps using loopback IP redirects: the port may vary based on the listener assigned by the operating system. This exception applies strictly to native app loopback redirects using literal loopback IP addresses such as `127.0.0.1` or `::1`, with remaining URI components checked per policy. Do not extend this dynamic port exception to web clients or arbitrary hostnames.

For app-claimed HTTPS links and custom URI schemes, specific URIs must still be registered according to authorization server and platform guidelines. Use PKCE `S256` for public native clients.

## Open Redirect in Client Applications

An open redirect commonly occurs when an application redirects the browser to a URL taken directly from a request parameter:

```text
https://app.example.test/continue?next=https://outside.example/
```

If `/continue` sets `Location` to `next` without restricting destinations, the endpoint can be abused to bounce users from a trusted domain to a phishing page or attacker-controlled endpoint.

In OAuth, the risk increases if a legitimate callback also forwards a query string containing an authorization code:

```text
https://app.example.test/oauth/callback?next=https://outside.example/
```

If the callback processes or inspects the code and then redirects to `next` while carrying the original query string over to the new destination, the code can leak. An attacker may try to make users finish login through a valid redirect URI carrying a parameter that controls the subsequent redirect. When the authorization server accepts that URI, an open redirect on the client becomes a response leakage point.

Not every open redirect automatically leaks tokens. Impact depends on the response mode, how the app forwards queries/fragments, where the callback is processed, and whether PKCE is enforced. Nevertheless, open redirects create phishing risks, leak navigation data, and combine with other OAuth flaws.

## Illustrative Attack Chains

### Case 1: Authorization Server Uses Prefix Matching

Suppose the authorization server registers the callback:

```text
https://app.example.test/oauth/callback
```

However, validation only requires the URI to start with the registered string. An attacker crafts a URI with additional segments or structural variations so the response routes to an endpoint outside the intended callback. If the authorization server accepts it, the browser can deliver the authorization code to an attacker-controlled endpoint.

The failure lies at the authorization server: the server failed to restrict responses to the exact registered URI. PKCE can stop an attacker who only obtains the code from exchanging it for tokens without the verifier, yet users can still be sent to the wrong destination and codes/metadata can leak.

### Case 2: Valid Callback with an Open Redirect

```mermaid
sequenceDiagram
    participant A as Attacker
    participant U as User browser
    participant AS as Authorization server
    participant C as Client callback
    participant E as External site
    A->>U: Send login link with external next parameter
    U->>AS: Authorization request with valid redirect_uri
    AS->>U: Redirect to callback with code and state
    U->>C: Call callback with code/state/next
    C->>E: Open redirect forwards sensitive data
    E-->>A: Attacker may receive forwarded data
```

The failure lies in the client application: the callback or subsequent endpoint allows off-domain URLs and forwards OAuth parameters. If the code leaks, PKCE remains an important defense because the attacker lacks the verifier. However, systems must never rely on PKCE as an excuse to leave open redirects unfixed.

### Case 3: Wildcards and Subdomain Takeover

An organization registers wildcard redirect URIs covering many subdomains. An old subdomain points to a decommissioned or unmanaged third-party service. An attacker claims that service or subdomain and then exploits the wildcard-covered host to receive authorization responses.

The risk stems from extending the trust boundary to all subdomains, including ones no longer under control. DNS hygiene and domain lifecycle management are necessary, but they do not replace narrowing registered redirect URIs.

## Defenses at the Authorization Server

The authorization server is the first place invalid redirects must be blocked:

1. **Per-client registration:** each `client_id` has its own list of redirect URIs, governed and reviewed periodically.
2. **Exact matching:** compare the full registered URI using exact string matching; do not check only host, prefix, suffix, or broad regexes.
3. **Reject request-invented URIs:** the `redirect_uri` parameter in an authorization request must match a URI registered for that client.
4. **Code binding:** authorization codes must be bound to the transaction's client, redirect URI, and PKCE challenge; token requests must satisfy these bindings.
5. **Scheme and environment validation:** require HTTPS for production web callbacks. Apply the loopback exception appropriately for native apps only; disallow arbitrary HTTP for web clients.
6. **Never redirect on invalid client/redirect:** if `redirect_uri` is invalid, do not forward error responses to the request-supplied URI. Display errors safely at the authorization server per protocol rules.
7. **Change management:** require controlled approval when adding/modifying redirect URIs; remove unused legacy URIs and avoid unnecessary wildcards.
8. **Dynamic client controls:** if dynamic client registration is supported, verify ownership and redirect URI policies before enabling the client.

The authorization server must never pull callback destinations from `Referer`, `Origin`, arbitrary headers, or a `next` parameter. Client ID and redirect URI must be bound in trusted configuration.

## Defenses in the Client Application

### Eliminate Open Redirects

- Avoid redirect endpoints that accept arbitrary URLs from query strings, bodies, or fragments.
- If users must return to a specific page after login, use internal destination keys or a server-configured allowlist.
- Prefer validated same-origin relative paths over user-supplied absolute URLs.
- Use a standard URL parser and verify origin after parsing; reject unexpected schemes, hostnames, ports, or userinfo.
- Handle edge cases carefully: `//outside.example`, backslashes, percent-encoding, dot segments, nested URLs, and normalization discrepancies.
- Never concatenate input directly into a `Location` header. Never copy callback query strings verbatim onto the redirect target.

Conceptual safe logic example:

```text
destination = lookupInternalDestination(requestedDestinationId)

if destination is not in configuredInternalAllowlist:
    destination = defaultLandingPage

redirectTo(destination)
```

Internal destination IDs map to routes controlled by the application. If business requirements demand accepting user-chosen paths, canonicalize and verify same-origin after parsing, and test encoding variants and path traversal. Never rely on a naive string check like `startsWith("/")`, as URLs like `//host` also begin with a slash.

### Protect the OAuth/OIDC Callback

- Use a dedicated callback endpoint responsible solely for receiving the response and completing the transaction.
- Validate `state` against the initiated transaction before exchanging the code; reject missing, invalid, expired, or already-used `state`.
- Use PKCE `S256` for public clients; confidential clients should also consider PKCE per modern security practice.
- With OIDC, validate the ID token, including issuer, audience, expiration, signature, and `nonce` when sent.
- Never forward `code`, `state`, tokens, or error details to off-domain URLs.
- Do not load third-party scripts, pixels, analytics, or external resources on the callback page before processing the response.
- After processing the code, remove sensitive query parameters from the address bar by replacing the history entry appropriately; do not leave callback URLs shareable.
- Set `Referrer-Policy: no-referrer` or an equivalently restrictive policy on callback and sensitive pages.

`state`, PKCE, and `nonce` solve distinct problems. `state` correlates the callback with the client transaction; PKCE binds the code exchange; `nonce` binds the ID token to the OIDC authentication request. Never use one value to replace all remaining checks.

## Operational Defenses Across Infrastructure

Redirect responses frequently carry data in query strings or fragments. Infrastructure components may inadvertently record this data:

- Reverse proxies, CDNs, and web servers may log full request targets in access logs.
- APM, analytics, and error-monitoring tools may capture current URLs or navigation breadcrumbs.
- Browser history, screenshots, support tickets, and session recordings may capture callback URLs.
- The `Referer` header can leak the source URL to external resources if policy is lax.

Redact `code`, tokens, `state`, and sensitive parameters from logs; limit URL collection; exclude callback URLs from analytics; enforce appropriate referrer policies; and restrict third-party scripts on callback pages. Never log access tokens, refresh tokens, or authorization codes for debugging.

If code exposure is suspected, identify the affected client, issuer, redirect URI, timestamp, and transaction. In the Authorization Code Flow, PKCE and single-use codes reduce unauthorized redemption risk. If there are signs tokens were issued, invoke token/grant revocation and session termination procedures per policy. Fix the open redirect source and audit logs before re-enabling the flow.

## Redirect URI Security Testing

Testing must cover both authorization server configuration and real client callback behavior.

| Test Case | Expected Result |
|---|---|
| Redirect URI matches a registered URI exactly | Accepted for the right client. |
| Wrong scheme, host, port, or path | Rejected; errors are not redirected to invalid URIs. |
| URI sharing only a prefix or suffix with a registered URI | Rejected. |
| Host containing valid domain string at the start but belonging to another domain | Rejected. |
| Redirect URI using a wildcard disallowed by policy | Rejected. |
| Altered encoding, dots, backslashes, or delimiters | Does not yield a different URI that bypasses checks. |
| Callback receives `next=https://outside.example` | Browser is not redirected outside the allowlist. |
| Callback receives `next=//outside.example` or nested URLs | Rejected or redirected to default landing page. |
| Callback carries `code` and `state` query parameters and requests forwarding | OAuth parameters are never sent to external destinations. |
| `state` is invalid, missing, expired, or already used | Callback rejected and code not exchanged. |
| Code submitted from another client or with a different redirect URI | Token endpoint rejects code exchange. |
| Code intercepted without verifier | Token endpoint rejects per PKCE. |
| Native loopback redirect using valid dynamic port | Accepted only under configured loopback exception. |

Integration tests must verify browser outcomes, HTTP `Location` headers, token endpoint requests, and proxy/APM logs. Checking only that the final page renders properly is insufficient to prove codes or `state` are not leaked.

## Design and Operations Checklist

- [ ] Each client has an explicit, individually managed list of redirect URIs.
- [ ] The authorization server uses exact string matching; no broad wildcards, prefixes, or suffixes.
- [ ] Dynamic port exceptions apply strictly to native app loopback IPs per RFC 8252 rules.
- [ ] No HTTP callbacks for production web clients.
- [ ] Client callbacks have no open redirects and never forward OAuth queries/fragments.
- [ ] Post-login destinations map from internal codes or a same-origin allowlist.
- [ ] Authorization codes are bound to client, redirect URI, and PKCE challenge.
- [ ] The client validates `state`; OIDC clients verify `nonce` when sent.
- [ ] No third-party scripts load on the callback before response processing completes.
- [ ] Callback URLs, codes, tokens, and `state` are redacted from logs, telemetry, and analytics.
- [ ] Lookalike domains, wildcards, dangling subdomains, encoding tricks, and open redirects are tested.
- [ ] Redirect URIs are reviewed periodically, legacy endpoints removed, and DNS/domain changes monitored.
- [ ] Token revocation and session termination procedures exist in case authorization responses or tokens leak.

Redirect URIs form part of the OAuth/OIDC security boundary. The authorization server must send responses exclusively to exact registered callbacks; the client must treat the callback as a sensitive endpoint and prohibit arbitrary redirects. Combining exact matching, PKCE, `state`, OIDC `nonce` checks, internal destination allowlists, and log hygiene reduces the risk of codes or tokens being diverted to unintended places.
