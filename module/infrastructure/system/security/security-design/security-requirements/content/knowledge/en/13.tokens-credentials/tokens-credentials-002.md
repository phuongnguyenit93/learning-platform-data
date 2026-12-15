# Refresh token

## 1. What is a refresh token?

A refresh token is a credential that a client can present to the token-issuing service to request a new access token within an authorized scope, rather than requiring the user to go through the entire login process every time an access token expires.

Access tokens are typically sent to resource APIs to prove access rights. Refresh tokens serve to request new tokens and must not be treated as a substitute for access tokens at resource APIs. The two token types differ in purpose, usage location, lifetime, and risk profile.

Not every client or every flow needs a refresh token. Issuing one must be based on the need for persistent access, the client's ability to protect credentials, and the risk level of the granted permissions. A long-lived refresh token that is poorly protected can turn a single secret leak into prolonged ability to obtain new access.

In security requirements specifications, saying "support refresh tokens" only describes a feature. You must define who may receive the token, which authorization grant it is bound to, where it is stored, when it ceases to be usable, and how the system handles a stolen token or repeated submissions.

## 2. Distinguishing components and trust boundaries

| Component | Role | What must not be assumed |
|---|---|---|
| User or represented identity | Subject of the access permissions | That the user is actively present merely because the client just refreshed a token |
| Client | Requests tokens and uses granted permissions | That every client can safely keep long-lived secrets |
| Token-issuing service | Verifies refresh requests and issues new tokens | That merely decoding the token suffices without checking grant state |
| Resource API | Accepts access tokens per policy | That refresh tokens can be used to access resources |
| Authorization grant | Basis for the client's access to a resource scope | That it stays valid forever after a user or administrator revokes it |
| Login session | User interaction and authentication context | That it always shares the exact same lifetime as the refresh token |

A refresh token should be bound to appropriate attributes such as identity, client, grant, permission scopes, allowed resources or audiences, tenant, and lifecycle state. A token for tenant A must not be usable to request access for tenant B merely because the same user has accounts in both.

If there are multiple devices or multiple logins, a clear unit of revocation should be defined: a single token, a rotation family, a device, a client grant, or all sessions of an identity. "Revoke the refresh token" is insufficiently precise without stating which related objects are affected.

## 3. From threats to security requirements

| Threat | Requirement to specify | Expected evidence |
|---|---|---|
| Token exposed from client, logs, or observability tools | Minimize storage surface and do not record raw secrets | Inventory of token storage locations and test-data observation results |
| Token used by a different client | Bind to client and verify according to client type | Requests using the wrong client are rejected |
| A stolen token can be used repeatedly | Rotation or sender-constrained mechanism by design | Behavior with old tokens, invalid proof, and related token chains |
| Refreshing escalates privileges | Never issue beyond the grant and active policy | Requests for out-of-scope scopes, audiences, or tenants are rejected |
| Locked users still obtain new access tokens | Check identity, grant, and session state if policy requires | No new tokens issued after revocation within committed SLA |
| Two concurrent refresh requests spawn multiple valid branches | Concurrency control and duplicate handling | Only outcomes allowed by the rotation contract are produced |
| Network failures are mistaken for theft | Explicit retry and lost-response handling rules | No erratic behavior or unbounded extensions via retry windows |

Each option has limits. Rotation can detect reuse of an already consumed token, but it does not inherently guarantee detecting the first time an attacker uses a token that has never been used yet. Sender binding is likewise only useful when the corresponding key or proof is protected and properly verified at the token issuer.

## 4. Issuance and usage rules

### 4.1. Do not issue refresh tokens automatically in all cases

The specification must list the client types, grant flows, and scopes permitted to receive refresh tokens. A one-off utility or a privileged administrative session may not share the same persistent-access policy as an everyday application on a personal device.

Clients capable of keeping server-side secrets must authenticate using the chosen mechanism. Public clients must not be assumed to hold a shared secret safely simply because that value is embedded in application code. `client_id` is an identifier; it does not by itself prove a request came from a legitimate installation or user.

Controls protecting the initial login flow also do not automatically protect a refresh token once leaked. One must not deduce that a verification step during initial code issuance will prevent every form of refresh token replay later.

### 4.2. Do not expand permission scope on refresh

A refresh request is not a license to arbitrarily add scopes, audiences, or tenants. The new token must stay within the bounds of the grant and currently effective authorization conditions. To obtain additional permissions, the client must go through the appropriate authorization flow.

Permissions valid in the past are not guaranteed to remain valid now. When a role is revoked, a user is disabled, or a grant is no longer permitted, the refresh endpoint must enforce the committed state-check policy. Never merely copy the permission set from the old token and treat that as sufficient.

A new access token may carry a narrower scope than before depending on policy. If a client requests unpermitted scopes, the behavior must be explicit: reject or handle per the authorization contract, never silently grant more.

### 4.3. Transmit tokens over a protected channel

Refresh tokens must be sent to the appropriate token endpoint over a protected channel. Never place tokens in query URLs so as to avoid leaking into browser history, logs, analytics code, or unintended copies.

Illustrative refresh request; client authentication depends on the actual contract and must not be omitted in implementation:

```http
POST /oauth/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=REFRESH_TOKEN_PLACEHOLDER&client_id=client-a
```

The values in the example are placeholders, not usable secrets. Including `client_id` in the request does not replace client authentication or sender-binding mechanisms when policy requires them.

## 5. Lifecycle and time limits

A refresh token may have an absolute lifetime, an idle timeout, or both. The specification must distinguish the lifetime of a single token in a chain from the lifetime of the grant or the entire family.

| Milestone or condition | Meaning to define |
|---|---|
| Issuance time | When does the token or family begin existing? |
| Absolute lifetime | After what point must fresh authentication or authorization occur regardless of continuous refreshes? |
| Idle timeout | After how long without a valid refresh is further use disallowed? |
| Rotation | When does the old token change state and the new token get issued? |
| Revocation | Which events invalidate a token, grant, or family? |
| Authentication freshness | When is refreshing insufficient and re-authentication required? |

If each rotation resets the entire lifetime from scratch with no upper bound, a chain can live longer than security intent allows. If an absolute limit is required for the family, that deadline must be preserved across refreshes.

Hypothetical example: an application allows a refresh family to live at most 30 days and go idle for at most 7 days. A valid refresh may advance the idle deadline per policy, but must not push the family's absolute deadline past 30 days. These figures are purely illustrative, not universal standards.

The server must define the evaluation time and boundary rules. If policy specifies expiration at `now >= expiresAt`, a request arriving exactly at the boundary must not proceed. Time values from the client must never be used to extend validity.

An unexpired refresh token also does not inherently permit bypassing a session's idle timeout or absolute timeout if policy binds it to that session. Conversely, a grant permitted to operate when the user is absent must be explicitly specified rather than assumed to share the web session's lifecycle.

## 6. Rotation and reuse detection

### 6.1. How does rotation change state?

In a single-use rotation model, a valid request consumes the current refresh token and creates the next token. Related tokens may be grouped into a chain or token family to manage lifecycle and detect reuse.

```text
RT0 -- valid refresh --> RT1 -- valid refresh --> RT2

After each step:
    previous token: consumed
    new token: current, if the grant and family remain valid
```

The new token is not an update that the client modifies from the old token. It must be generated by the token service using an approved mechanism, and the client replaces its stored value according to the contract.

Once `RT0` is consumed, its reappearance is a signal requiring action. Policy may revoke the entire family and require re-authentication. However, a reuse signal must be distinguished from a nonexistent ID or unverified data; a random value must not become a way to arbitrarily revoke someone else's session.

### 6.2. Consumption must be concurrency-controlled

Two requests might concurrently read `RT0` as active. If both are allowed to update unconditionally, the system could create both `RT1a` and `RT1b` as valid. This breaks the single-current-token assumption of the chosen model.

Checking state, consuming the old token, and writing the next token must have appropriate coordination such as a transaction or conditional update. A usable result may be returned only after the required state has been durably persisted per the contract.

Conceptual sequence:

```text
1. Verify the request, client, and mandatory proof.
2. Look up and verify the refresh token secret and bindings.
3. Check expiration, identity state, grant, family, and requested scope.
4. Under concurrency control:
   - only an eligible current token may be consumed;
   - persist the next token and its link to the family;
   - store required state and events.
5. Return the new token after durability conditions are met.
6. If verified reuse is detected, handle according to the family policy.
```

This sequence is not complete endpoint code. In particular, a failed client check or invalid proof should not consume a valid token before the request is verified as eligible.

### 6.3. Persist revocation even when returning an error

A common implementation bug is detecting reuse, updating the family to revoked, and then throwing an exception that rolls back the transaction. The client receives an error response, yet the revocation state is never actually saved.

Specifications and designs must clearly separate returning an error from durably persisting security events. If policy requires revoking the family on reuse, that outcome must persist and be auditable even though the endpoint returns a failure.

Records of consumed tokens must also be retained long enough for the supported lifecycle and replay window. Immediately deleting old records can prevent the system from distinguishing a previously used token from an unknown value. Retention duration and minimal data must balance detection needs against data protection policies.

## 7. Concurrency, retries, and lost responses

Rotation clarifies single-use limits but creates a scenario that must be specified: the server consumes the token and creates a new one, while the response is lost on the network. The client only has the old token and may retry.

| Scenario | Risk without a clear contract | Behavior to decide |
|---|---|---|
| Two tabs refresh simultaneously | Two token branches or unwanted reuse alerts | Client-side coordination and server rules for concurrent requests |
| Timeout after server commit | Client retries the old token and gets the family revoked | Require re-authentication or an explicitly bounded retry mechanism |
| Client saves new access token but fails to save new refresh token | Loses ability to refresh next time | How the token bundle is updated and storage failures handled |
| Stale request arrives late | Could be mistaken for replay or generate extra tokens | Validate state and ordering; do not extend arbitrarily |
| Slow data replication | One node accepts a token already consumed on another | Authoritative state source and consistency limits |

Clients can coalesce refresh requests so only one refresh is in flight for the same context while API requests wait for the result. Across multiple tabs or processes, appropriate coordination is needed without broadcasting secrets over unprotected channels. Even with well-behaved clients, the server must withstand duplicate or adversarial concurrent requests.

If choosing to support retries after a lost response, you must specify how to accurately identify duplicate requests, client or sender binding, the time window, and the returned result. Never simply let an old token generate another fresh chain on every retry.

Returning the exact previously issued next token also carries specific storage requirements: a one-way hash cannot recover the original secret value. If the design must keep a returnable result, that data must be protected, time-bounded, and access-controlled. Never claim to store only irreversible hashes while always returning the exact new token without an additional mechanism.

A strict policy requiring re-authentication when safe recovery is impossible can also be a valid choice. Its UX impact and disruption risk must be stated openly: an attacker holding an old token could attempt to replay it to trigger family revocation in a reuse-detection model. Rotation helps manage risk; it does not eliminate all availability trade-offs.

## 8. Protecting refresh tokens at rest

### 8.1. Token-issuing service side

A refresh token may be an opaque value or structured. Format does not automatically determine whether a token can be revoked, is encrypted, or is hard to steal. A signed token does not mean its contents are kept confidential; an opaque token must also be generated unpredictably and stored properly.

If a token is a random secret that only needs verification when presented, the system can store a verifier rather than plaintext, using an appropriately designed hashing or verification mechanism. Tokens require sufficient unpredictability; representation encodings like Base64 do not add randomness.

Data protection keys, backups, caches, support tools, and query permissions also fall within the protection boundary. Hashing in one database table does not mean the token never passed through request logs or diagnostic data.

### 8.2. Client side

Clients must retrieve the token to use it, so storage requirements differ from systems that only retain a verifier. Protection depends on the environment:

- A backend can store tokens in a secrets vault or protected database with restricted access and appropriate data protection.
- On-device apps can use platform-provided storage, while considering backups, compromised devices, and extraction capabilities.
- Browser apps must assess risks of JavaScript accessing data, cookie policies, request forgery, and client storage limits.

A backend-for-frontend architecture can keep refresh tokens on the server and issue only an appropriately configured session cookie to the browser. This shifts where secrets are stored and alters trust boundaries rather than eliminating all risk: endpoints still need session validation, anti-CSRF protections, and server hardening.

If cookies are used to carry refresh credentials, `Secure`, `HttpOnly` where appropriate, host/path scope, and `SameSite` policy must be specified. `HttpOnly` reduces direct JavaScript reading of cookies but does not prevent all unauthorized requests from script running in the page.

Never place real tokens in source code, error messages, behavioral analytics, or verification reports. Those locations generally have broader access scopes than credential storage systems.

## 9. Revocation and relationship to issued access tokens

Revocation events may include logging out on one device, logging out everywhere, user revoking a client's authorization, locking an identity, detecting token compromise, or security changes requiring grant termination. Each event type needs an explicit scope and effective deadline.

Revoking a refresh token primarily stops new tokens from being requested with that refresh credential. Already issued access tokens may still be accepted by resource APIs until they expire if enforcement points do not check revocation or related state.

Therefore, the following two requirements are distinct:

```text
A. After revocation, the refresh endpoint must not issue new tokens.
B. After revocation, resource APIs must not accept previously issued access tokens.
```

Satisfying A does not automatically prove B. If risk demands stopping access rapidly, appropriate enforcement mechanisms and access token lifetimes are required, along with latency bounds across caches or related nodes.

Changing a password or closing a web session also must not be assumed to have the same effect in every system. Specifications must state whether those events revoke grants or refresh chains, which devices are affected, and when the outcome is confirmed.

## 10. Writing verifiable requirements

The deadlines and values in this table belong to a hypothetical system and are not universal rules for every product.

| ID | Sample requirement | Expected verification approach |
|---|---|---|
| RT-01 | Only registered clients and grant flows may receive refresh tokens; resource APIs must reject refresh tokens as access credentials. | Attempt issuance to out-of-scope clients and present a refresh token at a resource endpoint. |
| RT-02 | Every refresh token must be bound to an identity, client, grant, tenant, and allowed resource scope; mismatched requests must not be issued tokens. | Use a token with a different client, tenant, or audience. |
| RT-03 | New tokens must not carry scopes or permissions exceeding the grant and active policy; identity lock status must be enforced on refresh evaluation. | Revoke a permission or lock the identity, then attempt to refresh. |
| RT-04 | Under the chosen rotation model, a current token may be consumed only once; state updates and the next token must be durably persisted before returning success. | Send two concurrent requests and interrupt execution at persistence points. |
| RT-05 | Reusing a consumed token after eligible verification must trigger the family revocation policy and emit an event; random tokens must not revoke others' chains. | Replay an old test token and send mismatched data to compare behavior. |
| RT-06 | Chains have a 30-day absolute lifetime and a 7-day idle timeout; rotation must not extend the absolute limit. | Refresh continuously and test at boundary points under controlled time. |
| RT-07 | Once revocation is recorded at the state source, all token-issuing nodes must reject refreshes within at most 5 seconds; if state cannot be read for a required check, the grant must not be assumed valid. | Revoke, then test across nodes, caches, and state-store failure scenarios. |
| RT-08 | Retry rules after lost responses must have explicit scope, bindings, and a defined window; unbounded valid refresh branches must not be created from an old token. | Drop the response after commit and retry inside and outside the supported window. |
| RT-09 | Request logs, errors, traces, and reports must not contain raw refresh tokens or client authentication secrets. | Use identifiable test tokens to inspect observability channels. |
| RT-10 | Logging out of one device must revoke the corresponding chain or grant within that scope; impact on issued access tokens must be specified separately. | Log in on two devices, log out of one, and check both refresh and resource APIs. |
| RT-11 | Reuse-detection handling must persist revocation state and security events even if the endpoint returns an error; rollbacks must not discard mandatory decisions. | Induce a failure in the reuse-handling branch and re-read chain state. |

RT-07 requires clear measurement start points, end points, and covered node sets. If a node cannot read state, returning a temporary error does not mean the token is valid; clients must handle errors without infinite loops or exposing credentials.

If choosing sender binding instead of or alongside rotation, additional requirements must cover key checks, proofs, usage scope, and behavior when keys change or are lost. Enabling a configuration flag alone is insufficient without verification evidence at the enforcement endpoint.

## 11. Lifecycle example across two refreshes

An application receives access token `AT0` and refresh token `RT0` belonging to family `F1`. Symbols describe state only and do not represent actual token values.

| Step | Event | Desired state in the illustrative model |
|---|---|---|
| 1 | Valid initial grant | `RT0` current, `F1` active |
| 2 | Client uses `RT0` validly | `RT0` consumed, `AT1` and `RT1` issued |
| 3 | Client saves `RT1` and replaces token bundle | Subsequent refresh requests use `RT1` |
| 4 | Client uses `RT1` validly | `RT1` consumed, `AT2` and `RT2` issued |
| 5 | A party replays `RT0` outside permitted retry rules | Record verified reuse and apply policy to `F1` |
| 6 | Client tries to use `RT2` while `F1` is revoked | Reject, require new grant or re-authentication per policy |

If the response at step 2 is lost, the client may not have `RT1`. The system must follow the chosen lost-response contract rather than assuming every use of `RT0` is definitely from an attacker, and rather than letting `RT0` live indefinitely just to avoid disruption.

A family management record might contain these illustrative fields:

```yaml
familyId: family-042
subjectId: user-184
clientId: client-a
grantId: grant-7831
tenantId: tenant-a
allowedScopes:
  - profile:read
  - orders:read
state: ACTIVE
currentTokenRecordId: refresh-record-003
absoluteExpiresAt: '2026-12-20T03:00:00Z'
lastSuccessfulRefreshAt: '2026-11-27T03:00:00Z'
rotationPolicy: SINGLE_USE
reusePolicy: REVOKE_FAMILY_AFTER_VERIFIED_REUSE
```

This is illustrative requirement data, not a mandatory schema. `currentTokenRecordId` is a record identifier, not a secret used for refreshing. The example intentionally omits raw tokens and client authentication credentials.

## 12. Acceptance scenarios and operational observability

The following scenarios are for future implementation and verification; they are not test results already executed.

**Wrong token purpose:** Send a refresh token to a business API or use an access token at the refresh endpoint. The system must enforce accepted types and purposes rather than allowing access simply because the string has a valid signature or exists in a data store.

**Wrong client or tenant:** A valid token is sent with a different identifier. Do not issue a new token, alter the old token's bindings, or disclose sensitive details about the associated identity.

**Privilege escalation request:** A client holding read permission requests write permission during refresh. Outcomes must obey grant limits and policy without silently expanding privileges.

**Two concurrent requests:** The same token is sent to two nodes. Final state must comply with rotation and retry policies without producing unintended multiple branches.

**Lost response after persistence:** The service commits rotation, but the client does not receive the result. Subsequent attempts must have deterministic behavior per the contract, even when the choice is to require re-authentication.

**Revocation during refresh:** An administrator revokes a grant while a refresh request is in flight. Precedence and propagation limits must be defined so stale state does not resurrect a revoked grant.

**Background refresh when user is absent:** The client operates in the background. If policy binds the grant to idle timeouts or authentication freshness, background activity must not bypass those limits.

**State store unavailable:** The endpoint cannot check revocation or rotation state. Behavior must follow the failure contract; read failures must not be treated as proof the token remains valid.

Operational observability should distinguish successes, expirations, revocations, wrong client, wrong scope, verified reuse, storage failures, and sender-binding failures. Record IDs, grant IDs, family IDs, client IDs, timestamps, and appropriate correlation IDs may be logged, but never raw tokens. Log access permissions and retention periods must align with information protection requirements.

Key metrics to monitor include refresh failure rates by reason, number of families revoked due to reuse, revocation enforcement latency, concurrent request counts, and re-authentication rates after network errors. Rising reuse errors could indicate an attack, a client coordination bug, or a retry flaw; analytical evidence is needed rather than concluding from a single counter.

A complete refresh token requirement must connect maintaining login UX with long-term control over credentials. New tokens are issued only while constraints remain valid, state is updated consistently, and every revocation or error recovery case has deterministic behavior.
