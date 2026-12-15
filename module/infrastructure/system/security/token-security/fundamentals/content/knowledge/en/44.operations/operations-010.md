# TLS Certificate Expiry: Monitoring and Handling Expiring Certificates

## 1. Operational Objectives

Authentication and authorization systems rely on multiple TLS connections: applications calling the Authorization Server, resource servers calling the introspection endpoint, clients fetching JWKS, token exchange services calling an STS, and components mutually authenticating via mutual TLS (mTLS). If a TLS certificate expires, has a hostname mismatch, or has an invalid trust chain, handshakes fail. Consequently, users cannot obtain tokens, APIs cannot introspect opaque tokens, service-to-service requests are rejected, or systems cannot fetch JWT verification keys.

**TLS certificate expiry** is an operational discipline aimed at detecting expiring certificates early, renewing and deploying new certificates safely, and verifying all connection paths after changes. Within the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson directly connects TLS certificates to the trust model and token lifecycle: protecting tokens in transit, authenticating servers/clients, and maintaining reachability to token, introspection, and JWKS endpoints.

After this lesson, learners can:

- Identify TLS endpoints and connections that impact token issuance, validation, and usage.
- Track expiration dates, hostnames/SANs, issuers, chains, and certificate usage purposes.
- Design multi-threshold alerts and probe from realistic client perspectives.
- Renew, distribute, and rotate certificates without disrupting OAuth/OIDC flows.
- Troubleshoot handshake, truststore, mTLS, and certificate rotation failures.
- Distinguish TLS certificates from JWT/JWK signing keys to avoid rotating the wrong key type.

## 2. Which Connections Do TLS Certificates Protect?

TLS establishes an encrypted channel and authenticates peers via a certificate chain. In a token security model, inventory all relevant connections:

| Connection | Role in Token Lifecycle | Risk When Certificate Expires |
| --- | --- | --- |
| Client → Authorization Server | Login, authorization endpoint, token endpoint | Cannot obtain access/refresh tokens |
| Resource Server → Introspection endpoint | Checking opaque token state | Tokens cannot be verified; APIs may reject requests |
| Resource Server → JWKS endpoint | Fetching public keys to verify JWTs when JWKS is served over HTTPS | Cannot fetch new keys or refresh caches |
| Service → STS/token exchange endpoint | Exchanging tokens for another audience/resource | Token exchange flows fail |
| Service → Service via mTLS | Authenticating both server and client at the TLS layer | Handshakes rejected when client/server cert expires or becomes untrusted |
| Gateway/Ingress → backend | Protecting traffic across tiers | TLS errors can disrupt token APIs or resource APIs |
| Monitoring/automation → endpoint | Health probing and status collection | Failures go undetected or monitoring itself loses connectivity |

The inventory must cover certificates on load balancers, ingress controllers, reverse proxies, service meshes, application keystores, truststores, and client certificates. An endpoint may terminate TLS at a gateway; in that case, track both the public gateway certificate and any internal certificate on the gateway → backend connection if that hop also uses TLS.

Not every system uses mTLS or terminates TLS at the same layer. Map your actual deployment architecture, identifying owners, private key storage locations, certificate distribution points, and dependent services.

### 2.1 Distinguishing TLS Certificates from Token Signing Keys

This is a common source of operational confusion:

| Component | Purpose | Example |
| --- | --- | --- |
| TLS server certificate | Authenticates the server in a TLS handshake and establishes a secure channel | Certificate for `auth.example.internal` |
| TLS client certificate | Authenticates the client when using mTLS | Certificate for `orders-api` |
| JWT signing key | Signs JWTs so resource servers can verify integrity and issuer | RSA/EC private key with `kid` in JWKS |
| JWT verification key | Public key used to verify JWT signatures | JWK public key published via JWKS |

Renewing the Authorization Server's TLS certificate does not automatically rotate JWT signing keys. Rotating signing keys likewise does not automatically replace the HTTPS endpoint's certificate. If the system uses X.509 certificates to carry public keys or the `x5c` field in JWKs, inspect each purpose and trust policy separately; do not assume identical lifecycles.

When a TLS certificate expires, the TLS handshake fails before the application can even send a token. When a JWT signing key rotates or loses trust, tokens fail signature verification even though HTTPS continues working. Both failure types require separate runbooks and metrics.

## 3. Attributes to Monitor

Do not check expiration dates alone. An unexpired certificate with a wrong hostname, missing intermediate CA, or wrong Extended Key Usage will still cause outages.

| Attribute | Meaning | Operational Check |
| --- | --- | --- |
| Not Before / Not After | Certificate validity window | Currently valid in UTC; alert ahead of Not After |
| Subject Alternative Name (SAN) | DNS names/IPs protected by the certificate | SAN matches the hostname clients actually call |
| Issuer | Issuing CA | Lies within an allowed trust chain |
| Serial Number / Fingerprint | Specific certificate identifier | Distinguish new vs. old versions during deployment |
| Basic Constraints | Identifies CA vs. end-entity | Chain structure is valid |
| Key Usage / Extended Key Usage | Intended key/certificate usage | Server Authentication or Client Authentication matches role |
| Signature Algorithm / Key Size | Cryptographic algorithm and key strength | Meets current security baseline |
| Chain | Leaf, intermediate, and root trust anchor | Intermediates complete; root trusted by truststores |
| OCSP/CRL (if applicable) | Certificate revocation status | Reachable and processed per policy |
| Private key | Secret key matching the certificate | Present in expected store, least-privilege read access, never logged |

Timestamps must be compared in UTC with synchronized server clocks. Clock skew can make a certificate appear not yet valid or already expired before the actual calendar cutoff. Alerts should compute remaining days from UTC and record the observation timestamp.

## 4. Tracking Certificate Lifetimes

### 4.1 Maintain an Inventory with Owners

Each certificate should have a management record containing:

- Service name and endpoint/hostname.
- Environment (development, staging, production).
- Certificate type (server, client/mTLS, intermediate if organization-managed).
- Current serial number or fingerprint.
- Not Before, Not After, and days remaining.
- Issuer/CA, SAN, EKU, and TLS termination point.
- Private key/secret reference location; never record private key material.
- Technical owner and team responsible for renewal.
- Issuance/renewal method (ACME, internal CA, cloud certificate manager).
- Distribution, reload, and rollback procedures.
- Dependent services, truststores, and associated client certificates.

Do not rely on a manual spreadsheet as the sole source of truth if the platform can discover served certificates automatically. Compare expected inventory against certificates observed over the network and inside workloads to catch cases where renewal succeeded in a secret store while ingress continues serving the old certificate.

### 4.2 Alert Thresholds

Exact thresholds depend on issuance cycles, CA SLAs, renewal automation, and deployment lead times. Policy example:

| Time Remaining | Alert Level | Action |
| --- | --- | --- |
| 30 days | Informational | Create renewal task, confirm owner and dependencies |
| 14 days | Warning | Check CA/automation, verify private key and deployment plan |
| 7 days | High | Complete renewal in staging, confirm production rollout window |
| 72 hours | Critical | Escalate to owner/on-call, prioritize deployment and verify every endpoint |
| 24 hours or expired | Emergency | Trigger emergency runbook, assess impact, and restore connectivity |

These are reference thresholds, not mandatory standards. For short-lived certificates renewed automatically on tight cycles, alert whenever a renewal job fails or remaining life drops below a fraction of the cycle. For CA/intermediate certificates or widely distributed client certificates, allow longer lead times because updating truststores and rolling out changes can take days.

### 4.3 Inspecting Certificates Externally

OpenSSL can inspect the certificate an endpoint currently serves:

~~~bash
openssl s_client -connect auth.example.internal:443 +  -servername auth.example.internal -showcerts </dev/null
~~~

To read validity dates and SANs from a saved certificate:

~~~bash
openssl x509 -in server-cert.pem -noout +  -subject -issuer -serial -dates -ext subjectAltName
~~~

To view the fingerprint:

~~~bash
openssl x509 -in server-cert.pem -noout -fingerprint -sha256
~~~

To verify the chain against an appropriate CA bundle:

~~~bash
openssl verify -CAfile trusted-ca-bundle.pem server-cert.pem
~~~

These commands are diagnostic examples; use the exact SNI, port, CA bundle, and hostname for your environment. Inspecting a certificate does not prove Java applications, sidecars, or other clients use the same truststore. Always verify from the consumer's actual network path and runtime.

## 5. Safe Certificate Renewal and Rotation

Certificate replacement procedures must keep services available throughout distribution:

1. **Scope impact:** identify which endpoints, gateways, service meshes, workloads, mTLS clients, and truststores are affected.
2. **Issue new certificate:** generate private key in a protected location; ensure CSR has valid SAN/EKU; select a trusted CA.
3. **Pre-deploy checks:** verify chain, hostname, validity window, key usage, matching key pair, and readability of the private key by the intended workload.
4. **Update trust ahead of time:** if the CA/intermediate changes, distribute trust anchors/intermediates to clients before switching server certificates.
5. **Parallel or canary deployment:** update one instance/gateway first, keeping the old certificate during overlap if policy allows.
6. **Controlled reload/restart:** confirm the process actually loads the new certificate; updating a mounted secret does not guarantee a JVM or proxy reloads automatically.
7. **Test from clients:** verify TLS handshake, hostname validation, mTLS identity, token endpoint, introspection, and JWKS.
8. **Expand rollout:** deploy to remaining instances/regions once canary stabilizes.
9. **Post-deploy verification:** inspect served fingerprint/serial, TLS error rates, token request rates, and API errors.
10. **Revoke/remove old certificate:** only after confirming no consumers depend on it and following CA/security procedures.

Never remove an old certificate from truststores too early while un-updated server instances or clients remain. During a CA transition, overlap may require truststores to trust both old and new CAs before new certificates go live.

### 5.1 Deployment Example with Kubernetes Secrets

Certificates and private keys can be stored in Kubernetes Secrets and mounted into ingress controllers or workloads. The procedure must verify:

- The new Secret holds both the certificate and matching private key.
- SANs cover actual hostnames.
- Workloads have least-privilege read access to the Secret.
- Ingress/controller or application reloads the new certificate.
- Old pods/instances are no longer serving expired certificates.
- The old Secret is retained for the approved rollback window before cleanup.

When using cert-manager/ACME, monitor `Certificate`, `CertificateRequest`, `Order`/`Challenge` states, and renewal failures. Automatic renewal only helps if the output is distributed and the endpoint actually serves the new artifact. Alert on both renewal jobs and live served certificates to detect state drift.

### 5.2 Client Certificates and mTLS

In mTLS, both server and client present certificates. Renewing a client certificate requires updating the client keystore/secret, ensuring the client sends the new certificate, and ensuring the server truststore trusts the new CA. If the server uses subject or SAN allowlists, update policy in a controlled change.

Test both directions:

- Client verifies the new server certificate.
- Server verifies the new client certificate.
- Old certificates are rejected after cutover/revocation per policy.
- Clients lacking a certificate or presenting an untrusted-CA certificate are rejected.

Never downgrade mTLS to one-way TLS just to work around a certificate error quickly. If rollback is needed, use a valid certificate/CA compliant with trust policy.

## 6. Impact on OAuth 2.0/OIDC and Tokens

Expired certificates can disrupt every phase indirectly:

| Flow | Observable Symptoms | What to Check |
| --- | --- | --- |
| Authorization endpoint | Users cannot log in or consent | IdP/ingress TLS certificate, hostname, and chain |
| Token endpoint | Cannot issue access/refresh tokens | TLS from client to AS, mTLS/client authentication if used |
| Introspection | Resource server cannot validate opaque tokens | TLS and client certificate between resource server and AS |
| JWKS | Cannot fetch new signing public keys | HTTPS certificate, JWKS cache, DNS/SNI |
| Token exchange | STS rejects requests or cannot reach dependencies | TLS on client→STS and STS→introspection/key service |
| Resource API | Clients cannot call API or mTLS fails | API server cert, client cert, truststores |

When a TLS handshake fails, a resource server cannot treat a token as valid simply because an earlier check passed. For flows requiring online introspection, safe policy denies access when token state cannot be verified, unless a clearly evaluated and approved cache/fallback mechanism exists.

### 6.1 Separating TLS Certificates from JWKS Rotation

JWKS typically publishes public keys for resource servers to verify JWT signatures. Rotating signing keys involves publishing the new key, issuing tokens with the new `kid`, waiting for cache refreshes, and retaining the old public key long enough to verify unexpired tokens. This is a separate workflow from renewing a TLS server certificate.

If the JWKS endpoint uses HTTPS, two distinct operations can run concurrently:

- Renewing the certificate securing the HTTPS connection to the JWKS endpoint.
- Rotating JWT signing keys published inside the JWKS payload.

Testing and monitoring must distinguish TLS errors (inability to fetch JWKS) from JWT errors (missing `kid`, invalid signature, or untrusted signing key). Never rotate JWT signing keys just to fix a TLS certificate expiry issue.

## 7. Production Monitoring and Alerting

Track at minimum:

| Signal | Meaning | Alerting Guidance |
| --- | --- | --- |
| Certificate days-to-expiry | Days remaining on served certificate | Per chosen 30/14/7/3/1-day thresholds |
| Certificate fingerprint/serial changed | Confirms endpoint switched to new version | Notify on rollout and detect unscheduled changes |
| TLS handshake failures | Connections failing at TLS layer | Alert by error rate and category |
| Certificate verify errors | Invalid hostname, chain, trust, or expiry | High/Critical by service |
| mTLS client auth failures | Client certificate rejected | Group by client/service alias |
| Renewal job status | Whether automation successfully issued new cert | Alert when jobs fail or miss schedule |
| Served certificate vs. inventory | Whether live cert matches expected record | Alert on fingerprint/serial mismatch |
| OAuth token endpoint error rate | Token issuance impacted | Correlate with TLS/IdP metrics |
| Introspection/JWKS dependency failures | Resource servers unable to verify tokens | Alert by dependency and latency |

Never use raw hostnames or certificate serials as unbounded metric labels. Use bounded service/endpoint aliases; fingerprint/serial details can live in controlled events/logs. Avoid logging private keys, PEM bodies, or full TLS handshake payloads.

Alerts should include owner, runbook link, endpoint alias, observation timestamp, UTC expiration date, and active fingerprint. An alert must not merely say "certificate has 3 days left"—it must identify which service, who is accountable, and the next action.

## 8. Runbook for Expiring or Expired Certificates

### 8.1 When Renewal Window Remains

1. Verify the alert by reading the live certificate served over the actual network path.
2. Inspect Not After, SAN, issuer, chain, EKU, and fingerprint.
3. Identify owner, CA, secret/keystore, and dependent clients.
4. Check renewal automation status; if failing, inspect ACME challenges, CA quotas, DNS, or secret permissions.
5. Issue the new certificate and verify chain/key pair.
6. Update truststores first if the CA changed.
7. Deploy canary, reload, and verify handshake from representative clients.
8. Verify authorization/token/introspection/JWKS flows.
9. Roll out completely and confirm no instances serve the old certificate.
10. Update inventory, new expiry date, fingerprint, owner, and next alert schedule.

### 8.2 When Certificate Has Expired and Service Is Failing

1. Identify impact scope: token endpoint, introspection, JWKS, mTLS, or resource APIs.
2. Check the exact TLS error: certificate expired, hostname mismatch, unknown CA, incomplete chain, client certificate rejected, or clock skew.
3. Inspect the live served certificate and UTC clocks on clients/servers.
4. Issue or obtain a valid replacement certificate from a trusted CA under emergency procedures.
5. Update secrets/keystores/ingress and reload the exact TLS-terminating component.
6. Test TLS handshake, SAN, chain, and mTLS from real clients.
7. Verify token endpoint issuance, resource server opaque token introspection, JWKS download, and service-to-service calls.
8. Monitor 401/403/5xx rates, TLS errors, token issuance latency, and introspection failures to confirm recovery.
9. Once stable, review renewal automation, ownership, and alerting to prevent recurrence.

Never disable hostname verification, trust validation, or mTLS to make requests succeed again. Never insert unmanaged self-signed certificates into production truststores as a quick fix. Even under emergency procedures, new certificates must come from an organization-trusted CA with clear lifetime and ownership.

### 8.3 Evidence to Preserve Post-Incident

- Start/end timestamps and affected endpoints.
- Old and new certificate fingerprints/serials; never store private keys.
- Exact TLS error, affected clients/runtimes, and network path.
- Renewal, deployment, reload, and rollback steps executed.
- Verification results across token endpoint, introspection, JWKS, mTLS, and resource APIs.
- Recovery timestamp, before/after metrics, and preventive actions.

## 9. Operational Testing for Certificate Expiry

Do not wait until production certificates near expiry to test. Use a dedicated test CA/test certificates in test environments to simulate cases:

| ID | Fixture/Scenario | Expected Outcome |
| --- | --- | --- |
| TLS-01 | Valid certificate, matching SAN | Handshake succeeds |
| TLS-02 | Expired certificate | Client rejects handshake |
| TLS-03 | Certificate before Not Before | Client rejects per validation |
| TLS-04 | SAN mismatches hostname | Hostname verification fails |
| TLS-05 | Missing intermediate certificate | Chain validation fails unless client has intermediate from another trusted source |
| TLS-06 | Issuer missing from truststore | Certificate rejected |
| TLS-07 | Client mTLS certificate expired | Server rejects client authentication |
| TLS-08 | New server certificate deployed | Client trusts and handshake succeeds |
| TLS-09 | Overlapping CA rotation | Client accepts old/new chains during transition window per policy |
| TLS-10 | Skewed client clock | Validity-time error detected and clock-sync alert fires |
| TLS-11 | Renewal succeeded but proxy did not reload | Probe detects endpoint still serving old fingerprint |
| TLS-12 | JWKS signing key rotates while TLS cert stays unchanged | JWT verification follows separate `kid`/cache procedure |

### 9.1 Testing with OpenSSL

Inspect endpoint and validity:

~~~bash
openssl s_client -connect auth.example.test:443 +  -servername auth.example.test -verify_return_error </dev/null
~~~

Inspect certificate file:

~~~bash
openssl x509 -in server-cert.pem -noout -dates -issuer -subject
~~~

To generate test certificates, use an internal test CA or PKI testing library. Never put production CA private keys into tests. Expired certificates should be generated in test fixtures rather than mutating production clocks to force failures.

### 9.2 Testing from Java Applications

Java applications can use `SSLContext`/`TrustManager` and HTTP clients to test handshakes against a test CA. When testing certificate expiry or hostname mismatches, keep default TLS client verification enabled; tests must confirm connections fail for the expected reason. Never configure a trust-all `TrustManager` or disable hostname verification to make tests pass.

In OAuth integration tests:

- Stub or run an Authorization Server on a TLS test endpoint.
- Use a truststore containing the valid test CA.
- Call token and introspection endpoints over HTTPS.
- Swap the server fixture certificate to expired/wrong-SAN/untrusted and verify the client fails.
- Restore the valid certificate and verify token flows recover.

## 10. Common Operational Pitfalls

| Symptom | Possible Cause | How to Investigate |
| --- | --- | --- |
| Renewal job succeeded but endpoint reports expired | Ingress/proxy did not reload or an old instance remains running | Check served fingerprint per endpoint/instance |
| Only some clients fail TLS | Differing truststores, older runtimes, SNI, or different hostnames | Test from the exact client and network path |
| Token endpoint works but introspection fails | Resource server uses separate truststore/client cert | Inspect resource server's outbound TLS and mTLS |
| JWKS fails to load after renewal | New cert lacks SAN/chain or client caches/CA differ | Inspect endpoint TLS and JWKS caches |
| TLS succeeds but JWT fails invalid signature | Signing key/JWKS rotation or `kid` mismatch | Investigate signing keys separately; do not swap TLS cert |
| mTLS rejected after rotation | Server lacks new CA trust or client still sends old cert | Check truststore, alias, and client certificate |
| Certificate treated as not yet valid | Clock skew or future Not Before | Check NTP and UTC on nodes |
| Alerts miss expiry | Monitoring checks secret store only, not served certificate | Add external probes and compare fingerprints |

## 11. Operational Checklist

- [ ] Certificate inventory covers Authorization Server, STS, introspection, JWKS, resource servers, gateways, and mTLS clients.
- [ ] Every certificate has an owner, endpoint, CA, SAN, EKU, private key location, and runbook.
- [ ] Not After is tracked in UTC with multi-threshold pre-expiry alerts.
- [ ] Served certificates are probed over actual network paths, not just checked in files/secrets.
- [ ] Renewal automation alerts on job failures and when endpoints fail to switch to the new fingerprint.
- [ ] Chain, hostname, truststore, and key usage are verified prior to deployment.
- [ ] Appropriate overlap/rollout/rollback exists for CA swaps or widely distributed certificates.
- [ ] mTLS is tested for both client and server certificates.
- [ ] Post-rotation checks cover token endpoint, introspection, JWKS, and service-to-service flows.
- [ ] TLS certificate rotation and JWT signing-key rotation maintain separate procedures.
- [ ] Hostname verification, chain validation, or mTLS are never disabled to mitigate incidents.
- [ ] Logs/traces/alerts contain no private keys, PEM secrets, or bearer tokens.
- [ ] Expired certs, wrong SANs, untrusted CAs, incomplete chains, and clock skew are tested in test environments.

## References

- **RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3:** handshakes and peer authentication in TLS 1.3.
- **RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile:** certificate path validation and CRLs.
- **RFC 6125 — Service Identity in TLS:** verifying service/hostname identity in TLS.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS for OAuth client authentication and certificate-bound tokens.
- **RFC 7662 — OAuth 2.0 Token Introspection:** token introspection over protected endpoints.
- **OpenSSL Documentation — x509 and s_client:** inspecting certificates, chains, and TLS endpoints.

Good certificate management requires visibility into both stored lifetimes and live served certificates, clear ownership, and tested renewal procedures. When TLS for token endpoints, introspection, JWKS, and mTLS is properly maintained, systems continue authenticating and authorizing tokens without lowering trust controls.
