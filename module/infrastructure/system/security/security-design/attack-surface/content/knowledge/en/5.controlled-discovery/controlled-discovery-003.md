# DNS discovery

DNS is the naming and routing layer that helps users, applications, and services find one another on a network. A domain name can lead to a public website, API, administrative portal, mail gateway, cloud service, or test environment. DNS records therefore provide critical clues for identifying an organization's assets and exposure points.

**DNS discovery** is the process of collecting, verifying, and linking domain names, hostnames, and DNS records to their corresponding assets and services within an authorized scope. The goal is to build a verifiable catalog of domain names and resolution points owned or managed by the organization, detect outdated configurations, and understand which services are reachable through those names.

DNS discovery is part of attack surface management because hostnames can reveal applications, environments, providers, IP addresses, and inter-service relationships. An old name pointing to a deleted resource, an overly broad wildcard record, or a CNAME whose target is no longer valid can introduce risk. Discovery results must be verified with owners and actual systems before drawing conclusions.

## 1. DNS and discoverable information

DNS (Domain Name System) maps domain names to the information required to locate services. When a user accesses app.example.com, a resolver queries DNS for matching records and responds based on zone configuration and resolution policies.

A domain can have multiple record types. Each type provides a different piece of information:

| Record type | Function | Value for discovery |
|---|---|---|
| A | Maps a hostname to an IPv4 address | Find IPv4 addresses to which the hostname currently resolves |
| AAAA | Maps a hostname to an IPv6 address | Detect IPv6 access paths that might otherwise be missed |
| CNAME | Creates an alias pointing to another hostname | Identify dependencies on external services or providers |
| MX | Specifies mail servers receiving email | Identify email infrastructure and related providers |
| NS | Specifies authoritative DNS servers for a zone | Identify where a zone is managed and resolved |
| SOA | Contains administrative and zone synchronization info | Helps identify primary server, serial, and DNS administration info |
| TXT | Stores text for multiple purposes | May indicate domain verification, SPF, or service information |
| SRV | Publishes host and port for a service | Find services published by service name |
| CAA | Restricts certificate authorities permitted to issue for a domain | Understand certificate issuance policy |
| PTR | Maps an IP address back to a hostname | Cross-check hostnames when managing reverse DNS zones |

Not every record is public or configured for every hostname. Internal DNS may answer differently from public DNS; some services use separate service discovery. Therefore, results from a single resolver do not represent the organization's entire view.

### 1.1. Domain, zone, and hostname

- **Domain:** a name in the DNS namespace, e.g., example.com.
- **DNS zone:** a portion of the namespace managed as a single unit of configuration and delegation. A zone can contain many records and delegate a branch to another zone.
- **Hostname:** the name of a host or service, e.g., api.example.com.
- **FQDN (Fully Qualified Domain Name):** the complete name identifying a location in the DNS hierarchy, e.g., api.example.com.
- **Subdomain:** a name beneath another domain, e.g., api.example.com is a subdomain of example.com.

A domain can be split across multiple zones or managed by multiple providers. Knowing the root domain does not mean the organization controls every subdomain or related hostname. Verify ownership and delegation scope before testing.

## 2. Why is DNS discovery important?

DNS often reflects deployment history and system changes. Hostnames may be created for experimental projects, migrations, partners, or temporary services and then forgotten after the project ends.

DNS discovery helps:

1. **Identify uninventoried hostnames:** find subdomains, APIs, staging environments, administrative portals, or auxiliary services not yet recorded.
2. **Link names to infrastructure:** identify which IP, load balancer, CDN, cloud resource, or provider a hostname points to.
3. **Detect stale configurations:** find records pointing to decommissioned resources, unmanaged addresses, or CNAME targets that no longer exist.
4. **Understand external dependencies:** identify email providers, CDNs, SaaS, authentication services, and integrations published via DNS.
5. **Support scoped testing:** provide a verified list of hostnames so testing teams know which systems are within authorized scope.
6. **Track changes:** detect new hostnames, changed addresses, new zones, or deleted records.
7. **Prioritize hardening:** focus on public domains leading to critical services, administrative environments, or resources holding sensitive data.

DNS discovery does not by itself determine whether a hostname is vulnerable. It supplies data to connect names, assets, exposure points, owners, and controls that require verification.

## 3. Defining scope and authorization before discovery

DNS discovery must begin with an organization-authorized scope. The fact that a hostname can be queried publicly does not prove the operator has permission to test the system behind that hostname.

Before collecting data, specify:

- Root domains and zones under the organization's management.
- Subdomains, tenants, cloud accounts, and environments included.
- Partner or vendor domains excluded.
- Authorized data sources, e.g., internal records, passive DNS, or standard DNS queries.
- Permitted active operations, query counts, rate limits, and timeframes.
- DNS servers or resolvers authorized for querying.
- Approvers, incident contacts, and finding reporting channels.
- Stop conditions if there are signs of service impact or scope drift.

If scope allows only passive collection and standard DNS queries, do not unilaterally expand into port scanning, application testing, authentication attempts, or exploit checks. Those activities require separate scope and approval.

### 3.1. Distinguishing passive and active discovery

| Method | Description | Characteristics |
|---|---|---|
| Passive DNS | Uses resolution data observed and stored by data providers | Generates little direct query traffic to target infrastructure; data may be delayed or incomplete |
| Certificate Transparency | Finds domains appearing in public certificate logs | Can uncover hostnames listed in certificates; does not prove the hostname is still active |
| Internal records | Collects from DNS providers, cloud inventory, IaC, CMDB, and operational records | Can indicate ownership and authoritative configuration |
| Standard DNS queries | Queries a resolver for a specific name or record type | Verifies resolution status at query time |
| Bounded name-list discovery | Checks hostnames derived from an approved list | Requires rate, count, and domain scope limits |
| Zone transfer | Receives a copy of zone data from an authoritative server | Performed only when authorized and explicitly approved |

Passive DNS and Certificate Transparency are suggestive sources, not final confirmation sources. Data may be stale, contain hostnames not under management, or reflect decommissioned names.

### 3.2. Avoiding unintended scope expansion

Do not infer testing authorization solely from a DNS result, a certificate, or a CNAME link. If a domain points to a provider's infrastructure, the organization's use of that service does not mean the organization is authorized to test the provider's infrastructure.

When encountering an out-of-scope domain or destination, record the relationship and escalate to the owner for review. Do not continue active interaction with out-of-scope systems.

## 4. Data sources for DNS discovery

A reliable inventory should combine multiple sources while recording the source and collection timestamp.

### 4.1. DNS providers and internal zones

The most authoritative sources are typically the organization's DNS management accounts, authorized zone exports, DNS-as-Code configurations, or infrastructure management systems. These sources can provide:

- Declared zones and hostnames.
- Record types, values, TTLs, and statuses.
- Person or team managing the zone.
- Change history if supported by the platform.
- Delegation relationships between parent and child zones.

This is a key source for determining intended configuration and owners. However, a record existing in a zone does not prove the target service is still running or securely configured.

### 4.2. Passive DNS

Passive DNS aggregates observations of DNS responses over time. It can help find legacy hostnames, previously used addresses, or relationships between domains and IPs.

When using it, note:

- Data may have latency and varying retention periods.
- Not all queries are observed.
- A shared IP may serve multiple organizations.
- Historical records do not prove an asset is still active.
- Comply with the data source's terms of use and access permissions.

### 4.3. Certificate Transparency

Certificate Transparency (CT) is a public log system recording TLS certificates. Searching by root domain can reveal hostnames previously included in certificates, including names not yet present in current catalogs.

CT logs are solely a discovery source. Certificates may be expired, revoked, or issued for hostnames no longer in use. Cross-check against current DNS, certificate configuration, and owners before drawing conclusions.

### 4.4. Cloud inventory and deployment configuration

Reconcile DNS against:

- Load balancers, ingress, API gateways, and CDNs.
- Cloud resources, static hosting, object storage, and managed services.
- Kubernetes ingress, services, and service mesh configurations.
- Infrastructure as Code, deployment pipelines, and environment variables.
- Certificate managers, WAFs, and reverse proxy configurations.

Reconciliation helps answer which resource a hostname points to and whether that resource has an owner.

### 4.5. Operational logs and observations

DNS resolver logs, gateway logs, CDN logs, and application telemetry can show which hostnames are actually being used. These sources help distinguish surviving configurations from names actively called in production operations.

Logs must be handled according to privacy and retention policies. Do not include query contents or sensitive data in reports unless necessary.

## 5. Controlled DNS discovery workflow

A practical workflow should combine configuration data, passive sources, and verification queries within approved scope.

### Step 1: Confirm authorized domains and zones

Compile root domains, child zones, owning organization, DNS provider, and contacts. Verify management authority via internal records or confirmation from an authorized owner. Clearly mark third-party domains and exceptions.

### Step 2: Collect hostnames from available sources

Extract records from DNS providers or DNS-as-Code configurations. Supplement with hostnames from the CMDB, cloud inventory, certificate inventory, CT logs, and passive DNS within permitted scope.

### Step 3: Normalize names and deduplicate

Normalize casing, trailing FQDN dots, and IDN representations if applicable. Retain the original hostname and discovery source. Do not merge distinct names simply because they currently resolve to the same IP.

### Step 4: Verify current DNS

For each in-scope hostname, query necessary record types via an authorized resolver. Record answers, TTL, resolver, timestamp, and resolution status. Authoritative DNS servers may be cross-checked if procedures allow.

Example standard DNS queries for documentation domain example.com:

~~~bash
dig example.com A
dig example.com AAAA
dig example.com NS
dig example.com MX
dig example.com TXT
dig example.com SOA
dig +dnssec example.com A
~~~

These commands illustrate querying a resolver for specific records; they do not test services behind the hostname. Replace the example domain with an approved in-scope domain and use the organization's designated resolver.

### Step 5: Resolve relationships and link assets

Trace CNAME chains, destination IPs, NS delegations, and relationships between hostnames and applications, cloud resources, APIs, or providers. Note whether destinations are internal or third-party. If a hostname resolves via a CDN or shared load balancer, do not assume the returned IP is a dedicated organizational server.

### Step 6: Verify owner and service status

Reconcile the hostname with the application owning team, deployment configuration, and domain administrator. If testing behind-the-scenes services is needed, perform it separately within an approved testing scope. Do not treat a successful DNS response as proof that the application is functioning normally or securely.

### Step 7: Classify findings and route for action

Classify active names, unverified names, stale records, potentially orphaned CNAMEs, hostnames with unknown owners, and configurations needing review. Record confidence level, evidence, and next action.

### Step 8: Update inventory and store evidence

Store normalized records, data sources, query timestamps, resolvers, and verification status. Assign an owner and review date. Retain change history to enable comparisons over time.

## 6. Record types requiring attention

### 6.1. A and AAAA

A and AAAA show the IPv4 or IPv6 address to which a hostname resolves. Both must be checked because a service may be published over IPv6 even if older inventories list only IPv4.

Do not conclude an IP is a dedicated organizational asset solely from an A/AAAA record. The IP may belong to a CDN, cloud load balancer, shared hosting, or provider. Verify ownership and service relationships via authoritative sources.

### 6.2. CNAME

A CNAME indicates a hostname is an alias of another hostname. This commonly appears when using CDNs, SaaS, website hosting, or cloud services.

A CNAME pointing to a target that no longer exists or a deallocated provider resource can create a **dangling DNS** risk. Under certain conditions, another party could re-register the target resource and receive traffic intended for the old hostname. This is a condition requiring verification with the provider and owner, not proof that the hostname can definitely be taken over.

When a suspicious CNAME is detected:

- Verify whether the hostname is still in use.
- Identify the owning team and target service.
- Check resource status via an authorized management console or API.
- If no longer in use, remove or update the record via the DNS change process.
- If still needed, restore linkage to a valid resource and verify ownership.

Do not register the target resource or perform takeover tests without explicit approval.

### 6.3. MX and TXT

MX identifies email receiving infrastructure. TXT is commonly used for SPF, domain verification, email policies, and various integrations. These records can reveal providers or security configurations.

When reviewing email, evaluate consistency of SPF, DKIM, and DMARC alongside actual providers. Do not delete a TXT record simply because its purpose is unclear; doing so may disrupt service verification or email delivery. Identify the owner before making changes.

TXT records sometimes contain verification tokens or configuration details. Do not republish values that could aid abuse in public reports; store only necessary details in controlled systems.

### 6.4. NS and SOA

NS indicates authoritative DNS servers for a zone. SOA contains administrative and synchronization metadata. Review:

- Is the zone properly delegated to the managing provider?
- Are the DNS servers still under control of the organization or an authorized provider?
- Do child zones have distinct owners and change processes?
- Are serial numbers and SOA details consistent with operational models?
- Are there old NS records or unmanaged delegations?

### 6.5. SRV, CAA, and PTR

SRV can publish service locations such as voice, chat, or internal services. CAA expresses policy on which CAs are permitted to issue certificates for a domain. PTR supports cross-checking hostnames via reverse DNS.

These record types must be interpreted in the context of actual architecture. An SRV record does not prove a service is reachable from the Internet; a PTR record is likewise not the sole source of confirmation for IP ownership.

## 7. Wildcards, split-horizon, and DNSSEC

### 7.1. Wildcard DNS

Wildcard records can cause many individually undeclared hostnames to resolve to the same destination. This is useful for certain architectures but complicates discovery: a successful DNS answer does not prove that the hostname represents a deployed application.

When encountering wildcards:

- Identify which zone has the wildcard configured and its purpose.
- Compare known hostnames against random names in an authorized test environment to understand wildcard behavior.
- Reconcile with ingress, virtual host, and actual application configurations.
- Do not enter every wildcard-resolved name into the inventory as a separate service.

### 7.2. Split-horizon DNS

Split-horizon DNS returns different answers depending on the resolver, network, or location of the querier. For example, internal.example.com may resolve to a private address when queried from the corporate network yet return no public answer.

For a complete inventory, explicitly record the query perspective: public resolver, internal resolver, VPN network, or cloud environment. Recording an answer without its source can cause teams to misunderstand reachability scope.

### 7.3. DNSSEC

DNS Security Extensions (DNSSEC) add integrity and origin authentication for DNS data via digital signatures along the resolution chain. DNSSEC helps validating resolvers verify whether an answer was validly signed according to the chain of trust.

DNSSEC does not encrypt DNS queries, does not protect website content, and does not replace TLS. When reviewing, check zone signing, DS records in the parent zone, validation status, and key rotation procedures. Misconfigurations in the DNSSEC chain can cause validating resolvers to reject valid answers.

## 8. Common risks detected via DNS

| Finding | Why it matters | Verification direction |
|---|---|---|
| Hostname with unknown owner | No accountable team for monitoring and hardening | Reconcile CMDB, cloud inventory, and deployment teams |
| Record pointing to old IP | May lead to unmanaged resources or misrouting | Check IP ownership and infrastructure configuration |
| Dangling CNAME | May reference a deallocated provider resource | Verify resource status via authorized management channels |
| Forgotten test subdomain | May contain old code, test data, or weak configurations | Confirm environment, owner, and purpose |
| Overly broad wildcard | May cause non-existent names to resolve | Reconcile wildcard with virtual hosts and applications |
| Stale delegation | Child zone may be mismanaged or lose control | Verify NS, DS, and zone owner |
| Old TXT record | May leave verification configs or unneeded integration info | Confirm with owner before modifying |
| Missing AAAA or unclear IPv6 governance | An access path may go untracked by inventory | Reconcile DNS with IPv6 network configuration |
| Inconsistent DNSSEC | May cause resolution failures or weaken answer validation | Check signing chain and DS via validating resolvers |
| Hostname pointing to third-party service | May create dependencies and vendor risk | Verify contracts, configurations, and exchanged data |

DNS discovery identifies signals requiring investigation. Final risk level must consider reachability, asset value, privileges, service configuration, and evidence from authoritative systems.

## 9. DNS inventory structure

A hostname record should contain sufficient information for operations teams to identify, verify, and manage changes.

| Field | Meaning | Example |
|---|---|---|
| FQDN | Fully qualified domain name | api.example.com |
| Domain / zone | Managing zone | example.com |
| Record type | Record type | A, AAAA, CNAME |
| Record value | Returned value | IP address or target hostname |
| TTL | Answer cache duration | 300 seconds |
| Resolver / source | Query or discovery source | Internal resolver, DNS provider |
| First seen / last seen | First and last observation | Discovery date, verification date |
| Environment | Environment | Production, staging, development |
| Service / asset | Related application or asset | Checkout API |
| Owner | Accountable team | Payments platform team |
| Provider | DNS or target service provider | DNS provider / CDN |
| Exposure | Access perspective | Public, internal, split-horizon |
| Status | Verification status | Active, stale, unknown, retired |
| Evidence | Linked evidence | Zone export, query result, IaC |
| Review date | Next review due date | Date per internal cadence |

Illustrative hypothetical record:

~~~yaml
fqdn: api.example.com
zone: example.com
records:
  - type: CNAME
    value: api-edge.vendor.example
    ttl: 300
environment: production
service: checkout-api
owner: payments-platform
exposure: public
source:
  - approved-zone-export
  - dns-query
status: verified
last_verified: 2026-11-20
~~~

The inventory should not store secrets, tokens, or sensitive data. If verification TXT records must be noted, store only metadata and references protected under organizational policy.

## 10. Assessing confidence of results

Not all findings have equal confidence. Evidence levels can be attached:

- **Verified:** record reconciled with authoritative zone and owner or deployment configuration.
- **Corroborated:** appears across multiple independent sources, though ownership or service status is not yet confirmed.
- **Unverified:** appears only in passive sources, CT logs, or historical observations.
- **Retired:** owner confirms removal with matching configuration or status evidence.

When recording results, store timestamp, resolver, source, query type, answer, and TTL. DNS can vary by time, cache, and geography. The same hostname may return multiple addresses or different answers across resolvers.

Reasons results may differ:

- Resolver TTL and caching.
- Geo-DNS or load balancing.
- Split-horizon and private DNS.
- CDN or anycast.
- Configuration changes during collection.
- Historical records from passive DNS.

Therefore, a single query is insufficient to conclude a hostname has been removed or a resource decommissioned. For critical findings, verify via authoritative sources and repeat at appropriate intervals.

## 11. Monitoring DNS changes

DNS configuration is dynamic. New hostnames may be added during feature rollouts, IP addresses may change during cloud migrations, and old records may linger after migration.

Monitor:

- New zones or changes in zone management permissions.
- New hostnames and newly created records.
- Changes to A/AAAA, CNAME, MX, NS, TXT, SRV, CAA, or PTR.
- Changes to TTL or wildcards.
- Changes to delegation, DS, and DNSSEC status.
- Records no longer matching cloud configuration or IaC.
- Hostnames without an owner or unverified past deadline.

DNS checks can be integrated into change management and CI/CD workflows. When a record is added or modified, require an owner, purpose, environment, resolution target, and appropriate approval. After the change, verify results from the required resolver perspectives and update the inventory.

Useful metrics:

- Percentage of hostnames with identified owner and environment.
- Percentage of records verified against authoritative zones.
- Number of records with unknown owners or no longer matching resources.
- Number of CNAMEs with unverified targets.
- Resolution time for stale DNS findings.
- Number of DNS changes outside approved processes.

## 12. Handling findings and safe remediation

Do not delete or modify a record simply because a tool flagged it as anomalous. A record may serve a legacy system, email flow, vendor verification, or recovery workflow.

Handling workflow:

1. Record the finding, source, timestamp, and evidence.
2. Identify the owner of the domain, zone, and target service.
3. Verify whether the record is still used via configuration, logs, and discussion with the owner.
4. Assess the impact of deleting, modifying, or keeping it.
5. Choose action: retain and document, fix target, narrow configuration, or remove via change process.
6. Have a rollback plan in case the change causes impact.
7. Verify after the change from resolvers and dependent systems.
8. Update the inventory, finding status, and completion evidence.

For findings indicating potential hijacking or leaks, escalate to the response team per organizational process. Avoid taking actions on vendor or third-party resources without explicit authorization.

## 13. DNS discovery checklist

Before concluding a discovery cycle, check:

- [ ] Domains, zones, and scope are clearly approved.
- [ ] Third-party domains and exceptions are marked.
- [ ] Passive sources, internal sources, and query resolvers are recorded.
- [ ] Hostnames and A, AAAA, CNAME, MX, NS, SOA, TXT, SRV, CAA, and PTR records are reviewed as appropriate.
- [ ] CNAME chains, wildcards, delegations, and split-horizon are evaluated.
- [ ] IPv4 and IPv6 are reconciled.
- [ ] DNSSEC is reviewed if the zone uses it.
- [ ] Hostnames are linked to applications, assets, environments, and owners.
- [ ] Historical findings are verified before treating them as active assets.
- [ ] Dangling records and hostnames with unknown owners are routed for handling.
- [ ] No active interaction occurred outside scope or approved limits.
- [ ] Inventory includes source, timestamp, evidence, and next review date.

## 14. Practical example: reviewing an application's domains

Suppose an organization manages example.com and is authorized to review its own zones. A DNS discovery cycle can proceed as follows:

1. Retrieve the zone list from the DNS provider and confirm managing teams.
2. Collect hostnames from zone exports, CMDB, IaC, and certificate inventory.
3. Supplement with suggested names from passive DNS or CT logs within approved domains.
4. Normalize and deduplicate names while preserving each finding's source.
5. Query DNS for selected hostnames, recording A/AAAA/CNAME and related record types.
6. Reconcile CNAMEs with corresponding CDNs or cloud resources.
7. Detect a staging hostname without an owner and a CNAME pointing to an old target.
8. Send findings to responsible teams to verify status, purpose, and impact.
9. If confirmed unused, create a DNS change via the approved process and re-verify after applying.
10. Update the inventory, store evidence, and place the hostname on the review schedule.

The outcome is a traceable DNS catalog linked to assets and accountable owners. It helps security teams know which hostnames require further testing, operations teams know which records must be maintained, and the organization know which changes expand the attack surface.

## 15. Common pitfalls

- **Treating passive DNS results as current state:** historical records may be outdated.
- **Collecting only A records:** misses IPv6, CNAMEs, email, delegations, and service record types.
- **Treating every resolving hostname as a running service:** wildcards or CDNs may answer for names without dedicated applications.
- **Omitting source and timestamp:** prevents evaluating freshness or reproducing results.
- **Mistaking shared IPs for dedicated assets:** CDNs and cloud providers may share addresses across customers.
- **Failing to verify CNAMEs:** misses provider dependencies or deallocated targets.
- **Unilaterally attempting zone transfers or scanning backend systems:** exceeds approved discovery scope.
- **Deleting records solely on automated alerts:** can disrupt email, domain verification, or production services.
- **Failing to link owners:** findings persist without anyone accountable.
- **Not tracking changes:** inventory rapidly becomes outdated as deployments and migrations occur.

## 16. Self-check

1. How does DNS discovery differ from application testing?
2. Why do results from passive DNS or Certificate Transparency require verification?
3. What risk can a CNAME pointing to a non-existent target create?
4. How do wildcard DNS and split-horizon affect inventory results?
5. Why must resolver, TTL, source, and timestamp be recorded for each DNS result?
6. Before modifying or deleting a record, what information needs to be verified?

Controlled DNS discovery helps organizations identify hostnames and related services, understand relationships between domains and assets, detect stale records, and maintain a verifiable catalog. The value of results depends on authorized scope, data sources, owner verification, and change tracking over time.
