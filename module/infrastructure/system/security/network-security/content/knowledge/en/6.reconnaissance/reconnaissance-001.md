# Passive reconnaissance

In network security, **reconnaissance** (initial information gathering and discovery) is the process of understanding a system before assessing risk or designing defensive controls. The gathered information can help identify Internet-facing domains, IP addresses, infrastructure providers, exposed services, relationships between assets, and signs of unintended exposure.

**Passive reconnaissance** focuses on collecting and analyzing information **without sending probing traffic directly to the target system**. Instead, the analyst uses data already published, stored, or observed by other sources: domain registration databases, Certificate Transparency, public routing records, search engine indexes, legally public source repositories, or historical DNS data provided by third parties.

For the **SECURITY_NETWORK_SECURITY** module, this technique provides practical value in **attack surface management**, trust zone scope verification, threat modeling, and prioritizing protections for DNS, firewalls, VPNs, wireless networks, and cloud infrastructure. It yields **evidence-backed hypotheses** about what may be visible externally, rather than proving on its own that a system currently exists, has open ports, or is vulnerable.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain passive reconnaissance and distinguish it from active reconnaissance.
2. Select appropriate OSINT sources to investigate domains, IPs, ASNs, TLS certificates, DNS, and service traces.
3. Record the source, timestamp, and confidence level of each piece of information, avoiding over-inference.
4. Build an inventory of assets likely belonging to the organization, distinguishing confirmed assets from candidates requiring verification.
5. Translate reconnaissance findings into concrete defensive questions about network segmentation, governance, VPN, DNS, and cloud.
6. Design a scoped review workflow with data protection and verifiable reporting.

## 2. How is "passive" understood?

**The distinguishing characteristic is the relationship to the target:** the analyst does not actively send packets, HTTP requests, service queries, or test traffic to the target infrastructure to discover it.

| Action | Common classification | Explanation |
| --- | --- | --- |
| Reading results already indexed by a search engine | Passive toward the target system | Accesses the search engine without directly calling the target server |
| Viewing certificate data already in Certificate Transparency (CT) logs via a lookup service | Passive toward the target system | Public data recorded previously |
| Looking up domain registration or ASN records via a registrar/registry RDAP service | Passive toward the target system | Sends requests to the registration data source without probing the organization's servers |
| Reading passive DNS or IP–hostname history from a data provider | Passive toward the target system | Uses observations previously collected by a third party |
| Viewing a service index pre-built by an Internet scanning platform | Passive toward the target system for the viewer | **Building the index by the platform may have used active scanning** |
| Sending DNS queries yourself to resolve the target's hostname | May create active or indirect interaction with target infrastructure | Resolvers may contact the target's authoritative DNS server if not cached |
| Directly visiting the website, fetching robots.txt, or calling the target API | Active | Target server receives HTTP requests and may log them |
| Performing TCP connect, ping, traceroute, or port scanning yourself | Active | Sends probing traffic to the target infrastructure or network path |

The concept of "passive" must always specify **passive toward whom**. Accessing a CT service or search engine still generates requests to the **data provider**, which may be logged, rate-limited, or require an account. "Passive" does not mean anonymous, untraceable everywhere, free of legal risk, or exempt from reviewing data usage rights.

### 2.1. Passive reconnaissance and OSINT

**OSINT** (*Open Source Intelligence*) is the practice of exploiting information from legally accessible sources, including public data and licensed data services. OSINT is not automatically passive in every case: if an analyst uses search results to directly download content from the target server, that download step creates direct interaction.

In practice, a passive reconnaissance engagement often uses OSINT. However, **each collection action** should be evaluated individually rather than labeling an entire workflow "passive" simply because OSINT tools were used.

## 3. Structured execution workflow

A useful workflow starts with defensive questions and ends with a list of items to verify or remediate.

~~~mermaid
flowchart TD
    A["Define scope and defensive questions"] --> B["Select third-party information sources"]
    B --> C["Collect evidence and timestamps"]
    C --> D["Normalize names, IPs, ASNs, certificates"]
    D --> E["Correlate assets and assess confidence"]
    E --> F["Cross-check against internal asset inventory"]
    F --> G["Prioritize risk hypotheses and recommendations"]
    G --> H["Update inventory and monitor changes"]
~~~

**Step 1 – Define scope.** For example, the security team needs to review subdomains of a domain **owned by the organization**, assets that have appeared in CT logs, or IP ranges registered under the organization's ASN. Clearly specify root domains, legal entities, and permitted data sources.

**Step 2 – Select sources by question.** CT helps discover DNS names appearing in certificates; RDAP and BGP records help identify registration ownership and routing information; passive DNS helps study historical associations between names and addresses; public source repositories may reveal referenced environment names or endpoints.

**Step 3 – Collect with traceability.** Each finding must record the **raw value, URL or data source identifier, observation timestamp, collection timestamp, and notes**. Do not mix historical data with current data without preserving timestamps.

**Step 4 – Normalize and deduplicate.** Normalize DNS name casing, remove duplicates, separate wildcard names, preserve IPv4/IPv6 addresses, avoid confusing domain names with URLs, and retain source metadata.

**Step 5 – Verify relevance.** A name containing the organization's brand does not necessarily belong to the organization. An IP may belong to a CDN, shared service, or have been reassigned. Mark items as "candidates" until ownership evidence or confirmation from the responsible team is obtained.

**Step 6 – Convert into defensive action.** Cross-check with the asset inventory, CMDB, managed DNS, application list, cloud accounts, and certificate issuance processes; perform active testing only when appropriate scope, timing, and authorization are in place.

## 4. Common data sources and limitations

### 4.1. Domain, registration, and RDAP data

RDAP (*Registration Data Access Protocol*) provides structured registration data for domain names and Internet resources when supported by registrars or registries. Results may include the registrar, status, nameservers, timestamps, and contact details published or redacted per policy.

**Value:** identifies candidate domains, registration relationships, or attributes requiring verification.

**Limitations:** registrant details may be redacted; privacy proxy services or third-party domain managers can make ownership attribution uncertain. Two domains using the same registrar or nameserver are **not sufficient** to conclude shared ownership.

### 4.2. Certificate Transparency (CT)

CT is a mechanism for publicly logging issued TLS certificates and related events. When an organization requests a certificate for hostnames, the names appearing in the certificate or logged entries can become useful traces.

**Value:** can uncover hostnames previously included in certificates, including testing environment names, access portals, or decommissioned names.

**Limitations to remember:**

- A logged certificate **does not prove** the hostname still resolves in DNS or has a live server.
- A CT entry may represent an expired, revoked, or superseded certificate.
- A wildcard certificate like `*.example.com` does not enumerate all subdomains beneath it.
- A name appearing in a certificate does not verify that all corresponding infrastructure belongs to the same operating unit.

### 4.3. Passive DNS and resolution history

Passive DNS sources store name–record pairs observed by collection sensors over time, such as associations between a hostname and A/AAAA, CNAME, MX, or NS records.

**Value:** helps find IP targets previously associated with a name, identify provider migrations, CDN changes, and remnants of legacy services.

**Limitations:** each provider has different sensor coverage, latency, and data retention policies. Not seeing a hostname in one source **does not mean** the hostname does not exist. Old records do not prove current network paths.

### 4.4. IP registration, ASN, and public routing information

Regional registries and BGP aggregators provide information on address allocations, Autonomous System Numbers (*ASN*), and previously announced prefixes.

**Value:** helps provide carrier/ISP context, resource registration holders, network ranges to review, and connectivity dependencies.

**Limitations:** owning or registering a prefix does not mean a specific service runs on a given address. For cloud/CDN infrastructure, IP addresses may belong to the provider while applications are operated by other customers; routing information also changes over time.

### 4.5. Search engines and cached content

Search indexes, public documentation, and third-party archives may contain lists of hostnames, endpoint paths, architecture documentation, or operational notices.

**Value:** helps identify information the organization has exposed publicly that others can access.

**Limitations:** results may be stale, misparsed, out of scope, or no longer accessible. **Do not assume a target system is open simply because a search engine lists its URL.** Directly accessing a target URL is a separate active step.

### 4.6. Public source code repositories and documentation

Public READMEs, SDK documentation, sample configurations, issue trackers, or deployment examples may contain hostnames, deployment environments, and connectivity architectures.

**Value:** helps owners spot configuration details or infrastructure identifiers inadvertently made public.

**Limitations and handling:** do not attempt to use access keys or secrets if discovered; do not copy sensitive values into broadly shared reports. Record only the type of information, the access-controlled source location, and ask the owning team to verify, revoke, or rotate secrets per procedure.

### 4.7. Third-party indexed service data

Some providers maintain snapshots of Internet services, certificates, or banners observed previously. **Reading pre-existing results** can be considered passive toward the target infrastructure, even though the provider's collection may have involved active scanning.

**Value:** forms hypotheses about ports, products, or versions previously observed.

**Limitations:** banners can be spoofed, hidden behind proxies, stored from an outdated point in time, or point to systems that changed owners. Do not treat "open port in an index" as conclusive proof of current state, and certainly do not conclude a vulnerability exists based solely on a version string.

## 5. Identifying network information from passive traces

### 5.1. DNS: observing names and possible roles

DNS record types stored by third parties may suggest:

| Data type | What can be inferred | What cannot yet be concluded |
| --- | --- | --- |
| Historical A/AAAA | A name was previously associated with an IP | Whether the IP is still in use or which ports are open |
| CNAME | A name previously pointed to an alias or service provider | Current ownership and configuration status |
| MX | Published or observed email receiving infrastructure | Whether anti-spoofing mechanisms are properly configured |
| NS | Nameservers serving the DNS zone at observation time | All child hostnames or internal services |
| TXT (SPF, DMARC, or service verification data) | Signs of provider usage and published policies | Whether policies are properly enforced across the entire system |
| CT containing certificate SANs | Hostnames that appeared in certificate issuance requests | Whether hostnames are active or still belong to the same environment |

When assessing **DNS security**, these traces can lead to questions: Are there old domains not yet decommissioned? Are there records pointing to unmanaged cloud services? Are administrative environment names exposed publicly unintentionally? Answering definitively requires checking against the DNS zone managed by the organization and may require authorized active verification.

### 5.2. VPN, remote access, and management plane

A name like `vpn.example.com`, `remote.example.com`, or `admin.example.com` in a **hypothetical** dataset is merely a naming signal. One should not infer an active VPN, an open management port, or external accessibility.

For the security team, such a signal is a reason to review:

- Are remote access paths bound to strong authentication and MFA?
- Is authorization enforced per user, device, and target resource rather than granting network-wide access?
- Are administrative interfaces placed behind a bastion, VPN/ZTNA, or appropriate controls?
- Do firewalls block direct paths from the Internet to data zones or network devices?

### 5.3. Cloud infrastructure, CDN, and shared services

Hostnames or registration data may show signs of using cloud providers, CDNs, email services, or SaaS platforms. Record the **dependency** rather than attributing all provider IPs or ASNs to the organization as owned assets.

For example, if an old DNS name in passive DNS previously pointed to a cloud endpoint, the cloud team needs to check whether the corresponding resource still belongs to a managed account, whether DNS records remain, and whether orphaned-resource detection exists. There is no need to probe the endpoint or claim the name/resource to confirm the hypothesis during the passive phase.

### 5.4. Wireless networks and edge devices

Public information about locations, device models, deployment diagrams, or SSID names in documentation can help build a Wi-Fi audit checklist. They do not prove an access point is still broadcasting, reachable remotely, or using a particular authentication configuration.

Capturing radio frames on-site is a different observation technique; while it may be transmit-passive, it involves user data and physical proximity and must not be equated with passive reconnaissance based solely on public sources.

## 6. Confidence levels: what is evidence, what is only hypothesis?

A sound analysis must distinguish:

- **Direct observation from a source:** "A published CT record contains host name A, according to data retrieved on date X."
- **Qualified interpretation:** "Host name A may be related to an administrative service."
- **Unsupported assertion:** "Administrative service A has an open port on the Internet and is exploitable."

The latter two inferences do not automatically follow from the first observation. Ownership, timestamp, data type, and current configuration must be verified before reporting a risk as fact.

### 6.1. Evaluation criteria

| Criterion | Question to answer |
| --- | --- |
| Source reliability | Is the data from a registry, CT, official publication, or an unverified mirror? |
| Timeliness | When was the record created? How long ago was the last observation? |
| Relevance | Do the name, IP, or account truly belong to the organization under review? |
| Independent corroboration | Is there a second source or confirmation from the owning team? |
| Volatility | Is the asset static, or do IPs/containers/endpoints change frequently? |
| Method limitations | Can the source measure actual availability, open ports, or access permissions? |

Simple labels can be used:

| Label | Meaning | Usage |
| --- | --- | --- |
| **Confirmed** | Verified by asset owner, inventory, or trusted internal source | Use to update inventory or plan protections |
| **Likely related** | Multiple matching traces, but insufficient proof of ownership/current state | Assign to responsible owner for verification |
| **Unknown** | Stale, conflicting, lacking correlation, or potentially third-party | Keep as hypothesis; do not assert vulnerability |
| **Unrelated / excluded** | Evidence shows the asset is out of scope | Remove from priority list and record rationale |

"Having two sources" does not always equal "two independent pieces of evidence": two sites may copy from the same underlying dataset. Record the **true origin** of the record whenever possible.

## 7. Practical example on simulated data

Suppose the security team at **Example Company** is tasked with reviewing the Internet surface related to the documentation domain **example.com**. All hostnames and relationships below are **simulated data**, not actual lookup results or assertions about that domain.

### 7.1. Simulated evidence set

| ID | Recording source | Illustrative data | Timestamp recorded by source | Initial assessment |
| --- | --- | --- | --- | --- |
| E-01 | CT log via lookup service | cert SAN: api.example.com | 2026-03-10 | Hostname suggests an API |
| E-02 | CT log via lookup service | cert SAN: vpn.example.com | 2025-10-04 | Hostname suggests a remote access point |
| E-03 | Passive DNS | old-dev.example.com → 192.0.2.18 | 2024-11-22 | Historical DNS association needing review |
| E-04 | Public configuration doc | Mentions api.example.com | 2026-04-15 | Additional trace of API name |
| E-05 | Registration data | example.com listed in domain record | 2026-04-15 | Needs cross-check with internal ownership records |

The **192.0.2.0/24** range is reserved for documentation and examples and does not represent an address of a real system. The timestamps above only illustrate how to structure an evidence record.

### 7.2. Analysis of each finding

**E-01 and E-04:** Two sources both mention `api.example.com`, strengthening the reason to investigate whether this is a business endpoint. However, certificates and documentation still do not prove the endpoint is active, which port it uses, or whether proper authentication/authorization is enforced.

**E-02:** `vpn.example.com` may relate to remote access. The report should recommend that the system owner verify the VPN/ZTNA inventory, MFA, management zone access lists, and access logs. Do not write "VPN is exposed and vulnerable" based solely on a name in CT.

**E-03:** `old-dev.example.com` has a DNS trace from 2024. Next steps are to ask the DNS/cloud administration team whether the old name was retired and whether any uncleaned resources or CNAMEs remain. There is no evidence the service exists in 2026.

**E-05:** Registration data helps identify contacts for cross-checking; ownership must be verified against organizational records. Do not expand every IP under the same provider into testing scope.

### 7.3. Finding record template

~~~yaml
findingId: PASSIVE-001
scope: example.com
assetCandidate: vpn.example.com
category: possible-remote-access
status: needs-owner-verification
evidence:
  - sourceType: certificate-transparency
    observedAt: "2025-10-04"
    collectedAt: "2026-11-28"
    description: "Hostname appeared in simulated certificate data"
inference: "Name suggests a remote access endpoint"
limitations:
  - "Does not prove the service is still active"
  - "Does not prove ports or authentication mechanisms"
suggestedOwnerCheck:
  - "Cross-check remote access service inventory"
  - "Verify MFA and least-privilege access policies"
  - "Check administrative flows via VPN/ZTNA"
~~~

This template intentionally separates **evidence** from **inference** and **verification steps**. In a real reporting system, ticket IDs, owners, source links, and due dates can be added. Avoid placing personal data or access secrets into description fields.

## 8. Using passive reconnaissance findings in defensive design

### 8.1. External attack surface management

Cross-check candidate hostnames, domains, IPs, and services against the organization's approved inventory. Discrepancies may fall into:

- Active assets not yet added to the inventory.
- Decommissioned assets whose DNS/certificate traces remain.
- Vendor or partner assets not yet mapped to the proper owner.
- Stale, inaccurate, or out-of-scope results.

Each category leads to a different action. Avoid labeling every "unfamiliar" name as shadow IT before verification.

### 8.2. Network segmentation and trust zones

If public data suggests an admin portal, VPN endpoint, or database was ever named on the Internet, the network team should inspect **actual access paths**:

1. Which trust zones are resources allowed to reside in?
2. Is there any direct Internet → management/data zone flow?
3. Does administrative access pass through controlled channels with strong authentication and logging?
4. Do firewalls, security groups, or host firewalls have overly broad rules?

Passive reconnaissance only surfaces **what is worth asking**; validating rules and routes requires internal configuration data or authorized testing.

### 8.3. DNS, certificates, and subdomains

CT and passive DNS results can support certificate inventory, retiring unused names, securing DNS zone management, reviewing records pointing to retired services, and auditing email configuration. Watch for potential **subdomain takeover** when a DNS name still points to a third-party-managed resource that the organization no longer owns. Passive results are only a signal for the owner to inspect configuration and remediate, not confirmation of an active takeover.

### 8.4. Cloud infrastructure

Cross-check candidate assets against cloud inventory, accounts/subscriptions/projects, DNS zones, load balancers, gateways, and secret management systems. One IP belonging to a cloud provider may serve many customers; therefore prioritize mapping by **organization-confirmed accounts and resource identifiers** rather than inferring from a single IP.

### 8.5. Threat modeling

Use high-confidence findings to add targeted questions to the threat model:

| Passive indicator | Risk hypothesis to verify | Controls that may be reviewed |
| --- | --- | --- |
| Hostname suggesting VPN | Exposed remote access surface | MFA, device posture conditions, per-app authorization, logging |
| Hostname suggesting admin portal | Privileged interface may be misexposed | Segmentation, bastion/ZTNA, IAM, source restrictions |
| Old DNS record pointing to cloud | Orphaned resource or unmanaged DNS | DNS/resource lifecycle, ownership, configuration checks |
| CT hostname list exceeds inventory | Uninventoried certificates or environments | Certificate inventory, issuance and cleanup workflows |
| Public docs describing internal environments | Architectural details may be over-disclosed | Documentation controls, review of publishable data |

This analysis helps prioritize reviews, but does not replace assessing exploitability, data sensitivity, or attack-path feasibility.

## 9. Monitoring, IDS/IPS, and detection limits

Because passive reconnaissance typically queries data only at **third-party services**, firewalls and IDS/IPS deployed on the target network may **see no traffic from the analyst**. Do not evaluate intrusion detection capability by expecting an IDS to alert on every CT log lookup or search engine query.

Instead, defensive teams can:

- Periodically review new names in CT logs and certificates issued for owned domains.
- Track changes in inventory, DNS, cloud configuration, and Internet-facing assets.
- Detect **active reconnaissance** targeting the system directly via firewalls, WAFs, IDS/IPS, NetFlow, and application logs where appropriate.
- Monitor DNS administration activity, certificate issuance, cloud resource changes, and related authentication events.
- Detect inadvertently published documents or secrets through source code and information management workflows.

Every alert must be contextualized: a new certificate may be a legitimate deployment, an old DNS record may already be retired, and Internet indexing results may lag weeks or longer behind current state.

## 10. Scope and data governance principles

Passive reconnaissance generally imposes less direct technical impact on a target than active scanning, yet collection must still be governed:

1. **Establish authorization and objective.** Only analyze assets, entities, or scope with a valid business purpose; comply with each data source's terms of use.
2. **Limit personal data.** Do not expand collection of personal profiles beyond the security objective; do not expose contact details or unnecessary sensitive data.
3. **Do not test discovered secrets.** If public sources contain keys/credentials, route them to the appropriate authority through a secure channel.
4. **Preserve source and time.** Distinguish collection date, observation date, and validity period of the information.
5. **Do not pivot unilaterally to active testing.** Third-party results inform planning; directly accessing services or verifying external configurations requires approved scope.
6. **Enforce a data lifecycle.** Define who may view reports, how long data is retained, and when unneeded information is deleted.

In internal investigations, prefer asking owners specific questions like "Does this name still belong in inventory?" or "Is MFA policy enforced on this access point?" rather than turning an unverified hypothesis into an accusation.

## 11. Common pitfalls

| Pitfall | Why it is inaccurate | Better practice |
| --- | --- | --- |
| A CT record means the server is running | CT proves certificate data was previously logged | Mark as candidate and cross-check inventory/current state |
| IP belongs to a cloud provider's ASN so it belongs to the organization | Providers operate resources for many customers | Verify via cloud accounts and resource identifiers |
| Seeing a URL in search results means it is still public | The index may be stale or cached | Record timestamps and distinguish search results from current state |
| No passive DNS result means the hostname does not exist | Sources have limited observation coverage | Use multiple sources and note coverage limits |
| An indexing site lists "service has open port" so it is currently open | The data is a historical snapshot | Check timestamps; verify within authorized scope |
| Passive reconnaissance is completely undetectable | Data providers can still log queries | Claim only "did not actively probe the target system" |
| Any hostname containing "admin" is an admin panel | Names are only hints and may be legacy labels or other systems | Confirm function, ownership, and access policy |
| Using OSINT results directly to conclude vulnerabilities | Lacks verification of configuration, version, and impact | Separate findings, hypotheses, and test results |

## 12. Practice exercises

### Exercise 1: Classify actions

For the following actions, determine which are passive reconnaissance **toward the target system** and explain why:

1. Viewing CT records already indexed by a third-party service.
2. Sending an HTTP GET directly to the target's login path.
3. Reading pre-stored passive DNS data.
4. Running a port scanner yourself to check if SSH is open.
5. Reading ASN information from public registration records.

**Hint:** (1), (3), and (5) do not require probing the target's services directly; (2) and (4) generate active traffic. Querying third-party sources still generates requests to those providers.

### Exercise 2: Write evidence-based conclusions

A CT log recorded the name **admin.example.com** two years ago. A passive DNS dataset linked this name to a CDN IP during the same period. Write two sentences: the first describing the evidence; the second stating what needs verification.

**Hint:** "There are historical traces of `admin.example.com` in CT and passive DNS, with current activity unconfirmed." "Recommend the owner verify inventory, current DNS, and administrative interface protection policies if the asset is still in use."

### Exercise 3: Plan defensive actions

As the network security lead, you identify three candidate hostnames: one suggesting a VPN, one suggesting a business API, and one suggesting an old test environment. For each name, write **one verification question, one control type to review, and one internal source that can confirm**.

**Hint:** VPN → review IAM/MFA and remote access inventory; API → review authentication/authorization alongside API inventory; old environment → review DNS/cloud inventory and decommissioning history.

### Exercise 4: Design a report entry

Using one piece of evidence from a public source, fill out the template: **finding ID, scope, source type, observed data, recorded timestamp, collection timestamp, confidence, limitations, asset candidate, owner to verify, and recommended action**. A strong answer clearly separates what was observed from what remains unverified.

## 13. Key takeaways

- **Passive reconnaissance collects data without actively probing the target system**; accessing third-party sources may still be logged.
- **OSINT is a set of data sources and collection methods; passivity depends on the actual operation performed.**
- **A historical trace is not current state.** Be especially cautious with old certificates, stale DNS, cloud/CDN IPs, and service indexes.
- **The best output is a hypothesis with source, timestamp, and confidence**, paired with an owner and verification steps.
- **Defensive value comes from follow-up action:** completing inventory, auditing DNS/certificates, segmenting networks, protecting VPN/admin endpoints, reviewing IAM/cloud, and detecting attack surface changes.
