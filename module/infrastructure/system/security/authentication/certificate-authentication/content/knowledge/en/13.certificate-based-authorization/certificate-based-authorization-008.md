# Adjusting Permissions While TLS Sessions or Application Connections Remain Open

mTLS verifies peer identity when a TLS connection is established. After a successful handshake, the connection may persist for minutes, hours, or longer. During that time, the principal's permissions can change: an account is locked, a workload changes duties, a partner contract ends, tenant permissions are revoked, or a resource changes ownership.

**Permission changes do not automatically make open TLS connections vanish.** TLS protects the channel and maintains the session's authentication context; authorization decides which actions the principal is still permitted to perform on resources. Therefore, systems must have mechanisms to propagate policy changes into existing connections and requests, while defining when to deny requests, terminate streams, close connections, or require re-authentication.

This lesson explains how to manage dynamic permissions in long-lived connections, distinguish TLS state from principal state, control authorization caches, handle multiplexed connections and session resumption, and apply revocation and testing strategies. The content falls within general security scope, independent of programming language and deployment platform.

## 1. Why Can Permissions Change While a Connection Remains Open?

A TLS handshake is an authentication event at a point in time. It does not freeze all business conditions for the lifetime of the connection.

Changes that can occur after the handshake include:

- An employee changes roles or leaves the organization.
- A workload is found compromised and disabled.
- A partner contract terminates or is suspended.
- Access permissions to a tenant or resource are revoked.
- Temporarily granted permissions expire.
- A resource owner modifies policy.
- A certificate is revoked or a private key is suspected compromised.
- A new policy prohibits an action or restricts a device type.
- Session risk increases, requiring additional authentication.

Meanwhile, the network connection may remain active. Applications may keep sockets open, maintain WebSockets, reuse an HTTP/2 connection across many streams, or continue using internal service-to-service connections. If a system checks permissions only once when opening a connection, subsequent requests can keep using stale privileges.

For example, a partner workload authenticated via client certificate and was allowed to push data to tenant A. Later, the partner contract ends. If the system only blocks new connections, the old connection can keep sending data. Updating trust stores or revoking certificates at the CA also does not necessarily sever an already established socket.

## 2. Distinguishing TLS, Credential, Principal, and Authorization States

To adjust permissions properly, track distinct state layers separately.

| Layer | What Is Determined | Changes That Can Occur |
|---|---|---|
| TLS connection/session | Secure channel, peer authenticated during handshake, and session parameters | Connection closes, session expires, protocol error |
| Credential | Certificate and key used to prove identity | Expiration, revocation, key rotation, suspected compromise |
| Principal | Normalized identity of user, device, or workload | Locked, status changed, transferred, terminated |
| Authorization | Permission to perform action on resource in context | Granted, modified, revoked, expired, or policy-denied |
| Application connection | Active socket, stream, WebSocket, or application session | Opened, paused, closed, reconnected |

These layers are interconnected yet do not update simultaneously on their own. For example:

- A revoked certificate does not automatically remove the principal from the registry.
- A disabled principal does not automatically cause the CA to revoke all of that principal's certificates.
- A policy revoking read permission for tenant A does not necessarily require closing access to tenant B.
- Closing a TLS connection does not automatically revoke a credential.
- A resumed TLS session may reuse prior authentication context depending on TLS rules and implementation.

Systems must clearly decide which states are checked at handshake, which at every request, and which trigger closing the connection.

## 3. Do Not Equate Connection Authentication with Continuous Access Rights

A successful mTLS connection provides a verified principal to the application layer. That principal is an input to authorization, not a permanent pass.

For example:

1. Workload A opens an mTLS connection to service B.
2. B verifies the client certificate, path, purpose, and proof of key control.
3. B maps the credential to principal `partner-a/reporting-agent`.
4. Policy allows the principal to read tenant 12 reports.
5. Later, an administrator revokes read permission for tenant 12.
6. The TLS connection may stay open, yet the next read request must be evaluated against the new policy.

If an application stores a variable like `authenticated=true` and uses it as the sole condition for all requests, the system ignores permission changes. Retain the principal and authentication context, then evaluate authorization by action and resource.

### Permissions Need Not Tie to the Entire Connection

A principal may be permitted to perform certain actions while barred from others. Hence, revoking one permission does not always require closing the entire connection.

For instance, a connection might continue serving public metadata reads while denying writes to sensitive data. This choice depends on application design, request isolation capability, and risk policy.

## 4. Enforcing Authorization at Request Boundaries

For APIs and services handling multiple operations over one connection, the Policy Enforcement Point (PEP) should evaluate permissions at the request boundary or an equivalent fine-grained boundary.

Each request should typically be evaluated against:

- Verified principal.
- Credential or assurance context if required by policy.
- Requested action.
- Target resource and tenant.
- Environment and contextual attributes.
- Current state of principal and resource.
- Active policy version.

Reference flow:

```mermaid
flowchart TD
    A[Authenticated mTLS connection] --> B[Receive request or stream]
    B --> C[Extract principal and credential context]
    C --> D[Identify action, resource, and context]
    D --> E[Fetch current policy and state]
    E --> F{Permitted?}
    F -- Yes --> G[Execute request]
    F -- No --> H[Deny request]
    G --> I[Log decision]
    H --> I
```

If policy changes between two requests, the subsequent request must be evaluated against the new policy version once the change takes effect under the system's consistency model.

### Not All Protocols Have Identical Request Boundaries

HTTP requests, RPC calls, message queue operations, and stream events have different boundaries. Systems must identify the points where an action can be accepted or rejected independently.

For a long-lived data stream, checking permissions solely when opening the stream may be insufficient. Re-checking per message, at intervals, by data volume, or upon policy change events may be needed. The choice depends on risk level and enforcement cost.

## 5. Long-Lived Connections and Application Patterns

Certain connection models are especially prone to holding stale permissions if authorization happens only once.

| Connection Pattern | Risk When Permissions Change | Control to Consider |
|---|---|---|
| HTTP keep-alive | Sequential requests reuse the same connection | Check policy per request |
| HTTP/2 | Multiple concurrent streams over one TLS connection | Check per stream and per operation |
| WebSocket | Long-lived bidirectional connection streaming continuous data | Check per message/event and support session closure |
| gRPC streaming | An RPC stream can persist indefinitely | Check permissions per stream and per message when needed |
| Message broker connection | Client publishes/consumes continuously | Check permissions per topic, queue, and operation |
| Database connection pool | Connections reused across operations or tasks | Attach principal explicitly; check permissions per transaction/query |
| Service-to-service channel | Internal connection serving numerous requests | Enforce authorization at the receiving service |

### HTTP/2 and Multiplexing

HTTP/2 permits multiple streams concurrently over one connection. Closing one stream does not require tearing down the entire connection. If a principal loses permission on one resource, the system can reject new streams or terminate affected streams while leaving unaffected streams open if policy allows.

However, if the principal is completely disabled or the key is suspected compromised, closing the entire connection and blocking reconnection with that credential may be necessary.

### WebSockets and Continuous Streams

WebSockets typically perform only an initial handshake and maintain a bidirectional connection. If an application authenticates only during the upgrade handshake, permissions can go stale throughout the session. Mechanisms needed include:

- Checking permissions for each message type or command.
- Bounding session lifetimes.
- Subscribing to principal disablement events.
- Rejecting new messages after permissions are revoked.
- Closing the WebSocket when the entire session must stop.
- Never letting the client self-determine whether permissions remain valid.

## 6. Permission Changes: Update, Deny Request, or Close Connection?

Not every policy change requires the same response. Classify change scope and risk severity.

| Event | Potentially Appropriate Response |
|---|---|
| Permission revoked on one resource | Deny subsequent requests to that resource |
| Principal privileges reduced | Update policy; terminate out-of-scope streams or tasks |
| Principal locked | Block new requests and consider closing all related connections |
| Partner collaboration ended | Disable principal/credential, block requests, and close connections |
| Certificate revoked due to key compromise | Block credential, close related sessions, and require key rotation |
| Policy changed while principal remains valid | Enforce new policy at request boundaries |
| Resource changed ownership | Re-evaluate permissions under new owner; do not rely on old decisions |
| Token or temporary permission expired | Deny actions requiring expired permission; require re-issuance if allowed |

### Choosing Connection Closure Scope

Select from the following levels:

1. **Deny request only:** suitable when changes affect only one action or resource.
2. **Terminate stream or transaction:** suitable when an active operation becomes unauthorized.
3. **Close application session:** suitable when all session activity must halt.
4. **Close TLS connection:** suitable when the principal or credential is no longer acceptable or peer-level risk exists.
5. **Revoke credential and block reconnection:** necessary upon key compromise, principal termination, or ended trust relationships.

Do not default to tearing down all connections for minor policy tweaks. Conversely, do not merely deny new requests when key compromise or principal breach allows existing streams to perform sensitive actions.

## 7. Permission Change Events and Notification Mechanisms

To update rapidly, systems can emit events when principals, credentials, or policies change. Events may originate from identity management, PKI, partner management, or policy administration.

Example event types:

- `principal.disabled`
- `credential.revoked`
- `credential.compromised`
- `role.removed`
- `resource.access_changed`
- `partner.relationship_ended`
- `policy.version_changed`

These names only illustrate an event model; systems must define actual schemas, emitters, and semantics.

An event should contain:

- Identifier of the affected principal or credential.
- Scope of impact.
- Effective timestamp.
- Policy version or ID.
- Urgency level.
- Emitter provenance and authenticity.
- Unique event ID for idempotency.
- Desired action or re-evaluation directive.

### Event-Driven Updates Do Not Replace Request-Time Checks

Events help nodes refresh caches or close connections faster, yet events can be delayed, dropped, or arrive out of order. Thus, sensitive requests still require checking current state or using time-bounded caches with proper synchronization.

A sound design combines:
- Change notifications to lower update latency.
- Policy checks at request boundaries.
- Bounded cache TTLs.
- Periodic reconciliation to detect nodes that missed events.
- State recovery mechanisms after policy service or event bus outages.

## 8. Caching Authorization Decisions

Caching reduces load on policy services and lowers latency. However, overly long caching can let revoked permissions remain usable.

Never cache solely by principal if decisions also depend on action, resource, or context.

A cache key may need to include:

- Principal ID.
- Credential or assurance level if policy inspects credentials.
- Action.
- Resource or tenant.
- Relevant context.
- Policy version.
- Principal status or update timestamp.

### TTL and Invalidation

| Management Approach | Benefit | Limitation |
|---|---|---|
| Short TTL | Limits window for using stale decisions | Increases calls to policy service |
| Event-driven invalidation | Rapid updates when permissions change | Events may be missed |
| Policy versioning | Detects decisions under stale policies | Requires consistent version distribution |
| Direct check per request | Minimizes stale cache reliance | Increases latency and load |
| Hybrid cache + events + periodic reconciliation | Balances performance and freshness | Requires multi-component design and monitoring |

TTLs should reflect risk. Administrative privileges may require direct checks or very short TTLs; public data reads may tolerate longer caches. No single TTL fits every system.

### Do Not Serve Stale Cache Indefinitely During Policy Service Outages

If the policy service is unavailable, the system must have explicit behavior:

- Deny sensitive operations when permissions cannot be verified.
- Optionally use cached decisions within allowed freshness bounds if policy specifies.
- Restrict functionality or enter read-only mode if approved.
- Log degraded status and alert operations.

Never turn a policy service failure into an automatic allow. Fail-open vs. fail-closed rules must be decided by action, resource, and risk.

## 9. Policy Versioning and Consistency Across Multiple Nodes

In distributed systems, nodes may receive new policies at different times. One node enforces updated permissions while another serves stale cache. This causes inconsistent behavior for the same principal.

Manage:

- Active policy version on each node.
- Policy effective timestamp.
- Distribution and update acknowledgment mechanisms.
- Handling nodes disconnected from the control plane.
- Cross-region cache invalidation.
- Conditions barring stale nodes from serving sensitive operations.

For urgent changes, an emergency deny rule or revocation list distributed faster than standard policies may be required. However, emergency mechanisms must be authenticated, audited, and tamper-resistant because they can cause broad blocks.

### Consistency Rules

If a system claims principal disablement takes effect immediately, strong mechanisms must ensure every enforcement point learns of it before accepting the next request. If real-world propagation has lag, policy documentation must state the maximum propagation window and mitigations during that window.

Never promise "instant revocation" when the system relies on periodic polling or long cache TTLs.

## 10. Certificate Revocation Does Not Automatically Close TLS Sessions

CRLs and OCSP inform verifiers that a certificate has been revoked. Publishing revocation status does not send close commands to every active connection using that certificate.

An established connection persists until:
- The application closes the connection.
- A TLS peer detects an error or policy forces termination.
- The system receives a revocation event and proactively closes the session.
- The connection drops via timeout, network failure, or operational action.

Therefore, for compromised credentials, incident response requires multiple actions:

1. Mark the credential compromised or no longer accepted.
2. Block the credential at the authentication layer or internal registry.
3. Revoke the certificate at the CA and update CRL/OCSP.
4. Locate the principal and all active sessions/connections using that credential.
5. Close risky connections, streams, or sessions.
6. Invalidate related tokens or permissions if applicable.
7. Generate new keys and issue replacement credentials once the environment is secure.
8. Verify nodes and relying parties received the update.

Never simply wait for CRL refreshes assuming existing connections will stop on their own.

## 11. TLS Session Resumption and Stale Authentication Context

TLS session resumption lets peers reuse established session state to cut handshake overhead. Depending on version, configuration, and implementation, resumed handshakes may skip resending full certificates and skip repeating full peer validation.

This creates several issues when permissions or credential status change:

- Session tickets may remain valid after a principal is disabled.
- New connections using resumption may inherit prior authentication context.
- Applications may bind the old principal to resumed connections.
- Trust store changes do not necessarily invalidate all previously issued tickets.
- Session resumption does not replace current authorization checks.

Controls to consider:

- Bound session ticket lifetimes.
- Support revoking or rotating ticket encryption keys when needed.
- Attach principal/credential status to session context in a checkable manner.
- Re-check principal and policy at request boundaries.
- Reject resumption when the credential or principal is disabled.
- Force full handshakes when trust changes or assurance requires re-verification, if supported by the implementation.
- Close active connections when incidents demand.

Never assume all TLS implementations handle session ticket revocation identically. Verify specific TLS stack capabilities and engineer an application-layer blocking path.

## 12. Re-Authentication and Limits of Requesting a New Handshake

When identity must be re-verified, systems can require clients to establish a new connection or invoke application-layer re-authentication. However, not all TLS versions support identical re-authentication mechanisms.

- TLS 1.2 supported renegotiation, though it should not be relied upon as a universal permission-update mechanism; support and security policies vary by implementation.
- TLS 1.3 does not support TLS 1.2-style renegotiation. Post-handshake authentication mechanisms exist depending on extensions and implementations, but should not be assumed universally supported or enabled.
- Many systems choose to close the connection and require clients to establish a fresh full handshake.
- Application-layer re-authentication can request fresh tokens or proofs without necessarily replacing the TLS connection.

Distinguish clearly:
- **Reauthentication:** re-verifying identity or authentication proof.
- **Reauthorization:** re-evaluating permissions against current policy.
- **Reconnect:** establishing a new connection.
- **Session invalidation:** invalidating old session state or tickets.

A simple permission change usually requires reauthorization. A compromised credential may require reauthentication, session invalidation, and reconnect.

## 13. In-Flight Transactions When Permissions Are Revoked

A request may be mid-execution when policy changes. Systems must define when authorization decisions take effect and how to handle work already underway.

Options:

1. **Check at start time:** already permitted requests complete. Simple to implement, though long tasks may continue after revocation.
2. **Periodic checks during execution:** fits long streams or jobs; adds overhead and complexity.
3. **Checks at sensitive points:** before commit, data write, fund transfer, or irreversible actions.
4. **Immediate cancellation on event:** fits certain jobs and streams; requires handling partial state.
5. **Controlled completion:** stop accepting new input, finish the current safe step, and terminate.

For multi-step transactions, avoid leaving partial state that corrupts data. Transactions, compensating actions, or business rollback workflows may be required. This belongs not only to TLS design, but to application integrity architecture.

### Commit Rule

For sensitive operations, verify permissions at the commit point or right before irreversible actions. Being authorized at request start does not guarantee authorization remains valid at the final step.

## 14. Emergency Events and Full Session-Blocking Workflows

Some changes affect a single permission; others demand immediately halting all activity.

Examples warranting full blocking:
- Private key leaked or evidence of unauthorized usage.
- Workload principal compromised.
- Certificate misissued to an unauthorized subject.
- Trust anchor or partner CA compromised.
- Cross-domain relationship terminated due to severe incident.
- Tokens or session context potentially forged.

Emergency workflows should:

1. Identify impacted credentials, principals, and trust domains.
2. Push deny/disable signals to PEPs and gateways.
3. Block new requests as soon as policies receive the update.
4. Cancel active streams or transactions commensurate with risk.
5. Close connections and invalidate session tickets if needed.
6. Revoke certificates and update PKI status.
7. Block related tokens or delegations.
8. Confirm nodes received the command and no active sessions remain.
9. Monitor reconnection attempts to ensure old credentials are rejected.
10. Preserve evidence and review blast radius.

Emergency block commands must be authenticated and tamper-resistant. An attacker must never be able to inject a forged event to sever legitimate connections en masse.

## 15. Proxies, Gateways, and Multiple Hops

Requests may traverse multiple components: client, gateway, service mesh, backend, and data services. Each hop may have its own TLS connection and authentication context.

If a gateway terminates client mTLS and opens a fresh mTLS connection to the backend:
- The backend authenticates the gateway as its direct peer.
- The gateway can forward the verified client principal via a protected mechanism.
- The backend must authenticate the forwarding source and enforce permissions under the delegated context.
- Client permission changes must propagate to both gateway and backend if both enforce policies.

Closing the client-to-gateway connection does not automatically close shared gateway-to-backend connections used by many clients. Similarly, closing a pooled connection can impact unrelated requests. Bind requests and streams to principal/credential context to block at the exact scope.

### Avoiding Confusion Between Hop Identity and Origin Identity

A backend service may see the gateway certificate rather than the original client certificate. Logs and policies must distinguish:
- Direct TLS peer.
- Original principal verified by the gateway.
- Service executing the request.
- Delegated end user or workload.

Failing to preserve these relationships can lead to misattributed audit logs or granting overly broad privileges to gateways.

## 16. Monitoring and Auditing Permission Changes on Open Connections

Visibility must cover not only handshakes, but the entire authorization lifecycle.

Events to record:
- Authenticated principal and credential.
- Connection/session ID or appropriate correlation ID.
- Handshake timestamp and latest authentication timestamp.
- Request action, resource, and context.
- Policy version and allow/deny decision.
- Relevant permission change or revocation events.
- Timestamp of cache invalidation.
- Whether stream, connection, or session was closed.
- Termination reason and transaction handling outcome.

Never log private keys, passphrases, secret tokens, or unnecessary sensitive data. Logs must suffice to answer:
- Which principal is using the connection?
- Which credential authenticated it?
- When did permissions change?
- Which requests were denied post-change?
- Which nodes received the event?
- Which connections or streams remain active?
- How long elapsed from revocation until all enforcement points finished blocking?

### Operational Metrics

Track:
- Policy propagation latency.
- Cache invalidation time.
- Connections remaining open after principal disablement.
- Requests denied due to new policies.
- Session tickets rejected or invalidated.
- Nodes failing to acknowledge event receipt.
- Time to complete containment after credential incidents.

These metrics validate revocation SLAs rather than relying on theoretical configuration.

## 17. Example: Revoking a Workload's Permissions While a WebSocket Remains Open

A partner workload opens a WebSocket over mTLS to publish event notifications.

**At setup:**
- Server verifies client certificate and revocation status.
- SAN maps to principal `partner-c/event-publisher`.
- Policy allows publishing events to channel `orders.status`.

**While active:**
- The WebSocket remains open and continuously streams events.
- The owner detects signs of credential exposure.
- The registry flags the credential compromised and blocks the principal for this channel.

**Required response:**
1. PEP rejects new messages from the blocked principal.
2. Gateway receives the event and closes the WebSocket commensurate with incident severity.
3. Other related connections are queried by principal and credential ID.
4. CA revokes the certificate; CRL/OCSP status updates.
5. Related sessions or tokens are invalidated.
6. New credentials are issued only after keys and environments are replaced and verified.
7. Logs record detection time, blocking time, and messages processed beforehand.

If the system only revokes the certificate without blocking the active WebSocket, the workload can keep sending events over the previously authenticated connection. This is why PKI revocation must coordinate with application session control.

## 18. Testing Matrix for Permission Changes on Persistent Connections

Tests must prove new permissions take effect on existing connections, not only new ones.

| Scenario | Setup | Expected Outcome |
|---|---|---|
| Revoke permission on one resource | Open mTLS connection; principal loses access to resource A | New requests to A are denied; other resources follow policy |
| Principal disabled | Active connection remains open | New requests blocked and connection closed if policy requires |
| Credential revoked | CRL/OCSP updates post-handshake | System blocks credential, closes related sessions per workflow; does not wait for socket drop |
| Role removed | Principal remains active but loses role | New decisions reflect new role |
| Policy version changes | Node A receives new policy, node B lags | System detects discrepancy and prevents stale node from allowing sensitive actions |
| Cached allow still valid | Allow cache exists when permission is revoked | Invalidation or bounded TTL prevents excessive use of stale decision |
| Invalidation event dropped | One node misses the event | Reconciliation or direct check catches stale state |
| HTTP/2 multiple streams | One stream loses permission, others unaffected | Only affected stream blocked if policy permits separation |
| Long-lived WebSocket | Principal disabled while socket is open | Next message denied and socket closed per policy |
| Long-running job | Permissions revoked before commit step | System re-checks and halts or handles safely |
| Session resumption | Old ticket exists after principal disablement | Resumption rejected or requests blocked via current status check |
| TLS 1.3 resumed session | No fresh full certificate exchange | Application does not treat resumption as bypassing current authorization |
| Multi-hop proxy | Gateway verifies client, backend uses separate connection | Principal block events reach all relevant PEPs |
| PDP unavailable | Allow cache still exists | Enforce fail-safe policy; never allow indefinitely |
| Forged block event | Event lacks authenticated provenance | Rejected without mass connection drops |
| New certificate issued | Principal gets new credential, old credential revoked | Only new credential accepted after verification; old credential blocked |

Each test case should log policy change timestamp, node receipt timestamp, first denied request, and connection close timestamp. This measures actual latency of the revocation mechanism.

## 19. Common Design Mistakes

| Mistake | Consequence | Control |
|---|---|---|
| Checking permissions only at handshake | Old connections keep using revoked permissions | Authorization at request boundaries |
| Assuming certificate revocation severs sockets | Existing connections can stay operational | Block principal/credential and proactively close sessions |
| Caching allows too long | Stale permissions remain usable | Risk-based TTL and invalidation |
| Caching solely by principal | Permissions for one resource misapplied to another | Cache keys include action, resource, and context |
| Ignoring active streams | Data or transactions continue after revocation | Periodic checks or commit-point checks |
| Ignoring session resumption | Old tickets retain stale auth context | Limit tickets and check current status |
| Closing all connections for minor changes | Unnecessary service disruption | Select scope from request down to connection |
| Closing connections without disabling principal | Peer can reconnect immediately | Block reconnection and update credentials/policy |
| Relying on event bus as sole source | Nodes missing events keep allowing access | Combine events, TTLs, checks, and reconciliation |
| Backend trusts self-asserted identity headers | Principal spoofing via proxy | Authenticate gateway and protect metadata |
| Failing to measure revocation latency | Unknown how quickly policies take effect | Measure latency and confirm node updates |
| Failing to define in-flight transaction handling | Data left in inconsistent state | Cancellation, commit, and compensation rules |

## 20. Design and Operations Checklist

Before deploying permission adjustment mechanisms for persistent connections, confirm:

1. TLS, credential, principal, authorization, and application session states are clearly separated.
2. Request, stream, transaction, and message boundaries are well defined.
3. Authorization is checked at fine enough granularity for actions and resources.
4. Decision caches have complete keys, TTLs, and invalidation mechanisms.
5. Policy versions are tracked on every node.
6. Handling exists when nodes miss permission change events.
7. Disabled principals can be blocked on already open connections.
8. Compromised credentials can trigger connection/session closure and reconnection blocks.
9. Session resumption and ticket lifetimes are factored into the revocation model.
10. Rules exist for reauthorization, reauthentication, reconnect, and session invalidation.
11. Long-lived jobs or streams handle mid-flight permission changes.
12. Proxies and backends propagate principals over authenticated channels.
13. Fail-safe mechanisms exist when policy services are unavailable.
14. Logs distinguish principal, credential, connection, request, and policy decision.
15. Metrics measure propagation latency and permission revocation completion.
16. Tested across new connections, old connections, HTTP/2, WebSockets, session resumption, and multiple hops.
17. Incident playbooks coordinate application blocks, PKI revocation, and credential replacement.

## Conclusion

TLS sessions or application connections can outlive permissions granted at handshake time. Consequently, mTLS only provides peer authentication context; applications must continue evaluating authorization by principal, action, resource, and context as requests are processed.

A reliable design combines request-boundary checks, bounded caches, change notifications, session resumption controls, and targeted closure of connections or streams. When credentials are compromised, coordinate blocking principals, revoking certificates, invalidating sessions, and preventing reconnection. These practices ensure permission changes take effect even on open connections while preserving consistency and operability.
