# Discovery within authorized scope

Discovery is the process of finding and verifying the assets, interfaces, services, identities, and connection relationships that form a system's attack surface. In security operations, discovery helps organizations know what exists, which assets are reachable, which entry points are active, and which components are missing from the inventory.

Discovery must be performed within an authorized scope. An organization-owned domain, an IP address appearing in logs, or a service reachable from the Internet does not automatically become an authorized scan target. Scope must clearly define assets, environments, execution sources, methods, timing, traffic limits, and permitted actions. When discovering new assets or unexpected destinations, operators must verify authorization before expanding activities.

This lesson guides planning and executing controlled discovery to build an accurate inventory, reduce the risk of service impact, and produce traceable evidence. Topics include passive and active discovery, data sources, method selection, scope controls, result verification, handling unexpected findings, and maintaining data after each review cycle.

## Learning objectives

After this lesson, you can:

- Explain controlled discovery and distinguish passive discovery from active discovery.
- Translate an authorization document into concrete target lists, execution sources, methods, and limits.
- Select appropriate discovery sources for domains, networks, cloud, APIs, identities, endpoints, and supply chains.
- Establish allowlists, rate limits, execution windows, and stop conditions.
- Collect and verify results without mistaking shared assets, stale data, or false positives.
- Record evidence, confidence, owners, and asset statuses in the inventory.
- Integrate discovery into change workflows and periodic reviews.

## 1. What is controlled discovery?

**Controlled discovery** is the activity of searching for and verifying assets according to approved objectives, scope, methods, and limits. Results help organizations construct an accurate picture of the attack surface while controlling impact on systems and stakeholders.

A discovery activity must answer these questions beforehand:

- What targets need to be found: hostnames, IP addresses, services, APIs, cloud resources, identities, or software components?
- Which assets are permitted for inspection and which are excluded?
- Which sources are authorized for discovery?
- Is sending direct queries to assets permitted, or only using existing data?
- Which protocols, ports, endpoints, and request types are permitted?
- How are frequency, concurrent connections, and execution duration capped?
- Who monitors, receives notifications, and decides to stop?
- What evidence is stored and what data must not be collected?

Discovery may include passive activities such as reading cloud inventory, DNS, CMDB, and logs; or active activities such as querying DNS within approved zones, checking connectivity to approved IPs, or sending bounded HTTP requests to in-scope endpoints. Method selection depends on objectives and authorized interaction levels.

Discovery is not synonymous with vulnerability exploitation. Its goal is identifying and describing assets, services, and access paths. Activities that can modify data, escalate privileges, generate heavy load, or disrupt services must be treated as separate activities requiring corresponding approvals.

## 2. Distinguishing passive and active discovery

The two groups of methods have distinct characteristics and impact levels. Many attack surface management programs combine both to increase coverage.

| Criterion | Passive discovery | Active discovery |
|---|---|---|
| Collection method | Analyzes existing data or authorized read sources | Sends queries or requests to in-scope targets |
| Examples | Cloud inventory, DNS records, CMDB, flow logs, certificate inventory | DNS queries, TCP connect checks, HTTP requests, API inventory calls |
| Target impact | Typically low as no new test traffic hits the asset | Can generate logs, connections, and processing load |
| Strengths | Low impact, easy to run frequently, can cover history | Verifies current state and reachability |
| Limitations | Data may be stale, incomplete, or source-bound | May miss unresponsive assets and carries service-impact risk |
| Key controls | Data access permissions, provenance, timestamps, and quality | Allowlists, rate limits, windows, request types, monitoring, and stop conditions |

### 2.1. Passive discovery

Passive discovery uses information already collected by management or operational systems. Examples:

- Resource lists from read-only cloud provider APIs.
- Internal DNS records, IPAM, and certificate inventory.
- CMDB, service catalog, and repository ownership.
- Logs from firewalls, load balancers, API gateways, EDR, SIEM, and APM.
- Deployment manifests, Infrastructure as Code configs, and package lists.
- SaaS application lists, contracts, and procurement records.

This approach works well for building initial lists and detecting changes over time. However, each source reflects only part of the system. Cloud inventory may not know external hostnames; DNS may retain old records; logs record activity only within retention windows. Always note each source's scope and timestamps.

### 2.2. Active discovery

Active discovery sends bounded requests to assets identified within scope. Examples:

- Querying DNS for authorized domains.
- Checking TCP connectivity to an approved list of IPs and ports.
- Collecting service banners or metadata via low-impact methods.
- Sending HTTP HEAD or GET to defined health-check endpoints.
- Calling read-only cloud management APIs to verify resources.
- Fetching metadata from approved health-check or service-discovery endpoints.

Active discovery requires precise target configuration. Do not use broad wildcards or unconfirmed IP ranges when authorization specifies concrete assets. Do not automatically follow redirects to out-of-scope hostnames. Do not increase speed or expand port lists simply because initial results are sparse.

## 3. Translating scope into a discovery plan

Before running tools, translate the authorized scope document into an auditable operational plan.

### 3.1. Defining objectives and questions to answer

Each discovery cycle should have specific objectives. For example:

- Identify active hostnames within approved domains.
- Reconcile IPs in the staging subnet against current inventory.
- Find cloud resources missing Owner tags in read-authorized accounts.
- Identify API routes published by the gateway in the test environment.
- Detect service accounts lacking a sponsoring application in a project.
- Reconcile repositories and pipelines against running workloads.

Concrete objectives guide selection of data sources, request types, and completion criteria. Avoid vague goals like "scan the entire system" without a clear list of assets, methods, and limits.

### 3.2. Defining the target set

Each target should be represented by concrete identifiers and context:

- Domain or full hostname.
- Confirmed CIDR or IP address.
- Cloud account, subscription, project, and region.
- Resource ID or resource type.
- API hostname, version, endpoint, and method.
- Tenant, principal ID, or identity group.
- Repository, registry, pipeline, or artifact.
- Environment and owner.

Separately record permitted targets, excluded targets, and unverified targets. Unverified assets must not be automatically placed into active target sets.

### 3.3. Defining execution sources

Execution sources are the hosts, accounts, or systems emitting queries. Specify:

- Source IP address or VPN.
- Cloud account and read-only role.
- Provisioned test account or principal.
- Tool, version, and configuration used.
- Operator and monitoring contact.
- Storage location for logs and results.

This information helps operations teams distinguish approved discovery traffic from anomalous activity, while supporting reproducibility when needed.

### 3.4. Defining actions and limits

The plan should record request types, protocols, ports, paths, frequency, concurrent connections, duration, and max response size where appropriate.

For instance, an API inspection plan might allow only GET requests to approved health and metadata endpoints, with one concurrent connection and low rate. A network checking plan might allow only TCP connect to an agreed port list, without exploit checks or load testing.

### 3.5. Defining completion criteria

A discovery cycle can conclude when:

- Approved sources have been collected within the defined time window.
- Every target in the allowlist has a result or unresponsive status.
- New findings have been normalized and deduplicated.
- Unclear assets have a verification assignee and deadline.
- Results, evidence, limits, and exceptions are saved.
- No tasks remain running outside the permitted window.

## 4. Controlling scope with allowlists and denylists

An allowlist specifies the exact targets tools are allowed to reach. A denylist specifies targets or ranges to exclude to avoid unintended impact. Both lists must be managed alongside scope versions and effective dates.

| List | Content | Example |
|---|---|---|
| Allowlist | Targets permitted for discovery | Two staging hostnames and one specific test subnet |
| Denylist | Targets that must be avoided | Production, provider IPs, shared subnets |
| Conditional list | Targets inspected only when conditions are met | Partner APIs after separate confirmation |
| Pending verification | Targets awaiting ownership or identifier verification | New hostname discovered from logs |

Key rules:

- Match exact hostnames, IPs, accounts, resource IDs, or endpoints whenever possible.
- Do not extrapolate authorization from one hostname to an entire wildcard domain.
- Do not extrapolate from one IP to an entire network range.
- Handle redirects, DNS aliases, CNAMEs, and CDN services per approved boundaries.
- Do not automatically follow links to hostnames not yet in scope.
- Re-check the allowlist before every run and whenever scope changes.
- Set expiration dates on target lists and remove unapproved targets from configs.

If a tool lacks support for denylists or exact limits, apply other control mechanisms to guarantee it does not send requests to excluded targets. Do not rely on assuming a tool inherently understands business boundaries.

## 5. Discovery by asset layer

Each asset layer needs distinct sources, methods, and data fields. Correlate results using stable identifiers to avoid creating multiple records for the same component.

### 5.1. Domains, DNS, and certificates

The goal is identifying in-scope hostnames, resolution status, and target services.

Passive sources may include:

- DNS zones and records from domain management systems.
- Certificate inventory and certificate management systems.
- CMDB, service catalogs, and domain records.
- DNS, reverse proxy, and load balancer logs.

Permitted active operations may include DNS queries to designated resolvers for allowlisted hostnames and TLS metadata checks on approved endpoints.

Record FQDN, record type, target value, TTL, query timestamp, certificate, issuer, expiration, and verification source. A hostname resolving to a CDN or SaaS service should record its provider relationship; do not treat shared target addresses as the organization's dedicated servers.

### 5.2. Networks, IPs, and services

The goal is identifying devices, addresses, ports, and services present within approved subnets.

Passive sources include IPAM, DHCP, cloud network inventory, firewall rules, flow logs, EDR, and CMDB. These sources show who received addresses, where traffic flows, and which devices are already managed.

Active operations may include TCP connect checks to approved IPs and ports, or bounded service metadata queries. Before executing, verify subnets, excluded ranges, scan sources, and maintenance windows.

Record IP, hostname if any, protocol, port, connection state, collected banner, timestamp, and source. An open port result shows only that a service accepted connections at check time; it does not by itself prove the service is exploitable or owned by the organization.

### 5.3. Cloud and infrastructure resources

Prioritize read-only inventory APIs across approved accounts, projects, and regions. Collect:

- Resource ID, resource type, and status.
- Account, subscription, project, and region.
- Owner, environment, application, and cost-center tags.
- Public endpoints, network interfaces, and security policies.
- Roles, principals, and access relationships.
- Creation time, modification time, and config source if available.

Reconcile results against Infrastructure as Code and the service catalog. Resources missing an Owner tag must be recorded for verification; a missing tag is insufficient to conclude an asset is unauthorized.

### 5.4. Applications and APIs

Discovery sources may include API gateways, service meshes, ingress controllers, OpenAPI documents, repositories, frontend routes, logs, and APMs.

Record service name, hostname, API version, method, path, authentication mode, caller identity, processed data, environment, and owner. When sending requests is authorized, use only approved methods and endpoints. Do not test write, delete, or state-modifying actions to see how an API responds unless those actions are explicitly written in scope.

### 5.5. Identities and permissions

Use data from IAM, identity providers, cloud role inventories, secret manager metadata, and audit logs. Identify:

- Users, groups, service accounts, and workload identities.
- Principal IDs, roles, and assigned permissions.
- Resources or scopes an identity can access.
- Sponsors, related applications, and usage timestamps.
- Creation dates, expirations, and credential statuses.

Read only authorized metadata. Do not place token values, passwords, private keys, or secrets into reports. If unowned credentials or overly broad permissions are discovered, record identifiers and route to IAM or Asset Owners per procedure.

### 5.6. Endpoints, devices, and workloads

Combine EDR, MDM, server management systems, Kubernetes inventories, hypervisors, and cloud inventories. Reconcile hostnames, device IDs, agent statuses, OSes, workloads, namespaces, images, owners, and environments.

A device absent from EDR may be powered off, disconnected, or lack an agent. Do not conclude non-existence from a single source. Document each tool's coverage scope.

### 5.7. Repositories and supply chain

Combine source control, package registries, artifact registries, CI/CD, and deployment manifests to identify:

- Repositories and maintaining teams.
- Active branches, pipelines, and runners.
- Deployed artifacts or images.
- Dependencies and download sources.
- Identities authorized to build, publish, or deploy.
- Relationships to production and staging services.

An old repository may still supply artifacts to running systems. Trace from workload to image, image to pipeline, and pipeline to repository before marking an asset unused.

### 5.8. SaaS and vendors

Passive sources may include procurement, contracts, SSO app catalogs, OAuth consent inventories, sign-in logs, and vendor lists. Record vendor, service, business unit, admin accounts, shared data types, integrations, and internal contacts.

Discovery targeting vendor-operated infrastructure must follow the owner's terms and approvals. You can review integration configs controlled by the organization without running active tests against vendor infrastructure lacking separate permission.

## 6. Selecting tools and configuring discovery

Tools should be chosen based on questions to answer, authorized data access, and acceptable impact levels.

| Need | Suitable tools or sources | Controls to watch |
|---|---|---|
| Cloud assets | Cloud asset inventory, read-only management APIs, CSPM | Approved accounts/regions, read-only permissions, data limits |
| Domains and DNS | DNS inventory, certificate management, DNS query tools | Approved zones/hostnames, resolvers, timestamps |
| IPs and services | IPAM, flow logs, bounded network scanners | IP allowlist, ports, rate, concurrency, window |
| APIs | API gateway inventory, service mesh, OpenAPI catalog | Hostname, version, method, endpoint, and account |
| Identities | IAM inventory, IdP reports, access reviews | Read-only metadata, no secret export |
| Endpoints and workloads | EDR, MDM, Kubernetes API, asset management | Tenant/cluster scope, read permissions, and personal data |
| Repositories and pipelines | Source control API, CI/CD inventory, registries | Approved repos and orgs, no secret exposure |
| SaaS | SSO, procurement, OAuth app inventory | Data access permissions and vendor boundaries |

Before running a tool, verify:

- Provisioned accounts and permissions match targets.
- Target lists are loaded from a versioned source.
- Time, rate, and concurrent connection limits are set.
- The tool does not automatically follow redirects or discover related targets.
- Immediate stop and logging mechanisms exist for out-of-scope detection.
- Results will be filtered for sensitive data or secrets.
- Tool version and configuration are recorded for reproducibility.

Do not enable exploitation, password testing, brute force, high-load fuzzing, or denial-of-service checks in basic discovery operations. If a method can alter system state or create significant load, evaluate and approve it separately.

## 7. Controlling traffic and impact

Active discovery can generate logs, alerts, connections, and load. Bound activities to avoid impacting services or causing confusion with real incidents.

### 7.1. Rate limits and concurrency

Set request rates and concurrent connections based on system capacity and owner requirements. Start low in test environments or approved windows. Do not unilaterally speed up when tools run slowly.

Limits to specify:

- Requests per second or per minute.
- Maximum concurrent connections.
- Timeouts and retry counts.
- Total duration per target.
- Limits on endpoint, port, or record counts.
- Maximum response size and result storage volume.

Automatic retries can amplify load when a service is degraded. Configure bounded retries and stop when errors or latency cross agreed thresholds.

### 7.2. Execution windows and operational coordination

Record dates, times, timezones, execution sources, and monitors. Notify operations teams when required by process so they recognize discovery traffic and monitor service health.

When testing multiple environments, separate windows and target lists. Do not apply staging configurations to production without separate approval.

### 7.3. Monitoring service health

During execution, monitor:

- HTTP or connection error rates.
- Latency and response times.
- CPU, memory, and network utilization if accessible.
- Connection and queue counts.
- Alerts from SOC, WAF, IDS/IPS, and monitoring systems.
- Feedback from operational contacts.

If service degradation, sudden error spikes, or unexpected alerts appear, stop the relevant activity and notify per RoE.

### 7.4. Stop conditions

Define stop conditions beforehand, such as:

- Requests detected going to hostnames, IPs, or accounts outside the allowlist.
- DNS aliases or redirects leading to unapproved assets.
- Error rates, latency, or load exceeding agreed thresholds.
- Tools performing unplanned write or state-changing actions.
- Returned results containing live data or secrets beyond requirements.
- Discovery window expiring or losing contact with the monitor.
- Owner or operations team requesting a stop.

When stopping, halt related tasks, save minimal status and logs, notify contacts, and resume only after conditions are addressed and authorization is reconfirmed.

## 8. Verifying and normalizing results

Discovery results are often noisy. A hostname may appear in multiple sources; an IP may be shared; a service may change addresses; a cloud resource may have multiple display names.

### 8.1. Identifier normalization

Prefer stable identifiers:

- Cloud resource: provider, account, region, and resource ID.
- Hostname: normalized FQDN, DNS zone, and resolution timestamp.
- IP: address, allocation source, and observation timestamp.
- API: hostname, version, method, path, and environment.
- Identity: immutable principal ID, issuer, and tenant.
- Repository: organization, repository ID, and canonical URL.
- Workload: cluster, namespace, workload ID, and image digest.

Keep raw values alongside normalized values to allow tracing back to sources. Do not merge two assets solely because their names look similar.

### 8.2. Cross-source reconciliation

Combine at least two appropriate sources when verifying critical assets. For example, reconcile cloud inventory against IaC; DNS against service catalog; API gateway against repository; IAM against workload manifests.

Clearly document confirming sources, conflicting sources, timestamps, and coverage scope. If the CMDB marks a server retired while EDR and cloud inventory show it remains active, keep it in needs-verification status and route to the Owner.

### 8.3. Determining owners and statuses

Every asset needs an Owner or team responsible for investigation. Statuses may include:

- Confirmed: identity and ownership verified.
- Candidate: prospective owner exists, not yet confirmed.
- Unknown: not yet determined.
- Orphaned: previously had an Owner, currently lacks a point of contact.
- Third-party: vendor-operated, with an internal Owner managing the relationship.
- Out of scope: determined outside this discovery scope.
- False positive: indicator is not an independent asset per verified criteria.

Track scope status and inventory status separately. An asset may be valid in the inventory yet fall outside the scope of the current discovery activity.

### 8.4. Recording confidence

Assess confidence based on authoritative source, freshness, specific identifiers, and consistency. Do not count multiple dashboards reading the same API as independent sources.

If evidence conflicts, save both results and assign someone to investigate further. Avoid cherry-picking the convenient result to close a finding.

## 9. Recording findings and evidence

A discovery record needs enough detail to reproduce results and route tasks to the right team. It should include:

| Field | Content |
|---|---|
| Discovery run ID | Unique run identifier |
| Scope version | Scope version and effective timeframe |
| Target identifier | Hostname, IP, resource ID, API, or principal |
| Asset type | Asset type |
| Source | Passive source or active tool |
| Method | Query type or collection method |
| Timestamp | Timestamp, timezone, and completion time |
| Source identity | Executing host, IP, account, or role |
| Environment | Production, staging, development, or sandbox |
| Result | Observed data and status |
| Evidence reference | Controlled location of logs or artifacts |
| Confidence | Confidence level and rationale |
| Owner | Asset Owner or verifying team |
| Scope status | In scope, out of scope, conditional, or unknown |
| Next action | Register, verify, monitor, restrict, or escalate |

Evidence should be minimal and traceable. Store timestamps, targets, request types, response codes, and log references when sufficient to prove facts. Mask or strip tokens, cookies, passwords, private keys, personal data, and unnecessary business data payloads.

Do not place full responses or data dumps into the inventory when metadata suffices. Define storage locations, access permissions, and retention periods per organizational policy.

## 10. Example: controlled discovery for a staging environment

A security team needs to update the inventory of a staging application comprising two hostnames, an API gateway, and a test subnet. The owner approved discovery within a specific window, permitting only DNS queries, TCP connect checks on an agreed port list, and HTTP GET to the health endpoint.

The plan can be documented as:

| Component | Approved limits |
|---|---|
| Objective | Update hostnames, services, and API health in staging |
| Domains | Two full hostnames listed in the allowlist |
| Network | One specific staging subnet, with an excluded IP list |
| API | One verified GET health endpoint |
| Source | Registered discovery host VPN and IP |
| Account | Metadata-reading role, no write permissions |
| Methods | DNS queries, bounded TCP connect, and HTTP GET |
| Rate | Low, one concurrent connection |
| Timing | Window recorded in approval, local timezone |
| Out of scope | Production, partner infrastructure, load testing, and exploitation |
| Stop conditions | Out-of-scope redirect, rising service errors, or discovery of live data |

Execution workflow:

1. Load the approved version of allowlist and denylist.
2. Verify execution source, account, timeframe, and limit settings.
3. Collect passive DNS and cloud metadata first to build a reference list.
4. Run active queries across approved target groups.
5. Monitor errors and service health throughout the window.
6. Normalize results, deduplicate, and reconcile against the service catalog.
7. Assign new hostnames or services to Owners for verification.
8. Save run ID, configuration, logs, and exceptions.
9. Stop tools, confirm no lingering jobs remain, and update the inventory.

If a hostname returns a redirect to a vendor-operated domain, the team does not continue inspecting that domain. Record the redirect relationship, save evidence, and ask the owner whether separate approval is needed. If the health endpoint returns unexpected sensitive data, stop related requests and notify contacts per RoE.

## 11. Discovery plan template

The template below standardizes details before execution. Values are illustrative only; actual plans must match the active authorization document.

### 11.1. Description

| Field | Content to fill |
|---|---|
| Run ID | Activity identifier |
| Objective | Discovery question to answer |
| Scope reference | Approval ID and version |
| Approving owner | Authorized approver and operational contact |
| In-scope targets | List of hostnames, IPs, accounts, resources, or endpoints |
| Exclusions | Excluded targets |
| Sources | Cloud, DNS, CMDB, IAM, logs, or tools |
| Methods | Passive, DNS query, TCP connect, HTTP metadata... |
| Source identity | IP, VPN, account, and role |
| Limits | Rate, concurrency, timeout, retries, and data size |
| Schedule | Date, time, timezone, and duration |
| Stop conditions | Error thresholds, redirects, out-of-scope triggers, and stop requests |
| Evidence | Logs, metadata, references, and retention period |
| Owner assignment | Intake team for new assets |
| Approval status | Approver, timestamp, and status |

### 11.2. Illustrative YAML record

~~~yaml
discovery_run:
  id: DISC-STAGING-2026-008
  objective: update_staging_asset_inventory
  scope:
    reference: SEC-SCOPE-2026-021
    version: 2
    approved: true
    valid_until: "2026-11-30T17:00:00+07:00"
  environment: staging
  targets:
    allowlist:
      - api-staging.example.internal
      - web-staging.example.internal
      - 10.20.30.0/28
    denylist:
      - production_environment
      - third_party_infrastructure
  source:
    network: approved_test_vpn
    identity: discovery_readonly_role
  methods:
    passive:
      - cloud_inventory_read
      - dns_inventory_read
      - service_catalog_read
    active:
      - dns_query
      - tcp_connect_check
      - http_get_health
  limits:
    request_rate: low
    concurrency: 1
    timeout_seconds: 5
    retries: 1
  schedule:
    timezone: Asia/Ho_Chi_Minh
    start: "2026-11-29T09:00:00+07:00"
    end: "2026-11-29T11:00:00+07:00"
  stop_conditions:
    - out_of_scope_redirect
    - service_degradation
    - unexpected_sensitive_data
    - authorization_window_expired
  evidence:
    store_run_log: true
    redact_secrets: true
    capture_response_body: false
  assignment:
    owner_team: platform_security
    unresolved_asset_queue: attack_surface_inventory
  result:
    status: planned
    discovered_assets: 0
    unresolved_findings: 0
~~~

This example does not replace an authorization document. Network ranges, hostnames, accounts, methods, and timing must be replaced with verified values. Specifically, do not infer that a CIDR range is authorized merely because part of it appears in architecture documentation.

## 12. Maintaining the inventory across discovery cycles

A single discovery run reflects state only at collection time. Maintain a cadence matched to each asset's rate of change and criticality.

It can be organized by rhythm:

- On creation: update inventory from pipelines, cloud APIs, or service catalogs.
- On change: run reconciliation after changes to domains, endpoints, roles, networks, or workloads.
- Scheduled: periodically review high-churn asset layers.
- Post-incident: re-inspect affected scope under response approvals.
- Before service retirement: run discovery and dependency reconciliation to avoid missing endpoints, identities, or data copies.

Store time-stamped snapshots or versions of the inventory. Compare two runs to find:

- Newly appearing assets.
- Disappearing or unresponsive assets.
- New endpoints or ports.
- Changes to Owners, tags, roles, or policies.
- Changes to DNS, certificates, and connection targets.
- Newly deployed repositories, images, or pipelines.
- Unverified assets persisting past deadlines.

An asset disappearing from one source does not mean it was decommissioned. The collector may have stopped, an agent lost connectivity, or the resource moved to another account. Update status to retired only with supporting evidence and confirmation.

## 13. Metrics for evaluating discovery quality

Metrics must reflect coverage, data quality, and scope compliance, not merely the count of discovered assets.

| Metric | Meaning |
|---|---|
| Asset source coverage | Percentage of critical asset sources connected and synced |
| Scope compliance | Percentage of discovery requests or targets matching approved scope |
| Inventory reconciliation rate | Percentage of results reconciled with inventory |
| Owner assignment rate | Percentage of new assets with an Owner or intake team |
| Unknown asset age | Duration unverified assets remain unresolved |
| Duplicate rate | Percentage of duplicate records remaining after normalization |
| False-positive rate | Percentage of signals verified as false positives |
| Discovery freshness | Time elapsed from last collection to present |
| Service impact events | Count of service impact incidents during discovery |
| Evidence completeness | Percentage of records containing source, timestamp, method, and evidence |

Define calculation formulas, denominators, and time windows. For example, Scope compliance can measure active requests within the allowlist divided by total active requests; for passive discovery, measure accounts, zones, or sources accessed versus approved lists.

If a discovery cycle finds no new assets, that does not automatically prove the inventory is complete. Check source coverage, collector health, authentication errors, data freshness, and reconciliation rates.

## 14. Common pitfalls

**Running tools before normalizing scope.** A list of hostnames or CIDRs without clear owners can send queries to out-of-scope assets. Convert approvals into explicit allowlists before running.

**Using active discovery for every objective.** Many questions can be answered via cloud inventory, DNS, CMDB, or logs. Choose the lowest-impact method that meets the objective.

**Scanning too broadly or too fast.** High rates, high concurrency, and unbounded retries can create load or alerts. Set limits and monitor service health.

**Automatically following redirects and aliases.** An in-scope hostname may lead to a CDN or provider. Record relationships and verify authorization before expanding.

**Confusing technical results with ownership.** A responding IP or open port does not prove the organization owns the asset. Reconcile accounts, DNS, IPAM, and owners.

**Storing full response payloads.** Responses may contain tokens, cookies, or personal data. Store only metadata and minimal evidence, masking sensitive data.

**Treating unresponsive assets as retired.** Firewalls, routing, timing, and tool limits can make results incomplete. Record unknown status and verify via other sources.

**Omitting tool configurations and versions.** Without run ID, scope version, and configuration, teams struggle to reproduce or explain results. Record necessary execution metadata.

**Failing to update inventory after discovery.** Results left in isolated reports quickly go stale. Feed assets, Owners, relationships, and statuses into official inventory systems.

## 15. Applicable operational workflow

A controlled discovery cycle can follow this sequence:

1. Define objectives and questions to answer.
2. Read the authorization document and confirm scope, timeframe, and permitted actions.
3. Build allowlists, denylists, and target verification lists.
4. Select passive sources first; add active methods only when needed and approved.
5. Identify execution sources, accounts, tools, versions, and configurations.
6. Set rate limits, concurrency, timeouts, retries, windows, and stop conditions.
7. Notify and coordinate with owners and operations teams per RoE.
8. Run discovery in target batches, monitor health, and retain logs.
9. Normalize, reconcile, deduplicate, and assess confidence.
10. Assign Owners, statuses, priorities, and assignees for new assets.
11. Verify exceptions, halt jobs, and store closure evidence.
12. Update inventory, report coverage, and schedule the next review.

Minimum outputs should include the approved discovery plan, scope version, target list, tool configs, execution logs, lists of new and changed assets, unverified findings, intake Owners, and verification evidence. These outputs enable the organization to reproduce operations, assess coverage, and monitor attack surface changes.

## Conclusion

Discovery within authorized scope helps organizations identify assets and access points through a process with clear objectives, limits, and evidence. Start from the authorization document, precisely define targets and execution sources, prioritize passive data, bound all active queries, monitor impact, and stop when crossing boundaries. After collection, normalize identifiers, corroborate multiple sources, assign Owners, and update the inventory. When discovery is integrated with change management and periodic reviews, organizations can detect new assets earlier, close inventory gaps, and govern the attack surface consistently.
