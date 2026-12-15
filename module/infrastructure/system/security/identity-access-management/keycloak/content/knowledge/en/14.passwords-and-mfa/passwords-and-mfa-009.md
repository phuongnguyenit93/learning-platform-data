# Conditional MFA and step-up authentication

Not every action in a system needs the same level of authentication. A user may browse course catalogs with a standard session, yet when exporting personal data, changing recovery methods, or performing administrative tasks, the system requires stronger or fresher evidence.

**Conditional MFA** decides when to require additional factors. **Step-up authentication** elevates an active session or request to an authentication level appropriate for the resource and upcoming action.

The two mechanisms can work together, but they are not identical. A conditional OTP group in a flow does not automatically establish a contract telling an API what level the user achieved. Conversely, adding an authentication-level request parameter does not protect an API if the API still accepts tokens that do not meet those conditions.

This lesson explains how to design both the policy and the enforcement path in Keycloak, applicable to applications in any language and appropriate integration protocols.

## 1. Separating trigger conditions, proof, and access decisions

A complete design must answer three questions:

| Question | Example |
|---|---|
| When is step-up needed? | User exports school-wide transcripts |
| What proof satisfies it? | Password and issued OTP, or another method per agreed profile |
| Who rejects if unmet? | Backend/API of the export feature |

If conditions exist only in the UI, direct callers can bypass them. If only the API rejects without the client knowing how to initiate step-up authentication, legitimate users have no clear path to proceed.

Example policy used in this lesson:

```text
View courses: accept basic authentication context.
Export sensitive data: require fresh elevated authentication context.
Change MFA factor: require dedicated re-authentication policy for credential operations.
Insufficient proof: block action; may initiate step-up.
```

This is an illustrative policy. Level names, accepted methods, and lifetimes must be defined by the organization based on risk and deployment capabilities.

## 2. Conditional MFA is a gate applying a group of steps

Within an authentication flow, a Conditional subflow can evaluate conditions to decide whether a group of steps applies. Signals may relate to roles, user attributes, configured credentials, or supported context.

Conceptual example:

```text
Interactive Login
├── First-factor authentication             REQUIRED
└── Extra Factor for Operators              CONDITIONAL
    ├── Operator role condition             REQUIRED
    └── Second-factor authentication        REQUIRED
```

This tree states that the second-factor group applies when the condition holds. It does not say users lacking the role are barred from logging in. A misconfigured condition can cause the entire group to be skipped.

Similarly, `Condition - User Configured` can create "prompt for a factor if the user already configured one." That differs from "anyone lacking a factor must be rejected or finish onboarding."

Keycloak documentation describes conditional flows and illustrates that a conditional 2FA group may not execute when no suitable credential exists. [Conditional flows in Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

### Conditions are not authentication proof

The `operator` role determines whether to prompt further; it does not prove the user possesses a second factor. Likewise, an attribute `mfa_required=true` is policy control data, not evidence that MFA completed.

Therefore, separate decision inputs from the authentication outcome issued by the identity provider after obligations are satisfied.

## 3. Use only signals with trustworthy sources

A condition provides security value only if users cannot arbitrarily alter it to dodge challenges.

| Signal | What to control |
|---|---|
| Role or group | Who assigns, inherits, and maps from external sources? |
| User attribute | Can users self-edit values to skip MFA? |
| Client and scope | Which client can request, which scopes are granted, and who checks? |
| Network address | Does traffic traverse trusted proxies and are headers handled properly? |
| Device info | Is there verified proof or only a browser-reported string? |
| Risk context | Who computes it, protects integrity, and decides when unavailable? |

Never treat `User-Agent` or a JavaScript flag as trustworthy device proof. Nor should you trust a "skip OTP" header if callers can send that header directly to the system.

If profile attributes trigger or bypass MFA, inspect edit permissions in User Profile and all account-update paths. A policy that looks sound on a diagram can fail if users can set `skip_mfa=true` via another API.

Keycloak provides specific conditions and extension points, but do not assume every realm ships with a full risk-scoring engine. Conditions based on device posture, behavior, or external telemetry require explicit data sources and supported mechanisms.

## 4. Step-up resolves new requirements for an existing session

Being logged in does not mean every subsequent action satisfies requirements. Step-up typically starts when a resource or action demands a different authentication context than the current one.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Application
    participant A as Sensitive API
    participant K as Keycloak
    U->>C: Request data export
    C->>A: Send request with current token
    A->>A: Verify permissions and authentication context
    A-->>C: Insufficient conditions; step-up required
    C-->>U: Redirect to step-up authentication request
    U->>K: Request required level/context
    K-->>U: Additional challenge if still missing
    U->>K: Complete proof
    K-->>C: Protocol outcome and new token if valid
    C->>A: Retry request with qualifying result
    A->>A: Re-check permissions, level, and recency
    A-->>C: Execute action if all conditions pass
```

The flow has two API decision points: before and after step-up. The API must never trust a client claim like "MFA done" without verifying trustworthy proof.

A session may need only an added OTP if the first factor remains acceptable under policy. In other cases, partial or full re-authentication is required because prior state is too old.

## 5. Distinguishing ACR, LoA, AMR, and authentication time

| Concept | Meaning |
|---|---|
| ACR | Reference to an authentication class/context under the system's contract |
| LoA in Keycloak | Numeric level value used inside Keycloak's conditional and mapping mechanics |
| AMR | References to authentication methods performed per issuance config |
| `auth_time` | Authentication timestamp represented per profile and protocol output |
| `iat` | Token issuance time; not equivalent to fresh interactive authentication |

In Keycloak, ACR values can map to LoA to drive flows. Administrators must keep mapping semantics consistent across clients and login paths. [Keycloak ACR and step-up](https://www.keycloak.org/docs/latest/server_admin/index.html).

Example internal contract:

| Illustrative ACR | Internal LoA | Organization-defined meaning |
|---|---:|---|
| `urn:academy:basic` | 1 | Basic authentication per agreed flow |
| `urn:academy:elevated` | 2 | Required additional proof for elevated context |

Strings and numbers in this table are examples. Internal LoA 2 does not automatically equal NIST AAL2 or any formal regulatory/certification level. Nor is there a universal rule that a "higher-looking" ACR string always means stronger assurance across organizations.

AMR helps describe methods when configured appropriately, but applications should not infer assurance simply by counting AMR array elements. Two methods could belong to the same factor type or fail to meet action requirements.

### Issuing a fresh token does not make authentication fresher

A refreshed token can carry a recent `iat` without the user entering any new factor. Never use `iat` as a clock for "OTP was just verified."

If an API requires a specific factor to be recent, define a contract for timing data or state verification meeting that requirement. Likewise, `auth_time` must not be stretched into meaning per-factor timestamps unless the deployment explicitly commits to and tests that behavior.

## 6. Organizing flows by authentication level

A simple intent model:

```text
Level 1 context
  → complete minimum methods for basic authentication

Level 2 context
  → satisfy Level 1
  → complete additional proof per policy
```

Keycloak supports `Conditional - Level Of Authentication` in step-up configurations. The mechanism compares the requested level, previously achieved level, and associated time limits to decide which steps still need to run.

With progressive levels, order and configure steps so higher levels preserve obligations of lower levels. Keycloak documentation notes that LoA conditions fit cumulative models where each level includes prior requirements; when contexts require distinct methods, flow selection by ACR may fit better than forcing everything onto one numeric ladder. [Keycloak step-up level design](https://www.keycloak.org/docs/26.7.0/server_admin/).

### Do not arrange Cookie and OTP arbitrarily

A Cookie execution can allow SSO reuse. Simply placing an OTP Form inside an unreached branch will not enforce higher requirements.

Use supported step-up structures, level mappings, and flow selection mechanisms. Also confirm requests genuinely ask for the required level and returned tokens reflect the right outcome.

Never mix sibling Required and Alternative executions and read them as "try SSO, then add OTP if needed." Requirements and subflow hierarchy must express exact logical relationships.

### Missing credentials need explicit policy

Users lacking a second factor may be routed to enrollment in some configurations. If an elevated context demands a pre-issued credential, do not treat self-enrollment in that exact turn as equivalent proof.

Define separate paths for onboarding, authenticating with existing credentials, and recovering lost factors.

## 7. Requesting ACR via OIDC and validating outcomes

Two behaviors are often confused:

- Standard `acr_values` expresses preferred ACR values requested by the client in priority order.
- An `acr` claim marked Essential inside `claims`, with specific values supported by the provider, expresses a mandatory condition under that mechanism.

OIDC specifies that if a specific essential ACR requirement cannot be met, it must not be treated as a successful authentication for that request. Sending a preference parameter alone and ignoring the returned ACR provides no equivalent guarantee. [ACR requirements in OIDC Core](https://openid.net/specs/openid-connect-core-1_0.html).

Illustrative `claims` fragment:

```json
{
  "id_token": {
    "acr": {
      "essential": true,
      "values": ["urn:academy:elevated"]
    }
  }
}
```

This is only part of the request. OIDC libraries must still create and validate the transaction properly, including redirect URI, state, nonce where used, and PKCE per client/profile.

### ID token is not the access token sent to APIs

The JSON example requests a claim in the ID token. Protected APIs typically receive access tokens, so determine which context info is issued or referenced in access tokens and trusted by APIs.

In Keycloak, check protocol mappers and client scopes related to ACR and claim issuance. Do not assume ID token claims appear identically in access tokens across every client.

Upon receiving results, both client and API must verify actual values against the contract—never treat what the client requested as proof that the system granted it.

## 8. Strength and recency are independent dimensions

A user may have completed MFA hours ago. Depending on the operation, that level may suffice in proof type yet be too stale in age.

Conversely, someone who just re-entered a password has fresh proof yet still lacks the factor variety required for an MFA policy.

| State | What may still be missing |
|---|---|
| Basic level, fresh | Additional proof |
| Elevated level, fresh | May satisfy if permissions and other conditions hold |
| Elevated level, too old | Re-authentication per recency policy |
| Just-refreshed token without new interaction | Must not be treated as fresh user evidence |

Keycloak provides Max Age in authentication-level conditions to bound how long an achieved level remains reusable in matching requests. Distinguish this setting from OIDC request `max_age`, token lifetimes, SSO session lifetimes, and application transaction timeouts.

`prompt=login` requests interactive re-authentication under OIDC; by itself, it does not dictate which factor types must be used. If MFA or a specific method is needed, flow and context policies must still express that requirement.

### Level expiration in Keycloak does not alter old tokens

An already-issued access token retains its previous payload. If an API validates tokens locally, specify how context time bounds are enforced at the API: agreed timing claims, appropriate state checks, short token lifetimes, or another designed mechanism.

Do not assume a level expiring in the Keycloak session immediately mutates ACR inside cached token copies. Verify this end-to-end, especially for operations demanding short recency windows.

## 9. APIs can signal when step-up is needed

RFC 9470 describes how a resource server signals that a token lacks required authentication conditions using error `insufficient_user_authentication`, paired with `acr_values` or `max_age` in the challenge. The client uses that information to initiate a new request, after which the API re-validates. [OAuth Step Up Authentication Challenge Protocol](https://www.rfc-editor.org/rfc/rfc9470.html).

Self-constructed example following this mechanism:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="insufficient_user_authentication", acr_values="urn:academy:elevated", max_age="300"
Cache-Control: no-store
```

Do not assume every adapter or Keycloak-integrated API implements this full RFC automatically. Confirm resource server, client, and identity provider support for your chosen contract.

At the access decision layer, responsibilities can be expressed as:

```text
verify token is valid and intended for this API
verify permission to perform action on target object
verify acceptable authentication context
verify recency per agreed contract
if authentication conditions are missing:
    do not execute action
    return step-up requirement per integration protocol
if all conditions pass:
    execute action per business policy
```

Step-up never grants missing roles or object ownership. A user who passes MFA but lacks export permission must still be denied.

## 10. Protecting the action after the user returns

Completing a stronger authentication context does not prove the user approved every arbitrary transaction the client might send afterward.

For example, a user clicks export for class A, completes step-up, and a client submits an export for the whole school. The API must still validate authorization, parameters, and policy on the actual action.

Applications should manage pending actions appropriately:

- Keep return targets and pending operations within controlled context.
- Do not trust arbitrary redirect URLs or unprotected sensitive state.
- Re-validate parameters and permissions at execution time.
- Prevent duplicate side effects if the callback is reloaded.
- Isolate callbacks across concurrent step-up flows in multiple tabs.

If confirming exact transaction details is required, design a dedicated mechanism for transaction binding. Do not market generic MFA as a cryptographic signature bound to amounts, datasets, or objects that the protocol never bound to the proof.

Low-level tokens already issued do not upgrade themselves into high-level tokens. Clients must use the new context-valid result, while paths still presenting old tokens remain blocked by the API.

## 11. External IdPs and recovery paths

When Keycloak brokers an external IdP, a successful IdP login does not prove that context matches internal MFA standards.

Determine:

- Are context values asserted by the IdP trusted?
- Is that source verified under protocol and trust configuration?
- Does upstream context semantics match internal policy?
- In which flows must Keycloak require supplemental steps post-broker?
- Do claims issued downstream reflect true evidence?

Never assign the highest level to every IdP login merely because federated SSO is used.

Recovery paths must preserve level semantics too. If a fallback carries weaker proof yet issued tokens still receive the normal elevated ACR, APIs lose any way to tell them apart.

Adding new factors, resetting OTP, or using support workflows must follow credential protection policies. Never lower requirements or disable realm-wide conditions just to let one user with a lost device bypass step-up.

## 12. Test matrix to prevent unintended downgrades

| Scenario | What to prove |
|---|---|
| Basic-level user accesses basic features | Works per policy without unnecessary step-up |
| Basic-level token calls sensitive API directly | API rejects even when bypassing UI |
| Step-up from basic level | Satisfies missing obligation and issues right result |
| Elevated level still fresh | Reusable only within permitted scope |
| Elevated level too stale | Triggers appropriate re-authentication |
| Just-refreshed token | Does not use fresh `iat` to fake fresh authentication |
| Unsupported ACR requested | Lower-level result not treated as meeting essential requirement |
| Only preference `acr_values` sent | Client/API still validates returned outcome |
| User lacking factor | Does not skip group or self-enroll against policy |
| Attribute-driven condition | User cannot edit own attribute to skip MFA |
| Another client with different mapping | Same level carries no weaker meaning outside contract |
| External IdP with basic auth only | Not automatically tagged with elevated level |
| Canceled or failed step-up | Sensitive action does not run |
| Old callback or multi-tab race | Does not overwrite result, identity, or pending action |
| Fallback and recovery | Issued level accurately reflects proof used |
| MFA satisfied but lacking permission | Still rejected on authorization |

When measuring recency, use controlled time or sufficiently precise timestamps. Distinguish factor completion time, token issuance time, and API evaluation time.

Test evidence should include sanitized context requests, actual flow traversed, initial credential/SSO state, issued claims, and API decision. Never log raw OTPs, tokens, or secrets.

## 13. Diagnosing gaps in the contract

| Symptom | Questions to check |
|---|---|
| No extra factor prompted | Did the request ask for the right ACR, and does the flow handle that level? |
| API still rejects after MFA prompt | Does the access token hold the expected context and audience? |
| Only UI blocks; direct API calls work | Does the API enforce level and recency checks? |
| User without OTP still succeeds | Is a condition or enrollment creating an unintended path? |
| Refresh resets recency window unintentionally | Was `iat` confused with authentication time? |
| One client needs fewer steps for same level | Are LoA mappings and semantics consistent across clients? |
| Infinite step-up retry loop | Does the client check actual returned level and stop if unachievable? |
| Recovery grants all elevated access | Is the recovery path emitting a stronger context than its proof? |

Conditional MFA applies challenges to the right subjects and contexts. Step-up elevates active requests to the required proof type and recency. For them to protect sensitive operations, Keycloak, clients, and APIs must share an explicit contract covering triggers, authentication obligations, outcome claims, and access decisions.