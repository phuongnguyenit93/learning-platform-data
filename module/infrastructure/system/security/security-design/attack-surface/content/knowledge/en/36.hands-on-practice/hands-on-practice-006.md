# Finding Forgotten Surface

## Practice Objectives

After this hands-on practice, learners can:

- Identify asset types and entry points commonly missed in attack surface inventories.
- Combine DNS, certificate, cloud, code, CI/CD, identity, network, and operational telemetry to uncover unmanaged assets.
- Distinguish new assets, legacy assets, shadow IT, orphaned assets, and inactive remnants.
- Verify ownership, reachability, purpose, and sensitivity of discovered assets.
- Prioritize remediation based on reachability, privileges, data, exposure level, and evidence.
- Establish continuous discovery processes and inventory updates whenever systems change.

## 1. Practice Scenario

A company believes its attack surface inventory is complete because it tracks the main website, API gateway, production Kubernetes clusters, and databases. During a review, the security team discovers numerous assets absent from the catalog:

- A test subdomain still pointing to a legacy load balancer.
- An old API version still active and offering a data export function.
- An administrative hostname created by a project team lacking a current owner.
- A storage bucket containing old exports and logs.
- A cloud function permitted to read secrets and call the metadata service.
- A webhook receiver configured from SaaS yet missing from data flow diagrams.
- An IPv6 address running a different listener than the reviewed IPv4 configuration.
- A legacy CI runner retaining production deployment credentials.

These assets emerged because systems evolved across multiple teams, cloud accounts, vendors, and release cycles. Because the inventory was updated manually on a per-project basis, it fell behind DNS changes, temporary resources, new integrations, and legacy endpoints.

This practice establishes a multi-source workflow to locate forgotten surface, verify each finding, and bring assets under owned inventory.

## 2. What Is Forgotten Surface?

Forgotten surface comprises assets, entry points, communication paths, identities, or functions that affect attackability yet remain unrecorded, lack clear owners, remain unassessed, or fall outside current control processes.

Common terms:

- **Shadow IT:** systems or services deployed, procured, or integrated outside formal governance processes.
- **Orphaned asset:** an existing asset whose owner has left the team, whose project ended, or for which no one is accountable.
- **Forgotten endpoint:** legacy APIs, routes, hostnames, or admin ports remaining active after functions were superseded.
- **Temporary asset:** test environments, previews, ephemeral deployments, or support resources created temporarily and never cleaned up.
- **Unmanaged integration:** webhooks, OAuth apps, SaaS connectors, service accounts, or API keys missing from inventory and ownership.
- **Unknown exposure:** an asset reachable from a network domain whose reachability or controls have not been verified.

Not every legacy record represents an active asset. DNS records may be stale, certificates may remain valid after a service shuts down, and IPs may be reassigned to other entities. Verify via multiple sources and record confidence levels before drawing conclusions.

## 3. Why Is Forgotten Surface Dangerous?

Uninventoried assets typically go unpatched, unlogged, unowned, and unreviewed. Attackers can discover them ahead of operations because DNS, certificates, cloud endpoints, or APIs remain public.

| Overlooked Category | Common Causes | Risks |
|---|---|---|
| Legacy subdomains and hostnames | Project ended but DNS left behind | Subdomain takeover, stale pages, test endpoints |
| Legacy API versions | Old clients still use them or deprecation missed | Weak authorization, stale data, unpatched functions |
| IPv6 | Only IPv4 reviewed or firewall rules out of sync | Listeners or policies differing from IPv4 paths |
| Temporary cloud resources | Previews, tests, sandboxes, or PoCs not cleaned up | Exposed public storage, functions, databases, or consoles |
| SaaS and webhooks | Integrations set up directly by business teams | Unclear data flows, long-lived tokens, spoofed webhooks |
| Identities and credentials | Unowned service accounts or API keys | Permissions persisting after project completion |
| CI/CD and build | Old runners, artifact registries, or deploy keys | Entry points into supply chain and production |
| Storage and backups | Old snapshots, exports, or buckets | Data and credential leakage |
| Management plane | Secondary dashboards or consoles absent from diagrams | Centralized admin privileges and system modification capabilities |
| Egress and callbacks | Uninventoried outbound flows | Data exfiltration, SSRF, or external connections |

A forgotten asset can serve as the initial link in an attack path. For example, a stale subdomain pointing to an unowned cloud service could let an attacker claim that hostname, harvest callback tokens, or exploit trust between applications and internal services.

## 4. Commonly Overlooked Surface Categories

### 4.1. DNS, Domains, and Certificates

Inspect A, AAAA, CNAME, MX, TXT, NS, SRV records and associated subdomains. Pay special attention to:

- Subdomains for `staging`, `dev`, `test`, `preview`, `demo`, `beta`, `old`, `legacy`, and `admin`.
- CNAMEs pointing to unmanaged cloud/SaaS services.
- Hostnames holding certificates yet absent from inventory.
- Secondary domains used for uploads, downloads, images, static assets, callbacks, or APIs.
- Wildcard DNS or wildcard certificates masking actual host counts.
- IPv6 AAAA records pointing to addresses and listeners distinct from IPv4.

Certificate Transparency logs help identify hostnames ever issued public certificates. This is a discovery source—not proof that a service is active or currently owned.

### 4.2. APIs, Web Applications, and Protocols

Search for legacy endpoints, hidden routes, API versions, GraphQL schemas, gRPC services, WebSockets, webhooks, file upload/download paths, health/debug endpoints, and admin routes. Reconcile API specifications against actual routes, gateways, code, and logs.

Notable indicators:

- `/v1`, `/legacy`, `/internal`, `/debug`, `/test`, `/export`, or undocumented routes.
- Unreviewed GraphQL introspection or resolvers.
- WebSocket endpoints absent from API inventory.
- Callback endpoints accepting external inputs without owners.
- Secondary protocols such as FTP, SFTP, SMTP, SSH, RDP, or database listeners.
- Unchecked HTTP/HTTPS listeners on IPv6.

### 4.3. Cloud, Containers, and Serverless

Audit cloud accounts, projects, subscriptions, regions, and clusters. Look for resources lacking owner tags, out-of-IaC resources, legacy load balancers, public IPs, buckets, snapshots, functions, managed databases, queues, and container registries.

In Kubernetes, examine test namespaces, `LoadBalancer`/`NodePort` Services, legacy Ingresses, orphaned PVCs, CronJobs, Jobs, custom resources, dashboards, operators, and service accounts. A resource with no running Pods may still leave behind storage, public endpoints, or credentials.

### 4.4. Identities, Secrets, and Integrations

Search for unowned or non-expiring users, groups, service accounts, OAuth clients, API keys, access keys, SSH keys, certificates, webhook secrets, and tokens. Reconcile identities with workloads, pipelines, SaaS integrations, and cloud IAM.

Old credentials can retain privileges long after the original asset stops running. Verify last-used timestamps, scopes, issuers, audiences, granted permissions, and revocation processes. Never place secret values into inventories or reports.

### 4.5. CI/CD, Developer Tooling, and Supply Chain

Inventory runners, agents, build services, artifact registries, package repositories, preview deployments, code hosting integrations, deploy keys, and webhooks. Determine whether runners can reach production networks, secret stores, or management planes.

Pull-request preview environments can automatically spin up new hostnames and endpoints. Control lifespans, permitted data, credentials, network permissions, and cleanup upon PR merge or closure.

### 4.6. Storage, Backups, and Observability

Inspect buckets, file shares, snapshots, disk images, backups, exports, log archives, metrics endpoints, tracing collectors, and dashboards. These assets often contain sensitive data or infrastructure details even though they are not primary applications.

Specifically check public/read permissions, presigned URLs, lifecycles, retention, encryption, access logs, and identities able to download data.

### 4.7. Third Parties and Peripheral Systems

SaaS tools, payment providers, email providers, analytics, support portals, CRMs, identity brokers, and managed services can introduce undocumented endpoints or data flows. Record contract owners, technical owners, exchanged data, authentication methods, webhooks, and offboarding processes.

## 5. Process for Finding Forgotten Surface

### Step 1 — Lock Scope and Discovery Authorization

Document modules, root domains, cloud accounts, projects, regions, clusters, environments, owning units, and inventory timestamps. Clearly separate organization-owned assets, vendor-managed assets, and authorized testing boundaries.

Before active discovery, confirm permitted network ranges, hostnames, accounts, timeframes, and load limits. Prioritize passive sources and read-only inventory APIs. Never expand into third-party domains, IPs, or accounts merely because they appear in a record.

### Step 2 — Build a Baseline from Existing Inventory

Gather asset IDs, hostnames, IPs, services, owners, environments, business purposes, data classifications, network zones, and statuses. Normalize casing, FQDNs, IPv4/IPv6, cloud resource IDs, and service names to minimize duplicate records.

Record snapshot and source. When two sources conflict, preserve both pieces of evidence and flag for verification; never arbitrarily pick the convenient source.

### Step 3 — Discover from DNS and Certificates

Reconcile zone files or DNS provider APIs, passive DNS, certificate inventories, and Certificate Transparency. Identify new hosts, legacy hosts, CNAMEs with unclear targets, AAAA records, and unowned certificates.

For each new hostname, check:

- Does the domain belong to the organization or an authorized vendor?
- Which resource does DNS currently point to, and when did the record change?
- Is a listener or service response present?
- What are the certificate's SANs, issuer, validity period, and fingerprint?
- Does the host appear in IaC, CMDB, repositories, or release records?
- Does a CNAME point to a deleted or unmanaged cloud/SaaS resource?

Never conclude takeover vulnerability solely from a CNAME or resolution error. Verify target resource status and control through authorized procedures.

### Step 4 — Discover from Cloud and Infrastructure

Inspect cloud resource inventories across all in-scope accounts/projects/regions. Locate public IPs, load balancers, listeners, storage, databases, functions, container services, snapshots, keys, secrets, queues, and unowned/untagged resources.

Compare resources against IaC and deployment records. Resources absent from IaC may be manual changes, controller-created resources, temporary resources, or unmanaged assets. Trace creators, audit events, tags, network attachments, and dependencies before classifying.

### Step 5 — Discover from Applications and Code

Reconcile OpenAPI/Swagger, GraphQL schemas, gRPC definitions, route tables, API gateways, reverse proxies, and code. Locate undocumented endpoints, legacy versions, admin, debug, export, upload, and callback routes, plus secondary protocols.

Inspect access logs for active hosts/paths absent from inventory. An endpoint absent from recent traffic may still be live; sparse or missing logs do not prove an endpoint is retired.

### Step 6 — Discover Identities and Integrations

Search for unowned service accounts, OAuth apps, API keys, webhooks, credentials, and roles. Inspect last-used timestamps, issuers, scopes, audiences, accessed resources, and consuming applications. Review SaaS integrations along with callback URLs and token grants.

Flag credentials lacking clear owners or holding broad permissions for verification. Never collect secret values into spreadsheets; store only safe IDs or references, owners, scopes, statuses, and rotation dates.

### Step 7 — Correlate Multiple Sources and Eliminate False Positives

A reliable finding should be corroborated by multiple independent pieces of evidence where possible. For instance, a hostname appearing in CT logs, resolving in DNS, and backed by a load balancer with matching app tags in cloud inventory is stronger evidence than a single search hit.

Classify findings:

- `confirmed-active`: asset exists with evidence of active operation.
- `configured-not-observed`: configuration shows asset exists, though no traffic observed yet.
- `historical/stale`: historical traces only; no current evidence.
- `duplicate`: same asset already recorded under another ID or name.
- `third-party`: belongs to vendor/partner; verify relationship and scope.
- `unknown-owner`: accountable party not yet identified.
- `false-positive`: clear evidence shows finding is out of scope or not an asset.

Do not delete records merely because they were unreachable at check time. Retain historical states and evidence to preserve traceability if the asset reappears.

### Step 8 — Verify Reachability and Impact

For active assets, determine access sources, ports, protocols, authentication, authorization, data, and functions. Check public/private routes, proxies, VPNs, peering, IPv6, egress, and direct access paths.

For sensitive functions, verify permissions using issued test accounts. Never attempt logins using unknown credentials, exploit out-of-scope systems, or run destructive actions to prove risk.

### Step 9 — Assign Owners, Prioritize, and Remediate

Trace ownership via tags, repositories, deployment pipelines, DNS changes, cloud audits, tickets, and business units. If indeterminate, assign asset governance or incident triage to verify.

Prioritize by:

- Public reachability or paths from untrusted domains.
- Administrative, execution, export, or data modification privileges.
- Sensitive data, credentials, or multi-tenant data.
- Staleness, missing patches, missing logging, or lack of owner.
- Connectivity paths to cloud control planes, CI/CD, identity, or critical systems.
- Evidence confidence and recency.

Treatments may include onboarding into inventory, restricting access, revoking credentials, removing endpoints, closing listeners, deleting DNS after dependency checks, updating owners, or opening incident records.

### Step 10 — Update and Establish Continuous Discovery

Embed discovery into resource creation, DNS changes, certificate issuance, API releases, cloud deployments, identity provisioning, and offboarding. Schedule periodic reconciliations to catch new, stale, or orphaned assets.

Every finding needs a source, timestamp, status, owner, decision, and review date. Retain history to analyze assets that appear, vanish, or reappear.

## 6. Data Sources and Evidence Value

| Source | What It Can Discover | Limitations to Note |
|---|---|---|
| DNS provider / zone | Hostnames, new records, CNAME, AAAA, MX, TXT | Does not prove service is still running |
| Certificate Transparency | Hostnames ever issued public certificates | Does not prove current ownership or reachability |
| Cloud inventory/API | Resources, public IPs, listeners, buckets, functions, IAM | May miss SaaS and unlinked accounts |
| IaC repository | Intended configuration and change history | Drift or manual changes may be absent |
| API specification | Documented endpoints and schemas | May be stale or omit actual routes |
| Source code / route tables | Handlers, resolvers, endpoints, feature flags | Code may be undeployed; dynamic routes hard to find |
| Gateway / proxy logs | Active hosts/paths, sources, and responses | Log retention and sampling create blind spots |
| Identity provider | Users, OAuth apps, service identities, and logins | May not reflect all local credentials |
| CI/CD and registries | Runners, artifacts, deploy keys, images, and releases | May miss team-managed pipelines |
| EDR / network telemetry | Processes, connections, listeners, host activity | Covers only managed devices/agents |
| CMDB / service catalog | Owners, purposes, criticality, and lifecycle | Updates may lag or omit temporary assets |
| Vendor inventory | SaaS, integrations, endpoints, responsibilities | Requires verifying contracts and data exchange |

No single source covers the entire surface. Combine configuration, observational, and ownership sources to minimize blind spots.

## 7. Finding Recording Template

| Field | Content |
|---|---|
| `finding_id` | Stable finding code |
| `asset_identifier` | FQDN, IP, cloud resource ID, API route, or identity ID |
| `asset_type` | Web, API, cloud resource, identity, storage, pipeline, integration |
| `first_seen` / `last_seen` | First and most recent discovery timestamps |
| `source_evidence` | DNS, CT, cloud API, logs, IaC, code, or audit event |
| `owner` | Verified owner or team tasked with locating an owner |
| `purpose` | Business purpose or unknown |
| `reachability` | Public, partner, VPN, internal, local, or unknown |
| `authentication` | Anonymous, SSO, OAuth, mTLS, API key, or unknown |
| `permissions` | Achievable privileges and scopes |
| `data` | Data types and sensitivity; never record secret values |
| `status` | Active, stale, duplicate, third-party, unknown-owner, or false-positive |
| `risk` | Priority level and rationale |
| `action` | Verify, restrict, remove, patch, revoke, or accept exception |
| `due_date` | Remediation deadline or next review date |

Abbreviated record example:

| Field | Illustrative Value |
|---|---|
| Asset | `preview-old.example.test` |
| Type | Hostname / load balancer |
| Evidence | DNS CNAME exists; cloud inventory shows HTTPS listener; no owner in CMDB |
| Reachability | Public DNS; reachability to be verified from authorized test source |
| Purpose | Legacy preview deployment, unconfirmed |
| Risk | High if backend holds production data or credentials; currently needs verification |
| Action | Locate deployment creator, inspect data, restrict access, clean up after dependency check |

## 8. Guided Practice Scenario

Assume the team is tasked with reviewing domain `example.test` and cloud account `commerce-prod`. Initial discovery returns:

| Finding | Initial Data | Next Verification Steps |
|---|---|---|
| `api-v1.example.test` | DNS still resolves; API v2 is documented | Check listener, traffic, legacy client owners, auth policy, and data |
| `preview-123.example.test` | Certificate log shows hostname; current DNS has no record | Verify history; do not mark active from CT log alone |
| `files-old.example.test` | CNAME to storage endpoint | Check bucket ownership, public access, object data, and lifecycle |
| `hooks.example.test` | Webhook traffic present but absent from service catalog | Check vendor, signing secret reference, event types, and owner |
| `runner-legacy-02` | Private VM with deploy role and recent credential usage | Check pipelines, production privileges, owner, and retention need |
| `db-export-snapshot` | Database snapshot lacking owner tag | Check source, data, encryption, access policy, and retention |
| IPv6 listener | AAAA record points to host with HTTPS port | Reconcile IPv6 firewall and listener against IPv4 policy |

### Evidence-Based Handling

1. `api-v1` has a listener and responds from an in-scope test source. The team verifies policy, owner, and remaining clients. If no longer needed, plan deprecation and shutdown via change management.
2. `preview-123` shows only an old certificate trace; DNS no longer resolves and no active resource exists. Mark `historical/stale`, preserve evidence, and place on periodic checks; do not report a current vulnerability.
3. `files-old` points to a storage endpoint. The team checks cloud resources, bucket policies, and object metadata with read permissions. If the bucket remains public or holds sensitive data, restrict access and open a finding.
4. `hooks` sees real traffic. The team traces API gateway, vendor configs, and secret references to confirm sender, signature verification, and owner.
5. `runner-legacy-02` holds production deployment rights. The team inspects last-used timestamps, pipelines, and audits; if unneeded, revoke credentials and decommission after preserving evidence and confirming dependencies.
6. `db-export-snapshot` may contain production data. The team identifies owner, encryption, restore permissions, retention, and secure deletion.
7. The IPv6 listener is tested separately from an authorized source; the team reconciles firewalls, routes, and certificates, then updates inventory and policies.

### Deliverables

- List of new, stale, duplicate, third-party, and unknown-owner assets.
- Evidence and confidence level for each finding.
- List of public/internal exposures deviating from design.
- Assets with high privileges, sensitive data, or unowned credentials.
- Remediation plan with owners, deadlines, and retest steps.
- Data sources to integrate for continuous discovery.

## 9. Remediation Prioritization

| Severity | Examples | Handling Direction |
|---|---|---|
| Critical | Unowned public asset with admin rights or holding credentials/sensitive data; evidence of unauthorized access | Trigger incident process, restrict access, preserve evidence, review identities/data |
| High | Public legacy API, exposed bucket, unowned runner with production rights, forgotten admin endpoint | Restrict or revoke entry paths, assess impact, assign owner to remediate |
| Medium | Active legacy hostname or service without sensitive data/privileges observed | Verify owner, dependencies, deprecation, and removal schedule |
| Low | Historical traces, duplicates, or missing metadata without active assets | Update status, retain evidence, monitor for reappearance |

Severity must rely on evidence and exploitability. Do not classify every unknown asset as critical, yet never default them to low risk. Evaluate the privileges and data the asset could expose.

## 10. Maintaining Continuous Discovery

To curb forgotten surface, hook inventorying into lifecycle events:

- New domain or DNS record created.
- New certificate issued or nearing expiration.
- New public IP, load balancer, ingress, or listener appearing.
- Cloud resource, namespace, workload, or storage created.
- API route, schema, webhook, or OAuth app added.
- New service account, API key, or role granted.
- Pipeline, runner, artifact registry, or preview environment created.
- Project, tenant, vendor, or environment retired.

Establish reconciliation across IaC, cloud inventory, DNS, CMDB, API catalog, and logs. Every event needs an owner, status, and deadline. For temporary assets, set TTLs or expiration dates at creation; extensions require owner re-confirmation of purpose and privileges.

## 11. Mistakes to Avoid

**Searching only for public hostnames.** Surface also includes private endpoints, IPv6, egress, identities, storage, webhooks, CI/CD, and management planes.

**Treating every discovery hit as an active asset.** Old certificates, stale DNS, or reassigned IPs generate false positives. Verify status and ownership.

**Relying solely on the CMDB.** CMDBs often miss shadow IT, temporary resources, and SaaS integrations. Reconcile cloud, DNS, code, logs, and identities.

**Ignoring IPv6.** Firewalls or scanners covering only IPv4 can miss IPv6 listeners and routes.

**Checking only primary applications.** Backups, exports, logs, previews, runners, and legacy credentials can introduce entry points or data leaks.

**Deleting unowned assets immediately.** Assets may still serve dependencies or hold forensic evidence. Verify, preserve, and follow change/incident workflows before removal.

**Failing to track after discovery.** Inventories decay rapidly without owners, deadlines, TTLs, and event-driven discovery.

## 12. Checklist for Finding Forgotten Surface

- [ ] Lock domains, cloud accounts, regions, clusters, environments, and authorized scope.
- [ ] Reconcile CMDB, service catalog, and application inventories.
- [ ] Search DNS A/AAAA/CNAME/MX/TXT/NS/SRV, subdomains, and new/old certificates.
- [ ] Check IPv4 and IPv6, public IPs, listeners, load balancers, and routes.
- [ ] Search legacy API versions, debug/admin/export routes, GraphQL, gRPC, WebSockets, and webhooks.
- [ ] Audit cloud resources, buckets, snapshots, functions, databases, and unowned resources.
- [ ] Audit Kubernetes services, ingresses, namespaces, PVCs, Jobs, CronJobs, and service accounts.
- [ ] Audit OAuth apps, API keys, service accounts, certificates, and secret references.
- [ ] Inventory CI/CD runners, deploy keys, artifact registries, and preview environments.
- [ ] Check backups, exports, logs, metrics, and storage.
- [ ] Reconcile vendor/SaaS integrations, callbacks, and data flows.
- [ ] Verify owner, purpose, reachability, privileges, and data.
- [ ] Distinguish active, stale, duplicate, third-party, unknown-owner, and false-positive findings.
- [ ] Prioritize, assign owners, deadlines, and retest steps.
- [ ] Establish continuous discovery, TTLs, and offboarding processes.

## 13. Self-Check

1. Why are Certificate Transparency logs insufficient to prove a hostname is active?
2. Which sources help uncover legacy API versions or undocumented endpoints?
3. Why must IPv6 be checked alongside IPv4?
4. What risks can an old CI runner in a private subnet create?
5. How do you distinguish a stale asset from an active asset with no recent traffic?
6. Which fields must a finding contain to assign an owner and remediate?
7. How can discovery be integrated into resource creation and retirement workflows?

## Conclusion

Forgotten surface often accumulates in fast-changing or lightly governed areas: legacy DNS and certificates, API versions, IPv6, temporary cloud resources, storage, identities, SaaS, webhooks, and CI/CD. Effective searching combines configuration, observational, code, and ownership sources, then verifies status, reachability, and impact prior to action. An inventory stays sustainable only when discovery is tied to the asset lifecycle with owners, evidence, deadlines, and continuous review mechanisms.
