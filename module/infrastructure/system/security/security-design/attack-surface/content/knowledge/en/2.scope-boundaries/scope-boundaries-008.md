# Third-party boundary

A modern system rarely operates in isolation. An application may use a vendor login service, send emails through a SaaS platform, store files in the cloud, accept payments via a partner API, pull libraries from package registries, and deploy via an external CI/CD service. Each such connection creates a boundary between the organization and another party. That boundary can move data, identities, code, or operational control outside the organization's direct span of control.

In module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, the third-party boundary is part of the attack surface that must be inventoried and governed. The goal is to determine whom the organization trusts, what it trusts them with, which data and permissions cross the connection, which components lie outside direct administrative control, and how an external incident can impact internal systems. This clarifies hardening scope, authorized testing scope, and change tracking.

## 1. What is a third-party boundary?

A **third party** is an organization, vendor, partner, or service outside the organization operating the system under review. A third party may supply products, infrastructure, software, personnel, data, or integration capabilities.

A **third-party boundary** is the point or zone where data, identities, requests, code, configurations, or operational responsibilities cross between the organization's system and a third party. The boundary may manifest through APIs, network connections, federated accounts, SaaS tenants, package registries, deployment pipelines, service contracts, or support workflows.

This boundary does not necessarily align with network boundaries. A SaaS service may be accessed over HTTPS yet receive OAuth permissions to read mail, files, or employee profiles. A support vendor may not connect directly to the network yet hold remote administrative accounts. A software library may be pulled at build time and subsequently run with application privileges in production. All three cases create dependencies and impact paths into the system.

Terms to distinguish:

| Concept | Meaning in attack surface management |
|---|---|
| Third party | External entity directly providing or operating a service used by the organization |
| Fourth party | Vendor or dependency relied upon by the third party to deliver service to the organization |
| Integration | Technical mechanism or process connecting two parties, such as API, SSO, webhook, VPN, or file sync |
| Trust boundary | Point where data, identities, or permissions cross between two domains with differing trust levels |
| Scope of responsibility | Activities, components, and controls each party is responsible for executing |

Do not treat signing a contract or using a well-known vendor as proof that every connected component is secure. Risk depends on shared data, granted permissions, connectivity level, actual configuration, operational practices, and incident response capabilities.

## 2. Common types of third-party boundaries

When mapping, look for both vendors visible in architecture diagrams and dependencies appearing in development, operations, and support workflows.

| Dependency type | Boundary examples | Risks to evaluate |
|---|---|---|
| Cloud infrastructure and hosting | Cloud accounts, tenants, storage regions, managed databases, CDN | Resource sharing configs, admin privileges, data residency, reachability, and reliance on vendor control planes |
| SaaS and business services | CRM, ticketing systems, email, analytics, document storage | OAuth permissions, synced data, admin accounts, cross-tenant links, and data retention |
| Identity and authentication | Identity providers, SSO, MFA, identity verification services | Login capabilities, group/role mapping, account lifecycles, tokens, and recovery flows |
| APIs and data partners | Payment gateways, shipping, lookups, data exchange | Mutual authentication, API permissions, data validation, event replay, rate limits, and availability |
| Software and supply chain | Libraries, package registries, container images, build tools, plugins | Malicious code or compromised components, uncontrolled dependencies, unverified artifact provenance |
| Operations and support | Managed admin contractors, monitoring services, remote support, operations centers | Privileged accounts, contractor devices, standing access, support sessions, and untraceable actions |
| Devices and physical links | IoT devices, on-premises partner systems, site-to-site links | Flat bridged networks, firmware, default credentials, patch management, and physical access |
| Data and content | Data providers, external AI models, file-processing services | Sensitive data exfiltration/exposure, untrusted input data, retention duration, and data reuse rights |

A single vendor may appear across multiple categories. For example, a cloud platform hosts data while also providing IAM, logging, key management, and pipelines. Record each specific relationship and permission rather than merely storing the vendor name in a generic list.

## 3. Defining scope and trust levels

Do not evaluate a vendor with a single blanket label like "trusted." Trust must be tied to a specific purpose, dataset, permission set, and connection. A service may be permitted to receive an email address to send notifications without needing permission to read entire mailboxes or access administrative systems.

### 3.1. Defining the boundary of each relationship

For each vendor or partner, identify:

- Which service is used, in which environment, and for what business purpose.
- Which components belong to the organization and which are operated by the vendor.
- Who initiates the connection, in what direction, and whether it persists continuously.
- Which data is sent, received, stored, or processed; whether it is sensitive or subject to residency rules.
- Which identities, tokens, API keys, or certificates are exchanged or used.
- What permissions the vendor holds and what permissions the organization grants to the integration.
- Which fourth parties the vendor relies on that could affect the service.
- Who handles configuration, patching, monitoring, backups, investigation, and incident notification.

Scope must also cover non-production environments if those environments contain real data, secrets, internal links, or deployment paths to production. A test tenant can become a significant entry point if it shares identities, keys, or pipelines with production.

### 3.2. Classifying data and permissions

Assess data and permissions separately. One integration may process low-sensitivity data yet hold permissions to call administrative operations; another integration may hold read access to sensitive data without ability to alter the system.

| Aspect | Verification questions |
|---|---|
| Inbound/outbound data sent | Which data types does the organization send to the vendor? Are any fields unnecessary? |
| Returned data | Does the service return data, events, or only status? Could it contain user-controlled content? |
| Access permissions | To what extent can the integration read, write, delete, administer, or create identities? |
| Credentials | Do tokens expire? Can audience, scope, caller origin, and environment be restricted? |
| Integrity | How are origin, signatures, versions, and integrity of data or artifacts verified? |
| Retention and deletion | How long is data retained, how are backups handled, and how is deletion confirmed? |
| Traceability | Are logs sufficient to identify who accessed what, performed which action, and when? |

Apply least privilege: share only necessary data and grant only permissions needed for the defined purpose. Broad or standing permissions require justification, an approver, expiration, and monitoring controls.

### 3.3. Distinguishing responsibilities of both parties

A vendor operating a service does not mean they are responsible for every configuration and usage pattern. For each component, clarify who is accountable for:

- Protecting physical infrastructure and platform layers.
- Configuring tenants, networking, permissions, and sharing policies.
- Managing accounts, MFA, tokens, and keys.
- Protecting data in transit, in processing, and at rest.
- Updating software, libraries, images, and devices.
- Collecting logs, alerting, and investigating anomalous activity.
- Backups, recovery, incident notification, and response support.

Reconcile the responsibility matrix against contracts, service documentation, and deployed configurations. If an activity lacks a clear responsible party, that is a gap requiring resolution.

## 4. Mapping connections and impact paths

A vendor catalog only answers "who are we using?". A boundary map must also answer "how do we connect?", "what crosses over?", and "how far can an external incident spread?".

For each relationship, describe:

1. **Source and destination:** which system, tenant, account, or service initiates and receives the connection.
2. **Channel:** API, HTTPS, webhook, VPN, SSO, file sync, package, or support action.
3. **Identity:** users, service accounts, workload identities, tokens, or certificates used.
4. **Data:** data types and transmission direction.
5. **Permissions:** actions the receiving party can execute.
6. **Boundary:** where data or permissions cross from one domain to another.
7. **Controls:** authentication, authorization, encryption, integrity verification, logging, and impact limits.
8. **Owner:** accountable team and contacts for changes or incidents.

The following conceptual diagram illustrates an ordering service using multiple vendors:

```mermaid
flowchart LR
    U["User"] --> APP["Order application"]
    APP -->|"API, order data"| PAY["Payment provider"]
    APP -->|"Shipping address"| SHIP["Shipping partner"]
    APP -->|"Notification email"| MAIL["SaaS email service"]
    IDP["Identity provider"] -->|"Identity and authentication"| APP
    CI["CI/CD service"] -->|"Artifacts and deployment"| APP
    PAY -->|"Status webhook"| APP
    classDef org fill:#eaf2ff,stroke:#4776b8,color:#16365c
    classDef vendor fill:#fff4e5,stroke:#b7791f,color:#553300
    class U,APP org
    class PAY,SHIP,MAIL,IDP,CI vendor
```

In actual implementation, every arrow needs its corresponding owner, protocol, data, identity, permissions, and controls. Do not assume a connection only transmits data one way: webhooks, callbacks, or two-way sync can create additional entry paths.

### Example: webhook from a payment provider

The application sends a request to create a transaction at the payment gateway. Later, the provider calls a webhook to report completion. Boundaries lie on both the outbound request and the inbound callback.

Questions to verify include:

- How does the application verify the target service's certificate or identity?
- Which signature or appropriate mechanism authenticates the webhook?
- Does the application check timestamp, transaction ID, and uniqueness to curb replay or duplicate processing?
- Is callback payload structure validated and reconciled against the created transaction?
- Can the webhook only update payment status, or does it hold rights to perform other actions?
- How are secrets used to verify webhooks stored, rotated, and revoked?
- Do logs retain enough details to investigate without exposing payment data or secrets?

If callbacks run with broad permissions, external data can impact more components than the payment function. Narrowing handler permissions, constraining data, and isolating processing flows limits impact if the boundary is abused.

## 5. Assessing risk and prioritizing controls

The criticality of a boundary depends on reachability, data, permissions, connectivity level, and ability to detect or contain. Use the following factors to assess:

| Factor | Indicators to watch |
|---|---|
| Exposure | Public connections, Internet-facing webhooks, cross-org VPNs, or remote support portals |
| Data sensitivity | Shared personal data, trade secrets, credentials, or financial data |
| Privilege level | Vendor can administer tenants, access broad data, or deploy code |
| Dependency level | Service is essential, relied upon by many systems, or involves unclear fourth parties |
| Controllability | Missing MFA, granular authorization, signature verification, network limits, or logs |
| Resilience | Difficult to revoke access, switch vendors, restore data, or sustain operations during outages |
| Transparency | Unclear data processing location, change history, accountability, or incident notice workflow |

Do not rely solely on vendor-provided certifications or questionnaires. They are useful evidence sources but must be reconciled against actual service scope, integration configuration, and organizational requirements. A company-wide certification does not automatically prove the organization's tenant is configured securely.

For example, remediation can be prioritized as follows:

| Scenario | Why prioritize | Remediation direction |
|---|---|---|
| External support tool holds standing production admin rights | High privileges with direct path to critical systems | Switch to on-demand access, MFA, approvals, short lifetimes, and session logging |
| SaaS holds OAuth permission to read all mail and files when only sending notifications | Data and permission scope exceeds purpose | Narrow scopes, remove unused rights, review tokens and already-synced data |
| Partner webhook lacks signature verification | Data origin is not reliably authenticated | Verify origin, signatures, and event freshness; validate input and constrain actions |
| Pipeline depends on unpinned package versions or sources | External components can change uncontrollably | Pin versions, verify source and integrity, audit dependencies, and verify artifacts |
| Vendor relies on unclarified fourth parties | Additional data processing locations or access points may exist | Require clarification on dependency chain, data scope, and related responsibilities |

Assessments should explicitly state evidence and conclusion confidence. If it is unknown where a vendor stores data or which fourth parties participate, record that as an information gap and assign an owner to clarify.

## 6. Third-party boundary controls

Apply controls matched to each integration's purpose and capabilities:

### Identity and access

- Use dedicated accounts or workload identities per integration; avoid sharing accounts across vendors.
- Enable MFA for interactive and privileged access where supported.
- Grant least privilege scoped by resource and action, separating read from write permissions.
- Use expiring tokens with restricted scopes; prefer short-lived credentials when feasible.
- Review users, groups, OAuth apps, service accounts, and keys on schedule.
- Immediately revoke permissions, tokens, and certificates when the relationship or access need ends.

### Networking and connectivity

- Allow only necessary sources, destinations, ports, and protocols.
- Isolate vendor connections from administrative or sensitive data zones where possible.
- Use encrypted channels and appropriate end-to-end authentication; verify server or mutual identity as required.
- Avoid broad network connectivity merely because an integration needs one specific service.
- Monitor changes to addresses, certificates, endpoints, and connection configurations.

### Data and APIs

- Send only data fields needed for the approved purpose.
- Validate structure, size, format, and origin of inbound data.
- Verify webhook signatures or authentication mechanisms; handle duplicate and replayed events safely.
- Limit API rate, volume, and operation scope.
- Define retention periods, processing locations, backups, and data deletion.
- Avoid logging tokens, keys, passwords, or unnecessary sensitive data.

### Software and supply chain

- Control sources for packages, dependencies, container images, and plugins.
- Pin versions appropriately, scan for vulnerabilities, and update via controlled workflows.
- Verify artifact signatures, checksums, provenance, or origin attestations when supported.
- Restrict runner and pipeline permissions; keep untrusted code or dependencies away from deployment secrets.
- Maintain software component inventories and monitor vendor security advisories.

### Monitoring and response

- Collect authentication, privilege grant, config change, data access, and relevant admin logs.
- Tie activities to specific vendors, identities, integrations, and owners.
- Alert on new permissions, anomalous tokens, off-schedule access, or endpoint changes.
- Agree on contact channels, notification SLAs, evidence preservation, and joint response duties for incidents.
- Prepare capabilities to disable the integration, revoke credentials, or fail over to fallback plans.

## 7. Vendor and integration lifecycle management

Third-party boundaries must be governed from initial proposal through termination. Tie workflows to technical changes and business accountability.

| Stage | Required actions | Evidence to retain |
|---|---|---|
| Before onboarding | Define purpose, data, permissions, dependencies, legal rules, and criticality | Vendor assessment, business and security approvals |
| Integration design | Define data flows, boundaries, identities, permissions, and controls | Flow diagrams, planned config, responsibility matrix |
| Activation | Configure tenant, secrets, network, scopes, and logs; test with suitable test accounts | Test records, permission lists, owners |
| Operations | Monitor access, service changes, incidents, and permissions; periodic reviews | Logs, alerts, re-evaluations, and exceptions |
| Changes | Reassess when adding data, permissions, endpoints, fourth parties, or environments | Change records and approval outcomes |
| Termination | Revoke accounts, tokens, keys, VPNs, OAuth grants; handle data and copies | Revocation confirmation, deletion confirmation, or valid archival plan |

Terminating a contract does not automatically close every access path. Tokens may remain valid, contractor accounts may stay unlocked, webhooks may still call endpoints, and data may linger in backups. Maintain a technical checklist to verify each connection type has been closed.

## 8. Tracking changes and scoped testing

Third-party boundaries can shift when vendors update APIs, migrate data processing regions, rotate certificates, add fourth parties, or alter default permissions. Organizations need ways to detect and evaluate those changes.

Monitor:

- New vendors, services, tenants, endpoints, and owners.
- Changes to OAuth scopes, IAM roles, service accounts, keys, and certificates.
- Changes to data flows, data types, processing locations, or retention periods.
- Changes to network links, webhooks, package registries, and pipelines.
- Incident notices, vulnerabilities, service outages, and dependency-chain updates.
- Security exceptions, overdue access grants, and unowned integrations.

Testing must stay within scope authorized by the organization and relevant parties. Verifying tenant configuration, checking integration permissions, testing webhooks in appropriate environments, or evaluating token revocation are clearly plannable checks. Do not scan, exploit, or penetration test vendor infrastructure or other customers without explicit authorization and scope.

After testing, record targets, environment, timestamp, methodology, results, evidence, and remediation actions. If a control depends on a vendor and cannot be independently verified, explicitly document the evidence received, its limitations, and ongoing tracking accountability.

## 9. Practical example: integrating a SaaS analytics service

A web application wants to send usage events to a SaaS analytics service. The engineering team builds an integration sending user IDs, page names, and several event attributes. The SaaS service requests permission to read user profiles to enrich information.

Upon reviewing the boundary, the team finds the goal only requires aggregate behavioral metrics while the requested scope allows reading numerous profile fields. This signals excessive permissions relative to purpose. The team maps it out:

| Component | Data or permission | Control question |
|---|---|---|
| Web application | Usage events and identifiers | Can direct identifiers be stripped or pseudonymized? |
| Analytics SDK | Collects and sends events | Could sensitive data accidentally leak through event attributes? |
| SaaS tenant | Receives and stores events | Who holds admin rights, where is data stored, and for how long? |
| OAuth integration | Profile read scope | Can unnecessary scopes be dropped and narrower tokens used? |
| Supporting providers | SaaS infrastructure and processing services | Is information available on fourth parties and how they handle data? |

The team then narrows the transmitted payload, removes the profile read scope, restricts tenant admin rights, sets a data retention limit, enables access logs, and records incident notification contacts. They verify that analytics reports still meet business goals. The integration catalog is updated with owner, data, permissions, and next review date.

This example demonstrates that third-party boundaries must be assessed against actual integration configuration. Recording only "uses an approved SaaS vendor" overlooks data, permissions, and impact paths created by the organization's own configuration.

## 10. Self-check list

Before considering a third-party boundary managed, check:

1. Are the exact vendor, service, tenant, owner, and intended purpose identified?
2. Is it clear which data crosses the boundary, in which direction, and how long it is retained?
3. Are the identities, tokens, keys, scopes, and permissions used by the integration identified?
4. Is it clear which components are owned by the organization, the vendor, and fourth parties?
5. Are controls in place for authentication, authorization, networking, data, logging, and response?
6. Are processes in place to review changes and revoke access when the relationship ends?
7. Is testing scope authorized, documented, and clearly bounded?
8. Is there sufficiently fresh evidence confirming current configuration fits its purpose?

If any question remains unanswered, document the gap, potential impact, responsible owner, and remediation deadline. A strong third-party boundary map shows whom the organization depends on, what it trusts, which paths connect to critical assets, and how to limit blast radius if a party or integration fails.
