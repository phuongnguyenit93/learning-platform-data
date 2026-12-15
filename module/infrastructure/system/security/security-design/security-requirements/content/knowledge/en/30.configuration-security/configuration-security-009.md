# TLS configuration

## 1. Objective of TLS configuration requirements

TLS configuration determines how a connection is protected for confidentiality, integrity, and participant identity. In security requirements engineering, work does not stop at "enable HTTPS." It must clearly specify who connects to whom, which identities are accepted, which cryptographic rulesets are permitted, and what happens when a connection cannot be verified.

A verifiable requirement must answer:

- On which data transmission hops is TLS mandatory?
- Which protocol versions and algorithms may be negotiated?
- How does the client verify server identity?
- Which paths require client certificate authentication, i.e., mTLS?
- Who may issue, read, replace, and revoke keys or certificates?
- How does the system behave when certificates are expired, untrusted, or have mismatched identities?
- Which tests prove the real configuration satisfies those conditions?

This lesson uses an order-processing service as an example. Listed algorithm sets, lifetimes, and operational thresholds are **illustrative service policies** to be selected based on the threat model, platform capabilities, and compatibility needs of the actual system.

TLS protects a channel between two TLS termination endpoints. When a proxy decrypts and opens a new connection, specify each channel separately. Business authorization, stored data protection, and log content controls still require separate enforcement points.

## 2. Translating the threat model into requirements

| Threat or flaw | Consequence | Requirement to derive |
| --- | --- | --- |
| Client ignores certificate errors to connect successfully | Connecting to an impersonating server | Verify trust chain, validity period, and target identity; reject when unmet |
| Enabling TLS only from users to proxy | Plaintext data appears on the proxy–application hop | Inventory and apply policies per hop carrying protected data |
| Listener still accepts out-of-policy protocols or algorithms | Negotiation path fails the chosen protection level | Use allowlists and test prohibited cases as well |
| Trusting any certificate from one CA as the same identity | Another workload accesses out-of-privilege resources | Map verified identity to concrete permissions |
| Private key exposure | Key holder can be impersonated within the trust system | Protect keys, restrict usage permissions, rotate, and handle revocation |
| New cert loaded on only part of instances | Users receive varying behavior by routing path | Verify actual versions and certificates across the full serving scope |
| Enabling TLS 1.3 early data for order-creation operations | Requests can be replayed | Have explicit policy for 0-RTT and replay-unsafe operations |
| Keeping old sessions after identity revocation | Revocation misses committed deadline | Specify open connections, session resumption, and revocation status |

Example vague requirement:

> The service must use secure certificates.

Can be rewritten as:

> On the proxy–orders hop, the proxy must verify the server certificate against the approved trust bundle and the service's expected DNS name. When the trust chain or DNS name is invalid, the proxy must reject the connection and must not fall back to HTTP.

This is a requirement with clear behavior, scope, and test outcomes.

## 3. Identifying TLS hops and trust boundaries

A reference architecture:

```mermaid
flowchart LR
    U[External client] -->|TLS A| E[Edge proxy]
    E -->|mTLS B| O[Orders service]
    O -->|TLS C| D[Database]
    O -->|TLS D| P[Partner service]
```

With this architecture, results from testing hop A cannot be used to conclude that hops B, C, and D are secure.

| Hop | TLS client | TLS server | Identity to verify |
| --- | --- | --- | --- |
| A | External client | Edge proxy | Client checks public DNS name and edge certificate chain |
| B | Edge proxy | Orders service | Proxy verifies orders; orders verifies proxy certificate identity |
| C | Orders service | Database | Orders verifies database endpoint identity; client auth per database contract |
| D | Orders service | Partner | Orders verifies partner endpoint identity and allowed target policy |

Each hop should have a profile containing:

1. Source, destination, port, data types, and accountable owner.
2. TLS termination point.
3. Expected target name or identifier.
4. Trust bundle used to verify the peer.
5. Protocol, algorithm, and client authentication policies.
6. Certificate issuance, distribution, replacement, and revocation procedures.
7. Test suite and evidence for the running configuration.

Internal networks remain a boundary needing evaluation. If a plaintext hop is accepted as an exception, the profile must state scope, residual risk, compensating controls, and review deadline. An "internal" label does not by itself prove every party on the path is trustworthy.

### TLS termination, passthrough, and original identity

- With termination, the proxy terminates TLS from the client. The backend observes only the connection created to it by the proxy.
- With passthrough, TLS traffic is forwarded so the backend conducts the handshake; intermediary visibility and routing differ from termination.
- With termination followed by re-encryption, two independent TLS sessions exist. The proxy's identity on the subsequent hop does not automatically become the original client's identity.

If edge-verified client identity must be forwarded, establish a separate contract for the transmitted info. The backend trusts that info only from authenticated proxies, the edge strips same-named headers self-supplied by clients, and direct paths bypassing the edge must be controlled.

## 4. Protocol and cryptographic specification

### 4.1. Protocol versions

Illustrative service policy:

- Allow TLS 1.3.
- Allow TLS 1.2 on hops still needing compatibility and having passed testing.
- Reject versions outside this list.
- Do not automatically retry over an unencrypted connection when handshakes fail.

List permitted versions explicitly rather than writing "modern TLS." That a library supports a version does not mean that version is enabled on the actual listener or client.

If the service needs only TLS 1.3, specify a narrower set. If a compatibility exception is needed, the exception must have an owner, endpoint scope, client set, and end condition; avoid relaxing the whole service to support one integration.

### 4.2. Cipher suites and related parameters

An illustrative suite set for this profile:

| Version | Permitted suites in example | Points to check |
| --- | --- | --- |
| TLS 1.3 | `TLS_AES_128_GCM_SHA256`, `TLS_AES_256_GCM_SHA384` | Suites describe AEAD and hash for key derivation; key exchange and signatures have separate parameters |
| TLS 1.2 | `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256`, `TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256` | Must have matching certificate and signature capability; use ephemeral key exchange per profile |

The list above is an example selection, not a list of every suite capable of meeting other policies.

Also check key-exchange groups, signature algorithms, key types, and certificates supported by the platform. Restricting cipher suites alone does not prove all other cryptographic parameters are appropriate.

A certificate with an RSA key can authenticate a handshake with appropriate ECDHE key exchange. Never conflate "RSA certificate" with "static RSA key exchange."

If forward secrecy is required, specify key-exchange modes meeting that goal, including resumed sessions. Allowing TLS 1.3 does not mean every PSK usage or early data mode shares identical security properties.

### 4.3. Validating configuration sets and negotiated outcomes

At configuration load time, verify:

- No out-of-policy versions or algorithms are enabled.
- At least one permitted combination is jointly supported by server and target clients.
- Certificates, private keys, signature algorithms, and libraries are compatible with that combination.
- Parameters unrecognized by the platform produce explicit errors.

During acceptance, verify actual handshakes. A file listing proper suites does not prove the proxy loaded that file, other instances use it, or an auxiliary listener no longer holds old configuration.

## 5. Verifying certificates, trust stores, and identities

### 5.1. Trustworthiness of the certificate chain

Clients must verify certificate chains against approved trust anchors for the connection hop. Verification must follow the platform's certificate validation mechanism and relevant policy, including validity periods, CA constraints, key usage, and other required conditions.

Servers must serve appropriate intermediates so expected clients can build the trust chain. Do not routinely ask servers to send root certificates; trust anchors are normally distributed separately to clients.

Trust bundles need owners and scopes. On internal workload hops, trusting a broader CA set than necessary can enlarge the scope of potentially accepted identities.

Never replace verification with a trust manager accepting every certificate. If using a private CA, distribute the right trust anchor and verify fully per policy.

Self-signed root CAs are a standard trust anchor model. Being self-signed does not itself determine whether a connection meets policy; clearly define trust provenance and usage scope.

### 5.2. Expected server identity

A CA-valid certificate must still match the target identity the client intends to reach.

- For DNS targets, use name verification per protocol and platform rules based on appropriate SANs.
- For IP targets, use matching IP-address SANs and verification; never infer a trusted name from reverse DNS.
- Never build custom wildcard matchers with naive string checks.
- Never skip identity verification merely because the certificate is unexpired or issued by an internal CA.

For example, a connection intended for `orders.internal.example` must reject a certificate valid only for `billing.internal.example`, even when both are issued by the same CA.

### 5.3. SNI and verified names

SNI helps the server select a configuration or certificate based on the name sent by the client during the handshake. It does not replace server-identity verification at the client.

Clarify:

- Expected target name used by the client for verification.
- Sent SNI and related routing policies.
- Behavior when SNI is unsupported or not among permitted endpoints.
- How default listeners are handled to avoid inadvertently serving another application.

If multiple hostnames pass through one load balancer, test each hostname and corresponding routing path. One successful handshake with the first hostname does not cover all virtual hosts.

### 5.4. Validity periods and revocation

Check start times, expiration times, and validity conditions per policy. System clocks must be synchronized with appropriate skew-detection thresholds.

Revocation must be specified separately:

- Which certificate types require revocation status checking?
- Which status sources are trusted?
- How stale may cached status data be?
- When status cannot be retrieved, is status treated as "unknown" or "not revoked"?
- Which behavior does unknown status trigger within accepted risk?

Do not assume a library has revocation checking enabled merely because it verifies certificate chains. Verify actual platform capability and configuration via testing.

Status caches fresh per contract can aid operations during dependency outages. Expired caches must never be silently treated as current evidence.

## 6. mTLS: from client certificate to access rights

mTLS adds certificate-based client authentication on the TLS channel. In the example, orders accepts connections on its internal listener only when clients present matching certificates.

Specify at least two steps:

1. **Client certificate verification:** trust chain, validity period, key usage, and policy conditions.
2. **Binding identity to permissions:** extract identifier from the specified field, map to a workload or principal, and apply corresponding access rights.

For example, a certificate with SAN URI `urn:service:edge-orders` can map to the orders proxy. Another valid certificate carrying identifier `urn:service:reporting` does not automatically gain access to proxy functions.

The specification must state the exact identifier field and interpretation rules. Never use an arbitrary display string for authorization if the certificate issuer does not guarantee the required binding.

### Mandatory and optional are two different contracts

A listener requiring mandatory mTLS must reject clients without certificates at the designed authentication stage. A mode that "requests if the client has one" does not satisfy the same contract.

For certificates with a valid trust chain yet unauthorized identity, rejection may occur in the TLS validator or subsequent access-control layer, depending on architecture. Acceptance criteria must identify the enforcement point and prove no protected resource is accessed beforehand.

mTLS does not replace business user permissions. If the proxy acts on behalf of multiple users, specify how the service receives and verifies user context after authenticating the proxy.

### Protecting forwarded identity information

If the edge sends a header describing the original client certificate:

- The edge must strip or replace externally supplied values.
- The backend trusts the header only on paths from authenticated, authorized edges.
- The backend must control direct access paths bypassing the edge.
- Format, integrity, and usage scope of forwarded info must have an explicit contract.

Merely naming a header "verified" does not create a trust boundary.

## 7. Lifecycle of certificates, private keys, and TLS configurations

### 7.1. Key issuance and storage

Requirements must specify where keys are generated, which components may use them, key exportability, and storage matching data classification.

Implementation principles include:

- Read or usage permissions for private keys sit at the minimum required scope.
- Application config uses managed references instead of embedding keys in repositories.
- Never log private keys, keystore passwords, or authentication secrets.
- Edit rights on trust bundles are strictly controlled since they can change trusted parties.
- Prior to activation, verify matching certificate and private key pairs plus the live process's ability to use them.

Key references can also reveal infrastructure details. Which identifiers appear in logs must be controlled, even when they are not key material.

### 7.2. Rotation as a validated configuration change

A reference change flow:

```text
Receive authorized certificate/key bundle
  -> validate format, keypair match, and chain
  -> validate identity, validity period, and cryptographic policy
  -> validate trust bundle and target clients
  -> stage new TLS configuration without serving yet
  -> test handshake
  -> activate via platform consistency mechanism
  -> confirm actual version across instances
  -> handle old connections/sessions per policy
```

Do not incrementally edit active certificate and key files in a way that lets a process read a mismatched pair. Use distribution and activation mechanisms supported by the platform capable of confirming the exact loaded bundle.

Changing trust anchors may require a controlled overlap phase: distribute new trust, switch certificates, confirm client compatibility, then remove old trust. Overlap phases must have bounded scope and duration to avoid retaining old trust indefinitely.

### 7.3. Timelines must be measurable

An illustrative operational contract for certificates with at least a 30-day lifetime:

- Begin renewal workflow when remaining lifetime is at most 14 days.
- Critical alert when remaining lifetime is at most 3 days without an active replacement.
- After the replacement bundle is approved and ready, all in-scope instances must use the new bundle for new handshakes within at most 15 minutes.
- Monitor endpoints every 60 seconds and alert within at most 120 seconds from when a check detects a violation.

These values fit only if certificate types, automation capabilities, and incident response times support them. Short-lived certificates require different thresholds; never copy fixed day counts across all types.

### 7.4. Recovery and emergency revocation

If a new bundle is invalid, the running version may be kept **only when that version remains valid and permitted for use**. Never revert to a revoked or expired certificate merely because it once worked.

Key-compromise scenarios require dedicated requirements for:

- Blocking new handshakes using affected identities or certificates.
- Revoking or replacing related authentication material and trust.
- Handling open connections.
- Invalidating or bounding resumed sessions if needed.
- Enforcement deadline across all instances and how completion is proven.

Rotating a certificate does not automatically close open connections. Session resumption can also continue using previously established state. Identity revocation deadlines must account for these mechanisms.

## 8. Session resumption and TLS 1.3 early data

Session resumption can lower handshake cost, yet binding sessions to current identity and policy must be evaluated.

Specifications must state:

- Session or ticket lifetime.
- Scope of instances and environments accepting tickets.
- How ticket keys are protected, rotated, and invalidated if used by the platform.
- Handling changes in trust, permissions, certificate revocation, and client identity.
- Key-exchange mode of resumed sessions if forward secrecy is required.

Never assume every session resumption re-runs all certificate checks like an initial handshake. Verify the chosen stack's behavior and add controls if revocation deadlines require tighter enforcement.

TLS 1.3 early data, often called 0-RTT, carries replay risk. The illustrative policy for the order service is **disabling early data** for business endpoints.

If another system permits early data, clearly specify which operations are replay-safe and within what scope anti-replay mechanisms hold. Multi-instance or multi-region deployments need separate evaluation. Never treat using TLS 1.3 as proof that an order-creation request executes only once.

## 9. Reference configuration specification model

The following YAML is a **requirements model**, not configuration syntax for a specific proxy or library. In implementation, map each field to real options and verify on the corresponding platform.

```yaml
profileId: orders-production-tls-v1

link:
  id: edge-to-orders
  serverDnsName: orders.internal.example
  port: 8443

transport:
  allowedProtocolVersions:
    - TLSv1.3
    - TLSv1.2
  allowPlaintextFallback: false
  earlyData: disabled

  tls13CipherSuites:
    - TLS_AES_128_GCM_SHA256
    - TLS_AES_256_GCM_SHA384

  tls12CipherSuites:
    - TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256
    - TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256

serverPolicy:
  credentialRef: credentials/orders/production/server-v8
  clientAuthentication: required
  clientTrustBundleRef: trust/orders/production/client-ca-v3
  allowedClientIdentities:
    - urn:service:edge-orders

clientPolicy:
  expectedServerDnsName: orders.internal.example
  verifyServerIdentity: true
  serverTrustBundleRef: trust/orders/production/server-ca-v4
  credentialRef: credentials/edge/production/client-v6
```

This profile requires additional checks:

- References must belong to the right service, environment, and permitted version.
- Candidates must not add new issuers or CAs to trusted sets without authority.
- Suite lists intersect with real client/server capabilities and certificate types.
- No override source removes identity verification requirements.
- Every change is validated on effective configuration after merging sources.
- Running bundles must trace back to profile versions and specific references.

If configuring certificates via a "latest" reference is allowed, specify how to ensure the used resource matches the validated resource. Immutable versions or equivalent activation guarantees help prevent content changing between check and use.

## 10. Java example: client verifying server

This example uses Java 17+ and standard libraries to perform a TLS handshake for a DNS target. It illustrates setting protocol versions, SNI, and HTTPS identity verification.

The passed `SSLContext` must already be initialized with a policy-compliant trust manager. If the connection hop requires a client certificate, the context must also include the corresponding key manager.

```java
import javax.net.ssl.SNIHostName;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.util.List;
import java.util.Objects;

public final class VerifiedTlsConnection {
    public static void verifyHandshake(
            SSLContext context,
            String expectedDnsName,
            int port) throws IOException {

        Objects.requireNonNull(context, "context");
        Objects.requireNonNull(expectedDnsName, "expectedDnsName");

        try (Socket tcp = new Socket()) {
            tcp.connect(
                    new InetSocketAddress(expectedDnsName, port),
                    2_000);

            try (SSLSocket tls = (SSLSocket) context
                    .getSocketFactory()
                    .createSocket(tcp, expectedDnsName, port, true)) {

                tls.setSoTimeout(3_000);

                SSLParameters parameters = tls.getSSLParameters();
                parameters.setProtocols(
                        new String[]{"TLSv1.3", "TLSv1.2"});
                parameters.setEndpointIdentificationAlgorithm("HTTPS");
                parameters.setServerNames(
                        List.of(new SNIHostName(expectedDnsName)));

                tls.setSSLParameters(parameters);
                tls.startHandshake();
            }
        }
    }
}
```

Constraints to read alongside the example:

1. `expectedDnsName` comes from an approved target. Proper TLS certificate checking does not replace target allowlists or SSRF controls.
2. `HTTPS` here selects the socket's endpoint identification algorithm; it does not itself send an HTTP request.
3. SNI helps the server pick a certificate; endpoint identification checks the received certificate against the expected target name.
4. The context must not use a verification-bypassing trust manager. The snippet shows no keystore contents or passwords.
5. Cipher suites, key groups, signature algorithms, and revocation policy are not configured in this snippet; complete them in the actual TLS profile.
6. Timeouts are examples for socket connect and read operations. They do not create an overall deadline covering DNS, the full handshake, and all processing layers.
7. The example targets DNS hostnames; do not copy this `SNIHostName` construction to handle arbitrary IP addresses.
8. If the platform does not support the chosen policy, detect this at initialization or pre-serving checks rather than silently relaxing policy.

Merely seeing `startHandshake()` succeed is insufficient to accept the whole TLS profile. Verify negotiated suites, actual trust, certificate state, mTLS enforcement, and post-handshake application behavior.

## 11. Illustrative requirements set and acceptance criteria

| ID | Requirement | Verifiable criteria |
| --- | --- | --- |
| SEC-TLS-01 | All in-scope hops must enforce their approved TLS profile | Hop catalog exists; real connection tests per hop and listener |
| SEC-TLS-02 | Permit only versions and algorithms in the profile | Probes outside the set are rejected; compliant probes negotiate permitted combinations |
| SEC-TLS-03 | Clients must verify certificate chains and server identities | Wrong-CA, expired, or wrong-name certs never yield accepted app connections |
| SEC-TLS-04 | Hop B requires mandatory client authentication | Clients without certs or with untrusted certs cannot access the protected listener |
| SEC-TLS-05 | Only permitted mTLS identities hold corresponding rights | Valid certs of other workloads are still denied before resource access |
| SEC-TLS-06 | TLS failures must not lead to plaintext fallback | Tests trigger handshake failure and confirm no HTTP retry attempt occurs |
| SEC-TLS-07 | Key/certificate bundles must be validated before activation | Mismatched keypairs, wrong identities, or invalid bundles are rejected; active config is not partially updated |
| SEC-TLS-08 | Approved bundles must apply to new handshakes within 15 minutes | Evidence across all in-scope instances shows new version and certificate |
| SEC-TLS-09 | Early data is disabled for order endpoints | Attempts sending early data execute no business actions via that path |
| SEC-TLS-10 | Expiration status and TLS violations must be monitored | Scheduled probes, alerts, and tests meet chosen timing milestones |
| SEC-TLS-11 | Revocation and session resumption must obey committed deadlines | Test new handshakes, open connections, and resumed sessions |
| SEC-TLS-12 | Logs and evidence must not expose secret material | Inspect error outputs, deploy logs, and artifacts for absence of private keys or keystore passwords |

SEC-TLS-11 needs a concrete number matching the specific risk model. For instance, a service may commit to blocking new access by a revoked identity within 60 seconds of receiving a trusted revocation event. Design must then show how to meet that deadline across instances, connection pools, and session caches. If architecture cannot yet meet it, the requirement is not complete.

### Given/When/Then criteria for identity mismatch

```text
Given:
  The proxy expects to connect to orders.internal.example.
  The trust bundle holds the approved CA.
  A test server presents a valid cert issued by that CA,
  but its SAN contains only billing.internal.example.

When:
  The proxy initiates a connection to the orders target under the TLS profile.

Then:
  The connection is rejected due to identity mismatch.
  No business request is sent on that channel.
  No retry occurs over HTTP or verification-bypass mode.
  The error event carries code and hop identifier, with no secrets.
```

These criteria catch the "trusts right CA yet fails to check right server" flaw.

## 12. TLS test matrix

| Scenario | Expectation | Evidence to collect |
| --- | --- | --- |
| Both sides share permitted combinations and valid cert | Handshake succeeds | Version, suite, target identity, and check results |
| Client supports only a prohibited version | Handshake rejected | Probe outcome with forced protocol version |
| Client proposes only suites outside the profile | Prohibited suites cannot be negotiated | Probe outcome and actual suite list |
| Cert issued by an untrusted CA | Client rejects | Verification error; no fallback |
| Cert from right CA yet wrong SAN | Client rejects identity | Target name check error |
| Not-yet-valid or expired cert | Connection not accepted | Test with controlled time and suitable clock |
| Server omits required intermediate | Failure detected across target clients | Client results not relying on out-of-contract caches or extra fetch sources |
| Client omits cert on mandatory mTLS hop | Cannot access service | Failure at specified authentication point |
| Client has valid cert yet unauthorized identity | No corresponding permissions | Access-control result and audit |
| Client self-sends identity header matching edge header | Principal cannot be spoofed | Value stripped or not trusted by backend |
| SNI differs from configured endpoint | Correct listener policy and identity check applied | Handshake result and check of routed application |
| Cert and private key mismatch | Activation rejected | Active TLS config stays consistent |
| Trust bundle changed or old CA removed | Proper transition period enforced | Compatibility test and test that old CA is no longer allowed |
| Identity revoked after connection established | Meets committed access-restriction deadline | Tests on connection pools, open connections, and resumed sessions |
| Revocation status endpoint intermittent | Proper unknown-status/cache policy applied | Data age, accept or reject decision |
| New bundle deployed across multiple instances | No instance serves stale bundle past deadline | Probes per instance, network path, and relevant SNI |
| Early data contains order creation | Not executed via early data under this profile | Handshake inspection and zero business side effects |
| Client encounters TLS failure | Does not reconnect over HTTP | Network observation or test mock endpoint |
| Invalid config contains sensitive reference | No out-of-policy data disclosure | Inspect logs, messages, and artifacts |

A single successful connection probe usually proves only that one combination negotiated. It does not prove all out-of-policy versions or suites are disabled. Thus negative tests with properly forced parameters are needed.

Test both servers and clients. A tightly configured listener can still be called by a client skipping certificate verification; a policy-compliant client can still encounter a different TLS path managed by a proxy or service mesh.

Before testing, define expectations for intermediate caching, chain-building fetch sources, and the trust store used. If the test environment accidentally holds extra CAs or intermediates, results may not represent real clients.

## 13. Evidence, observability, and recovery

### 13.1. Deployment evidence

A useful evidence bundle links:

- In-scope application and TLS library versions.
- TLS profile and effective configuration version.
- Trust bundle version and certificate bundle.
- Tested endpoints, listeners, SNIs, and instances.
- Results of positive, negative, mTLS, and rotation tests.
- Active exceptions with accountable owners.

Public certificate fingerprints can be used to reconcile which bundle is being served. Fingerprints prove observation of a specific certificate; they do not by themselves prove trust, identity, validity, or access rights.

### 13.2. Logs and metrics

Permitted data such as categorized error codes, hop IDs, policy version, TLS version, and negotiated suite may be logged. Never log private keys, keystore passwords, business tokens, or full session data.

Subject names, SANs, and internal hostnames can be sensitive organizational information. Select log fields based on access rights and investigative needs while bounding metric label cardinality.

Minimum observability should answer:

- How many handshakes failed and under which cause categories?
- Are any endpoints or instances serving nearly expired certificates?
- Are any TLS configs off the approved version?
- Did rotation complete within deadline?
- Are error rates concentrated on a specific client version or network path?

### 13.3. Behavior on failure

When required TLS material is invalid at startup, never mark protected listeners ready. Processes may exit or wait for valid config per design, but must never open a plaintext listener.

When updates fail, retain the old config only if it still satisfies current policy. For expired certificates or revoked keys, workflows must prioritize restricting affected functions per specified requirements.

HTTP-to-HTTPS redirects can assist a web access flow, yet the initial HTTP request may already have traveled in plaintext. HSTS helps with supporting clients meeting its applicability conditions; service-to-service hops need dedicated client TLS policies.

## 14. Traceability in the development lifecycle

| Risk | Requirement | Enforcing component | Verification |
| --- | --- | --- | --- |
| R-TLS-01: server impersonation | SEC-TLS-03 | TLS client, trust bundle, and identity verification | Both wrong-CA and right-CA/wrong-SAN certs rejected |
| R-TLS-02: workload impersonation | SEC-TLS-04, SEC-TLS-05 | mTLS listener and principal mapping layer | Missing certs and other-workload certs denied access |
| R-TLS-03: plaintext on post-proxy hop | SEC-TLS-01, SEC-TLS-06 | Proxy outbound connections and listener policy | Per-hop checks, zero HTTP fallback |
| R-TLS-04: continued use of revoked identity | SEC-TLS-11 | Trust/revocation, sessions, and connection pools | Revocation tests meet deadline across connection types |
| R-TLS-05: inconsistent config rollout | SEC-TLS-07, SEC-TLS-08 | TLS bundle distribution and activation | No partial updates; probes confirm every instance |

In design, define trust boundaries and TLS profiles for each hop. In implementation, map requirements onto real libraries, proxies, meshes, or drivers. Prior to release, collect effective configuration evidence and handshake results. In operations, monitor drift, certificate lifetimes, revocation events, and recovery capability.

When changing library or platform versions, re-verify behaviors that may shift: default protocols, algorithm lists, trust loading, identity verification rules, and session handling. Never rely on one previously valid config to assume every upgrade preserves identical behavior.

An adequate TLS specification lets implementers know exactly what to configure, testers know when connections must fail, and operators know how to handle key lifecycles. Linking risks, requirements, enforcement points, and evidence makes transport protection a verifiable part of security design.
