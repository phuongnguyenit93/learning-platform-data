# Session Resumption, Connection Reuse, and Impact on Certificate Changes

In TLS, certificates are typically verified when two sides perform a full handshake. After successful authentication, the parties can keep an open connection alive or create a new connection using session resumption. These mechanisms reduce latency and computational cost, but they also affect when identity is re-verified.

When a certificate is renewed, replaced, or revoked, open connections and resumable sessions do not necessarily switch to using the new certificate automatically. An active connection typically continues using the security state already negotiated. A session resumption may rely on a previous session secret without re-sending the certificate in the new handshake. Therefore, replacing a certificate on a server does not mean every existing connection and old session has been re-authenticated.

This lesson distinguishes connection reuse from TLS session resumption, explains session ID, session ticket, and PSK mechanisms, and then presents how certificate changes affect existing connections, resumed sessions, and revocation policy. The content focuses on general security principles, independent of programming languages and deployment platforms.

## 1. Three Commonly Confused Concepts

"Connection reuse" and "session resumption" can both avoid a full TLS handshake, but they operate at different levels.

| Concept | What happens | Creates a new TLS connection? | Verifies a new certificate? |
|---|---|---|---|
| Connection reuse | The application continues sending requests over an existing TLS connection | No | No new handshake, so no new certificate verification |
| TLS session resumption | Both sides create a new connection but reuse previously established session context/secrets | Yes | Usually does not re-exchange certificates in the resumed handshake; identity is inherited from the original session per policy |
| Full TLS handshake | Both sides negotiate new parameters and perform authentication per current configuration | Yes | Certificate is sent and re-verified if the session's authentication method uses certificates |

For example, an application may keep a long-lived TLS connection and send multiple requests over the same connection. This is connection reuse. If that connection closes and the application opens a new connection using a previously received session ticket, that is session resumption. If no session is accepted and both sides must re-authenticate with certificates, that is a full handshake.

This distinction is critical when changing certificates: replacing or swapping certificate files does not automatically refresh open connections; opening a new connection also does not guarantee a new certificate will be sent if TLS session resumption is accepted.

## 2. How Does a Full Handshake Authenticate a Certificate?

In a TLS handshake using certificate authentication, the verifier receives the partner's certificate, builds and checks the path to a trust anchor, verifies the expected identity, and checks intended usage. The protocol also requires proof of possession of the corresponding private key, bound to the handshake session data.

A high-level flow:

```text
Establish new connection
        │
        ▼
Negotiate TLS version and parameters
        │
        ▼
Peer sends certificate (if required by authentication method)
        │
        ▼
Check chain, validity, purpose, identity, and status
        │
        ▼
Verify proof of private key possession
        │
        ▼
Complete handshake and generate session secrets
        │
        ▼
May issue credentials for later session resumption
```

The certificate is verified in the context of that handshake. After the handshake completes, both sides hold session keys to protect data. The certificate is not re-sent for individual application messages within the same connection; the connection continues relying on the established security state.

If the certificate expires or is revoked after the handshake completes, an open connection typically does not automatically re-run the entire certificate validation process. Policy may require closing the connection or re-authenticating upon change events, but that must be explicitly designed and enforced.

## 3. Reusing an Open Connection

Many application protocols keep connections open to send multiple requests without creating a new TLS connection for each request. For example, a persistent HTTP connection can serve multiple sequential requests; HTTP/2 can multiplex multiple streams over one connection; other protocols can also maintain long-lived TLS channels.

In this case:

- There is only one initial TLS handshake for that connection.
- Subsequent requests use the same authentication state and established session keys.
- Replacing the certificate on the server does not alter the certificate presented during the initial handshake.
- If the connection remains open after the certificate is revoked, the TLS protocol does not automatically perform a new certificate validation just because the certificate status changed.
- Closing connections, limiting lifetimes, and re-authentication depend on application, server, and connection infrastructure policies.

A connection pool may hold authenticated connections longer than expected. When a certificate or identity permissions change, old connections in the pool can continue serving requests if the application does not actively evict them. Therefore, certificate changes must account for connection pool lifecycles, maximum connection lifetimes, and connection draining mechanisms during rollout.

## 4. What Is TLS Session Resumption?

Session resumption allows two sides to create a new TLS connection while relying on state or secrets established in a prior session. The goal is to reduce round-trip exchanges and cryptographic overhead while avoiding repeating every step of a full handshake.

Depending on the TLS version and mechanism, resumption information can be managed via a session ID, session ticket, or pre-shared key (PSK). In a resumed handshake, both sides prove the ability to use the existing session secret and negotiate fresh connection keys. If resumption is accepted, the original session's certificate is typically not sent again.

This means the resumed session continues relying on authentication that occurred earlier. If the original certificate was replaced or revoked after the session was created, session resumption can continue using the old authentication context until the ticket/session expires or is invalidated per policy.

## 5. Session ID and Session Cache

In older TLS versions, particularly TLS 1.2, a session ID can be used to identify stored session state. The server maintains a session cache containing the information needed to resume a session; the client sends back the session ID on a new connection.

High-level process:

1. A full handshake completes and creates session state.
2. The server stores the session state in a cache and sends the session ID to the client.
3. When opening a new connection, the client sends back the session ID.
4. If the server still holds the corresponding state and policy allows, both sides perform an abbreviated handshake.
5. If the state is gone, unacceptable, or incompatible, both sides perform a full handshake.

The session cache may be kept in a single server's memory or shared across a cluster, depending on architecture. If session state persists after a certificate is replaced or revoked, a new connection can be resumed without presenting the new certificate. Clearing the cache or invalidating session state is one way to force subsequent connections to perform full authentication, provided no other resumption mechanism is accepted.

## 6. Session Tickets and Ticket Protection Keys

Session tickets allow the server to send the client a ticket containing or representing resumption state. In TLS 1.2, the ticket is typically protected by a server ticket key; the server can decrypt the ticket when the client sends it back instead of storing all session state in a central cache.

In TLS 1.3, the `NewSessionTicket` message provides PSK resumption information to the client. When a new connection is established, the client can use this PSK to propose session resumption. The TLS 1.3 mechanism differs from how TLS 1.2 tickets encapsulate state, even though both are commonly referred to as session tickets in operations.

Points to manage:

- Ticket lifetime and maximum allowed session resumption window.
- Ticket protection keys in stateless deployments, including access permissions, storage location, and rotation schedules.
- Ticket sharing across cluster nodes and risk if one node is compromised.
- Conditions for rejecting tickets when certificates, identities, policies, or service configurations change.
- Ability to invalidate old tickets during an incident or emergency trust change.

Rotating the ticket protection key can prevent old tickets from decrypting or verifying, thereby forcing new connections to perform a full handshake. However, if other nodes in the cluster still accept the old ticket key or caches still retain old state, changing the key on one node is insufficient to invalidate all sessions. Coordination across all nodes capable of accepting tickets is required.

## 7. TLS 1.3 and PSK Resumption

TLS 1.3 uses PSKs (pre-shared keys) for session resumption. A PSK may be generated from a prior TLS session or configured as an out-of-band shared key. For session resumption, the PSK is derived from the original session secret and ticket information.

In a PSK-based resumed handshake:

- The client proposes one or more PSK identities corresponding to received tickets.
- The client sends a binder to prove possession of the PSK secret and bind the proposal to the handshake transcript.
- The server decides whether to accept the PSK based on the ticket, expiration, policy, and connection context.
- Both sides derive new keys for the new connection from the PSK and current handshake data.
- If PSK resumption is selected, the handshake typically does not exchange certificates as in a full handshake.

Having a new connection and new session keys does not mean the certificate identity was re-verified. The identity is typically inherited from the original session based on policy and state that the server maintains or encrypts in the ticket.

An implementation must bind resumption to the right service, server name, application protocol, and authentication context. A ticket should not be accepted in a different context merely because the PSK binder is valid. If authentication policy changes, the server must be able to reject old PSKs and require a full handshake or re-authentication via a designed mechanism.

## 8. Session Resumption and Mutual Authentication

In TLS with client certificate authentication (mutual TLS or mTLS), both the server and client may present certificates and prove control of their private keys. An authenticated session may store context about the client's identity.

When a session is resumed, the handshake typically does not re-exchange full certificates as in the first connection. Thus, the server may continue relying on the client identity authenticated in the original session. If the client certificate is later revoked, the account is locked, or access permissions change, simply checking that the ticket is still valid may not be enough to apply the change immediately.

mTLS systems need to clearly define:

- Is client identity inherited across session resumption, or must it be re-verified on every new connection?
- Is a resumed session allowed to continue after the client certificate expires or is revoked?
- Do permission changes, account status updates, or policy changes invalidate session tickets?
- Are application-layer access checks needed for every request even if the TLS session authenticated successfully?
- Is there a separate re-authentication mechanism—such as post-handshake certificate requests in supported environments—or must a full handshake be forced?

TLS-layer authentication should not replace current access control checks at the application layer. A previously established valid session does not by itself prove that the user or service still has permission to perform every operation at the current time.

## 9. How Do Certificate Changes Affect Open Connections?

When a server replaces a certificate on disk, in a keystore, or in service configuration, that change usually affects only handshakes that use the new configuration. An open TLS connection already has its own session keys and authentication state; it does not automatically pick up the new certificate.

| Change event | Open TLS connection | New connection performing full handshake |
|---|---|---|
| Server installs new certificate | Continues using current session state until closed or forcibly terminated | Receives new certificate if serving node has updated and config selects the new certificate |
| Old certificate expires | Does not automatically re-run expiration checks simply because time passes | Old certificate will be rejected if presented and verification time is outside validity |
| Old certificate is revoked | Does not automatically re-authenticate on an established connection | Verifier checks revocation status per current policy and status source |
| Old private key suspected compromised | Old connections may persist unless closed; requires response plan to sever or restrict | Server must stop using old key/certificate and present new identity; old tickets must also be reviewed |
| Client trust store changes | Does not automatically alter already-completed authentication state | May change verification outcome in the next full handshake |

If immediate enforcement of a change is needed, the organization can close connections, drain connection pools, block old sessions, or require re-authentication. Care must be taken regarding impact on in-flight requests, incomplete transactions, and load spikes when many clients must perform full handshakes simultaneously.

## 10. How Do Certificate Changes Affect Resumed Sessions?

Session resumption is a particularly important case during certificate rotation. A new connection is created, yet a new certificate may not be exchanged. If the server accepts tickets or PSKs created before the certificate changed, sessions can continue using the old authentication context.

Example:

1. The client connects to the server with a full handshake and verifies certificate `Cert-A`.
2. After the handshake succeeds, the server issues a ticket or session resumption data.
3. The administrator replaces `Cert-A` with `Cert-B`.
4. The client closes the old connection while retaining the ticket.
5. The client opens a new connection and proposes resumption using the old ticket.
6. If the server accepts the ticket, the new connection can be established without sending `Cert-B` in the resumed handshake.

As a result, the new certificate has been installed, yet the client may not have seen or verified it. If the goal of changing the certificate is to immediately eliminate the old identity, updating the certificate file alone is insufficient; session state and tickets must also be managed.

An expired or revoked certificate also does not necessarily invalidate all previously issued tickets automatically. How this behaves depends on what the server stores in the ticket, whether current status is checked upon resumption, ticket lifetime, and deployment policy. To achieve rapid revocation effect, a mechanism to invalidate sessions or force full authentication must be designed.

## 11. When Must a Full Handshake Be Forced?

Forcing a full handshake may be necessary when identity, certificates, or trust policies have changed in ways that old sessions must no longer be allowed to inherit.

Typical scenarios:

- A server or client private key is compromised or suspected of compromise.
- A certificate is revoked due to misissuance, change in name control, or CA incident.
- The organization needs to transition to a new certificate and wants all parties to verify that certificate before continuing.
- Trust anchors, algorithms, intended usage, or authentication policies change.
- A client identity is locked, permissions are revoked, or trust relationships are no longer valid.
- Tickets issued prior to a security incident must be invalidated.

Mechanisms that can be used include:

1. Clearing or invalidating the session cache on all servers capable of resuming sessions.
2. Rotating or revoking session ticket protection keys so old tickets are no longer accepted.
3. Reducing ticket lifetimes or capping the maximum age of resumed sessions.
4. Updating policy to reject tickets tied to old certificates, identities, or configuration versions.
5. Closing open connections and draining connection pools when changes need to apply to existing connections.
6. Requiring a full handshake or appropriate re-authentication mechanism before granting continued access.

Not every certificate change requires invalidating all sessions. If the new certificate is merely a routine renewal and the key, identity, and policy remain unchanged, the organization may allow a bounded transition period. The decision must be based on security goals, not merely on whether the new certificate deployment has finished.

## 12. Ticket Lifetime and Authentication Freshness

The longer a ticket's lifetime, the longer clients can resume sessions based on old authentication. This reduces the number of full handshakes but delays the point at which certificate or permission changes take effect.

A session resumption policy should define:

- Maximum ticket age and maximum time since the most recent full authentication.
- How tickets are handled when the original certificate expires before or during the ticket's lifetime.
- How tickets are invalidated when a certificate is revoked or a key is compromised.
- Whether tickets are bound to identity, server name, ALPN, cipher group, and authentication configuration.
- How to handle cases where the server no longer holds the corresponding state or ticket key.
- Policy differences between standard server authentication and mTLS.
- Application-layer re-authentication requirements when access permissions may change frequently.

It should not be assumed solely from a certificate's `notAfter` that tickets will automatically expire at the same time. Tickets have their own lifetimes and acceptance mechanisms. If policy requires that sessions not outlive the original certificate, the system needs to store or bind authentication expiration info into the ticket and verify it upon resumption.

## 13. 0-RTT and Replay Risks

TLS 1.3 may allow sending early data (0-RTT) alongside a PSK resumption proposal. This mechanism reduces latency, but 0-RTT data has different security properties than data sent after the handshake completes.

Because early data can be replayed under certain conditions, applications should not send operations with unsafe non-repeatable effects—such as money transfers, order creation, or critical state changes—unless proper anti-replay measures are in place. Servers and applications must evaluate idempotency, nonces, deduplication, and early data acceptance policies.

0-RTT does not mean the certificate is re-verified. Early data relies on the PSK/ticket from a previous session, so it still inherits the old authentication context. If certificates or permissions have changed and must apply immediately, the server needs to reject old tickets/early data or require a fresh authentication per policy.

## 14. Rolling Out Certificate Changes in a Multi-Server Environment

In a server cluster, multiple nodes may serve the same service name. Certificates, private keys, session caches, and ticket protection keys may be distributed or shared among nodes. If only one node is updated, clients may receive the old certificate depending on which node is selected. If ticket keys are rotated on only one node while other nodes still accept old tickets, old sessions can still be resumed through those other nodes.

A transition plan needs to:

1. Identify all nodes, deployment regions, proxies, load balancers, and TLS termination points using the old certificate.
2. Distribute the new certificate and key over a protected channel, verifying key pair matching and certificate chain.
3. Update certificate selection configuration across all TLS termination points.
4. Synchronize session ticket policies, ticket protection keys, and caches across nodes.
5. Decide when to stop issuing old tickets and when to start rejecting old tickets.
6. Monitor full handshake rates, authentication errors, latency, and CPU load during rollout.
7. Drain old connections or close them depending on urgency.
8. Verify post-deployment that every node presents the new certificate in full handshakes and no longer accepts old sessions outside policy.

Forcing all clients to perform full handshakes simultaneously can cause CPU load and latency spikes. A phased rollout can be used when there is no emergency incident, but accepting old tickets must not be prolonged when a key has been compromised or a certificate revoked for severe reasons.

## 15. Policy Examples by Change Type

| Event | Open connections | Session ticket / cache | Actions usually needing consideration |
|---|---|---|---|
| Routine certificate renewal, same identity and key still secure | May be allowed to complete within defined drain period | May be accepted within a bounded transition window | Deploy new certificate, verify full handshakes, and set deadline to end old sessions |
| Periodic key rotation | May continue temporarily if policy permits | Must decide whether old tickets can inherit old identity | Install new certificate, monitor transition, and invalidate old tickets on schedule |
| Certificate revoked due to misissuance or invalid identity | Need to close or restrict early depending on risk level | Reject tickets bound to affected certificate/identity | Force full authentication and check current status |
| Private key compromised | Must terminate or isolate affected connections per response plan | Invalidate related session cache/tickets; review ticket keys if affected | Revoke certificate, rotate key, deploy new one, and monitor termination of old key usage |
| Trust anchor or authentication policy change | Old connections may still carry pre-change trust state | Old tickets may continue inheriting old decisions | Assess scope of impact, force full handshake or re-authenticate as needed |

## 16. Common Mistakes

- **Assuming replacing the certificate file refreshes all connections:** open TLS connections continue using negotiated state until closed or forcibly terminated.
- **Assuming new connections always receive the new certificate:** session resumption can create a new connection without re-exchanging certificates.
- **Confusing connection reuse with session resumption:** one reuses an existing connection; the other creates a new connection and resumes session secrets.
- **Assuming an expired certificate automatically invalidates all tickets:** tickets have their own lifetime and policy; the server must check or invalidate them as required.
- **Updating the certificate on only one node:** other nodes or proxies may continue presenting the old certificate or accepting old tickets.
- **Rotating ticket keys out of sync:** some nodes continue accepting old tickets if they still hold old protection keys or cache state.
- **Overlooking mTLS:** client identity may be inherited from the original session on resumption; policies are needed for account changes and certificate revocation.
- **Treating 0-RTT like post-handshake data:** early data carries replay risk and requires restricting allowed operations.
- **Forcing full handshakes without monitoring load:** surging handshake volume can cause overload or latency spikes.
- **Skipping post-deployment verification:** verify that the new certificate is presented on all nodes, old tickets are handled properly, and new connections perform the expected authentication method.

## 17. Review Checklist When Changing Certificates

Before and after changing a certificate, confirm:

- Which certificate is being replaced, whether the private key changes, and what is the reason for the change?
- How many TLS termination points are using the old certificate?
- What is the maximum lifetime of open connections and connection pools?
- Does the system use session IDs, session tickets, PSK resumption, or multiple mechanisms simultaneously?
- How long do tickets live, and how are the original identity and certificate bound?
- Are session caches or ticket protection keys shared across nodes?
- When a certificate is revoked or a key compromised, what mechanism invalidates tickets and closes old connections?
- Is mTLS used; how is client identity handled during session resumption?
- Is 0-RTT used; have replayable operations been restricted?
- Is forcing full handshakes rolled out in phases with load monitoring?
- After deployment, has it been verified that full handshakes present the new certificate and old tickets are accepted/rejected per policy?
- Are application-layer access permissions re-checked when identity or permissions change?

Session resumption and connection reuse help TLS reduce latency, but they also extend the effect of previously established authentication state. Connection reuse continues using the existing connection itself; session resumption creates a new connection but typically relies on the original session's secrets and identity without re-exchanging certificates. Therefore, certificate changes must be managed alongside connection lifetimes, session caches, tickets, PSKs, revocation status, and re-authentication policies. When trust changes need to take effect immediately, there must be an active mechanism to invalidate old sessions and verify that every TLS endpoint complies with the new policy.
