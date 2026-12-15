# Cloud exposure monitoring

## Lesson objectives

After this lesson, you will be able to explain cloud exposure and why exposure states change continuously; inventory cloud resources, identities, endpoints, and access paths; combine control-plane events, configuration inventories, network telemetry, and DNS data to detect exposure; evaluate reachability alongside asset sensitivity; build baselines, alerts, and safe verification workflows; and remediate misconfigurations, credential exposures, and attack paths with clear owners, deadlines, and evidence.

## 1. What is cloud exposure?

**Cloud exposure** is a state in which cloud resources, data, services, or access permissions can be reached from a broader scope than intended. That scope may be the public Internet, another tenant, another account/project, partners, internal workloads, or principals outside the organization.

Exposure is not merely a public IP address. A bucket with a policy allowing anonymous reads, a database with a public endpoint, a role trusting an external account, a shared snapshot, a serverless function with a public URL, or an overly privileged service account can all create reachability paths to assets.

Cloud exposure monitoring is the continuous process of detecting, assessing, and tracking changes that increase or decrease resource reachability. This activity combines inventory, configuration state, identity relationships, network reachability, data classification, and threat context.

Examples of exposure:

- Object storage allowing public read or public write.
- Security groups/firewalls opening administrative ports to all Internet addresses.
- Managed databases with public endpoints and weak credentials or missing network restrictions.
- VMs with public IPs, listening administrative services, and slow patching.
- API gateways or serverless functions permitting anonymous invocation outside design.
- Container registries, images, backups, or snapshots shared broadly.
- IAM roles with trust policies for unverified external principals.
- Kubernetes APIs, dashboards, or management endpoints reachable from broad networks.
- Secrets or access keys placed in images, logs, metadata, or repositories.
- DNS records or CDN origins accidentally pointing to unprotected backends.

## 2. Why is continuous monitoring needed?

Cloud resources can be created, modified, shared, and deleted within minutes via consoles, APIs, IaC, CI/CD, autoscaling, or automated services. Periodic point-in-time checks are insufficient to catch every change occurring between scans.

Exposure can arise when:

- A developer temporarily opens a port for debugging and forgets to close it.
- A new deployment creates a public load balancer or serverless URL.
- A policy is modified to handle an incident but is never reverted.
- Snapshots, backups, or objects are shared with another account.
- A role trust relationship is broadened for partner integration.
- DNS or CDN changes origins and bypasses a security gateway.
- A new workload receives a public IP or an overly privileged service account.
- An old forgotten resource remains reachable.
- Compromised credentials make a private endpoint accessible.

Monitoring shortens the window between when exposure appears and when it is detected, verified, and remediated. The goal is maintaining a reliable inventory, detecting drift quickly, and prioritizing high-risk assets accurately.

## 3. Exposure versus public addressing

A public address is a signal, not a complete conclusion about exposure severity.

| Scenario | Interpretation |
|---|---|
| VM has a public IP but firewall blocks all inbound traffic | Public addressing exists, but reachability may be restricted |
| Storage has no public IP but policy allows external principals | Can be accessed via control/data-plane APIs |
| Private database but a compromised workload has read permission | Internal exposure via identity and network paths |
| Public load balancer routes only to authenticated endpoints | Internet-reachable, yet access controls may still protect it |
| Snapshot shared with an external account | Data exposure through sharing policy |
| Role trusts an external principal | Identity exposure; principal can assume the role if conditions are met |

Separate these concepts:

- **Addressing:** whether a resource has a public address or hostname.
- **Reachability:** whether a network or API path exists to reach the resource.
- **Authorization:** which principals are permitted to perform which actions.
- **Data exposure:** what data can be read, modified, downloaded, or shared.
- **Exploitability:** what impact an attacker can achieve by leveraging the access path.
- **Business impact:** which assets, tenants, operations, or obligations are affected.

Do not equate a public IP with a vulnerability, and do not assume a private resource is safe if identity, sharing, or control-plane paths remain open.

## 4. Monitoring scope

A cloud exposure inventory should span multiple layers:

| Layer | Resources or relationships to track |
|---|---|
| Account and organization | Accounts/projects/subscriptions, folders, organization policies, delegated admins |
| Identity | Users, roles, service accounts, workload identities, federation, trust policies, access keys |
| Network | VPC/VNet, subnets, routes, public IPs, firewalls, security groups, peering, VPN, load balancers |
| Compute | VMs, autoscaling groups, container hosts, serverless functions, managed runtimes |
| Container | Clusters, nodes, pods, ingresses, services, registries, images, admission policies |
| Data | Object storage, databases, caches, warehouses, file shares, snapshots, backups |
| Application | API gateways, CDNs, web apps, app services, webhooks, serverless URLs |
| Management | Consoles, remote access, Kubernetes APIs, bastions, debug/profiling endpoints |
| Secrets and keys | Secret managers, KMS keys, certificates, signing keys, credentials |
| Integration | Message brokers, event buses, SaaS connectors, partner links, cross-account roles |
| External namespace | DNS zones, domains, certificates, public repositories, artifact registries |

The inventory must cover ephemeral resources, resources created by managed services, and cross-account/project sharing relationships. Resources without an owner or missing from the CMDB can still exist and be reachable.

## 5. Identifying trust boundaries and exposure paths

To understand exposure, model the path from source to asset:

~~~text
Internet / partner / workload / operator
                 |
                 v
       DNS / CDN / public endpoint
                 |
                 v
       WAF / load balancer / gateway
                 |
                 v
       Application / function / pod
                 |
                 v
       Identity policy + network path
                 |
                 v
       Storage / database / queue / secret
~~~

At each step, ask:

- Which sources can initiate requests or assume identities?
- Which hostnames, IPs, API endpoints, or sharing links lead to the resource?
- Do network rules, routes, proxies, and the service mesh permit the path?
- Where are authentication and authorization enforced?
- Which assets can the workload identity access?
- Can the gateway be bypassed via a direct backend endpoint?
- Is the returned or modified data sensitive?
- Are auditing and detection active for that action?

An exposure finding should describe a concrete path. For example: Internet → public API gateway → function execution role → object storage containing tenant data. This path is far more actionable than a generic alert stating "function has a public URL."

## 6. Data sources for cloud exposure monitoring

No single data source captures all exposure. Combine multiple sources and retain provenance, timestamps, freshness, and confidence.

### 6.1. Cloud asset/configuration inventory

Inventory APIs or configuration services provide resource lists, attributes, tags, accounts, regions, policies, and states. This data helps detect new resources, configuration changes, and unowned resources.

Check:

- Account/project/subscription coverage.
- Region and service coverage.
- Supported resource types.
- Snapshot timing and update latency.
- Deleted or non-existent resource states.
- Whether collector permissions include necessary read-only scopes.
- API pagination, throttling, and collection errors.

An inventory missing accounts or regions creates false negatives. Document coverage gaps explicitly rather than treating empty data as no exposure.

### 6.2. Control-plane audit events

Control-plane logs record create, update, and delete operations on resources and policy changes. They are critical for detecting changes shortly after they occur.

Example events:

- Security group ingress/egress rules changed.
- Bucket/container public access policy changed.
- Role trust policy or IAM permissions changed.
- Database public access or firewall settings changed.
- Snapshot/share permissions changed.
- Load balancer listener or targets changed.
- DNS records or CDN origin changed.
- Logging, monitoring, or security controls disabled.

Event streams reveal who made a change and when. Reconcile them with current state because events may be delayed, dropped, or fail to reflect drift from provider-managed behavior.

### 6.3. Network telemetry

Network flow logs, firewall logs, DNS query logs, load balancer access logs, and service mesh telemetry help verify actual communication paths.

Questions:

- Which sources/destinations actually exchange traffic?
- Which ports/protocols are in use?
- Is there access from the Internet or non-allowlisted sources?
- Is there egress to unusual addresses/domains?
- Are requests hitting management ports or data services?
- Does traffic traverse the gateway/WAF as designed?

Lack of observed traffic does not prove an endpoint is unreachable. Network telemetry captures activity only within the observation window and sensor scope.

### 6.4. Identity and authorization telemetry

Monitor sign-ins, role assumptions, token issuances, service account usage, policy changes, and access decisions. Identity relationships often create exposure invisible to network scans.

Focus on:

- New external principals or federations.
- Trust policies lacking proper audience/subject conditions.
- Roles with wildcard actions/resources.
- Human users with long-lived access keys or unnecessary privileged roles.
- Service accounts shared across multiple workloads.
- Unrotated or unowned credentials.
- Removed permission boundaries, organization policies, or guardrails.
- Role assumptions from anomalous source IPs/devices/workloads.
- Tokens or keys used after a principal has been disabled.

Evaluate effective permissions, encompassing identity policies, resource policies, groups, inherited roles, permission boundaries, and explicit denies. A single policy document does not reveal full effective access.

### 6.5. DNS, certificates, and external discovery

DNS records, certificate transparency, domain inventories, and CDN configurations can reveal new hostnames or surviving legacy endpoints.

Cross-check:

- Domains/subdomains registered by the organization.
- DNS A/AAAA/CNAME and alias records.
- Active certificates and SANs.
- Public endpoints declared in the asset inventory.
- CDN origins and backend listeners.
- Domains pointing to deleted resources or unowned accounts.

A new hostname is not automatically a critical exposure. Identify the owner, target resource, authentication, and served data.

## 7. Event-driven and periodic monitoring

The two approaches complement each other:

- **Event-driven:** processes control-plane events in near real time to detect significant changes.
- **Periodic reconciliation:** scans inventory and policies on a schedule to catch drift, missed events, or resources lacking corresponding events.

Reference model:

~~~text
Cloud audit events ----+
                      |
Asset/config inventory +--> Normalize --> Exposure graph --> Risk scoring
                      |                         |
Network/DNS telemetry+                         v
                                      Alert + owner + ticket
                                                |
                                                v
                                      Validate -> Remediate
                                                |
                                                v
                                      Retest -> Close finding
~~~

Event-driven monitoring lowers detection latency but can miss events due to permissions, delivery issues, or service coverage. Periodic scans reconcile actual state but leave gaps between runs. Use both and track freshness.

## 8. Baselines and expected policies

A baseline describes the approved cloud state for each resource type and environment.

Examples:

- Production databases have no public endpoint unless an approved exception exists.
- Storage containing sensitive data disallows anonymous access.
- Inbound management ports accept traffic only from bastion/management networks.
- Public APIs enforce authentication or explicitly defined public-access policies.
- Cross-account roles trust only specific accounts/principals with mandatory conditions.
- Workload identities hold permissions only on necessary resources.
- Public snapshot/image sharing is blocked by policy.
- Security logging and flow logging cannot be disabled outside process.
- Production resources have owner, environment, data classification, and service identifiers.

Baselines should be version-controlled, reviewed, and scoped by environment. Do not copy a single rigid policy across all services; a public static website may be legitimate, while a public backup bucket usually is not.

## 9. Classifying exposure

Classification guides appropriate responses and reduces alert noise.

| Level/scope | Description | Example |
|---|---|---|
| Public anonymous | No identity required to access | Bucket anonymous read |
| Public authenticated | Internet-reachable, account/auth required | Public API with login |
| External principal | External account/identity holds permissions | Cross-account role or shared snapshot |
| Partner-restricted | Only identified partners may access | Private partner integration |
| Internal workload | Workloads within internal network/mesh | Service-to-service API |
| Privileged management | Operator or control-plane path | Console, bastion, cluster admin |
| Private but identity-exposed | Private network, yet broad principals have access | Private database accessible by roles across many accounts |

Classify by reachability and authorization, not merely by self-declared tags from resource owners.

## 10. Assessing risk levels

A finding should combine exposure, asset sensitivity, identity, reachability, and business context.

Assessment factors:

- **Reachability:** public, external, partner, internal, or privileged.
- **Access mode:** anonymous, authenticated, assumed role, signed URL, or workload identity.
- **Permissions:** read, write, delete, execute, administer, export.
- **Asset sensitivity:** public, internal, confidential, regulated, or secret.
- **Blast radius:** single resource, single tenant, multiple tenants, or entire account/organization.
- **Exploitability:** conditions required for an attacker to leverage the path.
- **Duration:** how long the exposure has existed and whether it is actively used.
- **Control coverage:** MFA, WAF, network restrictions, encryption, auditing, rate limits.
- **Owner and business purpose:** whether the resource is legitimate and managed.

For instance, a public static site hosting approved content can be an acceptable exposure. A public storage container holding database backups can be critical. A role trusting an external account with read access to one public object differs vastly from a role able to assume admin in production.

Do not simply sum violated rules. Construct an attack path to determine which assets an attacker can reach from an entry point and through which controls.

## 11. Exposure graphs and attack paths

Graphs connect resources, identities, policies, and network paths.

Nodes may include:

- External principals, users, service accounts, or workload identities.
- DNS names, public IPs, load balancers, and API endpoints.
- VMs, functions, containers, clusters, or managed services.
- Storage, databases, queues, secrets, and KMS keys.
- Accounts/projects/subscriptions, tenants, and environments.

Edges can represent:

- `resolves_to`, `routes_to`, `connects_to`.
- `assumes_role`, `trusts`, `can_invoke`.
- `reads`, `writes`, `administers`, `shares_with`.
- `contains`, `runs_as`, `uses_secret`.
- `exposed_through`, `protected_by`.

Example attack path:

~~~text
Public function URL
       |
       v
Function accepts untrusted request
       |
       v
Execution role has broad object-storage read
       |
       v
Sensitive backup bucket
~~~

Monitoring must detect not only the public URL, but also the function's permissions and the bucket's sensitivity. If a single edge changes, the risk of the entire path can shift even if individual resources were not previously flagged as critical.

## 12. Network exposure to monitor

### 12.1. Public IPs and listeners

Monitor resources receiving new public IPv4/IPv6 addresses, new listeners, port mappings, and bind address changes. Distinguish public addressing from actively listening services and effective firewalls.

Check:

- Administrative ports such as SSH/RDP or management protocols.
- Database/cache/message broker ports.
- Kubernetes APIs, dashboards, and node management.
- Debug/profiling endpoints.
- Legacy services or unowned listeners.
- Overly broad source ranges and rule shadowing.

### 12.2. Security groups, firewalls, and routes

Alert when:

- Inbound rules open to `0.0.0.0/0` or `::/0` for sensitive ports.
- Egress is widened to all destinations.
- Network ACL/firewall rules are deleted or relaxed.
- Route tables add Internet gateways or unusual routes.
- Peering/transit gateways attach unapproved networks.
- Network policies or segmentation are disabled.

Evaluate the effective path across multiple layers. An individual rule may not create reachability if another route/listener blocks it; conversely, multiple rules combined can open an unintended path.

### 12.3. Load balancers, CDNs, and API gateways

Monitor listeners, certificates, backend pools, health checks, routing rules, WAF associations, origins, and access policies. A CDN may be public while the origin backend must be locked down to prevent bypassing the CDN/WAF.

Check:

- New public listeners or protocol/port changes on listeners.
- New backend targets outside the inventory.
- Relaxed origin access controls.
- Removed WAF/rate-limit/auth middleware.
- Host/path rules routing to admin/debug backends.
- Direct origin access outside design.

## 13. Data exposure to monitor

Data resources typically carry high impact because they can hold customer records, credentials, backups, or intellectual property.

Monitor:

- Bucket/container policies, ACLs, and public access blocks.
- Database endpoints, network rules, and identity permissions.
- Snapshot, image, backup, and export sharing.
- Object-level access points or signed URLs.
- Data warehouse sharing, external tables, and cross-account links.
- Search indices, caches, and analytics endpoints.
- KMS key policies, grants, and key deletion schedules.
- Secret manager access policies and secret versions.

Cross-check data classification against exposure. Resource tags may be missing or wrong; combine schemas/catalogs, owners, data discovery, and approved metadata. Do not pull sensitive content into the monitoring platform solely for classification when metadata or safe scans suffice.

## 14. Identity and permission exposure

Private networks do not prevent an overly privileged principal from accessing data via APIs.

Monitor:

- New trust relationships with external accounts/organizations.
- Federated identity providers, audiences, subjects, and claim conditions.
- Roles with wildcard actions/resources.
- Human users with long-lived access keys or unneeded privileged roles.
- Service accounts shared across multiple workloads.
- Unrotated or unowned credentials.
- Removed permission boundaries/organization guardrails.
- Role assumptions from unusual source IPs/devices/workloads.
- Tokens or keys used after a principal is disabled.

Evaluate effective permissions, including identity policies, resource policies, groups, inherited roles, permission boundaries, and explicit denies. A standalone policy document does not show total actual permissions.

## 15. Container, Kubernetes, and serverless exposure

### 15.1. Kubernetes

Monitor:

- Public API server endpoints or expanded CIDR allowlists.
- New Ingress/LoadBalancer services.
- Public dashboards or management UIs.
- `hostNetwork`, `hostPort`, privileged pods, and hostPath outside baseline.
- RBAC granting `cluster-admin`, `secrets`, `pods/exec`, or overly broad impersonation.
- Deleted NetworkPolicies or namespaces lacking required policies.
- Service account token mounts and workload identity bindings.
- Public image registries or unverified images.

### 15.2. Serverless

Monitor:

- Public function URLs or invocation policies.
- New API gateway routes and authentication settings.
- Execution role permission expansions.
- Environment variable/secret reference changes.
- Event source mappings from external accounts or queues.
- New layers/packages and runtime deprecations.
- Concurrency/timeout/memory settings increasing exposure or impact.

### 15.3. Container registries

Monitor public registries/repositories, image tag mutations, anonymous pulls, artifact sharing, and credentials. Public images may be intentional, yet should not contain secrets, internal endpoints, or sensitive build artifacts.

## 16. External sharing and cross-account access

Cloud resources can be shared via resource policies, organization trusts, invitations, signed URLs, snapshots, images, or data shares.

Review:

- Are receiving principals/accounts explicitly identified?
- Is the sharing scope a single resource or an entire collection?
- Are read/write/admin permissions necessary?
- Are expiry, owner, and approval present?
- Are access logs and revocation mechanisms in place?
- Does the receiving account belong to an approved partner?
- Is cross-region/cross-organization data transfer permitted?

Do not treat external sharing as a defect by default. Verify business relationships, data classification, and access scope before concluding.

## 17. Drift detection

**Configuration drift** occurs when the actual state diverges from the baseline or desired state in IaC/policy repositories.

Sources of drift:

- Manual console changes.
- API calls from automation outside pipelines.
- Incomplete IaC applies or state divergence.
- Managed services automatically altering dependent attributes.
- Unreverted emergency exceptions.
- Resources created by another account/project.
- Deleted or modified tags/owners.

Detect drift by comparing:

- Current cloud configuration.
- IaC plans/state and approved configurations.
- Security baselines/policy-as-code.
- Change tickets/approvals and deployment records.
- Control-plane audit events.

Do not automatically revert every drift. Some changes may stem from incident response or provider-managed updates. Create a finding, identify the owner and change reference, and remediate according to risk.

## 18. Supporting tools and services

Tool categories supporting cloud exposure monitoring:

- **CSPM (Cloud Security Posture Management):** evaluates cloud configuration against policies/baselines.
- **CNAPP:** combines posture, workload, identity, and vulnerability context.
- **Cloud-native inventory/configuration:** collects resources and configuration history.
- **Cloud audit services:** record control-plane API and administrative events.
- **Network telemetry:** flow logs, firewalls, DNS, gateways, and service meshes.
- **External attack surface management:** discovers domains, IPs, certificates, and public endpoints belonging to the organization.
- **SIEM/SOAR:** correlates alerts, enrichment, ticketing, and response workflows.
- **IaC scanning/policy-as-code:** detects misconfigurations before deployment.

Platform examples include AWS Config/CloudTrail and security posture services; Azure Resource Graph/Activity Log and Defender services; Google Cloud Asset Inventory/Cloud Audit Logs and Security Command Center services. Names, features, and integration scopes vary by edition, region, and configuration; verify actual coverage in the tenant.

Tools do not automatically guarantee complete inventory. Check account onboarding, permissions, connector health, regions, service support, API throttling, and freshness. Use multiple sources to reconcile critical assets.

## 19. Designing detection rules

A detection rule should define conditions, context, severity, and next actions.

Example rules:

| Detection | Suggested condition | Context to enrich |
|---|---|---|
| Public storage | Anonymous access or new public policy | Data classification, object count, owner |
| Admin port open | Inbound management port opened to the Internet | Asset criticality, listener, approved sources |
| Public database | Public endpoint and broad network rules | Database type, data sensitivity, identity |
| External trust expansion | Trust policy adds new principal/account | Owner, partner allowlist, action scope |
| Public snapshot/image | Sharing scope expanded | Source resource, data label, recipient account |
| Security control disabled | Logging/WAF/guardrail turned off | Actor, change ticket, duration |
| New public endpoint | New domain/IP/load balancer/function URL | Service owner, auth mode, backend path |
| Stale exposed resource | Public resource without owner/traffic/deployment | Last activity, resource dependencies |

Rules should include:

- Stable event/resource identifier.
- Source and timestamp.
- Detection condition and policy version.
- Asset/owner/environment/tenant.
- Configuration or event evidence.
- Severity, confidence, and rationale.
- Runbook, SLA, and response owner.

## 20. Alert quality and reducing false positives

Excessive alerts cause operations teams to ignore critical warnings. Enrich, deduplicate, and attach context.

Measures:

- Use resource IDs rather than display names alone.
- Combine current state with event history.
- Check approved exceptions and change windows.
- Correlate public endpoints with data/identity graphs.
- Deduplicate by resource, rule, and configuration version.
- Suppress with an expiry and owner; never apply permanent wildcard suppressions.
- Separate "potential exposure" from "verified reachable."
- Record confidence and missing evidence.
- Reopen findings when resource state changes.

Do not suppress a finding merely because a resource carries a `public` or `approved` tag. Tags are metadata that can be wrong; require approval records and actual scope.

## 21. Safe exposure validation

Configuration-based detections may require verifying reachability and authorization. Validation must use low-impact, strictly scoped methods.

Workflow:

1. Confirm account/project, resource ID, environment, and owner.
2. Read policies, routes, listeners, and sharing relationships via read-only APIs.
3. Reconcile public addresses, DNS, gateways, and effective firewall paths.
4. Identify authentication/authorization modes and permitted principals.
5. Use test identities and synthetic objects/endpoints if test requests are needed.
6. Issue minimal requests from approved vantage points.
7. Do not download sensitive content, enumerate objects, or brute-force credentials.
8. Record source, timestamp, method, result, and redacted evidence.
9. Distinguish reachability from actual read/write permissions.
10. Stop if validation causes side effects, heavy load, or discovers real out-of-scope data.

Do not perform Internet-wide scans, exploitation, brute-forcing, or customer data downloads to prove a misconfiguration. Policy/configuration evidence is generally sufficient to raise a finding; active validation is executed only within specific scope.

## 22. Triage and finding prioritization

Findings must be assessed by exposure path, not solely by rule name.

Information to record:

- Resource ID, type, account/project, region, and environment.
- Owner, service, and business purpose.
- Exposure class and start time.
- Public endpoint, network path, or external principal.
- Effective permissions and data classification.
- Attack path to downstream assets.
- Existing controls and potential bypass points.
- Evidence, confidence, and data sources.
- Remediation, owner, due date, and exceptions.

Reference prioritization:

| Priority | Examples |
|---|---|
| Critical | Anonymous write on production storage; public management endpoint with execution rights; external principal with admin access to sensitive accounts |
| High | Database containing sensitive data reachable from the Internet; public snapshot with internal data; broadened role trust with secret read access |
| Medium | Public service with auth yet missing secondary controls; unowned public resource; management port restricted to a broad source range |
| Low | Approved public endpoint with public data, full controls, and owner requiring periodic review |

Final severity depends on exploitability, data, identity, compensating controls, and business context. Do not assign severity solely by resource type.

## 23. Remediation and containment

Remediation actions should fit the path:

- Revoke unnecessary public ACLs/policies or external sharing.
- Narrow security groups, firewalls, routes, and ingresses.
- Disable public endpoints or transition to private access paths.
- Lock down direct origin access and route traffic through approved gateways/WAFs.
- Narrow IAM roles/trust policies and revoke credentials.
- Delete or replace exposed secrets; rotate keys and tokens.
- Isolate resources, snapshots, or images containing sensitive data.
- Re-enable audit logging, flow logging, WAF, or security guardrails.
- Update IaC and policy-as-code to prevent recreating misconfigurations.
- Assign owners and set expiries for necessary exceptions.

Before making changes, evaluate dependencies and availability impact. If a critical exposure is active, containment may take precedence, while preserving evidence and coordinating with the owner/incident commander per organizational procedure.

## 24. Cloud exposure handling workflow

Reference workflow:

1. **Detect:** receive events, drift, or findings from inventory/telemetry.
2. **Enrich:** gather owner, service, account, region, data labels, and identities.
3. **Validate:** confirm current state, reachability, and permissions in scope.
4. **Prioritize:** determine assets, attack paths, severity, and exposure duration.
5. **Contain:** narrow access, revoke sharing/credentials, or disable endpoints per approval/incident process.
6. **Remediate:** fix policies, networking, identities, or deployment sources.
7. **Prevent recurrence:** update IaC, guardrails, baselines, and change reviews.
8. **Retest:** verify the exposure path is closed and legitimate traffic still works.
9. **Close:** retain evidence, owner sign-off, residual risk, and exception expiry.
10. **Learn:** update detection rules, inventory coverage, and runbooks.

## 25. Monitoring the control plane and the monitoring system itself

Attackers may attempt to disable or degrade telemetry before modifying resources.

Monitor:

- Disabled audit logs or changed log destinations.
- Modified configuration collectors/agents.
- Changes to security accounts or monitoring roles.
- Narrowed API permissions for inventory collectors.
- Event delivery lag, queue backlogs, or source gaps.
- SIEM connectors losing heartbeats.
- Reduced retention or storage policies allowing log deletion.
- Modified alert rules or abnormal spikes in suppressions.
- Clock skew or anomalous timestamps.

Place monitoring on the monitoring pipeline itself. Separate collector and log-storage administrative privileges from workload accounts where possible; audit every change to sensors, connectors, and detection rules.

## 26. Metrics and coverage

Measure effectiveness across coverage, detection speed, and remediation execution.

Suggested metrics:

- Percentage of accounts/projects/subscriptions onboarded.
- Percentage of regions and resource types with inventory coverage.
- Time from control-plane change to detection.
- Inventory freshness and event delivery latency.
- Number of new public endpoints per day/week.
- Number of open critical/high exposures.
- Mean time to acknowledge, validate, and remediate.
- Percentage of findings with owners and data classifications.
- Percentage of valid versus overdue exceptions.
- Number of exposures recurring after remediation.
- Percentage of findings verified against current state.
- Percentage of healthy sensors/connectors and event gaps.

Do not optimize solely by closed alert count. Alert counts can be lowered by improper suppression. Combine metrics on coverage, false-negative reviews, exception expiries, and recurrence.

## 27. Example: detecting a public backup bucket

A team creates a bucket to store production database backups. During an access troubleshooting session, the policy is relaxed to grant broad principals read access to objects. The change is made directly via the console without updating IaC.

Monitoring detects:

- Control-plane event showing the bucket policy changed.
- Configuration inventory confirming current policy contains a public principal.
- Data catalog linking the bucket to production backups.
- Resource graph showing the bucket belongs to a production account with recent backups.
- Audit logs identifying actor, timestamp, and request/change reference.

Handling workflow:

1. Verify bucket ID, owner, policy, and data classification.
2. Confirm the public policy is still active.
3. Assess object scope and accessibility; do not download backup contents to prove it.
4. Revoke public permissions per incident/change process.
5. Inspect access logs and identity telemetry during the exposure window.
6. Rotate credentials if there is evidence secrets were exposed in backups.
7. Update IaC, policy-as-code, and guardrails to block public policies.
8. Retest anonymous access with minimal requests against a test object or policy simulation.
9. Close the finding once current policy, access paths, and preventive controls are verified.

This example illustrates that a single event must be enriched with data sensitivity and current state to raise a properly prioritized finding.

## 28. Example: external role trust expansion

A production role is configured for partner assumption to synchronize data. A change adds another principal/account to the trust policy and removes the audience/subject conditions that restricted the workload.

Monitoring detects:

- New trust policy version containing a non-allowlisted principal.
- Control-plane event identifying the actor behind the change.
- Effective permissions showing the role can read storage and secret metadata.
- Identity telemetry recording role assumptions from the new account.

Response:

- Verify whether the new partner/account has change approval.
- Temporarily narrow the trust policy or revoke sessions per incident process.
- Inspect sessions, tokens, and resource accesses that occurred.
- Restore specific conditions for issuer, audience, subject, and external identity.
- Verify the role no longer holds wildcard permissions and resource scope is constrained.
- Add policy tests and alerts for future trust expansions.

## 29. Common misconceptions

- **"A public IP means compromised."** Public addressing is an attribute; verify listeners, policies, identities, and impact.
- **"Private subnets are safe."** External sharing, identity, and compromised workloads can still open access paths.
- **"A single CSPM scan is enough."** Event-driven detection, periodic reconciliation, and telemetry are also required.
- **"No traffic means unreachable."** The endpoint may simply not have been accessed during the observation window.
- **"Every public resource is a bug."** Static content or public APIs may be approved.
- **"A public-approved tag proves approval."** Require owner, scope, and an approval record.
- **"Cloud audit logs cover all activity."** Check service/region/account coverage and delivery gaps.
- **"Only network exposure matters."** IAM trusts, sharing policies, and data access also create exposure.
- **"Closing an alert means fixed."** Current state and preventive controls must be verified.
- **"Auto-reverting all drift is always safe."** It can disrupt incident response or legitimate deployments.
- **"A scanner with admin rights is more complete."** Collectors should use least-privilege read-only permissions with verified coverage.
- **"No findings means no exposure."** Sensors, accounts, resource types, or regions may be missing.

## 30. Cloud exposure monitoring checklist

- [ ] Are all monitored accounts/projects/subscriptions and regions onboarded?
- [ ] Does the inventory cover ephemeral resources, managed services, and external sharing?
- [ ] Are both current configurations and control-plane events collected?
- [ ] Do network flows, DNS, firewalls, gateways, and load balancer telemetry have adequate coverage?
- [ ] Are identity trusts, role assumptions, service accounts, and permission changes tracked?
- [ ] Are storage, database, snapshot, backup, registry, and secret policies evaluated?
- [ ] Are Kubernetes, container, and serverless endpoints in the inventory?
- [ ] Are DNS/certificates/CDN origins reconciled against resource owners?
- [ ] Do baselines distinguish valid public resources from unintended exposure?
- [ ] Does the exposure graph link sources, identities, network paths, and downstream assets?
- [ ] Do detection rules have owners, evidence, confidence, severity, and runbooks?
- [ ] Is event-driven detection reconciled via periodic scans?
- [ ] Are inventory freshness, API permissions, connector health, and event gaps monitored?
- [ ] Does validation use read-only APIs, test identities, and synthetic data where appropriate?
- [ ] Do findings have owners, SLAs, remediation, and exception expiries?
- [ ] Does response preserve evidence, check access history, and retest after fixes?
- [ ] Are the monitoring pipeline and detection rules protected against tampering/disabling?
- [ ] Do metrics measure coverage, detection latency, remediation time, and recurrence?

## Conclusion

Cloud exposure changes alongside resources, identities, networking, data sharing, and deployments. Effective monitoring combines current inventory, control-plane events, network/DNS telemetry, identity relationships, and data classification to map access paths to assets. Baselines, drift detection, context-rich alerts, safe validation, and owner-driven responses detect exposed configurations early, prioritize risk accurately, and prevent exposure recurrence. Coverage and health of the monitoring pipeline itself must also be monitored so missing data is never mistaken for proof of zero cloud exposure.
