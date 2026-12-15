# Service banner review

When a service listens for connections, it may send identifying information during session setup or when responding to requests. This information is commonly called a **service banner**. A banner can disclose product name, protocol, version, operating system, hostname, or configuration details. Reviewing banners helps security teams understand which services are actually exposed, reconcile them with the inventory, and spot unexpected configuration or version indicators.

**Service banner review** is the controlled collection and assessment of identifying information a service publishes via protocol or application responses. In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, it is a controlled discovery technique used to verify endpoints, identify services, and prioritize attack surface reviews. Activities must remain within authorized scope, use low-impact methods, and preserve sufficient evidence for others to re-verify.

Banners are identification signals, not definitive proof of version or vulnerability. Proxies, load balancers, gateways, custom configurations, and information-hiding controls can cause a banner to differ from underlying software. Therefore, results must be reconciled with configuration sources and service owners before drawing conclusions.

## 1. What is a service banner?

A service banner is a string or set of information fields provided by a service when a client connects or sends a valid protocol request. Some services emit banners immediately upon connection setup; some return information only after receiving an appropriate command or request; others publish no identifying details.

Common examples:

| Service/protocol | Observable information | Significance for inventory |
|---|---|---|
| HTTP/HTTPS | Server header, response headers, error page contents, cookie attributes, redirects | Identify web tier, proxy, or framework; check disclosed details |
| SSH | Protocol and SSH server software identification string | Reconcile service type and remote admin access configuration |
| SMTP | Greeting, hostname, advertised extension capabilities | Identify mail service and exposed identifier details |
| FTP | Greeting and product info if enabled | Detect legacy file transfer services or unexpected configs |
| TLS | Certificate, domain names, validity, issuer, subject alternative names, and handshake params | Verify service identity and TLS configuration |
| DNS | Protocol responses and certain metadata if server permits | Identify DNS service; version info should generally be restricted |
| Database listener | Protocol metadata or handshake details | Identify service type and check for unintended exposure |

Not every protocol uses human-readable text banners. For TLS, certificates and handshake results are usually more informative than a banner line. For some binary protocols, protocol analyzers can interpret handshakes into identifying details.

## 2. Why review banners?

Banner review supports multiple attack surface management objectives:

- **Service verification:** confirm an endpoint or port responds and its service type can be identified.
- **Detecting unexpected assets:** locate legacy services, test services, or admin portals absent from inventory.
- **Version reconciliation:** spot version strings that appear outdated or differ from approved baselines.
- **Reviewing disclosed info:** determine whether banners expose internal names, hostnames, products, or unnecessary details.
- **Verifying edge configuration:** check actual client-facing responses, including gateways, reverse proxies, and TLS termination.
- **Supporting testing prioritization:** identify services requiring owner verification or deeper inspection within authorized scope.

Banner review does not replace asset inventorying, vulnerability scanning, penetration testing, or configuration reviews. It provides additional service-side observational evidence and helps frame follow-up questions.

## 3. Defining scope before collection

Before connecting to a service, clearly define:

1. Assets, hostnames, IP addresses, URLs, or endpoints authorized for review.
2. In-scope environments and network zones, e.g., production, staging, or lab networks.
3. Protocols and ports authorized for testing.
4. Testing source and provisioned accounts if the protocol requires authentication.
5. Timeframe, frequency, rate limits, and connection count caps.
6. Excluded actions, such as brute force, exploitation, data modification, or disruptive tests.
7. Points of contact and how to halt activity if unintended impact arises.

Test only assets within organization-authorized scope. A host responding on the Internet does not mean the tester has permission to send arbitrary requests to it. For vendors or partners, confirm scope and testing conditions approved by the appropriate authority.

A typical banner review should be limited to establishing controlled connections, performing handshakes or appropriate read requests, and saving responses. There is no need to test passwords, exploit vulnerabilities, send destructive payloads, or expand into unapproved address ranges.

## 4. Banner collection sources

Prioritize existing data sources before generating new traffic to services. This reduces impact and enables cross-checking across multiple perspectives.

| Source | Collectible information | Limitations |
|---|---|---|
| CMDB/service catalog | Expected service, owner, hostname, port, and baseline version | May not reflect currently running configuration |
| API gateway/reverse proxy | Response headers, routes, upstreams, and edge config | Banner may belong to proxy rather than backend app |
| Load balancer/CDN | TLS certificate, listeners, protocols, and responses | May terminate TLS or rewrite headers before forwarding |
| Cloud inventory | Public endpoints, listeners, security groups, and resources | Does not necessarily show actual application responses |
| Configuration management | Package versions, daemons, and host configs | May differ from running processes after updates or manual edits |
| Vulnerability management | Services and versions identified in prior scans | Depends on tool scope, timing, and detection logic |
| Logs and telemetry | Requests, handshakes, errors, and connected clients | Covers only logged traffic |
| Controlled direct checks | Banner or handshake actually received by clients | Reflects only the specific vantage point, timestamp, and network path |

A source may be reliable for one attribute yet unsuitable for another. For example, the cloud control plane is good for confirming instance status; HTTP responses are good for seeing client-received headers; service owners must confirm intended products and deployed versions.

## 5. Service banner review workflow

### Step 1: Prepare target list

Build targets from the approved inventory or scope. Each target should include:

- Asset ID or Endpoint ID.
- Verified hostname/FQDN and address.
- Expected port and protocol.
- Environment, exposure level, and owner.
- Target identification source and update timestamp.
- Testing limits and time window.

Do not derive additional targets from observed results if new targets fall outside scope. Record new discoveries to request scope confirmation or route to owners.

### Step 2: Passive collection

Before opening connections, review documentation, gateway configs, certificate inventory, cloud listeners, and prior review results. Explicitly distinguish intended configuration from runtime observation.

Passive collection can uncover discrepancies without generating new requests. For instance, config declares a web server using a new certificate while certificate inventory shows an expiring certificate; or CMDB marks an SSH service retired while cloud inventory still shows a matching listener.

### Step 3: Execute low-impact connections

For approved targets, use appropriate tools to send a request or perform the necessary handshake. Limit attempts, timeouts, and rates. Avoid sending sensitive data in requests and do not follow redirects to out-of-scope hostnames.

For example, for an authorized test-environment web endpoint, read only response headers:

~~~~bash
curl --head --max-time 5 https://service.example.test/
~~~~

This command sends HTTP HEAD and displays response headers returned by the endpoint. Some applications do not handle HEAD like GET or reject the method; record that result rather than automatically concluding the service is broken.

To observe the TLS certificate and handshake of an approved hostname:

~~~~bash
openssl s_client -connect service.example.test:443 -servername service.example.test </dev/null
~~~~

This opens a TLS connection to a specific target and displays handshake/certificate details. It does not prove the entire TLS configuration is secure; analyze certificates, domain names, expiration, and protocol parameters against organizational standards.

For SSH or SMTP, perform only read-only handshake/greeting checks per approved operational guidance. Do not send mutating commands, test credentials, or enumerate authentication methods during a banner review.

### Step 4: Store raw responses

Preserve data necessary for re-verification:

- Start and end timestamps.
- Target, port, protocol, and execution source.
- Tool and tool version.
- Raw response or verifiable excerpt.
- Connection status, timeout, TLS error, or HTTP status.
- Observation limitations, e.g., seeing only a proxy banner.

Do not include tokens, cookies, personal data, or secrets in reports unless necessary. If responses contain sensitive details, store in access-controlled storage and quote only minimal parts in tickets or reports.

### Step 5: Normalize and identify

Convert responses into structured fields:

| Field | Example |
|---|---|
| Observed service | HTTP server, SSH server, SMTP service |
| Observed product | Product name when sufficient evidence exists |
| Observed version | Published version string |
| Protocol | HTTP/1.1, HTTP/2, TLS, SSH, or SMTP |
| Certificate | Subject, SAN, issuer, serial, and validity |
| Response metadata | Status code, headers, greeting, or handshake result |
| Observation point | Public edge, internal listener, proxy, or upstream |
| Confidence | High, medium, or low with rationale |

Preserve the original observed string. Normalization must not discard information or turn an ambiguous string into a definitive version.

### Step 6: Reconcile and verify

Compare results with CMDB, service catalog, package inventory, deployment configs, and owner-confirmed details. If a banner indicates an unexpected version, check:

- Are reverse proxies, CDNs, or load balancers returning the banner?
- Is TLS terminated at the gateway or on the application host?
- Could the banner be customized or deliberately stripping version info?
- Are multiple nodes behind the same hostname returning inconsistent responses?
- Was a new configuration deployed while old processes have not restarted?
- Do source data match the right environment and timestamp?

Update the canonical version only after verifying via authoritative sources. If evidence is insufficient, record "observed version" and request owner confirmation.

### Step 7: Assess and route for handling

Classify findings by impact, reachability, and confidence. A banner disclosing a version number is not automatically a vulnerability. Determine whether that version is actually outdated, still supported, vulnerably configured, and appropriately reachable.

## 6. Reading banners across service layers

### HTTP and HTTPS

Response headers can indicate servers, frameworks, proxies, caches, or protective mechanisms. Headers like Server or X-Powered-By sometimes expose products and versions. Default error pages can also display internal paths or hostnames.

When reviewing:

- Record headers from the exact hostname, path, and environment.
- Distinguish CDN/gateway headers from application headers.
- Check whether error pages and redirects leak internal hostnames or stack traces.
- Check security headers appropriate to the app, such as HSTS, Content-Security-Policy, and cookie flags.
- Do not assume the absence of an identifying header means the service is hardened.

### SSH

SSH typically advertises protocol and server software identification strings during connection setup. This string can help identify product family and version, though it can be altered by configuration or vendor distribution packaging.

SSH banner review should accompany authorized admin config checks: access sources, MFA or strong authentication, permitted accounts, key policies, and logging. Do not use banners to automatically conclude a host is vulnerable to compromise.

### SMTP and FTP

SMTP may return greetings with hostnames and advertise extensions via protocol commands. FTP may advertise product names in greetings. These details help identify services and locate unexpected configurations.

Check whether:

- The service truly needs to be public or partner-facing?
- Hostnames and responses expose internal naming structure?
- Unnecessary extensions or features are advertised?
- Services transmitting credentials or data use appropriate protections?

For unencrypted FTP, evaluate replacing it with secure file transfer methods. Do not submit real credentials during banner reviews.

### TLS and certificates

TLS certificates are not typical text banners, yet they are a vital part of service identification. Check:

- Do Subject and Subject Alternative Names match the hostname in use?
- Is the certificate valid and is the trust chain valid?
- Do issuer and certificate type match the environment?
- Is the certificate nearing expiration or already superseded?
- Does the endpoint support protocol versions and cipher suites per baseline?

Reading a certificate alone does not fully verify TLS configuration. Use organization-approved TLS testing tools and criteria for deeper protocol assessment.

### Databases and internal services

Some database listeners return metadata during handshakes. These endpoints generally should not be broadly exposed. Banner review should determine whether the listener sits in the expected network zone and access scope, while reconciling versions against platform inventory.

Do not send queries, test data, or credentials solely to extract banners if the protocol returns metadata during the handshake. If authentication is needed for testing, provisioned test accounts and separate scope are required.

## 7. Limitations and confidence of results

Banners can be misleading for many reasons:

- **Spoofed or customized banners:** administrators may alter identification strings; products may intentionally emit compatibility strings.
- **Proxies and gateways:** observed banners may belong to the edge layer, not the application server.
- **Backported patches:** OS vendors may patch flaws without changing upstream version numbers.
- **Incomplete versions:** banners may show only major versions or product names without build and patch levels.
- **Multiple nodes:** backends behind one hostname may run differing versions or configs.
- **Vantage point differences:** public edges and internal listeners may return different responses.
- **Stale info:** caches, load balancers, or outdated docs may prevent results from reflecting current state.

Therefore, assign confidence:

| Level | When to use |
|---|---|
| High | Direct response, clear target, reconcilable with deployment sources or owner |
| Medium | Reasonable identification yet behind a proxy, missing build details, or unverified backend |
| Low | Ambiguous string, unclear source, timeout, or based solely on inference |

Do not use a standalone banner as the sole basis to conclude a vulnerability exists, mark an asset patched, or demand production changes. When in doubt, create a verification task using configuration sources or appropriate assessment tools.

## 8. Reducing unnecessary information in banners

Banners assist operators and monitoring tools, yet overly detailed identification can help attackers narrow target selection. The goal is publishing only information needed for function and operations.

Common measures:

- Disable or normalize headers disclosing detailed versions when unneeded.
- Use generic error pages, avoiding stack traces, file paths, internal hostnames, or configs.
- Configure proxies and gateways not to forward internal headers unnecessarily.
- Restrict greeting info of mail or file transfer services per policy.
- Do not publish versions and metadata of administrative services to public zones.
- Restrict access to health, metrics, debug, and diagnostic endpoints by source or identity.
- Maintain patches and baselines even after banner info has been minimized.

Hiding banners does not replace patching or network segmentation. If a vulnerable service remains running and reachable, removing a version string merely reduces one identification signal without eliminating the weakness.

## 9. Prioritizing and handling findings

Evaluate findings across multiple factors:

| Factor | Question |
|---|---|
| Reachability | Is the service public, partner-facing, or internal-only? |
| Criticality | Does the service handle sensitive data or control critical systems? |
| Version | Is there evidence the version is end-of-life or out of baseline? |
| Configuration | Are internal info, verbose error pages, or weak protocols exposed? |
| Privileges and connections | Which identities does the service use and what resources can it reach? |
| Confidence | Has the banner been verified against actual configuration? |
| Exploitability | Are there confirmed vulnerabilities applicable to that exact product, version, and config? |

Classification examples:

| Finding | Assessment | Handling direction |
|---|---|---|
| Public web server discloses old version | Needs actual version and support status verification | Reconcile package/patch inventory, check patches, and update if needed |
| SSH banner appears on uninventoried host | May be an unexpected asset or listener | Verify owner, environment, access sources, and reason for existence |
| Error page shows internal paths and stack trace | Deployment details are exposed | Use generic errors, disable debug, and inspect server-side logs |
| TLS certificate mismatches hostname | May cause validation failures or indicate misconfiguration | Verify DNS, SNI, certificate chain, and listener configuration |
| SMTP greeting reveals internal hostname | May expose naming structure | Standardize greeting per policy and review mail configuration |
| Banner discloses no version | Insufficient data to conclude version is safe | Verify via package inventory or deployment configuration |

Each finding should include owner, evidence, confidence, impact, proposed action, deadline, and closure criteria. Post-remediation, re-run the exact approved check to confirm results.

## 10. Recording results in inventory

A banner review record can include:

| Field | Content to store |
|---|---|
| Asset/Endpoint ID | Link to canonical asset or endpoint |
| Target | Hostname/IP, port, protocol, and environment |
| Observation point | Public edge, internal listener, gateway, or upstream |
| Observed banner | Response string or reference to raw evidence |
| Identified service | Identified product/protocol |
| Version confidence | Confidence and verification source |
| TLS details | Hostname, issuer, validity, and related check results |
| Collection method | Tool, version, request/handshake, and limits |
| Timestamp | Check time and execution source |
| Owner | Team accountable for verification |
| Finding | Discrepancy, exposed info, or configuration issue |
| Status | New, under review, accepted, remediated, or verified |

Do not place full responses potentially containing sensitive info into a broadly accessible inventory table. Store detailed evidence in appropriate systems and reference via controlled IDs or internal links.

## 11. Monitoring banner changes

Banners can change during software upgrades, proxy swaps, certificate updates, infrastructure migrations, or configuration tweaks. An unapproved change may signal drift or a new asset.

Compare new results against verified baselines:

- New services appearing or old services disappearing.
- Product/version strings changing.
- Hostname, certificate issuer, SANs, or certificate validity changing.
- HTTP headers or error pages changing.
- New protocols or listeners opening.
- Public edge and internal listener beginning to return different results.
- Checks no longer collectible due to timeouts or source outages.

Do not automatically treat every banner change as an incident. It may be a valid release or gateway change. Reconcile with change records, owners, and configuration sources. If no approved change is found, open a verification request and assess exposure.

## 12. Applied example: reviewing a production web service

An application has a public hostname recorded in inventory as HTTPS on port 443, using a reverse proxy in front of two backends. The security team is tasked with reviewing the hostname's banner during an approved testing window.

The team reads response headers and the TLS certificate from the public edge. Results show the Server header identifies the reverse proxy, the certificate is valid, yet another header reveals a framework name. Reconciling with gateway configs shows the framework header is forwarded from the backend. The CMDB lists the framework version as upgraded, yet runtime evidence is lacking.

The team does not immediately jump to concluding the backend runs an old version. They record the banner string, timestamp, hostname, observation point, and medium confidence; then they ask the owner to verify deployed packages and images. The owner confirms the version is updated, yet the old header remained configured in the application. The team recommends normalizing the header, retesting post-release, and updating the baseline.

| Step | Evidence | Result |
|---|---|---|
| Scope check | Approved hostname, port, and window | Valid target |
| HTTP/TLS observation | Response headers and certificate metadata | Confirmed public edge details |
| Gateway reconciliation | Header forwarding config | Confirmed header originates from backend |
| Owner verification | Running package/image | Actual version confirmed |
| Remediation | Header configuration change | Reduced disclosed details |
| Retest | Post-release response headers | Confirmed change took effect |

This example shows banner review has value when combining direct observation with configuration and owner confirmation. An identification string is merely the starting point for verification.

## 13. Self-check list

Before concluding a service banner review, check:

1. Are targets, protocols, ports, test sources, and timeframes within approved scope?
2. Is the method limited to low-impact requests/handshakes without out-of-purpose actions?
3. Are responses, timestamps, tools, sources, and observation points stored?
4. Are proxy/gateway banners distinguished from backend details?
5. Are observed versions reconciled with package inventory or owners?
6. Are identification confidence and data limitations explicitly recorded?
7. Is sensitive information in responses protected during storage and sharing?
8. Do findings have owner, action, deadline, and closure criteria?
9. Have banner changes been reconciled with change records and baselines?
10. Did post-remediation retesting confirm the exact intended change?

If evidence is missing or definitive identification is impossible, explicitly record unknowns and sources requiring verification. A sound banner review keeps the inventory aligned with exposed services, highlights info needing cleanup, and builds re-verifiable evidence without exceeding authorized scope.
