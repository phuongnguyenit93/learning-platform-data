# Mutual TLS

## 1. From an encrypted channel to mutual authentication

In the **Communication security** chapter, mutual TLS, abbreviated **mTLS**, is a way of using TLS in which both sides authenticate their peer using certificates and proof of possession of the corresponding private key according to the chosen configuration.

In a typical server-authenticated TLS connection, the client verifies the server, but the server does not necessarily identify the client via a certificate. With mTLS, the server also requires and verifies the client's certificate identity. This fits communication paths that need to identify workloads, integration applications, or devices within a trust domain.

mTLS helps protect the confidentiality and integrity of data over the protected connection segment while providing an authenticated peer identity. However:

- Having an encrypted channel is insufficient without verifying the correct peer identity.
- A valid certificate does not automatically authorize every API.
- A workload identity does not automatically prove the end-user identity or business tenant.
- If TLS terminates at a proxy, the protection and authentication of that segment do not automatically extend to subsequent segments.

For security requirements specification, "services must use mTLS" must be made concrete as:

**Data flow → expected peer → trust domain → certificate verification → authorization → lifecycle and evidence.**

Service names, identity URIs, thresholds, and lifetimes in this lesson are design examples. They are not default configurations or mandatory levels for every system.

## 2. Components and terminology to align on

| Component | Role | What must NOT be inferred |
|---|---|---|
| Workload certificate | Binds a public key to an identity under issuance policy | That the presenter is allowed to perform every action |
| Private key | Used to prove key possession in the protocol | That it can be shared across all replicas or services without consequence |
| CA and certificate chain | Provides an authentication relationship to an accepted trust anchor | That every certificate with a valid chain belongs to the intended environment or role |
| Trust store | The set of trust anchors used for a purpose | That the host's default CA store is appropriate for every internal client |
| SAN — subject alternative name | Where DNS, URI, or other identity forms may be represented | That every SAN has the same semantics or is allowed as a workload identity |
| Key usage and extended key usage | Restricts key/certificate purpose per profile | That a server certificate is always valid as a client certificate |
| Authorization policy | Decides which actions an identity may invoke | That a successful TLS handshake means the request is authorized |

Certificates are typically public data for presenting identity. Private keys must be protected. Do not place private keys in logs, repositories, container images, or public configuration bundles merely because certificates can be shared.

If using hardware or a key-management service, the application can perform cryptographic operations without directly reading key bytes. Requirements must still govern which principal may use the key and the lifecycle of that permission.

## 3. How mTLS works conceptually

Consider service A calling service B:

```text
Service A                                      Service B
   |------ TLS setup and parameters ----------->|
   |<----- server identity and evidence --------|
   |------ client identity and evidence ------->|
   |<===== mutually authenticated TLS channel =>|
   |------ application request ---------------->|
   |       B continues checking A's permissions |
```

The diagram shows logical responsibilities, not the exact order of every message in every TLS version.

### 3.1. Client responsibilities

The client must verify:

1. The server certificate chain leads to a trust anchor accepted for this flow.
2. The certificate is within its validity period and satisfies the profile for algorithms, usage, and trust status.
3. The server identity matches the peer the client intends to call.
4. No verification errors are bypassed via "trust all" settings or disabled identity checks.

For endpoints with DNS identities, server-name verification must follow the mechanism designed for that identity. Routing to the right IP or sending the right virtual-host selection data does not by itself prove the server is the intended peer.

If using workload URIs rather than only DNS, there must be corresponding identity-verification rules supported by the library or control layer. Do not arbitrarily disable hostname verification on the assumption that any CA replaces peer verification.

### 3.2. Server responsibilities

The server must require a client certificate on the specific listener or flow requiring mTLS, verify the chain and profile, and map the identity to a meaningful internal principal.

Client identity is not necessarily a hostname. Select the SAN or identification mechanism defined by policy, verify the trust domain, and handle cases with multiple identities, ambiguous identities, or missing required identities.

The client must prove possession of the corresponding key in the protocol. Merely holding a copy of the public certificate file is not enough to authenticate as that principal.

### 3.3. TLS protects a connection segment

After the handshake, application data on the TLS segment is protected according to the negotiated protocol and configuration. That does not automatically protect:

- Data after a legitimate endpoint has decrypted it.
- Content written to logs or storage.
- Subsequent transmission segments after TLS termination.
- Abuse by an authenticated workload with overly broad permissions.

Explicitly depict TLS termination points in architecture diagrams instead of drawing a single "encrypted" arrow across the entire system.

## 4. Specifying identities and trust domains

### 4.1. Choose an unambiguous representation

Example URI identities defined by a hypothetical system:

```text
urn:example:workload:production:order-api
urn:example:workload:production:inventory-api
```

This is an illustrative internal convention, not a requirement that every platform use the same format.

Policy must specify the issuing source, which certificate field is read, normalization, environment, and identity scope. Do not infer authorization by searching for a service-name substring anywhere in the subject or certificate.

A stable identity can be preserved when a certificate is renewed, but unrelated workloads must not share keys and unintentionally become the same principal.

### 4.2. Right trust anchor is insufficient if the profile is too broad

If a server accepts any certificate from a very broad set of CAs, it may admit clients outside the intended business domain. Bind issuer, profile, and identity narrowly enough for the flow.

Questions to settle:

- Does production trust test-environment certificates?
- Which CA issues client identities and which CA issues server identities?
- Are multi-purpose certificates accepted?
- How are missing or out-of-namespace identities handled?
- When multiple trust anchors exist during a transition, what is the permission scope of each domain?

A self-signed certificate is not trusted simply because it self-signed successfully. If a trust anchor or pinning is configured intentionally, manage it as a trust decision with a lifecycle, not as an authentication bypass.

## 5. From authenticated identity to business call permissions

### 5.1. Two decisions that must be kept separate

A call path needs both:

```text
Peer authentication:
    which identity has the peer proved?

Authorization:
    is that identity permitted to perform this action
    on this resource and in this context?
```

Example policy:

| Client identity | Action | Illustrative outcome |
|---|---|---|
| `production:order-api` | Read stock availability via granted API | Allowed within business scope |
| `production:order-api` | Adjust inventory quantities | Denied unless action is granted |
| Client with valid chain but ungranted identity | Call internal API | Denied by default policy |
| Test-environment identity | Call production inventory | Not trusted or not authorized per chosen boundary |

Depending on the architecture, a case may be blocked at the handshake or at the application gate. State clearly which layer enforces each condition; do not require every authorization failure to surface as a TLS error.

### 5.2. Do not treat a workload as the end user

A service may receive requests from many users or tenants. The service's certificate authenticates that service, not automatically the permissions of each user.

If service A acts on behalf of a user, B needs appropriately verified delegation context: who the user is, audience, scope, tenant, expiration, and relationship to the caller. Do not trust a self-declared `user_id` header merely because the request uses mTLS.

Likewise, mTLS between services does not by itself prevent unauthorized object access. Tenant, ownership, and action checks at the business layer remain necessary.

### 5.3. Policy must be versioned and define failure behavior

Specify where identity mapping lives, who may modify permissions, cache validity, and revocation time. Do not automatically expand permissions merely because a workload presents a new certificate from a trusted CA.

If required identity or policy cannot be determined, the protected flow must not degrade to anonymous or allow-all. If a degraded mode exists, specify its scope and risk bounds separately.

## 6. Proxies, gateways, and TLS termination points

### 6.1. Common models

| Model | Who authenticates whom? | What must be specified |
|---|---|---|
| Direct mTLS A to B | A authenticates B, B authenticates A | Trust stores, expected identities, and permissions at B |
| Intermediary forwarding connections at the network layer | Handshake may still be between A and B if TLS is not terminated | Real termination point, routing, and observability |
| Proxy terminates TLS and opens a new connection | A-to-proxy is one segment; proxy-to-B is another | Proxy identity on downstream segment and client-context propagation |
| Sidecar or communication layer next to workload | Those components authenticate peers on managed segments | Protection of app-to-communication-layer segment and workload identity binding |

Example:

```text
Client A == mTLS ==> Proxy P == mTLS ==> Service B
```

If P uses its own certificate on the segment to B, the direct peer authenticated by B is P. B does not automatically possess direct handshake evidence of A.

### 6.2. Propagating identity through a proxy creates a new trust relationship

If B needs to know A, a mechanism is needed for P to supply verified context with appropriate integrity protection, origin assurance, and usage scope.

Minimum requirements:

- P must strip or overwrite untrusted external identity fields.
- B accepts context only from authenticated proxies authorized to represent clients.
- Direct calls must not be able to masquerade as proxied traffic.
- Context must be bound to the flow or request per design.
- Do not treat a header containing a certificate or client name as self-authenticating evidence.

mTLS on segment P-to-B proves the peer for that segment and protects data on that segment. The accuracy of A's identity additionally depends on P properly verifying, constructing, and forwarding context.

### 6.3. Local segments also need boundaries

If TLS terminates at a sidecar and the application receives data over a local channel, control who can use that channel and who can assert identity context. "Same host" does not automatically mean only the intended workload can access it.

If an unencrypted segment is accepted within an isolated domain, describe the domain, accessing principals, and protective conditions. Do not label the entire path as mTLS when another segment is not covered by that commitment.

## 7. Provisioning, key protection, and trust lifecycle

### 7.1. Bootstrap and certificate issuance

mTLS uses an already-issued identity; it does not itself resolve who is entitled to receive that identity.

The provisioning process must verify the workload identity source, environment, and entitlement to the certificate profile. A CSR can prove the requester holds the corresponding key, but does not prove the requester is entitled to choose another service's SAN.

The CA or registration component must bind issued contents to policy. Do not copy self-requested identities, lifetimes, or usages verbatim without verification.

Audit new issuance, re-issuance, identity changes, and revocation; bootstrap keys must not become an indefinite shared secret across all workloads.

### 7.2. Private keys and renewal

Requirements should state:

- Who generates, stores, and uses keys.
- Whether per-workload or per-instance private keys are used, and the impact if one key is exposed.
- How new certificates are distributed and loaded without exposing keys.
- When renewal begins, error handling, and pre-expiration alerting.
- Key-rotation scope, coexistence window, and removal of old versions.

An example profile uses a maximum 24-hour workload certificate lifetime and begins renewal with at least 6 hours remaining. These are illustrative parameters that must be validated against issuance latency and failure models.

If renewal fails, do not extend validity by disabling expiration checks. Transition to a specified operational state and alert early enough.

### 7.3. Revocation and trust-status data

Certificate revocation mechanisms, identity/serial blocklists, usage-permission invalidation, or combinations with short-lived certificates may be used. Distinguish:

- Certificate expired.
- Key or certificate revoked.
- Workload still holds a certificate but lost permission to call an action.
- Trust anchor or issuing domain is no longer accepted.

Short-lived certificates bound exposure by lifetime, but do not automatically satisfy faster revocation requirements. If the target is to block within 5 minutes while certificates remain valid for many hours, an additional mechanism is needed.

Status data may become stale or unreachable. Policy must specify maximum staleness, time source, and behavior when evidence is insufficient. Do not silently treat a lookup failure as "not seen as revoked, so allow forever."

### 7.4. Open connections and session resumption

Checking a certificate at handshake does not mean certificates and permissions are re-checked on every request. A long-lived connection can remain usable after policy or trust status has changed unless an additional mechanism enforces it.

Session resumption can also reuse previously established session state instead of presenting and re-verifying the full certificate as in a new connection. Bind identity, lifetime, and policy state for resumed sessions.

To meet revocation bounds, control all of:

- New connections.
- Existing open connections.
- Resumed sessions and still-valid session tickets.
- Identity or authorization caches at proxies, clients, and applications.

It may be necessary to check status at the request gate, close connections, invalidate session state, or enforce appropriate timeouts. If the platform cannot prove the required bindings for resumption, disable resumption in the profile rather than assuming it is safe.

If TLS early data is used, evaluate replay potential against protocol properties and action semantics. The example in this lesson disables early data on the protected API path; mTLS is not a substitute for business replay protection.

### 7.5. CA migration and time management

When changing CAs, simultaneous trust in old and new trust anchors may be needed temporarily. Specify the start time, scope, verification method, and when the old domain is removed from all components.

Do not keep every previously used CA in trust stores indefinitely merely to avoid connection errors. Nor should a new certificate or root unintentionally grant broader permissions due to different identity mappings.

Clocks affect validity and revocation checks. Define time sources, acceptable skew, and alerts; never fix clock errors by disabling validity-date checks.

## 8. Specification example: order API calling inventory API

### 8.1. Context and risk

Production `order-api` calls `inventory-api` to read stock availability. Risk `R-MTLS-01` is a workload impersonating a peer, an under-authorized service invoking a sensitive action, or a revoked certificate remaining in use.

The example chooses:

- Direct connections or a managed communication layer with the same defined commitments.
- TLS 1.3 as the only protocol version allowed by this profile.
- Server DNS identity `inventory.prod.example.internal`.
- Client URI identity `urn:example:workload:production:order-api`.
- Dedicated trust anchor, issuer, and certificate profile managed for this production domain.
- Maximum 24-hour workload certificate lifetime; renewal starts with at least 6 hours remaining.
- Target to block use of a revoked credential or identity within 5 minutes from when an authoritative source confirms revocation.
- Early data disallowed on this API path.

Selecting TLS 1.3 is a condition of the example and does not replace compatibility analysis and cryptographic profiles for other systems.

### 8.2. Verifiable requirement set

| ID | Requirement |
|---|---|
| SEC-MTLS-01 | Every path to the scoped inventory API must require mTLS per profile, including all replicas and internal paths. No alternate listener or route may serve the same business functionality without authentication. |
| SEC-MTLS-02 | The profile allows only TLS 1.3 and cryptographic parameters managed under a verified configuration version. Never fall back to plaintext, skip authentication, or switch to client-certificate-optional mode on error. |
| SEC-MTLS-03 | Clients must verify the server chain to the domain-correct trust anchor and check DNS identity `inventory.prod.example.internal`. A valid chain for the wrong peer must still be rejected. |
| SEC-MTLS-04 | The server must verify the client chain, eligible issuer/profile, and policy-accepted URI identity. Do not take identity from a self-declared client header. |
| SEC-MTLS-05 | The profile must verify validity period, key usage, algorithms, and trust status. Client certificates must satisfy the client-authentication profile; server certificates must satisfy the server-authentication profile. |
| SEC-MTLS-06 | Only the stock-availability read action is granted to `order-api` in the example. Actions such as inventory adjustment are denied by default; object and tenant permissions are still checked at the business layer. |
| SEC-MTLS-07 | If a request acts on behalf of a user, user/tenant context must be verified per the delegation contract. Workload identity does not grant authority for a self-declared user ID. |
| SEC-MTLS-08 | Once an authoritative source confirms revocation, the system must not allow new business requests using that credential/identity after 5 minutes, including on open connections or resumed sessions. |
| SEC-MTLS-09 | Status data used for checks must be no older than 180 seconds from the snapshot's authoritative timestamp. If status is unknown or past the bound, do not authorize new business requests using that data. |
| SEC-MTLS-10 | Private keys must not be shared across services or environments outside policy. Renewal, rotation, and loading of new certificates must be controlled and automated, with alerts when headroom cannot be maintained. |
| SEC-MTLS-11 | Session resumption, if enabled, must preserve exact identity, lifetime bounds, and required policy-state bindings; if unprovable, disable it. Early data is disallowed in this profile. |
| SEC-MTLS-12 | If a proxy terminates TLS, verify each segment and the source of identity context. Strip/overwrite untrusted headers and prevent paths from spoofing a trusted proxy. |
| SEC-MTLS-13 | Changing CAs or trust stores must have a coexistence plan, testing, and a cutoff time to remove the old domain. After cutoff, the old domain must not remain usable via caches or uncommitted session state. |
| SEC-MTLS-14 | Authentication, authorization, revocation, and configuration-change decisions must produce sufficient evidence for investigation; do not log private keys, tokens, or excess sensitive payloads. |

The 180-second bound is measured from the status data published by the authoritative source—re-fetching an old copy does not make it "fresh". Meeting this bound also does not by itself prove the 5-minute target; status issuance, propagation, and enforcement gates must all be measured.

Requirement SEC-MTLS-08 is a commitment of the entire design, not an automatic property of a single mTLS handshake. The architecture must identify the components controlling open connections and resumption. If infeasible, adjust the design or commitment instead of marking it compliant on paper.

### 8.3. Illustrative logical profile

```text
communication_policy: inventory-read-production
tls_versions: [TLS_1_3]
client_certificate: REQUIRED

expected_server_identity:
    dns: inventory.prod.example.internal

accepted_client_identity:
    uri: urn:example:workload:production:order-api
    trust_domain: production-workloads
    certificate_profile: order-client-v1

authorization:
    allowed_action: inventory.availability.read
    other_actions: DENY

early_data: DISABLED
unknown_identity: DENY
unknown_or_stale_required_trust_status: DENY_NEW_REQUEST
```

This is a logical requirements representation, not a configuration file usable verbatim with a library. Specific trust anchors, algorithm profiles, status mechanisms, and action mappings must be versioned and backed by corresponding implementation evidence.

## 9. Testing criteria and evidence

### 9.1. Test distinct layers

Separate:

- Handshake: are certificates, identities, protocol, and trust stores verified properly.
- Authorization: is an authenticated peer allowed to perform only the right actions.
- Architecture: do proxies and alternate paths preserve boundaries.
- Lifecycle: do expiration, revocation, renewal, CA migration, and caching behave properly.

A test that only observes encrypted traffic on the wire does not prove the remaining layers.

### 9.2. Example verification matrix

| Test case | Setup and stimulus | Expected result |
|---|---|---|
| T01 — Valid flow | Client and server match profile, peer, and granted action | Connection and request succeed within permitted scope |
| T02 — Missing client certificate | Call mTLS-required API without presenting a client certificate | Business functionality inaccessible; no fallback to anonymous |
| T03 — Outside trust domain | Use a client or server certificate from an untrusted CA for the flow | Authentication fails; no retry with checks disabled |
| T04 — Wrong server identity | Server has valid chain but SAN does not match expected peer | Client rejects; does not check issuer only |
| T05 — Wrong client purpose or identity | Client has wrong-purpose profile or lacks required URI | Blocked at the specified layer; identity not taken from headers |
| T06 — Missing corresponding key | Present certificate without ability to prove matching private key | Authentication as that principal does not complete |
| T07 — Not yet valid or expired | Drive test clocks across validity boundaries | Time checks not skipped; errors and alerts cite accurate causes |
| T08 — Valid authn, wrong action | `order-api` calls inventory adjustment action | Authorization denies despite valid mTLS |
| T09 — Spoofed user context | Valid client sends user/tenant lacking delegation evidence | mTLS is not treated as grounds to trust arbitrary business headers |
| T10 — Revocation on new connection | Revoke peer, then initiate new connections and requests | Disallowed after 5-minute bound per control checkpoint |
| T11 — Revocation on open connection | Hold open an existing connection, continue requests after revocation | Revocation bound still enforced, not checked only on new handshakes |
| T12 — Session resumption | Resume session after revocation, expiration, or relevant policy change | Prior permissions not restored out of policy; disabled if unsupported |
| T13 — Stale status | Make status source unavailable or replay an old snapshot | Freshness not artificially extended; new requests denied past bound |
| T14 — Proxy impersonation | Send self-declared identity headers or call downstream path directly | Not accepted as verified original peer |
| T15 — Rotation and CA migration | Load new certs, test coexistence, then remove old CA | Valid flows work; removed domain loses effect |
| T16 — Alternate protocol or path | Try non-allowlisted profile, plaintext, and alternate listeners | No fallback or uncontrolled business access path |
| T17 — Early data | Attempt early-data protocol feature when profile forbids it | No business processing via early data |
| T18 — Renewal or issuance failure | Fail renewal step and observe before expiry | Alerts per headroom; validity not extended by disabling verification |

T03 must include untrusted self-signed certificates. That does not mean intentionally managed trust anchors are invalid simply for being self-signed.

For T08, the handshake may succeed and the application subsequently deny. Reports must distinguish authentication from authorization rather than attributing every failure to "mTLS not working".

For T10–T13, inspect all replicas and cache points in scope. Measure time from the authoritative revocation event, not merely from when the last worker received an update.

## 10. Linking risks, requirements, and architecture

| Risk or objective | Related requirements | Architectural decision | Evidence |
|---|---|---|---|
| R-MTLS-01: Peer impersonation or calling wrong server | SEC-MTLS-01–05 | mTLS-required listener, trust store, and purpose-specific identity checks | T02–T07, T16 |
| Valid workload holds overly broad privileges | SEC-MTLS-06, 07 | Identity-to-action mapping, object permissions, and delegation context | T08, T09 |
| Revoked credential stays in use | SEC-MTLS-08, 09, 11 | Bounded trust status, request gate, and session controls | T10–T13 |
| Identity spoofed across proxy | SEC-MTLS-12 | Hop-by-hop verification, proxy delegation authorization, and trusted context | T14 |
| Renewal or CA change expands trust unintentionally | SEC-MTLS-10, 13 | Policy-bound issuance, rotation, and coexistence cutoff plan | T15, T18 |
| Decisions cannot be investigated | SEC-MTLS-14 | Structured logs, profile versions, and authorization outcomes | Cross-check handshake, request, and control plane |

Changing proxies, adding listeners, enabling resumption, or replacing the certificate-issuance system can all affect commitments. Update traceability and re-verify impacted components across the development lifecycle.

Do not cite an mTLS tool's name as the entire requirement. Tools are implementation choices; requirements must state which peers are trusted, which identities are accepted, which actions are permitted, and which conditions invalidate permissions.

## 11. Logging, monitoring, and operations

### 11.1. Investigation data

A record may include:

```text
connection_reference or request_reference
local_workload_reference
peer_identity_status = verified | unverified | none
verified_peer_identity if present
peer_certificate_reference
trust_domain, trust_profile_version
negotiated_protocol
authentication_result, authorization_result
reason_code
policy_version
trust_status_snapshot_version, snapshot_age
session_kind = full | resumed
timestamp
```

Do not log an identity presented by an unverified peer as if it were authenticated. If retained for investigation, clearly mark its source and trust level.

Certificate references may use fingerprints or appropriate issuer-plus-serial references. They help correlate a specific session, whereas workload identity correlates across renewals. Do not replace stable identities with fingerprints without a rotation plan unless pinning is an intentional choice.

Do not log private keys, bootstrap secrets, session secrets, tokens, or excess full business payloads in routine logs. Log read permissions must match the identity and system-topology details they disclose.

### 11.2. Metrics and alerts

Useful metrics:

- Successful and failed handshakes grouped by cause.
- Requests rejected due to action, identity, or trust status.
- Remaining certificate lifetime, renewal failures, and re-issuance duration.
- Revocation data staleness and change propagation latency.
- Requests continuing to use a revoked identity past the required bound.
- Trust store, server identity, clock, and CA-migration errors.
- Ratio of resumed sessions, long-lived connections, and policy-forced terminations.

Use only labels with bounded value sets. Large numbers of self-declared identities or random serials must not create unbounded metric cardinality. Detailed logs must also be bounded so handshake-failure spikes do not exhaust storage.

mTLS does not by itself stop resource exhaustion at the connection or handshake step. Enforce appropriate limits on connections, time, rate, and processing capacity before a request is fully authenticated.

### 11.3. Verifying failure behavior and recovery

Operational procedures must specify who manages CAs/profiles, who manages workload permissions, who may modify trust stores, and rollback conditions. A trust-store change can widen the trusted domain rather than merely fixing a connection error.

During investigation, cross-check trust chain, expected identity, usage, time, status, and policy version. Never remediate by disabling verification and forgetting to remove the exception.

Enforcement on open connections must cover both certificate expiration and revocation. If the commitment forbids new requests using an expired certificate, the session-management layer or request gate must enforce it; a check at handshake alone is insufficient evidence.

Drills should include provisioning failure, status-source failure, out-of-tolerance clock skew, CA rotation, and post-outage recovery. Drill records need profile, replica count, TLS termination points, session states, and authoritative timestamps.

## 12. Common specification mistakes

| Statement | What is missing | Clearer phrasing |
|---|---|---|
| "HTTPS means we have mTLS" | May authenticate only the server | State client-certificate requirement and two-way verification |
| "Valid certificate grants all APIs" | Confuses authentication with authorization | Map identity to action, object, and context |
| "Right CA means right server" | Expected peer not verified | Bind server identity to expected endpoint |
| "Client cert has service name, so it's enough" | Name could be in wrong field or outside namespace | Define issuer, profile, SAN, and exact mapping |
| "Client identity header proves mTLS" | Caller could send it directly | Trust context only from authenticated, authorized, protected components |
| "Proxy-to-backend is also TLS, so identity is end-to-end" | Each segment has its own peer | Describe termination points and origin-context propagation |
| "Short-lived certs solve all revocation" | Expiry bound may exceed target | Set target and verifiable enforcement mechanism |
| "Revocation only needs testing on new connections" | Old connections and resumption may retain permissions | Test all relevant session states and caches |
| "CSR proves entitlement to choose SAN" | Only proves part of key relationship | Verify identity-issuance entitlement via authoritative bootstrap source |
| "On TLS error, retry without checks" | Creates an authentication bypass | Maintain denial behavior and handle operational faults per policy |

## 13. Practice exercise

You are designing communication between a case-processing service and a document-storage service, with an internal proxy and multiple tenants. Write a requirement set covering:

1. TLS termination points on each segment and the actual peer of each segment.
2. Server/client identities, trust domains, profiles, and issuing sources.
3. Workload permissions, user permissions, and delegation context to verify.
4. Private key protection, renewal, revocation, and CA migration.
5. Revocation bounds on new connections, open connections, and resumed sessions.
6. Behavior when the status source is too stale, clocks are out of bounds, or certificate issuance fails.
7. Test cases for wrong server identity, valid client identity with wrong action, and spoofed headers through the proxy.
8. Traceability chain from risks to requirements, architecture, and evidence.

Self-check: **Does each side authenticate the right expected peer, and is that identity authorized for the specific request at the time it occurs?** If only encryption or the presence of a certificate is proved, mTLS requirements are still incomplete.
