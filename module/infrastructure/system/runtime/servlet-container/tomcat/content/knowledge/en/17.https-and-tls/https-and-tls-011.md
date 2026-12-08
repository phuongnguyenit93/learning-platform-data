# Certificate Replacement, Renewal, and Verification Plans

TLS certificates are a vital part of the HTTPS access path to web applications running on Apache Tomcat. Certificates expire and may need replacement when domains change, when switching CAs, when changing key algorithms, or when responding to a private key compromise. Simply copying a new certificate file onto a server and assuming the job is done can leave the system serving the **old certificate**, missing intermediate certificates, failing hostname matches, or suffering downtime on restart.

Safe certificate replacement is a **verified release workflow**: identify exactly where TLS terminates, prepare the certificate/key/chain, validate before installation, activate on each serving point, test fresh connections with real SNI and hostnames, monitor for errors, and record metadata for the next renewal. In Tomcat, activation may involve `SSLHostConfig`/`Certificate` settings on the HTTPS Connector; in architectures where a reverse proxy or load balancer terminates TLS, public certificates sit **outside Tomcat**.

## 1. Identify Where TLS Actually Terminates

Before touching any files, map the user's HTTPS traffic path. Three common patterns exist:

| Architecture | Where User-Visible Certificate Lives | What Needs Updating |
|---|---|---|
| Browser → **Tomcat HTTPS Connector** | Tomcat on HTTPS port, e.g., 8443 or 443 | Tomcat's certificate/keystore config and reload/restart mechanism |
| Browser → **load balancer/reverse proxy (TLS offload)** → Tomcat HTTP | TLS listener on the proxy/LB | Certificate on the proxy/LB; HTTP and forwarded headers to Tomcat must stay secure |
| Browser → **HTTPS load balancer** → **Tomcat HTTPS** (TLS re-encryption) | Public cert on LB and backend cert on Tomcat | Manage **two** trust relationships, two certificate sets, and separate expiries |

```mermaid
flowchart TD
    U[Browser visits https://app.example.test] --> P{Where does TLS terminate?}
    P -->|At Tomcat| T[Tomcat HTTPS Connector: SSLHostConfig]
    P -->|At proxy/LB| L[Proxy/LB TLS listener]
    L -->|Internal HTTP| H[Tomcat HTTP Connector]
    L -->|Backend HTTPS| B[Second Tomcat HTTPS Connector]
    T --> APP[Web application / WAR]
    H --> APP
    B --> APP
```

**Do not guess from the `https://...` URL:** browsers showing HTTPS do not prove Tomcat holds the public certificate or private key. Check deployment architecture docs, listener configs, and live backends. If certificates are managed at a CDN, ingress controller, or cloud load balancer, swapping files in `$CATALINA_BASE/conf` will not change what browsers see.

With TLS offloading, still confirm Tomcat accurately recognizes request scheme, `isSecure()`, redirects, `Secure` cookies, and generated HTTPS URLs. Trust `Forwarded`/`X-Forwarded-*` headers only from explicitly trusted reverse proxies; never accept arbitrary client-supplied headers directly.

## 2. Components to Distinguish

A typical set of TLS material includes:

| Component | Meaning | Handling |
|---|---|---|
| **Leaf/server certificate** | Certificate issued for the service domain; holds public key and identity | Can be public; verify SAN, expiration, and algorithm |
| **Private key** | Secret key paired with the leaf certificate's public key | Must be strictly protected; never commit to Git or log |
| **Intermediate CA certificates** | Intermediate certificates forming a trust chain from leaf to trust anchor | Server usually must send the right chain to clients |
| **Root CA** | Trust anchor trusted by clients/trust stores | Normally need not be sent in the TLS chain |
| **Trust store** | List of CAs trusted by a party | Inspect when using private CAs or mutual TLS |
| **Keystore** | File bundling private key and certificates, e.g., PKCS#12 | Has password/file permissions; verify exact alias |

### 2.1. SAN Matters More Than Filename

The HTTPS hostname must match the leaf certificate's `Subject Alternative Name` (SAN). Naming a file `app.example.test.pem` does not make the certificate valid for that domain. Suppose the leaf contains:

```text
X509v3 Subject Alternative Name:
    DNS:app.example.test, DNS:api.example.test
```

This certificate is valid for both listed DNS names under standard hostname verification. A wildcard certificate like `*.example.test` normally matches one label beneath `example.test` and **does not** automatically cover `example.test` or `a.b.example.test`. Rely on TLS client hostname verification rather than disabling certificate checks.

### 2.2. Certificate Chains Must Be Ordered and Complete

If the CA delivers `leaf.pem` and `intermediates.pem`, keep them clearly distinguished. In full-chain files, the order normally starts with the leaf followed by the matching intermediates; never append arbitrary roots or unrelated intermediates. A complete chain does not substitute for clients trusting the root CA.

A browser may succeed using cached intermediates while a Java HTTP client or fresh CLI tool fails with a missing chain error. Consequently, **never use a single cached browser success as sole verification**.

### 2.3. Certificates Differ from Private Keys

A certificate is a CA-signed public document. A private key is a secret that must match the leaf's public key. Updating a certificate while keeping a non-matching private key will stop the HTTPS Connector from initializing or fail handshakes. Renewing with the **same key** vs. rotating to a **new key** are distinct workflows; when old-key compromise is suspected, generate a fresh key and revoke the old certificate per CA policy.

## 3. Inventory Before Renewing or Replacing

Before making changes, inventory all TLS endpoints—not just the main URL:

1. Public hostnames, ports, and aliases (`www`, `api`, regional domains, or legacy endpoints).
2. Where TLS terminates on every hop: CDN, LB, reverse proxy, ingress, or Tomcat.
3. SSL virtual host/SNI names, certificate aliases, and storage format (PEM, PKCS#12, or JKS).
4. Issuing CA, serial/fingerprint, SANs, and `notBefore`/`notAfter` timestamps.
5. Issuance/renewal mechanism: ACME, internal CA portal, or enterprise workflow.
6. DNS ownership and domain validation method.
7. List of nodes/instances and update method: rolling, blue-green, or centralized listener swap.
8. TLS reload mechanism on your exact Tomcat/LB version, restart needs, and drain windows.
9. Client trust scope: browsers, mobile apps, older Java runtimes, partners, and internal callers.
10. Rollback conditions, location of previous bundles, and revocation procedure on key compromise.

Production often runs several distinct certificates for one system. For example, browsers visit `shop.example.test:443`, internal health checks hit `shop-internal.example.test:8443`, and Tomcat talks to databases over another TLS config. **Never mix up the HTTPS server certificate with an outbound client trust store** or vice versa.

## 4. Designing a Renewal Lifecycle

Do not wait until expiration day to start renewals. An illustrative milestone schedule:

| Milestone | Action | Exit Criteria |
|---|---|---|
| ~30 days before expiry | Alert, confirm ownership and renewal method | Assigned owner, known TLS termination point |
| ~14 days before expiry | Run renewal, verify CA/DNS challenge, build candidate bundle | New certificate valid, zero issuance errors |
| ~7 days before expiry | Verify on staging/canary, schedule deploy | SAN/key/chain verified; representative clients connect |
| During release window | Shift listeners/nodes one by one to new bundle | No spike in TLS handshake failures, 5xx, or timeouts |
| Post-release | Check every node and live traffic, record new fingerprint | All endpoints serve the new certificate cleanly |
| Ongoing afterward | Monitor expiry, test automation and recovery periodically | Repeatable without manual heroics |

These intervals are illustrative; adapt them to certificate lifetimes, CA lead times, release calendars, and SLOs. A certificate expiring today—or a suspected key compromise—requires an expedited emergency workflow. Automation must run **well ahead** of expiry and alert immediately if renewal fails.

### 4.1. Renewal vs. Reissue vs. Key Rotation

- **Renewal:** requesting a new certificate for the same domains as the old one nears expiry; the CA may require re-validating domain control.
- **Reissue:** re-issuing when SANs, CA, policy, or certificate metadata need changes.
- **Key rotation:** generating a new private key and obtaining a matching leaf certificate; schedule periodically and mandate immediately on suspected compromise.

Never assume a CA preserves serials, fingerprints, issuers, or intermediate chains across renewals. Treat every renewed certificate as a **brand-new artifact**, even if an ACME client writes to the same filename.

## 5. Preparing a Candidate Certificate Bundle Safely

Suppose the CA provides:

```text
tls-candidate/
├── leaf.pem              # Certificate for app.example.test
├── intermediates.pem     # Valid CA intermediates
└── private.key           # Private key matching leaf, restricted permissions
```

Filenames are illustrative. Never store certificate bundles under `webapps/`, misconfigured public `WEB-INF` paths, downloadable artifact folders, or repositories. Keep them in a dedicated TLS operations area with least-privilege permissions for the process reading the key.

### 5.1. Checking Hostname, Issuer, and Expiry

```bash
# Print public metadata only; never print private keys.
openssl x509 -in leaf.pem -noout \
  -subject -issuer -serial -dates -ext subjectAltName

# Check whether the certificate remains valid 30 days from now.
openssl x509 -in leaf.pem -noout -checkend 2592000
```

`-checkend` exits non-zero if the certificate expires within the given seconds. This checks only time validity; it **does not** validate SANs, chains, keys, or revocation status.

### 5.2. Verifying Certificate and Private Key Share the Same Public Key

With OpenSSL supporting `pkey`, compare **public key** digests from both files:

```bash
openssl x509 -in leaf.pem -pubkey -noout \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256

openssl pkey -in private.key -pubout -outform DER \
  | openssl dgst -sha256
```

Both digests must match. This works across RSA and EC keys without relying on RSA-only `openssl rsa -modulus`. For encrypted private keys, OpenSSL prompts for the passphrase. **Never use options that print private key contents to logs, CI output, or tickets.**

### 5.3. Checking the CA Chain

Using a verified trust anchor supplied independently:

```bash
openssl verify \
  -CAfile trusted-root.pem \
  -untrusted intermediates.pem \
  leaf.pem
```

Use only CAs/trust anchors trusted under client policy; never grab random root CAs to force validation to pass. This verifies the path via OpenSSL in that shell environment; whether browsers and Java clients trust the same root still depends on their own trust stores. Hostname checks with a TLS client during deployment remain mandatory.

### 5.4. Checking Algorithms and Compatibility

RSA and ECDSA certificates have different client compatibility profiles; TLS 1.2/1.3, cipher suites, protocols, and JDK/Connectors add further constraints. When switching from RSA to ECDSA or changing CA chains, test across real supported clients—including Java runtimes, devices, and partner systems. Never re-enable deprecated protocols just to support an old client without a security review.

## 6. Configuring Direct HTTPS on Tomcat with PEM

When Tomcat terminates TLS, typical configuration uses `<Connector>`, `<SSLHostConfig>`, and `<Certificate>` in the instance's `server.xml`. Conceptual example for modern Tomcat supporting PEM:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig hostName="_default_"
                   protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateFile="/etc/tomcat/tls/current/leaf.pem"
            certificateKeyFile="/etc/tomcat/tls/current/private.key"
            certificateChainFile="/etc/tomcat/tls/current/intermediates.pem"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

Key attributes:

- `SSLEnabled="true"`: enables TLS on the Connector.
- `SSLHostConfig`: TLS settings per hostname (SNI); `_default_` serves as default config where applicable.
- `certificateFile`: leaf certificate in Connector-supported format.
- `certificateKeyFile`: private key paired with the leaf.
- `certificateChainFile`: intermediate chain formatted as required by your Tomcat version.
- `type="RSA"`: describes the example's certificate/key type. For ECDSA or multiple certificates per `SSLHostConfig`, configure types and supported versions accurately.
- `protocols`: example restricts to TLS 1.2 and 1.3; real lists must match your JDK, Connector implementation, and organizational policy.

**This is an illustrative snippet**, not a complete `server.xml` nor guaranteed across every Tomcat branch. PEM attributes, chain format, and TLS support depend on Tomcat version, JSSE/OpenSSL implementation, and JDK. Consult official docs for your exact Tomcat branch before applying. Tomcat serves TLS on port 8443 here; public traffic on 443 can route through an upstream network device.

### 6.1. Multiple Hostnames: SNI and Default Certificate

When one HTTPS Connector serves multiple domains, TLS SNI lets clients send the target hostname during the handshake so the server picks the matching `SSLHostConfig`. Ensure each hostname has a SAN-matched certificate, verify routing into the right `Host`, and define fallback behavior for non-SNI clients.

Verification expectations example:

```text
app.example.test    -> certificate with SAN app.example.test
api.example.test    -> certificate with SAN api.example.test
No SNI / unknown SNI -> handled by Connector's default SSLHostConfig
```

Never test by raw IP alone and conclude hostname configs are right. Non-SNI connections may receive a different default certificate than browsers see over DNS. Always test every hostname with real SNI and hostname verification.

### 6.2. Reload or Restart for New Certificates to Take Effect?

**Replacing files on disk does not guarantee Tomcat uses the new certificate for handshakes.** Connectors can retain startup-loaded keys/certificates in memory. Some Tomcat versions support reloading SSL host configs via admin/JMX interfaces; others or organizational procedures require restarting the Connector or Tomcat.

Before deploying, confirm the activation mechanism supported by **your exact Tomcat version and Connector implementation**. Never invoke unverified endpoints/JMX operations, never assume automatic symlink watching, and never restart every cluster node simultaneously when availability matters. After reload/restart, **always inspect the fingerprint and expiry of the live certificate presented by the server**.

## 7. Configuring a PKCS#12 Keystore

In Java environments, Tomcat can also read private keys and certificate chains from PKCS#12 keystores (`.p12`/`.pfx`). Starting from PEM certificates and keys, build a PKCS#12 candidate:

```bash
openssl pkcs12 -export \
  -inkey private.key \
  -in leaf.pem \
  -certfile intermediates.pem \
  -name tomcat \
  -out https-candidate.p12
```

OpenSSL prompts for a keystore password; keep passwords out of source code, command history, pipeline logs, and shell arguments. Afterward, inspect public metadata/aliases using `keytool`:

```bash
keytool -list -v \
  -keystore https-candidate.p12 \
  -storetype PKCS12
```

Illustrative PKCS#12 Connector configuration:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig hostName="_default_">
        <Certificate
            certificateKeystoreFile="/etc/tomcat/tls/current/https.p12"
            certificateKeystoreType="PKCS12"
            certificateKeyAlias="tomcat"
            certificateKeystorePassword="${tls.keystore.password}"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

`${tls.keystore.password}` is a **placeholder**, not magic syntax that queries a secret manager automatically. Configure a Tomcat-supported property replacement source, such as securely passed Java system properties. If the placeholder fails to resolve, the keystore fails to open. Keep secrets out of `server.xml`, access logs, broadly readable command lines, and deployment logs.

PKCS#12 files can hold multiple aliases and chains. A wrong alias picks the wrong certificate or prevents Connector startup. When migrating JKS to PKCS#12, check passwords, entry types, aliases, chains, file permissions, and readability on your target JDK; never merely rename file extensions.

## 8. TLS at a Reverse Proxy, Ingress, or Load Balancer

In Browser → HTTPS proxy → HTTP Tomcat setups, public certificates sit on the proxy listener. Therefore:

1. Update certificates in the proxy/LB/cloud service store, not inside the WAR.
2. Verify certificate binding to the right listener hostname/SNI.
3. Check whether proxy reloads/hot-swaps drop active connections.
4. Test with the public HTTPS hostname to verify the client-facing certificate.
5. Check redirects, `Secure` cookies, `Host` headers, and proxy-trust configs toward Tomcat.

With **TLS re-encryption** to Tomcat, manage both the backend certificate and proxy-to-Tomcat trust policy. The proxy must validate the backend's hostname/certificate securely; never disable backend verification to silence CA errors. For internal CAs, load the right CA into the proxy's trust store; outbound HTTPS calls made by Tomcat apps use the Tomcat JVM's trust store separately.

| Verification Point | Question |
|---|---|
| Browser → public LB | Do users see the new certificate with valid SAN/issuer/chain? |
| LB → Tomcat HTTPS | Is the backend certificate valid and does the LB trust its CA? |
| Tomcat → external service | Does the Java HTTP client still trust the upstream's certificate? |

Never run `curl` through a CDN and assume Tomcat's backend cert changed. Conversely, verifying backend port 8443 does not prove public LB port 443 serves the new certificate.

## 9. Safe Activation: Prepare, Validate, Switch, Verify

Deployment layouts should isolate **candidate** certificates from currently active ones:

```text
/etc/tomcat/tls/
├── releases/
│   ├── release-old/
│   │   ├── leaf.pem
│   │   ├── intermediates.pem
│   │   └── private.key
│   └── release-new/
│       ├── leaf.pem
│       ├── intermediates.pem
│       └── private.key
└── current -> releases/release-old
```

This is an example **deployment layout**, not a rigid mandate. With PKCS#12, each release holds `https.p12` instead of PEMs. When using symlinks, update the pointer atomically per filesystem/platform rules rather than overwriting active key and cert files piecemeal in a way that leaves mismatched pairs mid-deploy.

Recommended steps:

1. **Prepare:** stage new cert, private key, and chain in a restricted release directory.
2. **Validate offline:** verify SAN, dates, public key match, chain, and client/JDK compatibility.
3. **Stage:** copy files to a canary node or backend target with proper ownership and permissions.
4. **Switch:** point to the new release cleanly; trigger a verified TLS reload or restart.
5. **Verify:** connect to the **exact node** with SNI and hostname verification; compare fingerprint/serial/expiry.
6. **Expand rollout:** promote remaining nodes once metrics stay healthy.
7. **Record:** log version, fingerprint, and test outcomes; safeguard keys and retain the prior release per rollback policy.

**Never place private keys in `/webapps`, never make them world-readable, and never install unverified certs/keys.** On Linux, grant least-privilege read access to the Tomcat service user/group; on Windows, set equivalent ACLs. Confirm the running service user—not just an admin shell—can read the files on startup.

### 9.1. Rolling Updates Across Multiple Tomcat Instances

```mermaid
flowchart TD
    A[Inventory TLS nodes + baseline] --> B[Prepare candidate key/cert/chain]
    B --> C{Offline validation passed?}
    C -->|No| X[Do not release; fix candidate]
    C -->|Yes| D[Drain or isolate canary node]
    D --> E[Switch bundle + controlled reload/restart]
    E --> F[Verify SNI, chain, SAN, fingerprint on node]
    F --> G{TLS + smoke tests pass?}
    G -->|No| R[Safe rollback or pull node from pool]
    G -->|Yes| H[Return node to pool and monitor]
    H --> I[Proceed to next node]
    I --> J[Verify all listeners and endpoints]
```

Before draining, confirm remaining nodes have capacity. Avoid restarting every node together and leaving the LB with zero healthy backends. New TLS handshakes can fail even while pre-existing keep-alive HTTPS connections stay open; always open **fresh connections** when verifying rather than refreshing an already-open tab.

## 10. Verifying Certificates from the Client Side

### 10.1. OpenSSL `s_client` with SNI and Hostname Checking

Example for an endpoint where Tomcat terminates TLS directly:

```bash
openssl s_client \
  -connect app.example.test:8443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error \
  -showcerts < /dev/null
```

Key flags:

- `-connect`: actual network target to connect to.
- `-servername`: sends SNI so the server picks the certificate for that hostname.
- `-verify_hostname`: checks whether the certificate is valid for this hostname per OpenSSL.
- `-verify_return_error`: exits with error on chain verification failure instead of merely warning.
- `-showcerts`: prints the server-sent chain to spot missing intermediates or wrong certs.

Look for `Verify return code: 0 (ok)` when the client environment trusts the CA. Passing depends on OpenSSL's trust store, system clock, and tool version. For private CAs, supply the right CA via trust options rather than disabling verification.

Connecting by raw IP without `-servername` may show a different default certificate and mislead you. Verification must cover **network target, SNI, hostname verification, and trust chain**.

### 10.2. Extracting the Exact Leaf Certificate Served

```bash
echo | openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test 2>/dev/null \
  | openssl x509 -noout -subject -issuer -serial -dates -fingerprint -sha256
```

This extracts the first certificate presented in the handshake to compare against your candidate. **It does not replace hostname/chain verification** from the prior step; `openssl x509` only parses public certificate fields. With proxies/CDNs, port 443 shows the listener's cert, not necessarily Tomcat's backend cert.

Behind an LB with multiple backends, hitting the shared hostname can repeatedly land on one node. Route tests to each individual node (authorized backend IPs, LB test routes, or canary listeners) while keeping SNI/hostname intact.

### 10.3. Using `curl` to Verify Application HTTPS and Specific Nodes

```bash
# Check both TLS and HTTP status via public hostname.
curl -Iv https://app.example.test/health/ready

# Documentation IP example; substitute valid backend/test route IP.
# Preserves URL hostname so curl still sends SNI and verifies hostname.
curl --resolve app.example.test:443:203.0.113.10 \
  -Iv https://app.example.test/health/ready
```

`--resolve` maps the hostname to the given IP without altering the URL hostname. Pre-configured environment proxies in `curl` can redirect traffic elsewhere; know your real network path. On internal networks with private CAs, configure trust stores or pass `--cacert` with a trusted CA—**never use `curl -k`/`--insecure` as production acceptance criteria**.

### 10.4. Testing HTTP Beyond TLS

A valid certificate alone does not prove the app works. Also verify:

- Readiness endpoints return expected status codes and payloads.
- HTTP → HTTPS redirects neither loop nor drop schemes.
- `Secure` cookies, login/sessions, and authorization still work after cert changes.
- Java, mobile, and partner API clients complete handshakes and requests.
- HTTP/2/ALPN and HTTP/1.1 fallbacks work per supported protocols.
- LB health checks do not mark backends unhealthy due to trust or hostname mismatches.

## 11. Automated Renewal with ACME and Deploy Hooks

ACME (e.g., an ACME client like Certbot) automates domain control validation and certificate issuance. Challenges like HTTP-01 or DNS-01 depend on DNS, firewalls, LB/CDN architecture, and CA policies.

Where Certbot is properly configured, test renewal flows with:

```bash
# Environment with existing valid Certbot renewal config.
sudo certbot renew --dry-run

# Actual renewal under system-managed schedule.
sudo certbot renew
```

Do not treat this as advice to install Certbot on every Tomcat node. Issuance and activation can live separately: one node handles renewals and distributes bundles securely to listeners. If DNS challenges need API tokens, store credentials in secret stores with least privilege—never in source code or logs.

**Successful renewal does not mean the listener is serving the new certificate.** With Tomcat reading PEM/PKCS#12, pair it with a reliable deploy hook or release pipeline:

```text
ACME/CA renewal succeeds
  -> receive leaf + chain + private key (or chosen key)
  -> verify SAN/expiry/key/chain
  -> build candidate bundle and check file permissions
  -> switch one node/listener and trigger supported reload/restart
  -> fresh TLS handshake with SNI/hostname verification
  -> if PASS, continue rollout; if FAIL, isolate/controlled rollback
  -> update inventory/fingerprint and expiry metrics
```

With Certbot, a `deploy-hook` runs only after a successful renewal per tool contract. Production hooks should trigger a controlled deployment workflow rather than abruptly restarting all Tomcat nodes at once without draining or verification. Test failure cases: renewal failure, skipped hook, repeated hook runs, full disk, wrong permissions, and offline nodes.

## 12. Certificate Rollback: What May Be Reverted?

TLS rollbacks carry special constraints: not every prior certificate remains valid or safe.

| Scenario | Recovery Action |
|---|---|
| New bundle has wrong path/alias; old cert is unexpired and key is safe | Switch back to old release per procedure, reload/restart, and verify |
| New bundle lacks intermediate; key is valid | Fix candidate chain, validate, and redeploy; no need to rotate private key if uncompromised |
| Old certificate already expired | **Never** roll back to an expired certificate as normal operations; issue and deploy a valid one |
| Old private key compromised or certificate revoked | **Never** reuse suspected compromised keys/certs; rotate key, reissue, and follow incident response |
| Error affects only one Tomcat node | Drain node from LB, fix path/permissions/keystore, keep healthy nodes serving |
| Browsers show old cert after Tomcat backend updated | Inspect LB/CDN/proxy/SNI/TLS caches and public endpoint; do not roll back Tomcat before finding the true TLS terminator |

Document your rollback plan beforehand:

1. Who is authorized to swap certificates, trigger reloads, and adjust the LB.
2. Which prior certificate bundle is still valid, safe, where it lives, and how it is accessed.
3. How to drain traffic away from a failing node while fixing it.
4. Exact recovery commands/steps matching the **active Tomcat/LB version**.
5. How to verify post-rollback using fresh handshakes, SNI, and fingerprints.
6. When to stop rolling back and pivot to emergency reissuance.

Keep failed candidates briefly if needed for post-mortem, but never leave private keys in unprotected debug storage. Never paste private keys into tickets or CI artifacts as rollback evidence.

## 13. Monitoring and Expiration Alerts

Monitor at least two sources:

- **Certificate inventory:** expected certificates in issuance stores, including SAN, CA, serial, fingerprint, `notAfter`, and owner.
- **Live served certificates:** actual certificates presented by public endpoints and individual backends on fresh TLS handshakes.

These two can diverge if renewal ran while reload failed, an LB kept an old binding, or one node was skipped. Therefore, collect expiry metrics **from live endpoints**, not solely from disk files.

| Metric / Alert | Why It Matters |
|---|---|
| Days until expiry on public endpoints | Alerts before users hit expired certificate errors |
| Days until expiry on backend HTTPS | Catches forgotten internal certs in TLS re-encryption setups |
| Handshake error rate per listener/SNI | Spots cert/chain/algorithm or protocol incompatibilities |
| Certificate fingerprint/serial mismatch across nodes | Spots uneven rollouts |
| ACME renewal failures and last successful renewal | Catches broken pipelines long before expiry |
| LB unhealthy backends / 502, 503, 504 | Spots backend TLS faults impacting traffic |
| HTTP login/redirect errors post-deploy | Spots disrupted proxy, scheme, or cookie configs |

Configure tiered alert thresholds (e.g., 30 days, 14 days, 7 days) with clear escalation when renewals fail. For shorter-lived certificates, scale thresholds accordingly. Never route critical alerts solely to an unmonitored mailbox.

### 13.1. Should You Also Monitor Certificate Files?

Yes, for release-readiness checks. Example:

```bash
openssl x509 -in /etc/tomcat/tls/current/leaf.pem \
  -noout -enddate -fingerprint -sha256
```

This describes the file on disk, **not whether the active Connector has loaded it**. Pair it with live hostname+SNI checks on the active port.

## 14. Common Errors During Certificate Replacement

| Symptom | Possible Cause | First Check |
|---|---|---|
| `certificate has expired` | Expired leaf or chain cert, or skewed clock | Check `notAfter` of live served cert, chain, and clocks |
| `hostname mismatch` | SAN omits hostname, wrong SNI/host, or default cert hit | Run `-servername` and `-verify_hostname`; inspect `SSLHostConfig` and SAN |
| `unable to get local issuer certificate` | Server missing intermediate or client missing trust anchor | Run `-showcerts`; compare chain and client trust store |
| Tomcat fails to start HTTPS Connector | Key/cert mismatch, wrong permissions, bad keystore password/alias | Read TLS startup logs, compare public-key digests, check permissions/keystore |
| Tomcat runs yet still serves old cert | SSL config not reloaded, hitting another node/proxy, or wrong SNI config | Compare endpoint fingerprint with bundle; check listener/hop |
| Only older Java clients fail | JDK trust store, TLS protocol/cipher, chain, or algorithm mismatch | Test using exact JDK/client version and trust store |
| Only one backend returns 502 / SSL handshake failed | LB distrusts backend CA, hostname mismatch, or expired backend cert | Test LB → that backend TLS with matching trust and hostname |
| PEM cert valid yet `.p12` fails | Wrong alias, password, entry type, or chain during export | Run `keytool -list -v` and verify Tomcat `Certificate` config |
| ACME renewal succeeded yet public endpoint expired | Deploy hook/reload failed or updated wrong listener | Compare serial/fingerprint across files, LB, and every node |
| Cert change triggers login/redirect loops | Wrong proxy scheme/secure headers or changed cookie `Secure`/Domain/Path | Inspect redirect URLs, `Set-Cookie`, trusted proxies, and Context |
| IP test gets wrong cert while browser by hostname works | Tested without SNI | Re-test with DNS hostname/SNI and hostname verification |
| Only a few clients fail post-rollout | Missing intermediate, mTLS trust, client pinning, or new algorithm | Capture per-client handshake alerts; check policy and pinning |

Never troubleshoot by immediately disabling certificate verification or enabling deprecated protocols. Doing so hides root causes and opens security gaps. Isolate whether the fault sits in cert/chain/key, trust store, SNI, TLS protocol, or routing before changing configs.

## 15. Post-Deployment Verification Plan

A sound verification plan checks from **multiple vantage points**:

### A. Pre-Activation Checks

- [ ] SAN covers all expected hostnames and validity dates are sound.
- [ ] Private key matches leaf public key and has least-privilege permissions.
- [ ] Intermediate chain is complete and trust anchors suit supported clients.
- [ ] Checked Tomcat, JDK, Connector versions, and SSL reload/restart method.
- [ ] Certificate alias or PEM paths verified without mixing keys/certs across releases.
- [ ] Valid prior configuration and certificate retained if rollback is needed.

### B. Canary Node Checks

- [ ] Node drained/isolated ahead of connection-disrupting operations.
- [ ] TLS listener starts; Connector shows zero key/keystore load errors.
- [ ] Fresh handshake with SNI and hostname verification passes.
- [ ] Live served certificate serial/fingerprint matches candidate.
- [ ] Full certificate chain sent; supported Java clients and browsers connect.
- [ ] Readiness endpoints, login/session, and smoke tests pass.
- [ ] No increase in handshake failures, error rates, latency, or restart counts.

### C. Post-Traffic-Cutover Checks

- [ ] Public certificate verified across all key hostnames, ports, SNIs, and endpoints.
- [ ] Every HTTPS backend checked individually, not only via one VIP/load balancer.
- [ ] If using TLS re-encryption, public and backend chains/trust checked separately.
- [ ] Zero nodes still serving the old certificate past the approved transition window.
- [ ] `Secure` cookies, HTTPS redirects, and HTTP/2 or HTTP/1.1 verified as required.
- [ ] Expiry monitoring and renewal automation track **live served certificates**.
- [ ] Recorded version, fingerprint, timestamp, operator, and release gate results.

### D. Resilience Verification

- [ ] Can pull a failing TLS node from the pool without full service outage.
- [ ] Clear criteria on when rolling back is permitted vs. emergency reissue/rotation.
- [ ] Tested renewal dry-run and alert paths when CA challenges fail.
- [ ] No private keys, passwords, or sensitive cookies in logs, tickets, or unprotected artifacts.
- [ ] On-call operators have instructions for `s_client`, `curl`, `keytool`, and escalation.

## 16. Illustrative Scenario: Replacing Certificates on a Three-Node Tomcat Cluster

Suppose `portal.example.test` sits behind a load balancer, with TLS decrypted directly by three Tomcat backends `app-1`, `app-2`, and `app-3`; the LB simply distributes connections to those HTTPS backends. The current certificate expires in a few weeks, and a new CA-issued cert with matching SANs is ready.

1. Stage the new certificate release in protected storage; verify key/chain/SAN/expiry.
2. Confirm `SSLHostConfig` settings and the reload method on the Tomcat version running on all three nodes.
3. Drain `app-1`, install the new bundle at the target path, and activate SSL config using the approved method.
4. Connect directly to `app-1` over an authorized route sending SNI `portal.example.test`; verify hostname, trust chain, serial, and fingerprint.
5. Run login, API, and readiness smoke tests; return `app-1` to the LB and watch TLS errors and 5xx rates.
6. Repeat for `app-2` and `app-3`, preserving cluster capacity at each step.
7. From a client network, re-verify `https://portal.example.test/` through the LB and across secondary endpoints.
8. Confirm all three nodes serve the new certificate; log results and monitor expiry.

If TLS instead terminated directly at the **LB**, the procedure shifts: update only the cert binding on the LB, while still verifying backend connectivity and public HTTPS. That difference is why Step 1 must always identify **exactly where TLS terminates**.

## Conclusion

Replacing or renewing TLS certificates for Apache Tomcat applications is more than swapping `.pem` or `.p12` files. You must know where TLS terminates and verify the leaf certificate, SAN, private key, intermediate chain, trust store, and JDK/Connector compatibility. After activation, run fresh TLS handshakes with **SNI, hostname verification, and trust validation**, match served fingerprints, test APIs/business flows, and verify every node or listener. A resilient process combines early renewal schedules, monitored automation, staged rollouts, and a rollback plan that **never reuses expired certificates or compromised keys**. Only once the new certificate is confirmed on the right endpoint and all services behave properly is certificate replacement truly complete.
