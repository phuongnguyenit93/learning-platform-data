# TLS handshake failures and invalid certificates

A TLS connection is established only when both peers agree on a protocol version and cryptographic algorithms, complete key exchange, and authenticate peer identity under trust policies. Consequently, a service can still work at the TCP layer while requests fail right inside the TLS handshake: the server presents an expired certificate, hostname mismatch occurs, the chain omits an intermediate CA, the client does not trust the issuing CA, a client certificate is invalid in mTLS, or both peers share no common cipher/protocol suite.

In reliability testing, TLS handshakes are not merely a security detail. They are a readiness prerequisite for every new request, outbound dependency connections, startups, failovers, and certificate rotations. A single certificate error can block all new traffic to a node; a misconfiguration on one node can cause intermittent load balancer failures; unreachable OCSP/CRL responders can slow or fail handshakes depending on validation policy. Tests that only ping TCP or hit non-TLS health endpoints can completely miss these failures.

This lesson covers reading handshakes, classifying root causes, designing certificate and mTLS tests, observing errors in Java, controlled simulation, testing certificate rotation, and proving recovery against SLIs/SLOs and RTO/RPO. The goal is to catch authentication errors early, preserve fail-closed behavior, and prove applications recover without disabling certificate verification.

## 1. What does a TLS handshake handle?

TLS (Transport Layer Security) establishes an encrypted and authenticated channel between two peers. In standard HTTPS, the client initiates the handshake and the server proves its identity using a server certificate. In mutual TLS (mTLS), the server also requires the client to prove its identity using a client certificate.

A successful handshake typically requires:
- Both peers share a compatible TLS version.
- Both peers select a compatible cipher suite and key exchange parameters.
- Signature algorithms and key groups are supported.
- The server supplies its certificate and sufficient chain data for the client to build a trust path.
- The client verifies the chain, validity period, usage purpose, and host identity.
- If mTLS is enabled, the server verifies the client certificate against its own trust policy.
- Handshake completion messages verify integrity and establish session keys.

TLS 1.2 and TLS 1.3 differ in message sequence, encryption scope, and negotiation mechanics. Do not assume all records or alerts appear in the same order. In TLS 1.3, most of the handshake after ServerHello is encrypted; TLS 1.2 exchanges certain messages differently. When analyzing traces, identify the negotiated version rather than matching against a single generic diagram.

Conceptual diagram:

~~~text
Client                                      Server
  | -------- TCP connect ------------------> |
  | -------- ClientHello ------------------> |
  | <------- ServerHello ------------------- |
  | <------- Certificate / proof ----------- |
  |         (server authentication)          |
  | -------- validate chain + hostname       |
  | <------- Finished ----------------------- |
  | -------- Finished (if needed) ---------- |
  | ======== TLS application data ========== |
~~~

This simplified diagram illustrates roles, not a byte-for-byte trace for every TLS version. With mTLS, the server requests a client certificate and the client sends its certificate/proof according to version and configuration.

## 2. Separating TCP connect, TLS handshake, and business requests

These three stages produce independent outcomes:

| Stage | What is verified | Example failures |
|---|---|---|
| TCP connect | Can open a socket to IP/port | Connection refused, timeout, route failure |
| TLS handshake | Can negotiate and authenticate the channel | Certificate expired, unknown CA, protocol mismatch |
| Application request | Application processes request post-TLS | HTTP 401/500, business validation, dependency error |

TCP connect success does not prove TLS succeeds. Conversely, TLS handshake success does not prove the application is ready for business traffic. Health checks verifying only TCP or the local process can report healthy while every new HTTPS request fails.

Design layered probes:
1. TCP probes confirm the listener accepts connections.
2. TLS probes complete handshakes and verify certificate chains and hostnames just like real clients.
3. Application probes send meaningful requests and validate response contracts.
4. Dependency probes verify critical outbound TLS connections.

Never use flags that bypass certificate verification—such as insecure curl options, trust-all TrustManagers, or disabling hostname verification—to turn TLS failures into passes. Those bypasses strip out the exact condition under test and mask production defects.

## 3. How clients verify server certificates

Leaf certificates typically contain the server's public key and identity. Certificates are signed by a CA; one or more intermediate CAs link the leaf up to a trust anchor trusted by the client.

Clients typically check:
- **Path building:** can a signature chain be built from the leaf to a valid trust anchor?
- **Signature:** can each certificate's signature be verified using its issuer's public key?
- **Validity:** does the current time fall between Not Before and Not After?
- **Hostname:** does the certificate's SAN match the hostname requested by the client?
- **Key usage:** is the key permitted for the required cryptographic operation?
- **Extended key usage:** does the certificate carry serverAuth or clientAuth as needed?
- **Basic constraints and policy:** do CAs/intermediates hold issuance authority matching path constraints and policies?
- **Revocation:** is the certificate revoked per the client's CRL/OCSP policy?
- **Algorithm policy:** are algorithms, key lengths, and signatures allowed by the runtime?

A certificate with a valid signature can still be rejected if expired, matching the wrong hostname, lacking proper EKU, or missing a chain to a trust anchor. Read the full cause rather than stopping at "certificate invalid."

## 4. Expiration and not-yet-valid timestamps

Every X.509 certificate carries Not Before and Not After timestamps. Clients compare these bounds against the system clock during verification.

Two common errors:
- **Expired:** current time is past Not After.
- **Not yet valid:** current time is earlier than Not Before.

Causes can include:
- Certificate rotation failed to run or renewal failed.
- Stale secrets/certificates remain mounted in some pods.
- A node failed to reload its keystore after renewal.
- System clocks drifted due to broken NTP/time synchronization.
- Certificates were issued with a future Not Before and rolled out prematurely.
- Client or server clock skew exceeds configured tolerance.

Verify UTC time across clients, servers, containers, and certificate issuers. Never widen clock tolerance to mask clock sync failures. In tests, use short-lived fixture certificates and controlled timestamps; never wait for production certificates to expire to test alerts.

## 5. Hostname mismatch and Subject Alternative Name

Hostname verification validates the identity of the server the client intends to reach. Modern clients rely on Subject Alternative Name (SAN) entries containing matching DNS names or IP addresses. Do not rely on Common Name (CN) as a general fallback.

Examples:
- Client calls `api.test.example`; certificate has SAN `api.test.example`: valid.
- Client calls `api.test.example`; certificate only has SAN `gateway.test.example`: invalid.
- Client connects by IP; certificate only has DNS SANs: usually invalid without a matching IP SAN.
- Client calls an internal service alias while the certificate only lists a public hostname: clarify which hostname represents valid identity.

This error frequently surfaces after DNS, ingress, service discovery, reverse proxy, or load balancer changes. Tests must use the exact hostname configured by application clients rather than hitting backend IPs directly.

SNI (Server Name Indication) lets clients transmit the target hostname inside ClientHello so servers pick the right certificate when multiple hostnames share a listener. Missing or wrong SNI can make the server return a default certificate, failing handshake verification due to SAN mismatch. Test both SNI and hostname verification, as they are related yet distinct functions.

## 6. Incomplete chains, untrusted CAs, and malformed certificates

Common chain errors:
- Server sends only the leaf certificate, omitting required intermediate CAs.
- An intermediate expired or was replaced by an incompatible version.
- Leaf was signed by a CA missing from the client's truststore.
- Intermediate lacks proper Basic Constraints or violates path length constraints.
- Signature fails verification or the certificate file is corrupted.
- One node's truststore differs from peer nodes.
- Applications retain an old truststore after CA replacement.

Servers normally must send the leaf plus required intermediates; trust anchors belong in the client's truststore. Do not assume every client fetches intermediates via AIA or can reach the Internet to download them. Inspect the actual chain presented by the server during handshakes.

When rotating CAs, use a planned overlap window:
1. Add the new CA to client truststores while still trusting the old CA.
2. Verify all client instances picked up the updated truststore.
3. Roll out server certificate chains signed by the new CA.
4. Test handshakes across every node and zone.
5. Remove the old CA only after zero valid servers/clients depend on it.

Dropping the old CA prematurely strands un-migrated clients. Keeping the old CA indefinitely leaves trust boundaries wider than intended. Document the owner, timeline, and exit criteria for the overlap window.

## 7. Key Usage, Extended Key Usage, and algorithms

A certificate may have a valid chain yet still violate intended usage. For TLS servers, clients typically expect EKU `serverAuth`; for mTLS, servers typically require `clientAuth`. Key Usage, EKU, Basic Constraints, and policies must match the certificate's role.

Examples:
- Client certificate carries `serverAuth` without `clientAuth`.
- Leaf certificate accidentally issued with `CA:TRUE`.
- Key Usage disallows the required signature operation.
- Weak key size or signature algorithm blocked by runtime/security policy.
- Certificate uses algorithms disabled in a newer JDK or crypto policy update.

Upgrading runtimes can tighten security policies even when certificate files remain untouched. Run regression tests on the exact JDK, TLS provider, security configuration, and container image slated for release.

Do not merely assert that a certificate parser loads the file. Perform real handshakes using target client and server runtimes.

## 8. mTLS: invalid client certificates

In mTLS, the server requires the client to present a certificate for identity verification. Failures can originate on either side:
- Client lacks the matching private key or cannot locate a valid certificate.
- Client sends an expired certificate, wrong chain, or wrong EKU.
- Server does not trust the CA issuing the client certificate.
- Server demands a certificate, yet the client sends none.
- Certificate selection picks the wrong alias when a keystore holds multiple key entries.
- Server truststore was not updated after rotating the client CA.
- Certificate rotation updated only a subset of workers or pods.

Distinguish **keystore** and **truststore**:
- Client keystores typically hold the private key and certificate chain presented by the client.
- Server truststores hold CAs or trust anchors used to verify client certificates.
- For regular outbound TLS, clients also need a truststore to verify server certificates.

Never leak private keys in logs, artifacts, or test reports. Use dedicated test certificate/key fixtures with restricted read permissions and delete them afterward. Never copy production private keys into test environments.

## 9. SNI, ALPN, TLS version, and cipher mismatches

Not all handshake failures stem from certificates. Negotiation failures include:
- Client enables only TLS versions unsupported by the server.
- No common cipher suite exists.
- No compatible key exchange group or signature algorithm exists.
- Server picks the wrong certificate due to SNI.
- ALPN finds no shared protocol—for instance, the client requires `h2` while the server only accepts another protocol.
- A proxy or TLS terminator has different settings from the backend teams believe they are testing.

Observed alerts can include `protocol_version`, `handshake_failure`, `no_application_protocol`, `unknown_ca`, `certificate_expired`, `bad_certificate`, or `certificate_required`. Exact alerts and exceptions vary by TLS version, failure point, runtime, and how peers close sockets. Do not infer a single root cause from one alert alone.

When debugging, record:
- Actual client and server TLS versions.
- Negotiated cipher suite and ALPN if the handshake completes.
- SNI/hostname sent by the client.
- Leaf certificate fingerprint/serial and SAN returned by the server.
- Chain issuer/subject and validity bounds.
- Runtime/provider and security configuration.
- Specific peer/endpoint/node encountering the error.

Never log private keys, session secrets, or sensitive data. TLS debug logs can expose sensitive metadata; enable them only briefly in isolated environments, restrict access, and purge them per retention policies.

## 10. OCSP, CRL, and revocation checking

Certificate revocation is an independent check from validity periods. A CA can revoke a certificate prior to Not After—for example, after key compromise or mis-issuance.

Common mechanisms:
- **CRL:** list of revoked certificates published by a CA.
- **OCSP:** client queries a responder for a certificate's revocation status.
- **OCSP stapling:** server attaches a signed OCSP response, reducing direct responder queries by clients in certain configurations.

Revocation checks can impact availability if clients must reach a responder while DNS/network/proxies are unavailable. Behavior when responders are unreachable depends on policy: soft-fail may allow traffic in some setups; hard-fail rejects handshakes. Do not assume all runtimes enforce identical defaults.

Scenarios to define clearly:
- Revoked certificate.
- OCSP responder unreachable or timing out.
- Stale or undownloadable CRL.
- Expired or invalid OCSP response.
- Missing, stale, or mismatched stapling.
- Clients serving cached stale status.

Set explicit security policies and test against actual runtime behavior. Never disable revocation checks just to pass tests. When testing responder outages, verify handshake behavior adheres to policy, latency remains bounded, and alerts are clear.

## 11. Proxies, load balancers, and TLS termination

A connection path can span multiple TLS hops:

~~~text
Application Client
   | TLS leg A
   v
Ingress / Load Balancer
   | TLS leg B (if re-encrypted)
   v
Backend Service
~~~

If TLS terminates at ingress, clients verify the ingress certificate; backends may use separate TLS or plain TCP depending on design. With re-encryption, test both legs. A valid certificate at ingress does not prove backend certificates are valid.

Common sources of drift:
- One load balancer node still serves an old certificate.
- One availability zone returns a different chain.
- SNI routing falls back to a default virtual host.
- A TLS inspection proxy swaps certificates with an internal CA untrusted by clients.
- Backend certificate rotation falls out of sync with proxy truststores.
- Load balancer health checks do not validate certificates like real traffic.

Test over the application's exact network path and probe every node/zone. Where possible, record certificate fingerprints per endpoint to catch node drift. Never assume one successful handshake on one node represents the entire fleet.

## 12. TLS errors in Java: reading exceptions and configuration

Java JSSE commonly reports exceptions such as:
- `SSLHandshakeException`: handshake failed to complete; inspect cause and peer alerts for details.
- `CertificateExpiredException`: certificate has expired.
- `CertificateNotYetValidException`: certificate is not yet valid.
- `CertificateException`: certificate verification or parsing failure.
- `SSLPeerUnverifiedException`: peer identity could not be verified as required.
- `UnknownHostException`: DNS error before the TLS handshake begins.
- `SocketTimeoutException`: timeout during connect or read; identify which stage timed out.

Not every certificate failure throws the exact same exception class across all JDKs/providers. Some client libraries wrap exceptions in `CompletionException`, `IOException`, or custom wrappers. Log the full cause chain, exception types, and endpoint; never log secrets.

Example error handling without bypassing verification:

~~~java
try {
    HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

    // Process response only after TLS handshake completes.
    verifyBusinessResponse(response);
} catch (SSLHandshakeException ex) {
    logTlsFailure(endpoint, rootCauseType(ex), correlationId);
    throw new DependencyTlsUnavailableException(
        "TLS handshake to dependency failed", ex);
}
~~~

`client`, `request`, `verifyBusinessResponse`, `logTlsFailure`, and the business exception are illustrative components. Do not turn certificate failures into unbounded retries. Retries make sense only when recovery is expected, with backoff/jitter and budgets; static certificate misconfigurations will not heal after a retry.

## 13. Verifying certificates and chains before deployment

Certificate artifact checklist:
1. Inspect subject, issuer, serial, fingerprint, SAN, and validity.
2. Confirm leaf is signed by the right intermediate.
3. Verify the full chain the server will send.
4. Check Key Usage, EKU, and Basic Constraints.
5. Verify signature algorithm, key size, and runtime policy compliance.
6. Verify SAN matches real DNS names/IPs.
7. Verify truststores across all relevant client/server instances.
8. Confirm private key matches the leaf's public key.
9. Check file/secret permissions and mount timing.
10. Execute handshakes with the target runtime, not just certificate parsing.

Tools such as `keytool` and `openssl` help inspect certificates, chains, and handshakes. Examples:
- **keytool -printcert -file server-cert.pem** to inspect certificate details.
- **keytool -list -v -keystore truststore.p12 -storetype PKCS12** to inspect a truststore.
- **openssl x509 -in server-cert.pem -noout -subject -issuer -dates -ext subjectAltName** to read leaf attributes.
- **openssl s_client -connect host:443 -servername host -showcerts -verify_return_error** to test handshakes and chains from a specific network point.

Exact syntax and output depend on OpenSSL/JDK versions. Never pass keystore passwords on the command line or expose them in shell history; use proper secret injection. Run checks from the right network segment with the right SNI. Passing an OpenSSL check does not replace Java runtime tests if production clients use different truststores/providers.

## 14. Designing safe TLS fixtures for testing

Use a dedicated test CA and disposable certificates in isolated environments. A fixture set should include:
- Test root CA and intermediate CA.
- Valid server certificate for the test hostname.
- Expired certificate and not-yet-valid certificate.
- Certificate with mismatched SAN.
- Leaf signed by an untrusted CA.
- Chain missing an intermediate.
- Certificate with wrong EKU/Key Usage.
- Revoked certificate with matching OCSP/CRL test data if testing revocation.
- Valid, expired, wrong-CA, and missing client certificates for mTLS.

Never use genuinely expired certificates or production private keys for negative tests. Generate certificate fixtures in test pipelines or dedicated secret stores; assign deterministic validity dates and log fingerprints to confirm the right fixture was active.

A local test server can load fixture keystores with fixed hostname/SNI bindings. Test clients use a dedicated truststore representing trust policy. Change only one attribute per negative scenario; combining a broken chain, wrong SAN, and expired cert simultaneously obscures the root cause.

Example verification steps:
1. Start the TLS test server with a valid certificate.
2. Call it from a Java client using the test truststore and standard hostname verification.
3. Confirm the baseline handshake succeeds.
4. Swap the server to an expired certificate or untrusted CA.
5. Call again with the same client and confirm the handshake fails with the expected error class.
6. Restore the valid certificate.
7. Send a new request and confirm recovery.
8. Inspect logs/metrics to ensure no keys or tokens leaked.

## 15. Java: building an SSLContext with a specific truststore

In Java, an `SSLContext` can be initialized from a dedicated `KeyStore` to test trust policies. The example below illustrates verifying a server using a test truststore; it does not install a trust-all manager or disable hostname verification.

~~~java
KeyStore trustStore = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(trustStorePath)) {
    trustStore.load(in, trustStorePassword);
}

TrustManagerFactory tmf = TrustManagerFactory.getInstance(
    TrustManagerFactory.getDefaultAlgorithm());
tmf.init(trustStore);

SSLContext sslContext = SSLContext.getInstance("TLS");
sslContext.init(null, tmf.getTrustManagers(), new SecureRandom());

HttpClient client = HttpClient.newBuilder()
    .sslContext(sslContext)
    .connectTimeout(Duration.ofSeconds(3))
    .build();
~~~

This snippet assumes path/password variables are securely supplied and imports are present. Never hardcode passwords in source code or logs. `HttpClient` hostname verification must remain enabled; never set properties disabling endpoint identification just to make tests pass.

For mTLS, initialize a `KeyManagerFactory` from a client keystore containing the private key and certificate chain; pass both key managers and trust managers into `SSLContext`. Use dedicated test aliases/key material. Verify the server demands client certificates and validates CA, EKU, and validity.

## 16. Testing mTLS and certificate alias selection

When a keystore holds multiple key entries, clients may select an alias that fails server requirements. Test:
- Keystore with a single valid client identity.
- Keystore with multiple aliases carrying different CAs/EKUs.
- Expired certificate ordered ahead of a valid certificate during alias selection.
- Private key mismatched with its certificate.
- Server changing its acceptable CA list.
- Client lacking any matching certificate.
- Client certificate rotation while connection pools retain old connections.

Verify via server-side logs/metrics showing certificate subject or fingerprint rather than trusting client-side connect success alone. Avoid logging full distinguished names if they contain sensitive identifiers; prefer fingerprints or test aliases.

## 17. Zero-downtime certificate rotation

Certificate rotation replaces certificates or keys before current ones expire. Safe rotation coordinates server leaves, intermediate chains, client truststores, secret distribution, process reloads, and connection pools.

A standard workflow includes:
1. Issue the new certificate and check SAN, EKU, validity, chain, and key pair.
2. Update client truststores to trust the new CA while the old CA remains valid if needed.
3. Distribute new secrets/certificates to all instances.
4. Verify the fingerprint and serial actively served by each instance.
5. Reload TLS contexts or execute rolling restarts per application design.
6. Run handshake probes across representative network paths.
7. Shift traffic or complete the rollout.
8. Monitor handshake errors, request errors, and certificate expiry.
9. Remove old CAs/certificates only after zero valid clients/servers depend on them.

Verify whether applications genuinely support hot-reloading certificates or load keystores only at startup. Without hot reload, updating files on disk will not take effect automatically. Existing connection pools and TLS sessions may keep working while new connections fail; tests must open fresh connections to verify handshakes post-rotation.

Test rollback: if the new certificate has wrong SAN/chain attributes, procedures must restore a valid certificate within the recovery window. Rollback must never downgrade to unencrypted HTTP or disable certificate verification.

## 18. Injecting certificate faults at the right layer

Toxiproxy or similar TCP proxies can inject latency, timeouts, or resets on the wire, but they cannot alter certificate contents in TLS pass-through mode. Therefore, never claim a TCP proxy simulated expired certificates, hostname mismatches, or unknown CAs.

Match stimuli to layers:
- **Expired/not-yet-valid certificate:** configure the test server with leaf fixtures carrying matching validity dates.
- **Hostname mismatch:** server presents a certificate whose SAN differs from the client's requested hostname.
- **Unknown CA:** present a certificate signed by a test CA absent from the client's truststore.
- **Missing intermediate:** configure the server to send a chain omitting intermediates.
- **Revoked certificate:** configure CA/OCSP/CRL fixtures to return revoked status.
- **Invalid mTLS client certificate:** test server demands client certs against a test truststore while the client sends invalid fixtures.
- **Handshake latency/reset:** use proxies or network fault tools to delay or reset TCP streams.
- **Protocol/cipher mismatch:** configure client and test server with disjoint versions/ciphers.

Isolate certificate faults from network faults in initial tests to confirm root causes. Combine them only after individual behaviors are clear—for instance, pairing a slow OCSP responder with handshake load or rotation under connection churn.

## 19. Expired certificate test scenario

Objective: prove clients reject expired certificates, emit diagnosable errors, and recover once the server switches to a valid certificate.

Design:
1. Start the TLS test server with a valid certificate.
2. Call via the proper hostname and confirm baseline handshakes.
3. Record leaf fingerprint, serial, SAN, and expiry.
4. Swap the server certificate to an expired fixture without changing truststores or hostnames.
5. Open new connections from a production-equivalent client.
6. Confirm handshakes are rejected and classified as certificate validity failures.
7. Verify business requests are never transmitted over unauthenticated channels.
8. Restore a valid certificate and reload/restart the server per production mechanics.
9. Open new connections and verify handshakes and synthetic transactions succeed.
10. Measure detection-to-recovery time and check expiry alerts.

Pass criteria:
- Baseline handshakes succeed.
- Expired certificates are rejected with zero trust bypasses.
- Errors correlate cleanly to endpoint/node and certificate fingerprint.
- Retries stay bounded without triggering retry storms.
- After deploying the valid certificate, new connections recover within objectives.
- No requests or transactions record corrupted states.

## 20. Hostname mismatch and wrong SNI scenario

Objective: detect identity errors when endpoints are reached via DNS aliases, ingress, or load balancers.

Design:
1. Client calls hostname A; server fixture initially returns SAN A.
2. Confirm handshake succeeds.
3. Reconfigure server to return only SAN B, or send wrong SNI to trigger a default certificate.
4. Call hostname A again.
5. Confirm hostname verification fails.
6. Verify logs capture hostname/SNI and certificate fingerprint without leaking sensitive data.
7. Restore virtual host/SNI mapping and SAN A certificate.
8. Open new connections and confirm recovery.

Also test IP-based calls, wildcard SANs at domain depth boundaries, internal aliases, and multiple virtual hosts on one listener. Do not assume wildcards match arbitrary subdomain levels; verify against the exact hostname matching rules of the target runtime/client.

## 21. CA rotation and truststore overlap scenario

Objective: transition from an old CA to a new CA without breaking connections across rolling client/server versions.

Matrix:
| Client truststore | Server leaf issuer | Expected outcome |
|---|---|---|
| Old CA only | Old CA | Success |
| Old CA + New CA | Old CA | Success |
| Old CA + New CA | New CA | Success |
| New CA only | New CA | Success |
| New CA only | Old CA | Intentional failure |
| Old CA only | New CA | Intentional failure |

Execute the matrix across every client and server version that can coexist during rollout. Record truststore versions, CA fingerprints, and server certificate fingerprints. Drop the old CA only after confirming the entire fleet migrated to the new chain and the rollback window closed.

## 22. mTLS client certificate rotation scenario

Objective: rotate client identities without causing outages on outbound connections requiring mTLS.

Design:
1. Test server trusts the old client CA and the client uses a valid old certificate.
2. Add the new client CA to the server truststore during the overlap window.
3. Issue a new client certificate with `clientAuth` EKU and a valid chain.
4. Update keystores/secrets on a canary group of clients.
5. Open new connections and verify the server logs the new fingerprint.
6. Expand rollout while tracking handshake errors and request success.
7. Once all clients migrated, remove the old CA per schedule.
8. Verify old client certificates are rejected after trust revocation.

Check cases where new keystores are mounted on disk without process reload, alias selection picks wrong entries, clients omit chain intermediates, or server truststores fall out of sync. For connection pools, distinguish existing live connections from new connections that must perform handshakes.

## 23. Unavailable OCSP/CRL responder scenario

Objective: understand the availability impact of revocation checking under configured policies.

Design:
1. Use a certificate fixture pointing to an OCSP/CRL endpoint within the test environment.
2. Confirm good status and baseline handshakes.
3. Make the responder time out or become unreachable from the client network.
4. Open fresh TLS connections rather than merely reusing existing sessions/connections.
5. Record handshake duration, responder errors, and accept/reject decisions.
6. Confirm outcomes match documented soft-fail or hard-fail policies.
7. Restore the responder and verify clients fetch fresh status.
8. Inspect caches/TTLs to confirm stale results do not outlive policy bounds.

Never use responder outage tests as an excuse to disable revocation checking. Under a hard-fail policy, failing handshakes may be expected behavior; what must be evaluated are alerting, blast radius, retry budgets, and recovery.

## 24. Testing handshakes under high load and long duration

Handshakes consume CPU for asymmetric cryptography, certificate path validation, OCSP/CRL lookups, and key exchange. When connection churn spikes, TLS handshakes can become a bottleneck even while keep-alive requests stay fast.

Monitor:
- Handshake attempts and success rates.
- Handshake failures by reason, endpoint, node, and TLS version.
- p50/p95/p99 handshake latency.
- Client/server CPU, memory, threads, and sockets.
- Connection pool active/idle/pending counts and connection creation rate.
- TLS session resumption hit/miss rates if exposed by the runtime.
- OCSP/CRL lookup latency and cache behavior.
- Certificate expiry lead time and renewal status.
- Request error rates and dependency availability.

Run connection-reuse baselines separately from connection-churn scenarios, as their TLS costs differ sharply. In soak tests, watch time-based expiry alerts, truststore reloads, memory/resource leaks, and single-node anomalies.

Never deliberately overload production endpoints. Use isolated staging/canary scopes with bounded concurrency, duration, request rates, and abort thresholds.

## 25. Failover, node drift, and blast radius

In a cluster, individual nodes may serve different certificates or truststores. One node with a broken chain causes intermittent errors depending on load balancing; client retries may mask the issue on some requests while leaving drift unresolved.

Scenarios:
- Collect fingerprint/serial/issuer/SAN from each node or zone.
- Send direct handshake probes to each backend in test environments.
- Send probes through load balancers using production-equivalent hostnames/SNI.
- Flag nodes serving certificates or truststores differing from baseline.
- Fail over to standby nodes/zones.
- Confirm standby nodes carry compatible chains and policies.
- Post-recovery, confirm traffic is not routed back to broken nodes.

Do not assert solely on load balancer health. Verify fresh handshakes against every backend and end-to-end application journeys. Set abort thresholds if certificate failures exceed acceptable blast radius.

## 26. Retries, circuit breakers, and business state

Handshake failures normally happen before HTTP data is sent, yet client libraries may blur whether an error occurred before or after writing data during connection resets. Never assume every TLS/network error is safe for infinite retries.

Recommended policies:
- Expired certificates, hostname mismatches, unknown CAs, and wrong EKUs are usually configuration/security defects; rapid retries cannot fix them.
- OCSP responder timeouts or network resets may be transient; retries require backoff, jitter, deadlines, and budgets.
- Circuit breakers should isolate failing dependencies without converting certificate validation failures into unauthenticated fallbacks.
- Fallbacks must enforce equivalent security and identity verification; never fall back to plain HTTP or unverified endpoints.
- For mutating requests, use idempotency keys or reconciliation if clients are unsure whether requests arrived prior to socket failure.

After faults, reconcile request counts, transaction IDs, duplicates, missing records, and unknown outcomes. Pure handshake failures prior to application data rarely create peer side effects, yet failures can happen on reconnects following earlier transactions; verify exact request boundaries.

## 27. SLIs/SLOs, RTO, and RPO for TLS dependencies

Define SLIs from observable behavior:
- TLS handshake success ratio on new connections.
- p95/p99 TLS handshake latency.
- Ratio of requests failing due to certificates/handshakes.
- Fraction of nodes exhibiting certificate/truststore drift.
- Number of certificates nearing expiry within alert windows.
- Certificate renewal and reload success rates.
- Time from alert trigger to identifying the faulty node.
- Time to recover after rollback/renewal.
- Business journey success rate across TLS dependencies.

SLOs should specify scope, measurement window, sample count, connection types, and failure classes. Avoid blending handshake retries into request success unless traceable to the same logical request. Report connection reuse rates separately so high reuse does not hide 100% failure on new connections.

RTO is the elapsed time from TLS-induced disruption until user journeys recover per agreed criteria. RPO is not just minutes of data: for writes, audit committed, unknown, duplicate, and lost transactions to ensure reconciliation and idempotency preserve data integrity. Pure TLS handshake failures block new requests before application data flows, yet requests sent before connections dropped still require reconciliation.

## 28. Evidence-driven diagnostics

A useful incident record should include:
- UTC timestamps and clock offsets.
- Correlation ID, logical request ID, and client instance.
- Hostname, SNI, IP, port, and proxy/load balancer path.
- TLS version, cipher, and ALPN if negotiated.
- Exception type, cause chain, and peer alerts if observed.
- Certificate fingerprint, serial, subject, issuer, SAN, Not Before/Not After.
- Chain presented by the server and trust anchor used by the client.
- JDK/runtime, TLS provider, and security policy.
- Truststore/keystore version or secret version—never passwords/keys.
- OCSP/CRL status, responder latency, and cache state.
- Node/zone and certificate rotation events.
- Request outcomes and business reconciliation.

Identify certificates by fingerprint/serial; never log private keys or session secrets. When enabling TLS debug logging, restrict log access and retention. Avoid capturing authorization headers, tokens, or business payloads in TLS debug traces.

## 29. PASS, FAIL, INCONCLUSIVE, and ABORTED criteria

**PASS** when:
- Baseline TLS handshakes and application probes succeed.
- Negative fixtures are rejected per policy with zero trust bypasses.
- Certificate/hostname/chain errors are classified and observed.
- Certificate rotation or rollback completes within objectives.
- New handshakes succeed across all valid nodes/zones post-recovery.
- SLIs/SLOs and business invariants pass with no out-of-contract duplicates or missing transactions.
- No faulty certificate fixtures, test secrets, or fault configs remain after cleanup.

**FAIL** when:
- Clients accept invalid certificates or hostname mismatches.
- Nodes with invalid certificates/chains/truststores still report healthy.
- Rotation causes outages exceeding SLO/RTO.
- mTLS permits invalid client identities.
- Retry storms, unsafe fallbacks, or duplicate/lost transactions occur.
- Certificates expire because alerts/renewals missed objectives.

**INCONCLUSIVE** when:
- Tests never open new connections and thus skip handshakes.
- Clients use truststores differing from intended production runtimes.
- Which certificate a node actually served cannot be determined.
- OCSP/CRL fixtures fail to reflect real policies.
- Telemetry is missing or test traffic bypassed the target endpoint.

**ABORTED** when safety guards halt the test, blast radius exceeds thresholds, or fixture/test environments lose isolation. Document active certificate states and remaining cleanup actions.

## 30. Pre-merge checklist for TLS reliability tests

- [ ] Hypothesis identifies client/server roles and TLS hops under test.
- [ ] Baseline executes real TLS handshakes and application probes.
- [ ] Tests use isolated CA/certificate fixtures, never production private keys.
- [ ] Expired and not-yet-valid cases are covered.
- [ ] SAN/hostname mismatch and SNI routing cases are covered.
- [ ] Unknown CA and missing intermediate cases are covered.
- [ ] EKU/Key Usage and protocol/cipher mismatch cases are covered as applicable.
- [ ] Missing/invalid/expired mTLS client certificate cases are covered.
- [ ] OCSP/CRL behavior is tested against documented policies.
- [ ] Tests open new connections rather than merely reusing existing sessions.
- [ ] Java tests preserve trust validation and hostname verification.
- [ ] Certificate rotation verifies overlap, reloads, and rollback.
- [ ] Probes inspect every node/zone and the load balancer path.
- [ ] Metrics capture handshake ratio, latency, failure reasons, and certificate fingerprints.
- [ ] Retries/circuit breakers enforce deadlines, budgets, and zero security downgrades.
- [ ] In-flight transactions with unknown outcomes are reconciled.
- [ ] Recovery is measured against RTO/SLO alongside business state verification.
- [ ] Cleanup removes fixtures/secrets and restores valid certificates.

TLS handshake failures and invalid certificates are reliability incidents at the security boundary of every new connection. Proper testing separates TCP, TLS, and application health; validates chains, expiries, hostnames, EKUs, revocation, SNI, and mTLS with real handshakes; and verifies certificate rotation, node drift, retries, and recovery. Never use TCP proxies to simulate certificate faults, never disable certificate verification to pass tests, and never declare an entire fleet healthy from a single node. With safe fixtures, fingerprint-level telemetry, and clear recovery criteria, teams can prove systems reject invalid identities, serve seamlessly with valid certificates, and keep data consistent throughout recovery.