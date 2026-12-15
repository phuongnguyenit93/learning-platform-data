# Active discovery

Active discovery is the activity of proactively sending queries or packets to assets within an authorized scope to verify those assets, their services, interfaces, and reachability. Results can show which address a hostname resolves to, which ports a server responds on, which service provides an HTTPS endpoint, or whether an API is reachable from the testing network segment.

In attack surface management, active discovery helps validate the inventory and detect unrecorded access points. An asset may be absent from the CMDB yet still respond on the network; a firewall rule may permit a port while the backend service has stopped; a backend endpoint may be indirectly exposed through a load balancer. Proactively testing from defined network locations helps clarify discrepancies between intended configuration and observed state.

Active discovery generates real traffic and can trigger logs, alerts, rate limits, or application processing behaviors. Therefore, every activity must have a clear scope, method, limits, timeframe, and stop conditions. The goal is to gather the evidence needed for asset management and risk reduction, not to generate unplanned load or alter system state.

## 1. What is active discovery?

Active discovery is the process of sending a targeted probe to an asset or endpoint and observing the response. A probe can be a DNS query, TCP connection, UDP datagram, HTTP request, TLS handshake, or documented API call. Results are used to confirm specific attributes such as an active hostname, reachable port, responding service, or presented certificate.

Examples:

- Querying DNS for a known hostname to verify A, AAAA, or CNAME records.
- Connecting to TCP 443 on an authorized host to confirm HTTPS is reachable from the testing network.
- Sending an HTTP `HEAD` request to a designated health endpoint to confirm service responsiveness.
- Performing a TLS handshake to record the certificate, hostname, and negotiated protocol version.
- Calling a documented health or metadata API endpoint using a provisioned test account.

Active discovery generally answers the question "from this location, at this time, how does the asset respond?". It does not by itself prove that all access paths have been found, nor does it confirm the entire internal configuration.

### Distinguishing passive discovery and active discovery

| Criterion | Passive discovery | Active discovery |
|---|---|---|
| Collection method | Analyzes existing data such as DNS logs, flow logs, CMDB, cloud audit logs | Proactively sends queries, connections, or requests to the target |
| Impact on target | Typically generates no new traffic toward observed services | Generates traffic and may trigger processing on the target |
| Perspective | Depends on where logs or telemetry are collected | Depends on the location of the scanner or querying host |
| Strengths | Can observe activity over time and discover assets from real events | Verifies responsiveness and reachability at the time of testing |
| Limitations | May miss assets that have not generated traffic or are absent from log sources | May miss blocked, powered-off, scheduled, or differently routed assets |

The two approaches complement each other. Passive discovery helps build target lists and understand operational history; active discovery verifies specific attributes in a controlled manner at testing time. Correlate results from both rather than treating either as the sole complete source.

## 2. How does active discovery differ from vulnerability scanning and penetration testing?

These activities may share some tools, yet they differ in objectives and impact levels.

- **Active discovery:** identifies assets, endpoints, ports, services, protocols, and reachability. Probes typically focus on identification and verification.
- **Vulnerability scanning:** compares versions, configurations, or responses against signatures of known vulnerabilities. Some checks may send specific payloads and require careful limits.
- **Penetration testing:** evaluates exploitability and impact of weaknesses according to approved scenarios, scope, and rules of engagement.

Identifying a service on TCP 443 does not mean a vulnerability scan has been performed. An open port also does not prove a vulnerability exists. When suspicious indicators are found, record evidence and hand off to an appropriately scoped follow-up assessment process; do not unilaterally expand probes into exploitation or data modification.

## 3. Defining objectives and questions to answer

Before selecting tools, write down the exact questions that need verification. Good questions help choose the minimal necessary method and limit impact.

Examples:

| Question | Appropriate check | Expected outcome |
|---|---|---|
| Does a known hostname resolve? | DNS A/AAAA/CNAME query | Records and response timestamp |
| Does a host accept TCP on service ports? | TCP connect to an approved port list | State from the testing vantage point |
| Which service responds on the port? | Limited service detection | Fingerprint and confidence level |
| Which certificate does an HTTPS endpoint present? | TLS handshake | Subject, SAN, issuer, validity, and protocol |
| Is the health API operational? | Call the exact documented endpoint | HTTP status, response time, and minimal payload |
| Is an internal service reachable from the application subnet? | Test from an authorized host in the approved subnet | Result from the exact network perspective |
| Where does a frontend listener forward traffic? | Reconcile listener and target configuration, then verify in a controlled manner | Frontend/backend relationship |

Do not use a single broad probe to answer multiple unrelated questions. Select targets, test sources, protocols, and data to store before execution.

## 4. Defining scope and testing authorization

Scope is the most critical prerequisite of active discovery. Confirmation is required that the operator is authorized to test the listed assets and interfaces. Having access to a network or account does not automatically grant permission to scan every asset routable from it.

A scoping plan should specify:

- **Organization and approver:** asset-owning unit, accountable owner, and operational point of contact.
- **Targets:** specific hostnames, IPs, CIDRs, cloud resource IDs, APIs, or services.
- **Environments:** production, staging, development, sandbox, or disaster recovery.
- **Vantage point:** Internet, VPN, application subnet, management network, or other scanner locations.
- **Protocols and probes:** DNS, TCP, UDP, HTTP, TLS, API, or read-only configuration checks.
- **Limits:** permitted ports, rate, concurrency, timeouts, retries, and duration.
- **Timing:** testing window, timezone, and advance notification lead time.
- **Exclusions:** third-party systems, industrial equipment, sensitive services, or unapproved assets.
- **Incident handling:** contacts, stop conditions, reporting channels, and rollback plans if impact occurs.

For third-party assets, appropriate authorization from the responsible authority is required. Do not extrapolate scope from the primary domain to the entire provider infrastructure, or from one IP to neighboring addresses.

### Example scope matrix

| Item | Illustrative example |
|---|---|
| Targets | `api.example.test`, `192.0.2.10` |
| Environment | Staging |
| Test source | Scanner host in the testing subnet |
| Probes | DNS lookup, TCP 443, and HTTP HEAD `/health` |
| Limits | One target, one health request, short timeout, no brute force |
| Exclusions | Production databases, vendor systems |
| Window | Time window confirmed by the owner |
| Stop conditions | Spike in application errors, operational alerts, or owner request |

The hostnames and IPs in this example are documentation values. Replace them with specific approved targets when performing real work.

## 5. Preparation before sending probes

Thorough preparation reduces unnecessary traffic and prevents false conclusions.

**Clarify the target list.** Normalize hostnames, IPs, CIDRs, ports, protocols, and resource IDs. Remove duplicates, distinguish IPv4/IPv6 addresses, and verify that targets fall within approved scope.

**Select vantage points.** Determine where the test host is located, which VPNs, proxies, NATs, or firewalls traffic traverses, and which DNS resolver is used. Results are meaningful only when the network perspective is known.

**Check operational state.** Confirm the testing window, system load, backup schedules, batch jobs, deployments, and other sensitive activities. Do not test when the owner requests a deferral or when systems are unstable.

**Configure limits.** Choose appropriate timeouts, retries, rates, and concurrency. Start with a small number of targets or one representative endpoint, review results, and only then expand within the approved scope.

**Prepare logging.** Record start time, operator, scanner/source IP, tool and version, test configuration, target list, approval ticket, and result storage location.

**Notify the right people.** SOC, NOC, or application team contacts should know about the testing activity when organizational processes require it, to distinguish authorized activity from anomalies and respond properly if impact occurs.

## 6. Layers of active discovery

Active discovery can be executed in layers from identifiers to services. Not every layer is necessary for every target; choose layers suited to the question and granted permissions.

### DNS and network identifiers

For known hostnames, query A, AAAA, CNAME, and related records to verify mappings. Multiple resolvers or authoritative sources may be checked when clarifying discrepancies. Record TTL, query timestamp, resolver, and answer.

Example querying an in-scope hostname:

```bash
dig api.example.test A
dig api.example.test AAAA
dig api.example.test CNAME
```

DNS results do not prove a service is active. A record may point to a stale IP, CDN, load balancer, or shared service. Correlate with cloud inventory and subsequent verification checks.

### TCP and UDP

TCP checks can verify whether a connection to a destination port can be established from the scanner location. With UDP, services may not respond to invalid probes, making status harder to conclude. Limit port lists and rates according to the plan.

Example checking a documentation host on three designated TCP ports:

```bash
nmap -sT -sV -T2 --max-retries 1 --host-timeout 2m -p 22,80,443 192.0.2.10
```

This command illustrates TCP connect and service detection at a conservative pace on a single target. `192.0.2.10` is a documentation address, not a real target. In a real environment, substitute only approved hosts. Do not expand to entire subnets, and do not enable vulnerability checking or exploitation scripts when the engagement is approved only for discovery.

For UDP, select a few known ports and services, test within the permitted window, and interpret `open|filtered` states cautiously. Combine scanner results with host listeners, logs, and network configuration where needed.

### HTTP and HTTPS

HTTP discovery can verify status codes, redirects, headers, TLS endpoints, and minimal health responses. Prioritize endpoints published in documentation or the service catalog. Avoid sending unnecessary payloads or probing large numbers of arbitrary paths.

Example sending a HEAD request to a health endpoint:

```bash
curl --head --max-time 5 --connect-timeout 3 https://api.example.test/health
```

Record the hostname, timestamp, status code, redirects, and response time. Do not store cookies, tokens, or bodies containing sensitive data in reports. A `401` or `403` status can still confirm that the endpoint exists and enforces access control; it does not mean the service is down.

### TLS and certificates

TLS discovery verifies that a service can complete a handshake and records the presented certificate. Record subject, Subject Alternative Name (SAN), issuer, validity period, chain, and protocol version. For example:

```bash
openssl s_client -connect api.example.test:443 -servername api.example.test -brief
```

This command illustrates a TLS handshake to a specific hostname and port. Use the hostname in SNI to test the correct virtual host. Handshake results do not replace a full TLS configuration assessment or client trust-store validation.

### APIs and application interfaces

Prioritize APIs listed in OpenAPI/Swagger, the service catalog, gateways, or internal documentation. Use least-privilege test accounts to call approved health or metadata endpoints. Record routes, methods, statuses, auth requirements, and service owners.

Do not automatically probe hidden paths, test credentials, enumerate users, or send exploit payloads when scope permits only active discovery. If an undocumented endpoint is discovered, verify with the owner before expanding tests.

### Cloud control plane and platforms

When read access is available, query the cloud control plane for listeners, public IPs, security groups, firewalls, load balancers, endpoints, network interfaces, and resource metadata. This is active discovery via management APIs, usually causing less workload impact than probing individual services, though permissions, accounts, and regions must still be scoped.

Combine cloud configuration with network checks to distinguish permitted policy from actual reachability. Record account, project, region, resource ID, and retrieval timestamp.

## 7. Rate and impact control

Testing speed must match target sensitivity. High concurrency, short timeouts, and aggressive retries can create load, exhaust connection pools, trigger intrusion prevention systems, or skew operational metrics.

Controls include:

- Start with a single target or a small approved group.
- Use finite timeouts and low retry counts.
- Limit concurrent connections and probe transmission rate.
- Batch targets and insert pauses between groups if needed.
- Check only ports or endpoints relevant to the question.
- Avoid repeating checks too frequently when state has not changed.
- Monitor latency, error rate, CPU, connection counts, and operational alerts where possible.
- Do not use administrative credentials or large data queries just to identify a service.

For production, choose the lowest-impact method possible and coordinate with the owner. A single health request may suffice to verify an endpoint; there is no need to download full datasets or perform write operations.

### Stop conditions

Pause immediately when any pre-defined condition occurs, such as:

- Owner, SOC, or NOC requests a stop.
- Error rate, latency, or load exceeds monitored thresholds.
- The scanner sends traffic to out-of-scope assets.
- System instability or an ongoing incident is detected.
- Test accounts are locked out or services trigger abnormal protective mechanisms.
- Probes show signs of causing unexpected data or state changes.

Record the stop timestamp, affected targets, traffic sent, and notified contacts. Do not continue by switching source IPs, tools, or rates to bypass blocking controls.

## 8. Interpreting results and confidence

Active discovery results are evidence bounded by time, location, and method. A single lack of response may be due to a firewall, route, DNS, timeout, service downtime, or scanner limitations. Do not jump immediately to the conclusion "does not exist."

Distinguish the following:

| Outcome | Appropriate interpretation |
|---|---|
| Confirmed responsive | Valid response received from the target under the defined probe |
| Confirmed service | Service verified via fingerprint, configuration, or application response |
| Reachable from vantage point | Reachable from the exact recorded testing source |
| No response | No response received under test conditions; cause undetermined |
| Filtered/blocked | Evidence or response indicates traffic is filtered/blocked from that perspective |
| DNS unresolved | Resolver returned no matching record at the time of testing |
| Unknown | Insufficient evidence or conflicting data sources |

Confidence can be classified as:

- **High:** multiple independent sources agree, e.g., host listener, cloud configuration, and connection test all confirm the same service.
- **Medium:** one direct source confirms, without cross-checking or observed from only one vantage point.
- **Low:** inferred solely from port number, stale DNS, ambiguous banner, or outdated data.

Explicitly record supporting evidence and unverified portions. Do not turn a fingerprint into a definitive conclusion about version or vulnerabilities if the response is insufficiently reliable.

## 9. Data normalization and inventory updates

After collection, normalize results so they can be compared across runs and linked to the asset inventory.

Fields to store:

| Group | Suggested fields |
|---|---|
| Target | Hostname, IP, resource ID, environment, asset ID |
| Probe | DNS/TCP/UDP/HTTP/TLS/API, port or endpoint, probe configuration |
| Observation source | Scanner ID, source IP, network zone, resolver |
| Outcome | Status, service fingerprint, HTTP status, certificate metadata |
| Timing | Started_at, observed_at, duration, timezone |
| Tooling | Name, version, configuration or profile used |
| Evidence | Scan ID, log reference, sanitized output |
| Quality | Confidence, limitation, conflict, verification status |
| Accountability | Owner, ticket, remediation status, review date |

Example result record:

```yaml
discovery_id: staging-api-https-2026-11-28
asset_id: staging-api
target:
  hostname: api.example.test
  address: 192.0.2.10
probe:
  type: https_head
  endpoint: /health
  source_zone: approved-test-vnet
result:
  status: responsive
  http_status: 200
  reachable_from: approved-test-vnet
confidence: high
limitations:
  - Only the documented health endpoint was checked
evidence:
  tool: curl
  observed_at: 2026-11-28T09:00:00Z
owner: application-platform
```

This example merely illustrates the schema. Do not store sensitive response bodies or headers containing credentials. New results should be linked to existing assets; if no matching asset is found, create a record needing verification rather than automatically creating a confirmed asset.

### Reconciliation against intended configuration

Compare results against the service catalog, CMDB, IaC, cloud inventory, DNS, and firewall policies. Discrepancies can be classified as:

- **New asset:** target responds but has no inventory record.
- **New endpoint:** known asset exhibits a new port or route.
- **Exposure drift:** configuration or reachability differs from approved state.
- **Service mismatch:** actual service differs from recorded description or purpose.
- **Stale record:** old record is no longer confirmed across current sources.
- **Unresolved:** insufficient data to conclude or sources conflict.

Do not automatically delete an asset or mark a port closed just because one test received no response. Cross-check other sources, verify operational state, and confirm with the owner.

## 10. Repeatable active discovery workflow

A workflow can be implemented with the following steps:

1. **Receive request and confirm authorization:** verify approver, targets, limits, and excluded assets.
2. **Define questions:** specify attributes to verify and evidence to collect.
3. **Prepare targets:** normalize hostnames/IPs/resource IDs, identify scanner locations, and deduplicate.
4. **Select probes:** choose appropriate DNS, TCP/UDP, HTTP/TLS, API, or read-only cloud checks.
5. **Configure limits:** set timeouts, retries, rate, concurrency, duration, and stop conditions.
6. **Pilot on a small sample:** test a few representative targets, evaluate impact and result quality.
7. **Execute within scope:** record configuration, timing, source, and results.
8. **Verify and reconcile:** compare with other sources, classify confidence, and flag discrepancies.
9. **Route findings:** assign to owner for handling, attach ticket and priority based on exposure/impact.
10. **Retest:** after remediation, repeat the exact probe to confirm the change.
11. **Update inventory:** store results, evidence, timestamps, and observation limitations.

This workflow should be integrated into change management and security operations. For rapidly changing environments, discovery can be event-driven or appropriately scheduled; avoid continuous scanning if there are no new questions or added value.

## 11. Practical example: verifying a staging API

The platform team wants to confirm that a staging API is reachable only from the testing network. The service catalog lists the hostname `api.example.test`, and cloud inventory shows the endpoint goes through a load balancer. The team has approval to test from two locations: a scanner host in the testing subnet and a managed external scanner.

The team first queries DNS to identify records and destination addresses. Next, they test TCP 443 from both locations, perform a TLS handshake, and send a HEAD request to the documented health endpoint. They reconcile results with the load balancer's listener, security group, and target group.

Illustrative results:

| Check | From testing subnet | From Internet | Interpretation |
|---|---|---|---|
| DNS lookup | Record present | Record present | Hostname resolves from both sources |
| TCP 443 | Connectable | Connectable | Endpoint is reachable from both vantage points |
| TLS handshake | Succeeded | Succeeded | Same hostname presents a valid certificate per the test |
| HTTP HEAD `/health` | 200 | 200 | Health endpoint responds from both locations |

The team discovers that intended configuration permits only the testing subnet, but the actual listener or security group permits broader sources. This is exposure drift requiring owner verification. The team does not attempt to access business data or administrative endpoints. After the owner restricts sources, the team repeats the exact probes and confirms TCP/HTTPS is no longer reachable from the Internet while remaining operational from the testing subnet.

This example shows that results must be interpreted per vantage point. A single test from the internal network would not detect public exposure; a single Internet test would not describe valid internal access paths.

## 12. Managing findings and prioritizing remediation

Not every unexpected response is a critical incident. Assess based on exposure, function, data, privileges, criticality, and evidence confidence.

Prioritize early verification when:

- Administrative or database endpoints are reachable from unexpected sources.
- APIs or services absent from the inventory respond from the Internet.
- Sensitive services lack authentication or exhibit out-of-scope access behavior.
- TLS certificates have mismatched hostnames, are expired, or have configurations deviating from baseline.
- A new endpoint appears after a change without approval.
- Results show a service or version mismatching owner-declared information.

A finding should include:

- Affected asset and endpoint.
- Probe, testing source, and timestamp.
- Observed result with minimal evidence.
- Intended configuration and actual discrepancy.
- Potential impact and confidence level.
- Owner, assignee, deadline, and status.
- Verification probe after remediation.

If a result may be caused by the scanner or intermediate network, mark it undetermined and verify via another source. Do not label a finding as a vulnerability solely because a port responds or a banner reveals a product name.

## 13. Change monitoring and effectiveness measurement

Active discovery can be periodic or triggered by changes. Notable events to watch include:

- New domains, DNS records, public IPs, or endpoints.
- Changes to listeners, port mappings, load balancers, ingress, or firewall rules.
- Newly deployed cloud assets or workloads.
- Newly released API routes or service versions.
- Changes to identities, permissions, or remote access configurations.
- Assets no longer responding or changing fingerprints compared to inventory.
- Temporary discovery exceptions or access ports nearing expiration.

Metrics that can be used:

| Metric | Meaning |
|---|---|
| Percentage of critical assets verified in period | Measures discovery coverage |
| Percentage of targets with clear results and observation sources | Measures traceability |
| Number of new endpoints without an owner | Measures inventory gaps |
| Number of exposure drifts detected | Measures deviation from intended configuration |
| Percentage of findings verified across multiple sources | Measures evidence quality |
| Time from discovery to owner confirmation | Measures coordination speed |
| Time to remediate unexpected endpoints | Measures attack surface reduction effectiveness |
| Percentage of checks staying within impact thresholds | Measures operational control quality |

Metrics require defined scope, denominators, data sources, and cadences. Do not optimize probe count or finding volume by increasing scan speed. Success is measured by a more accurate inventory, resolved discrepancies, and reduced unnecessary reachability.

## 14. Common pitfalls

- **Scanning broadly before confirming scope:** easily touches unauthorized assets or generates unexpected load.
- **Treating no response as non-existence:** ignores firewalls, routing, timeouts, service downtime, and scanner perspective.
- **Testing from only one location:** misses differences between Internet, VPN, and internal networks.
- **Using excessive retries or concurrency:** causes load, triggers protections, and skews results.
- **Relying on port numbers to conclude services:** ports may run different protocols or service fingerprints may be uncertain.
- **Confusing active discovery with vulnerability scanning:** executing higher-impact probes than approved objectives.
- **Calling undocumented APIs or brute-forcing paths:** creates out-of-scope behavior and may affect data.
- **Omitting test location and timestamp:** makes results impossible to reproduce or compare.
- **Storing responses containing sensitive data:** turns discovery reports into an unnecessary sensitive data store.
- **Failing to retest after remediation:** leaves unknown whether exposure was actually restricted.

## 15. Controlled active discovery checklist

- [ ] Approver and testing authorization are confirmed.
- [ ] Hostnames, IPs, CIDRs, resource IDs, and environments are clearly listed.
- [ ] Excluded assets and third-party systems are identified.
- [ ] Questions, objectives, and required evidence are written beforehand.
- [ ] Scanner location, source IP, resolver, and network path are recorded.
- [ ] Protocols, ports, endpoints, and methods are restricted to objectives.
- [ ] Timeouts, retries, rates, concurrency, and duration are bounded.
- [ ] Testing window, contacts, and stop conditions are agreed upon.
- [ ] Small sample is tested before expanding.
- [ ] Results are tagged with timestamp, source, tool, and confidence.
- [ ] Unnecessary secrets, tokens, or sensitive data are not stored.
- [ ] Discrepancies are reconciled against inventory, IaC, and network configuration.
- [ ] Findings are assigned to owners and prioritized by exposure and impact.
- [ ] After remediation, appropriate probes are repeated and inventory is updated.

Active discovery provides value when each probe answers a clear question and is executed within a controlled scope. When results are tied to observation location, timestamp, evidence, confidence, and owner, organizations can verify the actual attack surface, detect exposure drift, and prioritize reducing unnecessary access paths.
