# Man-in-the-middle — Intermediary attacks in authentication

In a login flow, a user sends authentication proof to a server and receives a result to continue using the service. If a third party sits between both ends, observing, forwarding, or modifying messages, that party can steal passwords, OTPs, login codes, tokens, or session cookies—or even convince the user they are communicating with the real server. This is the **Man-in-the-middle (MITM)** attack class, also called an intermediary attack or on-path attack in some contexts.

For example, An connects to public Wi-Fi and logs into an app. An attacker controlling the access point can observe or alter traffic if the app uses HTTP or misconfigures TLS. Even when the app uses HTTPS properly, an **adversary-in-the-middle (AiTM)** phishing campaign can still place a reverse proxy at a spoofed domain: the browser establishes a TLS connection to the proxy, the proxy opens a separate TLS connection to the real service, and forwards login content. When the user enters their password and OTP code, the proxy can see them and capture the session cookie from the relayed flow.

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, MITM must be viewed as a problem spanning trust boundaries: protecting the transport channel, verifying the right server, binding proof to the exact origin/issuer/audience, preventing relay and replay, protecting tokens/sessions, and detecting when credentials or sessions have been exposed. Transport encryption is a vital foundation, but does not replace mutual identity verification and phishing-resistant authentication design.

## 1. What is MITM and how does it differ from ordinary eavesdropping?

**Man-in-the-middle** occurs when an attacker can insert themselves into the communication path between two parties, leaving one or both unaware that messages pass through an untrusted intermediary. The attacker may merely observe, or actively forward, delay, block, replay, and modify messages.

| Action | Goal | Example in authentication |
| --- | --- | --- |
| **Eavesdropping** | Read data transmitted over an unprotected channel | Collecting passwords sent over HTTP or unencrypted Wi-Fi |
| **On-path interception** | Intercept and forward messages through an intermediary device | Malicious proxy reading requests/responses when TLS is disabled or terminated at an untrusted proxy |
| **Message modification** | Alter content before forwarding | Changing redirect URLs, altering login page content, or injecting data-stealing scripts |
| **Replay** | Resend captured valid messages | Replaying confirmation codes, authorization codes, or tokens not bound to single use |
| **Relay** | Forward proof in real time to the real server | Taking an OTP the user just entered and sending it immediately to the IdP |
| **Impersonation** | Pretend to be one communication endpoint | Using fake certificates, spoofed DNS/ARP, or phishing domains to pose as the service |
| **Downgrade** | Force both sides onto weaker protection modes | Downgrading connections from HTTPS to HTTP or disabling channel verification |

Passive eavesdropping only reads data; active MITM can also alter protocols or content. **Relay** does not even require decrypting the channel: an attacker can forward a valid challenge and response in real time. Thus, anti-replay via timestamps alone or data encryption alone does not necessarily prevent relay.

### Common variants

- **ARP spoofing / rogue Wi-Fi:** capturing an intermediary position on a local network or rogue access point.
- **DNS poisoning / routing manipulation:** directing clients to an unexpected endpoint. TLS with proper certificate and hostname verification remains a key defense; DNSSEC does not replace TLS verification.
- **TLS stripping / downgrade:** attempting to prevent client and server from using the intended protection level, often when the app allows HTTP or lacks HSTS.
- **Rogue proxy / TLS inspection:** an intermediary device terminates TLS. If the client has installed and trusts the proxy's CA, the proxy can decrypt traffic; this must be treated as a separate trust boundary.
- **AiTM phishing proxy:** a spoofed site relays the login session to the real IdP and captures credentials or session cookies after the user completes authentication.

## 2. Assets, actors, and trust boundaries

MITM targets more assets than passwords. A login session can produce tokens and access that outlive the initial credential use.

| Asset to protect | Value to attacker | Consequences when exposed or altered |
| --- | --- | --- |
| Passwords and password reset tokens | Logging in or taking over accounts | Credential stuffing, takeover, changing recovery methods |
| OTPs, MFA challenges, recovery codes | Bypassing or completing authentication steps | MFA relay, account takeover |
| Passkey/private keys or client certificates | Impersonating the subject in future authentications | Unauthorized login, workload impersonation |
| Authorization codes, access/refresh tokens | Gaining API permissions or minting new sessions | Token theft, replay, unauthorized data access |
| Session cookies/session IDs | Using an already authenticated session | Session hijacking, acting as the victim |
| Issuer, audience, redirect URI, origin info | Directing and binding identity | Account mix-up, token substitution, spoofed callbacks |
| Signing keys, CAs, and trust stores | Trust foundation across many connections | Widespread server or client impersonation |

### Identifying actors and capabilities

When threat modeling, do not simply write "attacker in the middle of the network." Specify what they control:

1. **On-network attacker:** can manipulate local Wi-Fi, ARP, local DNS, or proxies, but does not control the victim's endpoint or trust store.
2. **Phishing-domain controller:** can hold a valid TLS certificate for their own domain and operate a reverse proxy to the real service.
3. **Trusted proxy/TLS inspection controller:** can terminate TLS if the client device trusts the proxy's CA; the proxy's scope of authority must be governed.
4. **Endpoint intruder:** can read data before encryption or after decryption, extract cookies from memory/browser, or control authenticators. TLS does not protect against a compromised endpoint.
5. **Actor able to abuse a CA/issuer or signing key:** can mint valid-looking certificates/tokens within the affected trust scope.

### Communication path diagram

```mermaid
flowchart LR
    U[User / browser] -->|Verified channel| S[Real IdP or application]
    A[On-path attacker] -.->|Intercept / tamper / relay if unprotected| U
    A -.->|Intercept / tamper / relay if unprotected| S
    U -->|Authentication proof| V[Verifier]
    V -->|Verified result| P[Session manager / API]
```

This conceptual diagram shows where an intermediary can intervene in the channel. A real design must list each connection hop separately: browser to CDN/WAF, CDN to load balancer, load balancer to gateway, gateway to service, and service to IdP. If any hop skips certificate checks or passes unauthenticated principal headers, that boundary can become a vulnerability.

## 3. How MITM steals a login

### 3.1. HTTP or misconfigured TLS channels

If an application sends passwords, OTPs, or session cookies over HTTP, an on-path attacker can read or modify the data. If the client ignores certificate errors, trusts any self-signed certificate, or uses an uncontrolled trust store, an attacker can spin up a fake endpoint that the client still connects to.

Typical misconfigurations:

- An app serves an HTTPS login page yet submits an auth request or sensitive resource over HTTP.
- Client code uses `TrustAll`, `NoopHostnameVerifier`, or callbacks that always return "certificate accepted."
- Mobile builds accept all certificates for test environments, then ship that setting to production.
- Backend accepts proxy connections without authenticating the proxy or encrypting the proxy → backend hop inside sensitive environments.
- HTTP → HTTPS redirect exists, yet first-time users hit HTTP and an attacker intercepts before the redirect; HSTS is not configured or active.

### 3.2. AiTM reverse proxy and MFA relay

A more dangerous scenario is an attacker building a phishing page resembling the real service. The user visits the attacker's domain; the proxy forwards requests to the real IdP and relays responses back to the browser. The browser may show a valid HTTPS connection because it is connecting to a phishing domain holding a valid certificate for that exact domain.

```mermaid
sequenceDiagram
    participant U as Victim browser
    participant M as Attacker reverse proxy
    participant I as Real IdP
    U->>M: HTTPS to phishing domain
    M->>I: HTTPS to real IdP
    I-->>M: Login page / challenge
    M-->>U: Relay login page
    U->>M: User enters password + OTP
    M->>I: Relay password + OTP in real time
    I-->>M: Auth success + session response
    M-->>U: Relay response
    Note over M: Can capture cookies or tokens passing through proxy
```

In this model, TLS encrypts **both legs**: browser ↔ proxy and proxy ↔ IdP. Yet the proxy is the endpoint of the first leg, so it sees the data the browser sends to the phishing domain. It also sees the data on the second leg because it acts as the IdP's client. Encryption cannot save users if they are led directly to a spoofed endpoint and voluntarily enter credentials there.

**TOTP/SMS OTP cannot resist real-time relay.** An attacker can forward the freshly entered code to the real service within its validity window. Push MFA can also be abused via prompt fatigue or accidental approval. More phishing-resistant MFA uses origin-bound keys, such as properly implemented WebAuthn/passkeys.

### 3.3. Post-authentication token and session theft

Even after a user completes MFA, attackers can target the **login outcome**:

- Capturing session cookies or bearer tokens from reverse proxies, malware, logs, malicious extensions, or compromised endpoints.
- Intercepting authorization codes in redirects if OAuth/OIDC flows lack PKCE or transaction binding.
- Replaying refresh tokens or unrevoked tokens.
- Altering audience, issuer, redirect URI, or subject in a weak verification flow.

A stolen session can persist after the password has been changed. Response must therefore cover sessions, refresh tokens, access tokens, and related devices/credentials, not just password resets.

## 4. TLS: the foundational transport protection layer

**TLS** provides encryption, data integrity, and certificate-based endpoint authentication in standard configurations. To resist MITM, clients must verify certificates properly and connect to the exact intended hostname.

### 4.1. What must the client verify?

When establishing an HTTPS connection, the client must verify at a minimum:

1. **Trust chain:** the server certificate chains to a trust anchor/CA trusted by the client per policy.
2. **Hostname:** the accessed hostname matches an identity in Subject Alternative Name (SAN) per hostname verification rules.
3. **Validity period:** current time falls between `notBefore` and `notAfter`.
4. **Intended usage:** certificate and key are permitted for server authentication per appropriate Key Usage/Extended Key Usage policies.
5. **Signatures and algorithms:** certificate chain and algorithms meet secure configuration standards; reject weak algorithms or disallowed profiles.
6. **Revocation policy:** apply certificate status checking suited to the environment, understanding client soft-fail/cache behavior rather than assuming every client checks revocation identically.

If verification fails, applications should not let users click "proceed anyway" on sensitive login flows. **Never disable hostname or trust chain verification to fix connection errors.** Fix the trust store, certificate, hostname, or environment configuration instead.

### 4.2. TLS configuration and anti-downgrade

- Use HTTPS for all authentication pages and endpoints; never send credentials/tokens over HTTP.
- Prefer TLS 1.3; if TLS 1.2 compatibility is needed, use recommended cipher suites and key groups, disabling obsolete versions/configs per operational policy.
- Enable **HTTP Strict Transport Security (HSTS)** after verifying all relevant hosts/subdomains work properly over HTTPS. Evaluate scope carefully before enabling `includeSubDomains` and preload.
- Disallow loading login content or sensitive scripts over mixed content; use HTTPS redirects and validate all callback/redirect URLs.
- Manage certificates, private keys, CAs, and automated renewals; alert on expiring, unexpectedly changed, or seemingly mis-issued certificates.
- If TLS terminates at a CDN/load balancer, protect the hop from termination to backend; authenticate connection sources and strip client-supplied identity headers.

**HSTS does not replace certificate verification.** It instructs browsers to use HTTPS for known hosts, reducing HTTP downgrade risk. It does not stop users from entering credentials into another phishing domain that has valid HTTPS.

### 4.3. TLS inspection and certificate pinning

Some organizations deploy TLS-inspecting proxies using an internal CA installed on managed devices. This is a **trusted intermediary** capable of viewing traffic after TLS termination. Policies must disclose scope, tightly govern CA keys, restrict log access, and maintain incident plans if the CA/proxy is compromised. Unknown CAs should never be installed on user devices.

**Certificate/public-key pinning** can restrict accepted keys/certificates in client-controlled apps, though it is not a default fit for every web app. Bad pins or missing backup/update plans can break all client connectivity during certificate rotation. If used, pin appropriately (often considering public key/SPKI), keep backup pins, establish clear rotation procedures and threat models; pinning does not protect a compromised endpoint.

## 5. Binding authentication to the exact origin, issuer, and audience

TLS protects a connection to a hostname; authentication protocols need extra bindings so proof cannot be transferred to another service or transaction.

### 5.1. Passkeys/WebAuthn: phishing resistance via origin binding

In WebAuthn, the authenticator generates an assertion based on the RP's challenge. The server verifies the signature with the registered public key, checking challenge, `origin`, RP ID hash, and policy-required flags. The private key is scoped to the matching RP context, preventing a phishing site at a different origin from obtaining an assertion usable at the real RP.

For example, a passkey registered for `login.example.com` will not automatically generate a valid assertion for `login-example.attacker.invalid`. Lookalike domains do not alter the origin. Therefore:

- Display and validate the exact domain during registration/login; do not use a broader wildcard RP ID than needed.
- The server configures expected origin/RP ID itself; never take them from client-sent data.
- Verify challenges are fresh, time-limited, and single-use.
- Protect passkey enrollment so attackers cannot add their own authenticator to a victim's account.

Passkeys substantially reduce credential phishing and OTP relay risk, yet cannot stop every form of takeover. Malware can control an unlocked session, attackers can trick users into another permission flow, or weak recovery can bypass passkeys. The full credential and session lifecycle must be protected.

### 5.2. OAuth 2.0 / OpenID Connect

For apps logging in via an IdP, use **Authorization Code Flow with PKCE** per current implementation guidance. Key bindings include:

| Component | Purpose | Pitfalls to avoid |
| --- | --- | --- |
| `state` | Binds callback to client-initiated transaction, mitigating CSRF/login injection | Accepting empty state, skipping validation, or reusing state |
| PKCE (`code_challenge`/`code_verifier`) | Protects authorization code if intercepted | Not verifying verifier when exchanging code |
| `nonce` in OIDC | Binds ID token to client's auth request, preventing flow-level replay/mix-up | Skipping nonce check or accepting tokens from another transaction |
| `iss` | Identifies authorization server/issuer | Trusting client-claimed issuer or failing to distinguish multiple IdPs |
| `aud` | Identifies client/API the token was issued for | Accepting validly signed tokens minted for another client |
| Exact Redirect URI | Restricts code/token delivery to unexpected endpoints | Wildcards or open redirects controlled by attackers |
| Front/back-channel TLS | Protects requests/responses and code/token material | Skipping cert checks or placing tokens in URLs/logs |

Clients must verify expected issuer, signature, audience, expiration, and nonce per OIDC. Use `(iss, sub)` as the identity key from the IdP; never link accounts solely on matching emails. Exchange authorization codes over a protected back-channel; avoid storing codes, ID tokens, or access tokens in logs or unnecessary URLs.

PKCE protects against code interception but does not replace `state`, issuer validation, redirect URI validation, and token verification. These measures protect different boundaries.

### 5.3. Channel binding and proof of possession

Some protocols support **channel binding**: tying authentication proof to the active secure channel, such as `tls-exporter` in protocols designed to use it. When client and server verify the same binding value, proof moved to another connection can become invalid. Use only standardized mechanisms with proper library support; never invent custom binding values by ad-hoc hashing of TLS details.

For tokens, **proof-of-possession** reduces the risk of stolen bearer tokens being used elsewhere. Mechanisms like mTLS-bound access tokens or DPoP bind tokens to a key the client must prove it holds. They add implementation complexity and do not automatically protect against compromised endpoints or attackers controlling the client itself.

## 6. Protecting sessions and tokens after authentication

A secure TLS connection does not guarantee a secure session if the app leaks cookies or accepts out-of-context tokens.

### 6.1. Session cookies

- Use cookies with appropriate `Secure`, `HttpOnly`, `SameSite`, and minimal `Path`/`Domain`; consider the `__Host-` prefix for host-only cookies with `Secure`, `Path=/`, and no `Domain`.
- Never place session IDs in URLs, query strings, fragments, logs, referrers, or analytics.
- Issue a new session ID after login, step-up, or privilege changes; invalidate old IDs to prevent session fixation.
- Apply idle and absolute timeouts; allow viewing/revoking device sessions; revoke sessions upon takeover detection or account closure.
- Because browsers attach cookies automatically, use CSRF tokens/`Origin` checks and proper HTTP methods; `SameSite` is only one layer.

### 6.2. Access tokens and refresh tokens

Verifiers must check signature/issuer, audience, lifetime (`exp`, `nbf` if present), subject, scope/claims, and allowed algorithms/keys. A validly signed JWT with the wrong `aud` must be rejected by the API. Stolen bearer tokens can be reused until expiration or revocation, so consider short lifetimes, refresh token rotation/reuse detection, introspection, or sender-constrained tokens as needed.

Keep tokens out of URLs and logs. For web apps, consider BFF to hold access/refresh tokens server-side and issue only secure session cookies to browsers. For mobile/native, use OS secure storage and protect redirect/deep-link flows. Never treat a validly signed token as sufficient without checking issuer, audience, and permissions.

### 6.3. Service-to-service

For workloads, use mTLS or workload identity to authenticate peers; give each service its own identity, with appropriately scoped certificates/tokens, lifetimes, and audiences. If TLS terminates at a gateway, protect the gateway → service hop, authenticate the gateway, strip client-sent principal headers, and trust only metadata signed/verified by the trusted proxy. Service identity does not replace end-user authorization checks when acting on a user's behalf.

## 7. Layered defenses

No single measure stops all MITM attacks. Multiple layers are required, each addressing a specific boundary.

| Layer | Measures | Objective |
| --- | --- | --- |
| **Network / transport** | Secure HTTPS/TLS configs, hostname/chain checks, HSTS, backend hop protection, mTLS where appropriate | Prevent eavesdropping/tampering and endpoint spoofing on the channel |
| **DNS / routing** | DNS management, resolver protection, anomaly monitoring; DNSSEC when modeled | Reduce risk of steering clients to wrong endpoints; still verify TLS |
| **Browser / client** | Never bypass certificate errors, prevent mixed content, protect extensions/devices, keep browsers updated | Prevent clients from accepting untrusted endpoints |
| **Authentication protocol** | WebAuthn/passkeys; OIDC state/nonce/PKCE; random single-use challenges with proper origin/issuer | Prevent phishing, relay, replay, and account mix-up |
| **Credentials** | No password reuse, phishing-resistant MFA, secret/key protection, rotation and revocation | Reduce credential theft and reuse |
| **Sessions/tokens** | Protected cookies, session rotation, token audience/TTL, introspection or proof-of-possession | Reduce post-login session hijacking and replay |
| **Authorization** | Least privilege, server-side tenant/resource checks, step-up for risky actions | Limit blast radius if an identity or session is hijacked |
| **Monitoring/response** | Detect anomalous logins, token reuse, certificate changes, revoke sessions/credentials | Detect and shorten attacker persistence |

### 7.1. Policy on certificate errors

Users and applications should never be instructed to bypass certificate warnings to proceed with login. For enterprise environments, provide controlled remediation steps: check hostname, device clock, trust store, intermediate certificates, and proxy settings. If test environments need a custom CA, install that specific trust anchor only in test environments completely isolated from production; never deploy `TrustAll`.

### 7.2. Choosing phishing-resistant MFA

MFA raises the bar for attackers, yet **not all MFA is phishing-resistant**. SMS and TOTP can be relayed; push can suffer fatigue; WebAuthn/passkeys bind to origin and provide stronger phishing resistance when properly implemented. For privileged accounts, prefer phishing-resistant authenticators backed by equally protected recovery.

## 8. Monitoring, detection, and incident response

MITM may leave no direct application-level error if an attacker simply relays a valid session. Monitoring should therefore combine authentication events, device signals, tokens, TLS infrastructure, and access behavior.

### Signals to monitor

- Logins from a new ASN, location, or device right after phishing indicators or unusual OTP entries.
- Repeated auth attempts, continuously rejected MFA pushes, or unexplained passkey/MFA enrollments.
- Simultaneous session/token usage across implausible devices or locations; refresh token reuse after rotation.
- Unscheduled server certificate changes, unfamiliar issuer/CA, sudden spikes in hostname/certificate errors, or unusual DNS changes.
- Proxies/gateways receiving unexpected identity headers, misconfigured internal TLS hops, or services calling APIs with wrong audiences.
- Unusual traffic to login endpoints, or unapproved changes to redirect URIs or IdP issuers.

No single signal proves MITM conclusively. Combine context, reduce false positives, and protect privacy. Logs must avoid raw passwords, OTPs, private keys, session cookies, or intact tokens; use correlation IDs, masked credential/session IDs, or proper audit identifiers.

### Response workflow when token/session theft is suspected

1. **Block the attack path:** isolate malicious endpoints/proxies, block domains/IPs per investigation, fix affected DNS/routes or CA configurations.
2. **Cut existing access:** revoke sessions, refresh tokens, revocable access tokens, and related sessions; disable compromised credentials. For self-contained tokens, execute revocation policies or controlled expiry wait per risk severity.
3. **Restore authentication methods:** change potentially exposed passwords, rotate TOTP seeds/recovery codes if needed, remove unrecognized passkeys/certificates, and re-enroll via verified sessions.
4. **Check persistence and account changes:** review recovery emails/phones, trusted devices, OAuth grants, forwarding rules, API keys, and privilege changes.
5. **Investigate scope:** determine accessed data, window of session abuse, services that trusted the token, and relevant infrastructure logs.
6. **Notify and improve:** notify per incident procedures, assist users, and update threat models, token/session policies, certificates, and MFA.

Resetting a password without revoking sessions/tokens can leave attackers with active access. Conversely, revoking sessions without remediating compromised endpoints or proxies can lead to new credentials being stolen again.

## 9. Secure configuration and verification examples

### 9.1. Java HTTPS client: keeping default TLS verification

With Java `HttpClient`, do not install a `TrustManager` accepting all certificates and do not disable hostname verification. The minimal example below uses the runtime's default SSL context; trust stores must be properly managed per environment:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import javax.net.ssl.SSLContext;

HttpClient client = HttpClient.newBuilder()
    .sslContext(SSLContext.getDefault()) // Keep default certificate verification.
    .followRedirects(HttpClient.Redirect.NEVER) // Handle redirects intentionally.
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://login.example.com/health"))
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request, HttpResponse.BodyHandlers.ofString()
);
```

This snippet only illustrates not disabling TLS verification; it does not implement login, OIDC, or authorization checks. In production, manage trust stores, redirect policies, timeouts, logging, and response contents. Never automatically forward credentials to a new hostname upon redirect.

### 9.2. OIDC verification pseudocode before creating a session

```text
callback = receiveAuthorizationResponse()

transaction = consumePendingLogin(callback.state)  // single-use, exact client
if transaction missing or expired: DENY
if callback issuer != transaction.expectedIssuer: DENY

tokens = exchangeCodeOverVerifiedTLS(
    code = callback.code,
    redirectUri = transaction.exactRedirectUri,
    codeVerifier = transaction.pkceVerifier
)

claims = verifyIdToken(
    signature = trustedIssuerKeys,
    issuer = transaction.expectedIssuer,
    audience = transaction.clientId,
    nonce = transaction.nonce,
    timeClaims = true
)

subject = identityMap.lookup(issuer = claims.iss, subject = claims.sub)
if subject missing or account inactive: DENY

session = createNewOpaqueSession(subject, tenant, verifiedAuthContext)
invalidatePreAuthSession()
issueSecureCookie(session)
```

The pseudocode highlights bindings before session issuance. In practice, use maintained OIDC libraries, properly handling issuer discovery/JWKS rotation, token exchange errors, PKCE, state/nonce, and account linking policies; never write custom parsers or signature verifiers for production.

### 9.3. Testing in authorized environments

Security test proxies may be used in a lab to confirm applications **reject** untrusted certificates, wrong hostnames, HTTP downgrades, wrong-audience tokens, and invalid-state callbacks. Never intercept others' devices or accounts without authorization. Testing aims to prove defenses work, not harvest real credentials.

## 10. Anti-MITM test matrix

| Scenario | Expected result |
| --- | --- |
| HTTPS returns self-signed cert not in trust store | Client rejects connection; no bypass option in sensitive flows |
| Valid cert with mismatched hostname | Client rejects hostname mismatch |
| Expired cert or wrong server-authentication usage | Connection rejected per policy |
| Client redirected to HTTP | HSTS/HTTPS policy blocks downgrade; credentials never sent over HTTP |
| Phishing reverse proxy relays password + TOTP | Test shows OTP can be relayed; system prioritizes phishing-resistant methods and domain warnings |
| Passkey invoked from origin different from registered RP | Assertion invalid for real RP; server rejects |
| Used or expired WebAuthn challenge | Replay rejected |
| OIDC callback with wrong or replayed `state` | No session created |
| ID token with wrong `iss`, `aud`, or `nonce` | No session created; no account mapped |
| Intercepted authorization code without PKCE verifier | Cannot exchange code for tokens |
| Validly signed JWT with wrong audience or issuer | API rejects |
| Session cookie placed in URL or logs | Log/telemetry tests find no session secrets; app does not emit IDs in URLs |
| Pre-auth session ID retained after login | Invalidated; fresh ID issued for authenticated session |
| TLS-terminating gateway yet backend receives client-sent principal header | Spoofed header stripped; backend trusts only authenticated gateway |
| Single session/token used concurrently in anomalous contexts | Detected per policy with revocation/step-up capability |
| Credential exposed and password reset while old sessions live | Test catches active old sessions; response workflow must revoke tokens/sessions |

## 11. Practice scenario

A company receives a report that an employee was tricked into logging into `company-login.example.attacker.invalid`. That site had valid HTTPS. The employee entered their password and TOTP code; afterward, the attacker used the session cookie to open the internal dashboard. The company's own app also uses HTTPS with a valid certificate. Operations initially assumed "TLS is enabled so it cannot be MITM."

**Task:** describe the attack flow, identify the misunderstood trust boundary, and propose prioritized countermeasures.

**Analysis guide:**

1. The browser connects via TLS to the phishing domain; the certificate is valid for **the attacker's domain**, not proving it is the company's domain.
2. The reverse proxy opens a separate TLS connection to the real IdP, relaying the login form and OTP; the proxy is an endpoint on both legs and sees all traffic.
3. The IdP authenticates successfully and returns cookies/tokens through the proxy; the attacker steals the session result. Per-hop TLS does not bind user proof to the company origin in password/TOTP methods.
4. Revoke sessions and refresh tokens, handle related tokens/access; change passwords, evaluate MFA/recovery, audit dashboard activity and account changes.
5. Prioritize WebAuthn/passkeys or phishing-resistant methods, domain verification, and user training; protect sessions, tokens, step-up, and anomalous login detection.
6. Retest with simulated AiTM in an authorized lab; verify passkeys do not issue assertions for fake origins and revoked tokens/sessions cannot be reused.

**Scenario conclusion:** HTTPS protects the channel to whichever endpoint the client selected. If users are steered to a phishing endpoint, valid TLS for the spoofed domain does not make it the real service. Defending against MITM in authentication must combine server verification, origin/issuer/audience binding, phishing-resistant MFA, and post-auth session/token protection.

## 12. Self-check questions

1. **How does MITM differ from passive eavesdropping?** MITM can actively intercept, forward, modify, replay, or spoof messages between two parties.
2. **Why can HTTPS with a valid certificate still appear in AiTM phishing?** Because the valid certificate can belong to the phishing domain; the browser is securing the connection to that exact spoofed endpoint.
3. **Why can TOTP be relayed in real time?** Because the attacker forwards the code the user just entered to the real IdP within its validity window; the code is not cryptographically bound to the origin of the page the user sees.
4. **What does WebAuthn/passkey phishing resistance rely on?** Proof is bound to RP ID/origin and challenge, so assertions for spoofed origins are invalid at the real RP.
5. **Do PKCE, state, and nonce share the same purpose?** No. They protect distinct bindings in OAuth/OIDC: code interception, callback transaction binding, and binding the ID token to the auth request.
6. **Why is changing the password insufficient after a session cookie is stolen?** Because the cookie is an independent bearer credential; existing sessions/tokens must be revoked and persistence checked.
7. **What does a TLS inspection proxy mean in a threat model?** It is a trusted intermediary able to decrypt at TLS termination; the CA and proxy must be protected as sensitive components.

**Takeaway:** Defending against Man-in-the-middle in authentication requires protecting **both the channel and the semantic binding of proof**. Verify TLS hostnames properly, bind passkeys/OIDC to origin and issuer, prevent downgrades/replay/relay, protect cookies/tokens, and revoke sessions on incidents. An encrypted channel to the wrong endpoint can still hand credentials directly to an attacker.
