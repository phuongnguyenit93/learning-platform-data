# Code challenge binding

## Learning objectives

After this lesson, you will be able to:

- Explain what **code challenge binding** in Proof Key for Code Exchange (**PKCE**) is and why the token endpoint cannot merely check "is `code_verifier` present".
- Describe accurately the chain linking **client-generated code_verifier**, **code_challenge + code_challenge_method in the authorization request**, **authorization code issued by the AS**, and **code_verifier in the token request**.
- Compute code_challenge using the **S256 = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))** method and distinguish it from the **plain** method.
- Design how the Authorization Server (**AS**) stores, retrieves, and verifies **challenge/method bound to each authorization code**, while also checking client, redirect URI, TTL, and single-use principles.
- Recognize failures such as **code interception, code substitution, PKCE downgrade, missing verifier, substituted challenge, code reuse**, and mixing up verifiers across multiple tabs.
- Distinguish PKCE protection from **state, OIDC nonce, client authentication, TLS, issuer validation**, and permissions at the Resource Server.
- Design Java code, HTTP examples, Mermaid diagrams, and negative tests to verify PKCE genuinely blocks an attacker who only steals an authorization code.

## 1. What is code challenge binding?

In the **OAuth 2.0 Authorization Code** flow, the Authorization Server issues an **authorization code** to the client via an authorization response, typically traversing a browser or user agent. The client then exchanges the code at the **token endpoint** to receive an access token.

Problem: if an attacker obtains only the **authorization code**, can they submit that code to the token endpoint and exchange it for an access token?

**PKCE** adds proof possessed solely by that transaction:

1. The client generates a cryptographic random string called **code_verifier**.
2. The client derives **code_challenge** from the verifier and sends the challenge in the **authorization request**.
3. The AS **tightly binds code_challenge and code_challenge_method to the authorization code** issued in that exact transaction.
4. Upon receiving the **token request**, the AS requires code_verifier and recomputes the challenge using the **stored method**.
5. The AS issues tokens only if the recomputed value **exactly matches the challenge bound to that code**, alongside all other authorization code/grant checks passing.

This linkage is the essence of **code challenge binding**. It is not simply "adding two identically named parameters" to requests.

~~~text
Client creates:
    code_verifier = per-transaction random secret
    code_challenge = S256(code_verifier)

Authorization request to AS:
    code_challenge + code_challenge_method=S256

AS stores with authorization code:
    code -> expected challenge + method + client/grant context

Token request to AS:
    code + code_verifier

AS checks:
    S256(received code_verifier) == stored challenge of THIS EXACT code
~~~

**If a client sends a well-formed verifier that does not belong to the corresponding code, the AS must reject.**

## 2. Where does PKCE sit in token security?

The four OAuth 2.0 roles are **Resource Owner**, **Client**, **Authorization Server**, and **Resource Server**. In PKCE:

- **Client** generates verifier/challenge, retains verifier per transaction, and sends verifier when exchanging the code.
- **Authorization Server** records challenge/method and verifies the binding at the token endpoint.
- **Resource Owner or browser** participates in the authorization redirect; the browser may see the challenge, yet need not know the verifier.
- **Resource Server** receives the access token afterward; the RS **does not check code_verifier**, because PKCE protects the token issuance phase, not per-API-request authorization.

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"1. Authorization request: challenge + method"| AS["Authorization Server"]
    AS -->|"2. Bound authorization code"| C
    C -->|"3. Token request: code + verifier"| AS
    AS -->|"4. Verify binding; issue access token"| C
    C -->|"5. Access token for right audience"| RS["Resource Server"]
    RS -->|"6. Check token, scope, resource permissions"| R[("Protected Resource")]
~~~

**PKCE verifies that the party redeeming the code holds proof from the initial transaction.** It does not verify that the user has permission to read Order #123, nor does it make an access token replay-proof.

## 3. Three values to distinguish: verifier, challenge, and method

| Component | Who creates/holds it? | Where does it appear? | Role |
| --- | --- | --- | --- |
| **code_verifier** | Client generates via CSPRNG, holds per transaction. | **Token request** when redeeming authorization code. | Original, unpredictable proof. |
| **code_challenge** | Client derives from verifier. | **Authorization request** and record stored by AS. | Commitment value for AS to verify verifier later. |
| **code_challenge_method** | Client picks from set supported by AS. | **Authorization request** and binding stored by AS. | Defines rule transforming verifier into challenge. |
| **authorization code** | AS issues after resolving authorization request. | Authorization response, then token request. | Short-lived, single-use grant bound to challenge and client. |

Two principles to remember:

- **The verifier is not an authorization code.** A verifier alone cannot obtain tokens without a valid code/grant.
- **The challenge is not a secret.** It travels over the front channel and can be visible in the authorization URL; with S256, knowing the challenge is practically insufficient to deduce a strong verifier.

### Binding must reside at the AS

A client cannot keep PKCE secure if the AS checks only that the request contains a code_verifier field **without comparing it against the challenge bound to the code at issuance**.

Wrong validation example:

~~~text
if tokenRequest.code_verifier != null:
    issueTokens(tokenRequest.code)
~~~

Conceptually sound validation:

~~~text
grant = findAndValidateAuthorizationCode(tokenRequest.code)
expectedChallenge = grant.pkceChallenge
expectedMethod = grant.pkceMethod

computedChallenge = transform(
    tokenRequest.code_verifier,
    expectedMethod
)

if computedChallenge != expectedChallenge:
    reject("invalid_grant")
~~~

This is still only part of the token endpoint. The AS must also check **client, redirect URI, code expiry, single-use code, grant policy**, and all applicable client authentication.

## 4. How to create a code challenge with S256

RFC 7636 defines the transformation:

~~~text
S256:
    code_challenge =
        BASE64URL-ENCODE(
            SHA256(
                ASCII(code_verifier)
            )
        )

plain:
    code_challenge = code_verifier
~~~

Where:

- **SHA-256** produces a 32-byte digest.
- **Base64URL** encodes the digest using URL-safe characters.
- For PKCE, Base64URL **omits trailing = padding**.
- **code_verifier** uses permitted **unreserved** characters from RFC 7636, not arbitrary Unicode strings.
- **S256** is the preferred method and should be used wherever supported by client/AS; **plain** serves only limited compatibility and is weaker if the authorization request is observed.

### Use strict ASCII with no extra encoding steps

A common bug is adding steps absent from the RFC:

~~~text
Wrong:
    SHA256(UTF8(URL_ENCODE(code_verifier)))
    SHA256(Base64(code_verifier))
    BASE64_STANDARD(SHA256(verifier))
    BASE64URL(SHA256(challenge))
~~~

When code_verifier conforms to the RFC 7636 charset, its ASCII and UTF-8 byte representations are identical. Still, write the transform strictly per specification so out-of-profile Unicode values are never accepted inadvertently.

**Never add arbitrary salt, double-hash, alter casing, or retain Base64 padding** when computing S256.

### Standard example in RFC 7636

RFC 7636 provides a **public** test pair, never to be used as a real verifier:

~~~text
code_verifier:
dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk

code_challenge (S256):
E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
~~~

When S256 is computed properly over the verifier above, the result must match the challenge. This is a **test vector**; never copy it into production apps as a fixed verifier.

## 5. Generating `code_verifier` with sufficient entropy and valid format

Under RFC 7636, code_verifier is a **43–128 character** string composed of unreserved characters:

~~~text
ALPHA / DIGIT / "-" / "." / "_" / "~"
~~~

The RFC recommends creating a high-entropy random string; a simple approach is taking **32 octets (256 bits)** from a CSPRNG and Base64URL-encoding without padding, yielding **43 characters**.

Unsuitable examples:

~~~text
code_verifier = "123456"
code_verifier = userId
code_verifier = accessToken
code_verifier = clientSecret
code_verifier = Math.random().toString()
code_verifier = hardcodedConstantInApp
code_verifier = codeChallengeFromPreviousLogin
~~~

Notes:

- **Client secret is not code_verifier.** PKCE requires a fresh verifier per authorization request, even when the client is confidential.
- **State is not the verifier either.** Both may be random, yet they validate at different steps and trust boundaries.
- The verifier should not be written to browser URLs or authorization request queries.
- The verifier must be retained until the token exchange finishes or the transaction cancels/expires, then deleted per policy.

### What if the verifier is malformed?

The AS must reject non-compliant verifiers, such as:

- Shorter than 43 or longer than 128 characters.
- Containing spaces, out-of-profile Unicode, **/**, or **+** not in the unreserved set.
- Mutated due to improper encoding, trimming, or decoding.
- Duplicate code_verifier parameters causing inconsistent parsing.

Never "fix" malformed input by truncating or auto-reformatting before checking, unless the profile explicitly mandates that processing step.

## 6. What must the Authorization Server store with the authorization code?

This is the core of **binding**.

When the AS receives a valid authorization request containing **code_challenge** and **code_challenge_method=S256** and issues an authorization code, it must store a record usable when the client exchanges the code.

~~~text
AuthorizationCodeGrant:
    code_hash                lookup key for the authorization code
    client_id                registered client
    redirect_uri             URI used when issuing code
    subject_or_grant_context verified authorization result
    granted_scopes           scopes approved by AS
    audience_or_resource     authorized target resource
    expires_at               code expiration timestamp
    consumed                 false
    code_challenge           challenge from authorization request
    code_challenge_method    S256
    issuer_id                issuer that issued the code
    session_or_auth_context  if required by policy
~~~

This is an **illustrative** schema, not a mandatory OAuth format.

**Never separate the challenge into a client-wide global variable or a session cookie unattached to individual codes.** A client can open two authorization flows simultaneously; each code must have its own binding.

### Bind the method alongside the grant too

If a code is issued with:

~~~text
challenge = ABC...
method = S256
~~~

then at code exchange, the AS must use **S256 stored on the grant**, never pulling a method from the token request to let the client reselect.

If a client could switch the method from S256 to plain after code issuance, it could turn the proof rule into a different check. **The method is part of the binding at code issuance time**.

### Do not store the verifier at the authorization endpoint

Normally the AS **does not need to know the verifier** when receiving the authorization request. It knows only **challenge** and **method**. The client presents the verifier at token exchange.

If a client puts the verifier directly in the authorization request while using S256, the secret appears on the front channel and undermines a core benefit of PKCE.

## 7. Full flow: from challenge to token

~~~mermaid
sequenceDiagram
    participant B as Browser / User Agent
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Authorization Code Store
    participant RS as Resource Server

    C->>C: Generate verifier; compute S256 challenge; generate state
    C->>B: Redirect to AS /authorize
    B->>AS: HTTPS /authorize + code_challenge + method=S256
    AS->>AS: Validate client, redirect URI, grant, user/consent
    AS->>DB: Store grant/code with challenge, method, client, redirect, TTL
    AS-->>B: Redirect callback with authorization code + state
    B->>C: code + state
    C->>C: Verify state and retrieve matching transaction verifier
    C->>AS: HTTPS POST /token with code + code_verifier
    AS->>DB: Load/consume code and binding
    DB-->>AS: Challenge, method=S256, client, redirect, scope
    AS->>AS: Check client/grant and S256(verifier)==challenge
    alt All conditions valid
        AS-->>C: Access token; RT/ID token if issued
        C->>RS: Access token for right audience
        RS->>RS: Validate token, scope, and resource permissions
    else Missing verifier or binding mismatch
        AS-->>C: OAuth error invalid_grant
    end
~~~

### Step 1 — Client creates transaction

Client generates:

~~~text
code_verifier = random high-entropy string
code_challenge = S256(code_verifier)
state = independent random transaction correlation value
~~~

The client stores the verifier under the **pending authorization transaction**. State can serve as the lookup key to retrieve the right verifier when the callback arrives.

### Step 2 — Send authorization request

Client sends challenge and method, **not the verifier**.

### Step 3 — AS records binding

AS validates the request; when issuing the code, it stores **challenge + method on the exact grant tied to that code**.

### Step 4 — Browser returns to client

Callback contains code/state. Client checks **state, issuer, and context** per profile, then looks up the exact verifier.

### Step 5 — Client exchanges code

Client sends **code and verifier** over HTTPS to the trusted AS token endpoint, along with client authentication if confidential.

### Step 6 — AS verifies binding

AS verifies code/grant and recomputes S256 from the verifier. If mismatched, **no token is issued**. If matched, AS still continues/completes all other token issuance checks.

## 8. HTTP example of a PKCE transaction

The values below are placeholders, not real tokens.

### 8.1 Authorization request

~~~http
GET /oauth2/authorize?response_type=code&client_id=dashboard-client&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread&state=EXAMPLE_STATE&code_challenge=EXAMPLE_S256_CHALLENGE&code_challenge_method=S256 HTTP/1.1
Host: identity.example.test
~~~

Actual transmission uses **https://identity.example.test**. The GET format shows the path so learners can distinguish the front channel.

The AS must validate client and redirect URI against registration. Before issuing a code, the AS checks that the challenge syntax/method is supported and meets PKCE policy.

### 8.2 AS stores authorization code binding

~~~text
authorization_code = EXAMPLE_CODE_A

record:
  code = EXAMPLE_CODE_A
  client_id = dashboard-client
  redirect_uri = https://app.example.test/callback
  code_challenge = EXAMPLE_S256_CHALLENGE
  code_challenge_method = S256
  used = false
  expires_at = <short-lived deadline>
~~~

Storing a **hash of the code** rather than plaintext in the code store can be appropriate when the AS only needs to look up/match high-entropy codes. The challenge/method binding must still be retrieved from the **exact code's record**.

### 8.3 Authorization response

~~~http
HTTP/1.1 302 Found
Location: https://app.example.test/callback?code=EXAMPLE_CODE_A&state=EXAMPLE_STATE
~~~

The client verifies the echoed state and issuer/transaction context, then retrieves **this transaction's verifier**.

### 8.4 Token request

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=EXAMPLE_CODE_A&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&client_id=dashboard-client&code_verifier=EXAMPLE_VALID_VERIFIER
~~~

This illustrates a **public client**. Confidential clients also require client authentication per their registered method. If using DPoP/mTLS or another profile, include the corresponding proof.

The AS does not check the verifier by comparing it directly to the challenge when the stored method is **S256**; the AS must **compute S256(verifier)**.

### 8.5 Success or failure

When all conditions are valid:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "EXAMPLE_AT",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

When the verifier mismatches:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_grant"
}
~~~

**900 seconds** is merely an illustrative access token TTL; it is not an authorization code TTL, and PKCE prescribes no fixed duration.

## 9. Why is code interception no longer enough to obtain tokens?

An attacker can acquire an authorization code through several paths: misconfigured redirect handlers, browser history, malicious extensions, URL logs, intercepted deep links, or a hijacked callback path in certain environments.

A flow lacking PKCE:

~~~text
Attacker has authorization code
    -> POST /token with code, client_id, and required parameters
    -> may exchange for tokens if other checks do not block
~~~

With PKCE S256 and proper binding:

~~~text
Attacker has code without verifier
    -> POST /token
    -> AS loads S256 challenge bound to code
    -> fails to prove verifier
    -> rejected
~~~

Knowing the **public code_challenge** does not practically yield a strong verifier due to SHA-256's preimage resistance and verifier entropy.

**Limitation:** if the attacker also steals the verifier, or fully controls the client runtime to initiate authorization requests/exchange codes directly, the "code interception only" assumption breaks. In that case, protect the client, TLS, sessions, and other credentials.

### PKCE is not authorization code encryption

The code can remain an opaque random string. PKCE **does not encrypt** the code or payload; it adds a **proof required when redeeming the code** at the AS.

## 10. Code substitution and authorization response injection

**Code substitution** means replacing the code in an authorization response with a code from another transaction. The goal may be to make the client establish a session for the wrong subject or redeem the wrong grant.

If a client blindly accepts any code and exchanges it with a shared verifier, transaction confusion becomes likely.

A compliant client must:

1. Generate a **fresh state and fresh verifier** per authorization request.
2. Store **state → verifier + issuer + redirect_uri + session context**.
3. Check state on callback before token exchange.
4. Use the exact verifier from the matched transaction.
5. AS checks the challenge bound to the **actual submitted code**, not a client-wide default session.
6. Client validates tokens/ID tokens per profile before completing the session.

If an attacker injects **transaction B's code** into **transaction A's callback**, the client pulls verifier-A from state-A. Because the AS holds code-B bound to challenge-B, it must reject if verifier-A fails to match.

PKCE adds anti-code-substitution protection when every transaction has an independent verifier and the AS checks bindings properly. **State/correlation remains required to avoid context confusion and callback attacks.**

## 11. PKCE downgrade: when method or challenge is bypassed

A system might claim "PKCE support" yet still be vulnerable to downgrade if parameter handling is inconsistent.

### 11.1 Failing to store the method with the authorization code

Authorization request:

~~~text
code_challenge = CHALLENGE_X
code_challenge_method = S256
~~~

Yet the token endpoint defaults to **plain** or uses a caller-selected method. The AS then **fails to verify against the original commitment**, breaking the binding.

**Fix:** store **method=S256** with the code and enforce that exact method during validation.

### 11.2 Letting clients omit PKCE at the authorization endpoint

If the AS requires PKCE for a client type yet still issues a code **without a challenge** when the request omits parameters, an attacker can force a weaker flow.

**Fix:** the AS must **enforce PKCE policy at the authorization endpoint**, rejecting requests missing a valid challenge/method when PKCE is required for that client/flow.

### 11.3 Accepting token requests without a verifier

If the grant recorded a code_challenge, the token endpoint **must require code_verifier**. Never issue tokens solely because the code is valid.

### 11.4 Allowing fallback to plain

**plain** exists in RFC 7636, yet is weak if requests carrying challenges can be observed, because the challenge equals the verifier.

Under RFC 7636, if **code_challenge_method** is omitted, default semantics are **plain**. However, a modern policy wanting **S256 only** should reject requests omitting the method or requesting plain, rather than silently accepting a weaker flow.

**Never automatically retry login with plain just to bypass an AS rejecting S256.** Verify metadata/contracts and configure compatibility intentionally.

### 11.5 Adding a verifier late to validate an old code

When a code was issued **without a challenge**, the AS must not let a token request attach a new verifier and treat it as valid PKCE. Proof must be **committed in the initial authorization request**, never introduced for the first time at redemption.

### 11.6 Duplicate parameters or inconsistent parsers

For example, an authorization request sends two **code_challenge** values or two **code_challenge_method** values. If a gateway reads one value while the AS stores the other, the binding diverges.

**Fix:** parse strictly and reject invalid/ambiguous requests per protocol and profile; never guess the "better" value.

## 12. Relationship between PKCE and client authentication

A common misconception:

**"Confidential clients already have a client_secret, so they don't need PKCE."**

These two controls serve different purposes:

| Mechanism | What does it verify? | Where checked | Risk it mitigates |
| --- | --- | --- | --- |
| **Client authentication** | Client possesses registered secret/private key/certificate. | Token endpoint, sometimes other endpoints. | Client impersonation for confidential clients. |
| **PKCE** | Party exchanging code holds verifier committed to authorization code. | Token endpoint, based on challenge from authorization request. | Authorization code interception/injection. |
| **state** | Callback belongs to an open client transaction/session. | Client at callback. | Login CSRF and response confusion. |
| **TLS** | Connected endpoint is authentic and data is protected in transit. | Every HTTPS/TLS hop. | Network eavesdropping/tampering. |

Even when a confidential backend authenticates with **private_key_jwt**, PKCE adds per-authorization-transaction code binding. Modern guidance encourages PKCE for Authorization Code even on confidential clients whenever feasible.

**Public clients** such as SPAs/native apps cannot create a static secret that remains hidden from device owners. A public client ID is not a secret. PKCE is especially vital for these clients, though it still does not replace client registration, redirect URI checks, or AS policies.

## 13. PKCE differs from state, OIDC nonce, and issuer identification

| Data | Created by | Verified by | Condition |
| --- | --- | --- | --- |
| **state** | Client. | Client at authorization callback. | Echoed value matches pending transaction created in the right session. |
| **code_verifier/code_challenge** | Client. | AS at token endpoint. | S256(verifier) matches code's challenge. |
| **OIDC nonce** | OIDC client. | Client when validating ID token per profile. | Nonce inside ID token matches nonce from authorization request. |
| **issuer (iss)** | AS/OP per profile. | Client/RS at corresponding step. | Response/token originates from trusted and expected issuer. |
| **audience (aud)** | AS issues inside token when applicable. | Client/Resource Server as appropriate. | Token is intended for the right recipient. |

### State and verifier must be independent values

Suppose a client opens two flows:

~~~text
Transaction A:
    state-A
    verifier-A
    challenge-A
    issuer-A

Transaction B:
    state-B
    verifier-B
    challenge-B
    issuer-B
~~~

The client uses **state-A** to look up **verifier-A**, and the AS checks verifier-A against the challenge **stored under code-A**.

Using a **shared verifier across all tabs** weakens per-transaction binding and easily breaks when callbacks arrive out of order.

### OIDC nonce does not replace PKCE

Nonce is typically verified inside the **ID token**, which is a credential for the client/relying party. PKCE is verified by the AS when **exchanging the authorization code**. An ID token with a valid nonce does not prevent a stolen code from being exchanged at the token endpoint.

### Issuer and mix-up

In applications supporting multiple ASs, the client must send code/verifier to the **token endpoint of the AS chosen in the transaction**. State helps retrieve the expected issuer yet is not always enough against mix-up. In profiles supporting **RFC 9207 Authorization Server Issuer Identification**, the client can verify the `iss` parameter in the authorization response.

Never send **code_verifier/client secret** to a token endpoint URL passed as an arbitrary callback parameter. Challenge binding offers no protection once secrets are sent to an attacker-controlled endpoint.

## 14. Multi-tab, multi-instance, and PKCE consistency

A common bug arises when a frontend uses a global variable:

~~~text
let currentVerifier = ...

Tab A: begin login -> verifier-A
Tab B: begin login -> verifier-B (overwrites)
Tab A: callback code-A -> client sends verifier-B
AS: S256(verifier-B) mismatches challenge-A -> invalid_grant
~~~

Here the AS enforced the binding accurately; the bug lies in the client's transaction management.

### Store pending transactions keyed by state

~~~text
session.pendingOAuth = {
  state-A: {
    verifier: verifier-A,
    issuer: issuer-A,
    redirectUri: redirect-A,
    expiresAt: deadline-A
  },
  state-B: {
    verifier: verifier-B,
    issuer: issuer-B,
    redirectUri: redirect-B,
    expiresAt: deadline-B
  }
}
~~~

Each callback uses its exact record. Once processed, the client **consumes the transaction** to avoid reusing verifiers/codes/contexts.

Scenarios to verify:

- **Tab A/B** start concurrently and complete out of order.
- User closes and reopens a tab: pending transaction may not exist; must fail closed.
- SPA **sessionStorage** is tab-scoped, meaning a callback landing in a different tab cannot see the verifier.
- Multi-instance BFF uses a shared session store; a callback hitting a different node must find the transaction.
- A user finishes two login flows for two accounts; policy must prevent a stale callback from unexpectedly overwriting the new session.
- Retrying a token request after network timeout: the authorization code may already be redeemed; never replay code/verifier endlessly.

**Never remove PKCE or state validation to "fix" multi-tab bugs.** Fix transaction management instead.

## 15. Authorization codes must be single-use and short-lived

Even with PKCE, the authorization code must remain **short-lived, single-use, and bound to client/redirect/grant**.

Suppose an attacker acquires both code and verifier due to a client bug. If the code has already been exchanged and the AS **marks it single-use**, the attacker cannot redeem it again for additional tokens.

The AS must handle concurrency safely:

~~~text
code state:
    ISSUED -> REDEEMING -> CONSUMED

If two POST /token requests arrive with the same code:
    at most one flow may redeem successfully
    the other -> invalid_grant
~~~

Simply checking if a code is "unused" and updating status after issuing tokens **without atomicity** can let both concurrent requests pass:

~~~text
Request A: SELECT used=false
Request B: SELECT used=false
Request A: issue tokens
Request B: issue tokens
Request A/B: UPDATE used=true
~~~

**Fix:** use atomic transactions, compare-and-set, locks, or an equivalent mechanism in the code store. Maintain consistent state if token issuance or response delivery fails.

PKCE does not replace **single-use authorization codes**; both must be enforced together.

## 16. Authorization Server pseudocode

Pseudocode focusing on code challenge binding while omitting many production AS details:

~~~text
function authorize(request, userContext):
    client = registeredClient(request.client_id)

    require client exists
    require validRedirectUri(client, request.redirect_uri)
    require grantTypeAllowed(client, "authorization_code")

    if policyRequiresPkce(client):
        require request.code_challenge is present
        require request.code_challenge_method == "S256"

    requireValidChallengeSyntax(request.code_challenge)
    requireSupportedChallengeMethod(request.code_challenge_method)

    grant = authorizeRequestedScopeAndResource(
        client,
        userContext,
        request
    )

    code = createStrongOneTimeAuthorizationCode()
    storeCodeGrant(
        codeLookup = secureLookupValue(code),
        clientId = client.id,
        redirectUri = request.redirect_uri,
        issuer = trustedIssuer,
        scope = grant.scope,
        resource = grant.resource,
        subject = grant.subject,
        pkceChallenge = request.code_challenge,
        pkceMethod = normalizedMethodFromAuthorizationRequest,
        expiresAt = shortCodeDeadline,
        consumed = false
    )

    redirectToRegisteredClientWithCodeAndState(code, request.state)

function tokenEndpoint(request):
    require HTTPS
    require POST and validFormEncoding
    require request.grant_type == "authorization_code"

    client = resolveAndAuthenticateClientAccordingToRegistration(request)

    grant = findAndLockAuthorizationCode(request.code)

    if grant missing or expired or consumed:
        reject("invalid_grant")

    if grant.clientId != client.id:
        reject("invalid_grant")

    if redirectBindingDoesNotMatch(grant, request.redirect_uri):
        reject("invalid_grant")

    if grant.pkceChallenge is present:
        verifier = parseExactlyOneCodeVerifier(request)
        if verifier missing or invalidSyntax:
            reject("invalid_grant")

        computed = transformByStoredMethod(
            verifier,
            grant.pkceMethod
        )

        if not securelyEqual(computed, grant.pkceChallenge):
            reject("invalid_grant")
    else if policyRequiresPkce(client):
        reject("invalid_grant")

    require grant and current issuance policy still permit token

    markCodeConsumedAtomically(grant)
    issueTokensWithApprovedScopeAudienceAndClaims(grant)
~~~

### Additional production requirements

- Avoid lookup/decoding failures that create oracles or expose codes/grants.
- Verify client authentication per registered method; never treat public client_id as a secret.
- Parse forms strictly, rejecting duplicate parameters that create ambiguous interpretation.
- Separate policies for **legacy plain/no-PKCE** (if any) from **mandatory S256**, never falling back on errors.
- Bind code grants to **issuer, client, redirect, scope, subject, and resource**, not just the challenge.
- Enforce grant expiry, one-time use, and token issuance within a safe transaction/concurrency model.
- Never log codes, verifiers, client secrets, token responses, or unnecessary PII.
- Mitigate brute force/rate abuse and monitor error telemetry by severity.
- When policy/DB/KMS fails, **never issue tokens on an allow-by-default branch**.

## 17. Java: generating compliant S256 verifiers and challenges

The following Java 17 snippet illustrates generating a verifier and computing S256. It **does not build a full authorization request, perform token exchange, or replace a production OAuth library**.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

public final class PkceGenerator {

    private static final SecureRandom RANDOM = new SecureRandom();

    public record PkcePair(String verifier, String challenge) {}

    public static PkcePair newS256() throws Exception {
        byte[] entropy = new byte[32]; // 256-bit random
        RANDOM.nextBytes(entropy);

        String verifier = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(entropy);

        String challenge = s256(verifier);
        return new PkcePair(verifier, challenge);
    }

    public static String s256(String verifier) throws Exception {
        byte[] ascii = verifier.getBytes(StandardCharsets.US_ASCII);
        byte[] sha256 = MessageDigest.getInstance("SHA-256")
                .digest(ascii);

        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(sha256);
    }

    private PkceGenerator() {}
}
~~~

With 32 entropy bytes, the verifier has **43 characters**; the S256 result also has **43 unpadded Base64URL characters**. Those lengths are encoding consequences, not an excuse to skip verifier syntax validation at the AS.

### Verifying with RFC 7636 test vector

~~~java
import java.util.Objects;

public final class PkceVectorExample {
    static void verifyRfcExample() throws Exception {
        String verifier =
                "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk";
        String expected =
                "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM";

        if (!Objects.equals(PkceGenerator.s256(verifier), expected)) {
            throw new IllegalStateException("Wrong PKCE S256");
        }
    }
}
~~~

Use the test vector to verify **challenge calculation**, never as a real secret because it is public.

## 18. Java: verifying the verifier against the stored challenge

This section models an AS function receiving the **stored challenge/method of a verified authorization code** and the verifier presented by the client.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.regex.Pattern;

public final class PkceBindingChecks {

    private static final Pattern VERIFIER =
            Pattern.compile("[A-Za-z0-9._~-]{43,128}");

    public static boolean matchesS256(
            String receivedVerifier,
            String expectedChallenge,
            String storedMethod
    ) throws Exception {
        if (receivedVerifier == null
                || !VERIFIER.matcher(receivedVerifier).matches()) {
            return false;
        }

        if (!"S256".equals(storedMethod)) {
            return false; // Example supports S256 only.
        }

        if (expectedChallenge == null
                || !expectedChallenge.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }

        String computed = PkceGenerator.s256(receivedVerifier);

        return MessageDigest.isEqual(
                computed.getBytes(StandardCharsets.US_ASCII),
                expectedChallenge.getBytes(StandardCharsets.US_ASCII)
        );
    }

    private PkceBindingChecks() {}
}
~~~

**Crucial condition:** expectedChallenge and storedMethod **must never come from the token request**. They must come from the **grant record of that exact authorization code**. This helper does not check code expiration, client, redirect URI, or single-use; those checks must run at the token endpoint.

A **plain** method might be separately supported by an AS per profile, yet the example deliberately **accepts only S256**, avoiding implicitly teaching fallback to a weaker method.

### Why use MessageDigest.isEqual?

It compares the encoded bytes in a way suitable for avoiding unnecessary timing differences of naive string comparisons. Even so, secure PKCE **cannot rely solely on constant-time comparison**: the verifier must have strong entropy, the AS must store per-code bindings accurately, and codes must be single-use.

### Caution with untrusted data

A public token endpoint can receive very long or invalid strings. In production, enforce request/field size limits before allocating objects or hashing, apply rate limiting, and avoid "auto-correcting" transforms that collapse two distinct inputs into one.

## 19. Client/BFF: binding verifier to state transaction

The client should store a **separate verifier per authorization request**, bound to state so the callback retrieves the exact record.

~~~text
function beginLogin(browserSession, issuer):
    require issuer in configuredTrustedIssuers

    state = newCsprngState()
    verifier = newCsprngPkceVerifier()
    challenge = S256(verifier)

    browserSession.pending[state] = {
        issuer: issuer,
        verifier: verifier,
        redirectUri: configuredRedirectUri(issuer),
        createdAt: now(),
        expiresAt: now() + shortTtl
    }

    redirectToAuthorizationEndpoint(
        issuer = issuer,
        state = state,
        code_challenge = challenge,
        code_challenge_method = "S256"
    )

function handleCallback(browserSession, callback):
    state = strictParseCallbackState(callback)
    tx = browserSession.pending.removeAtomically(state)

    if tx missing or expired:
        reject("unexpected_callback")

    verifyIssuerResponseAndContext(callback, tx)

    if callback has error:
        handleErrorWithoutCreatingSession(callback.error)
        stop

    code = strictParseCode(callback)
    tokens = exchangeCode(
        tokenEndpoint = trustedTokenEndpoint(tx.issuer),
        authorizationCode = code,
        redirectUri = tx.redirectUri,
        codeVerifier = tx.verifier
    )

    validateTokenAndOidcResponse(tokens, tx)
    completeSessionAccordingToPolicy()
~~~

**BFF/server-side clients** typically store the verifier in a server-side session. **SPAs** may use a per-tab/session pending store (such as sessionStorage), while understanding Web Storage does not defend against same-origin malicious JavaScript. For mobile, use transaction state mechanisms suited to system browser/native app flows.

**Never place the verifier in callback URLs, store it indefinitely, or reuse it across transactions.**

## 20. Failure modes that break binding

| Implementation flaw | Consequence | Remediation |
| --- | --- | --- |
| Client uses a **static verifier** for all logins. | Anyone learning the verifier can exchange corresponding codes if other checks allow. | Fresh CSPRNG verifier per transaction. |
| AS **fails to store challenge** with code. | Token endpoint cannot check initial commitment. | Store binding per grant. |
| AS **fails to store method**. | May mis-verify S256/plain or get downgraded. | Store challenge_method alongside code. |
| AS only checks **verifier presence**. | Any arbitrary verifier passes. | Recompute challenge and match exact code record. |
| AS accepts **missing verifier** when grant has challenge. | PKCE bypassed. | Reject token request. |
| AS reads **challenge from token request**. | Attacker supplies their own expected value. | Read only challenge stored at authorization step. |
| AS falls back from S256 to plain on mismatch. | Binding can be downgraded. | No fallback; reject. |
| Client uses **global verifier** across multiple tabs. | Callbacks grab wrong verifier; PKCE fails or wrong session. | Store keyed by state. |
| AS skips **redirect URI/client** checks. | Code can be exchanged in wrong context. | Bind code to client and redirect URI. |
| AS fails to enforce **single-use** code. | Same code can issue tokens multiple times under race. | Atomic consumption. |
| Client skips **state/issuer** checks. | May accept callback for wrong session or AS, despite PKCE at token exchange. | State binding, issuer verification. |
| Plain accepted indiscriminately. | Verifier exposed on front channel since plain challenge = verifier. | Prefer/restrict S256. |
| Client writes verifier to **logs/URLs**. | Observers obtain both code and verifier. | Redact; keep verifier in transaction store. |
| AS skips PKCE on DB errors. | Issues tokens without checking binding. | Fail closed. |

## 21. A multi-AS problem: valid challenge binding can still hit the wrong endpoint

Suppose a dashboard supports:

~~~text
Issuer A:
    https://identity-a.example.test

Issuer B:
    https://identity-b.example.test
~~~

The client starts a flow with AS-A, generating **state-A** and **verifier-A**. If the callback is attacked so the client sends code/verifier to a token endpoint **not belonging to AS-A**, the verifier can leak even though PKCE was generated properly.

Therefore the client must:

1. Store expected issuer, client ID, redirect URI, and verifier in the same transaction.
2. Verify the authorization response belongs to the selected issuer per profile (e.g., **RFC 9207 iss**).
3. Send the verifier only to the token endpoint verified from **trusted issuer metadata/configuration**.
4. Never trust a self-asserted **token_endpoint** parameter in the callback or user-supplied URL.
5. Use HTTPS and verify endpoint certificates/hostnames.

**PKCE proof does not replace endpoint trust.** Once a secret is sent to the wrong server, S256 hashing cannot claw back leaked bytes.

## 22. PKCE with JWTs, opaque codes, access tokens, and refresh tokens

An **authorization code** in OAuth is typically treated as a short-lived, single-use credential. It can be an AS-managed opaque string or another tightly controlled representation depending on AS architecture. PKCE does not require the code to be a JWT.

**Code challenge binding belongs to the authorization code, not an access token claim.** When the AS issues a JWT access token, it may include claims like iss, aud, exp, scope, and sub per profile; that does not mean the RS reads code_verifier on every request.

Example:

~~~text
At AS token endpoint:
    Verify code + verifier + grant
    -> issue access token

At RS Orders API:
    Verify issuer/signature or introspection
    Verify audience, exp, scope and permissions
    -> allow or deny resource request
~~~

A **refresh token** serves the refresh_token grant, not an authorization code re-checked with PKCE on every refresh. RTs require dedicated lifecycle protections: secure storage, client binding, rotation or sender-constraining per profile, expiration, and revocation.

An **OIDC ID token** is for the client/relying party, governed by OIDC rules such as issuer, audience, nonce, and exp; never substitute it for an access token when calling a Resource Server.

### PKCE does not inherently block token copying

Once a bearer access token is legitimately issued, an attacker holding a copy can try using it. PKCE finished its role at token exchange. TLS, narrow audience/scope, TTL, revocation, sender-constrained tokens (DPoP/mTLS), and resource permissions protect the token usage phase.

## 23. Do DPoP and mTLS replace code challenge binding?

**DPoP (RFC 9449)** and **mutual TLS/certificate-bound tokens (RFC 8705)** prove the caller holds an appropriate key/certificate in certain contexts. They are complementary mechanisms, not PKCE.

| Mechanism | Proof | Which stage does it protect? |
| --- | --- | --- |
| **PKCE** | code_verifier matches challenge bound to authorization code. | Exchanging authorization code at AS. |
| **Client authentication** | Confidential client's secret/private key/certificate. | Authenticating client to AS. |
| **DPoP** | Signed proof of client's key for request/token per profile. | Sender-constraining at token endpoint and/or RS. |
| **mTLS** | Client certificate in TLS and binding when applied. | Channel/client authentication, token binding per profile. |
| **TLS** | Server certificate and transport encryption. | Data over each network connection. |

A design can combine **Authorization Code + PKCE + DPoP** or **Authorization Code + PKCE + confidential client authentication**. Never remove PKCE simply because another mechanism was added when the architecture/profile still requires code challenge binding.

With all proof mechanisms, understand the **risk of client runtime/key compromise**: an attacker executing within the same app can invoke allowed operations even if the key cannot be directly extracted.

## 24. Error handling and observability when PKCE fails

When a verifier is invalid, mismatched, or the authorization code is no longer usable, the token endpoint typically returns the OAuth **invalid_grant** error per RFC 7636 and RFC 6749.

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
~~~

Clients must:

- Never try switching **S256 → plain** to retry the same transaction.
- Never infinitely retry the same authorization code; it may be expired or single-use.
- Correlate logs/metrics via **non-sensitive internal transaction IDs**.
- If the verifier is lost or callback mismatches, cancel the transaction and start a fresh authorization flow.
- Never plug an old access token, ID token, or refresh token into the authorization code slot.
- Never forward the token request to another AS to try.

The AS should distinguish internal errors for operations without giving attackers a detailed oracle. Example metric/log metadata:

~~~text
OAUTH_PKCE_CHALLENGE_MISSING
OAUTH_PKCE_UNSUPPORTED_METHOD
OAUTH_PKCE_VERIFIER_MISSING
OAUTH_PKCE_VERIFIER_INVALID_FORMAT
OAUTH_PKCE_CHALLENGE_MISMATCH
OAUTH_CODE_EXPIRED
OAUTH_CODE_ALREADY_REDEEMED
OAUTH_CLIENT_BINDING_MISMATCH
OAUTH_REDIRECT_BINDING_MISMATCH
~~~

**Never log raw codes, code_verifier, access/refresh tokens, client secrets, or full token request bodies**. Issuer/client and error codes may be logged per privacy/security policy, with retention limits and restricted read access.

### Signals for incident analysis

- Spike in mismatches after a frontend release: code_verifier may be saved in the wrong tab or code_challenge computed incorrectly.
- Mismatches concentrated on one client: inspect encoding, CSPRNG, and PKCE transaction store.
- Increase in already-redeemed codes: check duplicate callbacks, retries, or races.
- Spike in missing challenges: AS/client misconfiguration or downgrade attempts.
- Errors concentrated on one issuer: check metadata, endpoint trust, and response issuer binding.

**Never resolve errors by turning off PKCE in production.** Identify which flow lacks binding or mismanages transaction storage.

## 25. Negative tests for code challenge binding

A strong test suite must prove the AS **rejects any verifier not belonging to the code**.

| Test | Setup | Expectation |
| --- | --- | --- |
| **Valid S256** | Code-A bound to challenge-A, send verifier-A. | PKCE passes; other checks still apply. |
| **Wrong verifier** | Code-A, send verifier-B. | **invalid_grant**. |
| **Missing verifier** | Code-A has challenge, token request omits verifier. | **invalid_grant**. |
| **Verifier too short** | Under 43 characters. | Rejected. |
| **Verifier too long** | Over 128 characters. | Rejected. |
| **Invalid verifier characters** | Contains spaces, Unicode, `+`, or `/`. | Schema rejected. |
| **Case mutation** | Flip case of one valid verifier character. | Challenge mismatch, rejected. |
| **Invalid Base64URL** | Client uses standard Base64 with `+`, `/`, or `=` padding in challenge. | Mismatch/invalid syntax per profile. |
| **Wrong challenge** | Authorization request sends challenge != S256(verifier). | Token exchange rejected. |
| **Wrong method** | Code stores method=S256, token endpoint tries plain. | No fallback, rejected. |
| **Missing method when S256 required** | Authorization request omits method. | Rejected at authorization endpoint per policy. |
| **Missing challenge** | PKCE-required client omits challenge in authorization request. | Authorization request rejected. |
| **Late PKCE addition** | Code lacks binding; token request supplies verifier. | Does not treat late verifier as initial binding. |
| **Code belonging to another client** | Client-B tries redeeming Client-A's code. | Rejected. |
| **Wrong redirect URI** | Token request URI mismatches grant. | Rejected. |
| **Expired code** | Code TTL elapsed. | Rejected even with valid verifier. |
| **Code used twice** | Two token requests with same code/verifier. | At most one request receives tokens. |
| **Concurrent requests** | Token endpoint race while code unconsumed. | Atomic consumption, never issues multiple token sets. |
| **State from another tab** | Callback-A processed with verifier-B. | Client avoids swapping transactions; AS rejects if sent wrong. |
| **Authorization response code injection** | Valid State-A yet Code-B substituted. | PKCE challenge mismatch at AS. |
| **Wrong issuer** | Callback from AS-B in flow targeting AS-A. | Client rejects per issuer/mix-up policy. |
| **Rogue endpoint** | Callback asserts attacker's token_endpoint. | Client uses only trusted endpoint, never leaks verifier. |
| **Duplicate parameters** | Multiple code_verifier or code_challenge params. | Strict parser rejects ambiguous request. |
| **Store missing binding** | Code record missing challenge/method against policy. | Issues no tokens due to insufficient data. |
| **AS backend failure** | Unable to read grant/challenge or KMS/policy store. | Fail-safe, never bypass PKCE. |
| **Valid code exchange yet wrong API aud** | AT carries another API's audience. | RS rejects by audience; PKCE does not replace RS validation. |

### Minimum four-case check required

~~~text
Grant A:
    verifier-A -> challenge-A
    method = S256

Grant B:
    verifier-B -> challenge-B
    method = S256

1. Redeem(code-A, verifier-A) => PKCE OK
2. Redeem(code-A, verifier-B) => DENY
3. Redeem(code-B, verifier-A) => DENY
4. Redeem(code-B, verifier-B) => PKCE OK
~~~

In real tests, **each grant should be freshly created** per redemption; once step 1 redeems successfully, code-A is consumed. To isolate mismatch checks, generate fresh authorization codes per case rather than assuming a code can be exchanged multiple times.

## 26. End-to-end scenario: Dashboard and Orders API

Suppose an enterprise has:

~~~text
Client:
    dashboard-web

Authorization Server:
    https://identity.example.test

Resource Server:
    https://orders.example.test

Grant:
    authorization_code

Requested audience:
    orders-api

Requested scope:
    orders:read
~~~

### Starting login

Client generates a random pair:

~~~text
verifier = verifier-123        // ILLUSTRATIVE LABEL, NOT VALID PKCE FORMAT
challenge = S256(realVerifier)
state = independentRandomState
~~~

Here **verifier-123 is just a symbolic label**; in reality a verifier must be 43–128 compliant characters with strong entropy.

Client stores **state → realVerifier + issuer + redirectURI + expiry** and sends the challenge to the AS.

### AS issues bound code

After authenticating the user and checking the grant, the AS stores:

~~~text
code-A:
    client_id = dashboard-web
    redirect_uri = https://app.example.test/callback
    code_challenge = challenge-A
    code_challenge_method = S256
    scope = orders:read
    audience = orders-api
    expires_at = short deadline
    consumed = false
~~~

### Attacker steals code-A

A misconfigured log accidentally captures code-A. The attacker attempts a token request with code-A without knowing verifier-A.

**Right outcome:** the AS computes S256 of the attacker's verifier, sees it mismatches challenge-A, and **issues no access token**.

### Legitimate client exchanges code-A

Dashboard receives the callback, checks state/issuer, retrieves verifier-A, and sends it to the token endpoint. The AS checks challenge binding, client, redirect URI, TTL, and single-use.

**Right outcome:** the AS issues an access token for **orders-api** with **orders:read**, provided all other policies pass.

### Orders API receives access token

Orders API **never sees code_verifier**. It validates the access token via issuer/signature or introspection status, audience, exp/nbf, and scope, then enforces per-order read permissions by user/tenant.

**Lesson:** PKCE protects **the door exchanging code for token**; audience/scope and resource permissions protect **the door using tokens at the API**.

## 27. Code challenge binding implementation checklist

Before releasing Authorization Code + PKCE to production, verify:

1. **Verifier:** Each authorization request has a fresh random verifier, CSPRNG, 43–128 unreserved chars?
2. **S256:** Client computes S256 via SHA-256 on ASCII verifier and unpadded Base64URL, without extra hashing/encoding?
3. **Authorization request:** Sends code_challenge and code_challenge_method=S256 per policy, **no verifier** on front channel?
4. **AS policy:** AS rejects requests missing PKCE when required by client/flow, with no silent downgrade to plain?
5. **Code binding:** AS stores challenge **and method on the authorization code record itself**, alongside client/redirect/grant?
6. **Token endpoint:** AS reads challenge/method from trusted code record, never from token request?
7. **Verifier check:** Token request missing/wrong verifier is rejected; never accepted merely because param exists?
8. **Method check:** Always uses stored method, never letting caller reselect or fall back on S256 mismatch?
9. **Single-use code:** Authorization code has short TTL, atomic consumption on redeem, and cannot be reused?
10. **Client binding:** Code can be redeemed only by the bound client per client authentication/redirect URI policy?
11. **Transaction store:** Client stores state → verifier + issuer + redirectUri + TTL per session, never a shared global variable?
12. **State:** Callback verifies state/CSRF correlation before exchanging code; never confuses state with verifier?
13. **OIDC:** Nonce/ID token validation executed per OIDC if used?
14. **Multi-AS:** Client enforces issuer binding/mix-up defense and sends verifier only to trusted token endpoints?
15. **Transport:** All necessary endpoints use HTTPS/TLS with valid certificates/hostnames; never redirect credentials to HTTP/other hosts?
16. **Storage/logs:** Never expose verifier, code, RT/AT, or client secret in logs, unnecessary URLs, or analytics?
17. **Multi-tab/multi-instance:** Each transaction has its own verifier; callbacks never grab the wrong verifier and shared stores guarantee atomicity?
18. **Error handling:** invalid_grant handled safely, never auto-retried with plain or without PKCE?
19. **Resource Server:** After AS issues tokens, RS still verifies issuer, audience, type, exp, scope, and resource permissions?
20. **Negative tests:** Verified wrong/missing verifier, method downgrade, code replay, cross-client, wrong redirect, race, wrong issuer, and grant store errors?

## Conclusion

**Code challenge binding is the protective core of PKCE.** The client generates a random **code_verifier**, sends **code_challenge and method** before the AS issues an authorization code; the AS persists both values **tightly bound to that exact code/grant**. At code exchange, the token endpoint accepts only the **verifier producing the corresponding challenge under the stored method**, alongside valid client, redirect URI, expiration, single-use, and policy checks.

With **S256**, the public code_challenge does not practically reveal a high-entropy verifier. Thus, an attacker stealing only the authorization code generally **cannot exchange it for a token**. Nevertheless, PKCE does not replace **state, issuer verification, client authentication, TLS, refresh token management, audience, scope, or business permissions at the Resource Server**.

An effective review question is: **“For this specific authorization code, where does the AS retrieve the challenge and method from, at which step were they bound, and what happens if the verifier is wrong or the code is reused?”** If the answer cannot point to per-code binding and single-use verification at the token endpoint, the implementation does not truly guarantee PKCE.

### References

- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7636 — Section 4: Protocol](https://www.rfc-editor.org/rfc/rfc7636#section-4)
- [RFC 7636 — Section 4.1: Client Creates a Code Verifier](https://www.rfc-editor.org/rfc/rfc7636#section-4.1)
- [RFC 7636 — Section 4.2: Client Creates the Code Challenge](https://www.rfc-editor.org/rfc/rfc7636#section-4.2)
- [RFC 7636 — Section 4.4: Server Returns the Authorization Code](https://www.rfc-editor.org/rfc/rfc7636#section-4.4)
- [RFC 7636 — Section 4.6: Server Verifies Code Verifier](https://www.rfc-editor.org/rfc/rfc7636#section-4.6)
- [RFC 7636 — Appendix B: Example for the S256 code_challenge_method](https://www.rfc-editor.org/rfc/rfc7636#appendix-B)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
