# TLS certificate renewal operations

TLS certificates allow browsers to verify a server's identity when establishing HTTPS. Certificates have a limited validity period; if a certificate expires, has the wrong hostname, lacks an intermediate certificate, or is no longer accepted by the trust chain, the browser may reject the connection and users cannot access the application securely.

Certificate renewal is a multi-step operational process: inventorying endpoints, monitoring expiration dates, validating domain control, issuing the new certificate, deploying the private key and certificate chain, reloading server configuration, and verifying from the browser's perspective. A successful certificate issuance command does not prove that every server, CDN, load balancer, and subdomain is already serving the new certificate.

In browser security operations, the renewal process must maintain HTTPS continuity, protect the private key, preserve hostnames and the trust chain, and verify interactions with HSTS, `Secure` cookies, CORS, and API connections. This lesson focuses on TLS certificates for websites and APIs accessed by browsers; client certificates used for mutual TLS (mTLS) are covered where notable differences apply.

After this lesson, you will be able to:

- Build a certificate inventory and identify endpoints that require renewal.
- Explain the certificate lifecycle, SANs, CSRs, CAs, intermediate chains, and ACME challenges.
- Design controlled automated renewal with alerting and pre-deployment validation.
- Deploy new certificates without exposing private keys or causing HTTPS downtime.
- Verify that the certificate is served on the right SNI, hostname, IPv4/IPv6 addresses, and system nodes.
- Handle renewal failures, expired certificates, incorrect chains, and private key compromise incidents.

## 1. TLS certificate lifecycle

TLS server certificates are typically issued by a CA after verifying the organization or domain control according to the certificate type. A certificate contains the public key, verified identity, validity period, and usage attributes. The server holds the corresponding private key and uses it during the TLS handshake.

The operational lifecycle can be described as follows:

```mermaid
flowchart TD
    A[Inventory hostnames and endpoints] --> B[Monitor expiration and status]
    B --> C[Generate or select key and CSR]
    C --> D[CA validates domain / identity]
    D --> E[CA issues leaf certificate]
    E --> F[Verify SAN, validity, and chain]
    F --> G[Deploy cert, key, and chain]
    G --> H[Reload or roll out service]
    H --> I[Verify all endpoints and browsers]
    I --> J[Monitor and retain evidence]
    J --> B
```

Key stages:

| Stage | Tasks | Risk if skipped |
|---|---|---|
| Inventory | Identify hostnames, certificate types, CAs, key storage locations, and serving endpoints | Missing subdomains or nodes still serving old certificates |
| Monitoring | Track `notAfter`, renewal status, and job errors | Discovering issues only when browsers report an expired certificate |
| Authorization | Prove control over the domain or identity | CA refuses issuance or validates the wrong environment |
| Issuance | Generate CSR and receive the new certificate | Incorrect SAN, key usage, or validity period |
| Deployment | Install the leaf certificate, intermediate chain, and matching private key | Key mismatch, missing chain, or wrong SNI configuration |
| Verification | Inspect endpoints post-rollout and check browser behavior | Job reports success while one node still serves an old cert |
| Retirement | Revoke or remove old material according to policy | Old key continues to be used or secrets remain outside controlled scope |

### 1.1. Fields to inspect

Before renewing, understand certificate attributes:

- **Subject:** the identity recorded in the certificate. For modern web hostname verification, do not rely solely on the Common Name.
- **Subject Alternative Name (SAN):** contains the DNS names or IP addresses for which the certificate is valid. Browsers match the accessed hostname against the SAN.
- **Issuer:** the CA or intermediate CA that signed the certificate.
- **Validity:** the `Not Before` to `Not After` time window.
- **Public key:** the algorithm and key size used by the certificate.
- **Key Usage / Extended Key Usage:** permitted key purposes, such as `Digital Signature` and `TLS Web Server Authentication`.
- **Basic Constraints:** specifies whether the certificate is a CA certificate.
- **Signature Algorithm:** the signature algorithm used by the CA.

A wildcard `*.example.test` typically covers a single sub-label such as `api.example.test`, but does not cover `example.test` and does not cover multiple levels like `v2.api.example.test`. If the apex domain is needed, it must be included as a separate SAN entry.

The new certificate must match the actual hostnames, key types and algorithms supported by the system, intended usage, and CA/trust store requirements. Do not assume replacing a certificate will automatically fix misconfigured DNS or wrong SNI settings.

### 1.2. Distinguishing server certificates from client certificates

A server certificate is presented by the server so the browser can verify the server over HTTPS. A client certificate is used in mTLS so the server can verify the client; the browser or client application may need to select and present a client certificate when requested by the server.

Both certificate types use TLS, but they differ in purpose, EKU, managing principal, and distribution workflow. Do not use a server certificate in place of a client certificate if the CA did not issue it for that purpose. When renewing mTLS, check both server and client trust stores, not just the website certificate.

## 2. Building an inventory and renewal plan

A system may have multiple TLS termination points: CDN, load balancer, ingress controller, reverse proxy, web server, API gateway, origin servers, and internal endpoints. A single hostname can be served by multiple nodes or geographic regions.

A minimal inventory should record:

| Field | Content |
|---|---|
| Hostname/SAN | Domain names or IPs covered by the certificate |
| Endpoint | CDN, load balancer, ingress, reverse proxy, or server |
| Owner | Team responsible for operations |
| CA / issuance type | Public CA, private CA, wildcard, DV/OV/EV, or internal type |
| Fingerprint / serial | Identifier of the currently deployed certificate |
| Not Before / Not After | Validity start and end timestamps |
| Key location | Secret manager, HSM, filesystem, or key management service |
| Renewal method | ACME, internal CA workflow, or approved manual procedure |
| Challenge / validation | HTTP-01, DNS-01, TLS-ALPN-01, or other validation method |
| Deployment path | Where the certificate is installed and how services reload |
| Monitoring | Expiration alerts, job status, and endpoint health |

Also review low-traffic hostnames, redirect domains, secondary APIs, static asset domains, and login subdomains. Wildcard certificates must also have all usage locations documented because the private key's blast radius can span more than one endpoint.

### 2.1. Scheduling ahead of expiration

Do not wait until the expiration date to start renewing. Set a renewal window wide enough to handle DNS, CA, quota, approval, or rollout failures. Alert thresholds should be based on certificate lifetime, issuance frequency, and incident response time. For short-lived automated certificates, checks can start with a few weeks remaining; for long-lived certificates or manual approval workflows, plan earlier.

Include at least these thresholds:

- **Early notice:** the certificate has entered its renewal window.
- **Actionable warning:** the renewal job has not succeeded or few days remain on the certificate.
- **Critical alert:** the certificate is about to expire, an endpoint is serving an old serial/fingerprint, or renewal has failed repeatedly.

Monitor both `Not After` on the live serving endpoint and job status. A green job run does not guarantee every node received the new certificate; conversely, an endpoint currently serving a valid certificate does not prove automation is ready for the next cycle.

## 3. CSR, private keys, and certificate chains

### 3.1. Generating keys and CSRs

A CSR (Certificate Signing Request) contains the public key and information requesting certificate issuance. The private key is generated and kept on the requester's side; the CSR is sent to the CA. The CA does not need to receive the private key to sign a certificate.

Example generating an RSA private key and CSR with OpenSSL for illustration:

```bash
openssl req -new -newkey rsa:3072 -nodes \
  -keyout example.test.key \
  -out example.test.csr \
  -subj "/CN=example.test" \
  -addext "subjectAltName=DNS:example.test,DNS:www.example.test"
```

Depending on policy, ECDSA may be used with curves and parameters supported by the platform. The `-nodes` flag writes the private key without passphrase encryption in the output file; use it only in controlled environments and protect the file immediately upon creation. For production, prefer generating keys inside an HSM, KMS, or secret manager with appropriate access controls if the architecture supports it.

If reusing a key upon renewal, the new CSR must still match that key. If rotating the key, generate a new key and corresponding CSR; do not overwrite the old key before the new certificate is verified and successfully deployed. When an old key is suspected of compromise, you must rotate the key and handle it as a security incident rather than renewing with the same key.

### 3.2. Protecting private keys

A private key is a secret that can allow an attacker to impersonate the endpoint while the certificate remains valid and trusted. Operational principles:

- Restrict read permissions on private keys to required processes or operations groups.
- Never commit keys to Git, public container images, CI artifacts, or tickets.
- Never send keys over email/chat or print them into command logs.
- Encrypt at rest and enforce access control and auditing per organizational policy.
- Separate DNS challenge management permissions from private key access permissions where possible.
- Maintain a protected backup/restore process; ensure backups do not create uncontrolled copies.
- Rotate keys upon suspected exposure, trust boundary changes, or cryptographic policy schedules.

File permissions on Linux typically need to be restricted so only the TLS process or operations group can read them, such as `0600` for a private key where appropriate. Exact permissions depend on the service user and secret mounting mechanism; never set overly broad permissions just to avoid permission errors.

### 3.3. Verifying key-to-certificate match

You can compare the public key extracted from the private key and the certificate. Example for RSA/ECDSA using PEM public key format:

```bash
openssl pkey -in example.test.key -pubout -outform pem | openssl sha256
openssl x509 -in example.test.crt -pubkey -noout | openssl pkey -pubin -outform pem | openssl sha256
```

Both public key fingerprints must match. These commands only read the extracted public key; do not print the private key to the screen or logs.

### 3.4. Certificate chain

Servers typically send the leaf certificate together with the required intermediate certificates so browsers can build a trust path to a root CA accepted by the trust store. The root certificate usually does not need to be sent during the TLS handshake because browsers already have roots in their trust store.

The order in a full chain is usually the leaf certificate first, followed by subsequent intermediate certificates. Missing intermediates can prevent some clients from building the chain even when another browser still connects due to caching or separate intermediate fetching mechanisms.

Do not splice old and new certificates arbitrarily. Use the chain provided by the CA for that exact leaf certificate and verify with validation tools before deploying.

## 4. Automated renewal with ACME

ACME is a protocol allowing clients to automatically interact with a CA to create accounts, prove domain control, and request certificate issuance and renewal. Common clients can integrate with web servers, DNS providers, or orchestration systems.

Basic flow:

1. The client creates or uses a registered ACME account.
2. The client requests the CA to issue a certificate for a set of hostnames.
3. The CA issues a challenge to verify domain control.
4. The client completes the challenge.
5. The CA verifies and issues the certificate.
6. The client saves the certificate/key/chain and runs a deploy hook or updates secrets.
7. The system loads the new certificate and verifies endpoints.

### 4.1. HTTP-01

With HTTP-01, the client serves a challenge token at the following path on the hostname being verified:

```text
http://example.test/.well-known/acme-challenge/<token>
```

The CA accesses HTTP port 80. The challenge may need to succeed before redirects or special routing strip or alter the path. Verify that CDNs, reverse proxies, and load balancers forward challenge requests properly to the ACME client.

HTTP-01 is suitable for hostnames that can serve challenges over port 80. It cannot issue wildcard certificates.

### 4.2. DNS-01

With DNS-01, the client creates a TXT record under `_acme-challenge` to prove domain control. This method can be used for wildcard certificates and does not require opening an HTTP port on the endpoint.

```text
_acme-challenge.example.test TXT "<challenge-value>"
```

Check:

- The DNS provider API credential only has permission to modify the necessary zones/records.
- Secrets used for DNS automation are stored in a secret manager with auditing.
- The TXT record is published with the correct name and value.
- DNS propagation completes before CA verification.
- Old record cleanup does not accidentally delete a TXT record currently in use by another challenge.

DNS-01 can create overly broad permissions if an API token is granted permission to edit the entire DNS zone. Use narrowly scoped credentials, separate environments, and rotate tokens if leakage is suspected.

### 4.3. TLS-ALPN-01

TLS-ALPN-01 validates domains via a special TLS handshake on port 443 using an ALPN protocol designated for ACME. It fits architectures that directly control the TLS endpoint. Ensure load balancers or proxies do not drop or terminate the challenge protocol before it reaches the ACME client.

### 4.4. Using a staging environment during testing

CAs have issuance limits and may enforce rate limits. When developing automation, use the CA's staging endpoint if supported to test challenge and deployment flows without consuming production quotas or issuing certificates not trusted by browsers.

Staging certificates are typically not trusted by public trust stores. That is expected; never install a staging root onto production user machines just to make tests pass.

## 5. Designing a safe renewal workflow

A good automated process must manage issuance, deployment, and verification together. Automatically fetching a certificate while still requiring an operator to remember to reload the service can still lead to expiration.

### 5.1. Renewal job steps

| Step | Action | Success criteria |
|---|---|---|
| Preflight | Check DNS, challenge permissions, CA endpoint, and disk/secret storage | System is ready to perform renewal |
| Renew | Request a new certificate from the CA when entering the renewal window | Client receives the new cert and exits successfully |
| Validate | Check SAN, validity, issuer, EKU, chain, and key match | Certificate meets baseline requirements |
| Stage | Place new cert/key/chain in a versioned location or secret store | Files/secrets have correct permissions and contents |
| Deploy | Update configuration and reload/roll out the service | All instances load the new configuration |
| Verify | Connect externally using SNI and inspect the served certificate | Endpoint serves the new fingerprint with a valid chain |
| Notify | Send job status, new expiration, and any errors | Owners receive actionable results |

Steps must produce logs and status codes, but logs must never contain private keys, tokens, or unnecessary sensitive challenge data.

### 5.2. Scheduling and deploy hooks

Run the renewal client on a periodic schedule, such as a systemd timer, cron, platform scheduler, or certificate management controller. Clients typically determine which certificates are due for renewal; running the job periodically does not mean a new certificate is issued every run.

With Certbot, you can test the renewal flow using:

```bash
sudo certbot renew --dry-run
```

Inspect certificates managed by Certbot:

```bash
sudo certbot certificates
```

Only reload services after the certificate has actually been renewed and passed validation checks. A dedicated deploy hook can be configured, such as a script that tests configuration and reloads Nginx. The hook must return an appropriate exit code and log errors so monitoring can detect failures.

Do not perform blind restarts/reloads without verifying files and configuration first. A broken configuration can prevent the service from loading the new certificate or disrupt active connections.

### 5.3. Atomic deployment

To minimize disruption:

1. Save the new certificate, chain, and private key into a separate directory/version.
2. Verify certificate-key match, SAN, chain, and validity dates.
3. Verify server configuration points to the new files.
4. Run a configuration check command, such as `nginx -t` if using Nginx.
5. Update symlinks or secret references using the platform's atomic mechanism.
6. Perform a graceful reload or planned node-by-node rollout.
7. Verify individual nodes and public endpoints.

Do not delete the old certificate immediately when the new file is written. Retain the previous version for a controlled rollback window, while ensuring old private keys do not persist longer than policy allows. If the old key was compromised, do not keep it for rollback like a normal certificate; execute revocation and containment procedures instead.

### 5.4. Multiple nodes, CDNs, and load balancers

If TLS terminates at a CDN or load balancer, the certificate must be updated at that layer. The certificate on the origin server may differ from what the browser sees. If TLS terminates at multiple layers, clearly map each connection segment and define the CA/trust policy for each segment.

For multi-node rollouts, check serials or fingerprints from individual nodes or across regions. Some nodes may still serve the old certificate due to unsynchronized deployments, control plane caching, or separate SNI configurations.

## 6. Inspecting certificates before deployment

### 6.1. Reading certificate details

Use OpenSSL to inspect subject, issuer, validity, and SAN:

```bash
openssl x509 -in example.test.crt -noout \
  -subject -issuer -serial -dates -fingerprint -sha256 \
  -ext subjectAltName,keyUsage,extendedKeyUsage
```

Verify that the SAN includes every required hostname. Check `Not Before` and `Not After` in UTC, the issuer, and that EKU permits TLS server authentication.

You can check whether a certificate remains valid for at least 30 more days:

```bash
openssl x509 -in example.test.crt -checkend 2592000 -noout
```

The command returns exit code `0` if the certificate remains valid beyond the specified duration, and a non-zero exit code if it expires sooner or cannot be read. Adjust the number of seconds according to system alert thresholds.

### 6.2. Verifying the certificate chain

When you have the leaf file and intermediate chain provided by the CA:

```bash
openssl verify -purpose sslserver \
  -CAfile trusted-roots.pem \
  -untrusted intermediates.pem \
  example.test.crt
```

`trusted-roots.pem` must be the trust anchor appropriate for the environment under test. Do not use a self-created root to conclude that public browsers will trust the certificate.

### 6.3. Verifying which certificate an endpoint is serving

Connect with the SNI hostname:

```bash
openssl s_client -connect example.test:443 \
  -servername example.test \
  -showcerts -verify_return_error \
  -verify_hostname example.test < /dev/null
```

Check the presented leaf certificate, chain, verification result, and hostname. Flags may vary by OpenSSL version; if your tool version does not support `-verify_hostname`, use an equivalent mechanism supported by that version and verify the SAN separately.

SNI is critical when a single IP address serves multiple hostnames. If `-servername` is omitted, the server may return a default certificate that differs from what browsers receive when accessing the real domain.

### 6.4. Comparing fingerprints

Record the SHA-256 fingerprint of the new certificate and compare it with the certificate served after rollout. A fingerprint is a certificate identifier, not a secret. Do not compare private keys by printing key contents to logs.

## 7. Verifying from the browser perspective

After deployment, open the website via its actual hostname over HTTPS. Inspect certificate details in the browser's security UI or the Security/Network details section of DevTools, depending on the browser.

Points to verify:

- The browser displays no certificate warnings.
- The hostname in the URL is covered by the SAN.
- The certificate is valid and the chain builds to an accepted trust anchor.
- Intermediate certificates are served completely by the server.
- The connection uses a TLS version and cipher suite meeting the baseline.
- HTTP-to-HTTPS redirects operate as designed.
- APIs, WebSockets, fonts, scripts, and other resources still load.
- `Secure` cookies continue to be sent in the proper context.
- HSTS continues to be enforced after the browser receives the policy over HTTPS.

Test in at least one representative browser from the product's support matrix. Browsers and OSes have differing trust stores and update behaviors; a machine with cached intermediates or a custom trust store does not represent all users.

### 7.1. HSTS and expired certificates

HSTS requires browsers to use HTTPS for the host while the policy is active. If a certificate expires or becomes invalid, users may have no normal way to bypass warnings, depending on HSTS state and browser. Therefore, expiration monitoring and certificate rollout must complete before expiry.

Renewing a certificate does not automatically remove or change HSTS. After renewal, verify HTTPS responses still include `Strict-Transport-Security` with the `max-age` and `includeSubDomains`/preload scope matching the baseline.

### 7.2. TLS and other browser mechanisms

After replacing a certificate, verify mechanisms that depend on HTTPS:

- `Secure` cookies and login flows.
- CORS between frontend and API across different hostnames.
- CSP `connect-src` if endpoints or schemes changed.
- `wss://` WebSockets and real-time connections.
- Service Worker registration and caches if origins or redirects changed.
- Mixed content, ensuring resources are not requested over HTTP.

A valid certificate is a prerequisite for HTTPS; it does not replace user authentication, authorization, or other browser policies.

## 8. Monitoring and alerting

Monitoring must inspect both certificate metadata and live endpoints. You can use TLS scanners, synthetic probes, certificate monitoring tools, or scheduled scripts.

Signals to track:

| Signal | Meaning |
|---|---|
| Days to expiry / `Not After` | Time remaining before certificate expiration |
| Renewal job exit status | Whether the job ran and completed successfully |
| Last successful renewal | Most recent successful renewal timestamp |
| Served serial/fingerprint | Which certificate the endpoint is currently presenting |
| SAN mismatch | Whether the accessed hostname is in the SAN |
| Chain verification | Whether clients can build a valid trust chain |
| TLS handshake health | Whether the endpoint completes TLS handshakes |
| Node/region coverage | Whether all nodes and regions serve the planned certificate consistently |
| Challenge status | Whether DNS/HTTP/TLS challenges completed |

Configure alerts based on remaining validity, job status, and endpoint checks. Alerts must include an owner, priority level, action guidance, and a link to a runbook. Do not send private keys or challenge secrets through alerting systems.

### 8.1. Checking multiple endpoints

For each hostname, check:

- Both IPv4 and IPv6 if DNS publishes both.
- Each important region or edge/CDN POP.
- Each listener or SNI mapping when one IP serves multiple domains.
- Origin servers if separate TLS is used between CDN and origin.
- Secondary hostnames and redirect domains.

DNS round-robin may return multiple addresses; a single successful check may hit only one node. Use monitoring capable of checking each IP address or region individually while still sending the proper SNI hostname.

### 8.2. Certificate Transparency

Public certificates are typically logged to Certificate Transparency logs according to CA/browser ecosystem policies. Monitoring CT logs helps detect new certificates issued for the organization's hostnames outside expected workflows. CT monitoring is a supplemental detection layer; it does not replace inventory, expiration tracking, endpoint checks, or private key controls.

## 9. Troubleshooting renewal issues

| Symptom | Possible cause | Remediation |
|---|---|---|
| ACME HTTP-01 fails | Port 80 blocked, challenge path redirected, or wrong proxy routing | Check DNS, firewall, and the `/.well-known/acme-challenge/` path |
| DNS-01 not verified | Wrong TXT record, slow propagation, insufficient API credentials | Check record name, TXT value, TTL, propagation, and token permissions |
| CA rejects certificate | Domain validation, CAA, quota, or invalid CSR data | Read CA error, check CAA/SAN/CSR, and use staging when testing |
| New certificate has wrong hostname | SAN missing domain or wrong profile used | Do not deploy; create CSR/order with correct SAN and reissue |
| Private key mismatch | Paired wrong key with leaf certificate | Compare public key fingerprints and select the matching pair |
| Browser reports untrusted chain | Missing intermediate, wrong chain order, or untrusted CA | Install the full chain provided by the CA and verify against an appropriate trust store |
| Some nodes still serve old certificate | Unsynchronized rollout or differing listener/SNI | Check individual nodes, serials/fingerprints, and load balancer configuration |
| Reload fails | Invalid config, file permissions, or invalid path | Run config test, check permissions, and inspect service logs before rolling out again |
| New certificate not visible to browsers | CDN/edge not updated or cache/control plane out of sync | Check TLS termination points and individual regions |
| Renewal job does not run | Timer/scheduler, permissions, or expired secret | Check schedule, logs, service account permissions, and ACME/DNS credentials |

### 9.1. Certificate expiring soon while renewal fails

Prioritize keeping the endpoint operational while restoring the workflow:

1. Identify the exact expiring hostname and endpoint.
2. Read ACME client logs and pinpoint the failing step: account, challenge, CA, storage, or deploy.
3. Verify DNS/CAA, challenge routes, and that credentials have required permissions.
4. Use staging to verify challenge fixes if possible.
5. Request production certificate issuance once the test flow succeeds.
6. Verify SAN, key match, and chain before deploying.
7. Roll out and verify the served certificate across endpoints.
8. Monitor the new expiry and confirm schedulers/deploy hooks are working again.

Do not make broad DNS or firewall changes just to pass a challenge without understanding the impact. Document changes and coordinate with infrastructure owners.

### 9.2. Expired certificate

If a certificate has already expired, browsers may reject HTTPS connections. Issue a new certificate or reissue via a valid CA, deploy the full chain, and verify endpoints. If HSTS is active, do not tell users to bypass warnings; fix the certificate server-side to restore trust.

If multiple nodes exist, identify which nodes are still serving the old certificate. With CDNs, inspect certificates at the edge and control plane update status. Communicate incident updates through approved operational channels; never send users unverified alternative URLs.

### 9.3. Private key compromised or suspected compromise

This is a security incident, not a routine renewal:

1. Identify potentially affected certificates, hostnames, systems, and timeframes.
2. Generate a new private key in a secure environment; never reuse the suspected key.
3. Request a new certificate with the new key.
4. Deploy the new certificate across all endpoints and verify fingerprints.
5. Request the CA to revoke the old certificate following proper procedures.
6. Delete or quarantine copies of the old key per incident response procedures, preserving necessary evidence.
7. Review audit logs, secret access, and pipelines to locate the source of exposure.
8. Monitor revocation status and clients that may still trust the old certificate depending on ecosystem mechanisms.

Do not assume revocation takes effect instantaneously and uniformly across all browsers. Revocation checking mechanisms and behavior when OCSP/CRL are unavailable vary by browser and operating system. Therefore, rotating the key, deploying the new certificate, and containment are priority actions.

## 10. Rollback and change management

Before rollout, record the currently served certificate: serial, fingerprint, SAN, issuer, and validity period. Prepare a plan to revert to the previous configuration if an error stems from server configuration or deployment. Rollbacks must be scoped and monitored.

If the new certificate is valid but the application fails to load it due to configuration errors, you may briefly restore the previous configuration provided the old certificate is still valid and its private key has not been revoked or suspected of compromise. If the old certificate is expired, its key was compromised, or the CA has revoked it, do not roll back to old material; fix the deployment or reissue a certificate safely.

Every change must record:

- Operator/automation identity and timestamp.
- Old and new certificate serials/fingerprints.
- Updated hostnames and endpoints.
- Results of config test, reload, and TLS probes.
- Results of browser verification.
- Any exceptions, errors, and rollback actions taken.

## 11. Guided hands-on exercises

Perform these on test domains and infrastructure you control. Never attempt to expire production certificates or modify DNS for domains you do not manage.

### Exercise A: Certificate inventory

1. Select a staging hostname.
2. Use `openssl s_client` with SNI to retrieve the currently served certificate.
3. Use `openssl x509` to read subject, issuer, serial, SAN, and validity dates.
4. Record the SHA-256 fingerprint and tested endpoint.
5. Cross-check the hostnames in the SAN against the URL.

Expected outcome: an inventory record containing hostname, endpoint, serial, fingerprint, issuer, and `Not After`.

### Exercise B: Test renewal flow with ACME staging

1. Install an ACME client in a lab environment.
2. Use the CA's staging directory and a test domain.
3. Complete HTTP-01 or DNS-01 depending on your infrastructure.
4. Inspect challenge logs and the issued certificate.
5. Re-run the dry-run workflow if supported by the client.

Expected outcome: verified that automation can complete the challenge and obtain a test certificate without affecting production.

### Exercise C: Verify chain and key match

1. Obtain the lab certificate, intermediate chain, and private key.
2. Compare the public key fingerprints extracted from the key and certificate.
3. Run `openssl verify` with the appropriate trust anchor.
4. Intentionally pick the wrong key or omit the intermediate in a test copy.
5. Observe verification errors and document how to recover.

Expected outcome: able to explain how a key mismatch differs from an incomplete chain.

### Exercise D: Post-deployment verification

1. Deploy a new certificate to a staging endpoint.
2. Check configuration and reload the service.
3. Use an SNI probe to check the serial/fingerprint externally.
4. Open the website in a browser and confirm there are no certificate warnings.
5. Check APIs, WebSockets, and HTTPS redirects if the application uses them.

Expected outcome: proven that the endpoint actually serves the new certificate and browser features continue working.

## 12. Renewal operations checklist

- [ ] Inventory includes hostname, SAN, endpoint, owner, CA, and key storage location.
- [ ] Monitoring tracks expiry, renewal jobs, and currently served certificates.
- [ ] Renewal window allows sufficient time for challenges, approvals, and rollout.
- [ ] Private keys are protected and do not appear in logs, Git, or tickets.
- [ ] CSR and SAN cover exact hostnames; EKU and key usage are appropriate.
- [ ] ACME challenges and DNS credentials have least-privilege permissions.
- [ ] New certificate matches the private key and chain verification succeeds.
- [ ] Server configuration is tested before reload/rollout.
- [ ] Every node, region, CDN, and SNI endpoint serves the new certificate.
- [ ] Browser verifies HTTPS successfully; HSTS and application resources continue to work.
- [ ] Alerts and deploy hooks have owners, logging, and error checks.
- [ ] Procedures exist for expired certificates, key compromise, and rollback.
- [ ] Operational evidence contains no private keys, tokens, or challenge secrets.

TLS certificate renewal is complete when the new certificate has been properly issued, the private key is protected, all relevant termination points have loaded the configuration, and browsers verify connections to the expected hostname. Tracking expiration dates, automating challenges, and verifying post-rollout help maintain continuous HTTPS, protect user sessions, and reduce outage risk from expired certificates or unsynchronized deployments.
