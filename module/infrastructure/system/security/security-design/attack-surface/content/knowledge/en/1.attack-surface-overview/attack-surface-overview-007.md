# External Attack Surface

## Learning Objectives

After this lesson, you will be able to:

- Explain what the external attack surface is and why it changes continuously.
- Identify assets, entry points, and identities reachable from the Internet.
- Collect, verify, and document assets within authorized scope.
- Link assets with data flows, trust boundaries, and attack paths.
- Prioritize exposure reduction based on exploitability and business impact.
- Establish change tracking processes to detect new assets, orphaned assets, and risky configurations.

## 1. What Is the External Attack Surface?

The **external attack surface** is the collection of an organization's assets, interfaces, services, identities, and trust relationships reachable from the Internet or an untrusted external network. These are places where an external party can initiate interaction with the system, send data, attempt authentication, invoke APIs, or access information.

The attack surface is more than a list of open network ports. A web application, public API, SaaS login page, VPN gateway, legacy DNS record, public source repository, or vendor account with access rights can all create a starting point for an attack path.

The attack surface can be viewed as the intersection of three factors:

1. **Assets and interfaces:** systems, services, endpoints, domains, IP addresses, accounts, and data.
2. **Reachability:** which network location or identity can interact with that asset.
3. **Permissions and impact:** actions a user or service can perform after gaining reachability.

Merely having an Internet address does not automatically create severe risk. Risk rises when an asset has vulnerabilities, weak configurations, inadequate authentication, overly broad permissions, or connections to critical data and systems.

### Distinguishing Key Concepts

| Concept | Meaning | Example |
|---|---|---|
| Attack surface | All points and paths that can be impacted from outside | Websites, APIs, VPNs, identities, cloud services |
| Exposure | The degree to which an asset or feature is presented externally | Admin panel allowing Internet access |
| Vulnerability | A weakness that can be exploited | Library version with security flaws |
| Attack path | A chain of steps and relationships that can lead to access or impact | Public API → service token → data store |
| EASM | Continuous process and capability for managing the external attack surface | Discovering new domains, verifying services, tracking changes |

EASM (External Attack Surface Management) helps organizations maintain an outside-in view of what is exposed. EASM tools can assist discovery and tracking, yet findings still require verification, owner assignment, and business context.

## 2. Components That Commonly Form the External Attack Surface

### 2.1. Domains, DNS, and Digital Certificates

Domains and DNS records are often leads for discovering public services:

- Primary domains, subdomains, and domains for test environments.
- A, AAAA, CNAME, MX, TXT records, and domain validation records.
- Legacy domains, campaign domains, and domains registered independently by project teams.
- TLS certificates issued for domains or servers.
- CNAME records pointing to cloud or SaaS services no longer in use.

Forgotten subdomains may point to decommissioned infrastructure. If the target service allows another party to reclaim the resource, stale DNS configurations can lead to subdomain takeover risks. Therefore, deleting a server is insufficient; check DNS, certificates, redirects, CDNs, and remaining references.

### 2.2. IP Addresses, Ports, and Network Services

Public IPv4/IPv6 addresses can expose services such as:

- HTTP/HTTPS for websites and APIs.
- SSH, RDP, or VPN for remote administrative access.
- SMTP and email services.
- Management ports, monitoring interfaces, or administrative protocols.
- Databases, caches, message brokers, or internal services unintentionally configured as public.

An open port is not automatically synonymous with a vulnerability. Determine the actual service, business purpose, authorized audience, authentication mechanism, and data the service can reach. Administrative services or databases typically require restriction to private networks, VPNs, or allowlisted source lists.

### 2.3. Web Applications and APIs

Public applications and APIs typically have more entry points than a homepage:

- Login, password reset, and account registration pages.
- Legacy API versions or endpoints intended for testing.
- GraphQL, webhooks, callbacks, and integration endpoints.
- Upload, download, report export, or file processing features.
- Admin interfaces and customer support features.
- API documentation, debug pages, status pages, and health check endpoints.

Review access permissions at both the functional level and object level. An API may require login yet still allow one user to read or modify another user's data if authorization checks are incomplete. Leaked tokens or API keys can also turn a seemingly protected endpoint into a high-risk entry point.

### 2.4. Cloud, Containers, and Storage

Cloud resources can be spun up rapidly by many teams, causing public scope to shift over time:

- Virtual machines, public IPs, load balancers, and Kubernetes ingress.
- Object storage or file storage permitting public access.
- Databases and management dashboards with Internet endpoints.
- API gateways, serverless functions, and container registries.
- Cloud admin consoles or improperly accessed metadata endpoints.
- Test resources remaining active after projects conclude.

When inspecting a cloud resource, record network configuration, access policies, service identities, keys, and associated data. A bucket containing no sensitive data today can receive sensitive data tomorrow; exposure settings must align with design and data classification.

### 2.5. Identities, Authentication, and Remote Access

Identities form part of the attack surface because many attacks start by compromising or abusing accounts:

- Employee, customer, and partner login portals.
- VPNs, zero-trust access gateways, and remote access systems.
- Admin accounts, service accounts, and emergency accounts.
- OAuth applications, SSO integrations, API tokens, and access keys.
- Unrevoked vendor or former employee accounts.
- Password reset, account recovery, and MFA re-enrollment workflows.

Evaluate MFA policies, login attempt rate limits, anomalous login detection, account lifecycle, token scopes, and session revocation capabilities. An unmonitored high-privilege account can open paths from a public login point to many other systems.

### 2.6. Email, SaaS, and Third Parties

The attack surface also encompasses services the organization uses without operating directly:

- Email gateways, collaboration portals, and file sharing tools.
- CRMs, customer support systems, analytics tools, and CI/CD platforms.
- Vendor or partner login portals.
- Webhooks, OAuth apps, and data connections between SaaS platforms.
- Contractor systems holding access to organizational environments.

Clearly document who owns accounts, who administers configurations, what data is shared, and which permissions are granted. Vendor contracts do not substitute for checking technical access permissions and integration status.

### 2.7. Source Code, Secrets, and Public Data

Code repositories, software packages, and published files can expose:

- API keys, tokens, passwords, or private certificates.
- Internal service URLs, hostnames, and architectural details.
- Configuration files, database dumps, or test data.
- Builds, container images, and installers containing outdated components.

Discovering a secret in a source repository must trigger secret revocation or rotation procedures. Merely deleting the secret string from a new commit neither erases copies in history nor guarantees the old token is invalidated.

## 3. Building an Asset Map from the External Perspective

The goal of inventorying is to answer: what is the organization exposing, who owns each asset, how is it accessed, and which data or systems could it affect.

### 3.1. Define Scope and Testing Authorization

Before discovery, clearly define:

- In-scope domains, IP ranges, cloud accounts, code organizations, and SaaS tools.
- Assets owned, leased, operated by the organization, or managed by third parties.
- Permitted data sources and authorized inspection techniques.
- Testing schedule, rate limits, points of contact, and stop conditions.
- Sensitive systems or services that active testing could impact.

Never assume an asset is in scope simply because a domain or brand name looks related. Customer, vendor, or other organizations' assets require separate authorization confirmation.

### 3.2. Collect from Multiple Sources

Combine internal data with external observations to reduce blind spots.

| Source | What it can provide | What to note |
|---|---|---|
| CMDB and asset catalogs | Owners, environments, criticality | May miss shadow assets created by teams |
| DNS and domain management systems | Domains, records, and changes | Records may be stale or point to third parties |
| Cloud inventory/APIs | Resources, public endpoints, policies | Requires appropriate read permissions and right accounts |
| Certificate Transparency | Domains that appeared in certificates | Does not prove the service is still active |
| Passive DNS and public datasets | Domain-IP relationships and observation times | Data may be delayed or incomplete |
| Source repositories and CI/CD | Endpoints, configs, images, potentially exposed secrets | Must handle access permissions and secrets properly |
| Controlled external scanning | Responding ports, protocols, and services | Must bound targets, rates, and techniques |
| Service owners | Purpose, data, accountable person | Must verify against technical sources |

No single source produces a complete catalog. Cross-referencing multiple sources uncovers assets missing from CMDBs, decommissioned resources with lingering DNS, or cloud services provisioned out of band.

### 3.3. Passive Discovery and Active Verification

**Passive discovery** gathers information from available sources without actively sending numerous requests to the target. Examples: querying authorized DNS catalogs, public certificates, cloud inventory data, and configuration records.

**Active verification** sends requests to in-scope assets to confirm status, services, or configurations. Examples: checking HTTP responses, TLS certificates, or port scanning against an approved target list.

The following basic read-only commands can be run on in-scope domains:

~~~bash
# Look up DNS records
dig +short A app.example.com
dig +short AAAA app.example.com
dig +short CNAME app.example.com

# Inspect HTTP headers returned by the server
curl -sS -D - -o /dev/null https://app.example.com/

# Inspect TLS certificate details
openssl s_client -connect app.example.com:443 \
  -servername app.example.com </dev/null
~~~

These commands verify certain observable traits; they do not prove a system is secure. Run active checks only on authorized targets. For checks capable of generating load or changing state, establish a separate plan, rate limits, and incident response contacts.

### 3.4. Standardize Asset Records

A useful record should contain minimally:

| Field | Information to record |
|---|---|
| Asset ID | Stable identifier in the catalog |
| Name and type | Domain, IP, web app, API, SaaS, identity, or cloud resource |
| Endpoint | FQDN, URL, IP, port, or resource identifier |
| Owner | Business and technical team or person responsible |
| Environment | Production, staging, development, or sandbox |
| Criticality | Impact if the asset is disrupted or compromised |
| Exposure | Public Internet, source-restricted, via VPN, or via vendor |
| Authentication and permissions | Authentication mechanisms, primary roles, and access rights |
| Data | Types of data the asset stores or processes |
| Relationships | DNS, CDN, API, identity provider, workload, database, vendor |
| Evidence | Discovery source, timestamp, verification result, and confidence |
| Status | Active, retired, unknown, or needs re-verification |

Abbreviated example record:

~~~yaml
asset_id: WEB-024
name: customer-portal
type: web_application
endpoint: https://portal.example.com
owner: customer-platform
environment: production
exposure: public-internet
authentication: sso-and-mfa
data_classification: confidential
criticality: high
relationships:
  - identity-provider
  - customer-api
  - customer-database
evidence:
  source: approved-external-validation
  observed_at: "2026-11-20"
  confidence: high
status: active
~~~

Details in the example are illustrative data. In real systems, never write tokens, passwords, or secret keys directly into asset catalogs. Store references to a controlled secret manager if needed.

### 3.5. Handling Unowned Assets

An asset without an identified owner is a finding requiring action, not a reason to ignore it. Preserve evidence, mark confidence levels, cross-reference DNS/cloud/billing records, and query relevant teams. During verification, apply risk reduction measures commensurate with exposure and potential impact.

Do not arbitrarily shut down a service simply because an owner has not yet been found. Causing downtime could impact customers or business processes. Decommissioning decisions require an accountable owner and an approved change plan.

## 4. From Asset Lists to Attack Paths

An asset catalog shows what exists. An attack path map shows where an entry point can lead.

An attack path often combines multiple elements:

- An entry point reachable from the Internet.
- A vulnerability, weak configuration, or lax authentication workflow.
- Identities, tokens, or accounts holding permissions.
- Trust relationships across applications, services, and environments.
- Data or functionality valuable to the organization.

Conceptual diagram example:

~~~mermaid
flowchart TD
    A[Internet] --> B[Public DNS / CDN]
    B --> C[Customer Portal]
    C --> D[Identity Provider]
    C --> E[Customer API]
    E --> F[Service Identity]
    F --> G[Customer Database]
    H[Vendor SaaS] --> E
    I[Remote Admin Gateway] --> J[Cloud Management Plane]
    J --> F
~~~

The diagram illustrates relationships to inspect, not an assertion that every connection exists in a specific system.

When analyzing an attack path, ask:

1. From the Internet or which external identity can the starting point be reached?
2. Does the system require authentication and authorization checks at every step?
3. If an account or service is compromised, what do its permissions allow?
4. Which data could be read, modified, deleted, or disrupted?
5. Are there network, identity, or approval boundaries blocking further progression?
6. Are logs and alerts sufficient to detect anomalous behavior?

Do not stop at noting "port 443 is open" or "the API requires login." Understand what business function the endpoint serves, which services it calls, which identity it uses, and what data it can touch.

## 5. Risk Assessment and Prioritization

Do not prioritize solely by asset counts or open port counts. A well-designed public service with strong authentication and low-sensitivity data may carry lower risk than an exposed, high-privilege administrative endpoint.

Evaluate along the following dimensions:

| Assessment dimension | Question |
|---|---|
| Reachability | Can anyone on the Internet access it, or are specific prerequisites required? |
| Exploitability | Are there known vulnerabilities, weak configurations, or missing authentication? |
| Privileges and scope | What can the account or service read, modify, or administer? |
| Criticality | Does the asset support critical business processes or services? |
| Data | Does it process personal, financial, secret, or sensitive data? |
| Downstream paths | Does it connect to critical systems, identities, or network zones? |
| Detectability | Are logs, alerts, and response capabilities adequate? |
| Certainty | Does the finding have fresh, accurate, and verified evidence? |

A practical classification scheme:

- **Critical:** administrative interface or sensitive data unexpectedly public; signs of active exploitation; or an entry point that can lead to control over critical systems.
- **High:** public service with a critical vulnerability, weak authentication, or overly broad permissions, with a clear impact path.
- **Medium:** suboptimal configuration or incompletely managed asset without a verified severe impact path.
- **Low / monitor:** incomplete information or limited risk; collect additional evidence and set a review deadline.

Classification must be grounded in evidence and context. CVSS scores, when available, are a technical signal; they do not replace assessing reachability, asset criticality, real-world exploitability, and active controls.

Each finding should include:

- Asset description and exposure conditions.
- Re-verifiable evidence and observation timestamp.
- Potential impact on confidentiality, integrity, or availability.
- Associated attack paths and trust boundaries.
- Owner, priority, remediation action, and due date.
- Post-remediation verification method.

## 6. Reducing the External Attack Surface

Reducing the attack surface means bringing every entry point to its business-required state, limiting permissions, and clarifying management accountability.

### 6.1. Eliminate Unnecessary Exposure

- Remove resources, endpoints, DNS records, and accounts no longer needed.
- Close public management ports; move them to private networks, VPNs, or controlled access gateways.
- Remove or replace subdomains pointing to decommissioned services.
- Delete data and backups from public areas per data retention procedures.
- Revoke unused SaaS apps, OAuth integrations, and tokens.

Before deletion, verify dependencies and owners to avoid outages. After revocation, recheck from the external perspective to confirm the endpoint no longer responds unexpectedly.

### 6.2. Harden Necessary Entry Points

- Enforce HTTPS and proper TLS configurations; manage certificate renewals.
- Enforce MFA for administrative accounts and remote access.
- Enforce authorization checks at both the function and object levels in APIs.
- Apply rate limiting and anti-abuse controls on sensitive endpoints.
- Place WAFs or API gateways appropriate to architecture and operational needs.
- Update operating systems, frameworks, libraries, and container images.
- Disable debug pages, verbose error details, and unnecessary default configurations.
- Manage secrets in a secret manager; rotate when exposure risk arises.
- Separate production from development and staging environments.
- Restrict permissions of service accounts and OAuth apps under least privilege.

Measures like WAFs or CDNs can mitigate certain access patterns and attacks, but do not fix application authorization bugs or overly broad permissions on downstream identities.

### 6.3. Protect Trust Boundaries

- Permit only required network flows between the Internet, application zones, data zones, and management zones.
- Use dedicated workload identities and scope permissions to tasks.
- Verify identity and permissions at every API or service, even when requests originate from internal networks.
- Constrain vendor access to required systems, data, and timeframes.
- Monitor changes to DNS, cloud policies, security groups, firewalls, and IAM permissions.
- Ensure logs can correlate events across ingress gateways, identity providers, applications, and backend services.

### 6.4. Standardize Processes for Exposing Assets to the Internet

Every new asset should have:

1. Business and technical owners.
2. Justification for Internet accessibility.
3. Data classification and criticality level.
4. Authentication, authorization, and network restriction design.
5. Logging, alerting, backup, and recovery requirements.
6. Review date or retirement conditions.
7. Pre-production verification evidence.

This process curbs shadow IT and prevents test assets from outliving their intended purpose.

## 7. Practical Example: A Forgotten Test Subdomain

A development team creates **staging.example.com** to test a new version. After the project ends, the old server is deleted, yet the DNS record still points to an external storage service. The target service is no longer managed by the team. Several test files previously uploaded contain information closely resembling production data.

Handling workflow:

1. **Detection:** DNS inventory source flags the subdomain still exists; verification reveals a CNAME record pointing to an external service.
2. **Ownership verification:** cross-reference domain records, cloud configs, and development teams to confirm organizational ownership.
3. **Assessment:** inspect service status, reachability, data types, and the risk that another party could claim control of the target resource.
4. **Risk reduction:** restrict access or disable the target resource via change management; remove the DNS record after confirming no dependencies remain.
5. **Data and secret handling:** determine what data was stored, execute incident response procedures if data exposure is indicated, and revoke related secrets.
6. **Remediation verification:** recheck DNS and endpoints from the outside, confirming the resource is no longer exposed.
7. **Prevent recurrence:** add subdomain and cloud resource checks to project closeout checklists.

The key takeaway is that a service may be deleted from deployment systems yet still leave traces in DNS, vendors, or identities. Inventorying must track both the lifecycle and relationships of assets.

## 8. Continuous Monitoring and Change Management

The attack surface shifts when organizations release applications, open APIs, create accounts, migrate clouds, purchase SaaS services, or change vendors. Periodic scanning cannot fully capture changes occurring between checks.

Combine:

- **Event-driven:** detecting new DNS entries, new public IPs, cloud policy changes, new certificates, new endpoints, or new OAuth integrations.
- **Scheduled:** reviewing catalogs, verifying unowned assets, and rechecking prior findings.
- **Business-change-driven:** reviewing at product launches, project closeouts, vendor switches, or environment migrations.
- **Risk-driven:** rechecking immediately when critical vulnerabilities or exploitation indicators emerge for technologies in use.

Metrics that can be tracked:

| Metric | Interpretation |
|---|---|
| Asset ownership coverage | Assets with assigned owners / total verified assets |
| Unknown public assets | New assets not yet reconciled with internal catalogs |
| Critical assets unexpectedly exposed | High-impact exposure points requiring action |
| Finding remediation time | Time from confirmation to remediation |
| Orphaned assets | Assets lacking owners or clear operational purpose |
| Finding recurrence rate | Previously closed findings reappearing in subsequent cycles |

Clearly define calculation formulas, data sources, and reporting cadences. Do not game metrics by deleting assets from catalogs or closing findings without verification evidence.

## 9. Scoped Testing of the Attack Surface

An external assessment requires a clear plan and boundaries. Scope documents should specify:

- Organization and assets authorized for testing, including domains, IPs, APIs, and environments.
- Excluded assets or third-party-owned systems.
- Permitted techniques, testing intensity, and rate limits.
- Time windows, time zones, technical points of contact, and incident reporting channels.
- Stop conditions, e.g., signs of system overload or user impact.
- How evidence is stored, how collected data is protected, and retention limits.
- How critical findings are reported and remediation verified.

Start with configuration reviews and minimally invasive verification. Tests that may mutate data, generate load, create accounts, or impact services require explicit approval. Do not test vendor or customer systems without explicit authorization.

## 10. Review Checklist

Use this checklist when evaluating an asset or group of public assets:

- [ ] Asset is within authorized scope and has ownership verification evidence.
- [ ] Business owner and technical owner are assigned.
- [ ] Domain, DNS, IP, ports, and endpoints have been verified.
- [ ] Production, staging, and development environments are separated.
- [ ] Justification for Internet accessibility is documented.
- [ ] Authentication, MFA, and authorization mechanisms match criticality.
- [ ] APIs check permissions at both the function and object levels.
- [ ] Public data, sensitive data, and backups are properly classified.
- [ ] Service accounts, tokens, and third-party integrations have owners and least privilege.
- [ ] Network flows and trust relationships to backend systems are mapped.
- [ ] Logs, alerts, and incident response contacts are identified.
- [ ] Findings have evidence, priority, assignee, and target due date.
- [ ] Post-remediation verification was performed from the external perspective.
- [ ] A schedule or trigger event exists to re-review the asset.

## 11. Common Mistakes

**Checking only IP addresses:** this misses subdomains, SaaS, API gateways, login accounts, cloud endpoints, and assets outside familiar IP ranges.

**Relying completely on CMDBs:** internal catalogs can lag behind reality. Cross-reference with DNS, cloud data, and external observations.

**Treating every open port as a vulnerability:** understand the service, purpose, authentication, permissions, and data before drawing conclusions.

**Scanning only once:** new assets can appear right after an inspection. Monitor changes and verify periodically.

**Failing to assign owners:** findings without accountable individuals often go unresolved.

**Closing findings immediately after config edits:** re-verify externally and check dependencies to confirm exposure is genuinely resolved.

**Overlooking identities and vendors:** accounts, tokens, and SaaS integrations can create major entry points even without public servers directly operated by the organization.

## 12. Conclusion

The external attack surface is the sum of what an organization exposes to the outside world, including technical assets, application interfaces, identities, data, and vendor relationships. Effective management requires combining multi-source inventories, authorized verification, asset ownership, data flow and attack path mapping, and prioritization by real-world impact.

Work does not end when an endpoint is closed. Organizations must verify results, monitor changes, and embed exposure management requirements into service development, operations, and retirement lifecycles.

## Key Terms to Remember

- **External attack surface:** entry points and relationships reachable from external networks.
- **EASM:** managing the external attack surface through continuous discovery, verification, assessment, and monitoring.
- **Asset inventory:** catalog of assets with owners, status, criticality, and evidence.
- **Exposure:** the state in which an asset or feature is open to a specific audience or network.
- **Attack path:** a chain of entry points, permissions, and relationships that can lead to security impact.
- **Trust boundary:** a boundary where the system must re-verify identity, permissions, or crossing data.
- **Orphaned asset:** an existing asset without an owner or clear operational purpose.
- **Shadow IT:** systems or services used outside formal management processes.
