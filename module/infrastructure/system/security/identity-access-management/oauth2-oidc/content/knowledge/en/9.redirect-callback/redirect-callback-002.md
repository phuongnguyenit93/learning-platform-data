# Open Redirects and the Risk of Code or Token Leakage

In OAuth 2.0 and OpenID Connect (OIDC), the authorization server redirects the browser back to the client's `redirect_uri` after the user authenticates or grants consent. The response may carry an authorization code, `state`, or error information. If a redirect URL is not properly controlled, an attacker can exploit it to send the browser to a website they control, attempting to steal the code or token, or trick the user into continuing a fake login flow.

An **open redirect** is a vulnerability that occurs when an application redirects a user to a destination determined by untrusted input without validating that destination. In an OAuth/OIDC system, the flaw may exist at the authorization server when validating `redirect_uri`, at the client's callback when processing `return_to`/`next` parameters, or on an intermediate page within the same flow. Each of these locations must be protected individually.

## Open Redirects in the OAuth/OIDC Flow

A typical Authorization Code flow proceeds as follows:

1. The client sends the user to the authorization endpoint with `client_id`, `redirect_uri`, scope, `state`, and PKCE challenge.
2. The authorization server validates the client, checks the redirect URI, authenticates the user, and handles consent per policy.
3. If successful, the authorization server redirects the browser back to the approved redirect URI with the authorization code and state.
4. The client verifies the response, then exchanges the code at the token endpoint using the PKCE verifier and client authentication if needed.

`redirect_uri` is the delivery point for the transaction result. If the authorization server allows arbitrary URIs or performs loose matching, an attacker can register or specify a URL pointing to their website and trick the authorization server into sending the code there. Another failure pattern occurs when the authorization server redirects to a valid page on the client's domain, but that page itself has an open redirect, allowing the attacker to use the trusted domain as an intermediate hop.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant AS as Authorization server
    participant R as Open redirect endpoint
    participant A as Attacker website
    U->>C: Start login
    C-->>U: Authorization request with redirect_uri
    U->>AS: Authorization request
    AS->>AS: Validate redirect_uri
    AS-->>U: Redirect to valid callback with code
    U->>R: Callback or intermediate URL with forwarding parameter
    R-->>U: Redirect to untrusted URL
    U->>A: Browser opens external website
    Note over A: Code may leak if forwarded or recorded
```

The diagram illustrates a high-level attack path. Whether the attacker actually obtains the code depends on where the open redirect resides, how the URL is constructed, browser policies, and other protective layers. Not every open redirect automatically leaks a token, but within authentication flows it can become a link in a chain that leaks credentials or facilitates phishing.

## Common Vulnerability Patterns

### Authorization Server Accepts Overly Broad Redirect URIs

Examples of dangerous configurations:

```text
https://app.example.com/*
https://*.example.com/callback
https://app.example.com/callback?next=*
```

Broad wildcards can allow callbacks on uncontrolled subdomains or paths. If a subdomain is taken over, a legacy test app exists, or a redirect endpoint resides on the same domain, an attacker can leverage it to receive OAuth responses.

The authorization server must require clients to register specific redirect URIs and perform exact matching per OAuth rules. For web clients, do not match solely on hostname or path prefix. Validate the scheme, host, port, path, and permitted components per registration policy. Avoid letting a client supply a new unregistered URI at authorization request time.

### Client Callback Forwards to Arbitrary URLs

An application may receive a valid callback but then redirect the user to an address passed in a `next`, `return`, `continue`, or `redirect` parameter:

```text
https://app.example.com/oauth/callback?code=...&state=...&next=https://evil.example
```

If the callback processes `next` without validation, the application can send the browser to an external website. If the code or callback parameters remain in the forwarded URL, they may be transmitted to the external destination or appear in logs, history, and analytics data.

Do not use a user-supplied URL directly as a redirect target. If the user needs to be returned to their original page, the client should save a page identifier or validated internal path before redirecting to the authorization server. After the callback, redirect only to an application-relative path or a destination in a fixed allowlist. Do not rely on naive string checks such as “URL contains `example.com`”, because URLs like `example.com.evil.test` or `evil.test/?next=example.com` can bypass weak checks.

### Intermediate Endpoints Leak Codes or Tokens

A callback or landing page might load images, scripts, analytics, widgets, or content from external domains before stripping sensitive parameters from the URL. Depending on the browser and policy, the current URL can be sent in the `Referer` header and recorded in access logs, proxy logs, history, or error tracking systems. If the URL contains `code`, `access_token`, or `id_token`, those external parties can receive sensitive data.

The callback should be a minimal endpoint: process the OAuth/OIDC response, validate state, complete the back-channel code exchange, and then remove sensitive parameters from the address bar by navigating to a clean URL. Avoid loading third-party resources or sending telemetry containing the callback URL prior to sanitization. Consider `Referrer-Policy: no-referrer` and appropriate cache headers such as `Cache-Control: no-store` for callback responses containing sensitive data.

## Where Can Codes and Tokens Leak?

| Leak Location | How It Happens | Potential Consequence |
|---|---|---|
| Uncontrolled Redirect URI | Authorization server sends code to an attacker-specified URI | Attacker may try to exchange the code if PKCE binding is inadequate |
| Open redirect on client domain | Valid callback forwards to an external website | Can create a code leak path or increase credibility for phishing |
| Callback URL and browser history | Code/state remain in query string without cleanup | Data may persist in history, screenshots, browser sync, or support tools |
| Referrer and third-party resources | Callback page loads external content before clearing URL | Current URL may be sent to or logged by external systems |
| Logs, analytics, and crash reports | Full URL or request query is recorded | Codes/tokens can persist longer than intended and spread across systems |
| Error or debug pages | Full query/callback URL is echoed back | Users or support systems may see credentials |

Authorization codes are typically short-lived and single-use, yet they remain sensitive credentials. PKCE makes it difficult for someone who only intercepts the code to exchange it without the verifier. However, PKCE does not render code leakage harmless: the code can be used in code injection attacks, disrupt sessions, or break authentication flows. Access tokens and refresh tokens carry even higher value because they directly grant access or obtain new tokens; never place them in redirect URLs.

## Redirect URI Controls at the Authorization Server

The authorization server should enforce the following principles:

- Require pre-registration of redirect URIs per client and accept only registered URIs.
- Perform exact redirect URI matching per protocol requirements; disallow broad wildcards or prefix matching.
- Reject arbitrary redirect URIs supplied in a request if not registered for the client.
- Do not redirect automatically when the redirect URI is invalid. Return an error at the authorization server or a safe error page without sending codes to unverified URIs.
- For web clients, allow only HTTPS in production; restrict specific host, port, and path.
- For native apps, use redirect URIs per native app guidelines, preferring claimed HTTPS redirects (Universal Links/App Links) when supported by the platform; custom schemes must be appropriately registered and protected.
- Disallow callbacks pointing to test domains, unmanaged subdomains, or uncontrolled forwarding systems.

Redirect URI validation must be bound to `client_id`. A URI registered for client A is not automatically valid for client B. The client must also send the matching `redirect_uri` when exchanging the authorization code if required by the protocol and configuration.

## Callback Controls at the Client

The callback must be treated as a sensitive credential-receiving boundary:

1. Accept callbacks only on the registered URI/route belonging to the right client.
2. Verify `state` matches a pending, unexpired, and unprocessed transaction. Do not process replayed callbacks or callbacks without a corresponding transaction.
3. Handle the authorization code as sensitive data; do not log the code or the full callback URL.
4. Exchange the code at the token endpoint over HTTPS with the corresponding PKCE verifier; confidential clients authenticate using their registered method.
5. For OIDC, fully validate the ID token, including signature, issuer, audience, expiration, and nonce if sent.
6. After processing, strip response queries/fragments from the URL and redirect to a validated internal page.
7. Do not forward the raw callback URL, code, token, or state to another page.

If the callback receives an error from the authorization server, the client should display only a sanitized message. Do not reflect `error_description` or untrusted parameters into HTML without proper escaping. Do not expose stack traces or OAuth configuration details to end users.

## Safe Handling of Post-Login Paths

Many applications want to return users to the page they were visiting before logging in. The safe approach is to store internal navigation state separately from the OAuth redirect URL:

- Before redirecting, the client validates that the target page is an internal relative path within the app, such as `/orders/123`.
- The client stores that path in the session or a protected OAuth transaction bound to the random state.
- The callback uses state solely to look up the initiated transaction and retrieve the stored internal path.
- The client validates the path once more before navigating; if invalid, redirect to a default page.

Do not encode arbitrary URLs into `state` and then decode and redirect directly. State is used to bind transactions and prevent callback forgery; it does not make URL data trustworthy. If navigation info must be carried in state, the data must be integrity-protected, bound to the transaction, and still checked against an allowlist.

## Attack Example and Defense

Suppose application `work.example.com` has callback `/oauth/callback` and an endpoint `/redirect?url=...` used for post-login navigation. If the callback reads `next` from the query and redirects to the redirect endpoint, an attacker can craft a legitimate-looking login link that ultimately sends the user to a spoofed domain. If the callback URL or code is forwarded intact, the code could appear on an external system.

Defense in depth:

1. The authorization server accepts only the exact registered `https://work.example.com/oauth/callback`.
2. The client sends random state and PKCE S256 in the authorization request.
3. The callback validates state and exchanges the code with the verifier at the token endpoint.
4. The application does not read `next` as an arbitrary URL; it retrieves the internal route stored with the transaction.
5. The callback removes code/state parameters from the URL, loads no third-party scripts, and does not log the URL.
6. The application navigates only to a valid internal route; any destination outside the allowlist is rejected.

## Platform Differences

| Platform | Key Points |
|---|---|
| Backend Web | Callback resides on server; keep code on server, exchange code via back-channel; protect session cookies, logs, reverse proxy, and `Referrer-Policy` headers |
| SPA | Callback runs in browser; use Authorization Code + PKCE, validate state, limit third-party scripts, and keep tokens out of URLs or analytics |
| Mobile | Use system browser and registered redirect URI; prefer Universal Links/App Links or claimed HTTPS redirects; do not rely on unprotected custom schemes |
| Service-to-service | Client Credentials flow usually has no user redirect callback; do not add unnecessary redirect endpoints. If interactive admin flows exist, apply web client redirect controls |

## Redirect and Callback Protection Checklist

- [ ] Redirect URIs are registered specifically per client and matched exactly.
- [ ] No open redirects exist based on user-controlled URL parameters.
- [ ] Callback validates state and processes each transaction once.
- [ ] Authorization Code Flow uses PKCE S256; code is exchanged at the token endpoint over HTTPS.
- [ ] Access tokens or refresh tokens are never placed in URLs; codes/tokens are not forwarded to other domains.
- [ ] Callback loads no third-party content prior to URL sanitization.
- [ ] Logs, analytics, crash reports, and error pages do not store or reflect codes/tokens.
- [ ] Appropriate `Referrer-Policy` and `Cache-Control` headers are used on the callback.
- [ ] Post-login paths navigate only to internal routes or validated allowlists.
- [ ] Native apps use platform-appropriate redirect URIs and app links.

## Self-Check

1. How does an open redirect in the client's callback differ from the authorization server accepting an arbitrary `redirect_uri`?
2. Why can a redirect URI belonging to a trusted domain still be dangerous if that path has an open redirect?
3. Through what components other than the browser address bar can an authorization code be exposed?
4. How does PKCE reduce the impact of a stolen code, and what does PKCE not protect against?
5. How can you return a user to their pre-login page without accepting arbitrary external URLs?

A learner masters this lesson when they can identify where open redirects arise in OAuth/OIDC flows, explain how codes or tokens can leak, and design redirect URIs and callbacks using allowlists, state, PKCE, and safe URL handling.
