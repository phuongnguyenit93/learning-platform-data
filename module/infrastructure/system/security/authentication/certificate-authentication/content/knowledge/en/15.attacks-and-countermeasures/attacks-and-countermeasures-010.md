# Header Spoofing at Proxies or Misplaced Trust in Out-of-Scope CA Certificates

In architectures where TLS terminates at a reverse proxy, API gateway, or load balancer, the edge component may verify client certificates and forward the authenticated identity to downstream services via HTTP headers. This pattern is safe only when backends are certain the headers come from a trusted proxy and the proxy strips any matching values self-submitted by clients. If a backend accepts headers directly controlled by clients, an attacker can spoof an identity without possessing the certificate's private key.

A related risk arises when a system accepts certificates from any CA present in a shared trust store. That CA may be valid for another purpose yet lack authority to issue client certificates for an internal service. A valid signature and certificate chain do not on their own prove the CA was permitted to issue the identity class being used.

This lesson analyzes these two trust-boundary flaws and countermeasures at the general system security level, independent of programming language and deployment platform.

## Objectives

After this lesson, learners can:

- Explain why HTTP headers carrying certificate details do not constitute authentication evidence on their own.
- Describe how header spoofing happens when proxies and backends lack clear trust boundaries.
- Distinguish generally trusted CAs from CAs authorized to issue certificates for a specific purpose.
- Design checks for certificate paths, intended purpose, identity, and CA scope.
- Secure proxy–backend connections, strip untrusted headers, and block direct backend access.
- Identify misconfigurations, attack indicators, and required test cases.

## 1. Two Trust Boundaries Frequently Confused

Consider a service with the following architecture:

~~~text
CLIENT
  |
  | TLS / mTLS
  v
PROXY or API GATEWAY
  |  - terminate TLS
  |  - verify client certificate
  |  - forward verified identity
  |
  | HTTP header + protected proxy-backend connection
  v
BACKEND SERVICE
  |
  v
Resources and data
~~~

Two separate questions must be answered:

1. **Who authenticated the client?** If TLS terminates at the proxy, the proxy is the component receiving the certificate and performing verification at the edge.
2. **Why does the backend trust the forwarded identity?** The backend must authenticate the proxy and ensure only the proxy can generate or replace identity headers.

A header such as **X-Forwarded-Client-Cert**, **X-SSL-Client-Cert**, or **X-Client-Cert** is merely HTTP data. The header name does not prove its value was produced by a trusted proxy. A client can send a header with the same name if the proxy fails to strip or overwrite it.

The second boundary lies at the CA. A CA's presence in a trust store merely means the system may trust that CA under some configuration. It does not mean the CA is authorized to issue every type of certificate for every application. Path validation must align with the purpose, trust domain, and profile accepted by the service.

## 2. Identity Header Spoofing at Proxies

### Headers Are Not Cryptographic Proof

HTTP headers can carry subject names, issuers, serials, Subject Alternative Names, fingerprints, or even entire certificate payloads. Those values can be useful for propagating details after a proxy verifies TLS. However, a header by itself does not prove the sender controls the private key.

An attacker can send a request such as:

~~~http
GET /admin HTTP/1.1
Host: internal.example
X-Forwarded-Client-Cert: Subject="CN=platform-admin"
X-Authenticated-User: platform-admin
~~~

This illustrates a forged request. If the backend trusts the header without authenticating the sender, it may attribute the request to `platform-admin` even though the client never completed mTLS with that certificate.

Exploiting this flaw requires no certificate signature forgery. The attacker only needs control over the header data the backend uses as its identity source.

### Conditions Commonly Leading to Vulnerability

- Proxy preserves matching headers sent by clients.
- Proxy appends new values onto old header values instead of stripping and recreating from scratch.
- Backend trusts identity headers from any network address.
- Backend is reachable directly, bypassing the proxy.
- Proxy and backend communicate over an unauthenticated channel.
- Multiple proxies exist without defining which proxy may create, modify, or forward headers.
- Backend picks an easily spoofed field like CN as the principal without checking origin and mapping rules.
- Duplicate headers, case variations, or differing encodings are parsed inconsistently across layers.

### Example Attack Flow

~~~text
Attacker
    |
    | Sends forged identity header
    v
Misconfigured proxy
    |
    | Preserves client-sent header
    | or appends authentication header
    v
Backend trusts header
    |
    | Maps forged name to privileged principal
    v
Unauthorized access
~~~

Another variant occurs when the proxy verifies certificates properly, yet the backend remains directly reachable. The attacker calls the backend directly with a forged header, bypassing edge certificate verification entirely.

### Impact

Depending on the permissions the backend ties to the header, consequences can include:

- Impersonating users, devices, or other services.
- Bypassing mTLS authentication at the edge layer.
- Accessing internal APIs or administrative functions.
- Logging false identities, distorting investigations and audits.
- Sending requests on behalf of another subject and generating unauthorized transactions.

## 3. Header Defenses at Proxies and Backends

### Strip Client-Supplied Headers

At the very first ingress point controlled by the organization, the proxy must remove all headers reserved for conveying authenticated identity. Only after client verification succeeds should the proxy generate the system's canonical header.

Processing principles:

1. Define the explicit list of identity headers used by the organization.
2. Delete every client-sent value sharing those names before authentication processing.
3. Verify the client certificate and proof of private key possession during TLS.
4. Extract attributes permitted by the profile.
5. Generate exactly one canonical header representation from the verification result.
6. If authentication fails or no certificate is presented, never emit a successful authentication header.

Never append proxy-generated headers onto client-sent headers. Never keep partial old values, because backends might select the wrong value depending on ordering or parsing behavior.

### Normalize and Reject Ambiguous Data

Proxies and backends must agree on:

- Canonical header names and case-sensitivity handling.
- Whether multiple values are permitted.
- Handling of duplicate headers.
- Encoding and decoding formats for certificate values or names.
- Size limits and permitted character sets.
- Handling of commas, quotes, delimiters, and whitespace.

If a request carries conflicting identity values, the system should reject it or enter controlled error handling. Never pick the first value, last value, or highest-privilege value.

### Backends Trust Only Authenticated Proxies

Backends must know which proxies or gateways are authorized to forward identities. Common measures include:

- Permitting network paths to the backend only from authorized proxies.
- Using mutually authenticated TLS between proxy and backend.
- Authenticating proxy identity with a dedicated certificate scoped by trust domain.
- Never exposing backend listeners to unnecessary networks.
- Verifying proxy identity before reading authentication headers.
- Rejecting identity headers arriving from unauthorized sources.

Network restrictions help but should not stand alone. Proxy–backend connections require cryptographic authentication and explicit authorization rules.

### Only One Layer Owns Identity Generation

In multi-proxy chains, designate which component has authority to authenticate clients and which components may forward results. Intermediate layers must preserve data integrity without self-elevating privileges or altering identities.

A secure pattern:

~~~text
Client
  |
  v
Edge proxy: verifies client certificate
  |  strips incoming headers, creates canonical header
  |
  v
Internal proxy: forwards headers only from authenticated edge
  |
  v
Backend: authenticates proxy and accepts headers only from trusted path
~~~

If an intermediate proxy cannot be trusted to preserve headers safely, re-authenticate clients at the backend or transmit identities using a signed assertion with an explicit audience.

### Forward No More Data Than Needed

Public certificates contain no private keys, yet can carry names, email addresses, organizations, device IDs, or sensitive identifiers. Rather than forwarding the entire certificate across multiple hops, forward only the minimal attributes the backend requires. If forwarding the full certificate for backend verification is necessary, protect the channel and clearly define verification responsibilities.

## 4. Misplaced Trust in Out-of-Scope CA Certificates

### Shared Trust Stores Can Be Too Broad

A server or TLS library may use a trust store containing public CAs, enterprise CAs, partner CAs, and test CAs. That CA set might suit verifying public Internet servers, yet be far too broad if used unmodified to verify client certificates for an internal API.

For example, an internal service intends to accept client certificates issued solely by the organization's device CA. If the service accepts any CA in the operating system trust store, a certificate from a public CA or partner CA can construct a valid path to a trust anchor in the store. The service may inadvertently trust certificates outside its permitted identity domain.

**A valid signature and valid chain do not mean the issuer has authority for a specific purpose.**

### Causes of Overly Broad Configuration

- Using the same trust store for Internet server verification and internal client verification.
- Trusting an entire enterprise root CA without constraining profiles or subject types.
- Adding partner or test CAs into a shared store as a temporary workaround for an error.
- Checking only that a certificate chains to any root.
- Checking only issuer DN or CA name instead of verifying actual signatures and paths.
- Ignoring certificate purpose, policy OIDs, or name constraints.
- Falling back to a broader trust store when the dedicated store fails validation.
- Failing to remove CAs after contracts, partnerships, or test environments end.

## 5. Scoping CAs by Purpose and Trust Domain

### Separate CA Sets per Purpose

Define permitted CA sets by connection type and identity class:

| Purpose | Appropriate Trust Source |
|---|---|
| Internet server verification | Server trust store per browser or OS policy |
| Internal client verification | Approved internal client CA |
| Managed device verification | Device CA and registered device profile |
| Inter-organizational service verification | Partner CA or dedicated trust domain per contract |
| Test environments | Isolated test CA, excluded from production |

Separation can be achieved via dedicated trust stores, dedicated trust policies, or specialized verification configurations. Prevent changes to a trust store used for one purpose from accidentally expanding trust for another.

### Verify the Path to the Right Trust Anchor

Verifiers must build and validate the certificate path up to a trust anchor permitted for the purpose under evaluation. Inspect the entire path, not merely the leaf certificate's Issuer field.

Required checks:

- Signature of every certificate in the path.
- Validity period and revocation status per policy.
- Basic Constraints and CA authority of intermediate certificates.
- Key Usage `keyCertSign` when the Key Usage extension is present.
- Name Constraints and path length where applicable.
- Certificate purpose and EKU per client profile.
- Certificate Policies or profile OIDs if used to distinguish assurance levels.
- Identity in SAN or profile-designated attributes.

Issuer DNs can collide or be forged in an untrusted certificate. Never identify a CA solely by comparing issuer name strings.

### EKU Does Not Replace a CA Allowlist

EKU `clientAuth` indicates a certificate is intended for client authentication under its profile. However, EKU does not prove the CA is permitted to issue identities for a specific system. An external CA can issue a valid `clientAuth` certificate for its own purposes, yet an internal service has no obligation to accept that CA.

Conversely, a CA being on an allowlist does not make every certificate it issues automatically valid. Certificates must still satisfy profile, purpose, identity, validity, status, and other constraints.

### Certificate Policies and Name Constraints

Certificate Policies help distinguish profiles or assurance levels when an organization defines explicit OIDs and processing rules. Never treat an unknown OID as high privilege or automatically accept every policy merely because the signature verifies.

Name Constraints restrict name scopes in subordinate certificates. They help bound namespaces, yet do not replace checking permitted CAs, EKUs, identities, and application authorization. A certificate bearing a DNS name inside an internal domain does not automatically prove it belongs to an authorized service.

## 6. Attacks via Out-of-Scope CAs

A scenario can unfold as follows:

~~~text
Out-of-scope CA issues client certificate
              |
              v
Certificate has valid signature and validity period
              |
              v
Service uses an overly broad trust store
              |
              v
Chains to a trusted root
              |
              v
Service skips CA authority/profile checks
              |
              v
Out-of-scope identity accepted
              |
              v
Wrong principal mapped or wrong privileges granted
~~~

An attacker can use a certificate legitimately issued for another system, or exploit issuance workflows of a CA not authorized to issue internal identities. If the service checks only "is the chain valid?" rather than "is this CA permitted to issue this identity type for this service?", the certificate can pass verification.

The out-of-scope CA does not necessarily have to be compromised. The flaw can lie entirely in the verifier's overly broad trust policy.

### Impact

- External subjects treated as internal clients.
- Test-environment certificates accepted in production.
- Server certificates or other-purpose certificates misused in the wrong role.
- Services mapping colliding names to internal principals.
- Partner or device access exceeding contractual and policy bounds.

## 7. Combined Defense: Verify Certificate First, Then Map Identity

Client authentication flows should layer multiple checks:

1. Verify the path to a trust anchor permitted for the endpoint and purpose.
2. Confirm the CA and profile have authority to issue that certificate type.
3. Verify validity period, revocation status, and path constraints.
4. Confirm EKU, Key Usage, and algorithms match client authentication.
5. Verify proof of private key possession during TLS.
6. Extract the identifier from profile-approved fields.
7. Combine trust domain, identifier type, and value to map uniquely to a principal.
8. Look up current principal status and enforce authorization.

Never extract CN, OU, or a username header and skip origin verification steps. A cryptographically valid certificate that is out of scope must still be rejected.

### Example Acceptance Policy

~~~text
Endpoint: internal-service
Client authentication: required
Allowed trust domain: internal-device-ca
Allowed profile: managed-device-client
Required purpose: clientAuth
Required identity: registered device identifier
Revocation policy: enforced
Header identity source: authenticated edge proxy only
Backend access: mutually authenticated proxy connection
Ambiguous or missing identity: reject
~~~

This illustrates a conceptual policy model, not a specific product configuration. Actual trust domain and profile values must match the real system.

## 8. Protecting Forwarded Headers

If a proxy must forward identities to backends, define an explicit data contract.

### Emit Headers Only After Successful Authentication

Identity headers must be generated only when:

- The proxy requested a certificate per policy.
- The certificate passed path and profile checks.
- The client proved possession of the private key.
- The identity mapped or validated according to rules.

If no certificate is present, verification fails, or identity is ambiguous, the proxy must never emit a fake success header. Backends must distinguish unauthenticated requests from authenticated requests.

### Authenticate Proxies to Backends

Backends should accept forwarded identities only over connections from authorized proxies. Using mTLS between proxy and backend lets the backend verify proxy identity while the proxy verifies the backend. Proxy certificates need dedicated profiles and restricted access rights.

Do not rely solely on IP addresses or another header forwarded by the same proxy. If backends can be reached directly from user or partner networks, headers can be spoofed along alternate paths.

### Consider Signed Assertions

In multi-tier or multi-trust-domain architectures, a signed assertion can convey identity. Assertions should bind:

- Issuer as the designated proxy or authentication service.
- Audience as the specific target backend or service.
- Short lifetime and issuance timestamp.
- Subject identifier and authentication assurance level performed.
- Anti-replay token or session identifier when needed.
- Signature verified by the backend using the configured issuer key.

Signed assertions protect integrity and provenance across multiple hops, yet do not eliminate requirements to verify proxies, check audience, enforce expiration, and authorize requests.

### Avoid Trusting Headers from Other Backends

If one downstream service forwards headers to a subsequent service, verify whether it is authorized to propagate identity. Not every authenticated backend should be allowed to regenerate identity headers. Authority to issue assertions or headers must be scoped by role and boundary.

## 9. Auditing CA and Proxy Configurations

An audit procedure can be divided into groups:

### Trust Store Review

- Identify which trust stores are used for server verification and which for client verification.
- List CAs permitted to issue each identity type.
- Remove test CAs, obsolete CAs, or out-of-contract CAs from production scopes.
- Inspect intermediate CAs and cross-signs that could create unintended alternate paths.
- Check fallback paths or fallback trust stores.
- Confirm profiles, EKUs, policy OIDs, and Name Constraints are handled properly.

### Proxy Review

- Identify exact TLS termination points.
- Identify which component verifies client certificates.
- List all identity headers in use.
- Confirm incoming headers with matching names are always stripped.
- Confirm proxies emit headers only after successful authentication.
- Check handling of duplicate headers and ambiguous values.
- Protect proxy–backend connections with cryptographic authentication.
- Block direct backend access outside approved paths.

### Authorization Review

- Map identities by trust domain, profile, and approved fields.
- Never use display names as unique keys.
- Verify principal status and current permissions.
- Never infer administrative privileges from a single certificate attribute.
- Log identity provenance and allow/deny reasons.

## 10. Security Testing

Testing must prove that forged headers and out-of-scope certificates cannot cross trust boundaries.

| Test Case | Expected Outcome |
|---|---|
| Client sends forged identity header with no certificate | Proxy strips header; backend treats client as unauthenticated |
| Client sends forged header alongside valid certificate of another principal | Proxy overwrites with identity from verified certificate; forged value discarded |
| Client sends two conflicting identity headers | Request rejected or normalized per defined safe rules |
| Direct backend call from client network | Connection blocked or backend rejects unauthenticated proxy |
| Proxy lacks valid proxy–backend certificate | Backend rejects connection |
| Client certificate chains validly to public CA outside allowlist | Reject |
| Certificate from permitted CA but wrong EKU/profile | Reject |
| Expired or revoked certificate | Reject per policy |
| Certificate with colliding name from another trust domain | Do not map to internal principal |
| Valid certificate with locked principal | Deny access |
| Header contains delimiters or unusual encoding | Reject or handle per tested normalization rules |
| Intermediate proxy attempts to alter identity | Backend detects unauthorized source or invalid assertion |

### Testing Alternative Certificate Paths

When multiple intermediate CAs, cross-signs, or trust anchors exist, test the paths the verification library can construct. A single certificate may yield multiple paths; never assume only one path exists based on the displayed issuer.

Verify that every accepted path terminates at a permitted trust anchor and satisfies the profile. If another path leads to an out-of-scope CA yet succeeds due to a shared trust store, tighten configuration or separate trust domains.

## 11. Monitoring and Detection

Events useful for detecting misconfiguration or attacks:

- Client requests carrying identity headers prior to proxy authentication.
- Duplicate identity headers or conflicting multi-valued headers.
- Backends receiving authentication headers from sources other than authorized proxies.
- Direct connection attempts to backends being rejected.
- Client certificates carrying issuers or trust anchors outside the allowlist.
- Certificates from the right CA but wrong profile, EKU, or identity.
- Certificate path shifts caused by new intermediates or cross-signs.
- Unusual spikes or drops in client authentication rates.
- Multiple distinct principals mapped from the same identifier.
- Privileged requests originating from an unexpected trust domain.

Logs should record connection source, proxy identity, certificate reference, trust anchor, profile, post-mapping principal, and authorization decision. Never log private keys or session secrets. Log data must be protected so attackers cannot alter authentication history.

## 12. Responding to Detected Spoofing or Misplaced CA Trust

When header spoofing or acceptance of out-of-scope CA certificates is detected:

1. Identify endpoints, proxies, backends, and connection paths potentially affected.
2. Temporarily disable direct backend access paths or unprotected identity headers.
3. Switch proxy–backend authentication to mTLS or verified assertion mechanisms if architecture supports it.
4. Strip client-sent headers and ensure proxies overwrite from verification outcomes.
5. Narrow client authentication trust stores down to exact permitted CAs and profiles.
6. Audit certificates already accepted from out-of-scope CAs and mapped principals.
7. Revoke or disable affected certificates, sessions, and permissions per procedure.
8. Inspect logs to identify unauthorized requests and data impact.
9. Fix configurations and re-test spoofing, bypass, and alternate-path cases.
10. Document root cause and update CA, proxy, and trust store governance procedures.

Do not merely remove a header from a sample request and declare the issue resolved. Check all listeners, proxies, backup paths, backends, and header-name variants used across the application.

## 13. Common Mistakes

- **Trusting headers because the name includes Client-Cert:** headers remain HTTP data that clients can self-send.
- **Appending authentication headers only:** stale forged values may remain and backends may pick the wrong one.
- **Failing to block direct backend access:** attackers bypass authenticating proxies.
- **Relying only on proxy IP:** does not cryptographically verify identity provenance.
- **Trusting every CA in the trust store:** CAs trusted for other purposes may lack authority to issue client identities.
- **Checking only issuer DN:** issuer names do not prove path or issuance authority.
- **Checking only EKU clientAuth:** EKU does not replace CA and profile allowlists.
- **Sharing server and client trust stores:** unintentionally broadens CAs accepted for client authentication.
- **Ignoring cross-signs or alternative paths:** another path may terminate at a disallowed trust anchor.
- **Mapping principals by CN or OU alone:** attributes may collide, go stale, or lack CA verification.
- **Trusting arbitrary intermediate proxies:** every hop permitted to modify identity must be identified and authenticated.
- **Failing to synchronize revocation and sessions:** revoked certificates may retain access through old sessions or tokens.

## 14. Self-Check Exercises

1. A backend reads `X-Forwarded-Client-Cert` and grants administrative privileges based on Subject in the header. Describe how a client without a certificate can exploit this configuration if the proxy fails to strip incoming headers.
2. Design the processing order at a proxy to ensure client-sent headers can never overwrite verified identities.
3. Why must a backend authenticate proxies with mTLS or an equivalent mechanism even if a firewall permits only the proxy's IP address?
4. A service uses the OS trust store to verify internal client certificates. A certificate from a public CA has a valid chain and `clientAuth` EKU. Why may the service still need to reject it?
5. Construct a CA and profile allowlist policy for three groups: internal users, managed devices, and partner services.
6. A certificate can construct two paths due to cross-signing; one ends at a permitted CA, the other at an out-of-scope CA. State how to test and constrain verification results.
7. In a multi-proxy architecture, determine which component may generate identity headers and how backends verify data integrity across hops.
8. Build a test matrix covering forged headers, duplicate headers, direct backend calls, out-of-allowlist CAs, wrong EKUs, revoked certificates, and locked principals.

## Conclusion

Header spoofing at proxies occurs when backends trust identity data that clients can self-send or when access paths bypass authenticating proxies. Defense requires stripping incoming headers, creating headers only after successful certificate verification, authenticating proxies to backends, and constraining every hop authorized to forward identity. Misplaced CA trust occurs when trust stores are overly broad or systems verify chains without verifying CA authority for the specific purpose. Client verification must tie together trust domain, profile, EKU, path, identity, and current status. Only when both certificate provenance and header provenance are properly authenticated within scope should backends rely on that identity for authorization decisions.
