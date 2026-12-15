# OWASP WSTG attack surface identification

A web application security test is only valuable when the tester clearly knows which applications, domain names, virtual hosts, and services actually fall within scope. A single IP address can serve multiple applications; a single domain name can route users to multiple applications at different paths; a server can expose a web interface on an uncommon port. If the team only inspects the handed-over homepage, they may miss administrative portals, testing environments, legacy applications, or APIs that remain accessible.

The OWASP Web Security Testing Guide (WSTG) places this activity under the Information Gathering category. The **Attack Surface Identification** scenario carries the ID **WSTG-INFO-04**. The objective is to discover web applications, domains, subdomains, virtual hosts, and web services associated with the authorized infrastructure, then verify and map them so subsequent testing steps have complete scope coverage.

After completing this lesson, learners can:

- Explain the role of WSTG-INFO-04 and its relationship with other information gathering scenarios.
- Identify three common causes of missed applications: different base URLs, non-standard ports, and virtual hosts.
- Combine DNS, subdomains, certificates, Certificate Transparency, public data, and bounded active checks.
- Verify whether discovered applications fall within scope and are actually reachable.
- Build an asset inventory with evidence, confidence level, owner, and relationships between components.

## 1. WSTG-INFO-04 in the testing workflow

WSTG is OWASP's security testing guide for web applications and web services. WSTG-INFO-04 focuses on discovering web applications and services tied to the target infrastructure. This step establishes the technical scope for subsequent activities such as entry point identification, execution path mapping, and testing authentication, authorization, and business logic.

At the time of writing, the Latest branch of WSTG is being developed under the version 5.0 structure. In this structure, the scenario is named **Attack Surface Identification**, with ID WSTG-INFO-04. The corresponding scenario in WSTG v4.2 is named **Enumerate Applications on Webserver**, still using ID WSTG-INFO-04. Because chapter titles and organization may change between versions, reports must explicitly state the applied WSTG version rather than only citing the test ID.

Related Information Gathering scenarios include:

| WSTG ID | Topic | Contribution to attack surface identification |
|---|---|---|
| WSTG-INFO-01 | Conduct Search Engine Reconnaissance for Information Leakage | Find indexed domains, URLs, documents, and public traces |
| WSTG-INFO-02 | Fingerprint Web Server | Identify characteristics of the web server and responding service |
| WSTG-INFO-03 | Review Webserver Metafiles | Inspect robots.txt, sitemaps, and metadata files that may disclose paths |
| WSTG-INFO-04 | Attack Surface Identification | Discover related applications, domains, virtual hosts, and web services |
| WSTG-INFO-05 | Review Web Page Content for Information Leakage | Inspect page content, links, scripts, and published information |
| WSTG-INFO-06 | Identify Application Entry Points | Determine URLs, methods, parameters, headers, and input reception points |
| WSTG-INFO-07 | Map Execution Paths Through Application | Trace request flow across application functions and states |
| WSTG-INFO-08 | Fingerprint Web Application Framework | Identify frameworks and underlying components via observable indicators |
| WSTG-INFO-09 | Map Application Architecture | Determine architectural components and relationships of the application |

WSTG-INFO-04 answers the question "which web applications and services are present in scope?". WSTG-INFO-06 dives deeper into the request entry points of a specific application. The two activities complement each other: discover applications first, then inventory endpoints and processing flows for each application.

## 2. Scope and testing authorization

Before gathering information, a scope document or Rules of Engagement (RoE) is required. This document must specify authorized assets, permitted methods, rate limits, testing windows, and escalation contacts when unexpected systems are encountered.

Scope can be defined using one or more types of inputs:

- Root domains and approved subdomain lists.
- Specific hostnames, URLs, base URLs, or application paths.
- Designated IP addresses, CIDR ranges, cloud accounts, or environments.
- Application names, tenants, projects, subscriptions, or services confirmed by the owner.
- Lists of permitted third-party providers and services.

Both included and excluded items must be clarified. For example, an organization may authorize testing `portal.example.test` while prohibiting scanning all IP addresses of a shared CDN. A subdomain found in Certificate Transparency may belong to another provider or an entity outside the contract. Seeing a domain name does not automatically grant testing authorization.

Before running active tools, document:

1. The list of in-scope domains, IPs, ports, and URLs.
2. Whether active DNS resolution, virtual host probing, port scanning, or path discovery is permitted.
3. Approved request rates, thread counts, time windows, and load limits.
4. Test accounts, assigned roles, and test data to be used.
5. Handling procedures when sensitive assets, production systems, or assets with unknown ownership are discovered.

If a seemingly related asset is discovered whose ownership or scope has not been verified, record it as a candidate and escalate it to the owner or coordinator for verification. Do not continue deep scanning, logging in, testing credentials, or running exploitation checks against that asset.

## 3. Web application attack surface model

The attack surface of a web application comprises the points where users, external systems, or outside actors can interact. When conducting WSTG-INFO-04, view this surface as a relationship graph rather than merely a list of hostnames.

A common linkage chain is:

`Domain → DNS record → IP/CDN → port → TLS service → virtual host → base URL → web application → entry point → identity/data flow`.

Each layer can branch out:

- A domain can have multiple subdomains such as `www`, `api`, `admin`, `stage`, or `support`.
- An IP can serve multiple domains via virtual hosts.
- A virtual host can host multiple applications at base URLs such as `/portal`, `/billing`, and `/legacy`.
- A server can run HTTP or HTTPS on ports 80, 443, and other ports.
- An application can call APIs, authentication services, CDNs, object storage, or external providers.
- A TLS certificate can contain multiple hostnames in the Subject Alternative Name (SAN) field.

Distinguish the following concepts:

| Concept | Meaning | Example |
|---|---|---|
| Domain/subdomain | DNS name pointing to one or more targets | `example.test`, `api.example.test` |
| IP/host | Address or server receiving connections | `203.0.113.10` |
| Port/service | Connection reception point on a server | TCP 443, HTTPS service |
| Virtual host | Configuration selecting content by hostname and often TLS SNI | `portal.example.test` and `admin.example.test` on the same IP |
| Base URL | Root location of an application, including scheme, host, port, and path | `https://example.test/portal` |
| Application | A web system with distinct functions and business boundaries | Customer portal, webmail, admin interface |
| Entry point | Where the application receives requests or data | URL, API route, form, upload, webhook |

One IP does not equal one application. Likewise, one domain does not necessarily host only one application. That is why relationships among domains, ports, virtual hosts, and base URLs must be examined.

## 4. Three core discovery dimensions of WSTG-INFO-04

### 4.1. Multiple base URLs on the same hostname

The root address `https://www.example.test/` might return only a default page or no content. Actual applications may reside at:

- `https://www.example.test/portal`
- `https://www.example.test/helpdesk`
- `https://www.example.test/legacy`
- `https://www.example.test/admin-console`

These paths can be found through internal links, sitemaps, robots.txt, API documentation, JavaScript, historical URLs, or content indexed by search engines. Some paths are not linked from the homepage yet remain accessible if the URL is known.

An unadvertised path must not be treated as a secret resource. If an application requires restricted access, it must enforce proper authentication and authorization. `robots.txt` is a directive for crawlers, not an access control mechanism.

### 4.2. Non-standard ports

HTTP typically uses TCP 80 and HTTPS typically uses TCP 443, but web services can run on other ports, such as 8000, 8080, 8443, or a custom port chosen by the organization. Administrative interfaces, legacy applications, monitoring dashboards, or testing services may be exposed on these ports.

When authorized, check the agreed port list within scope. If scanning the full TCP port range is required, explicit approval is mandatory because this activity can generate substantial traffic and affect systems. Do not infer that a port is HTTP solely from its port number or service label; verify the protocol using a safe, appropriate request.

### 4.3. Virtual hosts

DNS can map multiple domain names to the same IP. Web servers use the hostname in the HTTP `Host` header and Server Name Indication (SNI) information during the TLS handshake to select the appropriate virtual host or certificate.

For example, the same IP may serve `www.example.test`, `mail.example.test`, and `admin.example.test`. Accessing the IP directly might return only a default page, whereas accessing it with the matching hostname returns a different application.

Therefore, combine discovered domain names with the target IP and verify responses across both hostname and TLS. Do not send an arbitrary list of hostnames to a shared system without confirming scope and testing limits.

## 5. Passive collection before direct interaction

Passive collection uses public or already available data without actively generating traffic toward the target infrastructure. This approach is well-suited for building an initial candidate list, minimizing impact, and prioritizing active checks.

Common sources:

| Source | Information obtainable | Limitations to keep in mind |
|---|---|---|
| Public DNS records | A, AAAA, CNAME, NS, MX, TXT, CAA, and PTR | Records may be stale, use wildcards, or point to shared infrastructure |
| Passive DNS | Historical hostnames and addresses previously observed | Data depends on point in time and provider coverage |
| Search engines | URLs, subdomains, documents, login pages, and weakly linked paths | Indexed results may be outdated or incomplete |
| Certificate Transparency | Hostnames appearing in issued TLS certificates | A certificate does not prove the hostname is still active or currently in scope |
| Reverse-IP lookup | Hostnames observed on the same IP address | May mix multiple customers on shared hosting or CDN |
| Internet asset search engines | Banners, ports, certificates, and public service indicators | Results may be stale, incomplete, or inaccurate due to banner detection |
| Web archives | Old URLs, unadvertised legacy applications, and historical paths | Archived URLs do not prove the service still exists |
| Public documentation and repositories | Environment names, endpoints, hostnames, API structures, and deployment docs | Must verify source, update date, and data usage rights |

For each piece of collected data, record the source and retrieval timestamp. Do not merge hostnames from multiple sources into a confirmed asset list without checking DNS, ownership, and reachability.

### Certificate Transparency

Certificate Transparency (CT) is a system for publicly logging issued TLS certificates. A certificate's Subject Alternative Name field can reveal multiple hostnames, including `dev`, `staging`, `old`, `vpn`, or administrative interfaces.

Workflow for processing CT data:

1. Search for certificates associated with in-scope domains.
2. Extract hostnames from CN and SAN.
3. Normalize to lowercase, deduplicate records, and retain fully qualified names.
4. Resolve DNS to check whether the hostname still has active records.
5. Cross-check IP, CNAME, owner, and approved scope.
6. Perform active checks only after confirming the hostname is in scope.

CT may contain hostnames of decommissioned systems or domains once provisioned for a third-party service. Never assume every CT result is an active asset.

## 6. DNS and subdomain discovery

DNS enumeration helps identify names related to the target domain and determine the destinations to which they resolve. There are two groups of methods.

**Passive:** querying public DNS data, passive DNS, search engines, CT logs, reverse-IP, and indexed data sources. These methods do not directly probe application services.

**Active:** sending queries directly to DNS, resolving hostname lists, checking zone transfers, or generating candidates via wordlists and permutations. These activities may be logged and must remain within approved scope.

Some basic DNS queries on an authorized test domain:

```bash
# IPv4 and IPv6 address records
dig A example.test +short
dig AAAA example.test +short

# DNS servers and mail records
dig NS example.test +short
dig MX example.test +short

# TXT records and certificate authorization policies
dig TXT example.test +short
dig CAA example.test +short

# Reverse DNS for an in-scope IP address
dig -x 203.0.113.10 +short
```

For subdomain collection tools, passive mode can be used first:

```bash
subfinder -d example.test -silent
amass enum -passive -d example.test
```

Results must be consolidated, normalized, and re-resolved. If using wordlists, permutations, or brute force, rate limits and query volume caps must follow the Rules of Engagement. Only test zone transfers against DNS servers explicitly listed in scope; do not treat testing one server as authorization to test the entire provider infrastructure.

Wildcard DNS is a common source of confusion. A system may return the same IP for any random name under a domain. Test with a random hostname as a control and verify HTTP/TLS content before concluding a candidate is a real application.

## 7. Verifying virtual hosts and TLS SNI

When multiple hostnames resolve to the same IP, determine which hostnames actually serve applications. Data may come from DNS, CT, reverse-IP, owner-provided configurations, or links within applications.

For HTTPS, the hostname is sent in SNI to select a certificate during the TLS handshake; afterward, the HTTP `Host` header helps the server select the virtual host content. Testing tools must send the correct hostname and SNI. Accessing the IP alone may return a default certificate or default page and does not represent all applications on that IP.

Example of checking an approved hostname at a test IP reserved for documentation:

```bash
curl --resolve portal.example.test:443:203.0.113.10 \
  --head https://portal.example.test/
```

The command above forces the connection to the specified IP while still using the hostname in the URL, thereby preserving the proper Host header and SNI. Use only with authorized hostnames and IPs. Record status codes, certificates, redirects, response headers, and test timestamps.

Do not use the `Host` header to probe out-of-scope domains or bypass access controls. If the response changes based on the hostname, record that as virtual host evidence and proceed to verify ownership, application, and exposure level.

## 8. Discovering applications at base URLs and less visible paths

An application can reside under a path prefix rather than the root. Sources for finding base URLs include:

- Links in HTML, menus, footers, and error pages.
- `robots.txt`, `sitemap.xml`, manifest files, and `security.txt` documents.
- Legitimately published OpenAPI/Swagger specs, GraphQL schemas, and integration documentation.
- JavaScript bundles, source maps, frontend configurations, and URLs referenced in client-side code.
- Historical URLs from web archives or search engines.
- Paths in redirects, cookie paths, form actions, and links from applications within the same organization.
- Application lists, reverse proxy configurations, and gateway configurations provided by the owner.

If scope permits content discovery, use an appropriate path list, enforce rate limiting, and stop if signs of overload or abnormal impact appear. Record responses such as 200, 30x, 401, 403, and 404; do not rely on a single status code to conclude whether an application exists. For example, a reverse proxy may return 200 for a fallback page across all paths.

For each confirmed base URL, record the scheme, hostname, port, path prefix, application name, environment, and authentication requirements. An `/admin` path may simply be a valid login page; identifying it does not mean a vulnerability has been found.

## 9. Identifying web services on non-standard ports

The list of ports to check is determined by scope and assessment objectives. For an approved IP, the following example checks only a few common TCP ports in web environments:

```bash
nmap -Pn -sT -sV -p 80,443,8000,8080,8443 203.0.113.10
```

Where:

- `-Pn` skips the default host discovery step.
- `-sT` uses a TCP connect scan.
- `-sV` attempts service detection.
- `-p` restricts the list of scanned ports.

This is an illustrative example for an approved asset. If scanning a broader port range is needed, separate confirmation of scope, timing, rate, and load capacity is required. Do not scan shared CDN or provider IPs merely because an organizational domain resolves to that IP.

When a tool identifies a port as `http`, `https`, `ssl`, or `unknown`, verify the protocol. A TLS service is not necessarily HTTPS; a service with an HTTP banner could be a proxy or an administrative interface. Use a lightweight GET/HEAD request or a browser within authorized scope to determine the response, then associate the result with a specific hostname and application.

## 10. Verifying and classifying asset candidates

A hostname or port should become a confirmed asset only after sufficient supporting evidence is gathered. The following statuses can be used:

| Status | Condition | Next action |
|---|---|---|
| Candidate | Found via CT, search engine, passive DNS, or other data source | Check DNS, ownership, and scope |
| Resolved | Has an active DNS record or IP address | Check CNAME, IP, shared hosting, and ownership relationships |
| Reachable | Network or service response received from the testing location | Record port, protocol, timestamp, and access conditions |
| Application confirmed | Evidence of a specific application, virtual host, or base URL | Add to inventory and identify owner |
| In scope | Owner and Rules of Engagement confirm the asset is in scope | Proceed to approved testing steps |
| Out of scope | Asset is outside scope or controlled by a third party | Stop active testing and document exclusion reason |
| Retired/unreachable | Asset no longer resolves or does not respond at check time | Record timestamp, preserve history, and verify with owner |

Do not merge `resolved`, `reachable`, and `in scope` into a single status. A hostname may resolve without running a web service; an IP may respond yet belong to a provider; an application may exist yet be excluded from the current assessment.

## 11. Building an inventory and relationship map

An inventory should allow others to reproduce results and understand why an asset was brought into scope. Each record should contain at minimum:

| Field | Content |
|---|---|
| Asset ID | Stable identifier in the assessment record |
| Hostname/domain | Full name, normalized to lowercase |
| IP/CNAME | Address or DNS target at check time |
| Port/protocol | Port, TCP/UDP if applicable, and verified protocol |
| TLS/SNI | Certificate, SAN, SNI hostname, and expiration if applicable |
| Virtual host | Hostname sent in HTTP and content received |
| Base URL/application | Scheme, host, port, path prefix, and application name |
| Environment | Production, staging, development, test, or undetermined |
| Owner | Technical team, business team, or provider |
| Scope status | In scope, candidate, out of scope, or unverified |
| Discovery method | Passive DNS, CT, search, browser, DNS query, port scan… |
| Evidence | Logs, screenshots, responses, DNS results, or source references |
| Confidence | High, medium, or low with rationale |
| Last verified | Date, time, and time zone of the most recent check |

After building the inventory, draw the linkage graph domain → IP → port → virtual host → base URL → application. If architectural data is available, add CDN, WAF, reverse proxy, API gateway, authentication services, backends, and providers. Clearly mark confirmed relationships versus newly inferred ones.

The graph helps identify potentially shared points: multiple applications sharing a gateway, multiple hostnames sharing a certificate, environments sharing a cloud account, or applications sharing an authentication mechanism. These relationships guide subsequent testing steps, though they do not by themselves prove one application can access another's data.

## 12. End-to-end execution workflow

A workflow can be organized into five phases:

1. **Confirm inputs:** review approved scope, domains, IPs, excluded assets, methods, and limits.
2. **Passive collection:** search DNS, CT, passive DNS, reverse-IP, search engines, archives, and public documentation.
3. **Candidate generation:** normalize hostnames, deduplicate records, record sources, and assign initial confidence levels.
4. **Controlled active verification:** resolve DNS, check approved ports, verify SNI/Host, base URLs, and application responses.
5. **Inventory and handoff:** confirm owners, scope status, evidence, relationships, and open questions.

```mermaid
flowchart TD
    A[Scope and testing rules] --> B[Passive collection]
    B --> C[Candidate hostnames and services list]
    C --> D{Ownership and scope verified?}
    D -->|No| E[Record and request verification]
    D -->|Yes| F[Bounded active checks]
    F --> G[DNS, IP, port, SNI, Host, and base URL]
    G --> H[Asset inventory and graph]
    H --> I[Handoff to subsequent testing steps]
```

At each phase, record inputs and outputs. If an out-of-scope asset is discovered, return to the verification step and pause active checks until a clear decision is made.

## 13. Practical scenario: one IP serving multiple applications

The testing team is assigned `portal.example.test` and IP `203.0.113.10` in a lab environment. The Rules of Engagement permit passive DNS collection, checking an agreed list of TCP ports, and sending lightweight HTTP requests. There is no authorization to attempt logins, exploitation, or scanning shared provider IPs.

### Step 1: Passive collection

The team queries DNS for `portal.example.test`, inspects the TLS certificate, and searches CT logs for related hostnames. Results show `api.example.test` and `stage.example.test` appearing in the SAN of an older certificate. Reverse-IP also returns several other hostnames, but shows indicators of shared CDN infrastructure.

Newly discovered hostnames are placed in the candidate list. The team records sources, timestamps, and certificate status; they do not conclude that all are active.

### Step 2: DNS and scope verification

`api.example.test` resolves to the assigned lab IP and the owner confirms it belongs to the same product. `stage.example.test` resolves to an external provider without scope confirmation. The team marks `api.example.test` as a candidate cleared for further checks and keeps `stage.example.test` pending verification.

Other hostnames from reverse-IP are excluded from scanning because the IP may be shared with other customers.

### Step 3: Port and virtual host checks

On the approved IP, the team checks ports in the permitted list. Results show HTTPS on 443 and another web service on 8443. The team uses confirmed hostnames to test SNI and the Host header. Port 8443 returns a login page titled with an administrative application name; the team records the hostname, certificate, page title, and status code without testing credentials.

### Step 4: Finding base URLs

The portal page links to `/billing`. The application's sitemap also lists `/api/docs`. The team verifies these paths with lightweight requests within approved scope. `/billing` is a separate business application; `/api/docs` is API documentation. Both base URLs are recorded as two entries linked to the same virtual host.

### Step 5: Handoff

The final inventory includes `portal.example.test`, `api.example.test`, two base URLs on the portal, and an administrative interface on port 8443. `stage.example.test` remains an out-of-scope candidate awaiting owner confirmation. The team hands off the confirmed applications to entry point mapping and subsequent security testing.

| Candidate | Evidence | Final status |
|---|---|---|
| `portal.example.test:443/` | DNS, TLS, and HTTP response | In scope, application confirmed |
| `portal.example.test:443/billing` | Sitemap and separate application response | In scope, application confirmed |
| `portal.example.test:443/api/docs` | Link and API documentation | In scope, application confirmed |
| `portal.example.test:8443/` | Bounded port scan, SNI, and login page | In scope, management interface identified |
| `api.example.test:443/` | CT, DNS, and HTTPS response | In scope, application confirmed |
| `stage.example.test` | Old certificate, DNS pointing to external provider | Candidate, pending scope confirmation |

The scenario demonstrates the need to distinguish discovery results from verification results. A hostname may be found yet no longer active; an IP may hold multiple virtual hosts; a hostname may have multiple applications at different base URLs.

## 14. Evidence and reporting results

Good discovery output must be verifiable. Each finding should record:

- Original scope and WSTG version used.
- Tools, methods, and execution timestamps.
- Discovery source: DNS, CT, search engine, reverse-IP, HTTP response, or port scan.
- Verified hostname, IP, port, protocol, SNI, Host header, and base URL.
- Observed results: status code, redirect, certificate, title, banner, or identifying content.
- Owner, environment, and in-scope/out-of-scope status.
- Confidence level, data limitations, and remaining verification steps.
- Raw evidence or evidence storage location per organizational procedures.

Do not include tokens, session cookies, personal data, or sensitive content in widely distributed reports. If full request/response captures must be stored, protect the files with appropriate access controls and redact secrets in shared versions.

The results section should distinguish:

1. **Confirmed assets:** backed by current evidence and clear owner/scope.
2. **Candidates requiring verification:** traces exist, but active status or scope is not yet proven.
3. **Excluded assets:** out of scope, third-party, or confirmed by the owner as non-target.
4. **Assessment limitations:** disallowed methods, unavailable data sources, or unresponsive systems during the test window.

## 15. Common mistakes

- **Equating an IP with an application:** a single IP can host multiple virtual hosts and ports. Check hostnames, SNI, and services according to scope.
- **Checking only the homepage:** applications may reside at other path prefixes. Cross-reference sitemaps, links, documentation, and historical URLs.
- **Checking only ports 80/443:** web interfaces may run on other ports. Use the approved port list.
- **Treating CT logs as a current inventory:** old certificates do not prove hostnames remain active. Re-resolve and re-verify.
- **Scanning shared IPs:** reverse-IP or DNS may reveal multiple tenants. Verify control before running active checks.
- **Ignoring SNI and Host headers:** direct IP access may return only the default virtual host. Test with known hostnames.
- **Treating robots.txt as access control:** this file is only a crawler directive and can disclose path names. Access controls must be tested separately.
- **Trusting banners blindly:** the `Server` header or framework indicators may be hidden, modified, or belong to a reverse proxy. Combine multiple pieces of evidence.
- **Merging candidates with in-scope assets:** discovering a domain does not equal testing authorization. Maintain an ownership and scope confirmation step.
- **Omitting timestamps and sources:** DNS, CT, and asset search data change over time. Preserve sources and timestamps so results are reproducible.

## 16. WSTG-INFO-04 checklist

### Before testing

- [ ] Approved scope for domains, IPs, URLs, ports, and excluded assets is available.
- [ ] Passive/active methods, rate limits, and execution windows are agreed upon.
- [ ] Points of contact and procedures for out-of-scope asset discovery are defined.
- [ ] WSTG version and test scenario ID used are documented.

### Discovery

- [ ] Collect DNS, passive DNS, search engines, reverse-IP, and CT logs.
- [ ] Search for subdomains, hostnames, certificates, and historical URLs.
- [ ] Check discovered base URLs and path prefixes.
- [ ] Review non-standard ports within approved limits.
- [ ] Check virtual hosts using appropriate hostnames, Host headers, and SNI.
- [ ] Cross-check applications, environments, management interfaces, and related services.

### Verification and handoff

- [ ] Resolve and check operational status of each hostname.
- [ ] Confirm owners and in-scope/out-of-scope status.
- [ ] Deduplicate records, filter wildcards, and remove stale data.
- [ ] Build an inventory with sources, timestamps, evidence, and confidence levels.
- [ ] Map relationships domain → IP → port → virtual host → base URL → application.
- [ ] Explicitly note unverified candidates and assessment limitations.
- [ ] Hand off the confirmed application list to entry point identification and subsequent testing.

## 17. Conclusion

WSTG-INFO-04 helps testing teams build a more complete picture of accessible web applications within approved scope. Base URLs, non-standard ports, and virtual hosts must be examined concurrently; DNS, subdomains, certificates, CT logs, and public data should be combined; and ownership, reachability, and scope status must then be verified. An evidence-backed inventory and relationship graph serve as critical inputs so subsequent testing steps do not miss applications while keeping assessment activities within authorized boundaries.

## References

- [OWASP Web Security Testing Guide — Attack Surface Identification (Latest)](https://wstg.owasp.org/latest/05-Information_Gathering/04-Attack_Surface_Identification/)
- [OWASP WSTG v4.2 — Enumerate Applications on Webserver (WSTG-INFO-04)](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/01-Information_Gathering/04-Enumerate_Applications_on_Webserver/)
- [OWASP Web Security Testing Guide — Project home and version guidance](https://wstg.owasp.org/)
