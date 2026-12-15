# Secure flag

## 1. What is the Secure flag?

**Secure** is a cookie attribute that instructs the browser to send the cookie only over a channel considered secure, typically an HTTPS connection protected by TLS. When a server issues a cookie with this attribute, the browser should not send that cookie in plain, unprotected HTTP requests.

Example:

~~~http
Set-Cookie: session_id=opaque-random-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

In the example, the server creates a session cookie and instructs the browser to send it only over a secure channel. The cookie value is a random session identifier, not identity data or access permissions that should be embedded directly in a URL.

Secure helps reduce the risk of a network eavesdropper reading the cookie when a user accesses the site over HTTP. However, **Secure does not encrypt the cookie in storage, does not protect a compromised endpoint, and does not replace HttpOnly, SameSite, or CSRF defenses**.

| Attribute | Primary protection | Does not solve by itself |
| --- | --- | --- |
| `Secure` | Only sends the cookie over a secure channel per browser rules. | XSS, CSRF, session fixation, cookies stolen from an infected machine. |
| `HttpOnly` | Prevents regular JavaScript from reading the cookie via APIs like `document.cookie`. | Malicious JavaScript can still make requests on the user's behalf within the session. |
| `SameSite` | Restricts sending the cookie in certain cross-site request contexts. | All forms of CSRF, XSS, or same-site attacks. |
| `Path` / `Domain` | Defines the URL/host scope to which the cookie is sent. | Strong security isolation between applications on the same host. |

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, the Secure flag is an important control for session cookies and sensitive cookies in the browser. It protects one segment of the credential/session transport path; the system must still protect login, sessions, authorization, and account recovery.

## 2. How does the browser handle Secure cookies?

Upon receiving the `Set-Cookie` header, the browser stores the cookie along with its attributes. On subsequent requests, the browser checks the host, path, expiration, context, and cookie attributes before deciding whether to attach the cookie.

~~~mermaid
flowchart TD
    A["Server sends Set-Cookie with Secure"] --> B["Browser stores cookie and attributes"]
    B --> C["Page initiates a request"]
    C --> D{"Does request go over a secure channel?"}
    D -->|Yes, e.g., HTTPS| E["Check host, path, expiry, SameSite..."]
    D -->|No, plain HTTP| F["Do not send Secure cookie"]
    E --> G{"Are sending conditions valid?"}
    G -->|Yes| H["Attach Cookie header"]
    G -->|No| I["Do not attach cookie"]
~~~

Example on the same host:

~~~text
https://app.example.test/account
  -> Browser can send matching Secure cookies.

http://app.example.test/account
  -> Browser does not send Secure cookies in plain HTTP requests.
~~~

The decision to send the cookie belongs to the browser. The server should not rely on a client-supplied header like `X-Forwarded-Proto: https` to conclude that the cookie was transmitted securely; that header is only trustworthy if it comes from a properly configured and verified proxy.

Some browsers apply an exception for localhost addresses in development environments. Do not rely on this exception for production or assume every internal hostname is a secure context.

## 3. What does Secure protect in transit?

If a session cookie is sent over unencrypted HTTP, anyone capable of observing network traffic can read the `Cookie` header and extract the session token. With a bearer session cookie, someone holding the session token can typically use it to act on behalf of that session until it expires or is revoked.

HTTPS/TLS provides protection for the connection between TLS endpoints:

- **Confidentiality:** network eavesdroppers cannot easily read request/response contents, including cookies.
- **Integrity:** data on the connection is protected against unauthorized modification.
- **Server authentication:** the client has a basis to verify the server via the TLS certificate and hostname.

The Secure flag causes the browser to restrict sending the cookie to a secure channel. It does not enable HTTPS for a website, does not issue TLS certificates, and does not redirect HTTP to HTTPS.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant N as Network
    participant S as HTTPS server
    B->>S: TLS handshake, verify server
    S-->>B: TLS connection established
    B->>N: HTTPS request + Cookie header
    Note over N: Contents protected by TLS in transit
    N->>S: Request decrypted by TLS at endpoint
    S-->>B: HTTPS response
~~~

If a user accesses a website over HTTP and the cookie lacks Secure, the cookie can be sent in an unencrypted request. If the cookie has Secure, the browser does not send that cookie over plain HTTP; however, the user may still face risks from other HTTP content, downgrade redirects, or the application issuing another cookie without Secure.

## 4. Secure does not replace HttpOnly and SameSite

The three attributes are commonly used together because they address different threats.

### 4.1. Secure and HttpOnly

Secure restricts the transport channel. HttpOnly restricts accessing the cookie via JavaScript APIs in the browser.

If a cookie only has Secure but lacks HttpOnly, JavaScript running in the origin can read the cookie through permitted APIs and exfiltrate the value. If the cookie has both Secure and HttpOnly, regular scripts cannot directly read the cookie value, but XSS can still execute same-origin requests and use the victim's session.

Therefore, web session cookies typically need both:

~~~http
Set-Cookie: __Host-SessionID=random-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

### 4.2. Secure and SameSite

SameSite controls whether the browser sends the cookie in certain cross-site contexts. It helps reduce CSRF risk, but does not fully replace anti-CSRF tokens or Origin/Referer checks for sensitive operations.

Common modes:

- `SameSite=Strict`: restricts sending cookies in navigations/requests initiated from another site; may affect user experience when arriving from external links.
- `SameSite=Lax`: allows certain safe top-level navigations from other sites while restricting many other cross-site requests; typically a practical default for web sessions.
- `SameSite=None`: allows sending in cross-site contexts per browser rules and must be accompanied by `Secure` in modern browsers.

Secure is not synonymous with SameSite. A cookie with Secure can still be sent in cross-site requests if SameSite rules and cookie context allow it. Conversely, SameSite does not encrypt cookies over an HTTP transport.

## 5. Configuring a secure session cookie

For a typical web application, session cookies should be configured centrally in the server/framework and use a random, unpredictable session value. Example:

~~~http
Set-Cookie: __Host-SessionID=7f8c...random...; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
~~~

Meaning:

- `__Host-SessionID`: cookie name using the `__Host-` prefix with corresponding conditions in prefix-supporting browsers.
- `Path=/`: cookie has host-wide path scope.
- `Secure`: only sent over a secure channel.
- `HttpOnly`: prevents regular JavaScript from reading the cookie value.
- `SameSite=Lax`: restricts many cross-site requests.
- `Max-Age=1800`: cookie has a maximum storage lifetime of 30 minutes from receipt, per cookie rules.

The server should still manage idle/absolute session lifetimes server-side. Cookie expiration in the browser does not automatically delete the server session record; conversely, if the server session is revoked, any still-stored cookie must not be accepted.

### 5.1. Why use the __Host- prefix?

Browsers that support cookie prefixes can enforce additional conditions on cookie names:

| Prefix | Main requirements |
| --- | --- |
| `__Secure-` | The cookie must have the Secure attribute and be set from a secure origin per browser rules. |
| `__Host-` | Must have Secure, Path=/, and no Domain attribute; the cookie is scoped to the host that set it. |

`__Host-SessionID` fits session cookies requiring host-only scope. Omitting the Domain attribute prevents the cookie from being shared across all subdomains of the parent domain. Prefixes in supporting browsers help reject certain misconfigurations, though the server must still issue the cookie properly and test target browser compatibility.

If an application needs to share cookies across subdomains, `__Host-` is unsuitable because it requires omitting Domain. Re-evaluate the authentication architecture across subdomains instead of widening Domain merely for convenience.

### 5.2. Avoiding duplicate session cookie names

Cookies can exist simultaneously with the same name but different Domain or Path values. The server should not rely on the order inside the `Cookie` header to guess which cookie is the legitimate session. Avoid issuing multiple session cookies with the same name across different paths/domains; when changing configuration, clear old cookies using the exact Domain/Path scope previously used.

## 6. Secure flag and Domain/Path scope

Secure only governs sending the cookie over a secure channel. It does not restrict the cookie to a specific port and does not create a security boundary between applications running on the same host.

Example:

~~~http
Set-Cookie: session=abc; Domain=example.test; Path=/; Secure; HttpOnly
~~~

A cookie with a broad Domain can be sent to matching hosts within that domain scope, including subdomains per cookie rules. If a subdomain is weak or taken over, a broad cookie scope can increase risk. For sensitive sessions, Domain should generally be omitted to create a host-only cookie; the `__Host-` prefix reinforces this constraint.

Path helps the browser decide which request paths match to send the cookie, but **it is not a strong security isolation mechanism** between applications on the same host. Applications on the same host still share an origin and may have other security interactions.

## 7. HTTP downgrade and HSTS

The Secure flag does not by itself prevent a user from initially accessing a website over HTTP. A network attacker may try to force the browser to access HTTP or intercept downgrade redirects in certain scenarios if the website is not properly protected.

**HTTP Strict Transport Security (HSTS)** allows a website to declare that the browser should only access the domain over HTTPS while the policy is active.

Example response header:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

- `max-age` defines how long the policy is cached in the browser.
- `includeSubDomains` extends the policy to subdomains; enable only when all subdomains are HTTPS-ready.
- `preload` is a mechanism to register the domain in browser preload lists via a separate process; add only when prerequisites are met and a long-term operational plan is in place.

HSTS and Secure cookies complement each other:

| Control | Role |
| --- | --- |
| HTTPS/TLS | Protects the connection and authenticates the server. |
| Secure cookie | Prevents sending the cookie over plain HTTP. |
| HSTS | Directs the browser to access the domain only over HTTPS after receiving the policy or via a preload list. |

The HSTS header must be sent over HTTPS. If `includeSubDomains` is configured while a subdomain still uses HTTP, that application may become inaccessible. Do not use HSTS as a substitute for the Secure flag; Secure must still be set on every sensitive cookie.

## 8. TLS termination and reverse proxies

In many systems, TLS terminates at a load balancer or reverse proxy, and then the proxy forwards requests to the application server. The application may see the internal connection as HTTP even though the browser connected to the proxy over HTTPS.

This can cause frameworks to automatically issue cookies without Secure if they rely on the scheme observed by the backend. Misconfiguration can also cause the application to trust `X-Forwarded-Proto` headers sent directly by external clients.

~~~mermaid
flowchart LR
    B["Browser"] -->|HTTPS + Secure cookie| P["Trusted reverse proxy / TLS terminator"]
    P -->|Internal HTTP or internal TLS| A["Application server"]
    A -->|Set-Cookie with Secure| P
    P -->|HTTPS response| B
~~~

Principles:

1. Configure the proxy as a trusted component and only accept forwarded headers from designated proxies.
2. The proxy must strip or overwrite client-supplied forwarded headers before adding its own values.
3. Configure the framework to correctly detect the external scheme through the trusted proxy chain; do not trust proxies from arbitrary sources.
4. Explicitly issue Secure cookies in production rather than solely depending on whether the backend sees the request as HTTPS.
5. Protect the proxy → application connection; if traversing an untrusted network, use internal TLS or equivalent protection.
6. Test the `Set-Cookie` response at the point the user receives it, not only by checking internal application settings.

The Secure flag only controls browser behavior toward the HTTPS endpoint. It does not encrypt the leg between the TLS terminator and the application server.

## 9. Secure cookies in development and production

A common mistake is sharing identical cookie configuration across localhost, staging, and production. Browsers have some exceptions for localhost, but behavior can vary across browsers and environments. Explicit per-environment configuration is needed.

| Environment | Handling |
| --- | --- |
| Local development | Prefer running local HTTPS if possible; if relying on localhost exceptions, apply them only for development and dedicated testing. |
| Staging | Use real HTTPS and production-like Secure settings to catch issues early. |
| Production | Enforce HTTPS across all login/session flows; issue sensitive cookies with Secure. |
| Internal service | Define the TLS boundary; do not assume internal networks are always trustworthy or immune to eavesdropping. |

Do not write logic like "if HTTPS is not observed, drop Secure" based on untrusted headers. If a production application receives requests via a proxy, configure proxy trust properly and keep Secure enabled for production cookies.

## 10. Limitations and threats Secure does not solve

| Threat | Does Secure help? | Additional controls |
| --- | --- | --- |
| Cookie eavesdropping over HTTP | Yes, the browser does not send Secure cookies over plain HTTP. | Site-wide HTTPS, HSTS, and properly configured TLS. |
| XSS reading cookies | Does not prevent on its own. | HttpOnly, CSP, output encoding, script and dependency controls. |
| XSS acting on the user's session | No. | Mitigate XSS, step-up for sensitive actions, least privilege, and monitoring. |
| CSRF | Does not prevent on its own. | SameSite, CSRF tokens, Origin/Referer checks, and request design. |
| Session fixation | No. | Generate a new session ID after login and privilege changes. |
| Cookie stolen from infected endpoint/machine | No. | Protect devices, runtime, browser profiles, and session revocation workflows. |
| Cookie exposed in logs/backups | No. | Redaction, log controls, backup encryption, and retention limits. |
| Cookie injection from subdomain | Secure alone does not solve all cases. | Host-only cookies, `__Host-` prefix, subdomain management, and TLS/HSTS. |
| Token/session replay after theft | No. | Session expiry/revocation, sender-constrained tokens where appropriate, anomaly detection. |

An important note: the Secure attribute protects cookie confidentiality on insecure channels, but by itself does not provide full cookie integrity against all active network attackers. Cookie prefix mechanisms such as `__Host-` help reduce certain cookie injection cases from improper channels or hosts in supporting browsers. Secure alone should not be treated as a complete solution for cookie tossing or all cookie integrity attacks.

## 11. Server configuration example

Illustrative Express example for a session cookie:

~~~ts
import express from "express";
import session from "express-session";

const app = express();

app.set("trust proxy", 1); // Only accurate if there is exactly one trusted proxy in front.

app.use(session({
  name: "__Host-SessionID",
  secret: process.env.SESSION_SIGNING_SECRET!,
  resave: false,
  saveUninitialized: false,
  cookie: {
    secure: true,
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    maxAge: 30 * 60 * 1000
    // Omit Domain to satisfy the __Host- prefix.
  }
}));
~~~

This is an illustrative example; use a persistent production-grade session store instead of the default MemoryStore used by some middleware. The `trust proxy` setting must match the actual topology; the value `1` is only appropriate when there is exactly one trusted proxy. If there are multiple hops, configure trust by specific addresses/ranges or controlled topology rather than trusting all forwarded headers.

Expected response example:

~~~http
Set-Cookie: __Host-SessionID=<opaque-session-id>; Path=/; Expires=<date>; HttpOnly; Secure; SameSite=Lax
~~~

Inspect the actual header over HTTPS in staging/production environments. Ensure no cookie with the same name is issued without Secure or with conflicting Domain/Path.

## 12. Common misconfigurations

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Session cookie missing Secure | May be sent over plain HTTP and exposed on the network. | Enable Secure for all sensitive session/credential cookies. |
| Using Secure without HttpOnly | JavaScript can read the cookie if XSS occurs. | Add HttpOnly for cookies that do not need script access. |
| Thinking Secure prevents CSRF | Cookies are still automatically sent in certain cross-site requests. | Use SameSite, CSRF tokens, and origin checks. |
| Enabling Secure only when backend sees HTTPS | TLS termination makes backend see HTTP and issue cookies without Secure. | Configure proxy trust properly and explicitly enforce Secure in production. |
| Trusting any X-Forwarded-Proto from client | Attacker can influence scheme detection logic. | Only trust configured proxies; proxy overwrites incoming headers. |
| Setting overly broad Domain | Cookie can be sent to many subdomains. | Use host-only cookies; consider the `__Host-` prefix. |
| Treating Path as a security boundary | Applications on the same host may not be isolated as expected. | Separate origins/hosts when strong boundaries are needed. |
| Using SameSite=None without Secure | Modern browsers may reject the cookie. | Only use None when cross-site is needed and always include Secure. |
| Redirecting HTTP to HTTPS without HSTS | Downgrade can still occur before the browser receives policy. | Configure HSTS once HTTPS is ready. |
| Assuming Secure encrypts cookies in the database | Cookies can still leak via logs, storage, or endpoints. | Protect storage, logs, endpoints, and the session lifecycle. |

## 13. Secure flag implementation checklist

Before deploying session cookies to production, check:

1. Which cookies contain session IDs, refresh tokens, recovery tokens, or sensitive data?
2. Do all sensitive cookies have the Secure attribute?
3. Do all login and session flows use HTTPS, valid certificates, and proper TLS configuration?
4. Is HSTS in place with a plan to handle subdomains before enabling includeSubDomains/preload?
5. Do session cookies have HttpOnly and appropriate SameSite?
6. Has the `__Host-` prefix been considered to enforce a host-only cookie with Path=/ and no Domain?
7. Are proxy/TLS termination trust settings properly configured, and are client-supplied forwarded headers overwritten?
8. Does the application avoid issuing duplicate cookie names with different Domain/Path?
9. Does the session have post-login rotation, expiry, logout, and server-side revocation?
10. Are XSS/CSRF defenses, log/telemetry redaction, and endpoint protections in place?
11. Has the Secure configuration been verified against actual response headers in staging/production?
12. Have target browser behaviors, localhost exceptions, and required cross-site flows been tested?

**Conclusion:** The Secure flag requires the browser to send cookies only over a secure channel, typically HTTPS. It reduces the risk of session cookies being eavesdropped over HTTP, but does not by itself protect cookies from XSS, CSRF, compromised endpoints, logs, or replay after theft. Session cookie configuration should combine Secure, HttpOnly, appropriate SameSite, host-only scope/prefix where fitting, site-wide HTTPS, HSTS, and revocable session management.
