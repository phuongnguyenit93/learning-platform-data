# OCSP Stapling and Protocol Support Requirements

OCSP stapling is a mechanism for a server to attach a signed certificate status response during secure connection establishment. Instead of every client having to independently contact the issuing organization's OCSP responder to ask whether the certificate is still trusted, the service server proactively fetches the OCSP response, keeps the response fresh, and sends it to the client when the protocol supports it.

This mechanism can reduce direct queries from clients to the OCSP responder, reduce latency, and limit third parties from observing which services a client is connecting to. However, OCSP stapling only works when the necessary components jointly support it: the CA or responder must provide a suitable response, the server must fetch and send the response, the protocol and client must support the certificate status extension, and the client must verify the response properly.

This lesson presents OCSP stapling at a general system security level, independent of programming language and deployment platform.

## Objectives

After this lesson, learners will be able to:

- Explain OCSP and how OCSP stapling changes where status queries are performed.
- Describe the flow of fetching, storing, and sending an OCSP response during a TLS handshake.
- Recognize support requirements from the CA, OCSP responder, server, protocol, and client.
- Check the signature, certificate identity, status, and validity period of a stapled response.
- Distinguish standard OCSP stapling from the Must-Staple requirement in a certificate.
- Evaluate how the system handles missing, stale, invalid, or revoked responses.

## 1. What Problem Does OCSP Solve?

An X.509 certificate can be revoked before its expiration date, such as when a private key is compromised, subject information is wrong, or the certificate was issued without proper authority. The verifying party needs to know the revocation status to decide whether to continue trusting the certificate.

A common way is using OCSP (Online Certificate Status Protocol). The client sends a request to the OCSP responder to query the status of a specific certificate. The request typically contains certificate identification information, including a reference to the issuing organization and the certificate serial number. The responder returns a signed response indicating the status known at the time of response.

Three basic certificate statuses in an OCSP response:

- **good:** the responder has no indication that the certificate was revoked at the time of the response. This status does not by itself prove that all other attributes of the certificate are valid or that the certificate was properly issued.
- **revoked:** the certificate has been revoked. The response may include the revocation time and revocation reason if available.
- **unknown:** the responder does not have sufficient information to determine the status of the queried certificate.

The status of the OCSP response itself and the certificate status inside the response are two different layers. A response can fail at the protocol level, or succeed while the certificate status is unknown. The client needs to distinguish these cases.

## 2. Direct OCSP from Client vs. OCSP Stapling

### Direct OCSP Query

In the direct query model, the client reads OCSP location information from the certificate or configuration, then contacts the responder to ask for status:

~~~text
CLIENT                         OCSP RESPONDER
  |                                  |
  |---- Status request ------------->|
  |                                  |
  |<--- Signed response -------------|
  |
  v
Check response and decide
~~~

This model requires the client to be able to reach the responder. If the client is on a restricted network, or the responder is slow or unavailable, verification may be delayed or unable to complete according to policy.

Direct queries can also reveal to the responder the client's network address and the certificate the client is checking. This creates an information source about browsing activity or services the client is accessing.

### OCSP Stapling

With stapling, the service server fetches an OCSP response for its own certificate from the responder, verifies it, and stores the fresh response. When a client connects, the server sends the signed response along during the TLS handshake:

~~~text
             PREPARATION PHASE
SERVER                               OCSP RESPONDER
   |                                       |
   |------ Status request ---------------->|
   |                                       |
   |<----- Signed OCSP response -----------|
   |
   v
Store fresh response

             CONNECTION PHASE
CLIENT                                 SERVER
   |                                      |
   |------ Handshake, status request ---->|
   |                                      |
   |<----- Certificate + OCSP staple -----|
   |                                      |
   v
Verify certificate and OCSP response
~~~

The server does not generate the OCSP status and does not sign it on behalf of the responder. It forwards the response signed by the responder. The client must still check the response signature, the referenced certificate, the status, and the validity times of the response.

### Comparing the Two Models

| Aspect | Direct OCSP | OCSP Stapling |
|---|---|---|
| Who sends the status query? | Client | Service server |
| Who delivers the response to the client? | OCSP responder | Server sends the response received from the responder |
| Client connectivity to responder | Usually required | Not needed per handshake if staple is valid |
| Query load | Can scale with number of clients | Can be centralized at the server or service infrastructure |
| Privacy | Responder can observe queries from clients | Reduces the responder seeing individual connecting clients |
| Availability | Depends on client ability to reach responder | Depends on server maintaining a fresh staple and client support |

OCSP stapling does not eliminate the OCSP responder. The server still needs to fetch fresh responses periodically or per policy lifetimes. It changes where the query is performed and how the response reaches the client.

## 3. Detailed Operational Flow

### Step 1: Server Identifies the Responder

The server needs to know where to obtain status for the certificate in use. This information is typically published in the certificate's Authority Information Access (AIA) extension, with the OCSP access method. Some systems may use separate administrative configuration.

If the certificate lacks an appropriate responder address and the system has no alternative configuration, the server cannot infer where to send requests. When issuing certificates, the CA and operations team must agree on how this information is published or configured.

### Step 2: Server Fetches the Response

The server or certificate management component sends an OCSP request for the certificate to check. The responder looks up the status and creates a signed response. The response contains certificate identification, status, and timestamps.

The server should verify the response before storing it for stapling. It must not send a wrong-certificate response, an invalid-signature response, or an expired response simply because the responder returned data.

### Step 3: Server Refreshes the Response

An OCSP response typically has timestamps such as:

- **producedAt:** time the responder generated the response.
- **thisUpdate:** time the status information is confirmed or effective per the response.
- **nextUpdate:** expected time when newer status information will be available.

The server must refresh the response early enough so it does not send stale data. The refresh policy needs to account for network latency, potential responder outages, and distribution time to service nodes. One should not wait until the exact nextUpdate to start fetching a new response.

### Step 4: Server Sends the Staple During Handshake

When the client indicates support for requesting certificate status in TLS, the server can send the OCSP response along with certificate information according to the mechanism of the TLS version used.

The response is sent during the handshake and protected within the protocol context. The client does not need to call the responder just to receive this response.

### Step 5: Client Verifies the Response

The client needs to verify at least:

1. Does the response have a valid structure and a successful protocol processing status?
2. Is the response signature valid?
3. Is the response signer the issuing CA or a validly authorized responder?
4. Does the CertID in the response match the certificate being verified?
5. Is the certificate status good, revoked, or unknown?
6. Are producedAt, thisUpdate, and nextUpdate consistent with the evaluation time and freshness policy?
7. Do the certificate and certification path still satisfy other checks?

If the response reports revoked, the client must handle the certificate per revocation policy. If the response is unknown, has an invalid signature, wrong CertID, or is too old, the client must not treat it as a good confirmation.

## 4. Support Requirements from the CA and OCSP Responder

OCSP stapling depends on the issuance and status-providing infrastructure.

### CA Must Publish or Configure Responder

The server must identify the appropriate responder for the certificate. AIA information typically contains the OCSP responder URI. The URI must be usable by the status-fetching component and the responder must be able to answer for the corresponding certificate.

Not every certificate has an OCSP AIA and not every CA provides responder services in the same way. If necessary information is missing, the operator must determine the configuration method supported by the CA or accept that stapling cannot be set up for that certificate.

### Responder Must Produce Verifiable Responses

The response must be signed using the issuing CA's key or the key of a responder authorized under OCSP rules. For a delegated responder, the responder's certificate must meet trust conditions and the OCSP response signing purpose, including the corresponding Extended Key Usage where applicable.

The client must verify the signature and authority of the response signer. A response must not be trusted simply because it comes from the service server or from a familiar network address.

### Responder Must Have Up-to-Date Status

The responder needs sufficiently fresh revocation data to generate responses. If the revocation data source has not been updated, a validly signed response may still reflect stale status. A valid signature confirms the origin and integrity of the response, not that the information inside is always the latest.

Operators need to understand status update cycles, CRL issuance times, how the responder synchronizes data, and response freshness limits.

## 5. Support Requirements from the Server

The server must be capable of fetching, verifying, storing, and sending OCSP responses according to the protocol.

### Reachability to Responder

The server or certificate management component needs to reach the responder to fetch fresh responses. Firewalls, proxies, name resolution, routing, or network policies can block requests. Therefore, a client being able to reach the website does not prove the server can reach the OCSP responder.

### Response Cache Management

The server needs to:

- Store responses bound to the right certificate and the right service node.
- Verify the response before placing it in the cache.
- Track nextUpdate and refresh before the response loses freshness.
- Not continue stapling a revoked response as if the status were good.
- Handle unknown responses, responder errors, and overly old responses per policy.
- Distribute fresh status to all connection-serving nodes.

If a service has multiple servers, load balancers, or deployment regions, every TLS-terminating component needs an appropriate response. Updating one node does not guarantee the remaining nodes already have the fresh staple.

### The TLS-Terminating Component Must Support It

In architectures with proxies, load balancers, security gateways, or CDNs, the client's TLS connection may terminate at an intermediate component instead of the origin application server. That TLS-terminating component is the party sending the certificate and staple to the client, so it must be configured to support OCSP stapling.

A backend application server cannot send a staple directly to the client if TLS already terminated at a front layer. The actual TLS termination point in the architecture must be identified.

## 6. Support Requirements from TLS and the Client

OCSP stapling is not a protocol-independent mechanism. Sending and receiving the response must be supported by both ends of the connection according to the corresponding TLS version and extension.

### Client Must Request or Support Certificate Status

In TLS, the client can signal support for receiving certificate status via the `status_request` extension during the handshake. If the client does not send an appropriate request or does not implement this mechanism, the server may not send the staple in the way the client expects.

The server must also be configured to supply the response when requested. Merely enabling the feature on the server does not guarantee every client will receive or verify the staple.

### Differences Across TLS Versions

TLS 1.2 and TLS 1.3 carry certificate status data differently in the handshake structure:

- In TLS 1.2, the stapled OCSP response is transmitted via the `CertificateStatus` message under the certificate status extension mechanism.
- In TLS 1.3, the status response is carried in the extension of the `CertificateEntry` corresponding to the certificate.

Therefore, a device supporting stapling in one TLS version does not automatically prove it handles it properly in another version. Protocol versions, implementations, and actual configurations of both the client and the TLS-terminating component must be verified.

### Client Must Enforce Verification

A client may receive a staple yet still must verify the response. If the client merely receives the data without checking signature, CertID, status, and timestamps, sending the staple provides no trustworthy revocation assurance.

Behavior when no staple is present depends on client policy:

- The client may query OCSP directly.
- The client may use CRL or another status mechanism.
- The client may proceed under a soft-fail policy if status cannot be obtained.
- The client may reject the connection under a hard-fail policy or an enforced Must-Staple requirement.

One should not infer that all browsers, devices, or TLS libraries share the same behavior when a staple is absent. Actual support and policies of the target client group must be checked.

## 7. Must-Staple and the TLS Feature Extension

Some certificates may contain the TLS Feature extension, commonly called OCSP Must-Staple when specifying the `status_request` feature. This extension indicates that the server must provide a stapled OCSP response per the applicable protocol and policy requirements.

The goal is to prevent situations where a client fails to receive revocation status yet proceeds with the connection in a soft-fail manner. For clients supporting and enforcing Must-Staple, a missing required response or a response not meeting requirements may cause the connection to be rejected.

Must-Staple adds operational responsibilities for the server:

- Must maintain fresh OCSP responses throughout the entire time the certificate is served.
- Must monitor responder reachability and refresh errors.
- Must ensure all TLS-terminating nodes have appropriate responses.
- Must have a certificate replacement or recovery procedure if a staple cannot be provided.

Must-Staple does not replace certificate checking or response signature checking. It also does not mean every client supports and enforces this extension. If a client does not understand or does not apply the requirement, its behavior may differ from a supporting client.

Must-Staple should not be enabled before the infrastructure ensures continuous fresh staples and an incident response procedure for responder outages.

## 8. Response Freshness and Verification

An OCSP response with a valid signature that is stale may not reflect the latest revocation status. The client needs to check timestamps according to policy.

| Time Field | General Meaning | Usage |
|---|---|---|
| producedAt | Time the response was generated | Detect responses generated too long before evaluation time |
| thisUpdate | Time status information was confirmed | Evaluate whether status data is sufficiently fresh |
| nextUpdate | Expected time for newer information | Bounds the period the response is considered fresh per policy |

The client also needs a trustworthy clock. Clock skew can cause valid responses to be deemed too old or stale responses to be wrongly accepted.

### CertID Verification

The response must speak about the exact certificate being verified. CertID binds the response to certificate identification info, consisting of issuer name hash, issuer key hash, and certificate serial number. If the response belongs to another certificate, it must not be used to conclude status for the current certificate.

### Signature and Signer Verification

The OCSP response must be verified using a trusted public key. The signer can be the issuing CA or an authorized responder. For a delegated responder, the verifying party must check the responder certificate, trust chain, and OCSP signing purpose per applicable rules.

### Status Verification

- If the status is revoked, reject the certificate per revocation policy.
- If the status is good, continue other certificate checks; do not treat this as a conclusion that the entire certificate is valid.
- If the status is unknown, it must not be interpreted as good.
- If the response errors, lacks a valid signature, or mismatches CertID, the response provides no trustworthy status confirmation.

### Nonce and Stapled Responses

OCSP can use a nonce to bind a response to a specific request, helping reduce replay risk in some direct query models. However, a staple is typically fetched by the server before clients connect and reused across many sessions within the permitted timeframe. Therefore, a pre-prepared response normally cannot match a fresh per-client nonce.

OCSP stapling relies on the responder's signature and timestamps to bound response freshness. Protocol behavior and requirements must be followed, without assuming a nonce is always present or usable in the same way across both direct queries and stapling.

## 9. When Is a Staple Absent or Invalid?

There is no single behavior across all clients. The outcome depends on TLS version, client requirements, whether the certificate has Must-Staple, and the status checking policy.

| Situation | Meaning | Behavior to Consider |
|---|---|---|
| Client does not request stapling | Server may not send a staple | Client can use another checking mechanism per policy |
| Server has no staple | No attached status response | Can query directly, use CRL, or reject |
| Staple is too old | No longer guarantees freshness per policy | Do not treat as a valid good response; handle per policy |
| Staple has bad signature or wrong CertID | Cannot verify response for the certificate under consideration | Reject response and apply status policy |
| Status revoked | Certificate is revoked | Reject certificate |
| Status unknown | Responder cannot determine status | Do not interpret as good |
| Responder temporarily unavailable | Server cannot fetch fresh response | Use fresh response if still valid; otherwise, apply fallback policy |
| Certificate has Must-Staple but staple is missing or fails requirements | Required staple condition not met | Clients supporting and enforcing Must-Staple may reject the connection |

### Soft-fail and Hard-fail

**Soft-fail** is handling that allows proceeding in certain cases when status cannot be checked due to network errors or responder unavailability. This approach prioritizes connectivity but may accept the risk that new revocation status is not yet known.

**Hard-fail** is handling that rejects when status cannot be verified as required. This approach prioritizes security but may disrupt connections when the responder or status infrastructure experiences incidents.

Soft-fail must not be understood as ignoring a confirmed `revoked` response. Hard-fail also needs to clearly define which conditions are unable-to-check versus which conditions mean the certificate has been revoked. Policy must distinguish infrastructure errors from evidence that the certificate is no longer trusted.

## 10. Deployment Requirements in Multi-Server Systems

A service may run across multiple servers, geographic regions, or TLS-terminating components. For OCSP stapling to operate consistently, it is necessary to:

1. Identify where TLS actually terminates for each access path.
2. Ensure every TLS termination point has the right certificate and corresponding OCSP response.
3. Coordinate response refreshing to prevent nodes from serving stale staples.
4. Monitor nextUpdate and alert before responses expire.
5. Verify newly deployed nodes have access to the responder.
6. Test behavior when a node fails to fetch a new response.
7. Have a certificate replacement or revocation procedure if the returned status is revoked.

If multiple servers share the same certificate and private key, key and response distribution must comply with key protection policies. If each node has its own certificate, each node must receive the OCSP response matching its certificate. A single staple must not be used for all certificates just because they belong to the same service.

## 11. Monitoring and Diagnostics

OCSP stapling should be monitored as part of the certificate lifecycle and service availability.

Useful metrics:

- Timestamp of the most recent successful OCSP response fetch.
- Time remaining until nextUpdate.
- Percentage of service nodes holding a valid staple.
- Counts of error, stale, unknown, or revoked responses.
- Response latency of the OCSP responder.
- Number of client connections requesting stapling and number actually receiving a staple.
- Counts of signature, CertID, or responder certificate verification errors.
- Number of clients not supporting stapling or handled under other policies.

### Diagnostic Procedure

1. Determine whether the client requested or supports `status_request` in the TLS session.
2. Identify the TLS version and actual TLS termination point.
3. Check whether the server can fetch responses from the responder.
4. Check whether the response matches the right certificate, signature, and authorized signer.
5. Check good/revoked/unknown status and timestamps.
6. Determine whether the staple is sent in the correct handshake structure for the TLS version.
7. Check client policy when a staple is missing or invalid.
8. If Must-Staple is present, confirm the client supports and enforces that requirement.
9. Compare results across nodes, regions, and client groups.
10. Record specific causes rather than merely reporting a generic connection error.

Troubleshooting should not consist of disabling all certificate verification or accepting stale responses indefinitely. If the responder is unavailable, restore the access path or execute a policy-approved replacement procedure.

## 12. Scenario Examples

### Scenario A: server has fresh staple, client supports it

The server has fetched a fresh OCSP response for the certificate in use. The client sends a status request in the TLS handshake. The server sends the staple. The client verifies signature, CertID, good status, and timestamps.

**Result:** the client can continue remaining certificate checks and establish the connection if all other conditions pass.

### Scenario B: client does not support stapling

An older client does not request certificate status over TLS. The server does not send a staple under that mechanism.

**Result:** subsequent behavior depends on client policy. The client may query OCSP directly, use CRL, or apply soft-fail/hard-fail. One cannot conclude from the mere absence of a staple that the certificate has not been revoked.

### Scenario C: stapled response has lost freshness

The server still holds a response with a valid signature, but nextUpdate has passed.

**Result:** the response no longer meets freshness requirements. The server needs to fetch a new response; the client must not treat a valid signature as a reason to ignore response expiration.

### Scenario D: certificate has Must-Staple but server does not send it

A client supporting and enforcing Must-Staple receives a certificate with TLS Feature requiring stapling but does not receive an appropriate response.

**Result:** the client may reject the connection. The server needs to restore the ability to fetch and send staples or replace the certificate/configuration via a safe procedure.

### Scenario E: response reports revoked

The server fetches a fresh response and it indicates the certificate has been revoked.

**Result:** do not continue stapling the old good status. Cease using the revoked certificate, replace certificate and key if needed, and investigate the revocation cause.

## 13. Common Errors

- **Thinking stapling eliminates the OCSP responder:** the server still needs the responder to fetch fresh responses.
- **Thinking the server self-signs the response:** the server forwards responses signed by the CA or an authorized responder.
- **Not checking CertID:** may use a response for a different certificate.
- **Checking only the signature:** a stale response can still have a valid signature.
- **Treating unknown as good:** the responder being unable to determine status does not mean the certificate is not revoked.
- **Using one staple across all nodes or certificates:** responses must be bound to the right certificate and updated on each TLS termination point.
- **Assuming every client supports it:** clients must request, receive, and verify the staple according to protocol version.
- **Not accounting for TLS termination at a proxy or CDN:** the TLS-terminating component is where stapling must be configured.
- **Enabling Must-Staple when infrastructure is unready:** responder outages or expired staples can cause compliant clients to reject connections.
- **Allowing soft-fail even when revoked status is known:** inability to query differs from a response confirming the certificate has been revoked.
- **Ignoring system clocks:** inaccurate time can misjudge response freshness.

## 14. Self-Check Exercises

1. Describe the difference between a client querying OCSP directly and a server sending an OCSP staple. Which party contacts the responder in each model?
2. A response has a valid signature, but nextUpdate has passed. Why should a client not accept it as a fresh status response?
3. A client receives status unknown. Can the certificate be considered good? Explain.
4. A service uses a load balancer for TLS termination. Backend application servers have OCSP stapling configured, yet clients still do not receive a staple. Identify the component to inspect.
5. A certificate has TLS Feature requiring Must-Staple. Analyze the impact if the responder is temporarily unavailable and the server cannot refresh the response.
6. Compare soft-fail and hard-fail when the OCSP responder is unreachable. State the security risks and availability impacts of each choice.
7. Draft a pre-enablement checklist for stapling on a multi-node service with multiple client groups, covering CA, responder, TLS, response freshness, monitoring, and fallback options.

## Conclusion

OCSP stapling allows a server to send a responder-signed certificate status response during the TLS handshake. This mechanism reduces the need for clients to query the responder directly, yet is only effective when the CA provides status, the server maintains fresh responses, the protocol and client support it, and the client verifies the signature, CertID, status, and timestamps. Must-Staple can force supporting clients to reject when a response is missing, requiring commensurate infrastructure and operational procedures. Understanding support conditions and failure behaviors helps balance revocation detection capability, privacy, and connection availability.
