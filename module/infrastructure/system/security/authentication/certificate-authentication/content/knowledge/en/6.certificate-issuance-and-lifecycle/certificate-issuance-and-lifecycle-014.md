# Certificate Revocation, Account Disablement, and Handling Existing Connections

A digital certificate may be valid when issued yet no longer permitted for use later. A private key may be exposed, a device may go missing, an employee may leave the organization, or access rights may be revoked. When that occurs, the organization must block use of the certificate and associated identity while also handling sessions and connections already authenticated prior to the change.

Three actions frequently confused are **certificate revocation**, **account disablement**, and **terminating existing connections**. Certificate revocation changes the certificate's acceptance status within the PKI mechanism. Account disablement changes the identity's status and login privileges in the identity management system. Terminating existing connections or sessions requires application servers, hosts, or access gateways to actively close or invalidate established state.

Performing one action does not automatically execute the other two. For example, revoking a certificate does not necessarily close an open TLS connection; disabling an account does not necessarily invalidate active application tokens or sessions immediately. Incident response workflows must coordinate these layers to block new access and terminate previously granted access.

This content presents general PKI and access management principles, independent of programming language or deployment platform.

## 1. Distinguishing Three Control Layers

| Action | Affected target | Primary effect | What is not automatically guaranteed |
|---|---|---|---|
| Certificate revocation | A certificate issued by a CA | Marks the certificate no longer accepted under PKI policy | Does not automatically close all connections or revoke all previously issued tokens |
| Account disablement | User, device, or service identity | Blocks new authentication or strips rights per identity policy | Does not automatically make all current sessions, tokens, or connections vanish |
| Session/connection termination | Active app session, network connection, or auth state | Prevents continued use of already-established access state | Does not automatically revoke certs at the CA or disable accounts across all systems |

These layers are interconnected yet have distinct lifecycles and enforcement mechanisms:

- PKI manages issuance, validity periods, and certificate status.
- The identity system manages accounts, groups, roles, and personnel or device status.
- Applications and access infrastructure manage login sessions, tokens, TLS connections, VPNs, API sessions, or long-lived connections.

An effective response workflow must clearly identify which system is the authoritative source of state and which systems need to receive change notifications. Updating only one place can leave access intact elsewhere.

## 2. When Must a Certificate Be Revoked?

Revocation is the act by a CA or certificate management mechanism of marking an issued certificate as no longer accepted prior to expiration. Revocation is typically required when a reason arises rendering the certificate untrustworthy or no longer permitted for use.

Common scenarios:

- **Private key compromise or suspected compromise:** an unauthorized party can create signatures or perform authentication with that key.
- **Lost, stolen, or compromised device:** the device's certificate could be used from an environment no longer under control.
- **Identity or privilege change:** employee leaves the organization, contractor's contract ends, device leaves management, or service is no longer permitted to operate.
- **Misissuance:** certificate was issued with the wrong Subject, SAN, purpose, Key Usage, EKU, or to the wrong subject.
- **Compromised CA or CA key:** requires assessing and handling a broad scope of certificates issued from the affected trust domain.
- **Unacceptable algorithm or parameters:** certificates may need replacement under security policy.
- **Superseded certificate:** a new certificate was issued and the old certificate is no longer permitted for use.

Not every change requires revocation. If an old certificate remains permitted until expiration and carries no risk, the organization may let it expire per policy. However, when keys are exposed, misissued, or privileges are withdrawn, waiting for expiration can leave an unsafe access window.

### Revocation Differs from Expiration

- **Expiration:** certificate passes `notAfter`; verifiers must reject under standard validity checks.
- **Revocation:** certificate is marked no longer accepted before expiration.
- **Account disablement:** identity is blocked or restricted at the account management system.
- **Certificate replacement:** issuing a new certificate; this does not automatically revoke the old certificate unless the workflow does so explicitly.

An expired certificate can still carry a cryptographically valid CA signature. Likewise, a revoked certificate may still sit on a device and continue being presented in connections. Status must be checked according to the verifier's policy.

## 3. Revocation Reasons in PKI

X.509 and PKI profiles define revocation reason codes describing why a certificate was revoked. Common reasons include:

| Reason | High-level meaning |
|---|---|
| `keyCompromise` | Corresponding private key was exposed or shows signs of compromise |
| `cACompromise` | CA's key was compromised |
| `affiliationChanged` | Subject's organizational affiliation or role changed |
| `superseded` | Certificate was replaced by another certificate |
| `cessationOfOperation` | Subject or service ceased operation |
| `certificateHold` | Certificate temporarily placed on hold per policy |
| `privilegeWithdrawn` | Rights or privileges associated with the certificate were withdrawn |
| `unspecified` | No specific reason provided |

The revocation reason helps the CA, verifiers, and response teams understand context. It does not replace required technical action. For example, `keyCompromise` must trigger key rotation workflows, blast-radius investigation, and review of signatures or transactions created with that key.

`certificateHold` may be used under certain policies to temporarily hold a certificate with the possibility of releasing the hold after evaluation. Releasing a hold must be supported by the applicable mechanism and policy; not every revocation reason should be treated as reversible. Whenever key compromise is suspected, treat it at high risk and do not assume old state can be restored.

## 4. CRL: Certificate Revocation List

A Certificate Revocation List (CRL) is a CA-signed list containing information about revoked certificates published by the CA. Each entry typically identifies a certificate by serial number within the issuing CA's scope and may include revocation timestamp and reason.

A CRL typically contains components such as:

- Issuer: the CA issuing the CRL.
- This Update: timestamp when the current CRL was issued.
- Next Update: expected timestamp of the next update.
- List of serial numbers of revoked certificates.
- Reason info or related extensions.
- Digital signature of the CA or CRL-issuing entity per the applicable profile.

Verifiers download the CRL, check its signature and issuing source, evaluate update freshness, and then check whether the certificate under verification appears in the list.

### Strengths and Limitations of CRLs

| Strengths | Limitations |
|---|---|
| Can be downloaded once and used to check many certificates | List can grow large, consuming bandwidth and memory |
| Signed so integrity and issuing source can be verified | Reflects status only at the time the CRL was generated |
| Can be cached to reduce repeated queries | Stale caches delay awareness of new revocations |
| Works once CRL is pre-downloaded | Unaware of new changes until an updated list is received |

Full CRLs can be paired with Delta CRLs to distribute changes since a base CRL, reducing transfer volume in suitable environments. Combining them must obey standard and CA rules; two lists from different sources or bases cannot be merged arbitrarily.

If a CRL is overdue per policy, the verifier must treat it as no longer fresh enough to trust. Continuing to use a stale CRL can miss recently revoked certificates.

## 5. OCSP: Querying Certificate Status

Online Certificate Status Protocol (OCSP) allows a verifier to query a specific certificate's status from an OCSP responder service. Instead of downloading an entire CRL, the verifier sends certificate identifiers and receives a status response.

Basic statuses:

- **good:** the responder has no revocation record for the queried certificate within its scope and response time. This must not be construed as full confirmation that all other certificate conditions are valid.
- **revoked:** the certificate has been revoked; the response may include timestamp and reason.
- **unknown:** the responder lacks sufficient information to answer the certificate's status.

OCSP responses must have signature, responder identity, authorization scope, response time, and time fields such as `thisUpdate`, `nextUpdate`, or `producedAt` verified per the applicable profile.

### OCSP Stapling

With OCSP stapling, the server fetches a pre-signed OCSP response and attaches it during TLS connection establishment. The recipient validates that response rather than querying the responder directly on every connection.

Stapling can reduce direct queries, improve privacy, and lower dependence on responder availability at connection time. However, stapled responses still require signature and freshness validation. A stale or invalid response cannot be accepted merely because the server attached it.

### How Do CRL and OCSP Differ?

| Criterion | CRL | OCSP |
|---|---|---|
| Status retrieval | Download signed list | Query certificate status |
| Data | Many revoked certificates | Status for a specific certificate or request |
| Caching | Cache full/delta CRL | Cache response per certificate and time |
| Freshness | Depends on CRL issuance schedule | Depends on responder and response time |
| Network dependency | Can check offline within downloaded CRL validity | Usually needs responder, unless stapled or valid cache exists |
| Operational risks | Large CRL or update failure | Slow/unavailable responder or stale response |

No mechanism guarantees every party on the Internet or inside an organization learns of a revocation instantaneously. Distribution lag, caching, soft-fail/hard-fail policies, and responder reachability all affect when new status takes effect.

## 6. Soft-Fail and Hard-Fail When Status Cannot Be Checked

A verifier may be unable to reach CRL or OCSP due to network failure, responder downtime, DNS resolution failure, or unavailable updates. The system must have a clear policy for this condition.

- **Hard-fail:** if required status cannot be verified, reject the certificate or transaction.
- **Soft-fail:** if the status service is unavailable, continue per policy despite not knowing whether the certificate is revoked.

Hard-fail reduces the risk of accepting a revoked certificate when checks fail, yet can cause outages if status services suffer an incident. Soft-fail increases availability yet creates a risk window if the certificate was actually revoked.

No single choice fits every system. Policy should weigh:

- Sensitivity of the resource.
- Certificate type and privileges it confers.
- Redundancy of CRL/OCSP.
- Maximum acceptable cache duration.
- Consequences of false rejection vs. false acceptance.
- Compensating controls such as permission limits, monitoring, or emergency blocklists.

An `unknown` result differs from `good`. Never convert `unknown` into `good` if policy requires explicit status verification. Similarly, a failure to reach the responder is not proof that a certificate is unrevoked.

## 7. Account Disablement and Identity Status Changes

Account disablement is an action in the identity management system to block or restrict use of an identity. Depending on the system, an account may be marked disabled, locked, suspended, expired, or moved to a state no longer permitted to authenticate.

Common reasons:

- Employee leaves the organization or changes roles.
- Account is compromised or exhibits suspicious activity.
- Device no longer meets management requirements.
- Service account is no longer needed.
- Contractor or partner access period ends.
- Access rights are withdrawn per administrative decision or compliance workflow.

Disabling an account can block new authentication attempts if the system checks account status at login time. However, other components may already have created independent access state: access tokens, refresh tokens, session cookies, authentication tickets, VPN connections, or long-lived service connections.

Therefore, disablement workflows must clarify whether dependent systems check account status continuously or only at login time. When checked only at login, already-issued sessions may continue operating until expiration or revocation via another mechanism.

### Account Disablement Is Not Certificate Revocation

An account can be disabled while its certificate remains within validity and unrevoked by the CA. Conversely, a certificate can be revoked while the account remains allowed to operate via another authentication method.

| State | Consequence |
|---|---|
| Account disabled, certificate unrevoked | Systems checking accounts can deny new logins; systems checking only certificates may still accept the cert |
| Certificate revoked, account still active | Authentication using that certificate must be rejected per policy; account may still use another method |
| Both account and certificate disabled/revoked | Blocks both identity and corresponding credential, yet existing sessions still require handling |
| Account re-enabled while old certificate was revoked | Requires proper certificate and key reissuance workflow; never auto-restore a revoked certificate |

Organizations must define whether disabling an account automatically triggers revocation of all certificates tied to that identity. This rule must be built into the lifecycle workflow rather than assuming the CA automatically knows HR or account status.

## 8. Why Can Existing Connections Keep Operating?

Certificate authentication typically occurs at a specific moment, such as during a TLS handshake or when establishing an authenticated session. Once the connection is established, both sides can continue exchanging data over the authenticated state without re-checking the certificate on every message.

Consequently, revoking a certificate after a connection is already open does not necessarily stop that connection automatically.

For example:

1. A device uses a valid certificate to establish an mTLS connection to a service.
2. The server validates the certificate and accepts the connection.
3. Later, the device's private key is discovered compromised and the CA revokes the certificate.
4. Revocation status is published via CRL or OCSP.
5. The established mTLS connection can still keep transmitting data if the server does not actively re-check or close the connection.

CRL/OCSP are normally consulted when validating certificates during connection setup or path evaluation. They are not an automatic control channel sending close commands to every open connection. To terminate connections, systems need session management mechanisms, event notifications, or dedicated re-authentication policies.

### States That Can Persist After Revocation

- Open TLS or mTLS connections.
- Application login sessions created after authentication.
- Valid access tokens or refresh tokens.
- Long-lived VPN connections or tunnels.
- WebSockets, streams, or long-running API connections.
- Device work sessions or background tasks.
- Tickets or credentials usable to resume sessions without repeating full initial authentication.

Some systems have periodic re-authentication or check identity status on every request. Others check only at session start. Understand each layer's actual behavior to determine the scope of lingering access after revocation.

## 9. Application Sessions, Tokens, and Long-Lived Connections

Applications typically create a separate session after authentication succeeds. A session may be represented by a cookie, token, session identifier, or server-side state. It does not necessarily depend directly on the certificate once created.

| Access state | Handling when identity/certificate is revoked |
|---|---|
| Server-side session cookie | Mark session revoked or delete session state |
| Self-contained access token | Use short lifetimes, denylists, status checks, or additional verification mechanisms |
| Refresh token | Revoke token and related token family; require re-authentication |
| Reference (opaque) token | Update status at the authoritative introspection endpoint or token store |
| VPN tunnel | Send disconnect command, clear auth state, and block new connections |
| WebSocket/stream | Close connection or require re-authentication per policy |
| Long-lived mTLS connection | Flag identity blocked and close associated connections by authenticated identifier |

For self-contained tokens, verifiers may check signature and expiration without asking the issuing server on each request. If the token has not expired, disabling the account does not automatically invalidate the token. Short token lifetimes, revocation lists, token introspection, or risk-based status checking mechanisms can be used.

For long-lived connections, a mechanism is needed to link sessions to the authenticated identity and certificate. Storing only an IP address may inaccurately identify an identity's sessions because multiple users or devices can share an address. Store session ID, subject, certificate issuer/serial or fingerprint, device, authentication time, and attributes needed to locate exact connections.

## 10. TLS Session Resumption and Re-Authentication

TLS includes session resumption mechanisms to reduce connection setup overhead. Depending on the protocol, resumed sessions may use session tickets or cached session state. Resuming a session may skip repeating the full certificate validation workflow of a fresh handshake.

Therefore, when a certificate is revoked, do not assume every subsequent connection re-checks certificate status identically. Evaluate:

- Is the session resumption mechanism bound to the initial identity or certificate?
- Does the server limit session ticket lifetimes?
- Does revocation invalidate already-issued tickets or session state?
- Does a resumed handshake re-verify the client certificate or rely on old state?
- Does the application check account status or permissions after session resumption?

A response policy may require invalidating related tickets or sessions, shortening session lifetimes, forcing full handshakes, or closing open connections. Implementation depends on protocol and infrastructure capabilities; what matters is testing real post-revocation effectiveness.

## 11. Coordinated Workflow When an Account or Certificate Is Compromised

When an identity or key is found compromised, multiple layers must be handled concurrently. Revoking only the certificate can be insufficient; disabling only the account can also leave open sessions behind.

A general response workflow:

1. **Confirm event and scope:** identify relevant identities, certificates, issuers, serial numbers, keys, devices, accounts, and services.
2. **Block new authentication:** disable or lock accounts; block certificates or keys per policy; halt new issuance if the CA or enrollment workflow is affected.
3. **Revoke certificates:** send revocation request to the authoritative CA, choose an appropriate reason, and confirm status was recorded.
4. **Publish status:** update CRL/OCSP or equivalent status mechanism; check distribution points and caches.
5. **Revoke sessions and tokens:** invalidate sessions, refresh tokens, token families, auth tickets, or related credentials.
6. **Close existing connections:** disconnect VPNs, mTLS, WebSockets, tunnels, streams, and long-lived connections linked to the affected identity.
7. **Block at network or application layer if needed:** apply denylists or temporary policies to reduce risk while PKI status propagates.
8. **Investigate and preserve evidence:** determine time of compromise, executed transactions, and accessed systems.
9. **Rotate keys and reissue:** generate a new key pair in a secure environment, re-verify identity, and issue a new certificate if the subject remains authorized.
10. **Controlled recovery:** re-enable accounts or connections only after root cause is resolved, rights are approved, and new state is verified.

### Coordination Diagram

```mermaid
flowchart TD
    A[Detect account or key compromise] --> B[Identify related identity, certificates, and sessions]
    B --> C[Block new authentication and issuance]
    C --> D[Revoke certificate at CA]
    C --> E[Disable account and revoke tokens]
    C --> F[Close active connections]
    D --> G[Update CRL / OCSP and caches]
    E --> H[Check application session status]
    F --> I[Confirm tunnels and connections closed]
    G --> J[Investigate, rotate keys, and reissue if permitted]
    H --> J
    I --> J
    J --> K[Recover per approval and monitor]
```

In practice, steps can execute in parallel during urgent incidents. However, an accountable person or orchestrator must confirm each action completed and avoid confusing a submitted revocation request with an effective revocation status.

## 12. Identifying the Exact Connections and Sessions to Terminate

To close sessions accurately, systems must link active sessions to the identity or certificate used for authentication.

Attributes that can be recorded at session creation:

- Account or subject identifier.
- Certificate issuer and serial number, or policy-chosen fingerprint.
- Public key identifier (e.g., SPKI fingerprint) if linkage across reissuances is needed.
- Device or workload identifier.
- Session ID, token family, or tunnel identifier.
- Authentication timestamp and session expiration.
- Authentication method and assurance level.
- Services, resources, and granted permissions.

Subject DN alone should not be used as the sole identifier if it can change, collide, or appear across multiple certificates. Serial numbers also carry meaning only within an issuer's scope; when looking up certificates, pair issuer with serial number. A full-certificate fingerprint identifies a specific certificate instance, whereas an SPKI fingerprint identifies the public key and can stay constant across multiple certificate issuances.

If a key is used by multiple certificates or accounts, the workflow must evaluate the entire related scope. Blocking one serial number may fail to block other certificates sharing the same key.

## 13. Revocation Latency and Status Propagation

Revocation does not always take effect everywhere simultaneously. After the CA records a request, new status may take time to be published, downloaded, cached, and enforced.

Common sources of latency:

- CA processing the revocation request or awaiting approval.
- CRLs issued only periodically or requiring emergency update generation.
- OCSP responders holding their own caches or unsynchronized data.
- Verifiers holding cached CRL/OCSP until expiration.
- Some systems applying soft-fail policy when responders are unavailable.
- Open connections not performing status re-checks.
- Application tokens and sessions having lifetimes independent of certificates.

Therefore, organizations must define revocation latency targets per certificate and resource type. For instance, administrative-privilege certificates or suspected compromised keys may demand emergency handling with session termination and access-layer blocking, while lower-risk certificates follow standard workflows.

Do not rely solely on CRL or OCSP `nextUpdate` to deduce the maximum time until every system receives new status. Local caches, validation policies, and connection state must be accounted for in real-world testing.

## 14. Measures to Narrow the Post-Revocation Access Window

To shrink the window during which a revoked credential can still be used, combine multiple measures:

- **Short-lived certificates:** reduce the window a certificate goes unchecked if revocation status has not propagated. This does not replace revocation when urgent action is needed.
- **Risk-appropriate CRL/OCSP checks:** define clear cache lifetimes and hard-fail or soft-fail rules.
- **OCSP stapling or efficient status mechanisms:** reduce query latency and responder dependence where supported.
- **Short-lived sessions and tokens:** bound how long access rights persist absent instant revocation mechanisms.
- **Introspection or online status checks:** fits tokens or identities requiring rapid invalidation.
- **Session revocation:** store server-side session state allowing invalidation by account, certificate, or device.
- **Periodic re-authentication:** require re-checking identity and permissions after intervals or before sensitive operations.
- **Event-driven connection termination:** identity management or PKI emits events so gateways, apps, and services close related sessions.
- **Emergency denylists:** block issuer/serial, fingerprint, account, key, or device at the enforcement layer when needed.
- **Behavioral monitoring:** detect revoked credentials still being presented or anomalous new connections.

Measures must fit the context. For example, online status checks on every request can add latency and central service dependencies. A system might combine short-lived tokens with extra checks for high-risk actions to balance performance and revocability.

## 15. Account Disabled While Sessions Persist

A classic example is an employee leaving the organization. HR updates separation status and the login account is disabled. However, that person may still hold:

- Open browser sessions.
- Unrevoked refresh tokens.
- Still-valid access tokens.
- Active VPN connections.
- Mobile app sessions.
- Connections to internal systems via client certificates.
- Background tasks running under service identities or issued credentials.

If systems check account status only at login, disablement does not automatically end these states. Offboarding workflows must propagate events to session management systems and relevant applications.

An offboarding checklist may include:

1. Disable primary and dependent accounts.
2. Revoke login sessions and refresh tokens.
3. Revoke user or device certificates when policy requires.
4. Disconnect VPNs and remote connections.
5. Close application sessions and long-lived connections.
6. Revoke API keys, service tokens, or other credentials.
7. Confirm access has been eliminated across critical systems.
8. Retain completion evidence and handle exceptions.

Not every certificate ties to a human account. Server, device, or workload certificates must link to their respective owners and management workflows. When an employee leaves, do not automatically revoke every server certificate they once operated if that certificate is an organizational asset handed over to a new administrator. Identify the true subject and key control.

## 16. CA Certificate Revocation and Broad-Scope Incidents

When an intermediate CA or root CA key is compromised, blast radius can exceed a single end-entity certificate. Assess all certificates issued under that CA's scope and dependent trust paths.

For an intermediate CA, the parent CA can revoke the intermediate CA certificate. Verifiers must receive revocation status and reject paths depending on that CA per policy.

For a root trust anchor, handling differs. Trust anchors are normally managed directly inside trust stores; publishing a CRL by the root itself does not necessarily cause every party to remove the root from their trust store. Organizations may need to distribute configuration removing or replacing the trust anchor via trusted administrative channels.

During a CA incident:

- Determine the time and scope of key compromise.
- Identify subordinate CAs, end-entity certificates, and dependent systems.
- Halt or restrict signing/issuance operations of the affected CA.
- Revoke intermediate CA certificates or update trust stores as applicable.
- Distribute new status to verifiers.
- Provision replacement CA and keys via verified trust-establishment workflows.
- Assess signatures, sessions, and transactions trusted during the affected window.
- Retain evidence, notifications, and recovery plans.

Never simply delete a certificate file from a CA server and assume the entire trust domain has been eliminated. Trust stores, caches, active sessions, and dependent systems must be handled separately.

## 17. Testing Revocation and Session Termination

Testing must prove certificate status, account status, and connection state are all handled properly.

| Test case | Expected result |
|---|---|
| Valid, unrevoked certificate | Accepted if other checks pass |
| Certificate appears in valid CRL | Rejected per policy |
| OCSP returns `revoked` | Rejected |
| OCSP returns `unknown` | Handled per unknown-status policy; never auto-treated as `good` |
| Stale CRL or OCSP | Stale status not used as fresh evidence |
| Responder unavailable | Defined soft-fail/hard-fail applied and logged |
| Account disabled prior to new login | New authentication rejected |
| Account disabled while session is open | Session revoked or restricted per policy |
| Refresh token revoked | Unable to create new sessions with that token |
| Client certificate revoked while mTLS is open | Connection detected and closed per session-handling mechanism |
| Session ticket used after incident | Rejected or forced to re-authenticate per policy |
| Intermediate CA certificate revoked | Dependent paths no longer accepted |
| Trust anchor removed from config | New paths relying on that anchor rejected once config propagates |

Beyond unit tests, test end-to-end latency: from approval of a revocation request until CRL/OCSP updates, caches refresh, accounts disable, tokens invalidate, and connections actually close.

Good testing observes state at every layer rather than checking only a "revoke success" message from the CA.

## 18. Auditing and Incident Evidence

Revocation workflows must preserve evidence to determine what occurred and when access was actually removed.

Details to record may include:

- Affected identity or asset.
- Issuer, serial number, certificate fingerprint, and related key identifier.
- Revocation reason and approving person/system.
- Request, approval, and CA revocation recording timestamps.
- Timestamp CRL/OCSP published the new status.
- Cache status or critical distribution points.
- Timestamp account was disabled and systems that received the event.
- Tokens, sessions, and connections invalidated or closed.
- Sessions that could not be identified or closed immediately.
- Post-remediation re-verification results.
- New key, new certificate, and recovery approval if applicable.

Logs need integrity protection, time synchronization, and restricted access. Never store private keys, secret tokens, or plaintext credentials in logs. For exceptions like soft-fail or a connection not yet closable, log the reason, accountable owner, and follow-up deadline.

## 19. Operational Checklist

When building workflows for certificate revocation and handling existing access, check:

- Have the target subject, account, certificate, issuer, and serial number been identified?
- Is the revocation reason selected and logged appropriately?
- Did the CA confirm revocation status was recorded?
- Have CRL/OCSP or status mechanisms been updated and distributed?
- Are cache, soft-fail, and hard-fail policies defined?
- Is the account disabled at the authoritative identity source?
- Are access tokens, refresh tokens, session cookies, and token families addressed?
- Are VPN, mTLS, WebSocket, stream, and long-lived connections located and closed?
- Can session resumption or old tickets continue granting access?
- Is an emergency denylist available while PKI status has not propagated?
- Is it confirmed that access was eliminated across critical systems?
- Are plans in place for key rotation, new certificate issuance, and approved access restoration?
- Does an audit trail record request timestamps, status, and execution outcomes?

## 20. Practice Scenarios

**Scenario 1: Certificate revoked while TLS connection remains open**

A device uses a client certificate to establish mTLS. Later the CA revokes the certificate due to suspected key compromise. The current connection continues transmitting data. Does this contradict revocation?

Not necessarily. Revocation updates the certificate's acceptance status; it does not send close commands to established TLS connections. The server or session management system must detect the event and actively terminate the associated connection.

**Scenario 2: Account disabled while access token remains valid**

An employee's account is disabled. Their self-contained access token has remaining lifetime, and the application checks only signature and expiration. Can that person continue accessing?

Possibly. If the application does not check account status or token status, the token may continue being accepted until expiration. Revoke tokens, use introspection/denylists, or limit lifetimes and check status per policy.

**Scenario 3: OCSP responder unavailable**

A system cannot reach the OCSP responder. It continues accepting the certificate under a soft-fail policy. Can it conclude the certificate has not been revoked?

No. The system merely chose to continue despite undetermined status. Record the unknown status, apply compensating controls, and retry status checks per policy.

**Scenario 4: Employee leaves organization while a device certificate is still needed**

An employee leaves and their personal account is disabled. They previously managed a server carrying a company-owned TLS certificate. Should the server certificate be revoked solely because the employee's account was disabled?

Not automatically. Determine who currently controls the asset and key, hand over administrative permissions, rotate personal credentials, and assess key exposure risk. If the server key remains secure and the certificate belongs to the organization, it may continue in use per policy.

**Scenario 5: New certificate issued while old certificate remains active**

A device receives a new certificate after key rotation. The old certificate has not been revoked and remains within validity. Can it be assumed the old certificate is no longer usable?

No. Issuing a new certificate does not automatically revoke the old certificate. Revoke or enforce retirement policy on the old certificate, update status, and close sessions authenticated with the old credential if security requires.

**Scenario 6: Root CA compromised**

An organization discovers its Root CA private key may have been leaked. Is issuing a new CRL sufficient to eliminate risk?

Not necessarily. Root trust anchors are typically managed in trust stores; remove or replace them via trusted administrative channels, assess dependent certificates, replace the CA/key, and handle affected sessions or transactions.

## 21. Decision Workflow

When handling untrusted certificates, accounts, or connections, follow this sequence:

1. **Determine scope:** locate related subjects, accounts, certificates, keys, devices, services, and sessions.
2. **Assess urgency:** distinguish key compromise, role change, misissuance, or CA incident to select response severity.
3. **Block new access:** disable accounts, block credentials, or restrict privileges per policy.
4. **Revoke certificate:** update status at CA and confirm reason, issuer, and serial number.
5. **Distribute status:** update CRL/OCSP, refresh caches, and verify validation policies.
6. **Revoke sessions:** invalidate issued tokens, sessions, tickets, and auth state.
7. **Close connections:** disconnect related tunnels, mTLS, streams, and long-lived connections.
8. **Verify outcomes:** test new authentication attempts, inspect active sessions, and measure propagation latency.
9. **Rotate keys and reissue:** issue a new certificate only after identity and environment are verified secure.
10. **Recover and audit:** re-enable approved permissions, retain evidence, and address residual exceptions.

Certificate revocation, account disablement, and terminating existing connections are three complementary control layers. PKI updates credential status; the identity system alters subject privileges; applications and access infrastructure must revoke sessions or close established connections. Only by coordinating all three layers can an organization reduce the risk that an untrusted credential continues sustaining access.
