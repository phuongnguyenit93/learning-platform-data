# Not-Before Policies and Limitations When Resources Verify Locally

A not-before policy in Keycloak lets you set a timestamp cutoff to stop accepting tokens issued prior to that mark at points that actually enforce the policy. It is an issuance-time revocation tool that can apply broadly at realm scope or client scope depending on deployment capabilities.

The critical limitation is that an API checking only JWT signatures and expirations locally does not automatically know about a new policy mark in Keycloak. Old tokens retain their original signatures and claims. Changing a number in IAM does not push updates to every JWT verifier.

This lesson belongs to the **Tokens and Sessions** chapter, focusing on the meaning of not-before, determining scope, and verifying revocation in distributed systems. The content applies across resource/API platforms, independent of programming language or security framework.

## 1. A Not-Before Policy Is an Issuance-Time Cutoff

Suppose a policy sets cutoff `T`. For a token issued at `iat`, the check concept is:

```text
If token was issued before T:
    reject per applicable policy
```

Example:

```text
Token A: issued at 10:00, expires 10:10
Policy: reject tokens issued before 10:05
Check time: 10:06
```

Token A has not expired per `exp`, yet fails the policy's issuance cutoff. That only takes effect at components checking this cutoff.

A new token issued after the cutoff does not automatically gain access to every resource. It must still satisfy signature, issuer, audience, expiration, status, and permission checks.

## 2. How It Differs from the JWT `nbf` Claim

Similar naming easily leads to misconfiguration.

| Component | Meaning | Where does state live? |
|---|---|---|
| JWT `nbf` | Token must not be used before a specified time | Inside the issued token |
| JWT `iat` | Time the token was issued per claim | Inside the issued token |
| JWT `exp` | Expiration bound of the token | Inside the issued token |
| Keycloak not-before policy | Restricts accepting tokens by issuance time and scope | Policy config/state on server and where distributed |

Raising the policy in Keycloak does not add or modify `nbf` inside old tokens. A standard JWT library verifying `nbf` and `exp` has not thereby checked realm/client not-before policies.

### 2.1. Two distinct comparisons

```text
nbf check:
Is current time late enough for the token to start being usable?

Policy check:
Was the token issued recently enough relative to the active acceptance cutoff?
```

Waiting past the policy timestamp does not make a token issued before the cutoff any newer. Never mistake the policy for a temporary hold after which old tokens become usable again.

## 3. Realm Scope and Client Scope

### 3.1. Realm-level policy

A realm-level mark can affect many clients and users wherever verification points enforce that policy. This is a broad-impact change.

Do not use a realm-wide cutoff to handle one account or one application if narrower measures meet the need.

### 3.2. Client-level policy

A client-level mark can restrict tokens within client scope per Keycloak mechanics and active flows.

Identify which client is actually involved in issuing/checking tokens. In OIDC, the client requesting the token and the API in `aud` may be two different entities.

Example:

```text
Client requesting token: learning-web
Resource audience: course-api
```

Do not assume setting policy on `course-api` automatically revokes all tokens from every client carrying that audience as intended. Check which client the policy binds to in the flow and how resources receive policy updates.

### 3.3. Other scopes or mechanisms

Some admin mechanisms may provide additional revocation state or bounds at user/session scope depending on version. Do not treat them as a single uniform revocation API.

Conceptual model you can apply:

```text
T_effective = strictest cutoff among policies actually applicable
```

The exact set of applicable policies must be defined clearly rather than arbitrarily combining every client name appearing inside a token.

## 4. Why Local JWT Verification Does Not Automatically See New Policy

An API may perform only:

```text
Verify signature
→ check issuer
→ check audience
→ check exp/nbf per claims
→ read roles and authorize resource
```

Nothing in that chain fetches the current not-before cutoff. If the token was signed with a still-trusted key, the signature remains valid after an admin updates policy in Keycloak.

```mermaid
sequenceDiagram
    participant O as IAM Admin
    participant K as Keycloak
    participant C as Client
    participant A as Local-Verifying API
    K-->>C: Token A issued before cutoff
    O->>K: Set new not-before
    C->>A: Send unexpired Token A
    A->>A: Verify signature and exp
    Note over A: No new policy data
    A-->>C: May still accept if local checks pass
```

This is a limitation of self-contained tokens without an extra status channel, not a sign that signatures were broken.

### 4.1. JWKS is not a timestamp revocation list

JWKS publishes keys per configuration for signature verification. Raising a cutoff does not remove the signing key from JWKS or rewrite old token payloads.

Refreshing the key cache also does not equal refreshing not-before policies. The two feeds serve different purposes.

### 4.2. Discovery does not create automatic policy synchronization

A library reading OIDC metadata does not automatically fetch and enforce every Keycloak-specific admin configuration periodically. Know what your library/integration supports rather than assuming timestamp revocation works simply because login works.

## 5. Outcome Table by Verification Method

Suppose token A was issued before the cutoff, has not reached `exp`, and passes all other checks:

| Resource verification method | Ability to detect new cutoff |
|---|---|
| Decode payload only | Does not verify token and does not know policy |
| Local JWT verification, no policy sync | Does not automatically know new cutoff |
| JWT verification plus synced policy cutoff | Can reject if scope mapping and policy data are right |
| Online status check enforcing policy | Can get invalid result per verified behavior |
| Stale cached online check results | Can keep accepting during cache window |

This table does not replace testing with your live version and token types. In particular, caches and proxies/gateways can make results differ from direct endpoint calls.

## 6. Where Does Keycloak Check the Policy?

Keycloak can enforce the cutoff at token/grant validation steps depending on flow, such as operations related to refreshes or status checks. Exact effects must be verified against version, endpoints, and token types.

Do not assume that:

- All sessions are automatically deleted from state stores.
- All offline tokens behave identically to online refresh tokens.
- All clients receive automatic notifications.
- All APIs simultaneously reject issued access tokens.

Inspect new token issuance, introspection results if used, session state, and access via old tokens separately.

### 6.1. Policy does not replace logout

Setting a cutoff changes acceptance criteria by issuance time. Logout handles sessions and may coordinate client notifications. Both can be used together, yet must not be described as the same operation.

### 6.2. Policy does not fix roles

New tokens issued after the cutoff can still carry old roles if permission sources did not change. If the objective is revoking a role, fix permission grants and handle tokens/sessions as required rather than only advancing the timestamp.

## 7. Configuration and Time

Admin representations may use a `notBefore` field at supported scopes. Example partial representation:

```json
{
  "notBefore": 1800000000
}
```

This is an illustrative value, not a timestamp to apply to a live system. Use the unit expected by the API—typically Unix time in seconds for this field—and verify your version's documentation.

### 7.1. Do not confuse seconds with milliseconds

Writing a millisecond timestamp into a seconds field can place the cutoff far in the future and block many valid new tokens. Use clearly named conversion helpers and read back the value after changes.

### 7.2. Clock synchronization

Token-issuing nodes, policy-setting systems, and resources must keep synchronized clocks. At one-second granularity, tokens issued right on the boundary must be checked against each component's exact comparison rule.

The common pattern rejects tokens with `iat` before the cutoff, yet boundary rules and clock skew must be verified per deployment. Never set an arbitrary future cutoff to "be safe" while ignoring its effect on new token issuance.

### 7.3. Do not lower or reset arbitrarily

Lowering a cutoff can make unexpired old tokens eligible again relative to the timestamp unless other controls block them. Timestamp-based revocation is not always an irreversible per-token deletion flag.

If rolling back a change, evaluate remaining tokens and other state mechanisms rather than treating it as a harmless config rollback.

## 8. Push Revocation Has Integration Boundaries

Keycloak can offer a push-revocation action to suitably configured supporting clients, such as those with an Admin URL and compatible integration.

Illustrative realm-level admin endpoint shape when supported by the version:

```http
POST /admin/realms/{realm}/push-revocation HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
```

Check exact version APIs and scope before executing. This operation does not make push revocation a mandatory capability of every OIDC resource server.

Operational conditions include:

- Does the client/resource actually support the protocol/mechanism to receive the policy?
- Is the receiving endpoint configured and reachable?
- Are messages authenticated and processed properly?
- Is data updated across every instance?
- Is there proof of processing or merely that a request was sent?

An API using a generic JWT library does not automatically listen for these pushes. Never treat a push success for one client as proof all APIs updated their cutoffs.

## 9. Designing How Resources Learn Policy

### 9.1. Online status checking

Resources can use introspection or a designed status mechanism where appropriate. Confirm the endpoint actually enforces the needed policy and the resource interprets results accurately.

If active results are cached, cache duration adds to revocation latency. When the endpoint is unavailable, fail-open/fail-closed policy must match resource sensitivity.

Never accept tokens automatically on network errors if system requirements demand knowing current status to grant access.

### 9.2. Syncing policy for local checking

An architecture can distribute cutoffs to APIs over an authenticated channel, after which APIs check post-JWT verification:

```text
verify signature, issuer, audience and time claims
resolve applicable trusted policy
read token issued-at according to contract
reject if issued before applicable cutoff
continue with resource authorization
```

This is conceptual logic. Systems must define scope resolution, missing-`iat` handling, sync failures, policy versioning, and restart recovery.

Never read an old cutoff claim from inside the token itself and treat it as current policy. A token issued before a change cannot know future policy.

### 9.3. Store policy with clear versioning and scope

Policy data keys must bind to the exact applicable issuer/realm and client/scope. Identical client names across two realms do not mean shared policy.

Prevent stale updates from overwriting newer cutoffs unintentionally. If the design permits lowering a cutoff, make it deliberate and controlled rather than a side effect of caching or restores.

### 9.4. Shorter access token lifetimes

Short-lived tokens bound the window during which a JWT remains accepted without extra state. They do not provide instant revocation.

Actual latency includes remaining time until `exp`, clock skew, and resource caches/checks. Never replace a multi-second revocation requirement with a multi-minute token lifetime and claim they are equivalent.

## 10. Caches and Multiple Instances Create Revocation Lag

Example:

```text
10:05:00  Policy updated in IAM
10:05:02  Gateway A receives new cutoff
10:05:20  Gateway B still uses stale cache
10:06:00  API C reloads policy
```

The same token A might be rejected at A while still accepted at B/C during this window if architecture permits stale caches.

Therefore, set concrete operational targets:

- How fast must policy propagate?
- May un-updated nodes keep serving sensitive traffic?
- Is policy staleness measured?
- Do restarts wipe received watermarks?
- Can backup/restore reintroduce old cutoffs?

When testing, route through load balancers and multiple instances rather than calling one updated node directly.

## 11. Not-Before Is Insufficient for Every Incident

### 11.1. A leaked access token

A cutoff can serve as a broad issuance-time revocation option, yet weigh its impact on other valid tokens. If narrower subject/session/token mechanisms satisfy requirements, smaller scopes may fit better.

### 11.2. Compromised client credentials

If an attacker still holds valid credentials, they can keep requesting new tokens after the cutoff in permitted flows. Handle client credentials and permissions rather than merely invalidating old tokens.

### 11.3. Compromised signing key

An attacker able to forge tokens with a trusted key can set issuance times after the cutoff. Not-before does not replace signing-key, trust, and affected-token remediation.

### 11.4. Wrong permission data

If a mapper still reads an unauthorized attribute or a role remains wrongly granted, new tokens will carry the wrong data too. Fix permission sources and verify at resources.

## 12. Runbook for Applying a Cutoff

1. Define goal: which tokens must lose validity and within what timeframe.
2. Choose the narrowest suitable scope and confirm involved clients/contexts.
3. Inventory resources and how each verifies tokens.
4. Confirm sync channels or status checks, including cache durations.
5. Prepare a test token issued before the cutoff in a controlled environment.
6. Update policy via supported UI/API and read back value and units.
7. Distribute/push policy via mechanisms supported by resources.
8. Test old tokens at Keycloak and at each resource group.
9. Test new tokens, refreshes, sessions, and offline access if in scope.
10. Monitor un-updated nodes, auth errors, and unintended impacts.

Never close the task just because the IAM screen displays the new cutoff. Completion criteria must tie to results at resources serving requests.

## 13. Verification Matrix

| Scenario | Expected verification outcome |
|---|---|
| Token issued before cutoff, `exp` valid | Policy-enforcing components reject within scope |
| Same token at local-JWT-only API | Clearly observe limitation without new policy |
| Token issued after cutoff | Not rejected solely for belonging to same user/client; must pass all other checks |
| Token near time boundary | Correct comparison rules and units, with designed clock skew handling |
| Refresh token issued before cutoff | Endpoint/flow behavior meets defined criteria |
| Offline access present | Tested separately; never inferred from online results |
| One node uses stale policy | Staleness detected and handled as designed |
| Push sent to only one client | Do not report all resources revoked |
| Cached introspection | Measure stale acceptance window and endpoint-error impact |
| Lower/reset cutoff in test env | Understand potential for old tokens to regain cutoff eligibility |
| Client with leaked credentials still active | Demonstrates need to remediate new token issuance sources |

## 14. Diagnosing Common Misconceptions

**Set not-before yet APIs still allow access.** Check whether APIs receive policy data or call a status mechanism. Signatures and `exp` may still be valid.

**Reloaded JWKS so policy must be current.** JWKS provides verification keys, not a synchronization channel for all revocation states.

**Token has `nbf` so it is protected by policy.** `nbf` inside the token and `iat`-based acceptance cutoffs are two distinct checks.

**One push revocation call is enough.** Integrations must receive, process, update all nodes, and show proof; OIDC does not force every API to support this mechanism.

**Set a future cutoff to be safer.** Can inadvertently block valid new tokens under current clocks. Use accurate time, units, and scope.

**Rolling back a cutoff carries zero risk because it is just a config edit.** Can render unexpired old tokens eligible again relative to the cutoff unless blocked elsewhere.

## 15. Hands-On Lab

In a test realm/client:

1. Issue token A and record issuance/expiration metadata without saving tokens in public docs.
2. Call a resource doing only local JWT verification and observe the token succeeding.
3. Set a cutoff after A's issuance time via a supported admin mechanism.
4. Compare results at the appropriate status/refresh endpoint against resource outcomes.
5. Add policy enforcement matching the lab architecture and retest A.
6. Issue token B after the cutoff and test it against the same resource conditions.
7. Test multiple instances/caches with controlled lag.
8. If offline tokens exist, test them separately instead of inferring from token A.

The target outcome is explaining why a policy changed in Keycloak may not change API decisions on its own. Not-before carries operational force only when scope, timing, and enforcement mechanisms form a verified chain rather than sitting as an isolated value in IAM configuration.