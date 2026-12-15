# Relying party — Receiving and trusting federated authentication results

> **Chapter:** Federation  
> **Topic:** Relying party (RP)  
> **Scope:** Security Authentication Fundamentals — the role of an application receiving identities from an Identity Provider (IdP), establishing trust relationships, verifying assertions/tokens, account linking, session management, and secure authorization.

## Learning objectives

After this lesson, you will be able to:

1. Explain what a **Relying Party (RP)** is and distinguish an RP from an Identity Provider, OAuth client, and resource server.
2. Describe the trust relationship between an RP and an IdP in OpenID Connect (OIDC) and Security Assertion Markup Language (SAML).
3. Design a federation configuration including issuer/entity ID, redirect URI/ACS URL, audience, signing keys, metadata, and authentication policy.
4. Verify ID tokens or SAML responses/assertions for protocol correctness, target RP, matching transaction, validity window, and replay protection.
5. Link federated identities to internal accounts without relying solely on email or self-asserted user claims.
6. Handle provisioning, sessions, logout, key rotation, revocation, and IdP compromise scenarios.
7. Build test cases for tokens/assertions with invalid issuer, audience, signature, expiration, recipient, state, nonce, and replay.

## 1. What is a relying party?

A **Relying Party (RP)** is an application or service that relies on a trusted third party to authenticate users or provide identity information. Instead of checking user passwords itself, the RP redirects users to an **Identity Provider (IdP)** or accepts authentication results issued by the IdP. The RP must verify that result before creating a login session or linking to an internal account.

Example: An employee logs in to a management portal using an enterprise account. The company's IdP authenticates the employee with a passkey/MFA and sends the result back to the application. The application is the RP: it trusts the IdP within a configured scope, verifies the result, and decides which account gets a session.

In SAML, the corresponding role is typically called a **Service Provider (SP)**. In OIDC, the application registers with an OpenID Provider (OP) and is called a **Relying Party**. The two protocols use different terminology and message formats, but share the same problem: an application receives results from another trust domain and must accurately validate them.

### An RP is not an IdP

| Component | Primary responsibility | Example |
| --- | --- | --- |
| **User / Subject** | Person or principal needing to log in | Employee Lan |
| **Identity Provider (IdP)** | Authenticates the principal and issues federated results | Enterprise IdP |
| **Relying Party (RP)** | Receives, validates results, and establishes application context | HR portal |
| **OAuth Client** | Application requesting access tokens to access resources | Backend of the HR portal |
| **Resource Server** | API protecting resources and validating access tokens | HR API |
| **Federation authority / trust administrator** | Manages trust relationships, metadata, keys, and policies | Enterprise IAM team |

One application can simultaneously act as an OIDC RP, an OAuth client, and a caller to a resource server. However, each role makes distinct decisions: the RP verifies the login event; the OAuth client obtains tokens per grant; the resource server verifies access tokens and API permissions.

### General flow

`````````mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant RP as Relying Party
    participant IdP as Identity Provider
    participant API as Resource API
    U->>RP: Select enterprise account login
    RP->>RP: Create transaction, state/nonce, and save context
    RP-->>U: Redirect to IdP
    U->>IdP: Authenticate with credential/MFA
    IdP-->>U: Return authorization response/assertion
    U->>RP: Callback to redirect URI/ACS
    RP->>RP: Verify protocol, issuer, recipient/audience, expiration, replay
    RP->>RP: Map subject to account and check status
    RP-->>U: Create session if policy passes
    U->>API: Call API with access token/session
    API->>API: Verify token and authorization
`````````

An RP must not treat the browser returning from the IdP as proof of a successful login. The result is trustworthy only after full verification according to the protocol and initiated transaction.

## 2. Trust relationship between RP and IdP

Federation creates a **trust relationship**: the RP accepts certain results issued by a specific IdP, provided the content, signature, recipient, purpose, and expiration satisfy policy.

A trust relationship must define:

- **Issuer / entity ID:** exact identifier of the IdP;
- **RP/client identifier:** application identifier at the IdP;
- **Callback endpoints:** OIDC redirect URI or SAML Assertion Consumer Service (ACS) URL;
- **Signing keys/certificates:** public keys used by the RP to verify messages;
- **Protocol/profile:** OIDC, SAML 2.0, and allowed bindings/flows;
- **Claims/attributes:** which attributes are accepted and how they map;
- **Authentication policy:** MFA requirements, freshness, assurance, and claim interpretation;
- **Lifecycle:** who can add an IdP, rotate keys, disable federation, and handle incidents.

**Trusting an IdP does not mean trusting all data sent by the browser.** The RP must verify that the message came from the configured issuer, was sent to this RP, belongs to the right transaction, and has not been altered or replayed.

### Trust boundaries

`````````mermaid
flowchart LR
    subgraph IDP["IdP Domain"]
        AUTH["Credential / MFA verifier"]
        ASSERT["Assertion or ID token issuer"]
        AUTH --> ASSERT
    end
    subgraph RP["Relying Party Domain"]
        CALLBACK["OIDC callback / SAML ACS"]
        VERIFY["Protocol verifier"]
        MAP["Identity mapping"]
        SESSION["Local session issuer"]
        CALLBACK --> VERIFY --> MAP --> SESSION
    end
    ASSERT -->|"Token/assertion via front channel or back channel"| CALLBACK
`````````

The RP must defend its callback as an untrusted input boundary. Even if a message is supposedly issued by the IdP, it must still pass through safe parsing, size limits, signature verification, and semantic checks before use.

## 3. Establishing federation before accepting logins

A secure RP requires controlled trust setup before allowing users to log in via an IdP.

### Configuration details

| Attribute | OIDC | SAML 2.0 |
| --- | --- | --- |
| IdP identifier | Issuer URL | IdP entity ID |
| RP identifier | Client ID | SP entity ID |
| Callback | Redirect URI | ACS URL |
| Verification keys | JWKS/public signing keys | X.509 signing certificate/public key |
| Authentication result | ID token and/or authorization response | SAML Response containing an Assertion |
| Audience | Client ID in ID token; resource identifier in access token depending on profile | SP entity ID in AudienceRestriction |
| Metadata | Discovery document, JWKS, and client registration | SAML metadata describing entity, endpoints, and key descriptors |

Identifiers must be configured from trusted sources. Never accept an arbitrary issuer, JWKS URL, ACS URL, or certificate from a user callback and trust it automatically.

### Registration and metadata

In OIDC, the RP registers a client with the OP, configures redirect URIs, and fetches discovery metadata/JWKS from the trusted issuer. In SAML, the SP and IdP exchange metadata regarding entity IDs, SSO endpoints, ACS, bindings, and certificates.

Metadata can be fetched automatically, but **automatic download does not mean automatic trust**. The workflow must verify the source, TLS, metadata signature if used, tenant scope, and change approval processes.

### Exact matching

- Redirect URI must match the registered URI per protocol rules; avoid broad wildcards or substring-based redirects.
- SAML ACS URL and Destination/Recipient must match configured endpoints.
- SAML AudienceRestriction must include the exact SP entity ID.
- OIDC issuer must match the configured issuer exactly.
- Client ID and RP ID must not be confused with an API's audience.

A federation configuration can be syntactically valid yet violate trust if endpoints or keys belong to another tenant.

## 4. RP in OpenID Connect

OIDC adds a user authentication layer on OAuth 2.0. The RP typically initiates the **Authorization Code Flow**, receives an authorization code at its redirect URI, exchanges the code at the token endpoint, and verifies the ID token.

### Authorization Code + PKCE flow

1. The RP generates a random **state** value and stores it with the browser/session transaction.
2. The RP generates a **nonce** if required by the flow/profile, bound to the transaction.
3. The RP generates a random PKCE code verifier and code challenge.
4. The RP redirects the browser to the configured issuer's authorization endpoint with client ID, redirect URI, response type, scope, and PKCE challenge.
5. The user authenticates at the IdP.
6. The IdP returns an authorization code and state to the redirect URI.
7. The RP matches state against the stored transaction; rejects callbacks not tied to a transaction.
8. The RP sends the code with the code verifier to the token endpoint over an appropriate channel.
9. The RP validates the ID token and related responses before creating a session.

### ID token checks

- **Signature:** use an allowed algorithm and key fetched from the trusted issuer's JWKS; do not accept algorithms chosen by the token outside the allowlist.
- **Issuer:** the `iss` claim matches the configured issuer exactly.
- **Audience:** `aud` contains the RP's client ID; enforce `azp` rules when required by OIDC.
- **Time:** `exp` is valid; check `iat`/`nbf` if required by profile and policy, with bounded clock skew.
- **Nonce:** if the RP sent a nonce, the `nonce` claim in the ID token must match the transaction.
- **Transaction:** code, state, and callback belong to the right browser/session transaction; codes cannot be reused.
- **Token profile:** verify required claims and data types per the implemented OIDC/profile.
- **Key lifecycle:** handle `kid`, JWKS refresh, and key rotation safely; never fetch keys from arbitrary URLs supplied by the token.

### OIDC pseudocode

`````````
handleOidcCallback(response, browserSession):
    txn = loadPendingTransaction(browserSession, response.state)
    require(txn is not null and not txn.expired and not txn.consumed)
    require(response.issuerContext == txn.expectedIssuerContext)

    tokenResponse = exchangeCodeAtConfiguredTokenEndpoint(
        response.code,
        txn.pkceVerifier,
        txn.redirectUri
    )

    idToken = verifyJwtWithTrustedIssuerKeys(tokenResponse.id_token)
    require(idToken.iss == txn.expectedIssuer)
    require(rpClientId in normalizeAudience(idToken.aud))
    require(validAuthorizedPartyIfRequired(idToken))
    require(not expired(idToken.exp))
    require(nonceMatchesIfSent(idToken.nonce, txn.nonce))

    consumeTransactionAtomically(txn)
    identity = mapFederatedSubject(idToken.iss, idToken.sub)
    return completeLoginOnlyIfAccountActive(identity)
`````````

This is conceptual pseudocode. RPs must use a vetted OIDC library complying with all rules of the active flow and profile. Do not build custom parsers/token verifiers in place of a protocol library.

### ID token and access token

An ID token is issued to inform the RP of the authentication result. An access token is used to call a resource server. If an RP sends an ID token to an API, or an API accepts an ID token instead of an access token, the system may suffer from token substitution/cross-JWT confusion.

The RP must maintain application sessions under its own policy. There is no need to place full ID tokens or access tokens into browser storage merely to keep login state.

## 5. RP in SAML 2.0

In SAML, the RP usually acts as a **Service Provider (SP)**. The SP sends an AuthnRequest to the IdP, the user authenticates, and the IdP returns a SAML Response to the ACS endpoint.

### SP-initiated flow

1. The user opens the SP application and requests to log in.
2. The SP creates a request ID, stores the transaction, a random relay state, and an expiration.
3. The SP sends an AuthnRequest to the IdP's SSO endpoint over the configured binding.
4. The IdP authenticates the user and creates a SAML Response/Assertion.
5. The browser forwards the response to the SP's ACS URL.
6. The SP verifies the signature, issuer, destination, recipient, audience, timestamps, `InResponseTo`, and replay status.
7. The SP maps `NameID`/attributes to an internal account.
8. The SP creates a session if the account and policy permit.

### SAML Response verification checklist

1. **Parser:** accept only configured formats and bindings; limit size, prevent XML entity expansion/XXE, and handle XML safely.
2. **Signature:** verify signatures using the trusted IdP's certificate/key; explicitly require Response, Assertion, or both to be signed per policy.
3. **Signed element:** ensure the application consumes the exact Assertion/Response whose signature was verified; prevent XML Signature Wrapping and never extract an unsigned node to establish a principal.
4. **Issuer:** issuer of Response/Assertion matches the configured IdP.
5. **Destination:** Response `Destination` matches the expected ACS endpoint.
6. **Recipient:** `SubjectConfirmationData` `Recipient` matches the ACS URL.
7. **Audience:** `AudienceRestriction` includes the SP entity ID.
8. **InResponseTo:** for SP-initiated flows, the response ID matches a pending, unconsumed request.
9. **Time conditions:** `NotBefore`/`NotOnOrAfter` and `SubjectConfirmationData` `NotOnOrAfter` are checked with bounded clock skew.
10. **Subject confirmation:** subject confirmation method and conditions satisfy the active binding/profile.
11. **Replay:** Response ID and Assertion ID have not been previously accepted; keep a replay cache for the required window.
12. **RelayState:** restore state only from an SP-generated/stored value; never use `RelayState` as an arbitrary redirect URL.

### SP-initiated vs. IdP-initiated

The SP-initiated flow allows the SP to correlate a response with a pending AuthnRequest via `InResponseTo` and transaction state. IdP-initiated (unsolicited response) may be supported in some systems, but the RP has no recently initiated request to match against.

If IdP-initiated is allowed:

- Accept only from registered IdPs;
- Thoroughly verify signature, issuer, audience, destination, recipient, timestamps, and replay;
- Enforce proper defenses against login CSRF/account confusion;
- Never let an arbitrary `RelayState` redirect users outside an allowlist;
- Carefully evaluate account selection and identity linking;
- Prefer SP-initiated whenever business requirements and partners support it.

### SAML pseudocode

`````````
handleSamlAcs(encodedResponse, relayState):
    xml = parseWithSecureXmlSettings(encodedResponse)
    response = validateTrustedSignatureAndSignedNode(xml, configuredIdpKeys)
    require(response.issuer == configuredIdpEntityId)
    require(response.destination == configuredAcsUrl)
    assertion = selectVerifiedAssertion(response)
    require(configuredSpEntityId in assertion.audienceRestrictions)
    require(assertion.recipient == configuredAcsUrl)
    require(assertion.timeConditionsValid(clockSkewPolicy))
    require(not replayCache.contains(response.id, assertion.id))
    require(inResponseToMatchesPendingRequestIfSpInitiated(response))
    require(relayStateMapsToStoredTransaction(relayState))

    atomicallyRecordReplayIds(response.id, assertion.id)
    identity = mapFederatedSubject(assertion.issuer, assertion.nameId)
    return completeLoginOnlyIfAccountActive(identity)
`````````

This is a verification model and does not replace a vetted SAML library. Accurately configure Response/Assertion signing requirements, bindings, and profiles; never assume all IdPs sign the exact same element.

## 6. Linking federated identities to internal accounts

After verifying the message, the RP must map the external identity to an internal account. This is a sensitive step because mapping flaws can lead to **account takeover**.

### Identifier keys to use

With OIDC, the **(issuer, subject)** pair is the stable federated identifier within the issuer's scope. With SAML, a combination of IdP entity ID and `NameID` under an agreed format/semantics can be used. Email alone should not be used as the primary identifier key.

Reasons:

- Emails can change or be reassigned to someone else;
- Two IdPs may issue the same email for two different principals;
- An email may be unverified or `email_verified` may be misinterpreted by the RP;
- Case sensitivity, aliases, and domain rules can differ;
- One account may have multiple emails or multiple linked IdPs.

### Data model

`````````yaml
federated_identity:
  provider_id: corporate-oidc
  issuer: https://identity.example.com
  subject: subject-8d31
  local_account_id: account-1042
  linked_at: "2026-11-22T06:00:00Z"
  status: active
`````````

This is a metadata example. The RP should enforce a unique constraint on the federated identifier within the provider/issuer scope and audit all link, unlink, or mapping changes.

### Controlled account linking

1. The user is already signed in to the existing internal account using a trusted method.
2. The user explicitly initiates linking a new IdP.
3. The RP creates a dedicated link transaction with its own state/nonce and explicit intent.
4. The user authenticates at the IdP; the RP verifies the response per protocol.
5. The RP checks that the subject is not already linked to another internal account.
6. The RP requires step-up if the operation is high-risk.
7. The RP stores the link and notifies the user via an existing channel.

Do not automatically merge two accounts simply because their emails match. If a subject is already linked to another local account, a verified and audited conflict resolution workflow is required.

## 7. Claims and attributes: trust only within agreed scope

An IdP may send name, email, groups, department, roles, or authentication level. The RP must define **which claims are trusted, which sources are trusted, and which decisions they inform**.

| Claim/attribute | Can be used for | Caution required |
| --- | --- | --- |
| Subject/NameID | Linking federated identity | Must be bound to issuer/provider |
| Email | Contact or display | Do not automatically use as linking key |
| Email verified | A signal of email verification per IdP | Must trust issuer and understand semantics |
| Display name | Display | Do not use for authorization |
| Group/department | Role mapping if agreed | Claims can be stale, overly broad, or inconsistent |
| Role | Can map permissions if IdP is an authorized source of roles | Needs allowlist, tenant context, and policy |
| Authentication time | Assessing freshness | Verify source and time units |
| ACR/AMR | Authentication level or method per contract | Do not infer assurance solely from string names |

Do not take every group/role from the IdP and grant permissions directly. The RP needs an explicit mapping between external groups and internal permissions, with tenant scoping, validity windows, and revocation procedures.

### ACR, AMR, and freshness

OIDC can pass claims such as **acr** (Authentication Context Class Reference), **amr** (Authentication Methods References), and **auth_time**. The RP should use them only when there is an agreement with the IdP on semantics, issuance rules, and assurance levels.

For example, an RP requires recent phishing-resistant authentication before changing payment details. The RP needs to know how the IdP supports that request, which claims reflect the result, and how freshness is measured. Do not treat every `amr` value containing the word `mfa` as providing the same level of protection.

## 8. Provisioning and deprovisioning

Federated login confirms the user at login time. It does not automatically synchronize the full HR lifecycle or internal account status.

### Just-in-time provisioning

The RP can create a local account the first time a user successfully logs in through an IdP. Before creating:

- Verify the issuer/provider is permitted to create accounts;
- Check subject uniqueness;
- Apply domain/tenant or invitation policies;
- Specify which attributes may be written;
- Never grant privileged roles based solely on email or display name;
- Audit account creation and provisioning source.

### SCIM and out-of-band provisioning

SCIM or other provisioning mechanisms can create, update, disable, and remove assignments at the RP before the user signs in. When using provisioning:

- Authenticate the sync source and authorize endpoints;
- Protect against replay or handle idempotently;
- Track versions/sequences and sync errors;
- Distinguish IdP disablement from deleting local data under retention rules;
- Do not let an older event re-enable an account disabled by a newer decision.

### Deprovisioning

When an employee leaves the organization or access is revoked, the RP must enforce disabled status, revoke sessions/tokens, and remove internal permissions within SLA. Successful authentication at the IdP must not force the RP to permit access if the local account is disabled.

## 9. RP session after successful federation

The RP creates a **local session** after verifying the federated result and checking account/policy. The RP's session has its own lifecycle; it does not necessarily share the exact lifetime of the IdP session.

Controls:

- Generate a new session ID after authentication to prevent session fixation;
- Set Secure, HttpOnly, appropriate SameSite cookie flags with narrow Domain/Path scope;
- Risk-based idle timeout and absolute timeout;
- Reauthentication/step-up for sensitive actions;
- Revoke sessions upon logout, account disablement, identity unlink, or detected compromise;
- Never write raw tokens/assertions/cookies to logs;
- Enforce CSRF checks on state-changing endpoints.

### Multi-layered logout

- **RP local logout:** ends the session at the application;
- **IdP logout:** ends the session at the IdP if supported by protocol/system;
- **Federated single logout:** coordinates logout between the RP and IdP or related SPs.

Do not assume local logout ends the IdP session. Likewise, a forged or replayed single logout message must not terminate another account's session. Logout protocols require verification of issuer, signature, session reference, and matching state.

## 10. Managing keys, metadata, and IdP changes

The RP depends on the IdP's public keys to verify signatures. If keys change or are compromised, the entire trust relationship can be affected.

### Key rotation

1. The IdP publishes the new key via JWKS or SAML metadata per agreed workflow.
2. The RP fetches metadata from a verified source and checks integrity.
3. The RP accepts the new key during a controlled overlap window.
4. The IdP switches to signing with the new key.
5. The RP stops trusting the old key upon expiration or compromise.
6. Audit the times of fetch, activation, untrusting, and verification failures.

Never fetch JWKS or certificates from an arbitrary URL inside a token/assertion. With JWTs, `kid` only selects a key within the trusted issuer's key set; it is not an instruction for the RP to visit an arbitrary URL.

### When an IdP is compromised

- Suspend or restrict federation from the affected issuer;
- Block compromised signing keys and handle issued tokens/assertions;
- Assess local sessions created from the IdP's results during the exposure window;
- Revoke internal sessions/tokens based on impact;
- Notify and coordinate with the IdP owner;
- Re-open trust only after verifying new keys, metadata, and policies;
- Record decisions and affected time ranges.

The RP needs the ability to **disable a single federation connection** without breaking all other login methods in the system.

## 11. Tenant boundaries and multiple IdPs

One RP may support multiple organizations, each using its own IdP. This creates a risk of issuer confusion or linking to the wrong account if tenant context is not bound.

### Principles

- Each federation connection has its own provider ID, issuer/entity ID, and endpoints.
- User or tenant context is determined before selecting an IdP via a controlled mechanism.
- The callback must map back to the exact initiated connection; never trust client-altered provider parameters.
- Subjects are identified within the issuer's namespace; never use bare `sub` globally across the system.
- Group/role mappings are configured per tenant and not shared outside scope.
- Never allow issuer A to create or log into tenant B solely due to a shared email domain.

### Example

Two companies, Alpha and Beta, both have a user named `lan@example.com`. Alpha's IdP issues subject `A-100`, while Beta's IdP issues subject `B-200`. Even though the email is identical, the RP must treat these as two separate federated identities unless a verified linking process occurs.

## 12. Threat model: how can an RP be attacked?

| Risk | Description | Control |
| --- | --- | --- |
| **Issuer confusion** | Token from another IdP is accepted | Exact issuer match and explicit trust connections |
| **Audience confusion** | Token not meant for this RP/API is accepted | Verify `aud`/entity ID per profile |
| **State/CSRF attack** | Attacker attaches a callback to another browser transaction | Random `state`, session binding, and single-use checks |
| **Nonce replay/substitution** | ID token is injected into another transaction | Transaction-bound `nonce`, expiry, and replay checks |
| **SAML replay** | Response/assertion is replayed | Replay cache by Response ID/Assertion ID |
| **XML Signature Wrapping** | Parser consumes a different assertion than the signed element | Secure XML parser and verifying the exact signed node |
| **Open redirect** | `RelayState`/return URL sends users to a malicious domain | Use only stored state or allowlisted URLs |
| **Account linking takeover** | Matching email causes accounts to merge automatically | Link by `issuer+subject`, step-up, and unique constraint |
| **Claim over-trust** | Groups/roles from IdP grant overly broad permissions | Attribute mapping and RP-side authorization policies |
| **Weak recovery** | Local recovery is weaker than federated login | Commensurate recovery assurance, auditing, and notifications |
| **Key compromise** | IdP signing key is leaked | Key rotation/revocation and incident procedures |
| **Session fixation/theft** | RP session is hijacked after login | Regenerate ID, cookie flags, XSS/CSRF defenses, revocation |
| **Tenant mix-up** | One tenant's callback is bound to another tenant | Transaction-bound provider/tenant context |

### Fail closed when verification fails

If the RP cannot verify a signature, cannot load trusted keys, cannot determine the issuer, or cannot correlate the transaction, it must not create a session from an unverified result. If the system supports alternative login methods, it may allow the user to select one per policy.

## 13. Design scenario: HR portal using multiple IdPs

An HR SaaS serves three customers. Each customer has its own enterprise IdP; users can sign in via OIDC or SAML. The SaaS must create local sessions, map departments, and grant profile viewing permissions.

### Flawed initial design

1. The callback reads a `tenant` parameter from the query string and uses it to select the IdP.
2. The application decodes the ID token, extracts the email, and looks up the local account.
3. Neither `nonce` nor `state` is checked against a transaction stored in the browser session.
4. The SAML ACS verifies the Response signature but uses the first Assertion in the XML without confirming it is the signed node.
5. The application takes every group from the IdP and maps it directly to an admin role.
6. Local sessions keep working after the account is disabled via provisioning.

### Redesigned architecture

1. Users start from a tenant context verified by the RP; the connection ID is stored in a server-side transaction.
2. The RP generates `state`, `nonce`, and PKCE for OIDC; or a request ID and random `RelayState` for SAML.
3. Callbacks are processed strictly using the connection bound to the transaction, never selecting an issuer from arbitrary parameters.
4. The OIDC verifier checks signature, `iss`, `aud`, `azp` when needed, `exp`, `nonce`, and transaction.
5. The SAML verifier checks signature on the exact node, issuer, destination, recipient, audience, time conditions, `InResponseTo`, and replay.
6. Identity mapping uses `(issuer, subject)` or provider namespace + agreed `NameID`.
7. Groups/departments are mapped via per-tenant allowlists; sensitive permissions require internal approval.
8. Before issuing a session, the RP verifies the local account is active and meets policy.
9. Provisioning disablement revokes sessions/tokens within SLA; a dashboard tracks propagation.

### Expected outcomes

- One IdP cannot log into another tenant via matching email;
- Tokens/assertions with wrong audience or recipient are rejected;
- Callbacks without valid state/nonce/request do not create sessions;
- Assertion replays or XML wrapping do not establish a principal;
- Group claims do not automatically grant admin roles outside mappings;
- Disabled accounts cannot log back in even if the IdP still authenticates them.

## 14. Acceptance test suite

| Case | Input/test approach | Expected outcome |
| --- | --- | --- |
| **Valid issuer** | ID token/assertion from configured issuer | Proceed to remaining checks |
| **Wrong issuer** | Token signed by a different IdP | Reject |
| **Wrong audience** | ID token not for this RP or SAML audience lacks SP entity ID | Reject |
| **Wrong Redirect/ACS** | Callback/recipient/destination mismatch | Reject |
| **Invalid signature** | Tampered payload or untrusted key | Reject |
| **Disallowed JWT alg** | Header requests algorithm outside allowlist | Reject |
| **Wrong OIDC state** | Callback uses state not bound to transaction | Reject |
| **Wrong OIDC nonce** | ID token nonce differs from stored value | Reject |
| **OIDC code replay** | Reuse an authorization code | Reject |
| **OIDC ID token mistaken for API token** | Send ID token to resource server | Resource server rejects |
| **Wrong SAML InResponseTo** | Response references a different request ID | Reject in SP-initiated flow |
| **SAML replay** | Resend an already-consumed Response/Assertion ID | Reject |
| **SAML signature wrapping** | Insert unsigned assertion and trick parser into picking wrong node | Reject |
| **Invalid SAML time** | Assertion outside `NotBefore`/`NotOnOrAfter` | Reject |
| **RelayState open redirect** | Send URL outside allowlist | Do not redirect externally |
| **Email collision** | Two issuers emit same email for two different subjects | Do not auto-merge accounts |
| **Tenant mix-up** | Tenant A callback uses connection B | Reject |
| **Role injection** | Group/role claim not in mapping | Do not grant corresponding permissions |
| **Account disabled** | IdP succeeds, but local account is disabled | Do not create session |
| **IdP key rotation** | JWKS/metadata contains new and old keys during overlap | Verify per rotation procedure |
| **IdP key compromise** | Mark key as compromised | Stop trusting key and handle affected sessions |
| **Provisioning delay** | Disable event arrives late or out of order | Reconciliation detects; old event cannot re-open account |

Tests must run at the RP callback/ACS and at resource APIs after sessions/tokens are created. Testing only that UI redirects succeed does not prove federation is secure.

## 15. Federation auditing and monitoring

The RP must log events that trace trust setup, logins, linking, and status changes.

| Event | Suggested fields |
| --- | --- |
| federation.connection.created/updated | Provider ID, issuer/entity ID, tenant, actor, change ID |
| federation.metadata.refreshed | Source, version/hash, timestamp, outcome |
| federation.key.activated/revoked | Key ID/fingerprint, issuer, timestamp, reason |
| federation.login.started | Transaction ID, provider ID, protocol, tenant |
| federation.response.rejected | Reason code: issuer, audience, signature, state, nonce, replay, time |
| federation.login.succeeded | Provider ID, subject reference, local account reference, assurance context |
| federation.identity.linked/unlinked | Issuer, subject reference, local account, actor, approval |
| federation.provisioning.changed | External subject, local account, status version, source |
| federation.session.revoked | Local session reference, reason, propagation time |
| federation.logout.received | Issuer, session reference, signature/validation result |

Never log raw ID tokens, SAML assertions, authorization codes, `RelayState` secrets, session cookies, or access tokens. Subject/email may be personal data; use references/pseudonymized values and policy-defined retention.

### Operational metrics

- **Federation success rate:** successful transactions by provider/protocol, separating user errors from verifier failures.
- **Invalid response rate:** percentage of callbacks rejected by reason code.
- **State/nonce mismatch count:** detects CSRF, wrong-transaction callbacks, or client bugs.
- **Audience/recipient mismatch count:** tokens/assertions sent to the wrong RP.
- **Replay rejection count:** reused responses/assertions/codes.
- **Key rotation convergence:** time for nodes to update trusted keys.
- **Provisioning propagation latency:** time from disablement at source to blocking local sessions/APIs.
- **Account linking conflict rate:** count of already-linked subjects or email collisions.
- **Post-disable session acceptance:** requests still accepted after disablement took effect.

A high callback failure rate does not automatically prove an attack; it could reflect an IdP outage, redirect URI misconfiguration, or certificate change. Analyze by provider, config version, and reason code.

## 16. RP implementation checklist

- **Trust setup:** Are issuer/entity ID, client ID/SP entity ID, redirect URI/ACS, keys, and protocol profile verified/approved?
- **Transaction:** Are `state`, `nonce`, request ID, PKCE, and `RelayState` random, stored server-side, transaction-bound, and single-use?
- **OIDC:** Are signature, issuer, audience, `azp` when needed, `exp`, `nonce`, `state`, and code exchange fully validated?
- **SAML:** Are exact-node signature, issuer, destination, recipient, audience, `InResponseTo`, time conditions, and replay validated?
- **Parser:** Are XML/JSON parsers hardened, size-limited, and protected against arbitrary external entities?
- **Key lifecycle:** Are processes defined for JWKS/metadata refresh, overlap, rotation, compromise, and disabling connections?
- **Identity mapping:** Does it use `issuer+subject` or `provider namespace+NameID`; no auto-linking by email?
- **Claims:** Do attributes/groups/roles use allowlist mapping, tenant context, and internal policy?
- **Provisioning:** Do JIT/SCIM have source verification, idempotency, versioning, and deprovisioning?
- **Session:** Are session ID regeneration, cookie flags, timeouts, step-up, and revocation complete?
- **Logout:** Are local logout and federated logout distinguished, verified, and tested?
- **Tenant isolation:** Do callbacks strictly use the federation connection bound to the transaction/tenant?
- **Recovery:** Is local recovery no weaker than the assurance required by the RP?
- **Audit:** Are reason codes and correlation IDs logged without storing raw tokens/assertions/secrets?
- **Testing:** Have wrong issuer/audience/recipient, replay, state/nonce, signature wrapping, account collision, and disablement been tested?

### Self-check questions

1. How do the Relying Party's responsibilities differ from the Identity Provider's?
2. Why is a browser callback from the IdP not enough to create a session?
3. What threats do OIDC `state` and `nonce` protect against? What extra protection does PKCE provide?
4. In SAML, why must the exact signed Assertion node be verified rather than merely confirming a valid signature exists somewhere in the XML?
5. Why is the `issuer+subject` pair more reliable than email for account linking?
6. How does an ID token's audience differ from an access token's audience?
7. If the IdP authenticates successfully but the local account is disabled, what must the RP do?
8. Why do provisioning/deprovisioning require separate mechanisms outside federated login?

## Conclusion

**The Relying Party is where authentication results from another identity domain are received and verified before creating sessions or linking accounts.** The RP should trust only configured issuers/IdPs and must verify the exact protocol, signature, audience/recipient, expiration, transaction, state/nonce, replay, and token profile. Afterward, the RP maps the identity via a stable federated identifier, checks the local account, tenant, claims, and permissions per policy. Federation does not transfer all security responsibility to the IdP: the RP must still manage sessions, recovery, provisioning, logout, key rotation, and authorization. A secure federation relationship requires controlled trust configuration, strict validation at the callback/ACS, and the ability to revoke trust when an IdP or account is compromised.
