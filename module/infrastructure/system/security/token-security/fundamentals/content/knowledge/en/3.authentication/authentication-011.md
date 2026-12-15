# Reauthentication for Sensitive Actions

A user logging in successfully does not mean every request over the next several hours is equally safe. When changing a password, removing an MFA method, creating a high-privilege API key, or transferring money to a new account, systems often need **reauthentication** to obtain fresh proof that the legitimate subject is performing the action. For high-risk operations, systems may also require **step-up authentication**: elevating authentication assurance compared to the current session.

This is especially critical in the **Security Token Security Fundamentals** module. An **access token** can be valid in signature, issuer, audience, and expiration yet have been issued from an overly old login session; a **refresh token** can obtain a new access token without the user re-entering authentication factors; a stolen **bearer token** can be used by someone else while unexpired. Systems must evaluate both **the trustworthiness and freshness of the authentication event**, alongside permissions to perform the specific action.

Running example: Lan logged into a financial app at 08:00. At 16:00, a request to change the payout bank account arrives from Lan's session. The server sees an unexpired access token, yet policy requires reauthentication within the last 5 minutes using a high-assurance method. The request must be paused so Lan can reauthenticate, after which authorization and confirmation of the exact pending transaction are evaluated. **The 5-minute figure is an illustrative policy**, not a mandatory limit for every system.

## 1. How Do Authentication, Reauthentication, Step-Up, and Authorization Differ?

| Concept | Question to answer | Example |
|---|---|---|
| **Authentication (AuthN)** | Which subject is being authenticated, and with what evidence? | Lan logs in with a passkey |
| **Reauthentication** | Can the user present **fresh** authentication proof before proceeding? | Requiring passkey use again when changing payout bank account |
| **Step-up authentication** | Does the current authentication event meet the **higher assurance level** required by the operation? | Password-based login session requires a phishing-resistant method for a risky action |
| **Authorization (AuthZ)** | Does the authenticated subject have permission to do this on this resource? | Does Lan have permission to edit payment details for her own business? |
| **Transaction authorization** | Has the user confirmed **the exact action and parameters** being executed? | Confirming a transfer of 20 million VND to account X, preventing recipient swaps after auth |

**Reauthentication** emphasizes fresh authentication timing; **step-up** emphasizes the assurance level to meet. A single reauthentication can simultaneously be step-up if it uses a stronger method. Conversely, merely asking the user to re-enter a password may still be insufficient when policy demands phishing-resistant authentication.

Reauthentication **does not automatically grant new permissions**. After Lan reauthenticates, the API must still check permissions by role, scope, owner, tenant, and business rules. If Lan lacks permission to create admin API keys, entering the right passkey does not turn Lan into an administrator.

## 2. When Is an Action Sensitive Enough to Require Reauthentication?

Policies should be grounded in **potential damage if the request is hijacked** and session risk signals, rather than demanding reauthentication for every action. Categories worth considering:

| Action category | Examples | Primary risk | Typically suitable controls |
|---|---|---|---|
| **Changing login methods** | Password change, add/remove passkey, disable MFA, update recovery phone | Session hijacker can lock the owner out of the account | Sufficiently strong reauthentication; notifications; protect recovery flows |
| **Changing payout details** | Adding a bank account, changing billing destination | Diverting assets to attacker-controlled destination | Step-up, destination confirmation, fraud checks |
| **High-value transactions** | Fund transfers, refunds, approving large payouts | Financial loss, abuse of approval privileges | Reauthentication and confirmation bound to transaction details |
| **Granting privileges or creating secrets** | Granting admin role, creating API keys, adding client credentials, sensitive consent | Persisting long-term access after session compromise | Step-up, policy approval, audit logging |
| **Extracting or deleting data** | Bulk data export, deleting organization, downloading sensitive backups | Irreversible data leak or loss | Reauthentication, scope limits, permission checks, sometimes dual approval |
| **Anomalous session detected** | Unknown device, suspicious location shift, burst requests | Token/session may be compromised | Risk evaluation, reauthentication, lock or revoke when needed |

No single time threshold or action list fits every product. For instance, a system may require an **authentication event within 10 minutes** to change a password and **per-transaction confirmation** for large transfers. That is a risk-based policy choice, not a technical default of JWT, OAuth 2.0, or OIDC.

### Multi-factor policy decisions

A clear policy should evaluate at least:

1. **Action sensitivity:** reading a profile, changing roles, withdrawing funds, or deleting a tenant have different impacts.
2. **Authentication freshness:** when did the latest user authentication event occur, and is that timestamp trustworthy?
3. **Assurance level:** does the authentication method just used meet the action's requirements?
4. **Risk context:** device, session, hijacking indicators, destination account changes, or unusual frequency.
5. **Existing permissions:** does the subject hold the scope and business permissions on the target resource?
6. **Transaction binding:** did the user confirm the exact resource, value, and recipient of the operation?

## 3. A New Access Token Does Not Mean Fresh Authentication

Suppose Lan logged in at 08:00 and received a 15-minute access token. The client uses a refresh token to request a new access token at 15:58:

~~~text
08:00  Lan authenticates with passkey
08:00  AS issues access token #1
08:15  Access token #1 expires
...
15:58  Client uses refresh token to request access token #N
16:00  Client requests changing payout bank account
~~~

If the API sees **iat = 15:58** and **exp = 16:13** and concludes Lan just authenticated, that is a mistake. **iat** marks when the token was issued, whereas **auth_time** (when reliably supplied by the issuer per an appropriate profile) describes when the user was authenticated. Normal access token renewal **is not equivalent** to the user re-entering authentication proof.

| Information | Primary meaning | Does it prove the user just reauthenticated? |
|---|---|---|
| **iat** | When the token was issued | **No** |
| **exp** | When the token expires | **No** |
| **nbf** | Before when the token is not yet valid | **No** |
| **auth_time** | When the user authentication event occurred in OIDC context | **Can be freshness evidence**, after verifying trust and claim semantics |
| **acr** | Authentication assurance class/context per provider definition | Helps verify assurance level; **does not by itself state auth just happened** |
| **amr** | Authentication methods used per provider definition | Helps understand methods; **insufficient to infer timing or all assurance properties** |
| **scope** | Granted access permission scope | **No** |
| **jti** | Token identifier when present | **No**; useful for replay checks in some designs |

In OIDC, **auth_time** is an ID token claim with specified semantics; systems may convey authentication context to resource servers via **profiled access tokens**, **introspection**, or **session records from an identity service**. Never assume every access token carries **auth_time**, **acr**, or **amr**, and never let resource APIs accept **ID tokens** in place of access tokens.

### Illustrative JWT: fresh token, stale auth session

The following payload only illustrates a hypothetical contract between Authorization Server and API; it is not a usable token:

~~~json
{
  "iss": "https://login.example.test",
  "sub": "user-lan",
  "aud": "payments-api",
  "scope": "beneficiary:update",
  "iat": 1800000000,
  "exp": 1800000900,
  "auth_time": 1799971200,
  "acr": "urn:example:acr:phishing-resistant"
}
~~~

The API must verify signature or introspection, issuer, audience, expiration, token type, and claim semantics before using it. This token may still be unexpired, yet **auth_time** is stale relative to the action's freshness requirement. **acr** is meaningful only if the API and Authorization Server share the same definition and issuance semantics for that assurance level. A self-coined string like **urn:example:acr:phishing-resistant** creates no assurance if the provider has not enforced the corresponding policy.

## 4. Enforcement Model: API Demands Step-Up

Consider a web app calling **Payments API** to change a payout bank account. One implementation proceeds as follows:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Lan
    participant App as Web application
    participant API as Payments API
    participant AS as Authorization Server / IdP
    participant DB as Policy and data store
    U->>App: Request to change payout bank account
    App->>API: Send request with access token
    API->>API: Validate token and basic permissions
    API->>DB: Check freshness and assurance policy
    DB-->>API: Require fresher and stronger auth
    API-->>App: Return step-up challenge
    App-->>U: Redirect to AS auth flow
    U->>AS: Reauthenticate per policy
    AS-->>App: Authorization code via redirect
    App->>AS: Exchange code with PKCE and client policy
    AS-->>App: New token/auth context
    App->>API: Resubmit user-confirmed request
    API->>API: Check token, freshness, assurance, and transaction
    API->>DB: Final authorization check and safe update
    API-->>App: Success or denial
~~~

The crucial point is that **the resource server decides whether an action needs step-up**, while the Authorization Server/IdP handles authenticating the user and issuing suitable evidence. The client merely orchestrates the flow; **the client must never self-assert** that authentication is strong enough via a parameter or UI flag.

### Returning an HTTP challenge

For APIs using OAuth bearer tokens, a standardized way to demand elevated authentication is the **OAuth 2.0 Step Up Authentication Challenge** protocol (RFC 9470). Illustrative example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="insufficient_user_authentication",
                  acr_values="urn:example:acr:strong",
                  max_age="300"
Cache-Control: no-store
~~~

The API is stating: the presented token does not satisfy the **assurance level** and/or **freshness** needed for the operation. **acr_values** states the required level per AS contract; **max_age** states the authentication event age limit. The client must handle the challenge using an AS-supported flow, then retry with a validly issued token/context.

Do not confuse these situations:

- **401 invalid_token**: missing token or invalid token, wrong issuer/audience, expired, etc.
- **401 insufficient_user_authentication**: higher authentication level or freshness needed for the requested action, when using RFC 9470.
- **403 insufficient_scope/forbidden**: token accepted yet lacks permission for the action; reauthenticating cannot replace proper permission grants.

APIs using session cookies may have their own responses to route users. Regardless of status code, **the server must reject the sensitive action until policy-compliant evidence is presented**, and never confuse an auth challenge with an authorization decision.

### Requesting reauthentication with OIDC

In an application using OIDC Authorization Code Flow, the client can send parameters to the AS such as:

~~~text
response_type = code
scope = openid [and other permitted scopes]
client_id = registered client
redirect_uri = registered redirect URI
state = random value against response swapping
nonce = OIDC response binding value when applicable
code_challenge_method = S256
code_challenge = valid PKCE value
max_age = 0
acr_values = desired assurance level per AS contract
~~~

**max_age=0** asks the AS to actively reauthenticate the user; **prompt=login** can also request re-login in OIDC, depending on provider behavior and support. Request parameters **do not guarantee** the outcome met the desired level. In OIDC, when using **max_age**, the client must check **auth_time** in the issued ID token alongside standard ID token checks like issuer, audience, signature, and nonce when applicable. If a specific assurance level is required, check the **acr** value returned by the AS against the agreed definition.

Afterward, **the API relies only on API-intended evidence**: a reissued access token with verified auth context, introspection info, or trusted session state. The client **must not send the ID token as a bearer access token** to pass step-up checks.

## 5. Designing a Tight Policy

A step-up policy can be expressed as independent conditions:

~~~text
ALLOW(request) =
    valid_access_token_for_this_api
    AND authorized_principal_for_action_and_resource
    AND acceptable_authentication_context_for_action
    AND transaction_confirmation_if_policy_requires
~~~

Within that, checking **acceptable_authentication_context** may include:

~~~text
authentication_time exists and is trusted
AND now - authentication_time <= allowed_authentication_age
AND achieved_authentication_assurance satisfies required_assurance
AND authentication_subject == requesting_subject
AND authentication_context_is_bound_to_current_session_or_client
~~~

Values in the formula represent **verified internal context**, not arbitrary headers. Comparing assurance levels must follow the IdP/AS policy and the profile the API understands. Never compare **acr** strings alphabetically; **amr** values likewise do not automatically equate to assurance levels.

### Example policy table

| Action | Illustrative freshness | Authentication level | Additional conditions |
|---|---|---|---|
| View public profile page | No fresh auth needed | May be public | Public data policy |
| Change display name | Valid session | Normal login level | Permission to edit that profile |
| Change password | Within 10 minutes | Assurance per account-protection policy | Verify ownership and notify |
| Delete last MFA method | Within 5 minutes | Strong evidence, controlled recovery flow | Anti-downgrade, notify |
| Create admin API key | Within 5 minutes | Step-up per policy | Role, scope, key limits, audit |
| Large money transfer | Fresh at approval time | Strong and risk-appropriate | Confirmation bound to amount, currency, destination account |

This is a **design example**, not a standardized mandate. Choosing time thresholds and methods requires evaluating product specifics, applicable regulations, user accessibility, and phishing risk.

## 6. Reauthentication Alone Is Insufficient to Confirm a Transaction

Suppose Lan reauthenticates with a passkey at 16:00. Immediately afterward, the app sends two requests:

1. Transfer **2,000,000 VND** to partner A's account, which Lan just reviewed.
2. Transfer **200,000,000 VND** to account X, whose parameters an attacker altered via a compromised session.

If the server accepts any action simply because "the user reauthenticated within 5 minutes," the second request can still slip through. Reauthentication proves **identity freshness per policy**; it does not guarantee the user inspected **the exact amount and recipient**.

For very high-risk actions, add **transaction authorization**:

- The server creates a **pending transaction** with a unique ID holding critical parameters: subject, tenant, action, resource, amount, currency, destination.
- The application clearly displays those parameters to the user for confirmation via an appropriate trusted channel.
- After reauthentication or confirmation, the system stores **evidence bound to the specific transaction**, short-lived and single-use. Evidence may be a server-side record or a signed token strictly scoped to purpose.
- Upon execution, the server matches pending transaction details against confirmed evidence, marks the evidence used **atomically**, and re-checks permissions/data state.
- Changing the amount, recipient, or ownership after confirmation must render old evidence **invalid**; the modified transaction requires fresh confirmation.

Note: a standard WebAuthn/passkey authentication binds authentication to **origin and challenge**, yet **does not automatically sign business transfer parameters**. If specific amounts/recipients must be confirmed, build an explicit binding mechanism and display transaction details properly.

## 7. Backend Processing Outline

The API should standardize evaluation in order: valid token → resource permissions → freshness/assurance level → transaction evidence (if needed) → safe update.

~~~text
function approveSensitiveChange(request, accessToken, changeId, proof):
    ctx = verifyAccessToken(
        accessToken,
        expectedIssuer = "https://login.example.test",
        expectedAudience = "payments-api",
        expectedPurpose = "access"
    )
    if ctx.invalid:
        return HTTP_401_invalid_token

    change = repository.findPendingChange(changeId)
    if change == null:
        return HTTP_404

    if not policy.mayApprove(ctx.subject, ctx.tenant, change):
        return HTTP_403

    auth = trustedAuthenticationContext(ctx)
    if auth == null:
        return STEP_UP_REQUIRED
    if auth.subject != ctx.subject:
        return STEP_UP_REQUIRED
    if auth.time > now + allowedClockSkew:
        return STEP_UP_REQUIRED
    if now - auth.time > policy.maxAgeFor(change.kind):
        return STEP_UP_REQUIRED
    if not policy.assuranceSatisfies(auth.acr, change.kind):
        return STEP_UP_REQUIRED

    expectedFingerprint = hash(
        change.id, change.owner, change.tenant,
        change.kind, change.destination, change.amount, change.currency,
        change.version
    )

    if policy.requiresTransactionConfirmation(change.kind):
        if not confirmationProof.verify(
            proof,
            subject = ctx.subject,
            session = ctx.trustedSessionId,
            transactionId = change.id,
            fingerprint = expectedFingerprint,
            notExpired = true,
            notPreviouslyUsed = true
        ):
            return HTTP_403_confirmation_required

    database.transaction:
        current = repository.lockAndReload(change.id)
        if current.version != change.version:
            return HTTP_409_change_modified
        if not policy.mayApprove(ctx.subject, ctx.tenant, current):
            return HTTP_403
        if confirmationRequired:
            consumeProofExactlyOnce(proof)
        applySensitiveChange(current)
        audit.record(ctx.subject, ctx.clientId, current.id, auth.time)

    return HTTP_200
~~~

This is **pseudocode depicting trust boundaries**, not built-in functions in OAuth, OIDC, or Java libraries. Fields such as **trustedSessionId**, **auth.time**, and **proof** must originate from trusted system mechanisms. Locking records, checking versions, and consuming proof inside the transaction prevent **race conditions**, **TOCTOU** (time-of-check to time-of-use on changed data), and confirmation replay.

Even when an app does not need per-transaction confirmation, still bind step-up state to **the exact subject, tenant, session/client, and expiration**, preventing a reauthentication on account A from accidentally elevating account B's session. Never forward step-up evidence to another API whose audience or purpose does not match.

### Should a dedicated “step-up token” be issued?

Two common approaches exist:

| Approach | How it works | Points to watch |
|---|---|---|
| **Server-side step-up session or state** | API/backend reads fresh auth state from a trusted service, scoped to subject/session and time | Protect sessions, sync state/revocation, never trust frontend flags |
| **New access token with appropriate auth context** | AS issues an access token after step-up; resource server checks policy via verified claims or introspection | Require clear audience, token type, auth_time, acr, expiry, revocation capability |

There is no default need to invent a brand-new JWT type. If a token or receipt is used for transaction confirmation, it must have a **dedicated purpose, short lifetime, resource/action binding**, replay prevention, and clear revocation rules. Never use a **refresh token** as step-up proof, because refresh tokens normally serve only to obtain new access tokens and do not prove a recent user authentication event.

## 8. Attack Vectors That Reauthentication Must Account For

| Scenario | Why easily missed | Mitigation direction |
|---|---|---|
| **Stolen bearer access token** | Unexpired token still passes signature check | Require fresh user auth event for sensitive actions; constrain tokens, detect anomalies, consider sender binding |
| **Hijacked session cookie** | Prior login can be reused | Reauthenticate at IdP/backend; CSRF checks, session fixation defense, bind step-up state to session |
| **Leaked refresh token** | Attacker can obtain access tokens with fresh iat | Protect and rotate refresh tokens properly; never treat iat as auth_time |
| **OTP phishing or MFA fatigue** | One-time codes/pushes can be phished or approved | Prefer phishing-resistant methods like passkeys/WebAuthn; rate limit attempts and alert anomalies |
| **Downgrading MFA methods** | Session hijacker deletes strong factor then logs in weakly | Demand step-up before deleting/changing MFA; protect and monitor recovery paths |
| **Front-end skips reauth screen** | If API relies on UI alone, attacker calls endpoint directly | Enforce mandatory policy at backend for every entry point |
| **Modifying parameters after confirmation** | Proof for action A used for action B | Bind confirmation proof to amount, destination, resource, version, and expiry |
| **Reusing proof** | A receipt/challenge replayed to execute multiple times | Unique nonce or transaction ID, atomic consumption, idempotency, and TTL |
| **OAuth token confusion** | API mistakenly accepts ID token or token meant for another service | Check issuer, audience, token purpose/profile, scope, and assurance context |
| **Session hijacking after step-up** | Newly elevated session becomes higher-value target | Keep windows short, avoid unnecessary global elevation, monitor and bind transactions |

**Reauthentication is not a silver bullet for every form of session hijacking.** If a device is actively controlled or the app suffers from XSS, an attacker can keep acting immediately after the user reauthenticates. Therefore, high-risk actions may require phishing-resistant methods, specific transaction confirmation, fraud checks, or out-of-band approval depending on risk level.

## 9. User Experience and Resilience Considerations

Overly strict policies can condition users to blindly approve prompts, causing **authentication fatigue**. Systems should:

1. **Explain the specific reason** for reauthentication, e.g., "Confirm before changing payout bank account."
2. **Display exact operation details** when the user returns from the IdP; never resume a request whose parameters silently changed.
3. **Keep the flow in a safe pending state** if authentication fails or the user cancels; never execute prematurely.
4. **Prevent redirect loops** if the AS does not support the required assurance level. Systems must detect unmet capabilities and return a clear error.
5. **Provide controlled recovery paths** when users lose passkeys/MFA devices; never let weak recovery quietly bypass sensitive action policies.
6. **Notify and audit** critical security changes while protecting sensitive data in logs. Never log passwords, OTPs, refresh tokens, or full bearer tokens.

For financial transactions and security changes, post-completion notifications help detect anomalous activity yet **never replace** pre-action reauthentication.

## 10. Testing Critical Cases

A step-up system should include API-level and integration-flow tests for:

| Test case | Expected result |
|---|---|
| Access token unexpired, yet **auth_time** too old | Require reauthentication; **do not** execute change |
| New access token issued via refresh token, recent **iat** yet old **auth_time** | Still require step-up |
| Fresh **auth_time** yet **acr** below defined requirement | Do not execute; demand appropriate assurance level |
| API lacks trusted auth_time/acr proof required by policy | Reject or demand step-up; **never assume passed** |
| Token has another API's audience or is an ID token | Reject due to inappropriate token purpose |
| User reauthenticates successfully yet lacks resource permission | **403** or equivalent denial; never elevate business privileges |
| Receipt bound to transaction A used for transaction B | Reject |
| Receipt already used, expired, or wrong subject/tenant/session | Reject |
| Amount or recipient altered after confirmation | Invalidate old proof; require fresh confirmation |
| Two concurrent requests using the same proof | At most one operation takes effect per policy/idempotency |
| User cancels reauthentication or provider lacks ACR | Keep pending state incomplete; never bypass challenge |
| Client uses **client_credentials** while sending a self-declared user ID | Never treat as proof the user reauthenticated |

### Case-study exercise

An admin system exposes **POST /admin/api-keys**. An admin user logged in at 09:00. At 17:00, the browser refreshes the access token, yielding a token with **iat=16:59** and **exp=17:14**. The API validates the signature and **api-key:create** scope, sees the token is unexpired, and immediately creates an admin API key.

**Question 1:** Which check is missing?

**Answer:** The API failed to evaluate **freshness and assurance level of the user authentication** under policy for creating high-privilege secrets. **iat=16:59** is token issuance time, not proof of reauthentication at 16:59. It must check **auth_time** or equivalent state from a trusted source and demand step-up when unmet.

**Question 2:** If the admin reauthenticates successfully yet had the API-key creation permission revoked, should the API create the key?

**Answer:** No. Reauthentication satisfies only the authentication requirement; **AuthZ must still check current permissions** before execution.

**Question 3:** If confirmation evidence was issued to create a read-only API key, can parameters be swapped to an admin key in the final request?

**Answer:** No. The API must bind evidence, if used, to the **exact purpose, permissions, subject, and approved parameters**; changing privilege scope requires a new confirmation decision.

## 11. Implementation Checklist

Before enabling a sensitive endpoint in production, answer:

1. Which actions **mandate** reauthentication, with which policy freshness threshold and assurance level?
2. Does **auth_time**, **acr**, or equivalent context come from a **trusted issuer/IdP** or from client self-assertions?
3. Does the API distinguish **iat**, **exp**, refresh tokens, and user authentication events?
4. Does the client handle step-up challenges per standard/contract, verify OIDC responses, and prevent redirect loops?
5. Does the API check **issuer, audience, token purpose, scope, resource permissions, and tenant** before execution?
6. If using a confirmation receipt, is it bound to **the exact subject/session/transaction**, short-lived, and replay-protected?
7. Is the operation updated **atomically**, re-checking data before writing, with idempotency/race-condition protection?
8. Does the system write safe audit logs, notify on critical changes, and revoke sessions/tokens on suspected compromise?
9. Is there a safe handling path when users lose MFA methods or the AS lacks the required level?

**Remember:** A valid token does not mean user authentication is sufficiently **fresh**, sufficiently **strong**, or confirmed for **the exact transaction**. Reauthentication protects sensitive actions when enforced **on the server**, grounded in trustworthy authentication context, and always combined with resource authorization, transaction binding, and token lifecycle controls.
