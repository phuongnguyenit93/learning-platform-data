# Do not trust arbitrary discovery or endpoints specified by untrusted input

## 1. Objectives and scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, then explores authorization codes, PKCE, scopes, access tokens, ID tokens, token verification, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This lesson focuses on a critical trust boundary: **never allow untrusted input to dictate where the application sends users, authorization codes, tokens, or client credentials**. Discovery documents and endpoint metadata can help a client locate service addresses, but they are meaningful only after the client has established a trusted issuer and verified that the metadata belongs to that issuer.

The scope covers general protocol and architectural security. Examples use URLs, HTTP, JSON, and processing flows independent of any programming language or framework. No Java- or Spring Security-specific instructions are included.

After this lesson, learners can:

- Explain that discovery is a mechanism for locating metadata, not a mechanism for establishing trust on its own.
- Distinguish between issuer, discovery URL, and endpoints advertised in metadata.
- Identify risks of SSRF, endpoint substitution, token exfiltration, cache poisoning, and authorization server mix-up.
- Build a workflow to bootstrap an issuer, fetch metadata, validate endpoints, and verify tokens from the proper trust source.
- Design secure discovery policies for web apps, SPAs, native apps, and workloads.

## 2. What does discovery provide, and what does it not prove?

OAuth 2.0 and OIDC use multiple endpoints with distinct roles. A client may need to know the authorization endpoint, token endpoint, JWKS URI, UserInfo endpoint, revocation endpoint, or extension endpoints. Instead of configuring every URL manually, a client can read metadata published by the authorization server or OpenID Provider.

Two common discovery mechanisms:

- **OpenID Connect Discovery** publishes Provider Configuration, typically at the path **/.well-known/openid-configuration** bound to the issuer.
- **OAuth 2.0 Authorization Server Metadata** per RFC 8414 publishes metadata at a well-known URI following the specification's URL construction rules.

The two well-known URL construction rules are not identical. Clients should use standards-compliant libraries or procedures rather than guessing URL string concatenation.

Metadata can contain fields such as:

| Field | Role |
|---|---|
| **issuer** | Identifier of the authorization server or OpenID Provider described by the metadata |
| **authorization_endpoint** | Where the client sends the user agent to start an authorization/authentication request |
| **token_endpoint** | Where the client exchanges codes or grants for tokens |
| **jwks_uri** | Where to fetch the public key set for verifying token signatures |
| **userinfo_endpoint** | Where an OIDC client retrieves user information using an access token |
| **revocation_endpoint** | Where the client requests token revocation |
| **introspection_endpoint** | Where a resource server queries opaque token status |
| **device_authorization_endpoint** | Where a device requests a device code |
| **pushed_authorization_request_endpoint** | Where a client submits authorization requests over a back-channel |
| **end_session_endpoint** | OIDC logout endpoint if supported by the Provider |
| **token_endpoint_auth_methods_supported** | Client authentication methods supported by the token endpoint |
| **code_challenge_methods_supported** | Supported PKCE methods |

Discovery tells the client which endpoints and features an issuer advertises. It does **not** prove that the issuer is the provider the user or organization intends to trust. If an application takes an issuer URL from a query parameter, header, QR code, import file, or untrusted API and immediately fetches metadata, the application can be steered into hitting internal servers or sending credentials to an attacker's endpoint.

Separate two questions:

1. **Which issuers are allowed to participate in this system?** This is a trust bootstrap decision based on configuration, organizational policy, approved tenants, or a trust framework.
2. **Which endpoints does this trusted issuer advertise?** This is metadata that must be fetched over a secure channel, checked for consistency, and subjected to endpoint policy.

Discovery answers the second question. It does not replace the first question.

## 3. Trust chain from issuer to endpoint

A secure client must maintain a clear chain of association:

    Trusted configuration / trust registry
                  |
                  v
           Selected issuer
                  |
                  v
       Spec-compliant discovery URL
                  |
                  v
        HTTPS + TLS verification
                  |
                  v
       Metadata with matching issuer
                  |
                  v
       Policy check on endpoints
                  |
                  v
    Send requests to right endpoint & purpose
                  |
                  v
       Verify response and token

The issuer is the identifier of the authorization server/OP. The discovery URL is the address used to fetch that issuer's metadata. An endpoint URL is the address for a specific function. These three values are related but distinct.

For example, an application is configured by an administrator to trust issuer **https://login.example.com/tenant-a**. The client uses OIDC Discovery rules to locate that issuer's Provider Configuration, fetches metadata over HTTPS, and requires the issuer field to match the configured issuer exactly. The client then validates advertised endpoints before using them.

Never extract an issuer from an unverified JWT and use that value to automatically fetch JWKS. Never treat jku, x5u, or arbitrary URLs in a JWT header as a trusted key address. Before claims in a token can be used to select a provider or key, the client must have an independent trust anchor and verify the signature against trusted configuration.

## 4. Attack patterns when trusting input-specified discovery or endpoints

### 4.1. Server-Side Request Forgery (SSRF)

Suppose an application offers a "sign in with custom provider" feature and accepts an issuer_url parameter from the user. The application fetches the discovery document from that URL. An attacker can supply an address pointing to internal services, loopback, link-local, or a host reachable only from the backend network. When the server makes an HTTP request as directed by the input, it becomes a proxy to access unintended resources.

SSRF can occur at multiple stages:

- Fetching a discovery document from a user-entered issuer URL.
- Fetching jwks_uri or userinfo_endpoint advertised in untrusted metadata.
- Calling a token, introspection, or revocation endpoint replaced with an attacker URL.
- Following an HTTP redirect from a public URL to an internal address.
- Resolving DNS initially to a public address, then switching to an internal address on the subsequent connection (DNS rebinding).

Risk escalates sharply when the server attaches access tokens, refresh tokens, authorization codes, client secrets, or client assertions to requests sent to an attacker-controlled URL.

### 4.2. Endpoint substitution and token exfiltration

Endpoint substitution occurs when an attacker replaces a legitimate endpoint with a different address. For instance, forged metadata advertises an attacker-controlled token_endpoint. The client sends the authorization code, client authentication, or refresh token to this endpoint. Credentials can be harvested and used for account takeover.

A spoofed endpoint can also return an attacker-controlled JWKS, causing the client to accept signatures created with the attacker's key if the client fails to verify issuer and key provenance. The same risk applies to UserInfo: the client sends a bearer access token to a server that is not a trusted resource endpoint.

### 4.3. Authorization server mix-up

An application supporting multiple authorization servers can be tricked into using the wrong token endpoint. An attacker orchestrates a response from one authorization server so the client believes it came from a different issuer. If the client does not bind the transaction to the selected issuer and verify response origin, it can send the authorization code to the wrong token endpoint.

State links the callback to the initial transaction and PKCE binds the code to the transaction, yet they do not replace issuer validation in multi-provider systems. Verify the response's issuer using supported mechanisms, such as the iss parameter in the authorization response per RFC 9207, or use separate redirect URIs per issuer as appropriate by design.

### 4.4. Discovery/cache poisoning and unexpected key changes

If metadata or JWKS is cached under keys not bound to the issuer, one tenant's data can be mistakenly served for another tenant. Cache poisoning can also cause the client to use endpoints or public keys injected by another party.

A client handling kid unsafely can be forced to reload JWKS continuously, generating high load or fetching keys from token-specified URLs. Accepting any algorithm or key returned by metadata without policy allows attackers to weaken signature verification.

### 4.5. Open redirect and credential leakage via redirection

If a client automatically follows redirects from a token endpoint, revocation endpoint, or UserInfo endpoint, the HTTP client may forward the Authorization header or sensitive data to a new host. Even a legitimate endpoint can return unexpected redirects due to misconfiguration or compromise.

The authorization endpoint legitimately steers the browser through login and consent pages during normal flows. However, the client must control the initial endpoint and never automatically send back-channel credentials across redirects to other hosts. Client redirect URIs must also be registered strictly so the authorization server does not send codes to arbitrary destinations.

## 5. Secure issuer bootstrapping

### 5.1. Prefer issuers from trusted configuration sources

Issuer sources should be prioritized by level of control:

- Organization-managed deployment configuration.
- Trust registry or approved provider list bound to the tenant.
- Onboarding workflow where an administrator verifies issuer, domain, owner, and policy.
- Trust framework or federation with trust anchors and trust-chain verification rules.

Do not treat the following sources as trust anchors merely because they appear valid:

- User-submitted query parameters or URL fragments.
- HTTP headers such as Host, Forwarded, or X-Forwarded-Host unless established by a trusted proxy.
- URLs extracted from QR codes, configuration files, deep links, emails, or external APIs.
- Unverified token claims such as iss, jku, x5u, or endpoints.
- Values returned by an external website not yet bound to an approved issuer.

If a product needs to support user-selected providers, let users choose from an approved list or initiate an onboarding workflow. Never automatically turn an arbitrary URL into a trusted issuer simply because metadata fetched successfully.

### 5.2. Validating issuer identifiers

In production environments, the issuer identifier should use HTTPS and be configured exactly. Clients must keep the approved issuer intact for comparison against metadata and tokens per protocol rules. Do not normalize arbitrarily by stripping paths, altering paths, decoding characters, or removing trailing slashes if doing so changes the issuer identifier.

Practical rules:

- Reject insecure schemes in production; disallow file:, ftp:, gopher:, or non-HTTP(S) schemes per protocol.
- Validate URL structure, hostname, port, userinfo, and fragment against policy.
- Do not derive the issuer from the current request host if that host can be controlled by the caller.
- Do not use simplistic string checks such as "hostname ends with example.com" to verify a domain.
- When supporting path-based issuers or multiple tenants on the same host, preserve the path and bind each tenant to its exact issuer.

Test environments may need loopback exceptions per protocol rules. Such exceptions must be strictly scoped to development/test and never extended to production configuration.

### 5.3. Fetching the discovery document

Only after the issuer is trusted should the client build the discovery URL according to the applicable specification. When fetching metadata:

1. Use HTTPS exclusively in production and perform full TLS certificate, hostname, CA chain, and validity checks.
2. Use an HTTP client with connect/read timeouts, response size limits, and retry caps.
3. Control redirects. The safe default is rejecting unexpected redirects; if there is a valid reason to follow redirects, validate every hop and never forward credentials to another host.
4. Validate HTTP status, content type, and JSON structure before use.
5. Verify metadata contains the issuer field and its value matches the configured issuer exactly.
6. Accept only endpoints and authentication methods within application policy.

If metadata fails to load or the issuer mismatches, abort the flow and report a controlled error. Never fall back to guessed endpoints, another issuer, or a URL supplied by the current request.

## 6. Validating endpoints in metadata

Metadata fetched from a trusted issuer still requires policy validation. A URL appearing in JSON does not automatically permit the backend to send every kind of data to it.

### 6.1. Validating URL structure and protocol

For every endpoint:

- Confirm the scheme is HTTPS in production.
- Confirm the URL has a valid hostname; reject userinfo, fragments, and anomalous components per policy.
- Restrict ports per deployment policy; avoid allowing arbitrary ports.
- Define permitted target hosts/addresses for that issuer.
- Do not rely solely on regex or string suffix checks to validate domains.
- Validate redirects and DNS per connection, not just once before sending a request.

Do not enforce a blanket rule that "all endpoints must share the same origin as the issuer" across all providers. Some legitimate systems publish endpoints on different hostnames. Instead, define permitted host policies per issuer and endpoint role. Cross-origin endpoints should be used only when metadata comes from a trusted issuer, the host complies with policy, and TLS is verified.

### 6.2. Network-layer SSRF controls

Application-layer URL validation is necessary but insufficient. Systems should:

- Block access to loopback, private, link-local, multicast, reserved ranges, and cloud infrastructure metadata services, barring narrow approved exceptions.
- Check IPv4, IPv6, and IPv4-mapped IPv6 addresses.
- Resolve DNS and verify the actual address used by the connection; mitigate DNS rebinding by binding validation to the real connection.
- Use an outbound proxy or egress firewall to enforce allowlists and network policy at a central control point.
- Prevent the HTTP client from automatically following redirects to unverified destinations.
- Set timeouts, response size caps, connection pool limits, and rate limits for discovery/JWKS.
- Prevent the discovery process from reaching unnecessary internal networks.

Do not perform a single check that a hostname resolves to a public IP and assume all subsequent connections are safe. DNS can change between validation and connection. Egress policies and connect-time address checks reduce this risk.

### 6.3. Policies by endpoint type

| Endpoint | Data that may be sent | Special controls |
|---|---|---|
| Authorization endpoint | Authorization request, client_id, scope, state, nonce, code challenge | Direct only to the selected issuer's endpoint; protect redirect URI and state |
| Token endpoint | Authorization code, verifier, refresh token, client authentication | Most sensitive endpoint; never send secrets/tokens to untrusted hosts; reject unexpected redirects |
| JWKS URI | Do not send access/refresh tokens; fetch public keys only | Bind to issuer; verify keys and algorithms; mitigate SSRF, cache poisoning, and repeated fetching |
| UserInfo endpoint | Access token | Send bearer token only to trusted endpoint; never forward Authorization header across redirects |
| Introspection endpoint | Token to inspect and client authentication if required | Only authorized resource servers may call; protect tokens and credentials |
| Revocation endpoint | Token to revoke and client authentication if required | Never send tokens to request-supplied URLs; treat redirects as errors |
| Device authorization endpoint | client_id, scope, and device request data | Use only endpoints published by issuer and allowed by client policy |
| PAR endpoint | Authorization request and client authentication | Back-channel; protect request objects and credentials, validate endpoint |
| End-session endpoint | Logout parameters, potentially including ID token hint | Control post-logout redirect URI; never send hints to arbitrary endpoints |

### 6.4. Do not automatically trust URLs inside tokens

A JWT can contain a kid header to select a key within an already-trusted JWKS. The client must never see jku or x5u in the header and automatically fetch keys from that URL unless the application has an explicit trust policy and independent verification mechanism for key sources.

kid is only a hint to pick a key from an established key set. It is not a URL, not an issuer identifier, and not enough to prove a signature is valid. Clients must enforce an algorithm allowlist and verify signatures using keys bound to the expected issuer.

## 7. Verifying issuer, metadata, and tokens

### 7.1. Matching issuer in metadata

After fetching the discovery document, compare the issuer field with the issuer selected from the trust registry. Comparison must follow the specification's identifier rules. If the two values do not match, reject the metadata and do not use endpoints from that document.

Never replace the configured issuer with an issuer self-declared by metadata. If an application supports multiple issuers, every transaction must be bound to a specific issuer from initiation.

### 7.2. Verifying ID tokens

OIDC clients must verify ID tokens against the selected issuer:

- Valid signature using a key fetched from the trusted JWKS URI.
- Algorithm in the allowlist; never accept none or unconfigured algorithms.
- iss matches the selected issuer.
- aud contains the application's client_id; handle azp per OIDC rules when multiple audiences exist.
- exp is still valid and related timing conditions pass.
- nonce matches the value stored by the client for the transaction.
- auth_time, max_age, acr, or amr conditions if required by the application.

Never accept an ID token from another issuer merely because its signature validates against some public key. The key must be trusted within the context of the selected issuer.

### 7.3. Verifying authorization responses in multi-issuer systems

When a client supports multiple authorization servers, it must store the selected issuer alongside state and transaction data. At the callback:

1. Look up the transaction using the stored state.
2. Determine the expected issuer from the transaction, never taking a new issuer from arbitrary user-supplied parameters.
3. If the authorization server supports RFC 9207, validate the iss parameter in the authorization response and match it against the expected issuer.
4. If absent, use an appropriate anti-mix-up design, such as distinct redirect URIs per issuer and binding callbacks to initiated transactions.
5. Send the code exclusively to the token endpoint of the issuer bound to the transaction; then continue with PKCE validation and ID token verification.

The iss parameter in the authorization response is a protocol-level issuer-binding signal; clients must still use TLS, state, redirect URIs, and full token checks. Do not treat a single parameter as a replacement for complete verification.

### 7.4. Verifying access tokens at the resource server

The resource server needs to know which issuer issued the token and which API it is meant for. If the access token is a JWT, verify the signature with a trusted key, iss, aud, exp, nbf if present, algorithm, and permissions/scopes. If the token is opaque, call the configured and trusted introspection endpoint, then verify active status, audience, and permissions per the API contract.

Never use an ID token in place of an access token. Never accept a token solely because it has valid JWT structure. A token must have the right issuer, right audience, unexpired lifetime, and sufficient permissions for the operation on the specific resource.

## 8. Safe metadata and JWKS caching

Metadata and JWKS are commonly cached to reduce network calls and improve responsiveness. Caches must be tightly bound to the issuer and time-bounded.

- Use the exact issuer as the cache partition key; never share a single cache entry across tenants merely because hostnames look similar.
- Respect sensible HTTP caching policies and application configuration; never retain metadata indefinitely.
- Update metadata/JWKS exclusively from the trusted issuer source over HTTPS with TLS verification.
- Handle key rotation: when encountering an unknown kid, perform a controlled JWKS refresh, rate-limited to avoid request-storm abuse.
- Never fetch keys from a new URL specified in a token header when a kid is missing.
- When metadata changes endpoints, apply change-review policies and host allowlists before using new endpoints.
- If discovery/JWKS is temporarily unavailable, use only bounded cached data still tied to the trusted issuer; never fall back to unverified sources.

A cache is not a trust anchor. A metadata document cached from a trusted source must remain bound to the right issuer, tenant, expiration, and endpoint policy.

## 9. Unsafe handling example and redesign

### 9.1. Unsafe pattern

Suppose an application takes provider from the query string and executes:

    issuer = request.query["provider"]
    metadata = GET(issuer + "/.well-known/openid-configuration")
    token_endpoint = metadata["token_endpoint"]
    POST(token_endpoint, code, client_secret)

This flow has multiple flaws:

- The caller chooses which server the backend connects to.
- The discovery URL can point to internal networks or metadata services.
- Metadata is not bound to an approved issuer.
- token_endpoint can be controlled by an attacker.
- The client sends the authorization code and client secret to an untrusted endpoint.
- Redirects or DNS rebinding can bypass naive URL checks.

### 9.2. Safer workflow

    tenant_id
       |
       v
    Trusted issuer registry
       |
       v
    Administrator-approved issuer
       |
       v
    Spec-compliant discovery
       |
       v
    HTTPS + egress policy + request limits
       |
       v
    Metadata issuer must match exactly
       |
       v
    Validate endpoints against host/role allowlist
       |
       v
    Store metadata cache keyed by issuer
       |
       v
    Build authorization request with state, nonce, PKCE
       |
       v
    Callback checks state and issuer response
       |
       v
    Exchange code at verified token endpoint
       |
       v
    Verify ID token and use access token with right audience

If a user submits a new issuer, the application can store it in a pending-approval state. An administrator verifies the domain, organization, endpoints, and policies before adding it to the trust registry. If the product supports a trust federation, verify the trust chain per federation rules instead of skipping the bootstrap step.

## 10. Applying by architecture

### 10.1. Web apps with a backend

The backend typically performs discovery and holds client credentials. Issuers should come from deployment configuration or a vetted tenant registry. The backend uses an HTTP client with egress policies, validates metadata, caches per issuer, and sends codes/secrets/tokens exclusively to accepted endpoints.

The browser should only be directed to the selected issuer's authorization endpoint. Callbacks must validate state and issuer response; the backend exchanges the code at the token endpoint bound to the transaction. Application session cookies, tokens, and client credentials require separate protection.

### 10.2. Single-page applications

An SPA is a public client and cannot hold a client secret. Do not let JavaScript fetch discovery from arbitrary URLs and send access tokens to the returned endpoints. Providers should be configured or selected from a trusted list supplied by the backend. SPAs use Authorization Code with PKCE, validate OIDC responses using an appropriate library, and minimize long-lived tokens in the browser.

When using a Backend for Frontend (BFF), the backend performs sensitive discovery/token operations. The BFF must still verify issuers, validate endpoints, protect cookies, and prevent CSRF; moving logic to the backend does not eliminate SSRF risk.

### 10.3. Mobile/native apps

Native apps should use the system browser for login interactions and Authorization Code with PKCE. Issuers/providers should come from application configuration or a verified provider list. Never allow arbitrary deep links or QR contents to swap the issuer and send tokens to a new endpoint.

If the app fetches metadata directly, use a trusted discovery/OIDC library and enforce issuer, TLS, and redirect checks per policy. Never embed client secrets. Store tokens in OS secure storage and send them only to resource servers with matching audience.

### 10.4. Services and workloads

Workloads usually have statically configured issuers or receive them from infrastructure identity systems. Avoid having workloads read issuers from user-controlled message queues, headers, or payloads and perform automatic discovery.

If each tenant has its own issuer, maintain a registry with controlled write access, per-tenant endpoint validation, egress policies, and isolated caches. Token exchange, introspection, and client credentials must all use endpoints belonging to a verified issuer.

## 11. Discovery and endpoint protection checklist

- [ ] Issuer comes from a trust registry, administrative configuration, or verified trust framework.
- [ ] Issuer is never taken directly from queries, headers, QR codes, import files, or unverified tokens.
- [ ] Discovery URL is constructed per OIDC or OAuth metadata specification.
- [ ] HTTPS and TLS hostname/certificate checks are enforced in production.
- [ ] Metadata has `issuer` matching the configured issuer exactly.
- [ ] Endpoint URLs are validated for scheme, host, port, and structure per policy.
- [ ] Cross-origin endpoints are accepted only when that host is in the trust policy for the issuer.
- [ ] SSRF is mitigated at both application and network layers, including connect-time DNS/address checks.
- [ ] Redirects are never followed automatically to unverified hosts; Authorization headers or tokens are never forwarded across hosts.
- [ ] Authorization codes, client secrets, refresh tokens, or access tokens are never sent to arbitrary endpoints.
- [ ] JWKS is bound to the issuer; algorithms are allowlisted; jku/x5u are never fetched arbitrarily.
- [ ] ID tokens are verified for signature, issuer, audience, lifetime, and nonce.
- [ ] Multi-issuer authorization responses are bound to the transaction and validated for issuer, e.g., RFC 9207.
- [ ] Caches are partitioned by issuer/tenant, time-bounded, and handle key rotation safely.
- [ ] Audit logs record selected issuer/endpoints without logging tokens, codes, secrets, or private keys.

## 12. Practice exercises

1. An application accepts an issuer parameter from the login URL. List at least four risks if the backend fetches discovery immediately; propose how to bootstrap the issuer safely.
2. A discovery document has a matching issuer, but token_endpoint points to a different hostname. Identify the conditions to check before accepting that endpoint.
3. A public endpoint returns an HTTP redirect to a private IP address. Describe how to configure the HTTP client and egress firewall to prevent SSRF.
4. An application supports two authorization servers. An attacker causes a callback from issuer A to be processed as a transaction for issuer B. Explain how to bind state, RFC 9207 issuer responses, or separate redirect URIs.
5. A JWT carries a kid missing from the JWKS cache and its header includes jku pointing to an unfamiliar server. Determine the safe handling procedure.
6. A provider rotates signing keys and publishes a new JWKS. Design a rate-limited cache refresh mechanism that never accepts arbitrary new key sources.
7. For web apps, SPAs, mobile apps, and workloads, identify which component performs discovery, where trusted issuers are stored, and how to prevent tokens from being sent to the wrong endpoint.

## 13. Key terms to remember

| Term | Meaning |
|---|---|
| Issuer | Identifier of an authorization server or OpenID Provider |
| Discovery | Mechanism for fetching an issuer's endpoint metadata and capabilities |
| Provider Configuration | OIDC metadata published at the discovery endpoint |
| Authorization Server Metadata | OAuth metadata per RFC 8414 |
| Endpoint substitution | Replacing a legitimate endpoint with one controlled by another party |
| SSRF | Tricking a server into sending requests to unauthorized destinations via attacker-controlled input |
| DNS rebinding | Changing DNS results to bypass pre-connection address validation |
| Mix-up attack | Confusing a client about the authorization server/issuer of a transaction |
| JWKS | Public key set used to verify signatures |
| RFC 9207 | Mechanism for identifying the issuer in an authorization response |
| Egress policy | Policy restricting outbound connections from a system |
| Trust registry | List of verified and approved issuers/providers |

Discovery is a lookup step in the trust chain. Start from a verified issuer, verify that metadata belongs to that issuer, constrain endpoints by role and network policy, and only then send requests or credentials. This approach protects both users and backends against untrusted input dictating where OAuth/OIDC transmits data.
