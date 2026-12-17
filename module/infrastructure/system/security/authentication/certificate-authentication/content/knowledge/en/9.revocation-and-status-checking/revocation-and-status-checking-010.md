# Risks of Automatically Fetching AIA, CRL, or OCSP URLs from Untrusted Certificates

A digital certificate can contain addresses helping the verifying party locate intermediate CA certificates or check revocation status. These addresses typically appear in Authority Information Access (AIA), CRL Distribution Points (CDP), or OCSP info. Automatically fetching them can aid certificate path building and status updating, yet also creates an important network boundary: **a URL inside an untrusted certificate is externally controlled input**.

If a system automatically sends requests to every URL a certificate provides, an attacker can exploit the system as a network access point, leaking information, exhausting resources, or disrupting verification. The fact that the certificate is not yet trusted makes the risk notable: the system may have to read certain fields to build a path, yet must not treat the URL or downloaded content as trustworthy simply because they appear in the certificate.

This lesson analyzes risks and mitigations when automatically fetching AIA, CRL, and OCSP. The content applies generally to all certificate-based authentication systems, independent of programming language, operating system, and deployment platform.

After this lesson, you will be able to:

- Explain why URLs in unverified certificates must be treated as untrusted data.
- Identify SSRF, internal network access, DNS rebinding, redirect abuse, and resource exhaustion.
- Assess information leakage risks when querying OCSP or downloading CRLs.
- Design egress policies, fetch limits, and response validation.
- Distinguish fetching data from cryptographically verifying that data.
- Determine handling when status services are unavailable without silently bypassing checks.

## 1. What Are AIA, CDP, and OCSP Used For?

Certificate extensions can supply information on where to obtain the issuer certificate or where to check revocation status.

| Mechanism | Information Typically Referenced | Purpose |
|---|---|---|
| Authority Information Access (AIA) | URI of `caIssuers` service or OCSP responder | Find parent CA certificate or where to query status |
| CRL Distribution Points (CDP) | CRL distribution URI | Download list of revoked certificates |
| OCSP | Responder URI, usually published via AIA | Query status of a specific certificate |

Illustrative example of a certificate potentially containing addresses such as:

```text
Authority Information Access:
  caIssuers: http://pki.example.invalid/issuer.cer
  OCSP:      http://status.example.invalid/ocsp

CRL Distribution Points:
  URI:       http://pki.example.invalid/issuer.crl
```

URIs only indicate where data may be attempted to be fetched. They do not prove the target server is safe, received data is valid, or the referenced CA is trusted. A certificate can be created by any party before the verifying party knows whether it belongs to a trust chain.

### Why Does the System Fetch Before Trusting the Certificate?

To build a certificate path, the verifying party sometimes needs to locate an intermediate CA certificate it does not yet have locally. To evaluate revocation status, it may need to download a CRL or query OCSP. Thus, some network activity occurs while the certificate is still under inspection.

This does not mean every URI must be fetched. The system needs its own policy for whether to fetch, where to fetch, under what conditions, and what evidence must be verified after downloading.

## 2. URLs in Untrusted Certificates Are Untrusted Input

An unverified certificate may be self-crafted by an attacker. The attacker can place in AIA or CDP a URI designed to cause the verifying party to send requests to an address of the attacker's choosing.

For example, a system receives a user-supplied certificate and automatically downloads a CRL. Without restricting network destinations, the system can send a request to an internal address unreachable directly by external users. The system thereby inadvertently becomes a network access proxy.

Principles to remember:

- URIs may be read and parsed to decide how to handle them.
- Do not trust a URI simply because it sits in a syntactically valid X.509 field.
- Do not trust downloaded content simply because the server returned data.
- Signature, issuer, scope, identifier, validity period, and freshness of CRL/OCSP or issuer certificate must be verified before use.
- Fetching activity must be constrained by network policies independent of certificate contents.

## 3. SSRF and Internal Network Access

Server-Side Request Forgery (SSRF) occurs when a system is tricked into sending network requests to destinations specified by untrusted input. Automatically fetching URLs in certificates is an SSRF surface if the system does not control destinations.

### Resources That May Be Targeted

A malicious URL can direct requests to:

- Services listening only on the verifier machine's loopback.
- Addresses belonging to private or management networks.
- Metadata services or infrastructure control services meant to be accessible only from a privileged zone.
- Management ports, monitoring services, or internal interfaces not exposed to the Internet.
- Other hosts on the same network probed through differences in timing, status codes, or response sizes.

Even when the response is not returned directly to the certificate sender, an attacker can still infer which destinations the system reached via processing time, verification errors, or other behaviors. Therefore, SSRF remains dangerous in verification flows that only return accept/reject outcomes.

### Controlling Fetch Destinations

- Use egress policies or a dedicated fetch proxy allowing only necessary destinations and networks.
- Block loopback, link-local, multicast, reserved addresses, and internal networks outside the permitted scope.
- If an internal PKI requires fetching on a private network, permit only administrator-approved hostnames or network zones; do not open arbitrary access.
- Do not let the URL choose arbitrary ports; restrict ports per status service policy.
- Do not send credentials, cookies, tokens, or privileged headers of the verification process to servers specified in the certificate.
- Execute fetching in an isolated network zone with least privilege and minimal access capability.

One should not rely solely on blocking a few hostname strings. Network destinations must be checked after DNS resolution and at connection establishment time, since a name can resolve to different addresses across queries.

## 4. DNS Rebinding, Name Resolution, and Redirects

A hostname can resolve to a public address during initial checking yet return an internal address on a subsequent connection. This is a form of DNS rebinding. If a system only checks the URL string or checks DNS results once and re-resolves when connecting, SSRF controls can be bypassed.

Mitigations:

- Resolve names using a managed resolver and inspect all returned addresses.
- Reject loopback, link-local, private, multicast, reserved, or policy-disallowed zones.
- Pin the checked resolution result to the actual connection; avoid uncontrolled re-resolution between checking and connecting.
- Re-check destination addresses after every change or redirect.
- Record the original hostname and actual network address connected to for audit purposes.

### HTTP Redirects

A public URL can return a redirect to a different hostname or address. If the HTTP client automatically follows all redirects, an attacker can use an intermediate server to steer requests into the internal network.

Automatic redirects should be disabled or bounded very tightly. If policy permits redirects:

- Limit the number of redirects.
- Re-check scheme, hostname, port, DNS, and destination address at each step.
- Do not forward cookies, Authorization headers, or credentials from the prior request.
- Reject transitions from a secure protocol to a disallowed protocol or destination.
- Do not allow redirects to URI schemes outside the accepted list.

### Safe URI Parsing

Before fetching, URI structure must be validated using a standard, consistent parser. Policy should consider:

- Permit only approved schemes, typically HTTP/HTTPS and other mechanisms only when clear PKI needs exist.
- Reject schemes capable of accessing local files or unexpected protocols.
- Reject embedded username/password info in the URI.
- Restrict ports, URI length, and hostname components.
- Consistently handle internationalized names, encoded characters, trailing dots, and IP address forms.
- Do not append paths or parameters to the URI in ways that alter destination meaning.

## 5. Information Leakage and Privacy

OCSP queries typically pertain to a specific certificate. Depending on deployment, the responder can infer the inquirer's network address, verification time, and the certificate or service of interest to the inquirer. This can expose internal activity or relationships between services.

CRL downloads usually retrieve a more widely shared list, yet can still reveal that an organization or system is verifying certificates belonging to a particular CA. AIA can also expose the CA or PKI structure the verifying party uses.

### Ways to Reduce Leakage

- Use OCSP stapling or suitable status distribution mechanisms if supported by the protocol and system, reducing the need for each verifying party to query the responder directly.
- Use managed status caches or proxies where appropriate, avoiding repeated queries from many endpoint systems.
- Limit identifying data and internal information sent in queries.
- Do not include user tokens, cookies, or credentials in status requests.
- Assess location, logging policies, and data retention durations of the responder operator.
- For sensitive systems, evaluate whether external parties need to know each specific certificate being checked.

Caches and proxies reduce direct queries yet must be protected and have their data verified like any other status source. A result must not be trusted simply because it comes from an internal proxy.

## 6. Denial of Service and Resource Exhaustion

A certificate can contain many URIs, very long URIs, or URIs leading to slow-responding servers. If the system fetches synchronously without limits, a small number of malicious certificates can exhaust worker threads, network connections, memory, or storage.

Forms of abuse include:

- Target server not responding, causing each verification to wait until timeout.
- Very large or unbounded responses, exhausting memory and storage.
- Long redirect chains or redirect loops.
- Many distinct URIs causing the system to open numerous connections.
- Malformed content causing parsers to consume CPU or error out.
- Many concurrent requests generating load on CAs, responders, or network infrastructure.
- A URL designed to trigger repeated re-download attempts or looping queries.

### Resource Limits

- Set separate, finite connection timeouts and read timeouts.
- Cap response size and total bytes downloaded per certificate or verification session.
- Cap the number of processed URIs and concurrent fetches.
- Cap redirect counts and retry counts.
- Use bounded queues, backoff, and appropriate circuit breakers to avoid amplifying incidents.
- Cap parsing time and decoded data structure size.
- Stop downloading when limits are exceeded; do not continue simply because the server keeps sending data.

Limits must be enforced before processing complex content. Capping size only after reading the entire response into memory does not prevent memory exhaustion.

## 7. Verifying Downloaded Content: Fetchable Does Not Mean Trustworthy

After fetching, AIA, CRL, or OCSP data must still be independently verified. HTTP 200, a successful TLS connection, or parseable content are insufficient to prove the data is trustworthy.

### Issuer Certificates Fetched via AIA

Intermediate CA certificates downloaded from AIA must be checked for signature by an appropriate issuer, CA constraints, validity period, Key Usage, Name Constraints, and path to a trust anchor. A newly downloaded certificate must not be added to the trust store simply because it was referenced by a URL in a subject certificate.

### CRL

CRLs must be checked for:

- Signature and authority of the issuer or authorized CRL signer.
- Whether the CRL scope covers the certificate being verified.
- Whether `thisUpdate`, `nextUpdate`, CRL number, and related info are valid.
- Whether base CRL and delta CRL are combined properly, if used.
- Whether the certificate to check appears in the list with matching serial number and issuer.

### OCSP

OCSP responses must be checked for:

- Valid response signature.
- Responder authority to sign responses for the relevant CA/certificate.
- CertID in the response matching the queried certificate.
- Status being `good`, `revoked`, or `unknown` and interpreted properly.
- `thisUpdate`, `nextUpdate`, `producedAt`, and revocation time conforming to policy.
- Nonce or anti-replay binding checked if used.

`unknown` status must not be turned into `good`, nor should a stale response be treated as current status if policy requires fresh data.

## 8. Recursive Verification Risks and Circular Dependencies

Some AIA or OCSP endpoints may use HTTPS and the data-serving server itself presents a certificate. If the verifier needs to check the responder's certificate by again querying OCSP, the process can create circular dependencies or unbounded recursion.

Example of a circular dependency:

```text
Verify service certificate
        |
        v
Query OCSP responder over HTTPS
        |
        v
Verify responder's HTTPS certificate
        |
        v
Query OCSP for the responder's own certificate
        |
        +----> can loop or create circular dependency
```

Design measures:

- Use separate trust and verification policies for status endpoints, avoiding unboundedly reusing the exact same check procedure.
- Clearly define trust anchors and verification conditions for responder certificates.
- Implement path-building depth limits and loop detection.
- Do not re-query status infinitely for the same object while verifying itself.
- Prefer configuring stable, managed status endpoints rather than relying on uncontrolled URL chains.
- Log circular dependency errors and return results per published policy.

Responder certificate verification should not be skipped merely to avoid loops. Clear trust boundaries and checking workflows must be designed.

## 9. Status Caching and Bad Data Risks

CRL/OCSP caching can improve performance and reduce query leakage, yet wrong or poisoned caches can cause multiple verification sessions to use incorrect status.

### Safe Cache Rules

- Cache data only after signature, issuer/responder, scope, and identifier have been verified.
- Key cache entries to exact issuer, serial number, or CertID; avoid ambiguous cache keys based solely on hostname.
- Respect `thisUpdate` and `nextUpdate`; do not extend cache validity past policy.
- Process base CRL, delta CRL, and CRL number per exact rules to avoid using older versions.
- Do not let `unknown` data or query errors overwrite verified status in misleading ways.
- Have mechanisms to refresh and evict data when CA/responder changes or incidents are detected.
- Protect cache integrity and write permissions.

A response valid at an earlier time does not guarantee it remains sufficiently fresh at the current time. The cache needs to store both data generation time and policy-based usage expiration time.

## 10. Network Policy and Safe Fetch Architecture

A good design separates the certificate verification component from arbitrary network access capability. A dedicated status fetching service or a managed egress zone can be used to execute controlled requests.

```text
Untrusted certificate
        |
        v
Parse URI and apply allowlist
        |
        v
Check DNS, IP, scheme, and port
        |
        v
Egress-restricted fetcher
        |
        v
Timeout, size, and redirect limits
        |
        v
Verify signature, issuer, scope, and freshness
        |
        v
Cache verified result / return status
```

Components should have clear responsibilities:

- **Certificate parser:** extracts URIs and needed attributes without independently deciding to trust URIs.
- **Fetch policy module:** determines permitted schemes, hostnames, ports, and network zones.
- **Fetcher:** executes requests with timeouts, byte limits, redirect limits, and minimal network privileges.
- **Response verifier:** checks signature, authority, scope, and data freshness.
- **Cache:** stores only verified results, under exact keys and lifetimes.
- **Logger:** records accessed destinations, results, and reasons at necessary detail, avoiding logging unnecessary sensitive data.

## 11. Policy When Fetching Fails

Fetching can fail due to timeouts, DNS errors, unavailable endpoints, malformed responses, or network policy denial. The system must distinguish fetch failures from certificate status results.

| Situation | Meaning | Required Handling |
|---|---|---|
| OCSP returns valid `revoked` | Information indicates certificate is revoked | Reject per policy and record status |
| OCSP returns valid, fresh `good` | Responder reports no revocation within response scope | Continue other certificate checks |
| OCSP returns `unknown` | Responder cannot determine status | Do not interpret as `good`; use fallback policy |
| CRL/OCSP expired or too old | Insufficient fresh data to verify | Refresh or apply policy when status cannot be checked |
| Timeout or DNS error | Status data could not be retrieved | Handle per approved fail-closed/soft-fail policy |
| URL blocked by egress policy | Fetch destination not permitted | Do not attempt to bypass controls; log reason |
| Response has bad signature or wrong issuer | Data is untrustworthy | Reject response and investigate source |

### Fail Closed and Soft Fail

For sensitive resources, fail closed usually reduces the risk of accepting a revoked certificate when status cannot be checked. However, it can disrupt service when the responder or network encounters incidents. Soft fail can increase availability yet creates a risk window if the certificate has been revoked.

Policy must specify in advance which cases permit soft fail, for how long, for which certificate types, and with what compensating measures. Soft fail must not occur when a response has a bad signature, invalid issuer, or clearly forged data. Security failures must not become an "unknown yet still trusted" state.

## 12. Monitoring and Auditing Fetch Activity

To detect URL abuse, AIA/CRL/OCSP fetch activity must be monitored without logging excessive sensitive data.

Information that can be recorded:

- Fetch type: AIA issuer, CRL, or OCSP.
- Hostname and destination network address after applying policy, at appropriate detail level.
- Check results for scheme, DNS, port, redirect, and egress.
- Connection time, response time, data size, and attempt count.
- Verification results for signature, issuer/responder, scope, and freshness.
- Rejection reasons, timeouts, exceeded limits, or parsing errors.
- Cache hit/miss and data usage duration.

URLs containing tokens, credentials, or sensitive parameters should not be logged verbatim unless necessary. Logs need appropriate access permissions, retention periods, and integrity protection.

Indicators warranting alerts:

- Many requests directed toward private, loopback, or disallowed zones.
- A single certificate containing too many URIs or URIs with anomalous hostnames/ports.
- Spikes in timeouts, redirects, or oversized responses.
- A verification process accessing many unrelated networks.
- Repeated queries for the same certificate or responder in a short timeframe.
- OCSP/CRL responses with bad signatures, wrong issuers, or unreasonable timestamps.

## 13. Secure AIA/CRL/OCSP Fetching Implementation Checklist

### Before Fetching

- [ ] Treat URLs in untrusted certificates as untrusted input.
- [ ] Allow only approved URI schemes and endpoint types.
- [ ] Check hostname, port, and DNS resolution results.
- [ ] Block loopback, link-local, private/internal, and disallowed network zones.
- [ ] Have an explicit policy for internal PKI if endpoints in private networks must be reached.
- [ ] Do not send cookies, tokens, or privileged credentials.

### During Fetching

- [ ] Enforce finite connection and read timeouts.
- [ ] Limit URI counts, redirect counts, retry counts, and concurrent connections.
- [ ] Limit response size before loading the entire payload.
- [ ] Re-check network destinations after DNS and every redirect.
- [ ] Disallow local file access or unapproved schemes.
- [ ] Run inside a dedicated egress zone with minimal network privileges.

### After Fetching

- [ ] Verify signature and authority of issuer certificate, CRL, or OCSP response.
- [ ] Verify matching scope, CertID, issuer, and serial number.
- [ ] Check `thisUpdate`, `nextUpdate`, `producedAt`, and freshness.
- [ ] Cache only verified data and within exact lifetimes.
- [ ] Distinguish `good`, `revoked`, `unknown`, and fetch errors.
- [ ] Have an explicit fail-closed/soft-fail policy.
- [ ] Log enough to investigate without leaking secrets.

## 14. Self-Assessment Scenarios

**Scenario 1: An untrusted certificate contains a CDP pointing to an internal management network address.** Should the verifier automatically download the CRL from that address?

No. The URL is untrusted input and can create SSRF. The fetcher must enforce egress policies; allow internal endpoints only if explicitly approved by administrators and bounded to required hostnames/network zones.

**Scenario 2: A hostname in AIA initially resolves to a public IP, yet at connection time resolves to a private address.** Is checking DNS at the initial step sufficient?

No. The checked resolution result must be pinned to the connection or re-checked at exact connection time, and all redirects must be processed under the same policy to mitigate DNS rebinding risk.

**Scenario 3: An OCSP URL returns a `good` response over HTTPS.** Can the status be trusted simply because the TLS connection succeeded?

No. Response signature, responder authority, CertID, status, and timestamps must be verified. TLS protects the channel to the endpoint yet does not replace OCSP content verification.

**Scenario 4: An OCSP responder fails to reply while the system is verifying a certificate for a sensitive resource.** Should status checking be automatically skipped?

No. The approved policy must be applied, usually fail closed for sensitive resources. If a soft-fail exception exists, it must bound duration, scope, and have compensating controls.

**Scenario 5: A certificate contains hundreds of AIA/CDP URIs and some endpoints respond very slowly.** What is the main risk?

This can be resource exhaustion or denial-of-service behavior. URI count, concurrent fetches, timeouts, redirect counts, retry counts, and response sizes must be limited.

## 15. Conclusion

Automatically fetching AIA, CRL, or OCSP from untrusted certificates can aid path building and status checking, yet URLs in certificates must always be treated as untrusted input. Without restricting destinations and resources, this activity can introduce SSRF, internal network access, information leakage, DNS rebinding, redirect abuse, or denial of service.

A safe design must separate fetch policy from certificate contents, enforce egress controls, verify DNS and redirects, bound timeouts/sizes/attempts, protect privacy, and cryptographically verify every response before use or caching. When fetching fails, the system must apply its published status policy rather than silently bypassing checks. Downloading data is only the collection step; trust is established only after content and context have been verified.
