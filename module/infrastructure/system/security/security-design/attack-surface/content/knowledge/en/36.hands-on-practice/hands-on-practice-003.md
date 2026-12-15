# Classifying Public and Internal Surface

## Practice Objectives

After this hands-on practice, learners can:

- Distinguish public, internal, and conditionally accessible attack surfaces.
- Classify assets by actual reachability, identity, network, trust boundary, and routing path.
- Identify internal services indirectly exposed via proxies, VPNs, peering, load balancers, or cloud configurations.
- Determine sensitivity, ownership, purpose, and evidence for each entry point.
- Build an inventory and classification matrix to prioritize attack surface reduction.
- Verify classifications using configurations, network observations, logs, and authorized testing.

## 1. Practice Scenario

An enterprise operates an e-commerce application on the cloud. A public website serves customers; the order-processing API resides in a private network; the database is dedicated to the backend; operations staff use an administrative dashboard; CI/CD deploys workloads; and several services connect via VPN and peering to corporate office systems.

The current inventory labels the website `public` and every other asset `internal`. The security team discovers an admin dashboard with a private address accessible over a VPN shared by multiple contractors; an internal API routed by a public load balancer; a database lacking a public IP but reachable from a broad peering network; and a test endpoint still published in public DNS.

The team needs to reclassify the entire surface to determine which points are genuinely public, which are reachable only from an internal domain, which have indirect access paths, and which lack sufficient evidence. The goal is not merely to apply network labels, but to understand who can reach an asset, under which identity, via which path, and with what privileges.

## 2. Public Surface and Internal Surface

**Public surface** is the portion of a system reachable from the Internet or from an external domain not fully controlled by the organization. Public surface typically includes websites, public APIs, DNS records, public IP addresses, load balancers, CDNs, webhook ports, file transfer services, and endpoints invoked by external partners.

**Internal surface** is the portion of a system reachable only through network domains, identities, or devices controlled by the organization. Examples include an API restricted to workloads in a private subnet, a database accepting connections only from an application security group, a dashboard accessible only via a management network, or a service callable only using an authenticated workload identity.

However, the `internal` label does not mean `trusted` or `safe`. An internal network may host compromised devices, contractor accounts, multi-tenant workloads, overly broad VPNs, or unrestricted peering routes. A private endpoint can still become an attack path if an attacker compromises a machine on the same network or an authorized identity.

Therefore, classification must evaluate simultaneously:

- **Reachability:** Internet, partner, VPN, office network, private network, cluster, or localhost.
- **Identity:** anonymous, user, employee, contractor, service account, workload identity, or administrator.
- **Access path:** DNS, IP, port, protocol, proxy, gateway, load balancer, tunnel, peering, and service mesh.
- **Controls:** authentication, authorization, network filtering, device trust, encryption, logging, and rate limiting.
- **Impact:** data, administrative privileges, code execution capability, dependencies, and business criticality.

## 3. Multi-Zone Classification Model

Not every asset falls neatly into just public or internal. Some assets are exposed only to specific partners, restricted to authenticated users, or accessed through a controlled gateway. Use the tiers below for finer-grained classification.

| Surface Tier | Characteristics | Examples | Questions to Verify |
|---|---|---|---|
| Public unauthenticated | Reachable from the Internet without identity | Landing pages, public health endpoints | Is unintended information or functionality exposed? |
| Public authenticated | Reachable from Internet; functions require auth | Customer API, customer portal | Are permissions, tenant isolation, rate limits, and abuse controls enforced? |
| Partner/external restricted | Only registered partners or external sources may call | B2B API, webhooks, SFTP gateway | How are partner identity, network source, and credentials constrained? |
| Remote workforce | Accessed via VPN, ZTNA, or identity-aware proxy | Admin portal, internal employee apps | Who has access, which devices, and how broad is the VPN scope? |
| Internal application | Accessible only to internal workloads or network domains | Order service, internal API | Are service-to-service auth and separate authorization enforced? |
| Restricted data plane | Accessible only to specific workloads or identities | Database, cache, secret manager | Are source restrictions, permissions, and data-level audits enforced? |
| Management plane | Infrastructure or application control interfaces | Cloud console, Kubernetes API, CI/CD | Are isolation, MFA, ephemeral privileges, and audits enforced? |
| Local/host-only | Accessible only from same host, container, or process namespace | Admin socket, localhost metrics | Can it be reached via proxy, SSRF, or another container? |
| Unknown/unverified | Insufficient evidence to determine reachability | Unknown IP, unowned DNS, new service | Which data sources or checks are needed to classify? |

Tiers can be combined. For instance, an admin portal is `management plane` and classified as `remote workforce` because it is only accessible via ZTNA. Record both the asset's role and its access tier rather than forcing everything into a single label.

## 4. Trust Boundaries and Access Paths

A trust boundary is where administrative domain, identity, trust level, or security policy changes. Boundaries may sit between the Internet and CDN, CDN and origin, VPN and application network, cluster and cloud API, or application and database.

Having only a private IP is insufficient to prove a service is safely internal. One must trace actual paths from externally controllable sources to that service.

Logical diagram example:

```mermaid
flowchart LR
    Internet[Internet] --> CDN[CDN / WAF]
    CDN --> LB[Public Load Balancer]
    LB --> Web[Web Frontend]
    Web --> APIGW[API Gateway]
    APIGW --> Order[Private Order API]
    Order --> DB[(Private Database)]

    Vendor[Contractors] --> ZTNA[VPN / ZTNA]
    ZTNA --> Admin[Admin Portal]
    Admin --> Control[Management API]

    Office[Office Network] --> Peer[Cloud Peering]
    Peer --> DB
```

In the diagram, the database lacks a public IP yet has an access path via peering. Thus, it is not public Internet surface; however, its internal exposure is broader than intended if the entire office or peered network can connect. Record exact sources, routes, security groups, database identities, and query privileges.

### 4.1. Distinguishing Network Exposure from Authorization

Network exposure answers which sources can establish a connection to a service. Authorization answers which actions a connected identity is allowed to perform. A service may be network-exposed yet enforce strong authentication; conversely, an internal service may have weak authorization.

Do not substitute firewalls for application authorization. Neither should application authentication justify exposing all administrative ports to the Internet. Both layers must reinforce each other.

### 4.2. Indirect Access Paths

When classifying, look for indirect access paths as well:

- Public reverse proxies routing to private backends.
- SSRF in public applications able to call private endpoints or metadata services.
- VPNs granting routes to more subnets than required.
- Peering or transit gateways bridging broad network domains.
- Bastions, jump hosts, or remote desktops with access to many systems.
- Kubernetes ingresses, service meshes, or port-forwarding exposing internal services.
- CI/CD runners having access to management APIs and production networks.
- Serverless functions or integration connectors authorized to call private services.

Document the path from initial source to destination asset rather than inspecting only the destination's address.

## 5. Process for Classifying Public and Internal Surface

### Step 1 — Lock Scope and Inventory Timestamp

Define modules, systems, cloud accounts, regions, clusters, environments, and owning units. Record the snapshot timestamp since DNS, routes, IPs, workloads, and policies change continuously.

Scope should include:

- Applications, APIs, web apps, hostnames, domains, and subdomains.
- Public/private IPs, ports, protocols, load balancers, CDNs, ingresses, and gateways.
- VPNs, ZTNA, peering, transit gateways, bastions, and office networks.
- Databases, caches, queues, storage, secret managers, and management planes.
- Kubernetes services, ingresses, nodes, control planes, and service meshes.
- CI/CD, monitoring, backups, support portals, and third-party services.

Confirm authorized data sources and individuals responsible for verifying unowned assets.

### Step 2 — Collect Inventory from Multiple Sources

Never rely on a single source. Reconcile:

- CMDB and application inventories.
- DNS zones, certificate inventories, and domain registrar records.
- Cloud resource inventories, public IPs, load balancers, security groups, route tables, and firewalls.
- API gateway, WAF, reverse proxy, ingress, and service mesh configurations.
- Kubernetes APIs and deployment manifests.
- VPN/ZTNA policies, peering, transit gateways, and network segmentation.
- IaC repositories, CI/CD pipelines, deployment records, and cloud audit logs.
- Approved asset discovery, vulnerability scanners, and network telemetry.

Each source has its own lag and blind spots. For instance, CMDB may miss ephemeral resources; DNS may retain stale records; cloud inventory may miss SaaS apps; scanners may miss endpoints requiring VPN. Record source and timestamp rather than treating any single list as exhaustive.

### Step 3 — Identify Entry Points and Exit Points

List hostnames, IPs, ports, protocols, API routes, ingresses, webhooks, file transfers, and administrative channels. For each entry point, identify:

- Connectable sources: Internet, partner, VPN, office, cluster, or localhost.
- Routing mechanism: DNS, CDN, load balancer, gateway, proxy, or direct route.
- Authentication: anonymous, session, OAuth, mTLS, API key, service identity, or SSH certificate.
- Authorization: functions, objects, tenants, scopes, and roles.
- Callable functions and accessible data.
- Exit points: egress to the Internet, third-party APIs, metadata, cloud control planes, or other networks.

Do not ignore egress. A workload accepting no inbound Internet connections can still call external services, exfiltrate data, or access metadata if egress is unrestricted.

### Step 4 — Verify Actual Reachability

Compare configuration against actual network paths. For public exposure, inspect DNS resolution, public IPs, load balancer listeners, firewalls/security groups, WAFs, routes, and backend targets. For internal exposure, inspect VPN routes, peering, security group sources, network policies, service mesh identities, and workload permissions.

Perform connections or testing strictly within authorized scope. Prioritize reading configs and logs; when active verification is needed, use designated test sources, rate limits, and avoid credential guessing or unauthorized exploitation.

Distinguish outcomes:

- **Reachable:** evidence confirms a network path allows connections from the test source.
- **Blocked:** policy or observation confirms connections are blocked from a specific source.
- **Authenticated:** connection requires identity and authentication has been verified.
- **Authorized:** identity is permitted to perform a specific function or operation.
- **Unknown:** insufficient data to conclude.

A single failed connection does not prove an asset is unreachable from everywhere. Record test source, timestamp, protocol, and test conditions.

### Step 5 — Assign Surface Labels and Confidence

Assign appropriate access tiers to each asset. Also record verification status:

- `verified-public`: evidence confirms public reachability.
- `declared-public`: configuration declares public, path unverified.
- `verified-internal`: verified that access path is restricted to defined internal domain.
- `restricted-external`: accessible from partners or remote users per policy.
- `management-plane`: administrative functions; specify actual access tier.
- `unknown`: missing evidence or conflicting sources.

Do not equate `declared-private` with `verified-internal`. An asset tagged private in IaC may still be reachable via a proxy, peering, or alternative route.

### Step 6 — Assess Sensitivity and Impact

Record data types, privileges, state-changing capabilities, and business criticality. A public API returning only public data may pose lower risk than an internal API authorized to export customer data or modify IAM.

Attributes to evaluate:

- Public, internal, personal, financial, secret, or credential data.
- Read, write, delete, export, code execution, or administrative privileges.
- Blast radius: single user, single tenant, single namespace, single cluster, or entire organization.
- Dependencies and potential paths to other critical assets.
- Monitoring, auditing, detection, and recovery capabilities.

### Step 7 — Identify Discrepancies and Prioritize Remediation

Compare intended labels against actual reachability. Look for unowned public assets, internal assets with overly broad routes, management planes lacking MFA, legacy endpoints, unnecessary ports, and assets of unknown origin.

Prioritize by reachability, sensitivity, achievable privileges, exploitability, impact, and evidence confidence. Assign an owner and deadline to each finding.

### Step 8 — Update Inventory and Re-verify

Store classifications, evidence, verification dates, sources, owners, exception rationales, and next review dates. Whenever DNS, routes, firewalls, gateways, VPNs, peering, workloads, or identity policies change, update classifications and reassess affected paths.

## 6. Illustrative Classification Matrix

Suppose inventory uncovers the following assets in the e-commerce system:

| Asset | Observed Configuration | Proposed Classification | Rationale and Action Needed |
|---|---|---|---|
| `shop.example.test` | CDN and public load balancer, customer pages | Public authenticated/unauthenticated by route | Separate public and logged-in routes; check WAF, TLS, rate limits |
| `api.example.test` | Public gateway, OAuth for most APIs | Public authenticated | Test function/object/tenant authorization and abuse controls |
| `orders.internal` | Private IP, routed only from application subnet | Internal application | Verify security groups, service identity, and egress |
| `db-prod-01` | Private subnet, accepts from app security group and office peering | Restricted data plane | Peering widens scope; narrow sources and verify DB roles |
| `admin.example.test` | Public DNS but requires ZTNA at proxy | Management plane / remote workforce | Verify backend is not directly reachable and ZTNA policy scope is tight |
| `ci-runner-07` | Runner in private subnet with production deploy permissions | Management plane / internal | Isolate runner, restrict egress, use short-lived credentials, audit pipeline |
| `staging-old.example.test` | Public DNS, unowned experimental backend | Public, unknown owner | Check for real data/credentials; restrict or remove after dependency check |
| `metrics.local` | Bound to localhost inside container | Local/host-only, needs verification | Check port-forwarding, sidecars, SSRF, and host/container permissions |

This matrix is an example. Final classification must rest on actual environment configuration and evidence. A public hostname does not mean all routes are public; a proxy may enforce ZTNA while the backend remains exposed via another IP or listener.

## 7. Frequently Confused Classification Cases

### 7.1. Public DNS Does Not Mean Public Service

Public DNS only enables name resolution. The service may still be blocked by a firewall or require an authenticated gateway. However, public DNS reveals hostnames and can help outsiders identify assets. Record DNS state and reachability state separately.

### 7.2. Private IP Does Not Mean Safely Internal

A private IP is not directly routed on the public Internet, yet can be reached via VPN, peering, bastions, compromised workloads, or proxies. Identify which source domains have routes and permissions to that IP.

### 7.3. VPN Does Not Automatically Establish Trust

A VPN merely provides connectivity into a network domain. Check who receives VPN access, whether device posture is enforced, whether routes are role-scoped, and which subnets/ports users can reach. Broad VPNs can turn a compromised user account into an entry point to numerous internal services.

### 7.4. Internal APIs Still Require Authentication and Authorization

Do not rely on network location to trust every request. Use service identities, mTLS, or equivalent authentication, enforce function- and object-level authorization, and log actor and action. If a workload is compromised, application-layer controls limit lateral movement.

### 7.5. Management Plane Requires Separate Classification

Cloud consoles, Kubernetes APIs, CI/CD, secret managers, and operational dashboards may sit on private networks yet carry high-impact privileges. Tag them as management plane to enforce MFA, ephemeral privileges, auditing, account separation, and strict source restrictions.

## 8. Public/Internal Surface Inventory Template

Each asset should include the following fields:

| Field | Content |
|---|---|
| `asset_id` | Stable identifier |
| `name` / `type` | Hostname, service, API, database, console, workload, or network endpoint |
| `environment` | Production, staging, development, or lab |
| `owner` | Technical team and business owner |
| `business_purpose` | Intended purpose |
| `network_zone` | Public, partner, VPN, office, private app, data, management, or local |
| `reachability` | Connectable sources; verified/declared/unknown |
| `entry_points` | DNS, IP, port, protocol, route, gateway, or proxy |
| `identity` | Anonymous, user, partner, service account, or workload identity |
| `authorization` | Roles, permissions, scopes, tenants, and allowed functions |
| `data_classification` | Types of data readable/writable |
| `trust_boundaries` | Crossed boundaries and controls at each boundary |
| `dependencies` | Proxies, peering, databases, queues, cloud services, and third parties |
| `evidence` | Configs, logs, scans, tests, or owner confirmations |
| `observed_at` | Collection/verification timestamp |
| `risk` / `status` | Priority, remediation status, and exceptions |
| `review_due` | Next review date |

Do not store passwords, tokens, private keys, or personal data payloads in the inventory. Use references to a secret manager or credential inventory where needed.

## 9. Risk Evaluation and Prioritization

A semi-quantitative scoring model can help order tasks. It is an aid, not a substitute for expert judgment.

| Factor | Low | Medium | High |
|---|---|---|---|
| Reachability | Local or specific workload | Broad VPN/partner/internal | Internet or multiple untrusted domains |
| Identity | Scoped service identity | Authenticated user/partner | Anonymous or unknown credentials |
| Privileges | Read-only low-sensitivity data | Write data or impact a group | Admin, bulk export, or code execution |
| Data | Public | Internal or limited personal data | Financial, secrets, credentials, or large-scale data |
| Blast radius | Single component | Single app/tenant | Multiple tenants, clusters, or organization-wide |
| Evidence | Multiple matching sources | One reliable source | Unclear, conflicting, or missing logs |

For example, a private database with broad peering containing customer data may warrant higher priority than a public page displaying only public content. A public admin portal protected by SSO/MFA remains a high-priority management plane if its access scope is unapproved.

For `unknown` assets, never default to low risk. If they could grant admin privileges or sensitive data access, prioritize verification and apply temporary restrictions per appropriate playbooks.

## 10. Practical Verification

Verify in ascending order of intrusiveness:

1. Read inventories, IaC, DNS, cloud resources, and gateway configs.
2. Reconcile firewalls, security groups, route tables, VPNs, and peering.
3. Inspect listeners, target groups, ingresses, services, and network policies.
4. Review connection logs, WAF, proxies, identity providers, and audit logs.
5. Verify via connections from authorized source points, logging results and timestamps.
6. Test application-layer permissions using issued test accounts.
7. Reconcile results with owners and update labels/evidence.

Example config-reading commands in an authorized Kubernetes environment:

```bash
kubectl get services -A -o wide
kubectl get ingress -A
kubectl get networkpolicies -A
kubectl get namespaces --show-labels
```

These commands reveal part of the cluster state, but do not suffice to prove reachability from the Internet or VPN. Reconcile cloud load balancers, routes, firewalls, CNI enforcement, and actual test sources.

Example questions during a cloud review:

- Which listeners have public frontend IPs?
- Which source CIDRs and ports do security groups permit?
- Which routes to VPN, peering, or transit gateways exist in route tables?
- Can backends be reached directly bypassing the gateway?
- Do load balancers expose health endpoints or overly broad admin paths?
- Do private services have egress to metadata or control planes?
- Do audit logs show who modified rules and when?

Do not scan IP ranges, test credentials, or send exploit payloads outside approved scope and testing methodologies.

## 11. Surface Reduction Measures

### 11.1. For Public Surface

- Publish only necessary hostnames, ports, routes, and functions.
- Place WAFs, API gateways, or reverse proxies at appropriate entry points.
- Require authentication for non-public data/functions and enforce object-level authorization.
- Enable properly configured TLS, manage certificates, and alert on expirations.
- Limit rates, payloads, concurrency, and timeouts.
- Remove debug, test, admin, and detailed health endpoints from public routes.
- Restrict egress and shield backends from direct access.
- Monitor for new DNS records, certificates, public IPs, and listeners.

### 11.2. For Internal Surface

- Segment networks by workload, data, environment, and trust level.
- Restrict sources/destinations using security groups, firewalls, NetworkPolicies, or equivalents.
- Enforce service identities and service-to-service authentication.
- Enforce backend authorization; never trust requests merely because they originate from a private network.
- Scope VPN, peering, and bastion routes strictly to job requirements.
- Isolate production from development/staging and block unnecessary cross-environment paths.
- Monitor lateral movement, internal DNS, egress, and anomalous connections.

### 11.3. For Management Plane

- Isolate management networks and identities from regular application traffic.
- Mandate MFA/SSO and ephemeral privileges for privileged actions.
- Restrict access sources via bastions or identity-aware proxies.
- Maintain audit logs for role, policy, route, secret, and deployment changes.
- Use dedicated administrative accounts and approval workflows for high-impact changes.
- Verify backends do not expose alternative management listeners or endpoints.

## 12. Practice Exercise

Using the e-commerce scenario at the beginning, build a minimal inventory of 10 assets: website, API gateway, order API, database, admin portal, CI/CD runner, VPN/ZTNA, peering, staging endpoint, and metrics endpoint.

For each asset:

1. Record owner, purpose, environment, and data classification.
2. Record hostname/IP, port, protocol, and routing paths.
3. Identify reachable sources: Internet, partner, VPN, office, workload, or local.
4. Record required identity and privileges.
5. Mark trust boundaries and controls at each boundary.
6. Record evidence, timestamps, and confidence level.
7. Classify the surface and state the rationale.
8. Select three discrepancies to fix first, assigning owners and deadlines.

### Expected Outcome

A strong result should identify at least the following issues:

- Staging endpoint still has public DNS and an active backend without an owner.
- Admin portal may only be protected at the proxy while the backend remains directly reachable.
- Private database allows broader peering sources than needed.
- CI/CD runner belongs to the management plane despite sitting in a private subnet.
- Localhost metrics endpoint needs verification against SSRF, sidecar, or port-forward access.

Do not assume every finding is an exploited vulnerability. State the configuration, reachability, evidence, and conditions needed to confirm impact.

## 13. Completion Criteria

- Inventory covers public, internal, partner, remote workforce, data plane, and management plane assets in scope.
- Every asset includes owner, purpose, environment, and data classification.
- Evidence covers DNS, routes, listeners, access sources, and identities.
- Public DNS, public reachable, private IP, and verified internal are clearly distinguished.
- Indirect paths via proxies, VPNs, peering, bastions, CI/CD, and workloads are evaluated.
- Unknown assets have verification owners and deadlines.
- Findings are prioritized by reachability, privileges, data, and blast radius.
- Surface reduction measures have plans, owners, and retest steps.
- Inventory includes timestamps, evidence sources, and post-change review schedules.

## 14. Mistakes to Avoid

**Labeling internal merely due to a private IP.** Private IPs can still be reached via VPN, peering, proxies, bastions, or compromised workloads. Identify source domains and paths.

**Assuming everything on the VPN is trusted.** VPNs may grant broad access to employees or contractors. Restrict by identity, device, subnet, port, and task.

**Checking only inbound paths.** Egress to the Internet, metadata, cloud control planes, and partners also creates attack surface and data exfiltration paths.

**Using only a single inventory source.** CMDB, DNS, cloud APIs, and scanners each have blind spots. Reconcile and record sources/timestamps.

**Equating authentication with authorization.** An internal API may require a token yet still allow an actor to perform actions beyond their role. Check function, object, and tenant.

**Ignoring the management plane.** Cloud consoles, CI/CD, and Kubernetes APIs hold immense power even when non-public. Classify separately and apply privileged controls.

**Treating a one-time test result as absolute truth.** Reachability shifts with routes, policies, time, and test sources. Document test conditions and maintain updates.

## 15. Public/Internal Classification Checklist

- [ ] Lock scope, environments, cloud accounts, clusters, and snapshot timestamp.
- [ ] Collect DNS, IPs, ports, listeners, APIs, ingresses, gateways, and proxies.
- [ ] Collect routes, firewalls, security groups, VPNs, peering, and bastions.
- [ ] Record both inbound and outbound/egress paths.
- [ ] Identify identities, authentication, authorization, and callable functions.
- [ ] Distinguish public unauthenticated, public authenticated, partner, and remote workforce.
- [ ] Identify internal application, restricted data plane, management plane, and local surfaces.
- [ ] Inspect indirect access paths and direct backend access.
- [ ] Tag `verified`/`declared`/`unknown` status with evidence.
- [ ] Record data, privileges, and blast radius for each asset.
- [ ] Assign owners and deadlines for assets of unknown origin.
- [ ] Prioritize narrowing overly broad public or internal paths with sensitive privileges/data.
- [ ] Update inventory after DNS, route, identity, workload, or gateway changes.

## 16. Self-Check

1. Why is a `private IP` insufficient to conclude a service is safely internal?
2. Distinguish public DNS, public reachable, and public authenticated.
3. Which indirect access paths can route an Internet request to a private backend?
4. Why must the management plane be classified separately even if reachable only via VPN?
5. What evidence is required to mark a service as `verified-internal`?
6. Why must egress be inventoried alongside inbound surface?
7. When an asset lacks a known owner and verified access path, how should it be recorded and prioritized?

## Conclusion

Classifying public and internal surfaces requires evaluating actual access paths, identities, privileges, trust boundaries, and the data assets can process. Public DNS, private IPs, VPNs, or firewall rules provide only partial evidence. A robust inventory must capture indirect entry paths, the management plane, egress, and verification status, enabling teams to prioritize narrowing entry points, bounding trust domains, and re-verifying after every change.
