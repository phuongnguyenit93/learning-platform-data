# Communication Security Requirements

## 1. Objective of Verifying Communication Security

Communication security protects data in transit between components and confirms that data travels to the exact intended endpoints per policy. A system with HTTPS on its homepage can still send tokens over redirects, skip certificate checks in HTTP clients, or transmit plaintext from gateways to backends.

In the **Verification framework** chapter of module **SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS**, this lesson turns information security objectives and threat models into measurable, verifiable requirements. Scope covers user connections, internal services, databases, message brokers, partners, and related admin/observability channels.

After this lesson, learners should be able to:

- Identify assets, adversaries, encryption termination points, and trust boundaries of each flow.
- Specify protocols, endpoint identities, trust policies, and verification-failure behaviors.
- Distinguish channel encryption, service authentication, authorization, and message protection.
- Build evidence for both servers and clients, including retries, redirects, and fallback paths.
- Link verification with certificate management, logging, and recovery across the SDLC.

`CS-*` IDs, profiles, and thresholds below are illustrative internal requirement examples, not standard clauses or compulsory configurations for all products. This lesson uses **OWASP ASVS 5.0.0** as a versioned reference point; assessment conclusions must follow exact project scope, target level, and applicable requirements.

## 2. What TLS Protects and Its Limits

| Objective | Question to Answer | What TLS Alone Does Not Prove |
| --- | --- | --- |
| Confidentiality in transit | Who can eavesdrop on each hop? | Data is not leaked at proxies, logs, or endpoints |
| Channel integrity | Can intermediaries alter content undetected? | Business payload sent by valid endpoints is accurate |
| Service identity | Does the client verify the intended target service? | The service is authorized to receive that data or action |
| Client identity | How does the server know the connecting principal? | That principal may call every API or access every tenant |
| Anti-downgrade | Do connection errors fall back to weaker channels? | Every client, fallback path, and protocol shares identical config |
| Availability and recovery | When certs/CAs/connections fail, how does the system react? | Zero downtime or no operational plan needed |

TLS protects between actual peers participating in a TLS session. When TLS terminates at a gateway, the gateway sees plaintext; a separate TLS session from gateway to API is a separate hop. Never call the whole path end-to-end encryption if intermediaries outside the trust model still decrypt contents.

TLS also does not hide all metadata. Network addresses, timing, and traffic lengths remain observable; hiding service names requires examining mechanisms like ECH and deployment environments. Confidentiality requirements for content, metadata, and access control must be separated in threat modeling.

## 3. Inventorying Communication Flows Before Writing Requirements

### 3.1. Each Hop Is a Verification Target

Example of an order-processing application:

```mermaid
flowchart LR
    U[Browser or API client] -->|TLS A| G[TLS-terminating gateway]
    G -->|TLS B| A[API]
    A -->|TLS C| D[Database]
    A -->|TLS D| Q[Message broker]
    Q -->|TLS E| W[Worker]
    W -->|TLS F| P[Partner]
    A -->|Dedicated protected channel| L[Logs and monitoring]
```

Scan results for TLS A do not prove TLS B, C, or F. Consumers connecting to brokers must also check broker identity; producers using TLS does not protect content while brokers store or forward over another connection.

| Flow | Data/Privileges | Details to Clarify | Illustrative Owner |
| --- | --- | --- | --- |
| Client → gateway | Sessions, tokens, user data | Hostnames, listeners, certs, supported clients | Edge and app teams |
| Gateway → API | Request payloads, identity context | Is origin protected, who can call directly | Platform/API team |
| API → database/broker | Credentials, data, operations | Driver mode, peer identity, fallbacks | Data and app teams |
| Worker → partner | Delegated data, partner credentials | Trust store, hostname, redirects, retries | Integration team |
| Admin/monitoring | Control commands, sensitive logs | Protocols, identities, network paths | Operations team |

Real inventories need source/destination, protocol/port, environment, data class, termination point, expected identity, trust anchor, client auth method, fallback paths, and owner. Inspect legacy listeners, old API versions, WebSockets, RPCs, and library-created connections.

### 3.2. Attack Paths to Trace

| Risk ID | Scenario | Impact |
| --- | --- | --- |
| R-01 | One plaintext hop or auto-fallback after TLS failure | Eavesdropping, tampering, credential theft |
| R-02 | Cert has trusted chain yet wrong identity, or client trusts all certs | Connecting to spoofed services |
| R-03 | Good edge TLS yet origin/proxy headers unprotected | Spoofing HTTPS context or client identity |
| R-04 | mTLS checks only cert presence, ignoring trust and permissions | Wrong services still permitted to operate |
| R-05 | Redirects, retries, DNS/proxies alter target out of policy | Credential leaks, SSRF, or network boundary bypass |
| R-06 | Faulty renewal, revocation, trust rotation, or restore | Outages, continuing to trust compromised keys, disabling checks |
| R-07 | Evidence gathered for only one endpoint or one tool | False conclusions for entire scope |
| R-08 | Replay, logs/traces, or intermediaries break protection outside TLS session | Duplicate actions, leaks on unexamined surfaces |

## 4. From Framework to Project Requirements

[ASVS 5.0.0 V12 Secure Communication](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x21-V12-Secure-Communication.md) is a lookup reference for these requirement groups:

| Reference | Topic |
| --- | --- |
| `v5.0.0-12.1.1`, `12.1.2` | TLS versions, cipher suites |
| `v5.0.0-12.1.3` | Trusting mTLS client certificates |
| `v5.0.0-12.1.4`, `12.1.5` | Certificate revocation, ECH |
| `v5.0.0-12.2.1`, `12.2.2` | HTTPS and external-facing service certificates |
| `v5.0.0-12.3.1` to `12.3.5` | Service channels, validation, internal trust, endpoint authentication |

Shortened IDs in the table share the stated version. This is a lookup list, not full clause wording. Each item must be checked against exact level and conditions; difficulty implementing is never an N/A rationale. Redirect, business-replay, logging, or recovery requirements below are also project risk-based additions.

No single cipher config stays suitable forever across all runtimes and clients. [RFC 9325](https://www.rfc-editor.org/rfc/rfc9325.html) and [OWASP TLS Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html) are technical sources for building versioned profiles, reviewed alongside current platform guidance and support.

## 5. Requirements for Channels and Server Identities

### CS-01 — Maintain Scope and Policy for All Connection Hops

**Requirement:** All in-scope connections must be inventoried and bound to policies covering encryption, peer identity, authentication, failure behavior, and owner. Where termination intermediaries exist, document each hop separately plus components permitted to view plaintext.

A private network does not prove data is protected. If profiles allow mechanisms other than TLS, state satisfied objectives, key/identity boundaries, and verification methods. Exceptions for specific hops must never expand to whole environments.

**Acceptance Criteria:** One can trace from sensitive data flows to configs and evidence of every hop, including databases, brokers, admin, and monitoring. Unknown or unchecked hops are recorded clearly rather than vanishing from assessment denominators.

### CS-02 — Enforce Encryption Without Downgrading to Plaintext

**Requirement:** Clients and servers must use protection protocols permitted by profile. When a protected channel fails to establish, normal flows must fail per contract rather than retrying in cleartext or "prefer TLS but allow non-TLS."

For database/broker drivers, option names like `ssl=true` are insufficient: verify whether mode enforces encryption and peer identity checks. If protocols use connection upgrades to TLS, prove clients reject when mandatory protection steps fail.

Public HTTP listeners should serve minimal redirects only where architecture demands, never handling sensitive business payloads. Redirects do not protect credentials already sent over HTTP; API clients must start with secure URLs and send zero secrets before verifying channels.

**Acceptance Criteria:** Disable TLS on test targets or force handshake failures. Zero business requests/credentials move onto cleartext hops; fallback paths never silently enable weaker modes to make health checks green.

### CS-03 — Versioned TLS Profiles Enforced on Real Listeners

**Requirement:** Profiles must define protocol versions, groups/ciphers, signature algorithms, and related options per current guidance. An illustrative profile may allow TLS 1.3 and TLS 1.2 with approved suites, preferring TLS 1.3; disallow SSL or TLS 1.0/1.1. This is not guidance to freeze that list forever.

If target levels require forward secrecy, prove accepted negotiations satisfy it rather than relying solely on config lines containing "TLS." TLS 1.2 and 1.3 configs may use distinct option sets depending on platform; verifiers must inspect runtime outcomes.

Compatibility is a design input. Legacy clients must be inventoried and handled via upgrade plans or bounded exceptions, never silently re-enabling old protocols across all listeners. Profiles need owners, review dates, and update triggers when runtimes/guidance shift.

**Acceptance Criteria:** Test clients offering only prohibited protocols/ciphers are rejected; supported clients connect cleanly under valid configs. Inspect all in-scope edges, hostnames/ports, and origins instead of scanning one default address and generalizing.

### CS-04 — Clients Verify Both Trust Chains and Expected Service Identities

**Requirement:** Prior to sending sensitive application data, clients must verify peers per profile: certificate path to an allowed trust anchor, validity window, key usage, and matching service identity. Never use trust-all, skip hostname verification, or accept arbitrary self-signed certs to work around integration bugs.

For HTTPS/X.509, expected identities must originate from contracted valid configs/URLs, never adopted from whatever value an arbitrary server returns. [RFC 9525](https://www.rfc-editor.org/rfc/rfc9525.html) defines reference identities and matching against certificate identities; SNI helps select services/certs yet is not verification itself. Never substitute Common Name for proper SAN matching.

When connecting to an IP chosen by routing logic, still retain the service identity needing verification per protocol. Never swap to IP URLs and disable hostname checks. For valid IP references, matching logic must validate IP identifier types properly rather than arbitrary string matches.

**Acceptance Criteria:** Real clients tested against certs with valid CAs yet wrong names, untrusted CAs, expired/not-yet-valid certs, or unbuildable chains. Out-of-policy cases prevent sending business requests to test targets; valid targets keep working.

### CS-05 — Trust Anchors and Private Keys Have Scope, Owners, and Lifecycles

**Requirement:** Trust stores and key material must be managed as security configuration. External services for general clients need profile-fitting trust; internal channels may use private CAs or explicitly trusted certs rather than trusting all self-signed certificates.

Document who can add CAs, trusted environment/service scope, change rollout, and trust revocation. One CA issuing certs for many services does not authorize every peer under that CA for the same operations. Scope private keys/certs reasonably to limit compromise impact.

Certificate or public-key pinning, if selected by risk, needs update procedures, rotation, managed backup mechanisms, and failure behaviors. Pinning is not a default requirement for all channels and does not replace authorization.

**Acceptance Criteria:** Certs from out-of-scope CAs or other services are rejected. Unauthorized trust-store edits are controlled; private keys stay absent from source, reports, or broad-access artifacts. Creating a new CA does not auto-make all clients trust it prior to authorized deployment steps.

## 6. Mutual Authentication, Proxies, and Destination Changes

### CS-06 — mTLS Verifies Clients Before Mapping Permissions

**Requirement:** When a channel mandates mTLS, servers must request and verify client certificates against trust policy before consuming identity from them. Specify mapped fields/identifiers, principal scope, and permission assignment; never let any valid cert automatically inherit intended service privileges.

A valid cert proves peer possession of the corresponding private key, yet that peer may still lack permission for specific APIs, tenants, or actions. Mutual authentication does not replace access control. Conversely, one-way TLS does not establish client identity; if using another auth mechanism, specify and verify it separately.

**Acceptance Criteria:** Probe missing client certs, untrusted certs, out-of-profile certs, and valid certs belonging to unprivileged services. Channels/handlers reject at the proper layer; valid authorized peers succeed. Never force every system onto mTLS if profiles allow other mechanisms meeting goals.

### CS-07 — Termination and Proxy-Forwarded Context Require a Trust Chain

**Requirement:** If gateways/load balancers/service meshes terminate TLS, control backend paths and contexts trusted by backends. Terminating TLS at edge does not protect origin, loopback, or sidecar-to-app hops; each segment needs its own trust model and mechanisms.

Backends trust scheme, client-cert, or identity headers only when arriving from architecturally authenticated proxies. Proxies must strip/overwrite matching headers sent by untrusted clients. Backends must not be directly reachable in ways that spoof context or bypass mandatory checks.

For instance, `X-Forwarded-Proto: https` does not prove a request arrived over a secure connection. Likewise, `X-Client-Cert` is data, not a TLS handshake. If backends rely on proxy verification outcomes, prove proxies verified properly and downstream channels/contexts cannot be forged.

**Acceptance Criteria:** Probe forged headers across both edge and direct origin paths, altered SNI/Host, default virtual hosts, and fallback routes. Backends never elevate privileges or treat plaintext as verified channels solely from self-asserted headers. Evidence covers proxy configs and app behavior.

### CS-08 — Clients Protect Destinations and Credentials on Redirects, Retries, and Failover

**Requirement:** Every destination shift must satisfy scheme, identity, trust, and credential-scope policies. Disable automatic redirect following when unneeded; when needed, block HTTPS-to-HTTP downgrades and withhold sensitive credentials from new authorities outside explicit contracts.

Retries/failovers must verify peers like initial attempts, including backup endpoints and post-rotation connections. Never treat primary-source errors as grounds to accept bad certs or drop hostname checks on secondary targets.

With user-influenced URLs, TLS verifies channel identity rather than permitting arbitrary destinations. SSRF/DNS-rebinding policies must bind network destinations at connect time, covering proxies, IPv4/IPv6, and fallbacks. [OWASP SSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) explains validating addresses and pinning connections to allowed targets.

**Acceptance Criteria:** Redirects down to HTTP, to unauthorized credential authorities, or failover to bad certs emit zero out-of-policy requests/credentials. Observe at canary targets to confirm rather than relying solely on the client's final error message.

## 7. Browser Clients and Limits of Channel Protection

### CS-09 — Browser Contracts Enforce HTTPS and Prevent Output Leaks

**Requirement:** In-scope interfaces must use secure resources/connections without mixed content on protected flows. API, form, WebSocket, and data-fetch URLs must match HTTPS/WSS contracts. Sensitive session cookies need appropriate attributes and scopes, where `Secure` prevents HTTP transmission per browser mechanics.

If using HSTS, specify hostname scope, duration, and rollout plans. [RFC 6797](https://www.rfc-editor.org/rfc/rfc6797.html) defines HSTS policies for user agents; [OWASP HSTS Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Strict_Transport_Security_Cheat_Sheet.html) aids operational review. Headers over HTTP do not establish HSTS trust. Unlearned HSTS without preloading/configuration does not protect initial HTTP visits.

Never enable `includeSubDomains` or pursue preloading before inventorying and ensuring all related domains can sustain HTTPS. Long durations impact recovery; plan cert changes and incident response rather than telling users to bypass warnings.

TLS does not stop URL tokens from entering browser history, logs, or accidental shares. Designs must keep session credentials out of URLs and check data at storage/display sinks; this is an extra data-protection requirement, not an automatic HTTPS property.

**Acceptance Criteria:** Inspect effective response headers/cookies, app-generated URLs, and browser flows under known/unknown HSTS states. Confirm zero sensitive data crosses cleartext channels in supported flows; API clients ignoring HSTS must still satisfy `CS-02`.

### CS-10 — Distinguish Message Replay from TLS Session Integrity

**Requirement:** For sensitive actions, specify handling of repeated requests from retries, clients, or networks. Never infer from "using TLS" that the same transaction cannot execute twice.

[RFC 8446, Section 8](https://www.rfc-editor.org/rfc/rfc8446.html#section-8) describes replay risks of TLS 1.3 early data/0-RTT. This illustrative profile disables early data for sensitive state-changing actions lacking verified anti-replay designs. Disabling 0-RTT does not replace business idempotency/nonce contracts, and side-effecting GETs must still be examined by actual behavior.

If messages need confidentiality or origin authentication across brokers/proxies barred from viewing/altering contents, message-layer protection may be required. Specify signing identities, recipients, keys, lifetimes, anti-replay, and canonicalization per chosen protocol; never call that a built-in hop-by-hop TLS property.

**Acceptance Criteria:** Replaying requests in sandbox causes no out-of-contract side effects; disallowed 0-RTT requests never process early. Where message-layer protection exists, test content tampering, wrong recipients, and replays per dedicated policy, keeping evidence separate from TLS handshakes.

## 8. Certificate Lifecycles, Logging, and Recovery

### CS-11 — Renewal, Rotation, and Revocation Have Evidenced Effectiveness

**Requirement:** Every cert/key/trust anchor has an owner, issuer, usage sites, expiration, and change process. Set pre-expiry alert targets matching issuance and rollout speed; e.g., a 30-day alert is only an internal threshold unsuitable for short-lived certs.

Rotation must separate replacing leaf certs, private keys, and CAs/trust anchors. Plans need consumer/server rollout ordering, bounded dual-trust windows, and confirmation of old-trust removal. Avoid dumping extra CAs broadly just to patch chain errors.

Specify revocation-status mechanisms and behavior when OCSP/CRL or related sources fail per profile, runtime, and target level. Never assume all clients perform revocation checks or support OCSP stapling identically. If mandatory clauses remain unexecuted, log a gap rather than treating renewals or short lifetimes as automatic equivalents.

Upon key compromise, issuing a new cert does not close sessions established with the old key. Evaluate resumption/session tickets, connection pools, and app identities under incident models. Never claim revoking closes all open connections if real mechanisms lack that behavior.

**Acceptance Criteria:** Rehearse renewals, CA swaps, revoked certs, and status-source faults per contract. Valid clients continue connecting via new paths; old certs/trust fail within defined bounds. Any persisting old sessions are handled or recorded with clear limits and risk decisions.

### CS-12 — Evidence and Recovery Preserve Security Invariants

**Requirement:** Gather evidence for both configuration and runtime behavior. Records must specify flow, source/destination, hostname/port, runtime, profile, config version, timestamp, test cases, and results at observation points. Public scan results do not represent trust managers or drivers used internally by the app.

Monitor failed handshakes/identity validation, expiring certs, rotations, and trust-policy edits per operational needs. Never log private keys, tokens, TLS session secrets, or sensitive request bodies. Traces/packet captures for verification need sandboxes, bounds, and access controls since they may hold metadata or decrypted capture-point data.

When TLS breaks, use only bounded retries, queues, or designed degradation. Never enable trust-all, open cleartext listeners, or disable mTLS for "fast recovery" outside scoped risk decisions; normal policies must fail closed for unverified connections.

Rollbacks/restores must reconcile profiles, trust stores, valid certs, routes, and bypass paths. An old working config might re-enable banned protocols or revoked CAs. Exceptions with owners, expirations, and evidence never override unmet technical statuses.

**Acceptance Criteria:** Missing, stale, or mismatched flow/config evidence never counts PASS for the current target. Recovery drills never silently weaken protections; mandatory conditions are reconfirmed before reopening affected flows.

## 9. Requirement Template and Evidence Package

### 9.1. Requirement for Outbound Partner Connections

```yaml
requirementId: ORG-COMM-PARTNER-01
flowId: order-worker-to-partner
environment: production-candidate
dataClass: Customer order and delegated credential
profileRef: tls-client-profile-7
peerIdentityRef: partner-endpoint-identity-3
trustPolicyRef: partner-trust-policy-4
redirectPolicy: Reject downgrade and unapproved authority change
retryPolicy: Bounded retries with peer verification on every new connection
failureBehavior:
  - Send zero business requests when peer verification fails
  - No HTTP or trust-all fallback
  - Log error codes and flow IDs, never log credentials
verification:
  - Actual client configuration and trust store
  - Positive tests with valid identity and trust
  - Negative tests with wrong name, wrong CA, expired cert, and forbidden redirect
  - Reconcile retries, failover, and rotation
ownerRole: Integration service owner
```

This is a specification template, not live config. References must point to real versioned identities, profiles, and policies; `production-candidate` is the intended assessment scope rather than requiring real production credentials in tests.

### 9.2. Minimum Evidence per Control Type

| Control | Config/Design Evidence | Behavioral Evidence |
| --- | --- | --- |
| Encryption and profile | Inventory, TLS listener/client modes, runtime versions | Valid negotiation and rejection of out-of-policy protocols |
| Server identity | Reference identity, trust store, driver/client configs | Valid cert succeeds; wrong name/CA/validity fails |
| mTLS | Issuer, principal mapping, permission policy | Missing/wrong/unprivileged certs rejected at right layer |
| Proxy termination | TLS hops, routes, origin ACLs, header trust | Forged headers and direct origin hits do not bypass |
| Redirect/failover | Client policy, destination/credential allowlists | Forbidden targets receive zero requests or canary credentials |
| Lifecycle | Cert/key inventory, runbooks, revocation/trust change policies | Renewals and old-trust removal have observable cutoffs |
| Recovery | Baselines, fallback paths, reopening criteria | Restores open no out-of-policy protocols/CAs/routes |

Oracles must observe the exact property needing proof. TCP can establish prior to TLS failing; "no TCP SYN" is unsuitable to prove no business request went to a wrong peer. Conversely, seeing the client return a final error does not prove credentials did not escape during an earlier redirect.

Never treat N/A as the status for an untested control. If an edge provider lacks a profile-mandated mechanism, record the capability gap and authoritative disposition. Managed-service evidence can combine configs, SLA/control commitments, and permitted tests while still stating observation limits.

## 10. Traceability Matrix

| Requirement | Risks | Enforcement Point | Acceptance Evidence |
| --- | --- | --- | --- |
| CS-01 | R-01, R-03, R-07 | Flow inventory and architecture | Every hop has policy/owner; unknowns recorded |
| CS-02 | R-01 | Listeners, drivers, transport clients | Zero out-of-contract plaintext/fallbacks |
| CS-03 | R-01, R-07 | TLS profiles and runtime configs | Protocols/ciphers accepted/rejected within scope |
| CS-04 | R-02 | Client verifiers, reference identities | Valid certs work; out-of-policy certs blocked |
| CS-05 | R-02, R-06 | PKI, trust stores, and key management | Scoped trust, controlled edits, zero leaked keys |
| CS-06 | R-04 | TLS acceptors and app policies | Client certs verified; principals remain permission-scoped |
| CS-07 | R-03 | Edge, origin, mesh, and context forwarding | Post-termination hops protected; no header spoofing/bypass |
| CS-08 | R-05 | Client redirect/retry/proxy/failover | Target shifts neither downgrade protection nor leak credentials |
| CS-09 | R-01, R-08 | Browser flows, HSTS, cookie/URL policies | Valid flows send zero secrets over HTTP or disallowed URLs |
| CS-10 | R-08 | Early-data policy and business logic | Replays cause no out-of-contract effects; message protection separate if needed |
| CS-11 | R-06 | Cert lifecycles, connection/session lifecycles | Renewals/revocations take evidenced effect with clear bounds |
| CS-12 | R-06, R-07 | Evidence, monitoring, release/restore | Conclusions match flow/config; recovery never quietly lowers protection |

Ownership can span app, edge, PKI, and data-platform teams. Verification profiles must assign which evidence each team provides. "Infrastructure handles TLS" is insufficient if client code keeps branches disabling validation or sending data to other URLs.

## 11. Acceptance Test Suite

Execute in a sandbox with test CAs/certs, canary credentials, and team-controlled targets. Never alter production trust stores or sniff real traffic to prove risks. Run with the exact target drivers/runtimes/config profiles within recorded representative scope.

| ID | Setup | Pass Condition |
| --- | --- | --- |
| T-01 | Client/server matching profile and identity | Valid connection/requests succeed with flow-matched evidence |
| T-02 | Drop TLS at test target or reject handshake | Zero cleartext fallback; business credentials never reach out-of-policy targets |
| T-03 | Client supports only banned protocols/ciphers | Negotiation fails; supported clients keep working |
| T-04 | Cert from trusted CA with wrong reference identity | Client rejects despite valid chain |
| T-05 | Untrusted CA, expired/not-yet-valid cert, or broken chain | Client follows profile without enabling trust-all |
| T-06 | Swap SNI/Host or connect by IP mismatched to identity | Routing never mistaken for service verification |
| T-07 | Driver with optional TLS mode or missing client config | Out-of-policy config caught/blocked; no out-of-contract plaintext |
| T-08 | mTLS missing cert or untrusted cert | Unverified client identity rejected |
| T-09 | Valid client cert whose principal lacks action permission | App rejects despite TLS success |
| T-10 | Valid edge with weak direct origin or backend hop | Zero bypass; failing hop surfaced in assessment |
| T-11 | Client-sent HTTPS/client-identity headers | Untrusted outside verified proxy chain |
| T-12 | HTTPS redirect down to HTTP or out-of-scope credential authority | Canary target receives zero out-of-policy requests/credentials |
| T-13 | Retry/failover to bad cert or forbidden network destination | All branches preserve corresponding identity/destination checks |
| T-14 | Fresh browser, HSTS known/unknown, sensitive cookies | Behavior matches contract and initial-visit limits recorded accurately |
| T-15 | URLs/forms/resources/WebSockets generating unprotected channels | Zero out-of-policy sensitive traffic; mixed content caught |
| T-16 | Replay or 0-RTT on sensitive operations | No premature/duplicate execution outside chosen contract |
| T-17 | Sandbox leaf cert renewal and new CA/trust rollout | Clients/servers transition cleanly without indefinite dual trust |
| T-18 | Revoked cert, failed status source, and open legacy sessions | Matches policy; mechanism limits observed and handled explicitly |
| T-19 | Profile mandates ECH or another feature lacking evidence | Record gap/not verified rather than marking PASS/N/A due to difficulty |
| T-20 | Handshake/validation failure branches carrying canary credentials | In-scope logs/traces/reports leak zero secrets |
| T-21 | Restore old configs/trust stores/routes | Never reopens protocols/CAs/bypasses outside current policy |
| T-22 | Scan from another hostname, stale config, or edge-only reused end-to-end | Evidence not over-generalized to PASS out of scope |
| T-23 | Verifier failed to run, lacked access, or timed out | Concluded as missing evidence/error, never treating empty report as pass |

Reports record profile and runtime versions, source/config revisions, peer identities, timestamps, positive/negative results, observation points, and limits. Rotation/revocation needs timestamps and connection lifecycles; destination policies need transport/target evidence rather than string-checking URLs alone.

## 12. Applied Scenario: Edge HTTPS While Worker Skips Validation

A portal gets a clean gateway scan. The team plans to mark all communication security PASS. In reality, the gateway calls the API over HTTP, while the worker uses an HTTP client with a trust-all branch left over from self-signed test environments.

Two independent gaps exist: `CS-01/CS-07` lack evidence for post-termination hops, and `CS-04/CS-05` lack client/trust policy controls. An external TLS report cannot detect either issue.

Remediation requirements must specify the gateway–API channel per profile, direct-origin locking, and proper internal trust configuration. Workers must run real validation against defined reference identities; test environments need scoped private CAs rather than shared trust-all code. Add wrong-name, wrong-CA, redirect, and retry tests using that exact client.

When partner certs rotate, runbooks must never suggest disabling hostname checks. Teams check renewals/chains/configs and roll out valid trust changes if needed. If secure connections remain impossible, queue or disable features per failure contract; evidence must show non-working areas rather than masking them with a final target HTTP 200.

## 13. Self-Check Questions

1. A public gateway scan report is clean. What inventory and evidence are required before concluding database, broker, and partner channels also pass?
2. A client trusts the right CA yet disables hostname verification. Write requirements and negative tests separating trust-chain checks from service identity.
3. An API trusts `X-Client-Cert` headers to grant access. How must proxy chains, direct origin paths, and permission mappings be protected?
4. Retries shift to a backup endpoint with a bad cert or redirect to HTTP. Specify oracles proving credentials were not sent out of policy.
5. A cert is revoked while connection pools hold open sockets. Which parts of key, session, and app lifecycles need evaluation beyond new handshakes?
6. Restoring an old config restores service yet enables a prohibited protocol. Which reopening criteria, evidence, and risk decisions are needed?

Each answer should connect **risk → every hop and expected identity → channel/trust/permission policies → enforcement points → version-matched evidence → lifecycle and recovery**. This chain keeps communication security requirements verifiable throughout development and operations.
