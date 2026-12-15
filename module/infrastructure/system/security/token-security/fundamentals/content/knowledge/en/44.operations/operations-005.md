# Disabling a Client

In OAuth 2.0 and OpenID Connect (OIDC), a **client** is an application that requests authorization from an authorization server to access resources. A client can be a server-side web application, native app, SPA, service account, or workload calling an API. When a client's credentials leak, the application is decommissioned, it violates policy, or an integration must end, the authorization server must be able to **disable the client** so it can no longer obtain tokens or use granted permissions.

Disabling a client is a client lifecycle governance operation in an authorization system. OAuth 2.0 defines how clients authenticate, request tokens, and revoke tokens, but does not specify a standard management endpoint named `disable_client`. Each authorization server must implement client states and corresponding operational procedures. Crucially, the disable decision must be enforced consistently across the token endpoint, refresh flows, Token Exchange, introspection/revocation, resource servers, and related processes.

Within the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this operation ties client identity to the token lifecycle: a previously issued valid token may still be unexpired, yet once the client is disabled, continued use of that token must be evaluated under current revocation policies.

## 1. What Is Disabling a Client?

Disabling a client means transitioning an OAuth client into a state where it is no longer permitted to participate in configured authorization flows. Once effective, the authorization server must reject that client when initiating new grants, exchanging authorization codes, requesting client credentials tokens, refreshing tokens, or performing Token Exchange under the client's authority.

A client record typically includes information such as:

- `client_id`: public identifier of the client within the authorization server.
- Client type: confidential or public.
- Authentication method: client secret, `private_key_jwt`, mutual TLS, or no client authentication for public clients.
- Allowed grant types.
- Redirect URIs and related OIDC configuration.
- Allowed scopes, audiences/resources, and granted permissions.
- Operational status and credential/key details.
- Owner, tenant, or responsible operations team.

Disabling a client must bring all flows relying on that client record under control. Merely deleting the client from an admin portal or hiding it in the UI does not stop direct HTTP requests to the authorization server.

### Distinguishing Client, User, and Tenant

These three entities have independent lifecycles:

| Entity | Represents | Example When Disabled |
|---|---|---|
| User | End user or authenticated subject. | User cannot log in or loses revoked memberships. |
| Client | Application or workload requesting tokens. | Application can no longer obtain tokens or exercise client-bound permissions. |
| Tenant | Customer organization or data boundary. | All principals within the tenant are blocked per tenant policy. |

Disabling a client does not necessarily disable users who signed in through that client on other applications. Likewise, disabling an integration client for a tenant does not mean the entire tenant is disabled. The authorization server must understand relationships among clients, users, grants, and tenants to revoke the right scope.

## 2. When Should a Client Be Disabled?

Common scenarios:

1. **Credential compromise:** client secret, private key, certificate, or signing key used for client authentication shows signs of theft.
2. **Application decommissioning:** integration ended, product retired, or client is no longer supported.
3. **Policy violation:** client requests out-of-bounds scopes, sends anomalous traffic, or misuses tokens.
4. **Incident response:** need to stop a compromised workload from continuing to obtain tokens.
5. **Ownership transfer:** application moves to another managing unit or requires re-registration with safer configuration.
6. **Misconfiguration:** redirect URIs, grant types, audiences, or authentication methods are no longer appropriate.
7. **Offboarding:** customer or partner terminates an integration and requires access revocation.

Not every incident requires disabling the entire client. If only one credential leaked and the system supports credential rotation, you can revoke the old credential, issue a new one, and keep the client operational. If impact scope cannot be determined or full client compromise is suspected, disabling the client is an appropriate containment measure.

## 3. Client State Model

A clear state machine ensures the authorization server, admin portal, and services share the same semantics.

| State | Meaning | Authorization Behavior |
|---|---|---|
| `ACTIVE` | Client operates normally. | Accepts configured grants and credentials. |
| `DISABLING` | Disable in progress; decision to block new grants is recorded. | Rejects new token requests, refreshes, and exchanges; revoking related permissions/tokens. |
| `DISABLED` | Client is fully disabled. | Does not authenticate client to grant access and blocks token usage per disable policy. |
| `PENDING_REVIEW` | Client requires review before reactivation. | Remains blocked until an administrative decision is made. |

Avoid a single boolean `enabled` flag if the system needs to track revocation progress or recovery state. A boolean can work in simpler models, provided the effective cutover moment and tracking of pending cleanup work are well defined.

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> DISABLING: Disable requested
    DISABLING --> DISABLED: Revocation and propagation complete
    DISABLED --> PENDING_REVIEW: Reactivation requested
    PENDING_REVIEW --> ACTIVE: Approved and credentials renewed
    PENDING_REVIEW --> DISABLED: Rejected
```

In many systems, blocking new token issuance must take effect immediately upon transitioning to `DISABLING`. Revocation tasks, event emission, and resource server acknowledgments can finish afterward. Never delay blocking new tokens until all cleanup work completes.

## 4. Distinguishing Disable, Delete, and Credential Rotation

| Action | Purpose | Consequence |
|---|---|---|
| Disable client | Halt all authorized activity for the client. | Client is blocked; existing tokens/grants handled per disable policy. |
| Delete client | Remove client record after retention/audit procedures. | May lose configuration data needed for investigation or recovery if deleted too soon. |
| Rotate credential | Replace secret, key, or certificate. | Old credential is revoked; client can keep operating with the new credential. |
| Revoke token/grant | Invalidate a single token or group of tokens/authorizations. | Affected tokens are no longer accepted per revocation mechanism. |

Disabling is a decision on client state; credential rotation changes authentication material; token revocation changes token state. They can be combined during an incident but do not substitute for one another.

Do not delete the client record immediately upon disabling. Retain metadata needed for auditing, looking up issued tokens, identifying owners, and assessing recovery. Permanent deletion must follow a separate retention policy and workflow.

## 5. Client Disable Processing Flow

A safe operational procedure can be broken into the following steps:

1. Verify the requester is authorized to disable the client and record the reason/ticket.
2. Transition client status to `DISABLING` and increment `client_authz_version` or an equivalent version counter.
3. Stop accepting the client at the token endpoint and new authorization flows.
4. Disable affected client secrets, public key registrations, certificates, or authentication methods.
5. Revoke refresh tokens, authorization grants, and token families tied to the client per policy.
6. Block new Token Exchanges if the client is the requesting client or an unauthorized actor.
7. Update existing access token status via introspection, denylist, version check, or short TTL.
8. Emit events so resource servers, gateways, workers, and caches update their state.
9. Confirm components have applied the policy, then transition to `DISABLED`.
10. Record audit logs of outcomes, remaining errors, and effective disable timestamp.

```mermaid
sequenceDiagram
    participant Admin as Admin Console
    participant AS as Authorization Server
    participant DB as Client/Grant Store
    participant Bus as Event Bus
    participant RS as Resource Servers
    participant W as Background Workers

    Admin->>AS: Disable client
    AS->>DB: Set DISABLING, increment authz version
    AS->>AS: Block new token, refresh and exchange
    AS->>DB: Revoke grants and refresh token families
    AS->>Bus: ClientDisabled event
    Bus-->>RS: ClientDisabled
    RS->>RS: Invalidate client status/cache
    Bus-->>W: ClientDisabled
    W->>W: Stop client-owned jobs
    AS->>DB: Record completion
    AS-->>Admin: Client DISABLED
```

If the authorization server runs across multiple nodes, the `DISABLING` state must be shared via a data store or propagation mechanism with appropriate consistency. Never let one node keep issuing tokens because of a stale client-status cache.

## 6. Blocking the Client from Obtaining New Tokens

The authorization server must check client status at every endpoint or flow capable of issuing tokens.

### Client Credentials Grant

This is a critical flow for service accounts and workloads. When a client is disabled, the token endpoint must reject requests even if the client sends the valid old secret or a valid client assertion signature.

```text
function issueClientCredentialsToken(request):
    client = loadClient(request.client_id)

    if client is missing or client.status != ACTIVE:
        rejectOAuthError("invalid_client")

    authenticateClient(request, client)
    validateGrantType(client, "client_credentials")
    scopes = intersect(request.scopes, client.allowedScopes)
    return issueAccessToken(client, scopes)
```

The pseudocode above illustrates validation order. Production implementations must authenticate clients using their registered methods and adhere to the authorization server's error contracts. Never issue a token first and check client status afterward.

### Authorization Code Flow

If a client is disabled while a user is logging in:

- The authorization endpoint should not continue issuing authorization codes for a disabled client.
- The token endpoint must reject exchanging previously issued authorization codes if the client is now disabled.
- Redirect URIs and PKCE must still be verified while the client is active; disabling must not bypass these checks.
- The user's login session at the identity provider may remain valid for other applications, depending on user/session policy.

This prevents a client from exchanging a still-valid authorization code for tokens after an administrator has blocked it.

### Refresh Token

Refresh tokens are bound to a client and authorization grant. When a client is disabled, the authorization server must reject refresh tokens belonging to that client even if the refresh token has not expired.

```text
function refreshAccessToken(refreshToken, authenticatedClient):
    grant = loadGrant(refreshToken.grantId)
    client = loadClient(grant.clientId)

    if client.status != ACTIVE:
        revokeTokenFamily(grant.id)
        rejectOAuthError("invalid_grant")

    if grant.status != ACTIVE or refreshToken.revoked:
        rejectOAuthError("invalid_grant")

    verifyClientBinding(authenticatedClient, grant.clientId)
    return rotateAndIssueTokens(grant)
```

With refresh token rotation, revoke the token family per policy if reuse is detected. For the Client Credentials Grant, RFC 6749 states authorization servers normally should not issue refresh tokens because the client can obtain new access tokens by re-authenticating; therefore, do not assume every client holds a refresh token.

### Token Exchange

If a client uses RFC 8693, the authorization server must verify the status of the requesting client and permissions of the actor/subject before issuing a new token. A disabled client must not use a valid subject token to mint new tokens for downstream audiences.

Minimum checks:

- Is the requesting client currently `ACTIVE`?
- Is the client permitted to use the Token Exchange grant or corresponding extension?
- Is the subject token still valid with a valid tenant/resource context?
- Does the actor token (if present) represent an authorized actor?
- Are the requested audience/resource and scopes within delegable permissions?

If the disabled client is the actor or requesting party, the exchange request must be rejected per policy. If the disabled client only appears inside an `act` claim of the source token, the authorization server must also evaluate that delegation relationship rather than inspecting `sub` alone.

## 7. Client Authentication and Disabling Credentials

Clients can authenticate in multiple ways. Disabling a client must render all credentials or key bindings belonging to that client unusable for authentication.

| Method | How It Authenticates | Action When Disabled |
|---|---|---|
| `client_secret_basic` | Client sends ID/secret via HTTP Basic. | Mark client disabled and disable secret; do not just evict secret from one node's cache. |
| `client_secret_post` | Client sends ID/secret in form body. | Reject client based on state; never log the secret. |
| `private_key_jwt` | Client signs client assertion with private key. | Disable client registration or linked keys; reject new assertions. |
| Mutual TLS | Client proves possession of certificate. | Revoke registered client certificate/binding per policy. |
| Public client | No trusted client secret. | Block by `client_id`, redirect URI, grant, and client status. |

`client_id` is typically a public identifier, not a secret credential. A public client cannot be disabled simply by deleting a nonexistent secret. The authorization server must check client records and grants on every request.

For `private_key_jwt`, removing one JWK from the registry stops signatures from that key, but does not necessarily disable the entire client if other keys remain. For mTLS, a certificate may be shared by configuration; identify the exact certificate-client binding to avoid revoking another client's certificate by mistake.

## 8. Handling Already-Issued Access Tokens

This is the step most frequently overlooked. Blocking new tokens does not automatically invalidate already-issued access tokens.

### Opaque Access Tokens

Opaque tokens are usually managed by the authorization server in a token registry or store. When a client is disabled, the authorization server can mark the tokens inactive. Resource servers calling RFC 7662 introspection will receive `active: false` and reject the token.

Example response:

```json
{
  "active": false
}
```

If a resource server caches `active: true` introspection responses, tokens can remain accepted until the cache expires or is invalidated. Configure cache TTLs per revocation requirements and emit events to purge caches when a client is disabled.

### JWT Access Tokens

JWTs are commonly verified offline by resource servers via signature and claims. If an issued JWT still has `exp` in the future, its signature remains valid. The authorization server cannot automatically notify every offline verifier that a client was disabled.

Common mitigation approaches:

1. **Introspection or status check:** resource servers query client status/token state online.
2. **Client authorization version:** tokens include a client version claim; resource servers compare it against the current version from a trusted source.
3. **Denylist by `jti`:** mark specific tokens unacceptable until expiration.
4. **Short TTL:** limit how long old tokens remain usable without online checks.
5. **Per-client signing keys:** revoke a single client's key in an architecture explicitly designed for it, though only when keys are truly isolated and impact has been assessed.

Never rotate or delete a shared authorization-server-wide signing key merely to disable one client. Doing so invalidates tokens for unrelated clients and causes a widespread outage.

### The `client_id` Claim and Custom Version Claims

JWT access tokens under RFC 9068 carry a `client_id` claim. Resource servers can use it to identify which client received the token. A system may add a custom version claim, for example:

```json
{
  "iss": "https://auth.example.com",
  "sub": "service-account-17",
  "aud": "https://inventory.example.com",
  "client_id": "inventory-worker",
  "iat": 1795431000,
  "exp": 1795431300,
  "jti": "access-91f2",
  "scope": "inventory.read",
  "client_authz_version": 8
}
```

`client_authz_version` is a custom claim, not a mandatory OAuth/JWT claim. When a client is disabled, the authorization server increments the version. Resource servers compare the token's version against the current version; if they differ, old tokens are rejected.

Version claims work only when the resource server reads current state from a trusted store or an invalidated cache. If a verifier reads only the version embedded inside the JWT, an old token validates itself.

## 9. Revocation Endpoint and Grant Revocation

RFC 7009 defines the OAuth 2.0 Token Revocation Endpoint for clients to request token revocation. The client sends a token and optionally `token_type_hint`; confidential clients must authenticate appropriately.

When disabling a client administratively, the authorization server must not rely on the client calling the revocation endpoint itself. The client may be compromised or out of operator control. Instead, management systems must support server-side revocation of related grants and tokens.

Principles:

- Revoke refresh tokens and authorization grants bound to the client.
- Revoke access tokens as system capabilities allow, especially with introspection or a token registry.
- For offline JWTs, combine version checks, denylists, event invalidation, or short TTLs.
- If the client holds tokens across multiple grants/users, scope revocations accurately so unrelated subjects are not impacted wrongly.
- Do not treat an HTTP 200 from the revocation endpoint as proof that all resource servers have refreshed their caches.

Per RFC 7009, the revocation endpoint returns success even if a token is invalid or nonexistent to avoid leaking token state. The RFC also recommends authorization servers revoke related access tokens when a refresh token is revoked if possible.

## 10. Resource Servers Must Enforce Client State

Resource servers are the final line of defense protecting data. If only the authorization server knows a client is disabled while resource servers still accept old JWTs, access can continue.

A typical verification order:

1. Verify signature, issuer, audience, lifetime, and token profile.
2. Read `client_id` or trusted client mapping from the token/introspection response.
3. Check current client status if policy requires early revocation.
4. Check `client_authz_version` if versioning is used.
5. Check scopes, roles, tenant context, and resource permissions.
6. Process the request only when all checks pass.

Pseudocode:

```text
function authorize(request):
    token = validateSignatureIssuerAudienceAndExpiry(request)
    clientId = token.client_id

    clientState = clientStatusCache.get(clientId)
    if clientState is missing or clientState.isStale:
        clientState = clientRegistry.fetch(clientId)

    if clientState.status != ACTIVE:
        deny("client_disabled")

    if token.client_authz_version != clientState.authzVersion:
        deny("client_authorization_changed")

    verifyScopeAndResourcePolicy(token, request)
    allow()
```

This is illustrative logic. Not every system requires online client-status checks on every request; the choice depends on revocation requirements and acceptable latency. For sensitive operations, if state cannot be verified per policy, fail closed rather than assuming the client remains active.

If a token lacks a `client_id` or trusted client context, the resource server must rely on introspection responses or server-side grant mappings. Never infer client identity from caller-supplied headers.

## 11. Caching, Event Propagation, and Multiple Resource Servers

Client status is often cached to reduce load on the authorization server. This introduces a delay between disablement and when every instance rejects old tokens.

An event-driven flow can include:

1. Client registry transitions the client to `DISABLING` and increments `authz_version` in a transaction.
2. Authorization server stops issuing tokens and blocks refreshes/exchanges.
3. Transactional outbox writes a `ClientDisabled` or `ClientAuthorizationChanged` event.
4. Event bus delivers the event to resource servers, gateways, introspection services, and workers.
5. Consumers purge client/token caches or update versions.
6. Components periodically reconcile state to recover from dropped events.
7. Once operational criteria are met, the client transitions to `DISABLED`.

An event payload may contain:

```json
{
  "event_id": "evt-client-2048",
  "event_type": "ClientDisabled",
  "client_id": "inventory-worker",
  "client_authz_version": 9,
  "occurred_at": "2026-11-23T10:30:00Z",
  "reason_code": "CREDENTIAL_COMPROMISE"
}
```

Never place client secrets, private keys, certificate private material, access tokens, or refresh tokens into event payloads.

Event buses can deliver events multiple times. Consumers must be idempotent: receiving the same `event_id` again must not flip state or re-enable the client. When receiving a lower version than currently stored, ignore stale events per defined consistency rules.

### Defining Effective Disable Time

Operations teams should establish concrete propagation targets, for example:

- New tokens blocked immediately upon committing `DISABLING` in the client registry.
- Refreshes and Token Exchanges blocked within the same authorization server transaction/policy.
- Resource servers update caches within a committed timeframe.
- Sensitive requests always check online status if propagation delay is unacceptable.

Never claim instant disablement if resource servers cache `ACTIVE` status for several minutes. Measure time from commit to final acknowledgment and surface progress state to administrators.

## 12. Impact on Workloads and In-Flight Processes

Disabling a client affects more than new incoming requests. A client may own background jobs, message queues, webhooks, scheduled tasks, or long-lived connections.

| Component | Action to Consider |
|---|---|
| New API requests | Reject tokens tied to the disabled client. |
| In-flight requests | Determine whether to abort or allow completion at authorization checkpoints. |
| Background jobs | Check client status when workers pick up jobs and before critical side effects. |
| Queue messages | Consumers verify client/grant remains valid at processing time. |
| Scheduled tasks | Halt new scheduled runs for the disabled client. |
| Webhooks/integrations | Stop sending or receiving per policy and prevent continued retries. |
| Long-lived connections | Close connections or check state periodically if early revocation is needed. |
| Local token caches | Purge client-scoped token/credential caches and stop reusing old tokens. |

A job enqueued while a client was active may execute after the client is disabled. Workers must not trust state from message creation time; re-check status before performing important actions.

## 13. Graceful Disable vs. Emergency Disable

Not all situations call for the same level of disruption. Two operational modes can be defined:

| Mode | Behavior | Appropriate Use Case |
|---|---|---|
| Graceful disable | Stop new grants/tokens, wait for existing access tokens to expire per TTL or a defined window; wind down jobs gradually. | Planned client retirement with no signs of compromise. |
| Emergency disable | Block token issuance immediately, revoke grants/refresh tokens, emit invalidation events, and force early resource server status checks. | Credential leak, client compromise, or ongoing risk. |

These modes are system operational policies, not two standard OAuth grant types. Even graceful disable must block new token issuance. Emergency disable must define both online and offline actions to constrain the window for old tokens.

Do not label a disable "emergency" if the system merely stops minting new tokens while still accepting old JWTs until `exp`. Admin UIs should state clearly which revocation levels have taken effect and which components still await confirmation.

## 14. Safe Client Reactivation

Reactivating a client must not simply flip `status` back to `ACTIVE`. If the client was disabled due to credential compromise, treat old credentials as untrusted.

A reactivation procedure may include:

1. Verify the requester and reactivation approval.
2. Confirm the root cause for disabling has been resolved.
3. Rotate client secrets, private keys, or certificates if any exposure risk existed.
4. Review allowed grant types, redirect URIs, audiences/resources, and scopes.
5. Verify client owner, tenant, and operational contacts.
6. Increment `client_authz_version`; never restore an old version.
7. Enable the client after new credentials and policies are ready.
8. Require the application to fetch new tokens; do not restore revoked refresh tokens or token families.
9. Verify resource servers, caches, and workers have received the new state.

Tokens issued prior to disabling must continue to be rejected due to the mismatched version. This prevents old tokens from becoming valid again when the client is re-enabled.

## 15. Auditing and Monitoring Client Disablement

Disabling a client is an important security event. Record:

- `client_id` and before/after states.
- Requesting user or service, authorization used, and timestamp.
- Reason, ticket, incident ID, or approval code.
- Graceful/emergency mode and scope of revoked tokens.
- Before/after `client_authz_version`.
- Counts of invalidated grants, refresh token families, access tokens, or sessions where countable.
- Update status across authorization servers, introspection, resource servers, gateways, and workers.
- Unconfirmed components, propagation errors, and completion timestamp.
- Rotated or revoked credentials/keys via safe reference IDs.

Never log raw client secrets, private keys, certificate private keys, access tokens, refresh tokens, or client assertions. Use safe IDs/fingerprints and metadata needed for investigation.

Useful operational metrics:

- Count of clients in `ACTIVE`, `DISABLING`, and `DISABLED` states.
- Time from disable request to blocking new tokens.
- Time from commit until the last resource server applies the new version.
- Count of token/refresh/exchange rejections due to disabled client.
- Count of grants/tokens still active post-disable per registry/introspection.
- Count of consumers that have not processed events or invalidated caches.
- Count of requests still accepted using old tokens after disable timestamp.

Metric labels should use bounded value sets such as `service`, `grant_type`, `reason_code`, or `result`. Do not attach access tokens, client secrets, `jti`, raw user IDs, or unbounded `client_id` lists to every time series.

## 16. Common Implementation Pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Only hiding client in portal | Client still calls token endpoint directly. | Enforce client state at authorization server. |
| Only deleting client secret | Public keys, certificates, or public clients still use other flows. | Disable client record and all registered authentication methods. |
| Blocking only Client Credentials | Authorization code, refresh, or Token Exchange still issue tokens. | Check client status across all relevant grants/extensions. |
| Failing to revoke refresh tokens/grants | Client keeps getting new access tokens from old refresh tokens. | Revoke grants/token families and check client status on every refresh. |
| Assuming JWTs auto-invalidate when client disabled | Offline resource servers keep accepting JWTs until `exp`. | Use introspection, versioning, denylists, or short TTLs. |
| Relying on client calling RFC 7009 | Compromised clients may not call revocation or lack credentials. | Provide server-side administrative revocation operations. |
| Deleting shared signing key | Unrelated clients' tokens break, causing outage. | Revoke per client/token/grant; use dedicated keys only if explicitly isolated. |
| Caching client status too long | Resource servers keep accepting old tokens. | Invalidate caches, compare versions, and measure propagation delay. |
| Non-idempotent event consumers | Duplicate events flip state or cause side effects. | Use event IDs/versions and idempotent processing. |
| Reactivating with old credentials | Previously leaked credentials work again. | Rotate credentials and increment authorization version. |
| Disabling client while forgetting workers/queues | Stale jobs keep calling APIs or producing side effects. | Re-verify state at execution time. |
| Logging tokens/secrets in audit logs | Creates another secret store vulnerable to theft. | Redact and store safe fingerprints/IDs. |

## 17. Scenario Test Matrix

| Scenario | Expected Result |
|---|---|
| `ACTIVE` client, valid credential, allowed grant | Token endpoint issues token per scope/audience policy. |
| `DISABLED` client sends valid old secret | Token endpoint rejects; no token issued. |
| `DISABLED` client sends validly signed client assertion | Rejected due to client status. |
| Disabled public client sends authorization request | No authorization code created. |
| Authorization code issued before disable, exchanged afterward | Token endpoint rejects per disabled-client policy. |
| Refresh token belonging to disabled client | Rejected and no new access token issued. |
| Token Exchange from disabled client | Exchange rejected. |
| Revoked opaque access token | Introspection returns `active: false`; resource server rejects. |
| Old JWT with future `exp` after client version changed | Resource server rejects when version check is enforced. |
| Offline JWT without instant revocation | Confirm maximum acceptance window matches defined TTL. |
| Duplicate `ClientDisabled` event delivered | Consumer is idempotent; state does not flip. |
| Resource server has not received event | Online/version check or fail-closed behavior per policy. |
| Background job runs after disable | Worker re-checks state and skips unauthorized side effects. |
| Client reactivated with new credential | New tokens issued; old tokens continue to be rejected. |
| Audit trail | Disable/enable logs actor, target, scope, reason, and outcome; no raw tokens. |

Tests should cover every token issuance flow the client actually uses: client credentials, authorization code, refresh, token exchange, and OIDC login if applicable. Beyond status codes, verify no new tokens are issued, grants/token families are updated, and resource servers actually reject old tokens per policy.

## 18. Implementation Checklist

**Authorization Server and Client Registry**

- Explicit client states and consistent data source across nodes.
- Block new tokens immediately upon client transition to `DISABLING`.
- Check status at authorization endpoint, token endpoint, refresh, and Token Exchange.
- Disable all client authentication methods.
- Revoke grants, refresh token families, and access tokens per system capability.
- Provide server-side administrative actions without relying on the client calling revocation.

**Resource Server and Dependencies**

- Identify access token's client via trusted claims/introspection.
- Validate client status/version per revocation requirements.
- Provide cache invalidation and propagation metrics.
- Fail closed on sensitive flows when state cannot be verified.
- Never mistakenly revoke shared signing keys or shared credentials.

**Workloads and Operations**

- Stop jobs, queue consumers, webhooks, and integrations per policy.
- Provide graceful and emergency modes with well-defined behavior.
- Record audits, correlation IDs, and disable reason.
- Never log verbatim tokens or secrets.
- Reactivation requires fresh credentials if compromise risk exists and increments version.
- Include negative tests across all grants and old tokens.

## 19. Conclusion

Disabling a client is an OAuth client lifecycle management operation to halt authorization and control use of issued tokens. A complete implementation must block new grants, authorization code exchanges, client credentials, refreshes, and Token Exchanges; disable credentials; revoke associated grants/tokens; and ensure resource servers recognize the client's state.

The most important detail is handling existing access tokens. Opaque tokens can be checked via introspection; offline-verified JWTs require additional mechanisms such as client authorization versions, denylists, or short TTLs to constrain the risk window. The disable workflow must also address caches, event propagation, background jobs, auditing, and reactivation. Doing so ensures disabling a client takes effect within the right scope, avoids disrupting other clients, and prevents old credentials from continuing to grant access.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client registration context, client authentication, grants, token endpoint, and error responses.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer access token usage and resource authentication errors.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): endpoint for revoking access and refresh tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): querying token state via the `active` attribute.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging subject and actor tokens for new tokens.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile, including the `client_id` claim.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth 2.0 security recommendations, including token and client protection.
