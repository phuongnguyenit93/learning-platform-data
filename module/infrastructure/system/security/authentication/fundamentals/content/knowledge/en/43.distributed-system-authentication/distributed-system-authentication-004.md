# Session Consistency — Maintaining Consistent Authentication Session State in Distributed Systems

## 1. What is Session Consistency?

**Session consistency** is the ability of components within a distributed system to make compatible decisions about the state of an authentication session. When a user logs in, renews a token, logs out, changes their password, or has permissions revoked, every node responsible for verifying sessions must observe the appropriate state within the timeframes and guarantees promised by the system.

For example, a user logs into an application in region A. The session is stored in a shared store and several nodes cache session information. Later, the user clicks Logout in region B. If region A continues accepting the session from a stale cache, the user believes they have logged out while the session can still access data. This is a consistency failure with direct security impact.

In the **Authentication in Distributed Systems** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, session consistency connects credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners must model trust boundaries across gateways, identity providers, session stores, caches, and resource servers; understand state propagation latency; and design secure logout, revocation, refresh, and failover.

**Session consistency is not merely keeping display data in sync.** It determines whether a node continues to trust a session that has expired, been revoked, or no longer meets assurance requirements. A system may tolerate slight consistency delays for display data, but cannot arbitrarily tolerate the same delays for critical security decisions.

## 2. Why Is Authentication Session State Hard to Keep Consistent in Distributed Systems?

A simple application can store sessions in the memory of a single process. When scaling to multiple instances, regions, or microservices, session state may reside in many places:

- Central session store or database.
- Local caches on individual application nodes.
- API gateways or reverse proxies.
- Identity providers and federation systems.
- Resource servers or internal services.
- Browser cookies, mobile secure storage, or token clients.
- Refresh token families and already-issued access tokens.

These components may receive updates at different times. Networks may be slow, messages may be delayed or duplicated, caches may not yet have reached TTL, a region may lose connectivity, and two requests may update the same session concurrently.

For example, a session is active across two regions. The user changes their password in region A. Region A increments the security version and revokes old sessions; region B reads from a replica that has not yet received the update. If region B accepts the old session, the password change has not taken security effect system-wide.

## 3. Which States Need Consistency?

Not all session-related data carries the same criticality. Clearly identify authoritative state and where checks are needed:

| State | Impact if Stale |
| --- | --- |
| Session active/revoked/expired | Nodes may continue allowing a revoked session. |
| Account active/suspended/disabled | Suspended users still retain access. |
| Credential status | Revoked passkeys, certificates, or API keys remain accepted. |
| Authentication time and assurance | Sensitive operations may rely on overly old or weak authentication. |
| Session version/security epoch | Old sessions may fail to be invalidated after password reset or incident response. |
| Refresh token family status | Revoked refresh tokens continue issuing new access tokens. |
| Role, scope, and tenant membership | Revoked or changed permissions have not taken effect at resource servers. |
| Pending MFA/challenge state | Used or expired challenges may be accepted again. |
| Logout/revocation event | A node has not received the event and continues trusting the session. |

Some attributes can be cached longer, such as display names. Revocation status, account suspension, token families, and permissions on sensitive resources typically require higher freshness. Policies must specify which fields may be stale and for how long.

## 4. Trust Boundaries and Distributed Session Architecture

A typical architecture involves multiple components participating in verification:

~~~mermaid
flowchart LR
    U["Browser / Mobile"]
    G["API Gateway"]
    A1["Application node A"]
    A2["Application node B"]
    R1["Resource service"]
    IDP["IdP / Auth service"]
    SS[("Authoritative session store")]
    C1[("Local cache A")]
    C2[("Local cache B")]
    E["Revocation event bus"]
    U --> G
    G --> A1
    G --> A2
    A1 --> SS
    A2 --> SS
    A1 <--> C1
    A2 <--> C2
    IDP --> SS
    SS --> E
    E --> C1
    E --> C2
    A1 --> R1
    A2 --> R1
~~~

The session store or identity management system is the authoritative source for session state. Caches reduce latency but are merely time-bounded copies. An event bus propagates changes, yet message delivery does not automatically guarantee every consumer has processed them successfully.

The gateway may verify tokens or sessions before forwarding requests. Resource services must also understand the trust boundary: if they trust user headers forwarded by the gateway, they must authenticate the gateway and protect the gateway-to-service channel; if services verify tokens themselves, they need corresponding trust configurations and revocation policies.

Never let browsers assert active session status or security version. Cookies carry only a session identifier or token; status and permissions must be verified server-side.

## 5. Session Consistency and Data Consistency Models

Distributed systems offer several consistency models. Choose models based on security impact, latency, and fault tolerance:

| Model | Characteristics | Considerations for Sessions |
| --- | --- | --- |
| **Strong/linearizable consistency** | Every read/write observes a single valid global order at a linearization point. | Suitable for revoking, consuming challenges, or updating security versions requiring immediate effect, though it can increase latency and depend on quorum. |
| **Sequential consistency** | Every node sees the same order of operations, though that order need not align with real time. | May suit some sequential flows; evaluate whether security requirements demand immediate real-time effect. |
| **Causal consistency** | Causally related operations are observed in the right order. | Useful when logout/revocation and dependent operations propagate via events, though unrelated operations may still reorder. |
| **Eventual consistency** | Replicas converge if no new updates occur and the system recovers. | Use for low-sensitivity metadata; evaluate the window during which old sessions remain accepted. |
| **Read-your-writes/session consistency** | A client sees updates it performed itself per system semantics. | Helpful for UX after logout or security changes, though it does not guarantee other nodes see the update yet. |

There is no requirement to use strong consistency for every attribute. A common pattern uses an authoritative source with high consistency for security changes, while caches/replicas serve reads with bounded TTLs and invalidation. If eventual consistency is used, the stale window must be quantified and explicitly accepted.

## 6. Strong Consistency, Quorum, and Availability

A revocation operation may require writing to a quorum system or transaction ensuring the update is committed before reporting success. When a region loses connectivity, the system may need to reject sensitive operations rather than writing state locally and letting other regions continue accepting old sessions.

Under CAP principles, during a network partition, a distributed system must choose between consistency and availability for the affected operations. This does not mean the entire system must stop operating. Requests can be classified:

- Sensitive operations needing the latest revocation state: fail closed or require verification via the authoritative source.
- Low-sensitivity operations may accept cached state within a defined TTL.
- Read-only requests for public data may continue per availability policy.
- New logins may be restricted if account/credential status cannot be checked.

Do not use a blanket "fail open" for all requests when the session store fails. Policy must vary by resource/action and risk level.

## 7. Sticky Sessions Do Not Solve Session Consistency

Sticky sessions or session affinity try to route a client's requests to the same application node. They may reduce cache misses and keep state local, but they do not solve:

- Users switching to another device or network.
- Nodes restarting or scaling down.
- Load balancers routing to another node.
- Sessions being revoked from an admin console or IdP.
- Multiple services verifying the same session.
- Failing over to another region.

Sticky sessions are a routing optimization, not a source of truth for security state. If using local in-memory sessions, explicit replication, failover, and invalidation strategies are needed. Typically, a shared session store or token validation with revocation mechanisms is easier to manage.

## 8. TTL, Caching, and the Stale Window

Session caching reduces load on the session store but creates a period during which stale state remains trusted:

1. An active session is cached on node A.
2. The user logs out or an admin revokes the session in the store.
3. The revocation event has not yet reached node A.
4. Node A continues accepting the cached active state until the cache expires or is invalidated.

With a 5-minute TTL, the stale window can approach 5 minutes if an event is lost and no other revalidation occurs. TTLs do not guarantee propagation if caches can be refreshed from a stale replica.

### Choosing TTL by Risk

| Operation Type | Design Direction |
| --- | --- |
| Reading low-sensitivity content | Short caching may be acceptable if the threat model allows. |
| Viewing sensitive personal data | Shorter TTL; check account/session state per policy. |
| Changing passwords, MFA, recovery, or payouts | Read authoritative state close to commit time. |
| Administering roles/tenants | Revalidate membership and authorization immediately before action. |
| Revoking sessions/tokens after compromise | Requires fast propagation, status versioning, or denylists/introspection. |

There is no single default TTL. Define targets such as maximum revocation propagation time, measure actual performance, and alert when SLAs are breached.

## 9. Revocation Events and Cache Invalidation

When a session is revoked, the system can emit an event containing:

- Session ID or pseudonymized reference.
- Principal/account reference.
- New session version or security epoch.
- Timestamp and reason code.
- Event ID and sequence/version so consumers can detect duplicates or gaps.

Events must not contain cookies, access tokens, refresh tokens, or secrets. Consumers must be idempotent: processing the same event multiple times must not corrupt state.

### Transactional Outbox

If an application writes `session revoked` to the database and then separately publishes a message, the process might crash between the two operations. The database is updated, but the event is never sent; caches remain active.

The transactional outbox pattern solves this by writing session state and the outbox event within the same database transaction. A worker reads the outbox and publishes with retries. Consumers still need idempotency and reconciliation when events are lost or consumers experience downtime.

~~~mermaid
sequenceDiagram
    participant A as Auth service
    participant DB as Session DB + outbox
    participant W as Outbox worker
    participant B as Event bus
    participant C as Cache consumer
    A->>DB: Transaction: revoke session + insert outbox
    DB-->>A: Commit
    W->>DB: Read unpublished event
    W->>B: Publish revocation event
    B-->>C: Deliver event
    C->>C: Invalidate cache idempotently
    C-->>B: Acknowledge
    W->>DB: Mark published
~~~

Outbox prevents losing events between database commit and publish, though it does not make the event bus strongly consistent. Retries, dead-letter handling, consumer lag monitoring, and reconciliation are still required.

## 10. Session Version and Security Epoch

An effective way to invalidate multiple sessions is tying sessions to an account's security version:

- The account has a current **security epoch** or session version.
- When creating a session, the server records the current version in the session.
- Upon password reset, compromise handling, or revoking all sessions, the server increments the version.
- Each time a session is verified, the server compares the session's version against the authoritative version or a cache with controlled TTL.
- If the versions differ, the old session is rejected.

Example:

~~~text
Account:
    principal_id: user-204
    security_epoch: 18

Session:
    session_id: opaque-random-id
    principal_id: user-204
    security_epoch: 17
    status: active

Validation:
    session.security_epoch == account.security_epoch
~~~

In this example, the session carrying epoch 17 is rejected because the account has incremented to 18.

Security epochs allow revoking many sessions without updating every session record. However, they are effective only if verifiers receive the new epoch within the promised boundary. If the epoch is cached too long, old sessions remain accepted during the stale window.

Separate versions can be maintained per credential or tenant if finer-grained revocation is needed. Avoid a single counter that unintentionally invalidates too many sessions.

## 11. Logout in Multi-Node Systems

Logout typically involves multiple actions:

1. Clear client cookies or tokens.
2. Mark the server-side session revoked.
3. Revoke refresh token families or grants if policy requires.
4. Emit a revocation event to invalidate caches.
5. Update the security epoch if logging out all sessions.
6. Record audit logs and notify if compromise is suspected.

Clearing browser cookies does not revoke the server-side session. If a cookie was copied earlier, an attacker can still use it until the server rejects it. Conversely, revoking server-side while the client keeps the cookie is not a vulnerability if every verifier checks state; however, the UI should clear cookies to avoid useless retries.

### Logout Current Session vs. Logout All Sessions

These two operations require different semantics:

- **Logout current session:** revoke one specific session ID and associated tokens per policy.
- **Logout all sessions:** increment the security epoch or revoke all sessions for the principal.
- **Logout from one device:** identify the device binding and sessions belonging to that device; never rely solely on a client-supplied device name.

With SSO, logging out of an RP does not necessarily log out of the IdP or other RPs. Front-channel/back-channel logout, token revocation, and federated session semantics must be defined according to the protocol in use.

## 12. Refresh Token Rotation and Concurrent Refresh

Refresh tokens are commonly used to issue new access tokens. With rotation, each successful refresh invalidates the old token and issues a new one. This helps detect token reuse, but creates challenges under concurrent requests.

Example:

1. A mobile app sends two refresh requests nearly simultaneously with token R1.
2. Request A wins; R1 is consumed and R2 is issued.
3. Request B arrives late with R1.
4. The server might treat B as reuse and revoke the entire token family.
5. A legitimate user is logged out simply due to a race in the app.

### Required Design

- Explicit token family ID and token states.
- Consume the old token and create the new token in an atomic transaction.
- Client-side single-flight coordination to avoid parallel refreshes where possible.
- Carefully designed grace/retry semantics that do not open the door to replay.
- Reuse detection based on token family and risk context.
- Family revocation when evidence indicates token cloning per policy.
- Synchronize refresh results so multiple app workers do not spawn two inconsistent token branches.

Never allow old refresh tokens to be reused indefinitely just to avoid concurrency errors. If a grace window exists, bound it tightly by time, client/session binding, and clear semantics, and evaluate how attackers could exploit it.

## 13. Self-Contained Access Tokens and Revocation

Self-contained JWT access tokens allow resource servers to verify signatures, issuer, audience, expiry, and scope without querying the authorization server on every request. This lowers latency and raises availability, though issued tokens may remain accepted until expiration if resource servers lack supplementary revocation mechanisms.

Strategies:

| Strategy | Advantages | Trade-offs |
| --- | --- | --- |
| Short-lived access tokens | Limits how long old tokens remain valid. | More frequent refreshes; not immediate revocation. |
| Token introspection | Resource server queries token status at the authorization server. | Adds network dependency and latency; requires TTL caching. |
| Denylist/revocation list | Rejects specific revoked tokens. | Requires state distribution and size/retention management. |
| Security epoch/version claim | Rejects tokens carrying older versions. | Requires reading new versions or caching with stale bounds. |
| Sender-constrained tokens | Reduces usability of tokens by parties not holding the key. | Does not replace revocation; requires proof validation at resource server. |

Never claim JWTs cannot be revoked. JWTs can be controlled via short expiries, introspection, denylists, or version checks; the choice depends on latency, scale, and revocation immediacy requirements.

## 14. Clock Skew and Expiration Times

Sessions and tokens typically carry timestamps such as issued-at, not-before, expiry, last-authenticated, and idle timeout. Nodes may have skewed clocks:

- Node A thinks the token is not yet expired.
- Node B thinks the token has expired.
- Session store and application nodes compute idle timeouts differently.
- Refresh token rotation applies different times across regions.

Use reliable time synchronization and set bounded clock-skew tolerances. Never widen tolerances excessively to hide clock failures. For sensitive operations, use authoritative timestamps and clear semantics; never trust client-asserted timestamps to extend sessions.

### Absolute Timeout vs. Idle Timeout

- **Absolute timeout:** caps total session lifetime, regardless of activity.
- **Idle timeout:** caps time without valid activity.
- **Authentication freshness:** the most recent time the user genuinely authenticated.

These three concepts are distinct. Continuous API requests do not necessarily refresh authentication freshness; a token refresh does not mean the user just re-entered their passkey. Sensitive policies should rely on authentication time, not merely session last-seen.

## 15. Concurrent Session Updates and Lost Updates

Two nodes may update the same session concurrently:

- Node A extends idle expiry.
- Node B marks the session revoked.
- If A writes the entire object from a stale read after B, the revoked status could be overwritten back to active.

This is a lost update and can become a security vulnerability.

Mitigations:

- Use compare-and-swap or optimistic concurrency with versions.
- Use transactions/row locks for sensitive transitions.
- Conditionally update specific fields instead of overwriting entire stale records.
- Define valid state transitions; `revoked` must never revert to `active` through normal refresh operations.
- Use event ordering/versioning to ignore late-arriving stale updates.

Example invariant: a revoked session can never be refreshed or extended by a request created prior to revocation. If recovery is needed, a new session must be created after appropriate authentication.

## 16. Multi-Region, Replication, and Failover

Multi-region deployments improve fault tolerance and reduce latency, but session consistency requires deliberate design:

| Architecture | Benefits | Risks to Manage |
| --- | --- | --- |
| Single primary region | Clear authoritative write source. | Region outage impacts login/logout/refresh; higher latency for distant regions. |
| Synchronous replication/quorum | Can reduce risk of reading uncommitted state. | Higher latency and write rejections if quorum is lost. |
| Asynchronous replication | Fast writes and higher availability. | Replica lag creates a window where revoked sessions remain accepted. |
| Active-active | Serves close to users and improves resilience. | Conflicts, ordering, duplicate events, and split-brain are more complex. |
| Regional cache + central authority | Fast reads, centralized state control. | Requires invalidation, TTLs, and fail-closed policies. |

### Failover Must Not Resurrect Old Sessions

During failover, a replica might lack the most recent revocation events. If the system immediately serves authentication from that replica, recently revoked sessions could come back to life. You must:

- Define maximum replication lag and measure it.
- Promote only replicas reaching the consistency point required for security.
- Use durable revocation logs or security epochs.
- If sufficiently fresh state cannot be proven, temporarily reject sensitive operations or require re-authentication per policy.
- After disaster recovery, consider incrementing security epochs/rekeying or revoking sessions whose state cannot be verified.

Do not test only node restarts within a single region; run drills for region loss, partitions, delayed replication, and backup restoration.

## 17. Session Consistency in Microservices

In microservice architectures, a gateway may verify a session and pass identity context to many services. Specify what each service trusts:

- Services receive JWTs and independently verify signature/issuer/audience/scope.
- Services trust the gateway's verification and receive metadata over an internal mTLS channel.
- Services call introspection or a session service to check the latest state.
- Services use a policy engine to check permissions by tenant/resource.

Never let services trust spoofable headers from the Internet. The gateway must strip client-supplied identity headers before attaching verified headers. Internal channels must authenticate service-to-service callers and limit privileges.

### Verified Context Does Not Replace Authorization

A service may know the authenticated principal yet must still check resource access permissions. Roles or memberships may have been revoked since session creation. For sensitive actions, check current policy or permission version close to commit time.

## 18. Session Consistency and Authentication Context

Sessions typically store authentication context such as:

- Principal, issuer, and subject.
- Authentication time.
- Method used and assurance class.
- Session creation time, idle expiry, and absolute expiry.
- Credential/key reference that created the session.
- Tenant/client/audience.
- Security epoch or policy version.

If a user completes step-up on node A, node B must see the new context before permitting actions requiring higher assurance. If context is updated only in local cache, the user may be wrongly denied or another node may continue using stale context.

One approach is updating session context in the authoritative store using an incrementing version, then emitting an invalidation event. Resource servers check version/context per policy. Never accept step-up claims asserted directly by a mobile app.

## 19. Fail-Open, Fail-Closed, and Degraded Mode

When the session store or revocation service is unavailable, the system must have a pre-designed degraded mode:

| Scenario | Reference Response |
| --- | --- |
| Session store unreachable | Do not create new sessions if account/credential status cannot be checked; low-sensitivity reads may use bounded caches per policy. |
| Revocation event bus disrupted | Outbox retains events; verifiers use authoritative checks or reduce cache TTLs. |
| Introspection timeout | Do not treat timeout as active token; retry within limits or reject requests needing fresh state. |
| Cache unavailable | Fall back to authoritative store; if unavailable, apply risk-based policy. |
| Region partition | Continue only operations whose state freshness can be proven; sensitive operations may be temporarily denied. |
| Clock synchronization failure | Do not automatically extend tokens/sessions; restrict time-dependent operations and alert. |

Fail closed does not necessarily mean halting the entire product. Public content or sessionless operations may continue, while security-changing actions are denied. Degraded modes must be documented, tested, and appropriately communicated.

## 20. Pseudocode: Versioned Session Verification

The pseudocode below illustrates conceptual logic:

~~~text
validateSession(sessionId, request):
    session = loadSessionFromTrustedStoreOrBoundedCache(sessionId)
    require session exists
    require session.status == "active"
    require now < session.absoluteExpiry
    require now < session.idleExpiry

    accountState = loadAuthoritativeOrPolicyFreshAccountState(
        session.principalId
    )
    require accountState.status == "active"
    require session.securityEpoch == accountState.securityEpoch
    require session.tenantId == request.tenantId

    if request.requiresFreshRevocationState:
        require revalidateSessionAgainstAuthority(session)

    require authorizationAllows(
        principal = session.principalId,
        tenant = request.tenantId,
        resource = request.resource,
        action = request.action
    )

    updateLastSeenConditionally(session.version)
    return authenticatedContext(session)
~~~

For logout:

~~~text
logoutCurrentSession(session):
    atomically:
        markSessionRevoked(session.id)
        revokeRelatedRefreshTokenFamilyIfRequired(session)
        appendRevocationOutboxEvent(session.id, session.principalId)

    clearClientCookie()
    return logoutAccepted()
~~~

For logout all sessions, increment the security epoch atomically and emit an event so caches/resource servers update. Never rely solely on clearing client cookies.

## 21. Real-World Scenario: Logout Yet Another Region Still Accepts the Session

A SaaS service runs across two regions. Sessions are stored in a primary database in region A and a replica in region B. Application nodes in each region cache active sessions for several minutes.

A user clicks Logout in region A:

1. Primary writes `session revoked`.
2. Region A clears its cache and browser cookie.
3. The revocation event to region B is delayed.
4. Replica B has not yet received the change.
5. Node B still has an active cache entry or reads the stale replica and accepts a copied cookie.

### Impact

- The user believes they logged out, yet the old session still works.
- An attacker holding a prior cookie retains access.
- If refresh tokens remain active, the attacker can extend access.
- Region A audits show successful logout while activity in region B continues.

### Defensive Design

1. Write revocation and outbox event in the same transaction.
2. Include event ID/version so consumers process idempotently and detect gaps.
3. Align cache TTL with maximum revocation propagation time.
4. Use security epochs or session versions to invalidate old sessions.
5. For sensitive operations, revalidate against the authoritative source.
6. Revoke refresh token families if policy requires.
7. Monitor consumer lag, replica lag, and time from logout to rejection across all regions.
8. If a region cannot verify fresh state, switch to a safe degraded mode.

## 22. Testing Session Consistency

| Scenario | Expected Result |
| --- | --- |
| Login on node A, next request to node B | Both nodes observe the same session state per consistency contract. |
| Logout current session | Every verifier rejects the session within the committed propagation time. |
| Logout all sessions | Security epoch/version increments; old sessions are rejected. |
| Account suspended | Nodes stop accepting cached sessions beyond policy bounds. |
| Password reset | Old sessions/tokens are handled per revocation policy. |
| Two refresh requests with same token | One valid transition; reuse handled per defined semantics. |
| Session revoked concurrently with refresh | Revocation is not overwritten back to active; refresh does not spawn unauthorized token branches. |
| Duplicate cache invalidation event | Consumer is idempotent; final state is correct. |
| Event lost or consumer offline | Outbox/reconciliation restores updates; lag alerts trigger. |
| Replica lag after revocation | Do not promote/read stale state for operations requiring latest state. |
| Failover to another region | Revoked sessions do not resurrect. |
| Old session version | Verifier rejects per security epoch. |
| Clock skew | Expiry/freshness handled within bounded tolerance. |
| Session store unavailable | Degraded mode by resource/action; no blanket fail-open. |
| Introspection timeout | Do not assume token remains active. |
| Sticky session node restart | User is handled via shared state or secure re-authentication. |
| Role/tenant membership revoked | Resource servers enforce new permissions within SLA. |
| Step-up context updated on node A | Node B does not accept stale assurance for actions requiring higher level. |

### Load Testing and Chaos Drills

- Measure read/write latency for sessions and refresh tokens.
- Measure revocation propagation time across all regions.
- Test event backlogs, consumer restarts, and duplicate deliveries.
- Drill network partitions, primary loss, replica promotion, and backup restoration.
- Test concurrent updates/lost updates with parallel requests.
- Measure false rejection rates caused by cache invalidation or clock skew.
- Verify logs contain no cookies, bearer tokens, refresh tokens, or credential secrets.

## 23. Session Consistency Design Checklist

- [ ] Identify authoritative sources for session, account, credential, token family, and authorization state.
- [ ] Classify data by sensitivity and freshness requirements.
- [ ] Select separate consistency models for login, refresh, logout, revocation, and metadata.
- [ ] Define maximum revocation propagation time and measure actual SLA.
- [ ] Caches have TTLs, invalidation, versioning, and defined behavior when events are lost.
- [ ] Use transactional outbox or equivalent for revocation events.
- [ ] Consumers are idempotent, detect event gaps, and have reconciliation.
- [ ] Session/security epochs prevent old sessions from resurrecting after password reset or compromise.
- [ ] Server-side logout revokes sessions/tokens; clearing cookies is only a client-side step.
- [ ] Refresh rotation handles concurrency, reuse detection, and token families atomically.
- [ ] Prevent lost updates; use versioning/CAS/transactions for state transitions.
- [ ] Failover uses only replicas with sufficiently fresh state for sensitive decisions.
- [ ] Clock skew has bounded tolerance; never trust client timestamps to extend sessions.
- [ ] Resource servers verify issuer, audience, scope, session/account state, and authorization per trust model.
- [ ] Sticky sessions are not treated as a state consistency guarantee.
- [ ] Degraded mode differentiates by resource/action; no blanket fail-open.
- [ ] Test logout, revocation, refresh, races, event loss, partitions, failover, and backup restores.
- [ ] Logs suffice for investigation without recording cookies/tokens/secrets.

## 24. Self-Check Questions

**Question 1.** Why might logging out in one region not immediately invalidate a session in another region?

**Hint:** Caches, replicas, and event buses may receive updates late; verifiers in other regions might still use stale active state.

**Question 2.** Do sticky sessions solve session consistency?

**Hint:** No. They only bias routing to the same node; nodes can restart, requests can shift to other nodes, and revocations still need propagation.

**Question 3.** Why should revocation events be recorded via a transactional outbox?

**Hint:** Prevents cases where the database commits the revocation but the process crashes before publishing the event, leaving caches active.

**Question 4.** How does a security epoch help sessions?

**Hint:** Incrementing the account's epoch invalidates all sessions carrying older epochs without updating each individual record.

**Question 5.** Why can refresh token rotation cause race conditions?

**Hint:** Two requests use the same old token; one rotates first, and the other may be flagged as reuse. Atomic transitions and client coordination are needed.

**Question 6.** Can JWTs be revoked?

**Hint:** Short expiries, introspection, denylists, or version checks can be used; self-contained tokens are simply harder to revoke instantaneously if resource servers do not look up state.

**Question 7.** When the session store is unavailable, why should we not fail open for all requests?

**Hint:** Nodes cannot tell whether a session/account has been revoked. Only specific low-sensitivity actions may use cached data within policy limits.

## 25. Key Takeaways

**Session consistency ensures nodes in a distributed system do not continue trusting a session that has been revoked, expired, or no longer meets policy beyond the allowed window.** Systems must identify authoritative sources, select risk-based consistency models, bound cache/replica stale windows, and propagate revocations using events with retry, idempotency, and reconciliation. Security epochs, atomic transactions, and controlled refresh rotation prevent old sessions from resurrecting, lost updates, and inconsistent token families. Sticky sessions do not replace shared state; clearing cookies does not replace server-side logout; and when latest state cannot be verified, degraded modes must restrict by action rather than failing open globally.
