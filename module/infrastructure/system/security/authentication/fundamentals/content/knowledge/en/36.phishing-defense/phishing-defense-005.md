# Origin binding

> **Chapter:** Phishing defense  
> **Topic:** Origin binding  
> **Scope:** This lesson belongs to the SECURITY_AUTHENTICATION_FUNDAMENTALS module, exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. It explains how to bind an authentication event to the intended web origin, particularly in WebAuthn/passkeys, OAuth/OIDC callbacks, cookies, and cross-origin requests; while distinguishing origin binding from TLS, CORS, device binding, and transaction confirmation.

## 1. What is Origin Binding?

**Origin binding** is the principle of tying a credential, response, or authentication operation to the exact web origin expected by the application. As a result, proof generated for a legitimate website cannot be arbitrarily reused on a spoofed website at a different address.

For example, Mai signs into `https://login.example.edu` using a passkey. The browser and authenticator execute WebAuthn for the configured relying party ID (RP ID). The assertion carries the origin of the page invoking the WebAuthn API and the hash of the RP ID. The server validates both against its configuration. If Mai is lured into opening a fake website with a similar name, such as `https://login-example.edu`, the passkey for `example.edu` cannot be used as a valid credential for that fake website's RP ID.

Origin binding is an important defense layer against phishing, yet does not solve every problem:
- It does not stop users from manually entering passwords on a fake page.
- It does not guarantee the device or browser is free of malware control.
- It does not automatically verify the user read the transaction details accurately.
- It does not replace issuer, audience, session, authorization, or account state checks.

### Learning Objectives

After this lesson, learners can:

1. Define origin in terms of scheme, host, and port.
2. Distinguish origin from URL, site, domain, RP ID, and TLS certificate.
3. Explain how WebAuthn binds assertions to origin and RP ID.
4. Validate `clientDataJSON.origin`, `authenticatorData.rpIdHash`, challenge, and signature.
5. Design appropriate RP IDs and origin allowlists without overly broad wildcards.
6. Combine redirect URIs, `state`, `nonce`, and PKCE in OAuth/OIDC.
7. Protect cookies, CSRF, and `postMessage` along origin boundaries.
8. Identify risks from subdomains, IDN homographs, reverse proxies, and Host header configurations.
9. Understand the limitations of origin binding and build anti-phishing tests.

## 2. How Is an Origin Constructed?

In the web platform, a typical origin is defined by a tuple of three components:

- **Scheme:** the protocol, such as `https` or `http`.
- **Host:** the hostname or host address normalized by a URL parser.
- **Port:** the effective connection port.

Examples:

| URL | Origin |
| --- | --- |
| `https://login.example.edu/sign-in` | `https://login.example.edu` |
| `https://login.example.edu/help` | `https://login.example.edu` |
| `https://login.example.edu:8443/sign-in` | `https://login.example.edu:8443` |
| `http://login.example.edu` | `http://login.example.edu` |
| `https://portal.example.edu` | `https://portal.example.edu` |

Path, query, and fragment are not part of the origin. Two URLs with different paths sharing the same scheme, host, and port generally share the same origin. Conversely, changing scheme, host, or port produces a different origin.

Default ports are normalized by URL parsers according to scheme: HTTPS normally uses 443 and HTTP normally uses 80. Never implement origin comparison logic by slicing URL strings or stripping ports based on guesses; use standard parsers and protocol rules.

## 3. Distinguishing Origin, Site, Domain, RP ID, and URL

Related concepts serve different purposes:

| Concept | Meaning | Example |
| --- | --- | --- |
| **URL** | Full address of a resource | `https://login.example.edu/account?tab=security` |
| **Origin** | Scheme + host + port | `https://login.example.edu` |
| **Site** | Concept used in some browser policies, usually based on scheme and registrable domain | `https://example.edu` |
| **Domain/hostname** | Host name in DNS | `login.example.edu` |
| **RP ID** | Domain identifier to which WebAuthn credentials are bound | `example.edu` |
| **TLS certificate identity** | Hostname to which a server certificate is issued to verify TLS connections | `login.example.edu` |

Origin and site are not synonymous. For instance, `https://login.example.edu` and `https://portal.example.edu` are two distinct origins yet can be considered same-site under browser rules. Consequently, `SameSite` cookies and the same-origin policy address different problems.

RP ID is not an origin: it contains neither scheme nor port. An origin such as `https://login.example.edu` can use RP ID `login.example.edu`, and under valid conditions can use the parent domain `example.edu`. The server must still verify the specific permitted origin.

## 4. Which Phishing Types Does Origin Binding Defend Against?

Phishing sites try to convince users they are signing into the real service. Attackers may:
- register domains closely resembling the real name;
- use misleading subdomains;
- copy the UI and logos;
- obtain a valid TLS certificate for the fake domain;
- relay user-entered passwords or OTPs in real time;
- ask users to approve an attacker-initiated sign-in.

If credentials are not bound to the website, users can enter passwords/OTPs on the fake page and attackers relay that data to the real service.

With passkeys/WebAuthn, the authenticator produces an assertion in the RP ID context; client data also records the origin. A fake site on a different domain cannot ask the authenticator to produce a valid assertion for the real website's RP ID. Because the server verifies origin and RP ID hash, it rejects responses from the wrong origin.

~~~mermaid
sequenceDiagram
    participant U as User
    participant P as Phishing site
    participant A as Authenticator
    participant R as Real RP
    U->>P: Open fake page mimicking real UI
    P->>A: Request WebAuthn with fake domain RP ID
    A-->>P: No matching credential / assertion for different RP
    P->>R: Attacker attempts forged or wrong-origin response
    R->>R: Verify origin + rpIdHash + challenge + signature
    R-->>P: Reject
~~~

Origin binding does not prevent all scams. Users can still be tricked into transferring money, granting OAuth permissions, installing malware, or entering passwords on fake pages. It prevents certain credential proofs from being successfully relayed across different origins.

## 5. TLS Protects the Connection, Not Phishing Prevention by Itself

HTTPS/TLS protects the confidentiality and integrity of the transport channel, while helping the browser verify the server holds a valid certificate for the accessed hostname. However, an attacker can own a fake domain and obtain a valid TLS certificate for it.

Example:
- Real website: `https://login.example.edu`
- Fake website: `https://login-example.edu`

Both can use HTTPS and display the padlock icon. TLS indicates the connection to the hostname in the URL is protected per certificate validation; it does not prove that hostname belongs to the brand the user has in mind.

Therefore:
- HTTPS is a baseline requirement for modern logins.
- HSTS mitigates downgrade attacks and certain HTTP risks.
- Users and systems must verify exact hostnames/origins.
- Passkeys/WebAuthn add credential binding to RP ID/origin.
- Never treat the padlock icon as proof that a website is an official service.

## 6. WebAuthn Binds Credentials to RP ID and Origin

In WebAuthn, two fields are critical:

1. **`clientDataJSON.origin`:** the origin of the client context that initiated the WebAuthn operation.
2. **`authenticatorData.rpIdHash`:** the SHA-256 hash of the RP ID used by the authenticator.

The authenticator signs data consisting of `authenticatorData` and the hash of raw `clientDataJSON`. The server must verify the signature using the registered credential's public key and validate origin/RP ID against trusted configuration.

Common fields in client data:
- `type`: e.g., `webauthn.get` for an assertion;
- `challenge`: RP-generated challenge;
- `origin`: page origin;
- `crossOrigin`: signal indicating cross-origin context if applicable;
- `topOrigin`: top-level origin in certain cross-origin flows.

In authenticator data:
- `rpIdHash`: hash of the RP ID;
- UP (User Presence) flag;
- UV (User Verification) flag;
- sign counter if provided by the authenticator;
- extension data if used.

Never merely decode and trust the payload. All fields must be verified as part of full WebAuthn verification.

## 7. WebAuthn Origin Binding Verification Flow

An RP verifier should perform the following checks per specification and a vetted WebAuthn library:

1. Look up the pending authentication transaction by stored challenge/session.
2. Decode `clientDataJSON` while preserving the raw original bytes to compute the hash.
3. Verify `type` matches the ceremony, e.g., `webauthn.get`.
4. Verify challenge matches the transaction, is unexpired, and unused.
5. Parse origin with a standard URL parser and compare against an exact origin allowlist.
6. Handle `crossOrigin`/`topOrigin` per policy; reject cross-origin flows unless configured.
7. Compute SHA-256 of the configured RP ID and compare against `authenticatorData.rpIdHash`.
8. Verify the signature over `authenticatorData || SHA-256(clientDataJSON)` using the credential's public key.
9. Verify UP and UV per policy.
10. Verify credential ID/account binding, credential status, and required extensions.
11. Consume the challenge once and finalize the transaction in a replay-resistant manner.

### Assertion Data Illustration

~~~json
{
  "id": "credential-id",
  "type": "public-key",
  "response": {
    "clientDataJSON": "<base64url-encoded-client-data>",
    "authenticatorData": "<base64url-encoded-authenticator-data>",
    "signature": "<base64url-encoded-signature>",
    "userHandle": "<optional-user-handle>"
  }
}
~~~

These values only illustrate structure. Assertions cannot be verified merely by decoding JSON; signature, challenge, origin, RP ID hash, credential, and flags must all be checked per WebAuthn.

## 8. RP ID Must Be Chosen Intentionally

RP ID is the domain to which passkeys are bound. It:
- contains no scheme;
- contains no port;
- contains no path;
- must satisfy domain relationship rules with the current origin;
- must not be a public suffix like `com` or `co.uk`.

For example, `https://login.example.edu` can use RP ID `login.example.edu`; depending on valid configuration, it may choose `example.edu` to share credentials across subdomains belonging to the same relying party.

### What Are the Implications of a Broad RP ID?

If the parent domain is chosen as RP ID, eligible subdomains may invoke WebAuthn with that RP ID. This helps systems with multiple subdomains, yet expands the impact if one subdomain is hijacked or suffers XSS.

The server must:
- maintain an explicit origin allowlist;
- not accept every subdomain merely because it shares the RP ID;
- govern subdomain takeover and DNS;
- isolate applications without equal trust levels onto separate RP IDs where appropriate;
- avoid arbitrarily changing RP ID after credentials are registered, as existing credentials may become unusable.

A narrow RP ID is generally easier to scope. Choose a broad RP ID only with clear architectural requirements and corresponding origin controls.

## 9. Origin Allowlists: Exact Matching

The RP should configure an explicit list of permitted origins, such as:

~~~text
https://login.example.edu
https://account.example.edu
https://localhost:8443   # local development environment only
~~~

In production, include only strictly necessary origins in the allowlist. Never use:
- substring checks like `origin.contains("example.edu")`;
- suffix checks lacking domain label boundaries;
- full-subdomain wildcards without a threat model;
- `Host`/`X-Forwarded-Host` values supplied by untrusted requests;
- origins taken from client-submitted query parameters or form fields.

For example, `https://example.edu.attacker.invalid` contains the substring `example.edu` yet does not belong to that domain. Substring matching can mistakenly accept fake origins.

Parse origins according to standards, normalize scheme/host/port per URL semantics, and compare against managed configuration. Never add wildcards or strip ports just to "make login work".

## 10. Origin Binding Does Not Mean Device Binding

WebAuthn origin binding binds credential proof to RP ID and origin. It does not necessarily prove:
- the private key resides on the exact physical device originally registered;
- the credential has not been synced across devices;
- the device is free of malware;
- the user is on an organization-managed device;
- the user viewed and approved transaction details.

A passkey can sync across a platform ecosystem. Even when usable across multiple devices, the credential remains bound to the RP ID. If device assurance is needed, supplement with device certificates, attestation, or MDM signals per policy; those signals serve different goals and carry their own limits.

## 11. Passwords and OTPs Lack Equivalent Origin Binding

Passwords are user-typed secrets. A fake site can ask users to enter a password and relay it to the real website. OTPs can also be relayed by attackers in real time.

Measures such as:
- URL and hostname verification;
- password managers with domain matching;
- MFA;
- phishing warnings;
- rate limiting;
- anomalous login detection;

reduce risk, yet passwords/OTPs do not possess cryptographic origin binding the way WebAuthn does.

TOTP does not bind codes to a website, transaction, or RP ID. SMS OTP is even more vulnerable to relay or SIM swap theft. For systems requiring strong phishing resistance, prioritize passkeys/security keys and perform full WebAuthn verification.

## 12. OAuth/OIDC: Binding Callbacks to Redirect URIs

In OAuth/OIDC, authorization responses must return to the redirect URI registered for the client. The authorization server must validate redirect URIs per protocol rules; avoid broad wildcards and open redirects.

RPs/clients should combine:
- **Exact redirect URI registration:** accept only registered callbacks per applicable rules.
- **state:** binds the response to the browser transaction, mitigating login CSRF and response mix-ups.
- **PKCE:** binds the authorization code to the code verifier held by the client that initiated the request.
- **nonce:** binds the ID Token to the OIDC authentication request.
- **issuer validation:** verifies the response originated from the expected OP.
- **audience validation:** verifies the ID Token is intended for the current client.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant RP as Client / RP
    participant OP as Authorization Server
    B->>RP: Start sign-in
    RP->>RP: Generate state, nonce, PKCE verifier
    RP-->>B: Redirect to OP with registered redirect_uri
    B->>OP: Authorization request
    OP-->>B: Redirect back to callback + code + state
    B->>RP: Callback
    RP->>RP: Verify state and pending transaction
    RP->>OP: Exchange code + PKCE verifier
    OP-->>RP: ID Token / Access Token
    RP->>RP: Verify issuer, audience, signature, nonce
~~~

OAuth redirect URI binding is not identical to WebAuthn origin binding, yet similarly helps bind responses to the right client and callback. Never allow users or query parameters to choose arbitrary redirect targets.

## 13. Cookies and Origin/Host Scope

Cookies are sent automatically based on domain/path and browser attributes. Misconfiguration can over-expose session credentials.

Recommendations for session cookies:
- prefer host-only cookies if subdomain sharing is unnecessary;
- use `Secure` to transmit only over HTTPS;
- use `HttpOnly` to prevent JavaScript from reading cookies directly;
- set `SameSite` suited to the flow;
- consider the `__Host-` prefix with `Path=/` and no `Domain` attribute;
- never set session cookies on a parent domain if subdomains carry different trust levels.

Example:

~~~http
Set-Cookie: __Host-session=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Broad `Domain` cookies are not a substitute for SSO. If subdomains must share login state, use federation or explicitly designed session exchange mechanisms rather than sharing bearer cookies across all subdomains.

## 14. CSRF and Origin Header Checks

The `Origin` header can help the server identify the source of a state-changing request. For sensitive endpoints, the server can check `Origin` against an allowlist and enforce CSRF tokens/`SameSite` per threat model.

Example:
- a POST request from `https://account.example.edu` is accepted if it is a valid origin for the endpoint;
- a request from `https://evil.invalid` is rejected;
- requests missing `Origin` are handled per explicit policy, never automatically treated as trusted.

Never use the `Origin` header as proof of login. Clients may omit `Origin` in certain requests; non-browser clients can set headers arbitrarily; misconfigured proxies or middleware can strip header data. Origin checks are a CSRF defense layer, not a substitute for session authentication and authorization.

## 15. CORS Is Not an Authentication Mechanism

CORS (Cross-Origin Resource Sharing) is a browser policy controlling whether JavaScript on one origin may read responses from another origin. CORS does not prove caller identity and does not prevent all CSRF by itself.

Common misconceptions:
- "Enabling CORS only for the real domain protects the API." False: requests can still be sent in some scenarios; CORS primarily governs response-read access.
- "Presence of `Access-Control-Allow-Origin` means the request is authenticated." False: authentication requires valid cookies/tokens/credentials.
- "CORS replaces CSRF tokens." False: dedicated CSRF defenses are needed for cookie-authenticated state-changing requests.
- "CORS Origin can be wildcard when credentials are enabled." Browsers enforce specific restrictions; misconfiguration can expose data.

Echo an origin only after exact allowlist validation; never blindly reflect arbitrary `Origin` headers from requests.

## 16. postMessage and Cross-Origin Iframes

Applications may use `window.postMessage` to exchange data across windows/iframes. Here, origin is a critical part of trust control.

Principles:
- specify an exact `targetOrigin`, never use `*` for sensitive data;
- when receiving messages, strictly verify `event.origin`;
- verify `event.source` if binding to a specific window is required;
- validate schema, message type, and transaction state;
- never send tokens or secrets to unpermitted origins;
- never treat a message from a valid origin as authorization for arbitrary actions.

For WebAuthn inside cross-origin iframes, configure according to WebAuthn/Permissions Policy rules and verify `crossOrigin`/`topOrigin` properly. If the application does not need embedded flows, rejecting cross-origin ceremonies is generally safer.

## 17. Reverse Proxies, Host Headers, and External Origin

Applications behind reverse proxies may receive internal requests over HTTP or internal hostnames, while users access them via HTTPS and public hostnames. If an application infers origin from untrusted headers, attackers can manipulate callback URLs, redirects, or origin validation.

Controls:
- configure explicit public/external origins server-side;
- trust `Forwarded`/`X-Forwarded-Host`/`X-Forwarded-Proto` only from authenticated proxies;
- proxies must strip client-supplied forwarded headers before inserting their own values;
- allowlist `Host` at ingress;
- never construct redirect URIs from arbitrary `Host` headers;
- ensure TLS across hops per threat model;
- verify callback configurations in every environment.

Never use the request `Host` header as a source of truth to dynamically add origins to allowlists. Proxy misconfigurations can turn origin checks into checks over attacker-controlled data.

## 18. IDN Homographs, Subdomains, and Canonicalization

Internationalized Domain Names (IDNs) can contain Unicode characters resembling Latin characters. Attackers can register domains visually similar to real domains. Browsers typically represent IDNs using punycode/canonicalization rules, though display behavior can vary.

Other risks:
- `login.example.edu.attacker.invalid` is not a subdomain of `example.edu`;
- abandoned subdomains can be taken over;
- overly broad cookie `Domain` attributes can be impacted by weaker subdomains;
- parent-domain RP IDs expand the scope of origins needing protection;
- ad-hoc Unicode/ASCII comparisons can introduce bypasses.

Principles:
- use standard URL parsers and domain libraries;
- never hand-roll Unicode normalization or suffix matching;
- govern DNS/subdomains and remove unused records;
- avoid broad origin wildcards;
- use origin allowlists canonicalized under standard rules;
- include IDN/punycode cases in tests and forensic logs.

## 19. What Are the Limits of Origin Binding?

Origin binding is not an omnipotent defense layer.

| Scenario | What does origin binding help with? | What else is needed? |
| --- | --- | --- |
| Different phishing domain | Passkey proof for real RP cannot be used on fake origin | User education, password managers, and domain warnings. |
| Valid TLS on fake domain | Does not mistake fake domain's certificate for real origin | Verify domains and use passkeys. |
| Password entered on fake page | Does not prevent password disclosure | Passkeys, password managers, phishing-resistant MFA, and incident response. |
| Malware on real origin | Origin may still look valid while content is controlled | Browser/device security, CSP, patching, and monitoring. |
| XSS on real origin | Scripts running inside valid origin can manipulate session | Output encoding, CSP, dependency security, and session controls. |
| Subdomain takeover | Subdomain origin may fall within broad RP ID scope | Narrow origin allowlists, DNS/subdomain governance. |
| Compromised device | Credentials may be invoked from a controlled environment | Device posture, revocation, and risk-based step-up. |
| Transaction altered after display | WebAuthn origin binding does not sign amount/payee by itself | Transaction confirmation/dynamic linking/trusted display. |

If an attacker controls the real origin, origin binding cannot distinguish legitimate code from malicious code running under the same origin. Protecting the origin is part of protecting the entire application.

## 20. Logging and Operations

Safe to log:
- parsed/canonicalized origin;
- configured RP ID and client ID;
- origin/RP ID hash verification results;
- reason codes such as origin mismatch, RP ID mismatch, challenge expired;
- correlation IDs and opaque credential references;
- allowlist/configuration version;
- environment (production/staging/development).

Never log:
- raw session cookies, authorization codes, ID/access/refresh tokens;
- private keys or raw credential secrets;
- full authenticator responses unless needed for investigation;
- unnecessary personal data.

Origin mismatches can indicate configuration bugs, browser extensions, app domain migrations, or phishing attempts. Monitor error rates by client/version and configuration changes; never automatically expand allowlists when error rates spike. Every origin/RP ID change requires review, approval, and testing prior to rollout.

## 21. WebAuthn Origin Verification Pseudocode

Java example illustrating core responsibilities; does not replace a WebAuthn library:

~~~java
VerifiedCredential verifyAssertion(
        AssertionResponse response,
        PendingChallenge pending,
        CredentialRecord credential) {

    ClientData clientData =
        webAuthnLibrary.parseClientData(response.clientDataJson());

    require(clientData.type().equals("webauthn.get"));
    require(challengeStore.matchesAndIsActive(
        pending.id(), clientData.challenge()));

    // Parse/canonicalize with a standards-compliant URL implementation.
    Origin origin = originParser.parse(clientData.origin());
    require(configuredAllowedOrigins().contains(origin));

    AuthenticatorData authData =
        webAuthnLibrary.parseAuthenticatorData(response.authenticatorData());

    byte[] expectedRpIdHash = sha256(configuredRpId().getBytes(UTF_8));
    require(constantTimeEquals(authData.rpIdHash(), expectedRpIdHash));

    byte[] clientDataHash = sha256(response.rawClientDataJsonBytes());
    byte[] signedBytes = concat(response.authenticatorData(), clientDataHash);

    signatureVerifier.verify(
        credential.publicKey(), signedBytes, response.signature());

    require(authData.userPresent());
    if (policy.requiresUserVerification()) {
        require(authData.userVerified());
    }

    credentialPolicy.requireActive(credential);
    challengeStore.consumeOnce(pending.id());

    return VerifiedCredential.from(credential, origin);
}
~~~

The pseudocode assumes the library handles base64url decoding, CBOR/authenticator data structure, algorithms, credential binding, and other mandatory checks. In production:
- hash the raw bytes of `clientDataJSON`, never parse and re-serialize before hashing;
- verify `crossOrigin` and `topOrigin` per policy;
- verify credential ID/account binding;
- handle sign counters per authenticator semantics;
- enforce challenge expiry, session transaction, and replay checks atomically;
- use a maintained, standards-compliant WebAuthn library.

## 22. Testing Origin Binding

| Test case | Expected result |
| --- | --- |
| WebAuthn assertion from exact origin | Proceed to validate remaining fields. |
| Origin with different scheme (`http` instead of `https`) | Reject. |
| Origin with different host | Reject. |
| Origin with different port | Reject if not in allowlist. |
| Origin with fake suffix like `example.edu.attacker.invalid` | Reject. |
| RP ID hash mismatch against configured RP ID | Reject. |
| Mismatched or already-used challenge | Reject. |
| Invalid `clientDataJSON.type` | Reject. |
| Invalid assertion signature | Reject. |
| Revoked credential | Reject. |
| UV required yet UV flag missing | Reject per policy. |
| Disallowed cross-origin iframe | Reject. |
| Policy-permitted cross-origin iframe | Fully verify origin, `topOrigin`, and Permissions Policy. |
| Parent domain RP ID with unlisted origin | Reject. |
| Subdomain takeover | Unlisted origins are not accepted. |
| IDN/punycode lookalike | Reject origins not matching canonical allowlist. |
| Spoofed Host header | Does not alter external origin or trusted redirect URI. |
| Client-supplied `X-Forwarded-Host` | Proxy strips it; app does not trust the value. |
| Unregistered OAuth callback redirect URI | Authorization server rejects. |
| Invalid OAuth `state` or missing transaction | RP rejects callback. |
| Wrong PKCE verifier | Token exchange fails. |
| Wrong OIDC issuer/audience | RP rejects token. |
| CORS reflecting arbitrary `Origin` | Security test fails. |
| CSRF request from unknown origin | Rejected per CSRF policy. |
| `postMessage` from unknown origin | Ignored/rejected. |
| `targetOrigin="*"` for sensitive messages | Caught by static/security review. |

### Per-Environment Configuration Testing

Verify production, staging, development, and localhost independently:
- origin allowlists do not mix environments;
- RP ID matches the expected domain;
- callback URIs match registrations;
- proxy headers are trusted only from proxies;
- cookie scopes are not broadened;
- no legacy domains or unmanaged subdomains remain;
- origin migrations have clear credential and redirect plans.

## 23. Scenario Exercise

An organization operates three applications: `login.example.edu`, `portal.example.edu`, and `admin.example.edu`. They choose RP ID `example.edu` for all three. The server validates origin using `origin.endsWith("example.edu")`. An abandoned legacy subdomain is vulnerable to attacker takeover. The application also accepts `X-Forwarded-Host` from requests and uses it to construct redirect URIs. During login, passwords and OTPs are accepted from any domain imitating the official portal UI.

**Analysis Prompts:**

1. Why does a parent-domain RP ID increase the scope requiring protection?
2. Which fake hostnames could the current suffix condition accept?
3. How should the origin allowlist be configured for the three applications?
4. When should RP IDs be separated per application?
5. Why does a TLS certificate on a fake subdomain not prove a website is official?
6. How should `X-Forwarded-Host` and external origin be handled?
7. How can passwords/OTPs be relayed, and what do passkeys change?
8. What tests should be added prior to deployment?

**Analysis guidance:** A parent RP ID allows eligible subdomains to invoke WebAuthn within that scope; therefore, exact origin verification is mandatory. Suffix matching lacking label boundaries and URL parsing can accept attacker hostnames. Configure an allowlist containing the exact origins of the three apps; consider separate RP IDs to isolate trust. Proxies must strip client-supplied forwarded headers and the app should use a statically configured external origin. TLS protects the visited hostname, not brand confirmation. Passwords/OTPs are not origin-bound; passkey assertions bind to RP ID/origin, yet protecting the real origin and performing full WebAuthn verification remain essential.

## 24. Review Checklist

- [ ] Origin is understood as scheme + host + port; path/query are not part of origin.
- [ ] Origins are parsed/canonicalized using standard libraries, never custom substring/suffix checks.
- [ ] Origin, site, domain, RP ID, and TLS certificate identity are clearly distinguished.
- [ ] HTTPS/TLS is enabled; padlock icons are never treated as proof of brand ownership.
- [ ] RP ID is not a URL; public suffixes are not used.
- [ ] RP ID scope is chosen intentionally with subdomain risk assessed.
- [ ] WebAuthn verifies `clientDataJSON.type`, challenge, origin, and cross-origin context.
- [ ] WebAuthn verifies `authenticatorData.rpIdHash`, signature, UP/UV, and credential binding.
- [ ] Raw `clientDataJSON` bytes are hashed directly without re-serialization before hashing.
- [ ] Origin allowlists contain exact origins with no arbitrary wildcards.
- [ ] OAuth redirect URIs are strictly registered; `state`, `nonce`, PKCE, issuer, and audience are validated.
- [ ] Session cookies have narrow scope, Secure, HttpOnly, and appropriate SameSite.
- [ ] CSRF is protected separately; `Origin` header is not treated as authentication.
- [ ] CORS is not treated as authorization or complete CSRF defense.
- [ ] `postMessage` uses specific `targetOrigin` and checks `event.origin`/`event.source`.
- [ ] Cross-origin iframe WebAuthn is enabled only when required and governed by explicit policy.
- [ ] Reverse proxies trust forwarded headers only from authenticated sources.
- [ ] `Host` headers do not drive allowlists or redirect URIs.
- [ ] IDNs, subdomain takeovers, and domain migrations are controlled.
- [ ] Tests cover spoofed phishing origins, replay, challenge mismatch, proxy headers, and CORS/CSRF.

## 25. Key Takeaways

**Origin binding ties authentication proof to the intended web origin.** In WebAuthn, the RP validates `origin` in client data and `rpIdHash` in authenticator data alongside challenge, signature, and registered credential. Consequently, passkeys resist relaying from the real website to a phishing domain. OAuth/OIDC uses redirect URI, `state`, `nonce`, PKCE, issuer, and audience to bind callbacks and tokens to the right client.

Origin binding does not replace HTTPS, XSS protection, authorization, device assurance, or transaction confirmation. During review, ask: **Which origins are allowed? How broad is the RP ID? How does the server verify origin and `rpIdHash`? Can subdomains or proxies alter trust boundaries? Can passwords/OTPs be relayed? If the real origin is compromised, what is the next line of defense?**
