# Federation failure — Analyzing and handling identity federation failures

Federated login (identity federation) allows an application to trust authentication results issued by an Identity Provider (IdP). The application (Relying Party — RP, or Service Provider — SP) does not directly check the user's password at the IdP; it validates messages, tokens, or assertions sent via a protocol such as OpenID Connect (OIDC) or SAML.

When federation fails, users may be unable to sign in, enter infinite login redirect loops, land in the wrong account, or worse—receive a session based on an untrusted assertion. For example, the IdP recently rotated its signing key while the RP has not updated its JWKS; an OIDC callback receives an ID token whose `aud` is not the application's client ID; or a SAML assertion carries an `InResponseTo` that does not match any pending login request. These failures may look identical in the UI, yet their root causes and security implications differ dramatically.

Within the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, this lesson teaches learners to analyze federation failures across trust boundaries, protocol configurations, signature and claim validation, timestamps, replay, identity mapping, provisioning, and IdP availability. The objective is to identify **which step failed, which data remains trustworthy, which access must be blocked, and how to recover without lowering authentication checks**.

## 1. What types of federation failures exist?

Not every federation error is an authentication error. A flow can fail due to networking, configuration, cryptography, identity policy, or provisioning. Classify before acting.

| Error category | Symptoms | Examples | Security significance |
| --- | --- | --- | --- |
| **Availability / transport** | Cannot reach IdP or endpoint | DNS failure, timeout, TLS handshake failure | No fresh proof exists; never assume the user is authenticated |
| **Trust/configuration** | RP does not trust issuer or metadata | Wrong `issuer`, mismatched entity ID, misaligned redirect URI | Could be misconfiguration or a spoofed endpoint; must reject |
| **Cryptographic validation** | Invalid signature or certificate | JWT signed with untrusted key, invalid SAML signature | Message is not proven to originate from the trusted issuer |
| **Protocol binding** | Response does not belong to a pending transaction | Invalid `state`, `nonce`, `InResponseTo` | Risk of login CSRF, replay, or response injection |
| **Claims / conditions** | Token/assertion not meant for this RP or expired | Wrong `aud`, expired `NotOnOrAfter` | Must not issue a session from that message |
| **Identity mapping** | Authentication succeeded, yet account missing or mis-mapped | Using email as key, email collision across two issuers | Risk of account takeover or accessing wrong data |
| **Provisioning / lifecycle** | User disabled at source yet still holds RP account/permissions | Delayed SCIM deprovision, JIT recreates account | Stale identity or privileges may persist |
| **Key / metadata lifecycle** | RP and IdP keys or metadata out of sync | Stale JWKS cache, SAML signing certificate rollover | Widespread outages or risk of trusting wrong keys |
| **Policy / assurance** | Authentication method or level fails requirements | Insufficient `acr`, authentication too old | Insufficient assurance for sensitive operations |

Distinguish two outcomes: **federation authentication failed** means the RP lacks valid proof to authenticate the principal; **authentication succeeded but authorization/provisioning failed** means identity was verified, yet the application cannot or may not grant access. Never collapse both into "invalid password" or auto-create accounts to bypass errors.

## 2. Trust flow and failure points

A high-level OIDC Authorization Code flow:

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant RP as RP Application
    participant IdP as Identity Provider
    U->>RP: Initiate login
    RP->>RP: Create state, nonce, PKCE, and store transaction
    RP-->>U: Redirect to authorization endpoint
    U->>IdP: Authenticate at IdP
    IdP-->>U: Redirect callback with authorization code + state
    U->>RP: Callback
    RP->>RP: Verify state and transaction
    RP->>IdP: Back-channel exchange code + PKCE verifier
    IdP-->>RP: ID token / token response
    RP->>RP: Verify signature, iss, aud, nonce, time, and policy
    RP->>RP: Map (iss, sub) to internal account
    RP-->>U: Create new session if all steps pass
```

Trust points that must be explicitly configured:

- **Issuer/IdP:** stable identifier of the issuing party; the RP must know permitted issuers in advance.
- **Discovery/metadata:** describes endpoints, JWKS or certificates, and IdP capabilities; metadata sources must be authenticated.
- **Client/RP registration:** client ID, redirect URI, entity ID, ACS URL, and client authentication method.
- **Protocol transaction:** `state`, `nonce`, PKCE verifier, or SAML request ID must bind to an RP-created login request.
- **Signed response:** signature must be verified with the right issuer's key, over the exact signed object.
- **Claims/conditions:** subject, audience, recipient, destination, timestamps, and assurance level must satisfy policy.
- **Identity mapping:** issuer-scoped identifier mapped to an internal account under clear rules.
- **Session/authorization:** create a session only after authentication and mapping succeed; check permissions separately.

If any step fails, the RP must halt at that boundary. Never "keep trying" by skipping signature, `aud`, `state`, or issuer checks just to make login work.

## 3. OIDC failures: layer-by-layer inspection

### 3.1. Discovery and issuer mismatch

OIDC Discovery provides metadata such as `issuer`, `authorization_endpoint`, `token_endpoint`, `jwks_uri`, and capabilities. The RP must configure the expected issuer and verify that fetched metadata actually belongs to that issuer.

Common errors:

- Issuer in metadata differs from configured issuer, even by a trailing `/` in the URL.
- Application uses a discovery URL from user or tenant-supplied input without allowlist/trust onboarding.
- `jwks_uri` or token endpoint changes via an unexpected redirect.
- Staging environment uses production's issuer/client ID or vice versa.
- Multi-tenant RP fails to bind the transaction to the chosen issuer, leading to mix-up between IdPs.

**Remediation:** perform exact issuer comparison per OIDC, enforce an issuer allowlist and metadata from trusted sources; isolate configs per environment/tenant; never take `iss` from an ID token to dynamically fetch an arbitrary JWKS and trust that token. When supporting multiple issuers, the login transaction must record the expected issuer and accept responses only from that issuer.

### 3.2. Authorization code, redirect URI, and PKCE

An authorization code is a short-lived, single-use code exchanged for tokens. Common errors:

| Error | Possible cause | Check |
| --- | --- | --- |
| `invalid_grant` | Expired code, already used, mismatched redirect URI, or wrong PKCE verifier | Transaction ID, callback timestamp, registered redirect URI, matching verifier |
| `invalid_client` | Wrong client authentication or wrong environment's client ID/secret | Client registration, secret/certificate version, and token endpoint auth method |
| `redirect_uri_mismatch` | Callback URI differs from registered URI, scheme/host/path/port mismatch | Exact URI per IdP, proxy, and app config |
| PKCE verification failed | RP lost verifier, used another transaction, or encoding mismatch | Bind verifier to state/session transaction, `S256` method |
| Callback state missing/invalid | Session cookie not sent, expired state, or forged callback | Cookie scope/SameSite, transaction store, single-use state |

Never relax redirect URIs to wildcards or open redirects to fix mismatch errors. The redirect URI must match client registration exactly. If the RP sits behind a reverse proxy, derive external scheme/host/path from trusted proxy configuration, never from client-supplied `Host` or `X-Forwarded-*` headers.

PKCE protects the authorization code from being redeemed by a party lacking the verifier. For public clients, use Authorization Code Flow + PKCE per current profiles. `state` is still required to bind the callback to the transaction and prevent CSRF/login injection; PKCE does not replace `state`/issuer checks.

### 3.3. ID token signature and JWKS rotation

The RP must verify the ID token signature using trusted issuer keys. Common errors:

- `kid` in JWT is missing from the JWKS cache.
- IdP recently added a new key, yet the RP has not refreshed its JWKS.
- RP still caches an old key after the issuer retired or revoked it.
- Token algorithm is outside the allowlist or the RP blindly accepts whatever algorithm the token header declares.
- JWKS was fetched from an endpoint not belonging to the issuer or without TLS verification.
- JWT is structurally valid, yet signature fails, key type mismatches, or key is used for the wrong purpose.

**Handling key rollover:** use the JWKS endpoint tied to the configured issuer; support rate-limited refreshes on unknown `kid`; maintain cache TTLs and update mechanisms; accept only pre-approved algorithms; verify signatures before trusting any claims. Never fetch JWKS from URLs in `jku` or `x5u` headers supplied by untrusted tokens unless explicitly permitted by protocol/profile and policy. Never bypass signature verification when the JWKS endpoint is temporarily down.

If the JWKS endpoint is unavailable, you may continue verifying with cached keys **only if those keys remain within trust policy and the token satisfies all other checks**. Never use unknown keys or accept unsigned tokens just to preserve availability.

### 3.4. Mandatory claim checks

A validly signed ID token might still not be meant for the current RP.

| Claim/condition | Check | Risk if skipped |
| --- | --- | --- |
| `iss` | Exact match to expected issuer | Token from another IdP accepted |
| `aud` | Contains RP client ID; enforce OIDC audience rules | Token issued for another app reused |
| `azp` | Verify authorized party when multiple audiences exist per OIDC rules | Wrong authorized client |
| `exp` | Not expired | Stale token accepted |
| `iat` | Reasonable issuance time per policy | Token issued too far in the past or anomalous |
| `nbf` | Not before valid time if claim is present | Token used prematurely |
| `nonce` | Matches login transaction's nonce when RP sent one | ID token replayed or bound to another login request |
| `sub` | Present, stable within issuer, used in proper scope | Mis-mapped identity |
| `auth_time` | Checked when fresh authentication/`max_age` is required | Stale IdP session accepted for sensitive action |
| `acr` / `amr` | Evaluated per assurance policy if required | Weaker method accepted against policy |

Not all claims are mandatory in every profile; the verifier must adhere to OIDC Core and the profiles deployed by the system. Do not arbitrarily add or drop checks by guesswork. Clock skew should be a small, configured, monitored margin; never expand time windows to minutes/hours to mask clock issues.

### 3.5. Nonce, state, and response replay

`state` and `nonce` serve different purposes. `state` binds the callback to the RP-initiated transaction; `nonce` binds the ID token to the authentication request. Both require unpredictable values, short lifetimes, and server-side management. Transactions must be consumed once.

If a callback is replayed, the already-consumed state/transaction must be rejected. Do not reuse a transaction after a token exchange error; the user must start a fresh flow. If a client retries due to timeout, handle the already-consumed code per protocol and start a new transaction rather than relaxing replay checks.

## 4. SAML failures: response, assertion, and trust

SAML 2.0 commonly uses signed XML messages, optionally with assertion encryption, and bindings such as HTTP-Redirect or HTTP-POST. The RP/SP must verify signature, issuer, audience, recipient, destination, request correlation, and conditions.

### 4.1. Fields to check

| Component | Meaning | Common failures |
| --- | --- | --- |
| `Issuer` | Entity ID of the IdP issuing the response/assertion | Accepting assertions from another IdP |
| `Destination` | Endpoint receiving the response | Response sent to wrong ACS or unconfigured endpoint |
| `Recipient` | Target recipient of subject confirmation | Does not match the SP's ACS URL |
| `Audience` | RP/SP allowed to consume the assertion | Assertion meant for another SP accepted |
| `InResponseTo` | Request ID to which the response replies | Response does not match a pending login request |
| `NotBefore` | Start time of assertion validity | Clock skew or token not yet valid |
| `NotOnOrAfter` | Expiration time of assertion (exclusive) | Stale assertion accepted or overly wide window |
| `ID` | Message/assertion identifier | Missing replay cache or ID reused |
| `NameID` | Subject identifier per format/qualifier | Using mutable email or wrong issuer scope |
| Signature reference | XML element protected by the signature | Signature wrapping or checking wrong signed node |

### 4.2. Signature validation and XML Signature Wrapping

SAML uses XML Signature; verification is far more complex than comparing a signature string. The RP must use a maintained SAML library, validate signatures on the right Response or Assertion per profile, verify the exact IdP's certificate/key, and ensure the node consumed by the application is the exact signed node.

Dangerous mistakes:

- Checking only for the presence of a `Signature` element without verifying it.
- Verifying one Assertion while subsequently reading the subject from another unsigned Assertion.
- Allowing ambiguous XML structures, duplicate IDs, or external entities in the parser.
- Accepting weak signature algorithms or certificates embedded in the response without checking metadata/trust.
- Skipping audience, recipient, destination, and conditions after signature verification passes.

**XML Signature Wrapping (XSW)** exploits discrepancies between the verified node and the node the application consumes. Use a SAML library that checks signature references and canonical structures; disable DTDs/external entities, restrict XML entity expansion, reject duplicate IDs, and consume only objects returned by the verifying library. Never manually parse XML with arbitrary XPath and grab `NameID` from the first node.

### 4.3. Request correlation and unsolicited responses

In SP-initiated SSO, the SP creates an `AuthnRequest` with an ID and saves the transaction. The response must carry an `InResponseTo` matching an unconsumed request ID. This prevents responses from being replayed or injected into another login session.

IdP-initiated SSO may lack a matching request ID. If supported, it requires a dedicated policy, strict checks on issuer, audience, recipient, destination, time conditions, replay IDs, and CSRF/login injection defenses. Never turn on unsolicited responses just to bypass an `InResponseTo` error in a flow designed as SP-initiated.

### 4.4. SAML metadata and certificate rollover

Metadata describes entity IDs, SSO/SLO endpoints, bindings, and signing/encryption certificates. When an IdP rotates its signing certificate, the SP must update metadata or its trust registry ahead of the scheduled cutover. Common errors:

- SP holds only the old certificate and rejects the newly published certificate.
- SP trusts any certificate embedded in the response rather than verified trust metadata.
- Metadata expires or fails to refresh; endpoints changed yet the SP still calls the old endpoint.
- Inconsistent metadata synchronization across replicas.

Verify metadata sources and metadata signatures per trust policy where available; use trusted management channels to distribute trust anchors. Supporting overlap of old/new certificates during planned rollovers is fine, provided it is time-bounded and the old certificate is removed post-cutover. If the IdP's private key is compromised, never keep the old certificate merely to avoid disruption.

## 5. Clock skew and assertion/token lifetimes

Both OIDC and SAML rely on time. Clock drift can trigger widespread login outages or create excessively wide acceptance windows.

Symptoms:

- Tokens/assertions rejected due to `exp`, `nbf`, `NotBefore`, or `NotOnOrAfter`.
- Only a subset of nodes fail while others succeed.
- Errors appear after a VM/container restart or NTP loss.
- IdP and RP logs show large discrepancies between issuance and receipt times.

Fixes:

1. Synchronize host/container clocks with NTP or a managed time service.
2. Log UTC timestamps at both issuer and RP, noting clock source/offset if available.
3. Keep clock skew margins small per profile and risk policy; do not widen them by minutes/hours to hide drift.
4. Check whether the token/assertion genuinely expired or a node's clock is off.
5. Never skip `exp`, `nbf`, `NotBefore`, or `NotOnOrAfter` just to force logins to pass.

## 6. Identity mapping: right authentication, wrong account

A severe federation failure occurs when the IdP authenticates the user accurately, yet the RP binds the assertion to the wrong internal account. This is an **identity mapping** failure, not a signature failure.

### OIDC: use `(iss, sub)`

The stable issuer-scoped OIDC identifier is the `(iss, sub)` pair. `sub` can be pairwise and differ across clients; identical emails across two issuers do not mean the same person. Never use email as the sole linking key.

Example:

| Issuer | Subject | Email | Interpretation |
| --- | --- | --- | --- |
| `https://id.company-a.example` | `00u123` | `mai@example.com` | Principal at IdP A |
| `https://id.partner.example` | `u-778` | `mai@example.com` | Distinct principal at IdP B despite matching email |

If the RP uses email to auto-merge two records, an email change or colliding account can lead to account takeover. Store verified issuer and subject alongside a stable internal mapping.

### SAML: entity ID and NameID

A SAML subject is typically expressed via `NameID` with Format, `NameQualifier`, and `SPNameQualifier` per profile. Select a durable identifier under the federation contract. An `emailAddress` `NameID` can change; never assume email is an immutable ID. Mappings should incorporate the IdP entity ID and subject value within the defined scope.

### Account linking must express explicit intent

If a user wants to link a new IdP to an existing account:

1. Authenticate the existing account using a trusted method.
2. Initiate a fresh linking transaction tied to the current subject and session.
3. Verify the callback from the requested issuer, checking `state`/`nonce` or SAML correlation.
4. Confirm the `(iss, sub)` or SAML identifier is not already linked to another account.
5. Audit, notify, and permit unlinking per policy.

Never auto-link solely on matching email, even when `email_verified=true`, unless governed by a carefully evaluated policy with sufficiently strong corroborating proof. An email verified at one IdP does not prove that email is an immutable key or that the user owns an existing internal account with that address.

## 7. Provisioning and deprovisioning are not authentication

Federated authentication verifies the user at login time. **Provisioning** creates/updates accounts and groups/permissions at the RP; **deprovisioning** disables or removes access when users leave the organization. SCIM is often used to synchronize lifecycles, yet a SCIM event does not replace verifying login tokens.

Common mistakes:

- User is disabled at the IdP, yet the RP keeps the account active due to delayed deprovisioning events.
- JIT provisioning auto-creates accounts solely from insufficiently validated claims.
- Stale group/role claims remain cached in sessions after permissions changed at the IdP.
- Namespace-unaware group mappings unintentionally grant users admin roles.
- Deleted accounts get auto-recreated using an old email without approval workflows.

Controls:

- Provision only from trusted issuers/tenants and after message verification.
- Map groups/roles via allowlists and explicit namespaces; never map every group claim into internal roles.
- Maintain reliable deprovisioning workflows, retries, audits, and late-event monitoring.
- Check account state at session creation and before sensitive actions.
- Define how sessions/tokens are revoked upon account disablement; deprovisioning does not automatically invalidate already-issued JWTs if APIs fail to check state.

## 8. Assurance, MFA, and step-up across federation

The RP may ask the IdP for fresh authentication or a specific assurance level. In OIDC, `max_age`, `auth_time`, `acr`, and `amr` can participate in policy. In SAML, `AuthnContext` can describe authentication context. The RP must understand semantics per profile and IdP contract.

Mistakes to avoid:

- Assuming a valid ID token implies the user just entered MFA.
- Trusting `amr` or `acr` without a clear mapping policy with the IdP.
- Skipping `auth_time` checks when recent reauthentication is required.
- Requesting step-up when the IdP does not support that context level, and having the RP silently downgrade the requirement.
- Using assurance claims from another issuer without verifying issuer and profile.

If an operation requires high assurance, the RP must demand matching conditions and reject if the IdP cannot meet them. Alternative internal authentication flows may be offered, yet weaker federation must never be treated as meeting strong requirements.

## 9. Availability failures: what to do when the IdP is down?

An IdP timeout or outage is an availability failure, never a reason to drop authentication checks. Policies should distinguish:

| Situation | Common safe behavior |
| --- | --- |
| User has no session, IdP unreachable | Do not create a new session; display a retryable error |
| User has a valid RP session | May continue session within current idle/absolute timeouts and policy |
| JWKS endpoint temporarily fails, cached trusted key exists | May verify tokens with cached key while within trust policy and token is valid |
| Unknown `kid`, JWKS endpoint unreachable | Reject that token; never use unverified keys |
| Introspection endpoint fails | Fail closed for sensitive operations; pre-define degraded-mode policy |
| SCIM/deprovisioning event delayed | Monitor queue and process; constrain permissions/sessions per policy rather than assuming indefinite validity |
| IdP logout endpoint fails | End local RP session and record incomplete global logout if protocol requires coordination |

Never store users' passwords to sign them in on the IdP's behalf during an outage. If local break-glass accounts exist for emergency administration, they must be a separate mechanism: very few accounts, dedicated credentials, strong protection, monitoring, and auditing—never an automatic fallback for general federated users.

### Fail-open vs. fail-closed

- **Fail-closed:** reject when issuer, signature, audience, replay, or required state cannot be verified. This is the right default for sensitive authentication decisions.
- **Controlled degraded operation:** allow previously verified RP sessions to continue until policy expiry, while refusing to create new sessions if the IdP cannot be verified.
- **Arbitrary fail-open:** accepting unsigned responses, expired tokens, or unchecked claims to keep availability up. This is a dangerous design flaw.

## 10. Safe error messages and logging

Users do not need internal details like `kid`, certificate fingerprints, token claims, or tenant configurations. Operations teams, however, need sufficient logs to pinpoint where a flow broke.

### Messages for users

Messages should be clear without leaking sensitive data:

- "Unable to complete sign-in through your identity provider. Please try again or contact support."
- "Your account was authenticated, but you have not been granted access to this application. Please contact your organization administrator."
- "Your login session has expired. Please start the sign-in process again."

Never display raw SAML responses, JWTs, exception stacks, issuer secrets, client secrets, or full claim payloads in the browser.

### Recommended log fields

| Field | Purpose |
| --- | --- |
| `correlation_id` / `transaction_id` | Links redirect, callback, token exchange, and verifier steps |
| `protocol` / `issuer_id` | Identifies OIDC vs. SAML and which configured IdP is involved |
| `client_id` / `entity_id` | Identifies RP/SP registration |
| `stage` | `callback`, `code_exchange`, `signature`, `claims`, `mapping`, `provisioning`, etc. |
| `failure_code` | Standardized internal error code |
| `kid` or certificate fingerprint | Aids key rollover investigation; never log private keys |
| `clock_offset` / timestamp | Analyzes timing discrepancies |
| `region` / `node` | Detects config drift across replicas |
| `decision` | `REJECTED`, `RETRYABLE`, `MAPPED`, `SESSION_CREATED` |

Never log authorization codes, access/refresh tokens, full ID tokens, session cookies, client secrets, private keys, or raw assertions containing PII. If correlation traces are needed, record masked/hashed identifiers per policy and restrict log access.

## 11. Ordered troubleshooting workflow

When users report "SSO login isn't working," avoid changing multiple settings at once. Use `correlation_id` to trace a single transaction.

1. **Determine scope:** one user, one tenant, one RP, one IdP, one region, or everyone? When did errors begin, and were there recent metadata/key/deployment changes?
2. **Inspect transaction:** did the callback carry a valid, unexpired, unused state/request ID? Are browser cookies missing due to `SameSite`/host scope?
3. **Inspect transport:** are DNS, TLS, hostnames, proxies, redirect URIs, and IdP endpoints reachable?
4. **Inspect trust metadata:** do issuer/entity ID, client ID, ACS/redirect URI, JWKS/certificates, and metadata versions match config?
5. **Inspect signature:** right issuer key, `kid`, algorithm, signature reference, and certificate validity? If failing after a key rollover, verify JWKS/metadata refresh.
6. **Inspect claims/conditions:** do audience, recipient, destination, nonce, `InResponseTo`, expiry, and assurance pass?
7. **Inspect mapping:** is the subject already linked? Was email used as a key? Is the account active and in the right tenant?
8. **Inspect provisioning/authorization:** do group mappings, SCIM state, roles, and policies allow access?
9. **Inspect distributed state:** do all nodes share the same config, trust bundle, clock, and cache version?
10. **Verify after fix:** run a fresh transaction, confirm the session is created for the exact subject, confirm old tokens/sessions were not resurrected, and verify logs hold no secrets.

### Symptom → probable cause table

| Symptom | Common cause | First check |
| --- | --- | --- |
| Infinite login redirect loop | Callback cookie not sent, state lost/mismatched, broken session store | Cookie host/`SameSite`/`Secure`, transaction store, and callback URL |
| OIDC `invalid_grant` | Code used/expired, wrong PKCE or redirect URI | Code exchange correlation, verifier, and exact redirect URI |
| OIDC unknown `kid` | JWKS rollover/stale cache or wrong issuer | Configured issuer, JWKS refresh, key set, and cache TTL |
| OIDC invalid audience | Wrong client ID or token issued for another RP | `aud`, `azp`, client registration/environment |
| OIDC nonce mismatch | Callback/ID token from another transaction or lost nonce | Transaction store, nonce binding, and parallel tabs |
| SAML `InResponseTo` mismatch | Response not matching pending `AuthnRequest`, lost request ID, or unsolicited response | SP-initiated transaction store, request ID, and IdP mode |
| SAML invalid signature | Old/new cert mismatch, wrong trust metadata, XML signature handling | Metadata version, signing cert, signature reference |
| SAML audience/recipient mismatch | IdP and SP configured with differing entity ID/ACS | SP entity ID, ACS URL, and metadata |
| Token/assertion not yet valid/expired | Clock skew or stale transaction | NTP/clock offset and claim timestamps |
| Auth succeeded but account missing | JIT/provisioning or identity mapping not configured | `(iss, sub)`/`NameID` mapping and provisioning status |
| User lands in wrong account | Email-based mapping or mixed-up issuers | Stable subject mapping, issuer binding, and account linking audit |
| Disabled user still logs in | Delayed deprovision or RP skips account state check | SCIM events, local account status, active sessions/tokens |
| Only one node fails | Config/clock/JWKS cache/trust store drift | Compare nodes, regions, config versions, and caches |

## 12. Java pseudocode: verifying OIDC before creating a session

The snippet below illustrates responsibilities and check ordering; it does not replace a maintained OIDC/JWT library.

```java
LoginResult completeFederatedLogin(Callback callback) {
    // Transaction was created when RP initiated login, stored server-side, and single-use.
    LoginTransaction tx = transactions.consumeOnce(callback.state());
    if (tx == null || tx.isExpired(clock.instant())) return DENY;

    // Issuer must be the issuer chosen when the transaction began.
    TrustedProvider provider = providerRegistry.find(tx.expectedIssuer());
    if (provider == null) return DENY;

    // Exchange code over verified TLS; use exact redirect URI and PKCE verifier.
    TokenResponse tokens = oidcClient.exchangeCode(
        provider,
        callback.code(),
        tx.exactRedirectUri(),
        tx.pkceVerifier()
    );

    VerifiedIdToken idToken = oidcVerifier.verify(
        tokens.idToken(),
        provider.trustedJwks(),
        tx.expectedIssuer(),
        tx.clientId(),
        tx.nonce(),
        tx.allowedAlgorithms(),
        tx.clockSkewPolicy()
    );
    if (idToken == null) return DENY;

    // Identity key scoped to issuer; never auto-map solely by email.
    FederatedSubject key = new FederatedSubject(
        idToken.issuer(), idToken.subject()
    );
    Account account = identityMap.findAccount(key, tx.tenantId());
    if (account == null || !account.isActive()) return DENY;

    if (!assurancePolicy.accepts(idToken.authContext(), tx.requiredAssurance())) {
        return STEP_UP_REQUIRED;
    }

    // Create a new session only after signature, claims, mapping, and policy pass.
    return sessions.createNew(account.id(), account.tenantId(), idToken.authContext());
}
```

Implementation notes:

- `consumeOnce` must handle concurrent transactions and state replay.
- The OIDC verifier must verify signature, `iss`, `aud`, `azp` when applicable, `exp`, `iat`, `nbf`, `nonce`, and algorithms per profile.
- Fetch provider metadata/JWKS only from onboarded issuers; handle `kid` rotation with rate limits and never weaken signature checks.
- `FederatedSubject` must store issuer + subject per mapping rules; email is only a profile attribute.
- Never log token responses or authorization codes.
- Post-login authorization must still check roles, tenants, resources, and actions.

## 13. Federation failure test matrix

| Scenario | Expected outcome |
| --- | --- |
| OIDC issuer differs from transaction issuer | Reject, do not create session |
| Invalid ID token signature or `kid` absent from trusted JWKS | Reject; rate-limited JWKS refresh if appropriate |
| JWKS endpoint times out yet trusted cached key exists | Proceed only if cached key remains valid per policy and token passes all checks |
| Wrong OIDC `aud`/`azp` for client | Reject |
| Missing/wrong/reused OIDC nonce or state | Reject replay or invalid transaction |
| Reused authorization code or wrong PKCE verifier | Token exchange fails; no session created |
| Redirect URI mismatches registration | Reject; never fix with wildcards |
| Invalid SAML signature | Reject |
| Valid SAML signature yet wrong audience/recipient/destination | Reject |
| SAML `InResponseTo` mismatches pending request | Reject SP-initiated response |
| Reused SAML assertion ID | Reject replay |
| XML with duplicate IDs or anomalous signature wrapping structure | Parser/verifier rejects |
| Assertion/token outside time window | Reject; check clocks before changing policy |
| OIDC/SAML subject shares email with another account | Do not auto-link; require explicit linking workflow |
| Account disabled while IdP still authenticates | RP refuses session creation or restricts per policy |
| Delayed SCIM deprovision event | Alert/reconcile; never skip account state on sensitive actions |
| IdP outage, user has no RP session | Do not create new session from unverified data |
| IdP outage, existing RP session still valid | Continue within idle/absolute timeouts per policy |
| One node has differing JWKS/metadata/clock from peers | Detect drift; never relax checks to hide errors |
| Raw token appears in logs | Redaction test catches and blocks credential logging |

### Practice scenario

A multi-tenant application supports two OIDC IdPs. Following a key rotation at IdP B, several nodes report `unknown kid`; operators temporarily disable signature verification so users can keep signing in. Another user shares an email address with a user in IdP A and is auto-linked by the application into the same internal account. Later, that user is disabled in IdP B yet keeps accessing the system via an existing RP session.

**Task:** identify the flaws and propose prioritized remediations.

**Solution guide:**

1. Immediately restore mandatory signature verification; reject tokens with unverified `kid`. Inspect issuer B, its JWKS endpoint, key rollover, and cache drift across nodes.
2. Refresh JWKS from the endpoint bound to onboarded issuer B with retry/rate limiting; accept new keys only after verifying source and algorithm.
3. Bind each transaction to its selected issuer; verify `iss`, `aud`, `azp`, `nonce`, `state`, expiration, and PKCE.
4. Remove email-based auto-linking; use `(iss, sub)` as the federated identity key and enforce account linking with reauthentication, explicit intent, and auditing.
5. Fix deprovisioning: update account state, revoke sessions/refresh tokens per policy, and check access token/session state at resource servers.
6. Measure propagation latency from disable/revoke events until all nodes reject; address stale caches/sessions and test logout.
7. Notify affected accounts, investigate access during the window when signature verification was disabled, and treat it as a security incident.

## 14. Self-check questions

1. **Is a federation failure always a password error?** No. It can stem from transport, issuer, signature, claims, transaction, identity mapping, provisioning, or authorization.
2. **Why must signatures never be skipped when the JWKS endpoint fails?** Because there is no longer trusted proof of the issuer; use trusted cached keys if policy permits or reject—never accept unverified tokens.
3. **Do `state`, PKCE, and `nonce` replace one another?** No. They bind distinct parts of the authorization transaction and ID token.
4. **Which attribute should OIDC use to identify a federated subject?** The `(iss, sub)` pair within the issuer's scope; email is not a durable identifier key.
5. **What must SAML verify besides the signature?** Issuer, audience, recipient, destination, `InResponseTo`, validity window, replay ID, and the exact signed XML node.
6. **What if the IdP authenticates successfully, yet the RP account is disabled?** The RP must not create a session or grant access against policy; authentication and local account lifecycle are separate decisions.
7. **Does an IdP outage allow continuing an existing RP session?** Possibly, if the RP session remains valid under idle/absolute timeouts and policy; never create a new session by bypassing federation verification.

**Takeaway:** Handling federation failures requires pinpointing where **transport, trust, protocol transaction, signature, claims, identity mapping, provisioning, or authorization** broke down. Preserve core checks for issuer, audience, signature, replay, and expiration; fix metadata/key/clock/cache issues from trusted sources; use `(iss, sub)` or stable SAML identifiers for account mapping; and create sessions only after all authentication checks and policies pass. Availability is never a reason to trust an unverified assertion.
