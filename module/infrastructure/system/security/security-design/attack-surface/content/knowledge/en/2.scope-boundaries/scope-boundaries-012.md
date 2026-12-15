# Out-of-scope assets

## Learning objectives

After this lesson, you will be able to:

- Explain what constitutes an out-of-scope asset in a security assessment activity.
- Distinguish in-scope, out-of-scope, conditional, and unverified assets.
- Define boundaries based on ownership, control authority, technical boundaries, identities, data, and testing methods.
- Document exclusion rationale, approvers, expiration dates, and residual risks.
- Handle discoveries of out-of-scope assets or unclear boundaries safely.
- Maintain an up-to-date scope list throughout the attack surface assessment lifecycle.

## 1. What is an out-of-scope asset?

An **out-of-scope asset** is an asset not permitted for inclusion in a specific security assessment activity according to the authorization document and scope definition for that engagement.

An asset may relate to the organization, appear under an organizational domain, sit on the same infrastructure, or connect to the system under assessment while still remaining outside permitted scope. Seeing an asset on the Internet does not automatically grant permission to test it.

Examples:

- A domain belonging to a SaaS vendor linked from the organization's website.
- A shared cloud provider IP address where multiple customers operate workloads.
- A customer system connecting to the organization's API.
- A production environment excluded from a test cycle because it could impact live services.
- A subsidiary domain not yet included in the authorization document.
- A contractor-managed device, even if that device connects to the corporate network.

Scope is a boundary of authority and operations. It must be defined prior to testing, articulated clearly enough for operators to follow, and updated upon approved changes.

### Distinguishing scope statuses

| Status | Meaning | Handling |
|---|---|---|
| In scope | Asset and testing methods are authorized | Execute within approved limits |
| Out of scope | Asset or activity is explicitly excluded | Do not perform active testing |
| Conditional | Permitted only under specific conditions | Comply with timing, source, method, or impact conditions |
| Unverified | Insufficient evidence of ownership or testing authority | Pause active interaction and request verification |

An out-of-scope asset does not mean the asset is safe, unimportant, or risk-free. This status solely indicates that the current assessment lacks authority to test that asset. Risks may need to be escalated to the owner or coordinator to handle through a separately authorized process.

## 2. Why must out-of-scope assets be defined?

### 2.1. Protecting ownership rights and legal accountability

Internet systems frequently interconnect multiple organizations. A website may rely on CDNs, hosting platforms, payment gateways, or third-party identity services. A single IP address may serve multiple customers. Seeing a vendor's domain in configuration does not mean the organization holds rights to scan or attempt exploitation against that infrastructure.

Clearly defining scope helps testers understand who holds authority to permit, who is accountable, and what supplemental approvals are needed before interacting.

### 2.2. Avoiding disruption to services and data

A system may be serving customers, processing payments, holding sensitive data, or supporting continuous operations. Activities such as high-intensity scanning, load testing, sending malformed inputs, or altering state can cause outages.

Excluding or constraining an asset can serve as an operational risk control. That decision must state the rationale and alternative measures so the owner can still manage risk.

### 2.3. Keeping assessment results accurate

Accidentally including third-party assets in reports can misattribute vulnerabilities, owners, or impact severity. Excluding assets without recording rationale can give the false impression that the entire environment was assessed.

Clear scope helps readers understand what results cover, where blind spots remain, and which parts require a separate assessment activity.

### 2.4. Preventing unintended scope creep

During discovery, one asset can lead to many others via DNS, redirects, APIs, identities, or cloud connections. Without boundary rules, testers might continue interacting with unapproved systems.

Each expansion step must be checked against the scope list and authorization document. Never infer testing permission from technical connectivity.

## 3. Common reasons assets fall out of scope

### 3.1. Third-party assets

SaaS services, CDNs, email platforms, payment gateways, DDoS mitigation services, and vendor systems can appear in an organization's architecture. Rights to use a service do not equate to rights to test the vendor's infrastructure.

In these cases, assessments typically focus on tenant configuration, accounts, access permissions, and integrations under organizational control. Testing shared infrastructure requires separate authorization from the party with authority.

### 3.2. Shared assets or multi-tenant environments

An IP address, cluster, storage host, or cloud platform may serve multiple organizations. Scanning or testing at the infrastructure layer risks touching other customers' data and services.

Distinguish logical resources belonging to the organization's tenant from physical infrastructure or shared service layers. Scope should specify which resources are tested and which layers are the provider's responsibility.

### 3.3. Customer, partner, or affiliate assets

Systems may exchange data or share network links with the organization while belonging under another legal entity's control. This commonly occurs in managed service models, on-premises customer deployments, joint ventures, or subsidiaries.

Verify the owning legal entity, authorized approver, and authorization scope. Agreement from one engineering team does not necessarily substitute for approval from the asset owner.

### 3.4. Critical or sensitive systems

A production system, industrial control system, payment platform, or emergency service may be excluded from certain testing techniques due to operational risk. However, exclusions must be stated precisely: entire asset, specific endpoints, specific techniques, or only a specific time window.

Passive configuration reviews, architecture reviews, or owner-assisted verification may still proceed if those activities are authorized.

### 3.5. Assets with unverified ownership

Newly discovered subdomains, IPs, or endpoints may not yet be reconciled against the asset catalog. They could belong to an internal team, vendor, customer, or unrelated organization.

Until verification finishes, retain unverified status. Do not rely on names, logos, certificates, or IP geolocation as sole proof of ownership and testing authority.

### 3.6. Time and method restrictions

An asset may be in scope as a target while specific activities remain prohibited or limited. For example, checking HTTPS configuration may be allowed while load testing is prohibited; assessing a staging API within specific hours may be allowed while creating or deleting records is prohibited.

Thus, scope is not just a list of hostnames and IPs. It also encompasses permitted methods, identities, data, timing, and impact levels.

## 4. Defining scope boundaries across layers

### 4.1. Organizational and legal entity boundaries

Explicitly record the authorizing organization or legal entity, asset-owning unit, subsidiaries, partners, and relevant vendors. Brand names or corporate group names are insufficient to prove every member entity falls under one authorization.

### 4.2. Domain and DNS boundaries

Specify root domains, subdomains, wildcards, CNAME records, and relevant external domains. Never assume all subdomains belong in scope merely because they sit beneath a root domain.

For example, scope might permit testing `portal.example.com` and `api.example.com` while excluding `mail.example.com` because that service is vendor-operated. `vendor-example.net` may appear in a redirect chain yet still belong to a vendor.

### 4.3. Network and infrastructure boundaries

For IPs and networks, record exact address ranges, environments, cloud accounts, projects, subscriptions, VPCs/VNets, clusters, or permitted logical resources. Do not expand from one permitted IP to neighboring network ranges.

For shared infrastructure, distinguish tenant resource layers from provider-controlled layers. If boundaries cannot be separated reliably, obtain confirmation from the owner or provider prior to testing.

### 4.4. Application and API boundaries

Application scope must specify base URLs, API versions, endpoints, environments, and permitted functions. A public API may call partner services or customer systems; permission to test the API does not automatically extend to downstream systems.

Distinguish testing public UIs, internal APIs, webhooks, callbacks, administrative endpoints, and data-processing functions. Each category may carry different owners or testing conditions.

### 4.5. Identity and access boundaries

Specify test accounts, tenant identifiers, roles, user groups, and permitted privileges. Never unilaterally use employee, customer, or vendor accounts without permission.

If testing requires elevated accounts, state what purpose those privileges serve, for what duration, and who can revoke them. Tokens and secrets used in testing must follow secure handling procedures.

### 4.6. Data boundaries

Identify types of data permitted to be viewed or used: mock data, test data, anonymized data, or production data. Specify data types prohibited from access, download, modification, or retention.

If unexpected sensitive data is encountered, stop the relevant operation, make no further copies, and report via agreed channels. Retain only minimum necessary evidence per engagement data-handling rules.

### 4.7. Method and schedule boundaries

Scope documents must state allowed techniques, prohibited techniques, automation levels, rate limits, test windows, and stop conditions. An in-scope asset does not imply every method is permitted.

For example, DNS and TLS verification may be allowed while password guessing is banned; light scanning may be allowed while load testing or state-altering exploitation is prohibited.

## 5. Process for identifying and confirming out-of-scope assets

A practical workflow can follow these steps:

1. **Define assessment objective:** state the security question to answer, systems, and environments involved.
2. **Confirm authorization authority:** identify the person or legal entity empowered to approve the activity.
3. **Gather initial asset list:** use CMDB, DNS, cloud inventories, architecture diagrams, and owner input.
4. **Reconcile ownership and control:** determine whether assets belong to the organization, the organization's tenant, or third parties.
5. **Classify scope:** mark in scope, out of scope, conditional, or unverified.
6. **Record rationale and conditions:** document exclusion reasons, restricted activities, operational risks, and alternative measures.
7. **Confirm with stakeholders:** system owners, security teams, legal, vendor management, or coordinators.
8. **Publish versioned list:** store effective date, approver, expiration, and change handling channel.
9. **Enforce technical controls:** configure allowlists and denylists, restrict targets, and verify before running tools.
10. **Review during execution:** update upon discovering new assets, architectural shifts, or scope expansion requests.

Scope must be concrete enough that two independent operators arrive at the exact same decision on whether an asset or action is permitted.

## 6. Managing the out-of-scope asset list

The exclusion list should form part of the scope record, structured and auditable.

| Field | Content |
|---|---|
| Asset ID | Unique identifier of the asset |
| Asset | Domain, IP, application, tenant, or service |
| Owner | Accountable legal entity, team, or vendor |
| Scope status | Out of scope, conditional, or unverified |
| Rationale | Technical, business, contractual, or operational basis |
| Excluded activities | Scanning, authentication, exploitation, data access, or configuration changes |
| Change conditions | Required authorization document or confirmation |
| Approver | Authorized person approving the decision |
| Effective date | Start timestamp of enforcement |
| Review/expiration date | Timestamp when re-evaluation is due |
| Alternative measures | Configuration review, owner verification, or separate assessment |
| Evidence | Confirmation source and document version |

Illustrative example record:

~~~yaml
asset_id: EXT-014
asset: payments.vendor-example.net
asset_type: external_service
owner: payment-provider
scope_status: out_of_scope
reason: "Vendor-operated infrastructure; no testing authorization"
excluded_activities:
  - infrastructure_scanning
  - vulnerability_exploitation
  - load_testing
alternative_review:
  - tenant_configuration_review
  - integration_permission_review
approval:
  approver: vendor-management-owner
  effective_date: "2026-11-20"
  review_date: "2027-02-20"
evidence:
  - vendor_service_inventory
  - assessment_scope_v2
~~~

The example above illustrates data structure only. In real records, approver names, dates, and documents must come from organizational workflows. Never use an example record as authorization evidence.

### Exclusion rationale must be concrete

Reasons like "not in scope" or "sensitive" are too vague to support decisions. Explicitly state which asset is excluded, who owns it, which actions are prohibited, and under what conditions it may be revisited.

If the reason is operational risk, specify which systems could be impacted and what alternative assessment applies. If the reason is third-party ownership, identify who holds authority to grant supplemental permission.

## 7. Handling discoveries of out-of-scope assets

During attack surface discovery, domains, IPs, or endpoints absent from the list may surface. Safe handling steps are:

1. **Halt active interaction:** stop scanning, login attempts, exploitation, data downloads, or state modifications.
2. **Record minimally:** capture essential observations such as asset name, discovery source, timestamp, and initial relationship.
3. **Mark unverified:** do not conclude the asset belongs to the organization or testing scope.
4. **Notify coordinator:** send the discovery to the assessment point of contact or scope owner through agreed channels.
5. **Verify authority and ownership:** let authorized personnel cross-check catalogs, contracts, and architecture.
6. **Request scope change if needed:** resume only after approval and scope documentation update.
7. **Preserve decision trail:** record approver, timestamp, conditions, and new scope version.

If indicators suggest severe risk, report via agreed urgent escalation channels. Reporting does not grant permission to execute further testing steps against that asset.

### Do not expand scope along technical links

Situations frequently leading to unintended scope creep:

- A website redirects to a third-party domain.
- A CNAME record points to a shared cloud platform.
- An API returns URLs pointing to another service.
- A TLS certificate lists multiple domain names.
- An IP address belongs to a CDN or vendor block.
- An account can see another tenant or workspace.

These links are clues for verifying architecture and ownership. They are not permission to continue testing into related assets.

## 8. Enforcing scope in tools and testing workflows

Scope must be reflected in operational tool configurations, not just written documents.

### 8.1. Allowlists and denylists

- **Allowlist** explicitly specifies targets permitted inside tools.
- **Denylist** explicitly specifies excluded targets or ranges.

For higher-risk activities, configure both layers and inspect how tools handle redirects, hostnames resolving to new IPs, wildcards, and shared addresses. Never assume a tool understands legal boundaries or ownership.

### 8.2. Pre-execution checks

Before each test run, confirm:

- Target list matches the active scope version.
- Domains and IPs are classified, including dynamically resolved addresses.
- Excluded assets do not appear in run lists.
- Methods, rates, and schedules match approvals.
- Accounts and tokens match the intended tenant, role, and purpose.
- Coordinators and emergency stop contacts are available.

### 8.3. Controlling tools that follow links automatically

Crawlers, scanners, and API test tools can follow redirects, fetch linked resources, or discover new endpoints. Restrict hostname scope, disable automatic external link following when unauthorized, and inspect target lists after each discovery pass.

Never use automated discovery output as sole grounds to expand scope. Every new target must be verified and approved before active interaction.

### 8.4. Halting and handling incidents

Assessment workflows need clear stop conditions, such as:

- Discovering a target lies outside scope.
- Signs of accessing wrong data or tenant.
- Service responding anomalously or risking outage.
- Owner requesting a pause.
- Scope, authorization, or test conditions expiring.

Upon halting, record timestamp, target, last operation, and notified personnel. Resume only after root cause is resolved and an authorized party confirms.

## 9. Managing changes and exceptions

Scope can change when organizations add domains, migrate clouds, switch vendors, acquire companies, launch APIs, or retire services. Every change affecting testing authority must be versioned.

A request to expand or narrow scope should state:

- Assets or activities requiring change.
- Rationale and assessment objective.
- Owners and authorized approvers.
- Operational, data, and third-party risks.
- New methods, schedule, and limits.
- Effective date and expiration date.
- Updates to allowlists, denylists, and test plans.

Do not let informal email threads or technical discoveries replace organizational authorization documents.

Exceptions should carry expiration dates and accountable owners. Upon expiration, automatically revert status to pending review or revoke corresponding testing authority until validly renewed.

## 10. Reporting coverage and blind spots

Final reports must present assessment boundaries transparently:

- Total in-scope assets by category.
- Number of out-of-scope assets and exclusion rationales.
- Number of conditional or unverified assets.
- Executed methods and restricted methods.
- Environment, timeframe, and scope version used.
- Observations relating to out-of-scope assets gathered passively or via owner disclosures.
- Residual risks and recommended follow-up assessments.

Do not count out-of-scope assets as tested assets. Nor conclude an asset is secure merely because it did not appear in findings. Reports must clearly distinguish "no findings," "not tested," and "insufficient evidence."

Useful metrics:

| Metric | Meaning |
|---|---|
| Classified asset ratio | Completeness of scope status determination |
| Unverified asset count | Volume needing ownership or testing authority clarification |
| Active exception count | Restrictions currently in force |
| Overdue exception reviews | Exclusion or restriction decisions not re-evaluated on time |
| Out-of-scope target detections | Divergence between catalog and observed environment |
| Change request turnaround | Responsiveness in updating scope as architecture shifts |

Interpret metrics in context. Rising out-of-scope asset counts may reflect better inventorying or architectural shifts rather than worsening security posture.

## 11. Practical example: organizational API calling an external payment service

A security team is authorized to assess the organization's customer portal and APIs. While mapping data flows, the team observes the API sending requests to a payment vendor domain absent from the scope list.

Handling steps:

1. The team records the hostname, outbound endpoint, and observation timestamp from logs or architecture docs they are authorized to read.
2. The team marks the vendor domain as unverified or out of scope under the active document.
3. The team does not scan the domain, attempt logins, send test payloads, or assess vendor infrastructure.
4. The coordinator confirms the domain belongs to the payment vendor and checks contracts and testing terms.
5. Within existing scope, the team continues evaluating how the organization's application authenticates requests, manages API keys, restricts permissions, and validates responses from the vendor, provided those activities are permitted.
6. If direct testing of the external service is needed, the organization requests separate authorization from the vendor and updates scope.
7. The report clearly records the reviewed integration layer, the untested vendor infrastructure, and residual risks.

This example shows how an integration boundary can be assessed from the side controlled by the organization without crossing testing-authority boundaries.

## 12. Scope confirmation checklist

Before starting and upon any change in an assessment activity, verify:

- [ ] Clear objective, authorizing entity, and approver exist.
- [ ] In-scope asset list uses concrete identifiers and versioning.
- [ ] Out-of-scope assets carry rationale, owner, and review conditions.
- [ ] Conditional assets clearly record method, schedule, or privilege limits.
- [ ] Unverified assets are held pending confirmation.
- [ ] Domains, IPs, cloud tenants, applications, APIs, and identities are classified separately.
- [ ] Customer, vendor, and shared infrastructure assets are handled under proper authority.
- [ ] Permitted data and excluded data are specified.
- [ ] Allowlists, denylists, and tool configs match the scope document.
- [ ] Redirects, dynamic DNS, and auto-discovery mechanisms do not expand targets unintentionally.
- [ ] Contacts and stop conditions exist when encountering out-of-scope targets.
- [ ] Change requests carry approvals and are recorded in a new version.
- [ ] Reports distinguish tested, excluded, and unverified assets.
- [ ] Exceptions have expiration dates and are reviewed on schedule.

## 13. Common mistakes

**Assuming all assets sharing a brand name are in scope:** brands may be used across multiple legal entities, partners, or vendors. Verify ownership and authorization.

**Treating DNS discovery as permission:** DNS, certificates, and public records are discovery sources only. They do not prove testing authority.

**Listing hostnames without listing methods:** an asset may be authorized for config review while prohibited from load testing or exploitation. Record operational limits as well.

**Using denylists instead of clear scope:** denylists can miss new targets or fail on redirects and shared IPs. Prefer well-bounded allowlists verified alongside denylists.

**Failing to update when architecture changes:** new assets, new vendors, or environment migrations can render old scope inaccurate.

**Merging unverified assets into permitted lists:** this turns uncertainty into unsubstantiated testing permission.

**Reporting out-of-scope assets as assessed:** this distorts coverage metrics and misleads readers regarding assurance levels.

## 14. Conclusion

Out-of-scope assets are an essential part of attack surface management because they define authority limits and impact boundaries for assessment activities. Boundaries must be established across legal entities, ownership, infrastructure, applications, identities, data, methods, and schedules.

A sound process documents exclusion rationale, approvers, expirations, alternative measures, and handling when new assets appear. When scope shifts, asset lists, tool configurations, and reports must stay synchronized. This ensures assessments focus on authorized assets, protect connected systems, and truthfully reflect what was examined.

## Key terms to remember

- **Out-of-scope asset:** an asset not permitted for testing in the current assessment activity.
- **Scope boundary:** boundary defining permitted assets, methods, identities, data, and schedule.
- **Authorization:** valid permission granted by an empowered authority.
- **Allowlist:** list of targets permitted to enter testing activities.
- **Denylist:** list of excluded targets or activities.
- **Conditional scope:** scope permitted only when specific conditions are met.
- **Shared infrastructure:** infrastructure shared across multiple tenants or organizations.
- **Scope change:** approved, versioned modification to scope.
