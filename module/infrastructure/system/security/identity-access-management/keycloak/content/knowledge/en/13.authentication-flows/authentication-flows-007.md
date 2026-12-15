# Step-Up Authentication with ACR and Authentication Levels

A login session sufficient to view a course is not necessarily sufficient to export learner data, change recovery details, or issue certificates. **Step-up authentication** lets a system demand a higher authentication level or a fresher authentication event when a user performs a sensitive action.

In Keycloak, step-up can combine authentication flows, internal authentication levels (**LoA**), protocol **ACR** values, and verification policies at the application/API. Merely adding OTP to a screen or sending `acr_values` in a URL does not constitute a complete control mechanism.

This lesson uses OIDC as the primary example, with admin configuration and general HTTP/JavaScript. The principles are independent of application language or framework.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Distinguish step-up, MFA, re-authentication, and authorization.
- Explain ACR, AMR, LoA, and timestamps inside tokens.
- Map ACR to LoA and build a Browser flow structure supporting step-up.
- Request a mandatory ACR using `claims` and understand the limits of `acr_values`.
- Verify outcomes at the RP and enforce policies at the API.
- Test authentication level age, SSO, refresh, and related IdP paths.

## 2. What Problem Does Step-Up Solve?

Suppose the learning platform has a policy:

| Action | Business Permission | Authentication Condition |
| --- | --- | --- |
| View course content | Has course access permission | Basic level |
| Export learner score list | Has data export permission | Strong level, satisfies freshness policy |
| Issue certificate | Has issuance permission | Strong level and operation confirmation completed |

Having business permission and achieving an authentication level are two separate conditions. Someone lacking certificate issuance permission does not gain that permission just by entering a valid OTP.

Step-up can reuse still-valid authentication parts. For example, a user logged in with a password and still valid at the basic level; when the strong level is requested, Keycloak can prompt only for the missing additional factor instead of making them re-enter everything.

### 2.1. Distinguish Closely Related Concepts

| Concept | Meaning |
| --- | --- |
| MFA | Authentication using multiple factors per policy |
| Step-up | Elevating authentication context to satisfy an operation's requirement |
| Re-authentication | Requiring the user to prove identity again due to policy or freshness |
| Authorization | Deciding whether the user is permitted to perform an action on a resource |
| Transaction confirmation | Binding consent/confirmation to the contents of a specific operation |

Step-up can require MFA, yet not every step-up is merely adding OTP. A system might require recent re-authentication, a different method, or a specific assurance context. Meanwhile, entering an OTP does not automatically bind a token to the payload of a single transaction.

## 3. ACR, AMR, and LoA Serve Different Roles

### 3.1. ACR: Name of the Authentication Context

`acr` stands for **Authentication Context Class Reference**. It expresses the class/context that the authentication event satisfied according to an agreement between the issuer and the relying party.

Examples of two system-defined values:

```text
urn:training:acr:basic
urn:training:acr:strong
```

These strings are not built-in standard values with global meaning. The organization must explicitly define which mechanisms and conditions each value requires.

### 3.2. LoA: Numeric Level Used in Keycloak Flow Conditions

**Level of Authentication**, abbreviated LoA, is the numeric level Keycloak uses in step-up logic. An illustrative mapping:

| ACR | LoA | Example Internal Meaning |
| --- | --- | --- |
| `urn:training:acr:basic` | 1 | Baseline password authentication in the designed flow |
| `urn:training:acr:strong` | 2 | Baseline plus additional OTP factor per policy |

Keycloak allows configuring mappings at the realm level and supports related client-level configuration. Keeping meanings consistent within a realm avoids having the same number represent different conditions across applications. [Keycloak guide on ACR to LoA mapping](https://www.keycloak.org/docs/latest/server_admin/index.html#_acr-to-loa-mapping).

Do not infer that "LoA 2" automatically equals NIST AAL2 or another standard certification level. Names and numbers only carry validity when authentication configuration, credential lifecycle, and operational conditions truly meet the published profile.

### 3.3. AMR: Methods Used

`amr` stands for **Authentication Methods References**, usually an array of method identifiers. It can help describe which mechanisms participated in authentication.

Illustrative payload example:

```json
{
  "acr": "urn:training:acr:strong",
  "amr": ["pwd", "otp"]
}
```

Do not assume every Keycloak token includes this array by default or uses the exact labels in the example. Inspect actual mappers and claim configuration.

`acr` expresses the policy-satisfying context; `amr` describes methods. Do not simply count elements in `amr` to conclude an assurance level was achieved.

### 3.4. ACR Has No Lexicographical Order

ACR strings are not compared alphabetically or arbitrarily converted to numbers. `strong` is not inherently "greater than" `basic` at the protocol level.

The RP/API should maintain an accepted value set per issuer and policy. If multiple ACRs are equivalent to or higher than required, declare them intentionally.

## 4. Design the Authentication Level Contract Before Creating the Flow

A contract between Keycloak, the RP, and the API should answer:

| Question | Example Decision |
| --- | --- |
| Who issues trusted ACRs? | Realm `training` at the configured issuer |
| What does the strong level require? | Baseline password and policy-managed OTP |
| Is phishing resistance required? | If yes, select methods and configurations meeting that goal |
| How long is the strong level reusable? | 300 seconds for subsequent authentication requests |
| Which claims does the API rely on? | ACR and freshness data supplied by the issuer with clear semantics |
| What must users without credentials do? | Enroll via permitted workflow or be denied per policy |
| How are IdP logins evaluated? | Separate rules for upstream context and additional steps |

Do not attach a strong ACR via a hardcoded claim on every token just so the API passes validation. A valid signature confirms the issuer stated that claim; it does not fix an issuer configuration that mislabels assurance.

Similarly, an OTP newly set up during the same login attempt does not automatically prove the user possessed that factor beforehand. Credential enrollment and recovery workflows are part of the authentication level's meaning.

## 5. Browser Flow Structure Supporting Step-Up

Example for local accounts using password and OTP:

```text
Browser step-up training                         Top-level
├── Cookie                                       Alternative
└── Auth Flow                                    Alternative
    ├── Level 1                                  Conditional
    │   ├── Conditional - Level Of Authentication Required
    │   │   ├── LoA = 1
    │   │   └── Max Age = 3600 seconds
    │   └── Username Password Form               Required
    └── Level 2                                  Conditional
        ├── Conditional - Level Of Authentication Required
        │   ├── LoA = 2
        │   └── Max Age = 300 seconds
        └── OTP Form                             Required
```

This is a clearly scoped two-level example, not a full replacement for every Browser flow in a realm with Kerberos, passkeys, organizations, and multiple IdPs.

Key configuration steps:

1. Create a custom Browser flow in the test environment.
2. Create the baseline level branch first, containing the appropriate first-factor mechanism.
3. Create the higher level branch afterward, containing the required additional factor.
4. Set level subflows to Conditional and LoA conditions to Required.
5. Set internal authentication steps to requirements matching intent.
6. Configure Max Age for each level.
7. Bind the flow to Browser binding or an appropriate test client scope.

Keycloak provides guidance on structuring step-up with Cookie, Conditional LoA subflows, and reusing achieved levels. Match exact execution names and UI to the deployed version. [Keycloak step-up authentication guide](https://www.keycloak.org/docs/latest/server_admin/index.html#_step-up-flow).

### 5.1. Order from Lower Level to Higher Level

The first branch must contain the minimum baseline level needed to authenticate the user. Keycloak notes that the first LoA branch runs on the initial authentication when the user holds no level yet, so order is not merely visual presentation.

Putting the higher-level branch first can force users into the strong level on every initial login, even when desired behavior only requires the basic level.

### 5.2. Do Not Replace LoA Conditions with "User Configured OTP"

The two conditions serve two different questions:

```text
Conditional LoA: do the current request and achieved level require this step?
User Configured: does the user already have the related credential?
```

If a strong branch only runs when the user already has OTP, users lacking OTP may bypass it depending on structure. That must not be used to satisfy a mandatory strong-level requirement.

### 5.3. SSO Cookies and Achieved Levels Must Coordinate Properly

In a proper step-up flow, SSO supports reusing existing context within policy limits. A user at LoA 1 requesting LoA 2 still has to fulfill the missing portion.

Do not manually pair Cookie with an ordinary OTP branch and assume the entire level-achievement and per-level age mechanism is established. Use proper step-up logic and inspect the actual emitted ACR.

## 6. Requesting Authentication Level via OIDC

### 6.1. `acr_values` Is a Voluntary Request per OIDC Core

Example:

```text
acr_values=urn:training:acr:strong
```

Per OIDC Core, this parameter requests ACR as a Voluntary Claim. It is not a guarantee that the OP will always deny if the desired level is not met.

Therefore, applications must not treat having sent `acr_values` as proof that the strong level was achieved.

### 6.2. `claims` with Essential ACR

When an operation requires a specific ACR, the request can use:

```json
{
  "id_token": {
    "acr": {
      "essential": true,
      "values": ["urn:training:acr:strong"]
    }
  }
}
```

With an OP supporting the `claims` parameter, specific rules for essential ACR require the value to be satisfied; if unmet, the outcome must be treated as authentication failure. The RP must still validate tokens and inspect returned claims. [OIDC Core, Requesting the acr Claim](https://openid.net/specs/openid-connect-core-1_0.html#acrSemantics).

Do not simultaneously send specific ACR requests via both `acr_values` and `claims` and rely on an assumed precedence order. The integration contract should pick one clear way for that request.

### 6.3. A Multi-Value List Is an Acceptance List

Example:

```json
{
  "id_token": {
    "acr": {
      "essential": true,
      "values": [
        "urn:training:acr:strong",
        "urn:training:acr:basic"
      ]
    }
  }
}
```

This request allows any one of the listed values. It does not mean "always pick the strongest value." If an action only accepts strong, do not include basic as a fallback and then allow the action anyway.

### 6.4. Example Using keycloak-js

The adapter supports the `acr` option to construct the corresponding claim request:

```javascript
await keycloak.login({
  redirectUri: 'https://learn.example.test/auth/step-up/callback',
  acr: {
    essential: true,
    values: ['urn:training:acr:strong']
  }
});
```

This initiates an interactive browser flow. The application must configure a valid redirect URI and let the integration mechanism handle state, nonce, PKCE, and code exchange as designed.

The `acr`, `acrValues`, and `maxAge` options serve distinct purposes; JavaScript option names are no reason to mix conflicting ACR requests. [Keycloak JavaScript adapter documentation](https://www.keycloak.org/securing-apps/javascript-adapter).

## 7. Authentication Level and Freshness Are Two Separate Dimensions

A token may describe a strong level while the associated authentication event occurred long ago. Conversely, a user may have just entered a password without meeting the method required by the strong policy.

Distinguish these timestamps and settings:

| Property / Setting | Role |
| --- | --- |
| `acr` | Asserted authentication context class |
| `auth_time` | Time of user authentication per semantics provided by OP |
| `iat` | Time the token was issued |
| `exp` | Token acceptance expiration time |
| `max_age` in OIDC request | Maximum age of the authentication event for that request |
| Max Age on LoA condition | Duration a level remains reusable in Keycloak step-up logic |

Do not use `iat` in place of `auth_time`: a freshly refreshed token can have a new `iat` without a new credential entry.

### 7.1. Max Age on LoA

In the example, LoA 2 has a Max Age of 300 seconds. When a new authentication request requires this level, Keycloak checks whether that level is still fresh enough to reuse or must be re-prompted.

Setting Max Age to 0 means that level applies only to the current authentication attempt and is not reused for subsequent SSO authentication requests under this mechanism.

**This setting does not turn every API request into an OTP prompt for the user.** It governs authentication processing, not a per-transaction counter at the API.

### 7.2. `max_age` in OIDC Requests

An application can request a sufficiently recent authentication event using `max_age`. In `keycloak-js`, the corresponding option is `maxAge`.

If requesting both a strong level and a time limit simultaneously, test precisely which steps are re-prompted. Do not assume `max_age=300` re-prompts only OTP while keeping every other factor unchanged.

`prompt=login` demands re-authentication; it does not define a strong ACR level itself. To control both dimensions, design both level and freshness.

### 7.3. Do Not Infer OTP Timing from Every `auth_time`

OIDC `auth_time` represents when the user authenticated; it is not automatically a separate timestamp per factor across all flows. Keycloak also tracks per-LoA age state internally to orchestrate flows.

If an API needs proof that "the strong factor was executed within the last 300 seconds," verify the contract for the timestamp or state the API relies on. If `auth_time` in the current model does not accurately represent the measured event, use a suitable trusted mechanism, such as backend-managed step-up context or a claim with designed and verified semantics.

Do not default to assigning the current time when a freshness claim is missing.

### 7.4. Max Age Does Not Rewrite Issued Tokens

LoA reuse timeout expiring in Keycloak does not mean already-issued access tokens immediately alter claims or get revoked. An API checking only `acr=strong` and `exp` may accept that token longer than the intended step-up window.

API policies must evaluate freshness according to the designed contract, token lifetimes, or server-side step-up context. These layers must work together instead of relying on a single Max Age box in the Admin Console.

## 8. Step-Up Flow from Application to API

```mermaid
sequenceDiagram
    actor U as User
    participant RP as Application
    participant API as Protected API
    participant KC as Keycloak
    U->>RP: Select export data
    RP->>API: Send request with current access token
    API->>API: Check permissions and authentication context
    API-->>RP: Require strong level or fresher authentication
    RP->>RP: Save step-up transaction and pending action
    RP->>KC: Authorization request demanding appropriate ACR
    KC-->>U: Prompt for missing authentication part
    U->>KC: Complete required credential
    KC-->>RP: Authorization response
    RP->>RP: Validate transaction, token, and ACR
    RP->>API: Resend action with policy-compliant context
    API->>API: Re-verify all conditions before execution
    API-->>RP: Result
```

The API is where resources are protected. A hidden UI button is insufficient: users or another client can still invoke the endpoint directly.

### 8.1. Challenges per RFC 9470

If both client and API support it, the API can signal a step-up requirement following the OAuth 2.0 Step Up Authentication Challenge Protocol:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="insufficient_user_authentication", acr_values="urn:training:acr:strong", max_age="300"
Cache-Control: no-store
```

The illustrative header requests both context and freshness. This RFC describes how the API issues challenges and how the client builds the subsequent authorization request. It does not automatically install validation policies for every API using Keycloak. [RFC 9470](https://www.rfc-editor.org/rfc/rfc9470.html).

The application must bound step-up retry loops. If the user cancels or the requested ACR cannot be satisfied, do not redirect infinitely and do not downgrade policy to complete the action.

### 8.2. Do Not Blindly Trust Challenges to Select Issuer

Challenge details help choose parameters within a known contract. They must not allow an arbitrary API response to swap the application's issuer, client, or redirect URI. Those trust anchors must still come from configuration.

## 9. Verifying Results at the RP and API

### 9.1. RP Validates the ID Token After Authorization

After completing the OIDC flow, the RP must use an appropriate library to validate the token and bindings such as issuer, audience, expiration, nonce, and related state/PKCE transaction.

Only then should it check ACR against the saved action's policy. Do not merely decode a JWT in the browser and trust its payload.

Verify that the identity after step-up is still the user authorized to perform the pending action. If the user switched accounts during authentication, the application must not silently continue the original account's operation.

### 9.2. API Validates Access Token or Its Trusted Context

The API uses an appropriate access token; do not use an ID Token as a bearer credential for resources just because the ID Token carries `acr`.

If the API requires ACR or freshness claims, ensure they are provided in the access token/introspection or passed through a designed trusted backend mechanism. `claims.id_token.acr` is not a universal directive forcing every token meant for every API to carry the same claim set.

Pseudocode:

```text
authorizeSensitiveOperation(request):
    tokenContext = validateAccessTokenForThisApi(request)
    requirePermission(tokenContext, request.target, request.operation)

    policy = policyFor(request.operation)
    requireTrustedIssuer(tokenContext.issuer)
    requireAcceptedAcr(tokenContext.acr, policy.acceptedAcrs)
    requireFreshAuthenticationIfNeeded(tokenContext, policy)

    requireOperationStillMatchesApprovedContext(request)
    executeOperationAccordingToBusinessRules(request)
```

These functions express policy conditions, not built-in Keycloak APIs. If a mandatory claim is missing, unknown, or lacks trusted semantics, treat it per deny/challenge policy rather than defaulting to pass.

### 9.3. Policy Must Rely on Issuer and ACR Meaning

Example API-specific policy:

```json
{
  "operation": "EXPORT_LEARNER_RESULTS",
  "trustedIssuer": "https://sso.example.test/realms/training",
  "acceptedAcrs": ["urn:training:acr:strong"],
  "freshAuthenticationRequired": true
}
```

This is a business configuration example, not a Keycloak import format. Freshness calculation must follow the system's concrete data contract.

Do not accept the same `strong` string from another issuer merely because the name matches.

## 10. Binding Step-Up to the Pending Action

The application should store a time-limited step-up transaction linked to:

```text
User and application session
Action to execute
Target resource
Required ACR/freshness policy
Correlation value for the authentication redirect
Expiration and consumed state
```

After the callback, do not take an arbitrary URL or target from query parameters and execute it with elevated privileges. Use the application-controlled transaction record and re-check current permissions.

If the sensitive operation has mutable parameters, re-verify the payload before committing. One step-up for exporting class A results does not implicitly approve exporting every other class.

For operations with side effects, handle resubmissions, idempotency, and appropriate business confirmation. Setting Max Age to 0 does not automatically turn an access token into a single-use token.

## 11. Refresh Tokens Do Not Replace New Interactive Steps

Refreshing requests a new token from the existing context. It does not generate a new user OTP entry or passkey tap to satisfy an elevated level request.

Do not loop refresh calls trying to turn a basic token into strong without completing step-up. Also, do not assume every token after refresh always retains ACR or always automatically reflects LoA aging the same way across all configurations.

Inspect actual tokens after refresh, continue enforcing policies at the API, and initiate an interactive authorization request when conditions are needed that refresh cannot supply.

Existing old tokens and other tabs also require consideration. One tab completing step-up does not automatically turn stale state in every other tab into strong authentication proof for all actions.

## 12. SSO, Multiple Clients, and Federated IdPs

### 12.1. LoA Meaning Must Be Consistent Within the Realm

If client A allows reaching LoA 2 via a weaker path than client B's policy, B reusing level 2 from the SSO session can create security discrepancies.

Administrators must manage numeric levels as a shared contract rather than redefining meanings per flow without considering SSO. Client-specific configurations should only be used when the organization understands how they interact with levels achieved in the session.

### 12.2. IdP Login Does Not Automatically Inherit All Form Steps

A Browser flow redirecting to an IdP has its own broker processing path. If an additional factor is required after the IdP, design a post broker flow or suitable flow selection mechanism and verify the final recorded level.

Do not trust an upstream claim merely because its name resembles an internal ACR. Trust agreements, mappings, and verification of appropriate values/methods are required.

### 12.3. Stronger Methods Are More Than Factor Count

If the business requires phishing resistance, password plus OTP does not automatically meet that goal. Choose appropriate methods and configure WebAuthn/passkey policies or other mechanisms capable of providing the needed properties.

In this lesson, the label `strong` carries only the declared illustrative meaning; it does not represent a formal certification or all properties of every MFA method.

### 12.4. SAML Uses Its Own Context Messages

SAML has AuthnContext, RequestedAuthnContext, and re-authentication requests per its protocol. Do not append `acr_values` to a SAML request expecting identical effect.

If implementing step-up for SAML with Keycloak, verify version support, enabled features, and mapping of context URIs to LoA. Consistent level policies and outcome verification must still be maintained at the service provider.

## 13. Common Mistakes Leading to False Assurance

| Mistake | Why It Fails the Goal |
| --- | --- |
| Sending only `acr_values` and assuming level is achieved | It is a voluntary request; outcome must be checked |
| Including basic in essential ACR list for strong-only actions | Allows a lower value to become a valid outcome |
| Only hiding the UI button | Endpoint can still be called directly |
| Setting `acr=strong` statically via a mapper | Label does not reflect mechanisms actually executed |
| Using `iat` to measure most recent OTP entry | Token could be freshly re-issued without new interaction |
| Setting LoA Max Age 300 then skipping all API freshness checks | Issued tokens are not rewritten when the reuse window closes |
| Assuming LoA 2 means the same across all custom flows | Can cross-reuse mismatched levels via SSO |
| Using ID Token to call APIs | Confuses token purpose and intended audience |
| Prompting OTP if configured, skipping if absent despite strong requirement | Credential condition does not replace level achievement condition |
| Downgrading requirement when user cancels step-up | Removes protection condition from the action |
| Refreshing repeatedly to raise ACR | Cannot create a new interactive factor |

Request parameters passing through the browser can be modified. Mechanisms like PAR or request objects can help protect requests depending on deployment capabilities, yet the RP/API must still validate outcomes and enforce its own policy.

## 14. Test Matrix

| Case | Initial State and Request | Outcome to Verify |
| --- | --- | --- |
| A | No session, requests basic | Completes baseline per flow, ACR matches contract |
| B | No session, requests strong essential | Completes required steps; no path bypasses strong level |
| C | Valid basic exists, requests strong | Prompts only missing part and emits right context |
| D | Strong exists and is still fresh | Reuses or re-prompts per configured setting |
| E | Strong exceeds LoA Max Age | Re-prompts appropriate level on new auth start |
| F | LoA Max Age is 0 | Not reused for subsequent SSO auth requests |
| G | Non-existent ACR, essential true | Does not issue result treated as satisfying strong policy |
| H | ACR requested only via `acr_values` | RP detects lower/missing result and blocks action |
| I | User has no OTP | Setup/deny behavior matches policy, not confused with prior possession |
| J | Tamper or drop ACR request in URL | API still protects action with server policy |
| K | Strong token issued but past API freshness window | API denies/challenges per freshness contract |
| L | Refresh basic token | Never implicitly bypasses strong policy |
| M | Two clients with different flows but same LoA | No inconsistency in reused level meaning |
| N | User cancels or switches account during step-up | Pending action not executed under wrong identity |
| O | Login via IdP | Mapping and extra steps satisfy final expected ACR |

During testing, inspect screens, tokens, and API decisions together. Seeing OTP once does not prove claims and resource controls are sound; a token bearing a strong claim is also insufficient if the flow assigned the level improperly.

## 15. Complete Lab Exercise

In a test realm:

1. Define two internal ACRs and map them to LoA 1 and 2.
2. Prepare a user with password and OTP per test policy.
3. Create a step-up Browser flow ordered from lower to higher level.
4. Set reuse windows for each level and bind to an appropriate test scope.
5. Log in requesting basic and inspect tokens using an appropriate validation tool/library.
6. Initiate an essential strong request from the application.
7. Verify callback, identity, ACR, and the designed freshness policy.
8. Attempt calling a sensitive API with a basic token and a strong-compliant token.
9. Wait past the reuse window or manipulate test time, then retry.
10. Test cancellation, invalid ACR, refresh, and related SSO/IdP paths.

The lab report should record Keycloak version, effective flow/binding, ACR–LoA mapping, timing policies, and API decisions for each case. A complete step-up design must connect three parts: authentication level request, issuer-returned evidence, and enforcement conditions at the protected resource.