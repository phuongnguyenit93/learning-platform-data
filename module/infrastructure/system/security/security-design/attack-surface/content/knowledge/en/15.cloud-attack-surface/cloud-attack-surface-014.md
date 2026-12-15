# Public Resource Exposure

## Learning Objectives

After this lesson, you will be able to:

- Explain public resource exposure and distinguish Internet-reachable resources from resources permitting anonymous access.
- Inventory cloud resource types prone to exposure including compute, networks, storage, databases, snapshots, container registries, Kubernetes, and serverless.
- Trace access paths from DNS, public IPs, load balancers, gateways, and firewalls down to workloads and data.
- Evaluate combined access permissions across network rules, IAM, resource policies, ACLs, and application configurations.
- Detect unintended public configurations, direct access paths bypassing CDNs/gateways, and cross-account sharing permissions.
- Design guardrails, private-by-default architectures, least privilege, and exception approval workflows.
- Prioritize exposure remediation by reachability, sensitivity, identity permissions, and exploitability.
- Monitor configuration changes, test public exposure, and respond when resources become exposed.

## 1. What is public resource exposure?

**Public resource exposure** is the condition where a cloud resource is accessible from a broader scope than intended, particularly from the Internet or principals outside the organization. Exposure can stem from public network addresses, overly broad firewall rules, public endpoints, resource policies, ACLs, sharing settings, or authentication and authorization flaws.

Distinguish two concepts:

- **Publicly reachable:** a resource has a network path from the Internet or untrusted networks to its endpoint. The resource may still enforce authentication and authorization.
- **Publicly accessible:** data or actions can be accessed by anonymous users or public principals without appropriate controls.

A public website may be intentionally designed to be publicly reachable. An administrative database or bucket holding customer data should generally not be publicly reachable, and certainly never publicly accessible.

Public exposure does not automatically mean an intrusion has occurred. It indicates an access path that must be evaluated by purpose, data, identity, configuration, and layered controls.

### 1.1. Why does exposure arise easily in the cloud?

Cloud platforms allow rapid resource provisioning via consoles, APIs, IaC, and pipelines. A tiny change such as attaching a public IP, opening a port, enabling anonymous access, or editing a bucket policy can alter access scope immediately.

Exposure can also emerge indirectly:

- A new load balancer created with a public listener.
- A security group reused for another workload.
- An object storage bucket enabled for public website hosting.
- A snapshot or machine image shared with an external account.
- A database moved from a private subnet to a subnet with an Internet route.
- A properly configured CDN whose origin remains directly reachable.
- An IAM role or resource policy permitting external-organization principals.

### 1.2. Public exposure is a multi-layer issue

To determine whether a resource is truly exposed, examine concurrently:

1. **Network reachability:** does a network path reach the endpoint?
2. **Service exposure:** which ports, protocols, and applications are listening?
3. **Authentication:** must callers prove their identity?
4. **Authorization:** what is the principal permitted to do on the resource?
5. **Data sensitivity:** what data or functionality does the resource hold?
6. **Operational context:** is the exposure intentional, owned, and monitored?

Inspecting only one layer can lead to wrong conclusions. For instance, a database with a public IP whose firewall permits only one fixed management IP has a different exposure level than a database open to the entire Internet.

## 2. Cloud assets commonly exposed

| Asset category | Examples | Primary risks |
|---|---|---|
| Compute | VMs, instances, public IPs | Exposed management ports or vulnerable services |
| Network | Security groups, firewalls, routes, NAT | Overly broad entry paths or flawed segmentation |
| Load balancing | Public load balancers, ingress | Exposing backends or unneeded routes |
| Object storage | Buckets, containers, blobs | Anonymous data reads/writes |
| Databases | SQL/NoSQL, caches, search clusters | Exposing data, credentials, or management ports |
| Backups and snapshots | Disk snapshots, backup vaults, images | Sensitive data copied outside controlled bounds |
| Containers | Registries, images, orchestration APIs | Publicly accessible images or control planes |
| Kubernetes | API servers, dashboards, ingress | Unauthorized cluster or workload access |
| Serverless | Function URLs, API endpoints, event triggers | Unauthenticated endpoints or overly broad roles |
| Secrets | Secret stores, key management endpoints | Leaked credentials or decryption rights |
| Monitoring/admin | Dashboards, metrics, tracing, consoles | Leaked topology and operational info |

The inventory must include temporary resources, experimental resources, copies, and unowned resources. A stale snapshot can hold production data long after the source workload was deleted.

## 3. Public attack paths and trust boundaries

A resource can be exposed through multiple chained components. Diagram actual paths rather than merely flagging a single attribute like `public_ip=true`.

~~~text
Internet / External principal
            |
            v
      Public DNS / CDN
            |
            v
   Load balancer / API gateway
            |
            v
     Firewall / ingress rule
            |
            v
       Application service
            |
       +----+------+
       |           |
       v           v
   Database    Object storage
       |           |
       +-----+-----+
             |
             v
       Backup / snapshots
~~~

Common trust boundaries include:

- Internet to cloud perimeter.
- CDN or WAF to origin.
- Public subnet to private subnet.
- Ingress gateway to service.
- Workload to managed database/storage.
- One cloud account/project/subscription to another.
- Production to staging or development environments.
- Organization to partners or SaaS providers.

### 3.1. Checking direct access paths too

If a website is meant to be reached exclusively via a CDN/WAF, verify the origin cannot be reached directly from the Internet outside policy. If an application uses an API gateway, verify backend endpoints and load balancers create no bypass paths.

Never treat DNS pointing to a CDN as proof the origin is protected. Attackers can try hitting the origin's public IP or original hostname directly if discovered.

### 3.2. Control plane and data plane

- **Data plane exposure:** endpoints serving application requests, data, or traffic.
- **Control plane exposure:** consoles, management APIs, Kubernetes APIs, database admin endpoints, or infrastructure control interfaces.

The control plane typically holds high privileges and can alter many resources. Protect it with private access, strong authentication, MFA, RBAC, privileged access workflows, and auditing.

## 4. Public IPs, subnets, and routes

### 4.1. Public IP does not mean every port is open

A public IP provides routability to an instance, yet access still depends on routes, firewalls/security groups, network ACLs, host firewalls, and service listeners. Conversely, a resource without a public IP can still be exposed via a load balancer, NAT mapping, proxy, or other public service.

### 4.2. Public subnets and private subnets

Subnet names do not prove access behavior. Inspect route tables, Internet gateways, NAT gateways, firewalls, and workload address configurations.

- A subnet with a route to an Internet gateway can allow public resources to communicate directly if properly addressed and permitted by rules.
- Private subnets typically use NAT or egress proxies for outbound access without receiving direct inbound traffic.
- Routes to peering, VPNs, transit gateways, or private links can open paths from other networks.

### 4.3. Overly broad inbound rules

Rules such as `0.0.0.0/0` or `::/0` open sources to all IPv4 or IPv6 addresses respectively. They may be suitable for public web listeners, yet are generally inappropriate for SSH, RDP, databases, admin ports, or management protocols.

Every rule needs:

- Purpose and service.
- Specific source CIDR or security principal.
- Required ports/protocols.
- Owner and expiration date if it is an exception.
- Logging/monitoring and periodic review.

Do not inspect only IPv4. IPv6 rules can independently open exposure if reviews only scan for `0.0.0.0/0`.

### 4.4. Egress matters too

Overly broad outbound rules can help compromised workloads reach command-and-control servers, download payloads, or reach other internal services. Control egress by use case, DNS, destinations, protocols, and proxies; never treat exposure solely as an inbound problem.

## 5. Load balancers, ingress, and API endpoints

Load balancers and gateways are often intentional public entry points. Precisely define which services, routes, and backends they expose.

### 5.1. Listeners and routes

- Open only necessary ports and protocols.
- Prefer HTTPS and maintained TLS configurations.
- Disable HTTP listeners or redirect to HTTPS per policy.
- Inspect host-based and path-based routing.
- Never let default routes point to admin services or sensitive backends.
- Cap upload sizes, request timeouts, and rates.
- Verify health check endpoints leak no data.

### 5.2. WAF does not replace authentication

WAFs filter certain requests and reduce common exploitation risks. They do not replace authentication, authorization, patching, or backend hardening. Never treat having a WAF as justification to open databases or management endpoints to the Internet.

### 5.3. Origin protection

When using a CDN/WAF, origins should accept traffic solely from approved CDNs/gateways or via appropriate origin authentication mechanisms. Check public IPs, legacy DNS records, secondary load balancers, and debug endpoints to prevent direct-origin bypasses.

### 5.4. API endpoints

Public APIs require appropriate authentication, object/tenant-level authorization, rate limits, schema validation, and monitoring. Internal-only endpoints should sit in private networks or be protected by identity/network policies rather than relying on obscure URLs.

## 6. Object storage and public buckets

Object storage frequently leaks via ACLs, bucket/container policies, public website settings, or cross-account sharing permissions.

### 6.1. Distinguishing public read and public write

- Public read can leak documents, backups, logs, or personal data.
- Public write can permit uploading malicious content, overwriting objects, unauthorized storage, or incurring costs.
- Public list can expose object names, project structures, and metadata.
- Broad write permissions combined with public hosting can turn a bucket into a distributor of spoofed content.

### 6.2. Default controls

- Disable anonymous/public access unless required by a valid use case.
- Enable organization/account/project-level block-public-access or public-access-prevention guardrails where appropriate.
- Prefer private buckets and grant access via specific identities.
- Separate public asset buckets from business data buckets.
- Never store backups, logs, exports, or secrets in public buckets.
- Use time-bounded, narrow-scope signed URLs when temporary sharing is needed.
- Enable versioning, auditing, and deletion protection for critical data.

Provider-specific examples include Amazon S3 Block Public Access, Google Cloud Public Access Prevention, and Azure Storage settings preventing anonymous blob access. Verify exact feature names and scopes against the actual service, account, and deployment version.

### 6.3. Signed URLs

Signed URLs grant time-bounded access. Constrain objects, methods, durations, and permissions; never log full URLs in logs or tickets when queries contain signatures. Never use long-lived signed URLs as a replacement for IAM.

## 7. Databases, caches, and managed services

Databases and caches hold sensitive data, yet are occasionally placed in subnets with public routes or overly permissive firewall rules.

### 7.1. Network controls

- Disable public endpoints unless applications require them.
- Use private endpoints/private service access where appropriate.
- Restrict sources by security group, subnet, or workload identity.
- Never open database ports to the entire Internet.
- Restrict admin consoles and management interfaces.
- Verify host firewalls and network policies alongside cloud firewalls.

### 7.2. Authentication and authorization

Private networks are not sufficient proof of authorization. Databases still require strong authentication, TLS, separate accounts, least privilege, and separation of read/write/admin. Never share one admin credential across all services.

### 7.3. Caches, search, and message brokers

Redis, Memcached, Elasticsearch/OpenSearch, Kafka, and similar brokers can be exposed via public listeners or overly broad policies. Inspect authentication, TLS, network exposure, anonymous access, management ports, and data retention.

### 7.4. Backups and snapshots

Snapshots or backups can hold full system datasets. Control sharing permissions, cross-account copies, encryption keys, retention, and restore roles. Public sharing or sharing with external accounts requires explicit approval and expiration dates.

## 8. Compute, containers, and Kubernetes

### 8.1. Compute instances

Inspect public IPs, inbound rules, host firewalls, service listeners, patch levels, and instance role permissions. Isolate management access via controlled bastions, VPNs, zero-trust access, or session managers; avoid opening SSH/RDP to the entire Internet.

### 8.2. Container registries

Public registries may be intentional for public images, yet internal images must not become public accidentally. Inspect pull/push rights, mutable tags, secrets inside layers, image provenance, and scanning. Never put credentials into image build contexts or layers.

### 8.3. Kubernetes control plane

API servers, dashboards, metrics, and management endpoints require source restrictions and strong identities. Inspect public endpoint settings, authorized networks, RBAC, admission policies, and service account permissions.

### 8.4. Ingress and service types

Services can be exposed via `LoadBalancer`, `NodePort`, ingress, or gateways. Inventory every public path and route to services. Never assume a service is internal merely because its namespace or service name includes `internal`.

### 8.5. Workload identity

Pods or containers not needing cloud permissions should never receive overly broad identities. Separate service accounts, use workload identities, restrict node roles, and control access to metadata endpoints.

## 9. Serverless and managed application endpoints

Serverless functions, API endpoints, event handlers, and managed applications can be exposed directly via public URLs.

Check:

- Do function URLs or HTTP triggers allow anonymous invocation?
- Does the API gateway require authentication?
- Is authorization verified per operation?
- Can event sources be spoofed or emitted from external accounts?
- Do function roles hold permissions beyond need?
- Does CORS allow overly broad origins?
- Are secrets and environment variables protected?
- Are concurrency, timeouts, payload sizes, and rate limits capped?

An endpoint with a hard-to-guess URL is still a public endpoint if it lacks required identities or policies.

## 10. IAM, resource policies, and cross-account sharing

Public exposure can arise from identity permissions or resource policies even when network paths are closed.

### 10.1. Identity policies and resource policies

- Identity policies attach permissions to users, roles, or service accounts.
- Resource policies attach permissions directly to resources like buckets, keys, queues, or secrets.
- ACLs may add a separate sharing layer.
- Organization policies or service control policies set guardrails at higher levels.

Evaluate effective permissions rather than reading a single policy in isolation. A deny policy can block access; a broad allow policy at another layer can open unintended access depending on provider semantics.

### 10.2. Public principals and wildcards

Policies using principal wildcards or overly broad conditions can grant external access. Evaluate actions, resources, conditions, source accounts, organization IDs, networks, and encryption contexts where present.

Never conclude a policy is safe solely because a condition exists; verify the condition genuinely constrains principals and resources as intended.

### 10.3. Cross-account sharing

Sharing snapshots, images, keys, buckets, databases, or services with other accounts requires:

- Verified account IDs and owners.
- Specific resources and actions.
- Expiration dates or revocation conditions.
- Matching encryption key policies.
- Auditing and periodic reviews.
- Procedures when partners or accounts are no longer trusted.

### 10.4. Public access guardrails

Use organization-level policies or equivalent mechanisms to prevent public access outside approved exceptions. Guardrails need owners, scopes, exception processes, and alerts upon modification. Never create an account-wide exception merely to support one public asset bucket.

## 11. DNS, domains, and certificates

Public exposure also depends on DNS and domain configurations.

- Inventory public DNS records, wildcards, and subdomains.
- Remove records pointing to decommissioned resources.
- Check for dangling CNAMEs or aliases vulnerable to subdomain takeover.
- Protect registrars, DNS providers, and zone modification permissions.
- Enable MFA and auditing on domain management accounts.
- Manage certificates, expirations, and hostnames.
- Avoid making staging/admin hostnames public unnecessarily.
- Confirm origin IPs and legacy endpoints are not exposed outside policy.

DNS records do not grant access permissions themselves, yet they can reveal resources or preserve paths to forgotten endpoints.

## 12. Discovering and inventorying public exposure

### 12.1. Inventory sources

Combine:

- Cloud asset inventories and configuration APIs.
- Network routes, public IPs, firewalls/security groups.
- Load balancers, gateways, ingress, and DNS.
- Storage, database, snapshot, and registry policies.
- IAM/resource policies and cross-account sharing.
- Kubernetes services, ingress, and API servers.
- External attack surface discovery from DNS/certificates/public scans.
- IaC, CI/CD, and cloud posture management.

Do not rely on a single source. Cloud inventories can miss stale subdomains or public origins disconnected from resources; external scans cannot see IAM, anonymous policies, or internal data.

### 12.2. Asset records

Every resource should capture:

- Resource ID, account/project/subscription, and region.
- Service type, owner, and environment.
- Public endpoints, IPs, hostnames, and ports.
- Network paths and firewall rules.
- Authentication/authorization modes.
- Data classification and business criticality.
- Resource/IAM policies and shared principals.
- Exposure rationale, exceptions, and expirations.
- Last observed time and evidence sources.

### 12.3. Detecting drift

Compare actual state against baselines or IaC. Alert when:

- New public IPs appear.
- Inbound rules widen.
- Buckets or registries turn public.
- Databases enable public endpoints.
- Resource policies add external principals.
- Snapshots/images are shared.
- New DNS records or certificates appear.
- Kubernetes services switch to `LoadBalancer`.
- API/serverless endpoints switch to anonymous.

### 12.4. Exposure reviews

Reviews should not ask merely "is it public?" but "who can access it, how, to what data, why, and for how long?" Valid exposures require a business owner, technical owner, scope, and review date.

## 13. Risk prioritization and remediation

Not every public endpoint carries identical risk. Prioritize based on exposure, sensitivity, identity, and exploitability.

### 13.1. Evaluation factors

- Reachability from the Internet or untrusted networks.
- Anonymous access vs. mandatory authentication.
- Public, internal, confidential, or regulated data.
- Read, write, execute, admin, or control plane permissions.
- Presence of known vulnerabilities or signs of exploitation.
- Whether endpoints enforce WAF, rate limits, MFA, or network restrictions.
- Whether bypass paths exist via origins, IPv6, DNS, or alternate ports.
- Whether the resource enables lateral movement to other accounts/services.

### 13.2. Reference prioritization matrix

| Exposure | Data/permissions | Reference priority |
|---|---|---|
| Public anonymous write/admin | Sensitive data or control plane | Critical |
| Public anonymous read | PII, backups, secrets, or regulated data | Critical/High |
| Public management port | High-privilege or vulnerable service | High/Critical |
| Public app endpoint with strong auth and patching | Permission-scoped data | Based on sensitivity and controls |
| Approved public static assets | Public content | Lower, still needs integrity/abuse controls |
| Private endpoint with broad cross-account access | Sensitive resources | High depending on principals and network paths |

This matrix is only a starting point. Factor in exploitability, business impact, regulatory scope, and threat intelligence.

### 13.3. Remediation

Common actions:

- Disable public endpoints or public access.
- Move resources to private subnets/private endpoints.
- Narrow CIDRs, ports, protocols, and source identities.
- Fix IAM/resource policies and strip unneeded principals.
- Separate public assets from internal data.
- Protect origins and the management plane.
- Enforce authentication, MFA, TLS, and authorization.
- Rotate credentials if exposure may have leaked them.
- Delete or protect public snapshots, backups, and objects.
- Add guardrails to prevent recurrence.

### 13.4. Exception management

If business requires public exposure, document:

- Resource and endpoint.
- Purpose.
- Data classification.
- Owner and approver.
- Compensating controls.
- Expiration/review date.
- Revocation conditions.
- Evidence and monitoring.

Exceptions should auto-expire or undergo periodic review. Never let open rules persist indefinitely "just in case."

## 14. Logging, monitoring, and incident response

### 14.1. Events to monitor

- Changes to public IPs, routes, firewalls, and security groups.
- Public access settings on buckets/containers/registries.
- Enabling public endpoints on databases, caches, or control planes.
- IAM/resource policies, ACLs, and cross-account sharing.
- Snapshot/image exports or shares.
- DNS, certificate, and gateway route changes.
- Anonymous requests, access denials, and unusual data downloads.
- Spikes in outbound traffic or data egress.
- Changes to organization guardrails or exceptions.
- Drift between IaC and cloud runtime.

### 14.2. Signals requiring alerts

- New resources becoming public outside change windows.
- Buckets holding sensitive data gaining anonymous read.
- Public write or admin actions granted.
- Database ports opened from all sources.
- Origins accessed directly bypassing CDNs.
- External principals accessing resources for the first time.
- Snapshots or images shared with unfamiliar accounts.
- DNS pointing to unowned resources.
- Public exposures persisting past exception expirations.

### 14.3. Responding when resources are exposed

1. Identify resource, account/project, region, owner, and exposure duration.
2. Collect policies, network configs, access logs, audit events, and evidence.
3. Block public access or narrow access paths per emergency procedures.
4. Determine which data, actions, and principals may have accessed it.
5. Rotate/revoke credentials or keys if possibly exposed.
6. Check related snapshots, object copies, CDN caches, and backups.
7. Hunt for persistence or config modifications occurring after exposure started.
8. Notify owners and data protection teams per organizational workflow.
9. Fix IaC/guardrails to prevent recurrence.
10. Verify exposure is closed from both cloud config and external perspectives.

Never merely delete a public rule and end the investigation. Confirm whether data was accessed or copied and inspect alternative access paths.

## 15. Scoped public resource exposure testing

Testing must explicitly define accounts/projects/subscriptions, regions, resources, domains, IPs, environments, and time windows. Scan or access only organization-owned or authorized resources. Never download unnecessary real data to prove exposure.

| Category | Cases to verify | Expected outcome |
|---|---|---|
| Public IPs | Instances with unneeded public IPs | Removed or covered by exceptions |
| Inbound rules | Broadly open SSH/RDP/databases/admin | Only approved management sources allowed |
| IPv6 | Unreviewed `::/0` rules | Policies equivalent to IPv4 enforced |
| Load balancers | Out-of-scope listeners/routes/backends | Only approved endpoints |
| Origin bypass | Direct origin access bypassing CDN/WAF | Blocked or protected by equivalent controls |
| Object storage | Anonymous list/read/write | Blocked absent a valid use case |
| Databases/caches | Public endpoints or management ports | Private or tightly source-restricted |
| Snapshots/images | Shared outside account/organization | Only approved principals |
| Container registries | Public internal images or broad push | Private, role-scoped pull/push |
| Kubernetes | Public API servers/dashboards/ingress | Identity and source-policy controlled |
| Serverless | Anonymous function/API invocation | Auth/authz matching contract |
| IAM/resource policies | Unneeded wildcards or external principals | Least privilege and explicit trust |
| DNS | Dangling records or stale origins | No forgotten endpoints |
| Cross-account | Resources shared to unfamiliar accounts | Revoked or approved |
| Drift | Runtime diverging from IaC/baseline | Alerted and remediated |
| Logging | Anomalous public access/downloads | Audited and alerted |
| Incident response | Disabling public access and re-verifying | Exposure closed, evidence preserved |

### 15.1. Post-change testing

Re-evaluate when:

- Creating new accounts/projects/subscriptions or regions.
- Adding public IPs, load balancers, API gateways, or CDNs.
- Modifying security groups, firewalls, routes, or network ACLs.
- Changing bucket policies, ACLs, or public access prevention.
- Modifying IAM roles, resource policies, or cross-account sharing.
- Adding databases, snapshots, registries, Kubernetes, or serverless endpoints.
- Changing DNS, certificates, origins, or WAFs.
- Changing organization guardrails or IaC modules.

Every finding must link resource ID, endpoint, principal, data classification, policy, evidence, owner, remediation, and re-verification results.

## 16. Example: detecting and handling a public backup bucket

An operations team creates a bucket for recovery backups. During testing, the policy was changed to permit anonymous read, and the bucket holds snapshot exports containing internal data.

### 16.1. Exposure path

- Bucket has a public endpoint.
- Resource policy permits public principals to read objects.
- Backup objects contain production data.
- No approved exception exists.
- Access logs were not reviewed regularly.

### 16.2. Remediation

1. Confirm bucket, account, owner, and data classification.
2. Block public access at the bucket level and enforce account/organization guardrails if appropriate.
3. Inspect ACLs, policies, access points, and other sharing paths.
4. Review access logs and audit events across the exposure window.
5. Determine whether objects were read or downloaded.
6. Check copies, replication, signed URLs, and CDN caches.
7. Rotate credentials if backups contained secrets or tokens.
8. Move backups into private, encrypted buckets with role-scoped access.
9. Fix IaC/pipelines to prevent public policies.
10. Retest anonymous access and retain evidence.

### 16.3. Layered controls

| Layer | Control |
|---|---|
| Organization | Public access guardrail |
| Storage | Private-by-default, bucket policy, and ACL reviews |
| Identity | Dedicated roles for backup writers/readers |
| Network | Private endpoints where appropriate |
| Data | Encryption, classification, and retention |
| Detection | Config drift, access logs, and alerts |
| Operations | Owners, exceptions, incident response, and verification |

## 17. Common mistakes

- **Equating public IP with all services open:** must inspect routes, firewalls, and listeners.
- **Equating no public IP with absolute privacy:** load balancers, proxies, or other services can create public paths.
- **Checking only IPv4:** misses IPv6 rules and endpoints.
- **Trusting hard-to-guess bucket names:** security by obscurity does not replace authorization.
- **Checking only IAM identity policies:** resource policies, ACLs, and organization policies also shape effective permissions.
- **Assuming WAF protects all backends:** origins can be accessed directly.
- **Treating authentication as enough:** authenticated principals can still hold overly broad permissions.
- **Overlooking snapshots and backups:** copies can retain sensitive data longer than source workloads.
- **Overlooking staging and temporary resources:** non-production environments can still hold real data or credentials.
- **Using wildcards for quick fixes:** broad rules expose unintended resources.
- **Lacking owners for exceptions:** public rules persist indefinitely.
- **Relying solely on IaC scans:** runtime drift and manual edits go undetected.
- **Relying solely on external scans:** misses IAM, anonymous policies, and internal data.
- **Closing exposure without investigating:** leaves unknown whether data was accessed or copied.
- **Not checking bypass paths:** alternate hostnames, origin IPs, or secondary gateways may remain open.

## 18. Public resource exposure review checklist

- [ ] All public endpoints, public IPs, DNS, and cloud resources are inventoried.
- [ ] Public reachability is distinguished from anonymous/public data access.
- [ ] Every exposure has a business owner, technical owner, and purpose.
- [ ] Network routes, subnets, security groups, firewalls, and IPv4/IPv6 are reviewed.
- [ ] SSH, RDP, databases, caches, and admin ports are not opened beyond need.
- [ ] Load balancers, ingress, API gateways, and backend routes have clear scopes.
- [ ] CDN/WAF origins have no out-of-policy bypass paths.
- [ ] Object storage, registries, and static hosting have no unapproved public access.
- [ ] Databases, caches, search, and message brokers use private access where appropriate.
- [ ] Snapshots, backups, images, and cross-account shares are controlled.
- [ ] Kubernetes APIs, dashboards, and management endpoints are protected.
- [ ] Serverless/API endpoints enforce proper authentication, authorization, and rate limits.
- [ ] IAM, resource policies, ACLs, and effective permissions are evaluated together.
- [ ] Organization-level public access guardrails are enabled with an exception workflow.
- [ ] DNS, subdomains, certificates, and dangling records are managed.
- [ ] IaC, cloud inventories, and external discovery are reconciled to detect drift.
- [ ] Data classification and business impact are tied to every resource.
- [ ] Public exposure exceptions have owners, approvals, expirations, and review dates.
- [ ] Logs/audits/alerts monitor public access, policy changes, and data egress.
- [ ] Procedures exist to close exposure, investigate, rotate credentials, and re-verify.
- [ ] Testing is executed within approved scope and after changes.

## Conclusion

Public resource exposure occurs when cloud resources become reachable from a scope broader than intended by design. Risk depends not solely on public IPs, but on routes, firewalls, gateways, resource policies, IAM, ACLs, DNS, and alternate access paths. Effective governance requires continuous inventorying, private-by-default architectures, least privilege, organization-level guardrails, time-bounded exceptions, and monitoring actual runtime configurations. Combining cloud control plane inspection with external reachability analysis and data classification allows organizations to catch unintended exposures early, prioritize remediation, and reduce risks of data leakage or resource takeover.
