# Certificate Warnings: Understanding and Handling HTTPS Certificate Alerts

## 1. What Does a Certificate Warning Mean?

When accessing a website over HTTPS, the browser establishes a TLS connection and checks the digital certificate provided by the server. The certificate helps verify that the server presents an identity matching the hostname the user is accessing while establishing a trust basis for the encrypted channel.

If the browser cannot verify the certificate, it may display a warning page such as “Your connection is not private”, “Potential Security Risk Ahead”, or an equivalent message. Exact wording and error codes vary by browser.

A **certificate warning** means the browser cannot fully confirm the endpoint's TLS identity under its current trust policy. TLS may have negotiated encryption parameters, but the browser rejects the peer's identity and therefore normally blocks continuing to exchange application data. An attacker on the path could impersonate the endpoint and read or alter data if the user bypasses the warning.

Not every warning proves a website is under attack. Causes can include an expired certificate, a hostname mismatch, a missing intermediate certificate, an inaccurate device clock, unsynchronized CDN/load balancer configuration, a captive portal, or corporate network TLS inspection. Regardless of the cause, never bypass a warning on a real website before identifying and resolving the issue.

In the browser security module, certificate warnings connect to TLS, certificate chains, hostname verification, HSTS, secure cookies, origins, and security headers. This lesson explains how browsers evaluate certificates, common errors, and a safe diagnostic workflow.

After this lesson, you will be able to:

- Explain the basic steps browsers use to verify a TLS certificate.
- Identify hostname/SAN, expiration, trust chain, and certificate authority errors.
- Distinguish configuration errors from indicators that may point to MITM.
- Understand how HSTS makes browser handling of certificate errors stricter.
- Inspect certificates using browsers, `curl`, and OpenSSL.
- Establish workflows for certificate issuance, renewal, deployment, and monitoring.

## 2. How Does the Browser Verify Certificates in TLS?

When connecting via HTTPS, the server sends its certificate during the TLS handshake. The browser inspects the certificate and certificate chain before trusting the server's identity.

High-level flow:

```text
User opens https://shop.example.com
                 │
                 ▼
Browser initiates TLS handshake
                 │
                 ▼
Server sends certificate and intermediate chain
                 │
                 ▼
Browser checks hostname, validity,
signature, usage, and trust chain
                 │
          ┌──────┴──────┐
          │             │
          ▼             ▼
        Valid        Invalid
          │             │
          ▼             ▼
Continue TLS      Display certificate
handshake         warning / block connection
          │
          ▼
HTTPS channel established
```

Primary checks include:

1. **Hostname verification:** whether the certificate is valid for the hostname in the URL.
2. **Validity period:** whether the current time falls between `Not Before` and `Not After`.
3. **Trust chain:** whether the certificate chains to a root CA trusted by the trust store.
4. **Signature and algorithms:** whether signatures, keys, and algorithms meet browser policy.
5. **Extended Key Usage and constraints:** whether the certificate was issued for TLS server authentication and adheres to relevant constraints.
6. **Revocation/status:** whether the browser detects a revoked certificate or invalid status via the mechanisms it uses.

Browsers may differ in trust stores, algorithm policies, Certificate Transparency requirements, and how they handle revocation status queries. Consequently, the same endpoint can sometimes behave differently across machines or browsers.

### 2.1 Encryption Does Not Equal Server Authentication

TLS provides an encrypted channel and authenticates the endpoint when certificate verification succeeds. If the browser displays a certificate warning, users must not assume the connection is still safe merely because an icon or protocol shows HTTPS.

An attacker can establish an encrypted TLS connection to themselves. What must be verified is whether the identity in the certificate matches the hostname and whether the chain is trusted.

## 3. Important Components of a Certificate

A server certificate typically contains:

| Field | Meaning |
| --- | --- |
| Subject | Identity described by the certificate; may contain organization/hostname information depending on certificate type. |
| Subject Alternative Name (SAN) | List of DNS names or IP addresses protected by the certificate. |
| Issuer | The CA that directly signed the certificate. |
| Not Before / Not After | Time interval during which the certificate is valid. |
| Public key | Public key used in the corresponding TLS mechanism. |
| Signature algorithm | Algorithm used by the CA to sign the certificate. |
| Extended Key Usage (EKU) | Intended usage, such as TLS Web Server Authentication. |
| Basic Constraints | Indicates whether the certificate is a CA certificate and related constraints. |

### 3.1 SAN and Hostname Verification

For modern websites, browsers check the hostname against the Subject Alternative Name (SAN). For example, if a certificate has SANs:

```text
DNS:shop.example.com
DNS:www.example.com
```

then the certificate can be valid for those two hostnames, provided other checks also pass.

If a user visits `api.example.com` while the certificate only contains `shop.example.com`, the browser reports a hostname mismatch error. Sharing the same parent domain does not automatically make a certificate valid.

Do not rely on Common Name (CN) as a substitute for SAN in modern deployments. Certificates for HTTPS must include SANs matching the actual hostnames.

### 3.2 Wildcard Certificates Have Limited Scope

A certificate with SAN `*.example.com` typically covers one sub-label such as `shop.example.com` or `api.example.com`. It does not cover `example.com` nor multiple levels such as `a.shop.example.com`.

If a system serves both the root domain and subdomains, list all appropriate DNS names in the SAN or issue separate certificates.

### 3.3 Scheme, Host, and Port

A certificate verifies hostname identity, not a specific URL path. `https://shop.example.com/orders` and `https://shop.example.com/profile` share the same hostname; certificates do not restrict access by path.

Ports are also not listed as part of a DNS SAN. Browsers verify the hostname in the URL and TLS rules; whichever port an application listens on does not turn a hostname-mismatched certificate into a valid one.

## 4. Certificate Chains and CA Trust

Browsers normally do not trust a server certificate simply because the server sends it. The browser must build a valid signature chain to a root CA present in the trust store used by the browser/OS.

A common chain:

```text
Root CA (trusted by trust store)
          │ signs
          ▼
Intermediate CA
          │ signs
          ▼
Leaf certificate (shop.example.com)
          │
          ▼
TLS server
```

Servers usually need to send the leaf certificate together with required intermediate certificates. Root certificates are generally already in the client's trust store and do not need to be sent by the server.

### 4.1 Missing Intermediate Certificate Errors

If a server sends only the leaf certificate and omits intermediates, some clients may fail to build a complete chain. Certain browsers or operating systems may retrieve intermediates from cache or additional fetching mechanisms, causing the error to appear only on some devices.

Do not rely on a client's ability to auto-fetch intermediates. Server/CDN configurations should serve the complete intermediate chain as required by the CA.

### 4.2 Self-Signed Certificates

Self-signed certificates are not trusted by public trust stores by default. They may be suitable for labs or internal networks where an internal CA is intentionally installed and managed, but arbitrary self-signed certificates trigger warnings for users.

For production public websites, use certificates from CAs trusted by browsers. For internal systems, use a private PKI with secure root CA distribution and lifecycle management.

### 4.3 Trust Stores Differ Across Devices

Browsers may use their own trust store or rely on the operating system's trust store. Older machines may lack newer root CAs; corporate devices may have private root CAs installed; containers or server runtimes may have a different CA bundle than user machines.

Therefore, test errors across multiple environments and verify the client's actual trust store. Never fix the problem by asking everyone to install an unknown root CA.

## 5. Common Types of Certificate Warnings

Exact wording varies by browser, but warnings can be grouped by cause:

| Error Group | Example Code/Message | Common Cause |
| --- | --- | --- |
| Hostname mismatch | `NET::ERR_CERT_COMMON_NAME_INVALID` or equivalent | SAN does not include the accessed hostname; CDN/SNI selected the wrong certificate. |
| Expired or not-yet-valid certificate | `NET::ERR_CERT_DATE_INVALID` | Certificate passed `Not After`, has not reached `Not Before`, or client clock is wrong. |
| Untrusted CA | `NET::ERR_CERT_AUTHORITY_INVALID` | Self-signed, missing chain, root CA absent from trust store, or untrusted TLS inspection. |
| Revoked certificate | Revoked certificate error | CA revoked the certificate, e.g., due to private key leak or misissuance. |
| Invalid chain | Authority/issuer/chain error | Missing intermediate, invalid signature, or chain cannot build to a trusted root. |
| Unacceptable algorithm or key | Weak signature/key or policy error | Certificate uses an algorithm, key size, or parameters failing current policy. |
| Additional policy errors | Certificate Transparency or constraint error | Certificate fails corresponding browser/CA policies. |

The codes above are examples, not an exhaustive list or universal standard across all browsers. Inspect both the error code and the certificate details in the browser.

### 5.1 Hostname Mismatch

Example:

- User visits `https://store.example.com`.
- Server sends a certificate with only SAN `DNS:api.example.com`.
- Browser rejects it because the identity does not match the hostname.

Typical causes include:

- Virtual host/SNI configuration selecting the wrong certificate.
- CDN or load balancer not yet bound to a certificate for a new hostname.
- DNS pointing to an old server.
- Certificate issued without SAN for the root domain or subdomain.
- Redirect leading to a hostname not covered by the certificate.

Fix this by issuing a certificate with the proper SAN and attaching the right certificate to the endpoint serving that hostname. Never tell users to visit a different hostname just to avoid a warning while the official product URL remains broken.

### 5.2 Certificate Expired or Not Yet Valid

Certificates have a validity period. If a server forgets to renew, the browser rejects the expired certificate. If a certificate has `Not Before` in the future, the CA/server may have issued or deployed at the wrong time; also check the client machine's clock.

Do not fix this by turning back the system date to bypass the warning. Verify system time against a reliable time source and issue/deploy a valid certificate.

### 5.3 Authority Invalid or Self-Signed

The browser may fail to build a trust chain because:

- The server sent a self-signed certificate.
- The server omitted an intermediate certificate.
- The root CA is not trusted by the trust store.
- The device uses an outdated CA bundle.
- A proxy/TLS inspection device replaced the certificate with an internal CA not properly installed.

Inspect the issuer and chain in the certificate viewer. Never install root CAs from unverified popups, emails, or websites.

### 5.4 Revocation and Certificate Status

A CA can revoke a certificate before expiration, for example if the private key leaked or the certificate was misissued. CRL and OCSP are common mechanisms for distributing revocation status; some servers use OCSP stapling to include signed status during TLS.

Browsers differ in how they check revocation, cache results, and respond when the checking service is unreachable. Not every browser hard-fails whenever a responder fails to reply. When an explicit revoked warning occurs, treat it as a serious incident and replace the certificate per CA procedures.

## 6. System Clocks and Environmental Issues

A valid certificate can still be rejected by the browser if the device's time is significantly wrong. Check:

- OS date, time, and time zone.
- Automatic time synchronization via a reliable NTP source.
- Whether VMs, containers, or embedded devices preserve accurate time after reboot.
- Whether server clocks and certificate issuance systems are synchronized.

If multiple independent HTTPS websites show date-invalid errors on one machine, check the machine's clock and trust store first. If only a single hostname fails, prioritize inspecting the certificate served by that endpoint.

### 6.1 Public Wi-Fi Captive Portals

Some Wi-Fi networks require users to log in via a captive portal. Before authentication, the network may intercept or redirect requests. When the user opens an HTTPS website, the browser may encounter a certificate mismatch because the portal returns its own certificate instead of the website's certificate.

Do not enter passwords or payment details through a certificate warning page. If a captive portal is suspected:

1. Open a non-sensitive HTTP connectivity check page used by the OS/browser, or the network provider's official instructions page.
2. Complete Wi-Fi login through the legitimate portal.
3. Close the warning tab and revisit the HTTPS website via its official URL.
4. If the warning persists, stop accessing it and check the network/device.

### 6.2 Enterprise TLS Inspection

Some organizations use proxies for TLS inspection. The proxy generates a new certificate for the website and signs it with the organization's private CA. If the device is managed and the root CA is installed through official IT channels, the browser may trust that chain.

If the certificate issuer unexpectedly changes to an unfamiliar CA, especially on public networks or personal devices, do not install that CA yourself. Verify with IT through an independent communication channel.

## 7. How Does HSTS Protect HTTPS?

## 7. How Does HSTS Protect HTTPS?

**HTTP Strict Transport Security (HSTS)** is a response header instructing the browser to access a hostname only over HTTPS for a specified duration. Example:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

When a browser receives a valid header over an HTTPS connection free of certificate errors, it remembers the policy and upgrades subsequent HTTP accesses to HTTPS for the duration of `max-age`.

HSTS helps mitigate:

- Users typing or opening `http://` URLs and getting downgraded.
- Network attackers intercepting HTTP-to-HTTPS redirects.
- Users being directed to an unencrypted HTTP version.
- Users bypassing certificate errors on a hostname under HSTS.

### 7.1 HSTS Makes Certificate Errors Stricter

When a hostname has an active HSTS policy (cached or in the preload list), the browser must treat certificate errors as non-bypassable in the usual manner. Users are not offered an option to proceed unsafely as on some standard certificate error pages.

This protection is deliberate: if users could click through certificate errors, an attacker could exploit misconfigurations or MITM to trick them into continuing.

Therefore, enabling HSTS raises TLS operational requirements. An expired certificate, hostname mismatch, or broken chain can lock all users out of the hostname until the server is fixed.

### 7.2 HSTS Does Not Issue Certificates or Fix TLS

HSTS only instructs the browser to use HTTPS and enforces strict policy. It does not:

- Issue or renew certificates.
- Make a wrong-hostname certificate valid.
- Replace a complete certificate chain.
- Fix TLS protocol/cipher configurations.
- Protect hostnames not yet under policy if a user visits via HTTP for the first time and the hostname is not preloaded.

HSTS must accompany valid certificates and reliable renewal workflows.

## 8. Directives of Strict-Transport-Security

Example:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

| Directive | Meaning |
| --- | --- |
| `max-age` | Duration in seconds for which the browser remembers the HSTS policy. |
| `includeSubDomains` | Applies the policy to subdomains of the hostname sending the header. |
| `preload` | Token indicating intent/eligibility to join the preload program; the token itself does not automatically add the domain to browser preload lists. |

### 8.1 max-age

`max-age=31536000` equals roughly one year. If the browser receives a new policy from a valid HTTPS response, the expiration timer is updated to the new value.

`max-age=0` is used to instruct the browser to delete the stored HSTS policy for that hostname. This header must also be sent over valid HTTPS; once a certificate is broken and the browser refuses to connect, you cannot rely on a plain HTTP response to clear the policy.

### 8.2 includeSubDomains

When `includeSubDomains` is used, every subdomain under the hostname must serve valid HTTPS. This can affect:

- Legacy subdomains without certificates.
- Internal services running HTTP only.
- Mail/webmail servers or control panels.
- Staging, test systems, and legacy appliances.
- Services operated by third parties.

Only enable `includeSubDomains` after inventorying and confirming that every subdomain in scope reliably supports HTTPS.

### 8.3 Preload

Some browsers ship a built-in HSTS preload hostname list. Hostnames on the list are treated as HSTS by the browser even before a user's first visit.

The `preload` token in the header does not automatically place a website on the preload list. The site owner must meet the preload program's criteria, submit a registration through the program's process, and maintain HTTPS across the entire declared scope.

Removing a hostname from the preload list does not take effect immediately across all browser versions. Treat preloading as a long-term operational commitment, not a trial toggle.

### 8.4 HSTS Is Trusted Only Over HTTPS

Browsers ignore `Strict-Transport-Security` if the header is delivered over an insecure HTTP connection. This prevents a network attacker from injecting a fake policy or instructing the browser to clear a policy over HTTP.

## 9. Safe HSTS Rollout

Do not enable `includeSubDomains` and `preload` before understanding every hostname. You can roll out in phases:

1. Ensure the primary hostname has a valid certificate and automated renewal.
2. Migrate all traffic to HTTPS and verify HTTP → HTTPS redirects.
3. Start with a short `max-age` during testing, such as a few minutes or hours.
4. Monitor certificate errors, subdomains, and third-party integrations.
5. Increase `max-age` once stable.
6. Add `includeSubDomains` only after all subdomains are ready.
7. Consider `preload` only after meeting criteria and accepting the long-term commitment.

Initial stage example:

```http
Strict-Transport-Security: max-age=300
```

Example after the system stabilizes:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Short test values should only be used during controlled rollouts. Once a long-lived policy reaches browsers, rollback can take time because clients retain the received policy.

## 10. What Should Users and Operators Do When Seeing a Certificate Warning?

For a real website, the safe action is to halt sensitive actions and determine the cause before proceeding.

### 10.1 If You Are a User

1. Do not enter passwords, OTP codes, payment details, or personal data on a warning page.
2. Verify that the hostname in the address bar matches the intended website.
3. Check the device's date/time and network connection status.
4. If on public Wi-Fi, verify captive portal access through official instructions.
5. Retry over another trusted network if possible.
6. Contact the website owner or IT department via pre-established channels, not using contact details shown on the warning page.

Do not install certificates, root CAs, or extensions suggested by a warning page. A legitimate website must fix its server/CA configuration if its certificate is broken.

### 10.2 If You Operate the Website

1. Record the hostname, timestamp, browser, OS, and error code.
2. Inspect the certificate actually served by the endpoint, including SAN, validity dates, issuer, and chain.
3. Check SNI, virtual hosts, CDNs, load balancers, and every node in the cluster.
4. Check DNS and redirect chains.
5. Verify whether the error occurs across multiple networks and devices or in a single environment.
6. Renew/reissue the certificate or fix the chain/configuration and retest.
7. Monitor for errors after deployment; if private key compromise is possible, execute revocation and key/certificate replacement procedures.

## 11. Inspecting Certificates in the Browser

Browsers provide an interface to view certificates and connection details. Menu names vary by browser/version, but the general workflow is:

1. Open the website over HTTPS.
2. Select the site information control icon next to the address bar.
3. Open Connection/Security or Certificate details.
4. Inspect Subject/SAN, Issuer, Validity, and certification path if provided by the browser.
5. Compare SAN with the opened hostname.
6. Check expiration dates, intermediate CAs, and the root CA.

On a warning interstitial page, browsers may provide a button to inspect certificate details or error codes. You do not need to proceed past the warning to view that information.

### 11.1 Questions When Reading a Certificate

- Does the hostname in the URL appear in the SAN?
- Has the certificate expired or not yet reached its start date?
- Is the Issuer the organization's expected CA?
- Does the chain include sufficient intermediate certificates?
- Does the certificate have appropriate TLS server usage?
- Was the certificate unexpectedly signed by an unfamiliar private CA?
- Are multiple hostnames behind the same CDN receiving the wrong certificate?

If the browser shows only part of the chain, use client-side TLS inspection tools or monitoring systems to inspect the chain sent by the server.

## 12. Inspecting with curl and OpenSSL

Command-line tools help inspect endpoints independently of the browser UI. They do not replace browser testing because trust stores, policies, and behaviors can differ.

### 12.1 curl

Check the connection and certificate:

```bash
curl -Iv https://shop.example.com/
```

`-I` requests response headers, `-v` prints detailed connection information. If the certificate is invalid, `curl` normally aborts with a TLS verification error rather than downloading content.

Never use `-k` or `--insecure` to declare an endpoint safe. Those options bypass certificate verification and are useful only for controlled diagnostics when you understand the risk.

### 12.2 OpenSSL s_client

Check the certificate chain and hostname:

```bash
openssl s_client \
  -connect shop.example.com:443 \
  -servername shop.example.com \
  -showcerts \
  -verify_return_error \
  -verify_hostname shop.example.com
```

Options:

- `-connect`: target address and port.
- `-servername`: sends SNI so the server picks the certificate for the right hostname.
- `-showcerts`: displays the certificates sent by the server.
- `-verify_return_error`: returns a verification error instead of continuing to print details.
- `-verify_hostname`: checks the hostname against the certificate.

If `-servername` is omitted, a server using virtual hosting may send the default certificate for another hostname, producing misleading diagnostic results.

### 12.3 Checking Certificate Dates and SAN

You can save the leaf certificate from OpenSSL output and inspect it:

```bash
openssl x509 -in server-cert.pem -noout -subject -issuer -dates -ext subjectAltName
```

The output confirms Subject, Issuer, validity dates, and SANs. To evaluate the full chain, inspect both the intermediate certificates and the trust store used by the client.

### 12.4 Trust Store Differences

`curl`/OpenSSL may use their own CA bundle. Browsers may use the browser's or OS's trust store. Therefore:

- `curl` succeeding does not guarantee all browsers trust the certificate.
- `curl` failing does not automatically prove browsers will fail.
- Results must be cross-checked against real browsers, devices, and networks.

## 13. Configuring HSTS on the Server

HSTS is sent as an HTTP response header over HTTPS. It should be placed at a layer capable of applying it consistently across the hostname's responses.

### 13.1 Nginx

Example on an HTTPS virtual host:

```nginx
server {
    listen 443 ssl;
    server_name shop.example.com;

    add_header Strict-Transport-Security "max-age=31536000" always;

    # TLS certificate and application configuration
}
```

Only add `includeSubDomains` after inventorying all subdomains:

```nginx
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
```

Check `add_header` inheritance rules across `http`, `server`, and `location` blocks. If a `location` defines its own `add_header`, headers from parent blocks may not be inherited as expected.

### 13.2 Apache HTTP Server

Example:

```apache
Header always set Strict-Transport-Security "max-age=31536000"
```

Ensure `mod_headers` is enabled and the directive sits inside the appropriate HTTPS virtual host. Avoid emitting HSTS for hostnames not yet ready for HTTPS or accidentally applying a parent domain's policy to an out-of-scope host.

### 13.3 Java Applications

The header can be set in a shared security filter:

```java
response.setHeader(
    "Strict-Transport-Security",
    "max-age=31536000"
);
```

The filter should emit the header only for HTTPS requests properly identified by a trusted proxy. If TLS terminates at a reverse proxy, the application must use trusted proxy configuration to determine the external scheme; never trust an arbitrary forwarding header sent directly by clients.

### 13.4 HSTS and Reverse Proxies

If TLS terminates at a CDN/load balancer, clearly decide which layer is the authoritative source of HSTS. Inspect the final response received by the browser, not just the response between the proxy and backend. Avoid sending multiple conflicting HSTS values or omitting the header on error routes.

## 14. Certificate Lifecycle Management

Certificate warnings are usually the result of preventable operational errors. Manage certificates as time-bounded assets:

- Use automated issuance workflows such as ACME where appropriate.
- Auto-renew before expiration with a generous buffer.
- Monitor expiry for every hostname and endpoint, including CDNs, load balancers, and origins.
- Verify that a successful renewal was deployed to every node, not merely issued by the CA.
- Monitor SANs, issuer, chain, and SNI configuration after every certificate change.
- Protect private keys, restrict access, and rotate keys on suspected exposure.
- Maintain an inventory of hostnames, owners, CAs, expiration dates, and deployment locations.
- Test warnings on staging before changing production certificates.

### 14.1 Automated Renewal Still Requires Deployment Verification

An ACME job may issue a new certificate successfully while the web server keeps serving the old certificate if:

- The server reload hook did not run.
- The file path read by the web server was not updated.
- One node in a cluster did not receive the new certificate.
- The CDN or load balancer still holds the old certificate.
- The SNI map still points to the old certificate.

After renewal, check the certificate externally via the production hostname and confirm every edge/node serves the same valid certificate.

### 14.2 Expiry Alerting

Configure monitoring based on days remaining before expiry, and alert when:

- A new certificate has not been deployed.
- SANs no longer match hostnames.
- The chain changes or lacks an intermediate.
- An endpoint returns a certificate different from inventory.
- TLS handshakes or chain verification begin failing.

Do not monitor expiration dates alone. An unexpired certificate can still have the wrong hostname, broken chain, or revoked status.

## 15. Symptom-Based Troubleshooting

| Symptom | First Check | Remediation |
| --- | --- | --- |
| Only one hostname reports mismatch | SAN, SNI, virtual host, and redirects | Issue/bind the right certificate for the hostname. |
| All hostnames fail with date invalid on one machine | Client clock and timezone | Synchronize time; then inspect endpoints. |
| Only some devices report authority invalid | Trust store, intermediate chain, and OS/browser version | Install full chain on server; update trust store via legitimate admin channels. |
| Errors after changing CDN/load balancer | Certificate mapping, SNI, and propagation | Sync certificate across all edges/nodes. |
| Error occurs only on public Wi-Fi | Captive portal or TLS interception | Authenticate through legitimate portal or switch to a trusted network. |
| Error occurs only on corporate network | TLS inspection/private CA | Verify proxy configuration with IT. |
| Certificate unexpired yet browser reports revoked | OCSP/CRL status or actual certificate served | Verify with CA; replace certificate if revoked. |
| HSTS prevents bypassing a warning | HSTS cache/preload and real TLS error | Fix the certificate/server; do not try to click through. |

## 16. Do Not Bypass Certificate Warnings

Options like “Proceed”, “Accept risk”, or flags that skip TLS verification defeat server authentication. Users could then send sensitive information to an attacker-controlled endpoint.

Do not:

- Click through on production websites simply because urgent access is needed.
- Use `curl -k` or `--insecure` in production scripts.
- Disable certificate verification in HTTP clients or browser automation.
- Install unfamiliar root CAs.
- Disable HSTS or clear browser state to bypass a warning.
- Change the system date to make a certificate appear valid.

For an internal lab, create a dedicated development CA, protect its private key, and install its root certificate through a controlled trust mechanism. Use lab hostnames matching SANs and trust that CA only on test devices. Do not use browser exceptions as a permanent configuration.

## 17. Common Operational Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Checking expiration date only | Certificate is unexpired yet has wrong SAN or chain. | Monitor hostname, chain, issuer, and expiry together. |
| Deploying certificate to one node only | Some requests reach nodes still serving old certificates. | Check every node/edge after deployment. |
| Forgetting SNI mapping | Server returns default certificate of another hostname. | Test each hostname with SNI. |
| Missing intermediate | Some clients fail to build a trust chain. | Install full chain per CA instructions. |
| Using CN without SAN | Modern browsers fail expected hostname verification. | Issue certificates with accurate SANs. |
| Enabling `includeSubDomains` too early | Legacy/HTTP subdomains are forced onto HTTPS and may break. | Inventory subdomains and roll out in phases. |
| Adding `preload` before readiness | Browsers may enforce HTTPS on first visit, making fast rollback hard. | Verify all hosts and operational commitment before submitting. |
| Testing with `curl` only | Trust store/browser policy differences go undetected. | Test with browsers across multiple OSes and networks. |
| Ignoring warnings in automation | Tests can mask production TLS errors. | Keep certificate verification enabled in CI/production. |

## 18. TLS and Certificate Warning Checklist

- [ ] Every production hostname has a matching SAN certificate.
- [ ] Certificates are valid and client/server clocks are synchronized.
- [ ] Servers send the leaf and required intermediate chain.
- [ ] Certificates are signed by CAs trusted by target clients.
- [ ] SNI/virtual hosts/CDNs/load balancers serve the right certificates.
- [ ] Automated renewal and expiry alerts are in place.
- [ ] After renewal, new certificates are deployed to all nodes/edges.
- [ ] Monitoring covers SAN, issuer, chain, and TLS status.
- [ ] HSTS is sent only over valid HTTPS.
- [ ] `max-age` is increased in controlled phases.
- [ ] `includeSubDomains` is enabled only when all subdomains are ready.
- [ ] Preload is considered only after meeting criteria and understanding rollback timelines.
- [ ] Popups, proxies, captive portals, and TLS inspection are accounted for when debugging.
- [ ] No production scripts bypass certificate verification.
- [ ] Tested with browsers, `curl`, and OpenSSL.

## 19. Self-Check Questions

1. What does a certificate warning indicate about server identity?
2. Why can an encrypted TLS connection still be insecure if the certificate is invalid?
3. What role does SAN play in hostname verification?
4. Which hostnames does wildcard `*.example.com` cover and which does it not cover?
5. Why must servers send intermediate certificates?
6. How can a wrong client clock trigger a certificate warning?
7. How does corporate TLS inspection differ from unauthorized MITM within the trust model?
8. How does HSTS affect how browsers handle certificate errors?
9. Why doesn't the `preload` token automatically add a domain to browser preload lists?
10. Why is it necessary to inspect certificates after ACME renewal and deployment?
11. Which check does `curl -k` disable?
12. What actions are required when a browser reports a certificate has been revoked?

## 20. Summary

A certificate warning appears when a browser cannot verify an endpoint's TLS identity under its current trust policy. Common causes include SAN/hostname mismatches, expired or not-yet-valid certificates, missing chains, untrusted CAs, revocation, inaccurate clocks, or TLS inspection. Inspect the certificate, issuer, SAN, validity, and chain on the actual endpoint; cross-check findings across browsers, `curl`, and OpenSSL.

HSTS requires browsers to use HTTPS and turns certificate errors on policy-covered hostnames into non-bypassable failures. `max-age`, `includeSubDomains`, and `preload` must be rolled out in stages because they can impact all subdomains and complicate rollback. Certificate management requires an inventory, automated renewal, deployment to all nodes, expiry/chain monitoring, and post-deploy checks. When encountering a warning, stop sensitive actions and fix the TLS root cause; never disable certificate verification or instruct users to bypass warnings.
