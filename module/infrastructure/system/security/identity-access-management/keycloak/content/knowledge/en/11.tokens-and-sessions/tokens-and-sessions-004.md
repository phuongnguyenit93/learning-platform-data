# Token Lifespans: Realm Settings vs. Client-Specific Overrides

Token lifespans in Keycloak do not come from a single Access Token Lifespan box alone. The realm provides baseline configuration, clients can define overrides, specific flows may follow distinct rules, and SSO/client sessions impose additional bounds.

A configuration that looks reasonable can still yield unexpected outcomes: a client continues using its own TTL longer than the realm's, refresh stops because the client session expired, or old tokens remain valid after an administrator shortens the lifespan.

The goal of this lesson is to determine **which configuration source applies, which limits are effectively enforced, and how to measure actual lifetimes**, rather than guessing from default values.

## 1. Lifespan Concepts to Distinguish

| Concept | What it limits |
|---|---|
| Access token lifespan | Lifetime of newly issued access tokens per issuance rules |
| ID token lifetime | Validity of OIDC login proof, which may relate to corresponding token issuance settings |
| SSO session idle | Inactivity interval per how Keycloak tracks SSO sessions |
| SSO session maximum | Maximum limit of that SSO session |
| Client session idle | Inactivity interval of a client session per supported configuration |
| Client session maximum | Maximum limit of that client session |
| Offline session limits | Separate lifecycle of offline access when granted |
| Application session | Cookie/session managed directly by the application |
| Recipient leeway/clock skew | Tolerance when verifying timestamps; not a server-signed TTL |

Do not lump everything under "session timeout" and apply a single number for all purposes. Access token expiration, refresh denial, and application cookie expiration are three distinct events.

## 2. The Realm Provides Baseline Configuration

In realm administration, the corresponding Tokens/Sessions sections may contain values such as:

- Access Token Lifespan.
- Access Token Lifespan For Implicit Flow when provided by the version.
- SSO Session Idle and SSO Session Max.
- Default realm-level client session limits.
- Remember Me session limits when used.
- Offline session idle/max and related options.

Tab names and option sets vary by version. Read each field's semantics rather than inferring from UI placement.

Example realm baseline:

```text
Access token lifespan: 5 minutes
SSO session idle: 30 minutes
SSO session max: 8 hours
```

These are illustrative numbers for the lesson, not default recommendations for every system or guarantees of Keycloak defaults.

For a client without an applicable override, new tokens use realm configuration per the corresponding flow and issuance mechanism. Yet session limits can make remaining usable lifetime differ from a simple TTL addition.

## 3. Clients Can Override Certain Configurations

A client with requirements differing from the baseline may have its own configuration, such as Access Token Lifespan or client session limits when supported.

Example:

| Client | Configured access token lifespan | Expected effect |
|---|---|---|
| `portal-web` | Inherits realm | Uses baseline for the corresponding flow |
| `payments-console` | 2 minutes | New access tokens follow shorter override |
| `batch-worker` | 10 minutes | Longer override; requires evaluation and approval |

**Realm defaults do not automatically act as a security ceiling for every client.** If a client is permitted a longer override, lowering the realm TTL will not necessarily shrink that client's TTL.

To uphold an organizational limit, overrides must be governed: edit permissions, approval workflows, configuration audits, and appropriate policy/pipeline controls. Do not assume a profile blocks non-standard TTLs without an executor or control actually enforcing it.

### Inheritance differs from entering an arbitrary special number

The UI or schema may use an inherit state, a blank field, or special values depending on the configuration type. Do not treat `0`, `-1`, and missing fields as identical across every field or version.

To remove an override, use the supported inheritance mechanism and read back the result. Never set a TTL to `0` just to "revert to default" without knowing how that field will be interpreted.

## 4. Hierarchy Model of Access Token Lifespan

For a typical issuance flow, you can use this mental model:

```text
Baseline TTL:
    valid client override if present
    otherwise, realm configuration applicable to the flow

Effective lifetime:
    also constrained by relevant issuance/session/profile limits
```

This is not source code for lifetime calculation across every version and grant. It helps formulate the right questions before measuring tokens.

```mermaid
flowchart TD
    F[Flow and issuance context] --> B[Select baseline TTL config]
    R[Realm config] --> B
    C[Valid client override] --> B
    B --> E[Apply relevant limits]
    S[SSO/client session, profile, and deployment mechanics] --> E
    E --> T[New token with iat/exp and response lifetime]
    T --> V[Consumer verifies time per contract]
```

If a session is approaching a maximum limit, newly issued tokens may have an effective TTL shorter than the visible Access Token Lifespan value. Observe `iat`, `exp`, response fields, and refresh behavior per version rather than assuming every issuance receives the full baseline TTL.

### Other flows may follow different rules

A realm may have separate configuration for the implicit flow. Do not take a code flow result and conclude implicit definitely shares the same TTL or override precedence.

Client credentials and their refresh options also operate in a different context from browser sessions. If using token exchange, offline access, or custom issuance extensions, verify the lifetime rules of that exact flow.

## 5. Idle and Maximum Do Not Have the Same Meaning

### Idle timeout

Idle timeout limits the period without activity counted by the server as valid for that state. An interaction such as an eligible refresh can update activity state per Keycloak's mechanism.

However, not every request in the system updates Keycloak.

```text
Browser -> API -> local JWT verification
```

If the API does not interact with Keycloak in a way that updates sessions, a user continuously calling the API does not automatically refresh the idle timer at Keycloak.

### Maximum lifespan

Maximum caps the lifetime of that session despite ongoing activity. Frequent refreshes should not be assumed to extend the maximum limit indefinitely.

For example, suppose a client session has a 2-hour max and starts at 09:00. Activity at 09:30 may affect the idle timer, yet it does not mean the old client session automatically stretches to 11:30 if max remains measured from the start.

When a client session expires, a new authorization request can be processed using a still-valid parent SSO session per policy. Therefore, "client session max reached" does not always force immediate password entry; distinguish ending the old state's refresh capability from a new login transaction.

### SSO and client sessions

A client can have shorter limits than the SSO session. Another client remaining active does not prove the client session under inspection can still be refreshed.

Higher-level limits must also be considered. Do not use a long client max assuming it bypasses all relevant SSO bounds.

## 6. Refresh Token Lifespan Is Not Just a Constant

In typical user flows, refresh capability is tied to grant/session state and applicable limits. Do not infer that because an access token lives 5 minutes, the refresh token always lives a fixed independent number of minutes.

A refresh request can fail even while the latest access token has not expired because:

- The associated session/grant is no longer permitted.
- Idle or maximum limits were reached.
- Confidential client credentials or authentication method are no longer valid.
- The old refresh token is disallowed for reuse under the rotation/reuse policy.
- Another policy rejects the request.

Conversely, an expired access token does not always force password re-entry if refresh or SSO remains allowed.

Responses like `refresh_expires_in`, when returned, must be interpreted per version contract and context. Do not use them to ignore other grant conditions.

## 7. ID Tokens and Application Sessions

Do not assume every deployment has an ID token lifetime knob completely independent of access tokens. ID token issuance may follow related rules; verify against actual tokens and supported configuration.

ID tokens exist for clients to verify login results. A client creating its own application session after verification may have a distinct cookie/session lifecycle.

Distinguish:

```text
Is the ID token still valid to be processed per protocol?
Is the current application session still valid per application policy?
Is the current access token still usable at the API?
Is refresh currently still permitted?
```

Setting an 8-hour application cookie does not turn a 5-minute access token into an 8-hour token. An ID token expiring also does not automatically terminate sessions across systems unless the architecture implements that.

If recent authentication or repeat MFA is needed for sensitive actions, use the appropriate flow and checks. Raising or lowering token `exp` does not create proof that the user just re-authenticated.

## 8. Remember Me and Offline Access

### Remember Me

When Remember Me is used, the realm can apply corresponding session limits. Only applicable sessions/contexts are affected per deployment mechanics.

Do not infer that selecting Remember Me makes every client, access token, or refresh token last longer by the same proportion. Client overrides and related limits still apply.

### Offline access

Offline access has its own lifecycle when validly granted. Verify offline session idle, maximum limits when enabled, and corresponding client settings supported by your version.

Offline does not mean infinite or unrevocable access tokens. New access tokens still expire; the credential maintaining future permissions must be protected and managed separately.

Do not use offline access as a workaround for poorly understood session timeouts. If the true requirement is a machine-to-machine worker, evaluate machine identities and appropriate grants rather than extending user credentials unnecessarily.

## 9. Reading Configuration via the Admin REST API

For auditing, realm and client configurations can be read with appropriate admin permissions.

```http
GET /admin/realms/{realm}
Authorization: Bearer <admin-access-token>
```

Part of a realm representation may contain fields similar to:

```json
{
  "accessTokenLifespan": 300,
  "accessTokenLifespanForImplicitFlow": 900,
  "ssoSessionIdleTimeout": 1800,
  "ssoSessionMaxLifespan": 28800
}
```

Numbers are illustrative; many admin duration fields are represented in seconds. Check the schema of the exact field and version before updating.

Reading a client by internal ID:

```http
GET /admin/realms/{realm}/clients/{client-internal-id}
Authorization: Bearer <admin-access-token>
```

An override may be represented in client attributes, for example:

```json
{
  "clientId": "payments-console",
  "attributes": {
    "access.token.lifespan": "120"
  }
}
```

This example shows the attribute value can be a string in the representation, unlike the numeric type of the realm field. Do not arbitrarily place the same field name at the client top level and assume the server applies it.

These JSON snippets illustrate only the fields to inspect, not complete PUT payloads. When updating, understand API semantics, preserve out-of-scope configuration, and read back after writing.

## 10. Measuring the TTL of a New Token

For JWTs carrying the corresponding time claims:

```text
Nominal TTL in token = exp - iat
```

Example:

```json
{
  "iat": 1800000000,
  "exp": 1800000300
}
```

The difference is 300 seconds. Do not confuse with millisecond timestamps from other systems.

When measuring, record:

- Realm and client.
- Flow/grant.
- Override present or inherited.
- Fresh session or session operating near a limit.
- Remember Me/offline status.
- Issuance time and token type inspected.

`expires_in` in the response can reflect remaining time when the response was constructed, so it need not match a naive byte-for-byte comparison with the configured value. What matters is that results match the contract and practical limits.

Decoding to inspect differs from verifying to trust. APIs still need to verify signatures, issuers, audiences, and expirations; never treat unverified payloads as access proof.

### Testing fresh sessions and near-limit sessions

A single measurement right after login does not prove behavior near idle/max. Test at least:

```text
issuance from a fresh session
refresh while the session has ample time remaining
refresh near the applicable limit
refresh after idle/max has been reached
```

Inspect both token outcomes and protocol errors. Do not treat a shorter TTL near a limit as an automatic configuration error.

## 11. Clock Skew and Recipient Leeway

Token timestamps depend on the issuer's clock; validity checks depend on the recipient's clock and library.

Maintain time synchronization and configure reasonable leeway. Leeway does not alter the signed `exp`; it changes how the consumer evaluates time boundaries per profile.

An API with overly wide leeway may accept tokens longer than administrators expect. Different APIs having different leeway can also cause inconsistent behavior.

Do not increase leeway to mask large clock drift or extend tokens artificially. Fix time synchronization and inspect verification policies.

If a token expires mid-request, handling must follow system semantics. Do not continuously mint tokens for every single request just to dodge boundary crossings.

## 12. Changing Lifespans Does Not Modify Issued Tokens

Example:

```text
10:00: token A is issued with exp = 10:10
10:02: client lifespan is reduced to 2 minutes
```

A's payload still carries `exp = 10:10`. Local-verifying JWT APIs may continue accepting A until expiration per their mechanisms and leeway unless additional revocation controls exist.

New tokens issued after the change must be re-measured. Existing session/refresh states must be verified separately because limit storage and evaluation depend on deployment mechanics.

Do not declare "access is revoked within 2 minutes" merely because Access Token Lifespan was just changed to 2 minutes. Account for old tokens and related cache/session layers.

### When urgent revocation is needed

Evaluate mechanisms that Keycloak and the APIs actually support: ending sessions/grants, client/user status, introspection, or other controls per contract. Each option has its own semantics and caching behavior.

Rotating a client secret primarily affects client authentication for subsequent requests. It does not alter the expiration of existing JWT access tokens.

## 13. Choosing Lifespans for Specific Goals

No single TTL fits every application. Define the goal first:

| Goal | What to evaluate |
|---|---|
| Reduce exposure window of a leaked bearer token | TTL, sender constraints, permission scope, and revocation mechanisms |
| Reduce password re-entry frequency | SSO session, refresh, and recent-authentication requirements |
| Reduce token endpoint load | Token caching, refresh frequency, consumer/replica count |
| Protect sensitive actions | Re-authentication/step-up and business policy, not just TTL |
| Support long-running jobs | Workload token caching/renewal, without needing one token lasting the whole job |
| Meet revocation timelines | Existing tokens, leeway, state caches, and verification mechanisms |

Shorter TTLs reduce the usability window of a stolen token, yet increase issuance/refresh activity and sensitivity to outages if clients manage tokens poorly.

Longer TTLs reduce token request frequency, yet retain stale permission data longer when APIs rely on JWT snapshots.

Do not lump every use case into a single client. If user frontends and machine-to-machine workers have different profiles, separate identities/clients help govern lifespans and permissions clearly.

### Reduce load architecturally before stretching TTLs

Workloads should reuse still-valid tokens instead of requesting a new one per API call. Refreshes/new token fetches must be coordinated so concurrent requests do not cause a thundering herd.

If multiple replicas fetch tokens on the same schedule, use jitter and appropriate single-flight/caching mechanisms. Do not stretch lifespans to hours just to cure a client requesting tokens too aggressively.

## 14. Rolling Out Realm and Client Changes

A workflow may include:

1. Inventory realm baseline, client overrides, and active flows.
2. Define desired revocation/session windows and load impact.
3. Select a small test scope, including representative consumers and sessions.
4. Save before-and-after configuration as needed for review/rollback.
5. Update via supported methods and read back state.
6. Issue new tokens, measure TTL, and test refresh/idle/max.
7. Verify applications, APIs, and replicas.
8. Monitor errors, token endpoint load, and login experience.
9. Expand rollout once results meet requirements.

When editing the realm, identify which clients still have overrides. When editing a client, do not assume other clients share the change.

Rolling back configuration also does not rewrite tokens issued during testing. Rollback plans must account for both sets of circulating tokens.

In a Keycloak cluster, monitor result consistency across real paths/nodes. When discrepancies appear, rule out old tokens, other clients, or other sessions before concluding synchronization failed.

## 15. Practical Scenario

A platform team wants to shrink the stale-permission window of a finance API and lowers the realm access token lifespan from 10 minutes to 3 minutes. After deployment, `finance-web` tokens still live 10 minutes.

Investigation reveals the client has its own override. Two things must be fixed:

- Decide whether the client will inherit the new baseline or hold an approved exception.
- Verify new tokens after modifying the override, alongside circulating old tokens.

During testing, a user keeps calling the API, yet refresh fails after a period without Keycloak interaction. This may be a session idle issue: the API verifying JWTs locally does not automatically refresh activity at Keycloak.

Do not fix this by bumping all timeouts to one day. Determine session requirements, the application's refresh strategy, and desired maximum limits.

A satisfactory outcome is reached when operations can explain new token TTLs, old token persistence, refresh conditions, and why users do or do not have to re-authenticate.

## 16. Lifespan Verification Matrix

| Case | What to confirm |
|---|---|
| Client with no override | Uses appropriate realm/flow baseline |
| Client with shorter override | New tokens reflect config and relevant bounds |
| Client with longer override than realm | Detected, governed, and realm is not mistaken for a ceiling |
| Removing override | Proper inheritance used, not misleading special numbers |
| Code flow and implicit | Do not extrapolate TTL from one flow to the other |
| Client credentials | Measured per machine-to-machine context and deployment options |
| Fresh session and near maximum | Understand effective TTL and continued issuance eligibility |
| Calling only local-verifying JWT API | Do not assume Keycloak idle updates automatically |
| Client A hits idle, client B stays active | Do not conflate states of the two clients |
| Remember Me/offline | Match limits of the corresponding context |
| Concurrent refresh | Do not confuse rotation/reuse errors with lifespan |
| Reducing TTL after tokens issued | Old tokens evaluated separately |
| Clock skew and leeway | Consumers do not accept beyond profile bounds |
| Multiple replicas/nodes | Configuration and outcomes observed consistently |
| Rollback | Understand already issued tokens retain their own lifecycles |
| API and application session | Do not treat cookies/sessions as JWT extensions |

Good lifespan management means managing configuration hierarchy and proof lifecycles. The realm sets the baseline, clients can hold exceptions, and sessions impose extra bounds; final conclusions must be proven with new tokens, refresh behavior, and how recipients verify time.