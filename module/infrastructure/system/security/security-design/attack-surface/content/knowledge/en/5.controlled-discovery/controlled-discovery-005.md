# Virtual host discovery: controlled virtual host discovery

**Virtual host discovery** is the process of identifying websites, applications, or web services served from the same IP address or infrastructure cluster yet distinguished by hostname. A web server, reverse proxy, load balancer, CDN, or ingress controller can receive requests arriving at the same network address and route them to different applications based on the domain name sent in the request.

In attack surface management, inventorying only IPs and ports is often insufficient. One IP can serve multiple virtual hosts such as www.example.com, api.example.com, admin.example.com, and staging.example.com. Each name can lead to a different application, environment, authentication policy, or dataset. If a host is overlooked, security teams may undercount entry points or miss a legacy service that remains published.

Virtual host discovery must be performed within an authorized scope, with a clear list of domain names and target addresses, appropriate request rates, and a repeatable verification method. The goal is to build an accurate catalog and detect unintended configurations, while avoiding service disruption or expanding tests to out-of-scope infrastructure.

## How do virtual hosts work?

A server can receive multiple web requests on the same IP address and port. The server or proxy layer needs to know which service name the client wants to access in order to select the appropriate configuration.

With HTTP/1.1, clients typically send the host name in the Host header. With HTTP/2, the corresponding information is represented via the :authority pseudo-header. With HTTPS, TLS occurs before the server can read HTTP headers; clients typically send the server name in the **Server Name Indication (SNI)** extension of the TLS handshake. SNI helps the server select the appropriate certificate and TLS configuration before processing the HTTP request.

Therefore, two pieces of information must be distinguished:

- **SNI:** server name declared by the client during the TLS handshake; affects certificate and TLS configuration selection.
- **Host / :authority:** host name in the HTTP request; typically used to select the virtual host or application route.

In many systems, these two values must match. If SNI and Host differ, the proxy may reject the request, return a default virtual host, or process it under separate rules. Do not conclude a host does not exist from a single attempt with mismatched values.

~~~mermaid
flowchart TD
    CLIENT[Browser or client] --> IP[IP address and port 443]
    IP --> TLS[TLS handshake: SNI]
    TLS --> CERT[Select certificate and TLS configuration]
    CERT --> HTTP[HTTP request: Host / :authority]
    HTTP --> ROUTER[Web server / reverse proxy / ingress]
    ROUTER --> A[Virtual host: www.example.com]
    ROUTER --> B[Virtual host: api.example.com]
    ROUTER --> C[Virtual host: admin.example.com]
~~~

For example, three domains may resolve to the same IP address yet route to three different backends. Conversely, one domain may resolve via CDN or load balancer to multiple backend servers. Thus, the relationship between domain names, IPs, and applications is not necessarily one-to-one.

## Distinguishing DNS discovery and virtual host discovery

DNS discovery finds resolvable names and records. Virtual host discovery examines how a web server responds when receiving a specific host name. The two activities complement each other but do not produce the same result set.

| Aspect | DNS discovery | Virtual host discovery |
|---|---|---|
| Observed target | Domains, subdomains, records, and nameservers | Hostnames accepted and routed by a web server or proxy |
| Data sources | DNS zones, DNS APIs, domain records, certificate data | Web/proxy/ingress configurations, logs, controlled HTTP/TLS requests |
| Output | Names with DNS records or footprints | Hosts served, routes, or responses on specific IPs/ports |
| Limitations | Internal hosts or those without public records may be missed | A host may be configured yet unreachable from the testing location |
| Common pitfalls | Wildcard DNS or stale records create the illusion of many active hosts | Default vhosts, catch-all routes, or generic error pages create false positives |

A hostname that does not resolve publicly may still be configured in a reverse proxy and accessed over an internal network. A name with a DNS record also does not prove the target application is still running. Reconcile DNS, routing configuration, and actual responses.

## Why discover virtual hosts?

Virtual host discovery supports:

- Filling in missing web and API entry points in the attack surface inventory.
- Identifying accidentally exposed staging, test, demo, or administrative portals.
- Detecting legacy hosts, hosts with unknown owners, or hosts pointing to unmanaged backends.
- Reconciling domain names with applications, owning teams, environments, and processed data.
- Checking default virtual host configurations, catch-all routes, and behavior when Host is invalid.
- Identifying differences between intended configuration and hosts actually being served.
- Supporting change reviews when adding hostnames, switching backends, changing CDNs, or restructuring ingress.

A discovered host is not automatically a vulnerability. Verify owner, purpose, environment, reachability, authentication mechanisms, and data before ranking risk.

## Data sources for finding virtual hosts

Start with authoritative data and passive observation sources. They usually provide strong candidate lists without generating heavy traffic to services.

| Source | Collectible information | What to verify |
|---|---|---|
| DNS zones and DNS providers | A/AAAA, CNAME, wildcards, aliases, and managed names | Whether records remain valid and which resource they point to |
| Registrars and domain catalogs | Registered domains, declared subdomains, owners | Ownership and current usage purpose |
| Certificate inventory and Certificate Transparency | Names in Subject Alternative Name (SAN), wildcard certificates | Whether certificates fall within org scope and hosts remain active |
| Web servers and reverse proxies | Server blocks, virtual hosts, hostname-based routes, and default hosts | Which environment the configuration is deployed in |
| Load balancers, CDNs, and WAFs | Listeners, host rules, origins, and routes | Through which layer the host is exposed, and which backend receives requests |
| Kubernetes ingress and service mesh | Host rules, ingress, gateways, and target services | Namespace, workload, and accountable team |
| IaC and configuration repositories | Intended configuration, change history, and reviews | Whether repo configuration matches the running environment |
| DNS, HTTP, and TLS logs | Accessed host names, SNI, response codes, and timestamps | Whether logs have sufficient scope, retention, and context to verify |
| CMDB and service catalog | Service name, owner, environment, and dependencies | Whether declared assets match actual configuration |

Certificate Transparency can suggest hostnames previously included in public certificates, but does not prove the host is still active, the organization still owns it, or the service remains within testing scope. Similarly, a name in a configuration repository may be old configuration not yet deployed. Record the source and confidence level of each finding.

## Controlled virtual host discovery workflow

### 1. Define scope and execution authorization

Before sending requests, confirm in writing:

- Domains, subdomains, IPs, hostnames, and ports authorized for testing.
- Permitted environments: production, staging, test, or isolated environments.
- Source addresses or testing hosts to be used.
- Timeframe, request rate, and total request-count limits.
- Permitted method types, e.g., only GET or HEAD to the root path.
- Operational contacts and how to halt testing if signs of impact appear.
- Whether third-party systems or CDNs are in scope or require separate approval.

Do not extrapolate scope from a shared IP. An IP address belonging to a CDN, cloud, or hosting provider can serve many customers. Test only hostnames and resources confirmed to be in scope.

### 2. Compile candidate hostname list

Aggregate names from DNS zones, domain catalogs, certificates, proxy/ingress configurations, repositories, logs, and service owners. Normalize lowercase, trailing DNS dots, and relationships between subdomains and registered domains. Tag discovery source, timestamp, and verification status.

Prioritize lists declared or observed from the organization's own systems. If hostnames are inferred from passive data, mark them as candidates for verification; do not assume they are authorized for testing.

### 3. Establish a baseline for the IP and service

For each authorized IP/port, record:

- Whether connection succeeds and which protocol is in use.
- Response when sending requests with a known valid hostname.
- Response when omitting Host or using an approved test name per authorized procedure.
- TLS certificate, SAN, issuer, validity, and the name selected by the server via SNI.
- Headers, status codes, redirects, and response content characteristics.

Establishing a baseline helps distinguish a new host from the default site or generic error pages. If the IP sits behind a CDN or load balancer, clearly note the intermediary layer and do not infer the backend solely from the observed IP.

### 4. Verify each hostname in the allowlist

Send bounded requests to each hostname confirmed to be within scope. With HTTP, the Host header allows testing routing by name. With HTTPS, keep the hostname in the URL and map the connection to the target IP so the client sends the correct SNI and Host.

Illustrative example with documentation IP 192.0.2.10 and a test-environment hostname portal.example.com:

~~~bash
# HTTP: send Host header to an authorized IP
curl --head --max-time 5 -H "Host: portal.example.com" http://192.0.2.10/

# HTTPS: preserve hostname for SNI and Host, while connecting to designated IP
curl --head --max-time 5 --resolve portal.example.com:443:192.0.2.10 https://portal.example.com/

# Check TLS certificate selected via SNI
openssl s_client -connect 192.0.2.10:443 -servername portal.example.com
~~~

These commands are merely basic connectivity and response checks; replace hostnames and IPs with specific approved targets. The HEAD method may not be supported by the application. If receiving 405 or an unrepresentative response, switch to a single GET to the root path only when that is within approved scope. Do not send exploit payloads or probe unapproved paths.

### 5. Compare responses and classify results

Do not draw conclusions solely from the HTTP status code. Record multiple signals:

- Status codes, headers, and redirect chains.
- Selected TLS certificate, SANs, and names on the certificate.
- Page title, content type, and response size.
- Application or error-page fingerprints.
- Differences compared to known valid hostnames and the default vhost.
- Reproducibility under identical conditions.

If multiple hostnames return identical content, it may be the default site, wildcard route, generic error page, or shared application. If only certain names return consistently distinct content, that is a signal to reconcile against configuration and owners. Distinct content alone is still insufficient to confirm the host belongs to the organization or contains vulnerabilities.

### 6. Verify with configuration and owner

Reconcile discovered hostnames against server blocks, virtual hosts, listener rules, ingress, CDN host rules, and application configs. Ask the owner:

- Which application or environment does this host serve?
- Does it need to be public or internal-only?
- What are the target backend and data?
- Who approves creating and modifying hostnames?
- Are there DNS, certificate, CDN, or vendor dependencies?
- When retiring the service, who is responsible for deprovisioning the host and resources?

### 7. Update inventory and handle findings

For each verified hostname, record name, IP/target, port, protocol, SNI, application, environment, exposure level, owner, discovery source, and verification date. If a host's purpose is unclear, attach a pending-verification status with an assignee and deadline. Modify DNS or route configuration only through the change management process and after assessing dependencies.

### 8. Store evidence and close activity

Store test timestamp, execution source, targets, request configuration, response codes, certificates, and conclusions. Clearly list verified hostnames, unverified candidates, false positives, and untested portions. Notify the owner of results and update the inventory before closing the activity.

## How to identify default virtual hosts and false positives

An IP may answer every Host header with the same default page. This does not prove every hostname is individually configured. Common causes:

- **Default virtual host:** server returns a default website when Host matches no configuration.
- **Catch-all route:** proxy or application accepts any hostname and forwards to the same backend.
- **Wildcard DNS:** many individually undeclared names still resolve to the same IP.
- **Shared error page:** reverse proxy returns the same 404 or denial page for multiple hostnames.
- **CDN or shared hosting:** multiple customers share an IP; a new hostname can only be routed if registered in the provider's configuration.
- **Canonical redirect:** multiple hosts redirect to one primary hostname, making responses look alike.
- **WAF or rate limiting:** 403, 429, or challenge pages may obscure the real application.

To reduce false positives:

1. Compare against known valid hostnames on the same IP and port.
2. Compare against the default response when omitting Host or using an approved test host.
3. Keep SNI and Host matched to the hostname when testing HTTPS.
4. Record redirects and the final hostname after redirects.
5. Repeat a small number of checks under stable conditions at low request volume.
6. Reconcile against routing configurations or owner confirmation.

Do not use a single indicator such as status 200, a wildcard certificate, or a shared IP to assert a hostname is an active virtual host.

## Analyzing results and prioritizing risks

After verification, classify results by status and criticality:

| Status | Meaning | Next action |
|---|---|---|
| Verified and approved | Host is in scope, has purpose and owner | Add to or update inventory, maintain monitoring |
| Verified but unclear need | Host exists without current purpose | Request owner confirmation and plan to retain or retire |
| Public test host | Host belongs to test/staging yet is reachable from Internet | Assess data, authentication, debug settings, and restrict access |
| Default/catch-all | Response does not prove a dedicated virtual host | Record default behavior; do not count as a verified host |
| Unverified candidate | Trace exists from DNS, certificates, or logs without confirmed ownership | Find authoritative source and accountable party |
| Out-of-scope or third-party | Name or IP belongs to another party or lacks approval | Stop active testing; route details to appropriate contact |

Prioritization should consider reachability, data sensitivity, administrative privileges, business criticality, authentication posture, support status, and evidence certainty. An exposed admin host or a test environment containing real data generally warrants earlier review than a public documentation host designed and controlled for its purpose.

## Example: discovering a staging hostname on a shared IP

An operations team has the IP of a production load balancer and a list of two approved hostnames: www.example.com and api.example.com. While reconciling ingress configurations, the team sees an old hostname staging.example.com in a historical configuration file. Current DNS no longer has a record for this name.

The team should verify through these steps:

1. Check current configuration repositories and deployment history to determine whether the hostname is still configured.
2. Ask the application team whether staging moved environments or was decommissioned.
3. If approved, send a bounded HTTPS request to the load balancer IP with SNI and Host set to staging.example.com.
4. Compare certificates, redirects, status, and content against the two known hostnames and the default response.
5. If receiving a response identical to the default vhost, record this as default behavior; do not conclude staging is still active.
6. If a distinct route exists, reconcile backend, access controls, and owner before determining risk.
7. If staging is retired, submit a change request to remove leftover configuration, check dependencies, and update the inventory.

This example illustrates that a name in an old config is insufficient to prove a host is active; missing DNS records also do not prove the route configuration was removed. Coordinate configuration data, controlled testing, and owner confirmation.

## Operational safety during discovery

Virtual host discovery can generate load or trigger protective mechanisms if executed too fast or out of scope. Maintain these limits:

- Use an allowlist of approved hostnames, IPs, and ports; do not unilaterally expand to adjacent IPs or shared tenants.
- Limit rate, retry counts, and testing duration; start with one lightweight request per hostname.
- Prefer HEAD or GET to the root path; do not send exploit payloads, upload files, or perform data-mutating actions.
- Avoid large-scale hostname brute-forcing, fuzzing, or port scanning outside approved scope.
- Do not attempt to bypass WAFs, CAPTCHAs, authentication mechanisms, or rate-limiting controls.
- Monitor 429s, 5xx errors, abnormal latency, and operational alerts; stop testing if signs of impact appear.
- Respect limits and terms of CDNs, cloud providers, shared hosting, and third-party providers.
- Store minimal necessary evidence; avoid collecting user content or unrelated sensitive data.

If signs of data exposure or unauthorized access are discovered during testing, stop operations and escalate to the organization's incident reporting/response process. Do not continue exploring to determine exploitability without separate approval.

## Maintaining the virtual host inventory across changes

Virtual hosts may be added or removed during application deployments, CDN switches, ingress changes, domain consolidations, or campaign completions. Trigger inventory updates when:

- DNS records, certificates, or nameservers change.
- New listeners, host rules, ingress, or virtual hosts appear.
- Applications switch backends or environments.
- SaaS, CDN, or provider services are added, changed, or retired.
- Public exposure, authentication, or administrative privileges change.
- A hostname with an unknown owner or responses diverging from baseline are detected.

Each record should carry its most recent verification date and evidence source. Critical or public hosts should be reviewed more frequently than stable internal hosts. When retiring a host, confirm DNS, routes, certificates, backends, integration accounts, and application dependencies.

Useful metrics include count of verified hostnames, count of hosts without owners, count of public test hosts, count of hosts appearing only in historical sources, percentage of hosts with baselines, and resolution time for orphaned hosts. Metrics must separate verified hostnames from candidates or default responses to avoid distorting attack surface size.

## Common misconceptions

- **One IP has only one website.** Reverse proxies, web servers, and CDNs can serve multiple hostnames on the same IP.
- **A name with a DNS record means the virtual host is active.** DNS only indicates name resolution; route and service responses must be verified.
- **A name appearing in a certificate means the host is still active.** Certificates may be old, multi-domain, or third-party managed.
- **HTTP Host and TLS SNI are the same information.** They appear at different layers and can be processed independently.
- **Status 200 proves a valid host.** Default sites or catch-all routes can also return 200 for any hostname.
- **No public DNS means no virtual host.** Internal hosts or proxy-accessed hosts may lack public records.
- **Every hostname found on an IP can be tested.** Shared IPs may serve third parties; confirm scope before sending requests.
- **Discovery must send huge volumes of hostnames to be sure.** Sourced candidate lists and bounded verification checks typically yield more reliable results than uncontrolled high-volume traffic.

## Self-check

1. How are virtual hosts distinguished when multiple hostnames share one IP address?
2. At what stage and in what function does SNI differ from the Host header during an HTTPS connection?
3. Why do DNS discovery and virtual host discovery need to be reconciled with each other?
4. What signals help distinguish a dedicated virtual host from a default site or catch-all route?
5. Why is it necessary to keep the exact hostname in the URL when using curl --resolve to test HTTPS?
6. What limits must be confirmed before performing discovery on a CDN or shared hosting IP?

## Conclusion

Virtual host discovery helps detect websites and web services routed by hostname on the same IP or infrastructure cluster. A reliable workflow combines DNS, certificates, proxy/ingress configurations, and logs with bounded HTTP/TLS checks within an allowlist. Distinguishing SNI from Host, establishing baselines, recognizing default/catch-all behavior, verifying owners, and storing evidence ensures the inventory accurately reflects active entry points while minimizing false positives and operational risk.
