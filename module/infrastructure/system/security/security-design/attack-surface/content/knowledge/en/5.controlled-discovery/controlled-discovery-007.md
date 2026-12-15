# IP and host mapping

## Learning objectives

After this lesson, you can:

- Explain IP mapping and host mapping in the attack surface discovery process.
- Distinguish IP addresses, hostnames, FQDNs, DNS records, virtual hosts, and actual assets.
- Collect and reconcile information from DNS, cloud inventory, TLS certificates, CDNs, logs, and asset catalogs.
- Understand one-hostname-to-many-IP and many-hostnames-to-one-IP relationships.
- Verify mappings within authorized scope while recording timestamps, sources, and confidence levels.
- Identify confusing edge cases such as shared IPs, CDNs, NAT, load balancers, split-horizon DNS, and stale records.
- Maintain a re-verifiable IP-host map to support inventory, attack path analysis, and remediation prioritization.

## 1. What are IP and host mapping?

**IP mapping** is the process of determining relationships between IP addresses and related services or network assets. **Host mapping** is the process of identifying hostnames, fully qualified domain names (FQDNs), applications, or virtual hosts served via a specific IP address or infrastructure cluster.

In attack surface management, these two activities complement each other. DNS can show which IP a hostname resolves to; cloud data can show which load balancer or virtual machine owns that IP; web and TLS configurations can show which hostnames are served on the endpoint.

Illustrative example:

~~~text
portal.example.com  --A/AAAA-->  203.0.113.20
api.example.com     --CNAME-->   edge.example-cdn.net
edge.example-cdn.net --A/AAAA--> 203.0.113.40
                                  2001:db8:10::40
~~~

The addresses in this example belong to documentation ranges. They do not represent real systems.

Mappings are not always one-to-one relationships:

- One hostname can resolve to multiple IPv4 or IPv6 addresses.
- One IP address can serve multiple hostnames via virtual hosting.
- One hostname can return different IPs based on geographic location, time, or resolver.
- One IP may represent a CDN, load balancer, NAT gateway, or shared infrastructure rather than a single host.
- An old IP may still appear in historical data even when current DNS has changed.

Therefore, IP-host mapping should be understood as a set of relationships with timestamps and evidence sources, not a fixed conclusion about ownership.

## 2. Concepts to distinguish

| Concept | Meaning | Example |
|---|---|---|
| IP address | IPv4 or IPv6 address used for routing | 203.0.113.20 |
| Hostname | Identifying name of a machine or service | portal |
| FQDN | Fully qualified domain name of a host | portal.example.com |
| DNS record | DNS entry linking a name to data | A, AAAA, CNAME, PTR |
| Virtual host | Configuration serving multiple websites or applications on the same endpoint | portal and helpdesk sharing one IP |
| SNI | Server name sent by the client during the TLS handshake | portal.example.com |
| HTTP Host | Header identifying the hostname the client wants to access | Host: portal.example.com |
| Reverse DNS | PTR lookup from IP back to hostname | 203.0.113.20 → host.example.com |
| Asset attribution | Determining the actual asset, tenant, and owner | IP belongs to a production project load balancer |

A hostname is a logical name. An IP is a network address. A virtual host is how a server or proxy selects an application based on hostname. Asset attribution is the step of verifying which asset and owner an IP or hostname actually belongs to.

Do not treat two hostnames resolving to the same IP as proof that they belong to the same application or owner. Likewise, a PTR record pointing to a hostname does not prove that hostname is the sole service on that IP.

## 3. Role of IP-host mapping in attack surface inventory

IP-host mapping supports several security management activities:

### 3.1. Finding unrecorded assets

A new public IP may not yet exist in the CMDB. A new hostname may appear in DNS without being registered in the application catalog. Bidirectional reconciliation helps uncover assets requiring verification.

### 3.2. Identifying public entry points and services

Once hostnames and related endpoints are known, security teams can identify which applications, APIs, login portals, or administrative interfaces are exposed externally. This information helps check exposure and identify appropriate owners.

### 3.3. Understanding infrastructure dependencies

Hostnames may point to CDNs, WAFs, load balancers, or cloud services. A relationship map helps identify which layers are managed by the organization, which are operated by providers, and where configurations need inspection.

### 3.4. Analyzing changes over time

Comparing observations across runs detects changed IPs, new hostnames, deleted records, endpoints switching providers, or lingering old DNS records.

### 3.5. Supporting incident response

When logs record a suspicious IP or hostname, historical maps can help link the event to the application, environment, owner, and related services at the time the event occurred.

## 4. DNS and common record types

DNS (Domain Name System) maps domain names to data supporting routing and service discovery. When mapping, understand record types and their significance.

| Record | Function | Significance for IP-host mapping |
|---|---|---|
| A | Maps name to IPv4 | Identifies IPv4 addresses returned for a hostname |
| AAAA | Maps name to IPv6 | Identifies IPv6 addresses returned |
| CNAME | Alias pointing to another hostname | Traces name chains to final targets |
| PTR | Maps IP to name in reverse DNS | Provides hostname clues |
| NS | Specifies authoritative DNS servers | Identifies where a zone is managed |
| MX | Specifies mail receiving servers | Identifies related email infrastructure |
| TXT | Contains text data, verification, and policies | Can provide administrative or configuration info |
| SRV | Publishes service host and port | Locates service endpoints by name |
| CAA | Restricts CAs permitted to issue certificates | Helps understand certificate issuance controls |
| HTTPS/SVCB | Publishes service connection info | Can provide endpoint hints and connection parameters |

### 4.1. A and AAAA

A records return IPv4 addresses. AAAA records return IPv6 addresses. A hostname can have both record types, and clients may choose different connection paths depending on network and support capabilities.

Do not check only IPv4 and conclude the entire endpoint is mapped. IPv6 can be published and accessed independently of IPv4 configuration.

### 4.2. CNAME and resolution chains

A CNAME indicates that a hostname is an alias of another name. For example, an application hostname may point to a CDN or SaaS platform hostname.

When recording, store the initial hostname, the CNAME chain, and the final IP returned by the resolver. Chains can change over time and do not prove the organization owns all target infrastructure.

### 4.3. PTR and reverse DNS

PTR records provide a name associated with an IP address in the reverse DNS zone. Having a PTR is useful for clues, but many IPs lack PTR records or have only a generic technical name.

A shared IP may serve many hostnames even though PTR returns only one name. Therefore, reverse DNS is not a complete method for enumerating virtual hosts.

### 4.4. TTL and observation timestamps

TTL (Time To Live) indicates how long a resolver may cache a DNS answer. Low TTLs may accompany rapidly changing infrastructure, load balancing, or failover.

The map must store query timestamps and TTLs. If two queries return different IPs, that is not necessarily an error; it may be normal behavior for dynamic DNS or traffic distribution.

## 5. Relationship models between hostnames and IPs

### 5.1. One hostname to many IPs

A hostname may return multiple IPs for load distribution, redundancy, or serving multiple geographic regions.

~~~text
app.example.com
   |-- A     --> 203.0.113.21
   |-- A     --> 203.0.113.22
   |-- AAAA  --> 2001:db8:10::21
   |-- AAAA  --> 2001:db8:10::22
~~~

These IPs may belong to multiple nodes or a distributed service. Do not assume all IPs are separate hosts with identical configurations.

### 5.2. Many hostnames to one IP

Virtual hosting allows a single IP address to serve multiple websites or applications. Web servers, reverse proxies, or load balancers select the application based on SNI and HTTP Host.

~~~text
                 +--> portal.example.com
203.0.113.30 ----+--> api.example.com
                 +--> help.example.com
~~~

Multiple hostnames sharing an IP does not mean every hostname belongs to the same owner. Verify each hostname and management scope.

### 5.3. One hostname behind a CDN or WAF

A hostname may resolve to an edge node of a CDN or WAF. The observed IP is the edge IP, not necessarily the application's origin address.

~~~text
client
  |
  v
portal.example.com
  |
  v
CDN / WAF edge
  |
  v
load balancer
  |
  v
application origin
~~~

In this model, distinguish edge assets, origin, and backend services. Do not attempt to find or test the origin by guessing IPs; use only authorized inventory and configuration data.

### 5.4. Dynamic IPs, NAT, and load balancers

Public IPs can be dynamically allocated, change upon resource restart, or be attached to load balancers. A NAT gateway can represent many internal hosts when connecting outbound.

Therefore, an IP observed from the Internet side may not identify the internal source machine. Reconcile cloud resource IDs, network interfaces, NAT mappings, and logs at observation time.

### 5.5. Split-horizon DNS

A hostname may return different addresses depending on the querying resolver or network. For example, employees on a corporate network receive a private IP while public resolvers receive a reverse proxy's address.

The map must record query source, resolver location or type, and network context. Results from one resolver do not represent all users.

## 6. Data sources for mapping

Combine multiple sources because each has its own perspective and limitations.

| Source | Collectible data | Notes |
|---|---|---|
| Authoritative DNS zones | Current records and zone configuration | Reflects zones the querier is authorized to view |
| Recursive DNS resolvers | Resolution results per resolver | May be affected by caching and split-horizon |
| Cloud inventory/APIs | Public IPs, load balancers, network interfaces, resource IDs | Must cover the proper accounts/projects/subscriptions |
| CMDB and application catalogs | Owner, environment, criticality | May be out of sync with reality |
| Certificate inventory | SANs, hostnames, issuers, and certificate expirations | Certificates do not prove services are still active |
| Certificate Transparency | Domains appearing in public certificates | May contain legacy or out-of-scope domains |
| Passive DNS | Hostname-IP relationships over time | Data may be delayed, incomplete, or inaccurate |
| CDN/WAF configuration | Hostnames, origins, edges, and routes | Clearly distinguish edge infrastructure and origin |
| Load balancer inventory | Listeners, hostname rules, and backend pools | Does not imply authorization to test backends |
| Web server/reverse proxy config | Virtual hosts and served hostnames | Requires configuration read permissions |
| Firewall, NAT, and flow logs | Network flows and mappings at log time | May contain many shared IPs |
| EDR and network telemetry | Internal endpoints and connections | Does not fully represent Internet assets |

### 6.1. Starting from known catalogs

Create a list of confirmed root domains, hostnames, IPs, cloud resources, and owners. This list serves as an anchor for comparing against other discovery sources.

Do not automatically expand scope from a root domain to every seemingly related hostname. Wildcards, subdomains, and third-party assets must be confirmed under scoping policies.

### 6.2. Bidirectional collection

Perform reconciliation in both directions:

- **Hostname → IP:** which IPs does the hostname resolve to, through which CNAME chains, and at what time?
- **IP → Hostname:** which hostnames are associated with the IP according to DNS, virtual host configs, certificates, CDNs, or historical data?

Combining both directions helps locate missing relationships, stale records, and cases where one IP serves multiple hostnames.

### 6.3. Data normalization

Before comparing, normalize:

- Hostname casing.
- Trailing FQDN dots.
- IPv4 and IPv6 in consistent formats.
- CNAME chains and final hostnames.
- Timestamps in a uniform timezone.
- Environments and cloud identifiers.
- Current vs. historical status.

Do not delete historical data simply because it differs from current results. Keep timestamps and sources to explain changes.

## 7. Controlled IP and hostname verification

All active verification must stay within authorized scope. Before running commands, confirm hostnames, IPs, resolvers, methods, and rate limits. If ownership or scope is unclear, record only passive data and request verification.

### 7.1. DNS lookups

On systems with the dig tool:

~~~bash
# IPv4 lookup
dig +short A portal.example.com

# IPv6 lookup
dig +short AAAA portal.example.com

# CNAME lookup
dig +short CNAME portal.example.com

# PTR lookup from an illustrative IP
dig +short -x 203.0.113.20
~~~

On Windows PowerShell, you can use:

~~~powershell
Resolve-DnsName portal.example.com -Type A
Resolve-DnsName portal.example.com -Type AAAA
Resolve-DnsName portal.example.com -Type CNAME
Resolve-DnsName 203.0.113.20 -Type PTR
~~~

Results should be stored with timestamp and resolver. If results differ across resolvers, record each result rather than picking one address and discarding the rest.

### 7.2. Checking TLS information by hostname

When authorized to verify an HTTPS endpoint, inspect the certificate and SNI with:

~~~bash
openssl s_client -connect 203.0.113.20:443 \
  -servername portal.example.com </dev/null
~~~

The SNI parameter helps the server select the certificate or virtual host corresponding to the hostname. When accessing a shared IP, the same IP may return different certificates depending on SNI.

Do not treat hostnames in Subject Alternative Name (SAN) as sole proof of owner or active endpoint. A certificate may remain valid while the service has moved, or contain domains issued for third parties.

### 7.3. Verifying HTTP Host in an authorized environment

A reverse proxy can route by HTTP Host. When testing an approved application, ensure requests send the proper hostname and do not inadvertently fall back to a different virtual host.

The following command sends an HTTPS request to the stated hostname:

~~~bash
curl -sS -D - -o /dev/null https://portal.example.com/
~~~

This is a basic response-header read request, not proof that the entire application has been tested. Do not probe random hostnames on shared IPs or send test payloads without explicit authorization.

### 7.4. Distinguishing observed results from conclusions

DNS, TLS, or HTTP results show only what was observed at one point in time. They do not by themselves confirm:

- Who the legal owner of the asset is.
- Whether the IP belongs to an origin server or a CDN edge.
- Whether the hostname is still used for business purposes.
- Whether the service is vulnerable or secure.
- Whether all IP addresses or virtual hosts have been found.

Each conclusion requires appropriate corroborating evidence.

## 8. Host mapping at TLS and HTTP layers

### 8.1. SNI in TLS

SNI (Server Name Indication) is the hostname information a client sends during the TLS handshake. Servers can use it to select the appropriate certificate and virtual host configuration.

One IP can serve multiple hostnames over TLS. If a client omits SNI or sends a different hostname, the server may return a default certificate or a different application.

### 8.2. HTTP Host

After establishing the connection, HTTP Host indicates the hostname the client wishes to access. In HTTP/1.1, this is the Host header. In HTTP/2 and HTTP/3, equivalent information is represented by the authority pseudo-header.

SNI and HTTP Host normally indicate the same hostname, yet they are two distinct parts of the connection process. Proxy misconfigurations can cause mismatches between them.

### 8.3. Default virtual host

When a request matches no configured hostname, the web server may return the default virtual host. This response does not prove an arbitrary hostname is a valid asset.

During inventorying, clearly record hostnames confirmed from DNS or configuration and the responses returned when using those hostnames. Do not infer a complete list from default responses.

## 9. IPv4, IPv6, and special cases

### 9.1. IPv4 and IPv6

IPv4 and IPv6 can both serve a single hostname. Firewall policies, logging, and routing may differ between the two protocols.

When inventorying, record separately:

- IPv4 and IPv6 addresses.
- Observation source and timestamp.
- Network or provider owning the address range.
- Related cloud resources or endpoints.
- Exposure status and corresponding controls.

Do not assume IPv6 is protected identically to IPv4. Reconcile firewall and security group configurations for each protocol.

### 9.2. Private IPs and public IPs

Private IPs are meaningful only within a private or connected network scope. An internal hostname may resolve to a private IP when queried from the corporate network.

Explicitly record address type, network scope, and query source. Do not place private IPs onto public Internet target lists without confirming context and testing authorization.

### 9.3. NAT and representative addresses

Multiple internal machines may exit to the Internet through one public NAT IP. One public IP does not equate to one server. Use NAT tables, flow logs, or cloud network inventory to link back to internal resources when authorized to access them.

### 9.4. Anycast and CDN

Anycast can cause the same IP to be served from multiple points of presence. CDNs may also return different addresses by region or time.

Do not treat IP differences as proof of an owner change. Record the resolver, observation region, and provider if verified.

### 9.5. Shared IPs

An address may serve multiple customers or tenants. Reverse DNS, WHOIS/RDAP, and ASN data provide only clues about the network operator or organization managing the IP block, not definitive ownership of individual applications.

Do not scan an entire IP or test out-of-scope virtual hosts simply because an organizational hostname resolves to that IP.

## 10. Assessing mapping confidence

Each hostname-IP relationship should carry a confidence level based on source and evidence.

| Level | Reference criteria | Usage |
|---|---|---|
| High | Confirmed by current DNS and owner inventory/configuration | Can be used as a verified relationship |
| Medium | Obtained from a reliable technical source yet not reconciled with owner | Keep in needs-confirmation state |
| Low | Based on historical data, PTR, passive DNS, or indirect inference | Use solely as a discovery clue |
| Unknown | Sources conflict or timestamp cannot be determined | Do not use as basis for active operations |

Confidence should attach to individual relationships and timestamps, not necessarily the entire asset. A hostname may have a high-confidence current A record while its relationship to a specific owner remains unverified.

### 10.1. Handling conflicting data

If public DNS and cloud inventory yield different results, check:

- Sync timing and TTL.
- Split-horizon DNS or different resolvers.
- Dynamic IPs, failover, and load balancing.
- Stale records or unexpired caches.
- CDNs, proxies, and origins.
- Cloud accounts or tenants not yet ingested into inventory sources.

Do not overwrite one result with another without preserving source and timestamp.

## 11. Fields required in an IP-host mapping record

A useful record must answer which hostname links to which IP, based on what evidence, at what time, and who is accountable for verification.

| Field | Content |
|---|---|
| Mapping ID | Relationship identifier |
| Hostname/FQDN | Host or service name |
| IP address | IPv4 or IPv6 |
| Record type | A, AAAA, CNAME, PTR, or configuration relationship |
| CNAME chain | Alias chain if present |
| Port/protocol | Confirmed port and protocol |
| Service/virtual host | Identified application or service |
| Environment | Production, staging, development, or unknown |
| Provider/network | Provider, ASN, or cloud resource if verified |
| Asset owner | Business and technical owners |
| Scope state | In-scope, out-of-scope, conditional, or unknown |
| Source | DNS, cloud inventory, TLS, configuration, logs, or passive sources |
| Observed at | Observation timestamp |
| TTL | Record TTL if applicable |
| Confidence | Confidence level |
| Evidence reference | Reference ID pointing to evidence |
| Review status | Confirmed, pending, stale, or disputed |

Illustrative example data:

~~~yaml
mapping_id: MAP-001
hostname: portal.example.com
records:
  - type: A
    value: 203.0.113.20
    ttl: 300
  - type: AAAA
    value: 2001:db8:10::20
    ttl: 300
service:
  type: web_application
  environment: production
owner:
  team: customer-platform
scope_state: in_scope
evidence:
  source: authoritative_dns_and_cloud_inventory
  observed_at: "2026-11-20T09:30:00Z"
  confidence: high
review_status: confirmed
~~~

The example uses documentation domains and addresses. In a real inventory, use asset identifiers and internal evidence references; do not include tokens, passwords, or sensitive data in records.

## 12. Change analysis and anomaly detection

Comparing mappings over time can help detect:

- New hostnames resolving to public IPs.
- Production hostnames unexpectedly pointing to different IPs or providers.
- Newly appearing AAAA records lacking IPv6 controls.
- CNAMEs pointing to services no longer managed by the organization.
- Old IPs lingering in configurations or documentation.
- An IP shared by multiple unverified hostnames.
- Hostnames disappearing from DNS while still referenced in applications or certificates.
- PTR or ASN changes due to provider range reassignments.

Not every change is an incident. It may be a valid deployment, region migration, CDN swap, or failover. Reconcile change tickets, owners, and deployment schedules before drawing conclusions.

### 12.1. Identifying orphaned DNS records

A record can become orphaned when the target service has been deleted yet the CNAME or A record remains. If the target is a third-party service allowing resource re-registration, hostname takeover risk may arise.

Handling workflow:

1. Verify the record still exists and record the resolution chain.
2. Identify target service and owner via authorized sources.
3. Check whether the service is still used by the organization.
4. Assess dependencies and takeover risk.
5. Request the owner to handle the record or resource per change processes.
6. Re-verify DNS after remediation.

Do not unilaterally register resources at providers or modify DNS without management authorization.

## 13. Controlled IP-host mapping workflow

An operational workflow can include the following steps:

1. **Confirm scope:** define domains, IPs, cloud accounts, environments, and authorized methods.
2. **Collect initial catalog:** retrieve known hostnames, IPs, and owners from CMDB or official sources.
3. **Collect DNS:** record A, AAAA, CNAME, PTR, and related records from appropriate resolvers.
4. **Reconcile infrastructure:** link IPs to cloud resources, load balancers, CDNs, NAT, or providers.
5. **Identify virtual hosts:** use DNS, TLS, proxy configs, and authorized application data.
6. **Controlled verification:** perform active queries or requests strictly on approved targets.
7. **Normalize and attach evidence:** store source, timestamp, TTL, confidence, and scope status.
8. **Reconcile with catalog:** detect new hostnames or IPs, stale records, and unverified relationships.
9. **Route to owners:** classify, assess risk, and create remediation tasks.
10. **Monitor changes:** update when DNS, cloud, CDN, or architecture changes.

### 13.1. Operational safety limits during discovery

- Do not scan wide IP ranges simply because one IP in the range relates to the organization.
- Do not probe random hostnames on shared IPs or CDNs.
- Do not access origins via guessed IPs.
- Do not send payloads, attempt logins, or exploit during basic mapping steps.
- Limit request rates and counts per approval.
- Stop when signs of service impact appear or out-of-scope targets are encountered.
- Store minimal evidence and avoid collecting unnecessary user data.

IP-host mapping describes the observable surface. Vulnerability testing or exploitation requires separate scope and authorization.

## 14. Practical example: mapping hostnames through a CDN

An organization has hostnames portal.example.com and api.example.com. Both are configured through a CDN. The inventory team wants to determine relationships between hostnames, edge IPs, and backend applications.

Workflow:

1. Query DNS within authorized scope and record each hostname's CNAME.
2. Record A and AAAA records returned by resolvers, including resolver, TTL, and timestamp.
3. Reconcile hostnames against CDN/WAF configurations supplied by the owner to identify edge services.
4. Reconcile load balancer configurations and origin inventory to understand backend routing.
5. Identify virtual hosts, listeners, and applications using readable authorized configs.
6. Explicitly mark observed IPs as edge, load balancer, or origin; do not collapse them into one asset.
7. Verify owner and scope status for each layer.
8. Update the mapping and monitor changes when CDNs or origins transition.

The resulting structure may look like:

~~~text
portal.example.com --> CDN edge --> portal load balancer --> portal app
api.example.com    --> CDN edge --> API load balancer    --> API service
~~~

This diagram is illustrative only. An edge IP may be shared across multiple hostnames and customers; do not use that IP to infer a complete asset list.

## 15. IP and host mapping checklist

Before completing a mapping cycle, check:

- [ ] Scope of domains, IPs, environments, and methods is confirmed.
- [ ] Hostname list includes FQDNs and owner status.
- [ ] A and AAAA records have been checked.
- [ ] CNAME chains are stored completely.
- [ ] PTR is used as a clue and not treated as sole proof of owner.
- [ ] Resolvers and observation timestamps are recorded.
- [ ] TTLs and dynamic DNS behavior are considered.
- [ ] CDNs, WAFs, load balancers, NATs, and origins are distinguished.
- [ ] Shared IPs and virtual hosts are handled cautiously.
- [ ] SNI and HTTP Host are properly understood when verifying HTTPS.
- [ ] IPv4 and IPv6 are evaluated separately.
- [ ] Mappings carry source, evidence, and confidence.
- [ ] Unverified assets remain in unknown status.
- [ ] Out-of-scope assets are not actively tested.
- [ ] DNS changes are reconciled with owners and deployment schedules.
- [ ] Orphaned record findings are routed for handling and verified post-remediation.

## 16. Common pitfalls

**Assuming one hostname has only one IP:** DNS can return multiple addresses by protocol, region, time, or load-balancing policy.

**Assuming one IP has only one hostname:** virtual hosting, CDNs, and reverse proxies allow multiple hostnames to share an IP.

**Querying only IPv4:** omitting AAAA can leave IPv6 endpoints unrecorded and uncontrolled.

**Treating PTR as a source of truth:** PTR records may be stale, missing, or generic technical names.

**Mistaking CDN IPs for origins:** edge IPs typically do not identify backend application servers.

**Merging edge, load balancer, and origin into one asset:** each layer has distinct owners, boundaries, and controls.

**Omitting timestamps and resolvers:** DNS results change by cache, location, and time; lacking context makes data hard to re-verify.

**Probing arbitrary hostnames on shared IPs:** doing so can touch out-of-scope tenants or assets.

**Treating mappings as proof of ownership:** DNS or TLS relationships are merely technical evidence; owners must be verified via appropriate management sources.

**Not tracking stale records:** records persisting after service retirement can create exposure or hostname takeover risk.

## 17. Conclusion

IP and host mapping is foundational to understanding the hostnames, network addresses, services, and infrastructure layers forming the attack surface. Accurate mapping requires combining DNS, cloud inventory, CDN/WAF configurations, load balancers, TLS, logs, and asset catalogs.

Each relationship requires provenance, timestamp, TTL, confidence, owner, and scope status. Clearly distinguishing edge from origin, shared IPs from dedicated assets, IPv4 from IPv6, and current data from history helps prevent false conclusions. When executed within authorized scope and continuously updated, IP-host mapping supports discovering new assets, analyzing attack paths, and prioritizing exposure remediation.

## Key terms to remember

- **IP mapping:** determining relationships between IP addresses and network services or assets.
- **Host mapping:** determining hostnames, FQDNs, and virtual hosts served through infrastructure.
- **FQDN:** fully qualified domain name of a host.
- **A/AAAA:** DNS records mapping hostnames to IPv4/IPv6.
- **CNAME:** alias record pointing to another hostname.
- **PTR:** reverse DNS record mapping an IP to a hostname.
- **TTL:** duration a resolver may cache a DNS answer.
- **SNI:** hostname sent by the client during the TLS handshake.
- **Virtual hosting:** serving multiple hostnames or applications on the same endpoint.
- **CDN edge:** point of presence of a content delivery network receiving client requests.
- **Origin:** source server or service behind a CDN/reverse proxy.
- **Split-horizon DNS:** returning different DNS answers depending on the querying resolver or network.
