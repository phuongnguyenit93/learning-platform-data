# Parameters for Re-Authentication, Assurance Level, and Login Hints

A user having an SSO session does not mean every subsequent action has sufficient recency or assurance level. An application may need re-authentication before changing critical settings, require a higher assurance level when approving a transaction, or suggest the right account and identity provider to reduce confusion.

OIDC and Keycloak offer parameters for these needs. What matters is distinguishing policy requirements from UI hints, and verifying actual verified outcomes rather than assuming that sending a parameter satisfies the policy.

## 1. Lesson Objectives

After this lesson, you will be able to:

- Distinguish `prompt`, `max_age`, `auth_time`, `acr_values`, and login hints.
- Design re-authentication requirements by recency or assurance level.
- Understand the relationship between ACR, AMR, and actual authentication policy.
- Handle silent authentication when the browser or session does not satisfy conditions.
- Use `login_hint`, `kc_idp_hint`, and other hints without turning them into identity proof.
- Bind step-up to the right user and business operation.

This lesson focuses on the Authorization Code Flow of OIDC clients integrating with Keycloak, independent of language or framework. Supported parameters, assurance-level configuration, and limits must be verified on the deployed version.

## 2. Four Distinct Needs

| Need | Example | Mechanism to consider |
|---|---|---|
| Want user to interactively re-authenticate | Before changing sensitive settings | `prompt=login` with auth policy and result verification |
| Want authentication recent enough | Accept auth within recent minutes | `max_age` and `auth_time` verification |
| Want appropriate assurance level | Require a defined level with MFA | `acr_values`, claim requests when supported, and assurance-level config |
| Want to reduce account/IdP selection friction | Pre-fill username or select broker | `login_hint`, `kc_idp_hint`, and corresponding hints |

A hint for the right account does not guarantee fresh authentication. Fresh authentication does not automatically guarantee MFA. Having MFA does not automatically grant business approval rights.

Describe the policy before selecting parameters.

## 3. Prompt: Controlling Interaction Requirements

`prompt` lets the client express its preference regarding interaction at the authorization endpoint per OIDC. Common values include `login`, `none`, `consent`, and `select_account`, with support levels to be verified on the actual deployment.

| Value | General protocol meaning | Do not infer |
|---|---|---|
| `login` | Request re-authentication instead of relying normally on existing session | Always asks for password, always has MFA, or always picks the exact previous user |
| `none` | Show no user interaction | Permitted to bypass unmet conditions |
| `consent` | Request consent handling per supported context | User is automatically granted business permissions |
| `select_account` | Request account-selection experience when supported | Proves the final account has the same subject as the initial app session |

Do not combine `none` with prompt values requiring interaction. If a combination is invalid or unsupported, handle the protocol error instead of relaxing policy.

### Prompt login does not mean asking for a password

Keycloak may use other methods such as OTP, passkey, or broker depending on configuration. The goal is re-authentication per policy, not necessarily a single form type.

If authentication delegates to an external IdP, how the request is enforced or forwarded also depends on the integration. Do not assume `prompt=login` at Keycloak always forces an external provider to ask for a password again without testing the broker path.

## 4. Max Age: Requiring Authentication Recency

`max_age` expresses the maximum age of the user authentication the client will accept, in seconds under OIDC.

Example:

```text
max_age=300
```

means the client requires a suitable authentication no older than roughly 300 seconds per protocol conditions. If unmet, the provider must re-authenticate or return an error appropriate to the context.

`max_age=0` expresses a requirement for fresh authentication per OIDC rules. Do not look solely at the UI to conclude the requirement was satisfied.

### Auth time is the data to verify

When using `max_age`, the client must check the `auth_time` claim in the ID token per protocol requirements. This value represents the authentication timestamp as a NumericDate, i.e., numeric seconds per JWT/OIDC convention.

Verification model:

```text
Token is verified
AND auth_time is present per request contract
AND current time - auth_time is within allowed limit
AND clock skew is reasonably bounded
```

The OIDC library should perform the appropriate steps. Do not take an `auth_time` from an unverified payload to allow a sensitive action.

### Iat does not replace auth time

A token may have just been issued from an older SSO session:

```text
Authentication time: 08:00
New token issued:    10:00
```

An `iat` near 10:00 does not prove the user just authenticated at 10:00. Misusing token issuance time as authentication recency can make policy appear satisfied after every token refresh.

## 5. ACR: Assurance Level by Defined Contract

ACR stands for Authentication Context Class Reference. The `acr` claim and `acr_values` parameter describe an authentication context class using values agreed upon by the parties.

For example, an organization may define:

```text
urn:company:acr:basic
urn:company:acr:mfa
```

These are illustrative organization-defined identifiers. Having `mfa` in the name does not create MFA on its own and does not mean every product interprets it identically.

Linked configuration and documentation are required:

```text
ACR value
  -> policy or assurance level
  -> actual conditions that must be completed
  -> accepted duration and scope
```

### Acr values is a request, not proof

A client can send:

```text
acr_values=urn:company:acr:mfa
```

or a list of values per supported syntax. However, never set `mfaSatisfied=true` in the session just because the URL had that parameter.

You must check the verified `acr` result and the policy the issuer actually applied. A preference-style request or one not fully supported by deployment does not guarantee the desired level was met.

If using essential claim requests per OIDC and Keycloak capabilities, still verify the outcome and rejection behavior when unmet. Do not treat JSON in the `claims` parameter as a substitute for server-side assurance-level configuration.

## 6. Configuring Assurance Levels in Keycloak

Keycloak provides mechanisms supporting assurance-level models and step-up depending on version, flow configuration, and client policies.

Before letting clients request an ACR, define:

- Which ACR values are accepted.
- Which assurance levels they map to if the deployment uses that mapping mechanism.
- Which flows execute the corresponding steps.
- How users lacking required credentials are handled.
- How long the assurance level holds and when it must be re-performed.
- Which clients are allowed to request it or have a minimum level.
- Which results are emitted into ID tokens or access tokens per mappers and token profiles.

Do not emit a hardcoded `acr` claim via a mapper and treat it as proof the user completed those steps.

### Assurance level is not business permission

A user completing an MFA level is not automatically allowed to approve invoices. They still need roles, tenant membership, and resource conditions.

A policy may require:

```text
Right user and business session
AND sufficient approval permissions
AND assurance level meets contract
AND authentication recency within limit
AND invoice within permitted scope
```

ACR satisfies one term of that expression, not all the rest.

## 7. AMR Differs from ACR

AMR stands for Authentication Methods References, typically used to describe the authentication methods used when the deployment provides the corresponding claim.

| Concept | Question |
|---|---|
| ACR | Which authentication context class does the result belong to per contract? |
| AMR | Which methods are reported as having been used? |
| Auth time | When was authentication reported to have occurred? |
| Role/permission | Which actions is the user allowed to perform? |

Do not assume Keycloak always emits `amr` in every token or version. Configure and verify the claim source if the application depends on it.

Also do not just count AMR elements and infer an assurance level. Two values do not automatically equal two independent factors; their meaning must be agreed upon and properly enforced at the authentication source.

Applications should prefer a clear assurance-level contract rather than inferring meaning from inconsistently defined method names.

## 8. Requesting an Essential ACR Claim When Necessary

An OIDC request can use the `claims` parameter depending on server and client capabilities. Conceptual example:

```json
{
  "id_token": {
    "acr": {
      "essential": true,
      "values": ["urn:company:acr:mfa"]
    }
  }
}
```

This JSON must be encoded properly in the request, and the deployment must support the corresponding semantics. It does not create a new ACR value or bind that value to a flow on its own.

Before using it in sensitive policies, test cases where:

- The user can satisfy the required level.
- The user does not yet have the required method.
- The ACR value is unconfigured.
- The user cancels the authentication step.
- The server cannot complete without interaction.

The client must block business continuation if the result fails the contract. Do not check only whether the final HTTP redirect reached the callback successfully.

## 9. Prompt None and Silent Authentication

`prompt=none` requests processing without showing interaction. It can be useful when a client wants to check an existing session under suitable conditions.

If it cannot complete without login, account selection, consent, or other interaction, the server returns an error per context instead of dropping conditions.

Error names like `login_required`, `interaction_required`, or related errors may appear per protocol and deployment. The client must use an SDK or handle per contract, not treat every error as a lost account.

### Do not loop endlessly in the background

If browser environments block cookies in third-party contexts or iframes, silent authentication can fail even if the user has an SSO session in another context.

Do not resolve this by lowering authentication requirements or polling the authorization endpoint continuously. Transition to a supported interactive experience when needed, keep transaction data fresh, and inform appropriately.

`prompt=none` paired with a high level or recency that the current session does not satisfy can lead to an error. That can be the right outcome of the policy.

## 10. Login Hint: Input Assistance, Not Identity Proof

`login_hint` provides a hint about the user the client wants to log in, such as a username or identifier supported by the deployment.

Example:

```text
login_hint=employee-42
```

A hint can help pre-fill or guide the experience. It does not replace passwords, passkeys, MFA, or verifying the OIDC result.

The final user may still turn out to be a different account per flow and allowed choices. The application must use the verified result to know who logged in.

### Do not put sensitive data in hints

Authorization parameters can appear in URLs, logs, or observability systems. Do not use login hints to pass passwords, tokens, or unnecessary profile data.

If a hint is an email or employee ID, weigh necessity and disclosure scope. Only pass data needed for the real UX.

## 11. Kc Idp Hint: Suggesting a Broker Login Route

`kc_idp_hint` is a Keycloak-specific parameter commonly used to suggest a configured identity provider via the appropriate alias.

Example:

```text
kc_idp_hint=workforce-idp
```

It can route the user to the desired login path per flow and configuration. Yet an alias in the request does not prove the final authentication source or achieved assurance level.

Check:

- Whether the alias is in the list permitted by the app and realm.
- Whether the flow actually executes that route as intended.
- Whether the external IdP session is reused or must re-authenticate under some policy.
- Which attributes or assurance levels are trusted from that source.
- Where the app checks required proof in the result if business logic demands a specific source.

Do not let callers arbitrarily choose a less-trusted source to satisfy a business action requiring an internal source, unless that is an explicitly designed policy.

The issuer of the Keycloak token the app receives still needs proper verification. A broker hint does not replace issuer verification or automatically establish a new trust source.

## 12. Other Hints and Their Limits

OIDC integrations may use parameters like `ui_locales` or `id_token_hint` per purpose and support.

- `ui_locales` suggests interface language; it does not alter authentication policy.
- `id_token_hint` supplies protocol context at appropriate endpoints and flows; it is not a way to skip verifying the application session.

Do not confuse `id_token_hint` in an authentication request with how it is used in logout mechanisms. Endpoints and handling conditions differ.

ID tokens are sensitive data needing protection. Do not put tokens into URLs or logs arbitrarily outside what the library and protocol genuinely require.

All parameters must come only from configuration or validated input. Do not build a proxy taking any caller query parameters and forwarding them verbatim to the authorization endpoint using a highly trusted client.

## 13. Example Re-Authentication Request for a Sensitive Operation

Suppose an application requires the user to have an agreed MFA level and authentication within 5 minutes to approve a transaction.

Conceptual request:

```text
response_type=code
client_id=finance-portal
redirect_uri=https://finance.example.internal/oidc/callback
scope=openid
state=<new-transaction-binding-value>
nonce=<new-nonce>
code_challenge=<transaction-challenge>
code_challenge_method=S256
max_age=300
acr_values=urn:company:acr:mfa
```

Parameters must be properly encoded by the library. The example does not claim merely sending `acr_values` makes every realm run MFA; Keycloak must have matching policy and the client must check the result.

If business rules require actively forcing re-authentication rather than accepting a sufficiently recent prior auth, consider `prompt=login` with a suitable verification contract. Do not stack every parameter as a magic recipe without knowing what condition each serves.

### Application-side transaction data

```text
Issuer and subject of the user performing the business action
Transaction or resource to approve
Expected assurance level
Recency limit
State, nonce, and PKCE for the new request
Expiration and single-use processing status
```

The callback must belong to the right transaction and right browser. Never elevate privileges solely from a caller-supplied `mfa=success` query parameter.

## 14. Step-Up Must Be Bound to the Right User

During re-authentication, the user might switch accounts, or the flow might permit selecting another account.

If the application is approving a transaction under identity A but the new result is B, never attach B's proof to business session A.

Define a clear policy:

```text
Same expected issuer and subject
  -> can proceed with step-up if other conditions pass

Different identity
  -> reject step-up for the old transaction
  -> or run a separate intentional account-switch workflow
```

`login_hint` is not proof guaranteeing the same person. It only assists UX.

Likewise, do not treat matching emails as meaning two different subjects are the same account without an authoritative linking process.

## 15. Step-Up Must Be Bound to Time and Action

Do not store a flag:

```text
session.mfa = true
```

and reuse it indefinitely for all session actions.

Store or derive from verified proof:

- Which level was met per contract.
- For which subject.
- Relevant authentication timestamp.
- How long the proof remains usable per policy.
- Which transaction or action scope the proof applies to, if needed.

A high-value action may need a fresh request or tighter window. The assurance level at Keycloak and how the application honors it over time must align.

### Do not confuse re-authentication with transaction-content confirmation

Logging in again proves a condition about the user and authentication context. It does not prove the user read and agreed to a specific amount, recipient, or resource.

If transaction confirmation is needed, implement a process binding the content and decision properly. Do not substitute a generic MFA check for all business-approval evidence.

## 16. Where Do APIs Check Assurance Level?

ID tokens serve the OIDC client. If an API must check level or recency itself, an access token contract or trusted delegation mechanism must provide appropriate evidence.

Do not pass ID tokens to APIs as access tokens just because they carry `acr` or `auth_time`.

Questions to resolve:

```text
Does the API receive level and recency claims in the access token?
Does the claim issuer reflect real policy?
Is the audience right for the API?
Under what contract does the API compare timestamps and levels?
When proof is missing or stale, how does the API respond so the client steps up?
```

If a gateway or intermediate backend decides on its behalf, clear trust boundaries and anti-spoofing mechanisms are required. A header from a browser saying `acr=mfa` is not evidence.

Roles must still be checked independently. High assurance level does not make a user an administrator or open another tenant's scope.

## 17. Refresh and Authentication Recency

Refreshing an access token is not equivalent to the user just re-authenticating. The new token may carry a new issuance timestamp while its authentication context originates from the earlier session.

Therefore:

- Do not use a new `iat` to extend authentication recency indefinitely.
- Do not reset the authentication time in the application session on every refresh.
- Check `auth_time`, ACR, or corresponding proof per the active token profile.
- When policy is no longer met, initiate a suitable authentication transaction instead of just refreshing again.

Already-issued tokens also do not change automatically when assurance-level configurations or mappers change. Privilege reduction or incident response must consider tokens, sessions, and enforcement points via real mechanisms.

## 18. Error Handling and Availability

Scenarios to treat as expected possible outcomes:

- User cancels re-authentication.
- User lacks a method to meet the required level.
- Session is not recent enough and `prompt=none` disallows interaction.
- ACR is unconfigured or unsupported.
- Broker does not enforce the request as expected.
- Cookies or iframe context prevent silent authentication.
- Callback expires or fails state/nonce checks.

Do not auto-downgrade requirements just because a high level failed. The application may return the user to regular actions, restart the transaction, or direct to support per workflow, but sensitive operations must preserve required conditions.

Avoid redirect loops: if results repeatedly fail the level, stop cleanly and report an appropriate error instead of prompting login endlessly.

## 19. Verification Matrix

| Case | What to verify |
|---|---|
| Old session and short `max_age` | Do not treat new token as fresh auth solely from `iat` |
| `max_age` requested | `auth_time` present and verified per contract |
| `prompt=login` | Re-auth policy actually runs, including relevant broker paths |
| `prompt=none`, eligible | Completes non-interactively as supported |
| `prompt=none`, interaction needed | Returns appropriate error, does not drop conditions |
| Configured ACR, user qualifies | Result reflects exact level |
| ACR cannot be satisfied | Business action not allowed at lower out-of-policy level |
| User switches accounts during step-up | Another user's proof is not attached to old transaction |
| Wrong or altered login hint | Final identity relies on verified result |
| IdP hint points to disallowed source | Does not open out-of-contract trust path |
| Access token missing API-required proof | API rejects or requests step-up per contract |
| Refresh after an interval | Does not automatically extend authentication recency |
| Two tabs or two sensitive operations | Proofs and callbacks bound to the right transactions |
| Old tokens after policy change | Understand remaining acceptance window and scope |

Use test environments and test accounts. Evaluate Keycloak, linked IdPs if any, the client, and the enforcing API. An OTP screen appearing is not enough to prove all binding and verification steps are right.

## 20. Observability and Configuration Governance

For a sensitive request, operational evidence should show:

```text
Client and business policy
Requested level and recency limit
Whether verified result satisfied it
Failure stage if rejected
Transaction correlation ID
```

Do not log full tokens, nonces, codes, credentials, or login hints containing personal data unnecessarily. Avoid storing complete authorization URLs since they can hold sensitive info.

Every ACR value and recency policy needs an owner. Modifying flows, mappers, broker config, or level mappings must be reviewed with dependent clients.

Do not keep an old ACR claim around just because an app has not updated if it no longer reflects authentication reality. Maintain a clear contract migration plan.

## 21. Common Mistakes

| Mistake | Correction |
|---|---|
| `prompt=login` always means password plus MFA | Check actual policy and verified result |
| Token with recent `iat` means fresh enough auth | Use `auth_time` or right contract evidence |
| Sending `acr_values` achieves the level | Check server config and verified claim |
| ACR name with `mfa` carries universal meaning | Define levels and enforcement conditions clearly |
| Counting AMR reveals assurance level | Use a contract for methods and context |
| `login_hint` locks the final user | Compare verified identity when same subject is required |
| `kc_idp_hint` proves a trusted source | Check routing, policy, and result evidence |
| `prompt=none` failure leads to dropping MFA | Switch to suitable interaction while keeping policy |
| One step-up lasts forever | Bind to recency, subject, and operation scope |
| ID token has `acr` so use it to call APIs | Design access tokens or trust channels properly for APIs |

## 22. Self-Assessment Questions

1. How do `prompt=login`, `max_age`, and ACR address three different needs?
2. Why does `iat` not replace `auth_time` when checking recency?
3. What configurations and policies must an ACR value be linked to?
4. Does AMR let you infer assurance level solely by counting elements?
5. When `prompt=none` cannot be satisfied, how should the application handle it?
6. Does `login_hint` prevent the user from switching to another account?
7. When step-up returns a different subject than the initial business session, what policy applies?
8. Why is one MFA check not necessarily proof of approving a transaction's contents?
9. Through which token types or trust boundaries should an API receive assurance-level proof?
10. Does refreshing a token automatically extend the recency of the authentication event?

Authentication parameters help applications express requirements and improve UX, yet the proof lies in verified results paired with real policy at the source. Separate recency, assurance level, identity, and business permissions; bind every request to the right transaction, and allow continuation only when all required conditions are met.