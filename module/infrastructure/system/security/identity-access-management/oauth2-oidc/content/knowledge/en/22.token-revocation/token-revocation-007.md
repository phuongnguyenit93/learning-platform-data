# Disabling Accounts, Clients, or Resource Permissions

In OAuth 2.0 and OpenID Connect (OIDC), access may need to be terminated when a user leaves the organization, an account is locked, a client is compromised, a device is lost, or a permission on a resource is revoked. Marking an account as disabled in the identity management system does not guarantee that access tokens already held across services will stop working immediately. Similarly, revoking a token does not automatically delete all sessions, local permissions, or copies of data that the client already received.

Safe disabling requires coordinating multiple layers: the identity management system establishes account status; the Authorization Server (AS) stops issuing permissions and revokes grants/tokens; Resource Servers (RS) reject disabled credentials or permissions; applications terminate sessions and handle data per policy. The scope to disable must be clearly defined: a user, a client, a grant, a token family, or only a single permission on a single resource.

## 1. Distinguishing Objects to Disable

The following objects have distinct lifecycles and impacts:

| Object | Meaning | Example Disable Reason |
|---|---|---|
| User account | Human identity in the user directory or OP. | Employee offboarding, account takeover, policy violation. |
| Client | Application, service, or workload registered with the AS. | Compromised client secret/private key, application decommissioned. |
| Authorization grant/consent | Permission granted by a user or administrator to a client. | User withdraws consent, administrator removes app permissions. |
| Access token | Short-lived credential used to call a resource server. | Token leaked or needs immediate blocking. |
| Refresh token/token family | Credential used to obtain new access tokens; a family may include successive refresh tokens from rotation. | Replay detected, device lost, logout, or deprovisioning. |
| Resource permission | Permission to access a specific API, tenant, project, file, or record. | User removed from group, document ownership changed, sharing expired. |
| Application session | Local login session managed by the RP/application. | Logout, account lock, risk-level change. |

Do not conflate these actions. Locking an account may require stopping all sessions and grants for that user; revoking one consent may affect only one client; removing read access on one document may affect only that resource without ending the entire login session.

## 2. Disabling User Accounts

When a user account is disabled, the system must prevent new logins and decide how to handle existing sessions, grants, and tokens. A disabled state in a directory or OP is not automatically known by every RS, especially when RSs verify JWTs offline.

Typical workflow:

1. The authoritative system transitions the account to a disabled/blocked state and records timestamp, reason, and the person or system acting.
2. The OP rejects new authentication attempts and stops issuing authorization codes or tokens for the account.
3. Related refresh tokens, grants, or consents are revoked per policy scope.
4. SSO sessions and managed RP/application sessions are terminated where supported by integration mechanisms.
5. Account status is communicated to RSs or policy systems via introspection, events, or reliable synchronization.
6. RSs reject new requests when the subject is disabled, even if self-contained access tokens have not yet expired, when policy requires immediate blocking.
7. Resource permissions, data, downstream accounts, and other credentials are handled via deprovisioning workflows.
8. Audits are recorded and enforcement across critical systems is verified.

For high-risk actions such as locking an account due to suspected compromise, prioritize revocation speed. Sessions and refresh tokens may need immediate invalidation, emergency events sent to RSs, and current status checks enforced rather than waiting for access tokens to expire.

### Temporary Suspension vs. Account Deletion

Temporary suspension and account deletion are two distinct states. A suspended account may be re-enabled after an incident is resolved; a deleted account may require deprovisioning and data handling under retention obligations. Systems should store state, reason, and change timestamps separately so a deprovisioned account is never accidentally re-activated.

Do not simply delete the user record from the database immediately upon request. The system may need to retain a minimal identifier/tombstone to recognize and block stale tokens, sessions, or events while completing audits and data lifecycle policies.

## 3. Disabling Clients or Workloads

A client must be disabled when an application is no longer trusted, credentials are leaked, a workload is decommissioned, or application permissions were misconfigured. Disabling a client at the AS generally stops client authentication and new token requests, but does not guarantee all already-issued access tokens are rejected instantly.

The workflow should include:

- Disabling the client registration or workload identity at the AS/identity platform.
- Revoking associated client secrets, private keys, certificates, or federated trusts.
- Revoking grants, refresh tokens, and token families bound to the client per policy.
- Stopping compromised workloads, jobs, runners, or instances.
- Notifying RSs to block the disabled client ID or actor identity.
- Rotating credentials of other clients if they shared secrets/keys and may be at risk.
- Reviewing audit logs to identify accessed tokens and resources.

Each workload should have its own client identity and credentials scoped by application, environment, and trust boundary. If multiple services share a single client credential, disabling one service can disrupt the others and makes it difficult to determine which requests to block.

Do not confuse disabling a client with revoking a user's permissions. A client may serve many users; disabling the client can block the entire application, whereas revoking a user grant only affects one user's delegation to that client.

## 4. Revoking Permissions on a Specific Resource

Not every permission change requires disabling an account or all tokens. For instance, a user is removed from a project, a document changes owner, or a sharing grant expires. In such cases, the RS must evaluate current permissions on the resource when handling requests.

An access decision may depend on:

- Subject: the requesting user or workload.
- Actor/client: the application or service making the request.
- Action: read, write, delete, share, or export.
- Resource: specific file, project, tenant, record, or API.
- Relationship: ownership, membership, delegated access, or sharing permission.
- Context: account status, session, device, and risk level.
- Policy version/current state: current permissions in the authoritative system.

For example, Alice holds an access token with scope `documents.read`. When Alice is removed from the group sharing document D-42, the token may remain unexpired and the scope still valid at the API level. The Documents API must check current membership/relationships and deny reading D-42. There is no need to revoke all of Alice's tokens if only permission on this document changed and policy allows checking at the resource server.

### Scopes Do Not Replace Object-Level Permissions

A scope such as `documents.read` typically authorizes calling document-reading functionality within the application's scope. It does not prove the subject can read every document. If an RS only checks scope, permissions revoked from a resource can still be exercised until the token expires.

For resource permissions that change frequently, RSs should query current policies/relationships or use short-TTL caches with invalidation. Never cache ownership or membership indefinitely.

## 5. OAuth Token Revocation Endpoint

RFC 7009 defines the token revocation endpoint so clients can request the AS to revoke tokens. The client sends the token to revoke and may include `token_type_hint`. The AS must authenticate the client according to rules applicable to the client type and endpoint.

Example request:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: identity.example.net
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

token=<token-value>&token_type_hint=refresh_token
~~~

Key points:

- Send requests over TLS; tokens are credentials so never place them in URLs or logs.
- Use the exact published/configured revocation endpoint for the AS.
- Confidential clients must authenticate using their registered method; public clients send their client identifier per AS requirements without a shared secret.
- `token_type_hint` is only a hint to help the AS locate the token; it does not replace token verification.
- Per RFC 7009, a successful response does not reveal whether the token was valid or already revoked; clients must not rely on the response to infer detailed state.
- Per RFC 7009, when the revoked token is a refresh token, the AS SHOULD also revoke access tokens based on the same authorization grant. When the revoked token is an access token, the AS MAY revoke the corresponding refresh token. This is related-grant behavior; clients must still understand the provider's actual policy and capabilities.

Example success response:

~~~http
HTTP/1.1 200 OK
Content-Length: 0
~~~

The AS returns success even if the submitted token is invalid or already revoked, to avoid creating an oracle revealing token state. Clients should treat a successful response as confirmation that the revocation request was processed by the endpoint per protocol, not as proof that every RS updated state immediately.

## 6. Revoking Refresh Tokens and Token Families

Refresh tokens can outlive access tokens and let clients acquire new access tokens. When long-term access must be blocked, revoking refresh tokens is usually essential because as long as a refresh token remains active, the client can keep obtaining new access tokens.

If the AS supports refresh token rotation, each use of a refresh token issues a successor token and invalidates the previous token. Related tokens may be managed as a token family or grant lineage.

When an old refresh token is detected being reused after rotation, the AS can treat this as a sign of token copying and revoke the entire family. Specific policies must be published and consistently enforced; clients must handle re-authentication prompts when a family is revoked.

A family revocation flow may include:

1. Identifying the grant/family tied to the subject, client, and device.
2. Invalidating the current refresh token and subsequent tokens in the family.
3. Preventing the family from minting new access tokens.
4. Revoking related access tokens if the AS supports cascading or RSs have state-checking mechanisms.
5. Ending corresponding RP/application sessions.
6. Recording reason, timestamp, and replay detection signals.

Not every AS represents families in the same way or exposes a dedicated API to revoke a family. If the provider only supports revoking a single refresh token, determine how to revoke related grants/sessions and how RSs block unexpired access tokens.

## 7. Limitations of Revoking JWT Access Tokens

JWT access tokens typically contain self-contained claims and signatures. RSs can verify tokens offline using public keys without querying the AS on every request. This improves scalability but creates a limitation: when the AS revokes a token or disables a user/client, RSs do not automatically learn of the change if they only check signatures and expiration.

Example:

1. Alice receives a JWT access token with `exp` in 20 minutes.
2. An administrator disables Alice's account and revokes her refresh token at minute 5.
3. The JWT still has a valid signature and `exp` has not arrived.
4. The RS only verifies signature, issuer, audience, and `exp`, so it keeps accepting the token until expiration.

This is not necessarily a cryptographic bug; it is a consequence of the offline verification model. If immediate invalidation is required, the RS needs additional state mechanisms:

- Introspection for tokens the AS can mark inactive.
- Denylist by `jti` or token identifier, if tokens carry identifiers and a reliable denylist distribution mechanism exists.
- Account/client status lookup or policy check at the authoritative system.
- Event-driven invalidation so RSs receive revocation signals.
- Short access token lifetimes to bound exposure windows when instant checks are absent.

No single mechanism fits every system automatically. Determine revocation time targets, availability requirements, AS load, and the consequences if a revoked token remains accepted for several minutes.

## 8. Introspection and Token Status

RFC 7662 defines the introspection endpoint for RSs to ask the AS about token status. The AS may return `active`, `scope`, `client_id`, `sub`, `aud`, `exp`, and other claims per profile.

Example response:

~~~json
{
  "active": true,
  "scope": "documents.read",
  "client_id": "document-portal",
  "sub": "user-42",
  "aud": ["documents-api"],
  "exp": 1796400000
}
~~~

When a token is revoked or the subject/client is no longer permitted under introspection policy, the AS can return `active=false`. RSs should only use the introspection endpoint of a trusted issuer, authenticate the RS, transmit tokens over TLS, and avoid logging tokens.

Introspection increases state freshness at the cost of a network dependency. RSs may cache results briefly; longer TTLs slow down enforcement of revocation changes. For sensitive APIs, use very short TTLs or check status directly on critical operations.

`active=true` does not automatically authorize a request. The RS must still verify audience, scope, subject, actor, tenant, and resource permissions. Introspection confirms token status; authorization remains the RS's responsibility.

## 9. Propagation: How Every Resource Server Learns Access Was Revoked

In systems with multiple APIs, gateways, caches, and downstream services, a disable/revoke event must reach all enforcement points. If only the AS is updated, RSs verifying JWTs offline may continue accepting old tokens.

Common approaches:

| Mechanism | How It Works | Trade-off |
|---|---|---|
| Per-request introspection | RS asks AS for token status on each request. | Fresh state, but increases latency and AS dependency. |
| Short introspection cache | RS caches `active`/status for a small TTL. | Reduces load; maximum revocation delay bound by TTL and propagation. |
| Denylist | RS checks token ID or `jti` against a blocked list. | Can block rapidly; requires consistent distribution, storage, and cleanup. |
| Event/pub-sub | AS or identity platform publishes disable/revoke events to RSs. | Near real-time; requires event authentication, retries, and disconnect handling. |
| Account/client status lookup | RS checks subject/client status at authoritative system. | Identity-level control; adds dependency and needs sensible caching. |
| Short token lifetime | Tokens expire rapidly on their own. | Simple; not instant revocation and may raise token issuance frequency. |

A system can combine multiple mechanisms. For example, use short-lived JWTs for normal requests, events to disable clients/users, and introspection or status checks for funds transfers, data deletion, or administrative permission changes.

### Protecting the Event Channel

Revoke/disable events directly impact access rights, so event sources must be verified:

- Use mTLS, signed events, or service-to-service credentials per contract.
- Include event ID, issuer, subject/client/resource, timestamp, and version.
- Prevent replay and process idempotently; receiving duplicate events must not trigger unintended repeated side effects.
- Provide retries, dead-letter queues, and reconciliation when an RS misses events.
- Never allow arbitrary callers to emit user or client disable events.
- Audit event enforcement outcomes at critical RSs.

If events arrive out of order, RSs need explicit versioning or timestamp rules. An older event must never re-enable permissions revoked by a newer event.

## 10. Revoking Resource Permissions Without Revoking All Tokens

When only a permission on a specific resource changes, revoking all of a user's tokens can cause unnecessary disruption. Instead, the RS should evaluate current policies and relationships at request time.

Example: Bob remains an active user with a `documents.read` token, but an administrator removes Bob from project P-9. The Project API must deny access to project P-9 as soon as the membership change takes effect. Bob's token can still be used to read project P-2 if that permission remains valid.

Implementation patterns:

- **Centralized policy decision:** RS queries a policy service for subject/action/resource.
- **Relationship-based authorization:** RS verifies ownership, membership, and sharing relations.
- **Versioned permissions:** token or request carries a version, which the RS compares with the current version.
- **Event invalidation:** when permissions change, related permission caches are purged or updated.
- **Short-lived authorization cache:** caches only retain decisions for an acceptable window.

If resource permissions are embedded inside JWT claims, remember that claims are a snapshot from issuance time. When permission is revoked, old tokens still carry old claims. Do not use long-lived snapshots as the sole decision source for rapidly changing permissions.

## 11. Multi-Layer Disabling in a Deprovisioning Workflow

When an employee leaves, the workflow should not stop at disabling the account in the OP. It may need to:

1. Disable the user account and block new authentications.
2. Revoke consents/grants and refresh tokens of related clients.
3. End SSO sessions and application sessions per integration capabilities.
4. Block current access tokens at RSs within the revocation time target.
5. Remove roles, group memberships, tenant memberships, and resource permissions.
6. Disable client/workload credentials if a compromise involves workloads.
7. Deprovision downstream application accounts via SCIM, events, or admin APIs.
8. Revoke API keys, certificates, SSH keys, or other non-OAuth/OIDC credentials within offboarding scope.
9. Retain minimal tombstones/audits to prevent accidental account recreation.
10. Confirm critical systems have applied changes and handle partial failures.

Steps can run in parallel if independent, but state must be tracked. A deprovisioning workflow must handle temporarily unavailable downstream systems, retry with bounds, and alert when revocation remains incomplete.

## 12. Revocation Time and Operational Targets

"Immediate revocation" must be translated into measurable targets. For example, an organization may specify:

| Change Type | Enforcement Target | Suitable Mechanism |
|---|---|---|
| Compromised client credential | Block new token requests immediately; block APIs within seconds/minutes per risk. | Disable client/key, emergency event, denylist, or status check. |
| Compromised user account | Block new logins and active sessions/tokens per incident SLA. | Disable account, revoke grants/families, events, and introspection. |
| Consent revoked | Stop issuing new tokens; RSs halt access within policy deadline. | Revoke grant/refresh token, status propagation. |
| Read permission on a resource removed | Enforce on next request or within a very short TTL. | Policy/relationship check and cache invalidation. |
| Normal access token expiration | Expire naturally per `exp`. | Token lifetime and time validation. |

SLA figures must reflect sensitivity, architecture, and system capabilities. Crucially, measure the time from when the change is recorded until all critical RSs reject prohibited requests, rather than merely measuring when the revocation API returns.

## 13. Fail-Open, Fail-Closed, and Behavior During State System Failures

When the AS, introspection endpoint, policy service, or event bus is unavailable, RSs need explicit policies:

- **Fail-closed:** reject requests if required state cannot be verified. Suitable for high-risk resources or operations.
- **Bounded fail-open:** continue using verified cache entries within an approved maximum TTL. Suitable only when consequences and delay windows are accepted.
- **Degraded mode:** allow low-risk operations or read-only access to certain data while blocking sensitive actions.

Network timeouts must never silently cause APIs to bypass revocation or policy checks. Fail-open/fail-closed decisions must be defined per endpoint, data type, and risk level, documented, and tested.

## 14. Audit and Revocation Evidence

Audits must help answer:

- Who or which system requested the disable/revoke action?
- Which object was affected: user, client, grant, token family, or resource permission?
- What were the reason and timestamp of the change?
- Did the AS stop issuing new tokens?
- Which RSs received and enforced the new state?
- Are any sessions, tokens, or caches still capable of granting access?
- Were any requests accepted after the time they should have been blocked?

Never log full access tokens, refresh tokens, client secrets, or private keys. Subject/client/resource IDs, token identifiers like `jti` if present, grant IDs, event IDs, timestamps, reasons, and processing outcomes can be logged.

Illustrative event:

~~~json
{
  "event": "authorization_access_disabled",
  "target": {
    "type": "user",
    "issuer": "https://identity.example.net",
    "subject": "user-42"
  },
  "reason": "employment_ended",
  "requested_at": "2026-12-04T09:30:00Z",
  "actions": {
    "account_disabled": true,
    "refresh_grants_revoked": true,
    "application_sessions_terminated": true,
    "resource_servers_notified": true
  }
}
~~~

This is an illustrative structure, not a mandatory OAuth/OIDC schema. Actual action outcomes must be confirmed from the respective systems—never mark `true` solely because a request was sent.

## 15. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Only disabling the account at the OP | JWTs or local sessions may continue working. | Coordinate grant/token revocation and propagation to RSs. |
| Revoking only access tokens while keeping refresh tokens | Clients can obtain new access tokens. | Revoke related refresh tokens/families or grants. |
| Assuming revocation endpoint 200 proves all RSs blocked access | Clients misjudge propagation state. | Track enforcement confirmation at each RS; RFC 7009 is not a system-wide ack. |
| Only deleting a JWK or removing a key from JWKS to revoke tokens | RSs caching old keys can still verify JWTs. | Combine status checks, denylists, events, and token lifetimes. |
| Using offline JWTs while demanding instant revocation | RSs do not know tokens were revoked. | Use introspection, denylists, status lookups, or event invalidation. |
| Revoking all tokens when only one resource permission changed | Causes wider disruption than necessary. | Evaluate policies/relationships at the resource server. |
| Caching permissions for too long | Removed permissions stay enforced. | Use short TTLs, versioning, and cache invalidation. |
| Unauthenticated revoke events | Attackers could lock users/clients or alter permissions. | Authenticate sources, prevent replay, and audit events. |
| Ignoring duplicate or out-of-order events | Permission states can be overwritten or re-enabled. | Use idempotency keys, versions, and monotonic state transitions. |
| Ignoring downstream failures | Partial deprovisioning occurs while reporting completion. | Use retries, dead-lettering, reconciliation, and per-system status reporting. |
| Sharing client credentials | Difficult to isolate and revoke a single affected workload. | Separate client identities and credentials per workload/environment. |

## 16. Disabling Checklist

Before operating disable/revoke workflows, verify:

- Affected users, clients, grants, token families, and resource permissions can be clearly identified.
- Disabling a user blocks new authentications and triggers session/grant handling per policy.
- Disabling a client blocks new tokens and revokes associated credentials.
- Refresh tokens and token families are handled so they cannot keep minting access tokens.
- Unexpired access tokens have a blocking mechanism aligned with revocation latency targets.
- RSs check current state or policy when needed rather than relying solely on JWT signatures.
- Resource-level permissions are checked separately; avoid broad revocations if only one relationship changed.
- Events are authenticated, replay-protected, idempotent, and have retry/reconciliation.
- Caches have clear TTLs and invalidation.
- Fail-open/fail-closed policies exist per risk level.
- Audits record actor, target, reason, time, and enforcement outcome.
- Full tokens or secrets are never written to logs.
- Tests cover old tokens, refresh token replay, disabled clients, disabled users, and removed resource permissions.

## 17. Key Principles to Remember

1. Disabling a user, disabling a client, revoking a grant/token, and removing a resource permission are distinct actions.
2. Disabling an account prevents new authentications but does not automatically stop all JWTs or RP sessions.
3. Revoke refresh tokens/grants to prevent clients from continuing to obtain new access tokens.
4. RFC 7009 provides a revocation endpoint; a success response does not prove every Resource Server has enforced revocation.
5. Self-contained JWTs may remain valid until `exp` if RSs perform no additional state checks.
6. Introspection, denylists, event invalidation, status lookups, and short token lifetimes can work together to meet revocation goals.
7. Scopes do not replace resource permissions; ownership/membership changes must be enforced by RSs per current policy.
8. Token families and refresh-token rotation help detect replay and revoke related token chains per AS policy.
9. Deprovisioning must cover sessions, tokens, client credentials, downstream permissions, and data per policy.
10. Measure time from disable/revoke request until RSs actually reject requests, not just AS response latency.

A reliable disabling process must identify the exact target to block, prevent issuing new credentials, propagate state to permission enforcement points, and verify outcomes. When users, clients, grants, and resource permissions are managed independently, a system can revoke fast enough during incidents without disrupting unrelated access.
