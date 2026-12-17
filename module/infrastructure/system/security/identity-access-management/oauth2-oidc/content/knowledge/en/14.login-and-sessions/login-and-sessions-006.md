# Step-up Authentication and Assurance Levels

A standard login session is not always strong enough for every action. A user may only need to log in using a convenient method to browse content, yet when changing security settings, downloading sensitive data, approving payments, or granting permissions to another application, the system may require stronger authentication or more recent authentication close to the time of the action. That additional verification requirement is commonly called **step-up authentication**.

In OAuth 2.0 and OpenID Connect (OIDC), step-up must be coordinated across the client, OpenID Provider (OP)/authorization server (AS), and resource server. The client initiates an authentication request specifying the desired level or recency of authentication; the OP enforces the appropriate policy; and the client and API inspect the returned result before allowing the sensitive action. These mechanisms apply to web, mobile, and service applications, independent of Java, Spring, or any specific framework.

## 1. What problem does step-up authentication solve?

Step-up requires the user to prove their identity at a level better matched to the risk of a specific action. It is typically performed when the user already has an application session, yet policy demands stronger or fresher authentication evidence.

Examples:

- A user is logged in and can view their balance, but must re-authenticate with a passkey or second factor before transferring funds.
- An employee accesses an internal system with a standard session, but needs a higher assurance level to export customer data.
- An administrator has an active session, yet needs recent authentication before adding a new login method or modifying security settings.
- A login session from a high-risk device or location triggers additional verification before continuing sensitive operations.

Step-up does not necessarily mean creating an entirely new account or session. The application can keep the existing session while marking a specific transaction or short time window as having satisfied a higher authentication level. The validity scope of a step-up result must be clearly defined: for a single action, a group of actions, a session, or a short time window.

## 2. Distinguishing authentication, authorization, and assurance levels

Three distinct questions are often conflated:

| Concept | Question to answer | Example |
| --- | --- | --- |
| **Authentication** | Who is the user and how did they prove their identity? | Logging in with a password and a second factor. |
| **Authorization** | Is the user/client permitted to perform this action? | Does the user have the `payments.approve` permission? |
| **Authentication assurance/context** | How strong is the authentication evidence and when did it occur? | The session was authenticated using a phishing-resistant method a few minutes ago. |

A user can be properly authenticated yet still lack permission to approve payments. Conversely, an account holding an administrative role should not automatically be allowed to perform every sensitive operation if the current session does not satisfy the assurance level required by policy.

Step-up only supplies additional authentication evidence. After step-up succeeds, the application must still check business permissions, account status, transaction limits, and other authorization rules.

## 3. Assurance levels and risk-based policies

An assurance level describes the confidence in the identity verification process. A policy may consider the number of factors, factor strength, phishing resistance, device protection, user presence verification, and recency of the latest authentication.

Some systems use levels such as low, standard, and high; others reference the AAL concepts from NIST SP 800-63B. AAL1, AAL2, and AAL3 have specific definitions and requirements within the NIST guidelines. **Never automatically treat an OIDC `acr` value as AAL1, AAL2, or AAL3** unless the OP and application have an agreed-upon, verified, and documented mapping rule.

Example policy matrix:

| Action | Possible authentication requirement | Additional checks |
| --- | --- | --- |
| Viewing regular content | Valid login session | Check resource read permission. |
| Viewing sensitive personal data | Recent authentication or additional factor | Check permission and access purpose. |
| Changing recovery email/phone number | Strong authentication close to operation time | Notify old contact channel and check anti-takeover controls. |
| Adding/removing MFA methods | Strong authentication and action confirmation | Check device, history, and risk alerts. |
| Approving large payments | High assurance level per transaction policy | Confirm details, amount, and recipient; may require independent approval. |
| Changing tenant configuration | Strong authentication close to operation time | Verify admin role and write audit logs. |

Required levels must be grounded in organizational risk assessment. Not every action warrants step-up; prompting too frequently causes user fatigue and can condition users to approve reflexively. Policy should specify which actions require step-up, what evidence is acceptable, and how long it remains valid.

## 4. OIDC claims describing authentication context

OIDC provides several claims that help clients understand how and when the user was authenticated. They are only meaningful after the ID Token has been fully verified.

| Claim | Meaning | How to use |
| --- | --- | --- |
| `acr` | Authentication Context Class Reference, describing the authentication class/context the OP associates with the session or login event. | Compare against values agreed upon by the OP and application; do not interpret unfamiliar strings blindly. |
| `amr` | Authentication Methods References, describing the authentication methods used. | Can assist method checks, but exact semantics and assurance depend on the OP's contract. |
| `auth_time` | Time the user was most recently authenticated, as Unix time. | Check whether authentication is fresh enough for the action. |
| `sub` | Subject identifier issued by the issuer. | Bind the session to the exact verified identity. |
| `iss`, `aud`, `exp`, `iat` | Issuer, audience, expiration time, and token issuance time. | Verify the token was issued by a trusted OP, intended for the client, and is still valid. |

An example verified ID Token may contain:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-184",
  "aud": "web-client-42",
  "iat": 1796382000,
  "exp": 1796385600,
  "auth_time": 1796381940,
  "acr": "urn:example:assurance:high",
  "amr": ["pwd", "otp"]
}
```

The `acr` value in the example is an illustrative OP-specific convention, not a universal standard level name. `amr` should also not be interpreted by guesswork: the same string may be used under different policies across different OPs. The client needs to know how the OP defines that method and what assurance level is attached to it.

### `acr` and `amr` do not replace token verification

Do not trust these claims if signature, issuer, audience, expiration, or other OIDC checks fail. Do not read `acr` from a query string or browser-submitted payload to conclude the user completed step-up. The application must use values from a verified token or another trustworthy authentication result from the OP.

If the OP omits `acr`, `amr`, or `auth_time` contrary to the agreed contract, the application must not infer an authentication level merely because the user returned to the callback. Treat the result as insufficient evidence and handle per policy.

## 5. Requesting fresher or stronger authentication with OIDC

An OIDC Authorization Request includes parameters that help request the OP to perform authentication matching the client's policy:

| Parameter | Purpose | Notes |
| --- | --- | --- |
| `max_age` | Specifies the maximum allowed elapsed time in seconds since the last authentication. | If the last authentication is older than this value, the OP must re-authenticate per OIDC; the resulting ID Token contains `auth_time`. |
| `prompt=login` | Requests the OP to authenticate the user rather than relying solely on an existing session. | Does not by itself guarantee stronger factors or higher assurance. |
| `acr_values` | Sends desired ACR values according to conventions agreed with the OP. | This is a request/preference; the client must still verify the actual ACR returned. |
| `claims` | Requests specific claims in the ID Token or UserInfo; can mark claims like `acr` as essential per OIDC rules. | Requires OP support and valid request structure. |

Example requesting recent authentication and an OP-defined assurance class:

```http
GET /authorize?
  response_type=code&
  client_id=web-client-42&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
  scope=openid%20profile&
  state=<random-state>&
  nonce=<random-nonce>&
  code_challenge=<pkce-challenge>&
  code_challenge_method=S256&
  max_age=300&
  acr_values=urn%3Aexample%3Aassurance%3Ahigh
```

This is a condensed example; real requests must be properly URL-encoded and use per-transaction `state`, `nonce`, and PKCE. The value `urn:example:assurance:high` is merely an example of a custom ACR. Client and OP must agree on its meaning prior to use.

`prompt=login` can be used when the client wants the OP to force user re-authentication. However, re-entering a password may not satisfy a policy requiring MFA or a phishing-resistant method. To request a stronger level, the client must send appropriate ACRs and verify the actual outcome.

## 6. Step-up workflow in an application

A general workflow can look like this:

```mermaid
sequenceDiagram
    actor U as User
    participant App as Application
    participant OP as OpenID Provider
    participant API as Resource server
    U->>App: Request sensitive action
    App->>App: Check session and assurance policy
    App->>U: Require additional authentication
    App->>OP: Authorization request with max_age/acr_values
    OP->>U: Re-authenticate or complete MFA
    U-->>OP: Complete authentication
    OP-->>App: Authorization response
    App->>OP: Exchange code with PKCE verifier
    OP-->>App: Token response / new ID Token
    App->>App: Verify token, auth_time, acr, and nonce
    App->>API: Call API with access token and appropriate context
    API->>API: Verify permissions and trusted assurance level
    API-->>App: Allow or deny action
    App-->>U: Return result
```

Steps to execute:

1. The user requests a sensitive action.
2. The application determines the minimum required authentication level and freshness per policy.
3. If the current session does not qualify, the client initiates a new OIDC transaction with unique `state`, `nonce`, and PKCE; requests `max_age`, `acr_values`, or `prompt` as appropriate.
4. The OP authenticates the user according to its capabilities and policy.
5. The client exchanges the authorization code, verifies the new ID Token, and checks `auth_time`, `acr`, and `amr` per contract.
6. The application binds the step-up result to the exact user, session, and pending action.
7. The resource server or backend verifies business permissions and assurance evidence before performing the action.
8. The step-up result expires according to its defined lifetime or scope.

Never perform the sensitive action before step-up verification succeeds. If the user cancels, the OP returns an error, or the returned ACR is below requirement, the application must keep the action unexecuted.

## 7. Step-up is not merely a refresh token

A refresh token is used to obtain a new access token without requiring the user to repeat the entire interactive login under AS-permitted conditions. A successful refresh does not prove the user just re-authenticated or used a stronger factor.

Therefore:

- Never treat a new access token obtained after refresh as step-up evidence.
- Never update `auth_time` inside the application when a refresh token is used.
- Never infer a higher `acr` solely because a token has a newer issuance timestamp.
- When fresh authentication is needed, initiate a proper authorization request and verify the result from the OP.

Some OPs may enforce specific policies during refresh, yet clients may only rely on assurance claims or responses guaranteed by the OP per protocol/integration documentation. Token issuance time (`iat`) is not the same as user authentication time (`auth_time`).

## 8. Binding step-up to sensitive actions

A common design flaw is completing step-up authentication and leaving a "strongly authenticated" flag valid indefinitely for all actions. An attacker who subsequently hijacks the session could leverage the stale verification.

Applications should explicitly bind:

- **Subject:** which account performed step-up.
- **Session:** which session or device the result belongs to.
- **Purpose:** which operation is allowed to consume that result.
- **Lifetime:** how long the result remains fresh.
- **Transaction context:** which amount, recipient, or resource was confirmed, if applicable.
- **Required level:** which ACR or internal policy must be met.

For example, a user performs strong authentication to add a payout account. That result should not automatically permit changing the recovery email or approving a different payment. For financial transactions, confirming transaction details directly during the authentication step or via a dedicated transaction-signing mechanism may be required; mere user authentication does not necessarily prove the user approved every detail of the transaction.

When using a backend session assurance flag, store it server-side, bind it to session ID and user ID, enforce a short TTL, and consume or scope it by purpose. Never accept flags like `mfa=true` from the client or query parameters.

## 9. Verifying assurance at the resource server

If an API must independently decide whether to allow a sensitive action, it needs trustworthy assurance evidence in a form designed for APIs. Depending on architecture, this can be a claim issued by the OP inside the access token, an introspection result, or session state managed by a trusted backend.

Do not send an ID Token to an API in place of an access token. An ID Token's audience is the OIDC client; the API must validate an access token intended for that resource server. If `acr` appears only in the ID Token, the backend can use it to update session state after verification, provided a secure mechanism conveys that state to the API without treating the ID Token as an access token.

A resource server should verify:

- Token validity: signature or introspection, issuer, audience, expiration, and relevant token constraints.
- Correct subject: the verified subject in the token or context matches the account performing the action.
- Sufficient assurance: ACR value or session evidence satisfies the agreed policy.
- Sufficiently recent authentication: `auth_time` or step-up state has not exceeded TTL.
- Business authorization: the user holds permission for the action and the target resource is within permitted scope.

If the API cannot verify the assurance context or does not know how to interpret an ACR, it should reject the high-privilege action with a handleable error rather than accepting by default.

## 10. Common risks and implementation mistakes

| Mistake | Consequence | Defense |
| --- | --- | --- |
| Trusting `acr` or `amr` from an unverified token | Attackers can spoof the authentication level. | Verify signature, issuer, audience, expiration, and nonce before reading claims. |
| Treating `prompt=login` as MFA | User might merely re-enter a password while policy requires a stronger factor. | Request an agreed ACR and verify the actual outcome. |
| Treating `iat` as authentication time | A freshly refreshed token can be mistaken for a recent user login. | Use OIDC `auth_time` and enforce `max_age`. |
| Treating token refresh as step-up | New tokens do not prove stronger authentication occurred. | Perform an authorization request with appropriate authentication requirements. |
| Using arbitrary ACR values without an OP contract | Client and OP may interpret the same value differently. | Define, test, and govern ACR mappings per issuer. |
| Keeping step-up results valid indefinitely | Later session hijacking still permits sensitive actions. | Enforce a TTL, bind to session/purpose, and re-prompt when needed. |
| Checking only in the UI | Attackers can call the API directly, bypassing the UI. | Enforce assurance and authorization in the backend/resource server. |
| Accepting step-up results from another issuer | Assurance level may come from an unintended trust domain. | Bind issuer, client, subject, and tenant policy. |

### Handling cancellation or failed step-up

If the user cancels authentication, the OP returns an error, or the returned ACR fails requirements, the application must:

- Not execute the pending action.
- Preserve pre-transaction data state or roll back temporary changes.
- Inform the user that the request did not complete and present appropriate next steps.
- Log an audit event without tokens or secrets.
- Avoid looping prompts continuously; retry only when user-initiated or allowed by policy.

## 11. Example: re-authenticating before changing security details

An account portal allows users to view their profile with a standard login session. When the user attempts to change their recovery email address, policy requires recent authentication at a high assurance level.

1. The backend receives the email change request and inspects the current session.
2. Because the session's `auth_time` is older than the policy limit or its ACR is below requirement, the backend does not update the email yet.
3. The client builds a new OIDC authorization request with `max_age=300`, the ACR agreed with the OP, `state`, `nonce`, and PKCE.
4. The OP prompts the user to re-authenticate using an acceptable method, such as a passkey or organization-approved MFA.
5. The client exchanges the code and verifies the new ID Token: checking `iss`, `aud`, signature, `exp`, `nonce`, `auth_time`, and `acr`.
6. The backend confirms the step-up result belongs to the right user/session and is within TTL.
7. The backend evaluates additional email-change policies, updates the data, and sends a security notification to the previous contact address.
8. If the user cancels or the OP does not satisfy the required level, the email remains unchanged.

In this example, the fact that the user recently received a new access token via refresh is insufficient to bypass re-authentication. The application needs proof of an actually recent authentication event and the OP-confirmed assurance level.

## 12. Step-up implementation checklist

- [ ] Classify actions by risk level and required authentication assurance.
- [ ] Separate authentication assurance from role/scope authorization.
- [ ] Agree on the meaning of ACR values with each OP/issuer.
- [ ] Verify the ID Token before using `acr`, `amr`, or `auth_time`.
- [ ] Use `max_age` when recent authentication is required; understand `prompt=login` does not by itself guarantee MFA.
- [ ] Use `acr_values` or request the `acr` claim when OP-supported and clearly contracted.
- [ ] Pair new authorization requests with fresh `state`, `nonce`, and PKCE.
- [ ] Validate actual returned ACR and `auth_time` after callback.
- [ ] Never treat refresh tokens, `iat`, or newly issued access tokens as step-up proof.
- [ ] Bind step-up results to the specific user, session, purpose, and TTL.
- [ ] Enforce assurance checks alongside authorization in the backend/API.
- [ ] Never use an ID Token as an access token for resource servers.
- [ ] Never execute the action when step-up is canceled, errors out, or misses required level.
- [ ] Record audit events and appropriate notices without logging tokens/secrets.

Step-up authentication enables systems to demand stronger evidence precisely when risk rises. OIDC supplies the parameters and claims to exchange authentication context, yet applications must still align ACR meanings with the OP, verify tokens, enforce authentication recency, and bind results to specific actions. Even after step-up, business access permissions must still be evaluated independently.
