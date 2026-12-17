# Collecting Correlated Evidence from Clients, Proxies, and Servers

When digital certificate authentication fails, each component along the path observes only part of the event. The client sees which certificate was presented and what error surfaced during the handshake. A proxy or load balancer may terminate one TLS session, open a second TLS session, or simply forward bytes. The server sees which request reached the application, which identity was mapped, and which access decision was rendered. Reviewing logs from only one side frequently leads operators to mistake certificate errors for network, proxy, or authorization errors.

Effective investigation requires collecting evidence from all relevant hops, normalizing timestamps, and correlating records belonging to the same connection or request. This lesson explains how to collect, preserve, and correlate evidence across clients, proxies, and servers to troubleshoot digital certificate authentication. The content falls within general information security, independent of programming language, operating system, and deployment platform.

After this lesson, you can:

- Identify the roles and visibility boundaries of clients, proxies, and servers.
- List the evidence to collect at each point.
- Synchronize timestamps and use identifiers to link events.
- Distinguish TLS-passthrough proxies from TLS-terminating and re-encrypting proxies.
- Preserve logs, configurations, and network data without exposing private keys or session secrets.
- Build an investigative sequence to pinpoint root causes and validate fixes.

## 1. Why Correlate Multiple Observation Points?

A certificate-authenticated connection can traverse multiple components. Each component may inspect or transform part of the flow:

- The client verifies the server certificate, picks a client certificate if requested, and produces proof of private key possession.
- A proxy may pass traffic through, terminate TLS on the server's behalf, verify client certificates, or initiate a new TLS connection to backend servers.
- The server may verify client-presented certificates directly or accept an identity already verified by the proxy across a trusted mechanism.
- The application may map the authenticated identity to a principal and apply authorization checks.

A client error like "handshake failed" does not reveal for certain which component rejected the connection. Similarly, an application log stating "unauthorized" may happen after TLS succeeded and identity mapped cleanly, yet resource permissions were insufficient.

### Three Questions in Every Investigation

1. **Where did the connection reach?** Did the client establish network connectivity, did the proxy receive the request, and did the backend receive the corresponding session?
2. **Where was TLS authenticated?** At which hop did the client verify the server certificate; did proxy or server verify the client certificate; how many independent TLS sessions exist?
3. **Which decision failed?** Handshake, chain validation, status check, identity mapping, or application authorization?

Answering these three questions narrows the search scope and prevents changing configuration on the wrong component.

## 2. Diagram the Connection Path Before Collecting Logs

First, determine the actual architecture. A proxy can operate in multiple modes, and a single system may use different modes across service routes.

### Case A: TLS-Passthrough Proxy

The proxy forwards the TLS byte stream without decrypting contents. Client and server establish a single end-to-end TLS session. The proxy can observe addresses, ports, duration, byte counts, and limited handshake metadata depending on conditions, yet typically cannot see certificates exchanged inside encrypted sessions.

```text
Client  ======= end-to-end TLS session =======  Server
               [Passthrough Proxy]
```

Here, proxy logs help verify whether traffic traversed or was blocked, while evidence on certificate validation decisions resides on client and server.

### Case B: TLS-Terminating and Re-Encrypting Proxy

The proxy accepts a TLS session from the client, performs front-end verification, then opens a separate TLS session to the backend server. Two sessions and potentially two certificate pairs exist:

```text
Client === TLS session 1 === Proxy === TLS session 2 === Server
         front-end check               back-end check
```

The backend server typically sees the proxy as its network peer. If the proxy forwards client identity via headers or metadata, the server may trust that data only when the proxy-server channel and identity-forwarding mechanism are authenticated, scoped, and protected against spoofing.

### Case C: Proxy Requesting Client Certificates

A proxy may request client certificates and verify chain, EKU, revocation status, and identity itself. It then forwards a verified identifier to the backend server. In this architecture, clarify:

- Is the proxy the sole point performing certificate validation?
- Does the backend re-verify the certificate or trust the proxy-forwarded outcome?
- Are external identity headers stripped from incoming requests before the proxy writes internal headers?
- Does the backend accept identity headers solely from trusted proxies over controlled channels?
- If the proxy fails to verify the certificate, does it halt the request instead of sending a default identity?

Never assume all proxies handle TLS identically. A connection flow diagram and actual configurations form the foundation for subsequent steps.

## 3. Scoping and Establishing an Incident Window

Before gathering data, pinpoint a concrete failing event to investigate. Avoid pulling broad logs across long windows before identifying the affected service, route, or user.

Initial details should capture:

- Error timestamp observed and time zone of the recording device.
- Service name, expected hostname/SAN, and environment where failure occurred.
- Source/destination addresses and ports where lawfully collectable.
- Affected user, device, or workload, using internal IDs rather than unnecessary personal data.
- Operation type: new connection, session resumption, API call, or background task.
- Verbatim displayed error, error code, and last confirmed successful step.
- Most recent changes: certificate, CA, trust store, proxy, DNS, CRL/OCSP, or auth policy.

Capture a bounded investigation window covering briefly before and after the error to observe initiation, retries, and outcomes. For ongoing incidents, preserve evidence prior to config changes that could destroy initial state.

## 4. Synchronizing Clocks and Normalizing Timestamps

Correlating logs across systems is trustworthy only when their clocks are understood. Clients, proxies, and servers may use differing time zones, formats, or precisions. A skew of a few minutes can invert event ordering, especially when analyzing `notBefore`, `notAfter`, `thisUpdate`, `nextUpdate`, or revocation timestamps.

### Timing Metadata to Capture

- Raw original timestamp exactly as logged.
- Source time zone or offset.
- Timestamp normalized to UTC for comparison.
- Precision: seconds, milliseconds, or other granularity.
- Time sync source and known offset, if available.
- Log collection time, distinct from event occurrence time.

Never discard the raw timestamp after normalization. Keeping both raw and UTC values lets investigators audit conversions.

### Checking Clock Skew

If the client logs an error at 10:00:05, the proxy logs a connection at 09:59:58, and the server logs a request at 10:00:12, you cannot conclude the proxy processed before the client. Determine which clock skewed and by how much.

Practical steps:

1. Check time zone configuration and sync status of each device.
2. Compare against an organization-managed reference time source.
3. Estimate skew if exact sync telemetry is unavailable.
4. Record margins of error inside the investigation timeline.
5. Use connection IDs, request IDs, or internal event sequence to confirm before/after order.

## 5. Identifiers for Linking Events

Timestamps and IP addresses alone rarely suffice to correlate logs. A client may open multiple concurrent connections; proxies may pool connections; NAT may place many clients behind one IP; a single request may traverse multiple TLS sessions.

Collect available identifiers:

| Identifier | Usage |
|---|---|
| Connection ID or TLS session ID | Links events within the same connection inside one component |
| Request ID / Correlation ID | Tracks an application request across proxies and backend services |
| Trace ID and span ID | Links distributed processing steps if tracing is supported |
| Client session ID | Helps distinguish new connections from session resumptions; never replaces identity verification |
| Issuer + serial number | Precisely identifies the evaluated certificate |
| Certificate fingerprint | Cross-checks the exact presented certificate version |
| Principal ID | Links auth and authorization decisions to internal accounts or workloads |

Identifiers must be generated or propagated under consistent rules. Proxies should log both incoming and outgoing upstream request IDs if they differ, along with their mapping relationship. Never rely solely on a client-supplied header unless the proxy strips and regenerates it per policy.

## 6. Evidence to Collect from Clients

Clients are usually the clearest vantage point for certificate selection and server certificate verification. Gather enough info to pinpoint which handshake step failed.

### Connection and Handshake Details

- Start time, duration, and connection result.
- Target hostname, IP address, port, and SNI if logged.
- Negotiated TLS version, cipher suite, or parameter group if logs permit.
- ALPN negotiation outcome if relevant to the application protocol.
- Whether the server sent a client certificate request.
- Whether the client presented a certificate and which one was chosen.
- Whether proof of private key possession succeeded.
- Error codes, TLS alerts, and last completed step.

### Certificate Details

- Subject and SAN needed to identify the certificate.
- Issuer, serial number, fingerprint, and validity window.
- EKU, Key Usage, and key algorithm/strength as needed.
- Certificate path constructed by client and chosen trust anchor.
- Hostname verification and revocation status outcomes.
- Keystore status: certificate present, private key usable or locked/inaccessible.

Never collect or transmit private keys. Never log unlocking secrets, keystore passwords, tokens, or sensitive session data. To pinpoint a certificate, use fingerprints or issuer/serial rather than sharing key files.

### Distinguishing Client-Side Failures

| Symptom | Investigation Direction |
|---|---|
| Server certificate issuer untrusted | Trust store, intermediate chain, CA, and path |
| Hostname/SAN mismatch | Target name, SNI, SAN, and routing config |
| Client certificate not selected | CertificateRequest, issuer hints, EKU/KU, keystore, and selection rules |
| Private key unusable | Key access rights, device state, or confirmation prompt |
| Handshake signature failed | Mismatched key, incompatible algorithm, or proof unbound to session |
| Certificate expired/revoked | System time, CRL/OCSP, and certificate lifecycle |

## 7. Evidence to Collect from Proxies or Load Balancers

Proxies are critical observation points because they can alter paths, terminate TLS, or apply custom auth policies. Explicitly document operating mode for the affected service route.

### Routing and Transport Details

- Frontend listener receiving the connection.
- Selected backend or upstream.
- Source/destination addresses and ports on both sides within logging policy limits.
- Connection ID, request ID, and mapping between frontend and backend connections.
- Receive time, upstream send time, wait durations, and outcome.
- Redirects, retries, failovers, or connection pooling usage.
- Whether the proxy runs in TLS passthrough, TLS termination, or re-encryption mode.

### TLS and Certificate Details

If the proxy terminates TLS, collect:

- Client-side TLS version and handshake outcome.
- Whether client certificates are requested.
- Client certificate Subject/SAN, issuer, serial number, or fingerprint.
- Trust store, trust policy, and CA chain used for verification.
- EKU, Key Usage, revocation status, and principal mapping results.
- Rejection reason and internal error code.

If the proxy opens a separate TLS session to the backend, also collect:

- Backend server certificate received by the proxy.
- Trust store and hostname/SAN the proxy uses to verify the backend.
- Client certificate presented by the proxy to the backend if two-hop mTLS is active.
- Backend handshake outcome and failure reason.

### Identity Forwarding Details

If the proxy passes verified identity via headers or metadata, verify:

- External identity headers are stripped or overwritten before setting trusted values.
- Proxy sets values only after certificate verification and mapping succeed.
- Proxy-to-backend channel is authenticated and source-restricted.
- Backend cannot receive the same trusted header directly from unauthorized networks.
- Reference IDs link proxy decisions to backend logs.

Headers carrying Subject or fingerprint are merely forwarded data. Without trust boundaries and source authentication, requesters can inject headers to spoof identity.

## 8. Evidence to Collect from Servers

The server may be the final certificate verification point or simply consume an identity verified by a proxy. Clarify this role before interpreting logs.

### If the Server Directly Verifies Certificates

Collect:

- Timestamp, listener, peer address, and connection ID.
- Received client certificate and chain, identified by fingerprint or issuer/serial.
- Trust anchor, path, and verification results for each critical condition.
- EKU, Key Usage, validity, algorithm, and revocation status outcomes.
- Verification outcome of proof of private key possession.
- Mapped principal or mapping failure reason.
- Final decisions at TLS and application layers.

### If the Server Trusts Proxy-Forwarded Identity

Collect:

- Whether peer address is genuinely an authorized proxy.
- Whether proxy-server channel is authenticated and protected.
- Which identity headers/metadata arrived and from which component.
- Whether request/correlation ID matches proxy logs.
- Whether backend re-checks principal status and authorization.
- Whether any bypass path permits sending forged headers directly.

Do not log "client certificate verified" in backend logs if the backend only accepted a header from a proxy. Distinguish "proxy verified certificate" from "backend verified certificate" to avoid false assertions about where authentication occurred.

### Post-TLS Application Outcomes

If TLS succeeds yet the request still fails, collect:

- Mapped Principal ID and tenant/namespace.
- Account, device, or workload status at request time.
- Evaluated authorization policy.
- Resource, action, and allow/deny result.
- Denial reason code and correlation ID.

This distinguishes certificate errors from locked principals, missing permissions, wrong tenants, or application policies.

## 9. Component Evidence Matrix

| Evidence | Client | Proxy | Server/Backend |
|---|---|---|---|
| Timestamp and time zone | Required | Required | Required |
| Connection ID | Client-side connection | Frontend and upstream | Received connection |
| Request/trace ID | If available | Log both incoming and outgoing IDs | Log received ID |
| TLS termination mode | Not applicable | Required | Identify actual TLS peer |
| Server certificate | Received server cert | Backend cert if terminating TLS | Presented server cert if relevant |
| Client certificate | Selected/presented cert | Received cert if proxy verifies | Received cert or proxy-forwarded identity |
| Trust anchor/path | Client trust store | Frontend/backend trust stores | Server trust store if verifying directly |
| CRL/OCSP | Client-side result | Result at verifying proxy | Result at verifying server |
| Principal mapping | Usually not final decision | If proxy maps | Actual principal used by backend |
| Authorization | Usually not final decision | May have gateway policy | Final resource decision |

Not every field exists in every architecture. Record explicitly "not applicable," "not logged," or "not observed" instead of guessing.

## 10. Collecting Logs, Configurations, and Packet Captures Safely

### Structured Logs

Prefer logs with discrete fields over unstructured single-line text. Useful fields include:

- Raw timestamp, time zone, UTC timestamp.
- Component, environment, listener, and backend.
- Connection ID, request ID, trace ID.
- TLS version, handshake outcome, and error code.
- Certificate fingerprint, issuer, serial number, and principal ID.
- Trust policy/version, CRL/OCSP status, and rejection reason.
- Duration, attempt count, retries, and final result.

Logs should suffice to reconstruct decisions while avoiding full certificates or personal attributes when fingerprints and concise reference fields suffice.

### Versioned Configurations

Capture the configuration effective at incident time, including:

- Listener and upstream TLS modes.
- Trust stores and trust anchor fingerprints.
- Hostname, EKU, Key Usage, and algorithm policies.
- CRL/OCSP config, caches, and unreachable-status handling.
- Client certificate selection rules.
- Principal mapping rules and identity-forwarding headers.
- Relevant authorization policies.

Do not collect only current configuration if the incident occurred before a deployment. Identify the config version at failure time and relevant change history.

### Packet Captures

Packet captures help confirm TCP connections, timing, addresses, retransmissions, resets, and limited handshake metadata. For encrypted TLS, application payloads and many certificate details may be unreadable without appropriate decryption material. Never conclude from unseen certificates in a capture that no certificate was sent.

When collecting packet captures:

- Limit duration, network interfaces, addresses, and ports to investigation scope.
- Protect capture files, as they may hold sensitive metadata or unencrypted traffic from other protocols.
- Record capture point and device clock.
- Compute hashes of evidence files and log the collector's identity.
- Never share private keys or session secrets to decrypt without an approved workflow.
- Decrypt only with authority, clear necessity, and corresponding data protections.

## 11. Preserving Evidence Integrity and Privacy

Forensic evidence may include user identifiers, network addresses, service names, Subject/SAN, internal headers, or sensitive operational metadata. Protect evidence as controlled data.

Principles:

- Collect strictly within necessary scope and timeframe.
- Keep originals read-only; create separate working copies for analysis.
- Record source, collector, timestamp, and collection method.
- Hash original files and re-verify upon handoff.
- Store in access-controlled repositories with retention limits.
- Never edit original logs directly or drop lines contradicting a hypothesis.
- Mask or minimize personal data when sharing outside the investigation team.
- Never collect private keys, passwords, tokens, or session secrets unnecessarily.

To prove configuration changes, retain before-and-after copies, version IDs, and approvals. To prove a specific certificate was used, prefer fingerprint, issuer, and serial number.

## 12. End-to-End Investigation Sequence

A repeatable investigation workflow follows these steps:

1. **Define the event:** record error, service, user/workload, timestamp, and blast radius.
2. **Diagram connection flow:** identify passthrough, TLS termination, re-encryption, and identity mapping points.
3. **Sync clocks:** keep raw timestamps, normalize to UTC, and note known skew.
4. **Pick correlation keys:** collect connection IDs, request IDs, trace IDs, certificate fingerprints, and principal IDs.
5. **Collect client data:** handshake outcome, chosen certificate, trust path, and local errors.
6. **Collect proxy data:** frontend/backend details, TLS mode, verified certificates, forwarded identities, and upstream failures.
7. **Collect server data:** received certificate or metadata, principal mapping outcome, and authorization decision.
8. **Build correlated timeline:** stitch events by correlation IDs, addresses, and corrected timestamps.
9. **Classify failing layer:** network, TLS handshake, path, purpose, status, mapping, or authorization.
10. **Validate hypothesis:** test with one controlled change or small-scope probe; preserve initial evidence intact.
11. **Remediate:** fix the right config or certificate lifecycle issue, then test both passing and failing cases.
12. **Close incident:** document root cause, impact, remediation, owners, and verification evidence.

### Correlated Timeline Example

| UTC Timestamp | Component | Event | Evidence |
|---|---|---|---|
| 08:15:10.100 | Client | Starts connection to service | Client connection ID, hostname |
| 08:15:10.140 | Proxy | Accepts frontend TLS | Frontend connection ID |
| 08:15:10.190 | Proxy | Client certificate verified | Fingerprint, trust policy version |
| 08:15:10.220 | Proxy | Opens backend TLS connection | Upstream connection ID |
| 08:15:10.260 | Server | Receives request with correlation ID | Request ID, proxy peer |
| 08:15:10.275 | Server | Denies due to missing principal permission | Principal ID, policy decision |

In this example, TLS and certificate verification passed at the proxy. The failure occurred in server-side authorization. Altering trust stores or reissuing certificates will not fix the cause; inspect principal mapping or granted permissions.

## 13. Distinguishing Error Categories by Evidence

| Error Category | Typical Evidence | What to Check Next |
|---|---|---|
| Network/DNS | TCP fails to establish, wrong resolution, pre-handshake timeout | DNS, routing, firewalls, proxy listener, and upstream |
| TLS protocol | No shared version or cipher suite | Protocol policies on both sides, proxy config, and compatibility |
| Server cert verification | Client rejects issuer, SAN, validity, or status | Server cert, chain, trust store, and expected hostname |
| Client certificate | No qualifying cert, wrong EKU/KU, or unusable key | CertificateRequest, profile, and client keystore |
| Proxy termination | Frontend passes yet backend TLS fails | Backend cert, upstream hostname, and proxy trust store |
| Identity forwarding | Proxy verifies cleanly yet backend misses or gets wrong principal | Stripped/overwritten headers, proxy-server channel, and mapping rules |
| Identity mapping | Valid cert yet zero or multiple principals matched | SAN/Subject, issuer, namespace, and account status |
| Authorization | TLS and mapping pass yet request denied | Roles, tenant, resource, action, and policy version |
| Revocation status | CRL/OCSP failing, stale, or invalid | Clocks, responder, cache, egress network, and fail policy |

Do not classify errors from a single message string. Identify the originating component, prior successful steps, and independent corroborating evidence.

## 14. Common Investigation Mistakes

- **Pulling only application logs:** misses TLS rejections at the proxy before requests ever reach the backend.
- **Unaware the proxy terminates TLS:** looks for certificates on the wrong side or falsely assumes the backend verified client certificates.
- **Correlating logs by IP address alone:** NAT, connection pooling, and concurrent connections cause false correlations.
- **Ignoring clock skew:** scrambles event ordering and blames the wrong component.
- **Checking only current config:** fails to reflect configuration active when the failure occurred.
- **Capturing packets without recording capture point:** obscures whether packets were altered or traversed a proxy.
- **Sharing key files or session secrets over ordinary channels:** creates key-exposure risk unnecessarily.
- **Modifying config before preserving evidence:** destroys initial state and hinders root-cause analysis.
- **Treating every 401/403 as a certificate error:** may be an authorization denial after successful auth.
- **Trusting identity headers without source checks:** risks accepting client-forged identities.

## 15. Evidence Collection Checklist

### Scope and Timing

- [ ] Recorded error timestamp, time zone, and investigation window.
- [ ] Identified affected service, environment, hostname, route, and subject.
- [ ] Checked clock skew and preserved raw timestamps.
- [ ] Captured configuration version effective at incident time.

### Client

- [ ] Collected handshake error, TLS version, and last successful step.
- [ ] Identified received server certificate and SAN/chain check outcomes.
- [ ] Identified selected/presented client certificate, fingerprint, and Proof of Possession outcome.
- [ ] Collected CRL/OCSP outcomes and error codes.

### Proxy

- [ ] Identified passthrough, termination, or re-encryption mode.
- [ ] Linked frontend and upstream via connection/request IDs.
- [ ] Collected certificates and trust policies on each proxy-terminated TLS side.
- [ ] Checked identity verification and forwarding behavior.
- [ ] Confirmed external identity headers cannot be spoofed.

### Server and Application

- [ ] Determined whether server verifies certificates directly or trusts proxy.
- [ ] Collected principal ID, principal status, and mapping outcome.
- [ ] Collected authorization decision, policy version, and denial reason.
- [ ] Cross-checked correlation IDs against proxy logs.

### Evidence Preservation

- [ ] Kept originals read-only and computed hashes.
- [ ] Recorded source, collector, timestamp, and method.
- [ ] Restricted access rights and retention durations.
- [ ] Avoided collecting unnecessary private keys, passwords, or session secrets.
- [ ] Masked personal data when sharing outside authorized teams.

## 16. Self-Assessment Scenarios

**Scenario 1: Client reports TLS handshake failure, yet backend has zero connection logs.** Where to check first?

Map the connection flow and check the proxy/load balancer. If the proxy terminates TLS, the failure likely occurred at the frontend before traffic reached the backend. Compare client logs against proxy listeners, connection IDs, and frontend errors.

**Scenario 2: Proxy logs client certificate verified successfully, yet backend returns 403.** Should the certificate be reissued?

No basis yet to reissue. Check the principal forwarded by the proxy, channel and header trustworthiness, backend identity mapping, and authorization policies. TLS likely succeeded; the fault may lie in access permissions.

**Scenario 3: Client and server log the same event more than two minutes apart.** Can logs be sorted immediately by displayed timestamp?

No. Check time zones, time sync, and clock offsets. Keep raw timestamps, normalize to UTC, and note margins of error before constructing the timeline.

**Scenario 4: Proxy terminates client TLS and opens a new TLS session to backend.** Which certificate does the backend see?

Normally, the backend sees the client certificate presented by the proxy on the upstream session if upstream mTLS is enabled, or sees no original client certificate if the proxy forwards identity via metadata only. Verify actual configs and logs; never infer from frontend certificates.

**Scenario 5: Backend receives a header containing Subject DN and trusts it as authenticated identity.** What evidence is required?

Must prove the header was generated by a trusted proxy post-certificate verification, external headers were stripped/overwritten, the proxy-backend channel is authenticated, and the backend accepts headers solely from authorized proxies. Subject DN alone does not prove origin.

**Scenario 6: Investigation team asks to export private keys to reproduce a bug.** Should keys be included in the general log bundle?

No. Never include private keys in routine evidence bundles. Reproduce using separate test certificates and keys in a controlled environment, or inspect logs for fingerprints, issuers, serials, and key operation outcomes.

## 17. Conclusion

Investigating certificate authentication incidents requires correlating evidence across clients, proxies, and servers along one unified timeline. First understand whether proxies pass TLS through or terminate and re-originate sessions, then link events via normalized timestamps, connection IDs, request IDs, certificate fingerprints, and principal IDs.

Clients reveal certificate selection and server verification; proxies reveal routing, TLS termination points, and identity forwarding; servers reveal final verification, principal mapping, and authorization decisions. Preserving timely configs and logs, protecting privacy, and omitting key secrets keeps evidence verifiable. By cleanly distinguishing network, TLS, certificate, mapping, and authorization errors, operations teams fix the right component, confirm outcomes, and avoid weakening trust policies during remediation.
