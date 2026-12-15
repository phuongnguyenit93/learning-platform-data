# Discovering Assets Within Authorized Scope

> Chapter: Hands-on Practice  
> Assignment: Discovering Assets Within Authorized Scope

## Practice Objectives

After this hands-on practice, learners can:

- Read and translate an authorization document into a testable discovery scope.
- Identify assets authorized for testing, excluded assets, time windows, and technical limits.
- Collect asset data from internal sources, public sources, and controlled active checks.
- Detect relevant domains, IP addresses, services, endpoints, cloud resources, technical identities, and third-party components.
- Distinguish verified assets, candidate/speculative assets, third-party-managed assets, and out-of-scope assets.
- Record evidence, data sources, timestamps, operators, and confidence levels.
- Halt operations upon encountering signs of scope creep, service impact, or lack of authorization.
- Hand over a traceable asset list for building the attack surface register.

## 1. Context and Requirements

A security team is tasked with discovering the assets of an order management system prior to an attack surface assessment. The system comprises a website, a mobile application API, several internal services, cloud resources, and an email delivery provider.

The team needs to answer the following questions:

1. Which assets belong to the system and who is responsible for them?
2. Which entry points are reachable from the Internet or from the internal network?
3. Which services are running and what purposes do they serve?
4. Which assets are managed by vendors or other business units?
5. What evidence confirms that an asset actually exists and is in scope?
6. Are there any assets with unknown owners or signs of unintended exposure?
7. What boundaries must be respected during the discovery process?

The goal of this practice is to produce an auditable discovery record. The output is not a disconnected list of domains or IP addresses. Every finding must be tied to the authorized scope, data source, evidence, and disposition decision.

## 2. Defining Scope Before Discovery

Asset discovery can generate network traffic, DNS queries, HTTP requests, or state changes if performed improperly. Therefore, practitioners must verify authorization and limits before running any active checks.

A minimal authorization request should specify:

| Component | Details to Confirm |
|---|---|
| Approving authority | Person or unit authorized to approve the activity |
| Executing entity | Team, contractor, or individual assigned to the task |
| Objective | Reason for discovery and questions to answer |
| In-scope assets | Domains, IPs, CIDRs, cloud accounts, applications, APIs, or environments |
| Excluded assets | Sensitive production systems, customer tenants, vendors, or unauthorized assets |
| Methodology | Passive sources, DNS queries, HTTP checks, port scans, or inventory APIs |
| Timeframe | Start date, end date, and permitted time windows |
| Load limits | Rate limits, concurrent connections, timeouts, and retries |
| Prohibited actions | Vulnerability exploitation, brute-forcing, data modification, denial of service, or accessing user data |
| Emergency contact | Person who can request a halt or handle incidents |
| Evidence storage | Storage location, retention period, and authorized access groups |

Do not treat the fact that an asset is associated with the company as sufficient proof of authorization to test it. Ownership, administrative control, and testing authorization are three distinct concepts. A domain may be owned by the company yet point to a third-party service; an IP address may be shared; a cloud account may contain multiple environments with different owners.

### 2.1. Sample Approved Scope

Hypothetical example used in this exercise:

| Attribute | Illustrative Value |
|---|---|
| Engagement ID | AS-2026-017 |
| System | OrderHub |
| Authorized domain | orderhub.example.com |
| Authorized subdomains | api.orderhub.example.com, admin.orderhub.example.com |
| Authorized IP range | 192.0.2.16/28 |
| Environment | Staging |
| Cloud account | Staging account with ID recorded in internal documentation |
| Time window | 09:00–17:00 business days |
| Active methods | DNS, rate-limited HTTP HEAD/GET, port checks per approved list |
| Maximum rate | 2 requests per second per host |
| Not permitted | Exploitation, password-guessing login attempts, downloading customer data, testing other tenants |
| Stop contact | On-call service owner |

The domains and addresses in the example are used for documentation illustration. In real practice, replace them only with approved targets and double-check spelling, network ranges, accounts, environments, and expiration dates.

### 2.2. Translating Scope into Allowlists and Denylists

Create two independent lists:

- Allowlist: approved targets, methods, and timeframes.
- Denylist: targets that must not be touched, even if discovered during the discovery process.

The allowlist should contain specific identifiers. For example, record exact hostnames, CIDRs, or cloud accounts rather than using vague phrases like "all company systems."

The denylist must be enforced throughout the workflow. If DNS results show a hostname pointing to an IP in a vendor range or an out-of-scope system, do not automatically expand testing. Record the relationship and request owner confirmation.

### 2.3. Checking Stop Conditions

Halt operations and notify the point of contact if any of the following occur:

- Unable to determine whether an asset falls within the approved scope.
- An IP address, tenant, or hostname belonging to a customer or vendor is encountered.
- A service responds abnormally slowly, generates widespread errors, or triggers overload alerts.
- A system prompts for authentication using unissued credentials.
- A check risks writing, deleting, or altering data.
- The owner, operations team, or approving authority requests a halt.
- The authorization window has expired or the environment has changed.
- Unexpected sensitive data is discovered.

Record the stop timestamp, target, running method, observed indicators, and who was notified.

## 3. Planning the Discovery

Divide activities into phases to reduce risk and improve traceability.

| Phase | Activities | Output |
|---|---|---|
| 1. Authorization verification | Review scope, allowlist, denylist, time window | Scope record |
| 2. Internal collection | CMDB, internal DNS, cloud inventory, CI/CD, API gateway | Initial asset list |
| 3. Passive discovery | Certificate inventory, public docs, existing DNS data | Candidate assets |
| 4. Lightweight verification | DNS lookup, limited HTTP HEAD/GET, read-only metadata | Verification evidence |
| 5. Approved active discovery | Port or endpoint checks within limits | Services and entry points |
| 6. Reconciliation | Compare sources, deduplicate records, verify owners | Classified list |
| 7. Handover | Record source, confidence, status, and open questions | Attack surface register |

It is unnecessary to run every method against every target. Choose checks appropriate to the questions, scope, and risk. If the CMDB or cloud inventory already confirms an asset, do not generate additional traffic merely to re-prove an established fact.

## 4. Collecting Assets from Internal Sources

Internal sources typically provide better context than public data. Start with sources that include owners and update histories.

### 4.1. CMDB and Infrastructure Inventory

Look for the following fields:

- Asset name and unique identifier.
- Asset type: application, server, database, load balancer, container cluster, storage, or network.
- Environment: development, test, staging, production.
- Technical owner and business owner.
- Lifecycle status: active, planned, retired, or unknown.
- Network address, hostname, region, and cloud account.
- Dependencies and services using the asset.
- Last updated date and data source.

Check freshness. A stale record does not prove the asset still exists. Record the sync date and consult the owner when data is inconsistent.

### 4.2. Internal DNS and Domain Management

Sources may include:

- Organization-managed DNS zones.
- Domain registrars and renewal records.
- DNS providers and record configurations.
- Reverse proxies, load balancers, and ingress controllers.
- CDN, WAF, and API gateway configurations.
- Lists of certificates issued for the system.

Cross-check A, AAAA, CNAME, MX, TXT, and NS records where appropriate. A CNAME record pointing to a SaaS platform may indicate a third-party dependency; a TXT record may indicate a service verification mechanism. Do not infer testing authorization solely from the existence of a record.

### 4.3. Cloud Inventory

Use read-only APIs or management consoles to collect:

- Accounts, subscriptions, projects, and regions.
- Virtual machines, network interfaces, and public IPs.
- Load balancers, gateways, firewalls, and security groups.
- Container clusters, ingresses, and services.
- Object storage, databases, and managed services.
- Serverless functions, API management, and queues.
- Identities, service accounts, roles, and trust relationships.
- Snapshots, images, and artifact registries.

Every resource should include cloud resource ID, account/project, region, owner tag, environment, and query timestamp. Note that ephemeral resources may disappear quickly; preserve timestamped inventory snapshots.

Example read-only listing commands in an authorized AWS account:

~~~bash
aws sts get-caller-identity
aws ec2 describe-instances --region ap-southeast-1
aws elbv2 describe-load-balancers --region ap-southeast-1
aws s3api list-buckets
~~~

Run only within the accounts specified in scope. Verify identity and account before querying. Listing commands do not replace formal approval; possessing IAM read permissions does not imply the practitioner is authorized to assess every resource.

### 4.4. Kubernetes and Container Platforms

Collect inventory using appropriate read-only permissions:

- Clusters, namespaces, and nodes.
- Deployments, StatefulSets, DaemonSets, and Jobs.
- Services, Ingresses, Gateways, and NetworkPolicies.
- Image registries, image digests, and owners.
- Service accounts and RBAC permissions.
- Secret references and ConfigMap metadata; do not dump secret contents.
- Public load balancers or exposed endpoints.

Example:

~~~bash
kubectl config current-context
kubectl get namespaces
kubectl get services,ingress -A
kubectl get deployments -A
~~~

Before running, confirm the context points to the correct cluster and approved staging environment. Do not use secret-reading commands to extract credential values. If verifying the existence of a secret is necessary, record only metadata and escalate verification to an authorized owner.

### 4.5. APIs and Applications

Gather inventory from:

- API gateways and developer portals.
- OpenAPI/Swagger specifications.
- GraphQL schema registries.
- Service meshes and ingress routes.
- Mobile application configurations.
- Released frontend bundles.
- CI/CD deployment manifests.
- Lists of webhooks, callbacks, and integrations.

Record endpoints by method and route template. Do not store tokens, personal data, or real request bodies in the register. Endpoints may require authentication; record only the authentication level per documentation or permitted observed evidence.

## 5. Passive Discovery

Passive discovery collects pre-existing data without actively sending probing requests directly to the target. This method is useful for building a candidate list with low impact.

Sources may include:

- Certificate inventories and Certificate Transparency.
- Domain registries and DNS history legitimately used by the organization.
- Architecture documentation, deployment diagrams, and change records.
- Internal repositories, configuration files, and pipeline artifacts the practitioner is authorized to read.
- Cloud asset inventories and CMDBs.
- App store listings or public product documentation.
- Approved vendor and integration records.

### 5.1. Certificate Inventory

Certificates may contain SANs (Subject Alternative Names), helping uncover related hostnames. However:

- Certificates may contain legacy hostnames.
- A wildcard certificate does not prove every subdomain is active.
- Certificates may be issued for third-party systems.
- A hostname appearing in a certificate is not automatically in testing scope.

Record the certificate fingerprint, issuer, subject, SANs, validity period, source, and observation timestamp. Then reconcile against the domain inventory and owners.

### 5.2. Historical DNS and Hostname Data

Hostnames appearing in historical data may have been decommissioned or transferred to another owner. Do not access or actively probe such hostnames before verifying current ownership and status.

Classification:

- Current: confirmed by authoritative current sources.
- Historical: appears only in legacy data.
- Candidate: shows signs of relevance but unverified.
- Out of scope: confirmed outside authorized boundaries.
- Unknown: insufficient evidence to decide.

### 5.3. Repositories and Pipelines

Search for references to hostnames, endpoints, IPs, cloud resource IDs, and service names in repositories the team is authorized to read. Prioritize metadata, manifests, and sample configurations.

If a secret is discovered in a repository:

1. Do not copy the secret into the report.
2. Record the file, logical location, and secret type.
3. Restrict access to the evidence.
4. Notify the owner per secret handling procedures.
5. Do not attempt to use the credential.
6. Request a revocation or rotation review.

## 6. DNS Verification and Domain Relationships

Verify only hostnames on the allowlist or confirmed by the owner.

Example:

~~~bash
dig orderhub.example.com A
dig orderhub.example.com AAAA
dig api.orderhub.example.com CNAME
dig admin.orderhub.example.com A
~~~

Record:

- Query name and query type.
- Resolver used.
- Answer, TTL, and response code.
- Query timestamp.
- Whether the result is consistent with internal sources.

DNS can vary over time, geographic location, or resolver. A single DNS response does not prove an endpoint is always available. If NXDOMAIN or a timeout is returned, check the configuration and timestamp before concluding the asset has been retired.

### 6.1. Following CNAME Chains

A CNAME may indicate a CDN, SaaS, cloud load balancer, or hosting platform. Record source and target relationships:

| Hostname | Record | Target | Interpretation | Decision |
|---|---|---|---|---|
| api.orderhub.example.com | CNAME | api-gw.vendor.example | Indicates use of a third-party API gateway | Verify contract and authorization |
| admin.orderhub.example.com | A | 192.0.2.20 | IP is within the approved illustrative range | Can verify further |
| old.orderhub.example.com | NXDOMAIN | — | Did not resolve at query time | Mark historical/unknown |

Do not probe vendor targets if the target is out of scope. Record the organization-managed hostname and the DNS relationship to the vendor.

## 7. HTTP and Entry Point Verification

After confirming the hostname and method are permitted, use lightweight requests to confirm the service.

Example:

~~~bash
curl --head --max-time 5 https://orderhub.example.com/
curl --head --max-time 5 https://api.orderhub.example.com/health
~~~

Items to record:

- Scheme and hostname.
- Port and path checked.
- HTTP status code.
- Routing or security-related headers.
- Redirect chain, if any.
- Response time and timeouts.
- TLS certificate and verified hostname.
- Execution timestamp and source.

Do not send exploit payloads, attempt authentication bypasses, or invoke state-changing endpoints. The `/health` endpoint may only be used if confirmed safe and in scope. If an endpoint returns sensitive data, stop deeper access and notify the owner.

### 7.1. Redirects and New Hostnames

A redirect may send the client to another hostname. Before proceeding, verify whether the destination hostname is on the allowlist. If not:

- Stop following the redirect.
- Record the source URL, destination hostname, and status code.
- Mark the target as candidate or third-party.
- Request scope confirmation before testing the target.

Do not use automatic redirect-following options until all destinations are allowlisted.

### 7.2. TLS and Certificates

TLS can be verified using a browser or approved tools. When using OpenSSL, connect only to authorized hosts/ports:

~~~bash
openssl s_client -connect orderhub.example.com:443 -servername orderhub.example.com
~~~

Record the protocol, certificate subject, issuer, SANs, expiration date, and verification errors. Do not conclude a service is secure merely because the TLS handshake succeeded.

## 8. Controlled Port and Service Checks

Active port scanning may only be performed when explicitly permitted by the authorization document. Scope must define IP/CIDR, port range, rate, timeframe, and environment.

Illustrative lab example:

~~~bash
nmap -sT -sV -T2 --top-ports 20 --max-retries 1 --host-timeout 30s 192.0.2.20
~~~

This command is an example for an approved test host. Do not run it against real IPs simply because they appeared in DNS or logs.

Before scanning:

1. Verify the IP is on the allowlist.
2. Confirm environment and owner.
3. Confirm scan window.
4. Configure approved rate and retry limits.
5. Notify the operations team if required by procedure.
6. Prepare stop conditions and contacts.
7. Test against a small target first if permitted.

When recording results, distinguish:

- Open: a service responds on the port.
- Closed: host responds but the port rejects connections.
- Filtered: insufficient data to determine due to a firewall or network filtering.
- Unknown: tool could not obtain reliable results.

Banners or service names may be inaccurate, spoofed, or reflect an intermediate proxy. Record the tool, version, parameters, timestamp, and result limitations.

### 8.1. Impact Control

Stop scanning if you observe:

- Unusual spikes in timeouts or service errors.
- Alerts from monitoring systems or operations teams.
- Target resolves or shifts to an out-of-scope IP.
- System begins prompting for unexpected authentication.
- Signs of impact on users or data.
- Command exceeds approved runtime or rate limits.

Do not increase scan speed or expand port ranges to "probe a bit more" when results are unclear. Ask the owner to evaluate first.

## 9. Discovering Cloud Assets and Public Surface

Cloud resources can introduce attack surface via public IPs, load balancers, object storage, API gateways, serverless endpoints, and identity trusts.

### 9.1. Checking Public Exposure via Inventory

Use read-only configuration data to determine:

- Which resources have attached public IPs.
- Load balancer listeners and hostnames.
- Security groups or firewall rules permitting ingress.
- Storage policies that allow potential public access.
- Database endpoints and network exposure.
- API gateway routes and authentication modes.
- Serverless function URLs or triggers.
- Kubernetes ingresses and Services of type LoadBalancer.

A rule allowing `0.0.0.0/0` does not automatically prove a resource is exploitable. Record the configuration, port, protocol, source, owner, and context. Do not modify rules during this exercise.

### 9.2. Distinguishing Public Endpoints from Public Data

A public endpoint only means a network path is reachable from the Internet. It does not prove internal data is public.

Public storage policies must also be distinguished from data actually being readable. Do not attempt to download sensitive data. Use policy metadata, access analyzers, or owner-provided evidence to assess exposure. If data appears unexpectedly public, record minimal details and report immediately per procedure.

### 9.3. Ephemeral Resources

Autoscaling, serverless, containers, and temporary environments can continuously create and delete resources. Record:

- Resource ID and observation timestamp.
- Parent workload or deployment.
- Owner/environment tags.
- Region/account/project.
- Relationship to hostnames or endpoints.
- Inventory source and sync timestamp.

Do not treat a resource disappearing on a subsequent query as proof the initial finding was wrong. It may reflect an ephemeral lifecycle; retain history and correlate with deployment events.

## 10. Discovering Identities and Technical Accounts

Identities are also assets within the attack surface. Collect metadata at the necessary level:

- Users, groups, roles, and service accounts.
- Workload identities and managed identities.
- OAuth/OIDC clients and application registrations.
- SAML service providers and identity providers.
- API key inventory by ID or owner, without extracting secret values.
- Federation trusts and external principals.
- Administrative permissions and break-glass accounts per approved records.

Do not attempt logins, password changes, token generation, or credential validation by using them. Record source, owner, purpose, environment, and review date. For unowned or expired accounts, create a finding for the IAM team to handle.

## 11. Discovering Integrations and Third-Party Assets

Systems often depend on:

- Payment gateways.
- Email/SMS providers.
- Identity providers.
- CDN/WAF providers.
- Analytics and crash reporting.
- Support platforms.
- File storage or document processing.
- Webhooks and partner APIs.

Record the vendor name, function, exchanged data, target hostname, internal owner, contract or approval record, and dependency criticality.

Do not scan vendor infrastructure. If a contract permits testing a specific endpoint, store separate approval evidence and restrict testing strictly to that endpoint. Authorization to test the organization's systems does not automatically extend to vendor networks or accounts.

## 12. Normalizing and Deduplicating Findings

Multiple sources may describe the same asset using different hostnames, IPs, cloud resource IDs, or service names.

Deduplication rules:

1. Prioritize immutable identifiers: cloud resource ID, asset ID, or certificate fingerprint.
2. Use lowercase normalized hostnames and strip trailing DNS dots.
3. Keep IPs as timestamped attributes, as IPs can change or be shared.
4. Record CNAMEs and DNS relationships rather than merging two hostnames into a single asset.
5. Record endpoints by scheme, host, port, method, and route template.
6. Do not merge production and staging assets solely because they share an image or hostname pattern.
7. Retain all evidence sources; do not delete history when updating a record.

If uncertain whether two findings represent the same asset, create two records linked by a **possibly_same_as** relationship and request owner verification.

## 13. Classifying Finding Confidence

Assign confidence levels based on evidence, not intuition.

| Level | Criteria | Example |
|---|---|---|
| Confirmed | Current authoritative source or authorized verification clearly confirms | Cloud resource ID appears in inventory under the correct account |
| High confidence | Two consistent independent sources; owner or config confirms relationship | Current DNS and CMDB both point to the service |
| Medium confidence | One reliable source, lacking owner or status confirmation | Certificate SAN contains a related hostname |
| Low confidence | Historical data, speculative names, or unverified indicators | Hostname in outdated documentation |
| Rejected | Evidence shows asset is out of scope or data is erroneous | IP confirmed to belong to a vendor account |

Document the rationale for each level. Do not assign **Confirmed** solely because a tool returned a banner. Do not assign **Rejected** solely because a single query failed.

## 14. Discovery Log Template

Each activity should have a log entry:

| Field | Description |
|---|---|
| Activity ID | Unique identifier of the activity |
| Engagement ID | Engagement or authorization code |
| Operator | Person executing the activity |
| Start/end time | Start and end timestamps with timezone |
| Source | Internal source or tool |
| Target | Asset checked |
| Scope decision | In scope, out of scope, or pending |
| Method | Passive, DNS, HTTP, cloud API, or port check |
| Parameters | Parameters and limits used |
| Result | Summary result |
| Evidence reference | Path or ID of the evidence |
| Impact observed | Observed impact, if any |
| Stop condition | Whether a stop condition was triggered |
| Reviewer | Person reviewing the results |

Do not store access tokens, passwords, private keys, or customer data in the log. If evidence contains sensitive information, store it in a restricted-access repository and record only the reference in the register.

## 15. Output Asset Record Template

Example of a verified asset record:

~~~yaml
asset_id: ASSET-ORDERHUB-API-001
name: OrderHub Public API
asset_type: api
environment: staging
owner: team-order-platform
scope:
  engagement_id: AS-2026-017
  decision: in_scope
identifiers:
  hostname: api.orderhub.example.com
  port: 443
  protocol: HTTPS
exposure:
  network: internet
  authentication: documented
discovery:
  method:
    - internal_api_gateway_inventory
    - authorized_dns_lookup
  first_seen: "2026-11-20T09:15:00+07:00"
  last_verified: "2026-11-20T09:18:00+07:00"
confidence: confirmed
evidence:
  - EVD-AS-017-001
  - EVD-AS-017-002
status: active
notes: "Only verify health endpoint approved by owner."
~~~

This is an illustrative structure. Adjust fields to match the organization's schema. Do not include secret values, user data, or sensitive PII in the record.

## 16. End-to-End Practice Scenario

### 16.1. Scenario Brief

You are assigned to discover the OrderHub staging environment. Authorization permits:

- Hostname `orderhub.example.com`.
- Hostname `api.orderhub.example.com`.
- Hostname `admin.orderhub.example.com`.
- Network range `192.0.2.16/28`.
- Staging cloud account identified in the ticket.
- DNS lookups, limited HTTP HEAD/GET, and port checks per approved list.
- Maximum rate of 2 requests/second/host.
- No exploitation, no login attempts, and no access to customer data.

Initial findings:

| Finding | Source | Information |
|---|---|---|
| F-01 | CMDB | `orderhub.example.com`, owner `team-web` |
| F-02 | DNS | `api.orderhub.example.com` CNAME to vendor API gateway |
| F-03 | Cloud inventory | Public IP `192.0.2.20` attached to staging load balancer |
| F-04 | Certificate inventory | `admin.orderhub.example.com` present in SAN |
| F-05 | Internal repository | Route `/internal/reports` found in manifest |
| F-06 | Deployment logs | Service `order-worker` in staging cluster |
| F-07 | Legacy docs | `old-admin.orderhub.example.com` appeared from last year |

### 16.2. Analysis of Each Finding

**F-01 — Main Website**

CMDB confirms owner and environment. Verify the hostname is on the allowlist, then run DNS and rate-limited HTTP HEAD verification. Record status code, redirects, and certificate. If it redirects to another hostname, check the allowlist before proceeding.

**F-02 — Vendor API Gateway**

Record the organization-managed hostname and the vendor CNAME target. Do not scan vendor IPs. Contact the owner to confirm which endpoints are authorized for testing. In the register, mark the third-party dependency relationship and set the target's scope status to pending or out of scope.

**F-03 — Load Balancer**

The IP falls within the approved range and cloud inventory confirms a staging resource. Inspect listeners and security groups in read-only mode. If approval permits port checks, check only the ports specified in the plan. Do not attempt to modify rules.

**F-04 — Admin Hostname**

Certificate SAN provides evidence the hostname was once associated with a certificate. Verify current DNS and CMDB/owner before performing HTTP checks. Until confirmed, keep status as candidate.

**F-05 — Internal Route**

An internal manifest indicates the route may be configured. That does not prove the route is deployed or reachable. Reconcile against the API gateway, deployment, and owner. Do not invoke the route without authorization.

**F-06 — Worker Service**

Deployment logs indicate a service in the staging cluster. Use read-only Kubernetes inventory to verify namespace, deployment, service, and image digest. Do not read secret values or access out-of-scope nodes.

**F-07 — Legacy Hostname**

Legacy documentation only creates a candidate. Do not access the hostname. Ask the owner whether the domain still belongs to the organization, has been retired, or was transferred. Without confirmation, mark as historical and close discovery activity on this hostname.

### 16.3. Expected Deliverables

The handover should clearly distinguish:

- Verified assets authorized for testing.
- Verified assets where only relationships are recorded.
- Assets requiring owner confirmation.
- Out-of-scope assets.
- Historical or retired assets.
- Third-party assets.

Do not transition all findings to active status. Every record needs evidence and a scope decision.

## 17. Handling Unexpected Findings

If a service or asset not on the allowlist is discovered:

1. Stop all active checks against that asset.
2. Record the discovery source and relationship to approved targets.
3. Do not attempt logins, port scans, or content access.
4. Mark **scope_decision: pending**.
5. Contact the owner or approving authority.
6. Proceed only with written scope confirmation.

If sensitive data or an endpoint that could expose data is discovered, do not download additional data to prove it. Record minimal evidence, protect the information, and report per incident procedures.

## 18. Protecting Evidence and Data

Discovery evidence may contain internal hostnames, IPs, topology, account names, and configuration details. Protect evidence as security documentation:

- Use approved repositories.
- Restrict access on a need-to-know engagement basis.
- Record hashes or artifact identifiers when integrity verification is needed.
- Preserve timestamps and timezones.
- Do not send raw files over unapproved channels.
- Redact tokens, passwords, private keys, and personal data.
- Follow retention policies.
- Log who accesses and modifies evidence.

Example generating SHA-256 for an authorized saved result file:

~~~powershell
Get-FileHash -LiteralPath '.\evidence\dns-results.txt' -Algorithm SHA256
~~~

A hash helps verify whether a file has changed; it does not prove the data source is accurate or the collector was authorized. Maintain both chain of custody and metadata.

## 19. Assessing Discovery Quality

Before handover, verify:

- Every asset has a stable identifier or a documented reason why not.
- Every finding has a source and timestamp.
- Scope decisions are grounded in the allowlist or approval.
- Owners are identified or marked unknown.
- Environment and exposure are recorded separately.
- Third-party assets are linked without expanding testing scope.
- Evidence contains no secrets or unnecessary data.
- Candidate and historical items are not marked active.
- DNS, cloud, and endpoint relationships are represented.
- Limitations and data gaps are clearly documented.

### 19.1. Useful Metrics

Consider tracking:

| Metric | Meaning |
|---|---|
| Percentage of assets with owners | Measures accountability |
| Percentage of assets with evidence sources | Measures traceability |
| Percentage of verified assets | Measures inventory completeness |
| Number of unverified candidates | Indicates follow-up backlog |
| Number of assets with unknown scope | Indicates governance risk |
| Average record age | Measures freshness |
| Percentage of third-party assets with internal owners | Measures dependency management |
| Number of activities halted by safety conditions | Helps improve planning and scoping |

Do not use the number of hostnames found as the sole success metric. Quality discovery must be accurate, scoped, and verifiable.

## 20. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Scanning before reading scope | May touch unauthorized assets | Verify allowlist, denylist, and timeframe |
| Assuming company-owned domains are authorized for testing | May impact vendors or other tenants | Verify explicit testing authorization |
| Treating certificate SANs as active hostnames | Inventory contains false candidates | Verify DNS and owner |
| Scanning entire IP blocks after finding one IP | Scope creep | Use only approved CIDRs |
| Following redirects to out-of-scope domains | Testing third-party assets | Stop redirect and request confirmation |
| Using cloud tags as sole owner source | Tags may be stale or wrong | Cross-check CMDB and owner |
| Reading secrets to verify accounts | Creates credential exposure risk | Record metadata only and notify owner |
| Storing tokens in reports | Creates another secret storage location | Redact and protect evidence |
| Merging staging with production | Loses context and misjudges exposure | Separate by environment |
| Treating timeouts as retired assets | Unfounded conclusions | Check multiple sources and timestamps |
| Omitting tool parameters | Cannot reproduce results | Save version, command, and limits |
| Lacking stop conditions | Increases risk of service impact | Define stop conditions before running |

## 21. Practice Checklist

### Before Discovery

- [ ] Written authorization and approving authority obtained.
- [ ] Targets, environments, and timeframe confirmed.
- [ ] Specific allowlist and denylist established.
- [ ] Permitted methods confirmed.
- [ ] Rate limits, timeouts, and retries confirmed.
- [ ] Operations contact and stop conditions in place.
- [ ] Evidence repository confirmed.

### During Discovery

- [ ] Start with internal and passive sources.
- [ ] Verify DNS, HTTP, and cloud metadata within scope.
- [ ] Perform port scans only when explicitly approved.
- [ ] Do not use credentials or access customer data.
- [ ] Do not test out-of-scope third-party targets.
- [ ] Record timestamps, sources, parameters, and results.
- [ ] Stop upon signs of impact or scope violation.

### At Handover

- [ ] Deduplicate findings using grounded identifiers.
- [ ] Classify confirmed, candidate, historical, unknown, and out of scope.
- [ ] Record owner, environment, exposure, and confidence.
- [ ] Attach evidence references to each asset.
- [ ] Document limitations and unresolved questions.
- [ ] Keep secrets and personal data out of the register.
- [ ] Transfer verified list to the attack surface register.

## 22. Self-Directed Exercises

### Exercise 1: Reading and Decomposing Scope

Use the OrderHub scenario in Section 16. Create an allowlist and denylist. Clearly state targets, environment, timeframe, methods, and stop conditions.

**Deliverable:** A scope table including approver, hostnames, CIDRs, accounts, methods, and limits.

### Exercise 2: Building a Candidate Inventory

From F-01 to F-07, create candidate records. For each record, specify source, asset type, environment, owner, scope decision, and confidence.

**Deliverable:** An inventory table with at least seven rows, distinguishing verified assets from candidates.

### Exercise 3: Selecting Verification Checks

Choose one hostname on the allowlist and propose a DNS lookup and HTTP HEAD check. Choose one IP in the approved CIDR and explain the conditions required to run a port check. Describe how to stop when redirected to a vendor domain.

**Deliverable:** A verification plan including commands, targets, limits, and expected evidence. Do not run commands against real systems without actual authorization.

### Exercise 4: Reconciling Cloud and Kubernetes

Produce a list of staging resources from read-only cloud inventory and Kubernetes inventory. Identify public endpoints, owners, namespaces, resource IDs, and image digests.

**Deliverable:** A relationship table linking hostname, load balancer, service, workload, and owner. Do not dump secret values.

### Exercise 5: Handing Over Out-of-Scope Findings

Assume `api.orderhub.example.com` points to a vendor gateway. Write a handover note explaining why the hostname is recorded, why the target has not been tested, and what confirmation is required to proceed.

**Deliverable:** A scope decision with status `pending`, evidence, and required approver.

### Completion Criteria

Learners complete the exercise when they can demonstrate that every check is backed by authorization; correctly distinguish in-scope and out-of-scope assets; collect assets from at least three source categories; preserve timestamped evidence; classify confidence; handle third-party relationships properly; and hand over a traceable inventory.

## 23. Self-Check Questions

1. Why does owning a domain not automatically grant authorization to test every IP the domain points to?
2. What kind of evidence does a certificate SAN provide, and what are its limitations?
3. What should be done when a redirect leads to a hostname outside the allowlist?
4. When may a port scan be performed?
5. Why should account/project be stored alongside cloud resource IDs?
6. How do you distinguish a confirmed asset from a candidate asset?
7. Why should secret values not be read during inventory collection?
8. When an unexpectedly public endpoint is discovered, what minimal evidence should be preserved?
9. Why is preserving timestamps important for DNS and IP records?
10. Which conditions require halting discovery activities?

## Glossary

- **Asset discovery:** The activity of finding and verifying assets belonging to a system.
- **Allowlist:** List of permitted targets and methods.
- **Denylist:** List of excluded targets.
- **Passive discovery:** Collecting available data without actively probing targets directly.
- **Active discovery:** Sending controlled queries or traffic to verify assets.
- **Certificate Transparency:** Public mechanism for logging issued TLS certificates.
- **SAN:** Subject Alternative Name, a field containing hostnames or other identifiers in a certificate.
- **CNAME:** DNS record creating an alias pointing to another hostname.
- **Cloud resource ID:** Resource identifier within a cloud provider.
- **Ephemeral asset:** Short-lived or frequently changing asset.
- **Scope:** Boundaries of authorized targets and activities.
- **Evidence:** Data supporting confirmation of a finding.
- **Confidence:** Level of certainty of a conclusion based on evidence.
- **Third-party asset:** Asset managed by a vendor or another external party.
- **Attack surface register:** Structured catalog of assets, entry points, exposure, owners, and relationships supporting attack surface management.

Asset discovery is only valuable when every finding can be traced back to its source and approved scope. Clearly documenting what is verified, what remains questionable, and what is out of scope helps the security team build a trustworthy inventory, protect systems during data collection, and provide accurate inputs for prioritizing attack surface reduction.
