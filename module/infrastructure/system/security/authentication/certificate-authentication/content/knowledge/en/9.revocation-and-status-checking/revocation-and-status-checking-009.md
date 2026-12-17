# Caching, Update Timing, and Latency When a Certificate Is Revoked

When a digital certificate is revoked, the CA or an authorized entity publishes the new status so verifying parties know the certificate is no longer trusted under applicable policy. However, revocation status does not automatically appear simultaneously across all clients, proxies, gateways, and services. CRLs may be downloaded and cached; OCSP responses may be cached; distributed systems may update at different times. Therefore, a delay gap can exist between the revocation decision and the moment all relying parties stop accepting the certificate.

Managing revocation latency is part of security and availability design. Organizations must understand when status data is generated, how long data can be used, how caches refresh, how information propagates, and how applications react when fresh status cannot be obtained. Merely submitting a revocation request to the CA does not prove that all systems have stopped trusting the certificate.

This lesson presents revocation status management principles at a general security level, independent of programming language, library, operating system, or deployment platform.

## Revocation Does Not Mean Instantaneous Effect Everywhere

Revocation is the action of rendering a certificate no longer accepted before its natural expiration time, according to status mechanisms and verifying party policies. The issuing CA or authorized entity updates status information, such as issuing a new CRL or providing an OCSP response indicating the certificate has been revoked.

A relying party can only make decisions based on the information it has received and verified. If it is using an old CRL, an unexpired OCSP cache, or an un-updated status replica, it may not yet know about the new revocation event. Latency depends on:

- Time for the CA to process the request and publish status.
- CRL issuance schedule, delta CRLs, and `nextUpdate` intervals.
- Caching at responders, proxies, gateways, clients, or distribution infrastructure.
- Data transmission and synchronization time across regions or nodes.
- Refresh policies, time-to-live (TTL), and behavior when the status source is unreachable.
- Applications reusing existing connections, TLS sessions, or prior authentication decisions.

Thus, "the CA has revoked" and "all services have rejected the certificate" are two different states. Operational workflows must track both publication and when relying parties actually recognize and enforce the new status.

## CRL and Key Timestamps

A Certificate Revocation List (CRL) is a list signed by a CA or an authorized CRL issuer, listing certificates that have been revoked within the list's scope. A CRL typically contains:

- `thisUpdate`: time the current CRL was issued or begins to take effect per CRL data.
- `nextUpdate`: latest expected time by which a new CRL will be issued; after this mark, the current CRL is no longer considered fresh per the published schedule.
- Issuer and CRL scope identification info.
- Revoked serial numbers and corresponding revocation times.
- Revocation reasons if supplied.
- Signature of the CRL issuer.

Example of how to read timestamps:

```text
thisUpdate = 2026-12-12T00:00:00Z
nextUpdate = 2026-12-12T12:00:00Z

Verifier fetches CRL at 08:00Z:
  - The CRL was issued before the current time.
  - The CRL is still within the expected publication window.
  - Yet the CRL might not contain a revocation decision made after 00:00Z.
```

`nextUpdate` is not a guarantee that every revocation event is published immediately before that mark. It expresses the expected update schedule of the CRL. If a certificate is revoked right after `thisUpdate`, a relying party using that CRL may not see the certificate's serial number until the next issuance.

The verifier must check the CRL signature, issuer, scope, timestamps, version number or standard indicators, and suitability for the certificate under check. One should not simply download a file named "crl" and trust its contents. CRLs may be cached by clients or proxies; caching reduces downloads and improves availability yet extends the window during which stale data can be used.

### Complete CRL and Delta CRL

A complete CRL contains the status list within the published scope at issuance time. A delta CRL carries only changes since an appropriate base CRL, reducing data size needing transmission. A verifying party wanting to use a delta CRL must have the matching base CRL and combine the exact versions per standard rules.

If the cache holds an old base CRL or a mismatched delta CRL, the verifier must not merge lists arbitrarily. It must determine whether the status dataset is complete, right-issuer, and right-scope. A new delta CRL does not automatically replace every base CRL across all configurations.

## OCSP and Status Response Caching

Online Certificate Status Protocol (OCSP) lets the verifier query the status of a specific certificate instead of downloading the entire CRL. Responses typically contain a status such as `good`, `revoked`, or `unknown`, timing info, and signature of the responder or authorized party.

Common timestamps in an OCSP response include:

- `producedAt`: time the responder created the response.
- `thisUpdate`: time the status information is confirmed current.
- `nextUpdate`: expected time when newer status information will be available.
- `revocationTime`: recorded revocation time for the certificate if status is `revoked`.

The verifier must verify the response signature, responder authority, CertID matching the queried certificate, timestamps, and status. OCSP responses may be cached to reduce load and latency. However, a `good` response generated before the certificate was revoked can continue to be used within the permitted cache window if policy and response lifetime do not force earlier refresh.

The `good` status has meaning within the scope of data the responder provides: the responder does not report that certificate as revoked per current information. It must not be interpreted as independent proof that the certificate was validly issued, the name matches the service, the key has not been compromised, or all other verification policies pass.

### Cache Keys Must Identify the Right Certificate

Status caches should not be keyed solely by Subject or SAN. Multiple certificates can share the same Subject/SAN yet differ in key, issuer, or serial. OCSP CertID binds queries to issuer and serial per protocol mechanism; caching systems must retain enough components so one certificate's status is never returned for another certificate.

When a certificate is re-issued, serial and fingerprint usually change. Cache records of the old certificate must not be wrongly applied to the new certificate. Conversely, an old response for the new certificate does not make the old certificate valid. Caches must accurately distinguish issuer, serial, and required protocol identifiers.

## TTL, Status Lifetimes, and Refresh Policies

TTL (time to live) dictates how long a cache record can be used before needing refresh. In revocation checking systems, TTL can originate from cache policy, HTTP headers, CRL/OCSP data validity, or local verifier rules. Different cache layers may have different TTLs.

A design needs to distinguish:

| Concept | Operational Meaning | Question to Answer |
|---|---|---|
| Data age | Time since the CRL/OCSP was created or updated | How old is the data? |
| `nextUpdate` | Expected mark for newer status | After what time should current data no longer be considered fresh? |
| Cache TTL | Duration a cache layer retains a copy | When will the cache check or re-download? |
| Refresh interval | Interval between proactive refreshes | Does the system proactively update before data expires? |
| Maximum staleness | Age limit of stale data still permitted by policy | How long does the system accept the risk of using stale data at most? |

TTL should not be set longer than the freshness limit permitted by security policy. If TTL is too long, an old `good` status can keep being used after the certificate has been revoked. If TTL is too short, the system may generate high query volume, increasing load on the CA/responder and strongly depending on status service availability.

A balanced strategy typically refreshes ahead of `nextUpdate`, adds a buffer to handle network incidents, and caps maximum data age. Jitter (small random offset) can be used to prevent all clients from refreshing simultaneously. When refresh fails, the verifier must apply an explicit policy instead of extending cache indefinitely.

## Propagation Latency After Revocation

A revocation event typically passes through multiple steps before being enforced by all relying parties:

```mermaid
sequenceDiagram
    participant O as Authorized Party
    participant CA as CA / Status System
    participant D as CRL or OCSP Responder
    participant C as Cache / Proxy / Gateway
    participant V as Verifier / Service
    O->>CA: Submit and approve revocation request
    CA->>CA: Record revocation status
    CA->>D: Update CRL or OCSP data
    D-->>C: New status data
    C-->>V: New response when cache refreshes
    V->>V: Verify signature, time, and status
    V-->>V: Reject certificate per policy
```

Update time at the CA, time CRL/OCSP reflects the event, cache refresh time, and when the verifier uses new data can differ. Total latency can include:

1. Time to intake and approve the revocation request.
2. Time to update the status database at the CA.
3. Time to generate a new CRL or update the responder.
4. Time to distribute data to regions and caches.
5. Time for old caches to expire or be invalidated.
6. Time for the verifier to re-check status instead of reusing prior results.

One system may publish new status quickly at the CA yet suffer long latency at clients due to stale caches. Another system may have short caches yet a slow-updating responder. To improve latency, measure each stage and identify bottlenecks rather than merely changing TTL in one place.

## Cache Layers and Control Points

Status information can be stored at multiple layers:

| Layer | Example Stored Data | Risk When Not Refreshed Properly |
|---|---|---|
| CA or status store | Revocation records and issued CRLs | Source data does not yet reflect new decisions |
| OCSP responder | Looked-up certificate status or aggregated data | Returns old responses despite CA updates |
| HTTP cache or proxy | Network-downloaded CRL/OCSP responses | Intermediate cache retains content past expiration |
| OS or verification library | CRL, OCSP responses, or check results | Application continues using locally cached status per policy |
| Application or gateway | Certificate verification results, auth sessions, or principals | Fails to re-check status on new requests |
| Distribution infrastructure | CRL replicas or status data across regions | Regions may update out of sync |

Not all components cache the same way. Some only cache HTTP responses; some cache verification results; some hold established TLS sessions. Cache layers must be mapped and TTL, refresh method, cache clearing, data age observability, and operational owners defined for each layer.

### OCSP Stapling and Server-Supplied Status

With OCSP stapling, a TLS server fetches an OCSP response and attaches it during the handshake so clients do not need to query the responder on every connection. This reduces direct client queries and improves privacy and latency. However, a stapled response still has a validity period and can become stale.

The server must refresh the response before its usage lifetime expires and must not continue stapling responses overdue per policy. Clients must still check signature, responder authority, and timestamps. If the server fails to obtain a fresh response, its behavior and the client's depend on configuration and verification policy; one must not assume stapling always supplies instantaneous status.

Some protocols or implementations have other status mechanisms, yet the principle remains identical: attached or cached data is only useful if the verifier evaluates age, source, and applicable scope.

## Cache Invalidation and Emergency Updates

When a certificate is revoked due to suspected key compromise or a severe incident, waiting for TTL to expire naturally may fail to meet risk requirements. Organizations need an emergency update workflow capable of:

- Requesting the CA to issue a new CRL or update OCSP via supported mechanisms.
- Refreshing or invalidating caches at responders, proxies, and controllable distribution layers.
- Signaling verifiers/gateways to refresh status or clear old verification results.
- Revoking sessions, tokens, or application privileges issued based on the potentially compromised identity.
- Transitioning services to verified replacement certificates and keys.
- Tracking nodes, regions, offline devices, and partners that have not yet confirmed updates.

Cache invalidation must be designed in advance. Without knowing where status copies reside or who manages them, requesting a "system-wide cache flush" may be unfeasible or cause disruption. For distributed caches, event propagation, per-region enforcement confirmation, and handling temporarily disconnected nodes must be defined.

Caches should not be cleared arbitrarily without replacement data or a policy for when fresh status cannot be queried. A verifier might switch from using a CRL cache to calling the responder directly; if the responder overloads, the system can cause a widespread outage. Emergency updates must be accompanied by capacity planning, monitoring, and plans for unavailable status sources.

## Fail-Open, Fail-Closed, and Stale Status Data

When fresh status cannot be fetched, the verifier must decide whether to continue accepting the certificate based on existing data or reject the connection. Two options commonly described are:

- **Fail-closed:** reject or fail to complete authentication when status cannot be checked as required.
- **Fail-open:** continue accepting under certain conditions when the status source is unreachable or fresh data is absent.

Fail-closed reduces the risk of accepting a revoked certificate yet can disrupt service when the CA, responder, or network suffers incidents. Fail-open improves availability yet creates a window where a revoked certificate may still be accepted. An intermediate policy may allow using cached data up to a maximum age limit, then switch to rejecting or requiring other handling.

The decision must be based on service type and consequences. Sensitive administrative services, high-privilege authentication, or critical transaction processing may need stricter policies than low-risk services. A single policy should not apply to all certificates if impact levels differ.

| Condition | Behavior to Consider | Points That Must Be Explicitly Stated |
|---|---|---|
| Fresh and valid CRL/OCSP | Use verified status | Verify signature, issuer, CertID/scope, and timestamps |
| Cached data within age limit | Use cached data per policy | Max age, refresh point, and accepted risk level |
| Data past `nextUpdate` or permitted TTL | Reject or transition to another checking workflow | Do not silently treat old data as fresh |
| Responder unreachable | Bounded fail-open or fail-closed | Which services apply, duration limit, and monitoring method |
| `unknown` response | Do not infer as `good` | Handling procedure and alternative source if available |
| Trustworthy emergency revocation notice | Refresh or invalidate cached status per procedure | Event evidence, scope, and confirmation that verifiers updated |

`unknown` is not like `good`. It means the responder could not provide a status conclusion as requested. Policy must specify handling; `unknown` must not be automatically switched to `good` merely to avoid connection errors.

## Established TLS Connections and Resumed Sessions

Certificate revocation does not automatically terminate all previously established TLS connections. Many systems only check certificates and status during the handshake or at authentication time. A long-lived connection can persist until closed, expired, or actively terminated by the system.

TLS session resumption or session tickets can also alter when certificates are checked, depending on protocol version, configuration, and implementation. One should not assume every session resumption repeats the entire certificate and revocation verification process like a fresh handshake. For severe incidents, organizations must inspect open connections, resumable sessions, application tokens, and principal caches.

Operational measures can include:

- Closing or re-initializing long-lived connections per incident policy.
- Revoking authentication sessions, tokens, or application credentials tied to affected identities.
- Limiting session lifetimes and requiring re-verification for sensitive actions.
- Refreshing status at gateways or TLS termination points.
- Verifying nodes received the revocation configuration and no longer use the old certificate.

This is a decision at both the TLS layer and the application layer. Updated CRL/OCSP does not automatically revoke tokens or terminate a previously issued business session.

## Measuring Revocation Latency

To know how fast a system actually reacts, time must be measured across multiple milestones instead of merely recording when the revocation request was sent. A reference set of milestones:

| Milestone | Event |
|---|---|
| T0 | Incident or revocation decision confirmed |
| T1 | CA records revoked status |
| T2 | New CRL issued or OCSP responder reflects new status |
| T3 | Caches and distribution regions hold new data |
| T4 | First verifier/gateway rejects certificate |
| T5 | All verifiers in scope confirmed rejecting |
| T6 | Related sessions, tokens, and usage points handled per plan |

From these milestones, calculate:

- CA processing latency: `T1 - T0`.
- Status publication latency: `T2 - T1`.
- Propagation/cache latency: `T3 - T2`.
- Verifier enforcement latency: `T5 - T2`.
- Total end-to-end impact handling time: `T6 - T0`.

Metrics should be segmented by CA, status type, geographic region, verifier type, criticality, and checking method. Clocks across systems must be synchronized and time sources logged. If clocks are wrong, latency measurements can be negative or misleading about event ordering.

One should not measure a single test verifier and infer every system has updated. Maintain a list of critical verification points, periodic checking mechanisms, and confirmations from partners or offline devices where possible. Some external relying parties cannot be directly observed by the organization; contracts, SLAs, or notification workflows are needed to manage that boundary.

## Operational Scenario Example

A workload client certificate is suspected of key compromise. The PKI team approves revocation and the CA records `revoked` status. However, a gateway in another region is using a cached OCSP response generated before the incident. A long-lived TLS connection that authenticated the workload before revocation remains open.

Response must address multiple layers:

1. The CA updates status and provides a fresh response; the PKI team verifies signature, timestamps, and certificate identifier.
2. The gateway refreshes or invalidates the old cache per emergency procedure, then re-checks status.
3. The open connection is handled per policy; related tokens and application principals are evaluated separately.
4. The workload generates a new key and receives a replacement certificate after completing required verification.
5. Gateways, regions, and dependent services are updated; operations confirms the new certificate works and the old certificate is no longer accepted.
6. Milestones T0 through T6 are recorded to measure latency and find bottlenecks.

If only the first step is completed and the incident closed, the system may still accept the old certificate at some points. If caches are cleared without controlling load on the responder, emergency updates can cause overload. Workflows must coordinate status publication, caches, verifiers, and the application layer.

## Common Mistakes When Managing Cache and Latency

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming CA revocation takes effect immediately across all clients | Overlooks un-updated caches and verifiers | Track publication, distribution, and enforcement milestones |
| Caching `good` responses too long | Revoked certificates may still be accepted | Bound TTL and maximum staleness per risk |
| Ignoring `nextUpdate` | Uses overly old CRL/OCSP | Check timestamps and freshness policies |
| Keying caches solely by Subject/SAN | One certificate's status may be misassigned to another | Identify by issuer and serial/CertID appropriately |
| Treating `unknown` as `good` | Accepts certificates when status is inconclusive | Explicitly specify behavior for unknown and query errors |
| Each cache region updating independently without monitoring | Some verifiers keep using stale data | Monitor versions, data age, and per-region update confirmation |
| Clearing caches en masse without preparing responder capacity | Creates query spikes and causes outages | Plan staged refreshes, jitter, and capacity |
| Handling only new handshakes | Long-lived connections or old tokens continue operating | Inspect sessions, connections, tokens, and principals at application layer |
| Closing incident once new CRL is issued | Endpoints may still present old certs or verifiers lack CRL | Verify at usage points and critical relying parties |
| Not synchronizing clocks | Misjudges data age and revocation times | Synchronize time and monitor clock skew |

## Testing and Review Criteria

When reviewing a certificate status checking system, confirm:

1. CRL and OCSP are verified for signature, issuer, scope, CertID, and appropriate timestamps.
2. `thisUpdate`, `nextUpdate`, `producedAt`, `revocationTime`, TTL, and maximum staleness are properly understood and non-contradictory.
3. Cache keys distinguish certificates by issuer and serial or corresponding protocol identifier, not solely by Subject/SAN.
4. Caches refresh before data exceeds age limits; refresh errors do not extend cache indefinitely.
5. Emergency cache invalidation mechanisms have owners, scope, confirmation, and plans when status sources overload.
6. OCSP stapling does not continue serving overdue responses per policy; clients still verify responses.
7. `unknown`, network errors, and overdue data have clear behavior per approved fail-open/fail-closed.
8. Cache layers and verifiers across multiple regions are observed; propagation latency is measured from revocation event to enforcement.
9. Long-lived connections, TLS session resumption, tokens, and application principals are examined during severe incidents.
10. Replacement certificates are verified and deployed; all usage points still relying on the old certificate are tracked.

Test scenarios should include revocation immediately after CRL issuance, `good` OCSP response still within TTL, data past `nextUpdate`, responder unreachable, `unknown`, distributed caches out of version sync, stale OCSP stapling, two verifiers receiving data at different times, and a long-lived connection opened before revocation. Testing must confirm both security decisions and recovery capability when status sources resume operation.

## Conclusion

Revocation latency occurs because status must be recorded, published, distributed, refreshed across cache layers, and enforced at each verifier. `thisUpdate`, `nextUpdate`, TTL, and data age help determine freshness; CRL, delta CRL, OCSP, and OCSP stapling have different distribution mechanisms yet all require checking signature, scope, and timing. Policy must specify maximum staleness, fail-open/fail-closed, handling of `unknown`, and emergency cache invalidation procedures. Revocation also does not automatically terminate existing TLS connections or already-issued tokens. Only by measuring and confirming from the revocation event to all verification points and related sessions can an organization evaluate actual latency and remaining risk levels.
